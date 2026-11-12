[🇰🇷 한국어](#한국어) ｜ [🇬🇧 English](#english)

![HTML5](https://img.shields.io/badge/HTML5-E34F26?logo=html5&logoColor=white) ![JavaScript](https://img.shields.io/badge/JavaScript-F7DF1E?logo=javascript&logoColor=black) ![no framework](https://img.shields.io/badge/no%20framework-vanilla-success) ![mobile](https://img.shields.io/badge/mobile-camera%20PPG-18A7B8)

# carepong-ppg-web — 손가락 PPG 측정 웹

폰 카메라로 손가락 PPG를 60초 측정하는 모바일 웹 · Mobile web that captures 60-s finger PPG with a phone camera (CarePong Stage 2 front)

---

<a id="한국어"></a>
# 🇰🇷 한국어

## 구조

```mermaid
flowchart LR
    A["QR 스캔"] --> B["측정 웹 열림<br/>index.html"]
    B --> C["손가락 카메라에<br/>60초 측정"]
    C --> D["원파형 수집<br/>(프레임 → 밝기 시계열)"]
    D --> E["POST /measure<br/>(PPG 서버)"]
    E --> F["점수·판정 표시<br/>저/관찰/고"]
```

CarePong 2차 **손가락 PPG 측정 프론트**. 사용자가 QR로 이 페이지를 열어 **폰 카메라에 손가락을 올리면 ~60초 PPG 원파형을 수집**해 PPG 서버(`POST /measure`)로 보내고, 돌아온 스트레스 점수·판정(저/관찰/고)을 보여준다. 모델·판정은 서버([carepong-ppg-hrv](https://github.com/asiae-girls-2026/carepong-ppg-hrv))가, 이 레포는 **측정 UI만** 담당.

## 환경·기술 스택

- **언어:** HTML · CSS · JavaScript (프레임워크 없음, 단일 `index.html`)
- **측정:** `getUserMedia` 카메라 API → 프레임 밝기 시계열로 PPG 원파형 추출
- **폰트:** Pretendard (CDN) · 아이콘은 base64 인라인(외부 의존 최소화)
- **배포:** 정적 호스팅(Vercel). QR의 `server=` 파라미터로 측정 서버 주소 지정
- **서버 연동:** `POST /measure` 로 원파형·`user_id`·자가보고 전송 → 점수·판정 수신

## 실행

```bash
# 로컬 미리보기 (아무 정적 서버)
python -m http.server 5500      # → http://localhost:5500
```
- 실제 측정은 **HTTPS + 카메라 권한**이 필요(브라우저 정책). 배포는 Vercel 등 정적 호스팅에 `index.html` 하나 올리면 끝.
- 측정 서버 주소는 페이지 내 `DEFAULT_SERVER`(또는 QR `server=` 파라미터)로 지정.

> 🔒 측정값·`user_id`는 서버로 전송된다. 서버 쪽 토큰 서명 인증은 [carepong-ppg-hrv](https://github.com/asiae-girls-2026/carepong-ppg-hrv)의 실서비스 TODO 참조. 이 레포엔 키·비밀값이 없다.

---

<a id="english"></a>
# 🇬🇧 English

## Architecture

```mermaid
flowchart LR
    A["Scan QR"] --> B["Measurement web opens<br/>index.html"]
    B --> C["Finger on camera<br/>~60 s"]
    C --> D["Capture raw waveform<br/>(frames → brightness series)"]
    D --> E["POST /measure<br/>(PPG server)"]
    E --> F["Show score & verdict<br/>low/observe/high"]
```

The **finger-PPG measurement front-end** for CarePong Stage 2. The user opens this page via QR, **places a finger on the phone camera, and ~60 s of raw PPG waveform is captured** and sent to the PPG server (`POST /measure`); the returned stress score and verdict (low/observe/high) are shown. The model and scoring live on the server ([carepong-ppg-hrv](https://github.com/asiae-girls-2026/carepong-ppg-hrv)); this repo is **only the measurement UI**.

## Environment & tech stack

- **Language:** HTML · CSS · JavaScript (no framework, single `index.html`)
- **Capture:** `getUserMedia` camera API → PPG raw waveform from per-frame brightness
- **Font:** Pretendard (CDN) · icons inlined as base64 (minimal external deps)
- **Deploy:** static hosting (Vercel). Server address via the QR `server=` parameter
- **Server link:** `POST /measure` sends raw waveform · `user_id` · self-report, receives score & verdict

## Run

```bash
# local preview (any static server)
python -m http.server 5500      # → http://localhost:5500
```
- Real measurement needs **HTTPS + camera permission** (browser policy). To deploy, drop the single `index.html` on Vercel or any static host.
- Set the measurement-server address via `DEFAULT_SERVER` in the page (or the QR `server=` parameter).

> 🔒 Measurements and `user_id` are sent to the server. For server-side signed-token auth, see the production TODO in [carepong-ppg-hrv](https://github.com/asiae-girls-2026/carepong-ppg-hrv). No keys or secrets live in this repo.

---

*CarePong team project — PPG measurement web (DA): Hyeyoon Park (박혜윤).*
