# -*- coding: utf-8 -*-
"""
label_validity.py — 자가보고 라벨 유효성 플래그 + status 집계
=============================================================
[무엇] 팝업 응답(self_reports)에 대해
       ① 표시→응답 지연으로 '15분 유효창' 플래그(valid_label),
       ② status 4종(answered/pending/dismissed/ignored) 순응률 집계.
       학습셋 구성·순응 분석에서 공용으로 씀.

[왜 — 재설계 근거]
  · EMA(경험표집)는 "그 순간"을 묻는 조사 → 늦게 답하면 회상 편향(Shiffman·Stone).
    실제 응답 95%가 15분 이내라, 15분 넘은 응답은 학습에서 제외(플래그로 관리).
  · status는 answered만 보면 순응률·이탈을 못 봄 → 4종 전부 저장·집계.

[컬럼 가정] self_reports(user_id, shown_at timestamptz, answered_at timestamptz,
            status text, trigger text, answer_bool bool, answer_score int)
            ※ 실제 스키마와 다르면 COL_* 만 맞출 것.
"""
import os

VALID_WINDOW_MIN = 15               # 유효 응답 지연 상한(분)
STATUS_ALL = ("answered", "pending", "dismissed", "ignored")

COL_SHOWN  = "shown_at"
COL_ANS    = "answered_at"
COL_STATUS = "status"


def is_valid_label(shown_at, answered_at, limit_min=VALID_WINDOW_MIN):
    """표시→응답 지연이 limit_min 이내면 True. 미응답(answered_at None)은 False."""
    if shown_at is None or answered_at is None:
        return False
    delay_sec = (answered_at - shown_at).total_seconds()
    return 0 <= delay_sec <= limit_min * 60


def compliance_rates(rows):
    """
    rows = [(status, ...)] → status별 건수·비율 dict.
    순응률 = answered / (전체). 이탈 = dismissed+ignored 비율.
    """
    from collections import Counter
    c = Counter(str(r[0]).lower() for r in rows)
    total = sum(c.values()) or 1
    out = {s: c.get(s, 0) for s in STATUS_ALL}
    out["total"] = total
    out["answer_rate"] = round(c.get("answered", 0) / total, 3)
    out["dropout_rate"] = round((c.get("dismissed", 0) + c.get("ignored", 0)) / total, 3)
    return out


def build_training_labels(conn):
    """
    학습셋용 라벨 추출: random+spike 트리거 & 15분 유효 응답만.
    반환: [(user_id, trigger, answer_bool, shown_at)] (valid_label=True 만).
    """
    with conn.cursor() as cur:
        cur.execute(
            f"SELECT user_id, trigger, answer_bool, {COL_SHOWN}, {COL_ANS}, {COL_STATUS} "
            f"FROM self_reports WHERE trigger IN ('random','spike')")
        rows = cur.fetchall()
    out = []
    for uid, trig, ans, shown, answered, status in rows:
        if str(status).lower() != "answered":
            continue
        if not is_valid_label(shown, answered):
            continue
        out.append((str(uid), trig, bool(ans), shown))
    return out


if __name__ == "__main__":
    import psycopg2
    host = os.environ.get("DB_HOST", "").strip()
    if not host:
        raise SystemExit("DB_HOST 미설정")
    conn = psycopg2.connect(host=host, port=int(os.environ.get("DB_PORT", "5432") or 5432),
        dbname=os.environ.get("DB_NAME", ""), user=os.environ.get("DB_USER", ""),
        password=os.environ.get("DB_PASSWORD", ""))
    with conn.cursor() as cur:
        cur.execute(f"SELECT {COL_STATUS} FROM self_reports")
        rate = compliance_rates(cur.fetchall())
    print("순응률 집계:", rate)
    print("유효 학습 라벨 수:", len(build_training_labels(conn)))
    conn.close()
