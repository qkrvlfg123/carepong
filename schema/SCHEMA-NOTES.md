# 실제 DB 스키마 확인 노트 (컬럼명 대조용)

이 코드가 가정하는 컬럼명을 **우리 실제 자료(추출 SQL·baseline SQL·분석 parquet·핸드오프 스펙)** 와 대조한 결과.
라이브 RDS에 직접 쿼리는 못 했으므로(네트워크·보안), 아래 "✅ 확인됨"은 우리 산출물 기준이고
배포 전 **백엔드가 라이브와 한 번만 대조**하면 됨. "⚠ 대조 필요"만 확인하면 끝.

## windows (1차 키보드) — ✅ 확인됨
- `user_id`, `session_id`, `window_start`(timestamptz), `activity_zero`(bool), `level`, **`features`(jsonb)**
- 16피처는 `features` jsonb 안에 키로 들어감(분석용 parquet은 펼친 버전). → 코드가 jsonb로 읽는 것 맞음.
- **자동화 제외 규칙**: `session_id NOT LIKE 'ses_smoke_%'` (baseline SQL의 공식 규칙). kbd_baseline.py 반영 완료.

## ppg_measure (2차 HRV) — ✅ 확인됨 (handoff 스펙)
- PK `id`(varchar12 measurement_id), `user_id`, **`timestamp`**(← measured_at 아님), `trigger`, `self_ox/self_level/attempt`
- HRV: `mean_hr,rmssd,sdnn,pnn50`(모델 4) + `mean_rr,sd1,sd2,lf,hf,lf_hf,lf_reliable,record_seconds`
- 품질: `skew_sqi,band_power_ratio,hr_spectral_est,n_beats,removed_ratio`
- 판정: `score,verdict,grade(저/관찰/고),used_reference,model_version`
- 메타: `fps,n_samples,status(ok/low_quality/insufficient_beats)`, **`s3_key`**(← raw_s3_key 아님)
- **안정(baseline) HRV = status='ok' AND grade='저'**. hrv_baseline.py 가 `ORDER BY timestamp DESC`로 조회(정확).
- ddl.sql 수정 완료(간이판의 measured_at/raw_s3_key → timestamp/s3_key).

## self_reports (자가보고 라벨) — ⚠ 대조 필요
- label_validity.py 가정: `user_id, shown_at, answered_at, status, trigger, answer_bool`
- 트리거 값: 키보드 체크인은 `spike/random/morning`, PPG는 `manual/overload/morning`.
- **확인 포인트**: 표시시각/응답시각 컬럼명(shown_at/answered_at), status 4종 값(answered/pending/dismissed/ignored), 응답 bool/score 컬럼명. 다르면 label_validity.py 상단 COL_* 만 수정.

## 키보드 기준선 테이블 — ⚠ 결정 필요 (회의 안건)
- **기존 설계**(carepong_baseline.sql): `user_baseline(user_id,n,stats jsonb,updated_at)` + `global_baseline(id,n,stats jsonb)` — stats = {피처:{mean,std,sum,sumsq}}.
- **이 패키지**: `kbd_personal_baseline` + `kbd_global_seed` (mean_json/std_json 분리).
- 둘 다 같은 개념. **기존 테이블 재사용을 원하면** kbd_baseline.py(쓰기)·kbd_personalize.py(읽기)의 테이블명·stats 구조만 거기 맞추면 됨. 어느 쪽으로 통일할지 회의에서 정하면 반영.

## 공통
- `user_id`(CP-xxxxxxxx)는 windows·ppg_measure·S3 경로에서 동일. 조인·융합의 키.
- S3 원파형: `s3://<S3_BUCKET>/raw/ppg-waveforms/<user_id>/<measurement_id>.json`, 포인터 = `ppg_measure.s3_key`.
