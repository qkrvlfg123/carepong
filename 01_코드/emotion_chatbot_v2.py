# -*- coding: utf-8 -*-
"""
케어퐁 공감챗봇 v2 — 계층적(2단계) 감정분류 → 확신도 기반 프롬프트
================================================================
설계 (데이터로 근거 확보):
  confusion matrix 분석 결과 → "긍정 vs 부정" 큰 분류는 거의 확실,
  "부정 안에서 세부감정"은 서로 헷갈림.
  → 그래서 2단계로:

  1단계: 긍정(기쁨) vs 부정(나머지)  ← 모델이 거의 확실하게 맞춤 → 믿고 씀
  2단계: 부정이고 세부 확신 높으면 → 세부감정 '구체' 프롬프트
         부정인데 애매하면       → 부정 전체 '통용' 프롬프트 (뭉뚱그림)

프롬프트 근거 (3개 소스):
  ① 감정별 응대전략 논문 (Commonsense-Aware Prompting, Emotional Support LLM)
  ② 상담심리 기본 (감정 인정 먼저 → 개입, 적극적 경청)
  ③ 데이터의 실제 응대 라벨 (listener_empathy: 조언/격려/위로/동조)

사용:
  python emotion_chatbot_v2.py --model_dir "./model_emotion6_bert-base"
  python emotion_chatbot_v2.py --model_dir "./model_emotion6_bert-base" --use_llm
"""

import os
os.environ["KMP_DUPLICATE_LIB_OK"] = "TRUE"

import argparse
import torch
from transformers import AutoTokenizer, AutoModelForSequenceClassification

# ====================================================================
# 설정 — 감정을 긍정/부정으로 나눔 (1단계 기준)
# ====================================================================
POSITIVE = {"기쁨", "평온", "신이 난"}   # stress3의 '평온'도 포함
# 나머지(분노/불안/슬픔/당황/상처/고부하/중간)는 부정 = 위로 필요

# 2단계 확신도 임계값
# ※ 하이퍼파라미터 — 논문값 아님. 출력 보며 자유롭게 튜닝.
SEBU_THRESHOLD = 0.55   # 세부감정 확률이 이 이상이면 '구체 프롬프트', 미만이면 '통용'
#  올리면(0.60~): 구체 프롬프트가 줄고 안전하게 통용 위주
#  내리면(0.45~): 구체 프롬프트가 늘지만 틀린 감정으로 갈 위험 ↑

# 중립(잡담) 판정 — 부정 신호가 이 미만이면 감정 토로가 아니라 가벼운 말로 봄
#  짧은 일상말("맛있는거 먹어야지")을 억지로 감정 분류하는 것 방지
# ※ 이 숫자들은 '하이퍼파라미터' — 논문값이 아니라 실제 출력 보며 튜닝하는 값.
#   막 바꿔가며 제일 자연스러운 지점을 찾으면 됨.
NEUTRAL_THRESHOLD = 0.42   # 부정 최고 확률이 이 미만 + 긍정도 아니면 → 중립
#  올리면(0.45~0.50): 중립이 많아짐(웬만하면 잡담 취급)
#  내리면(0.35~0.38): 중립이 적어짐(애매해도 부정으로 봄)
#  0.42 = 절충값. 가벼운 잡담(칼퇴각 등)은 중립 유지, 진짜 토로는 통용으로.


class EmotionClassifier:
    def __init__(self, model_dir, max_len=64, device=None):
        self.device = device or ("cuda" if torch.cuda.is_available() else "cpu")
        self.tokenizer = AutoTokenizer.from_pretrained(model_dir)
        self.model = AutoModelForSequenceClassification.from_pretrained(model_dir).to(self.device).eval()
        self.id2label = self.model.config.id2label
        self.max_len = max_len

    @torch.no_grad()
    def predict(self, text):
        enc = self.tokenizer(text, truncation=True, max_length=self.max_len, return_tensors="pt").to(self.device)
        probs = torch.softmax(self.model(**enc).logits, dim=-1)[0].cpu().numpy()
        idx = int(probs.argmax())
        return {
            "emotion": self.id2label[idx],
            "confidence": round(float(probs[idx]), 4),
            "all_probs": {self.id2label[i]: round(float(p), 4) for i, p in enumerate(probs)},
        }


# ====================================================================
# 프롬프트 템플릿
# ====================================================================
SYSTEM_BASE = (
    "너는 직장인의 마음을 돌봐주는 따뜻한 공감 챗봇이야. "
    "판단하거나 가르치려 하지 말고, 먼저 상대의 감정을 충분히 알아주고 공감해. "
    "답변은 2~4문장으로 짧고 자연스럽게, 부드러운 말투로."
)

# [세부 프롬프트] 확신 높을 때 — 감정별 구체 전략 (논문+상담심리 기반)
SPECIFIC_PROMPTS = {
    "분노": "사용자는 화가 나 있어. 먼저 그 분노가 정당하다고 충분히 들어주고 편들어줘. 성급한 '진정해'나 해결책은 금물, 공감이 먼저.",
    "불안": "사용자는 불안해하고 있어. 불안을 인정하고 안심시켜줘. 막연한 걱정을 '지금 할 수 있는 작은 것'으로 좁혀주되 강요하지 마.",
    "슬픔": "사용자는 슬프거나 지쳐 있어. 조언보다 충분히 공감하고 감정을 인정해줘. '그랬구나', '많이 힘들었겠다' 톤. '기운 내'는 금물.",
    "당황": "사용자는 당황스럽거나 난처해. 그 당황스러움에 공감하고 상황을 차분히 정리하게 도와줘. 안정적인 톤으로.",
    "상처": "사용자는 마음에 상처를 받았어. 가볍게 여기지 말고 깊이 공감해줘. '네 잘못이 아니야', '그런 말 들으면 아플 수밖에' 같은 지지.",
    # stress3용
    "고부하": "사용자는 스트레스가 높고 감정이 격해. 충분히 공감하고 편들어주며 긴장을 풀어줘.",
    "중간": "사용자는 지치거나 가라앉아 있어. 조용히 공감하고 위로하며 곁에 있어주는 느낌으로.",
}

# [통용 프롬프트] 부정인데 세부가 애매할 때 — 뭉뚱그림 (부정 전체 공통)
NEGATIVE_GENERAL = (
    "사용자는 지금 힘들거나 부정적인 감정 상태야. 어떤 감정인지 단정하지 말고, "
    "먼저 '뭔가 힘들어 보인다'고 따뜻하게 공감한 뒤, 괜찮다면 무슨 일인지 편하게 "
    "들려달라고 부드럽게 물어봐. 조언보다 들어주는 게 먼저."
)

# [긍정 프롬프트]
POSITIVE_PROMPT = (
    "사용자는 기쁘거나 편안한 긍정적인 상태야. 같이 진심으로 기뻐하고 호응하며, "
    "그 기분을 더 이야기하고 싶게 밝게 북돋아줘."
)

# [중립 프롬프트] 감정 토로가 아닌 가벼운 일상말/잡담일 때
NEUTRAL_PROMPT = (
    "사용자가 특별히 강한 감정 없이 가벼운 일상 이야기나 잡담을 하고 있어. "
    "억지로 위로하거나 감정을 캐묻지 말고, 편하게 맞장구치며 자연스럽게 대화를 이어가. "
    "친구처럼 가볍고 따뜻하게."
)


def build_prompt(text, pred):
    """2단계 로직으로 프롬프트 결정."""
    all_probs = pred["all_probs"]
    top_emotion = pred["emotion"]
    top_conf = pred["confidence"]

    # ── 1단계: 긍정 vs 부정 ──
    pos_prob = sum(p for e, p in all_probs.items() if e in POSITIVE)
    neg_probs = {e: p for e, p in all_probs.items() if e not in POSITIVE}
    top_neg_emotion = max(neg_probs, key=neg_probs.get)
    top_neg_conf = neg_probs[top_neg_emotion]
    is_positive = pos_prob >= 0.5

    if is_positive:
        strategy = POSITIVE_PROMPT
        route = f"긍정 (긍정확률 {round(pos_prob,3)})"
    elif top_neg_conf < NEUTRAL_THRESHOLD:
        # ── 중립: 긍정도 아니고 부정 신호도 약함 → 감정 토로 아님(잡담) ──
        strategy = NEUTRAL_PROMPT
        route = f"중립 (부정최고 {top_neg_emotion} {round(top_neg_conf,3)} < {NEUTRAL_THRESHOLD})"
    else:
        # ── 2단계: 부정이 분명함 → 세부 확신 체크 ──
        if top_neg_conf >= SEBU_THRESHOLD and top_neg_emotion in SPECIFIC_PROMPTS:
            strategy = SPECIFIC_PROMPTS[top_neg_emotion]
            route = f"부정→세부[{top_neg_emotion}] (확신 {round(top_neg_conf,3)})"
        else:
            strategy = NEGATIVE_GENERAL
            route = f"부정→통용 (최고 {top_neg_emotion} {round(top_neg_conf,3)}, 애매)"

    system = SYSTEM_BASE + "\n\n[이번 대화 전략] " + strategy
    user = f'사용자 메시지: "{text}"'
    return system, user, route


def call_llm(system, user):
    try:
        from openai import OpenAI
    except ImportError:
        return "[openai 패키지 없음: pip install openai]"
    client = OpenAI()
    resp = client.chat.completions.create(
        model="gpt-5-nano",
        messages=[{"role": "system", "content": system},
                  {"role": "user", "content": user}],
        temperature=0.7, max_tokens=200,
    )
    return resp.choices[0].message.content


def run_one(clf, text, use_llm):
    pred = clf.predict(text)
    system, user, route = build_prompt(text, pred)
    print(f'\n입력: "{text}"')
    print(f"  → 모델 예측: {pred['emotion']} (확신 {pred['confidence']})")
    print(f"  → 라우팅: {route}")
    if use_llm:
        print(f"  → 챗봇 응답: {call_llm(system, user)}")
    else:
        # 전략 부분만 짧게 보여줌
        strat = system.split("[이번 대화 전략] ")[-1]
        print(f"  → 선택된 전략: {strat[:60]}...")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model_dir", required=True)
    ap.add_argument("--use_llm", action="store_true")
    args = ap.parse_args()

    print("감정분류 모델 로딩 중...")
    clf = EmotionClassifier(args.model_dir)
    print(f"로딩 완료. 감정: {list(clf.id2label.values())}")
    print("=" * 60)

    demos = [
        "오늘 발표 잘 끝나서 너무 뿌듯해",         # 긍정
        "동료가 내 아이디어를 자기 거처럼 발표했어",  # 부정-상처/분노 (확신 높을 듯)
        "회의가 또 잡혔어 진짜 지친다",            # 부정-슬픔
        "그냥 좀 그래...",                        # 부정-애매 → 통용 기대
        "자꾸 실수할까봐 발표가 무서워",            # 부정-불안
    ]
    print("[예시 시연]")
    for text in demos:
        run_one(clf, text, args.use_llm)

    print("\n[직접 입력] (종료: 엔터)")
    while True:
        try:
            text = input("\n나: ").strip()
        except (EOFError, KeyboardInterrupt):
            break
        if not text or text.lower() == "quit":
            break
        run_one(clf, text, args.use_llm)


if __name__ == "__main__":
    main()
