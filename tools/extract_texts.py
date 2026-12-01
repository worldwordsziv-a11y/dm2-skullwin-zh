"""Extract the local SKULLWIN V5 PC-DOS localization assets (Python + Pillow)."""

from __future__ import annotations

import argparse
import csv
import json
import re
from collections import Counter, defaultdict
from dataclasses import dataclass
from itertools import accumulate
from pathlib import Path
from struct import iter_unpack, unpack_from

from PIL import Image


DEFAULT_DATA = Path("D:/game/skproject/SKULLWIN/DATA")
ENGLISH_FLAGS = {0x00, 0x10, 0xF0}
ACTION = re.compile(r":[A-Z]{2}[+-]?\d+(?:[A-Z]{2}[+-]?\d+)*\Z")
TECHNICAL = re.compile(r"(?:[A-Z]\d+(?:-[A-Z]?\d+)?\s*)+\Z")
UI_CATEGORIES = {
    0x01: "interface",
    0x05: "title",
    0x06: "credits",
    0x07: "character_sheet",
    0x12: "scroll_interface",
    0x1A: "dialogue",
}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def escaped(value):
    """Keep engine control bytes readable, including in a one-line TSV row."""
    controls = {"\n": r"\n", "\r": r"\r", "\t": r"\t", "\\": r"\\"}
    return "".join(
        controls.get(ch, ch if ch.isprintable() else f"\\x{ord(ch):02x}")
        for ch in value
    )


@dataclass(frozen=True)
class Entry:
    cat: int
    sub: int
    type: int
    item: int
    flag: int
    extra: int
    value: int

    @property
    def lang(self):
        return self.flag & 0xF0

    def key(self):
        return dict(cat=self.cat, sub=self.sub, type=self.type, item=self.item,
                    lang_flag=self.lang, flag=self.flag, extra_flag=self.extra,
                    resource_index=self.value)


class Graphics:
    def __init__(self, data):
        self.data = data
        version, count, directory_size = unpack_from("<HHI", data)
        require(version == 0x8005, f"Unsupported GDAT version {version:#06x}")
        lengths = (directory_size, *unpack_from(f"<{count - 1}H", data, 8))
        self.offsets = list(accumulate(lengths, initial=6 + count * 2))
        require(self.offsets[-1] == len(data), "GDAT resource lengths do not cover the file")
        directory = self.resource(0)
        signature, entries, reserved, fields = unpack_from(">HHBB", directory)
        require(signature == 0x8001 and reserved == 0 and fields == 7,
                "Unexpected GDAT directory schema")
        require(directory[6:20] == b"T\x01I\x01D\x01S\x01F\x01G\x01P\x02",
                "Unexpected GDAT directory fields")
        require(len(directory) == 20 + entries * 8, "GDAT directory length mismatch")
        self.entries = [Entry(*row) for row in iter_unpack(">6BH", directory[20:])]
        self.text = {}
        for entry in self.entries:
            if entry.type == 5 and entry.value not in self.text:
                raw = self.resource(entry.value)
                payload = bytes((~byte - index) & 255 for index, byte in enumerate(raw))
                require(payload.endswith(b"\0") and payload.count(0) == 1,
                        f"Invalid GDAT text terminator at resource {entry.value}")
                self.text[entry.value] = payload[:-1].decode("ascii")

    def resource(self, index):
        start, end = self.offsets[index:index + 2]
        return self.data[start:end]

    def english_texts(self):
        unique = {}
        lookup = {}
        for entry in self.entries:
            if entry.type != 5 or entry.lang not in ENGLISH_FLAGS:
                continue
            original = self.text[entry.value]
            if original not in unique:
                command = ACTION.search(original)
                display = original[:command.start()] if command else original
                params = command.group() if command else ""
                plain = re.sub(r"[\x00-\x1f\x7f]", "", display).strip()
                skip = not plain or not any(ch.isalpha() for ch in plain) or (
                    not command and bool(TECHNICAL.fullmatch(plain))
                )
                unique[original] = {
                    "id": len(unique) + 1, "cat": entry.cat, "sub": entry.sub,
                    "item": entry.item, "flag": entry.flag,
                    "raw_hex": self.resource(entry.value).hex(),
                    "decoded_text": escaped(original),
                    "is_command_with_params": bool(command),
                    "display_part": escaped(display), "param_part": escaped(params),
                    "skip": skip, "keys": [],
                }
            record = unique[original]
            record["keys"].append(entry.key())
            lookup[entry.cat, entry.sub, entry.item, entry.lang] = record
        return list(unique.values()), lookup


def image_size(raw):
    width, height = unpack_from("<HH", raw)
    return width & 0x3FF, height & 0x3FF, height >> 10 == 31


def decode_4bit(raw, width, height):
    # The low three bits select six preset colors, copy-above, or literal.
    # The high bit introduces an extended run length.
    nibbles = iter(nibble for byte in raw[4:] for nibble in (byte >> 4, byte & 15))
    presets = [next(nibbles) for _ in range(6)]
    pixels = bytearray()
    size = width * height
    while len(pixels) < size:
        opcode = next(nibbles)
        color = opcode & 7
        literal = next(nibbles) if color == 7 else None
        count = 1
        if opcode & 8:
            count = next(nibbles) + 2
            if count == 17:
                count = (next(nibbles) << 4 | next(nibbles)) + 17
                if count == 272:
                    count = 0
                    for _ in range(4):
                        count = count << 4 | next(nibbles)
        require(0 < count <= size - len(pixels), "4-bit run exceeds dimensions")
        if color == 6:
            require(len(pixels) >= width, "4-bit copy precedes the first row")
            for _ in range(count):
                pixels.append(pixels[-width])
        else:
            pixels.extend(bytes([literal if color == 7 else presets[color]]) * count)
    return bytes(pixels)


def decode_8bit(raw, width, height):
    # V5 codecs 2 and 3 use the same LZSS token layout with different
    # allocations of bits for the distance and length.
    codec = raw[6]
    require(codec in (2, 3), f"Unsupported 8-bit codec {codec}")
    length_bits = codec + 2
    length_mask = (1 << length_bits) - 1
    cursor = 8
    pixels = bytearray()
    while cursor < len(raw):
        flags = raw[cursor]
        cursor += 1
        for bit in range(8):
            if cursor == len(raw):
                break
            if flags & (1 << bit):
                pixels.append(raw[cursor])
                cursor += 1
            else:
                if cursor + 1 == len(raw):
                    cursor = len(raw)
                    break
                low, high = raw[cursor:cursor + 2]
                cursor += 2
                distance = high << (8 - length_bits) | low >> length_bits
                count = (low & length_mask) + 3
                require(0 < distance <= len(pixels), "Invalid 8-bit LZSS backreference")
                for _ in range(count):
                    pixels.append(pixels[-distance])
    require(len(pixels) == width * height, f"8-bit pixel count {len(pixels)} != {width * height}")
    return bytes(pixels)


def indexed_image(width, height, pixels, palette):
    image = Image.frombytes("P", (width, height), pixels)
    image.putpalette(palette)
    return image


def export_ui(graphics, output):
    folder = output / "ui_sprites"
    folder.mkdir(exist_ok=True)
    palette_entry, = [e for e in graphics.entries
                      if (e.cat, e.sub, e.type, e.item) == (1, 0, 9, 0xFE)]
    irgb = graphics.resource(palette_entry.value)
    require(len(irgb) == 1024 and irgb[::4] == bytes(range(256)),
            "Unexpected interface palette layout")
    palette = bytes(v for i, v in enumerate(irgb) if i % 4 != 0)
    candidates = {}
    for e in graphics.entries:
        if e.type != 1 or (e.cat not in UI_CATEGORIES and e.lang != 0x10):
            continue
        raw = graphics.resource(e.value)
        width, height, eight_bit = image_size(raw)
        category = UI_CATEGORIES.get(e.cat, "other_localized_image")
        rune_strip = (e.cat, e.sub) == (0x01, 0x06) and e.item < 4
        if rune_strip:
            category = "rune_glyphs"
        record = candidates.setdefault(e.value, {
            "resource_index": e.value, "width": width, "height": height,
            "encoding": f"8-bit codec {raw[6]}" if eight_bit else "4-bit RLE",
            "categories": [], "keys": [], "png": None,
        })
        if category not in record["categories"]:
            record["categories"].append(category)
        record["keys"].append(e.key())
        if e.cat == 5 and e.sub == 0 and e.item in (1, 4):
            record["role"] = "credits" if e.item == 1 else "title_menu"
        if record["png"] is None and (e.lang == 0x10 or width * height >= 4000 or rune_strip):
            record["png"] = f"ui_sprites/{e.cat:02x}_{e.sub:02x}_{e.item:02x}_{e.flag:02x}_{e.value:04d}.png"
    for index, record in candidates.items():
        if not record["png"]:
            continue
        raw = graphics.resource(index)
        width, height, eight_bit = image_size(raw)
        if eight_bit:
            pixels = decode_8bit(raw, width, height)
            record["palette"] = "GDAT 01/00/09/FE system RGB"
        else:
            pixels = decode_4bit(raw, width, height)
            local_to_global = raw[-16:]
            pixels = pixels.translate(local_to_global + bytes(range(16, 256)))
            record["palette"] = "Embedded 16 indices into GDAT 01/00/09/FE system RGB"
        indexed_image(width, height, pixels, palette).save(output / record["png"])

    fonts = []
    for e in graphics.entries:
        if (e.cat, e.sub, e.type, e.item) != (1, 0, 7, 0):
            continue
        raw = graphics.resource(e.value)
        require(len(raw) == 128 * 6, "Unexpected Latin font size")
        width, height = 16 * 6, 8 * 6
        pixels = bytearray(width * height)
        for char in range(128):
            x, y = (char % 16) * 6, (char // 16) * 6
            for row in range(6):
                for col in range(5):
                    pixels[(y + row) * width + x + col] = (
                        255 if raw[row * 128 + char] & (16 >> col) else 0
                    )
        filename = f"ui_sprites/font_latin_6x6_{e.value:04d}.png"
        Image.frombytes("L", (width, height), bytes(pixels)).save(output / filename)
        fonts.append({
            "resource_index": e.value, "width": width, "height": height,
            "glyph_width": 6, "glyph_height": 6, "glyph_count": 128,
            "encoding": "1-bit glyph rows", "categories": ["font"],
            "keys": [e.key()], "png": filename,
        })
    records = [*candidates.values(), *fonts]
    return {
        "selection": "English (flag & 0xF0 == 0x10), at least 4000 pixels, or Latin/rune glyphs",
        "candidate_count": len(records),
        "png_count": sum(bool(r["png"]) for r in records),
        "categories": dict(Counter(c for r in records for c in r["categories"])),
        "png_categories": dict(Counter(c for r in records if r["png"] for c in r["categories"])),
        "sprites": records,
    }


@dataclass(frozen=True)
class DungeonMap:
    offset: int
    width: int
    height: int
    origin_x: int
    origin_y: int


DB_SIZES = (4, 6, 4, 8, 16, 4, 4, 4, 4, 8, 4, 0, 0, 0, 8, 4)


class Dungeon:
    def __init__(self, data):
        self.data = data
        (self.seed, map_bytes, maps, self.text_words, self.start_position,
         object_words, *counts) = unpack_from("<22H", data)
        self.maps = []
        for i in range(maps & 0xFF):
            offset, _, _, origin, size, _, _, _ = unpack_from("<8H", data, 44 + i * 16)
            self.maps.append(DungeonMap(offset, (size >> 6 & 31) + 1, (size >> 11 & 31) + 1,
                                        origin & 255, origin >> 8))
        cursor = 44 + len(self.maps) * 16
        column_count = sum(m.width for m in self.maps)
        columns = unpack_from(f"<{column_count}H", data, cursor)
        cursor += column_count * 2
        objects = unpack_from(f"<{object_words}H", data, cursor)
        cursor += object_words * 2
        self.words = unpack_from(f"<{self.text_words}H", data, cursor)
        cursor += self.text_words * 2
        self.databases = []
        self.db_offsets = []
        for count, size in zip(counts, DB_SIZES):
            require(size or not count, "Unexpected nonempty dungeon database")
            self.db_offsets.append(cursor)
            self.databases.append([data[cursor + i * size:cursor + (i + 1) * size]
                                   for i in range(count)])
            cursor += count * size
        require(len(data) - cursor - map_bytes in (0, 2), "Dungeon section sizes do not match")
        self.placements, self.tile_chains = self.locate_records(cursor, columns, objects)

    def locate_records(self, tile_start, columns, objects):
        placements = defaultdict(list)
        tile_chains = {}
        column = 0
        for map_index, m in enumerate(self.maps):
            for x in range(m.width):
                object_index = columns[column]
                column += 1
                for y in range(m.height):
                    tile = self.data[tile_start + m.offset + x * m.height + y]
                    if not tile & 0x10:
                        continue
                    link = objects[object_index]
                    object_index += 1
                    location = dict(map=map_index, x=x, y=y, tile_type=tile >> 5)
                    chain = []
                    while link not in (0xFFFE, 0xFFFF):
                        db, index = (link >> 10) & 15, link & 1023
                        require((db, index) not in chain, "Cycle in dungeon tile object list")
                        chain.append((db, index))
                        placements[db, index].append({**location, "side": link >> 14})
                        link, = unpack_from("<H", self.databases[db][index])
                    tile_chains[map_index, x, y] = chain
                if column < len(columns):
                    require(object_index == columns[column], "Dungeon column object count mismatch")
        return placements, tile_chains

    def reference(self, db, index, **fields):
        raw = self.databases[db][index]
        return {
            "db": db, "index": index, "file_offset": self.db_offsets[db] + index * len(raw),
            "record_hex": raw.hex(), "locations": self.placements[db, index], **fields,
        }


def decode_dungeon_text(words, offset):
    # Code 29 selects the 2-byte table at 0x4DC0C0 in the V5 engine.
    # Code 30 selects the 8-byte table. This dungeon uses only table 29.
    alphabet = "ABCDEFGHIJKLMNOPQRSTUVWXYZ .\n"
    extensions = {29: "abcdefghijklmnopqrstuvwx01234567", 30: "xy"}
    parts = []
    extension = None
    for index in range(offset, len(words)):
        for shift in (10, 5, 0):
            code = (words[index] >> shift) & 31
            if extension is not None:
                require(code < len(extensions[extension]),
                        f"Unsupported dungeon text extension {extension}/{code}")
                parts.append(extensions[extension][code])
                extension = None
            elif code == 31:
                return "".join(parts), index + 1
            elif code >= 29:
                extension = code
            else:
                parts.append(alphabet[code])
    raise ValueError(f"Unterminated dungeon text at word {offset}")


def dungeon_texts(data, gdat_lookup):
    dungeon = Dungeon(data)
    packed = {}
    external = {}

    def add_gdat(kind, ref, cat, sub, item):
        target = (cat, sub, item)
        if (kind, target) not in external:
            translation = next(
                (gdat_lookup[cat, sub, item, lang] for lang in (0x10, 0xF0, 0)
                 if (cat, sub, item, lang) in gdat_lookup),
                None,
            )
            require(translation is not None, f"Missing English GDAT text {target}")
            external[kind, target] = {
                "text_offset_word": None, "db2_refs": [], "kind": kind,
                "decoded_text": translation["decoded_text"], "source": "GRAPHICS.DAT",
                "record_refs": [],
                "gdat_ref": dict(cat=cat, sub=sub, type=5, item=item, id=translation["id"]),
                "raw_hex": translation["raw_hex"],
            }
        record = external[kind, target]
        record["record_refs"].append(ref)
        if ref["db"] == 2:
            record["db2_refs"].append(ref)

    for i, raw in enumerate(dungeon.databases[2]):
        link, word = unpack_from("<HH", raw)
        if link == 0xFFFF:
            continue
        mode = (word >> 1) & 3
        if mode == 0:
            packed.setdefault(word >> 3, []).append(dungeon.reference(2, i, encoding="5-bit"))
        elif mode == 1 and word >> 11 == 14:
            add_gdat("wall", dungeon.reference(2, i, encoding="gdat_wall"),
                     3, 0, (word >> 3) & 255)

    for i, raw in enumerate(dungeon.databases[7]):
        link, word = unpack_from("<HH", raw)
        if link == 0xFFFF:
            continue
        if word >> 10:
            add_gdat("scroll", dungeon.reference(7, i, encoding="gdat_scroll"), 3, 0, word >> 10)
        else:
            index = word & 1023
            _, text_word = unpack_from("<HH", dungeon.databases[2][index])
            require((text_word >> 1) & 3 == 0, "Indirect scroll has a non-packed DB2 record")
            packed.setdefault(text_word >> 3, []).append(
                dungeon.reference(7, i, encoding="db2_scroll", target_db2_index=index))

    for i, raw in enumerate(dungeon.databases[3]):
        link, word = unpack_from("<HH", raw)
        if link == 0xFFFF or (word & 127) != 126:
            continue
        ref = dungeon.reference(3, i, encoding="champion_actuator")
        add_gdat("hero", ref, 0x16, (word >> 7) & 255, 0x18)
        hero = external["hero", (0x16, (word >> 7) & 255, 0x18)]
        hero["name"], _, hero["title"] = hero["decoded_text"].partition(" ")
        for loc in ref["locations"]:
            for db, index in dungeon.tile_chains[loc["map"], loc["x"], loc["y"]]:
                if db == 2:
                    hero["db2_refs"].append(dungeon.reference(2, index, encoding="champion_tile"))

    rows = []
    offset = 0
    starts = set()
    while offset < len(dungeon.words):
        starts.add(offset)
        decoded, end = decode_dungeon_text(dungeon.words, offset)
        refs = packed.get(offset, [])
        kind = "other"
        if any(r["db"] == 7 for r in refs):
            kind = "scroll"
        elif any(ch.isalpha() for ch in decoded) and refs:
            kind = "wall"
        rows.append({
            "text_offset_word": offset, "db2_refs": [r for r in refs if r["db"] == 2],
            "kind": kind, "decoded_text": escaped(decoded), "source": "DUNGEON.DAT",
            "record_refs": refs, "gdat_ref": None,
            "raw_hex": b"".join(w.to_bytes(2, "little") for w in dungeon.words[offset:end]).hex(),
        })
        offset = end
    require(packed.keys() <= starts, "A DB2 reference points inside a packed text")
    return rows + list(external.values())


def write_json(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def write_table(output, name, rows):
    write_json(output / f"{name}.json", rows)
    with (output / f"{name}.tsv").open("w", encoding="utf-8-sig", newline="") as stream:
        columns = list(dict.fromkeys(key for row in rows for key in row))
        writer = csv.DictWriter(stream, fieldnames=columns, dialect="excel-tab")
        writer.writeheader()
        for row in rows:
            writer.writerow({
                key: json.dumps(value, ensure_ascii=False, separators=(",", ":"))
                if isinstance(value, (dict, list, bool)) else value
                for key, value in row.items()
            })


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, default=DEFAULT_DATA)
    parser.add_argument("--output", type=Path, default=Path(__file__).resolve().parent / "extracted")
    args = parser.parse_args()
    graphics = Graphics((args.data / "GRAPHICS.DAT").read_bytes())
    text, lookup = graphics.english_texts()
    args.output.mkdir(parents=True, exist_ok=True)
    write_table(args.output, "gdat_texts_en", text)
    dungeon = dungeon_texts((args.data / "DUNGEON.DAT").read_bytes(), lookup)
    write_table(args.output, "dungeon_texts", dungeon)
    ui = export_ui(graphics, args.output)
    write_json(args.output / "ui_sprites_manifest.json", ui)
    print(f"GDAT: {len(graphics.entries)} entries, "
          f"{sum(e.type == 5 for e in graphics.entries)} text keys across all languages")
    print(f"GDAT EN/shared: {len(text)} unique, {sum(not t['skip'] for t in text)} to translate, "
          f"{sum(t['param_part'].startswith(':CM') for t in text)} :CM actions, "
          f"{sum(t['skip'] for t in text)} skipped")
    print(f"Dungeon: {len(dungeon)} entries, {dict(Counter(t['kind'] for t in dungeon))}")
    print(f"UI: {ui['png_count']} PNGs across {ui['candidate_count']} candidates")


if __name__ == "__main__":
    main()
