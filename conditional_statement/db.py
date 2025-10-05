import duckdb, pandas as pd, datetime as dt

SPEC = {
    # args라는 키워드에서 period를 꺼내되, 없으면 기본값으로 14를 사용한다.
    "RSI":           lambda args: (args.get("period", 14),),
    "DEATH_CROSS":   lambda args: (args.get("long", 50),),
    "GOLDEN_CROSS":  lambda args: (args.get("long", 50),),
    "BOLLINGER":     lambda args: (args.get("period", 20),),
    "VOLUME_SPIKE":  lambda args: (args.get("lookback", 20),),
    "MA_GAP":        lambda args: (args.get("period", 20),),
}

# def load_prices(date: dt.date | None = None,
#                 kind: str | None = None,
#                 db_path="cache/yfinance.db") -> pd.DataFrame:
#     con = duckdb.connect(db_path, read_only=True)
def load_prices(date: dt.date | None = None,
                kind: str | None = None,
                db_path="cache/yfinance.db",
                since: dt.date | None = None, volume_nonzero: bool = False) -> pd.DataFrame:   
    con = duckdb.connect(db_path, read_only=True) 
    if date is None:
        latest_df = con.execute("""
            SELECT MAX(date) AS max_date
              FROM yfinance
        """).fetch_df()
        date = latest_df.loc[0, "max_date"]

    # 들어가는 스펙의 종류에 따라서 달라진다.
    # period = SPEC[kind.upper()]({})[0]
        # ── kind 가 리스트이면 각 지표별 period 중 최대값 사용 ──
    if isinstance(kind, (list, tuple)):
        kinds = [k.upper() for k in kind]
    else:
        kinds = [(kind or "RSI").upper()]
    try:
        periods = [SPEC[k]({})[0] for k in kinds]
    except KeyError as e:
        raise ValueError(f"지원하지 않는 지표: {e.args[0]}")

    # period = max(periods)
    #     # 어떠한 숫자를 준다면 그 숫자를, 없으면 그냥 14를 쓴다. RSI의 경우면
    # start_date = date - dt.timedelta(days=period*2)
    period = max(periods)
    # 요청 구간이 있으면 그 시작일까지는 무조건 포함
    start_date = (since or date) - dt.timedelta(days=period*2)

    # my_df = con.execute(f"""
    #     SELECT *
    #     FROM yfinance
    #     WHERE date BETWEEN DATE '{start_date}' AND DATE '{date}'
    #        AND Volume > 0
    #     ORDER BY date
    # """).fetch_df()
    sql = f"""
        SELECT *
        FROM yfinance
        WHERE date BETWEEN DATE '{start_date}' AND DATE '{date}'
    """
    if volume_nonzero:
        sql += " AND Volume > 0"
    sql += " ORDER BY date"
    my_df = con.execute(sql).fetch_df()
    # my_df["Date"] = pd.to_datetime(my_df["Date"])    # ← 타입 통일
    return my_df.rename(columns=str.title)
