# -*- coding: utf-8 -*-
"""
KcELECTRA 감정분류 추론 (참고용)
================================
- 입력: 한국어 문장 1개
- 출력: 최상위 감정 + 6종 감정별 확률
- CPU에서 동작(별도 GPU 불필요). 모델은 '폴더' 형태(.pkl 아님).

쓰는 법:
    from predict import classify
    classify("오늘 상사한테 깨져서 너무 속상해")
    # -> {"emotion": "슬픔", "confidence": 0.6274,
    #     "probs": {"분노": 0.1538, "기쁨": 0.0018, "불안": 0.0396,
    #               "슬픔": 0.6274, "당황": 0.0358, "상처": 0.1415}}

모델 폴더(MODEL_DIR) 안에 있어야 하는 파일:
    config.json, model.safetensors(또는 pytorch_model.bin),
    tokenizer.json / vocab.txt / tokenizer_config.json / special_tokens_map.json
  (감정 라벨 순서는 config.json의 id2label에 들어 있음 — 따로 안 넘겨도 됨)
"""

import os
import torch
import torch.nn.functional as F
from transformers import AutoTokenizer, AutoModelForSequenceClassification

# 모델 폴더 경로.
#  - 환경변수 MODEL_DIR이 있으면 그 값을 사용(배포 스크립트 deploy.sh가 export 함).
#  - 없으면 기본값 "./emotion_model" 사용.
# → 따라서 코드를 고칠 필요 없이, 실행 환경에서 MODEL_DIR만 지정하면 됩니다.
MODEL_DIR = os.environ.get("MODEL_DIR", "./emotion_model")
MAX_LEN = 128  # 학습 때와 동일하게 유지

_tokenizer = AutoTokenizer.from_pretrained(MODEL_DIR)
_model = AutoModelForSequenceClassification.from_pretrained(MODEL_DIR)
_model.eval()

# 감정 라벨 매핑의 실제 기준은 config.json의 id2label 입니다.
# (현재 모델 기준: {0: "분노", 1: "기쁨", 2: "불안", 3: "슬픔", 4: "당황", 5: "상처"})
# 코드가 config.json에서 직접 읽으므로 순서를 손으로 다시 적지 마세요.
_id2label = _model.config.id2label


@torch.no_grad()
def classify(text: str) -> dict:
    """문장 하나를 받아 감정 + 6종 확률을 돌려줌."""
    if not text or not text.strip():
        return {"emotion": None, "confidence": 0.0, "probs": {}}
    enc = _tokenizer(
        text, truncation=True, max_length=MAX_LEN, return_tensors="pt"
    )
    logits = _model(**enc).logits
    probs = F.softmax(logits, dim=-1)[0]
    top = int(probs.argmax())
    return {
        "emotion": _id2label[top],
        "confidence": round(float(probs[top]), 4),
        "probs": {_id2label[i]: round(float(probs[i]), 4) for i in range(len(_id2label))},
    }


if __name__ == "__main__":
    for t in ["오늘 승진했어 너무 기뻐", "상사한테 깨져서 속상해", "회의가 또 잡혀서 막막해"]:
        print(t, "->", classify(t))
