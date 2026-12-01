"""Drive the Windows game locally and convert F12 compositor captures to PNG."""

import ctypes
from ctypes import wintypes
from contextlib import ExitStack
from pathlib import Path
import hashlib
import os
import runpy
import shutil
import subprocess
import sys
import time

from PIL import Image


BUILD = Path(__file__).resolve().parent
RELEASE = BUILD / "release_zh"
SHOTS = RELEASE / "ingame_shots"

windows = runpy.run_path(str(BUILD.parent / "smoke_zh.py"))
winapi = windows["winapi"]
client_to_screen = winapi("ClientToScreen", wintypes.BOOL, wintypes.HWND,
                         ctypes.POINTER(wintypes.POINT))
set_cursor = winapi("SetCursorPos", wintypes.BOOL, ctypes.c_int, ctypes.c_int)
set_foreground = winapi("SetForegroundWindow", wintypes.BOOL, wintypes.HWND)
foreground = winapi("GetForegroundWindow", wintypes.HWND)
mouse_event = winapi("mouse_event", None, wintypes.DWORD, wintypes.DWORD,
                     wintypes.DWORD, wintypes.DWORD, wintypes.WPARAM)
key_event = winapi("keybd_event", None, wintypes.BYTE, wintypes.BYTE,
                   wintypes.DWORD, wintypes.WPARAM)


class Game:
    def __init__(self, process, frame):
        self.process = process
        self.frame = frame
        self.hwnd = self.wait(self.find_window, "640x400 game window")
        self.hashes = set()
        set_foreground(self.hwnd)
        if foreground() != self.hwnd:
            key_event(0x12, 0, 0, 0)  # Alt permits foreground activation.
            key_event(0x12, 0, 2, 0)
            set_foreground(self.hwnd)
        self.background = foreground() != self.hwnd
        print(f"Window {self.hwnd}, foreground {foreground()}", flush=True)
        self.mouse_position = 0

    def post(self, message, wparam, lparam):
        if not windows["post_message"](self.hwnd, message, wparam, lparam):
            raise ctypes.WinError()

    def find_window(self):
        return next((hwnd for hwnd, title, w, h in windows["window_for"](self.process.pid)
                     if title == windows["TITLE"] and (w, h) == (640, 400)), None)

    def wait(self, test, label, timeout=15):
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            self.check()
            result = test()
            if result:
                return result
            time.sleep(0.025)
        raise RuntimeError(f"Timed out waiting for {label}")

    def check(self):
        if self.process.poll() is not None:
            raise RuntimeError(f"Game exited early ({self.process.returncode})")

    def move(self, x, y):
        self.mouse_position = ((y * 2 + 1) << 16) | (x * 2 + 1)
        if self.background:
            self.post(0x0200, 0, self.mouse_position)
            time.sleep(0.15)
            return
        if foreground() != self.hwnd:
            raise RuntimeError("Game lost foreground focus")
        point = wintypes.POINT(x * 2 + 1, y * 2 + 1)
        if not client_to_screen(self.hwnd, ctypes.byref(point)) or not set_cursor(point.x, point.y):
            raise ctypes.WinError()
        time.sleep(0.12)

    def button(self, flag):
        if self.background:
            message, state = {2: (0x0201, 1), 4: (0x0202, 0),
                              8: (0x0204, 2), 16: (0x0205, 0)}[flag]
            self.post(message, state, self.mouse_position)
            time.sleep(0.2)
            return
        if foreground() != self.hwnd:
            raise RuntimeError("Game lost foreground focus")
        mouse_event(flag, 0, 0, 0, 0)
        time.sleep(0.15)

    def click(self, x, y, right=False):
        self.move(x, y)
        self.button(0x08 if right else 0x02)
        self.button(0x10 if right else 0x04)

    def key(self, key):
        if self.background:
            scan = winapi("MapVirtualKeyW", wintypes.UINT, wintypes.UINT, wintypes.UINT)(key, 0)
            self.post(0x0100, key, (scan << 16) | 1)
            time.sleep(0.08)
            self.post(0x0101, key, (scan << 16) | 0xC0000001)
            return
        if foreground() != self.hwnd:
            raise RuntimeError("Game lost foreground focus")
        key_event(key, 0, 0, 0)
        time.sleep(0.08)
        key_event(key, 0, 2, 0)

    def capture(self, name):
        self.frame.unlink(missing_ok=True)
        self.key(0x7B)  # F12
        self.wait(self.frame.is_file, name)
        with Image.open(self.frame) as raw:
            image = raw.convert("RGB")
        if image.size != (640, 400):
            raise ValueError(f"{name}: unexpected dimensions {image.size}")
        digest = hashlib.sha256(image.tobytes()).hexdigest()
        if digest in self.hashes:
            raise ValueError(f"{name}: duplicate compositor frame")
        self.hashes.add(digest)
        image.save(SHOTS / name)
        print(f"PASS {name} 640x400 {digest[:16]}", flush=True)


def main():
    SHOTS.mkdir(parents=True, exist_ok=True)
    with ExitStack() as cleanup:
        runtime = [*BUILD.glob("*.dat"), BUILD / "music.bin",
                   *(path for path in (BUILD / "Data").iterdir() if path.is_file())]
        for source in runtime:
            folder = RELEASE / "DATA" if source.parent.name.lower() == "data" else RELEASE
            target = folder / source.name
            if not target.exists():
                cleanup.callback(target.unlink, missing_ok=True)
                shutil.copy2(source, target)
        frame = SHOTS / "frame.ppm"
        cleanup.callback(frame.unlink, missing_ok=True)
        cleanup.callback(frame.with_suffix(".ppm.tmp").unlink, missing_ok=True)
        with (SHOTS / "game_stdout.txt").open("wb") as output:
            options = ["-v5", "-zh", "-hmp", "-scale2", "-zh-shot-dir", "ingame_shots"]
            proc = subprocess.Popen([str(BUILD / "skull_zh.exe"), *options], cwd=RELEASE,
                                    stdout=output, stderr=subprocess.STDOUT)
            try:
                game = Game(proc, frame)
                time.sleep(1.5)
                for command in sys.argv[1:]:
                    if command.endswith(".png"):
                        game.capture(command)
                    elif command.startswith("k"):
                        game.key(int(command[1:], 16))
                    elif command.startswith("b"):
                        game.button(int(command[1:], 16))
                    else:
                        kind, x, y = command.split(",")
                        if kind == "m":
                            game.move(int(x), int(y))
                        else:
                            game.click(int(x), int(y), right=kind == "r")
                    time.sleep(0.35)
                windows["post_message"](game.hwnd, 0x0010, 0, 0)
                if proc.wait(timeout=10) != 0:
                    raise RuntimeError(f"Game shutdown failed ({proc.returncode})")
            finally:
                if proc.poll() is None:
                    proc.kill()
                    proc.wait()
                log = RELEASE / "logfile1.txt"
                if log.exists():
                    os.replace(log, SHOTS / "game.log")


if __name__ == "__main__":
    main()
