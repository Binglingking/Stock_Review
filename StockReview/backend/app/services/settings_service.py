import json
import os
import sqlite3
import tempfile
from pathlib import Path

from sqlalchemy.orm import Session

# 项目根目录（backend/）
BASE_DIR = Path(__file__).resolve().parent.parent.parent
DATA_DIR = BASE_DIR / "data"
DATA_DIR.mkdir(parents=True, exist_ok=True)

SETTINGS_FILE = DATA_DIR / "settings.json"

DEFAULT_SETTINGS = {
    "fee_rate": 0.0003,
    "sync_hour": 15,
    "sync_minute": 30,
    # AI 助手 LLM 配置（OpenAI 兼容接口；留空 = 关键词引擎降级模式）
    "llm_provider": "",
    "llm_base_url": "",
    "llm_api_key": "",
    "llm_model": "",
}


class SettingsServiceError(Exception):
    """设置/备份恢复业务错误。"""


def _read_settings() -> dict:
    if SETTINGS_FILE.exists():
        try:
            data = json.loads(SETTINGS_FILE.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                return {**DEFAULT_SETTINGS, **data}
        except (json.JSONDecodeError, OSError):
            pass
    return dict(DEFAULT_SETTINGS)


def _write_settings(data: dict):
    merged = {**DEFAULT_SETTINGS, **data}
    SETTINGS_FILE.write_text(json.dumps(merged, ensure_ascii=False, indent=2), encoding="utf-8")
    return merged


def get_settings(db: Session) -> dict:
    """返回设置；llm_api_key 脱敏（不回显明文，仅 has_key 标记）。"""
    data = _read_settings()
    if data.get("llm_api_key"):
        data["llm_api_key"] = "***"
    return data


def update_settings(db: Session, data: dict) -> dict:
    current = _read_settings()
    if "fee_rate" in data:
        fee = float(data["fee_rate"])
        if not (0 <= fee <= 0.01):
            raise SettingsServiceError("费率必须在 0 到 0.01 之间")
        current["fee_rate"] = round(fee, 6)
    if "sync_hour" in data:
        h = int(data["sync_hour"])
        if not (0 <= h <= 23):
            raise SettingsServiceError("同步小时必须在 0-23")
        current["sync_hour"] = h
    if "sync_minute" in data:
        m = int(data["sync_minute"])
        if not (0 <= m <= 59):
            raise SettingsServiceError("同步分钟必须在 0-59")
        current["sync_minute"] = m
    for key in ("llm_provider", "llm_base_url", "llm_api_key", "llm_model"):
        if key in data:
            current[key] = str(data[key]).strip()
    return _write_settings(current)


def _get_db_file_path(db: Session) -> str:
    """从 SQLAlchemy engine 解析 SQLite 文件路径。"""
    url = str(db.get_bind().url)
    # sqlite:///./data/stockreview.db 或 sqlite:////abs/path
    prefix = "sqlite:///"
    if url.startswith(prefix):
        rel = url[len(prefix):]
        # 相对路径以 backend 为基准
        if not os.path.isabs(rel):
            return str((BASE_DIR / rel).resolve())
        return rel
    raise SettingsServiceError("当前数据库不是 SQLite，无法备份")


def export_backup(db: Session) -> str:
    """导出数据库快照到临时文件，返回文件路径。"""
    src_path = _get_db_file_path(db)
    if not os.path.exists(src_path):
        raise SettingsServiceError("数据库文件不存在，无法备份")

    fd, tmp_path = tempfile.mkstemp(suffix=".db", prefix="stockreview_backup_")
    os.close(fd)
    src = dst = None
    try:
        src = sqlite3.connect(src_path)
        dst = sqlite3.connect(tmp_path)
        src.backup(dst)
    except Exception as e:
        try:
            os.remove(tmp_path)
        except OSError:
            pass
        raise SettingsServiceError(f"备份失败: {e}")
    finally:
        if dst is not None:
            dst.close()
        if src is not None:
            src.close()
    return tmp_path


def import_restore(db: Session, upload_path: str) -> dict:
    """从上传的 SQLite 文件恢复数据。

    采用"清空 4 张业务表后逐表复制"的方式，避免覆盖正在使用的数据库文件。
    所有 sqlite3 连接必须显式关闭，否则 Windows 下文件句柄无法释放。
    """
    if not os.path.exists(upload_path):
        raise SettingsServiceError("上传文件不存在")

    # 第一遍：校验备份文件有效性（读取业务表列表）
    src = None
    try:
        src = sqlite3.connect(upload_path)
        cursor = src.cursor()
        tables = [r[0] for r in cursor.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name IN "
            "('stock_pool','price_track','holding','review_note')"
        ).fetchall()]
        if not tables:
            raise SettingsServiceError("上传文件不是有效的 StockReview 备份（缺少业务表）")
    except sqlite3.Error as e:
        raise SettingsServiceError(f"读取备份文件失败: {e}")
    finally:
        if src is not None:
            src.close()

    # 第二遍：清空现有表并逐表复制
    counts = {}
    src = None
    try:
        src = sqlite3.connect(upload_path)
        conn = db.connection()
        for table in ("stock_pool", "price_track", "holding", "review_note"):
            conn.exec_driver_sql(f'DELETE FROM "{table}"')
            rows = src.execute(f'SELECT * FROM "{table}"').fetchall()
            if rows:
                cols = [desc[0] for desc in src.execute(f'SELECT * FROM "{table}"').description]
                placeholders = ", ".join(["?"] * len(cols))
                col_names = ", ".join(f'"{c}"' for c in cols)
                conn.exec_driver_sql(
                    f'INSERT INTO "{table}" ({col_names}) VALUES ({placeholders})',
                    [tuple(r) for r in rows],
                )
            counts[table] = len(rows)
        db.commit()
    except Exception as e:
        db.rollback()
        raise SettingsServiceError(f"恢复失败: {e}")
    finally:
        if src is not None:
            src.close()

    return counts
