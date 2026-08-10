import pytest
from app.models.price_track import PriceTrack
from app.models.holding import Holding


def _buy(client, code="600519", name="贵州茅台", date="2024-06-01", price=1500.0, qty=100, fee=0):
    return client.post("/api/v1/holding", json={
        "stock_code": code, "stock_name": name, "action": "buy",
        "trade_date": date, "price": price, "quantity": qty, "fee": fee,
    })


def _sell(client, code="600519", name="贵州茅台", date="2024-06-10", price=1600.0, qty=100, fee=0):
    return client.post("/api/v1/holding", json={
        "stock_code": code, "stock_name": name, "action": "sell",
        "trade_date": date, "price": price, "quantity": qty, "fee": fee,
    })


def _seed_price(client, code="600519", dates=None, prices=None):
    """直接写库：为指定日期写入收盘价。"""
    for d, p in zip(dates or [], prices or []):
        client.post("/api/v1/sync/batch", json={"price_records": [{"stock_code": code, "trade_date": d, "close_price": p}]})


def test_create_holding(client):
    resp = _buy(client)
    assert resp.status_code == 200
    assert resp.json()["action"] == "buy"


def test_create_holding_validation(client):
    # 非法方向
    resp = client.post("/api/v1/holding", json={
        "stock_code": "600519", "stock_name": "贵州茅台", "action": "hold",
        "trade_date": "2024-06-01", "price": 1500, "quantity": 100,
    })
    assert resp.status_code == 422
    # 数量为 0
    resp = client.post("/api/v1/holding", json={
        "stock_code": "600519", "stock_name": "贵州茅台", "action": "buy",
        "trade_date": "2024-06-01", "price": 1500, "quantity": 0,
    })
    assert resp.status_code == 422
    # 价格为负
    resp = client.post("/api/v1/holding", json={
        "stock_code": "600519", "stock_name": "贵州茅台", "action": "buy",
        "trade_date": "2024-06-01", "price": -1, "quantity": 100,
    })
    assert resp.status_code == 422
    # 非主板代码（创业板）
    resp = client.post("/api/v1/holding", json={
        "stock_code": "300750", "stock_name": "宁德时代", "action": "buy",
        "trade_date": "2024-06-01", "price": 100, "quantity": 100,
    })
    assert resp.status_code == 422
    # 代码格式错误
    resp = client.post("/api/v1/holding", json={
        "stock_code": "519", "stock_name": "x", "action": "buy",
        "trade_date": "2024-06-01", "price": 100, "quantity": 100,
    })
    assert resp.status_code == 422
    # 日期格式错误
    resp = client.post("/api/v1/holding", json={
        "stock_code": "600519", "stock_name": "贵州茅台", "action": "buy",
        "trade_date": "2024/06/01", "price": 100, "quantity": 100,
    })
    assert resp.status_code == 422


def test_oversell_rejected(client):
    _buy(client, qty=100)
    # 卖出 150 股 > 持仓 100 股 → 400
    resp = _sell(client, qty=150)
    assert resp.status_code == 400
    assert "超持仓" in resp.json()["detail"]
    # 卖出 100 股刚好 → 200
    resp = _sell(client, qty=100)
    assert resp.status_code == 200


def test_sell_without_position_rejected(client):
    resp = _sell(client, qty=100)
    assert resp.status_code == 400


def test_weighted_avg_cost(client):
    _buy(client, date="2024-06-01", price=1500.0, qty=100)
    _buy(client, date="2024-06-02", price=1600.0, qty=100)
    resp = client.get("/api/v1/holding/current")
    holdings = resp.json()
    assert len(holdings) == 1
    assert holdings[0]["avg_cost"] == 1550.0
    assert holdings[0]["net_qty"] == 200


def test_moving_weighted_cost_after_partial_sell(client):
    """移动加权成本：卖出后成本余额按比例扣减，再次买入后成本应正确。

    场景：
    - 买 100@10 → 成本 10
    - 卖 50@12 → 实现 (12-10)*50=100，剩余成本 500，剩余 50 股，成本仍 10
    - 买 50@8  → 新成本 (500+400)/100 = 9.0
    """
    client.post("/api/v1/holding", json={
        "stock_code": "600519", "stock_name": "贵州茅台", "action": "buy",
        "trade_date": "2024-06-01", "price": 10.0, "quantity": 100, "fee": 0,
    })
    client.post("/api/v1/holding", json={
        "stock_code": "600519", "stock_name": "贵州茅台", "action": "sell",
        "trade_date": "2024-06-10", "price": 12.0, "quantity": 50, "fee": 0,
    })
    client.post("/api/v1/holding", json={
        "stock_code": "600519", "stock_name": "贵州茅台", "action": "buy",
        "trade_date": "2024-06-20", "price": 8.0, "quantity": 50, "fee": 0,
    })
    resp = client.get("/api/v1/holding/current")
    holdings = resp.json()
    assert len(holdings) == 1
    assert holdings[0]["net_qty"] == 100
    # 移动加权：剩余成本 500 + 新买 400 = 900，100 股 → 9.0
    assert holdings[0]["avg_cost"] == 9.0


def test_realized_pnl_calculation(client):
    _buy(client, date="2024-06-01", price=100.0, qty=100)
    _sell(client, date="2024-06-10", price=120.0, qty=100)
    # 全清仓
    resp = client.get("/api/v1/holding/summary")
    summary = resp.json()
    assert summary["total_realized_pnl"] == 2000.0
    assert summary["total_market_value"] == 0
    # 清仓复盘出现
    closed = client.get("/api/v1/holding/closed").json()
    assert len(closed) == 1
    assert closed[0]["sell_price"] == 120.0
    assert closed[0]["realized_pnl"] == 2000.0


def test_fee_in_cost_and_realized(client):
    """买入手续费计入成本，卖出手续费从已实现盈亏中扣除。

    买入 100@100 + 费10 → 成本余额 10010，avg_cost=100.1
    卖出 100@120 + 费10 → 已实现 = (120-100.1)*100 - 10 = 1980
    """
    client.post("/api/v1/holding", json={
        "stock_code": "600519", "stock_name": "贵州茅台", "action": "buy",
        "trade_date": "2024-06-01", "price": 100.0, "quantity": 100, "fee": 10.0,
    })
    client.post("/api/v1/holding", json={
        "stock_code": "600519", "stock_name": "贵州茅台", "action": "sell",
        "trade_date": "2024-06-10", "price": 120.0, "quantity": 100, "fee": 10.0,
    })
    summary = client.get("/api/v1/holding/summary").json()
    assert summary["total_realized_pnl"] == 1980.0


def test_closed_verdict(client):
    """清仓后跟踪：T+7 价格高于清仓价 → 卖飞；低于 → 卖对。"""
    _buy(client, qty=100)
    _sell(client, date="2024-06-10", price=100.0, qty=100)
    _seed_price(client, dates=["2024-06-11", "2024-06-12", "2024-06-13", "2024-06-14", "2024-06-17",
                               "2024-06-18", "2024-06-19", "2024-06-20"],
                 prices=[101, 102, 103, 104, 105, 106, 107, 108])
    closed = client.get("/api/v1/holding/closed").json()
    assert len(closed) == 1
    # T+7 = 2024-06-19 (107) > 100 → 卖飞
    assert closed[0]["t7_price"] == 107.0
    assert closed[0]["t7_verdict"] == "卖飞"


def test_edit_holding(client):
    resp = _buy(client, qty=100)
    hid = resp.json()["id"]
    resp = client.put(f"/api/v1/holding/{hid}", json={"quantity": 200})
    assert resp.status_code == 200
    assert resp.json()["quantity"] == 200
    # 更新为超卖卖出 → 400
    resp = client.put(f"/api/v1/holding/{hid}", json={"action": "sell", "quantity": 300, "price": 10, "trade_date": "2024-06-10"})
    assert resp.status_code == 400


def test_delete_holding(client):
    resp = _buy(client, qty=100)
    hid = resp.json()["id"]
    assert client.delete(f"/api/v1/holding/{hid}").status_code == 200
    assert client.delete(f"/api/v1/holding/{hid}").status_code == 404
