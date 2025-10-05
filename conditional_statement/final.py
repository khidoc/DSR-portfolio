# 다른 스크립트 또는 노트북
from function import run_query

q = "2024년 7월 22일 RSI 70이상인 종목을 제시해줘"
result = run_query(q)        # pandas.DataFrame 반환
print(result)
