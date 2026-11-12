# -*- coding: utf-8 -*-
"""
감정분류 모델 서빙 (FastAPI, CPU)
=================================
- POST /classify : 문장 -> 감정 + 6종 확률
- GET  /health   : 서버/모델 로드 상태
- GET  /docs     : Swagger UI (자동 생성)

실행:
    pip install -r requirements.txt
    uvicorn serve:app --host 0.0.0.0 --port 8001

연동 구조(1차):
    Electron(앱) -> Backend EC2 -> (이 서버) ML EC2  /classify
    감정 결과는 2단계 라우팅(README 참고)으로 Bedrock LLM 프롬프트 선택에 사용.
"""

from fastapi import FastAPI
from pydantic import BaseModel

from predict import classify

app = FastAPI(title="CarePong Emotion Classifier", version="1.0")


class ChatIn(BaseModel):
    text: str


@app.post("/classify")
def classify_endpoint(body: ChatIn):
    """문장 -> {emotion, confidence, probs(6종)}"""
    return classify(body.text)


@app.get("/health")
def health():
    return {"status": "ok"}
