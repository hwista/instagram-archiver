# 개발 이력

Instagram Archiver 프로젝트의 개발 과정 타임라인과 설계 결정 기록.

## 개발 타임라인

### Phase 1: 코어 파이프라인

**목표**: Telegram → Cobalt → Gemini → Notion 기본 흐름 구축

- `001_create_content_queue.sql` — 콘텐츠 큐 테이블 설계 (instagram, threads 플랫폼)
- **Bot**: Telegram에서 URL 수신 → 플랫폼 감지 → Supabase에 저장
- **Pipeline**: pending 항목을 순차 처리
  1. Cobalt API로 미디어 다운로드
  2. 캡션 추출, 이미지 OCR, 영상 STT (Gemini)
  3. Gemini로 AI 요약 생성
  4. Notion에 페이지 저장
  5. Telegram 알림 전송
- 중복 URL 체크, 에러 핸들링, 상태 관리 (pending → processing → done/failed)

### Phase 2: 플랫폼 확장

**목표**: Instagram/Threads 외 플랫폼 지원

- `002_add_web_platform.sql` — platform에 youtube, web, linkedin 추가, content_type에 article, video 추가
- **YouTube**: yt-dlp로 자막 추출 → Gemini STT 폴백
- **Web**: trafilatura로 아티클 본문 스크래핑
- **LinkedIn**: URL 감지 + 웹 스크래핑 처리
- URL 파서(`url_parser.py`)에 플랫폼 자동 감지 로직 추가

### Phase 3: 다이제스트 시스템

**목표**: 수집된 콘텐츠를 주기적으로 요약

- `003_create_digest.sql` — digest, digest_items 테이블
- `digest_grouper.py` — 콘텐츠를 카테고리별로 자동 그룹핑
- `digest_summarizer.py` — 그룹별 AI 요약 생성
- `main_digest.py [days]` — 기간 지정 다이제스트 엔트리포인트
- Telegram `/digest` 명령어 추가
- Notion 다이제스트 전용 데이터베이스 연동

### Phase 4: 큐레이션 (팩트체크 + 주제별/주차별)

**목표**: 콘텐츠의 신뢰성 검증과 체계적 분류

- `004_add_curation_fields.sql`
  - content_queue에 published_at, content_nature, main_subject, fact_checked 추가
  - topic_pages, weekly_pages, curation_log 테이블 신규 생성
- **팩트체크**: Gemini + Google Search grounding으로 날짜/성격/주제 보정 (`fact_checker.py`)
- **주제별 큐레이션**: main_subject 기준 Notion Living Document 자동 관리 (`topic_curator.py`)
- **주차별 큐레이션**: ISO 주차 기준 뉴스 페이지 자동 생성 (`weekly_curator.py`)
- `curator.py` — 팩트체크 → 주제별 → 주차별 오케스트레이션
- Telegram `/curate` 명령어 추가

### Phase 5: 웹 대시보드 + 배포

**목표**: 웹 UI로 시스템 모니터링 및 조작

- **FastAPI + Jinja2 + HTMX** 기반 대시보드
  - 전체 현황 카드 (pending/processing/done/failed) + 오늘/주간/전체 통계
  - 항목 목록 (상태별 필터, 페이지네이션, 상세 모달)
  - 실패 항목 에러 전문 + 개별/전체 리트라이
  - 큐레이션 현황 (주제별/주차별 페이지 목록)
  - 다이제스트 목록
- Bearer 토큰 / `?token=` 쿼리 파라미터 인증
- Docker Compose로 전체 서비스 통합 (bot, dashboard, cobalt-api, cloudflared)
- Cloudflare Tunnel로 외부 접근 가능

### Phase 6: DevEx 및 운영 도구 (현재)

**목표**: 개발/운영 효율화

- 대시보드에 Bot Commands 레퍼런스 모달 추가
- 전체 데이터 초기화(Reset) 기능 — 3중 확인 플로우
- 프로젝트 문서 정비 (README.md, getting-started.md, history.md)
- CLAUDE.md에 배포 환경/에이전트 팁 추가
- Claude Code 커맨드 확장 (run-dashboard, deploy)

---

## 설계 결정

### Cobalt 셀프호스팅

Instagram, Threads 등의 미디어 다운로드를 위해 Cobalt을 셀프호스팅으로 선택.
외부 API에 의존하지 않으면서도 안정적인 미디어 추출이 가능하고,
Docker 이미지(`ghcr.io/imputnet/cobalt:11`)로 간편하게 배포할 수 있다.

### Gemini 선택

OCR, STT, 요약을 모두 하나의 AI 모델로 처리하기 위해 Google Gemini를 선택.
멀티모달(이미지+오디오+텍스트) 입력을 네이티브로 지원하며,
무료 티어에서도 충분한 호출량을 제공한다.
rate limit 대응을 위해 `gemini_retry.py`에 재시도 로직 구현.

### Supabase (PostgreSQL)

서버리스 PostgreSQL로 별도의 DB 인프라 관리 없이 사용.
supabase-py 클라이언트로 간편한 CRUD, 실시간 기능도 활용 가능.
마이그레이션 파일은 SQL Editor에서 수동 실행.

### HTMX + Tailwind CDN

대시보드의 빌드 프로세스를 완전히 제거하기 위해 선택.
HTMX로 서버 사이드 렌더링과 부분 업데이트를 결합하고,
Tailwind CDN으로 별도 빌드 없이 유틸리티 CSS 사용.
단일 HTML 파일로 전체 대시보드를 구성.

### Docker Compose 통합

모든 서비스를 단일 `docker-compose.yml`로 관리.
Cobalt, Bot, Dashboard, Cloudflare Tunnel을 하나의 명령어로 실행/중지 가능.
Bot 컨테이너에 pipeline 디렉토리를 read-only로 마운트하여 subprocess 실행.

---

## 발생한 문제점과 해결

### .env 키 노출

- `pipeline/.env.example`에 실제 API 키가 포함되어 있었음
- placeholder 값으로 교체하고 `.gitignore`에 `.env` 추가

### Gemini Rate Limit

- 무료 티어에서 빈번한 429 에러 발생
- `gemini_retry.py`에 지수 백오프 재시도 로직 구현
- 모델을 `gemini-2.5-flash-lite`(경량)와 `gemini-2.5-flash`(표준)로 이원화

### 텔레그램 메시지 길이 제한

- 4096자 초과 시 메시지 전송 실패
- `_send_long_message()` 헬퍼로 줄바꿈 기준 자동 분할 전송

### Cobalt 접근 차단

- Instagram이 Cobalt의 IP를 간헐적으로 차단
- 컨테이너 재시작으로 대응, 장기적으로는 프록시 검토

### Docker 네트워크 내 서비스 통신

- 로컬에서는 `localhost:9000`이지만 Docker 내에서는 `cobalt-api:9000`
- 환경변수(`COBALT_API_URL`)로 분리하여 환경별 설정 가능
