-- digest: 다이제스트 이력
create table digest (
  id            uuid primary key default gen_random_uuid(),
  title         text not null,
  period_start  date not null,
  period_end    date not null,
  category      text,
  theme         text,
  ai_digest     jsonb,
  notion_page_id text,
  source_count  int not null default 0,
  status        text not null default 'pending'
                check (status in ('pending', 'processing', 'done', 'failed')),
  error_message text,
  created_at    timestamptz not null default now()
);

-- digest_items: 어떤 항목이 어떤 다이제스트에 포함되었는지 추적 (중복 방지)
create table digest_items (
  digest_id  uuid references digest(id) on delete cascade,
  content_id uuid references content_queue(id) on delete cascade,
  primary key (digest_id, content_id)
);

create index idx_digest_status on digest (status);
create index idx_digest_period on digest (period_start, period_end);
