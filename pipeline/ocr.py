import logging
import mimetypes
from pathlib import Path

import google.generativeai as genai

from config import GEMINI_API_KEY, GEMINI_MODEL_LITE
from gemini_retry import call_with_retry

logger = logging.getLogger(__name__)

_OCR_PROMPT = "이 이미지에 포함된 모든 텍스트를 정확히 추출해줘. 텍스트만 출력하고 다른 설명은 하지 마."


def ocr_image(image_path: Path) -> str:
    """Gemini Vision으로 이미지 OCR 수행."""
    genai.configure(api_key=GEMINI_API_KEY)
    model = genai.GenerativeModel(GEMINI_MODEL_LITE)

    image_data = image_path.read_bytes()
    mime_type = mimetypes.guess_type(str(image_path))[0] or "image/jpeg"

    response = call_with_retry(
        model.generate_content,
        [_OCR_PROMPT, {"mime_type": mime_type, "data": image_data}],
    )
    text = response.text.strip()
    logger.info("OCR result from %s: %d chars", image_path.name, len(text))
    return text


def ocr_multiple(image_paths: list[Path]) -> str:
    """여러 이미지 OCR 결과를 합쳐서 반환."""
    results = []
    for path in image_paths:
        if path.suffix.lower() in (".jpg", ".jpeg", ".png", ".webp"):
            try:
                text = ocr_image(path)
                if text:
                    results.append(text)
            except Exception:
                logger.exception("OCR failed for %s", path.name)
    return "\n---\n".join(results)
