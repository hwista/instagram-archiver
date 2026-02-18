import logging
from pathlib import Path

import httpx

from config import COBALT_API_URL

logger = logging.getLogger(__name__)


async def download_media(url: str, output_dir: Path) -> dict:
    """
    cobalt API로 미디어 다운로드.

    Returns:
        {
            "type": "video" | "images" | "error",
            "files": [Path, ...],
            "error": str | None
        }
    """
    output_dir.mkdir(parents=True, exist_ok=True)

    async with httpx.AsyncClient(timeout=60) as client:
        resp = await client.post(
            COBALT_API_URL,
            json={"url": url, "videoQuality": "720"},
            headers={
                "Accept": "application/json",
                "Content-Type": "application/json",
            },
        )
        data = resp.json()

        if data.get("status") == "error":
            return {"type": "error", "files": [], "error": str(data.get("error"))}

        files = []

        if data["status"] == "picker":
            # 캐러셀: 여러 이미지/비디오
            for i, item in enumerate(data["picker"]):
                file_resp = await client.get(item["url"])
                ext = "jpg" if item["type"] == "photo" else "mp4"
                path = output_dir / f"media_{i}.{ext}"
                path.write_bytes(file_resp.content)
                files.append(path)
                logger.info("Downloaded picker item %d → %s", i, path.name)
            return {"type": "images", "files": files}

        elif data["status"] in ("tunnel", "redirect"):
            # 단일 파일 (릴스 영상 또는 단일 이미지)
            download_url = data["url"]
            file_resp = await client.get(download_url)
            content_type = file_resp.headers.get("content-type", "")
            ext = "mp4" if "video" in content_type else "jpg"
            path = output_dir / f"media_0.{ext}"
            path.write_bytes(file_resp.content)
            media_type = "video" if ext == "mp4" else "images"
            logger.info("Downloaded single file → %s (%s)", path.name, media_type)
            return {"type": media_type, "files": [path]}

    return {"type": "error", "files": [], "error": "unexpected cobalt response"}
