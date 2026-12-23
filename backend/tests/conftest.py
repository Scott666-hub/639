"""测试 fixtures：每个测试使用独立临时数据库。"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from backend.app.config import Settings
from backend.app.main import create_app


@pytest.fixture()
def client(tmp_path):
    cfg = Settings(db_path=str(tmp_path / "test.db"), alert_cooldown_seconds=180)
    app = create_app(settings=cfg, seed_demo=False)
    with TestClient(app) as c:
        yield c
