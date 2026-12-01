"""Exercise the x86 build with local copies of the game data and test lexicon."""

import ctypes
from ctypes import wintypes
from pathlib import Path
import runpy
import shutil
import subprocess
import sys
import time


BUILD = Path(__file__).resolve().parent / "build_zig"
SMOKE = BUILD / "smoke_zh"
EXE = BUILD / "skull_zh.exe"
TITLE = "\u5730\u4e0b\u57ce\u4e3b\uff12\uff1a\u9ab7\u9ac5\u5821\u4f20\u5947"


def prepare():
    shutil.copytree(BUILD / "Data", SMOKE / "Data", dirs_exist_ok=True,
                    ignore=shutil.ignore_patterns("strings.tsv", "gfx", "SKSAVE*"))
    for source in [*BUILD.glob("*.dat"), BUILD / "music.bin"]:
        shutil.copy2(source, SMOKE / source.name)
    raw = SMOKE / "test-indices.raw"
    raw.write_bytes(bytes((0, 1, 15, 3, 4, 5)))
    subprocess.run([sys.executable, str(BUILD.parent / "build_zh_image.py"), str(raw),
                    str(SMOKE / "DATA/zh_cn/gfx/FE_FE_01.zhimg"), "3", "2",
                    "--bpp", "4"], check=True)


def verify_pe():
    pe_imports = runpy.run_path(str(BUILD / "check_pe.py"))["pe_imports"]
    imports = pe_imports(EXE)
    baseline = BUILD / "skull_baseline.exe"
    dlls = {name for name in imports if name.startswith("alleg")}
    if baseline.exists():
        previous = pe_imports(baseline)
        assert {name for name in previous if name.startswith("alleg")} == dlls
        for name in dlls:
            assert previous[name] <= imports[name]
    for name in dlls:
        pe_imports(BUILD / name)
    assert imports["alleg42.dll"] == {1383, 417, 721, 179, 462, 579}
    print("PASS x86 PE32 and original Allegro DLL imports")


user = ctypes.WinDLL("user32")
window_callback = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)


def winapi(name, result, *types):
    function = getattr(user, name)
    function.restype = result
    function.argtypes = types
    return function


enum_windows = winapi("EnumWindows", wintypes.BOOL, window_callback, wintypes.LPARAM)
window_pid = winapi("GetWindowThreadProcessId", wintypes.DWORD,
                    wintypes.HWND, ctypes.POINTER(wintypes.DWORD))
window_title = winapi("GetWindowTextW", ctypes.c_int, wintypes.HWND,
                      wintypes.LPWSTR, ctypes.c_int)
window_rect = winapi("GetClientRect", wintypes.BOOL, wintypes.HWND,
                     ctypes.POINTER(wintypes.RECT))
visible_window = winapi("IsWindowVisible", wintypes.BOOL, wintypes.HWND)
post_message = winapi("PostMessageW", wintypes.BOOL, wintypes.HWND,
                      wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM)


def window_for(pid):
    windows = []

    @window_callback
    def visit(hwnd, _):
        owner = wintypes.DWORD()
        window_pid(hwnd, ctypes.byref(owner))
        if owner.value == pid and visible_window(hwnd):
            title = ctypes.create_unicode_buffer(128)
            rect = wintypes.RECT()
            window_title(hwnd, title, len(title))
            if window_rect(hwnd, ctypes.byref(rect)):
                windows.append((hwnd, title.value, rect.right, rect.bottom))
        return True

    enum_windows(visit, 0)
    return windows


def launch(label, args, size, chinese):
    log = SMOKE / "logfile1.txt"
    with (SMOKE / f"{label}.stdout.txt").open("wb") as output:
        proc = subprocess.Popen([str(EXE), *args], cwd=SMOKE, stdout=output,
                                stderr=subprocess.STDOUT)
        try:
            timeout = time.monotonic() + 15
            matched = []
            observed = []
            while time.monotonic() < timeout and proc.poll() is None:
                observed = window_for(proc.pid)
                matches = [window for window in observed
                           if window[2:] == size and (window[1] == TITLE) == chinese]
                if matches:
                    matched = matches
                    break
                time.sleep(0.1)
            assert matched, f"no expected {size} window, exit={proc.poll()}, saw {ascii(observed)}"
            hwnd = matched[0][0]
            time.sleep(2)
            assert proc.poll() is None, f"game exited during startup ({proc.returncode})"
            post_message(hwnd, 0x0010, 0, 0)  # WM_CLOSE
            assert proc.wait(timeout=10) == 0, "game did not shut down cleanly"
        finally:
            if proc.poll() is None:
                proc.kill()
                proc.wait()
            if log.exists():
                shutil.copyfile(log, SMOKE / f"{label}.log")
    result = (SMOKE / f"{label}.log").read_bytes()
    assert b"DM2_SHOW_MENU_SCREEN" in result, "game did not initialize its main menu"
    assert (b"keyed=8 originals=2 rejected=0" in result) == chinese
    print(f"PASS {label} {size[0]}x{size[1]} main menu and clean shutdown")


def main():
    prepare()
    verify_pe()
    result = subprocess.run([str(EXE), "-v5", "-zh", "-hmp", "-zh-selftest"],
                            cwd=SMOKE, check=False, timeout=15)
    log = SMOKE / "logfile1.txt"
    shutil.copyfile(log, SMOKE / "selftest.log")
    print(log.read_text(encoding="ascii"), end="")
    result.check_returncode()
    launch("zh-scale2", ["-v5", "-zh", "-hmp"], (640, 400), True)
    launch("zh-scale3", ["-v5", "-scale3", "-hmp"], (960, 600), True)
    launch("en-scale2", ["-v5", "-en", "-hmp", "-scale2"], (640, 400), False)


if __name__ == "__main__":
    main()
