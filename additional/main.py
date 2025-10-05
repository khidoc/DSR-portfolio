from news_crawler import *
from sentimental_analysis import *
import sys
import os
from dotenv import load_dotenv


def main():
    """사용 예시"""

    parent_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    env_path = os.path.join(parent_dir, '.env')
    load_dotenv(env_path)
    API_KEY = os.getenv('API_KEY')
    
    # 시스템 초기화
    system = NewsAnalysisSystem(API_KEY)
    
    # 방법 1: 전체 분석 + 챗봇 응답
    keyword = "미래에셋"
    user_question = "최근 뉴스를 보면 삼성전자 주가 전망은 어떨까요?"
    
    response = system.analyze_and_chat(keyword, user_question, news_count=15)
    
    
    """
    function calling으로 
    if
        1. "{기업명} 감성 분석" -> 기업명과 '감성', '분석'이라는 word가 인식될 경우 무조건 이 함수를 call
    else
        2. "{기업명} 질의" -> (1)이 아닌 경우 쿼리에 기업명이 포함되었다면 이 함수 call
        3. 기업명이 포함되지 않은 경우 이 함수 call

    이렇게 3가지 분기를 만든다.
    첫 번째 분기로 들어오면 특수기능(task5) 실행
    저 함수에서는 param으로 {기업명}만 받으면 됨
    
    API response로 기업명 param을 받으면 바로 그걸로 analyze_and_chat() 실행 -> 답변까지 출력.

    종료.

    *main flow에서 return에 'converted_query' key가 존재하는지 확인하고 있는 경우에만 프로세스를 마저 진행하도록 수정해야함 
    """

    print("\n" + "="*60)
    print("챗봇 응답:")
    print("="*60)
    print(response)
    
    # 방법 2: 감성분석만 수행
    # sentiment_result = system.get_sentiment_analysis_only("네이버", news_count=10)
    # print(sentiment_result.analysis_summary)

if __name__ == "__main__":
    main()