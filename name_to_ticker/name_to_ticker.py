#import
import requests
import yfinance as yf
import json
import uuid
from datetime import datetime, timedelta
import numpy as np
import http.client
import pandas as pd
import pickle
import sys
import os
from sentence_transformers import SentenceTransformer
from sklearn.metrics.pairwise import cosine_similarity

# 뉴스 크롤링
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from additional.sentimental_analysis import *

# CLOVA
class CLOVAFinancialAgent:
   def __init__(self, api_key, request_id=None):
       self.host = 'https://clovastudio.stream.ntruss.com'
       self.api_key = api_key
       self.request_id = request_id or str(uuid.uuid4())
       
       current_dir = os.path.dirname(os.path.abspath(__file__))

        # JSON 파일 로드 (name_to_ticker 매핑)
       json_path = os.path.join(current_dir, 'name_to_ticker.json')
       if os.path.exists(json_path):
           with open(json_path, 'r', encoding='utf-8') as f:
                self.name_to_ticker = json.load(f)
       else:
            self.name_to_ticker = {}

        # PKL 파일 로드 (임베딩 데이터)
       pkl_path = os.path.join(current_dir, 'company_embeddings.pkl')
       with open(pkl_path, 'rb') as f:
            data = pickle.load(f) 

       self.company_names = list(self.name_to_ticker.keys())
       self.company_embeddings = np.array(data['embeddings'])  # PKL에서 임베딩 추출


   def search_similar_companies(self, query):
       """실시간 쿼리 내 기업명 임베딩, 유사도 계산"""
       query_embedding = self._get_embedding(query)
       if query_embedding is None:
           return []

       query_vector = np.array(query_embedding, dtype=float).reshape(1, -1)
       similarities = cosine_similarity(query_vector, self.company_embeddings)[0]

       top_indices = similarities.argsort()[-20:][::-1]

       results = []
       for idx in top_indices:
           results.append({
               'company': self.company_names[idx],
               'similarity': float(similarities[idx])
           })
           #print(self.company_names[idx]);

       return results


   def _get_embedding(self, text):
       """임베딩 API 호출"""
       headers = {
           'Authorization': f'Bearer {self.api_key}',
           'X-NCP-CLOVASTUDIO-REQUEST-ID': self.request_id,
           'Content-Type': 'application/json; charset=utf-8'
       }

       request_data = {"text": text}

       try:
           response = requests.post(
               f'{self.host}/v1/api-tools/embedding/v2',
               headers=headers,
               json=request_data
           )

           if response.status_code == 200:
               result = response.json()
               if result['status']['code'] == '20000':
                   return result['result']['embedding']
           return None
       except Exception as e:
           print(f"임베딩 생성 실패: {e}")
           return None




##############################################
######## Function calling용 함수들 ~~~ #########
##############################################

   def crawl_and_analysis(self, user_query, extracted_company_name):
        """
        "{기업명}, 레포트" 두 키워드가 포함되었을 때만 실행(특수 기능)
        """
        
        # 시스템 초기화
        system = NewsAnalysisSystem(self.api_key)
        
        # 방법 1: 전체 분석 + 챗봇 응답
        keyword = extracted_company_name
        user_question = user_query
        
        response = system.analyze_and_chat(keyword, user_question, news_count=20)
        

        # return에 converted_query 없음. 특수기능 return임을 인지하고 사전 종료 필요
        return {
            "report": response
        }
       

   def nothing_to_convert(self, user_query):
      """
      쿼리에 기업명이 포함되지 않았을 때 실행
      """

      return {
           "original_query": user_query,
           "converted_query": user_query,
       }

   def convert_query_to_ticker(self, user_query, extracted_company_name):
       """
       LLM이 추출한 기업명을 ticker로 치환한 새 쿼리 반환
       1. 바로 name2ticker에 key 존재하는지 확인. 존재하면 임베딩 없이 바로 return
       2. 줄임말, 약어 등으로 입력되어서 name2ticker에서 바로 매핑 불가한 경우 -> 자체적으로 LLM 호출 +1회(임베딩, 선택)
       """

       # 0. 바로 매핑 시도
       if extracted_company_name in self.name_to_ticker:
           print("유사도 검색 없이 변환 성공")
           ticker = self.name_to_ticker[extracted_company_name]
           converted_query = self._replace_company_with_ticker(user_query, extracted_company_name, ticker)

           return {
              "original_query": user_query,
              "converted_query": converted_query,
           }

       # 1. 적절한 기업명으로 변환 필요한 상황. 추출된 기업명으로 임베딩 유사도 검색
       candidates = self.search_similar_companies(extracted_company_name)

       # 2. 상위 후보들 중에서 LLM으로 최종 선택
       candidate_names = [c['company'] for c in candidates[:20]]
       print(candidate_names);

       selection_prompt = f"""
       사용자가 언급한 기업명: "{extracted_company_name}"
       원본 쿼리: "{user_query}"

       유사한 정식 기업명 후보들:
       {', '.join(candidate_names)}

       유사한 정식 기업명 후보들을 검토하고, 사용자의 의도를 파악해서 정확한 기업명만을 content로 반환할 것.
       """

       # 3. LLM으로 정식 기업명 선택
       selected_company = self._call_llm_for_selection(selection_prompt)

       if not selected_company or selected_company not in self.name_to_ticker:
           print(f"LLM이 정확하지 않은 이름 <{selected_company}>으로 변환함. 그냥 유사도 1등 선택")
           selected_company = candidate_names[0]
          #  return {

          #      # 에러 출력 대신 유사도 1위 기업명으로 변환해주기
          #      # 혹은 전혀 존재하지 않는 기업명일수도? -> "기업명을 정확히 입력해주세요"와 같은 메시지 출력하는 것도 방법

          #      "error": f"선택된 기업 '{selected_company}'의 ticker를 찾을 수 없습니다.",
          #      "original_query": user_query,
          #      "extracted_company_name": extracted_company_name,
          #      "selected_company": selected_company,
          #      "converted_query": user_query
          #  }

       # 4. 기업명 → ticker 변환
       ticker = self.name_to_ticker[selected_company]

       # 5. 쿼리에서 추출된 기업명을 ticker로 치환
       converted_query = self._replace_company_with_ticker(user_query, extracted_company_name, ticker)

       return {
           "original_query": user_query,
           "extracted_company_name": extracted_company_name,
           "identified_company": selected_company,
           "converted_query": converted_query,
       }



################################################
######## ~~~ Function calling 함수들 끝  #######
################################################



   def _replace_company_with_ticker(self, query, extracted_company_name, ticker):
       """쿼리에서 LLM이 추출한 기업명을 ticker로 정확히 치환"""
       converted_query = query.replace(extracted_company_name, ticker)
       return converted_query



   def _call_llm_for_selection(self, prompt):
       """기업 선택을 위한 LLM 호출"""
       headers = {
           'Authorization': f'Bearer {self.api_key}',
           'X-NCP-CLOVASTUDIO-REQUEST-ID': self.request_id,
           'Content-Type': 'application/json; charset=utf-8'
       }

       request_data = {
           'messages': [
               {"role": "system", "content": "당신은 사용자의 의도를 파악해서 정확한 기업명의 텍스트만을 content로 return하는 AI입니다."},
               {"role": "user", "content": prompt}
           ],
           'temperature': 0.1,
           'maxTokens': 50
       }

       try:
           response = requests.post(
               f'{self.host}/testapp/v3/chat-completions/HCX-005',
               headers=headers,
               json=request_data
           )

           if response.status_code == 200:
               result = response.json()
               print("middle - result")
               print(result)
               return result['result']['message']['content'].strip()

       except Exception as e:
           print(f"기업 선택 실패: {e}")

       return None



   def get_function_definitions(self):
       """CLOVA Function Calling용 함수 정의"""
       return [
            {
               "type": "function",
               "function": {
                   "name": "crawl_and_analysis",
                   "description": "사용자 입력에 기업명(삼성전자, 현대차, E1 등)과 '레포트' 라는 단어가 포함되었을 때 반드시 이 함수를 호출합니다.",
                   "parameters": {
                       "type": "object",
                       "properties": {
                           "user_query": {
                               "type": "string",
                               "description": "사용자의 원본 질문 전체"
                           },
                           "extracted_company_name": {
                               "type": "string",
                               "description": "사용자 쿼리에서 추출한 기업명 또는 기업 관련 키워드 (예: '삼전', '엘지에너솔', '현차', '카카오' 등). 사용자가 실제로 언급한 표현 그대로 추출해주세요."
                           }
                       },
                       "required": ["user_query", "extracted_company_name"]
                   }
               }
           },

           {
               "type": "function",
               "function": {
                   "name": "convert_query_to_ticker",
                   "description": "사용자 쿼리에서 기업명을 찾아 정확한 ticker 코드로 치환한 새로운 쿼리를 반환합니다. 질문에 기업명이 포함되었고 '레포트'라는 단어가 없을 때 호출해야 합니다.",
                   "parameters": {
                       "type": "object",
                       "properties": {
                           "user_query": {
                               "type": "string",
                               "description": "사용자의 원본 질문 전체"
                           },
                           "extracted_company_name": {
                               "type": "string",
                               "description": "사용자 쿼리에서 추출한 기업명 또는 기업 관련 키워드 (예: '삼전', '엘지에너솔', '현차', '카카오' 등). 사용자가 실제로 언급한 표현 그대로 추출해주세요."
                           }
                       },
                       "required": ["user_query", "extracted_company_name"]
                   }
               }
           },

           {
               "type": "function",
               "function": {
                   "name": "nothing_to_convert",
                   "description": "사용자 쿼리에 기업명이 포함되지 않은 경우 호출합니다.",
                   "parameters": {
                       "type": "object",
                       "properties": {
                           "user_query": {
                               "type": "string",
                               "description": "사용자의 원본 질문 전체"
                           }
                       },
                      "required": ["user_query"]
                    }
               }
           },
       ]



   def execute_function(self, function_name, arguments):
       """함수 실행"""
       if function_name == "convert_query_to_ticker":
           print("기업명 탐지했음")
           return self.convert_query_to_ticker(**arguments)
       elif function_name == "crawl_and_analysis":
           print("특수 기능")
           return self.crawl_and_analysis(**arguments)
       else:
           print("기업명 탐지하지 못했음")
           return self.nothing_to_convert(**arguments)



   def chat_with_function_calling(self, user_message, conversation_history=None):
       """Function Calling을 사용한 채팅"""
       headers = {
           'Authorization': f'Bearer {self.api_key}',
           #'X-NCP-CLOVASTUDIO-REQUEST-ID': self.request_id,
           'Content-Type': 'application/json; charset=utf-8'
       }

       # 대화 히스토리 초기화
       if conversation_history is None:
           conversation_history = [
               {
                   "role": "system",
                   "content":
                      """
                      당신은 금융 전문 AI 어시스턴트입니다.
                      사용자 쿼리에서 추출한 기업명 또는 기업 관련 키워드 (예: '삼전', '엘지에너솔', '현차', '카카오' 등)가 없는 경우에는 nothing_to_convert를 호출합니다.
                      
                      사용자 질문에 기업명과 함께 '레포트'라는 단어가 포함되어 있을 경우 반드시 crawl_and_analysis 함수를 호출해야 합니다.
                      그렇지 않은 경우,
                      사용자의 주식 관련 질문에서 기업명이 포함되어 있으면 먼저 convert_query_to_ticker 함수를 호출해야 합니다.
                      기업명이 없는 경우 nothing_to_convert를 호출합니다.
                      다른 분석은 하지 말고 '레포트'를 포함하는지, 기업명이 있는지 없는지만 판별해서 세 함수 중 하나를 function calling 대상으로 선택합니다.
                      """
               }
           ]

       # 사용자 메시지 추가
       conversation_history.append({"role": "user", "content": user_message})

       # 1단계: Function calling 확인
       request_data = {
           'messages': conversation_history,
           'tools': self.get_function_definitions(),
           'toolChoice': 'auto',
           'temperature': 0.1,
           'maxTokens': 1024
       }
       #리퀘스트 확인 (디버깅용)
       #print("***1st requests_data***")
       #print(json.dumps(request_data, indent=2, ensure_ascii=False))

       response = requests.post(
           f'{self.host}/testapp/v3/chat-completions/HCX-005',
           headers=headers,
           json=request_data
       )

       print("1st response")
       print(response.json())

       if response.status_code != 200:
           return {"error": f"API 호출 실패: {response.status_code}"}

       result = response.json()
       message = result['result']['message']

       # 함수 호출이 필요한 경우
       if message.get('toolCalls'):

          # 함수 실행
          for tool_call in message['toolCalls']:
              function_name = tool_call['function']['name']
              arguments = tool_call['function']['arguments']

              function_result = self.execute_function(function_name, arguments)

              # 변환된 쿼리만 반환
              if('converted_query' in function_result):
                return {
                    "converted_query": function_result['converted_query'],
                    "original_query": function_result['original_query'],
                }
              else :
                  return { "report" : function_result['report'] }





##############################################
# Client
##############################################

# 사용 예시
# if __name__ == '__main__':
#     # API 키 설정
#     API_KEY = {API KEY}
#     # Agent 초기화
#     agent = CLOVAFinancialAgent(API_KEY)

#     conversation_history = None

#     question = "삼전 어제 종가 알려줘"
#     print(f"\n질문: {question}")
#     result = agent.chat_with_function_calling(question, conversation_history)

#     if 'error' in result:
#         print(f"오류: {result['error']}")
#     else:
#         print(f"답변: {result['converted_query']}")
