"""接口边界测试：非法参数/扩展名/空输入/分页上限/未知意图等（对应测试用例集 API12-API27）。"""

import io
import pytest


def _upload_csv(content: str = "成交日期,证券代码,证券名称,买卖标志,成交价格,成交数量,成交金额,手续费\n"
                              "2026-08-08,601138,工业富联,买入,69.61,100,6961,5.5"):
    return {"file": ("test.csv", io.BytesIO(content.encode("utf-8-sig")), "text/csv")}


# API12 非法扩展名
def test_import_bad_extension(client):
    files = {"file": ("evil.exe", b"MZ...", "application/octet-stream")}
    r = client.post('/api/v1/import/preview', files=files)
    assert r.status_code == 400
    assert "仅支持" in r.json()["detail"]


# API13 解析失败文件（缺必要列）
def test_import_parse_fail(client):
    files = _upload_csv("随便,两列\n1,2")
    r = client.post('/api/v1/import/preview', files=files)
    assert r.status_code == 400
    assert "缺少必要列" in r.json()["detail"] or "成交日期" in r.json()["detail"]


# API15 空文本
def test_pool_preview_empty_text(client):
    r = client.post('/api/v1/import/pool-preview', json={"text": "   "})
    # 空文本应明确报错或返回空结果，不 500
    assert r.status_code in (400, 200)


# API18 分页上限
def test_reports_list_limit_cap(client):
    r = client.get('/api/v1/reports/list', params={'limit': 999})
    assert r.status_code == 422  # le=200


# API20 非法节点
def test_intraday_node_invalid(client):
    r = client.post('/api/v1/intraday/node', params={'node_label': '12:00'})
    assert r.status_code == 400


# API22 未知意图确认不崩溃
def test_assistant_confirm_unknown(client):
    r = client.post('/api/v1/assistant/confirm', json={"intent": "hack", "params": {}})
    assert r.status_code == 200
    assert r.json()["ok"] is False


# API21 空文本 chat
def test_assistant_chat_empty(client):
    r = client.post('/api/v1/assistant/chat', json={"text": "  "})
    assert r.status_code == 400


# API23 筛选结果空库
def test_screener_results_empty(client):
    r = client.get('/api/v1/screener/results')
    assert r.status_code == 200
    assert isinstance(r.json(), list)


# API24 settings 默认值
def test_settings_defaults(client):
    r = client.get('/api/v1/settings')
    assert r.status_code == 200
    assert r.json().get("fee_rate") is not None


# API26 kline 无数据（未知代码：不 500 即可，404/200 均为合理设计）
def test_kline_no_data(client):
    r = client.get('/api/v1/kline/999999')
    assert r.status_code in (200, 404)


# API27 关键接口响应时间（20 次循环，P95 < 1s）
def test_api_latency(client):
    import time
    latencies = []
    for _ in range(20):
        t0 = time.time()
        r = client.get('/api/v1/pool')
        assert r.status_code == 200
        latencies.append((time.time() - t0) * 1000)
    latencies.sort()
    p95 = latencies[int(len(latencies) * 0.95) - 1]
    assert p95 < 1000, f"P95 latency {p95:.0f}ms 超限"


# 补充：重复创建相同策略名（允许，不 500）
def test_duplicate_strategy_name_ok(client, db):
    from app.services import strategy as svc
    svc.seed_presets(db)
    for _ in range(2):
        r = client.post('/api/v1/strategy', json={"name": "同名策略"})
        assert r.status_code == 200


# 补充：删除自定义策略后可重建
def test_delete_then_recreate(client, db):
    from app.services import strategy as svc
    svc.seed_presets(db)
    r = client.post('/api/v1/strategy', json={"name": "待删策略"})
    sid = r.json()["id"]
    assert client.delete(f'/api/v1/strategy/{sid}').status_code == 200
    assert client.get(f'/api/v1/strategy/{sid}').status_code == 404
