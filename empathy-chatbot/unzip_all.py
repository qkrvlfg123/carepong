# -*- coding: utf-8 -*-
"""
AI허브 '공감형 대화' 데이터 전체 압축 해제 스크립트
- Training/Validation, 원천데이터/라벨링데이터로 나뉘어 있고
- 전부 zip (+ 분할압축 .zip.part*, + zip 안에 또 zip 중첩) 가능성 있음
- 이 스크립트는 그 구조를 자동으로 끝까지 풀어줌

사용법:
  python unzip_all.py --root "데이터가_있는_폴더경로"
  (--root 생략하면 현재 폴더 기준)

동작:
  1) 분할압축(.zip.part001 ...)이 있으면 먼저 하나로 병합
  2) 모든 .zip을 각자 이름의 폴더에 해제
  3) 해제 후 또 .zip이 나오면 반복해서 끝까지 해제 (중첩 대응)
  4) 한글 파일명 깨짐(cp437/cp949) 자동 보정 시도
"""

import argparse
import os
import re
import shutil
import zipfile
from pathlib import Path


def fix_korean_name(name: str) -> str:
    """zip 내부 한글 파일명이 깨져 나올 때 cp437->cp949 복원 시도."""
    try:
        return name.encode("cp437").decode("cp949")
    except Exception:
        return name


def merge_split_parts(root: Path):
    """.zip.part001, .part002 ... 형태의 분할압축을 하나의 .zip으로 병합."""
    # 예: data.zip.part001 -> data.zip
    part_pat = re.compile(r"^(.*\.zip)\.part\d+$", re.IGNORECASE)
    groups = {}
    for p in root.rglob("*"):
        if p.is_file():
            m = part_pat.match(p.name)
            if m:
                base = p.with_name(m.group(1))  # 합쳐질 최종 zip 경로
                groups.setdefault(str(base), []).append(p)

    for base_str, parts in groups.items():
        base = Path(base_str)
        if base.exists():
            print(f"[병합 건너뜀] 이미 존재: {base.name}")
            continue
        parts_sorted = sorted(parts, key=lambda x: x.name)  # part001, 002 순
        print(f"[병합] {base.name}  <-  {len(parts_sorted)}개 조각")
        with open(base, "wb") as out:
            for part in parts_sorted:
                with open(part, "rb") as f:
                    shutil.copyfileobj(f, out)
        # 병합 성공 시 조각 삭제(용량 절약). 남기고 싶으면 아래 두 줄 주석.
        for part in parts_sorted:
            part.unlink()


def extract_one(zip_path: Path) -> bool:
    """zip 하나를 같은 이름 폴더에 해제. 성공하면 True."""
    out_dir = zip_path.with_suffix("")  # data.zip -> data/
    if out_dir.exists() and any(out_dir.iterdir()):
        # 이미 풀려 있으면 skip
        return False
    out_dir.mkdir(parents=True, exist_ok=True)
    try:
        with zipfile.ZipFile(zip_path) as zf:
            for info in zf.infolist():
                fixed = fix_korean_name(info.filename).lstrip("/\\")
                target = out_dir / fixed
                # 경로가 out_dir 밖으로 나가면(절대경로, ../ 등) 건너뜀
                if not target.resolve().is_relative_to(out_dir.resolve()):
                    print(f"[건너뜀-위험경로] {zip_path.name}: {info.filename}")
                    continue
                if info.is_dir():
                    target.mkdir(parents=True, exist_ok=True)
                    continue
                target.parent.mkdir(parents=True, exist_ok=True)
                with zf.open(info) as src, open(target, "wb") as dst:
                    shutil.copyfileobj(src, dst)
        print(f"[해제완료] {zip_path.name}  ->  {out_dir.name}/")
        return True
    except zipfile.BadZipFile:
        print(f"[에러-손상된zip] {zip_path.name}  (분할압축이 덜 병합됐을 수 있음)")
        return False
    except Exception as e:
        print(f"[에러] {zip_path.name}: {e}")
        return False


def extract_all_recursive(root: Path, max_rounds: int = 10):
    """더 이상 풀 zip이 없을 때까지 반복(중첩 zip 대응)."""
    for rnd in range(1, max_rounds + 1):
        zips = [p for p in root.rglob("*.zip") if p.is_file()]
        if not zips:
            print(f"[완료] 더 풀 zip 없음 (라운드 {rnd-1}에서 종료)")
            return
        print(f"\n===== 라운드 {rnd}: zip {len(zips)}개 발견 =====")
        any_done = False
        for z in zips:
            if extract_one(z):
                any_done = True
        if not any_done:
            print(f"[완료] 더 해제할 게 없음 (라운드 {rnd})")
            return
    print(f"[주의] 최대 라운드({max_rounds}) 도달 — 중첩이 더 깊을 수 있으니 확인 필요")


def summarize(root: Path):
    """해제 결과 요약: json/tsv 파일 몇 개 나왔는지."""
    jsons = list(root.rglob("*.json"))
    tsvs = list(root.rglob("*.tsv"))
    csvs = list(root.rglob("*.csv"))
    print("\n===== 결과 요약 =====")
    print(f"  JSON 파일: {len(jsons)}개")
    print(f"  TSV  파일: {len(tsvs)}개")
    print(f"  CSV  파일: {len(csvs)}개")
    if jsons:
        print(f"  예시 JSON: {jsons[0]}")
    if tsvs:
        print(f"  예시 TSV : {tsvs[0]}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=".", help="압축파일들이 있는 최상위 폴더")
    ap.add_argument("--max_rounds", type=int, default=10)
    args = ap.parse_args()

    root = Path(args.root).resolve()
    print(f"[대상 폴더] {root}\n")

    print("----- 1단계: 분할압축 병합 -----")
    merge_split_parts(root)

    print("\n----- 2단계: 전체 zip 재귀 해제 -----")
    extract_all_recursive(root, args.max_rounds)

    summarize(root)
    print("\n끝! 위 '예시 JSON' 경로로 파일 하나 열어서 구조 확인하면 돼.")


if __name__ == "__main__":
    main()
