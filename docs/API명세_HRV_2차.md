# 2차 PPG(HRV) 측정 API 명세서

> 손가락 PPG(HRV) 스트레스 측정 서버의 **HTTP API 계약**. 백엔드가 이 문서만 보고 구현·배포 가능.
> 구현 코드: `server/server_rds.py` (FastAPI) · 모델: `model/ppg_stress_base_maus_60s.pkl` (v5, 4피처·60초)
> **API 1개(`POST /measure`) + 저장 2곳(RDS·S3).** 폰은 원파형만 보내고 계산·판정·저장은 전부 서버.

---

## 1. 엔드포인트 요약

| Method | Path | 설명 |
| --- | --- | --- |
| **POST** | `/measure` | 원파형 → HRV 계산 → 판정(저/관찰/고) → RDS·S3 저장 → 결과 반환 |
| GET | `/health` | 모델·DB·S3 상태 |
| GET | `/docs` | Swagger UI (자동 생성) |
| GET | `/` | 작동 확인 텍스트 |

---

## 2. `POST /measure`

### 요청 — `application/json` (최대 1MB)

```json
{
  "user_id": "CP-0A1B2C3D",   // 필수. 형식 ^CP-[0-9A-F]{8}$ (대문자 16진수 8자리)
  "fps": 30,                   // 필수. 10~120
  "waveform": [102.3, 101.8],  // 필수. 프레임별 평균밝기 시계열, 1~3600개 (60초 ≈ 1800)
  "trigger": "manual",         // 선택. manual | overload | morning (기본 manual)
  "self_ox": 1,                // 선택. 1=스트레스 받음 / 0=안 받음 / null  (서버가 o/x로 저장)
  "self_level": 3,             // 선택. 1~5 / null
  "attempt": 1                 // 선택. 재측정 회차 (기본 1)
}
```

> 측정웹(`index.html`)이 보내는 그대로. `self_ox`·`self_level`은 QR의 `sr_ox`·`sr_lv`에서 옴.

### 응답 — `application/json` (HTTP 200)

**정상:**
```json
{
  "id": "a1b2c3d4e5f6",         // measurement_id (12 hex, 폴링 키)
  "status": "ok",               // ok | low_quality | insufficient_beats
  "score": 72,                  // 0~100
  "grade": "고",                 // 저 | 관찰 | 고   (경계 38.5 / 65.7)
  "verdict": "confirm",         // deny | observe | confirm
  "used_reference": "personal"  // personal | coldstart
}
```
> `grade`는 서버가 돌려주는 내부 등급(저/관찰/고) — **API 값은 그대로.** 측정웹 화면 표시 문구만: **여유로워요 / 살짝 긴장했을 수 있어요 / 주의가 필요해요** (프론트 표시용, 백엔드는 저/관찰/고로 받으면 됨).

**품질 부족(재측정 필요):**
```json
{ "id": "...", "status": "low_quality", "action": "재측정 요청" }
```

### 에러

| 상황 | HTTP | 응답 |
| --- | --- | --- |
| 입력 오류 (ID 형식·fps·waveform·JSON 아님) | **400** | `{ "status": "invalid", "message": "..." }` |
| 본문 1MB 초과 | **413** | `{ "status": "invalid", "message": "요청이 1MB를 넘습니다" }` |
| 처리 중 오류 | 200 | `{ "status": "error", "message": "...", "id": "..." }` |

---

## 3. `GET /health`

```json
{ "ok": true, "model_loaded": true, "s3_bucket": true, "db": true }
```
- `model_loaded` pkl 로드, `s3_bucket`·`db` 환경변수·연결 상태.

---

## 4. 저장 — API 1개 → 2곳

### 4-1. RDS `ppg_measure` (지표·판정, 1측정 = 1행)
- **SQL: `server/ppg_measure.sql` 그대로 실행** (테이블 1개 생성).
- `user_id`로 1차 키보드 테이블과 조인.
- 컬럼: HRV 12종(mean_hr·rmssd·sdnn·pnn50·…) + 품질(SQI) + 판정(score/grade/verdict/used_reference) + `s3_key`(원파형 포인터) + 메타.

### 4-2. S3 원파형 (기존 버킷에 신규 prefix)
```
s3://<S3_BUCKET>/raw/ppg-waveforms/<user_id>/<measurement_id>.json
```
- 내용: `{ waveform[], fps, user_id, measurement_id, timestamp }`
- `process_ppg` **전에 먼저 put** (파이프라인 실패해도 원파형은 남게).
- `ppg_measure.s3_key`가 이 경로를 가리킴 → 나중에 파생변수 재계산용.
- 파일 1개 = 측정 1회 (≈ 7~15KB). 새 버킷 X, 기존 `<S3_BUCKET>`에 폴더만 추가.

---

## 5. 환경변수 (`server/.env.example`)

| 변수 | 값 |
| --- | --- |
| `DB_HOST / DB_PORT / DB_NAME / DB_USER / DB_PASSWORD` | RDS(PostgreSQL) 접속 (PORT 기본 5432) |
| `PPG_S3_BUCKET` | `<S3_BUCKET>` |
| **`ALLOWED_ORIGIN`** | **`<MEASURE_WEB_URL>`** ← 측정웹 주소 (CORS) |
| AWS 자격증명 | EC2 **IAM 역할 권장** (로컬이면 `AWS_ACCESS_KEY_ID`/`AWS_SECRET_ACCESS_KEY`/`AWS_DEFAULT_REGION`) |
| `PORT` | `8002` (공감챗봇 8001과 구분) |

---

## 6. 필요 권한 (IAM)
- **S3**: `GetObject` + `PutObject` on `<S3_BUCKET>/raw/ppg-waveforms/*`
- **RDS**: `ppg_measure` INSERT (+ 2차 개인기준선 조회용 SELECT)

---

## 7. ⚠️ 배포 시 주의

1. **CORS 주소** — `ALLOWED_ORIGIN`을 **측정웹 주소(`<MEASURE_WEB_URL>`)로 반드시 설정.** 코드 기본값은 `<MEASURE_WEB_URL>`이라 안 바꾸면 브라우저가 POST를 막음(측정 저장 안 됨).
2. **HTTPS 필수** — 측정웹이 https라, 서버가 http면 혼합콘텐츠로 브라우저가 차단. ALB나 Nginx + 인증서 필요.
3. **포트 8002** — 공감챗봇(8001)과 겹치지 않게.
4. **Python 3.11+** — Amazon Linux 2023 기본 python3는 3.9라 `sudo dnf install -y python3.11` 필요. `deploy.sh`가 python3.11 사용.
5. **토큰 인증은 TODO** — 현재 보호는 CORS뿐. `/measure`는 공개 엔드포인트라, 아이디만 알면 호출 가능 → 추후 토큰 인증 추가 권장.
6. **개인 기준선** — 현재 `personal_calm_hrv`를 요청 body에서 받음. 2차엔 서버가 RDS에서 그 user의 안정 측정값을 조회해 주입 예정(현재는 콜드스타트).

---

> 공감챗봇 API 명세는 별도 문서로 추가 예정 (HRV 먼저).
