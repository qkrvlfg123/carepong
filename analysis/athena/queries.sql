-- ============================================================
-- Athena 데이터 품질 교차검증 (운영 처리 테이블 window_features)
-- 데이터 원본: AwsDataCatalog / carepong_analytics / window_features (S3 + Glue)
-- 엔진: Trino/Presto (Amazon Athena)
-- 보고서 §3.1.1
-- ============================================================

-- ① 중복 전수 집계 : (person_id, 분 단위)로 묶어 전체 vs 고유 vs 중복
--    결과: total 140,560 / unique 32,682 / duplicate 107,878 / dup_pct 76.7% / max 421
WITH per_min AS (
  SELECT person_id,
         substr(cast(window_start AS varchar), 1, 16) AS minute,  -- 'YYYY-MM-DD HH:MM'
         count(*) AS cnt
  FROM window_features
  GROUP BY 1, 2
)
SELECT sum(cnt)                                        AS total,
       count(*)                                        AS unique_person_min,
       sum(cnt) - count(*)                             AS duplicate,
       round(100.0 * (sum(cnt) - count(*)) / sum(cnt), 1) AS dup_pct,
       max(cnt)                                        AS max_per_minute
FROM per_min;

-- ② 품질 상태 분포 : 각 레코드의 quality_status 집계
--    결과: 전체가 partial_timing|unverified_calc_version (100%),
--          partial_dynamics 32.6%, overlapping_start 26.8%, missing_or_unmatched_wd 6.1%
SELECT quality_status, count(*) AS n
FROM window_features
GROUP BY 1
ORDER BY n DESC;

-- ③ 사용자별 분포 : 창 수 · 평균 활동량 (상위 20명)
--    결과: 상위 3명이 전체 창의 93%, 그러나 평균 타이핑은 최저(1.7~3.1)
--          실제 활성 유저(avg 22~27)는 창 46~107개 → 창수와 입력량 역상관
SELECT person_id,
       count(*)                 AS n_windows,
       round(avg(snkeystrokes), 1) AS avg_typing,
       round(avg(snmouseact),   1) AS avg_mouse
FROM window_features
GROUP BY 1
ORDER BY n_windows DESC
LIMIT 20;
