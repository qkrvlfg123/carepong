-- ============================================================
-- 케어퐁 2차 자동화 — RDS 테이블 DDL (PostgreSQL)
-- 적용: psql "$DATABASE_URL" -f schema/ddl.sql   (또는 DBeaver 등에서 실행)
-- ============================================================

-- ① 키보드 개인 기준선 (kbd_baseline.py 가 새벽 배치로 upsert) ----------
CREATE TABLE IF NOT EXISTS kbd_personal_baseline (
  user_id    varchar(64) PRIMARY KEY,
  n          integer,            -- 쌓인 활동 창 수 (개인화 비중 w 계산에 사용)
  mean_json  jsonb,              -- {피처: 개인 평균}
  std_json   jsonb,              -- {피처: 개인 표준편차}
  updated_at timestamptz
);

-- ② 키보드 전체 공통 기준선(콜드스타트 시드) -----------------------------
CREATE TABLE IF NOT EXISTS kbd_global_seed (
  id         smallint PRIMARY KEY DEFAULT 1,
  mean_json  jsonb,              -- {피처: 전체 평균} (1인1표)
  std_json   jsonb,              -- {피처: 전체 표준편차}
  k          integer,            -- shrinkage 반반 지점(기본 300)
  updated_at timestamptz
);

-- ③ HRV 측정 저장 (2차 PPG). 서빙/판정이 이 테이블을 읽음 -----------------
--    grade='저' & status='ok' 인 건이 그 유저의 '안정(baseline)' HRV.
CREATE TABLE IF NOT EXISTS ppg_measure (
  id          bigserial PRIMARY KEY,
  user_id     varchar(64) NOT NULL,          -- CP-xxxxxxxx (windows 와 동일 조인키)
  measured_at timestamptz NOT NULL,
  status      varchar(16) NOT NULL,          -- ok | noise | too_short | fail
  grade       varchar(8),                    -- 저 | 중 | 고 (안정/보통/긴장)
  mean_hr     double precision,
  rmssd       double precision,
  sdnn        double precision,
  pnn50       double precision,
  raw_s3_key  text                           -- 원파형 S3 경로(선택)
);
CREATE INDEX IF NOT EXISTS ix_ppg_user_time   ON ppg_measure (user_id, measured_at DESC);
CREATE INDEX IF NOT EXISTS ix_ppg_user_calm   ON ppg_measure (user_id) WHERE status='ok' AND grade='저';

-- ④ (선택) HRV 개인 기준선 모니터링 (build_hrv_baselines.py) --------------
CREATE TABLE IF NOT EXISTS hrv_personal_baseline (
  user_id    varchar(64) PRIMARY KEY,
  n_calm     integer,
  mean_json  jsonb,
  std_json   jsonb,
  updated_at timestamptz
);
