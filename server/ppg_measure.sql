-- ppg_measure — 2차 손가락 PPG(HRV) 측정 1회 = 1행 (PostgreSQL / RDS)
-- 규격: docs/2차_모델입출력규격_HRV.md 3-1. 1차 키보드 테이블과 user_id로 조인.

CREATE TABLE IF NOT EXISTS ppg_measure (
    -- 식별
    id               varchar(12)  PRIMARY KEY,          -- measurement_id
    user_id          varchar(64)  NOT NULL,             -- 1차와 동일 ID (조인 키)
    "timestamp"      timestamptz  NOT NULL,             -- 측정 시각
    "trigger"        varchar(16),                       -- manual / overload / morning
    -- 주관
    self_ox          varchar(4),                        -- o / x
    self_level       smallint,                          -- 1~5
    attempt          smallint,                          -- 재측정 회차
    -- HRV (status=ok일 때만, 나머지는 NULL)
    mean_hr          real,                              -- bpm  ★모델
    rmssd            real,                              -- ms   ★모델
    sdnn             real,                              -- ms   ★모델
    pnn50            real,                              -- %    ★모델
    mean_rr          real,                              -- ms
    sd1              real,                              -- ms
    sd2              real,                              -- ms
    lf               real,                              -- 비표준 단위(상대 비교만)
    hf               real,                              -- 비표준 단위
    lf_hf            real,                              -- 비율 (hf=0이면 NULL)
    lf_reliable      boolean,                           -- 60초 측정은 항상 false
    record_seconds   real,                              -- 첫~마지막 박동 길이(초)
    -- 품질 (SQI·meta)
    skew_sqi         real,                              -- 왜도 (>0 통과)
    band_power_ratio real,                              -- 심박대역 비율 (>0.5 통과)
    hr_spectral_est  real,                              -- 스펙트럼 추정 심박(bpm)
    n_beats          integer,                           -- 박동 수
    removed_ratio    real,                              -- 아티팩트 보간 비율 (>0.3이면 reject)
    -- 판정
    score            smallint,                          -- 0~100
    verdict          varchar(8),                        -- deny / observe / confirm
    grade            varchar(8),                        -- 저 / 관찰 / 고 (경계 38.5 / 65.7)
    used_reference   varchar(12),                       -- personal / coldstart
    model_version    varchar(32),                       -- base-v5-maus-hr-60s
    -- 메타
    fps              real,
    n_samples        integer,                           -- 원파형 길이
    status           text,                              -- ok / low_quality / insufficient_beats / error:...
    -- 원파형 포인터
    s3_key           text                               -- raw/ppg-waveforms/<user_id>/<measurement_id>.json
);

CREATE INDEX IF NOT EXISTS idx_ppg_measure_user_id ON ppg_measure (user_id);
