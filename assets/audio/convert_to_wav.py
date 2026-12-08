# -*- coding: utf-8 -*-
"""把 assets/audio 里的 OGG 音效转成 winsound 可播放的 WAV。

运行依赖 pygame（仅打包/替换音效时需要，正常游戏不需要）：

    py -3 -m pip install pygame-ce
    py -3 assets/audio/convert_to_wav.py

转换时会自动裁掉 OGG 末尾的长静音，并把音量归一化到约 67% 峰值，
避免 42 秒的静音尾巴被写入 WAV，也避免音效在笔记本扬声器上过轻。
"""
import array
import os
import sys
import wave

os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

BASE = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
AUDIO_DIR = os.path.join(BASE, "assets", "audio")
SOUND_NAMES = ("piece_set", "player_ready")
SILENCE_THRESHOLD = 80      # 16 位采样绝对值低于此值视为静音
TAIL_SECONDS = 0.10         # 末尾保留 100ms，避免截断得太生硬
TARGET_PEAK = 22000         # 归一化目标峰值（约 67%），防止声音过轻


def _convert_one(pygame, name):
    ogg = os.path.join(AUDIO_DIR, name + ".ogg")
    wav = os.path.join(AUDIO_DIR, name + ".wav")
    if not os.path.exists(ogg):
        print("[音频] 找不到 %s，跳过" % ogg)
        return False

    sound = pygame.mixer.Sound(ogg)
    raw = sound.get_raw()
    frequency, size, channels = pygame.mixer.get_init()
    if not frequency or not channels:
        print("[音频] 混音器未初始化，跳过 %s" % name)
        return False

    samples = array.array("h")
    samples.frombytes(raw)
    if sys.byteorder != "little":
        samples.byteswap()

    # 裁掉末尾静音（OGG 文件可能带很长的静音尾巴）
    end = len(samples)
    while end > 0 and abs(samples[end - 1]) <= SILENCE_THRESHOLD:
        end -= 1
    if end == 0:
        print("[音频] %s 没有有效音频，跳过" % name)
        return False
    tail = int(frequency * channels * TAIL_SECONDS)
    end = min(len(samples), end + tail)
    end -= end % channels
    clip = samples[:end]

    # 归一化音量；winsound 没有音量参数，只能写进 WAV
    peak = max(abs(min(clip)), abs(max(clip)))
    gain = min(TARGET_PEAK / float(peak), 6.0) if peak else 1.0
    if gain > 1.01:
        for i in range(len(clip)):
            value = int(clip[i] * gain)
            clip[i] = 32767 if value > 32767 else (-32768 if value < -32768 else value)

    with wave.open(wav, "wb") as fh:
        fh.setnchannels(channels)
        fh.setsampwidth(abs(size) // 8)
        fh.setframerate(frequency)
        fh.writeframes(clip.tobytes())

    duration = len(clip) / float(frequency * channels)
    print("[音频] %s -> %s（%.2fs，%d Hz，%d 声道，增益 %.2fx）"
          % (os.path.basename(ogg), os.path.basename(wav), duration,
             frequency, channels, gain))
    return True


def main():
    if not os.path.isdir(AUDIO_DIR):
        print("[音频] 目录不存在：%s" % AUDIO_DIR)
        return 1
    try:
        import pygame
    except ImportError:
        print("[音频] 未安装 pygame，保留现有 WAV；如需从 OGG 重新生成："
              "py -3 -m pip install pygame-ce")
        return 0

    try:
        pygame.mixer.init(frequency=44100, size=-16, channels=2, buffer=512)
    except Exception as exc:      # noqa: BLE001 - 转换失败不影响已有 WAV
        print("[音频] pygame 混音器初始化失败：%s" % exc)
        return 0

    try:
        for name in SOUND_NAMES:
            _convert_one(pygame, name)
    finally:
        pygame.mixer.quit()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
