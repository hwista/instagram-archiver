import logging
import time
from pathlib import Path

import google.generativeai as genai

from config import GEMINI_API_KEY, GEMINI_MODEL_FLASH
from gemini_retry import call_with_retry

logger = logging.getLogger(__name__)

_STT_PROMPT = (
    "이 영상의 음성을 텍스트로 변환하고, 화면에 보이는 텍스트도 모두 추출해줘. "
    "음성 텍스트와 화면 텍스트를 구분해서 출력해."
)


def analyze_video(video_path: Path) -> str:
    """Gemini에 영상 파일을 직접 전달하여 음성 + 화면 텍스트 동시 추출."""
    genai.configure(api_key=GEMINI_API_KEY)

    logger.info("Uploading video %s to Gemini...", video_path.name)
    video_file = genai.upload_file(str(video_path), mime_type="video/mp4")

    while video_file.state.name == "PROCESSING":
        time.sleep(2)
        video_file = genai.get_file(video_file.name)

    if video_file.state.name == "FAILED":
        raise RuntimeError(f"Gemini file upload failed: {video_file.state.name}")

    model = genai.GenerativeModel(GEMINI_MODEL_FLASH)
    response = call_with_retry(model.generate_content, [_STT_PROMPT, video_file])

    try:
        genai.delete_file(video_file.name)
    except Exception:
        pass

    text = response.text.strip()
    logger.info("STT result from %s: %d chars", video_path.name, len(text))
    return text
