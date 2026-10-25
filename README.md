# 케어퐁 2차 — 파이프라인 자동화 코드

1차 재분석 결과를 반영한 2차 서빙/개인화 자동화 코드 모음.
핵심 원리는 하나: **데이터가 쌓일수록(n↑) 전체 평균 → 본인 기준으로 자동 이동**
(`w = n/(n+k)`, shrinkage). 재배포·버전업 없이 자동 정교화.

```
carepong-automation/
├─ preprocess/                 # 공용 전처리(재설계 반영)
│  ├─ dedup_aggregate.py       #  · 분단위 중복제거 + 직전 30분 집계
│  └─ label_validity.py        #  · 15분 유효창 플래그 + status 4종 순응률
├─ keyboard/                   # 1차 과부하(키·마우스)
│  ├─ kbd_baseline.py          #  · [배치/새벽] 개인·전체 기준선 → RDS 저장
│  ├─ kbd_personalize.py       #  · [실시간] 직전 30분 → shrinkage 변환 → 모델 입력
│  └─ run_kbd_baseline.sh      #  · cron 래퍼
├─ hrv/                        # 2차 스트레스(손가락 PPG)
│  ├─ hrv_baseline.py          #  · [실시간] 그 유저 안정 HRV 조회
│  ├─ stress_judge.py          #  · [실시간] shrinkage 판정(confirm/observe/deny)
│  ├─ build_hrv_baselines.py   #  · [선택/배치] 개인 기준선 모니터링
│  └─ run_hrv_baseline.sh
├─ schema/ddl.sql              # RDS 테이블(kbd_*, ppg_measure) 생성
├─ deploy/crontab.txt          # cron 등록 예시
├─ .env.example                # DB 접속 환경변수 템플릿
└─ .gitignore                  # .env / *.pem / *.pkl 제외
```

## 공통 공식 (키보드·HRV 동일)
```
w = n / (n + k)                        # 개인 비중 (0~1)
μ_eff = w·개인평균 + (1−w)·전체평균       # 중심은 서서히 개인 쪽으로
z = (x − μ_eff) / 전체공통표준편차         # 스케일은 전체 공통 (개인 std로 나누면 역효과)
```
- 키보드 `k=300`(활동 ~2일 반반), HRV `k=10`(안정측정 ~10회 반반).
- `n=0`(신규 유저) → `w=0` → 전체 평균(콜드스타트). 신규 ID 발급돼도 자동 적용.

## 적용 순서 (요약)
1. **스키마**: `psql ... -f schema/ddl.sql` — 테이블 생성.
2. **환경변수**: `cp .env.example .env` 후 RDS 접속 정보 입력.
3. **키보드 서빙**: 모델 점수 직전에 `kbd_personalize.get_personalized_features(user_id)` 1줄 연결.
4. **키보드 배치**: `deploy/crontab.txt` 등록(새벽 1회) — 전체 공통 시드 먼저 1회 수동 실행.
5. **HRV 서빙**: PPG 서버에서 `hrv_baseline.get_personal_calm_hrv` + `stress_judge.judge_stress` 호출(이미 PPG repo main 반영).
6. 데이터가 쌓이면 끝. 이후는 자동.

> 자세한 배포 위치·방법(S3/EC2/RDS 어디에 뭘 넣는지)은 **[DEPLOY.md](DEPLOY.md)** 참조.
> 운영 주의: `.env`, `*.pem` 절대 커밋 금지(.gitignore 처리). DB 접근은 보안그룹에서 서버 IP만 허용.
