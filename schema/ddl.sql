-- ============================================================
-- 케어퐁 2차 자동화 — RDS 테이블 DDL (PostgreSQL)
-- 적용: psql "$DATABASE_URL" -f schema/ddl.sql
-- ※ 실제 스키마와 대조는 schema/SCHEMA-NOTES.md 참고 (확인된 컬럼명 기준으로 작성함).
-- ============================================================

-- ── 키보드(1차) 개인화 기준선 ──────────────────────────────
-- ⚠ 결정사항: 팀 기존 설계(carepong_baseline.sql)에는 user_baseline / global_baseline
--   (stats jsonb = {피처:{mean,std,sum,sumsq}}) 이 이미 정의돼 있음.
--   이 패키지는 아래 kbd_* 로 분리 생성했는데, 기존 테이블을 재사용하려면
--   kbd_baseline.py/kbd_personalize.py 의 테이블명·stats 구조만 맞추면 됨(SCHEMA-NOTES 참고).
CREATE TABLE IF NOT EXISTS kbd_personal_baseline (
  user_id    varchar(64) PRIMARY KEY,
  n          integer,            -- 쌓인 활동 창 수 (개인화 비중 w 계산)
  mean_json  jsonb,              -- {피처: 개인 평균}
  std_json   jsonb,              -- {피처: 개인 표준편차}
  updated_at timestamptz
);
CREATE TABLE IF NOT EXISTS kbd_global_seed (
  id         smallint PRIMARY KEY DEFAULT 1,
  mean_json  jsonb,              -- {피처: 전체 평균} (1인1표)
  std_json   jsonb,              -- {피처: 전체 표준편차}
  k          integer,            -- shrinkage 반반 지점(기본 300)
  updated_at timestamptz
);

-- ── HRV(2차) 측정 저장 ─────────────────────────────────────
-- ★ 실제 운영 스키마(handoff-2cha-deploy 기준). 컬럼명 timestamp·s3_key 주의.
--   HRV 개인화 서버가 status='ok' AND grade='저' 를 '안정(baseline)'으로 조회.
CREATE TABLE IF NOT EXISTS ppg_measure (
  id             varchar(12) PRIMARY KEY,   -- measurement_id
  user_id        varchar(64) NOT NULL,      -- 1차 키보드와 동일 ID (조인 키)
  timestamp      timestamptz NOT NULL,      -- ← measured_at 아님
  trigger        varchar(16),               -- manual/overload/morning
  self_ox        varchar(4),                -- o/x
  self_level     smallint,                  -- 1~5
  attempt        smallint,
  -- HRV (전체 저장: 모델 4피처 + 분석 확장분)
  mean_hr  real, rmssd real, sdnn real, pnn50 real,   -- 모델 4피처
  mean_rr  real, sd1 real,  sd2 real,
  lf real, hf real, lf_hf real, lf_reliable boolean,
  record_seconds real,
  -- 품질
  skew_sqi real, band_power_ratio real, hr_spectral_est real,
  n_beats integer, removed_ratio real,
  -- 판정
  score smallint, verdict varchar(8),        -- deny/observe/confirm
  grade varchar(8),                          -- 저/관찰/고  ← 안정 조회에 필수
  used_reference varchar(12),                -- personal/coldstart
  model_version varchar(32),
  -- 메타
  fps real, n_samples integer, status text,  -- ok/low_quality/insufficient_beats
  s3_key text                                -- 원파형 S3 위치 (raw_s3_key 아님)
);
CREATE INDEX IF NOT EXISTS ix_ppg_calm    ON ppg_measure (user_id, grade, status);
CREATE INDEX IF NOT EXISTS ix_ppg_user_ts ON ppg_measure (user_id, timestamp);

-- ── (선택) HRV 개인 기준선 모니터링 캐시 (build_hrv_baselines.py) ──
CREATE TABLE IF NOT EXISTS ppg_personal_baseline (
  user_id varchar(64) PRIMARY KEY,
  n_calm  integer,
  mean_hr_mu real, mean_hr_sd real,  rmssd_mu real, rmssd_sd real,
  sdnn_mu real, sdnn_sd real,  pnn50_mu real, pnn50_sd real,
  used_reference varchar(12), updated_at timestamptz
);
