-- content_queue에 큐레이션 관련 컬럼 추가
ALTER TABLE content_queue ADD COLUMN IF NOT EXISTS published_at date;
ALTER TABLE content_queue ADD COLUMN IF NOT EXISTS content_nature text
  CHECK (content_nature IN ('news', 'reference'));
ALTER TABLE content_queue ADD COLUMN IF NOT EXISTS main_subject text;
ALTER TABLE content_queue ADD COLUMN IF NOT EXISTS fact_checked boolean DEFAULT false;

-- 주제별 Living Document 매핑
CREATE TABLE IF NOT EXISTS topic_pages (
  id            uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  topic_name    text NOT NULL UNIQUE,
  notion_page_id text NOT NULL,
  item_count    int NOT NULL DEFAULT 0,
  created_at    timestamptz NOT NULL DEFAULT now(),
  updated_at    timestamptz NOT NULL DEFAULT now()
);

-- 주차별 뉴스 페이지 매핑
CREATE TABLE IF NOT EXISTS weekly_pages (
  id            uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  year_week     text NOT NULL UNIQUE,  -- e.g. "2026-W07"
  notion_page_id text NOT NULL,
  item_count    int NOT NULL DEFAULT 0,
  created_at    timestamptz NOT NULL DEFAULT now(),
  updated_at    timestamptz NOT NULL DEFAULT now()
);

-- 큐레이션 이력 (어떤 항목이 어디에 큐레이션되었는지)
CREATE TABLE IF NOT EXISTS curation_log (
  id            uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  content_id    uuid REFERENCES content_queue(id) ON DELETE CASCADE,
  target_type   text NOT NULL CHECK (target_type IN ('topic', 'weekly')),
  target_id     uuid NOT NULL,  -- topic_pages.id 또는 weekly_pages.id
  created_at    timestamptz NOT NULL DEFAULT now(),
  UNIQUE (content_id, target_type)
);

CREATE INDEX IF NOT EXISTS idx_content_queue_fact_checked ON content_queue (fact_checked) WHERE status = 'done';
CREATE INDEX IF NOT EXISTS idx_content_queue_main_subject ON content_queue (main_subject);
CREATE INDEX IF NOT EXISTS idx_curation_log_content_id ON curation_log (content_id);
