# -*- coding: utf-8 -*-
"""
dedup_aggregate.py — 1차 키보드 전처리: 분단위 중복제거 + 30분 집계 (배치·서빙 공용)
====================================================================================
[무엇] RDS `windows`(1분 창, 16피처 jsonb)에서
       ① 같은 user·같은 분(minute) 다중 전송을 1건으로 중복제거,
       ② 활동 창만 남겨 직전 30분 평균(16피처)을 만드는 함수.
       - 서빙(kbd_personalize)과 배치(kbd_baseline)가 같은 규칙을 쓰도록 여기로 모음.

[왜 — 재설계 근거]
  · 중복: raw의 44%가 "같은 사람·같은 분" 중복 → 안 지우면 누수·성능 부풀림.
  · 30분: 정신피로는 ~30분 누적(Trejo 2015), 과부하 알람 룰도 30분 → 라벨/집계 스케일 정합.
          1분 스냅샷은 노이즈 큼(AUC ~0.48=찍기), 30분 평균이 과부하 상태를 포착(~0.55).

[환경변수] DB_HOST/PORT/NAME/USER/PASSWORD
[컬럼 가정] windows(user_id, window_start timestamptz, features jsonb, activity_zero bool)
           ※ 실제 스키마와 다르면 COL_* 상수만 맞출 것.
"""
import os, json

FEATS = ['SnKeyStrokes','SnChars','SnSpecialKeys','SnDirectionKeys','SnErrorKeys',
         'SnShortcutKeys','SnSpaces','CharactersRatio','SnMouseAct','SnLeftClicked',
         'SnRightClicked','SnDoubleClicked','SnWheel','SnDragged','SnMouseDistance','ErrorKeyRatio']

# ── 스키마 매핑 (환경에 맞게 이 부분만 수정) ─────────────────────────────
COL_USER   = "user_id"
COL_TIME   = "window_start"     # 1분 창 시작 시각(timestamptz)
COL_FEATS  = "features"         # 16피처 jsonb
COL_ZERO   = "activity_zero"    # 무활동 여부(bool). 없으면 _is_activity()로 대체
WINDOW_MIN = 30                 # 집계 구간(분)


def db_connect():
    host = os.environ.get("DB_HOST", "").strip()
    if not host:
        return None
    import psycopg2
    return psycopg2.connect(
        host=host, port=int(os.environ.get("DB_PORT", "5432") or 5432),
        dbname=os.environ.get("DB_NAME", "").strip(),
        user=os.environ.get("DB_USER", "").strip(),
        password=os.environ.get("DB_PASSWORD", "").strip(),
        connect_timeout=10)


def expand_features(features):
    """features(jsonb dict/str) → 16피처 숫자 dict. 누락값은 None."""
    if isinstance(features, str):
        features = json.loads(features)
    return {f: (float(features[f]) if features.get(f) is not None else None) for f in FEATS}


def _is_activity(fdict):
    """activity_zero 컬럼이 없을 때 대체 판정: 키/마우스 어느 하나라도 활동이면 활동 창."""
    for f in ('SnKeyStrokes', 'SnMouseAct', 'SnChars', 'SnLeftClicked'):
        v = fdict.get(f)
        if v is not None and v > 0:
            return True
    return False


def dedup_minute(rows):
    """
    분단위 중복제거. rows = [(user_id, window_start(datetime), features)] →
    같은 (user, 분)이 여러 건이면 '가장 활동량 큰 1건'만 남김(빈 전송 섞임 방지).
    반환: 같은 형식의 리스트(중복 제거됨).
    """
    best = {}
    for uid, ts, feats in rows:
        key = (str(uid), ts.replace(second=0, microsecond=0))   # 분 단위 키
        fd = expand_features(feats)
        score = sum(v for f in ('SnKeyStrokes', 'SnMouseAct') if (v := fd.get(f)) is not None)
        if key not in best or score > best[key][0]:
            best[key] = (score, (uid, key[1], fd))
    return [v[1] for v in best.values()]


def aggregate_30min(cur, user_id, now_expr="now()"):
    """
    그 유저 직전 30분 활동 창 평균(16피처 dict). 중복제거 후 평균. 없으면 None.
    서빙에서 매 판정 직전 호출.
    """
    cur.execute(
        f"SELECT {COL_USER}, {COL_TIME}, {COL_FEATS} FROM windows "
        f"WHERE {COL_USER}=%s AND {COL_TIME} >= {now_expr} - interval '{WINDOW_MIN} minutes' "
        f"ORDER BY {COL_TIME} DESC",
        (user_id,))
    rows = cur.fetchall()
    if not rows:
        return None
    clean = dedup_minute(rows)                       # ① 분단위 중복제거
    acc = {f: [] for f in FEATS}
    for _uid, _ts, fd in clean:
        if not _is_activity(fd):                     # ② 활동 창만
            continue
        for f in FEATS:
            if fd[f] is not None:
                acc[f].append(fd[f])
    out = {f: (sum(v) / len(v)) for f, v in acc.items() if v}
    return out if len(out) == len(FEATS) else None


def iter_clean_activity_windows(conn, use_zero_col=True):
    """
    배치(kbd_baseline)용: 전체 windows를 분단위 중복제거 + 활동 창만 걸러
    (user_id, features_dict) 제너레이터로 반환.
    """
    with conn.cursor() as cur:
        cur.execute(f"SELECT {COL_USER}, {COL_TIME}, {COL_FEATS} FROM windows")
        rows = cur.fetchall()
    for uid, ts, fd in dedup_minute(rows):
        if use_zero_col:
            # activity_zero 컬럼을 신뢰하는 환경이면 별도 쿼리로 걸러도 됨.
            if not _is_activity(fd):
                continue
        elif not _is_activity(fd):
            continue
        if any(fd[f] is None for f in FEATS):
            continue
        yield str(uid), fd


if __name__ == "__main__":
    # 간단 점검: 직전 30분 집계 1명
    import sys
    conn = db_connect()
    if conn is None:
        raise SystemExit("DB_HOST 미설정 — .env 확인")
    uid = sys.argv[1] if len(sys.argv) > 1 else "CP-0A1B2C3D"
    with conn.cursor() as cur:
        agg = aggregate_30min(cur, uid)
    print(f"{uid} 직전 30분 집계:", {k: round(v, 2) for k, v in (agg or {}).items()} or "데이터 없음")
    conn.close()
