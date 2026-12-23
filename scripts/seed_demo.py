#!/usr/bin/env python3
"""命令行初始化演示数据：python scripts/seed_demo.py"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from backend.app.config import Settings
from backend.app.database import Database
from backend.app.seed import seed

if __name__ == "__main__":
    db = Database(Settings().db_path)
    seed(db)
    print(f"演示数据已就绪：{len(db.list_devices())} 台设备，{len(db.list_shipments())} 个运单")
    db.close()
