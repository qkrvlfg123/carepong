#!/usr/bin/env bash
# =============================================================
# 케어퐁 감정 분류기 — S3에서 모델 받아 서빙하는 배포 스크립트
# -------------------------------------------------------------
# 서버 담당자: 아래 [설정]의 S3_ZIP 경로만 실제 값으로 바꾸고 실행하세요.
#   $ bash deploy.sh
#
# 사전 조건:
#   1) AWS CLI 설치 (aws --version 으로 확인)
#   2) EC2에 S3 읽기 권한  — IAM 역할에 s3:GetObject, 또는 aws configure로 키 설정
#   3) 같은 폴더에 predict.py · serve.py · requirements.txt 존재
# =============================================================
set -euo pipefail

# ── [설정] 여기만 바꾸면 됨 ───────────────────────────────────
S3_ZIP="s3://<버킷명>/models/emotion_model_v1_2026-10-21.zip"   # 모델 zip의 S3 경로
MODEL_DIR="./emotion_model"   # 압축 풀 위치 (predict.py의 MODEL_DIR 값과 일치시킬 것)
PORT=8001                     # 서빙 포트
# ────────────────────────────────────────────────────────────

echo "① S3에서 모델 다운로드: $S3_ZIP"
aws s3 cp "$S3_ZIP" ./_model.zip

echo "② 압축 해제 → $MODEL_DIR"
rm -rf "$MODEL_DIR"
mkdir -p "$MODEL_DIR"
unzip -o ./_model.zip -d "$MODEL_DIR"

# zip 안에 폴더가 한 겹 더 들어있는 경우(예: emotion_model/emotion_model/...) 경로 보정
if [ ! -f "$MODEL_DIR/config.json" ]; then
  inner="$(find "$MODEL_DIR" -maxdepth 2 -name config.json | head -1 || true)"
  if [ -n "$inner" ]; then
    MODEL_DIR="$(dirname "$inner")"
  fi
fi
echo "   실제 모델 경로: $MODEL_DIR"

# 필수 파일 확인 (없으면 중단)
for f in config.json model.safetensors tokenizer.json tokenizer_config.json; do
  if [ ! -f "$MODEL_DIR/$f" ]; then
    echo "   ⚠ 경고: $MODEL_DIR/$f 없음 — zip 구성을 확인하세요."
  fi
done

echo "③ 의존성 설치"
pip install torch --index-url https://download.pytorch.org/whl/cpu
pip install -r requirements.txt

echo "④ 서버 실행 (포트 $PORT)"
# predict.py가 환경변수 MODEL_DIR을 읽도록 돼 있으면 아래 export가 적용됨.
# 하드코딩돼 있으면 predict.py 상단의 MODEL_DIR 값을 위 경로와 동일하게 맞추세요.
export MODEL_DIR
uvicorn serve:app --host 0.0.0.0 --port "$PORT"

# 끝. 이후 POST /classify 요청마다는 S3를 다시 건드리지 않고,
# 메모리에 로드된 모델로 바로 추론합니다. (①~③은 배포 시 1회만)
