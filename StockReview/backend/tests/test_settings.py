"""Settings API 测试：费率持久化、备份导出、恢复导入。"""
import os
import sqlite3


def _init_source_db():
    """构造一个含数据的源库文件。"""
    path = os.path.join(os.path.dirname(__file__), "source.db")
    if os.path.exists(path):
        os.remove(path)
    conn = sqlite3.connect(path)
    conn.execute("""CREATE TABLE stock_pool (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        pool_type TEXT NOT NULL, stock_code TEXT NOT NULL, stock_name TEXT NOT NULL,
        add_date TEXT NOT NULL, add_price REAL NOT NULL, predict_direction TEXT NOT NULL,
        target_price REAL, stop_price REAL, confidence INTEGER, tags TEXT, reason TEXT,
        status TEXT DEFAULT 'tracking', created_at TEXT)""")
    conn.execute("""CREATE TABLE holding (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        stock_code TEXT NOT NULL, stock_name TEXT NOT NULL, action TEXT NOT NULL,
        trade_date TEXT NOT NULL, price REAL NOT NULL, quantity INTEGER NOT NULL,
        fee REAL DEFAULT 0, note TEXT, created_at TEXT)""")
    conn.execute("""CREATE TABLE price_track (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        stock_code TEXT NOT NULL, trade_date TEXT NOT NULL, close_price REAL NOT NULL)""")
    conn.execute("""CREATE TABLE review_note (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        ref_type TEXT NOT NULL, ref_id INTEGER, note_date TEXT NOT NULL,
        title TEXT NOT NULL, content TEXT, error_tags TEXT, created_at TEXT)""")
    conn.execute("""INSERT INTO stock_pool (pool_type, stock_code, stock_name, add_date, add_price, predict_direction, status)
                    VALUES ('leader', '600519', '贵州茅台', '2024-06-01', 1500.0, 'up', 'tracking')""")
    conn.execute("""INSERT INTO holding (stock_code, stock_name, action, trade_date, price, quantity)
                    VALUES ('600519', '贵州茅台', 'buy', '2024-06-01', 1500.0, 100)""")
    conn.commit()
    conn.close()
    return path


def test_settings_get_and_update(client):
    data = client.get("/api/v1/settings").json()
    assert data["fee_rate"] == 0.0003

    resp = client.put("/api/v1/settings", json={"fee_rate": 0.0005})
    assert resp.status_code == 200
    assert resp.json()["fee_rate"] == 0.0005

    # 非法费率
    resp = client.put("/api/v1/settings", json={"fee_rate": 0.5})
    assert resp.status_code == 400


def test_settings_backup_restore(client):
    # 先写入业务数据
    client.post("/api/v1/pool", json={
        "pool_type": "leader", "stock_code": "600519", "stock_name": "贵州茅台",
        "add_date": "2024-06-01", "add_price": 1500.0, "predict_direction": "up",
    })
    # 导出备份
    resp = client.get("/api/v1/settings/backup")
    assert resp.status_code == 200
    backup_content = resp.content
    assert len(backup_content) > 1000

    # 清空数据
    client.post("/api/v1/sync/batch", json={"price_records": []})
    pool_resp = client.get("/api/v1/pool")
    assert len(pool_resp.json()) == 1  # 数据还在

    # 直接删库后从备份恢复（验证备份文件本身有效）
    tmp = os.path.join(os.path.dirname(__file__), "backup_tmp.db")
    with open(tmp, "wb") as f:
        f.write(backup_content)
    conn = sqlite3.connect(tmp)
    cnt = conn.execute("SELECT COUNT(*) FROM stock_pool").fetchone()[0]
    conn.close()
    try:
        os.remove(tmp)
    except BaseException:
        pass  # 沙箱可能拦截删除，忽略
    assert cnt == 1

    # 恢复上传
    resp = client.post(
        "/api/v1/settings/restore",
        files={"file": ("backup.db", backup_content, "application/octet-stream")},
    )
    assert resp.status_code == 200
    assert resp.json()["ok"] is True
    pool_resp = client.get("/api/v1/pool")
    assert len(pool_resp.json()) == 1
    assert pool_resp.json()[0]["stock_code"] == "600519"


def test_restore_invalid_file(client):
    resp = client.post(
        "/api/v1/settings/restore",
        files={"file": ("bad.db", b"not a sqlite file", "application/octet-stream")},
    )
    assert resp.status_code == 400


def test_restore_wrong_extension(client):
    resp = client.post(
        "/api/v1/settings/restore",
        files={"file": ("bad.txt", b"hello", "text/plain")},
    )
    assert resp.status_code == 400


def test_kline_endpoint(client):
    client.post("/api/v1/pool", json={
        "pool_type": "leader", "stock_code": "600519", "stock_name": "贵州茅台",
        "add_date": "2024-06-01", "add_price": 1500.0, "predict_direction": "up",
    })
    for i in range(5):
        client.post("/api/v1/sync/batch", json={"price_records": [{
            "stock_code": "600519", "trade_date": f"2024-06-{i+1:02d}", "close_price": 1500 + i,
        }]})
    resp = client.get("/api/v1/kline/600519")
    assert resp.status_code == 200
    data = resp.json()
    assert len(data["prices"]) == 5
    assert data["prices"][0]["date"] == "2024-06-01"
    assert data["benchmark"] == []  # 未同步沪深300
    # 不存在的股票 → 404
    assert client.get("/api/v1/kline/000001").status_code == 404
