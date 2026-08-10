"""StockReview 端到端 API 验证脚本（对运行中的后端执行完整业务流程）。"""
import httpx
import json
import sys

BASE = "http://127.0.0.1:8000/api/v1"
passed, failed = [], []


def check(name, cond, detail=""):
    if cond:
        passed.append(name)
        print(f"  [PASS] {name}")
    else:
        failed.append(name)
        print(f"  [FAIL] {name} -> {detail}")


client = httpx.Client(timeout=60)

print("== 1. 健康检查 ==")
r = client.get("http://127.0.0.1:8000/health")
check("health", r.status_code == 200 and r.json()["status"] == "ok", r.text)

print("== 2. 参数校验 ==")
r = client.post(f"{BASE}/holding", json={
    "stock_code": "300750", "stock_name": "宁德时代", "action": "buy",
    "trade_date": "2024-06-01", "price": 100, "quantity": 100,
})
check("非主板代码被拒(422)", r.status_code == 422, r.text)

r = client.post(f"{BASE}/holding", json={
    "stock_code": "600519", "stock_name": "贵州茅台", "action": "sell",
    "trade_date": "2024-06-20", "price": 1500, "quantity": 999999,
})
check("超卖被拒(400)", r.status_code == 400 and "超持仓" in r.json().get("detail", ""), r.text)

r = client.post(f"{BASE}/pool", json={
    "pool_type": "leader", "stock_code": "688981", "stock_name": "中芯国际",
    "add_date": "2024-06-01", "add_price": 50, "predict_direction": "up",
})
check("科创板代码被拒(422)", r.status_code == 422, r.text)

r = client.post(f"{BASE}/pool", json={
    "pool_type": "leader", "stock_code": "600519", "stock_name": "贵州茅台",
    "add_date": "2024-06-01", "add_price": 0, "predict_direction": "up",
})
check("入选价=0被拒(422)", r.status_code == 422, r.text)

r = client.post(f"{BASE}/review", json={
    "ref_type": "daily", "note_date": "2024-06-15", "title": "",
})
check("空标题被拒(422)", r.status_code == 422, r.text)

print("== 3. 股票池 CRUD + T+N ==")
r = client.post(f"{BASE}/pool", json={
    "pool_type": "watch", "stock_code": "601318", "stock_name": "中国平安",
    "add_date": "2024-06-01", "add_price": 45.0, "predict_direction": "up",
    "tags": "趋势,资金", "confidence": 4, "reason": "端到端验证",
})
check("创建股票池(自动回填)", r.status_code == 200, r.text)
pool_id = r.json()["id"] if r.status_code == 200 else None
if pool_id:
    detail = client.get(f"{BASE}/pool/{pool_id}").json()
    check("单条详情含T+N字段", "t1_return" in detail and "t7_hit" in detail, str(detail)[:200])
    r = client.post(f"{BASE}/pool/{pool_id}/close")
    check("关闭股票池", r.status_code == 200 and r.json()["status"] == "closed", r.text)

print("== 4. 持仓 = 移动加权 + 卖出 ==")
r = client.post(f"{BASE}/holding", json={
    "stock_code": "600036", "stock_name": "招商银行", "action": "buy",
    "trade_date": "2024-06-01", "price": 30.0, "quantity": 500, "fee": 5,
})
check("买入记录", r.status_code == 200, r.text)
r = client.post(f"{BASE}/holding", json={
    "stock_code": "600036", "stock_name": "招商银行", "action": "buy",
    "trade_date": "2024-06-05", "price": 32.0, "quantity": 500, "fee": 5,
})
check("二次买入", r.status_code == 200, r.text)
current = client.get(f"{BASE}/holding/current").json()
zh = [h for h in current if h["stock_code"] == "600036"]
if zh:
    # avg = (30*500+5 + 32*500+5)/1000 = (15000+5+16000+5)/1000 = 31010/1000 = 31.01
    check("移动加权成本=31.01", abs(zh[0]["avg_cost"] - 31.01) < 0.01, zh[0])
    check("持仓1000股", zh[0]["net_qty"] == 1000, zh[0])
    r = client.post(f"{BASE}/holding", json={
        "stock_code": "600036", "stock_name": "招商银行", "action": "sell",
        "trade_date": "2024-06-10", "price": 35.0, "quantity": 400, "fee": 5,
    })
    check("部分卖出", r.status_code == 200, r.text)
    current2 = client.get(f"{BASE}/holding/current").json()
    zh2 = [h for h in current2 if h["stock_code"] == "600036"]
    check("卖出后剩600股", zh2 and zh2[0]["net_qty"] == 600, zh2)
    summary = client.get(f"{BASE}/holding/summary").json()
    check("汇总4卡片齐全", all(k in summary for k in ["total_market_value", "total_unrealized_pnl", "total_realized_pnl", "annualized_return"]), summary)

print("== 5. 清仓跟踪 ==")
r = client.post(f"{BASE}/holding", json={
    "stock_code": "600036", "stock_name": "招商银行", "action": "sell",
    "trade_date": "2024-06-12", "price": 36.0, "quantity": 600, "fee": 5,
})
check("全部清仓", r.status_code == 200, r.text)
closed = client.get(f"{BASE}/holding/closed").json()
zhc = [c for c in closed if c["stock_code"] == "600036"]
check("清仓复盘出现", len(zhc) == 1, closed)
if zhc:
    check("清仓记录含卖飞/卖对字段", "t7_verdict" in zhc[0] and "t30_verdict" in zhc[0], zhc[0])

print("== 6. 数据看板 ==")
for name, path in [
    ("stats", "/dashboard/stats"),
    ("strategy-winrate", "/dashboard/strategy-winrate"),
    ("sector-heatmap", "/dashboard/sector-heatmap"),
    ("monthly-trend", "/dashboard/monthly-trend"),
    ("top-bottom", "/dashboard/top-bottom"),
    ("signal-analysis", "/dashboard/signal-analysis"),
]:
    r = client.get(f"{BASE}{path}")
    check(f"看板 {name}", r.status_code == 200, r.text)

print("== 7. 复盘笔记 ==")
r = client.post(f"{BASE}/review", json={
    "ref_type": "pool", "ref_id": pool_id, "note_date": "2024-06-20",
    "title": "端到端验证笔记", "content": "**重点**：移动止盈纪律", "error_tags": "追高",
})
check("创建笔记", r.status_code == 200, r.text)
notes = client.get(f"{BASE}/review", params={"tag": "追高"}).json()
check("按标签筛选", len(notes) >= 1, notes)
tags = client.get(f"{BASE}/review/tags").json()
check("标签聚合", "追高" in tags, tags)

print("== 8. K线 ==")
# 通过 batch 导入价格数据（不依赖外网，避免东财接口限流影响验证）
import datetime
base = datetime.date(2026, 5, 4)
for i in range(30):
    d = base + datetime.timedelta(days=i)
    if d.weekday() >= 5:
        continue
    client.post(f"{BASE}/sync/batch", json={"price_records": [{
        "stock_code": "601318", "trade_date": d.isoformat(), "close_price": round(45.0 + i * 0.1, 2),
    }]})
r = client.get(f"{BASE}/kline/601318")
check("K线数据(本地导入)", r.status_code == 200 and len(r.json()["prices"]) > 0, r.text[:200])
r = client.get(f"{BASE}/kline/000001")
check("K线无数据404", r.status_code == 404, r.text)

print("== 9. 设置：费率 + 备份 ==")
r = client.put(f"{BASE}/settings", json={"fee_rate": 0.0003})
check("保存费率", r.status_code == 200 and r.json()["fee_rate"] == 0.0003, r.text)
r = client.get(f"{BASE}/settings/backup")
check("导出备份", r.status_code == 200 and len(r.content) > 10000, f"len={len(r.content)}")
backup_content = r.content
r = client.post(f"{BASE}/settings/restore", files={"file": ("backup.db", backup_content, "application/octet-stream")})
check("恢复备份", r.status_code == 200 and r.json().get("ok"), r.text)
r = client.post(f"{BASE}/settings/restore", files={"file": ("bad.txt", b"x", "text/plain")})
check("非db文件被拒", r.status_code == 400, r.text)

print("== 10. 同步状态 ==")
r = client.get(f"{BASE}/sync/status")
check("同步状态", r.status_code == 200 and "active_stocks" in r.json(), r.text)

client.close()
print(f"\n========== 结果: {len(passed)} 通过, {len(failed)} 失败 ==========")
sys.exit(1 if failed else 0)
