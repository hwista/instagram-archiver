"""큐레이션 오케스트레이션: 팩트체크 → 주제별 + 주차별 큐레이션."""

import logging

from database import (
    fetch_unfactchecked_items,
    fetch_uncurated_items,
    update_fact_checked,
)
from fact_checker import fact_check
from topic_curator import curate_to_topic
from weekly_curator import curate_to_weekly
from notifier import send_notification

logger = logging.getLogger(__name__)


async def run_curate() -> dict:
    """
    큐레이션 미완료 항목을 처리.

    1) done이면서 fact_checked=False → 팩트체크
    2) done이면서 curation_log에 없는 항목 → 큐레이션
       a) 주제축: 전체 항목 → topic_pages에 append
       b) 시간축: news 항목만 → weekly_pages에 append

    Returns:
        처리 결과 통계 dict
    """
    stats = {
        "fact_checked": 0,
        "topic_curated": 0,
        "weekly_curated": 0,
        "errors": 0,
    }

    # ── 1단계: 팩트체크 ──
    unchecked = fetch_unfactchecked_items()
    logger.info("팩트체크 대상: %d건", len(unchecked))

    for item in unchecked:
        try:
            result = fact_check(item)

            # 검증된 날짜가 있으면 published_at 보정
            verified_date = result.get("verified_date")
            update_fact_checked(
                item["id"],
                fact_checked=True,
                published_at=verified_date,
            )
            stats["fact_checked"] += 1
            logger.info("팩트체크 완료: %s (confidence=%s)",
                        (item.get("ai_summary") or {}).get("title", ""),
                        result.get("confidence"))
        except Exception:
            logger.exception("팩트체크 실패: %s", item["id"])
            stats["errors"] += 1

    # ── 2단계: 주제별 큐레이션 ──
    uncurated_topic = fetch_uncurated_items("topic")
    logger.info("주제별 큐레이션 대상: %d건", len(uncurated_topic))

    for item in uncurated_topic:
        try:
            curate_to_topic(item)
            stats["topic_curated"] += 1
        except Exception:
            logger.exception("주제별 큐레이션 실패: %s", item["id"])
            stats["errors"] += 1

    # ── 3단계: 주차별 큐레이션 (뉴스만) ──
    uncurated_weekly = fetch_uncurated_items("weekly")
    # news 항목만 필터링
    news_items = [
        item for item in uncurated_weekly
        if (item.get("content_nature") or
            (item.get("ai_summary") or {}).get("content_nature")) == "news"
    ]
    logger.info("주차별 큐레이션 대상: %d건 (뉴스)", len(news_items))

    for item in news_items:
        try:
            result = curate_to_weekly(item)
            if result:
                stats["weekly_curated"] += 1
        except Exception:
            logger.exception("주차별 큐레이션 실패: %s", item["id"])
            stats["errors"] += 1

    # ── 알림 ──
    try:
        total = stats["topic_curated"] + stats["weekly_curated"]
        await send_notification(
            f"📋 *큐레이션 완료*\n"
            f"팩트체크: {stats['fact_checked']}건\n"
            f"주제별: {stats['topic_curated']}건\n"
            f"주차별: {stats['weekly_curated']}건\n"
            f"오류: {stats['errors']}건"
        )
    except Exception:
        logger.exception("큐레이션 알림 전송 실패")

    logger.info("큐레이션 완료: %s", stats)
    return stats
