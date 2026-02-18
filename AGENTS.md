# Instagram Archiver

## 프로젝트 개요

Telegram으로 URL을 받아 → Cobalt로 미디어 다운로드 → Gemini로 OCR/STT/AI 요약 → Notion에 저장 → Telegram 알림하는 콘텐츠 아카이빙 시스템.

## 아키텍처 (3-컴포넌트)

### bot/ — Telegram Bot
- 사용자가 Telegram에 URL을 보내면 플랫폼 감지 후 Supabase `content_queue` 테이블에 저장
- `/status` — 오늘 처리 통계 + 실패 항목 에러 메시지 표시
- `/process` — 파이프라인 수동 실행
- `/digest` — 주간 다이제스트 생성
- `/curate` — 주제별/주차별 큐레이션 실행 (팩트체크 포함)
- `/failed` — 실패 항목 목록 + 에러 전문 표시
- `/retry [all|id앞8자]` — 실패 항목 재처리 + 파이프라인 자동 트리거
- `/items [N]` — 최근 N개 항목 상태 확인
- 엔트리포인트: `bot/main.py`

### pipeline/ — 배치 프로세서
- `main.py` — 단건 처리 파이프라인 (pending 항목을 순차 처리)
  1. Cobalt로 미디어 다운로드 (Instagram/Threads)
  2. 캡션 추출, 이미지 OCR, 영상 STT (Gemini)
  3. YouTube: yt-dlp 자막 추출 → Gemini STT 폴백
  4. Web: trafilatura로 아티클 스크래핑
  5. Gemini로 AI 요약 생성
  6. Notion에 페이지 저장
  7. Telegram 알림 전송
- `main_digest.py` — 주간 다이제스트 (기간 내 콘텐츠를 카테고리별 그룹핑 → 요약)
- `main_curate.py` — 큐레이션 (팩트체크 → 주제별 Living Document → 주차별 뉴스)
  - `fact_checker.py` — Gemini + Google Search grounding 팩트체크
  - `topic_curator.py` — 주제별(main_subject) Notion 페이지 관리
  - `weekly_curator.py` — ISO 주차별 뉴스 Notion 페이지 관리
  - `curator.py` — 큐레이션 오케스트레이션
- 엔트리포인트: `pipeline/main.py`, `pipeline/main_digest.py [days]`, `pipeline/main_curate.py`

### dashboard/ — 웹 대시보드 (FastAPI)
- 전체 현황 카드 (pending/processing/done/failed) + 오늘/주간/전체 통계
- 항목 목록 (상태별 필터, 페이지네이션, 상세 모달)
- 실패 항목 에러 전문 + 개별/전체 리트라이
- 큐레이션 현황 (주제별/주차별 페이지 목록)
- 다이제스트 목록
- Tailwind CDN + HTMX (빌드 불필요)
- 인증: `DASHBOARD_SECRET` 설정 시 Bearer 토큰 또는 `?token=` 쿼리 파라미터
- 엔트리포인트: `cd dashboard && python app.py`

### cobalt/ — 셀프호스팅 미디어 다운로더
- `ghcr.io/imputnet/cobalt:11` Docker 이미지, 포트 9000

### supabase/migrations/ — DB 스키마
- `001_create_content_queue.sql` — 콘텐츠 큐 테이블
- `002_add_web_platform.sql` — web 플랫폼 추가
- `003_create_digest.sql` — 다이제스트/다이제스트 아이템 테이블
- `004_add_curation_fields.sql` — 큐레이션 필드 + topic_pages/weekly_pages/curation_log 테이블

## 기술 스택

- **Python 3.12** (`python:3.12-slim` Docker)
- **python-telegram-bot 21.x** — Telegram Bot API
- **supabase-py** — Supabase (PostgreSQL) 클라이언트
- **google-generativeai** — Gemini (OCR, STT, 요약)
- **notion-client** — Notion API
- **httpx** — HTTP 클라이언트 (Cobalt API 호출)
- **yt-dlp** — YouTube 자막/메타데이터 추출
- **trafilatura** — 웹 아티클 본문 추출
- **ffmpeg** — 영상 처리 (pipeline Dockerfile에서 설치)
- **FastAPI + Jinja2 + HTMX** — 웹 대시보드

## 코딩 컨벤션

- 환경변수는 각 컴포넌트의 `config.py`에서 `python-dotenv`로 로드 (`os.environ[]`)
- 한국어 주석 사용
- 비동기 코드는 `asyncio` 기반
- 로깅: `logging` 모듈, `%(asctime)s [%(levelname)s] %(name)s: %(message)s` 포맷
- 타입 힌트 적극 사용 권장

## DB 스키마 요약

### content_queue
| 컬럼 | 타입 | 설명 |
|---|---|---|
| id | uuid (PK) | 자동생성 |
| url | text | 원본 URL |
| platform | text | instagram, threads, youtube, linkedin, web |
| content_type | text | reel, carousel, single, thread |
| status | text | pending → processing → done / failed |
| caption, ocr_text, stt_text | text | 추출된 텍스트 |
| ai_summary | jsonb | AI 요약 결과 |
| notion_page_id | text | Notion 페이지 ID |
| published_at | date | 실제 발생일 (팩트체크로 보정) |
| content_nature | text | news / reference |
| main_subject | text | 핵심 주제 |
| fact_checked | boolean | 팩트체크 완료 여부 |

### topic_pages / weekly_pages / curation_log / digest / digest_items
- 큐레이션 및 다이제스트 관련 테이블

## 주요 명령어

```bash
cd cobalt && docker compose up -d          # Cobalt 실행
cd bot && python main.py                   # Bot 로컬 실행
cd pipeline && python main.py              # Pipeline 실행
cd pipeline && python main_digest.py 7     # 다이제스트 (7일)
cd pipeline && python main_curate.py       # 큐레이션
cd dashboard && python app.py              # 대시보드
docker compose up -d                       # 전체 배포
docker compose up -d --build <서비스명>     # 개별 재배포
```

## 환경변수

| 파일 | 필수 변수 |
|---|---|
| `.env` | CLOUDFLARE_TUNNEL_TOKEN |
| `bot/.env` | TELEGRAM_BOT_TOKEN, SUPABASE_URL, SUPABASE_KEY |
| `pipeline/.env` | GEMINI_API_KEY, NOTION_TOKEN, NOTION_DATABASE_ID, NOTION_DIGEST_DATABASE_ID, SUPABASE_URL, SUPABASE_SERVICE_KEY, TELEGRAM_BOT_TOKEN, TELEGRAM_CHAT_ID |
| `dashboard/.env` | SUPABASE_URL, SUPABASE_SERVICE_KEY, DASHBOARD_SECRET |

## 주의사항

- `.env` 파일에 실제 크레덴셜이 있으므로 절대 커밋하지 말 것
- WSL2 Linux 파일시스템(`/home/hwista/instagram-archiver/`)에서 작업
- 대시보드 수정 후 반드시 `docker compose up -d --build dashboard`
- Gemini rate limit → `gemini_retry.py` 재시도 로직 참고
- DB FK 삭제 순서: digest_items → curation_log → digest → weekly_pages → topic_pages → content_queue
