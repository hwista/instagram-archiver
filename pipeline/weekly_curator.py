"""주차별 뉴스 페이지 관리.

published_at 기준 ISO 주차별로 Notion 페이지를 유지하며
뉴스 항목을 append.
"""

import logging
from datetime import date, datetime

from notion_client import Client as NotionClient

from config import NOTION_TOKEN, NOTION_DATABASE_ID
from database import get_weekly_page, upsert_weekly_page, log_curation

logger = logging.getLogger(__name__)


def _calc_year_week(date_str: str | None) -> str:
    """날짜 문자열에서 ISO year-week 계산. 예: '2026-W07'."""
    if date_str:
        try:
            d = datetime.strptime(date_str, "%Y-%m-%d").date()
        except ValueError:
            d = date.today()
    else:
        d = date.today()

    iso = d.isocalendar()
    return f"{iso[0]}-W{iso[1]:02d}"


def _week_label(year_week: str) -> str:
    """'2026-W07' → '2026년 2월 셋째주 (W07)' 형식 라벨 생성."""
    year = int(year_week.split("-W")[0])
    week = int(year_week.split("-W")[1])
    # 해당 주의 월요일 날짜로 월 계산
    from datetime import timedelta
    jan4 = date(year, 1, 4)  # ISO week 1은 항상 1월 4일을 포함
    start_of_week1 = jan4 - timedelta(days=jan4.weekday())
    monday = start_of_week1 + timedelta(weeks=week - 1)
    month = monday.month

    # 몇째주 계산
    week_of_month = (monday.day - 1) // 7 + 1
    week_names = ["첫째주", "둘째주", "셋째주", "넷째주", "다섯째주"]
    week_name = week_names[min(week_of_month - 1, 4)]

    return f"{year}년 {month}월 {week_name} ({year_week})"


def _build_news_blocks(item: dict) -> list[dict]:
    """뉴스 항목을 Notion 블록 리스트로 변환."""
    ai_summary = item.get("ai_summary") or {}
    title = ai_summary.get("title", "제목 없음")
    summary = ai_summary.get("summary", "")
    url = item.get("url", "")
    main_subject = item.get("main_subject") or ai_summary.get("main_subject", "")
    published_at = item.get("published_at") or ai_summary.get("estimated_event_date") or ""

    date_str = f"[{published_at}]" if published_at else ""
    subject_tag = f"[{main_subject}]" if main_subject else ""

    blocks = []

    # 제목 (날짜 + 주제 + 제목)
    heading = f"{date_str} {subject_tag} {title}".strip()
    blocks.append({
        "object": "block",
        "type": "heading_3",
        "heading_3": {
            "rich_text": [{"type": "text", "text": {"content": heading[:100]}}],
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

    # 핵심 포인트
    for point in ai_summary.get("key_points", [])[:3]:
        blocks.append({
            "object": "block",
            "type": "bulleted_list_item",
            "bulleted_list_item": {
                "rich_text": [{"type": "text", "text": {"content": point[:2000]}}],
            },
        })

    # 출처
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

    blocks.append({"object": "block", "type": "divider", "divider": {}})

    return blocks


def _create_weekly_page(notion: NotionClient, year_week: str) -> str:
    """주차별 뉴스 페이지 신규 생성. page_id 반환."""
    label = _week_label(year_week)
    page = notion.pages.create(
        parent={"database_id": NOTION_DATABASE_ID},
        properties={
            "제목": {
                "title": [{"text": {"content": f"{label} AI 뉴스"}}],
            },
            "카테고리": {"select": {"name": "뉴스"}},
            "태그": {"multi_select": [{"name": "주간뉴스"}, {"name": year_week}]},
            "수집일": {"date": {"start": date.today().isoformat()}},
        },
        children=[
            {
                "object": "block",
                "type": "callout",
                "callout": {
                    "icon": {"type": "emoji", "emoji": "📰"},
                    "rich_text": [{"type": "text", "text": {
                        "content": f"{label} AI 관련 뉴스 모음. "
                                   f"새 뉴스가 자동으로 하단에 추가됩니다."
                    }}],
                },
            },
            {"object": "block", "type": "divider", "divider": {}},
        ],
    )
    page_id = page["id"]
    logger.info("Weekly page created: %s → %s", year_week, page_id)
    return page_id


def curate_to_weekly(item: dict) -> str | None:
    """
    뉴스 항목을 주차별 페이지에 추가.

    news가 아닌 항목은 스킵하고 None 반환.

    Returns:
        weekly_pages 레코드의 id 또는 None
    """
    content_nature = item.get("content_nature") or (item.get("ai_summary") or {}).get("content_nature")
    if content_nature != "news":
        return None

    ai_summary = item.get("ai_summary") or {}
    published_at = item.get("published_at") or ai_summary.get("estimated_event_date")
    year_week = _calc_year_week(published_at)

    notion = NotionClient(auth=NOTION_TOKEN)

    # 기존 weekly_page 조회
    weekly_record = get_weekly_page(year_week)

    if weekly_record:
        page_id = weekly_record["notion_page_id"]
        new_count = weekly_record["item_count"] + 1
    else:
        page_id = _create_weekly_page(notion, year_week)
        new_count = 1

    # 블록 append
    blocks = _build_news_blocks(item)
    notion.blocks.children.append(block_id=page_id, children=blocks)

    # DB 업데이트
    weekly_record = upsert_weekly_page(year_week, page_id, new_count)
    target_id = weekly_record["id"]

    # 큐레이션 로그
    log_curation(item["id"], "weekly", target_id)

    logger.info("Curated to weekly '%s': %s", year_week,
                ai_summary.get("title", ""))
    return target_id
