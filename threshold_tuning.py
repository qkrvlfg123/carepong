# -*- coding: utf-8 -*-
"""
라우팅 임계값(중립컷 / 세부컷) 산출 — 검증셋 예측으로 '데이터 기반' 결정
======================================================================
목적: 라우팅의 0.42 / 0.55 를 "그냥 정한 값"이 아니라
      검증셋에서 지표(정밀도 / 정확도)로 뽑은 값으로 바꾸기.

입력 CSV (검증셋 샘플 1행 = 1개):
  - true           : 실제 감정 라벨 (문자열; 예 "불안")
  - 감정별 확률 6개 : 기쁨, 당황, 분노, 불안, 상처, 슬픔  (softmax 확률, 합≈1, 컬럼 순서 무관)
  (컬럼명이 다르면 아래 EMOTIONS 만 맞춰 주세요)

실행:
  python threshold_tuning.py --pred valid_predictions.csv --true-col true

예측 CSV가 없으면 — 학습 때 쓰던 환경에서 검증셋에 대해 아래처럼 한 번 저장:
  import pandas as pd, torch, torch.nn.functional as F
  rows = []
  for text, label in valid_samples:              # 검증셋 (세션 단위로 분리된 것)
      enc = tokenizer(text, truncation=True, max_length=128, return_tensors="pt")
      p = F.softmax(model(**enc).logits, dim=-1)[0].tolist()
      rows.append({"true": label, **{model.config.id2label[i]: p[i] for i in range(len(p))}})
  pd.DataFrame(rows).to_csv("valid_predictions.csv", index=False)

주의: 여기서 나오는 값은 '권장값'임. 출력 표를 직접 보고 최종 결정하세요.
"""

import argparse
import numpy as np
import pandas as pd

# 순서 무관 — CSV 컬럼을 이름으로 매칭
EMOTIONS = ["기쁨", "당황", "분노", "불안", "상처", "슬픔"]
POSITIVE = {"기쁨"}
NEGATIVE = {"분노", "불안", "상처", "슬픔", "당황"}


def load(path, true_col):
    df = pd.read_csv(path)
    missing = [c for c in EMOTIONS if c not in df.columns]
    if missing:
        raise SystemExit(f"확률 컬럼 누락: {missing} (EMOTIONS 상수를 CSV 컬럼명과 맞추세요)")
    probs = df[EMOTIONS].to_numpy(float)
    top = probs.argmax(1)
    return pd.DataFrame({
        "true": df[true_col].astype(str).values,
        "pred": [EMOTIONS[i] for i in top],
        "conf": probs.max(1),
    })


def neutral_cut(d, chance):
    """신뢰도가 낮으면 top 예측 정확도가 chance 수준으로 떨어짐 → 그 아래는 중립 처리."""
    print(f"\n[중립컷] 신뢰도 구간별 top 예측 정확도 (chance = {chance:.2f})")
    rec = None
    for lo in np.arange(0.30, 0.75, 0.05):
        m = (d.conf >= lo) & (d.conf < lo + 0.05)
        if m.sum() == 0:
            continue
        acc = (d.pred[m] == d.true[m]).mean()
        flag = ""
        # 그 구간 정확도가 chance의 1.5배 이하면 '신호 약함' 후보
        if acc <= chance * 1.5 and rec is None:
            rec = round(lo + 0.05, 2)
            flag = "  <- 이 아래는 신뢰 낮음(중립 후보)"
        print(f"  conf {lo:.2f}~{lo + 0.05:.2f}:  n={int(m.sum()):4d}  acc={acc:.2f}{flag}")
    return rec


def sebu_cut(d, target_precision=0.70):
    """부정으로 예측된 샘플에서, 그 세부감정이 실제로 맞을 확률(정밀도)이
    target 이상이 되는 최소 신뢰도 → 그 위에서만 '구체 프롬프트'를 신뢰."""
    neg = d[d.pred.isin(NEGATIVE)]
    print(f"\n[세부컷] 부정 세부감정 정밀도 vs 신뢰도 임계값 (목표 정밀도 {target_precision:.2f})")
    rec = None
    for t in np.arange(0.40, 0.80, 0.05):
        sel = neg[neg.conf >= t]
        if len(sel) == 0:
            continue
        prec = (sel.pred.values == sel.true.values).mean()
        flag = ""
        if prec >= target_precision and rec is None:
            rec = round(t, 2)
            flag = "  <- 목표 정밀도 도달(세부컷 후보)"
        print(f"  conf>={t:.2f}:  n={len(sel):4d}  세부감정 정밀도={prec:.2f}{flag}")
    return rec


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pred", required=True, help="검증셋 예측 CSV 경로")
    ap.add_argument("--true-col", default="true")
    ap.add_argument("--target-precision", type=float, default=0.70)
    args = ap.parse_args()

    d = load(args.pred, args.true_col)
    chance = 1.0 / len(EMOTIONS)
    print(f"샘플 수: {len(d)},  클래스 수: {len(EMOTIONS)}")

    n_cut = neutral_cut(d, chance)
    s_cut = sebu_cut(d, args.target_precision)

    print("\n================ 권장값 (검증셋 기준) ================")
    print(f"  중립컷(NEUTRAL_CUT) ≈ {n_cut if n_cut else '판단 보류 — 표 직접 확인'}")
    print(f"  세부컷(SEBU_CUT)    ≈ {s_cut if s_cut else '판단 보류 — 표 직접 확인'}")
    print("  (현재 잠정값 0.42 / 0.55 와 비교해 조정하세요. 이 값은 참고치입니다.)")


if __name__ == "__main__":
    main()
