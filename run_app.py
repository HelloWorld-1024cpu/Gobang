# -*- coding: utf-8 -*-
"""图形化启动入口（源码运行与 PyInstaller 打包共用）。

    py run_app.py                 # 自动模式：开服 + 客户端
    py run_app.py --client 1.2.3.4
    py run_app.py --server-only
"""
import os
import sys
import time

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)

# 打包成 windowed exe 后没有控制台，把日志重定向到 exe 旁的 logs/gomoku.log，
# 既避免 print 写入 None，也方便排查启动问题。
if getattr(sys, "frozen", False):
    try:
        from common.paths import log_dir
        log_path = os.path.join(log_dir(), "gomoku.log")
        _log_file = open(log_path, "a", encoding="utf-8", buffering=1)
    except OSError:
        _log_file = open(os.devnull, "w", encoding="utf-8")
    sys.stdout = _log_file
    sys.stderr = _log_file
    print("\n===== %s =====" % time.strftime("%Y-%m-%d %H:%M:%S"))

from launcher import main  # noqa: E402

if __name__ == "__main__":
    raise SystemExit(main())
