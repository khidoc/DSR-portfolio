# 네이버 뉴스 헤더, description 크롤러 - 수정된 버전
import requests
from bs4 import BeautifulSoup
import time
import random
from urllib.parse import quote
from dataclasses import dataclass
from typing import List, Optional
import json


@dataclass
class NewsItem:
    """뉴스 아이템 데이터 클래스"""
    title: str
    description: str
    page: int

class NaverNewsCrawler:
    """네이버 뉴스 크롤러"""
    
    def __init__(self):
        self.headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8',
            'Accept-Language': 'ko-KR,ko;q=0.8,en-US;q=0.5,en;q=0.3',
            'Accept-Encoding': 'gzip, deflate',
            'Connection': 'keep-alive',
        }
        self.news_items = []
    
    def crawl_news_page(self, keyword: str, page: int = 1, sort: int = 1) -> List[NewsItem]:
        """
        특정 페이지의 뉴스를 크롤링
        
        Args:
            keyword: 검색 키워드
            page: 페이지 번호 (1부터 시작)
            sort: 정렬 방식 (0: 관련도순, 1: 최신순)
        
        Returns:
            뉴스 아이템 리스트
        """
        try:
            # URL 생성 (페이지별로 start 파라미터 계산)
            start = (page - 1) * 10 + 1
            encoded_keyword = quote(keyword)
            url = f'https://search.naver.com/search.naver?where=news&query={encoded_keyword}&sort={sort}&start={start}'
            
            print(f" 페이지 {page} 크롤링 중... (URL: {url})")
            
            # 요청 보내기
            response = requests.get(url, headers=self.headers)
            response.raise_for_status()
            
            # HTML 파싱
            soup = BeautifulSoup(response.text, 'html.parser')
            
            page_news_items = []
            
            # 수정된 뉴스 아이템 찾기 - 더 안전한 선택자 사용
            # 1. 전체 뉴스 컨테이너 찾기
            news_sections = soup.find_all('div', class_=lambda x: x and 'sds-comps-base-layout' in x and 'sds-comps-full-layout' in x)
            
            print(f"페이지 {page}에서 찾은 뉴스 섹션 수: {len(news_sections)}")
            
            for i, section in enumerate(news_sections):
                try:
                    # 제목 추출 - headline1 타입 찾기
                    title_elem = section.find('span', class_=lambda x: x and 'sds-comps-text-type-headline1' in x)
                    if not title_elem:
                        continue
                    
                    title = title_elem.get_text(strip=True)
                    
                    # 제목이 비어있으면 스킵
                    if not title or len(title) < 5:
                        continue
                                
                    # 설명 추출 - body1 타입 찾기
                    desc_elem = section.find('span', class_=lambda x: x and 'sds-comps-text-type-body1' in x)
                    description = desc_elem.get_text(strip=True) if desc_elem else ''
                    
                    
                    # 제목이 비어있지 않은 경우만 추가
                    if title and title.strip():
                        # <mark> 태그 제거
                        title = self._clean_text(title)
                        description = self._clean_text(description)
                        
                        news_item = NewsItem(
                            title=title,
                            description=description,
                            page=page
                        )
                        page_news_items.append(news_item)
                        print(f"  {len(page_news_items)}. {title[:50]}...")
                
                except Exception as e:
                    print(f"뉴스 아이템 {i} 파싱 오류: {e}")
                    continue
            
            print(f" 페이지 {page}에서 {len(page_news_items)}개 뉴스 수집 완료")
            return page_news_items
            
        except Exception as e:
            print(f" 페이지 {page} 크롤링 실패: {e}")
            return []
    
    def _clean_text(self, text: str) -> str:
        """텍스트 정리 (HTML 태그 제거 등)"""
        if not text:
            return ""
        
        # <mark> 태그와 기타 HTML 태그 제거
        clean_text = BeautifulSoup(text, 'html.parser').get_text()
        # 연속된 공백 제거
        clean_text = ' '.join(clean_text.split())
        return clean_text.strip()
    
    def crawl_multiple_pages(self, keyword: str, target_count: int = 20, sort: int = 1) -> List[NewsItem]:
        """
        여러 페이지를 크롤링하여 목표 개수만큼 뉴스 수집
        
        Args:
            keyword: 검색 키워드
            target_count: 목표 뉴스 개수
            sort: 정렬 방식 (0: 관련도순, 1: 최신순)
        
        Returns:
            뉴스 아이템 리스트
        """
        print(f" '{keyword}' 키워드로 {target_count}개 뉴스 크롤링 시작")
        print(f"정렬 방식: {'최신순' if sort == 1 else '관련도순'}")
        print("=" * 60)
        
        all_news_items = []
        page = 1
        max_pages = 20  # 최대 20페이지까지만 시도
        
        while len(all_news_items) < target_count and page <= max_pages:
            # 페이지별 뉴스 크롤링
            page_items = self.crawl_news_page(keyword, page, sort)
            
            if not page_items:
                print(f" 페이지 {page}에서 뉴스를 찾을 수 없습니다.")
                break
            
            all_news_items.extend(page_items)
            
            # 목표 개수 달성 체크
            if len(all_news_items) >= target_count:
                all_news_items = all_news_items[:target_count]
                print(f" 목표 달성! {target_count}개 뉴스 수집 완료")
                break
            
            print(f" 현재까지 수집된 뉴스: {len(all_news_items)}개 / 목표: {target_count}개")
            print("-" * 40)
            
            # 다음 페이지로
            page += 1
            
            # 요청 간격 조절 (너무 빠른 요청 방지)
            time.sleep(random.uniform(1, 2))
        
        self.news_items = all_news_items
        
        print("=" * 60)
        print(f" 크롤링 완료!")
        print(f" 총 수집된 뉴스: {len(all_news_items)}개")
        print(f" 크롤링한 페이지 수: {page - 1}개")
        
        return all_news_items
    
    def print_summary(self):
        """크롤링 결과 요약 출력"""
        if not self.news_items:
            print("수집된 뉴스가 없습니다.")
            return
        
        print("\n=== 크롤링 결과 요약 ===")
        print(f"총 뉴스 개수: {len(self.news_items)}개")
        

    def save_to_json(self, filename: str = None) -> str:
        """결과를 JSON 파일로 저장"""
        if not self.news_items:
            print("저장할 뉴스가 없습니다.")
            return ""
        
        if filename is None:
            from datetime import datetime
            timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
            filename = f"naver_news_{timestamp}.json"
        
        # NewsItem을 딕셔너리로 변환
        news_data = []
        for item in self.news_items:
            news_data.append({
                'title': item.title,
                'description': item.description,
                'page': item.page
            })
        
        # JSON으로 저장
        with open(filename, 'w', encoding='utf-8') as f:
            json.dump({
                'total_count': len(news_data),
                'news_items': news_data
            }, f, ensure_ascii=False, indent=2)
        
        print(f" 결과가 {filename}에 저장되었습니다.")
        return filename




def main():
    """메인 실행 함수"""
    
    # 크롤러 초기화
    crawler = NaverNewsCrawler()
    
    # 사용자 입력 또는 기본값 사용
    keyword = input("검색할 키워드를 입력하세요(기본값: 미래에셋): ").strip()
    if not keyword:
        keyword = '미래에셋'
    target_count = 20
    
    # 크롤링 실행
    try:
        news_items = crawler.crawl_multiple_pages(
            keyword=keyword,
            target_count=target_count,
            sort=1  # 최신순
        )
        
        # 결과 요약 출력
        crawler.print_summary()
        
        # JSON 파일로 저장
        filename = crawler.save_to_json()
        
        print(f"\n크롤링이 성공적으로 완료되었습니다")
        print(f" 파일명: {filename}")
        
    except KeyboardInterrupt:
        print("\n 사용자에 의해 중단되었습니다.")
    except Exception as e:
        print(f"\n 오류 발생: {e}")


if __name__ == "__main__":
    main()