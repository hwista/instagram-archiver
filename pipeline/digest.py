"""다이제스트 오케스트레이션: fetch → group → summarize → Notion → link → notify."""

import logging
from datetime import date, timedelta

from database import (
    fetch_done_items_for_digest,
    create_digest_record,
    link_digest_items,
    update_digest,
)
from digest_grouper import build_groups
from digest_summarizer import synthesize_digest
from notion_save import save_digest_to_notion
from notifier import send_digest_report

logger = logging.getLogger(__name__)


async def run_digest(days: int = 7) -> None:
    """최근 N일 다이제스트 생성 메인 루프."""
    items = fetch_done_items_for_digest(days)
    if not items:
        logger.info("No items for digest (last %d days)", days)
        return

    logger.info("Found %d items for digest", len(items))

    groups = build_groups(items)
    if not groups:
        logger.info("No groups formed")
        return

    period_end = date.today()
    period_start = period_end - timedelta(days=days)

    digest_results = []

    for group in groups:
        digest_id = None
        try:
            # 1) Gemini 통합 요약
            digest_data = synthesize_digest(group)

            title = digest_data.get("digest_title", group["label"])
            category = group["category"]
            source_count = len(group["items"])
            content_ids = [item["id"] for item in group["items"]]

            # 2) DB 레코드 생성
            digest_id = create_digest_record(
                title=title,
                period_start=period_start,
                period_end=period_end,
                category=category,
                source_count=source_count,
            )

            # 3) Notion 페이지 생성
            notion_page_id = save_digest_to_notion(
                digest_data=digest_data,
                category=category,
                period_start=period_start.isoformat(),
                period_end=period_end.isoformat(),
                source_count=source_count,
                source_items=group["items"],
            )

            # 4) digest_items 연결
            link_digest_items(digest_id, content_ids)

            # 5) digest 레코드 완료 처리
            update_digest(
                digest_id,
                status="done",
                ai_digest=digest_data,
                notion_page_id=notion_page_id,
                theme=digest_data.get("theme_description", ""),
            )

            digest_results.append({
                "status": "done",
                "title": title,
                "source_count": source_count,
            })
            logger.info("Digest done: %s (%d items)", title, source_count)

        except Exception as e:
            logger.exception("Failed to create digest for group: %s", group["label"])
            if digest_id:
                update_digest(
                    digest_id,
                    status="failed",
                    error_message=str(e)[:1000],
                )
            digest_results.append({
                "status": "failed",
                "title": group["label"],
                "source_count": len(group["items"]),
            })

    # 알림
    try:
        await send_digest_report(
            days=days,
            total_groups=len(groups),
            total_items=len(items),
            digests=digest_results,
        )
    except Exception:
        logger.exception("Failed to send digest report")

    done = sum(1 for r in digest_results if r["status"] == "done")
    failed = sum(1 for r in digest_results if r["status"] == "failed")
    logger.info("Digest complete: %d done, %d failed", done, failed)
