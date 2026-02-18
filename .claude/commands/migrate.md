Supabase SQL 마이그레이션 파일을 확인하고 적용합니다.

마이그레이션 파일 목록 확인:
```bash
ls -la supabase/migrations/
```

Supabase CLI가 있는 경우:
```bash
supabase db push
```

수동 적용 (psql):
```bash
psql $DATABASE_URL -f supabase/migrations/001_create_content_queue.sql
psql $DATABASE_URL -f supabase/migrations/002_add_web_platform.sql
psql $DATABASE_URL -f supabase/migrations/003_create_digest.sql
```
