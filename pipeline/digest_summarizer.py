"""Gemini로 그룹별 통합 요약 생성."""

import json
import logging

import google.generativeai as genai

from config import GEMINI_API_KEY, GEMINI_MODEL_FLASH
from gemini_retry import call_with_retry

logger = logging.getLogger(__name__)

_SYSTEM_PROMPT = """당신은 '콘텐츠 다이제스트 큐레이터'입니다.
여러 개의 개별 콘텐츠 요약을 통합하여, 주제별로 정리된 위키 형태의 다이제스트를 만드세요.

규칙:
1. 개별 요약들을 의미 있는 섹션으로 재구성 (단순 나열 X)
2. 공통 인사이트와 트렌드를 도출
3. 중복 내용은 합치고, 상충되는 내용은 비교 정리
4. 실행 가능한 액션 아이템을 종합

출력 포맷 (반드시 유효한 JSON):
{
  "digest_title": "통합 문서 제목 (핵심 키워드 포함, 50자 이내)",
  "theme_description": "이 다이제스트가 다루는 주제를 2-3문장으로 설명",
  "sections": [
    {
      "heading": "섹션 제목",
      "content": "마크다운 본문 (핵심 내용 정리)",
      "sources": ["해당 섹션의 원본 제목 목록"]
    }
  ],
  "key_insights": ["통합 인사이트 1", "통합 인사이트 2"],
  "all_tools_mentioned": ["언급된 모든 툴/서비스"],
  "combined_action_items": ["종합 액션 아이템 1", "종합 액션 아이템 2"],
  "tags": ["태그1", "태그2"]
}"""


def synthesize_digest(group: dict) -> dict:
    """그룹 내 항목들을 통합 요약."""
    genai.configure(api_key=GEMINI_API_KEY)
    model = genai.GenerativeModel(
        GEMINI_MODEL_FLASH,
        generation_config={"response_mime_type": "application/json"},
    )

    # 각 항목의 요약 정보를 정리
    summaries = []
    for item in group["items"]:
        summary = item.get("ai_summary") or {}
        entry = {
            "title": summary.get("title", "제목 없음"),
            "category": summary.get("category", "기타"),
            "summary": summary.get("summary", ""),
            "key_points": summary.get("key_points", []),
            "tools_mentioned": summary.get("tools_mentioned", []),
            "action_items": summary.get("action_items", []),
            "tags": summary.get("tags", []),
            "url": item.get("url", ""),
        }
        summaries.append(entry)

    user_prompt = f"""다음 {len(summaries)}개의 콘텐츠 요약을 통합 다이제스트로 만들어줘.

카테고리: {group['category']}
그룹 라벨: {group['label']}

개별 요약들:
{json.dumps(summaries, ensure_ascii=False, indent=2)}"""

    response = call_with_retry(
        model.generate_content,
        [{"role": "user", "parts": [_SYSTEM_PROMPT + "\n\n" + user_prompt]}],
    )

    result = json.loads(response.text)
    logger.info("Digest synthesized: %s (%d sources)",
                result.get("digest_title", ""), len(summaries))
    return result
