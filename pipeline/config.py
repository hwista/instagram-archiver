import os

from dotenv import load_dotenv

load_dotenv()

# Cobalt (셀프호스팅 미디어 다운로더)
COBALT_API_URL = os.environ["COBALT_API_URL"]  # 예: http://localhost:9000

# Gemini (OCR + STT + AI 요약)
GEMINI_API_KEY = os.environ["GEMINI_API_KEY"]
GEMINI_MODEL_LITE = os.environ.get("GEMINI_MODEL_LITE", "gemini-2.5-flash-lite")
GEMINI_MODEL_FLASH = os.environ.get("GEMINI_MODEL_FLASH", "gemini-2.5-flash")

# Notion
NOTION_TOKEN = os.environ["NOTION_TOKEN"]
NOTION_DATABASE_ID = os.environ["NOTION_DATABASE_ID"]
NOTION_DIGEST_DATABASE_ID = os.environ["NOTION_DIGEST_DATABASE_ID"]

# Supabase
SUPABASE_URL = os.environ["SUPABASE_URL"]
SUPABASE_SERVICE_KEY = os.environ["SUPABASE_SERVICE_KEY"]

# Telegram (처리 결과 알림용)
TELEGRAM_BOT_TOKEN = os.environ["TELEGRAM_BOT_TOKEN"]
TELEGRAM_CHAT_ID = os.environ["TELEGRAM_CHAT_ID"]
