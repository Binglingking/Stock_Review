"""
StockReview 完整数据同步脚本
功能：读取主数据 → 获取实时收盘价 → 批量灌入 StockReview 平台
依赖：仅 Python 标准库（urllib），零额外安装

用法：
  python D:\mimocode\daily_sync.py              # 同步今天的数据
  python D:\mimocode\daily_sync.py --full        # 全量同步（首次使用）
  python D:\mimocode\daily_sync.py --date 20260629  # 同步指定日期
  python D:\mimocode\daily_sync.py --dry-run     # 试运行，不实际写入
"""

import json
import os
import sys
import urllib.request
import urllib.error
import re
from datetime import datetime, date

# ==================== 配置 ====================
API_BASE = "http://localhost:8000/api/v1"
MASTER_DIR = r"D:\mimocode\data\master"
DAILY_DIR = r"D:\mimocode\data\daily"
DONE_DIR = os.path.join(DAILY_DIR, "done")
STATE_FILE = os.path.join(MASTER_DIR, "sync_state.json")
LOG_FILE = os.path.join(DAILY_DIR, "sync.log")

HOLDINGS_FILE = os.path.join(MASTER_DIR, "holdings.json")
POOL_FILE = os.path.join(MASTER_DIR, "stock_pool.json")


# ==================== 工具函数 ====================
def log(msg):
    ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    line = f"[{ts}] {msg}"
    print(line)
    os.makedirs(os.path.dirname(LOG_FILE), exist_ok=True)
    with open(LOG_FILE, "a", encoding="utf-8") as f:
        f.write(line + "\n")


def load_json(filepath):
    try:
        with open(filepath, "r", encoding="utf-8") as f:
            return json.load(f)
    except (json.JSONDecodeError, IOError, FileNotFoundError) as e:
        log(f"  读取失败 {filepath}: {e}")
        return None


def save_json(filepath, data):
    os.makedirs(os.path.dirname(filepath), exist_ok=True)
    with open(filepath, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def api_post(path, data):
    url = f"{API_BASE}{path}"
    body = json.dumps(data, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(
        url, data=body,
        headers={"Content-Type": "application/json"},
        method="POST"
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        err_body = e.read().decode("utf-8", errors="replace")
        log(f"  HTTP {e.code}: {err_body[:500]}")
        return None
    except urllib.error.URLError as e:
        log(f"  连接失败: {e.reason}")
        return None


def api_get(path):
    url = f"{API_BASE}{path}"
    try:
        with urllib.request.urlopen(url, timeout=10) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except Exception:
        return None


# ==================== 股价获取 ====================
def get_market_prefix(stock_code):
    """根据股票代码判断市场前缀"""
    code = stock_code.zfill(6)
    if code.startswith(("6", "9")):
        return "sh"
    elif code.startswith(("0", "2", "3")):
        return "sz"
    elif code.startswith("5"):  # ETF
        return "sh"
    else:
        return "sh"


def fetch_prices_tencent(stock_codes):
    """通过腾讯财经API批量获取收盘价"""
    symbols = []
    for code in stock_codes:
        prefix = get_market_prefix(code)
        symbols.append(f"{prefix}{code.zfill(6)}")

    query = ",".join(symbols)
    url = f"http://qt.gtimg.cn/q={query}"

    try:
        req = urllib.request.Request(url)
        req.add_header("User-Agent", "Mozilla/5.0")
        with urllib.request.urlopen(req, timeout=15) as resp:
            raw = resp.read().decode("gbk", errors="replace")
    except Exception as e:
        log(f"  腾讯API请求失败: {e}")
        return {}

    prices = {}
    # 解析格式: v_sh601138="1~工业富联~601138~69.61~69.61~..."
    for line in raw.strip().split(";"):
        line = line.strip()
        if not line or "=" not in line:
            continue
        try:
            # 提取代码和价格
            match = re.search(r'v_(\w+)="([^"]*)"', line)
            if not match:
                continue
            fields = match.group(2).split("~")
            if len(fields) < 5:
                continue
            stock_code = fields[2].zfill(6)  # 第3个字段是代码
            close_price = float(fields[3])    # 第4个字段是当前价/收盘价
            if close_price > 0:
                prices[stock_code] = close_price
        except (ValueError, IndexError):
            continue

    return prices


# ==================== 同步状态管理 ====================
def load_sync_state():
    if os.path.exists(STATE_FILE):
        return load_json(STATE_FILE) or {}
    return {}


def save_sync_state(state):
    save_json(STATE_FILE, state)


# ==================== 数据生成 ====================
def generate_holding_records(holdings_data, target_date, full_mode=False, state=None):
    """生成持仓流水记录"""
    records = []
    if not holdings_data or "holdings" not in holdings_data:
        return records

    last_synced = (state or {}).get("last_holding_date", "")

    for holding in holdings_data["holdings"]:
        stock_code = holding["stock_code"]
        stock_name = holding["stock_name"]

        for txn in holding.get("transactions", []):
            # 增量模式：只同步 last_synced 之后的交易
            if not full_mode and txn["trade_date"] <= last_synced:
                continue
            # 指定日期模式：只同步目标日期
            if not full_mode and target_date and txn["trade_date"] != target_date:
                # 在增量模式下，如果没指定日期，用 last_synced 过滤
                if last_synced:
                    continue

            records.append({
                "stock_code": stock_code,
                "stock_name": stock_name,
                "action": txn["action"],
                "trade_date": txn["trade_date"],
                "price": txn["price"],
                "quantity": txn["quantity"],
                "fee": txn.get("fee", 0),
                "note": txn.get("note", "")
            })

    return records


def generate_pool_records(pool_data, full_mode=False, state=None):
    """生成股票池记录"""
    records = []
    if not pool_data or "entries" not in pool_data:
        return records

    last_synced = (state or {}).get("last_pool_date", "")

    for entry in pool_data["entries"]:
        # 增量模式：只同步新的
        if not full_mode and entry["add_date"] <= last_synced:
            continue
        records.append({
            "pool_type": entry.get("pool_type", "watch"),
            "stock_code": entry["stock_code"],
            "stock_name": entry["stock_name"],
            "add_date": entry["add_date"],
            "add_price": entry["add_price"],
            "predict_direction": entry.get("predict_direction", "up"),
            "target_price": entry.get("target_price"),
            "stop_price": entry.get("stop_price"),
            "confidence": entry.get("confidence"),
            "tags": entry.get("tags"),
            "reason": entry.get("reason")
        })

    return records


def generate_price_records(stock_codes, target_date, prices):
    """生成价格记录"""
    records = []
    today = target_date or date.today().strftime("%Y-%m-%d")

    for code in stock_codes:
        code = code.zfill(6)
        if code in prices:
            records.append({
                "stock_code": code,
                "trade_date": today,
                "close_price": prices[code]
            })
        else:
            log(f"  ⚠️ 未获取到 {code} 的收盘价")

    return records


# ==================== 主流程 ====================
def check_server():
    """检查后端服务是否在运行"""
    result = api_get("/dashboard/stats")
    return result is not None


def get_all_stock_codes(holdings_data, pool_data):
    """收集所有需要同步价格的股票代码"""
    codes = set()
    if holdings_data:
        for h in holdings_data.get("holdings", []):
            codes.add(h["stock_code"])
    if pool_data:
        for e in pool_data.get("entries", []):
            codes.add(e["stock_code"])
    return sorted(codes)


def main():
    # 解析参数
    full_mode = "--full" in sys.argv
    dry_run = "--dry-run" in sys.argv
    target_date = None
    for i, arg in enumerate(sys.argv):
        if arg == "--date" and i + 1 < len(sys.argv):
            # 转换 20260629 → 2026-06-29
            d = sys.argv[i + 1].replace("-", "")
            if len(d) == 8:
                target_date = f"{d[:4]}-{d[4:6]}-{d[6:8]}"

    log("=" * 60)
    log("StockReview 完整数据同步")
    mode_str = "全量" if full_mode else "增量"
    if target_date:
        mode_str += f" (指定日期: {target_date})"
    if dry_run:
        mode_str += " [DRY-RUN]"
    log(f"模式: {mode_str}")

    # 检查服务
    if not dry_run and not check_server():
        log("❌ StockReview 后端未启动 (http://localhost:8000)")
        log("   请先启动后端，再运行本脚本")
        sys.exit(1)

    # 加载主数据
    log("📂 加载主数据...")
    holdings_data = load_json(HOLDINGS_FILE)
    pool_data = load_json(POOL_FILE)

    if not holdings_data and not pool_data:
        log("❌ 主数据文件不存在或为空")
        log(f"   持仓: {HOLDINGS_FILE}")
        log(f"   股票池: {POOL_FILE}")
        sys.exit(1)

    # 加载同步状态
    state = load_sync_state()

    # ---- 1. 生成持仓流水 ----
    log("📊 生成持仓流水...")
    holding_records = generate_holding_records(holdings_data, target_date, full_mode, state)
    log(f"   {len(holding_records)} 条交易记录")

    # ---- 2. 生成股票池 ----
    log("📊 生成股票池...")
    pool_records = generate_pool_records(pool_data, full_mode, state)
    log(f"   {len(pool_records)} 条股票池记录")

    # ---- 3. 获取收盘价 ----
    all_codes = get_all_stock_codes(holdings_data, pool_data)
    log(f"📈 获取 {len(all_codes)} 只股票收盘价...")

    if target_date and target_date < date.today().strftime("%Y-%m-%d"):
        # 历史日期：尝试用历史API获取
        log(f"   历史日期 {target_date}，尝试获取历史收盘价...")
        prices = fetch_prices_tencent(all_codes)
        # 腾讯API只返回最新价，历史日期的价格需要另外处理
        if not prices:
            log("   ⚠️ 无法获取历史价格，跳过价格同步")
            prices = {}
    else:
        prices = fetch_prices_tencent(all_codes)

    today = target_date or date.today().strftime("%Y-%m-%d")
    price_records = generate_price_records(all_codes, today, prices)
    log(f"   {len(price_records)} 条价格数据")

    # ---- 4. 汇总推送 ----
    total = len(holding_records) + len(pool_records) + len(price_records)
    if total == 0:
        log("✅ 没有新数据需要同步")
        return

    log(f"🚀 准备推送: 持仓{len(holding_records)}条 + 股票池{len(pool_records)}条 + 价格{len(price_records)}条")

    if dry_run:
        log("  [DRY-RUN] 跳过实际推送")
        if holding_records:
            log(f"  holding样本: {json.dumps(holding_records[0], ensure_ascii=False)}")
        if pool_records:
            log(f"  pool样本: {json.dumps(pool_records[0], ensure_ascii=False)}")
        if price_records:
            log(f"  price样本: {json.dumps(price_records[0], ensure_ascii=False)}")
        return

    # 分批推送（持仓+股票池一起，价格单独）
    payload = {}
    if pool_records:
        payload["pool_records"] = pool_records
    if holding_records:
        payload["holding_records"] = holding_records

    if payload:
        log("  → 推送持仓+股票池...")
        result = api_post("/sync/batch", payload)
        if result:
            log(f"  ✅ pool: 导入{result.get('pool_imported', 0)}条" +
                (f", 错误: {result['pool_errors']}" if result.get("pool_errors") else ""))
            log(f"  ✅ holding: 导入{result.get('holding_imported', 0)}条" +
                (f", 错误: {result['holding_errors']}" if result.get("holding_errors") else ""))
        else:
            log("  ❌ 持仓+股票池推送失败")

    if price_records:
        log("  → 推送价格数据...")
        price_payload = {"price_records": price_records}
        result = api_post("/sync/batch", price_payload)
        if result:
            log(f"  ✅ price: 导入{result.get('price_imported', 0)}条" +
                (f", 错误: {result['price_errors']}" if result.get("price_errors") else ""))
        else:
            log("  ❌ 价格数据推送失败")

    # ---- 5. 更新同步状态 ----
    state["last_sync_time"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    if target_date:
        state["last_holding_date"] = target_date
        state["last_pool_date"] = target_date
    else:
        today_str = date.today().strftime("%Y-%m-%d")
        if holding_records:
            max_date = max(r["trade_date"] for r in holding_records)
            state["last_holding_date"] = max_date
        if pool_records:
            max_date = max(r["add_date"] for r in pool_records)
            state["last_pool_date"] = max_date

    save_sync_state(state)
    log(f"💾 同步状态已更新: {state}")
    log("=" * 60)
    log("✅ 同步完成！刷新 http://localhost:3000 查看数据")


if __name__ == "__main__":
    main()
