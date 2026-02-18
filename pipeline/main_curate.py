"""큐레이션 엔트리포인트: python main_curate.py"""

import asyncio
import logging

from curator import run_curate

logging.basicConfig(
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    level=logging.INFO,
)

if __name__ == "__main__":
    asyncio.run(run_curate())
