import json
import logging

import google.generativeai as genai

from config import GEMINI_API_KEY, GEMINI_MODEL_FLASH
from gemini_retry import call_with_retry

logger = logging.getLogger(__name__)

_SYSTEM_PROMPT = """당신은 '콘텐츠 아카이빙 및 인사이트 추출 전문가'입니다.
제공된 캡션, OCR 텍스트, STT 텍스트를 종합적으로 분석하여 구조화된 JSON 데이터를 반환하세요.

분석 규칙:
1. 멀티모달 통합: 캡션에 없는 내용이라도 OCR/STT에서 핵심 정보를 추출
2. 실행 가능성: 단순 요약이 아니라 나중에 써먹을 수 있는 정보 위주로 정리
3. 감성 제거: 군더더기 없이 사실과 정보만

출력 포맷 (반드시 유효한 JSON):
{
  "title": "한 줄 요약 제목 (핵심 키워드 포함, 30자 이내)",
  "category": "마케팅|디자인|개발|비즈니스|요리|건강|생산성|여행|기타 중 택1",
  "summary": "전체 내용 3문장 이내 요약",
  "key_points": ["핵심 정보 1", "핵심 정보 2"],
  "tools_mentioned": ["언급된 툴/사이트/앱 이름"],
  "action_items": ["따라해볼 것", "참고할 점"],
  "tags": ["태그1", "태그2"],
  "main_subject": "이 콘텐츠의 핵심 주제가 되는 툴/모델명 1개 (예: Claude, ChatGPT, Gemini, Cursor, Copilot 등). 'Claude Code'→'Claude', 'GPT-4o'→'ChatGPT'처럼 대표 제품명으로 통일. AI 툴이 아니면 핵심 주제어 1개.",
  "content_nature": "news 또는 reference. 새로운 출시/업데이트/변경 발표/속보이면 news, 기존 기능 설명/팁/튜토리얼/비교이면 reference",
  "estimated_event_date": "YYYY-MM-DD 또는 null. 이 소식/이벤트가 실제 발생한 날짜 추정. 콘텐츠 내에서 언급된 날짜나 맥락으로 추정하되, 특정일 불명이면 null"
}"""


def summarize(caption: str | None, ocr_text: str | None, stt_text: str | None) -> dict:
    """캡션 + OCR + STT 텍스트를 종합하여 Gemini로 구조화된 요약 생성."""
    genai.configure(api_key=GEMINI_API_KEY)
    model = genai.GenerativeModel(
        GEMINI_MODEL_FLASH,
        generation_config={"response_mime_type": "application/json"},
    )

    user_prompt = f"""다음 콘텐츠를 분석해줘:

[캡션]
{caption or '(없음)'}

[이미지 내 텍스트 (OCR)]
{ocr_text or '(없음)'}

[영상 음성 텍스트 (STT)]
{stt_text or '(없음)'}"""

    response = call_with_retry(
        model.generate_content,
        [{"role": "user", "parts": [_SYSTEM_PROMPT + "\n\n" + user_prompt]}],
    )

    result = json.loads(response.text)
    logger.info("Summary generated: %s", result.get("title", ""))
    return result
