from datetime import date, timedelta

from supabase import create_client

from config import SUPABASE_URL, SUPABASE_SERVICE_KEY

_client = create_client(SUPABASE_URL, SUPABASE_SERVICE_KEY)


def get_overview_stats() -> dict:
    """오늘/이번주/전체 status별 count."""
    today = date.today().isoformat()
    week_ago = (date.today() - timedelta(days=7)).isoformat()

    # 전체 통계
    all_rows = (
        _client.table("content_queue")
        .select("status")
        .execute()
    ).data

    all_stats = {"pending": 0, "processing": 0, "done": 0, "failed": 0}
    for row in all_rows:
        s = row["status"]
        if s in all_stats:
            all_stats[s] += 1

    # 오늘 통계
    today_rows = (
        _client.table("content_queue")
        .select("status")
        .gte("created_at", today)
        .execute()
    ).data

    today_stats = {"pending": 0, "processing": 0, "done": 0, "failed": 0}
    for row in today_rows:
        s = row["status"]
        if s in today_stats:
            today_stats[s] += 1

    # 이번주 통계
    week_rows = (
        _client.table("content_queue")
        .select("status")
        .gte("created_at", week_ago)
        .execute()
    ).data

    week_stats = {"pending": 0, "processing": 0, "done": 0, "failed": 0}
    for row in week_rows:
        s = row["status"]
        if s in week_stats:
            week_stats[s] += 1

    return {
        "all": all_stats,
        "today": today_stats,
        "week": week_stats,
        "total": sum(all_stats.values()),
    }


def get_items(
    status: str | None = None,
    page: int = 1,
    per_page: int = 20,
) -> dict:
    """항목 목록 (필터 + 페이지네이션, count 포함)."""
    query = _client.table("content_queue").select(
        "id, url, platform, content_type, status, ai_summary, "
        "notion_page_id, error_message, created_at, processed_at",
        count="exact",
    )

    if status:
        query = query.eq("status", status)

    offset = (page - 1) * per_page
    query = query.order("created_at", desc=True).range(offset, offset + per_page - 1)

    result = query.execute()
    return {
        "items": result.data,
        "total": result.count,
        "page": page,
        "per_page": per_page,
    }


def get_item_detail(item_id: str) -> dict | None:
    """단일 항목 상세 + curation_log."""
    rows = (
        _client.table("content_queue")
        .select("*")
        .eq("id", item_id)
        .execute()
    ).data

    if not rows:
        return None

    item = rows[0]

    # 큐레이션 이력 조회
    curation_logs = (
        _client.table("curation_log")
        .select("*")
        .eq("content_id", item_id)
        .execute()
    ).data

    item["curation_logs"] = curation_logs
    return item


def get_failed_items() -> list[dict]:
    """실패 항목만."""
    return (
        _client.table("content_queue")
        .select("id, url, platform, error_message, created_at")
        .eq("status", "failed")
        .order("created_at", desc=True)
        .execute()
    ).data


def get_digests(page: int = 1, per_page: int = 20) -> dict:
    """다이제스트 목록."""
    offset = (page - 1) * per_page
    result = (
        _client.table("digest")
        .select("*", count="exact")
        .order("created_at", desc=True)
        .range(offset, offset + per_page - 1)
        .execute()
    )
    return {
        "items": result.data,
        "total": result.count,
        "page": page,
        "per_page": per_page,
    }


def get_topic_pages() -> list[dict]:
    """주제별 페이지 목록."""
    return (
        _client.table("topic_pages")
        .select("*")
        .order("updated_at", desc=True)
        .execute()
    ).data


def get_weekly_pages() -> list[dict]:
    """주차별 페이지 목록."""
    return (
        _client.table("weekly_pages")
        .select("*")
        .order("year_week", desc=True)
        .execute()
    ).data


def retry_failed_item(item_id: str) -> bool:
    """단일 리트라이."""
    result = (
        _client.table("content_queue")
        .update({
            "status": "pending",
            "error_message": None,
            "processed_at": None,
        })
        .eq("id", item_id)
        .eq("status", "failed")
        .execute()
    )
    return len(result.data) > 0


def retry_all_failed_items() -> int:
    """전체 리트라이. 변경 건수 반환."""
    result = (
        _client.table("content_queue")
        .update({
            "status": "pending",
            "error_message": None,
            "processed_at": None,
        })
        .eq("status", "failed")
        .execute()
    )
    return len(result.data)


# 존재하지 않는 UUID — Supabase는 조건 없는 delete 불가하므로 .neq() 패턴 사용
_NEVER_ID = "00000000-0000-0000-0000-000000000000"

# FK 의존성 순서로 삭제 (자식 → 부모)
_RESET_TABLE_ORDER = [
    "digest_items",
    "curation_log",
    "digest",
    "weekly_pages",
    "topic_pages",
    "content_queue",
]


def reset_all_data() -> dict[str, int]:
    """모든 테이블 데이터 초기화. FK 의존성 순서로 삭제.

    Notion 페이지는 삭제되지 않음 (의도된 동작).
    각 테이블별 삭제 건수를 dict로 반환.
    """
    result: dict[str, int] = {}
    for table in _RESET_TABLE_ORDER:
        resp = (
            _client.table(table)
            .delete()
            .neq("id", _NEVER_ID)
            .execute()
        )
        result[table] = len(resp.data)
    return result
