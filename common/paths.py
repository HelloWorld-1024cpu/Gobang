# -*- coding: utf-8 -*-
"""路径工具：同时兼容源码运行与 PyInstaller 打包后的单文件运行。

源码运行时以项目根目录为基准；打包成 exe 后 ``sys.executable`` 才是 exe
自身路径（``__file__`` 位于 PyInstaller 的临时解包目录，不能用来保存数据）。
"""
import os
import sys
import tempfile

APP_NAME = "Gobang"


def application_dir():
    """程序所在目录：源码模式为项目根目录，冻结模式为 exe 所在目录。"""
    if getattr(sys, "frozen", False):
        return os.path.dirname(os.path.abspath(sys.executable))
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _ensure_writable(directory):
    """确保目录存在且当前用户可写（用于决定数据/日志位置）。"""
    try:
        os.makedirs(directory, exist_ok=True)
        probe = os.path.join(directory, ".write_probe_%d" % os.getpid())
        with open(probe, "w", encoding="utf-8") as fh:
            fh.write("ok")
        os.remove(probe)
        return True
    except OSError:
        return False


def data_dir():
    """数据目录：优先 exe/项目旁的 data，不可写时回落到 LOCALAPPDATA。"""
    preferred = os.path.join(application_dir(), "data")
    if _ensure_writable(preferred):
        return preferred
    fallback = os.path.join(
        os.environ.get("LOCALAPPDATA") or tempfile.gettempdir(),
        APP_NAME, "data")
    os.makedirs(fallback, exist_ok=True)
    return fallback


def default_db_path():
    return os.path.join(data_dir(), "gomoku.json")


def asset_path(*parts):
    """定位随程序分发的资源文件（图标、音效等）。

    优先使用 exe/项目目录旁的 ``assets``，方便用户替换音效；冻结模式且
    外部资源不存在时回落到 PyInstaller 的 ``_MEIPASS`` 解包目录。
    """
    relative = os.path.join("assets", *parts)
    external = os.path.join(application_dir(), relative)
    if os.path.exists(external):
        return external
    if getattr(sys, "frozen", False):
        bundle = getattr(sys, "_MEIPASS", None)
        if bundle:
            bundled = os.path.join(bundle, relative)
            if os.path.exists(bundled):
                return bundled
    return external


def log_dir():
    preferred = os.path.join(application_dir(), "logs")
    if _ensure_writable(preferred):
        return preferred
    fallback = os.path.join(
        os.environ.get("LOCALAPPDATA") or tempfile.gettempdir(),
        APP_NAME, "logs")
    os.makedirs(fallback, exist_ok=True)
    return fallback
