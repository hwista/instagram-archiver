from datetime import datetime, date, timedelta

from supabase import create_client

from config import SUPABASE_URL, SUPABASE_SERVICE_KEY

_client = create_client(SUPABASE_URL, SUPABASE_SERVICE_KEY)


def fetch_pending(limit: int = 20) -> list[dict]:
    """status='pending' 항목을 가져오고 즉시 'processing'으로 변경."""
    rows = (
        _client.table("content_queue")
        .select("*")
        .eq("status", "pending")
        .order("created_at")
        .limit(limit)
        .execute()
    ).data

    ids = [r["id"] for r in rows]
    if ids:
        _client.table("content_queue").update({"status": "processing"}).in_("id", ids).execute()

    return rows


def update_item(item_id: str, **fields) -> None:
    """content_queue 항목 필드 업데이트."""
    _client.table("content_queue").update(fields).eq("id", item_id).execute()


def mark_done(item_id: str, caption: str | None, ocr_text: str | None,
              stt_text: str | None, ai_summary: dict | None,
              notion_page_id: str | None, content_type: str | None,
              published_at: str | None = None,
              content_nature: str | None = None,
              main_subject: str | None = None) -> None:
    """처리 완료 상태로 업데이트."""
    fields: dict = dict(
        status="done",
        caption=caption,
        ocr_text=ocr_text,
        stt_text=stt_text,
        ai_summary=ai_summary,
        notion_page_id=notion_page_id,
        content_type=content_type,
        processed_at=datetime.utcnow().isoformat(),
    )
    if published_at:
        fields["published_at"] = published_at
    if content_nature:
        fields["content_nature"] = content_nature
    if main_subject:
        fields["main_subject"] = main_subject
    update_item(item_id, **fields)


def mark_failed(item_id: str, error_message: str) -> None:
    """처리 실패 상태로 업데이트."""
    update_item(
        item_id,
        status="failed",
        error_message=error_message[:1000],
        processed_at=datetime.utcnow().isoformat(),
    )


# ── Digest 관련 ──────────────────────────────────────────────

def fetch_done_items_for_digest(days: int = 7) -> list[dict]:
    """최근 N일간 status=done 항목 중, 아직 다이제스트에 포함되지 않은 것만 조회."""
    since = (date.today() - timedelta(days=days)).isoformat()

    # 이미 다이제스트된 content_id 목록
    used = (
        _client.table("digest_items")
        .select("content_id")
        .execute()
    ).data
    used_ids = {r["content_id"] for r in used}

    rows = (
        _client.table("content_queue")
        .select("*")
        .eq("status", "done")
        .gte("created_at", since)
        .order("created_at")
        .execute()
    ).data

    return [r for r in rows if r["id"] not in used_ids]


def create_digest_record(title: str, period_start: date, period_end: date,
                         category: str | None, source_count: int) -> str:
    """digest 테이블에 레코드 생성. id 반환."""
    row = (
        _client.table("digest")
        .insert({
            "title": title,
            "period_start": period_start.isoformat(),
            "period_end": period_end.isoformat(),
            "category": category,
            "source_count": source_count,
            "status": "processing",
        })
        .execute()
    ).data[0]
    return row["id"]


def link_digest_items(digest_id: str, content_ids: list[str]) -> None:
    """digest_items에 매핑 레코드 일괄 삽입."""
    rows = [{"digest_id": digest_id, "content_id": cid} for cid in content_ids]
    _client.table("digest_items").insert(rows).execute()


def update_digest(digest_id: str, **fields) -> None:
    """digest 레코드 필드 업데이트."""
    _client.table("digest").update(fields).eq("id", digest_id).execute()


# ── Curation 관련 ──────────────────────────────────────────

def fetch_unfactchecked_items() -> list[dict]:
    """status=done이면서 fact_checked=False인 항목 조회."""
    return (
        _client.table("content_queue")
        .select("*")
        .eq("status", "done")
        .eq("fact_checked", False)
        .order("created_at")
        .execute()
    ).data


def fetch_uncurated_items(target_type: str) -> list[dict]:
    """status=done이면서 curation_log에 해당 target_type이 없는 항목 조회."""
    # 이미 큐레이션된 content_id 목록
    curated = (
        _client.table("curation_log")
        .select("content_id")
        .eq("target_type", target_type)
        .execute()
    ).data
    curated_ids = {r["content_id"] for r in curated}

    rows = (
        _client.table("content_queue")
        .select("*")
        .eq("status", "done")
        .order("created_at")
        .execute()
    ).data

    return [r for r in rows if r["id"] not in curated_ids]


def get_topic_page(topic_name: str) -> dict | None:
    """topic_pages에서 주제명으로 조회."""
    rows = (
        _client.table("topic_pages")
        .select("*")
        .eq("topic_name", topic_name)
        .execute()
    ).data
    return rows[0] if rows else None


def upsert_topic_page(topic_name: str, notion_page_id: str, item_count: int = 1) -> dict:
    """topic_pages에 삽입 또는 업데이트."""
    return (
        _client.table("topic_pages")
        .upsert({
            "topic_name": topic_name,
            "notion_page_id": notion_page_id,
            "item_count": item_count,
            "updated_at": datetime.utcnow().isoformat(),
        }, on_conflict="topic_name")
        .execute()
    ).data[0]


def get_weekly_page(year_week: str) -> dict | None:
    """weekly_pages에서 주차로 조회."""
    rows = (
        _client.table("weekly_pages")
        .select("*")
        .eq("year_week", year_week)
        .execute()
    ).data
    return rows[0] if rows else None


def upsert_weekly_page(year_week: str, notion_page_id: str, item_count: int = 1) -> dict:
    """weekly_pages에 삽입 또는 업데이트."""
    return (
        _client.table("weekly_pages")
        .upsert({
            "year_week": year_week,
            "notion_page_id": notion_page_id,
            "item_count": item_count,
            "updated_at": datetime.utcnow().isoformat(),
        }, on_conflict="year_week")
        .execute()
    ).data[0]


def log_curation(content_id: str, target_type: str, target_id: str) -> None:
    """curation_log에 큐레이션 이력 삽입."""
    _client.table("curation_log").insert({
        "content_id": content_id,
        "target_type": target_type,
        "target_id": target_id,
    }).execute()


def update_fact_checked(item_id: str, fact_checked: bool = True,
                        published_at: str | None = None) -> None:
    """팩트체크 완료 상태 업데이트."""
    fields: dict = {"fact_checked": fact_checked}
    if published_at:
        fields["published_at"] = published_at
    update_item(item_id, **fields)
