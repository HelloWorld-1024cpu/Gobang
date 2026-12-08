# -*- coding: utf-8 -*-
"""把程序打包为单文件 Windows 可执行程序（PyInstaller）。

    py -3 -m pip install pyinstaller
    py -3 build_exe.py

产物：dist/五子棋对战.exe，并自动复制到项目根目录，方便直接双击。
"""
import hashlib
import os
import shutil
import subprocess
import sys

BASE = os.path.dirname(os.path.abspath(__file__))
APP_NAME = "五子棋对战"
DIST = os.path.join(BASE, "dist")
BUILD = os.path.join(BASE, "build")


def main():
    try:
        import PyInstaller  # noqa: F401
    except ImportError:
        print("未安装 PyInstaller，请先运行：py -3 -m pip install pyinstaller")
        return 1

    icon = os.path.join(BASE, "assets", "gobang.ico")
    version = os.path.join(BASE, "assets", "version_info.txt")
    converter = os.path.join(BASE, "assets", "audio", "convert_to_wav.py")
    os.makedirs(BUILD, exist_ok=True)

    if os.path.exists(converter):
        print("正在从 OGG 生成音效 WAV（需要 pygame，缺少则沿用已有 WAV）...")
        subprocess.run([sys.executable, converter], cwd=BASE)
    for name in ("piece_set.wav", "player_ready.wav"):
        if not os.path.exists(os.path.join(BASE, "assets", "audio", name)):
            print("警告：缺少音效文件 assets/audio/%s" % name)

    cmd = [
        sys.executable, "-m", "PyInstaller",
        "--noconfirm", "--clean", "--onefile", "--windowed",
        "--name", APP_NAME,
        "--distpath", DIST,
        "--workpath", BUILD,
        "--specpath", BUILD,
        "--paths", BASE,
        # 把 assets（图标、音效）打进 exe；运行时 asset_path 优先读 exe 旁资源
        "--add-data", os.path.join(BASE, "assets") + os.pathsep + "assets",
    ]
    if os.path.exists(icon):
        cmd += ["--icon", icon]
    if os.path.exists(version):
        cmd += ["--version-file", version]
    cmd.append(os.path.join(BASE, "run_app.py"))

    print("正在打包：", " ".join(cmd))
    result = subprocess.run(cmd, cwd=BASE)
    if result.returncode != 0:
        print("打包失败")
        return result.returncode

    built = os.path.join(DIST, APP_NAME + ".exe")
    if not os.path.exists(built):
        print("未找到打包产物：%s" % built)
        return 1
    target = os.path.join(BASE, APP_NAME + ".exe")
    shutil.copy2(built, target)
    size = os.path.getsize(target) / (1024 * 1024)
    with open(target, "rb") as fh:
        digest = hashlib.sha256(fh.read()).hexdigest()
    print("\n打包完成：%s（%.1f MB）" % (target, size))
    print("SHA256: %s" % digest)
    print("双击 exe 即可自动以本机 IP 开服并进入游戏。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
