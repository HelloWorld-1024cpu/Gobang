# -*- coding: utf-8 -*-
"""五子棋启动器：自动开服 / 客户端模式 / 一次性防火墙配置。

用法（源码运行）::

    py run_app.py                 # 自动模式：本机开服并进入游戏
    py run_app.py --client        # 只启动客户端，在登录页填写主机 IP
    py run_app.py --client 192.168.1.7
    py run_app.py --host          # 强制以主机身份启动
    py run_app.py --server-only   # 只开服务器（显示服务器状态窗口）
    py run_app.py --server-only --headless

打包后的 ``五子棋对战.exe`` 使用同样的参数。默认监听 ``0.0.0.0``，
登录页会显示本机局域网 IP，其他电脑填入该 IP 即可加入。

首次以主机模式运行时，程序会申请一次管理员权限，为 exe 添加 Windows
防火墙入站规则，从而避免每次启动都弹出“是否允许公用/专用网络访问”的系统
对话框。若用户取消授权，服务器仍会启动，但局域网访问可能被系统拦截。
"""
import argparse
import ctypes
import hashlib
import os
import socket
import subprocess
import sys
import threading
import time
from ctypes import wintypes

from common.paths import application_dir, default_db_path
from common.protocol import DEFAULT_PORT
from server.app import GameServer

FIREWALL_RULE_PREFIX = "GobangLan_"
CREATE_NO_WINDOW = 0x08000000
IS_WINDOWS = os.name == "nt"


# ==================== 网络信息 ====================

def get_lan_ip():
    """获取本机在局域网中的 IPv4 地址（无网络时回落到 127.0.0.1）。"""
    candidates = []
    sock = None
    try:
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        # UDP connect 不会真的发包，只用于让系统选择出口网卡
        sock.connect(("8.8.8.8", 80))
        ip = sock.getsockname()[0]
        if ip and not ip.startswith("127."):
            candidates.append(ip)
    except OSError:
        pass
    finally:
        if sock is not None:
            try:
                sock.close()
            except OSError:
                pass
    if not candidates:
        try:
            for info in socket.getaddrinfo(socket.gethostname(), None,
                                           socket.AF_INET):
                ip = info[4][0]
                if (not ip.startswith("127.") and not ip.startswith("169.254.")
                        and ip not in candidates):
                    candidates.append(ip)
        except OSError:
            pass
    return candidates[0] if candidates else "127.0.0.1"


# ==================== 嵌入式服务器 ====================

class EmbeddedServer:
    """在后台线程中运行 GameServer，供 GUI 主机模式使用。"""

    def __init__(self, host, port, db_path):
        self.host = host
        self.port = port
        self.db_path = db_path
        self.server = None
        self.thread = None
        self.error = None

    @property
    def running(self):
        return self.server is not None and self.server.running

    def start(self, timeout=8):
        self.error = None
        ready = threading.Event()
        self.server = GameServer(self.host, self.port, self.db_path)

        def run():
            try:
                self.server.start(ready_event=ready)
            except Exception as exc:      # noqa: BLE001 - 交给主线程展示
                self.error = exc
                ready.set()

        self.thread = threading.Thread(target=run, name="gomoku-server",
                                       daemon=True)
        self.thread.start()
        if not ready.wait(timeout):
            self.error = RuntimeError("服务器启动超时")
            return False
        if self.error is not None or not self.server.running:
            return False
        return True

    def stop(self):
        server, thread = self.server, self.thread
        if server is not None:
            try:
                server.stop()
            except Exception:             # noqa: BLE001 - 退出路径尽力而为
                pass
        if thread is not None and thread.is_alive():
            thread.join(timeout=3)
        self.server = None
        self.thread = None


# ==================== Windows 防火墙 ====================

def firewall_rule_name(port, program=None):
    """规则名带 exe 路径哈希：exe 被移动/改名后会重新申请规则，
    避免误把旧路径的规则当成已配置，导致防火墙弹窗再次出现。"""
    program = program or sys.executable
    normalized = os.path.normcase(os.path.abspath(program))
    digest = hashlib.sha1(normalized.encode("utf-8")).hexdigest()[:8]
    return "%s%d_%s" % (FIREWALL_RULE_PREFIX, port, digest)


def _run_hidden(args):
    return subprocess.run(args, capture_output=True,
                          creationflags=CREATE_NO_WINDOW if IS_WINDOWS else 0)


def firewall_rule_exists(port, program=None):
    """检查入站规则是否已存在（无需管理员权限）。"""
    if not IS_WINDOWS:
        return True
    name = firewall_rule_name(port, program)
    try:
        proc = _run_hidden([
            "netsh", "advfirewall", "firewall", "show", "rule",
            "name=%s" % name,
        ])
    except OSError:
        return False
    output = proc.stdout + proc.stderr
    text = output.decode("mbcs", errors="replace")
    return proc.returncode == 0 and name.lower() in text.lower()


def add_firewall_rule(port, program):
    """添加“允许该程序在 TCP 端口入站”的规则（需要管理员）。"""
    if not IS_WINDOWS:
        return True, ""
    name = firewall_rule_name(port, program)
    # 同名旧规则（例如上次添加失败残留）先删除，避免出现重复规则
    _run_hidden(["netsh", "advfirewall", "firewall", "delete", "rule",
                 "name=%s" % name])
    proc = _run_hidden([
        "netsh", "advfirewall", "firewall", "add", "rule",
        "name=%s" % name,
        "dir=in",
        "action=allow",
        "program=%s" % program,
        "protocol=TCP",
        "localport=%d" % port,
        "profile=any",
        "enable=yes",
    ])
    detail = (proc.stdout + proc.stderr).decode("mbcs", errors="replace").strip()
    return proc.returncode == 0 and firewall_rule_exists(port, program), detail


class _ShellExecuteInfoW(ctypes.Structure):
    _fields_ = [
        ("cbSize", wintypes.DWORD),
        ("fMask", ctypes.c_ulong),
        ("hwnd", wintypes.HWND),
        ("lpVerb", wintypes.LPCWSTR),
        ("lpFile", wintypes.LPCWSTR),
        ("lpParameters", wintypes.LPCWSTR),
        ("lpDirectory", wintypes.LPCWSTR),
        ("nShow", ctypes.c_int),
        ("hInstApp", wintypes.HINSTANCE),
        ("lpIDList", ctypes.c_void_p),
        ("lpClass", wintypes.LPCWSTR),
        ("hkeyClass", wintypes.HKEY),
        ("dwHotKey", wintypes.DWORD),
        ("hIcon", wintypes.HANDLE),
        ("hProcess", wintypes.HANDLE),
    ]


def run_elevated(parameters, timeout_ms=180000):
    """以管理员身份运行当前 exe；用户取消 UAC 时返回 None。"""
    if not IS_WINDOWS:
        return None
    SEE_MASK_NOCLOSEPROCESS = 0x00000040
    SW_SHOWNORMAL = 1
    info = _ShellExecuteInfoW()
    info.cbSize = ctypes.sizeof(_ShellExecuteInfoW)
    info.fMask = SEE_MASK_NOCLOSEPROCESS
    info.lpVerb = "runas"
    info.lpFile = sys.executable
    info.lpParameters = parameters
    info.nShow = SW_SHOWNORMAL
    shell32 = ctypes.windll.shell32
    shell32.ShellExecuteExW.argtypes = [ctypes.POINTER(_ShellExecuteInfoW)]
    shell32.ShellExecuteExW.restype = wintypes.BOOL
    if not shell32.ShellExecuteExW(ctypes.byref(info)):
        return None
    kernel32 = ctypes.windll.kernel32
    kernel32.WaitForSingleObject.argtypes = [wintypes.HANDLE, wintypes.DWORD]
    kernel32.WaitForSingleObject.restype = wintypes.DWORD
    kernel32.GetExitCodeProcess.argtypes = [wintypes.HANDLE,
                                            ctypes.POINTER(wintypes.DWORD)]
    kernel32.GetExitCodeProcess.restype = wintypes.BOOL
    kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
    kernel32.CloseHandle.restype = wintypes.BOOL
    kernel32.WaitForSingleObject(info.hProcess, timeout_ms)
    code = wintypes.DWORD()
    kernel32.GetExitCodeProcess(info.hProcess, ctypes.byref(code))
    kernel32.CloseHandle(info.hProcess)
    return code.value


def _message_box(text, title, flags):
    if not IS_WINDOWS:
        print(text)
        return 0
    user32 = ctypes.windll.user32
    user32.MessageBoxW.argtypes = [wintypes.HWND, wintypes.LPCWSTR,
                                   wintypes.LPCWSTR, wintypes.UINT]
    user32.MessageBoxW.restype = ctypes.c_int
    return user32.MessageBoxW(None, text, title, flags)


def _ask_firewall_permission(port):
    MB_YESNO = 0x00000004
    MB_ICONINFORMATION = 0x00000040
    MB_TOPMOST = 0x00040000
    text = (
        "五子棋需要添加一条 Windows 防火墙入站规则，局域网内的其他电脑"
        "才能连接本机。\n\n"
        "继续后会弹出一次「管理员授权（UAC）」，规则只需添加一次；"
        "以后启动将不再出现 Windows 防火墙的公用/专用网络询问。\n\n"
        "端口：%d\n\n是否现在配置防火墙？" % port
    )
    return _message_box(text, "五子棋 · 局域网联机",
                        MB_YESNO | MB_ICONINFORMATION | MB_TOPMOST) == 6


def ensure_firewall_rule(port, program, interactive=True):
    """确保防火墙规则存在。

    返回 True 表示规则可用；False 表示用户取消、无权限或配置失败
    （此时仍然继续启动服务器，只是局域网可能被 Windows 拦截）。
    """
    if not IS_WINDOWS:
        return True
    if os.environ.get("GOMOKU_NO_FIREWALL") == "1":
        print("[防火墙] 已通过 GOMOKU_NO_FIREWALL=1 跳过配置")
        return False
    if firewall_rule_exists(port, program):
        print("[防火墙] 入站规则已存在: %s"
              % firewall_rule_name(port, program))
        return True
    if not getattr(sys, "frozen", False):
        # 源码运行时程序是 python.exe，添加规则会放行整个 Python，
        # 不适合自动修改系统防火墙；打包成 exe 后再自动配置。
        print("[防火墙] 源码运行模式，跳过自动配置（打包 exe 后生效）")
        return False
    if interactive and not _ask_firewall_permission(port):
        print("[防火墙] 用户取消配置")
        return False

    params = ('--install-firewall --firewall-port %d --firewall-program "%s"'
              % (port, os.path.abspath(program)))
    code = run_elevated(params)
    if code is None:
        print("[防火墙] 管理员授权被取消")
        return False
    if firewall_rule_exists(port, program):
        print("[防火墙] 入站规则已添加: %s"
              % firewall_rule_name(port, program))
        return True
    print("[防火墙] 规则添加失败（退出码 %s）" % code)
    return False


def install_firewall_cli(port, program):
    """由提权后的子进程调用：真正执行 netsh 并提示结果。"""
    ok, detail = add_firewall_rule(port, program)
    if ok:
        # 成功时不弹窗，主程序会继续启动，避免连续打扰用户。
        print("[防火墙] 规则已添加: %s" % firewall_rule_name(port, program))
        return 0
    _message_box(
        "防火墙规则添加失败。\n\n请右键以管理员身份运行本程序，或手动在"
        "Windows 防火墙中允许本程序。\n\n%s" % (detail or ""),
        "五子棋 · 防火墙配置", 0x00000010 | 0x00040000)
    return 1


# ==================== 服务器状态窗口 ====================

def run_server_window(embedded, lan_ip, port, db_path):
    """--server-only 的图形界面：显示监听地址、在线人数和日志位置。"""
    import tkinter as tk

    root = tk.Tk()
    root.title("五子棋 · 局域网服务器")
    root.configure(bg="#0f1720")
    root.geometry("560x340")
    root.minsize(520, 320)
    title_font = ("Microsoft YaHei", 15, "bold")
    text_font = ("Microsoft YaHei", 10)
    small_font = ("Microsoft YaHei", 9)

    tk.Label(root, text="五子棋服务器运行中", font=title_font,
             bg="#0f1720", fg="#e6edf3").pack(anchor="w", padx=24, pady=(20, 4))
    info = tk.Label(
        root,
        text="监听：0.0.0.0:%d\n局域网地址：%s:%d\n数据文件：%s"
             % (port, lan_ip, port, db_path),
        font=text_font, bg="#0f1720", fg="#8b98a5", justify="left")
    info.pack(anchor="w", padx=24)
    status = tk.Label(root, text="", font=text_font, bg="#0f1720", fg="#42d392")
    status.pack(anchor="w", padx=24, pady=(14, 0))
    hint = tk.Label(
        root,
        text="其他电脑运行同一程序，在登录页把「服务器地址」填成上面的\n"
             "局域网地址即可加入。关闭本窗口将停止服务器。",
        font=small_font, bg="#0f1720", fg="#8b98a5", justify="left")
    hint.pack(anchor="w", padx=24, pady=(8, 0))

    buttons = tk.Frame(root, bg="#0f1720")
    buttons.pack(side="bottom", anchor="e", padx=24, pady=18)

    def refresh():
        server = embedded.server
        if server is None:
            return
        with server.lock:
            rooms = len(server.rooms)
            online = len(server.online)
        status.config(text="在线玩家：%d 人    房间：%d 个" % (online, rooms))
        root.after(1000, refresh)

    def close():
        embedded.stop()
        root.destroy()

    tk.Button(buttons, text="停止并退出", command=close, font=text_font,
              bg="#3a1c22", fg="#ff6b6b", activebackground="#51242c",
              activeforeground="#ff6b6b", relief="flat", padx=14, pady=6,
              cursor="hand2").pack(side="right")
    root.protocol("WM_DELETE_WINDOW", close)
    root.after(300, refresh)
    root.mainloop()


# ==================== 命令行 ====================

def build_parser():
    parser = argparse.ArgumentParser(
        description="五子棋局域网对战启动器",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="默认自动模式：本机端口可用则以主机身份开服，否则作为客户端连接本机。")
    parser.add_argument("--host", action="store_true",
                        help="强制以主机身份启动（开服 + 客户端）")
    parser.add_argument("--client", nargs="?", const="", default=None,
                        metavar="HOST",
                        help="只启动客户端；可指定服务器 IP，如 --client 192.168.1.7")
    parser.add_argument("--server-only", action="store_true",
                        help="只启动服务器，不打开游戏客户端")
    parser.add_argument("--headless", action="store_true",
                        help="配合 --server-only：不显示状态窗口（用于后台/测试）")
    parser.add_argument("--bind", default="0.0.0.0",
                        help="服务器监听地址，默认 0.0.0.0（允许局域网访问）")
    parser.add_argument("--port", type=int, default=DEFAULT_PORT,
                        help="服务器端口，默认 9527")
    parser.add_argument("--db", default=None,
                        help="JSON 数据文件路径，默认程序目录 data/gomoku.json")
    parser.add_argument("--no-firewall", action="store_true",
                        help="跳过自动配置 Windows 防火墙")
    parser.add_argument("--install-firewall", action="store_true",
                        help=argparse.SUPPRESS)
    parser.add_argument("--firewall-port", type=int, default=DEFAULT_PORT,
                        help=argparse.SUPPRESS)
    parser.add_argument("--firewall-program", default="",
                        help=argparse.SUPPRESS)
    return parser


def resolve_db_path(value):
    if not value:
        return default_db_path()
    if os.path.isabs(value):
        return value
    return os.path.join(application_dir(), value)


def main(argv=None):
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.install_firewall:
        program = args.firewall_program or sys.executable
        return install_firewall_cli(args.firewall_port, program)

    if args.host and args.client is not None:
        parser.error("--host 与 --client 不能同时使用")
    if args.server_only and args.client is not None:
        parser.error("--server-only 与 --client 不能同时使用")

    port = args.port
    db_path = resolve_db_path(args.db)
    lan_ip = get_lan_ip()
    firewall_ok = True
    server = None
    client_host = args.client if args.client else None
    want_server = (args.server_only or args.host
                   or args.client is None)

    if want_server and not args.no_firewall:
        firewall_ok = ensure_firewall_rule(port, sys.executable,
                                           interactive=not args.server_only
                                           or not args.headless)

    if want_server:
        server = EmbeddedServer(args.bind, port, db_path)
        print("[启动器] 正在启动服务器 %s:%d ..." % (args.bind, port))
        if server.start():
            print("[启动器] 服务器已启动，局域网地址 %s:%d" % (lan_ip, port))
            if args.server_only:
                if args.headless:
                    try:
                        while server.running:
                            time.sleep(1)
                    except KeyboardInterrupt:
                        pass
                    finally:
                        server.stop()
                    return 0
                try:
                    run_server_window(server, lan_ip, port, db_path)
                finally:
                    server.stop()
                return 0
            # 主机模式下客户端连接本机
            client_host = "127.0.0.1"
        else:
            error = server.error
            server.stop()
            server = None
            print("[启动器] 服务器启动失败: %s" % error)
            if args.server_only:
                _message_box(
                    "服务器启动失败，端口 %d 可能已被其他程序占用。\n\n%s"
                    % (port, error),
                    "五子棋 · 启动失败", 0x00000010 | 0x00040000)
                return 1
            # 主机模式失败时自动退回客户端，避免重复启动/端口冲突
            client_host = "127.0.0.1"

    info = {
        "hosting": server is not None,
        "lan_ip": lan_ip,
        "port": port,
        "bind": args.bind,
        "firewall_ok": firewall_ok,
        "db_path": db_path,
        "mode": ("server" if args.server_only else
                 "host" if server is not None else "client"),
    }

    from client.ui import GomokuApp

    app = GomokuApp(options={
        "host": client_host,
        "port": port,
        "server": server,
        "server_info": info,
    })
    try:
        app.mainloop()
    finally:
        if server is not None:
            server.stop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
