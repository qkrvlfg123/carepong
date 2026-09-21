# 필리몽 (PILLYMON) — 키·마우스 기반 업무 컨디션 감지 모델

직장인의 키보드·마우스 사용 패턴으로 **업무 컨디션**을 감지하는 모델. 데스크톱 펫이 "평소보다 몰아치니 잠깐 쉬었다 갈까요?"라고 제안하는 업무 리듬 관리 서비스의 DA(데이터 분석) 파트.

> **핵심:** 키·마우스는 '체감 스트레스'가 아니라 '업무 부하·컨디션'을 감지한다(체감 스트레스 상관 r≈0). 스트레스를 진단하지 않고, 평소 대비 몰아치는 순간에 휴식을 권한다. 정밀한 스트레스는 워치 HRV가 결합되는 2차의 몫.

---

## 결과 요약

| 무엇을 맞히나 | AUC | 의미 |
|---|---|---|
| 키·마우스 → 업무 부하 조건 | 0.62 | 어느 정도 맞힘 → 컨디션 측정 |
| 키·마우스 → 체감 스트레스(설문) | 0.48 | 못 맞힘 → 스트레스는 측정 불가 |
| v2 결합 (절대값 + 개인 편차) | 0.69 | 개인 편차 추가로 상승 |
| 워치 HRV → 스트레스 (WESAD) | 0.95 | 스트레스는 생체 신호에 나타남 |

- **모델:** 로지스틱 회귀. **v1**(절대값 16개, 공통) / **v2**(절대값+개인 편차 32개, 개인 맞춤)
- **검증:** 사람 단위 교차검증(LOSO) · 누수 점검(DeLong) · Nested CV · 확률 보정
- **판정:** 컨디션 지수 0~100. 통계 컷 50점, 개입 컷 65점(Youden 최적점)

---

## 폴더 구조

```
pillymon-condition-model/
├── notebooks/          # 재현 가능한 분석·학습 노트북
│   ├── 01_train_v1_common_model.ipynb     # v1 공통 모델 → stress_model.pkl
│   ├── 02_train_v2_personal_model.ipynb   # v2 개인 맞춤 → stress_model_v2.pkl
│   ├── 03_data_validation.ipynb           # 결측·이상치·상관·VIF 검증
│   ├── 04_methodology_validation.ipynb    # 확률보정·NestedCV·DeLong
│   ├── 05_model_explain_shap.ipynb        # 로지스틱 계수·SHAP
│   └── 06_wesad_hrv_parse.ipynb           # WESAD 손목 HRV 파싱(2차용)
├── models/             # 학습된 모델 파일(.pkl) — 노트북 실행 시 생성
├── reports/            # 보고서
│   ├── comprehensive_report.md            # 종합 보고서(검증 전체)
│   ├── team_summary.md                    # 팀 공유 요약
│   └── model_explanation.md               # v1/v2 모델 핵심 설명
└── docs/               # 참고 문서
    ├── swell_questionnaire_kr.md          # SWELL 설문지 한국어 번역
    ├── decision_log.md                    # 의사결정 기록
    └── plan_alignment.md                  # 기획서 정렬 확인
```

---

## 실행 방법

### 1. 환경
```bash
pip install pandas numpy scikit-learn scipy statsmodels joblib openpyxl seaborn matplotlib
# (선택) SHAP 사용 시: pip install "numpy<2.2" shap
```

### 2. 데이터 준비
SWELL-KW 데이터셋의 `Behavioral-features - per minute.xlsx`가 필요하다(라이선스상 저장소에 포함하지 않음).
[SWELL-KW 데이터셋](http://persistent-identifier.nl/?identifier=urn:nbn:nl:ui:13-kwrv-3e)에서 받는다.

### 3. 모델 학습
`notebooks/01_train_v1_common_model.ipynb`를 열어 상단 `PATH`를 본인 엑셀 경로로 수정 → **Run All**.
→ `stress_model.pkl` 생성. v2도 동일하게 `02_...`를 실행하면 `stress_model_v2.pkl` 생성.

### 4. 모델 사용 (인수인계)
```python
import joblib, numpy as np
m = joblib.load('stress_model.pkl')          # 학습 완료된 모델(추가 학습 불필요)
p = m['pipe'].predict_proba(row_df[m['features']].values)[:,1]
index = round(m['iso'].predict(p)[0] * 100)  # 컨디션 지수 0~100
if index >= m['cut_intervene']:
    intervene()                              # 펫 개입
```

---

## 로드맵

| 단계 | 방법 | 측정 | 성능 |
|---|---|---|---|
| 1차 (현재) | v1 공통 모델 (키·마우스) | 컨디션 | AUC 0.62 |
| 2차 | v2 개인 맞춤 (개인 baseline) | 컨디션 | 0.69 → 0.75 |
| 2차+ | 워치 HRV 결합 (WESAD 기반) | 스트레스 | 0.95 (실험실 기준) |

가입 초기 v1 → 로컬 데이터 축적 후 v2로 전환. 워치 보유 시 HRV로 스트레스까지.

---

## 데이터 출처
- Koldijk et al. (2014). *The SWELL Knowledge Work Dataset for Stress and User Modeling Research*. ICMI '14.
- Schmidt et al. (2018). *WESAD: A Multimodal Dataset for Wearable Stress and Affect Detection*. ICMI '18.
