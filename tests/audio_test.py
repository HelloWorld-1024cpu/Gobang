# -*- coding: utf-8 -*-
"""音效资源与播放器测试（不实际发声）。

检查 OGG 转换出的 WAV 是否存在、格式正确且已裁掉长静音；
同时验证静音状态下的 SoundPlayer 是安全的空操作。

运行方式：
    py tests/audio_test.py
"""
import os
import subprocess
import sys
import wave

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE)

from client.audio import SoundPlayer  # noqa: E402
from common.paths import asset_path  # noqa: E402

SOUNDS = ("piece_set.wav", "player_ready.wav")


def ensure_wavs():
    """WAV 是构建产物；缺失时尝试用 OGG 转换脚本生成。"""
    missing = [name for name in SOUNDS
               if not os.path.exists(asset_path("audio", name))]
    if not missing:
        return True
    converter = os.path.join(BASE, "assets", "audio", "convert_to_wav.py")
    if not os.path.exists(converter):
        return False
    print("[audio] 缺少 %s，尝试从 OGG 生成 ..." % ", ".join(missing))
    subprocess.run([sys.executable, converter], cwd=BASE)
    return all(os.path.exists(asset_path("audio", name)) for name in SOUNDS)


def test_assets():
    for name in SOUNDS:
        path = asset_path("audio", name)
        assert os.path.exists(path), "缺少音效文件: %s" % path
        with wave.open(path, "rb") as fh:
            channels = fh.getnchannels()
            rate = fh.getframerate()
            assert channels in (1, 2), (name, channels)
            assert fh.getsampwidth() == 2, (name, fh.getsampwidth())
            assert rate >= 22050, (name, rate)
            duration = fh.getnframes() / float(rate)
        assert 0.05 < duration < 8.0, "音效时长异常（可能没裁静音）: %s %.2fs" % (
            name, duration)
        print("[audio] %s OK（%.2fs, %d Hz, %d 声道）"
              % (name, duration, rate, channels))


def test_player_noop():
    player = SoundPlayer(enabled=False)
    assert isinstance(player.available, bool)
    assert player.play("piece") is False
    assert player.play("ready") is False
    assert player.play("missing") is False
    player.set_enabled(False)
    player.stop()
    print("[audio] 静音播放器空操作 OK（available=%s）" % player.available)


def test_paths():
    for name in ("piece_set.ogg", "player_ready.ogg"):
        assert asset_path("audio", name).endswith(name)
        assert os.path.exists(asset_path("audio", name))
    print("[audio] 资源路径解析 OK")


def main():
    test_paths()
    if not ensure_wavs():
        print("[audio] 未生成 WAV（需要 pygame）。"
              "请运行：py -3 -m pip install pygame-ce 后重试；跳过 WAV 检查。")
        test_player_noop()
        return 0
    test_assets()
    test_player_noop()
    print("\n全部音效测试通过")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
