# PulseWatch

> 실시간 웹사이트·API 상태 모니터링 & 알림 대시보드 — FastAPI, `httpx`, `asyncio`, `APScheduler`, Chart.js 기반 프로덕션 옵저버빌리티 콘솔

[![CI](https://github.com/92hoy/PulseWatch/actions/workflows/ci.yml/badge.svg)](https://github.com/92hoy/PulseWatch/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-0.115+-009688?logo=fastapi&logoColor=white)
![SQLAlchemy](https://img.shields.io/badge/SQLAlchemy-2.0-D71F00?logo=sqlalchemy&logoColor=white)
![Pytest](https://img.shields.io/badge/Pytest-passing-0A9EDC?logo=pytest&logoColor=white)
![Docker](https://img.shields.io/badge/Docker-ready-2496ED?logo=docker&logoColor=white)
![License](https://img.shields.io/badge/License-MIT-10B981)

---

## 목차

1. [프로젝트 소개 & 핵심 기능](#프로젝트-소개--핵심-기능)
2. [📸 Screenshots](#-screenshots)
3. [아키텍처 & 폴더 구조](#아키텍처--폴더-구조)
4. [설치부터 실행까지 (Step-by-Step)](#설치부터-실행까지-step-by-step)
5. [API 엔드포인트 요약](#api-엔드포인트-요약)
6. [트러블슈팅](#트러블슈팅)
7. [문서 및 라이선스](#문서-및-라이선스)

---

## 프로젝트 소개 & 핵심 기능

**PulseWatch**는 외부 SaaS 의존 없이 단 한 번의 실행으로 웹사이트·마이크로서비스·API 엔드포인트의 가용성과 응답 성능을 실시간으로 감시하고 알림을 제공하는 **셀프호스팅 옵저버빌리티 대시보드**입니다.

- **비동기 병렬 헬스체크 엔진 (`httpx` + `asyncio` + `APScheduler`)**: `asyncio.Semaphore`로 동시 요청 수를 안전하게 제어하고, HTTP 상태 코드·응답 본문 키워드(`expected_keyword`)·지연 임계치(`latency_threshold_ms`)를 검사해 `UP` / `DEGRADED` / `DOWN` 상태를 판정합니다.
- **세분화된 장애 원인 분류**: `TIMEOUT`, `DNS_ERROR`, `CONNECTION_ERROR`, `SSL_ERROR`, `HTTP_ERROR`, `KEYWORD_MISMATCH`, `LATENCY_HIGH` 등 오류 유형을 구조화하여 기록합니다.
- **Flapping 방지 상태 전환 알림 & Webhook 연동**: 동일 상태 반복 시 알림 폭주를 차단하고, 실제 상태 전환(`UP → DOWN`, `DOWN → UP`, `UP → DEGRADED` 등) 시에만 `AlertEvent`를 생성하며 Slack/Discord 호환 JSON Webhook을 비동기로 전송합니다.
- **즉시 시연 가능한 내장 데모 엔드포인트 & 24H 자동 시딩**: `/mock/healthy`, `/mock/slow`, `/mock/flaky`, `/mock/down` 엔드포인트와 최초 실행 시 24시간 분량의 시계열 체크 이력·알림 샘플을 자동 시딩해 첫 접속부터 풍부한 차트를 확인할 수 있습니다.
- **프로덕션 UI/UX (빌드 단계 없음)**: 다크 모드 기본 + 라이트 모드 토글(`localStorage` 유지), Chart.js 그라데이션 에어리어 차트(`1H` / `24H` / `7D`), 최근 10회 미니 업타임 바, 15초 자동 새로고침, CSV 다운로드, 네이티브 `<dialog>` CRUD 모달을 제공합니다.

---

## 📸 Screenshots

| Dark Mode | Light Mode |
| :---: | :---: |
| ![PulseWatch Dark Mode](docs/images/pulsewatch-dark.png) | ![PulseWatch Light Mode](docs/images/pulsewatch-light.png) |
| 다크 모드 — 실시간 KPI, 응답시간 추이 차트, 미니 업타임 바 & 알림 피드 | 라이트 모드 — 테마 전환 및 인터랙티브 메트릭 뷰 |

---

## 아키텍처 & 폴더 구조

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

```text
PulseWatch/
├── app/
│   ├── api/
│   │   ├── mock.py            # /mock/healthy, /slow, /flaky, /down 데모 엔드포인트
│   │   └── routes.py          # /api/* REST API (CRUD, Metrics, CSV, Alerts)
│   ├── core/
│   │   └── config.py          # Pydantic Settings 환경변수 설정
│   ├── db/
│   │   └── session.py         # SQLAlchemy 2.0 엔진 (SQLite WAL, FK 활성화)
│   ├── models/
│   │   └── models.py          # Target, CheckResult, AlertEvent ORM 모델
│   ├── schemas/
│   │   └── schemas.py         # Pydantic v2 요청/응답 스키마
│   ├── services/
│   │   ├── checker.py         # 비동기 병렬 점검 엔진 & Flapping 방지
│   │   ├── metrics.py         # P95, 평균 응답시간, 가동률 집계
│   │   ├── notifier.py        # Slack/Discord 호환 비동기 Webhook 전송기
│   │   ├── scheduler.py       # APScheduler 주기 실행기
│   │   └── seed.py            # 최초 실행 시 24H 데모 시계열 자동 시딩
│   ├── static/
│   │   ├── app.js             # 대시보드 상태 관리·차트·모달 로직
│   │   └── styles.css         # 다크/라이트 테마 디자인 토큰 & 반응형 CSS
│   ├── templates/
│   │   └── index.html         # 메인 대시보드 HTML (Jinja2)
│   └── main.py                # FastAPI 엔트리포인트 & Lifespan
├── tests/
│   ├── conftest.py            # 격리된 임시 SQLite 픽스처
│   └── test_pulsewatch.py     # 단위·통합 자동 테스트
├── ARCHITECTURE.md            # ERD, 비동기 설계, Webhook 확장 가이드
├── Dockerfile                 # 프로덕션 슬림 컨테이너 이미지
├── LICENSE                    # MIT License
├── requirements.txt           # Python 의존성 목록
└── .env.example               # 환경변수 템플릿
```

---

## 설치부터 실행까지 (Step-by-Step)

### 1. 저장소 클론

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

### 3. 의존성 설치

```bash
pip install -r requirements.txt
```

### 4. 환경변수 설정

```bash
cp .env.example .env
```

> Webhook 알림을 사용하려면 `.env`의 `WEBHOOK_URL`에 Slack 또는 Discord Incoming Webhook URL을 입력하세요. 비워두면 로컬 DB 및 대시보드 알림 피드에만 기록됩니다.

### 5. 로컬 서버 실행

```bash
uvicorn app.main:app --reload
```

- 대시보드 UI: `http://127.0.0.1:8000`
- OpenAPI Swagger UI: `http://127.0.0.1:8000/docs`
- 서비스 헬스 프로브: `http://127.0.0.1:8000/health`

### 6. Docker 빌드 및 실행

```bash
docker build -t pulsewatch:latest .
docker run -d --name pulsewatch -p 8000:8000 --env-file .env pulsewatch:latest
```

### 7. 자동 테스트 실행

```bash
pytest -v
```

---

## API 엔드포인트 요약

| Method | Endpoint | 설명 |
| --- | --- | --- |
| `GET` | `/health` | 서비스 상태 확인 프로브 |
| `GET` | `/api/overview` | 전체 타깃 수, 상태 분포, 평균/P95 응답시간, 24H 가동률 KPI |
| `GET` | `/api/targets` | 전체 타깃 목록 (+ 최근 10회 미니 업타임 바, 24H 가동률) |
| `POST` | `/api/targets` | 신규 모니터링 타깃 등록 |
| `GET` | `/api/targets/{id}` | 단일 타깃 상세 조회 |
| `PATCH` | `/api/targets/{id}` | 타깃 설정 부분 수정 |
| `DELETE` | `/api/targets/{id}` | 타깃 및 연결된 점검/알림 이력 삭제 |
| `POST` | `/api/targets/{id}/check` | 단일 타깃 즉시 수동 점검 |
| `POST` | `/api/targets/check-all` | 모든 활성 타깃 비동기 일괄 점검 |
| `GET` | `/api/targets/{id}/metrics?range=1h\|24h\|7d` | 시계열 응답시간, P95, 평균, 가동률 지표 |
| `GET` | `/api/targets/{id}/export.csv` | 점검 이력 CSV 다운로드 |
| `GET` | `/api/alerts?limit=50&unacked_only=false` | 상태 전환 알림 목록 조회 |
| `POST` | `/api/alerts/{id}/ack` | 알림 확인(Ack) 처리 |
| `GET` | `/mock/healthy`, `/mock/slow`, `/mock/flaky`, `/mock/down` | 내장 시연용 데모 엔드포인트 |

---

## 트러블슈팅

| 증상 | 원인 및 해결 방법 |
| --- | --- |
| `http://127.0.0.1:8000` 포트 충돌 | `uvicorn app.main:app --port 8080`으로 포트를 변경하고 `.env`의 `BASE_URL=http://127.0.0.1:8080`을 맞추세요. |
| 차트가 비어 있음 | 기존 DB에 타깃만 있고 이력이 없다면 "전체 점검" 버튼을 클릭하거나 `pulsewatch.db`를 삭제 후 서버를 재시작해 데모 데이터를 다시 시딩하세요. |
| Webhook 전송이 되지 않음 | `.env`의 `WEBHOOK_URL`이 유효한 HTTPS URL인지 확인하고, 아웃바운드 방화벽 정책과 서버 로그(`Webhook delivery failed`)를 점검하세요. |
| Docker 내 `/mock/*` 자가 호출 지연 | 단일 워커(`uvicorn` 기본) 환경에서는 비동기 이벤트 루프로 정상 처리되며, 외부 호스트로 배포 시 `.env`의 `BASE_URL`을 컨테이너 내부 포트(`http://127.0.0.1:8000`)로 유지하세요. |

---

## 문서 및 라이선스

- 상세 설계 및 ERD: [ARCHITECTURE.md](ARCHITECTURE.md)
- 라이선스: [MIT License](LICENSE)
