# Instagram Archiver

Telegram으로 URL을 보내면 자동으로 미디어를 다운로드하고, AI로 요약하여 Notion에 저장하는 콘텐츠 아카이빙 시스템.

## 주요 기능

- **멀티 플랫폼 수집**: Instagram, Threads, YouTube, LinkedIn, Web(기타 URL)
- **AI 처리**: Gemini 기반 OCR, STT, 요약 생성
- **Notion 저장**: 자동 페이지 생성 + 구조화된 메타데이터
- **주간 다이제스트**: 카테고리별 자동 그룹핑 + AI 요약
- **큐레이션**: 팩트체크 → 주제별 Living Document → 주차별 뉴스
- **웹 대시보드**: 실시간 현황, 필터, 리트라이, 초기화
- **Telegram Bot**: 7개 명령어 + URL 직접 전송

## 아키텍처

```
┌─────────────┐    URL     ┌──────────────┐
│  Telegram   │ ─────────→ │   Bot        │
│  사용자     │ ←───────── │ (python-tg)  │
└─────────────┘   알림     └──────┬───────┘
                                  │ Supabase INSERT
                                  ▼
┌─────────────┐           ┌──────────────┐           ┌──────────────┐
│  Cobalt     │ ←──media──│  Pipeline    │──Notion──→│  Notion      │
│  (Docker)   │           │  (배치)      │           │  Database    │
└─────────────┘           └──────┬───────┘           └──────────────┘
                                 │ Gemini API
                                 ▼
                          ┌──────────────┐
                          │  Gemini      │
                          │  OCR/STT/요약│
                          └──────────────┘

┌─────────────┐           ┌──────────────┐
│  Cloudflare │ ←─tunnel──│  Dashboard   │
│  Tunnel     │           │  (FastAPI)   │
└─────────────┘           └──────────────┘
```

## 컴포넌트

| 컴포넌트 | 설명 | 엔트리포인트 |
|---|---|---|
| **bot/** | Telegram Bot — URL 수신, 명령어 처리, 파이프라인 트리거 | `bot/main.py` |
| **pipeline/** | 배치 프로세서 — 다운로드, AI 처리, Notion 저장, 다이제스트, 큐레이션 | `pipeline/main.py` |
| **dashboard/** | 웹 대시보드 — FastAPI + HTMX, 현황/필터/리트라이/초기화 | `dashboard/app.py` |
| **cobalt/** | 셀프호스팅 미디어 다운로더 (Docker) | `docker compose up` |

## 기술 스택

| 영역 | 기술 |
|---|---|
| 런타임 | Python 3.12, Docker |
| Bot | python-telegram-bot 21.x |
| DB | Supabase (PostgreSQL) |
| AI | Google Gemini (gemini-2.5-flash) |
| 저장소 | Notion API |
| 미디어 | Cobalt (셀프호스팅), yt-dlp, ffmpeg |
| 웹 스크래핑 | trafilatura |
| 대시보드 | FastAPI, Jinja2, Tailwind CSS (CDN), HTMX |
| 배포 | Docker Compose, Cloudflare Tunnel |

## 빠른 시작

자세한 설정 가이드는 [getting-started.md](getting-started.md)를 참조하세요.

```bash
# 1. 환경변수 설정
cp .env.example .env
cp bot/.env.example bot/.env
cp pipeline/.env.example pipeline/.env
cp dashboard/.env.example dashboard/.env
# 각 .env 파일에 실제 값 입력

# 2. 전체 서비스 실행
docker compose up -d
```

## DB 스키마

### content_queue — 콘텐츠 큐

| 컬럼 | 타입 | 설명 |
|---|---|---|
| id | uuid (PK) | 자동생성 |
| url | text | 원본 URL |
| platform | text | instagram, threads, youtube, linkedin, web |
| content_type | text | reel, carousel, single, thread, article, video |
| status | text | pending → processing → done / failed |
| caption, ocr_text, stt_text | text | 추출된 텍스트 |
| ai_summary | jsonb | AI 요약 결과 |
| notion_page_id | text | Notion 페이지 ID |
| published_at | date | 실제 발생일 |
| content_nature | text | news / reference |
| main_subject | text | 핵심 주제 |
| fact_checked | boolean | 팩트체크 완료 여부 |

### 관계 테이블

- **digest** / **digest_items** — 다이제스트 + 콘텐츠 M:N 매핑
- **topic_pages** — 주제별 Living Document (topic_name ↔ notion_page_id)
- **weekly_pages** — 주차별 뉴스 (year_week ↔ notion_page_id)
- **curation_log** — 큐레이션 이력 (content_id + target_type UNIQUE)

## Telegram Bot 명령어

| 명령어 | 설명 |
|---|---|
| `/status` | 오늘 처리 통계 + 실패 항목 에러 표시 |
| `/process` | 대기 항목 즉시 파이프라인 처리 |
| `/digest [일수]` | 주간 다이제스트 생성 (기본 7일) |
| `/curate` | 팩트체크 → 주제별 → 주차별 큐레이션 |
| `/failed` | 실패 항목 목록 + 에러 전문 |
| `/retry all\|<id>` | 실패 항목 재처리 |
| `/items [N]` | 최근 N개 항목 상태 확인 |

URL을 직접 보내면 자동으로 큐에 추가됩니다.

## 개발 이력

프로젝트의 개발 과정과 설계 결정은 [history.md](history.md)를 참조하세요.
