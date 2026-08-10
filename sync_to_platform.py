"""
StockReview 数据同步脚本
从 D:\\mimocode\\data\\daily\\ 读取JSON数据，批量灌入本地 StockReview 平台
用法: python D:\\mimocode\\sync_to_platform.py [--date 20260629] [--dry-run]
"""
import json
import os
import sys
import urllib.request
import urllib.error
import glob
import shutil
from datetime import datetime

API_BASE = "http://localhost:8000/api/v1"
DATA_DIR = r"D:\mimocode\data\daily"
DONE_DIR = os.path.join(DATA_DIR, "done")
LOG_FILE = os.path.join(DATA_DIR, "sync.log")


def log(msg):
    ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    line = f"[{ts}] {msg}"
    print(line)
    with open(LOG_FILE, "a", encoding="utf-8") as f:
        f.write(line + "\n")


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


def check_server():
    """检查 StockReview 服务是否在运行"""
    try:
        req = urllib.request.Request(f"{API_BASE}/dashboard/stats")
        with urllib.request.urlopen(req, timeout=5) as resp:
            if resp.status == 200:
                return True
    except Exception:
        pass
    return False


def load_json(filepath):
    """安全加载JSON文件"""
    try:
        with open(filepath, "r", encoding="utf-8") as f:
            return json.load(f)
    except (json.JSONDecodeError, IOError) as e:
        log(f"  读取失败 {filepath}: {e}")
        return None


def sync_batch(pool_records, holding_records, price_records, dry_run=False):
    """通过 batch 接口一次性推送所有数据"""
    total = len(pool_records) + len(holding_records) + len(price_records)
    if total == 0:
        log("  无数据需要同步")
        return True

    payload = {}
    if pool_records:
        payload["pool_records"] = pool_records
    if holding_records:
        payload["holding_records"] = holding_records
    if price_records:
        payload["price_records"] = price_records

    if dry_run:
        log(f"  [DRY-RUN] 将推送: pool={len(pool_records)}, holding={len(holding_records)}, price={len(price_records)}")
        return True

    result = api_post("/sync/batch", payload)
    if result is None:
        log("  batch 接口调用失败")
        return False

    log(f"  pool: 导入{result.get('pool_imported', 0)}条" +
        (f", 错误{result['pool_errors']}" if result.get("pool_errors") else ""))
    log(f"  holding: 导入{result.get('holding_imported', 0)}条" +
        (f", 错误{result['holding_errors']}" if result.get("holding_errors") else ""))
    log(f"  price: 导入{result.get('price_imported', 0)}条" +
        (f", 错误{result['price_errors']}" if result.get("price_errors") else ""))
    return True


def process_file(filepath, dry_run=False):
    """处理单个JSON文件"""
    basename = os.path.basename(filepath)
    data = load_json(filepath)
    if data is None:
        return False

    pool_records = []
    holding_records = []
    price_records = []

    # 根据文件名类型判断数据类别
    if basename.startswith("pool_"):
        # 股票池: 可以是单条 dict 或 list
        if isinstance(data, list):
            pool_records = data
        elif isinstance(data, dict):
            pool_records = [data]
        else:
            log(f"  pool文件格式错误: {basename}")
            return False

    elif basename.startswith("holding_"):
        if isinstance(data, list):
            holding_records = data
        elif isinstance(data, dict):
            holding_records = [data]
        else:
            log(f"  holding文件格式错误: {basename}")
            return False

    elif basename.startswith("price_"):
        if isinstance(data, list):
            price_records = data
        elif isinstance(data, dict):
            price_records = [data]
        else:
            log(f"  price文件格式错误: {basename}")
            return False

    elif basename.startswith("batch_"):
        # 批量文件: 包含多种数据
        pool_records = data.get("pool_records", [])
        holding_records = data.get("holding_records", [])
        price_records = data.get("price_records", [])
    else:
        log(f"  无法识别的文件类型: {basename} (需以 pool_/holding_/price_/batch_ 开头)")
        return False

    log(f"  {basename}: pool={len(pool_records)}, holding={len(holding_records)}, price={len(price_records)}")
    return sync_batch(pool_records, holding_records, price_records, dry_run)


def main():
    # 解析参数
    target_date = None
    dry_run = False
    for i, arg in enumerate(sys.argv):
        if arg == "--date" and i + 1 < len(sys.argv):
            target_date = sys.argv[i + 1]
        elif arg == "--dry-run":
            dry_run = True

    log("=" * 50)
    log("StockReview 数据同步开始")
    if dry_run:
        log("模式: DRY-RUN (不实际写入)")

    # 检查服务
    if not dry_run and not check_server():
        log("错误: StockReview 服务未启动 (http://localhost:3000)")
        log("请先启动后端服务，再运行本脚本")
        sys.exit(1)

    # 确保 done 目录存在
    os.makedirs(DONE_DIR, exist_ok=True)

    # 找要处理的文件
    if target_date:
        # 指定日期: 处理该日期的所有文件
        patterns = [
            os.path.join(DATA_DIR, f"pool_{target_date}.json"),
            os.path.join(DATA_DIR, f"holding_{target_date}.json"),
            os.path.join(DATA_DIR, f"price_{target_date}.json"),
            os.path.join(DATA_DIR, f"batch_{target_date}.json"),
        ]
        files = [f for f in patterns if os.path.exists(f)]
        if not files:
            log(f"未找到日期 {target_date} 的数据文件")
            sys.exit(0)
    else:
        # 默认: 处理 data/daily/ 下所有JSON
        files = sorted(glob.glob(os.path.join(DATA_DIR, "*.json")))
        if not files:
            log("data/daily/ 下无JSON文件，无需同步")
            sys.exit(0)

    log(f"找到 {len(files)} 个文件待处理")

    success = 0
    failed = 0
    for f in files:
        if process_file(f, dry_run):
            success += 1
            # 成功后归档到 done/
            if not dry_run:
                dest = os.path.join(DONE_DIR, os.path.basename(f))
                shutil.move(f, dest)
                log(f"  已归档 → done/{os.path.basename(f)}")
        else:
            failed += 1

    log(f"同步完成: 成功{success}个, 失败{failed}个")
    log("=" * 50)


if __name__ == "__main__":
    main()
