@echo off
REM 개인 HRV 기준선 배치 — Windows 작업 스케줄러에 매일 1회로 등록
cd /d "%~dp0"
python build_hrv_baselines.py >> baseline.log 2>&1
