# PulseWatch Architecture

이 문서는 **PulseWatch**의 데이터 모델(ERD), 비동기 병렬 스케줄링 구조, Flapping 방지 상태 머신 및 Webhook 확장 가이드를 정의합니다.

---

## 1. 데이터베이스 ERD

SQLite(WAL 모드, 외래키 제약 활성화)와 SQLAlchemy 2.0 Declarative ORM을 사용합니다. PostgreSQL 등 타 RDBMS로 전환할 경우 `.env`의 `DATABASE_URL`만 변경하면 동일 모델로 동작합니다.

```mermaid
erDiagram
    TARGETS ||--o{ CHECK_RESULTS : "has many"
    TARGETS ||--o{ ALERT_EVENTS : "emits"

    TARGETS {
        int id PK
        string name
        string url
        string method
        int interval_seconds
        float timeout_seconds
        int expected_status
        string expected_keyword "nullable"
        int latency_threshold_ms
        bool is_active
        string current_status "UP | DEGRADED | DOWN | UNKNOWN"
        datetime last_checked_at "nullable"
        float last_latency_ms "nullable"
        int last_status_code "nullable"
        string last_error "nullable"
        datetime created_at
        datetime updated_at
    }

    CHECK_RESULTS {
        int id PK
        int target_id FK "ON DELETE CASCADE"
        string status "UP | DEGRADED | DOWN"
        int status_code "nullable"
        float latency_ms
        bool keyword_matched "nullable"
        string error_type "nullable"
        string error_message "nullable"
        datetime checked_at "indexed"
    }

    ALERT_EVENTS {
        int id PK
        int target_id FK "ON DELETE CASCADE"
        string previous_status
        string new_status
        string severity "CRITICAL | WARNING | RECOVERY"
        string message
        bool webhook_sent
        bool acknowledged
        datetime acknowledged_at "nullable"
        datetime created_at "indexed"
    }
```

### 인덱스 및 성능 고려사항
- `check_results.target_id`, `check_results.checked_at` 인덱스를 통해 기간 필터(`1h` / `24h` / `7d`) 시계열 조회를 가속합니다.
- SQLite 연결 시 `PRAGMA journal_mode=WAL;`, `PRAGMA foreign_keys=ON;`, `PRAGMA busy_timeout=5000;`을 적용해 읽기/쓰기 경합을 최소화합니다.

---

## 2. 비동기 병렬 점검 및 스케줄링 설계

1. **동시성 제어 (`asyncio.Semaphore`)**
   - `HealthChecker`는 `MAX_CONCURRENT_CHECKS`(기본 10) 크기의 `asyncio.Semaphore`로 동시 HTTP 아웃바운드 요청 수를 제한합니다.
   - `check_all_targets()`는 `asyncio.gather()`로 모든 대상 프로브를 병렬 수행한 뒤, DB 쓰기는 순차 트랜잭션으로 커밋하여 SQLite 잠금 충돌을 방지합니다.
2. **오류 유형 세분화 (`classify_error`)**
   - `httpx.TimeoutException` → `TIMEOUT`
   - `ssl.SSLError` 또는 TLS/인증서 예외 → `SSL_ERROR`
   - `socket.gaierror` 또는 DNS 메시지 → `DNS_ERROR`
   - `httpx.ConnectError` / `NetworkError` → `CONNECTION_ERROR`
   - 기대 상태 코드 불일치 → `HTTP_ERROR`
   - 응답 본문 키워드 누락 → `KEYWORD_MISMATCH`
   - `latency_ms > latency_threshold_ms` → `LATENCY_HIGH` (`DEGRADED`)
3. **APScheduler 백그라운드 주기 실행**
   - FastAPI `lifespan`에서 `AsyncIOScheduler`를 기동하며, `max_instances=1`, `coalesce=True` 옵션으로 중복 실행을 방지합니다.
   - 각 사이클마다 활성 타깃 중 `now - last_checked_at >= interval_seconds` 조건을 만족하는 타깃만 선별해 점검합니다.

---

## 3. Flapping 방지 상태 전환 머신

동일 상태의 반복 실패나 반복 정상 응답에서는 알림을 발행하지 않고, **실제 상태 전환** 시에만 `AlertEvent`를 기록합니다.

```mermaid
stateDiagram-v2
    [*] --> UNKNOWN
    UNKNOWN --> UP : 초기 점검 정상 (알림 미발행)
    UNKNOWN --> DEGRADED : 초기 점검 지연 (알림 미발행)
    UNKNOWN --> DOWN : 초기 점검 장애 (알림 미발행)

    UP --> DEGRADED : WARNING 알림
    UP --> DOWN : CRITICAL 알림
    DEGRADED --> DOWN : CRITICAL 알림
    DEGRADED --> UP : RECOVERY 알림
    DOWN --> DEGRADED : WARNING 알림
    DOWN --> UP : RECOVERY 알림
```

- `UNKNOWN` → 최초 상태 확정 시에는 알림 노이즈를 줄이기 위해 `AlertEvent`를 생성하지 않습니다.
- `DOWN` → `DOWN` (오류 유형이 바뀌더라도 상태가 동일하면) 중복 알림을 억제합니다.

---

## 4. Webhook 확장 가이드

`app/services/notifier.py`는 Slack과 Discord 양쪽 Incoming Webhook 규격을 동시에 만족하는 JSON 페이로드를 전송합니다.

```json
{
  "text": "[CRITICAL] Billing API: UP → DOWN\n...",
  "content": "[CRITICAL] Billing API: UP → DOWN\n...",
  "attachments": [{ "color": "#F43F5E", "title": "...", "text": "..." }],
  "embeds": [{ "title": "...", "description": "...", "color": 16007006 }]
}
```

### PagerDuty / Microsoft Teams / 자체 이메일 연동 방법
1. `app/services/notifier.py`에 채널별 페이로드 빌더 함수(예: `build_teams_payload`)를 추가합니다.
2. `send_webhook_notification`에서 `webhook_url` 도메인 또는 별도 `NOTIFY_PROVIDER` 환경변수로 분기합니다.
3. 전송 실패는 예외를 상위로 전파하지 않고 경고 로그로 남기며 `webhook_sent=False`로 유지되므로, 핵심 헬스체크 파이프라인의 가용성에 영향을 주지 않습니다.
