# PulseWatch

> **"내가 운영하는 웹사이트나 API가 갑자기 멈추거나 느려지지 않았는지 24시간 대신 지켜보고, 문제가 생기면 바로 알려주는 실시간 상태 감시 대시보드입니다."**

[![CI](https://github.com/92hoy/PulseWatch/actions/workflows/ci.yml/badge.svg)](https://github.com/92hoy/PulseWatch/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-0.115+-009688?logo=fastapi&logoColor=white)
![SQLAlchemy](https://img.shields.io/badge/SQLAlchemy-2.0-D71F00?logo=sqlalchemy&logoColor=white)
![Pytest](https://img.shields.io/badge/Pytest-passing-0A9EDC?logo=pytest&logoColor=white)
![Docker](https://img.shields.io/badge/Docker-ready-2496ED?logo=docker&logoColor=white)
![License](https://img.shields.io/badge/License-MIT-10B981)

---

## 📸 한눈에 보기 (Screenshots)

| 다크 모드 (기본) | 라이트 모드 (테마 전환) |
| :---: | :---: |
| ![PulseWatch Dark Mode](docs/images/pulsewatch-dark.png) | ![PulseWatch Light Mode](docs/images/pulsewatch-light.png) |
| 쉬운 한국어 안내, 4단 KPI, 응답속도 그래프, 최근 알림 피드 | 밝은 화면 전환, `?` 도움말 툴팁 & 지연 서비스 그래프 |

---

## 🤔 왜 만들었나요? (사용 전 vs 사용 후)

| 구분 | PulseWatch 사용 전 | PulseWatch 사용 후 |
| --- | --- | --- |
| **장애 인지 속도** | 고객이 *"사이트가 안 열려요"* 라고 연락하기 전까지 모름 | 수십 초 단위로 자동 감시해 **고객보다 먼저** 장애 감지 |
| **원인 파악** | 언제부터 느려졌는지 기록이 없어 추측에 의존 | 응답 속도 그래프와 오류 유형(`시간 초과`, `연결 실패`, `500 오류` 등)으로 **즉시 원인 확인** |
| **일상 점검 수고** | 여러 웹사이트·API를 매일 직접 눌러 확인해야 함 | **한 화면에서 모든 서비스**를 신호등(초록/노랑/빨강)으로 확인 |
| **성과·장애 보고** | 안정성을 숫자로 설명하기 어려움 | **정상 가동률(%)** 지표와 **엑셀(CSV) 리포트**를 클릭 한 번으로 추출 |
| **알림 피로도** | 같은 장애로 수십 통의 중복 알림 발생 | **상태가 바뀔 때만**(정상 → 장애, 장애 → 복구) 깔끔하게 1회 알림 |

---

## 💡 실제 사용 예시

1. **🛍️ 쇼핑몰 · 서비스 운영팀**
   - 결제 페이지나 주문 API가 갑자기 느려지거나 오류를 내면, 고객 문의가 몰리기 전에 먼저 `지연 (느림)` / `장애 (중단)` 상태를 감지해 빠르게 대응할 수 있습니다.
2. **🏢 사내 IT · 백엔드 팀**
   - 여러 마이크로서비스와 외부 연동 API 상태를 한 화면에서 관리하고, `CSV 다운로드`로 주간 장애·응답속도 리포트를 간편하게 공유할 수 있습니다.
3. **🧑‍💻 개인 프로젝트 · 포트폴리오 운영**
   - 배포한 개인 웹사이트가 밤사이 멈추지 않았는지 자동으로 확인하고, Slack / Discord 웹훅을 연결해 휴대폰으로 장애·복구 알림을 바로 받아볼 수 있습니다.

---

## ✨ 주요 기능 (비개발자도 이해하는 쉬운 설명)

- **신호등 상태 표시**: 서비스 상태를 `정상 (UP)`(초록), `지연 (느림)`(노랑), `장애 (중단)`(빨강)으로 한눈에 구분합니다.
- **친절한 `?` 도움말 툴팁**: 가동률, 상위 95% 응답속도(P95), 최근 10회 이력, CSV 다운로드 등 주요 항목 옆 `?` 버튼에 마우스를 올리면 쉬운 설명이 뜹니다.
- **응답속도 변화 그래프**: 원하는 서비스 행을 클릭하면 `1시간` / `24시간` / `7일` 단위로 속도가 어떻게 변했는지 바로 볼 수 있습니다.
- **똑똑한 상태 전환 알림**: 같은 오류가 반복돼도 알림을 도배하지 않고, 상태가 실제로 바뀔 때만 기록합니다. 필요하면 `확인 완료` 버튼으로 정리할 수 있습니다.
- **바로 체험 가능한 내장 데모**: 설치 후 실행만 해도 정상·느림·불안정·장애 상태의 데모 서비스 5종과 24시간 기록이 자동으로 채워져 있어 즉시 시연할 수 있습니다.
- **엑셀(CSV) 리포트 다운로드**: 점검 기록을 CSV 파일로 내려받아 보고서나 장애 분석에 바로 활용할 수 있습니다.
- **다크 / 라이트 화면 전환**: 오른쪽 위 해/달 버튼으로 눈이 편한 화면을 선택할 수 있으며, 설정은 자동으로 기억됩니다.

---

## 🚀 직접 실행해 보기

복잡한 빌드 과정 없이 **Python만 있으면 1분 안에** 로컬에서 바로 실행할 수 있습니다.

### 1. 저장소 내려받기

```bash
git clone https://github.com/92hoy/PulseWatch.git
cd PulseWatch
```

### 2. 가상환경 생성 및 활성화

**macOS / Linux:**

```bash
python3 -m venv .venv
source .venv/bin/activate
```

**Windows (PowerShell):**

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

### 3. 패키지 설치 및 환경변수 파일 준비

```bash
pip install -r requirements.txt
cp .env.example .env
```

> Slack 또는 Discord 알림을 받고 싶다면 `.env`의 `WEBHOOK_URL`에 웹훅 주소를 입력하세요. 비워두면 대시보드 내부 알림 피드에만 기록됩니다.

### 4. 서버 실행

```bash
uvicorn app.main:app --reload
```

- 대시보드 화면: `http://127.0.0.1:8000`
- 개발자용 API 문서 (Swagger): `http://127.0.0.1:8000/docs`
- 상태 확인 주소: `http://127.0.0.1:8000/health`

### 5. Docker로 실행 (선택)

```bash
docker build -t pulsewatch:latest .
docker run -d --name pulsewatch -p 8000:8000 --env-file .env pulsewatch:latest
```

### 6. 자동 테스트 실행

```bash
pytest -v
```

---

## 🛠️ 기술 스택 & 아키텍처 (개발자 · 기술 면접관용)

위쪽 소개로 서비스의 가치를 확인하셨다면, 아래 섹션에서 **비동기 백엔드 설계·데이터 모델·테스트 전략**을 확인하실 수 있습니다.

### 시스템 흐름도

```mermaid
flowchart LR
    UI["Web Dashboard (Tailwind + Chart.js)"] -->|REST API / JSON| API["FastAPI Router (/api/*)"]
    API --> DB[(SQLite WAL / SQLAlchemy 2.0)]
    SCHED["APScheduler (AsyncIOScheduler)"] --> CHK["HealthChecker (asyncio.Semaphore + httpx)"]
    API -->|Manual Check / Check All| CHK
    CHK -->|HTTP Probe| TARGETS["External APIs & Built-in /mock/*"]
    CHK -->|Persist CheckResult| DB
    CHK -->|State Transition Only| ALERT["AlertEvent + Webhook Notifier"]
    ALERT -->|Slack / Discord JSON| HOOK["Webhook Endpoint (Optional)"]
```

### 핵심 엔지니어링 포인트

- **비동기 병렬 점검 (`asyncio.Semaphore` + `httpx`)**: 동시 아웃바운드 요청 수를 제한하고 `asyncio.gather()`로 병렬 프로브를 수행한 뒤, DB 커밋은 순차 처리해 SQLite 잠금 경합을 방지합니다.
- **장애 유형 세분화**: `TIMEOUT`, `DNS_ERROR`, `SSL_ERROR`, `CONNECTION_ERROR`, `HTTP_ERROR`, `KEYWORD_MISMATCH`, `LATENCY_HIGH`로 원인을 구조화합니다.
- **Flapping 방지**: `UNKNOWN → 초기 상태` 및 동일 상태 반복(`DOWN → DOWN`)에서는 알림을 억제하고 실제 상태 전환 시에만 `AlertEvent`를 생성합니다.
- **CI 자동 검증**: GitHub Actions([`.github/workflows/ci.yml`](.github/workflows/ci.yml))에서 Python `3.11` / `3.12` 매트릭스로 `pytest -v` 및 앱 임포트 스모크 테스트를 실행합니다.

### 폴더 구조

```text
PulseWatch/
├── .github/workflows/ci.yml   # GitHub Actions pytest CI (Python 3.11 / 3.12)
├── app/
│   ├── api/
│   │   ├── mock.py            # /mock/healthy, /slow, /flaky, /down 데모 엔드포인트
│   │   └── routes.py          # /api/* REST API (CRUD, Metrics, CSV, Alerts)
│   ├── core/config.py         # Pydantic Settings 환경변수 설정
│   ├── db/session.py          # SQLAlchemy 2.0 엔진 (SQLite WAL, FK 활성화)
│   ├── models/models.py       # Target, CheckResult, AlertEvent ORM 모델
│   ├── schemas/schemas.py     # Pydantic v2 요청/응답 스키마
│   ├── services/
│   │   ├── checker.py         # 비동기 병렬 점검 엔진 & Flapping 방지
│   │   ├── metrics.py         # P95, 평균 응답속도, 가동률 집계
│   │   ├── notifier.py        # Slack/Discord 호환 비동기 Webhook 전송기
│   │   ├── scheduler.py       # APScheduler 주기 실행기
│   │   └── seed.py            # 최초 실행 시 24H 데모 시계열 자동 시딩
│   ├── static/
│   │   ├── app.js             # 상태 관리, Chart.js, ? 툴팁, 모달 로직
│   │   └── styles.css         # 다크/라이트 디자인 토큰 & 반응형 CSS
│   ├── templates/index.html   # 메인 대시보드 HTML (Jinja2)
│   └── main.py                # FastAPI 엔트리포인트 & Lifespan
├── docs/images/               # README 다크/라이트 스크린샷
├── tests/                     # 격리 SQLite 기반 단위·통합 테스트
├── ARCHITECTURE.md            # ERD, 상태 머신, Webhook 확장 가이드
├── Dockerfile                 # 프로덕션 슬림 컨테이너 이미지
└── requirements.txt           # Python 의존성 목록
```

### API 엔드포인트 요약

| Method | Endpoint | 설명 |
| --- | --- | --- |
| `GET` | `/health` | 서비스 상태 확인 프로브 |
| `GET` | `/api/overview` | 전체 서비스 수, 상태 분포, 평균/P95 응답속도, 24H 가동률 KPI |
| `GET` | `/api/targets` | 전체 서비스 목록 (+ 최근 10회 미니 업타임 바, 24H 가동률) |
| `POST` | `/api/targets` | 신규 감시 서비스 등록 |
| `GET` | `/api/targets/{id}` | 단일 서비스 상세 조회 |
| `PATCH` | `/api/targets/{id}` | 서비스 설정 부분 수정 |
| `DELETE` | `/api/targets/{id}` | 서비스 및 연결된 점검/알림 이력 삭제 |
| `POST` | `/api/targets/{id}/check` | 단일 서비스 즉시 수동 점검 |
| `POST` | `/api/targets/check-all` | 모든 활성 서비스 비동기 일괄 점검 |
| `GET` | `/api/targets/{id}/metrics?range=1h\|24h\|7d` | 시계열 응답속도, P95, 평균, 가동률 지표 |
| `GET` | `/api/targets/{id}/export.csv` | 점검 이력 CSV 다운로드 |
| `GET` | `/api/alerts?limit=50&unacked_only=false` | 상태 전환 알림 목록 조회 |
| `POST` | `/api/alerts/{id}/ack` | 알림 확인 완료 처리 |
| `GET` | `/mock/healthy`, `/mock/slow`, `/mock/flaky`, `/mock/down` | 내장 시연용 데모 엔드포인트 |

### 자주 발생하는 문제 (트러블슈팅)

| 증상 | 해결 방법 |
| --- | --- |
| `8000` 포트 충돌 | `uvicorn app.main:app --port 8080`으로 실행하고 `.env`의 `BASE_URL=http://127.0.0.1:8080`을 맞추세요. |
| 그래프가 비어 있음 | 오른쪽 위 `전체 지금 점검` 버튼을 누르거나 `pulsewatch.db`를 삭제한 뒤 서버를 재시작하세요. |
| Webhook 알림 미수신 | `.env`의 `WEBHOOK_URL`이 올바른 HTTPS 주소인지, 아웃바운드 방화벽이 허용돼 있는지 확인하세요. |

---

## 문서 및 라이선스

- 상세 ERD·비동기 설계·Webhook 확장 가이드: [ARCHITECTURE.md](ARCHITECTURE.md)
- 라이선스: [MIT License](LICENSE)
