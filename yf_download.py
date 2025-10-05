import yfinance as yf
import pandas as pd
import time
import os
import json

# chunk 쪼개서 전 종목 데이터 저장하는 스크립트

def chunk_list(lst, size):
    for i in range(0, len(lst), size):
        yield lst[i:i + size]
        

if __name__ == '__main__':
    with open("data/name_to_ticker.json", mode="r", encoding="utf-8") as f:
        ticker_map = json.load(f)
        
    tickers = list(ticker_map.values())
    
    total_df = []
    
    cnt = 0
    for ticker in tickers:
        try:
            df = yf.Ticker(ticker).history(start='2023-10-01', actions=True, auto_adjust=True)
            df = df.reset_index()
            df['Ticker'] = ticker
            total_df.append(df)
            cnt += 1
        except Exception as e:
            print(f"ERROR {e}")
        
        if cnt == 50:
            time.sleep(2)
            cnt = 0
            
    merged_df = pd.concat(total_df, ignore_index=True)
    
    # 컬럼 순서 정리
    cols = ["Date", "Ticker"] + [c for c in merged_df.columns if c not in ["Date", "Ticker"]]
    merged_df = merged_df[cols]

    # 저장 또는 확인
    merged_df.to_csv("data/merged_price_data_v2.csv", index=False)
    print("저장 완료: merged_price_data_v2.csv")
                
        
    