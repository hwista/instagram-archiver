"""다이제스트 엔트리포인트: python main_digest.py [days]"""

import asyncio
import logging
import sys

from digest import run_digest

logging.basicConfig(
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    level=logging.INFO,
)

if __name__ == "__main__":
    days = int(sys.argv[1]) if len(sys.argv) > 1 else 7
    asyncio.run(run_digest(days))
