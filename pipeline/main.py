import asyncio
import logging
import shutil
import tempfile
from pathlib import Path

from database import fetch_pending, mark_done, mark_failed
from cobalt import download_media
from caption import extract_caption
from ocr import ocr_multiple
from stt import analyze_video
from summarizer import summarize
from web_scraper import extract_web_content
from youtube import get_metadata as yt_metadata, get_subtitles as yt_subtitles
from notion_save import save_to_notion
from notifier import send_batch_report
from curator import run_curate

logging.basicConfig(
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    level=logging.INFO,
)
logger = logging.getLogger(__name__)


def _detect_content_type(media_result: dict) -> str:
    """미디어 타입으로 content_type 추론."""
    if media_result["type"] == "video":
        return "reel"
    if len(media_result["files"]) > 1:
        return "carousel"
    return "single"


async def _process_social(item: dict, work_dir: Path) -> dict:
    """Instagram/Threads 게시물 처리."""
    url = item["url"]
    platform = item["platform"]

    # 1. cobalt로 미디어 다운로드
    media = await download_media(url, work_dir)
    if media["type"] == "error":
        # Threads는 Cobalt 미지원 → 웹 스크래핑으로 폴백
        if platform == "threads":
            logger.warning(
                "Cobalt failed for Threads URL, falling back to web scraping: %s",
                media["error"],
            )
            return await _process_web(item)
        raise RuntimeError(f"cobalt download failed: {media['error']}")

    content_type = _detect_content_type(media)

    # 2. 캡션 추출
    caption = extract_caption(url)

    # 3. 미디어 타입별 텍스트 추출
    ocr_text = ""
    stt_text = ""

    if media["type"] == "video":
        for f in media["files"]:
            if f.suffix == ".mp4":
                try:
                    stt_text = analyze_video(f)
                except Exception:
                    logger.exception("STT failed for %s", f.name)
    else:
        try:
            ocr_text = ocr_multiple(media["files"])
        except Exception:
            logger.exception("OCR failed")

    return {
        "caption": caption,
        "ocr_text": ocr_text,
        "stt_text": stt_text,
        "content_type": content_type,
    }


async def _process_youtube(item: dict, work_dir: Path) -> dict:
    """YouTube 영상 처리: 자막 우선, 없으면 Gemini STT fallback."""
    url = item["url"]

    meta = yt_metadata(url)
    caption = meta.get("description", "")
    stt_text = yt_subtitles(url, work_dir)

    # 자막이 없으면 cobalt로 영상 다운로드 → Gemini STT
    if not stt_text:
        logger.info("No subtitles, falling back to Gemini STT for %s", url)
        media = await download_media(url, work_dir)
        if media["type"] == "video":
            for f in media["files"]:
                if f.suffix == ".mp4":
                    try:
                        stt_text = analyze_video(f)
                    except Exception:
                        logger.exception("STT fallback failed for %s", f.name)

    return {
        "caption": caption,
        "ocr_text": "",
        "stt_text": stt_text,
        "content_type": "video",
    }


async def _process_web(item: dict) -> dict:
    """일반 웹페이지 / LinkedIn 처리."""
    url = item["url"]

    web = await extract_web_content(url)
    return {
        "caption": web["text"],
        "ocr_text": "",
        "stt_text": "",
        "content_type": "article",
    }


async def process_item(item: dict, work_dir: Path) -> dict:
    """단일 content_queue 항목 처리."""
    url = item["url"]
    platform = item["platform"]
    item_id = item["id"]

    logger.info("Processing [%s] %s", platform, url)

    # 플랫폼별 분기
    if platform == "youtube":
        extracted = await _process_youtube(item, work_dir)
    elif platform in ("web", "linkedin"):
        extracted = await _process_web(item)
    else:
        extracted = await _process_social(item, work_dir)

    caption = extracted["caption"]
    ocr_text = extracted["ocr_text"]
    stt_text = extracted["stt_text"]
    content_type = extracted["content_type"]

    # AI 요약
    ai_summary = summarize(caption, ocr_text, stt_text)

    # Notion 저장
    notion_page_id = save_to_notion(
        data=ai_summary,
        url=url,
        platform=platform,
        content_type=content_type,
        caption=caption or "",
        ocr_text=ocr_text,
        stt_text=stt_text,
    )

    # 큐레이션용 새 필드 추출
    published_at = ai_summary.get("estimated_event_date")
    content_nature = ai_summary.get("content_nature")
    main_subject = ai_summary.get("main_subject")

    # Supabase 업데이트
    mark_done(
        item_id,
        caption=caption,
        ocr_text=ocr_text or None,
        stt_text=stt_text or None,
        ai_summary=ai_summary,
        notion_page_id=notion_page_id,
        content_type=content_type,
        published_at=published_at,
        content_nature=content_nature,
        main_subject=main_subject,
    )

    logger.info("Done: %s → %s", url, ai_summary.get("title", ""))
    return {"status": "done", "title": ai_summary.get("title", "제목 없음"), "url": url}


async def run_batch() -> None:
    """pending 항목을 일괄 처리."""
    items = fetch_pending()
    if not items:
        logger.info("No pending items")
        return

    logger.info("Processing %d items", len(items))
    results = []

    for item in items:
        tmp_dir = Path(tempfile.mkdtemp(prefix="pipeline_"))
        try:
            result = await process_item(item, tmp_dir)
            results.append(result)
        except Exception as e:
            logger.exception("Failed to process %s", item["url"])
            mark_failed(item["id"], str(e))
            results.append({
                "status": "failed",
                "title": str(e)[:200],
                "error": str(e),
                "url": item["url"],
            })
        finally:
            shutil.rmtree(tmp_dir, ignore_errors=True)

    done = sum(1 for r in results if r["status"] == "done")
    failed = sum(1 for r in results if r["status"] == "failed")

    try:
        await send_batch_report(len(results), done, failed, results)
    except Exception:
        logger.exception("Failed to send notification")

    logger.info("Batch complete: %d done, %d failed", done, failed)

    # 요약 완료 후 큐레이션 자동 실행
    if done > 0:
        try:
            logger.info("Auto-curating %d done items...", done)
            await run_curate()
        except Exception:
            logger.exception("Auto-curation failed")


if __name__ == "__main__":
    asyncio.run(run_batch())
