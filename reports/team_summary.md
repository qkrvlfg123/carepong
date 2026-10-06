# 팀 공유 요약

## 모델 (1차)
- 키·마우스 16피처 → 스트레스 지수(0~100)
- 로지스틱 + isotonic, 사람 단위 AUC 0.63
- 순수 numpy: predict.py + model_v1.json (sklearn 불필요)
- 컷: 관찰 50 / 개입 63

## 서버 연동
- 앱은 1분 피처(16개)만 업로드 → 서버가 predict로 지수·팝업 응답
- predict(features) → {stress_score, level, prob, ...}
- 점수 필드명: stress_score (화면 표시 문구는 프론트에서 조정)

## 알람 (DA 관리)
- 하루 5~8회 · 1시간 텀 · 슬라이딩 과부하(30분 중 20분)
- 아침 기준선(첫 활동 30분) + 고정 보충(11:30·14·15:30·17)
- 수집 08:30~18:30 · 팝업 자동 안 닫힘(status 기록)

## 2차
- 손가락 PPG (MAUS, 1분 측정, AUC 0.71) late fusion
