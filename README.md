# DSR - AI Fin Agent

미래에셋증권 제9회 2025 AI Festival 출품작  
HyperCLOVA X를 활용한 실시간 금융 정보 Agent

## API 사용방법

### 엔드포인트
- **URL**: http://49.50.133.163:8000/query
- **Method**: GET

### 파라미터
- **question**: (필수) 자연어로 된 질문
  - 예: "삼성전자 어제 종가 알려줘"
  - 예: "미래에셋 레포트"

### 헤더
- **Authorization**: (필수) CLOVA Studio API 키
- **X-NCP-CLOVASTUDIO-REQUEST-ID**: (선택) 요청 추적용 ID

### 예시 요청
```bash
curl -X GET "http://49.50.133.163:8000/query?question=삼성전자%20어제%20종가%20알려줘" \
     -H "Authorization: YOUR_API_KEY"
```

### 응답 형식
```json
{
    "answer": "삼성전자의 2025년 7월 30일 종가는 73,100원입니다."
}
```

## 프로젝트 개요

자연어 질의를 통해 주식 시장 데이터를 분석하고, 실시간 뉴스 크롤링 및 감성분석을 제공하는 AI 금융 에이전트입니다.

### 주요 기능
- **자연어 SQL 변환**: 일반 질문을 SQL 쿼리로 자동 변환
- **기업명 티커 매핑**: '삼성전자' → '005930.KS' 자동 변환 및 유사도 기반 매칭
- **기술적 지표 분석**: RSI, 볼린저밴드, 이동평균 등 TA-lib 기반 분석
- **실시간 뉴스 분석**: 네이버 뉴스 크롤링 + FinBERT 감성분석  
    - 기업명과 '<b>레포트</b>'라는 단어를 포함하여 질문하면 특수 기능을 실행합니다.  
      예) "미래에셋 레포트"

## 기술 스택
- **AI/LLM**: HyperCLOVA X (Function Calling)
- **데이터베이스**: DuckDB
- **데이터 수집**: yfinance, 네이버 뉴스 크롤링
- **분석**: TA-lib, pandas, sentence-transformers
- **감성분석**: FinBERT
- **웹 프레임워크**: FastAPI

## 프로젝트 구조

```
DSR/
├── test.py                     # 메인 실행 파일
├── main.py                     # FastAPI 서버
├── db.py                       # DuckDB 연결 및 쿼리 실행
├── name_to_ticker/             # 기업명-티커 변환 모듈
│   ├── name_to_ticker.py       # 메인 변환 로직 + Function Calling
│   ├── name_to_ticker.json     # 기업명-티커 매핑 데이터
│   └── company_embeddings.pkl  # 유사도 검색용 임베딩
├── conditional_statement/      # 기술적 지표 분석 모듈
│   ├── function.py             # 지표 분석 통합 함수
│   └── main.py                 # RSI, 볼린저밴드 등 지표 계산
├── additional/                 # 뉴스/리포트 분석 모듈
│   ├── news_crawler.py         # 네이버 뉴스 크롤링
│   ├── sentimental_analysis.py # FinBERT 감성분석
│   └── report_crawler.py       # 미래에셋 기업분석 수집
└── json/                       # 설정 및 매핑 파일들
```

## 동작 과정

### 1. 기업명 인식 및 변환
- Function Calling으로 사용자 쿼리에서 기업명 자동 탐지
- 완전 매칭 시도 → 실패 시 임베딩 기반 유사도 검색
- 예: "삼전" → "삼성전자" → "005930.KS"

### 2. 쿼리 처리 분기
- **일반 쿼리**: 자연어 → SQL 변환 → DB 조회
- **기술적 지표**: TA-lib 기반 계산 (RSI, 볼린저밴드 등)
- **기업 뉴스 분석**: 실시간 크롤링 + 감성분석

### 3. 결과 생성
- DB 결과를 자연어로 변환
- 티커 → 기업명 역변환으로 가독성 향상


<br>
<br>
<br>

## 구현

### 기업명 Ticker 변환

yfinance의 주식 데이터는 기업명에 대응되는 ticker 값을 매개로 불러올 수 있다.  
이를 위해 사용자가 기업명을 포함하여 질의할 때, 쿼리 내용에서 기업명만을 ticker값으로 치환하여 return 하는 기능을 구현했다.  
 예) "삼성전자 어제 종가 알려줘" -> "005930.KS 어제 종가 알려줘"  

이 과정은 다음과 같이 진행된다.    
1. 사용자 쿼리에 기업명이 존재하는가?
- 없다면 쿼리 그대로 반환(종료)
- 있다면 기업명 추출
2. 추출한 기업명으로 ticker 매핑이 성공하는가?
- 성공한다면, '삼성전자'와 같이 완전한 기업명이 들어온 것. 매핑하여 반환(종료)
- 실패한다면, '삼전'과 같이 불완전한 기업명이 들어온 것.
3. 추출한 기업명을 벡터 임베딩 하여 전체 기업명 임베딩 리스트와 cosine 유사도 비교, 유사도 상위권 기업 리스트를 참고하여 LLM이 사용자가 의도한 기업명 최종 선택. 해당 기업명으로 치환 후 반환(종료) 

<br>

#### 1. 사용자 쿼리에 기업명이 존재하는지 판별

function calling 기능을 활용하여 사용자의 쿼리에 따라 특화 기능, 기업명이 있는 일반 쿼리, 기업명이 없는 일반 쿼리 세 경우에 따라 다른 함수를 호출하도록 구현하였다.
```python
# function calling을 위해 작성한 함수 명세 예시 
           {
               "type": "function",
               "function": {
                   "name": "convert_query_to_ticker",
                   "description": "사용자 쿼리에서 기업명을 찾아 정확한 ticker 코드로 치환한 새로운 쿼리를 반환합니다. 질문에 기업명이 포함되었고 '레포트'라는 단어가 없는 경우 반드시 호출해야 합니다.",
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
```
우선 사용자 쿼리 전체를 requests로 보내 적절한 function을 선택하게 한다.  
사용자 쿼리에 기업명과 "레포트"라는 단어가 포함될 경우 특화 기능 함수를 호출하도록 하였고 그 외 경우 일반 쿼리로 구분하였다.  기업명을 탐지하지 않은 경우 사용자 쿼리를 그대로 반환하여 다음 프로세스로 넘기고, 기업명이 있는 경우 해당 텍스트를 추출하여 완전한 기업명인지 검사한다.  
  

<br>


#### 2. 추출한 기업명으로 ticker 매핑 시도

1번 과정에서 "삼성전자"를 추출했다면, 우선 이 기업명 text가 dictionary의 key로 존재하는지 검사한다.  
```python
       if extracted_company_name in self.name_to_ticker:
           print("유사도 검색 없이 변환 성공")
           ticker = self.name_to_ticker[extracted_company_name]
           converted_query = self._replace_company_with_ticker(user_query, extracted_company_name, ticker)

           return {
              "original_query": user_query,
              "converted_query": converted_query,
           }
```
ticker 값과 바로 매칭되는 완전한 기업명이 들어온 경우 바로 치환하고 종료한다. 그렇지 않다면, 해당 기업명을 완전한 기업명으로 바꾸기 위해 LLM을 call 한다.  

<br>

#### 3. 추출한 기업명과 전체 기업명의 유사도 비교
bge-m3 모델을 활용하는 API로 2800여개 기업의 기업명을 임베딩 해두었다(create_embeddings.py).  
사용자 입력에서 추출한 기업명에 해당하는 텍스트를 같은 API로 임베딩하고 cosine 유사도 기반으로 비교를 수행, 유사도가 높은 기업명을 추출한다.  
```python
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

```


이렇게 추출한 기업명 목록과 사용자 쿼리를 LLM에게 전달하여 사용자가 의도한 정확한 기업명을 구한다.  
```python
       # 1. 적절한 기업명으로 변환 필요한 상황. 추출된 기업명으로 임베딩 유사도 검색
       candidates = self.search_similar_companies(extracted_company_name)

       # 2. 상위 후보들 중에서 LLM으로 최종 선택
       candidate_names = [c['company'] for c in candidates[:20]]
       print(candidate_names)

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

       # 4. 기업명 → ticker 변환
       ticker = self.name_to_ticker[selected_company]
```
최종적으로 "삼전 어제 종가 알려줘"와 같은 질문이 "005930.KS 어제 종가 알려줘"로 바뀌어 반환된다.


<br>
<br>
<br>


### 자연어 SQL 변환

사용자의 자연어 질의를 실행 가능한 SQL로 변환하는 과정을 구현했다.
과정은 다음과 같이 진행된다:

#### 1. 프롬프트 설정
- DuckDB의 yfinance 테이블 스키마 정보 포함
- 다양한 예시 쿼리-SQL 페어 제공 (단순 조회, 계산식, 정렬 등)
- SQL 생성 규칙 명시 (날짜 형식, 거래대금 계산 등)

#### 2. 쿼리 변환 프로세스
- 기업명 → 티커 변환이 완료된 쿼리 입력
- HyperCLOVA X를 통한 자연어 → SQL 변환 
- RSI, 볼린저밴드 등 기술적 지표는 "PASS" 처리하여 별도 로직으로 분기

#### 3. 예시 변환
```sql
# 입력: 2025-06-23에 상승한 종목은 몇 개인가?
SELECT Date, COUNT(*) 
FROM yfinance 
WHERE Date = '2025-06-23' AND Close > Open;

# 입력: 2025-01-20에서 KOSPI에서 상승률 높은 종목 5개는?
SELECT Date, Ticker, ((Close - Open) / Open) * 100 AS ChangeRate
FROM yfinance
WHERE Date = '2025-01-20' AND Ticker LIKE '%.KS'
ORDER BY ChangeRate DESC
LIMIT 5;
```

#### 4. 결과 생성
- SQL 실행 결과를 자연어 답변으로 변환
- 데이터프레임 형태의 결과를 사용자 친화적 텍스트로 변환
- Ticker → 기업명 자동 변환으로 가독성 확보


<br>

### 기술적 지표 분석 (조건식 검색)

사용자의 자연어 질의를 파싱하여 다양한 기술적 지표를 계산하고 조건에 맞는 종목을 필터링하는 기능을 제공합니다.

#### 지원하는 기술적 지표

1. **RSI (Relative Strength Index)**
   - 과매수/과매도 구간 판별
   - 예시: "RSI 70 이상인 종목", "RSI 30 이하인 종목"
   - 기본 기간: 14일

2. **이동평균선 크로스**
   - 골든크로스: 단기 이동평균선이 장기 이동평균선을 상향 돌파
   - 데드크로스: 단기 이동평균선이 장기 이동평균선을 하향 돌파
   - 예시: "오늘 골든크로스 발생한 종목", "이번 달 데드크로스 발생 횟수"
   - 기본값: 5일선/20일선

3. **볼린저 밴드**
   - 상단/하단 밴드 돌파 종목 탐지
   - 예시: "볼린저 밴드 하단 터치한 종목"
   - 기본값: 20일 이동평균, 2배 표준편차

4. **거래량 급증**
   - 평균 거래량 대비 급증 종목 탐지
   - 예시: "거래량이 20일 평균 대비 2배 이상 증가한 종목"
   - 기본값: 20일 평균 대비 2배

5. **이동평균선 갭**
   - 현재가와 이동평균선 간의 괴리율 계산
   - 예시: "20일 이동평균선 대비 3% 이상 상승한 종목"
   - 기본값: 20일 이동평균선, 3% 괴리

#### 구현 세부사항

##### 자연어 파싱 및 지표 매핑
```python
# conditional_statement/clova.py
class CLOVAFinancialAgent:
    def parse_query(self, query: str):
        # HyperCLOVA X를 사용해 자연어를 파싱
        # 반환: (날짜/기간, 지표명, 파라미터1, 파라미터2, 파라미터3)
```
지표 계산 함수들
```python
# conditional_statement/main.py

# RSI 계산 및 필터링
def rsi_examination(price_df, date, threshold, period=14, mode="overbought"):
    """RSI가 임계값을 넘는 종목 필터링"""
    
# 이동평균선 크로스 이벤트
def _cross_events(df, short=5, long=20, mode="golden"):
    """골든/데드 크로스 발생 날짜와 종목 반환"""
    
# 볼린저 밴드 터치
def bollinger_touch(df, date, side="lower", period=20, nbdev=2.0):
    """볼린저 밴드 상/하단 돌파 종목 필터링"""
    
# 거래량 급증
def volume_spike(df, date, lookback=20, multiple=2.0):
    """평균 대비 거래량 급증 종목 필터링"""
    
# 이동평균선 갭
def ma_gap(df, date, period=20, gap=0.03, mode="above"):
    """이동평균선 대비 괴리율 조건 충족 종목"""
```
통합 실행 함수
```python
# conditional_statement/function.py
def run_query(user_query: str, api_key: str = None, db_path: str = "cache/yfinance.db"):
    """
    자연어 질의를 받아 해당하는 지표 계산 결과를 반환
    
    Returns:
        - DataFrame: 조건을 만족하는 종목 리스트와 관련 지표값
        - int: 개수를 요청한 경우 (예: "골든크로스 발생 횟수")
    """
```
데이터 처리 특징
- 충분한 과거 데이터 확보
- 지표 계산에 필요한 기간보다 여유있게 데이터 로드
- 주말/공휴일 고려하여 캘린더 일수 계산


데이터 검증
- NA 값 처리 및 데이터 부족 종목 제외
- 거래정지 종목 필터링 (Volume > 0)


정확한 크로스 이벤트 탐지
- 전일 대비 변화 확인으로 정확한 크로스 시점 포착
- 밴드 폭이 너무 좁은 경우 제외 (변동성 부족)

<br>


### 특수 기능 - 기업 키워드 뉴스 분석
실시간 크롤링과 Finbert 모델을 활용한 텍스트 감성 분석으로, 사용자가 원하는 기업에 대한 뉴스 크롤링 및 분석을 실시간으로 진행한다.  

사용자 쿼리에 기업명과 '레포트'라는 단어가 포함되었다면 function calling 목록에 포함된 함수 중 특수 기능을 실행하는 함수를 호출한다.  
사용자 쿼리로 들어온 기업명을 키워드로 네이버 뉴스에 검색하여 최신순으로 뉴스 제목과 요약을 수집하고 이를 Finbert로 분석, 해당 기사의 감성점수를 포함하여 LLM에게 전달한다.  
