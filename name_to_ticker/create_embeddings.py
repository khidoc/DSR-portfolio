import http.client
import json
import pickle
import time
import sys
import os
from dotenv import load_dotenv



# 최초 1회만 실행하여 전체 기업명의 임베딩 파일을 생성


class CompletionExecutor:
    def __init__(self, host, api_key, request_id):
        self._host = host
        self._api_key = api_key
        self._request_id = request_id

    def _send_request(self, completion_request):
        headers = {
            'Content-Type': 'application/json; charset=utf-8',
            'Authorization': self._api_key,
            'X-NCP-CLOVASTUDIO-REQUEST-ID': self._request_id
        }

        conn = http.client.HTTPSConnection(self._host)
        conn.request('POST', '/v1/api-tools/embedding/v2', json.dumps(completion_request), headers)
        response = conn.getresponse()
        result = json.loads(response.read().decode(encoding='utf-8'))
        conn.close()
        return result

    def execute(self, completion_request):
        res = self._send_request(completion_request)
        if res['status']['code'] == '20000':
            return res['result']['embedding']
        else:
            print(f"Error: {res}")
            return None

def create_company_embeddings(company_names, completion_executor, start_idx=0):
    """모든 기업명을 임베딩하여 pickle 파일로 저장 (재시작 지원)"""
    embeddings = []
    
    # 기존 파일이 있으면 로드
    try:
        with open('company_embeddings.pkl', 'rb') as f:
            existing_data = pickle.load(f)
            embeddings = existing_data['embeddings']
            print(f"기존 파일 발견! {len(embeddings)}개까지 완료됨")
            start_idx = len(embeddings)
    except FileNotFoundError:
        print("새로 시작합니다.")
    
    print(f"총 {len(company_names)}개 기업명 중 {start_idx}번째부터 임베딩 시작...")
    
    for i in range(start_idx, len(company_names)):
        company = company_names[i]
        print(f"진행중: {i+1}/{len(company_names)} - {company}")
        
        # CLOVA API로 임베딩 생성
        embedding = completion_executor.execute({"text": company})
        
        if embedding is not None:
            embeddings.append(embedding)
        else:
            print(f"임베딩 실패: {company} - 재시도 중...")
            # Rate limit 에러 시 잠시 대기 후 재시도
            time.sleep(60)
            embedding = completion_executor.execute({"text": company})
            if embedding is not None:
                embeddings.append(embedding)
            else:
                print(f"재시도도 실패: {company}")
                embeddings.append([])  # 빈 리스트로 처리
        
        # 중간 저장 (100개마다)
        if (i + 1) % 100 == 0:
            data = {'names': company_names[:len(embeddings)], 'embeddings': embeddings}
            with open('company_embeddings.pkl', 'wb') as f:
                pickle.dump(data, f)
            print(f"중간 저장 완료: {len(embeddings)}개")
        
        # Rate limit 방지용 딜레이
        time.sleep(3)  # 3초 대기
    
    # 최종 저장
    data = {'names': company_names, 'embeddings': embeddings}
    with open('company_embeddings.pkl', 'wb') as f:
        pickle.dump(data, f)
    
    print("임베딩 완료! company_embeddings.pkl 파일로 저장됨")
    return data



def retry_failed_embeddings(completion_executor):
    """실패한 임베딩들만 다시 시도"""
    try:
        with open('company_embeddings.pkl', 'rb') as f:
            data = pickle.load(f)
        
        company_names = data['names']
        embeddings = data['embeddings']
        
        print(f"기존 데이터 로드: {len(embeddings)}개")
        
        # 실패한 인덱스들 찾기 (길이가 0인 것들)
        failed_indices = []
        for i, embedding in enumerate(embeddings):
            if len(embedding) == 0:
                failed_indices.append(i)
        
        print(f"실패한 임베딩 발견: {len(failed_indices)}개")
        
        if len(failed_indices) == 0:
            print("모든 임베딩이 성공적으로 완료되었습니다")
            return
        
        print("실패한 기업명들:")
        for idx in failed_indices:
            print(f"  {idx}: {company_names[idx]}")
        
        # 실패한 것들만 다시 시도
        retry_count = 0
        for i, idx in enumerate(failed_indices):
            company = company_names[idx]
            print(f"재시도 {i+1}/{len(failed_indices)}: {company}")
            
            # 임베딩 생성
            embedding = completion_executor.execute({"text": company})
            
            if embedding is not None and len(embedding) > 0:
                embeddings[idx] = embedding
                print(f"  성공 차원: {len(embedding)}")
                retry_count += 1
            else:
                print(f"  실패: {company}")
                # 한 번 더 시도
                time.sleep(1)
                embedding = completion_executor.execute({"text": company})
                if embedding is not None and len(embedding) > 0:
                    embeddings[idx] = embedding
                    print(f"  재시도 성공 차원: {len(embedding)}")
                    retry_count += 1
                else:
                    print(f"  재시도도 실패: {company}")
            
            # Rate limit 방지
            time.sleep(0.5)
            
            # 10개마다 중간 저장
            if (i + 1) % 10 == 0:
                updated_data = {'names': company_names, 'embeddings': embeddings}
                with open('company_embeddings.pkl', 'wb') as f:
                    pickle.dump(updated_data, f)
                print(f"  중간 저장 완료 ({i+1}/{len(failed_indices)})")
        
        # 최종 저장
        updated_data = {'names': company_names, 'embeddings': embeddings}
        with open('company_embeddings.pkl', 'wb') as f:
            pickle.dump(updated_data, f)
        
        print(f"\n재시도 완료!")
        print(f"성공적으로 복구된 임베딩: {retry_count}개")
        
        # 최종 상태 확인
        final_failed = sum(1 for emb in embeddings if len(emb) == 0)
        final_success = sum(1 for emb in embeddings if len(emb) > 0)
        print(f"최종 성공: {final_success}개, 최종 실패: {final_failed}개")
        
    except FileNotFoundError:
        print("company_embeddings.pkl 파일을 찾을 수 없습니다!")


parent_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
env_path = os.path.join(parent_dir, '.env')
load_dotenv(env_path)
API_KEY = os.getenv('API_KEY')

if __name__ == '__main__':
    # API 설정
    completion_executor = CompletionExecutor(
        host='clovastudio.stream.ntruss.com',
        api_key = API_KEY,
        request_id='0bc96d082d784f99990c88ba736e0bb1'
    )

    # JSON 파일에서 회사명 로드
    # print("name_to_ticker.json 파일 로딩...")
    # with open('name_to_ticker.json', 'r', encoding='utf-8') as f:
    #     name_to_ticker = json.load(f)

    # company_names = list(name_to_ticker.keys())
    # print(f"로드된 기업명 수: {len(company_names)}")
    
    # # 임베딩 생성 및 저장
    # create_company_embeddings(company_names, completion_executor)
    
    # # 검증
    # print("\n저장된 파일 검증...")
    # with open('company_embeddings.pkl', 'rb') as f:
    #     saved_data = pickle.load(f)
    
    # print(f"저장된 기업명 수: {len(saved_data['names'])}")
    # print(f"저장된 임베딩 수: {len(saved_data['embeddings'])}")
    # print("첫 번째 기업명:", saved_data['names'][0])
    # success_count = sum(1 for emb in saved_data['embeddings'] if len(emb) > 0)
    # print(f"성공한 임베딩 수: {success_count}/{len(saved_data['embeddings'])}")

    #retry_failed_embeddings(completion_executor)