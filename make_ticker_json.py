# 전체 주식정보 csv 참고해서, 한글 종목이름 - Ticker 값 매핑 json 만드는 스크립트

import pandas as pd
import json

# 1. CSV 파일 불러오기
df = pd.read_csv("data/ticker_table.csv", encoding="utf-8")  # 인코딩은 상황에 따라 cp949일 수도 있음

# 2. 종목코드 zero-padding
df["단축코드"] = df["단축코드"].astype(str).str.zfill(6)

# 3. 시장 접미사 붙이기 (.KS for KOSPI, .KQ for KOSDAQ)
def market_to_suffix(market):
    if "KOSPI" in market:
        return "KS"
    else:
        return "KQ"

df["yfinance_ticker"] = df.apply(
    lambda row: f'{row["단축코드"]}.{market_to_suffix(row["시장구분"])}',
    axis=1
)

# 4. 종목약명 → yfinance 티커 매핑 생성
alias_to_ticker = dict(zip(df["한글 종목약명"], df["yfinance_ticker"]))

# 5. JSON 파일로 저장
with open("data/name_to_ticker.json", "w", encoding="utf-8") as f:
    json.dump(alias_to_ticker, f, ensure_ascii=False, indent=2)