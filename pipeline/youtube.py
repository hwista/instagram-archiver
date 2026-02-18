import json
import logging
import subprocess
from pathlib import Path

logger = logging.getLogger(__name__)


def get_metadata(url: str) -> dict:
    """yt-dlp로 유튜브 메타데이터(제목, 설명) 추출."""
    try:
        result = subprocess.run(
            ["yt-dlp", "--dump-json", "--no-download", url],
            capture_output=True, text=True, timeout=30,
        )
        if result.returncode == 0:
            meta = json.loads(result.stdout)
            return {
                "title": meta.get("title", ""),
                "description": meta.get("description", ""),
            }
    except Exception:
        logger.exception("Failed to get YouTube metadata for %s", url)
    return {"title": "", "description": ""}


def get_subtitles(url: str, work_dir: Path) -> str:
    """yt-dlp로 자막 추출 (자동생성 자막 포함). 자막 텍스트 반환."""
    try:
        # 자막 파일 다운로드 (수동 자막 우선, 없으면 자동생성)
        subprocess.run(
            [
                "yt-dlp",
                "--write-subs", "--write-auto-subs",
                "--sub-langs", "ko,en",
                "--sub-format", "vtt",
                "--skip-download",
                "--output", str(work_dir / "subs"),
                url,
            ],
            capture_output=True, text=True, timeout=30,
        )

        # 다운로드된 자막 파일 찾기
        sub_files = list(work_dir.glob("subs*.vtt"))
        if not sub_files:
            logger.info("No subtitles found for %s", url)
            return ""

        # 첫 번째 자막 파일 파싱 (VTT → 순수 텍스트)
        raw = sub_files[0].read_text(encoding="utf-8", errors="ignore")
        return _parse_vtt(raw)

    except Exception:
        logger.exception("Failed to get subtitles for %s", url)
    return ""


def _parse_vtt(vtt_text: str) -> str:
    """VTT 자막에서 타임스탬프와 중복을 제거하고 순수 텍스트만 추출."""
    lines = []
    seen = set()
    for line in vtt_text.splitlines():
        line = line.strip()
        # 헤더, 빈줄, 타임스탬프, 태그 건너뛰기
        if not line or line.startswith("WEBVTT") or line.startswith("Kind:") or \
           line.startswith("Language:") or "-->" in line or line.isdigit():
            continue
        # HTML 태그 제거
        import re
        clean = re.sub(r"<[^>]+>", "", line)
        if clean and clean not in seen:
            seen.add(clean)
            lines.append(clean)
    return " ".join(lines)
