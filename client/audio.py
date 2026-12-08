# -*- coding: utf-8 -*-
"""客户端音效播放：使用 Windows 标准库 winsound 播放 WAV。

OGG 音效在 assets/audio 中作为源文件保存；运行时使用由
``convert_to_wav.py`` 生成的 WAV（winsound 不支持 OGG）。这样运行依赖
仍然只有标准库，打包体积也不会因为引入 SDL/pygame 而大幅增加。

非 Windows 平台没有 winsound，SoundPlayer 会自动变为不可用，界面隐藏音效开关。
"""
import os

try:
    import winsound
except ImportError:          # 非 Windows 平台
    winsound = None

from common.paths import asset_path

SOUND_FILES = {
    "piece": ("audio", "piece_set.wav"),
    "ready": ("audio", "player_ready.wav"),
}


class SoundPlayer:
    """极简音效播放器；异步播放，新音效会打断同一时刻的旧音效。"""

    def __init__(self, enabled=True):
        self.enabled = bool(enabled)
        self.available = winsound is not None
        self._paths = {
            name: asset_path(*parts) for name, parts in SOUND_FILES.items()
        }

    def play(self, name):
        """播放指定音效；静音、文件缺失或播放失败时静默返回 False。"""
        if not self.enabled or winsound is None:
            return False
        path = self._paths.get(name)
        if not path or not os.path.exists(path):
            return False
        try:
            winsound.PlaySound(
                path,
                winsound.SND_FILENAME | winsound.SND_ASYNC | winsound.SND_NODEFAULT)
            return True
        except (RuntimeError, OSError):
            return False

    def stop(self):
        if winsound is None:
            return
        try:
            winsound.PlaySound(None, winsound.SND_PURGE)
        except (RuntimeError, OSError):
            pass

    def set_enabled(self, enabled):
        self.enabled = bool(enabled)
        if not self.enabled:
            self.stop()
