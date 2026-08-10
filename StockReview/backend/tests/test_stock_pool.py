import pytest
from app.models.price_track import PriceTrack


def _pool(client, **kwargs):
    data = {
        "pool_type": "leader",
        "stock_code": "600519",
        "stock_name": "贵州茅台",
        "add_date": "2024-06-01",
        "add_price": 100.0,
        "predict_direction": "up",
        "confidence": 4,
    }
    data.update(kwargs)
    return client.post("/api/v1/pool", json=data)


def _seed_price(client, code="600519", dates=None, prices=None):
    for d, p in zip(dates or [], prices or []):
        client.post("/api/v1/sync/batch", json={"price_records": [{"stock_code": code, "trade_date": d, "close_price": p}]})


def test_create_pool(client):
    resp = _pool(client)
    assert resp.status_code == 200
    data = resp.json()
    assert data["stock_code"] == "600519"
    assert data["pool_type"] == "leader"
    assert data["status"] == "tracking"


def test_create_pool_validation(client):
    # 非法池类型
    assert _pool(client, pool_type="xxx").status_code == 422
    # 非法方向
    assert _pool(client, predict_direction="sideways").status_code == 422
    # 非主板代码（科创）
    assert _pool(client, stock_code="688981").status_code == 422
    # 非数字代码
    assert _pool(client, stock_code="60051A").status_code == 422
    # 入选价 <= 0
    assert _pool(client, add_price=0).status_code == 422
    assert _pool(client, add_price=-5).status_code == 422
    # 信心等级越界
    assert _pool(client, confidence=6).status_code == 422
    assert _pool(client, confidence=0).status_code == 422
    # 日期格式错误
    assert _pool(client, add_date="2024-6-1").status_code == 422


def test_list_pool_filter(client):
    _pool(client, stock_code="600519", pool_type="leader")
    _pool(client, stock_code="600036", stock_name="招商银行", pool_type="funnel")
    # 按池子过滤
    resp = client.get("/api/v1/pool", params={"pool_type": "leader"})
    assert len(resp.json()) == 1
    # 搜索
    resp = client.get("/api/v1/pool", params={"search": "招商"})
    assert len(resp.json()) == 1
    assert resp.json()[0]["stock_code"] == "600036"
    # 搜索代码
    resp = client.get("/api/v1/pool", params={"search": "600519"})
    assert len(resp.json()) == 1


def test_pool_tn_calculation(client):
    _pool(client, stock_code="600519", add_date="2024-06-01", add_price=100.0, predict_direction="up")
    _seed_price(client, dates=["2024-06-03", "2024-06-04", "2024-06-05", "2024-06-06"],
                prices=[110.0, 105.0, 95.0, 120.0])
    resp = client.get("/api/v1/pool")
    row = resp.json()[0]
    # T+1 = (110-100)/100 = +10%
    assert row["t1_return"] == 10.0
    assert row["t1_hit"] == "hit"
    # T+3 = (95-100)/100 = -5% → up 方向 miss
    assert row["t3_return"] == -5.0
    assert row["t3_hit"] == "miss"
    # 数据不足 → pending
    assert row["t30_return"] is None
    assert row["t30_hit"] == "pending"
    # 现价 = 最新收盘价
    assert row["current_price"] == 120.0


def test_shock_direction_hit(client):
    _pool(client, stock_code="600036", stock_name="招商银行", add_date="2024-06-01",
          add_price=100.0, predict_direction="shock")
    _seed_price(client, code="600036", dates=["2024-06-03", "2024-06-04"],
                prices=[101.0, 102.0])
    resp = client.get("/api/v1/pool")
    row = resp.json()[0]
    assert row["t1_hit"] == "hit"  # +1% < 3%


def test_update_pool(client):
    resp = _pool(client)
    pool_id = resp.json()["id"]
    resp = client.put(f"/api/v1/pool/{pool_id}", json={"confidence": 5})
    assert resp.status_code == 200
    assert resp.json()["confidence"] == 5
    # 非法更新
    assert client.put(f"/api/v1/pool/{pool_id}", json={"pool_type": "bad"}).status_code == 422


def test_close_pool(client):
    resp = _pool(client)
    pool_id = resp.json()["id"]
    resp = client.post(f"/api/v1/pool/{pool_id}/close")
    assert resp.status_code == 200
    assert resp.json()["status"] == "closed"
    # 404
    assert client.post("/api/v1/pool/99999/close").status_code == 404


def test_delete_pool(client):
    resp = _pool(client)
    pool_id = resp.json()["id"]
    assert client.delete(f"/api/v1/pool/{pool_id}").status_code == 200
    assert client.delete(f"/api/v1/pool/{pool_id}").status_code == 404
    assert client.get(f"/api/v1/pool/{pool_id}").status_code == 404


def test_pool_stats(client):
    _pool(client, stock_code="600519", add_date="2024-06-01", add_price=100.0, predict_direction="up")
    _pool(client, stock_code="600036", stock_name="招商银行", add_date="2024-06-01", add_price=100.0, predict_direction="up", pool_type="funnel")
    _seed_price(client, dates=["2024-06-03"], prices=[110.0])
    stats = client.get("/api/v1/pool/stats").json()
    leader = [s for s in stats if s["pool_type"] == "leader"][0]
    assert leader["total"] == 1
    assert leader["t1_rate"] == 100.0
