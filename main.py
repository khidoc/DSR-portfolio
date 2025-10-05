from fastapi import FastAPI, Query, Header
from test import get_answer

app = FastAPI()

@app.get("/")
def hello():
    return {"message", "hello phython"}

@app.get("/query")
def query(question: str = Query(...), 
          API_KEY: str = Header(..., alias="Authorization"), 
          request_id: str = Header(None, alias="X-NCP-CLOVASTUDIO-REQUEST-ID")):
    
    final_answer = get_answer(question, API_KEY, request_id)
    return {"answer": final_answer}