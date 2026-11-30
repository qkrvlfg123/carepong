[🇰🇷 한국어](#한국어) ｜ [🇬🇧 English](#english)

![HTML5](https://img.shields.io/badge/HTML5-E34F26?logo=html5&logoColor=white) ![JavaScript](https://img.shields.io/badge/JavaScript-F7DF1E?logo=javascript&logoColor=black) ![no framework](https://img.shields.io/badge/no%20framework-vanilla-success)

# carepong-ppg-web — 손가락 PPG 측정 웹

폰 카메라로 손가락 PPG를 60초 측정하는 모바일 웹 · Mobile web that captures 60-s finger PPG with a phone camera (CarePong Stage 2 front)

---

<a id="한국어"></a>
# 🇰🇷 한국어

## 개요

CarePong 2차 **손가락 PPG 측정 프론트**. 사용자가 QR로 이 페이지를 열어 폰 카메라에 손가락을 올리면 \~60초 PPG 원파형을 수집해 PPG 서버(`POST /measure`)로 전송하고, 반환된 스트레스 점수·판정(저/관찰/고)을 표시. 모델·판정은 서버([carepong-ppg-hrv](https://github.com/asiae-girls-2026/carepong-ppg-hrv))가 담당하며, 이 레포는 **측정 UI만** 포함.

전체 보고서: [keyboard-mouse-1st-modeling/docs/final_report.md](https://github.com/qkrvlfg123/keyboard-mouse-1st-modeling/blob/main/docs/final_report.md) — 이 레포는 보고서 **§6.3 측정웹(Vercel) + 서버 배포** 에 해당.

```mermaid
flowchart LR
    A["QR 스캔"] --> B["측정 웹 열림<br/>index.html"]
    B --> C["손가락 카메라에<br/>60초 측정"]
    C --> D["원파형 수집<br/>(프레임 → 밝기 시계열)"]
    D --> E["POST /measure<br/>(PPG 서버)"]
    E --> F["점수·판정 표시<br/>저/관찰/고"]
```

## 측정 흐름 · 서버 역할 분담

폰은 원파형 수집·전송만 하고 계산하지 않는다. 산출·판정·저장은 전부 서버(Render) 몫.

- `POST /measure` — 원파형 수신 → HRV 파생변수 산출 → 판정.
- 저장 — RDS `ppg_measure`에 결과 저장 + S3에 원파형 보관(`ppg-waveforms/<user_id>/<id>.json`). 원파형을 남기는 이유는 2차 분석 시 재계산 가능성 확보.
- `/health` — 모델·S3·DB 연결 상태 점검(배포 시 전부 true 확인).

## 측정 창 1분

- 사용자 순응(가만히 손끝을 대고 있기) 기준으로 1분이 현실적 상한.
- 동시에 시간영역 HRV(RMSSD·SDNN·pNN50)가 유의해지는 최소 시간이기도 하다.
- 주파수영역(LF·HF)은 1분 창에서 불안정해 쓰지 않는다.

## 성능 (모델 레포 소관)

판정 모델의 성능 수치는 이 레포가 아니라 서버 레포 소관 — LOSO AUC **0.722**(개인 안정기준이 쌓인 개인화 상한) · **0.579**(신규 사용자의 첫 측정, 콜드스타트). 산출·검증 내역은 [carepong-ppg-hrv](https://github.com/asiae-girls-2026/carepong-ppg-hrv) 참조.

## 폴더 구조

```
carepong-ppg-web/
└── index.html     # 측정 웹 단일 페이지 (측정 UI + 카메라 PPG 수집 + 서버 전송)
```

## 환경·기술 스택

- **언어.** HTML · CSS · JavaScript (프레임워크 없음, 단일 `index.html`)
- **측정.** `getUserMedia` 카메라 API → 프레임 밝기 시계열로 PPG 원파형 추출
- **폰트·아이콘.** Pretendard(CDN) · 아이콘 base64 인라인(외부 의존 최소화)
- **배포.** 정적 호스팅(Vercel). 측정 서버 주소는 페이지 내 `DEFAULT_SERVER`(또는 QR `server=` 파라미터)로 지정
- **서버 연동.** `POST /measure`로 원파형·`user_id`·자가보고 전송 → 점수·판정 수신

## 실행

```bash
# 로컬 미리보기 (아무 정적 서버)
python -m http.server 5500      # → http://localhost:5500
```
- 실제 측정은 **HTTPS + 카메라 권한** 필요(브라우저 정책). 배포는 Vercel 등 정적 호스팅에 `index.html` 하나 업로드.

> 🔒 측정값·`user_id`는 서버로 전송. 서버 측 토큰 서명 인증은 [carepong-ppg-hrv](https://github.com/asiae-girls-2026/carepong-ppg-hrv)의 실서비스 TODO 참조. 이 레포엔 키·비밀값 없음.

## 라이선스

- 코드: [MIT](LICENSE).
- 폰트: 각 CDN에서 로드(해당 폰트 라이선스). 키·비밀값·사용자 데이터 비포함.

---

<a id="english"></a>
# 🇬🇧 English

## Overview

The **finger-PPG measurement front-end** for CarePong Stage 2. The user opens this page via QR, places a finger on the phone camera, and \~60 s of raw PPG waveform is captured and sent to the PPG server (`POST /measure`); the returned stress score and verdict (low/observe/high) are shown. The model and scoring live on the server ([carepong-ppg-hrv](https://github.com/asiae-girls-2026/carepong-ppg-hrv)); this repo contains **only the measurement UI**.

```mermaid
flowchart LR
    A["Scan QR"] --> B["Measurement web opens<br/>index.html"]
    B --> C["Finger on camera<br/>~60 s"]
    C --> D["Capture raw waveform<br/>(frames → brightness series)"]
    D --> E["POST /measure<br/>(PPG server)"]
    E --> F["Show score & verdict<br/>low/observe/high"]
```

## Project structure

```
carepong-ppg-web/
└── index.html     # single-page measurement web (UI + camera PPG capture + server call)
```

## Environment & tech stack

- **Language.** HTML · CSS · JavaScript (no framework, single `index.html`)
- **Capture.** `getUserMedia` camera API → PPG raw waveform from per-frame brightness
- **Font/icons.** Pretendard (CDN) · icons inlined as base64 (minimal external deps)
- **Deploy.** static hosting (Vercel). Server address via `DEFAULT_SERVER` in the page (or the QR `server=` parameter)
- **Server link.** `POST /measure` sends raw waveform · `user_id` · self-report, receives score & verdict

## Run

```bash
# local preview (any static server)
python -m http.server 5500      # → http://localhost:5500
```
- Real measurement needs **HTTPS + camera permission** (browser policy). To deploy, drop the single `index.html` on Vercel or any static host.

> 🔒 Measurements and `user_id` are sent to the server. For server-side signed-token auth, see the production TODO in [carepong-ppg-hrv](https://github.com/asiae-girls-2026/carepong-ppg-hrv). No keys or secrets live in this repo.

## License

- Code: [MIT](LICENSE).
- Fonts: loaded from CDNs (under their own licenses). No keys, secrets, or user data included.

---

*CarePong team project — PPG measurement web (DA): Hyeyoon Park (박혜윤).*
