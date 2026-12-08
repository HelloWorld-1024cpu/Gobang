# -*- coding: utf-8 -*-
"""启动器测试：嵌入式服务器、端口冲突、局域网 IP、headless 启动入口。

运行方式：
    py tests/launcher_test.py
"""
import os
import re
import socket
import subprocess
import sys
import time

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE)

from launcher import (  # noqa: E402
    EmbeddedServer,
    firewall_rule_exists,
    firewall_rule_name,
    get_lan_ip,
)
from tests.agent import Agent  # noqa: E402

HOST = "127.0.0.1"
PORT = 9633
CLI_PORT = 9634


def wait_port(port, timeout=8):
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            with socket.create_connection((HOST, port), timeout=0.3):
                return True
        except OSError:
            time.sleep(0.1)
    return False


def remove_db(name):
    path = os.path.join(BASE, "data", name)
    for suffix in ("", ".tmp"):
        try:
            os.remove(path + suffix)
        except OSError:
            pass
    return path


def test_lan_ip():
    ip = get_lan_ip()
    assert re.match(r"^\d{1,3}(\.\d{1,3}){3}$", ip), ip
    print("[launcher] 局域网 IP 探测 OK: %s" % ip)


def test_firewall_helper():
    name = firewall_rule_name(PORT, sys.executable)
    assert name.startswith("GobangLan_%d_" % PORT), name
    other = firewall_rule_name(PORT, r"C:\Other\五子棋对战.exe")
    assert other != name, "exe 路径不同时规则名应不同"
    assert isinstance(firewall_rule_exists(PORT, sys.executable), bool)
    print("[launcher] 防火墙规则查询接口 OK: %s" % name)


def test_embedded_server():
    server = EmbeddedServer(HOST, PORT, remove_db("launcher_test.json"))
    assert server.start(), server.error
    assert wait_port(PORT)
    agent = Agent(HOST, PORT, "启动器测试")
    try:
        assert agent.request("rooms", {}) == {"rooms": []}
    finally:
        agent.close()
    server.stop()
    assert not server.running
    print("[launcher] 嵌入式服务器启动/停止 OK")


def test_port_conflict():
    first = EmbeddedServer(HOST, PORT, remove_db("launcher_test.json"))
    second = EmbeddedServer(HOST, PORT, remove_db("launcher_test2.json"))
    assert first.start(), first.error
    try:
        assert not second.start(), "端口冲突时第二个服务器不应启动成功"
        assert second.error is not None
    finally:
        second.stop()
        first.stop()
    print("[launcher] 端口冲突检测 OK")


def test_restart_same_port():
    """停止后立即用同一端口重启，确认独占端口没有留下绑定问题。"""
    server = EmbeddedServer(HOST, PORT, remove_db("launcher_test.json"))
    assert server.start(), server.error
    server.stop()
    again = EmbeddedServer(HOST, PORT, remove_db("launcher_test.json"))
    try:
        assert again.start(), again.error
        assert wait_port(PORT)
    finally:
        again.stop()
    print("[launcher] 同端口重启 OK")


def test_headless_entry():
    server = subprocess.Popen(
        [sys.executable, os.path.join(BASE, "run_app.py"),
         "--server-only", "--headless", "--no-firewall",
         "--port", str(CLI_PORT), "--db", remove_db("launcher_cli.json")],
        stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
        encoding="utf-8", errors="replace")
    try:
        assert wait_port(CLI_PORT), "headless 服务器未监听端口"
        agent = Agent(HOST, CLI_PORT, "启动器无界面测试")
        try:
            assert agent.request("ping", {}) == {}
        finally:
            agent.close()
        print("[launcher] run_app.py --server-only --headless OK")
    finally:
        server.terminate()
        try:
            out = server.communicate(timeout=5)[0]
        except subprocess.TimeoutExpired:
            server.kill()
            out = ""
        if out and "Traceback" in out:
            print(out)


def main():
    test_lan_ip()
    test_firewall_helper()
    test_embedded_server()
    test_port_conflict()
    test_restart_same_port()
    test_headless_entry()
    print("\n全部启动器测试通过")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
