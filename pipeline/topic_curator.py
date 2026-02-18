"""주제별 Living Document 관리.

main_subject 기준으로 Notion 페이지를 유지하며
새 콘텐츠가 들어올 때마다 최하단에 append.
"""

import logging
from datetime import date

from notion_client import Client as NotionClient

from config import NOTION_TOKEN, NOTION_DATABASE_ID
from database import get_topic_page, upsert_topic_page, log_curation

logger = logging.getLogger(__name__)


def _build_item_blocks(item: dict) -> list[dict]:
    """큐레이션 항목을 Notion 블록 리스트로 변환."""
    ai_summary = item.get("ai_summary") or {}
    title = ai_summary.get("title", "제목 없음")
    summary = ai_summary.get("summary", "")
    url = item.get("url", "")
    content_nature = item.get("content_nature") or ai_summary.get("content_nature", "reference")
    published_at = item.get("published_at") or ai_summary.get("estimated_event_date") or ""

    # 날짜 + 성격 태그
    nature_label = "NEWS" if content_nature == "news" else "REF"
    date_str = f"[{published_at}]" if published_at else f"[{date.today().isoformat()}]"
    prefix = f"{date_str} [{nature_label}]"

    blocks = []

    # 제목 (볼드 + 날짜/태그)
    blocks.append({
        "object": "block",
        "type": "heading_3",
        "heading_3": {
            "rich_text": [{"type": "text", "text": {"content": f"{prefix} {title}"[:100]}}],
        },
    })

    # 요약
    if summary:
        blocks.append({
            "object": "block",
            "type": "paragraph",
            "paragraph": {
                "rich_text": [{"type": "text", "text": {"content": summary[:2000]}}],
            },
        })

    # 핵심 포인트 (bullet)
    for point in ai_summary.get("key_points", [])[:5]:
        blocks.append({
            "object": "block",
            "type": "bulleted_list_item",
            "bulleted_list_item": {
                "rich_text": [{"type": "text", "text": {"content": point[:2000]}}],
            },
        })

    # 출처 링크
    if url:
        blocks.append({
            "object": "block",
            "type": "paragraph",
            "paragraph": {
                "rich_text": [{
                    "type": "text",
                    "text": {"content": "출처", "link": {"url": url}},
                    "annotations": {"italic": True, "color": "gray"},
                }],
            },
        })

    # 구분선
    blocks.append({"object": "block", "type": "divider", "divider": {}})

    return blocks


def _create_topic_page(notion: NotionClient, topic_name: str) -> str:
    """주제별 Living Document 노션 페이지 신규 생성. page_id 반환."""
    page = notion.pages.create(
        parent={"database_id": NOTION_DATABASE_ID},
        properties={
            "제목": {
                "title": [{"text": {"content": f"{topic_name} — AI 툴 아카이브"}}],
            },
            "카테고리": {"select": {"name": "아카이브"}},
            "태그": {"multi_select": [{"name": topic_name}, {"name": "큐레이션"}]},
            "수집일": {"date": {"start": date.today().isoformat()}},
        },
        children=[
            {
                "object": "block",
                "type": "callout",
                "callout": {
                    "icon": {"type": "emoji", "emoji": "📚"},
                    "rich_text": [{"type": "text", "text": {
                        "content": f"{topic_name} 관련 콘텐츠가 자동으로 수집됩니다. "
                                   f"최신 항목이 하단에 추가됩니다."
                    }}],
                },
            },
            {"object": "block", "type": "divider", "divider": {}},
        ],
    )
    page_id = page["id"]
    logger.info("Topic page created: %s → %s", topic_name, page_id)
    return page_id


def curate_to_topic(item: dict) -> str:
    """
    항목을 주제별 Living Document에 추가.

    Returns:
        topic_pages 레코드의 id
    """
    ai_summary = item.get("ai_summary") or {}
    topic_name = item.get("main_subject") or ai_summary.get("main_subject", "기타")

    notion = NotionClient(auth=NOTION_TOKEN)

    # 기존 topic_page 조회
    topic_record = get_topic_page(topic_name)

    if topic_record:
        # 기존 페이지에 블록 append
        page_id = topic_record["notion_page_id"]
        new_count = topic_record["item_count"] + 1
    else:
        # 새 페이지 생성
        page_id = _create_topic_page(notion, topic_name)
        new_count = 1

    # 블록 append
    blocks = _build_item_blocks(item)
    notion.blocks.children.append(block_id=page_id, children=blocks)

    # DB 업데이트
    topic_record = upsert_topic_page(topic_name, page_id, new_count)
    target_id = topic_record["id"]

    # 큐레이션 로그 기록
    log_curation(item["id"], "topic", target_id)

    logger.info("Curated to topic '%s': %s", topic_name,
                ai_summary.get("title", ""))
    return target_id
