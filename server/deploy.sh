#!/usr/bin/env bash
# deploy.sh — S3에서 PPG(HRV) 서빙 패키지 받기 → 압축 풀기 → uvicorn 서빙 (EC2)
# 사전: AWS CLI, EC2 IAM 역할(S3 GetObject + PutObject, RDS 접근), Python 3.11+
# 처음 한 번: APP_DIR/.env 를 채워 둘 것 (.env.example 참고, 이 스크립트가 없으면 만들어 주고 멈춤)
set -euo pipefail

# ▼▼ 환경변수로 넣을 곳: 버킷 · 패키지 키 · 포트 ▼▼
# 실제 버킷 이름은 레포에 두지 않고 환경변수로 주입한다.
#   예: S3_BUCKET=<your-bucket-name> bash deploy.sh
S3_BUCKET="${S3_BUCKET:?S3_BUCKET 환경변수를 설정한다 (원파형·모델 버킷 이름)}"
S3_MODEL_KEY="${S3_MODEL_KEY:-models/carepong_ppg_hrv_v5_2026-10-24.zip}"
S3_MODEL_URI="s3://${S3_BUCKET}/${S3_MODEL_KEY}"
PORT="${PORT:-8002}"
# ▲▲ ─────────────────────────────── ▲▲

APP_DIR="${APP_DIR:-$HOME/carepong-ppg}"      # 풀 위치 (.env·venv도 여기)
PYTHON="${PYTHON:-python3.11}"               # Amazon Linux 2023: sudo dnf install -y python3.11

mkdir -p "$APP_DIR"
cd "$APP_DIR"

echo "[1/4] S3에서 패키지 받기: $S3_MODEL_URI"
aws s3 cp "$S3_MODEL_URI" package.zip

echo "[2/4] 압축 풀기 → $APP_DIR (기존 .env는 유지)"
"$PYTHON" -m zipfile -e package.zip .

if [ ! -f .env ]; then
  cp .env.example .env
  echo "[중단] $APP_DIR/.env 를 만들었습니다. DB_*·PPG_S3_BUCKET 값을 채운 뒤 다시 실행하세요."
  exit 1
fi

echo "[3/4] 가상환경·라이브러리 설치"
[ -d .venv ] || "$PYTHON" -m venv .venv
BIN=.venv/bin; [ -d .venv/Scripts ] && BIN=.venv/Scripts   # (Windows 테스트용)
"$BIN/python" -m pip install -q --upgrade pip
"$BIN/python" -m pip install -q -r requirements-serve.txt

echo "[4/4] 서빙 시작: http://0.0.0.0:$PORT  (확인: curl localhost:$PORT/health)"
exec "$BIN/python" -m uvicorn server_rds:app --host 0.0.0.0 --port "$PORT"
