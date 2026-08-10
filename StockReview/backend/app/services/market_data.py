"""东财行情数据通道（curl 子进程封装）。

背景：Python urllib/requests 的 TLS 指纹被东财 WAF 拒绝（RemoteDisconnected），
而 curl.exe 可正常访问（已验证）。统一走 curl 子进程 + 重试 + 冷却 + 缓存。

接口：
- clist 全市场快照：https://push2.eastmoney.com/api/qt/clist/get
  fields: f2现价 f3涨跌幅 f5成交量 f6成交额 f8换手率 f12代码 f14名称 f20总市值 f21流通市值 f62主力净流入 f184主力净占比
- 返回统一记录：[{code, name, price, change_pct, amount, turnover, mcap, main_flow, main_flow_pct}]
"""

import json
import subprocess
import time

EM_CLIST = "https://push2.eastmoney.com/api/qt/clist/get"
_UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
EM_FIELDS = "f2,f3,f5,f6,f8,f12,f14,f20,f21,f62,f184"

# 冷却：东财高频请求会被断开，记录上次请求时间，强制间隔
_LAST_CALL = 0.0
_MIN_INTERVAL = 2.0  # 秒


class MarketDataError(Exception):
    pass


def _curl_get(url: str, timeout: int = 15) -> bytes:
    """curl 子进程 GET，失败抛 MarketDataError。"""
    try:
        p = subprocess.run(
            ["curl", "-s", "-m", str(timeout), "-A", _UA, url],
            capture_output=True, timeout=timeout + 10,
        )
    except (OSError, subprocess.TimeoutExpired) as e:
        raise MarketDataError(f"curl 调用失败: {e}")
    if p.returncode != 0 or not p.stdout:
        raise MarketDataError(f"东财请求失败（rc={p.returncode}），可能被限流，请稍后再试")
    return p.stdout


def _get_json(url: str, retries: int = 2) -> dict:
    global _LAST_CALL
    wait = _MIN_INTERVAL - (time.time() - _LAST_CALL)
    if wait > 0:
        time.sleep(wait)
    last_err = None
    for attempt in range(retries + 1):
        try:
            _LAST_CALL = time.time()
            raw = _curl_get(url)
            return json.loads(raw.decode("utf-8"))
        except (json.JSONDecodeError, MarketDataError) as e:
            last_err = e
            time.sleep(2 * (attempt + 1))
    raise MarketDataError(f"东财数据拉取失败: {last_err}")


# ==================== 全市场快照（分页） ====================
# 沪深主板：m:0+t:6(深主板) + m:1+t:2(沪主板)
FS_MAINBOARD = "m:0+t:6,m:1+t:2"

_cache = {"ts": 0.0, "data": None}
_CACHE_TTL = 600  # 10 分钟


def fetch_market_snapshot(force: bool = False) -> list[dict]:
    """沪深主板全市场快照（分页拉取），带主力净流入。10 分钟缓存。"""
    global _cache
    if not force and _cache["data"] is not None and (time.time() - _cache["ts"]) < _CACHE_TTL:
        return _cache["data"]

    all_items = []
    page, page_size = 1, 100
    total = None
    while True:
        url = (f"{EM_CLIST}?pn={page}&pz={page_size}&po=1&np=1&fltt=2&invt=2"
               f"&fid=f3&fs={FS_MAINBOARD}&fields={EM_FIELDS}")
        data = _get_json(url)
        diff = data.get("data", {}).get("diff") or []
        if total is None:
            total = data.get("data", {}).get("total") or 0
        all_items.extend(diff)
        if len(all_items) >= total or len(diff) < page_size:
            break
        page += 1
        time.sleep(_MIN_INTERVAL)

    records = []
    for item in all_items:
        try:
            code = str(item.get("f12", "")).zfill(6)
            if not (code.startswith("60") or code.startswith("00")):
                continue
            records.append({
                "code": code,
                "name": item.get("f14", ""),
                "price": item.get("f2") or 0,
                "change_pct": item.get("f3") or 0,
                "amount": item.get("f6") or 0,            # 元
                "turnover": item.get("f8") or 0,          # %
                "mcap": item.get("f21") or 0,             # 流通市值 元
                "main_flow": item.get("f62") or 0,        # 主力净流入 元
                "main_flow_pct": item.get("f184") or 0,   # 主力净占比 %
            })
        except (TypeError, ValueError):
            continue
    _cache = {"ts": time.time(), "data": records}
    return records
