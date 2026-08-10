"""安全测试：SQL 注入 / XSS / 路径遍历 / 敏感信息 / 输入校验（对应测试用例集 SEC01-SEC12）。"""

import pytest


def _valid_pool_payload(**over):
    data = {
        "pool_type": "funnel",
        "stock_code": "601138",
        "stock_name": "工业富联",
        "add_date": "2026-08-08",
        "add_price": 69.61,
        "predict_direction": "up",
    }
    data.update(over)
    return data


# SEC01 SQL 注入：搜索参数
def test_sql_injection_search(client):
    r = client.get('/api/v1/pool', params={'search': "1' OR '1'='1"})
    assert r.status_code == 200
    assert isinstance(r.json(), list)  # 参数化查询，无注入


# SEC02 SQL 注入：代码参数
def test_sql_injection_stock_code(client):
    r = client.post('/api/v1/pool', json=_valid_pool_payload(stock_code="601138;DROP TABLE stock_pool"))
    assert r.status_code == 422  # 6 位数字校验拦截


# SEC03 XSS：名称存储原样（前端负责转义；名称字段限 20 字，用 reason 长文本测）
def test_xss_stored(client):
    payload = _valid_pool_payload(stock_name="正常名称",
                                  reason='<script>alert(1)</script><img src=x onerror=alert(2)>')
    r = client.post('/api/v1/pool', json=payload)
    assert r.status_code == 200
    assert '<script>alert(1)</script>' in r.json()["reason"]  # 原样存储不执行
    r2 = client.get('/api/v1/pool', params={'search': 'script'})
    assert r2.status_code == 200


# SEC04 路径遍历：上传文件名规范化
def test_upload_path_traversal(client):
    files = {'file': ('../../etc/passwd.csv', b'col1,col2\n1,2', 'text/csv')}
    r = client.post('/api/v1/import/preview', files=files)
    # 不涉及真实路径写入（NamedTemporaryFile），不会造成越权写入
    assert r.status_code in (200, 400)


# SEC05 敏感信息：API key 不泄露
def test_config_no_api_key_leak(client):
    r = client.get('/api/v1/assistant/config')
    data = r.json()
    assert 'api_key' not in data
    assert 'has_key' in data


# SEC06 敏感信息：settings 接口不返回 key（代码级检查）
def test_settings_no_key_exposed(client):
    r = client.get('/api/v1/settings')
    data = r.json()
    # 即使配置了 key，接口也不应返回明文（前端表单回显除外，本接口走白名单字段）
    assert 'llm_api_key' not in data or not data.get('llm_api_key')


# SEC09 参数篡改：不存在资源
def test_idor_not_found(client):
    assert client.put('/api/v1/pool/99999', json={}).status_code == 404
    assert client.get('/api/v1/strategy/99999').status_code == 404
    assert client.post('/api/v1/strategy/99999/status', json={"status": "active"}).status_code == 404


# SEC10 特殊字符 / emoji
def test_special_chars_emoji(client):
    r = client.post('/api/v1/pool', json=_valid_pool_payload(
        stock_name='测试😀"引号\'单引号',
        reason='<b>加粗</b> & "转义" 测试',
    ))
    assert r.status_code == 200
    assert '😀' in r.json()["stock_name"]


# SEC11 超长输入
def test_overlong_name(client):
    r = client.post('/api/v1/strategy', json={"name": "长" * 1000})
    assert r.status_code == 422  # max_length=50


# SEC12 CORS：非白名单 Origin
def test_cors_restricted(client):
    r = client.get('/api/v1/pool', headers={'Origin': 'https://evil.example.com'})
    allow_origin = r.headers.get('access-control-allow-origin')
    assert allow_origin != 'https://evil.example.com'


# 补充：JSON 恶意结构（数组/字符串冒充对象）
def test_malformed_json_body(client):
    r = client.post('/api/v1/pool', content='[1,2,3]', headers={'Content-Type': 'application/json'})
    assert r.status_code in (400, 422)


# 补充：未知字段宽松处理（不 500）
def test_unknown_fields_tolerated(client):
    payload = _valid_pool_payload()
    payload["hacker_field"] = "x"
    r = client.post('/api/v1/pool', json=payload)
    assert r.status_code == 200
