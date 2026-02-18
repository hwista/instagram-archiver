import logging

import httpx

from config import TELEGRAM_BOT_TOKEN, TELEGRAM_CHAT_ID

logger = logging.getLogger(__name__)

_API_BASE = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}"


_MAX_MSG_LEN = 4096


async def send_notification(message: str) -> None:
    """텔레그램으로 처리 결과 알림 전송."""
    async with httpx.AsyncClient(timeout=10) as client:
        resp = await client.post(
            f"{_API_BASE}/sendMessage",
            json={
                "chat_id": TELEGRAM_CHAT_ID,
                "text": message,
                "parse_mode": "Markdown",
            },
        )
        if resp.status_code != 200:
            logger.error("Telegram notification failed: %s", resp.text)


async def send_long_message(message: str) -> None:
    """4096자 초과 시 줄바꿈 기준 분할 전송."""
    if len(message) <= _MAX_MSG_LEN:
        await send_notification(message)
        return

    chunks: list[str] = []
    current = ""
    for line in message.split("\n"):
        if len(current) + len(line) + 1 > _MAX_MSG_LEN:
            if current:
                chunks.append(current)
            # 단일 라인이 최대 길이 초과 시 잘라서 추가
            while len(line) > _MAX_MSG_LEN:
                chunks.append(line[:_MAX_MSG_LEN])
                line = line[_MAX_MSG_LEN:]
            current = line
        else:
            current = f"{current}\n{line}" if current else line
    if current:
        chunks.append(current)

    for chunk in chunks:
        await send_notification(chunk)


async def send_batch_report(total: int, done: int, failed: int,
                            results: list[dict]) -> None:
    """배치 처리 결과 요약 알림. 실패 항목에 에러 상세 포함."""
    lines = [f"📋 *배치 처리 완료*", f"전체: {total} | 성공: {done} | 실패: {failed}", ""]

    for r in results:
        if r["status"] == "done":
            title = r.get("title", "제목 없음")
            lines.append(f"✅ {title}")
        else:
            title = r.get("title", "제목 없음")
            error = r.get("error", title)
            url = r.get("url", "")
            lines.append(f"❌ {url}")
            lines.append(f"  에러: {error}")

    await send_long_message("\n".join(lines))


async def send_digest_report(days: int, total_groups: int, total_items: int,
                             digests: list[dict]) -> None:
    """다이제스트 생성 결과 알림."""
    lines = [
        f"📰 *다이제스트 생성 완료*",
        f"기간: 최근 {days}일 | 그룹: {total_groups}개 | 원본: {total_items}건",
        "",
    ]

    for d in digests[:5]:
        icon = "✅" if d["status"] == "done" else "❌"
        title = d.get("title", "제목 없음")
        count = d.get("source_count", 0)
        lines.append(f"{icon} {title} ({count}건)")

    if len(digests) > 5:
        lines.append(f"... 외 {len(digests) - 5}개")

    await send_notification("\n".join(lines))
