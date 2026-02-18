import asyncio
import logging
import sys
from pathlib import Path

from telegram import Update
from telegram.ext import ContextTypes

from url_parser import extract_urls, detect_platform
from database import (
    insert_content, is_duplicate, get_today_stats,
    get_failed_items, get_recent_items,
    retry_item_by_prefix, retry_all_failed,
    get_enhanced_today_stats,
)

logger = logging.getLogger(__name__)

_PIPELINE_DIR = str(Path(__file__).resolve().parent.parent / "pipeline")
_PIPELINE_MAIN = str(Path(__file__).resolve().parent.parent / "pipeline" / "main.py")
_DIGEST_MAIN = str(Path(__file__).resolve().parent.parent / "pipeline" / "main_digest.py")
_CURATE_MAIN = str(Path(__file__).resolve().parent.parent / "pipeline" / "main_curate.py")
_pipeline_lock = asyncio.Lock()
_digest_lock = asyncio.Lock()
_curate_lock = asyncio.Lock()

# 텔레그램 메시지 최대 길이
_MAX_MSG_LEN = 4096


async def _send_long_message(update: Update, text: str) -> None:
    """4096자 초과 시 줄바꿈 기준 분할 전송."""
    if len(text) <= _MAX_MSG_LEN:
        await update.message.reply_text(text)
        return

    chunks: list[str] = []
    current = ""
    for line in text.split("\n"):
        if len(current) + len(line) + 1 > _MAX_MSG_LEN:
            if current:
                chunks.append(current)
            current = line
        else:
            current = f"{current}\n{line}" if current else line
    if current:
        chunks.append(current)

    for chunk in chunks:
        await update.message.reply_text(chunk)


async def _run_pipeline() -> None:
    """파이프라인을 백그라운드에서 실행 (중복 실행 방지)."""
    if _pipeline_lock.locked():
        logger.info("Pipeline already running, skipping")
        return

    async with _pipeline_lock:
        logger.info("Starting pipeline...")
        proc = await asyncio.create_subprocess_exec(
            sys.executable, _PIPELINE_MAIN,
            cwd=_PIPELINE_DIR,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        stdout, stderr = await asyncio.wait_for(proc.communicate(), timeout=600)
        if proc.returncode != 0:
            logger.error("Pipeline failed: %s", stderr.decode()[-500:] if stderr else "unknown")


async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    text = update.message.text or ""
    urls = extract_urls(text)

    saved = []
    skipped = []
    for url in urls:
        platform = detect_platform(url)
        if platform:
            if is_duplicate(url):
                skipped.append(url)
                continue
            try:
                insert_content(url, platform)
                saved.append(url)
            except Exception:
                logger.exception("Failed to insert %s", url)
                await update.message.reply_text(f"저장 실패: {url}")
                return

    # 응답 메시지 구성
    parts = []
    if saved:
        parts.append("✅ 저장 완료!\n" + "\n".join(saved))
    if skipped:
        parts.append("⚠️ 이미 저장됨 (건너뜀):\n" + "\n".join(skipped))
    if not saved and not skipped:
        await update.message.reply_text("URL을 보내주세요 🔗")
        return

    await update.message.reply_text("\n\n".join(parts))

    # 새로 저장된 게 있으면 파이프라인 즉시 실행
    if saved:
        asyncio.create_task(_run_pipeline())


async def handle_status(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    try:
        data = get_enhanced_today_stats()
    except Exception:
        logger.exception("Failed to fetch stats")
        await update.message.reply_text("통계 조회 실패")
        return

    stats = data["stats"]
    lines = [
        "📊 오늘 통계",
        f"  대기: {stats['pending']}",
        f"  처리중: {stats['processing']}",
        f"  완료: {stats['done']}",
        f"  실패: {stats['failed']}",
    ]

    # 오늘 실패 항목이 있으면 에러 메시지 포함
    if data["failed_items"]:
        lines.append("")
        lines.append("❌ 오늘 실패 항목:")
        for item in data["failed_items"]:
            short_id = item["id"][:8]
            error = item["error"] or "알 수 없음"
            lines.append(f"  [{short_id}] {error[:100]}")

    await _send_long_message(update, "\n".join(lines))


async def handle_failed(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """실패 항목 목록 + 에러 전문 표시."""
    try:
        items = get_failed_items(limit=20)
    except Exception:
        logger.exception("Failed to fetch failed items")
        await update.message.reply_text("실패 항목 조회 오류")
        return

    if not items:
        await update.message.reply_text("✅ 실패 항목이 없습니다!")
        return

    lines = [f"❌ 실패 항목 ({len(items)}건)", ""]
    for item in items:
        short_id = item["id"][:8]
        url = item["url"]
        error = item.get("error_message") or "에러 메시지 없음"
        lines.append(f"🔹 [{short_id}] {item['platform']}")
        lines.append(f"  URL: {url}")
        lines.append(f"  에러: {error}")
        lines.append("")

    lines.append("💡 /retry all — 전체 재시도")
    lines.append("💡 /retry <id앞8자> — 개별 재시도")

    await _send_long_message(update, "\n".join(lines))


async def handle_retry(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """/retry all 또는 /retry <id앞8자>로 실패 항목 재처리."""
    args = context.args
    if not args:
        await update.message.reply_text(
            "사용법:\n"
            "  /retry all — 전체 실패 항목 재시도\n"
            "  /retry <id앞8자> — 개별 재시도"
        )
        return

    target = args[0].strip().lower()

    if target == "all":
        try:
            count = retry_all_failed()
        except Exception:
            logger.exception("Failed to retry all")
            await update.message.reply_text("❌ 전체 재시도 실패")
            return

        if count == 0:
            await update.message.reply_text("실패 항목이 없습니다.")
            return

        await update.message.reply_text(f"🔄 {count}건을 pending으로 변경했습니다. 파이프라인 실행 중...")
        asyncio.create_task(_run_pipeline())
    else:
        try:
            item = retry_item_by_prefix(target)
        except Exception:
            logger.exception("Failed to retry item %s", target)
            await update.message.reply_text("❌ 재시도 실패")
            return

        if not item:
            await update.message.reply_text(
                f"'{target}'로 시작하는 실패 항목을 찾을 수 없거나 여러 건이 매칭됩니다."
            )
            return

        short_id = item["id"][:8]
        await update.message.reply_text(
            f"🔄 [{short_id}] 재시도 대기열에 추가. 파이프라인 실행 중..."
        )
        asyncio.create_task(_run_pipeline())


async def handle_items(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """최근 N개 항목 상태 확인. /items 또는 /items 10"""
    args = context.args
    limit = 10
    if args:
        try:
            limit = min(int(args[0]), 30)
        except ValueError:
            await update.message.reply_text("사용법: /items [개수]\n예: /items 10")
            return

    try:
        items = get_recent_items(limit=limit)
    except Exception:
        logger.exception("Failed to fetch recent items")
        await update.message.reply_text("항목 조회 실패")
        return

    if not items:
        await update.message.reply_text("저장된 항목이 없습니다.")
        return

    status_icons = {
        "pending": "⏳",
        "processing": "⚙️",
        "done": "✅",
        "failed": "❌",
    }

    lines = [f"📋 최근 {len(items)}건", ""]
    for item in items:
        icon = status_icons.get(item["status"], "❓")
        short_id = item["id"][:8]
        title = "제목 없음"
        if item.get("ai_summary") and isinstance(item["ai_summary"], dict):
            title = item["ai_summary"].get("title", "제목 없음")

        notion_link = ""
        if item.get("notion_page_id"):
            notion_link = f" 📝"

        lines.append(f"{icon} [{short_id}] {title}{notion_link}")
        lines.append(f"  {item['platform']} | {item['url'][:60]}")
        lines.append("")

    await _send_long_message(update, "\n".join(lines))


async def handle_process(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """pending 항목들을 즉시 처리하는 파이프라인 수동 트리거."""
    if _pipeline_lock.locked():
        await update.message.reply_text("⚙️ 파이프라인이 이미 실행 중입니다...")
        return

    await update.message.reply_text("⚙️ 파이프라인 실행 중...")

    try:
        proc = await asyncio.create_subprocess_exec(
            sys.executable, _PIPELINE_MAIN,
            cwd=_PIPELINE_DIR,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        stdout, stderr = await asyncio.wait_for(proc.communicate(), timeout=300)

        if proc.returncode == 0:
            await update.message.reply_text("✅ 파이프라인 처리 완료!")
        else:
            error = stderr.decode()[-500:] if stderr else "unknown error"
            logger.error("Pipeline failed: %s", error)
            await update.message.reply_text(f"❌ 파이프라인 실패\n{error[:200]}")
    except asyncio.TimeoutError:
        await update.message.reply_text("⏱️ 파이프라인 타임아웃 (5분 초과)")
    except Exception:
        logger.exception("Failed to run pipeline")
        await update.message.reply_text("❌ 파이프라인 실행 오류")


async def handle_digest(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """최근 N일간 다이제스트 생성. 사용법: /digest 또는 /digest 7"""
    if _digest_lock.locked():
        await update.message.reply_text("⚙️ 다이제스트가 이미 생성 중입니다...")
        return

    # 인자에서 일수 파싱 (기본 7일)
    args = context.args
    days = 7
    if args:
        try:
            days = int(args[0])
        except ValueError:
            await update.message.reply_text("사용법: /digest [일수]\n예: /digest 7")
            return

    await update.message.reply_text(f"📰 최근 {days}일 다이제스트 생성 중...")

    try:
        async with _digest_lock:
            proc = await asyncio.create_subprocess_exec(
                sys.executable, _DIGEST_MAIN, str(days),
                cwd=_PIPELINE_DIR,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            stdout, stderr = await asyncio.wait_for(proc.communicate(), timeout=600)

        if proc.returncode == 0:
            await update.message.reply_text("✅ 다이제스트 생성 완료!")
        else:
            error = stderr.decode()[-500:] if stderr else "unknown error"
            logger.error("Digest failed: %s", error)
            await update.message.reply_text(f"❌ 다이제스트 실패\n{error[:200]}")
    except asyncio.TimeoutError:
        await update.message.reply_text("⏱️ 다이제스트 타임아웃 (10분 초과)")
    except Exception:
        logger.exception("Failed to run digest")
        await update.message.reply_text("❌ 다이제스트 실행 오류")


async def handle_curate(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """완료 항목을 주제별/주차별로 큐레이션 (팩트체크 포함). /curate"""
    if _curate_lock.locked():
        await update.message.reply_text("⚙️ 큐레이션이 이미 실행 중입니다...")
        return

    await update.message.reply_text("📋 큐레이션 실행 중 (팩트체크 → 주제별 → 주차별)...")

    try:
        async with _curate_lock:
            proc = await asyncio.create_subprocess_exec(
                sys.executable, _CURATE_MAIN,
                cwd=_PIPELINE_DIR,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            stdout, stderr = await asyncio.wait_for(proc.communicate(), timeout=600)

        if proc.returncode == 0:
            await update.message.reply_text("✅ 큐레이션 완료!")
        else:
            error = stderr.decode()[-500:] if stderr else "unknown error"
            logger.error("Curate failed: %s", error)
            await update.message.reply_text(f"❌ 큐레이션 실패\n{error[:200]}")
    except asyncio.TimeoutError:
        await update.message.reply_text("⏱️ 큐레이션 타임아웃 (10분 초과)")
    except Exception:
        logger.exception("Failed to run curate")
        await update.message.reply_text("❌ 큐레이션 실행 오류")
