# carepong-ppg — 손가락 PPG → HRV 스트레스 판정

손가락 PPG에서 HRV 4피처(mean_hr · rmssd · sdnn · pnn50, 60초 창, 개인 z-score)를 뽑아 로지스틱 회귀로 고부하 점수(0~100)를 낸다. MAUS 22명 LOSO AUC **0.722**.

> **TL;DR** — 손가락 PPG(폰 카메라 30fps) → HRV 4피처 → 로지스틱 회귀 스트레스 점수(0~100). **사람 단위 LOSO AUC 0.722**. 2트랙 스트레스 측정의 **2차(HRV 생체신호) 트랙** — 1차(키보드·마우스 행동) 레포: [keyboard-mouse-1st-modeling](https://github.com/qkrvlfg123/keyboard-mouse-1st-modeling).

## 🔬 검증 하이라이트

- **사람 단위(LOSO)로만 평가** — 피험자 단위로 끊어 같은 사람의 창이 train/test에 섞이지 않게 함(창 단위 평가에서 흔한 피험자 누수를 원천 차단). CI도 창 단위(0.683~0.760)와 **사람 단위**(0.645~0.797)를 구분해 보고.
- **피처는 쌍대조 검정으로 정당화** — HR을 넣을지 사람 단위 부트스트랩 1000회로 검증(4피처−3피처 +0.065, 98.2% 개선) 후 채택. "넣으니 올랐다"가 아니라 유의한 기여를 확인하고 추가.
- **안 되는 가설은 기각으로 남김** — 0/2/3-back 3클래스는 HRV로 안 갈림(macro-F1 0.36). 되는 숫자만 쓰지 않고 부하 세분화의 한계를 명시.
- **한계 명시** — 실험실 N-back(MAUS 22명) 기준, 폰 카메라 실측 이전. 운영 컷은 자체 수집 데이터로 재확정 예정.

## 폴더

| 폴더 | 내용 |
|---|---|
| `data/` | MAUS raw → HRV 창 csv (`maus_reprocess.py` → `maus_our_*s.csv`, `maus_merge_nback.py` → `maus_hrv_*s.csv`) |
| `model/` | 신호처리(`ppg_pipeline.py`), 판정(`stress_judge.py`), 번들 생성(`maus_build_v5.py`), 서빙 모델 `ppg_stress_base_maus_60s.pkl` |
| `eval/` | ablation·CI, 쌍대조, 3클래스 검증, 관찰구간 스크립트와 결과 csv(기준값) |
| `server/` | 서버 — 2차 AWS용 `server_rds.py`(FastAPI, RDS+S3)·`deploy.sh`·`package_model.py`·`requirements-serve.txt`·`ppg_measure.sql`·`.env.example`, 1차 Render용 `server_sheet.py`(구글시트)·`Procfile` — 와 측정 웹(`index.html`). 배포 시 `model/`의 `ppg_pipeline.py`·`stress_judge.py`·pkl을 같은 폴더에 둘 것 |
| `docs/` | v5 보고서, 2차 입출력·저장 규격(`2차_모델입출력규격_HRV.md`), 서버 배포 설명서(`README_서버배포.md`) |

## 환경

Python 3.13, `pip install -r requirements.txt` (scikit-learn **1.8.0** 고정 — pkl 저장 버전과 같아야 경고 없이 로드됨).

## 재현 순서

모든 스크립트는 **`data/` 폴더에서** 실행한다. 스크립트끼리 import하므로 `model/`·`eval/`을 경로에 넣는다. 출력은 `data/`에 생기고, `eval/`·`model/`에 있는 파일과 비교하면 된다.

```bash
cd data
export PYTHONPATH="../model:../eval"          # Windows PowerShell: $env:PYTHONPATH="..\model;..\eval"
```

1. **MAUS raw 다운로드 → HRV 창 csv**
   출처: [MAUS: A Dataset for Mental Workload Assessment on N-back task Using Wearable Sensor (IEEE DataPort)](https://ieee-dataport.org/open-access/maus-dataset-mental-workload-assessment-n-back-task-using-wearable-sensor) · DOI [10.21227/q4td-yd35](https://doi.org/10.21227/q4td-yd35)
   사용 파일: `Data/Raw_data/<피험자>/inf_ppg.csv`, `inf_resting.csv` (22명)
   ```bash
   python maus_reprocess.py  <raw_root>    # → maus_our_{30,60,120}s.csv  (label 0=0-back+rest, 1=2·3-back)
   python maus_merge_nback.py <raw_root>   # → maus_hrv_{30,60,120}s.csv (nback 0/2/3/rest 보존)
   ```
2. **서빙 모델 생성** — 기존 pkl과 값 비교까지 출력
   ```bash
   python ../model/maus_build_v5.py ppg_stress_base_maus_60s.pkl ../model/ppg_stress_base_maus_60s.pkl
   ```
3. **ablation · CI** (창 단위 / 사람 단위 부트스트랩 1000회, seed 0)
   ```bash
   python ../eval/maus_feature_eval.py 60
   python ../eval/maus_feature_eval.py 30   # 30초 비교 (0.712)
   python ../eval/maus_window_eval.py       # 창 길이 30/60/120초 비교 (3피처)
   ```
4. **3클래스 검증 → 점수 → 관찰구간** (이 순서로. `maus_add_score.py`가 3클래스 예측 csv에 점수를 덧붙임)
   ```bash
   python ../eval/maus_3class_loso.py
   python ../eval/maus_add_score.py
   python ../eval/hrv_band_cutoff.py       # → hrv_band_assigned.csv
   ```
5. **쌍대조** (4피처 − 3피처, 사람 단위 부트스트랩)
   ```bash
   python ../eval/paired_diff.py 60
   ```

2026-10-24 기준 위 순서를 requirements 환경에서 돌려, 모든 출력 csv와 pkl 값이 동봉 파일과 일치함을 확인했다.

## 재현되는 숫자

| 항목 | 값 |
|---|---|
| LOSO AUC (4피처, 60초, 757창·22명) | **0.722** — 사람 단위 95% CI 0.645~0.797 (창 단위 0.683~0.760) |
| (참고) 30초 창 LOSO AUC (4피처, 1508창·22명) | **0.712** — 사람 단위 95% CI 0.641~0.780 (창 단위 0.684~0.740) · `maus_feature_eval.py 30` |
| HR 추가 효과 (4피처 − 3피처) | **+0.065** — 쌍대조 95% CI +0.005~+0.121, 1000회 중 98.2% 개선 |
| 관찰구간 (SENS/SPEC 0.85) | 저 < **38.5** ≤ 관찰 < **65.7** ≤ 고 |
| Youden 컷 (참고) | 49 |
| 3클래스(0/2/3-back) | **기각** — macro-F1 0.36, 2-back과 3-back이 HRV로 갈리지 않음 |

## 데이터

MAUS 원본은 재배포 제한이 있어 포함하지 않는다(위 출처에서 직접 받을 것). 결과 csv(`data/maus_our_60s.csv`, `maus_hrv_60s.csv`)가 들어 있으므로 2단계(학습) 이후는 원본 없이 재현된다.

## 배포·저장 (2차)

| 구성 | 내용 |
|---|---|
| 측정웹 / QR | `server/index.html` 그대로. Vercel 프로젝트 이름 → `carepong-ppg`. QR의 `server=` 파라미터를 새 AWS 서버 주소로 재생성 |
| 서빙 | `model/`의 `ppg_stress_base_maus_60s.pkl` + `ppg_pipeline.py` + `stress_judge.py`를 서버에 두고 `POST /measure` (원파형 → HRV → 판정) |
| 저장 — RDS | 새 테이블 `ppg_measure` (1분 측정당 1행): HRV 12종 + 품질지표(SQI·박동 수·아티팩트 비율) + 판정 + `s3_key`. 1차 키보드 테이블과 `user_id`로 조인 |
| 저장 — S3 | 원파형 `s3://<S3_BUCKET>/raw/ppg-waveforms/<user_id>/<measurement_id>.json` |

> ⚠️ **AWS 전환 시 코드 수정 필요** — `server/index.html`은 현재 Render 주소(`<PPG_SERVER_URL>`)만 받는다. QR의 `server=`만 바꾸면 동작하지 않으므로, AWS 서버 주소가 정해지면 `index.html`의 `DEFAULT_SERVER` **1곳만** 새 주소로 바꿀 것(`okServer`는 `DEFAULT_SERVER`와 비교하므로 자동으로 따라감). 전체 교체는 kit 2곳(`PPG_PAGE`·`PPG_SERVER`) + 측정웹 1곳 = **총 3곳** — 아래 배포 순서 5. (주소 미정이라 지금 코드는 그대로 둠)

상세(입출력 JSON, 컬럼 타입, 백엔드 작업 목록): [`docs/2차_모델입출력규격_HRV.md`](docs/2차_모델입출력규격_HRV.md)

> 🔒 **실서비스 전 필수 TODO — 토큰 서명 인증.** 지금 `/measure`는 요청의 `user_id`를 그대로 믿는다(내부 테스터 단계라 보류). CORS 제한은 브라우저 요청만 막고 curl 등 직접 호출은 못 막으므로, 서버 주소만 알면 남의 ID로 가짜 측정을 써 넣을 수 있다. 실서비스 전에 **3곳을 함께** 바꿀 것:
> 1. **kit** `pillymon.py`: QR 생성 시 서버 비밀키로 서명한 토큰(`user_id` + 만료시각)을 `&token=`으로 추가
> 2. **측정웹** `index.html`: URL의 `token`을 읽어 `/measure` 요청에 그대로 전달
> 3. **서버** `server_rds.py`: 토큰 서명·만료를 검증하고, 본문 `user_id` 대신 토큰 안의 `user_id`만 사용(불일치·무토큰은 401)

### 배포 순서

공감챗봇과 같은 구조(모델 패키지는 S3 `models/` → EC2가 받아 FastAPI로 서빙). 상세·권한: [`docs/README_서버배포.md`](docs/README_서버배포.md)

1. **패키지 만들어 S3 `models/`에 올리기** — `python server/package_model.py` → `aws s3 cp dist/carepong_ppg_hrv_v5_<날짜>.zip s3://<S3_BUCKET>/models/` (pkl·pipeline·judge·server·requirements-serve·sql·.env.example)
2. **`server/ppg_measure.sql`을 RDS(PostgreSQL)에 실행** (처음 한 번) — 예: `psql -h <DB_HOST> -U <DB_USER> -d <DB_NAME> -f ppg_measure.sql`
3. **EC2에서 `bash deploy.sh`** — 맨 위 `S3_MODEL_URI`·`PORT`만 바꿈. S3에서 받기 → 풀기 → venv에 `requirements-serve.txt` 설치 → `uvicorn server_rds:app` 자동. 처음엔 `~/carepong-ppg/.env`를 만들고 멈추므로 `DB_*`·`PPG_S3_BUCKET`·`ALLOWED_ORIGIN`을 채우고 다시 실행(`.env`는 git에 안 올라감). 필요 권한: S3 GetObject·PutObject + RDS 접근, Python 3.11+.
4. **확인** — `curl localhost:8002/health`에서 `model_loaded`·`db`·`s3_bucket`이 모두 true
5. **주소 3곳 교체** (AWS 서버 주소 확정 후) — kit 2곳 + 측정웹 1곳
   - kit `pillymon.py`: ① `PPG_PAGE` → 새 Vercel 주소(`carepong-ppg`) ② `PPG_SERVER` → AWS 서버 주소 (+ 최신 kit은 `QR_TYPES = ()`라 QR이 꺼져 있으니 다시 켤 것)
   - `server/index.html`: ③ `DEFAULT_SERVER` → AWS 서버 주소. `okServer`는 `DEFAULT_SERVER`와 같은지만 비교하므로 자동으로 따라감(수정 불필요). 교체 후 새 주소로 동작하는지 확인

## 한계

- 실험실 N-back 데이터(MAUS 22명) 기준. 폰 카메라 30fps 실측에 그대로 옮겨진다는 보장은 없다.
- 관찰구간·컷은 자체 수집 데이터로 재확정 예정.
