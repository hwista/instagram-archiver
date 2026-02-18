import logging

import httpx
import trafilatura

logger = logging.getLogger(__name__)


async def extract_web_content(url: str) -> dict:
    """
    웹페이지에서 본문 텍스트와 메타데이터 추출.

    Returns:
        {
            "text": str,       # 본문 텍스트
            "title": str,      # 페이지 제목
        }
    """
    async with httpx.AsyncClient(timeout=30, follow_redirects=True) as client:
        resp = await client.get(url, headers={
            "User-Agent": "Mozilla/5.0 (compatible; ArchiveBot/1.0)"
        })
        resp.raise_for_status()
        html = resp.text

    result = trafilatura.extract(
        html,
        include_comments=False,
        include_tables=True,
        favor_recall=True,
    )

    metadata = trafilatura.extract(
        html,
        only_with_metadata=True,
        output_format="json",
    )

    title = ""
    if metadata:
        import json
        try:
            meta = json.loads(metadata)
            title = meta.get("title", "")
        except (json.JSONDecodeError, TypeError):
            pass

    text = result or ""
    logger.info("Web scraped %s: %d chars, title=%s", url, len(text), title[:50])
    return {"text": text, "title": title}
