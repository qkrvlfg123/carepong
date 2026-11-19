[🇰🇷 한국어](#한국어) ｜ [🇬🇧 English](#english)

![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white) ![PostgreSQL](https://img.shields.io/badge/PostgreSQL-4169E1?logo=postgresql&logoColor=white) ![personalization](https://img.shields.io/badge/personalization-shrinkage-success)

# carepong-automation — 개인화 파이프라인 자동화

shrinkage 개인화 배치·실시간 코드 · shrinkage personalization batch & realtime pipeline (CarePong)

---

<a id="한국어"></a>
# 🇰🇷 한국어

## 개요

1차 재분석 결과를 반영한 2차 서빙·개인화 자동화 코드 모음. 핵심 원리는 하나: **데이터가 쌓일수록(n↑) 기준이 전체 평균에서 본인 기준으로 자동 이동**(`w = n/(n+k)`, shrinkage). 재배포·버전업 없이 자동 정교화.

- **대상.** 1차(키·마우스 과부하) + 2차(손가락 PPG 스트레스) 공통.
- **구성.** 공용 전처리 + 키보드/HRV 각각의 기준선(배치)·개인화(실시간) + DB 스키마 + cron.

```mermaid
flowchart LR
    N["n = 유저 데이터량"] --> W["w = n / (n+k)"]
    W --> M["μ_eff = w·개인 + (1−w)·전체"]
    M --> Z["z = (x − μ_eff) / 전체 std"]
    Z --> O["모델 입력<br/>(개인 기준)"]
    N -. "n=0 신규" .-> C["전체 평균<br/>(콜드스타트)"]
```

## 폴더 구조

```
carepong-automation/
├─ preprocess/                 # 공용 전처리(재설계 반영)
│  ├─ dedup_aggregate.py       #  · 분단위 중복제거 + 직전 30분 집계
│  └─ label_validity.py        #  · 15분 유효창 플래그 + status 4종 순응률
├─ keyboard/                   # 1차 과부하(키·마우스)
│  ├─ kbd_baseline.py          #  · [배치/새벽] 개인·전체 기준선 → RDS 저장
│  ├─ kbd_personalize.py       #  · [실시간] 직전 30분 → shrinkage 변환 → 모델 입력
│  └─ run_kbd_baseline.sh      #  · cron 래퍼
├─ hrv/                        # 2차 스트레스(손가락 PPG)
│  ├─ hrv_baseline.py          #  · [실시간] 그 유저 안정 HRV 조회
│  ├─ stress_judge.py          #  · [실시간] shrinkage 판정(confirm/observe/deny)
│  ├─ build_hrv_baselines.py   #  · [선택/배치] 개인 기준선 모니터링
│  └─ run_hrv_baseline.sh
├─ schema/ddl.sql              # RDS 테이블(kbd_*, ppg_measure) 생성
├─ deploy/crontab.txt          # cron 등록 예시
├─ .env.example                # DB 접속 환경변수 템플릿
└─ .gitignore                  # .env / *.pem / *.pkl 제외
```

## 환경·기술 스택

- **언어.** Python · Bash(cron 래퍼)
- **DB.** PostgreSQL(RDS) — `schema/ddl.sql`로 테이블 생성
- **실행.** 배치(새벽 cron, `deploy/crontab.txt`) + 실시간(서빙 시 함수 호출)
- **환경변수.** `.env`(= `.env.example` 복사) — git 미포함(`.gitignore`로 `.env`·`*.pem`·`*.pkl` 제외)

## 공통 공식 (키보드·HRV 동일)

```
w = n / (n + k)                        # 개인 비중 (0~1)
μ_eff = w·개인평균 + (1−w)·전체평균       # 중심은 서서히 개인 쪽으로
z = (x − μ_eff) / 전체공통표준편차         # 스케일은 전체 공통 (개인 std로 나누면 역효과)
```
- 키보드 `k=300`(활동 \~2일 반반), HRV `k=10`(안정측정 \~10회 반반).
- `n=0`(신규 유저) → `w=0` → 전체 평균(콜드스타트). 신규 ID 발급돼도 자동 적용.

## 적용 순서

1. **스키마.** `psql ... -f schema/ddl.sql` — 테이블 생성
2. **환경변수.** `cp .env.example .env` 후 RDS 접속 정보 입력
3. **키보드 서빙.** 모델 점수 직전에 `kbd_personalize.get_personalized_features(user_id)` 1줄 연결
4. **키보드 배치.** `deploy/crontab.txt` 등록(새벽 1회) — 전체 공통 시드 먼저 1회 수동 실행
5. **HRV 서빙.** PPG 서버에서 `hrv_baseline.get_personal_calm_hrv` + `stress_judge.judge_stress` 호출(이미 PPG repo main 반영)
6. 데이터가 쌓이면 끝. 이후는 자동.

> 자세한 배포 위치·방법(S3/EC2/RDS 어디에 무엇을 두는지)은 [DEPLOY.md](DEPLOY.md) 참조.
> 운영 주의: `.env`·`*.pem` 비커밋(.gitignore 처리). DB 접근은 보안그룹에서 서버 IP만 허용.

## 라이선스

- 코드: [MIT](LICENSE).
- 런타임에 CarePong RDS 데이터를 사용하나 레포에 데이터는 비포함. `.env`·비밀값 비커밋.

---

<a id="english"></a>
# 🇬🇧 English

## Overview

Serving/personalization automation for Stage 2, reflecting the Stage-1 re-analysis. One core idea: **as data accumulates (n↑), the reference automatically shifts from the global mean toward the user's own** (`w = n/(n+k)`, shrinkage) — refined automatically, with no redeploy or version bump.

- **Scope.** Shared across Stage 1 (keyboard/mouse overload) + Stage 2 (finger-PPG stress).
- **Components.** shared preprocessing + keyboard/HRV baselines (batch) & personalization (realtime) + DB schema + cron.

```mermaid
flowchart LR
    N["n = user's data volume"] --> W["w = n / (n+k)"]
    W --> M["μ_eff = w·personal + (1−w)·global"]
    M --> Z["z = (x − μ_eff) / global std"]
    Z --> O["model input<br/>(personal baseline)"]
    N -. "n=0 new user" .-> C["global mean<br/>(cold start)"]
```

## Project structure

```
carepong-automation/
├─ preprocess/                 # shared preprocessing
│  ├─ dedup_aggregate.py       #  · per-minute de-dup + last-30-min aggregation
│  └─ label_validity.py        #  · 15-min valid-window flag + 4-status compliance
├─ keyboard/                   # Stage 1 overload (keyboard/mouse)
│  ├─ kbd_baseline.py          #  · [batch/nightly] personal & global baselines → RDS
│  ├─ kbd_personalize.py       #  · [realtime] last 30 min → shrinkage → model input
│  └─ run_kbd_baseline.sh      #  · cron wrapper
├─ hrv/                        # Stage 2 stress (finger PPG)
│  ├─ hrv_baseline.py          #  · [realtime] that user's resting HRV lookup
│  ├─ stress_judge.py          #  · [realtime] shrinkage verdict (confirm/observe/deny)
│  ├─ build_hrv_baselines.py   #  · [optional/batch] personal-baseline monitoring
│  └─ run_hrv_baseline.sh
├─ schema/ddl.sql              # RDS tables (kbd_*, ppg_measure)
├─ deploy/crontab.txt          # cron registration example
├─ .env.example                # DB connection env template
└─ .gitignore                  # excludes .env / *.pem / *.pkl
```

## Environment & tech stack

- **Language.** Python · Bash (cron wrappers)
- **DB.** PostgreSQL (RDS) — create tables with `schema/ddl.sql`
- **Execution.** batch (nightly cron, `deploy/crontab.txt`) + realtime (function calls at serving time)
- **Env vars.** `.env` (copy `.env.example`) — not committed (`.gitignore` excludes `.env`·`*.pem`·`*.pkl`)

## Common formula (same for keyboard & HRV)

```
w = n / (n + k)                        # personal weight (0–1)
μ_eff = w·personal_mean + (1−w)·global_mean   # center drifts gradually toward the person
z = (x − μ_eff) / global_std           # scale stays global (dividing by personal std backfires)
```
- keyboard `k=300` (\~2 active days to half-weight), HRV `k=10` (\~10 resting measurements to half-weight).
- `n=0` (new user) → `w=0` → global mean (cold start). Applies automatically even when a new ID is issued.

## Apply order

1. **Schema.** `psql ... -f schema/ddl.sql`
2. **Env.** `cp .env.example .env`, fill RDS connection
3. **Keyboard serving.** wire `kbd_personalize.get_personalized_features(user_id)` right before scoring
4. **Keyboard batch.** register `deploy/crontab.txt` (nightly) — seed the global baseline once manually first
5. **HRV serving.** call `hrv_baseline.get_personal_calm_hrv` + `stress_judge.judge_stress` from the PPG server (already on the PPG repo main)
6. Done once data accumulates — automatic thereafter.

> Full deploy locations/steps (what goes where on S3/EC2/RDS): see [DEPLOY.md](DEPLOY.md).
> Ops note: never commit `.env` or `*.pem` (handled by .gitignore). Restrict DB access to the server IP via the security group.

## License

- Code: [MIT](LICENSE).
- Uses CarePong RDS data at runtime; no data is included in the repo. `.env`/secrets are not committed.

---

*CarePong team project — personalization pipeline (DA): Hyeyoon Park (박혜윤).*
