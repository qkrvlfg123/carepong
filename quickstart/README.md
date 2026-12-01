# 실행용 최소 묶음

외부 데이터나 키 없이 바로 돌려 볼 수 있는 것만 모아 둔 폴더. 원본 코드와 문서는 파트 폴더([`keyboard-mouse/`](../keyboard-mouse), [`ppg-hrv/`](../ppg-hrv), [`personalization/`](../personalization))에 있고, 여기에는 그중 실행에 필요한 최소 구성만 둔다.

| 폴더 | 내용 |
| --- | --- |
| `demo/` | 합성 입력으로 두 모델을 한 번에 실행하는 데모 |
| `keyboard_model/` | 키보드·마우스 모델 추론과 평가. 계수를 내장해 표준 라이브러리만으로 동작한다 |
| `ppg_hrv/` | PPG 원파형에서 HRV 지표를 뽑아 판정하는 경로 |
| `tests/` | 재실행 결과가 기대값과 같은지 확인하는 검사 |

## 실행

```bash
python quickstart/demo/run_demo.py               # 합성 입력으로 두 모델 실행
python quickstart/tests/check_reproducible.py    # 재실행 결과가 기대값과 같은지 확인
```

두 명령 모두 저장소 최상위에서 실행한다. 학습과 전체 평가를 다시 돌리려면 SWELL-KW와 MAUS를 각 배포처에서 받아야 한다. 순서는 [`docs/04_reproducibility.md`](../docs/04_reproducibility.md)에 있다.

실측 수집 데이터와 PPG 원파형은 저장소에 없다. 데모 입력은 합성 파형이다.
