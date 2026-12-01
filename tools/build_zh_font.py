"""Compile Fusion Pixel BDF into the SKULLWIN ZHF1 bitmap format."""

import argparse
import ctypes
from ctypes import wintypes
from pathlib import Path
import struct


DEFAULT_BDF = Path(
    "D:/Codextool/FontTools/fusion-pixel-12px/12px-monospaced-bdf/"
    "fusion-pixel-12px-monospaced-zh_hans.bdf"
)


def glyphs_from_bdf(path):
    glyphs = {}
    in_bitmap = False
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.startswith("STARTCHAR "):
            codepoint, box, rows = -1, None, []
        elif line.startswith("ENCODING "):
            codepoint = int(line.split()[1])
        elif line.startswith("BBX "):
            box = tuple(map(int, line.split()[1:]))
        elif line == "BITMAP":
            in_bitmap = True
        elif line == "ENDCHAR":
            in_bitmap = False
            if codepoint < 0:
                continue
            width, height, left, bottom = box
            if len(rows) != height:
                raise ValueError(f"Incorrect row count for U+{codepoint:04X}")
            glyph = [0] * 12
            for y, row in enumerate(rows):
                target_y = 10 - bottom - height + y
                if 0 <= target_y < 12:
                    bits = int(row, 16)
                    for x in range(width):
                        target_x = left + x
                        if 0 <= target_x < 12 and bits & (1 << (len(row) * 4 - 1 - x)):
                            glyph[target_y] |= 0x8000 >> target_x
            glyphs[codepoint] = struct.pack("<12H", *glyph)
        elif in_bitmap:
            rows.append(line)
    return glyphs


def windows_glyphs(codepoints):
    """Fill GB2312 gaps with 1-bit SimSun glyphs from the local Windows font."""
    class Metrics(ctypes.Structure):
        _fields_ = [("width", wintypes.UINT), ("height", wintypes.UINT),
                    ("origin", wintypes.POINT), ("advance_x", ctypes.c_short),
                    ("advance_y", ctypes.c_short)]

    gdi = ctypes.WinDLL("gdi32")

    def api(name, result, *arguments):
        function = getattr(gdi, name)
        function.restype = result
        function.argtypes = arguments
        return function

    handle, integer, pointer = ctypes.c_void_p, ctypes.c_int, ctypes.c_void_p
    dc = api("CreateCompatibleDC", handle, handle)(None)
    create_font = api("CreateFontW", handle, *([integer] * 5),
                      *([wintypes.DWORD] * 8), wintypes.LPCWSTR)
    font = create_font(-12, 0, 0, 0, 400, 0, 0, 0, 134, 0, 0, 3, 0, "SimSun")
    select = api("SelectObject", handle, handle, handle)
    old_font = select(dc, font)
    face = ctypes.create_unicode_buffer(64)
    get_face = api("GetTextFaceW", integer, handle, integer, wintypes.LPWSTR)
    indices = api("GetGlyphIndicesW", wintypes.DWORD,
                  handle, wintypes.LPCWSTR, integer, pointer, wintypes.DWORD)
    outline = api("GetGlyphOutlineW", wintypes.DWORD,
                  handle, wintypes.UINT, wintypes.UINT, pointer,
                  wintypes.DWORD, pointer, pointer)
    # MAT2 identity, FIXED fields store fract before value.
    matrix = (ctypes.c_short * 8)(0, 1, 0, 0, 0, 0, 0, 1)
    glyphs = {}
    try:
        if not get_face(dc, len(face), face) or face.value.lower() not in ("simsun", "\u5b8b\u4f53"):
            raise ValueError("The local SimSun fallback font is unavailable")
        for codepoint in sorted(codepoints):
            index = wintypes.WORD()
            if indices(dc, chr(codepoint), 1, ctypes.byref(index), 1) != 1 or index.value == 0xFFFF:
                continue
            metrics = Metrics()
            size = outline(dc, index.value, 0x81, ctypes.byref(metrics), 0, None, matrix)
            if size == 0xFFFFFFFF:
                continue
            bits = ctypes.create_string_buffer(size)
            if size and outline(dc, index.value, 0x81, ctypes.byref(metrics), size, bits, matrix) != size:
                continue
            pitch = ((metrics.width + 31) // 32) * 4
            rows = [0] * 12
            for y in range(metrics.height):
                target_y = 10 - metrics.origin.y + y
                if 0 <= target_y < 12:
                    for x in range(metrics.width):
                        target_x = metrics.origin.x + x
                        if 0 <= target_x < 12 and bits.raw[y * pitch + x // 8] & (0x80 >> (x % 8)):
                            rows[target_y] |= 0x8000 >> target_x
            glyphs[codepoint] = struct.pack("<12H", *rows)
    finally:
        select(dc, old_font)
        api("DeleteObject", wintypes.BOOL, handle)(font)
        api("DeleteDC", wintypes.BOOL, handle)(dc)
    return glyphs


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bdf", type=Path, default=DEFAULT_BDF)
    parser.add_argument("--output", type=Path, default=Path("build_zig/Data/zh_cn/font12.bin"))
    args = parser.parse_args()
    glyphs = glyphs_from_bdf(args.bdf)
    required = set(range(0xFF01, 0xFF5F)) | {0x3000, 0x3001, 0x3002}
    for high in range(0xA1, 0xF8):
        for low in range(0xA1, 0xFF):
            char = bytes((high, low)).decode("gb2312", errors="ignore")
            if char:
                required.add(ord(char))
    fallback = windows_glyphs(required - glyphs.keys()) if required - glyphs.keys() else {}
    glyphs.update(fallback)
    missing = required - glyphs.keys()
    if missing:
        raise ValueError(f"{len(missing)} required glyphs missing, first U+{min(missing):04X}")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("wb") as output:
        output.write(struct.pack("<4sI", b"ZHF1", len(glyphs)))
        for codepoint, bitmap in sorted(glyphs.items()):
            output.write(struct.pack("<I", codepoint))
            output.write(bitmap)
    print(f"{args.output}: {len(glyphs)} glyphs ({len(fallback)} SimSun fallbacks)")


if __name__ == "__main__":
    main()
