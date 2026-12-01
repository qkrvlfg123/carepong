# API · DB 명세 (요약)

## API (DA 파트)
- POST /v1/windows — 1분 창 업로드 → stress_score·level·prompt 응답
- POST /v1/self-reports — 자가보고(라벨): yesno·level_1to5·trigger·status·latency
- GET /v1/config — 정책값: 컷 50/63·하루 5\~8회·1시간 텀·고정 보충·08:30\~18:30

## DB
- windows(window_id PK, user_id, session_id, window_start, stress_score, model_version)
- self_reports(report_id PK, window_id FK, yesno, level_1to5, status, latency_sec)
- (user_id, window_start) 복합 인덱스 · self_reports.window_id → windows FK

상세: 별첨 엑셀 명세서
