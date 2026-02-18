create table content_queue (
  id            uuid        primary key default gen_random_uuid(),
  url           text        not null,
  platform      text        check (platform in ('instagram', 'threads')),
  content_type  text        check (content_type in ('reel', 'carousel', 'single', 'thread')),
  source        text        check (source in ('telegram', 'shortcut')),
  status        text        not null default 'pending'
                            check (status in ('pending', 'processing', 'done', 'failed')),
  caption       text,
  ocr_text      text,
  stt_text      text,
  ai_summary    jsonb,
  notion_page_id text,
  error_message text,
  created_at    timestamptz not null default now(),
  processed_at  timestamptz
);

create index idx_content_queue_status on content_queue (status);
create index idx_content_queue_created_at on content_queue (created_at);
