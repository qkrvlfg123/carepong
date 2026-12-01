# ====================================================================
# 케어퐁 감정분류 - 모델/데이터 비교 실험 자동 실행 (4개, 시드 42)
# 실행: PowerShell에서  .\run_experiments.ps1
# 끝나면 results\experiments_summary.csv 에 다 쌓임
# 약 4~5시간. 걸어놓고 딴 일 하면 됨.
# ====================================================================
$env:KMP_DUPLICATE_LIB_OK = "TRUE"
$ErrorActionPreference = "Continue"   # 하나 실패해도 다음 실험 계속

# 감성대화말뭉치 JSON 경로 (합치기용)
$corpus = "018.감성대화\Training_221115_add\라벨링데이터\감성대화말뭉치(최종데이터)_Training\감성대화말뭉치(최종데이터)_Training.json"

Write-Host "`n======== [1/3] KcELECTRA, 공감형만 ========" -ForegroundColor Cyan
python train_empathy_v4.py --data_root "." --label_mode emotion6 --model "beomi/KcELECTRA-base-v2022" --seed 42

Write-Host "`n======== [2/3] KcELECTRA, 공감형+말뭉치 ========" -ForegroundColor Cyan
python train_empathy_v4.py --data_root "." --label_mode emotion6 --model "beomi/KcELECTRA-base-v2022" --seed 42 --aihub_corpus $corpus

Write-Host "`n======== [3/3] KLUE/BERT, 공감형+말뭉치 ========" -ForegroundColor Cyan
python train_empathy_v4.py --data_root "." --label_mode emotion6 --model "klue/bert-base" --seed 42 --aihub_corpus $corpus

Write-Host "`n======================================================" -ForegroundColor Green
Write-Host " 전부 끝! results\experiments_summary.csv 열어서 비교하세요." -ForegroundColor Green
Write-Host " (어제 KLUE/BERT 공감형만 = AUC 0.9255 가 기준점)" -ForegroundColor Green
Write-Host "======================================================" -ForegroundColor Green
