import logging

from telegram.ext import ApplicationBuilder, MessageHandler, CommandHandler, filters

from config import TELEGRAM_BOT_TOKEN
from handlers import (
    handle_message, handle_status, handle_digest, handle_process, handle_curate,
    handle_failed, handle_retry, handle_items,
)

logging.basicConfig(
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    level=logging.INFO,
)


def main() -> None:
    app = ApplicationBuilder().token(TELEGRAM_BOT_TOKEN).build()

    app.add_handler(CommandHandler("status", handle_status))
    app.add_handler(CommandHandler("process", handle_process))
    app.add_handler(CommandHandler("digest", handle_digest))
    app.add_handler(CommandHandler("curate", handle_curate))
    app.add_handler(CommandHandler("failed", handle_failed))
    app.add_handler(CommandHandler("retry", handle_retry))
    app.add_handler(CommandHandler("items", handle_items))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))

    logging.info("Bot started")
    app.run_polling()


if __name__ == "__main__":
    main()
