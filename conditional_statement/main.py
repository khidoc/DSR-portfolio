import uuid, json, pandas as pd
from conditional_statement.db import load_prices
import datetime as dt
from typing import Tuple
from conditional_statement.clova import CLOVAFinancialAgent
from dotenv import load_dotenv
import os
import pandas_ta as ta

def ma_gap(
    df: pd.DataFrame,
    date: dt.date,
    period: int = 20,
    gap: float = 0.03,       
    mode: str = "above"         
    ) -> pd.DataFrame:
    df = df.copy()
    df["Date"] = pd.to_datetime(df["Date"]).dt.date
    ma_col = f"MA_{period}"
    df = add_ma(df, period, ma_col)
    if mode == "above":
        mask = (df["Date"] == date) & (df["Close"] >= (1 + gap) * df[ma_col])
    else:  # below
        mask = (df["Date"] == date) & (df["Close"] <= (1 - gap) * df[ma_col])
    return (df.loc[mask, ["Ticker", "Close", ma_col]]
              .sort_values("Close", ascending=False)
              .reset_index(drop=True))



def add_rsi(price_df: pd.DataFrame, period: int = 14) -> pd.DataFrame:
    out = price_df.copy()
    out["RSI"] = (
        out.groupby("Ticker")["Close"]
           .transform(lambda s: ta.rsi(s, length=period))
    )
    return out

def rsi_examination(
    price_df : pd.DataFrame,
    date     : dt.date | None,
    threshold: float,
    period   : int = 14,
    mode     : str = "overbought",          # "overbought" or "oversold"
) -> pd.DataFrame:
    """
    지정일(date)에 RSI가 임계값(threshold)을 넘어서는(또는 밑도는)
    종목을 필터링하여 Symbol, RSI 만 반환.
    """
    df   = add_rsi(price_df, period)
    print(df.tail(10))
    date = date or df["Date"].max()
    df["Date"] = pd.to_datetime(df["Date"])       # ★ 타입 통일
    date_ts = pd.Timestamp(date or df["Date"].max())

    mode = mode.lower()
    if mode == "overbought":
        print(1111111111111)
        cond = (df["Date"] == date_ts) & (df["RSI"] >= threshold)
    elif mode == "oversold":
        print(2222222222222)
        cond = (df["Date"] == date_ts) & (df["RSI"] <= threshold)
    else:
        raise ValueError("mode must be 'overbought' or 'oversold'")
    out = (df.loc[cond, ["Ticker", "RSI"]]
             .sort_values("RSI", ascending=False)
             .reset_index(drop=True))
    return out

def add_ma(df, win, col):
    out = df.copy()
    out[col] = (
        out.groupby("Ticker")["Close"]
           .transform(lambda s: s.rolling(win, min_periods=win).mean())
    )
    return out

def _cross_events(df: pd.DataFrame, short=5, long=20, mode="golden"):
    """골든/데드 크로스 발생 (날짜·티커) 목록 반환"""
    df = df.copy()
    df["Date"] = pd.to_datetime(df["Date"]).dt.date
    df = add_ma(df, short, "MA_S")
    df = add_ma(df, long,  "MA_L")
    g = df.groupby("Ticker")
    df["MA_S_prev"] = g["MA_S"].shift(1)
    df["MA_L_prev"] = g["MA_L"].shift(1)

    if mode == "golden":
        mask = (df["MA_S"] > df["MA_L"]) & (df["MA_S_prev"] <= df["MA_L_prev"])
    else:  # death
        mask = (df["MA_S"] < df["MA_L"]) & (df["MA_S_prev"] >= df["MA_L_prev"])

    return df.loc[mask, ["Date","Ticker"]]

def count_or_list(events: pd.DataFrame, want: str):
    """param2='count' 시 개수, 아니면 DataFrame 그대로"""
    return len(events) if want == "count" else events

def golden_cross(df, date, short=5, long=20):
    df = df.copy()
    df["Date"] = pd.to_datetime(df["Date"]).dt.date   # ← 통일
    df = add_ma(df, short, "MA_S")
    df = add_ma(df, long,  "MA_L")
    g  = df.groupby("Ticker")
    df["MA_S_prev"] = g["MA_S"].shift(1)
    df["MA_L_prev"] = g["MA_L"].shift(1)
    mask = (df["MA_S"] > df["MA_L"]) & (df["MA_S_prev"] <= df["MA_L_prev"]) \
           & (df["Date"] == date)
    print(df.tail())
    return df.loc[mask, "Ticker"].tolist()

def death_cross(df, date, short=5, long=20):
    df = df.copy()
    df["Date"] = pd.to_datetime(df["Date"]).dt.date   # ← 통일
    df = add_ma(df, short, "MA_S")
    df = add_ma(df, long,  "MA_L")
    g  = df.groupby("Ticker")
    df["MA_S_prev"] = g["MA_S"].shift(1)
    df["MA_L_prev"] = g["MA_L"].shift(1)
    mask = (df["MA_S"] < df["MA_L"]) & (df["MA_S_prev"] >= df["MA_L_prev"]) \
           & (df["Date"] == date)
    print(df.tail())
    return df.loc[mask, "Ticker"].tolist()

# def add_bbands(df, period=20, nbdev=2.0):
#     out = df.copy()
#     def _bb(s):
#         bb = ta.bbands(
#             s,
#             length=period,
#             std=nbdev
#         )
#             # 데이터 길이가 period 미만이면 pandas_ta 가 None 반환
#         if bb is None:
#         # 모두 NA 로 채운 더미 DataFrame 생성 (행 길이 = 원본 시리즈 길이)
#             nan_df = pd.DataFrame(
#                 {
#                     "BB_up":  [pd.NA] * len(s),
#                     "BB_mid": [pd.NA] * len(s),
#                     "BB_low": [pd.NA] * len(s),
#                 },
#                 index=s.index,
#             )
#             return nan_df
#         # 이러한 경우가 아니라면....
#         return bb[["BBU_{}_{}".format(period, nbdev),
#                    "BBM_{}_{}".format(period, nbdev),
#                    "BBL_{}_{}".format(period, nbdev)]
#                ].rename(columns={
#                     f"BBU_{period}_{nbdev}": "BB_up",
#                     f"BBM_{period}_{nbdev}": "BB_mid",
#                     f"BBL_{period}_{nbdev}": "BB_low"
#                })
#     bb = out.groupby("Ticker")["Close"].apply(_bb).reset_index(level=0, drop=True)
#     out[["BB_up","BB_mid","BB_low"]] = bb
#     return out


def add_vol_sma(df, win, col):
    out = df.copy()
    out[col] = (
        out.groupby("Ticker")["Volume"]
           .transform(lambda s: s.rolling(win, min_periods=win).mean())
    )
    return out

# def bollinger_touch(
#     df, date: dt.date, side="lower", period=20, nbdev=2.0
#     ):
#     df = add_bbands(df, period, nbdev)
#     df["Date"] = pd.to_datetime(df["Date"]).dt.date
#     if side == "upper":
#         mask = (df["Date"] == date) & (df["Close"] >= df["BB_up"])
#     else:                  # lower
#         mask = (df["Date"] == date) & (df["Close"] <= df["BB_low"])

#     cols = ["Ticker","Close","BB_up","BB_mid","BB_low"]
#     return df.loc[mask, cols].sort_values("Close", ascending=False).reset_index(drop=True)

def add_bbands(df: pd.DataFrame, period: int = 20, nbdev: float = 2.0) -> pd.DataFrame:
    out = df.copy()

    def _bb(s):                                     # s: 한 종목의 Close 시계열
        bb = ta.bbands(s, length=period, std=nbdev)  # pandas_ta 반환값
        if bb is None:                              # period 미만이면 None
            return pd.DataFrame(index=s.index,      # → 모두 NA 로 채움
                                 columns=["BB_up", "BB_mid", "BB_low"])

        return (
            bb.rename(columns={
                f"BBU_{period}_{nbdev}": "BB_up",
                f"BBM_{period}_{nbdev}": "BB_mid",
                f"BBL_{period}_{nbdev}": "BB_low"
            })[["BB_up", "BB_mid", "BB_low"]]
        )

    out[["BB_up", "BB_mid", "BB_low"]] = (
        out.groupby("Ticker")["Close"]
           .apply(_bb)
           .reset_index(level=0, drop=True)
    )
    return out

def bollinger_touch(
    df: pd.DataFrame,
    date: dt.date,
    side: str = "lower",             # 'upper'│'lower'
    period: int = 20,
    nbdev: float = 2.0,
    min_width: float = 0.005         # 밴드 폭 최소 0.5 %
) -> pd.DataFrame:
    """
    지정일에 처음으로 Bollinger Band 상단·하단을 돌파한 종목만 반환
    * side='lower' → Close가 하단 밴드 미만 & 전일은 밴드 안
    * side='upper' → Close가 상단 밴드 초과 & 전일은 밴드 안
    """
    df = add_bbands(df, period, nbdev).copy()
    df.sort_values(["Ticker", "Date"], inplace=True)
    df["Date"] = pd.to_datetime(df["Date"]).dt.date

    # ── 밴드 폭이 너무 좁은(표준편차≈0) 종목 제거 ─────────────────────
    band_width = (df["BB_up"] - df["BB_low"]) / df["BB_mid"]
    df = df[band_width >= min_width]

    # ── 전일 데이터 준비 ────────────────────────────────────────────
    g = df.groupby("Ticker")
    df["Close_prev"]  = g["Close"].shift(1)
    df["BB_up_prev"]  = g["BB_up"].shift(1)
    df["BB_low_prev"] = g["BB_low"].shift(1)

    if side == "upper":
        mask = (
            (df["Date"] == date) &
            (df["Close"] >  df["BB_up"]) &
            (df["Close_prev"] <= df["BB_up_prev"])
        )
    else:                                 # lower
        mask = (
            (df["Date"] == date) &
            (df["Close"] <  df["BB_low"]) &
            (df["Close_prev"] >= df["BB_low_prev"])
        )

    cols = ["Ticker", "Close", "BB_up", "BB_mid", "BB_low"]
    return (df.loc[mask, cols]
              .sort_values("Close", ascending=False)
              .reset_index(drop=True))



def volume_spike(
    df, date: dt.date, lookback=20, multiple=2.0
    ):

    sma_col = f"VOL_{lookback}_SMA"
    df = add_vol_sma(df, lookback, sma_col)
    df["Date"] = pd.to_datetime(df["Date"]).dt.date
    mask = (df["Date"] == date) & (df["Volume"] >= multiple * df[sma_col])

    cols = ["Ticker","Volume",sma_col]
    return df.loc[mask, cols].sort_values("Volume", ascending=False).reset_index(drop=True)
