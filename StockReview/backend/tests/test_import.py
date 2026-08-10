"""对账单导入测试：解析器、预览分类、入库去重、主板过滤。"""

import csv
import os
import tempfile

import pytest
from app.services.statement_parser import parse_statement, ParseError
from app.services import import_service
from app.models.holding import Holding


def _write_csv(rows, encoding="utf-8-sig"):
    fd, path = tempfile.mkstemp(suffix=".csv")
    os.close(fd)
    with open(path, "w", newline="", encoding=encoding) as f:
        w = csv.writer(f)
        for row in rows:
            w.writerow(row)
    return path


SAMPLE_HEADER = ["成交日期", "证券代码", "证券名称", "买卖标志", "成交价格", "成交数量", "成交金额", "手续费"]
SAMPLE_ROWS = [
    ["2026-08-06", "601138", "工业富联", "买入", 69.61, 100, 6961.0, 5.50],
    ["2026-08-06", "600206", "有研新材", "买入", 51.76, 100, 5176.0, 5.00],
    ["2026-08-06", "300001", "特锐德", "买入", 10.00, 100, 1000.0, 5.00],
    ["2026-08-07", "000063", "中兴通讯", "卖出", 35.88, 300, 10764.0, 21.53],
]


def test_parse_csv_basic():
    path = _write_csv([SAMPLE_HEADER] + SAMPLE_ROWS)
    records = parse_statement(path)
    os.unlink(path)
    assert len(records) == 4
    r0 = records[0]
    assert r0["stock_code"] == "601138"
    assert r0["stock_name"] == "工业富联"
    assert r0["action"] == "buy"
    assert r0["price"] == 69.61
    assert r0["quantity"] == 100
    assert r0["trade_date"] == "2026-08-06"


def test_parse_action_variants():
    rows = [
        SAMPLE_HEADER,
        ["20260806", "601138", "工业富联", "证券买入", "69.61", "100", "6961", "5.5"],
        ["2026-08-06", "601138", "工业富联", "S", "70.0", "100", "7000", "5.5"],
    ]
    path = _write_csv(rows)
    records = parse_statement(path)
    os.unlink(path)
    assert records[0]["action"] == "buy"
    assert records[0]["trade_date"] == "2026-08-06"  # 20260806 归一化
    assert records[1]["action"] == "sell"


def test_parse_missing_column():
    path = _write_csv([["成交日期", "证券名称"], ["2026-08-06", "工业富联"]])
    with pytest.raises(ParseError):
        parse_statement(path)
    os.unlink(path)


def test_parse_gbk_encoding():
    path = _write_csv([SAMPLE_HEADER] + SAMPLE_ROWS, encoding="gbk")
    records = parse_statement(path)
    os.unlink(path)
    assert len(records) == 4


def test_parse_bad_rows_skipped():
    rows = [
        SAMPLE_HEADER,
        ["2026-08-06", "601138", "工业富联", "买入", "69.61", "100", "6961", "5.5"],
        ["坏数据", "xyz", "", "??", "abc", "", "", ""],
    ]
    path = _write_csv(rows)
    records = parse_statement(path)
    os.unlink(path)
    assert len(records) == 1


def test_preview_classifies(db):
    records = parse_statement(_write_csv([SAMPLE_HEADER] + SAMPLE_ROWS))
    preview = import_service.preview_records(db, records)
    # 601138/600206/000063 有效；300001 创业板被拒
    assert preview["total"] == 4
    assert preview["valid"] == 3
    assert preview["rejected"] == 1
    assert preview["duplicates"] == 0


def test_commit_and_dedup(db):
    records = parse_statement(_write_csv([SAMPLE_HEADER] + SAMPLE_ROWS))
    r1 = import_service.commit_records(db, records)
    assert r1["imported"] == 3
    assert r1["skipped"] == 0
    # 重复导入全部跳过
    r2 = import_service.commit_records(db, records)
    assert r2["imported"] == 0
    assert r2["skipped"] == 3
    assert db.query(Holding).count() == 3


def test_commit_skips_non_mainboard(db):
    records = parse_statement(_write_csv([SAMPLE_HEADER] + SAMPLE_ROWS))
    import_service.commit_records(db, records)
    codes = {h.stock_code for h in db.query(Holding).all()}
    assert "300001" not in codes
    assert "601138" in codes
