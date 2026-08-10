import pytest
from app.models.price_track import PriceTrack


def _add_pool(client, code, name, pool_type, add_date, add_price, direction, tags=None):
    data = {
        "pool_type": pool_type, "stock_code": code, "stock_name": name,
        "add_date": add_date, "add_price": add_price,
        "predict_direction": direction, "tags": tags,
    }
    return client.post("/api/v1/pool", json=data)


def _add_holding(client, code, name, action, date, price, qty=100, fee=0):
    return client.post("/api/v1/holding", json={
        "stock_code": code, "stock_name": name, "action": action,
        "trade_date": date, "price": price, "quantity": qty, "fee": fee,
    })


def _seed_price(client, code, dates, prices):
    for d, p in zip(dates, prices):
        client.post("/api/v1/sync/batch", json={"price_records": [{"stock_code": code, "trade_date": d, "close_price": p}]})


def test_dashboard_stats_empty(client):
    stats = client.get("/api/v1/dashboard/stats").json()
    assert stats["total_assets"] == 0
    assert stats["today_pnl"] == 0
    assert stats["cumulative_win_rate"] == 0
    assert stats["tracking_count"] == 0


def test_dashboard_stats_tracking_count(client):
    _add_pool(client, "600519", "贵州茅台", "leader", "2024-06-01", 100.0, "up")
    _add_pool(client, "600036", "招商银行", "funnel", "2024-06-01", 50.0, "up")
    resp = client.post("/api/v1/pool/1/close")
    assert resp.status_code == 200
    stats = client.get("/api/v1/dashboard/stats").json()
    assert stats["tracking_count"] == 1


def test_dashboard_win_rate(client):
    _add_pool(client, "600519", "贵州茅台", "leader", "2024-06-01", 100.0, "up")
    _add_pool(client, "600036", "招商银行", "funnel", "2024-06-01", 100.0, "up")
    _seed_price(client, "600519", ["2024-06-03"], [110.0])   # +10% hit
    _seed_price(client, "600036", ["2024-06-03"], [90.0])    # -10% miss
    stats = client.get("/api/v1/dashboard/stats").json()
    assert stats["cumulative_win_rate"] == 50.0


def test_today_pnl(client):
    """今日盈亏 = (最新收盘 - 上一交易日收盘) × 净持仓。"""
    _add_holding(client, "600519", "贵州茅台", "buy", "2024-06-01", 100.0, qty=100)
    _seed_price(client, "600519", ["2024-06-10", "2024-06-11"], [110.0, 115.0])
    stats = client.get("/api/v1/dashboard/stats").json()
    assert stats["total_assets"] == 11500.0
    assert stats["today_pnl"] == 500.0  # (115-110)*100


def test_today_pnl_no_prev_data(client):
    _add_holding(client, "600519", "贵州茅台", "buy", "2024-06-01", 100.0, qty=100)
    _seed_price(client, "600519", ["2024-06-10"], [110.0])
    stats = client.get("/api/v1/dashboard/stats").json()
    assert stats["total_assets"] == 11000.0
    assert stats["today_pnl"] == 0  # 无上一交易日数据


def test_strategy_winrate(client):
    _add_pool(client, "600519", "贵州茅台", "leader", "2024-06-01", 100.0, "up")
    _add_pool(client, "600036", "招商银行", "funnel", "2024-06-01", 100.0, "up")
    _add_pool(client, "600000", "浦发银行", "watch", "2024-06-01", 100.0, "up")
    _seed_price(client, "600519", ["2024-06-03"], [110.0])
    _seed_price(client, "600036", ["2024-06-03"], [90.0])
    data = client.get("/api/v1/dashboard/strategy-winrate").json()
    by_type = {d["pool_type"]: d for d in data}
    assert by_type["leader"]["t1_rate"] == 100.0
    assert by_type["funnel"]["t1_rate"] == 0.0
    assert by_type["watch"]["t1_rate"] == 0.0  # 无价格数据 total=0 → 0


def test_sector_heatmap(client):
    _add_pool(client, "600519", "贵州茅台", "leader", "2024-06-01", 100.0, "up", tags="白酒,消费")
    _add_pool(client, "600036", "招商银行", "funnel", "2024-06-01", 100.0, "up", tags="银行,金融")
    _seed_price(client, "600519", ["2024-06-03", "2024-06-04", "2024-06-05", "2024-06-06", "2024-06-07", "2024-06-10", "2024-06-11"],
                [101, 102, 103, 104, 105, 106, 110.0])  # T+7 收盘 110 → +10%
    _seed_price(client, "600036", ["2024-06-03", "2024-06-04", "2024-06-05", "2024-06-06", "2024-06-07", "2024-06-10", "2024-06-11"],
                [99, 98, 97, 96, 95, 94, 90.0])  # T+7 收盘 90 → -10%
    data = client.get("/api/v1/dashboard/sector-heatmap").json()
    sectors = {d["sector"]: d for d in data}
    assert sectors["白酒"]["avg_return"] == 10.0
    assert sectors["银行"]["avg_return"] == -10.0
    # 按收益降序
    assert data[0]["avg_return"] >= data[-1]["avg_return"]


def test_monthly_trend(client):
    _add_holding(client, "600519", "贵州茅台", "buy", "2024-05-20", 100.0, qty=100)
    _add_holding(client, "600519", "贵州茅台", "sell", "2024-06-15", 120.0, qty=100)
    data = client.get("/api/v1/dashboard/monthly-trend").json()
    months = {d["month"]: d for d in data}
    assert months["2024-06"]["pnl"] == 2000.0
    assert "2024-05" not in months  # 5月无卖出


def test_top_bottom(client):
    days = ["2024-06-03", "2024-06-04", "2024-06-05", "2024-06-06", "2024-06-07", "2024-06-10", "2024-06-11"]
    for i, code in enumerate(["600519", "600036", "600000", "601318", "600030"], start=1):
        _add_pool(client, code, f"股票{i}", "leader", "2024-06-01", 100.0, "up")
        # 每日涨幅 i%，T+7 累计收益约 +7i%（近似线性）
        prices = [100.0 + (d + 1) * i for d in range(7)]
        _seed_price(client, code, days, prices)
    data = client.get("/api/v1/dashboard/top-bottom").json()
    assert len(data["top"]) == 5
    assert len(data["bottom"]) == 5
    # top 降序：第一名收益最高
    assert data["top"][0]["return_rate"] >= data["top"][-1]["return_rate"]
    # bottom 升序：第一名收益最低
    assert data["bottom"][0]["return_rate"] <= data["bottom"][-1]["return_rate"]
    # 最差（i=1）在 bottom 第一位
    assert data["bottom"][0]["stock_code"] == "600519"


def test_signal_analysis(client):
    days = ["2024-06-03", "2024-06-04", "2024-06-05", "2024-06-06", "2024-06-07", "2024-06-10", "2024-06-11"]
    _add_pool(client, "600519", "贵州茅台", "leader", "2024-06-01", 100.0, "up", tags="趋势,资金")
    _add_pool(client, "600036", "招商银行", "funnel", "2024-06-01", 100.0, "up", tags="趋势,板块")
    _add_pool(client, "600000", "浦发银行", "watch", "2024-06-01", 100.0, "up", tags="题材")
    _seed_price(client, "600519", days, [101, 102, 103, 104, 105, 106, 110.0])  # T+7 +10% hit
    _seed_price(client, "600036", days, [99, 98, 97, 96, 95, 94, 90.0])          # T+7 -10% miss
    _seed_price(client, "600000", days, [101, 102, 103, 104, 105, 106, 120.0])  # T+7 +20% hit
    data = client.get("/api/v1/dashboard/signal-analysis").json()
    # 趋势：600519 hit + 600036 miss → 50%
    assert data["trend"] == 50.0
    # 资金：仅 600519 → 100%
    assert data["capital"] == 100.0
    # 题材：仅 600000 → 100%
    assert data["theme"] == 100.0
