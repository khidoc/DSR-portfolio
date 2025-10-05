import pandas as pd
import duckdb

# 1. CSV 파일 로드
df = pd.read_csv("data/merged_price_data_v2.csv")

# 2. Date 컬럼에서 날짜만 추출 (시간 제거)
df["Date"] = pd.to_datetime(df["Date"]).dt.date

# 3. Volume까지의 컬럼만 유지
keep_cols = ["Date", "Ticker", "Open", "High", "Low", "Close", "Volume"]
df = df[keep_cols]

# 4. DuckDB에 저장
con = duckdb.connect("cache/yfinance.db")
con.execute("CREATE OR REPLACE TABLE yfinance AS SELECT * FROM df")
con.close()

print("✅ DuckDB 저장 완료: yfinance.db / stock_prices")
