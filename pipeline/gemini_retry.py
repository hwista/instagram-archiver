import logging
import time

from google.api_core.exceptions import ResourceExhausted

logger = logging.getLogger(__name__)

MAX_RETRIES = 3
BASE_DELAY = 30  # seconds


def call_with_retry(fn, *args, **kwargs):
    """Gemini API 호출을 rate limit 에러 시 재시도."""
    for attempt in range(MAX_RETRIES):
        try:
            return fn(*args, **kwargs)
        except ResourceExhausted as e:
            if attempt == MAX_RETRIES - 1:
                raise
            delay = BASE_DELAY * (attempt + 1)
            logger.warning("Rate limited (attempt %d/%d), waiting %ds...",
                           attempt + 1, MAX_RETRIES, delay)
            time.sleep(delay)
