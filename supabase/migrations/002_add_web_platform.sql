-- platform에 'web', 'youtube', 'linkedin' 추가
alter table content_queue drop constraint content_queue_platform_check;
alter table content_queue add constraint content_queue_platform_check
  check (platform in ('instagram', 'threads', 'web', 'youtube', 'linkedin'));

-- content_type에 'article', 'video' 추가
alter table content_queue drop constraint content_queue_content_type_check;
alter table content_queue add constraint content_queue_content_type_check
  check (content_type in ('reel', 'carousel', 'single', 'thread', 'article', 'video'));
