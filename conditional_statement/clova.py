import uuid, json, re, requests, datetime as dt
import os
from dotenv import load_dotenv

load_dotenv()
# 브랜치 테스트

class CLOVAFinancialAgent:

    # SYS_MSG = (
    #     "You are a parser that converts a user's Korean request about "
    #     "technical indicators into a JSON with keys:\n"
    #     "date (YYYY-MM-DD), kind, param1, param2, param3.\n"
    #     "kind must be one of ['RSI','BOLLINGER','GOLDEN_CROSS',"
    #     "'DEATH_CROSS','VOLUME_SPIKE'].\n"
    #     "For RSI use param1='overbought' or 'oversold', param2=threshold, "
    #     "param3=period (omit if default 14).\n"
    #     "If some value is not mentioned, output null.\n"
    #     "Return ONLY the JSON string without explanation."
    # )
    SYS_MSG = (
    "You are a parser that converts a user's Korean request about "
    "technical indicators into a JSON with keys:\n"
    "date  · kind · param1 · param2 · param3\n\n"
    "• date: 한 날짜면 \"YYYY-MM-DD\"\n"
    "        구간이면 [\"YYYY-MM-DD\",\"YYYY-MM-DD\"]\n"
    "• kind: ['RSI','BOLLINGER','GOLDEN_CROSS','DEATH_CROSS','VOLUME_SPIKE','MA_GAP']\n"
    "        다만 사용자는 이 중 'GOLDEN_CROSS','DEATH_CROSS'의 경우 **하나 또는 여러 개**를 요청할 수 있다. 여러 개일 때는 ['GOLDEN_CROSS','DEATH_CROSS'] 처럼 **배열**로 반환한다."
    "모르거나 언급되지 않은 값은 null.\n"
    "반드시 JSON 문자열만 반환."
    "1) RSI                      → param1='overbought'|'oversold', param2=threshold(임계값, 수치:0-100 사이), param3=period(생략=14)\n\n"
    "2) VOLUME_SPIKE  (거래량 급증) → param2 = lookback 일수 (미입력 시 20), param3 = multiple (배수, **소수**)\n"
    "        • 사용자가 \'500%\' 또는 \'5배\'라고 말하면 5.0 으로 변환한다.\n"
    "        • \'200%\' → 2.0, \'2배\' → 2.0, \'3\'(소수·정수) 그대로 3.0.\n\n   "
    "3) MA_GAP  (종가 vs 이동평균)   → param1 = period (미입력 시 20), param2 = gap  (소수: 사용자가 \'3%\'라고 쓰면 0.03 으로 변환.)\n"
    "        param3 = 'above' | 'below' (미입력 시 above)\n\n"

    "4) GOLDEN/DEATH_CROSS   → param1='특정 티커'(예시: 031860.KQ, 없으면 null), param2='count' | 'list' (param2='count' | 'list'(생략시 list), param3 = null \n\n"
    "5) BOLLINGER            → param1 = 'upper' | 'lower' (미입력 시 lower), param2 = period  (미입력 시 20), param3 = nbdev (미입력 시 2.0)\n\n"

    "▶ 반환 형식\n"
    "   반드시 **설명 없이** 아래 예시처럼 JSON 문자열만 출력한다.\n\n"
    "▶ 예시\n"
    "  • \"2024‑08‑02에 거래량이 20일 평균 대비 500% 이상 급증한 종목 알려줘\"\n"
    "    → {\"date\":\"2024-08-02\",\"kind\":\"VOLUME_SPIKE\","
    "\"param1\":null,\"param2\":20,\"param3\":5}\n"
    "  • \"7월 30일 종가가 5일선보다 3% 아래인 종목 보여줘\"\n"
    "    → {\"date\":\"2025-07-30\",\"kind\":\"MA_GAP\","
    "\"param1\":5,\"param2\":0.03,\"param3\":\"below\"}\n"
    "  • \"지난주 골든크로스 발생 종목 개수는?\"\n"
    "    → {\"date\":[\"2025-07-21\",\"2025-07-27\"],"
    "\"kind\":\"GOLDEN_CROSS\",\"param1\":null,\"param2\":\"count\",\"param3\":null}\n"
    "• '데드크로스 또는 골든크로스가 몇 번?→ {'date':['2025‑07‑21','2025‑07‑27'], 'kind:['GOLDEN_CROSS' ,'DEATH_CROSS'],'param1':티커 값(권장) or null(권장하진 않음),'param2':'count','param3:null}\n"
    )

    def __init__(self, api_key,
        host: str = "https://clovastudio.stream.ntruss.com",
        model_id: str = "HCX-005",
        request_id: str | None = None):

        self.host   = host.rstrip("/")
        self.model  = model_id
        self.api_key = api_key or os.getenv("API_KEY")
        self.request_id = request_id or str(uuid.uuid4())

    def _post(self, url: str, payload: dict) -> dict:
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "X-NCP-CLOVASTUDIO-REQUEST-ID": self.request_id,
            "Content-Type": "application/json; charset=utf-8"
        }
        resp = requests.post(url, headers=headers, json=payload, timeout=30)
        resp.raise_for_status()
        # 만약, 문제 없이 반환이 된다면, 다음과 같이 resp.json()을 return 한다.
        return resp.json()
        # 성공 시 resp.json()으로 파싱한 응답 본문을 파이썬 딕셔너리 형태로
        # 반환한다.

    def parse_query(self, user_text: str) -> list:
        body = {
            "messages": [
                {"role": "system", "content": self.SYS_MSG},
                {"role": "user",   "content": user_text}
            ],
            "temperature": 0.2,
            "maxTokens":   256
        }

        # ↓ 디버그: 보내는 요청 본문 찍기
        print("🟢 REQUEST BODY:")
        print(json.dumps(body, ensure_ascii=False, indent=2))

        url  = f"{self.host}/testapp/v3/chat-completions/{self.model}"
        resp = self._post(url, body)

        # ↓ 디버그: 받은 원문 응답 찍기
        print("🟢 RAW RESPONSE:")
        print(json.dumps(resp, ensure_ascii=False, indent=2))

        # 응답 스키마 분기
        if "choices" in resp:
            raw = resp["choices"][0]["message"]["content"]
        else:
            raw = resp["result"]["message"]["content"]

        # ↓ 디버그: 파싱 전 콘텐츠
        print("🟢 RESPONSE CONTENT:")
        print(raw)
        m = re.search(r'\{.*\}', raw, re.S)
        if not m:
            raise ValueError(f"No JSON block found in response:\n{raw}")
        json_block = m.group(0)

        # 2) JSON 파싱
        data = json.loads(json_block)

                #         # 3) date 변환 (YYYY-MM-DD → datetime.date)
        #         if data.get("date"):
        #             y, mo, d = map(int, data["date"].split("-"))
        #             date = dt.date(y, mo, d)
        #         else:
        #             date = dt.date.today()
        # +        ##
        # 3) date 변환
        ##
        # --- 날짜 파싱 -------------------------------------------------
        raw_date = data.get("date")
        if not raw_date:                            # Null → 오늘
            date = dt.date.today()

        elif isinstance(raw_date, str):            # "YYYY-MM-DD"
            y, m, d = map(int, raw_date.split("-"))
            date = dt.date(y, m, d)

        elif isinstance(raw_date, list):
            if len(raw_date) == 2:                 # [시작,끝]
                y1,m1,d1 = map(int, raw_date[0].split("-"))
                y2,m2,d2 = map(int, raw_date[1].split("-"))
                date = (dt.date(y1,m1,d1), dt.date(y2,m2,d2))
            elif len(raw_date) == 1:               # ["YYYY-MM-DD"]
                y, m, d = map(int, raw_date[0].split("-"))
                date = dt.date(y, m, d)
            else:
                raise ValueError("date list must have 1 or 2 items")

        else:
            raise TypeError("Unexpected date format")

        # --- kind 파싱 -------------------------------------------------
        raw_kind = data.get("kind", "")
        # param1 이 '000000.KS' 형식이면 회사명 -> 티커 변환이 이미 끝난 케이스
        param1   = data.get("param1")
        if isinstance(param1, str) and re.match(r"^\d{6}\.[A-Z]{2}$", param1):
            ticker = param1
        else:
            ticker = None
        # 종목을 지정할 수 있는 경우, 종목 티커와 함께 param1은 null값이 아니라 특정한 것이 들어가게 된다
        # 반면, 그렇지 않은 경우, ticker, 즉 p1값이 그대로 null값이 들어가고, 이로 인해 전체를 다 본다는 
        # 의사를 전달하게 된다.
        if isinstance(raw_kind, str):
            kind = raw_kind.upper()
        elif isinstance(raw_kind, list):
            kind = [k.upper() for k in raw_kind]
        else:
            kind = None

        # --- 결과 반환 ---------------------------------------------------
        return [
            date,
            kind,
            ticker or param1,
            data.get("param2"),
            data.get("param3")
        ]