"""Gemini + Google Search grounding 기반 팩트체커.

ai_summary의 주요 주장을 웹 검색으로 검증하고,
뉴스 항목의 경우 공식 발표일을 확인한다.
"""

import json
import logging

import google.generativeai as genai

from config import GEMINI_API_KEY, GEMINI_MODEL_FLASH
from gemini_retry import call_with_retry

logger = logging.getLogger(__name__)

# Google Search grounding 도구 설정
_SEARCH_TOOL = {"google_search_retrieval": {
    "dynamic_retrieval_config": {"mode": "MODE_DYNAMIC"},
}}

_FACT_CHECK_PROMPT = """당신은 팩트체커입니다. 아래 콘텐츠 요약의 주요 주장을 웹 검색으로 검증하세요.

검증 대상:
- 제목: {title}
- 요약: {summary}
- 핵심 포인트: {key_points}
- 주제: {main_subject}
- 콘텐츠 성격: {content_nature}
- 추정 발생일: {estimated_event_date}

검증 규칙:
1. content_nature가 "news"인 경우: 공식 발표일과 주요 사실을 반드시 검증
2. content_nature가 "reference"인 경우: 주요 사실만 가볍게 확인
3. 검증된 공식 발표일이 있으면 verified_date에 기록

반드시 유효한 JSON으로 응답:
{{
  "verified": true/false,
  "verified_date": "YYYY-MM-DD" 또는 null,
  "corrections": ["수정사항이 있으면 기록"],
  "confidence": "high" | "medium" | "low",
  "sources": ["검증에 사용된 URL"]
}}"""


def fact_check(item: dict) -> dict:
    """
    ai_summary의 주요 주장을 웹 검색으로 검증.

    Args:
        item: content_queue 행 (ai_summary, main_subject 등 포함)

    Returns:
        검증 결과 dict (verified, verified_date, corrections, confidence, sources)
    """
    ai_summary = item.get("ai_summary") or {}
    content_nature = item.get("content_nature") or ai_summary.get("content_nature", "reference")

    title = ai_summary.get("title", "")
    summary = ai_summary.get("summary", "")
    key_points = ", ".join(ai_summary.get("key_points", []))
    main_subject = item.get("main_subject") or ai_summary.get("main_subject", "")
    estimated_event_date = item.get("published_at") or ai_summary.get("estimated_event_date")

    prompt = _FACT_CHECK_PROMPT.format(
        title=title,
        summary=summary,
        key_points=key_points,
        main_subject=main_subject,
        content_nature=content_nature,
        estimated_event_date=estimated_event_date or "불명",
    )

    genai.configure(api_key=GEMINI_API_KEY)
    model = genai.GenerativeModel(
        GEMINI_MODEL_FLASH,
        generation_config={"response_mime_type": "application/json"},
        tools=[_SEARCH_TOOL],
    )

    try:
        response = call_with_retry(
            model.generate_content,
            [{"role": "user", "parts": [prompt]}],
        )
        result = json.loads(response.text)
        logger.info("Fact check for '%s': verified=%s, confidence=%s",
                     title, result.get("verified"), result.get("confidence"))
        return result
    except Exception:
        logger.exception("Fact check failed for '%s'", title)
        # 팩트체크 실패 시 기본값 반환 (프로세스 중단 방지)
        return {
            "verified": False,
            "verified_date": None,
            "corrections": [],
            "confidence": "low",
            "sources": [],
        }
