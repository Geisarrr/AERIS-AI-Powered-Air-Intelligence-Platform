"""Start AERIS's scheduled live air-quality ingestion worker."""

from __future__ import annotations

import asyncio
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.core.observability import configure_logging
from app.services.live_ingestion import run_ingestion_forever

if __name__ == "__main__":
    configure_logging()
    asyncio.run(run_ingestion_forever())
