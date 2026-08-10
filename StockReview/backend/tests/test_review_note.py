"""复盘笔记 API 测试：CRUD、标签筛选、搜索、关联名称解析。"""


def _note(client, **kwargs):
    data = {
        "ref_type": "daily",
        "note_date": "2024-06-15",
        "title": "复盘笔记",
        "content": "今日复盘内容",
        "error_tags": "追高,仓位",
    }
    data.update(kwargs)
    return client.post("/api/v1/review", json=data)


def test_create_review(client):
    resp = _note(client)
    assert resp.status_code == 200
    assert resp.json()["title"] == "复盘笔记"


def test_create_review_validation(client):
    # 非法关联类型
    assert _note(client, ref_type="xxx").status_code == 422
    # 空标题
    assert _note(client, title="").status_code == 422
    # 日期格式错误
    assert _note(client, note_date="2024/06/15").status_code == 422


def test_list_and_filter(client):
    _note(client, note_date="2024-06-15", title="笔记A", error_tags="追高,仓位")
    _note(client, note_date="2024-06-16", title="笔记B", error_tags="止损,情绪")
    # 全部
    assert len(client.get("/api/v1/review").json()) == 2
    # 按标签筛选
    resp = client.get("/api/v1/review", params={"tag": "止损"})
    assert len(resp.json()) == 1
    assert resp.json()[0]["title"] == "笔记B"
    # 搜索标题
    resp = client.get("/api/v1/review", params={"search": "笔记A"})
    assert len(resp.json()) == 1
    # 搜索内容
    resp = client.get("/api/v1/review", params={"search": "今日复盘"})
    assert len(resp.json()) == 2
    # 按 ref_type
    resp = client.get("/api/v1/review", params={"ref_type": "daily"})
    assert len(resp.json()) == 2
    # 排序：日期倒序
    resp = client.get("/api/v1/review").json()
    assert resp[0]["note_date"] == "2024-06-16"


def test_tags_endpoint(client):
    _note(client, error_tags="追高,仓位")
    _note(client, error_tags="止损,情绪")
    tags = client.get("/api/v1/review/tags").json()
    assert set(tags) == {"追高", "仓位", "止损", "情绪"}


def test_ref_name_resolution(client):
    # 创建关联 pool 的笔记
    pool_resp = client.post("/api/v1/pool", json={
        "pool_type": "leader", "stock_code": "600519", "stock_name": "贵州茅台",
        "add_date": "2024-06-01", "add_price": 1500.0, "predict_direction": "up",
    })
    pool_id = pool_resp.json()["id"]
    _note(client, ref_type="pool", ref_id=pool_id, title="关联笔记")
    notes = client.get("/api/v1/review").json()
    assert notes[0]["ref_name"] == "贵州茅台(600519)"


def test_update_and_delete(client):
    resp = _note(client)
    nid = resp.json()["id"]
    resp = client.put(f"/api/v1/review/{nid}", json={"title": "修改后标题"})
    assert resp.status_code == 200
    assert resp.json()["title"] == "修改后标题"
    assert client.delete(f"/api/v1/review/{nid}").status_code == 200
    assert client.delete(f"/api/v1/review/{nid}").status_code == 404
    assert client.get(f"/api/v1/review/{nid}").status_code == 404
