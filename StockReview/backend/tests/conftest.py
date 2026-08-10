import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from app.database import Base, get_db
from app import database

TEST_DB_PATH = os.path.join(os.path.dirname(__file__), "test.db")
TEST_DB_URL = f"sqlite:///{TEST_DB_PATH}"
test_engine = create_engine(TEST_DB_URL, connect_args={"check_same_thread": False})
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=test_engine)


def override_get_db():
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()


@pytest.fixture(autouse=True)
def setup_db():
    Base.metadata.create_all(bind=test_engine)
    yield
    Base.metadata.drop_all(bind=test_engine)


@pytest.fixture
def client(monkeypatch):
    from fastapi.testclient import TestClient
    from app.main import app
    from app.services import settings_service

    # 1) 测试环境禁用定时任务
    monkeypatch.setattr("app.tasks.scheduler.start_scheduler", lambda: _NullScheduler())
    # 2) 禁用真实行情拉取（自动回填/同步在测试中走空数据），保持测试可控
    monkeypatch.setattr("app.services.price_sync._fetch_daily", lambda *a, **k: [])
    monkeypatch.setattr("app.services.price_sync._fetch_benchmark", lambda *a, **k: [])
    # 3) 禁用 inbox 文件监听（避免测试期间扫描/导入真实文件）
    monkeypatch.setattr("app.services.watchdog_service.start_watchdog", lambda: None)
    monkeypatch.setattr("app.services.watchdog_service.stop_watchdog", lambda: None)

    # 3) 隔离 settings.json 持久化：备份并重置为默认
    settings_file = settings_service.SETTINGS_FILE
    backup = None
    if settings_file.exists():
        backup = settings_file.read_text(encoding="utf-8")
    settings_file.parent.mkdir(parents=True, exist_ok=True)
    settings_file.write_text("{}", encoding="utf-8")

    database.engine = test_engine
    app.dependency_overrides[get_db] = override_get_db

    with TestClient(app, raise_server_exceptions=False) as c:
        yield c

    app.dependency_overrides.clear()
    # 恢复全局引擎与 settings 文件
    from app.config import get_settings
    from sqlalchemy import create_engine as _ce
    database.engine = _ce(get_settings().database_url, connect_args={"check_same_thread": False})
    if backup is not None:
        settings_file.write_text(backup, encoding="utf-8")
    else:
        try:
            settings_file.unlink()
        except OSError:
            pass


class _NullScheduler:
    def shutdown(self):
        pass


@pytest.fixture
def db():
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()
