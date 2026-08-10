"""同花顺交割单解析器：支持 .xlsx / .csv / .txt，列名模糊匹配，输出统一记录。

统一记录格式：
{
    "trade_date": "2026-08-06",   # 成交日期
    "stock_code": "601138",       # 6 位证券代码
    "stock_name": "工业富联",
    "action": "buy" / "sell",
    "price": 69.61,               # 成交价格
    "quantity": 100,              # 成交数量
    "fee": 5.5,                   # 手续费合计（佣金+印花税+过户费）
    "amount": 6961.0,             # 成交金额
    "source_row": 2,              # 原始行号（用于预览定位）
}
"""

import csv
import io
import os
import re
from datetime import datetime


class ParseError(Exception):
    pass


# ==================== 列名映射（模糊匹配） ====================
COLUMN_RULES = [
    ("trade_date", ["成交日期", "交易日期", "日期", "成交时间"]),
    ("stock_code", ["证券代码", "股票代码", "证券代码/名称"]),
    ("stock_name", ["证券名称", "股票名称", "证券简称"]),
    ("action", ["买卖标志", "买卖方向", "操作", "方向"]),
    ("price", ["成交价格", "成交均价", "价格"]),
    ("quantity", ["成交数量", "成交股数", "数量"]),
    ("amount", ["成交金额", "发生金额"]),
    ("fee", ["手续费", "佣金", "费用"]),
]


def _match_column(header: str) -> str | None:
    """按关键词模糊匹配列。"""
    for key, keywords in COLUMN_RULES:
        for kw in keywords:
            if kw in header:
                return key
    return None


def _normalize_date(raw) -> str:
    """日期归一化为 YYYY-MM-DD。支持 2026-08-06 / 20260806 / 2026/08/06。"""
    s = str(raw).strip()
    s = s.replace("/", "-").replace(".", "-")
    m = re.search(r"(\d{4})-(\d{1,2})-(\d{1,2})", s)
    if m:
        y, mo, d = int(m.group(1)), int(m.group(2)), int(m.group(3))
        return f"{y:04d}-{mo:02d}-{d:02d}"
    m = re.search(r"(\d{8})", s)
    if m:
        d8 = m.group(1)
        return f"{d8[:4]}-{d8[4:6]}-{d8[6:8]}"
    raise ParseError(f"无法解析日期: {raw}")


def _normalize_action(raw) -> str:
    s = str(raw).strip().upper()
    if s in ("买", "买入", "B", "BUY", "证券买入", "1"):
        return "buy"
    if s in ("卖", "卖出", "S", "SELL", "证券卖出", "2"):
        return "sell"
    raise ParseError(f"无法解析买卖方向: {raw}")


def _to_float(raw) -> float:
    s = str(raw).strip().replace(",", "").replace("¥", "").replace("￥", "")
    if s in ("", "-", "--"):
        return 0.0
    return float(s)


def _to_int(raw) -> int:
    return int(round(_to_float(raw)))


def _parse_table(headers: list[str], rows: list[list]) -> list[dict]:
    """表头 + 数据行 → 统一记录。"""
    col_map = {}
    for i, h in enumerate(headers):
        key = _match_column(str(h).strip())
        if key and key not in col_map:
            col_map[key] = i

    required = {"trade_date", "stock_code", "stock_name", "action", "price", "quantity"}
    missing = required - set(col_map.keys())
    if missing:
        raise ParseError(f"缺少必要列: {', '.join(sorted(missing))}（表头: {headers}）")

    records = []
    for row_idx, row in enumerate(rows, start=2):
        if not row or all(str(c).strip() == "" for c in row):
            continue
        try:
            raw_code = str(row[col_map["stock_code"]]).strip()
            code = re.sub(r"\D", "", raw_code)[-6:].zfill(6)
            rec = {
                "trade_date": _normalize_date(row[col_map["trade_date"]]),
                "stock_code": code,
                "stock_name": str(row[col_map["stock_name"]]).strip(),
                "action": _normalize_action(row[col_map["action"]]),
                "price": _to_float(row[col_map["price"]]),
                "quantity": _to_int(row[col_map["quantity"]]),
                "fee": _to_float(row[col_map["fee"]]) if "fee" in col_map else 0.0,
                "amount": _to_float(row[col_map["amount"]]) if "amount" in col_map else 0.0,
                "source_row": row_idx,
            }
            if rec["price"] <= 0 or rec["quantity"] <= 0:
                continue
            records.append(rec)
        except (ParseError, ValueError, IndexError):
            continue  # 坏行跳过（单行解析失败不阻塞整体）
    return records


def parse_xlsx(path: str) -> list[dict]:
    from openpyxl import load_workbook
    wb = load_workbook(path, read_only=True, data_only=True)
    ws = wb.active
    all_rows = list(ws.iter_rows(values_only=True))
    wb.close()
    if not all_rows:
        return []
    # 跳过空行，找第一个非空行作为表头
    header_idx = next((i for i, r in enumerate(all_rows) if any(str(c).strip() for c in r)), 0)
    headers = [str(c).strip() for c in all_rows[header_idx]]
    rows = all_rows[header_idx + 1:]
    return _parse_table(headers, rows)


def parse_csv(path: str) -> list[dict]:
    raw = open(path, "rb").read()
    for enc in ("utf-8-sig", "gbk", "utf-8"):
        try:
            text = raw.decode(enc)
            break
        except UnicodeDecodeError:
            continue
    else:
        raise ParseError(f"无法识别文件编码: {path}")
    reader = csv.reader(io.StringIO(text))
    rows = list(reader)
    return _parse_table(rows[0], rows[1:])


def parse_txt(path: str) -> list[dict]:
    """同花顺文本交割单：制表符或多空格分隔。"""
    raw = open(path, "rb").read()
    for enc in ("utf-8-sig", "gbk", "utf-8"):
        try:
            text = raw.decode(enc)
            break
        except UnicodeDecodeError:
            continue
    else:
        raise ParseError(f"无法识别文件编码: {path}")
    rows = []
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        row = re.split(r"\t+|\s{2,}", line)
        rows.append(row)
    if not rows:
        return []
    return _parse_table(rows[0], rows[1:])


def parse_statement(path: str) -> list[dict]:
    """按扩展名分发解析。"""
    ext = os.path.splitext(path)[1].lower()
    if ext == ".xlsx":
        return parse_xlsx(path)
    if ext == ".csv":
        return parse_csv(path)
    if ext == ".txt":
        return parse_txt(path)
    raise ParseError(f"不支持的文件类型: {ext}（支持 .xlsx/.csv/.txt）")
