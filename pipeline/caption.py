import json
import logging
import subprocess

logger = logging.getLogger(__name__)


def extract_caption(url: str) -> str | None:
    """yt-dlp의 --dump-json으로 인스타그램/스레드 게시물 캡션 추출."""
    try:
        result = subprocess.run(
            ["yt-dlp", "--dump-json", "--no-download", url],
            capture_output=True,
            text=True,
            timeout=30,
        )
        if result.returncode == 0:
            meta = json.loads(result.stdout)
            return meta.get("description") or meta.get("title")
    except subprocess.TimeoutExpired:
        logger.warning("yt-dlp timeout for %s", url)
    except Exception:
        logger.exception("Failed to extract caption for %s", url)
    return None
