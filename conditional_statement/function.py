"""
function.py
-----------
자연어 질의를 받아 원하는 지표 결과(DataFrame·int 등)를 반환하는 단일 함수.
기존 코드(main.py, db.py, clova.py)를 그대로 재사용한다.
"""
from __future__ import annotations

from dotenv import load_dotenv
import datetime as dt
import os
import pandas as pd

# ─── 기존 모듈 재사용 ───────────────────────────────────────────
import conditional_statement.main                       as m      # rsi_examination 등 지표 함수들
from conditional_statement.db     import load_prices
from conditional_statement.clova  import CLOVAFinancialAgent
__all__ = ["run_query"]


# ──────────────────────────────────────────────────────────────
def _exec_indicator(kind: str,
                    date_field,
                    p1, p2, p3,
                    prices: pd.DataFrame):
    """
    kind      : 지표명 (대문자)
    date_field: dt.date | (dt.date, dt.date)
    p1/p2/p3  : 파싱 결과(지표별 의미 다름)
    prices    : load_prices 로 얻은 시세 DataFrame
    """

       # kind 가 list/tuple 이면 각 요소를 재귀 호출해 집계
    if isinstance(kind, (list, tuple)):
        sub = {
            k: _exec_indicator(k, date_field, p1, p2, p3, prices)
            for k in kind
        }
        # 모두 int(count)면 합산, DataFrame 이면 concat
        if all(isinstance(v, int) for v in sub.values()):
            print(f"[종류별 count] {sub}")   # ★ 여기 한 줄만 추가
            return sub 

        else:
            # DataFrame 들이면 concat
            return (pd.concat(sub.values(), ignore_index=True)
                      .sort_values(["Date","Ticker"])
                      .reset_index(drop=True))

    # 단일 날짜 / 기간 구분
    if isinstance(date_field, tuple):
        start_date, end_date = date_field
    else:
        start_date = end_date = date_field

    # ─── 각 지표별 실행 분기 ──────────────────────────────────
    if kind == "RSI":
        mode      = p1
        threshold = p2
        period    = p3 or 14
        return m.rsi_examination(
            price_df=prices,
            date=start_date,
            threshold=threshold,
            period=period,
            mode=mode
        )

    elif kind == "GOLDEN_CROSS":
        events = m._cross_events(prices, mode="golden")
        events = events[(events["Date"] >= start_date) &
                        (events["Date"] <= end_date)]
        if p1:                               # 특정 티커만?
            events = events[events["Ticker"] == p1]
        return len(events) if (p2 == "count") else events.reset_index(drop=True)

    elif kind == "DEATH_CROSS":
        events = m._cross_events(prices, mode="death")
        events = events[(events["Date"] >= start_date) &
                        (events["Date"] <= end_date)]
        if p1:
            # 만약에 티커 값이 이런식으로 들어온다고 한다면, 즉 현대백화점의 ticker값이, 존재한다면
            # 이런식으로 null값 대신 p1에 ticker값이 들어올 것이고, ticker에 맞춘 db값이
            # 축소가 되어 들어온다
            events = events[events["Ticker"] == p1]
            # but 그렇지 않은 경우에는, 그냥 모든 코드를 그대로 반환할 수밖에 없게 된다.
        return len(events) if (p2 == "count") else events.reset_index(drop=True)

    elif kind == "BOLLINGER":
        side   = p1 or "lower"
        period = p2 or 20
        nbdev  = p3 or 2.0
        return m.bollinger_touch(prices, start_date, side, period, nbdev)

    elif kind == "VOLUME_SPIKE":
        lookback = p2 or 20
        multiple = p3 or 2.0
        return m.volume_spike(prices, start_date, lookback, multiple)
# ──────────────── MA_GAP : 종가 vs 이동평균 ────────────────
    elif kind == "MA_GAP":
        period = p1 or 20
        gap    = p2 or 0.03
        mode   = (p3 or "above").lower()
        return m.ma_gap(prices, start_date, period, gap, mode)

    else:
        raise ValueError(f"지원하지 않는 지표: {kind}")


# ──────────────────────────────────────────────────────────────
def run_query(user_query: str,
              *,
              api_key: str | None = None,
              db_path: str = "cache/yfinance.db"):
    """
    Parameters
    ----------
    user_query : str
        예) "2025년 7월 22일 RSI 70이상인 종목을 제시해줘"
    api_key    : str | None
        CLOVA Studio API key (생략 시 .env 의 CLOVA_API_KEY 사용)
    db_path    : str
        DuckDB 파일 경로 (기본값 yfinance.db)

    Returns
    -------
    - RSI / Bollinger / Volume Spike 등 : pandas.DataFrame
    - Golden/Death cross count 모드      : int
    - Golden/Death cross list 모드       : pandas.DataFrame
    """
    # 1) 자연어 파싱
    load_dotenv() 
    agent = CLOVAFinancialAgent(api_key or os.getenv("CLOVA_API_KEY"))
    date_field, kind, p1, p2, p3 = agent.parse_query(user_query)

    # 2) 시세 로딩 (마지막 날짜 기준으로 넉넉히 뽑음)
    # end_date = date_field[1] if isinstance(date_field, tuple) else date_field
    # prices   = load_prices(date=end_date, kind=kind, db_path=db_path)
    if isinstance(date_field, tuple):
        start_date, end_date = date_field
    else:
        start_date = end_date = date_field
    # prices = load_prices(
    #     date=end_date, kind=kind, db_path=db_path, since=start_date)
    volume_nonzero = (
        (isinstance(kind, str) and kind == "VOLUME_SPIKE") or
        (isinstance(kind, (list, tuple)) and "VOLUME_SPIKE" in kind)
    )
    prices = load_prices(date=end_date,
                         kind=kind,
                         db_path=db_path,
                         since=start_date,
                         volume_nonzero=volume_nonzero)
    # 3) 지표 계산 / 필터링
    #return _exec_indicator(kind, date_field, p1, p2, p3, prices)
    # 3) 지표 계산 / 필터링
    result = _exec_indicator(kind, date_field, p1, p2, p3, prices)

    # ── dict(int) → DataFrame 변환 ─────────────────────────
    if isinstance(result, dict) and all(isinstance(v, int) for v in result.values()):
        result = pd.DataFrame(
            {"Cross": list(result.keys()), "Count": list(result.values())}
        )
    elif isinstance(result, int):
        # kind 이 리스트가 아닐 때는 문자열 하나가 들어있음
        k = kind if isinstance(kind, str) else ",".join(kind)
        result = pd.DataFrame({"Cross": [k], "Count": [result]})
    return result
