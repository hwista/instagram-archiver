import logging
from datetime import date

from notion_client import Client as NotionClient

from config import NOTION_TOKEN, NOTION_DATABASE_ID, NOTION_DIGEST_DATABASE_ID

logger = logging.getLogger(__name__)


def save_to_notion(data: dict, url: str, platform: str,
                   content_type: str | None, caption: str = "",
                   ocr_text: str = "", stt_text: str = "") -> str:
    """Notion DB에 항목 생성. 생성된 page_id 반환."""
    notion = NotionClient(auth=NOTION_TOKEN)

    # 추출 상태 판단
    has_any = bool(caption or ocr_text or stt_text)
    extraction_status = "완료" if has_any else "텍스트 없음"

    # 기본 속성 (항상 존재하는 속성들)
    properties = {
        "제목": {
            "title": [{"text": {"content": data.get("title", "제목 없음")[:100]}}]
        },
        "원문 링크": {"url": url},
        "플랫폼": {"select": {"name": platform.capitalize()}},
        "콘텐츠 유형": {"select": {"name": content_type or "기타"}},
        "카테고리": {"select": {"name": data.get("category", "기타")}},
        "요약": {
            "rich_text": [{"text": {"content": data.get("summary", "")[:2000]}}]
        },
        "핵심 포인트": {
            "rich_text": [
                {
                    "text": {
                        "content": "\n".join(
                            f"• {p}" for p in data.get("key_points", [])
                        )[:2000]
                    }
                }
            ]
        },
        "태그": {
            "multi_select": [{"name": t} for t in data.get("tags", [])[:5]]
        },
        "액션 아이템": {
            "rich_text": [
                {
                    "text": {
                        "content": "\n".join(
                            f"☐ {a}" for a in data.get("action_items", [])
                        )[:2000]
                    }
                }
            ]
        },
        "언급된 툴": {
            "multi_select": [
                {"name": t} for t in data.get("tools_mentioned", []) if t
            ][:5]
        },
        "추출 상태": {"select": {"name": extraction_status}},
        "수집일": {"date": {"start": date.today().isoformat()}},
    }

    # 선택적 속성 — Notion DB에 해당 속성이 없으면 건너뛰기
    _optional_props = {}
    if data.get("main_subject"):
        _optional_props["주제"] = {"select": {"name": data["main_subject"]}}
    if data.get("content_nature"):
        _optional_props["콘텐츠 성격"] = {
            "select": {"name": data["content_nature"]}
        }
    if data.get("estimated_event_date"):
        _optional_props["게시일"] = {
            "date": {"start": data["estimated_event_date"]}
        }

    if _optional_props:
        # 선택적 속성 포함하여 시도
        try:
            page = notion.pages.create(
                parent={"database_id": NOTION_DATABASE_ID},
                properties={**properties, **_optional_props},
            )
            page_id = page["id"]
            logger.info("Notion page created: %s", page_id)
            return page_id
        except Exception as e:
            if "is not a property that exists" in str(e):
                logger.warning(
                    "선택적 속성 누락, 기본 속성만으로 재시도: %s", e
                )
            else:
                raise

    # 기본 속성만으로 생성
    page = notion.pages.create(
        parent={"database_id": NOTION_DATABASE_ID},
        properties=properties,
    )

    page_id = page["id"]
    logger.info("Notion page created: %s", page_id)
    return page_id


# ── Digest 블록 빌더 ────────────────────────────────────────

def _truncate(text: str, limit: int = 2000) -> str:
    return text[:limit] if text else ""


def _build_digest_blocks(digest_data: dict, source_items: list[dict]) -> list[dict]:
    """다이제스트 본문 블록 리스트 생성."""
    blocks = []

    # 1) 테마 callout
    theme = digest_data.get("theme_description", "")
    if theme:
        blocks.append({
            "object": "block",
            "type": "callout",
            "callout": {
                "icon": {"type": "emoji", "emoji": "📌"},
                "rich_text": [{"type": "text", "text": {"content": _truncate(theme)}}],
            },
        })

    # 2) 섹션별 heading + paragraph + 출처
    for section in digest_data.get("sections", []):
        blocks.append({
            "object": "block",
            "type": "heading_2",
            "heading_2": {
                "rich_text": [{"type": "text", "text": {"content": section.get("heading", "")[:100]}}],
            },
        })

        content = section.get("content", "")
        if content:
            blocks.append({
                "object": "block",
                "type": "paragraph",
                "paragraph": {
                    "rich_text": [{"type": "text", "text": {"content": _truncate(content)}}],
                },
            })

        sources = section.get("sources", [])
        if sources:
            source_text = "출처: " + ", ".join(sources)
            blocks.append({
                "object": "block",
                "type": "paragraph",
                "paragraph": {
                    "rich_text": [{
                        "type": "text",
                        "text": {"content": _truncate(source_text)},
                        "annotations": {"italic": True, "color": "gray"},
                    }],
                },
            })

        blocks.append({"object": "block", "type": "divider", "divider": {}})

    # 3) 핵심 인사이트 (bullet list)
    insights = digest_data.get("key_insights", [])
    if insights:
        blocks.append({
            "object": "block",
            "type": "heading_2",
            "heading_2": {
                "rich_text": [{"type": "text", "text": {"content": "핵심 인사이트"}}],
            },
        })
        for insight in insights:
            blocks.append({
                "object": "block",
                "type": "bulleted_list_item",
                "bulleted_list_item": {
                    "rich_text": [{"type": "text", "text": {"content": _truncate(insight)}}],
                },
            })

    # 4) 액션 아이템 (to_do)
    actions = digest_data.get("combined_action_items", [])
    if actions:
        blocks.append({
            "object": "block",
            "type": "heading_2",
            "heading_2": {
                "rich_text": [{"type": "text", "text": {"content": "액션 아이템"}}],
            },
        })
        for action in actions:
            blocks.append({
                "object": "block",
                "type": "to_do",
                "to_do": {
                    "rich_text": [{"type": "text", "text": {"content": _truncate(action)}}],
                    "checked": False,
                },
            })

    # 5) 원본 링크 (bullet + hyperlink)
    blocks.append({
        "object": "block",
        "type": "heading_2",
        "heading_2": {
            "rich_text": [{"type": "text", "text": {"content": "원본 링크"}}],
        },
    })
    for item in source_items:
        title = (item.get("ai_summary") or {}).get("title", "제목 없음")
        url = item.get("url", "")
        blocks.append({
            "object": "block",
            "type": "bulleted_list_item",
            "bulleted_list_item": {
                "rich_text": [{
                    "type": "text",
                    "text": {"content": title[:100], "link": {"url": url} if url else None},
                }],
            },
        })

    return blocks


def save_digest_to_notion(digest_data: dict, category: str | None,
                          period_start: str, period_end: str,
                          source_count: int, source_items: list[dict]) -> str:
    """Notion 다이제스트 DB에 페이지 생성. page_id 반환."""
    notion = NotionClient(auth=NOTION_TOKEN)

    title = digest_data.get("digest_title", "다이제스트")
    tags = digest_data.get("tags", [])
    theme = digest_data.get("theme_description", "")

    properties = {
        "제목": {
            "title": [{"text": {"content": title[:100]}}],
        },
        "기간": {
            "date": {"start": period_start, "end": period_end},
        },
        "카테고리": {"select": {"name": category or "기타"}},
        "테마": {
            "rich_text": [{"text": {"content": _truncate(theme)}}],
        },
        "포함 항목 수": {"number": source_count},
        "태그": {
            "multi_select": [{"name": t} for t in tags[:10]],
        },
        "생성일": {"date": {"start": date.today().isoformat()}},
    }

    blocks = _build_digest_blocks(digest_data, source_items)

    page = notion.pages.create(
        parent={"database_id": NOTION_DIGEST_DATABASE_ID},
        properties=properties,
        children=blocks[:100],  # Notion API 블록 제한
    )

    page_id = page["id"]
    logger.info("Digest Notion page created: %s", page_id)
    return page_id
