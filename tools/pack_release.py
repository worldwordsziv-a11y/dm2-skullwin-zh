"""Pack the complete Chinese overlay from local V5 assets and optionally verify startup."""

import argparse
from contextlib import ExitStack
from functools import lru_cache
import json
from pathlib import Path
import runpy
import shutil
import struct
import subprocess
import sys
import time

from PIL import Image, ImageChops

BUILD = Path(__file__).resolve().parent
RELEASE = BUILD / "release_zh"
OUTPUT = RELEASE / "DATA" / "zh_cn"
REFERENCE = Path("D:/game/skproject/SKULLWIN/DATA")
TOOLS = Path("D:/Codextool/skproject-tools")
EXE = BUILD / "skull_zh.exe"
SPRITES = {
    (5, 0, 4): (320, 200),
    (5, 0, 1): (320, 200),
    (7, 0, 0): (224, 136),
    (7, 0, 6): (34, 9),
    (7, 0, 7): (46, 9),
    (7, 0, 8): (51, 9),
}
CREDITS = (5, 0, 1)
CREDITS_ALIAS = (6, 0, 1)
MASKED = {(7, 0, item) for item in (6, 7, 8)}
LOAD = {"07/00/1E": "负重", "1A/0F/00": "载入", "1A/80/00": "载入"}
HERO_NAMES = {
    "ALIAI": "阿莱娅",
    "ALIAI MON": "阿莱娅·蒙",
    "KOL": "科尔",
    "KOL DEL TAC": "科尔·德尔·塔克",
    "ANDERS": "安德斯",
    "ANDERS LIGHT WIELDER": "执光者安德斯",
    "HET": "赫特",
    "HET FARVIL": "赫特·法维尔",
    "EQUUS": "埃奎斯",
    "GRAEN": "格雷恩",
    "GRAEN OZBOR": "格雷恩·奥兹博",
    "CLETUS": "克莱图斯",
    "BANE": "贝恩",
    "BANE BLADE CLEAVER": "断刃者贝恩",
    "ODO": "奥多",
    "ODO ALU KAILO": "奥多·阿卢·凯洛",
    "CORDAIN": "科尔丹",
    "CORDAIN DAWNKEEPER": "守曦者科尔丹",
    "TRESA": "特蕾萨",
    "TRESA VULPES": "特蕾萨·武尔佩斯",
    "SERI": "塞莉",
    "SERI FLAMEHAIR": "焰发塞莉",
    "UGGO": "乌戈",
    "UGGO THE MAD": "狂人乌戈",
    "JAROD": "贾罗德",
    "JAROD NIGHTWIELDER": "御夜者贾罗德",
    "TORHAM": "托尔汉姆",
    "TORHAM ZED": "托尔汉姆·泽德",
    "SAROS": "萨罗斯",
    "SAROS SHADOW FOLLOWER": "逐影者萨罗斯",
}


def resource_key(key, separator="/"):
    return separator.join(f"{value:02X}" for value in key)


def pack_strings(extractor, graphics, font):
    dungeon = extractor["Dungeon"]((REFERENCE / "DUNGEON.DAT").read_bytes())
    source = TOOLS / "translated" / "all_translations.json"
    catalog = json.loads(source.read_text(encoding="utf-8"))
    keyed, walls = {}, {}
    for row in catalog:
        original = row["decoded_text"]
        overrides = {key.upper(): value for key, value in row.get("key_translations", {}).items()}
        for entry in row["keys"]:
            key = resource_key(tuple(entry[field] for field in ("cat", "sub", "item")))
            if key in keyed or original != extractor["escaped"](graphics.text[entry["resource_index"]]):
                raise ValueError(f"Duplicate or mismatched GDAT text {key}")
            keyed[key] = (original, overrides.get(key, row["zh_text"]))
        if not row["keys"]:
            if row["source"] != "DUNGEON.DAT" or original in walls:
                raise ValueError(f"Invalid standalone wall text {row['id']}")
            wall, _ = extractor["decode_dungeon_text"](dungeon.words, row["text_offset_word"])
            if original != extractor["escaped"](wall):
                raise ValueError(f"Wall text differs from DUNGEON.DAT at {row['id']}")
            walls[original] = row["zh_text"]
    if len(keyed) != 689 or len(walls) != 1 or any(keyed[k][1] != v for k, v in LOAD.items()):
        raise ValueError("Unexpected catalog counts or contextual LOAD translations")

    lines = ["key\toriginal\ttranslation"]
    rows = [(key, original, value) for key, (original, value) in sorted(keyed.items())]
    rows.extend(("", original, value) for original, value in walls.items())
    rows.extend(("", original, value) for original, value in sorted(HERO_NAMES.items()))
    for key, original, value in rows:
        if any(control in original + value for control in "\t\n\r\x00") or not value:
            raise ValueError(f"Unescaped control or empty field in {key or original}")
        lines.append(f"{key}\t{original}\t{value}")
    tsv = "\n".join(lines) + "\n"
    magic, glyph_count = struct.unpack_from("<4sI", font)
    if magic != b"ZHF1" or len(font) != 8 + glyph_count * 28:
        raise ValueError("Invalid font12.bin header or length")
    glyphs = {entry[0] for entry in struct.iter_unpack("<I24x", font[8:])}
    required = {ord(char) for char in tsv if not char.isascii()}
    missing = required - glyphs
    print(f"strings.tsv: {len(keyed)} GDAT keys, {len(walls)} exact wall match, "
          f"{len(required)} non-ASCII codepoints, {len(missing)} missing")
    if missing:
        raise ValueError("Missing font glyphs: " + " ".join(f"U+{cp:04X}" for cp in sorted(missing)))
    return tsv


def select_image(graphics, key):
    matches = [entry.value for entry in graphics.entries
               if (entry.cat, entry.sub, entry.item) == key and entry.type == 1
               and entry.lang in (0, 0x10, 0xF0)]
    if len(matches) > 1:
        raise ValueError(f"Ambiguous English GDAT image {resource_key(key)}")
    return matches[0] if matches else None


def pack_image(extractor, graphics, key, dimensions, palette, index):
    raw = graphics.resource(index)
    width, height, eight_bit = extractor["image_size"](raw)
    if dimensions != (width, height):
        raise ValueError(f"Unexpected dimensions in GDAT image {index}")
    global_indices = bytes(range(256)) if eight_bit else raw[-16:]
    colors = [palette[i] for i in global_indices]
    bpp = 8 if eight_bit else 4
    stem = resource_key(key, "_")
    path = TOOLS / "zh_ui_pngs" / f"{stem}_zh_2x.png"

    @lru_cache(maxsize=None)
    def nearest(rgb):
        return min(range(len(colors)), key=lambda i: sum(
            (a - b) ** 2 for a, b in zip(rgb, colors[i])))

    size = (width * 2, height * 2)
    with Image.open(path) as image:
        if image.size != size:
            raise ValueError(f"{path.name} has size {image.size}, expected {size}")
        indices = image.tobytes() if image.mode == "P" else [-1] * (size[0] * size[1])
        pixels, mask = bytearray(), bytearray()
        for candidate, (r, g, b, alpha) in zip(indices, image.convert("RGBA").get_flattened_data()):
            if alpha not in (0, 255):
                raise ValueError(f"{path.name} contains partial alpha")
            rgb = (r, g, b)
            if alpha == 0:
                pixels.append(0)
            elif eight_bit and candidate >= 0 and palette[candidate] == rgb:
                pixels.append(candidate)
            elif candidate in global_indices and palette[candidate] == rgb:
                pixels.append(global_indices.index(candidate))
            else:
                pixels.append(nearest(rgb))
            mask.append(int(alpha == 255))
    has_mask = key in MASKED
    if has_mask != (0 in mask) or 1 not in mask:
        raise ValueError(f"Unexpected opacity in {path.name}")
    print(f"{stem}.zhimg: GDAT #{index}, {size[0]}x{size[1]}, {bpp}-bit, "
          f"{mask.count(0)} transparent pixels")
    return struct.pack("<4sHHBB", b"ZHI2", *size, bpp, has_mask) + (
        mask + pixels if has_mask else pixels)


def pack():
    extractor = runpy.run_path(str(TOOLS / "extract_texts.py"))
    graphics = extractor["Graphics"]((REFERENCE / "GRAPHICS.DAT").read_bytes())
    palette_entry, = [entry for entry in graphics.entries
                      if (entry.cat, entry.sub, entry.type, entry.item) == (1, 0, 9, 0xFE)]
    raw = graphics.resource(palette_entry.value)
    if len(raw) != 1024 or raw[::4] != bytes(range(256)):
        raise ValueError("Unexpected GDAT system palette layout")
    palette = tuple(row[1:] for row in struct.iter_unpack("4B", raw))
    font = BUILD / "Data" / "zh_cn" / "font12.bin"
    tsv = pack_strings(extractor, graphics, font.read_bytes())
    indices = {key: select_image(graphics, key) for key in SPRITES}
    if None in indices.values():
        raise ValueError("A required English GDAT image is missing")
    images = {key: pack_image(extractor, graphics, key, dimensions, palette, indices[key])
              for key, dimensions in SPRITES.items()}
    if select_image(graphics, CREDITS_ALIAS) == indices[CREDITS]:
        images[CREDITS_ALIAS] = images[CREDITS]
        print("06_00_01.zhimg: shared credits image")

    (OUTPUT / "gfx").mkdir(parents=True, exist_ok=True)
    (OUTPUT / "strings.tsv").write_text(tsv, encoding="utf-8", newline="\n")
    shutil.copyfile(font, OUTPUT / font.name)
    for key, payload in images.items():
        (OUTPUT / "gfx" / f"{resource_key(key, '_')}.zhimg").write_bytes(payload)
    return images[(5, 0, 4)][10:], palette


def smoke_frame(scale, smoke, capture):
    size = (320 * scale, 200 * scale)
    args = [str(EXE), "-v5", "-zh", "-hmp", f"-scale{scale}", "-zh-dump-menu"]
    if capture.exists():
        capture.unlink()
    with subprocess.Popen(args, cwd=RELEASE, stdout=subprocess.DEVNULL) as process:
        try:
            deadline = time.monotonic() + 15
            while process.poll() is None and time.monotonic() < deadline:
                windows = [window for window in smoke["window_for"](process.pid)
                           if window[1] == smoke["TITLE"] and window[2:] == size]
                if windows and capture.exists():
                    try:
                        with Image.open(capture) as image:
                            frame = image.copy()
                    except OSError:
                        time.sleep(0.1)
                        continue
                    if frame.size != size:
                        raise ValueError(f"Unexpected captured size {frame.size}")
                    if not smoke["post_message"](windows[0][0], 0x0010, 0, 0):
                        raise RuntimeError("Could not close the smoke-test window")
                    if process.wait(timeout=10) != 0:
                        raise RuntimeError(f"Game exited with {process.returncode}")
                    return frame
                time.sleep(0.1)
            raise RuntimeError(f"No {size} main menu frame, exit={process.poll()}")
        finally:
            if process.poll() is None:
                process.kill()
                process.wait()


def verify(title, palette):
    smoke = runpy.run_path(str(BUILD.parent / "smoke_zh.py"))
    smoke["verify_pe"]()
    log = RELEASE / "logfile1.txt"
    capture = RELEASE / "menu-frame.ppm"
    with ExitStack() as cleanup:
        for target in (capture, log):
            if target.exists():
                raise FileExistsError(target)
            cleanup.callback(target.unlink, missing_ok=True)
        shutil_sources = [*BUILD.glob("*.dat"), BUILD / "music.bin",
                          *(path for path in (BUILD / "Data").iterdir() if path.is_file())]
        for source in shutil_sources:
            folder = RELEASE / "DATA" if source.parent.name == "Data" else RELEASE
            target = folder / source.name
            if not target.exists():
                cleanup.callback(target.unlink, missing_ok=True)
                shutil.copy2(source, target)
        result = subprocess.run([str(EXE), "-zh", "-zh-selftest"], cwd=RELEASE, timeout=15)
        print(log.read_text(encoding="ascii"), end="")
        result.check_returncode()
        # The driver truncates to six bits, expands to eight, then fades to 999/1000.
        display_palette = bytes(int((v >> 2) * (255.0 / 63.0) * 0.999)
                                for rgb in palette for v in rgb)
        expected = Image.frombytes("P", (640, 400), title)
        expected.putpalette(display_palette)
        expected = expected.convert("RGB")
        for scale in (2, 3):
            frame = smoke_frame(scale, smoke, capture)
            engine_log = log.read_bytes()
            if f"keyed=689 originals={1 + len(HERO_NAMES)} rejected=0".encode("ascii") not in engine_log or b"DM2_SHOW_MENU_SCREEN" not in engine_log:
                raise RuntimeError("Game did not reach the main menu with the complete catalog")
            # The presenter selects each source column and row with integer division.
            reference = expected if scale == 2 else Image.frombytes(
                "RGB", frame.size,
                b"".join(bytes(expected.getpixel((x * 2 // scale, y * 2 // scale)))
                         for y in range(frame.height) for x in range(frame.width)))
            difference = ImageChops.difference(frame, reference).getbbox()
            if difference:
                raise ValueError(f"Title frame differs from the ZHI2 composite at {difference}")
            if scale == 2:
                frame.save(RELEASE / "verify_title.png")
            print(f"PASS {frame.width}x{frame.height} main menu matches the ZHI2 frame pixel for pixel")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", action="store_true", help="run the built engine and capture the menu")
    args = parser.parse_args()
    packed = pack()
    if args.verify:
        verify(*packed)
