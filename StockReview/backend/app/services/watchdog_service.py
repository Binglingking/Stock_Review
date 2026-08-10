"""inbox/ 文件夹监听：对账单拖入即自动导入（watchdog）。

- 监听目录：{backend}/data/inbox（可配置 STOCKREVIEW_INBOX）
- 支持 .xlsx/.csv/.txt，解析后自动入库（去重），文件移入 archive/
- 日志：inbox/import.log
"""

import os
import threading
from datetime import datetime
from watchdog.observers import Observer
from watchdog.events import FileSystemEventHandler

INBOX_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "data", "inbox")
ARCHIVE_DIR = os.path.join(INBOX_DIR, "archive")
LOG_FILE = os.path.join(INBOX_DIR, "import.log")

SUPPORTED_EXTS = (".xlsx", ".csv", ".txt")

_observer = None
_thread = None


def log(msg: str):
    os.makedirs(INBOX_DIR, exist_ok=True)
    ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    line = f"[{ts}] {msg}"
    print(f"[inbox] {line}")
    with open(LOG_FILE, "a", encoding="utf-8") as f:
        f.write(line + "\n")


def _import_file(path: str):
    from app.database import SessionLocal
    from app.services.import_service import commit_records, parse_file_to_records
    db = SessionLocal()
    try:
        records = parse_file_to_records(path)
        if not records:
            log(f"解析 {os.path.basename(path)}: 0 条有效记录，跳过")
            return
        result = commit_records(db, records)
        log(f"导入 {os.path.basename(path)}: {result}")
        os.makedirs(ARCHIVE_DIR, exist_ok=True)
        try:
            os.replace(path, os.path.join(ARCHIVE_DIR, os.path.basename(path)))
        except OSError:
            # 跨目录移动失败时加 .done 后缀留原目录，避免重复处理
            try:
                os.rename(path, path + ".done")
            except OSError:
                pass
    except Exception as e:
        log(f"导入失败 {os.path.basename(path)}: {e}")
    finally:
        db.close()


def _process_existing():
    """启动时处理 inbox 里遗留文件。"""
    os.makedirs(INBOX_DIR, exist_ok=True)
    for fname in sorted(os.listdir(INBOX_DIR)):
        fpath = os.path.join(INBOX_DIR, fname)
        if os.path.isfile(fpath) and fname.lower().endswith(SUPPORTED_EXTS):
            log(f"发现遗留文件，开始导入: {fname}")
            _import_file(fpath)


class _InboxHandler(FileSystemEventHandler):
    def on_created(self, event):
        if event.is_directory:
            return
        if event.src_path.lower().endswith(SUPPORTED_EXTS):
            log(f"检测到新文件: {os.path.basename(event.src_path)}")
            _import_file(event.src_path)

    def on_moved(self, event):
        if not event.is_directory and event.dest_path.lower().endswith(SUPPORTED_EXTS):
            log(f"检测到移入文件: {os.path.basename(event.dest_path)}")
            _import_file(event.dest_path)


def start_watchdog() -> Observer | None:
    """启动监听（幂等）。失败时不影响主服务。"""
    global _observer
    if _observer is not None:
        return _observer
    try:
        os.makedirs(INBOX_DIR, exist_ok=True)
        _process_existing()
        _observer = Observer()
        _observer.schedule(_InboxHandler(), INBOX_DIR, recursive=False)
        _observer.daemon = True
        _observer.start()
        log(f"inbox 监听已启动: {INBOX_DIR}")
    except Exception as e:
        log(f"inbox 监听启动失败: {e}")
        _observer = None
    return _observer


def stop_watchdog():
    global _observer
    if _observer is not None:
        _observer.stop()
        _observer = None
