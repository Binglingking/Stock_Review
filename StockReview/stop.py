#!/usr/bin/env python3
"""
StockReview 强制关闭脚本（stop.py）

用途：当 run.py stop 失效、进程卡死或 PID 文件丢失时，强制清理前后端进程。
与 run.py 完全独立，不依赖其状态文件（但会优先读取 .run/pids.json）。

清理策略（三层兜底）：
  1. 按 .run/pids.json 中记录的 PID 强制终止（含进程树）
  2. 按端口 8000 / 3000 反查 PID 强制终止
  3. 按命令行特征（uvicorn app.main / vite）匹配 python.exe、node.exe 兜底清理

用法（在 StockReview 根目录执行）：
    python stop.py             # 强制关闭前后端
    python stop.py --all       # 等价于默认
    python stop.py --dry-run   # 只列出将清理的进程，不实际执行

退出码：0=已清理或本来就没有  |  1=仍有端口占用
"""
import argparse
import json
import os
import shutil
import signal
import socket
import subprocess
import sys
import time
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
PID_FILE = BASE_DIR / ".run" / "pids.json"
BACKEND_PORT = 8000
FRONTEND_PORT = 3000
IS_WINDOWS = sys.platform.startswith("win")


def log(msg: str, level: str = "info"):
    if not IS_WINDOWS or os.environ.get("WT_SESSION") or os.environ.get("TERM"):
        codes = {"info": "36", "ok": "32", "err": "31", "warn": "33"}
        if level in codes:
            print(f"\033[{codes[level]}m[{' OK ' if level == 'ok' else 'FAIL' if level == 'err' else 'WARN' if level == 'warn' else 'INFO'}]\033[0m {msg}")
            return
    print(f"[{level.upper()}] {msg}")


def read_pids() -> dict:
    if PID_FILE.exists():
        try:
            return json.loads(PID_FILE.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            pass
    return {}


def port_in_use(port: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.settimeout(0.5)
        return s.connect_ex(("127.0.0.1", port)) == 0


def is_alive(pid: int) -> bool:
    if not pid or pid <= 0:
        return False
    if IS_WINDOWS:
        try:
            out = subprocess.run(
                ["tasklist", "/FI", f"PID eq {pid}"],
                capture_output=True, timeout=15, check=False,
            ).stdout.decode("gbk", errors="ignore")
            return str(pid) in out and "没有运行的任务" not in out and "No tasks are running" not in out
        except (subprocess.SubprocessError, OSError):
            return False
    try:
        os.kill(pid, 0)
        return True
    except OSError:
        return False


def kill_hard(pid: int) -> bool:
    """强制终止进程（Windows 杀进程树；POSIX 发 SIGKILL）。"""
    if not is_alive(pid):
        return True
    try:
        if IS_WINDOWS:
            subprocess.run(
                ["taskkill", "/PID", str(pid), "/T", "/F"],
                capture_output=True, timeout=20, check=False,
            )
        else:
            os.kill(pid, signal.SIGKILL)
        return True
    except (subprocess.SubprocessError, OSError):
        return False


def pids_by_port() -> dict:
    """{port: pid} 通过 netstat 反查（兼容中文 Windows GBK 输出）。"""
    result = {}
    try:
        out = subprocess.run(["netstat", "-ano"], capture_output=True, timeout=15, check=False).stdout
        if out:
            text = out.decode("gbk", errors="ignore") if IS_WINDOWS else out.decode(errors="ignore")
            for line in text.splitlines():
                parts = line.split()
                if len(parts) >= 5 and "LISTENING" in parts[3]:
                    for port in (BACKEND_PORT, FRONTEND_PORT):
                        if f":{port}" in parts[1]:
                            try:
                                result[port] = int(parts[4])
                            except ValueError:
                                pass
    except (subprocess.SubprocessError, OSError):
        pass
    return result


def matched_pids_by_cmdline(keywords: tuple) -> list:
    """按命令行特征匹配 python/node 进程。

    Windows 用 PowerShell Get-CimInstance（wmic 在新版 Win11 已移除）。
    POSIX 用 ps + grep。
    """
    pids = []
    try:
        if IS_WINDOWS:
            script = (
                "Get-CimInstance Win32_Process -Filter \"Name='python.exe' or Name='python3.exe' or Name='node.exe'\" "
                "| Where-Object { $_.CommandLine -match '" + "|".join(keywords) + "' } "
                "| Select-Object -ExpandProperty ProcessId"
            )
            out = subprocess.run(
                ["powershell", "-NoProfile", "-NonInteractive", "-Command", script],
                capture_output=True, timeout=30, check=False,
            ).stdout.decode("utf-8", errors="ignore")
            for line in out.splitlines():
                line = line.strip()
                if line.isdigit():
                    pids.append(int(line))
        else:
            out = subprocess.run(
                ["ps", "-eo", "pid,args"], capture_output=True, timeout=15, check=False,
            ).stdout.decode(errors="ignore")
            for line in out.splitlines():
                if any(k in line for k in keywords) and "stop.py" not in line and "run.py" not in line:
                    parts = line.split(None, 1)
                    if parts and parts[0].isdigit():
                        pids.append(int(parts[0]))
    except (subprocess.SubprocessError, OSError):
        pass
    return pids


def wait_ports_released(timeout: float = 12.0) -> bool:
    deadline = time.time() + timeout
    while time.time() < deadline:
        if not port_in_use(BACKEND_PORT) and not port_in_use(FRONTEND_PORT):
            return True
        time.sleep(0.4)
    return not port_in_use(BACKEND_PORT) and not port_in_use(FRONTEND_PORT)


def force_stop(dry_run: bool = False) -> int:
    cleaned = []
    seen = set()

    def add_pid(pid, source):
        if pid and pid not in seen and is_alive(pid):
            seen.add(pid)
            cleaned.append((pid, source))

    # 第 1 层：PID 文件记录
    for key, pid in read_pids().items():
        add_pid(pid, f"pids.json[{key}]")

    # 第 2 层：端口反查
    for port, pid in pids_by_port().items():
        add_pid(pid, f"port {port}")

    # 第 3 层：命令行特征匹配（uvicorn app.main / vite）
    for pid in matched_pids_by_cmdline(("uvicorn app.main", "vite")):
        add_pid(pid, "cmdline match")

    if not cleaned:
        log("未发现运行中的 StockReview 前后端进程", "warn")
        return 1 if (port_in_use(BACKEND_PORT) or port_in_use(FRONTEND_PORT)) else 0

    log(f"发现 {len(cleaned)} 个待清理进程:")
    for pid, source in cleaned:
        log(f"  PID {pid}  <- {source}", "info")

    if dry_run:
        log("--dry-run：未实际执行清理", "warn")
        return 0

    for pid, source in cleaned:
        if kill_hard(pid):
            log(f"已强制终止 PID {pid}（{source}）", "ok")
        else:
            log(f"终止失败 PID {pid}（{source}）", "err")

    # 等待端口释放
    if wait_ports_released():
        log("端口 8000 / 3000 已全部释放", "ok")
        return 0
    log("仍有端口被占用，请检查是否有其他进程", "err")
    return 1


def main():
    parser = argparse.ArgumentParser(description="StockReview 强制关闭脚本")
    parser.add_argument("--all", action="store_true", help="强制关闭前后端（默认行为）")
    parser.add_argument("--dry-run", action="store_true", help="仅列出将清理的进程，不执行")
    args = parser.parse_args()

    code = force_stop(dry_run=args.dry_run)
    sys.exit(code)


if __name__ == "__main__":
    main()
