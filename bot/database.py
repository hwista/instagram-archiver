from datetime import date
from urllib.parse import urlparse, urlunparse

from supabase import create_client

from config import SUPABASE_URL, SUPABASE_KEY

_client = create_client(SUPABASE_URL, SUPABASE_KEY)


def _today_iso() -> str:
    """오늘 날짜 ISO 문자열."""
    return date.today().isoformat()


def _normalize_url(url: str) -> str:
    """쿼리 파라미터(?igsh=... 등) 제거하여 URL 정규화."""
    parsed = urlparse(url)
    return urlunparse(parsed._replace(query="", fragment=""))


def is_duplicate(url: str) -> bool:
    """이미 저장된 URL인지 확인 (정규화 후 비교)."""
    normalized = _normalize_url(url)
    rows = (
        _client.table("content_queue")
        .select("id")
        .like("url", f"{normalized}%")
        .limit(1)
        .execute()
    ).data
    return len(rows) > 0


def insert_content(url: str, platform: str) -> dict:
    return (
        _client.table("content_queue")
        .insert({"url": url, "platform": platform, "source": "telegram", "status": "pending"})
        .execute()
    )


def get_today_stats() -> dict[str, int]:
    today = _today_iso()
    rows = (
        _client.table("content_queue")
        .select("status")
        .gte("created_at", today)
        .execute()
    ).data

    stats = {"pending": 0, "processing": 0, "done": 0, "failed": 0}
    for row in rows:
        status = row["status"]
        if status in stats:
            stats[status] += 1
    return stats


def get_failed_items(limit: int = 20) -> list[dict]:
    """실패 항목 목록 (에러 메시지 포함)."""
    rows = (
        _client.table("content_queue")
        .select("id, url, platform, error_message, created_at")
        .eq("status", "failed")
        .order("created_at", desc=True)
        .limit(limit)
        .execute()
    ).data
    return rows


def get_recent_items(limit: int = 10) -> list[dict]:
    """최근 항목 목록 (상태, ai_summary 포함)."""
    rows = (
        _client.table("content_queue")
        .select("id, url, platform, status, ai_summary, notion_page_id, created_at")
        .order("created_at", desc=True)
        .limit(limit)
        .execute()
    ).data
    return rows


def retry_item(item_id: str) -> bool:
    """단일 실패 항목을 pending으로 재설정. 성공 시 True."""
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


def retry_all_failed() -> int:
    """전체 실패 항목을 pending으로 재설정. 변경 건수 반환."""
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


def retry_item_by_prefix(prefix: str) -> dict | None:
    """UUID 앞자리로 실패 항목 검색 후 retry. 매칭된 항목 반환 또는 None."""
    prefix = prefix.strip().lower()
    # 실패 항목 중에서 id가 prefix로 시작하는 것 찾기
    rows = (
        _client.table("content_queue")
        .select("id, url")
        .eq("status", "failed")
        .execute()
    ).data

    matched = [r for r in rows if r["id"].lower().startswith(prefix)]
    if len(matched) != 1:
        return None

    item = matched[0]
    retry_item(item["id"])
    return item


def get_enhanced_today_stats() -> dict:
    """오늘 통계 + 실패 항목 상세."""
    today = _today_iso()
    rows = (
        _client.table("content_queue")
        .select("id, url, status, error_message")
        .gte("created_at", today)
        .execute()
    ).data

    stats = {"pending": 0, "processing": 0, "done": 0, "failed": 0}
    failed_items = []
    for row in rows:
        status = row["status"]
        if status in stats:
            stats[status] += 1
        if status == "failed":
            failed_items.append({
                "id": row["id"],
                "url": row["url"],
                "error": row.get("error_message", "알 수 없는 오류"),
            })

    return {"stats": stats, "failed_items": failed_items}
