# -*- coding: utf-8 -*-
"""
학습 결과 폴더에서 '서빙에 필요한 파일만' 추려 emotion_model/ 로 모아주는 스크립트.

사용법 (네 PC에서):
    python collect_model_files.py "학습결과폴더경로"
    예) python collect_model_files.py ".\\results\\kcelectra"
        python collect_model_files.py "C:\\Users\\me\\프로젝트\\output"

- 폴더 루트에 모델이 없고 checkpoint-1234 같은 하위 폴더만 있으면, 가장 최신 체크포인트에서 자동으로 찾음.
- 서빙에 불필요한 학습 중간 파일(optimizer.pt, trainer_state.json 등)은 복사하지 않음.
- 끝에 '필요한 파일 다 있는지' 검증해서 알려줌.
"""

import re
import shutil
import sys
from pathlib import Path

# 서빙에 필요한 파일 (있는 것만 복사)
KEEP = [
    "config.json",
    "model.safetensors", "pytorch_model.bin",      # 가중치 (둘 중 하나)
    "tokenizer.json", "tokenizer_config.json",
    "vocab.txt", "special_tokens_map.json",
    "added_tokens.json", "tokenizer.model", "merges.txt",  # 있으면 포함
]
REQUIRED = ["config.json", "tokenizer_config.json", "vocab.txt", "special_tokens_map.json"]
WEIGHTS = ["model.safetensors", "pytorch_model.bin"]  # 이 중 하나는 꼭 있어야 함


def find_model_dir(src: Path) -> Path:
    """루트에 config.json 있으면 그걸로, 없으면 최신 checkpoint-* 에서 찾음."""
    if (src / "config.json").exists():
        return src
    cks = [p for p in src.glob("checkpoint-*") if p.is_dir()]
    if cks:
        def step(p):
            m = re.search(r"checkpoint-(\d+)", p.name)
            return int(m.group(1)) if m else -1
        latest = max(cks, key=step)
        if (latest / "config.json").exists():
            print(f"[info] 루트에 모델이 없어 최신 체크포인트 사용: {latest.name}")
            return latest
    return src


def main():
    if len(sys.argv) < 2:
        print('사용법: python collect_model_files.py "학습결과폴더경로"')
        sys.exit(1)

    src = find_model_dir(Path(sys.argv[1]).expanduser())
    if not src.exists():
        print(f"[오류] 폴더를 찾을 수 없음: {src}")
        sys.exit(1)

    out = Path("emotion_model")
    out.mkdir(exist_ok=True)

    copied = []
    for name in KEEP:
        f = src / name
        if f.exists():
            shutil.copy2(f, out / name)
            copied.append(name)

    print(f"\n[원본]      {src}")
    print(f"[정리 위치] {out.resolve()}")
    print("[복사한 파일]")
    for c in copied:
        print("   +", c)
    if not copied:
        print("   (복사된 파일 없음 — 경로가 맞는지 확인하세요)")

    # 검증
    missing = [r for r in REQUIRED if not (out / r).exists()]
    weights_ok = any((out / w).exists() for w in WEIGHTS)

    print("\n[검증]")
    if missing:
        print("   ! 빠진 필수 파일:", missing)
    if not weights_ok:
        print("   ! 가중치 없음 — model.safetensors 또는 pytorch_model.bin 필요")
    if not missing and weights_ok:
        print("   OK — 서빙에 필요한 파일이 다 있음.")
        print("   → 이제 emotion_model 폴더를 zip 해서 S3에 올리면 됩니다.")
    else:
        print("   → 원본 폴더 경로가 맞는지 확인하거나,")
        print("     학습 환경에서 model.save_pretrained('emotion_model') /")
        print("     tokenizer.save_pretrained('emotion_model') 로 다시 저장하세요.")


if __name__ == "__main__":
    main()
