from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
import time
import json
import re


#미래에셋 기업분석 내용 크롤러


def extract_company_info(title):
    """제목에서 기업명과 종목코드 추출 (한국 + 해외 기업 모두 지원)"""
    
    # 패턴 1: 한국 기업 - "현대모비스 (012330/매수)"
    korean_match = re.search(r'(.+?)\s*\((\d+)[/\s]', title)
    if korean_match:
        company_name = korean_match.group(1).strip()
        stock_code = korean_match.group(2)
        return company_name, stock_code
    
    # 패턴 2: 해외 기업 - "노스롭 그루만 (NOC US/Not Rated)"
    foreign_match = re.search(r'(.+?)\s*\(([A-Z]+(?:\s+[A-Z]+)?)[/\s]', title)
    if foreign_match:
        company_name = foreign_match.group(1).strip()
        stock_code = foreign_match.group(2).replace(' ', '_')  # "NOC US" → "NOC_US"
        return company_name, stock_code
    
    # 패턴 3: 기타 형태
    general_match = re.search(r'(.+?)\s*\(([^)]+)\)', title)
    if general_match:
        company_name = general_match.group(1).strip()
        stock_code = general_match.group(2).split('/')[0].strip()  # 첫 번째 부분만
        return company_name, stock_code
    
    return None, None



def extract_posts_from_current_page(driver):
    """현재 페이지에서 모든 게시물 추출 (한국+해외 기업 모두 지원)"""
    posts_data = []
    
    # 더 넓은 범위의 선택자 사용
    selectors = [
        "//tbody//a[contains(@href, 'javascript:view')]",
        "//table//a[contains(@href, 'javascript:view')]",
        "//a[contains(@id, 'bbsTitle')]",
        "//div[@class='subject']//a"
    ]
    
    post_links = []
    for selector in selectors:
        try:
            links = driver.find_elements(By.XPATH, selector)
            if links:
                post_links = links
                print(f"선택자 '{selector}'로 {len(links)}개 링크 발견")
                break
        except:
            continue
    
    if not post_links:
        print("게시물 링크를 찾을 수 없습니다.")
        return []
    
    for link in post_links:
        try:
            href = link.get_attribute("href")
            title = link.text.strip()
            
            if not href or not title:
                continue
            
            print(f"처리 중인 제목: {title}")
            
            # javascript:view('2333422','1261') → 2333422 추출
            match = re.search(r"view\('(\d+)'", href)
            if not match:
                continue
                
            message_id = match.group(1)
            
            # 기업명과 종목코드 추출
            company_name, stock_code = extract_company_info(title)
            if not company_name or not stock_code:
                print(f"기업 정보 추출 실패: {title}")
                continue
            
            print(f"추출 성공: {company_name} ({stock_code})")
            
            # 날짜와 작성자 추출
            try:
                tr_element = link.find_element(By.XPATH, "./ancestor::tr")
                date_cell = tr_element.find_element(By.XPATH, "./td[1]")
                date = date_cell.text.strip()
                
                author_cell = tr_element.find_element(By.XPATH, "./td[last()]")
                author = author_cell.text.strip()
            except:
                date = "날짜 추출 실패"
                author = "작성자 추출 실패"
            
            # 직접 접근 URL 생성
            direct_url = f"https://securities.miraeasset.com/bbs/board/message/view.do?messageId={message_id}&categoryId=1800"
            
            # 실제 데이터 추가
            posts_data.append({
                'title': title,
                'company_name': company_name,
                'stock_code': stock_code,
                'message_id': message_id,
                'url': direct_url,
                'date': date,
                'author': author
            })
            
            print(f"데이터 추가 완료: {company_name} - {date}")
            
        except Exception as e:
            print(f"게시물 처리 실패: {e}")
            continue
    
    return posts_data



def get_all_pages_posts(driver, max_pages=50):
    """모든 페이지에서 게시물 수집 (강제로 max_pages까지)"""
    all_posts = []
    base_url = "https://securities.miraeasset.com/bbs/board/message/list.do?categoryId=1800"
    
    # 검색 조건 파라미터 (URL에서 추출한 패턴)
    search_params = "&searchType=2&searchStartYear=2024&searchStartMonth=07&searchStartDay=28&searchEndYear=2025&searchEndMonth=07&searchEndDay=28&listType=1"
    
    for page in range(1, max_pages + 1):
        print(f"페이지 {page} 크롤링 중...")
        
        try:
            # 페이지별 URL 생성
            if page == 1:
                page_url = base_url + search_params
            else:
                # 복잡한 URL 구조를 단순화해서 시도
                page_url = f"{base_url}{search_params}&curPage={page}&direction=1"
            
            print(f"접속 URL: {page_url}")
            
            driver.get(page_url)
            time.sleep(3)
            
            # 페이지 로드 확인
            try:
                # 전체 건수 확인해서 페이지가 유효한지 체크
                total_count_element = driver.find_element(By.XPATH, "//li[contains(text(), '전체건수')]//span")
                total_count = total_count_element.text
                print(f"전체 건수: {total_count}건")
            except:
                print("전체 건수 정보를 찾을 수 없습니다.")
            
            # 현재 페이지에서 게시물 추출
            page_posts = extract_posts_from_current_page(driver)
            
            if not page_posts:
                print(f"페이지 {page}에서 게시물을 찾을 수 없습니다.")
                
                # 빈 페이지가 3번 연속 나오면 진짜 끝으로 판단
                if page > 3:  # 최소 3페이지는 시도
                    print(f"빈 페이지 발견. 페이지 {page}에서 크롤링 종료.")
                    break
                else:
                    print("초기 페이지이므로 계속 시도...")
                    continue
            
            print(f"페이지 {page}: {len(page_posts)}개 게시물 발견")
            all_posts.extend(page_posts)
            
            # 페이지 정보 출력
            print(f"현재까지 총 {len(all_posts)}개 게시물 수집")
                
        except Exception as e:
            print(f"페이지 {page} 크롤링 실패: {e}")
            # 에러가 나도 다음 페이지 계속 시도
            continue
    
    return all_posts




def get_latest_posts_per_company(posts_data):
    """각 기업별로 최신 게시물 하나만 선택"""
    seen_companies = set()
    latest_posts = []
    
    # 날짜순으로 정렬 (최신순)
    posts_data.sort(key=lambda x: x['date'], reverse=True)
    
    for post in posts_data:
        stock_code = post['stock_code']
        
        if stock_code in seen_companies:
            continue
        
        seen_companies.add(stock_code)
        latest_posts.append(post)
    
    return latest_posts

def crawl_post_content(driver, post_url):
    """개별 게시물 내용 크롤링"""
    try:
        driver.get(post_url)
        time.sleep(3)
        
        wait = WebDriverWait(driver, 10)
        content_element = wait.until(EC.presence_of_element_located((By.ID, "messageContentsDiv")))
        
        return {'content': content_element.text}
        
    except Exception as e:
        print(f"콘텐츠 추출 실패: {e}")
        return {'content': '내용 추출 실패'}

def crawl_latest_company_analysis():
    """메인 크롤링 함수 (페이징 처리 포함)"""
    print("미래에셋 기업분석 크롤링 시작 (전체 페이지)")
    
    driver = webdriver.Chrome()
    results = []
    
    try:
        # 1. 모든 페이지에서 게시물 수집
        print("모든 페이지에서 게시물 수집 중...")
        all_posts = get_all_pages_posts(driver, max_pages=50)  # 최대 50페이지
        
        print(f"총 {len(all_posts)}개 게시물 수집 완료")
        
        if not all_posts:
            print("수집된 게시물이 없습니다.")
            return []
        
        # 2. 각 기업별 최신 게시물만 선택
        latest_posts = get_latest_posts_per_company(all_posts)
        print(f" {len(latest_posts)}개 기업의 최신 분석 선별")
        
        # 3. 각 게시물 내용 크롤링
        print("개별 게시물 크롤링 시작\n")
        
        for i, post in enumerate(latest_posts):
            print(f"[{i+1}/{len(latest_posts)}] {post['company_name']}({post['stock_code']}) - {post['date']}")
            
            # 개별 게시물 접속 및 내용 추출
            content_data = crawl_post_content(driver, post['url'])
            
            # 최종 데이터 구성
            final_data = {
                'company_name': post['company_name'],
                'stock_code': post['stock_code'],
                'title': post['title'],
                'date': post['date'],
                'author': post['author'],
                'content': content_data['content'],
                'url': post['url'],
                'message_id': post['message_id']
            }
            
            results.append(final_data)
            print(f"완료: {len(content_data['content'])} 문자")
            
            time.sleep(1)
        
    except Exception as e:
        print(f"크롤링 중 오류 발생: {e}")
    
    finally:
        driver.quit()
    
    return results

def save_results(results, filename='latest_company_analysis.json'):
    """결과를 JSON 파일로 저장"""
    with open(filename, 'w', encoding='utf-8') as f:
        json.dump(results, f, ensure_ascii=False, indent=2)
    print(f"결과가 {filename}에 저장되었습니다.")

def print_summary(results):
    """크롤링 결과 요약 출력"""
    print("\n" + "="*80)
    print(f"크롤링 완료! 총 {len(results)}개 기업의 최신 분석 수집")
    print("="*80)
    
    for i, result in enumerate(results, 1):
        print(f"{i:2d}. {result['company_name']}({result['stock_code']}) - {result['date']} - {result['author']}")
    
    print("="*80)

# 실행
if __name__ == "__main__":
    results = crawl_latest_company_analysis()
    
    if results:
        save_results(results)
        print_summary(results)
    else:
        print("크롤링 실패 - 결과가 없습니다.")