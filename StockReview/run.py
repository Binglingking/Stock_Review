#!/usr/bin/env python3
"""
StockReview 一键启动 / 停止 / 重启 / 状态管理脚本

用法（在 StockReview 根目录执行）：
    python run.py                 # 等价于 start
    python run.py start           # 启动后端(8000) + 前端(3000)
    python run.py start --only backend
    python run.py start --only frontend
    python run.py stop            # 停止全部
    python run.py restart         # 重启全部
    python run.py status          # 查看前后端运行状态

说明：
- PID 与日志统一存放于 StockReview/.run/ 目录
- 自动定位可用的 Python（优先隔离环境）与 Node
- Windows 下通过 taskkill 停止整棵进程树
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
BACKEND_DIR = BASE_DIR / "backend"
FRONTEND_DIR = BASE_DIR / "frontend"
RUN_DIR = BASE_DIR / ".run"
PID_FILE = RUN_DIR / "pids.json"
BACKEND_LOG = RUN_DIR / "backend.log"
FRONTEND_LOG = RUN_DIR / "frontend.log"
BACKEND_PORT = 8000
FRONTEND_PORT = 3000

IS_WINDOWS = sys.platform.startswith("win")
MANAGED_PY = Path.home() / ".workbuddy/binaries/python/envs/stockreview/Scripts/python.exe"
MANAGED_NODE = Path.home() / ".workbuddy/binaries/node/versions/22.22.2/node.exe"


# ---------- 工具函数 ----------

def color(text: str, code: str) -> str:
    """Windows 终端可能不支持 ANSI 颜色，失败时降级为纯文本。"""
    if IS_WINDOWS and not os.environ.get("WT_SESSION") and not os.environ.get("TERM"):
        return text
    codes = {"green": "32", "red": "31", "yellow": "33", "cyan": "36", "gray": "90"}
    return f"\033[{codes.get(code, '0')}m{text}\033[0m" if code in codes else text


def log(msg: str, level: str = "info"):
    prefix = {
        "info": color("[INFO]", "cyan"),
        "ok": color("[ OK ]", "green"),
        "err": color("[FAIL]", "red"),
        "warn": color("[WARN]", "yellow"),
    }.get(level, "[INFO]")
    print(f"{prefix} {msg}")


def find_python() -> str:
    """定位可用的 Python 解释器（能 import uvicorn 的第一个）。"""
    candidates = []
    env_py = os.environ.get("STOCKREVIEW_PYTHON")
    if env_py:
        candidates.append(Path(env_py))
    candidates += [
        MANAGED_PY,  # 项目隔离 venv
        BACKEND_DIR / ".venv/Scripts/python.exe",
        BACKEND_DIR / ".venv/bin/python",
    ]
    sys_py = shutil.which("python")
    if sys_py:
        candidates.append(Path(sys_py))
    py = shutil.which("python3")
    if py:
        candidates.append(Path(py))

    for cand in candidates:
        if cand and cand.exists():
            try:
                subprocess.run(
                    [str(cand), "-c", "import uvicorn"],
                    capture_output=True, timeout=15, check=True,
                )
                return str(cand)
            except (subprocess.SubprocessError, OSError):
                continue
    raise RuntimeError(
        "未找到可用的 Python（需要安装 uvicorn）。"
        "可设置环境变量 STOCKREVIEW_PYTHON 指定解释器路径。"
    )


def find_node() -> str:
    candidates = []
    env_node = os.environ.get("STOCKREVIEW_NODE")
    if env_node:
        candidates.append(Path(env_node))
    candidates.append(MANAGED_NODE)
    sys_node = shutil.which("node")
    if sys_node:
        candidates.append(Path(sys_node))
    for cand in candidates:
        if cand and cand.exists():
            return str(cand)
    raise RuntimeError("未找到 Node.js，可设置环境变量 STOCKREVIEW_NODE 指定路径。")


def port_in_use(port: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.settimeout(0.5)
        return s.connect_ex(("127.0.0.1", port)) == 0


def read_pids() -> dict:
    if PID_FILE.exists():
        try:
            return json.loads(PID_FILE.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            pass
    return {}


def write_pids(pids: dict):
    RUN_DIR.mkdir(parents=True, exist_ok=True)
    PID_FILE.write_text(json.dumps(pids, ensure_ascii=False, indent=2), encoding="utf-8")


def is_alive(pid: int) -> bool:
    """检查进程是否存活。

    Windows 上 os.kill(pid, 0) 不受支持（恒抛 OSError），改用 tasklist 过滤。
    """
    if not pid or pid <= 0:
        return False
    if IS_WINDOWS:
        try:
            out = subprocess.run(
                ["tasklist", "/FI", f"PID eq {pid}"],
                capture_output=True, timeout=15, check=False,
            ).stdout.decode("gbk", errors="ignore")
            if "没有运行的任务" in out or "No tasks are running" in out:
                return False
            return str(pid) in out
        except (subprocess.SubprocessError, OSError):
            return False
    try:
        os.kill(pid, 0)
        return True
    except OSError:
        return False


def kill_tree(pid: int):
    """终止进程树：Windows 用 taskkill /T /F，POSIX 用 os.kill。"""
    if not is_alive(pid):
        return True
    try:
        if IS_WINDOWS:
            subprocess.run(
                ["taskkill", "/PID", str(pid), "/T", "/F"],
                capture_output=True, timeout=15, check=False,
            )
        else:
            os.kill(pid, signal.SIGTERM)
        return True
    except (subprocess.SubprocessError, OSError):
        return False


def wait_port_down(port: int, timeout: float = 10.0) -> bool:
    deadline = time.time() + timeout
    while time.time() < deadline:
        if not port_in_use(port):
            return True
        time.sleep(0.3)
    return not port_in_use(port)


# ---------- 业务命令 ----------

def start(only: str = "both"):
    RUN_DIR.mkdir(parents=True, exist_ok=True)
    pids = read_pids()
    start_backend = only in ("both", "backend")
    start_frontend = only in ("both", "frontend")

    if start_backend and port_in_use(BACKEND_PORT):
        log(f"后端端口 {BACKEND_PORT} 已被占用，跳过启动（可先执行 stop）", "warn")
        start_backend = False
    if start_frontend and port_in_use(FRONTEND_PORT):
        log(f"前端端口 {FRONTEND_PORT} 已被占用，跳过启动（可先执行 stop）", "warn")
        start_frontend = False

    if start_backend:
        py = find_python()
        log(f"使用 Python: {py}", "info")
        cmd = [py, "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", str(BACKEND_PORT)]
        log_file = open(BACKEND_LOG, "a", encoding="utf-8")
        proc = subprocess.Popen(
            cmd, cwd=str(BACKEND_DIR), stdout=log_file, stderr=subprocess.STDOUT,
            creationflags=subprocess.CREATE_NEW_PROCESS_GROUP if IS_WINDOWS else 0,
        )
        pids["backend"] = proc.pid
        log(f"后端已启动 (PID {proc.pid})，日志: .run/backend.log", "ok")

    if start_frontend:
        node = find_node()
        log(f"使用 Node: {node}", "info")
        vite_script = FRONTEND_DIR / "node_modules/vite/bin/vite.js"
        cmd = [node, str(vite_script), "--port", str(FRONTEND_PORT), "--host", "127.0.0.1"]
        log_file = open(FRONTEND_LOG, "a", encoding="utf-8")
        proc = subprocess.Popen(
            cmd, cwd=str(FRONTEND_DIR), stdout=log_file, stderr=subprocess.STDOUT,
            creationflags=subprocess.CREATE_NEW_PROCESS_GROUP if IS_WINDOWS else 0,
        )
        pids["frontend"] = proc.pid
        log(f"前端已启动 (PID {proc.pid})，日志: .run/frontend.log", "ok")

    write_pids(pids)

    # 等待端口就绪
    if start_backend:
        _wait_ready("后端", BACKEND_PORT)
    if start_frontend:
        _wait_ready("前端", FRONTEND_PORT)


def _wait_ready(name: str, port: int, timeout: float = 30.0):
    deadline = time.time() + timeout
    while time.time() < deadline:
        if port_in_use(port):
            log(f"{name} 就绪: http://127.0.0.1:{port}", "ok")
            return
        time.sleep(0.5)
    log(f"{name} 启动超时（{timeout}s），请查看 .run/{'backend' if port == BACKEND_PORT else 'frontend'}.log", "err")


def stop(only: str = "both"):
    pids = read_pids()
    stopped_any = False
    if only in ("both", "backend") and pids.get("backend"):
        if kill_tree(pids["backend"]):
            log(f"后端已停止 (PID {pids['backend']})", "ok")
            stopped_any = True
        pids.pop("backend", None)
    if only in ("both", "frontend") and pids.get("frontend"):
        if kill_tree(pids["frontend"]):
            log(f"前端已停止 (PID {pids['frontend']})", "ok")
            stopped_any = True
        pids.pop("frontend", None)
    write_pids(pids)

    # 兜底：端口仍被占用则按端口清理
    for name, port in (("后端", BACKEND_PORT), ("前端", FRONTEND_PORT)):
        if only not in ("both", "backend" if name == "后端" else "frontend"):
            continue
        if port_in_use(port):
            pid = _pid_by_port(port)
            if pid and kill_tree(pid):
                log(f"{name}（残留进程 PID {pid}）已清理", "ok")
                stopped_any = True
    if not stopped_any:
        log("没有在运行的服务", "info")


def _pid_by_port(port: int) -> int | None:
    """通过 netstat 找到占用端口的 PID（兼容中文 Windows 的 GBK 输出）。"""
    try:
        out = subprocess.run(
            ["netstat", "-ano"], capture_output=True, timeout=15, check=False,
        ).stdout
        if not out:
            return None
        text = out.decode("gbk", errors="ignore") if IS_WINDOWS else out.decode(errors="ignore")
        for line in text.splitlines():
            parts = line.split()
            if len(parts) >= 5 and f":{port}" in parts[1] and "LISTENING" in parts[3]:
                return int(parts[4])
    except (subprocess.SubprocessError, ValueError):
        pass
    return None


def restart(only: str = "both"):
    log("重启服务...", "info")
    stop(only)
    time.sleep(1)
    start(only)


def status():
    pids = read_pids()
    for name, port, key in (
        ("后端", BACKEND_PORT, "backend"),
        ("前端", FRONTEND_PORT, "frontend"),
    ):
        pid = pids.get(key)
        alive = is_alive(pid) if pid else False
        listening = port_in_use(port)
        if alive and listening:
            log(f"{name} 运行中  PID={pid}  http://127.0.0.1:{port}", "ok")
        elif listening:
            real_pid = _pid_by_port(port)
            log(f"{name} 端口 {port} 被占用（PID={real_pid}，未记录在 .run/pids.json）", "warn")
        elif pid:
            log(f"{name} 已停止（记录 PID={pid}，端口未监听）", "err")
        else:
            log(f"{name} 未启动", "info")


# ---------- 入口 ----------

def main():
    parser = argparse.ArgumentParser(description="StockReview 一键启动/停止脚本")
    parser.add_argument("command", nargs="?", default="start",
                        choices=["start", "stop", "restart", "status"],
                        help="start(默认)/stop/restart/status")
    parser.add_argument("--only", default="both", choices=["backend", "frontend", "both"],
                        help="仅操作 backend / frontend / both（默认 both）")
    args = parser.parse_args()

    if args.command == "start":
        start(args.only)
    elif args.command == "stop":
        stop(args.only)
    elif args.command == "restart":
        restart(args.only)
    elif args.command == "status":
        status()


if __name__ == "__main__":
    try:
        main()
    except RuntimeError as e:
        log(str(e), "err")
        sys.exit(1)
    except KeyboardInterrupt:
        print()
        log("已中断", "warn")
