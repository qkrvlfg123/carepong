# keyboard-mouse-1st-modeling

케어퐁(CarePong) 1차 — **키·마우스 기반 스트레스 감지 모델**

직장인의 키보드·마우스 사용 패턴(16지표)으로 업무 과부하(스트레스)를 1분마다 감지한다. 데스크톱 펫이 "평소보다 몰아치니 잠깐 쉬었다 갈까요?"라고 제안하는 서비스의 DA(데이터 분석) 파트.

> **핵심:** 키·마우스는 업무 부하·리듬을 감지한다. 1차는 '스트레스'로 통일하며, 정밀한 생리 스트레스는 **손가락 PPG**가 결합되는 2차에서 보완한다.

---

## 결과 요약

| 무엇을 맞히나 | AUC | 의미 |
|---|---|---|
| 키·마우스 → 업무 부하 | 0.63 | 스트레스(업무 부하) 측정 |
| v2 결합 (절대값 + 개인 편차) | 0.69~0.75 | 개인 편차로 상승 |
| 손가락 PPG → 스트레스 (MAUS) | 0.71 | 2차 생체 층 |

- **모델:** 로지스틱 회귀 16피처 + isotonic 보정. v1(공통) / v2(개인 맞춤)
- **검증:** 사람 단위 교차검증(LOSO) · 누수 점검(DeLong) · Nested CV · 확률 보정
- **판정:** 스트레스 지수 0~100. 관찰 컷 50 / 개입 컷 63 (Youden's J)
- **구현:** 순수 numpy (`model_v1.json` + `predict.py`) → sklearn 불필요, 환경 무관

---

## 폴더 구조

```
keyboard-mouse-1st-modeling/
├── predict.py                  # 추론 (순수 numpy) — predict(features) → {stress_score, level, ...}
├── models/
│   ├── model_v1.json           # 16피처 모델 (계수·표준화·isotonic·컷 50/63)
│   └── validation_samples.json # 입력-기대출력 5건 (서버 검증·대조)
├── collector/
│   ├── pillymon.py             # 1차 수집기 (키·마우스 1분 집계 + 자가보고)
│   └── stress_model.json       # 판정용 (= model_v1.json)
├── notebooks/                  # 재현 가능한 학습·검증 노트북
│   ├── 01_train_v1_model.ipynb       # v1 공통 → model_v1.json
│   ├── 02_train_v2_personal.ipynb    # v2 개인 맞춤
│   ├── 03_data_validation.ipynb      # 결측·이상치·상관·VIF
│   ├── 04_methodology_validation.ipynb # LOSO·NestedCV·DeLong
│   ├── 05_model_explain.ipynb        # 로지스틱 계수·해석
│   └── 06_finger_ppg_parse.ipynb     # 손가락 PPG HRV (2차용, MAUS)
├── reports/                    # 보고서 (종합·팀요약·모델설명)
└── docs/                       # 의사결정·알고리즘·API/DB 명세
```

---

## 실행 방법

### 추론 (sklearn 불필요)
```python
from predict import predict
r = predict({"SnKeyStrokes": 142, "SnChars": 110, "SnLeftClicked": 21, "SnMouseDistance": 5120.5})
# → {"stress_score": 62.6, "level": "observe", "prob": 0.626, ...}
# 활동0(키+마우스 합 0)이면 stress_score = None
```

### 수집기 (1차 데이터 수집)
```bash
pip install pynput pygetwindow numpy
python collector/pillymon.py
```
> ⚠️ 수집기는 입력 **횟수·패턴만** 집계한다. 실제 입력 내용·비밀번호는 저장하지 않는다.
> 보안 프로그램이 키 후킹을 키로거로 오인할 수 있으나, 입력 내용은 수집하지 않는다.

### 학습 재현
`notebooks/01_train_v1_model.ipynb`에서 SWELL-KW 엑셀 경로 수정 → Run All → `model_v1.json` 생성.

---

## 알람·수집 정책 (요약)

- **수집 시간:** 08:30~18:30 (업무시간만)
- **체크인:** 하루 5~8회 — 아침 기준선(첫 활동 30분) + 고정 보충(11:30·14·15:30·17) + 과부하
- **과부하:** 슬라이딩 윈도우 (최근 30분 중 20분 누적, 지수≥63)
- **1시간 텀:** 팝업 뜬 시각 기준 60분 내 다른 팝업 없음
- **라벨:** YES/NO + 1~5점, 팝업 자동 안 닫힘 (status·latency 기록)
- 상세: `docs/algorithm_spec.md`

---

## 로드맵

| 단계 | 방법 | 측정 | 성능 |
|---|---|---|---|
| 1차 (현재) | v1 공통 (키·마우스) | 스트레스(업무 부하) | AUC 0.63 |
| 2차 | v2 개인 맞춤 (개인 baseline) | 스트레스 | 0.69~0.75 |
| 2차+ | 손가락 PPG 결합 (MAUS) | 생리 스트레스 | 0.71 |

---

## 데이터 출처
- Koldijk et al. (2014). *The SWELL Knowledge Work Dataset*. ICMI '14.
- MAUS: 손가락 PPG 스트레스 데이터셋 (2차 생체 층)

> 점수 필드명은 모델/백엔드 기준 `stress_score`로 통일. 화면 표시 문구는 프론트에서 조정.
