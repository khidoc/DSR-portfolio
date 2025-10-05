import duckdb
from dotenv import load_dotenv
import os
import yfinance as yf
from pprint import pprint
import pandas as pd
import json

# DuckDB 접근 관련 함수

def get_data_from_db(sql: str) -> pd.DataFrame:
    try:
        db_path = "cache/yfinance.db"
        con = duckdb.connect(database=db_path, read_only=True)
        df = con.execute(sql).fetchdf()
        return df, None
    except duckdb.Error as e:
        return None, e

if __name__ == '__main__':
    db_path = "cache/yfinance.db"
    con = duckdb.connect(database=db_path, read_only=True)
    print(con.execute("SELECT * FROM yfinance limit 10").fetchdf())




