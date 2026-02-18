# 레포지토리 구조 & 아키텍처 문서

> Instagram Archiver — 콘텐츠 아카이빙 시스템 전체 구조 분석

---

## 1. 시스템 개요

Telegram으로 URL을 수신 → 미디어 다운로드 → AI 텍스트 추출/요약 → Notion 저장 → Telegram 알림하는 **완전 자동화 콘텐츠 아카이빙 파이프라인**.

```
                ┌─────────────┐
                │  사용자       │
                │  (Telegram)  │
                └──────┬──────┘
                       │ URL 전송
                       ▼
              ┌────────────────┐
              │   bot/         │ Telegram Bot
              │   main.py      │ (python-telegram-bot)
              └───────┬────────┘
                      │ Supabase INSERT
                      ▼
           ┌─────────────────────┐
           │   Supabase          │
           │   content_queue     │ (PostgreSQL)
           └─────────┬──────────┘
                     │ fetch pending
                     ▼
           ┌──────────────────────────────────────────────────────┐
           │   pipeline/main.py                                   │
           │                                                      │
           │  ┌──────────┐  ┌──────┐  ┌──────┐  ┌───────────┐   │
           │  │ cobalt.py │  │ocr.py│  │stt.py│  │summarizer │   │
           │  │ (다운로드) │  │(OCR) │  │(STT) │  │  .py      │   │
           │  └─────┬────┘  └──┬───┘  └──┬───┘  │ (AI요약)   │   │
           │        │          │          │       └─────┬─────┘   │
           │        ▼          ▼          ▼             ▼         │
           │    Cobalt API   Gemini     Gemini       Gemini       │
           │    (포트 9000)  Vision     Video       Flash         │
           │                (Lite)     (Flash)     (JSON)        │
           │                                                      │
           │  ┌──────────────┐  ┌───────────┐                    │
           │  │ notion_save  │  │ notifier  │                    │
           │  │  .py         │  │  .py      │                    │
           │  └──────┬───────┘  └─────┬─────┘                    │
           │         ▼                ▼                           │
           │     Notion API     Telegram API                     │
           │                                                      │
           │  ┌──────────────────────────────────────────┐       │
           │  │ curator.py (자동 큐레이션)                │       │
           │  │  fact_checker → topic_curator             │       │
           │  │                → weekly_curator            │       │
           │  └──────────────────────────────────────────┘       │
           └──────────────────────────────────────────────────────┘
                     │
                     ▼
           ┌──────────────────┐
           │   dashboard/     │ FastAPI + HTMX
           │   app.py         │ (Tailwind CDN)
           └──────────────────┘
```

---

## 2. 디렉토리 트리

```
instagram-archiver/
│
├── bot/                          # 컴포넌트 1: Telegram Bot
│   ├── main.py                   # 엔트리포인트 — 핸들러 등록 + polling
│   ├── handlers.py               # 메시지/커맨드 핸들러 (363줄)
│   ├── url_parser.py             # URL 추출 + 플랫폼 감지 (정규식)
│   ├── database.py               # Supabase CRUD (bot 전용, 160줄)
│   ├── config.py                 # 환경변수 로드 (dotenv)
│   ├── Dockerfile                # python:3.12-slim
│   └── requirements.txt          # python-telegram-bot, supabase, dotenv
│
├── pipeline/                     # 컴포넌트 2: 배치 프로세서
│   ├── main.py                   # 엔트리포인트 — 단건 처리 파이프라인 (229줄)
│   ├── main_digest.py            # 엔트리포인트 — 다이제스트 생성
│   ├── main_curate.py            # 엔트리포인트 — 큐레이션 실행
│   ├── cobalt.py                 # Cobalt API 미디어 다운로더
│   ├── caption.py                # yt-dlp로 캡션 추출
│   ├── ocr.py                    # Gemini Vision OCR
│   ├── stt.py                    # Gemini Video STT + 화면 텍스트
│   ├── summarizer.py             # Gemini AI 요약 (구조화 JSON)
│   ├── web_scraper.py            # trafilatura 웹 스크래핑
│   ├── youtube.py                # yt-dlp 메타/자막 + VTT 파싱
│   ├── notion_save.py            # Notion 페이지 생성 (271줄)
│   ├── notifier.py               # Telegram 알림 전송
│   ├── gemini_retry.py           # Gemini rate limit 재시도 래퍼
│   ├── digest.py                 # 다이제스트 오케스트레이션
│   ├── digest_grouper.py         # Union-Find 기반 콘텐츠 그룹핑
│   ├── digest_summarizer.py      # Gemini 통합 요약 생성
│   ├── curator.py                # 큐레이션 오케스트레이션
│   ├── fact_checker.py           # Gemini + Google Search 팩트체크
│   ├── topic_curator.py          # 주제별 Living Document 관리
│   ├── weekly_curator.py         # ISO 주차별 뉴스 페이지 관리
│   ├── database.py               # Supabase CRUD (pipeline 전용, 226줄)
│   ├── config.py                 # 환경변수 로드 (dotenv)
│   ├── Dockerfile                # python:3.12-slim + ffmpeg
│   └── requirements.txt          # httpx, supabase, generativeai 등
│
├── dashboard/                    # 컴포넌트 3: 웹 대시보드
│   ├── app.py                    # FastAPI 엔트리포인트 (250줄)
│   ├── database.py               # Supabase CRUD (dashboard 전용, 227줄)
│   ├── config.py                 # 환경변수 로드 (dotenv)
│   ├── templates/
│   │   └── index.html            # Jinja2 + Tailwind CDN + HTMX
│   ├── Dockerfile                # python:3.12-slim
│   └── requirements.txt          # fastapi, jinja2, uvicorn 등
│
├── cobalt/                       # Cobalt 셀프호스팅
│   ├── docker-compose.yml        # ghcr.io/imputnet/cobalt:11
│   └── cookies/                  # (선택) 비공개 계정용 쿠키
│
├── supabase/migrations/          # DB 스키마 (순차 적용)
│   ├── 001_create_content_queue.sql   # 메인 큐 테이블
│   ├── 002_add_web_platform.sql       # web/youtube/linkedin 확장
│   ├── 003_create_digest.sql          # digest + digest_items
│   └── 004_add_curation_fields.sql    # 큐레이션 4개 테이블/컬럼
│
├── docker-compose.yml            # 전체 서비스 오케스트레이션
├── .env                          # 루트 환경변수 (Cloudflare)
├── .env.example                  # 환경변수 템플릿
├── CLAUDE.md                     # Claude Code CLI 프로젝트 문서
├── AGENTS.md                     # Codex CLI 프로젝트 문서
├── .claude/                      # Claude Code CLI 설정
│   ├── settings.json             # 도구 허용/차단 설정
│   └── commands/                 # 커스텀 슬래시 커맨드 (8개)
├── .gitignore                    # .env, .venv, __pycache__ 등
├── .claudeignore                 # Claude 컨텍스트 제외 목록
├── codex.json                    # Codex CLI 설정
├── history.md                    # 개발 히스토리
├── getting-started.md            # 시작 가이드
└── README.md                     # 프로젝트 소개
```

---

## 3. 기술 스택

| 영역 | 기술 | 용도 |
|---|---|---|
| **런타임** | Python 3.12 | 전 컴포넌트 공통 |
| **Telegram** | python-telegram-bot 21.x | Bot API (polling 방식) |
| **DB** | Supabase (PostgreSQL) | supabase-py 클라이언트 |
| **AI/ML** | Google Gemini | OCR (`gemini-2.5-flash-lite`), STT+화면텍스트 (`gemini-2.5-flash`), AI요약 (`gemini-2.5-flash`) |
| **미디어** | Cobalt (셀프호스팅) | Instagram/YouTube 미디어 다운로드 |
| **메타데이터** | yt-dlp | 캡션 추출, YouTube 자막/메타 |
| **웹 스크래핑** | trafilatura | 웹 아티클 본문 추출 |
| **영상 처리** | ffmpeg | Gemini 업로드 전 영상 처리 |
| **노트** | Notion API (notion-client) | 구조화된 페이지 저장 |
| **HTTP** | httpx | Cobalt API, Telegram API 호출 |
| **대시보드** | FastAPI + Jinja2 + HTMX | 서버사이드 렌더링 SPA |
| **UI** | Tailwind CSS (CDN) | 스타일링 (빌드 불필요) |
| **배포** | Docker Compose | 4개 서비스 오케스트레이션 |
| **네트워크** | Cloudflare Tunnel | 대시보드 HTTPS 노출 |

---

## 4. DB 스키마 (6개 테이블)

```
┌──────────────────┐       ┌──────────────────┐
│  content_queue   │◄──────│  digest_items     │
│  (메인 큐)       │  M:N  │  (다이제스트↔콘텐츠)│
│                  │       └────────┬─────────┘
│  id (PK)         │                │
│  url             │       ┌────────▼─────────┐
│  platform        │       │  digest           │
│  content_type    │       │  (다이제스트 메타)  │
│  status          │       └──────────────────┘
│  caption         │
│  ocr_text        │       ┌──────────────────┐
│  stt_text        │◄──────│  curation_log     │
│  ai_summary      │       │  (큐레이션 이력)   │
│  notion_page_id  │       │  content_id (FK)  │
│  published_at    │       │  target_type      │
│  content_nature  │       │  target_id        │
│  main_subject    │       └──────────────────┘
│  fact_checked    │
│  error_message   │       ┌──────────────────┐
│  created_at      │       │  topic_pages      │
│  processed_at    │       │  (주제별 페이지)   │
└──────────────────┘       │  topic_name (UQ)  │
                           │  notion_page_id   │
                           │  item_count       │
                           └──────────────────┘
                           ┌──────────────────┐
                           │  weekly_pages     │
                           │  (주차별 페이지)   │
                           │  year_week (UQ)   │
                           │  notion_page_id   │
                           │  item_count       │
                           └──────────────────┘
```

### 상태 머신 (content_queue.status)

```
pending ──→ processing ──→ done
                │              │
                └──→ failed    │
                      │        │
                      └── (retry) ──→ pending
```

---

## 5. 프로세스 흐름 — 상세 함수 추적

### 5.1 콘텐츠 수집 (Bot → DB)

```
사용자가 Telegram에 URL 전송
    │
    ▼
bot/main.py::main()
    │ ApplicationBuilder().token(...).build()
    │ MessageHandler(filters.TEXT, handle_message) 등록
    │ app.run_polling()
    │
    ▼
bot/handlers.py::handle_message(update, context)
    │
    ├─ url_parser.py::extract_urls(text)       # 정규식으로 URL 추출
    │  └─ re.compile(r"https?://[^\s]+")
    │
    ├─ url_parser.py::detect_platform(url)     # 플랫폼 감지
    │  └─ instagram / threads / youtube / linkedin → 매칭
    │  └─ 나머지 → "web"
    │
    ├─ database.py::is_duplicate(url)          # URL 정규화 후 중복 체크
    │  └─ _normalize_url() → 쿼리파라미터 제거
    │  └─ .like("url", f"{normalized}%")
    │
    ├─ database.py::insert_content(url, platform)
    │  └─ content_queue INSERT {status: "pending", source: "telegram"}
    │
    └─ asyncio.create_task(_run_pipeline())    # 즉시 파이프라인 트리거
       └─ subprocess 실행: python pipeline/main.py
```

### 5.2 단건 처리 파이프라인 (Pipeline)

```
pipeline/main.py::run_batch()                  ← if __name__ == "__main__"
    │
    ├─ database.py::fetch_pending(limit=20)
    │  └─ status='pending' 조회 → 즉시 'processing'으로 변경
    │
    ├─ for item in items:
    │      process_item(item, tmp_dir)
    │
    └─ notifier.py::send_batch_report()
       └─ 배치 결과 Telegram 알림

process_item(item, work_dir)
    │
    ├── [플랫폼 분기]
    │
    │   instagram / threads:
    │   └─ _process_social(item, work_dir)
    │      ├─ cobalt.py::download_media(url, work_dir)
    │      │  └─ POST http://cobalt-api:9000 → 미디어 파일 저장
    │      │  └─ 응답 타입: picker(캐러셀) / tunnel,redirect(단일)
    │      │
    │      ├─ caption.py::extract_caption(url)
    │      │  └─ yt-dlp --dump-json → description 추출
    │      │
    │      ├─ [video?] stt.py::analyze_video(path)
    │      │  └─ genai.upload_file() → Gemini Flash
    │      │  └─ 음성 텍스트 + 화면 텍스트 동시 추출
    │      │
    │      └─ [image?] ocr.py::ocr_multiple(paths)
    │         └─ ocr_image() × N → Gemini Vision Lite
    │         └─ 이미지 내 텍스트 추출
    │
    │   youtube:
    │   └─ _process_youtube(item, work_dir)
    │      ├─ youtube.py::get_metadata(url)
    │      │  └─ yt-dlp --dump-json → title, description
    │      │
    │      ├─ youtube.py::get_subtitles(url, work_dir)
    │      │  └─ yt-dlp --write-subs --write-auto-subs → VTT
    │      │  └─ _parse_vtt() → 순수 텍스트 변환
    │      │
    │      └─ [자막 없으면] Cobalt 다운로드 → stt.py::analyze_video()
    │
    │   web / linkedin:
    │   └─ _process_web(item)
    │      └─ web_scraper.py::extract_web_content(url)
    │         └─ httpx GET → trafilatura.extract() → 본문 텍스트
    │
    ├── summarizer.py::summarize(caption, ocr_text, stt_text)
    │   └─ Gemini Flash (JSON 모드)
    │   └─ 프롬프트: 시스템 역할 + 캡션/OCR/STT 통합 분석
    │   └─ 반환: {title, category, summary, key_points, tags,
    │             main_subject, content_nature, estimated_event_date, ...}
    │
    ├── notion_save.py::save_to_notion(data, url, platform, ...)
    │   └─ Notion DB에 페이지 생성 (속성 15개+)
    │   └─ 선택적 속성(주제, 콘텐츠 성격, 게시일) → 시도 후 폴백
    │
    ├── database.py::mark_done(item_id, ...)
    │   └─ status="done" + 모든 추출 결과 업데이트
    │   └─ published_at, content_nature, main_subject 포함
    │
    └── curator.py::run_curate()                ← 자동 큐레이션 (done > 0일 때)
        └─ (5.4 참조)
```

### 5.3 다이제스트 생성

```
pipeline/main_digest.py [days]
    │ asyncio.run(run_digest(days))
    │
    ▼
digest.py::run_digest(days=7)
    │
    ├─ database.py::fetch_done_items_for_digest(days)
    │  └─ 최근 N일 done 항목 중 미사용 항목만 조회
    │  └─ digest_items에 이미 있는 content_id 제외
    │
    ├─ digest_grouper.py::build_groups(items)
    │  └─ 1차: category 기준 분류
    │  └─ 2차: Union-Find — tags+tools 교집합 ≥ 2이면 클러스터
    │  └─ 3차: 소규모 클러스터 → "기타" 합산
    │  └─ 4차: 대규모 그룹 → 20개 단위 분할
    │
    ├─ for group in groups:
    │  ├─ digest_summarizer.py::synthesize_digest(group)
    │  │  └─ Gemini Flash (JSON 모드) — 그룹 통합 요약
    │  │  └─ 반환: {digest_title, theme_description, sections[],
    │  │           key_insights[], combined_action_items[], tags[]}
    │  │
    │  ├─ database.py::create_digest_record(...)
    │  │  └─ digest 테이블 INSERT {status: "processing"}
    │  │
    │  ├─ notion_save.py::save_digest_to_notion(...)
    │  │  └─ Notion 다이제스트 DB에 구조화 페이지 생성
    │  │  └─ 블록: callout + heading/paragraph × N + 인사이트 + to_do + 원본링크
    │  │
    │  ├─ database.py::link_digest_items(digest_id, content_ids)
    │  │  └─ digest_items M:N 매핑 일괄 삽입
    │  │
    │  └─ database.py::update_digest(digest_id, status="done", ...)
    │
    └─ notifier.py::send_digest_report(days, groups, items, results)
```

### 5.4 큐레이션 (팩트체크 → 주제별 → 주차별)

```
pipeline/main_curate.py
    │ asyncio.run(run_curate())
    │
    ▼
curator.py::run_curate()
    │
    ├── [1단계: 팩트체크]
    │   ├─ database.py::fetch_unfactchecked_items()
    │   │  └─ status=done AND fact_checked=false
    │   │
    │   └─ for item in unchecked:
    │      ├─ fact_checker.py::fact_check(item)
    │      │  └─ Gemini Flash + Google Search grounding 도구
    │      │  └─ 주요 주장 웹 검색 검증
    │      │  └─ 반환: {verified, verified_date, corrections, confidence, sources}
    │      │
    │      └─ database.py::update_fact_checked(item_id, fact_checked=True, published_at=verified_date)
    │         └─ 검증된 날짜로 published_at 보정
    │
    ├── [2단계: 주제별 큐레이션]
    │   ├─ database.py::fetch_uncurated_items("topic")
    │   │  └─ curation_log에 해당 target_type 없는 done 항목
    │   │
    │   └─ for item in uncurated:
    │      └─ topic_curator.py::curate_to_topic(item)
    │         ├─ main_subject 기준으로 topic_pages 조회
    │         ├─ [없으면] _create_topic_page() → Notion 신규 생성
    │         ├─ _build_item_blocks() → Notion 블록 변환
    │         ├─ notion.blocks.children.append() → 기존 페이지에 추가
    │         ├─ database.py::upsert_topic_page() → 카운트 업데이트
    │         └─ database.py::log_curation() → 이력 기록
    │
    └── [3단계: 주차별 큐레이션 (뉴스만)]
        ├─ database.py::fetch_uncurated_items("weekly")
        │  └─ content_nature == "news" 필터링
        │
        └─ for item in news_items:
           └─ weekly_curator.py::curate_to_weekly(item)
              ├─ _calc_year_week(published_at) → "2026-W07" 형식
              ├─ [없으면] _create_weekly_page() → Notion 신규 생성
              ├─ _build_news_blocks() → Notion 블록 변환
              ├─ notion.blocks.children.append()
              ├─ database.py::upsert_weekly_page()
              └─ database.py::log_curation()
```

### 5.5 대시보드 (Dashboard)

```
dashboard/app.py                              ← uvicorn 실행
    │
    ├── FastAPI 라우팅
    │   ├─ GET  /                → index.html (메인 대시보드)
    │   ├─ GET  /api/stats       → get_overview_stats()
    │   ├─ GET  /api/items       → get_items(status, page, per_page)
    │   │                          HTMX → HTML partial / 아니면 JSON
    │   ├─ GET  /api/items/{id}  → get_item_detail(id)
    │   ├─ GET  /api/failed      → get_failed_items()
    │   ├─ GET  /api/digests     → get_digests(page, per_page)
    │   ├─ GET  /api/curation/topics  → get_topic_pages()
    │   ├─ GET  /api/curation/weekly  → get_weekly_pages()
    │   ├─ POST /api/retry/{id}  → retry_failed_item(id)
    │   ├─ POST /api/retry-all   → retry_all_failed_items()
    │   └─ POST /api/reset       → reset_all_data() (confirm="RESET" 필수)
    │
    ├── 인증: verify_auth()
    │   └─ DASHBOARD_SECRET 설정 시 Bearer 토큰 또는 ?token= 검증
    │
    └── 렌더링: Jinja2 + HTMX
        └─ templates/index.html (Tailwind CDN, 빌드 불필요)
```

### 5.6 Bot 커맨드 → Pipeline 호출 관계

```
/status   → handlers.py::handle_status()   → database.py::get_enhanced_today_stats()
/process  → handlers.py::handle_process()  → subprocess: pipeline/main.py
/digest   → handlers.py::handle_digest()   → subprocess: pipeline/main_digest.py [days]
/curate   → handlers.py::handle_curate()   → subprocess: pipeline/main_curate.py
/failed   → handlers.py::handle_failed()   → database.py::get_failed_items()
/retry    → handlers.py::handle_retry()    → database.py::retry_item_by_prefix() or retry_all_failed()
                                              → _run_pipeline() (자동 트리거)
/items    → handlers.py::handle_items()    → database.py::get_recent_items()
(URL)     → handlers.py::handle_message()  → database.py::insert_content()
                                              → _run_pipeline() (자동 트리거)
```

---

## 6. 외부 서비스 연동

| 서비스 | 호출 위치 | 통신 방식 | 주요 함수 |
|---|---|---|---|
| **Cobalt API** | `pipeline/cobalt.py` | HTTP POST (httpx) | `download_media()` |
| **Gemini Vision** | `pipeline/ocr.py` | google-generativeai SDK | `ocr_image()` |
| **Gemini Video** | `pipeline/stt.py` | genai.upload_file → generate | `analyze_video()` |
| **Gemini Flash** | `pipeline/summarizer.py` | JSON 모드 generate | `summarize()` |
| **Gemini Flash** | `pipeline/digest_summarizer.py` | JSON 모드 generate | `synthesize_digest()` |
| **Gemini + Search** | `pipeline/fact_checker.py` | 구글검색 grounding 도구 | `fact_check()` |
| **Notion API** | `pipeline/notion_save.py` | notion-client SDK | `save_to_notion()`, `save_digest_to_notion()` |
| **Notion API** | `pipeline/topic_curator.py` | notion-client SDK | `curate_to_topic()` |
| **Notion API** | `pipeline/weekly_curator.py` | notion-client SDK | `curate_to_weekly()` |
| **Telegram API** | `pipeline/notifier.py` | HTTP POST (httpx) | `send_notification()` |
| **Supabase** | `*/database.py` × 3 | supabase-py SDK | 각 CRUD 함수 |
| **yt-dlp** | `pipeline/caption.py`, `youtube.py` | subprocess CLI | `extract_caption()`, `get_subtitles()` |

---

## 7. Gemini 모델 사용 전략

| 모델 | 환경변수 | 용도 | 파일 |
|---|---|---|---|
| `gemini-2.5-flash-lite` | `GEMINI_MODEL_LITE` | 이미지 OCR (가벼운 작업) | `ocr.py` |
| `gemini-2.5-flash` | `GEMINI_MODEL_FLASH` | STT, AI요약, 다이제스트, 팩트체크 (복잡한 작업) | `stt.py`, `summarizer.py`, `digest_summarizer.py`, `fact_checker.py` |

Rate limit 대응: `gemini_retry.py::call_with_retry()` — 최대 3회, 30/60/90초 대기.

---

## 8. 배포 아키텍처

```
Docker Compose (docker-compose.yml)
    │
    ├── cobalt-api       # ghcr.io/imputnet/cobalt:11, 포트 9000
    │
    ├── bot              # ./bot Dockerfile, depends_on: cobalt-api
    │   └── volumes: ./pipeline:/pipeline:ro  (subprocess용)
    │
    ├── dashboard        # ./dashboard Dockerfile, 포트 8000
    │
    └── cloudflared      # cloudflare/cloudflared:latest
        └── TUNNEL_TOKEN → archiver.hwista.com → dashboard:8000
```

- **Cobalt**: read-only 컨테이너, Instagram/YouTube 미디어 프록시
- **Bot**: pipeline 디렉토리를 read-only 마운트해서 subprocess로 파이프라인 직접 실행
- **Dashboard**: FastAPI 독립 서비스
- **Cloudflared**: Cloudflare Tunnel로 대시보드 HTTPS 노출

---

## 9. 환경변수 매핑

| 컴포넌트 | .env 위치 | 변수 | 사용처 |
|---|---|---|---|
| **bot** | `bot/.env` | `TELEGRAM_BOT_TOKEN` | `main.py` (polling) |
|  |  | `SUPABASE_URL`, `SUPABASE_KEY` | `database.py` (CRUD) |
| **pipeline** | `pipeline/.env` | `COBALT_API_URL` | `cobalt.py` (다운로드) |
|  |  | `GEMINI_API_KEY` | `ocr.py`, `stt.py`, `summarizer.py` 등 |
|  |  | `GEMINI_MODEL_LITE`, `GEMINI_MODEL_FLASH` | 모델 선택 (기본값 있음) |
|  |  | `NOTION_TOKEN`, `NOTION_DATABASE_ID` | `notion_save.py`, `*_curator.py` |
|  |  | `NOTION_DIGEST_DATABASE_ID` | `notion_save.py` (다이제스트) |
|  |  | `SUPABASE_URL`, `SUPABASE_SERVICE_KEY` | `database.py` |
|  |  | `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID` | `notifier.py` (알림) |
| **dashboard** | `dashboard/.env` | `SUPABASE_URL`, `SUPABASE_SERVICE_KEY` | `database.py` |
|  |  | `DASHBOARD_SECRET` | `app.py` (인증, 선택) |
|  |  | `DASHBOARD_HOST`, `DASHBOARD_PORT` | `app.py` (기본 0.0.0.0:8000) |
| **루트** | `.env` | `CLOUDFLARE_TUNNEL_TOKEN` | `docker-compose.yml` |

---

## 10. 핵심 설계 패턴

| 패턴 | 적용 위치 | 설명 |
|---|---|---|
| **이벤트 드리븐 트리거** | `bot/handlers.py` | URL 수신 즉시 파이프라인 subprocess 실행 |
| **Lock 기반 중복 방지** | `bot/handlers.py` | `asyncio.Lock()`으로 pipeline/digest/curate 동시 실행 차단 |
| **Optimistic Lock** | `pipeline/database.py::fetch_pending()` | 조회와 동시에 status를 processing으로 변경 |
| **플랫폼별 전략 패턴** | `pipeline/main.py::process_item()` | platform에 따라 `_process_social` / `_process_youtube` / `_process_web` 분기 |
| **Fallback 체인** | `pipeline/main.py` | Threads Cobalt 실패 → web scraping / YouTube 자막 없음 → Gemini STT |
| **Union-Find 클러스터링** | `pipeline/digest_grouper.py` | tags+tools 유사도로 콘텐츠 자동 그룹핑 |
| **Living Document** | `pipeline/topic_curator.py` | 주제별 Notion 페이지에 콘텐츠 계속 append |
| **Retry with Backoff** | `pipeline/gemini_retry.py` | Gemini rate limit 시 30s × 시도횟수 대기 |
| **HTMX Partial Render** | `dashboard/app.py` | HX-Request 헤더 감지 → HTML partial 또는 JSON 반환 |
| **URL 정규화** | `bot/database.py` | 쿼리파라미터 제거로 중복 URL 방지 |
| **자동 큐레이션** | `pipeline/main.py` | 배치 완료 후 done > 0이면 `run_curate()` 자동 호출 |
