# -*- coding: utf-8 -*-
"""
감정 분류 추론 함수 — 학습된 모델을 불러와 "문장 → 감정" 반환.
CPU에서도 가볍게 동작. 백엔드/서빙 쪽에서 이 함수를 import 해서 쓰면 됨.

사용 예:
    from predict import EmotionClassifier
    clf = EmotionClassifier("./model_emotion6_KcELECTRA-base-v2022_merged_s42")
    print(clf.predict("회의가 또 잡혔어 진짜 지친다"))
    # → {'emotion': '슬픔', 'confidence': 0.2801,
    #    'all_probs': {'분노': 0.1223, '기쁨': 0.0663, '불안': 0.168, '슬픔': 0.2801, '당황': 0.1993, '상처': 0.1639}}
"""
import torch
from transformers import AutoTokenizer, AutoModelForSequenceClassification

class EmotionClassifier:
    def __init__(self, model_dir="./model_emotion6_KcELECTRA-base-v2022_merged_s42", device=None):
        self.device = device or ("cuda" if torch.cuda.is_available() else "cpu")
        self.tokenizer = AutoTokenizer.from_pretrained(model_dir)
        self.model = AutoModelForSequenceClassification.from_pretrained(model_dir).to(self.device).eval()
        self.id2label = self.model.config.id2label

    @torch.no_grad()
    def predict(self, text, max_len=64):
        enc = self.tokenizer(text, truncation=True, max_length=max_len, return_tensors="pt").to(self.device)
        logits = self.model(**enc).logits
        probs = torch.softmax(logits, dim=-1)[0].cpu().numpy()
        idx = int(probs.argmax())
        return {
            "emotion": self.id2label[idx],
            "confidence": round(float(probs[idx]), 4),
            "all_probs": {self.id2label[i]: round(float(p), 4) for i, p in enumerate(probs)},
        }

if __name__ == "__main__":
    clf = EmotionClassifier()
    for s in ["회의가 또 잡혔어 진짜 지친다", "오늘 칭찬받아서 너무 기뻐", "자꾸 실수할까봐 불안해"]:
        print(s, "→", clf.predict(s))
