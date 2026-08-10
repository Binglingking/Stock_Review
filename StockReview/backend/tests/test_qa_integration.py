"""集成测试：数据库迁移 / watchdog 幂等 / settings 持久化 / scheduler 任务注册（对应 I01-I11）。"""

import pytest
from sqlalchemy import create_engine, text
from app.services.migrations import ensure_columns


# I06/I07 轻量列迁移：旧库补列 + 幂等
def test_migrations_adds_columns(tmp_path):
    db_path = tmp_path / "old.db"
    engine = create_engine(f"sqlite:///{db_path}", connect_args={"check_same_thread": False})
    with engine.begin() as conn:
        conn.execute(text("CREATE TABLE stock_pool (id INTEGER PRIMARY KEY, name TEXT)"))
        conn.execute(text("CREATE TABLE holding (id INTEGER PRIMARY KEY, name TEXT)"))
        conn.execute(text("INSERT INTO stock_pool (name) VALUES ('旧数据')"))
    ensure_columns(engine)
    with engine.begin() as conn:
        cols = {c["name"] for c in engine.dialect.get_columns(conn, "stock_pool")}
        assert "strategy_id" in cols
        # 数据保留
        row = conn.execute(text("SELECT name FROM stock_pool")).fetchone()
        assert row[0] == "旧数据"
    # 幂等：再跑不报错
    ensure_columns(engine)
    ensure_columns(engine)
    engine.dispose()


def test_migrations_new_db_noop(tmp_path):
    engine = create_engine(f"sqlite:///{tmp_path}/empty.db", connect_args={"check_same_thread": False})
    ensure_columns(engine)  # 空库无表，不报错
    engine.dispose()


# I05 watchdog 幂等启动
def test_watchdog_idempotent(monkeypatch):
    from app.services import watchdog_service
    # 直接验证核心逻辑：目录可创建 + 支持扩展名定义
    import os
    os.makedirs(watchdog_service.INBOX_DIR, exist_ok=True)
    assert os.path.isdir(watchdog_service.INBOX_DIR)
    assert watchdog_service.SUPPORTED_EXTS == (".xlsx", ".csv", ".txt")
    # start 幂等：重复调用不新建 observer
    monkeypatch.setattr("app.services.watchdog_service.Observer", _FakeObserver)
    first = watchdog_service.start_watchdog()
    second = watchdog_service.start_watchdog()
    assert first is second  # 幂等
    watchdog_service.stop_watchdog()


class _FakeObserver:
    daemon = False

    def __init__(self):
        pass

    def schedule(self, *a, **k):
        pass

    def start(self):
        pass

    def stop(self):
        pass


# I10 settings 持久化
def test_settings_persist(client):
    from app.services.settings_service import _read_settings
    client.put('/api/v1/settings', json={"llm_provider": "test-provider", "llm_base_url": "https://example.com"})
    saved = _read_settings()
    assert saved["llm_provider"] == "test-provider"
    assert saved["llm_base_url"] == "https://example.com"


# I01-I03 scheduler 任务注册（cron id 定义齐全；f-string 检查字面模板）
def test_scheduler_job_ids_defined():
    import inspect
    from app.tasks import scheduler as sched
    src = inspect.getsource(sched)
    for literal in ('id="daily_price_sync"', 'id="daily_report"', 'id="screening_1400"',
                    'id=f"intraday_', 'scheduled_intraday_node', 'scheduled_screening'):
        assert literal in src, f"缺少定时任务定义 {literal}"


# I08 前端代理（代码级：vite 配置存在 /api 代理）
def test_vite_proxy_configured():
    import os
    vite_cfg = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                            "..", "frontend", "vite.config.js")
    if os.path.exists(vite_cfg):
        content = open(vite_cfg, encoding="utf-8").read()
        assert "/api" in content and "8000" in content
    else:
        pytest.skip("vite.config.js 不存在")


# I11 sync/batch 接口（已有 price_sync 测试覆盖，此处补契约断言）
def test_sync_batch_empty(client):
    r = client.post('/api/v1/sync/batch', json={})
    assert r.status_code == 200
    data = r.json()
    assert isinstance(data, dict)
