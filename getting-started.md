# Getting Started

Instagram Archiver를 처음부터 설정하는 가이드.

## 사전 요구사항

- **Docker** + **Docker Compose** (v2)
- **Python 3.12+** (로컬 개발 시)
- 다음 서비스의 API 키:
  - [Telegram Bot](https://core.telegram.org/bots#botfather) — Bot Token + Chat ID
  - [Supabase](https://supabase.com/) — Project URL + Service Key
  - [Google Gemini](https://aistudio.google.com/apikey) — API Key
  - [Notion](https://developers.notion.com/) — Integration Token + Database ID (메인 + 다이제스트)
  - [Cloudflare Tunnel](https://developers.cloudflare.com/cloudflare-one/connections/connect-networks/) — Tunnel Token (대시보드 외부 접근 시)

## 환경변수 설정

### 루트 `.env`

```env
CLOUDFLARE_TUNNEL_TOKEN=your-tunnel-token-here
```

### `bot/.env`

```env
TELEGRAM_BOT_TOKEN=your-telegram-bot-token
SUPABASE_URL=https://your-project.supabase.co
SUPABASE_KEY=your-supabase-anon-or-service-key
```

### `pipeline/.env`

```env
COBALT_API_URL=http://cobalt-api:9000
GEMINI_API_KEY=your-gemini-api-key
NOTION_TOKEN=your-notion-integration-token
NOTION_DATABASE_ID=your-notion-database-id
NOTION_DIGEST_DATABASE_ID=your-notion-digest-database-id
SUPABASE_URL=https://your-project.supabase.co
SUPABASE_SERVICE_KEY=your-supabase-service-key
TELEGRAM_BOT_TOKEN=your-telegram-bot-token
TELEGRAM_CHAT_ID=your-telegram-chat-id
```

### `dashboard/.env`

```env
SUPABASE_URL=https://your-project.supabase.co
SUPABASE_SERVICE_KEY=your-supabase-service-key
DASHBOARD_SECRET=your-dashboard-secret
DASHBOARD_HOST=0.0.0.0
DASHBOARD_PORT=8000
```

> `DASHBOARD_SECRET`을 비워두면 인증 없이 접근 가능합니다.

## DB 마이그레이션

Supabase SQL Editor에서 순서대로 실행:

```
supabase/migrations/001_create_content_queue.sql   # 콘텐츠 큐 테이블
supabase/migrations/002_add_web_platform.sql       # web, youtube, linkedin 플랫폼 추가
supabase/migrations/003_create_digest.sql          # 다이제스트/다이제스트 아이템 테이블
supabase/migrations/004_add_curation_fields.sql    # 큐레이션 필드 + topic_pages/weekly_pages/curation_log
```

> 반드시 001 → 002 → 003 → 004 순서로 실행해야 합니다.

## 실행 방법

### Docker Compose (권장)

모든 서비스를 한 번에 실행:

```bash
docker compose up -d
```

개별 서비스 실행:

```bash
docker compose up -d cobalt-api    # Cobalt 미디어 다운로더
docker compose up -d bot           # Telegram Bot
docker compose up -d dashboard     # 웹 대시보드
docker compose up -d cloudflared   # Cloudflare Tunnel (외부 접근)
```

### 로컬 개발

```bash
# 1. Cobalt (Docker 필수)
cd cobalt && docker compose up -d

# 2. Bot
cd bot
pip install -r requirements.txt
python main.py

# 3. Pipeline (수동 실행)
cd pipeline
pip install -r requirements.txt
python main.py            # 단건 처리
python main_digest.py 7   # 최근 7일 다이제스트
python main_curate.py     # 큐레이션

# 4. Dashboard
cd dashboard
pip install -r requirements.txt
python app.py
```

> 로컬 개발 시 `pipeline/.env`의 `COBALT_API_URL`을 `http://localhost:9000`으로 변경하세요.

### 대시보드 접근

- 로컬: `http://localhost:8000?token=YOUR_DASHBOARD_SECRET`
- 외부: `https://your-domain.com?token=YOUR_DASHBOARD_SECRET` (Cloudflare Tunnel)

## 문제 해결

### WSL2에서 Docker 사용 시

- Docker Desktop의 WSL2 Integration이 활성화되어 있는지 확인
- 파일 시스템은 `/home/` 아래를 사용 (Windows 경로인 `/mnt/c/`는 I/O 성능이 매우 느림)
- `localhost`로 접근이 안 되면 `host.docker.internal` 또는 WSL2 IP 사용

### Gemini API Rate Limit

- `429 Resource has been exhausted` 에러 발생 시 잠시 대기
- `pipeline/gemini_retry.py`에 자동 재시도 로직이 구현되어 있음
- 무료 티어 기준 분당 15회, 일 1500회 제한

### Cobalt 연결 실패

- Cobalt 컨테이너 실행 확인: `docker ps | grep cobalt`
- Docker 네트워크 내에서는 `http://cobalt-api:9000`, 로컬에서는 `http://localhost:9000`
- Instagram 접근 차단 시 Cobalt 컨테이너 재시작 필요할 수 있음

### 텔레그램 메시지 길이 제한

- 텔레그램 메시지 최대 4096자 제한
- 긴 메시지는 자동으로 줄바꿈 기준 분할 전송됨 (`_send_long_message`)
