"""Build indexed 2x Chinese UI sprites and 1x reference PNGs with Pillow."""

from collections import Counter
from functools import lru_cache
import json
from pathlib import Path
import re

from PIL import Image, ImageDraw, ImageFilter, ImageFont


ROOT = Path(__file__).resolve().parent
SOURCE = ROOT / "extracted" / "ui_sprites"
OUTPUT = ROOT / "zh_ui_pngs"
FONTS = Path("D:/Codextool/FontTools")
PIXEL = (
    FONTS / "fusion-pixel-12px" / "12px-monospaced-ttf"
    / "fusion-pixel-12px-monospaced-zh_hans.ttf"
)
BRUSH = FONTS / "MaShanZheng" / "MaShanZheng-Regular.ttf"
NEAREST = Image.Resampling.NEAREST
STATUS_KEY = 12  # DRAW_STATIC_PIC alpha argument for items 07/00/06–08.

TITLE = "05_00_04_18_0185"
PANEL = "07_00_00_18_0300"
CREDITS = "05_00_01_08_0184"
STATUS = {
    "07_00_06_18_0313": ((34, 9), "FOOD", "饱食", range(171, 176), 175, 162),
    "07_00_07_18_0421": ((46, 9), "WATER", "水分", range(57, 64), 62, 35),
    "07_00_08_18_0331": ((51, 9), "POISON", "中毒", range(185, 192), 191, 178),
}

# Original coordinate space. Polygons follow the interiors of the wood signs.
SIGNS = (
    ("New", "新游戏", ((95, 58), (111, 58), (128, 63), (131, 66),
                       (128, 71), (110, 71), (96, 70)), (113, 64.5), 25, 0.13),
    ("Resume", "继续游戏", ((18, 72), (30, 72), (34, 75), (75, 75),
                            (77, 77), (77, 82), (73, 84), (34, 84),
                            (33, 87), (26, 87), (19, 83)), (48, 79.5), 26, -0.035),
    ("Quit", "退出游戏", ((47, 105), (65, 104), (75, 101), (78, 105),
                         (77, 111), (65, 114), (59, 119), (50, 119),
                         (47, 115)), (61.5, 107.5), 20, -0.16),
)
PANEL_ROWS = (
    ("HEALTH", "生命", (5, 111, 41, 117)),
    ("STAMINA", "体力", (5, 119, 47, 125)),
    ("MANA", "法力", (5, 127, 29, 133)),
    ("LOAD", "负重", (104, 127, 128, 133)),
)


def source_sprite(stem, size):
    with Image.open(SOURCE / f"{stem}.png") as source:
        if source.mode != "P" or source.size != size:
            raise ValueError(f"Unexpected format for {stem}: {source.mode} {source.size}")
        return source.copy()


def doubled(sprite):
    return sprite.resize((sprite.width * 2, sprite.height * 2), NEAREST)


@lru_cache
def font(path, size):
    return ImageFont.truetype(path, size)


def text_mask(label, size=12, face=PIXEL, threshold=128):
    lettering = font(face, size)
    left, top, right, bottom = lettering.getbbox(label)
    mask = Image.new("L", (right - left, bottom - top))
    ImageDraw.Draw(mask).text((-left, -top), label, 255, font=lettering)
    mask = mask.point(lambda value: 255 if value >= threshold else 0, "1")
    return mask.crop(mask.getbbox())


def textured_fill(sprite, mask, donor_indices, *, radius=5, slope=0, alternate=(), phase=1):
    """Replace only masked pixels by nearby original palette samples."""
    original, damaged = sprite.load(), mask.load()
    repaired = sprite.copy()
    target = repaired.load()
    palette = sprite.getpalette()
    x0, y0, x1, y1 = mask.getbbox()
    for y in range(y0, y1):
        for x in range(x0, x1):
            if not damaged[x, y]:
                continue
            samples = []
            for dy in range(-radius, radius + 1, phase):
                for dx in range(-radius, radius + 1, phase):
                    sx, sy = x + dx, y + dy
                    if 0 <= sx < sprite.width and 0 <= sy < sprite.height:
                        index = original[sx, sy]
                        if index in donor_indices and not damaged[sx, sy]:
                            distance = dx * dx + 3 * (dy - slope * dx) ** 2
                            samples.append((distance, palette[3 * index], index))
            nearby = sorted(samples)[:12]
            if not nearby:
                raise ValueError(f"No suitable texture around {(x, y)}")
            weights = [1 / (1 + distance) for distance, _, _ in nearby]
            tone = sum(sample[1] * w for sample, w in zip(nearby, weights)) / sum(weights)
            for candidate in alternate:
                index = candidate.getpixel((x, y))
                if index in donor_indices and abs(palette[3 * index] - tone) <= 21:
                    target[x, y] = index
                    break
            else:
                # Prefer an actual local sample, with a little variation inside the grain.
                variation = ((x * 13 + y * 17 + x * y * 3) % 7 - 3) * 2
                target[x, y] = min(
                    nearby, key=lambda s: abs(s[1] - tone - variation) + s[0] / 5
                )[2]
    return repaired


def menu_sprite(source):
    palette = source.getpalette()
    german = source_sprite("05_00_04_38_0186", source.size)
    french = source_sprite("05_00_04_48_0187", source.size)
    wood = {5, 6, 164, 165, 166, 167, 168, 169, 200, 201, 202}
    cleaned = source.copy()
    areas = []
    for english, chinese, polygon, center, size, slope in SIGNS:
        interior = Image.new("1", source.size)
        ImageDraw.Draw(interior).polygon(polygon, fill=1)
        mask = Image.new("1", source.size)
        x0, y0, x1, y1 = interior.getbbox()
        for y in range(y0, y1):
            for x in range(x0, x1):
                index = source.getpixel((x, y))
                if interior.getpixel((x, y)) and palette[index * 3] < 82:
                    mask.putpixel((x, y), 1)
        cleaned = textured_fill(cleaned, mask, wood, slope=slope, alternate=(german, french))
        areas.append({"english": english, "chinese": chinese, "source_bbox": mask.getbbox()})

    result = doubled(cleaned)
    for area, (_, chinese, _, (cx, cy), size, slope) in zip(areas, SIGNS):
        mask = text_mask(chinese, size, BRUSH, threshold=105)
        width, height = mask.size
        pad = 2 + round(abs(slope) * width / 2)
        canvas = Image.new("1", (width, height + 2 * pad))
        canvas.paste(mask, (0, pad))
        mask = canvas.transform(
            canvas.size, Image.Transform.AFFINE, (1, 0, 0, -slope, 1, slope * width / 2), NEAREST
        )
        pos = (round(2 * cx - width / 2), round(2 * cy - mask.height / 2))
        result.paste(168, (pos[0], pos[1] + 1), mask)
        result.paste(145, pos, mask)
        area["output_bbox_2x"] = placed_bbox(mask, pos, (0, 1))
    return result, areas


def placed_bbox(mask, pos, shadow=(0, 0)):
    left, top, right, bottom = mask.getbbox()
    return (left + pos[0], top + pos[1], right + pos[0] + shadow[0],
            bottom + pos[1] + shadow[1])


def panel_sprite(source):
    mask = Image.new("1", source.size)
    stone = {233, 235, 246, 247, 248, 249, 250, 251, 252}
    for _, _, box in PANEL_ROWS:
        x0, y0, x1, y1 = box
        for y in range(y0, y1):
            for x in range(x0, x1):
                if source.getpixel((x, y)) not in stone:
                    mask.putpixel((x, y), 1)
    references = [
        source_sprite(stem, source.size)
        for stem in ("07_00_00_38_0301", "07_00_00_48_0302")
    ]
    result = doubled(textured_fill(source, mask, stone, alternate=references))
    areas = []
    for english, chinese, box in PANEL_ROWS:
        x0, y0, x1, y1 = box
        glyphs = text_mask(chinese)
        pos = (x0 * 2, y0 * 2 + (12 - glyphs.height - 1) // 2)
        bounds = placed_bbox(glyphs, pos, (1, 1))
        if bounds[2] > 2 * x1 or bounds[3] > 2 * y1:
            raise ValueError(f"Label exceeds the original row: {chinese}")
        result.paste(0, (pos[0] + 1, pos[1] + 1), glyphs)
        result.paste(239, pos, glyphs)
        areas.append({"english": english, "chinese": chinese, "source_bbox": box,
                      "output_bbox_2x": bounds})
    return result, areas


def status_sprite(source, english, chinese, color_indices, face, shade):
    ink = source.point([255 if i in color_indices else 0 for i in range(256)], "L")
    result = doubled(source)
    result.paste(STATUS_KEY, (0, 0, *result.size))
    glyphs = text_mask(chinese, 12)
    pos = ((result.width - glyphs.width - 2) // 2, (result.height - glyphs.height - 2) // 2)
    result.paste(shade, (pos[0] + 2, pos[1] + 2), glyphs)
    result.paste(shade, (pos[0] + 1, pos[1] + 1), glyphs)
    result.paste(face, pos, glyphs)
    return result, [{
        "english": english, "chinese": chinese, "source_bbox": ink.getbbox(),
        "output_bbox_2x": placed_bbox(glyphs, pos, (2, 2)),
    }]


def credit_rows():
    rows = []
    for line in (ROOT / "translated" / "credits.md").read_text(encoding="utf-8").splitlines():
        if line.startswith("| "):
            role, names = (part.strip() for part in line.strip("|").split("|"))
            if role not in {"职位", "---"}:
                rows.append((role, re.split("、", names)))
    if len(rows) != 18:
        raise ValueError("Expected 18 credit entries in translated/credits.md")
    return rows


def wrap_names(names, available):
    line = ""
    for name in names:
        combined = f"{line}, {name}" if line else name
        if line and text_mask(combined).width > available:
            yield line
            combined = name
        if text_mask(combined).width > available:
            words = combined.split()
            combined = ""
            for word in words:
                phrase = f"{combined} {word}" if combined else word
                if combined and text_mask(phrase).width > available:
                    yield combined
                    phrase = word
                if text_mask(phrase).width > available:
                    raise ValueError(f"Credit text exceeds its column: {word}")
                combined = phrase
        line = combined
    if line:
        yield line


def credits_sprite(source):
    paper = set(range(6, 16)) | {75, 76, 77, 158, 159, 222, 223}
    mask = Image.new("1", source.size)
    # The edge curls and the logo are outside these text and divider regions.
    regions = (
        (2, 41, 158, 123), (9, 123, 158, 137), (2, 137, 158, 197),
        (164, 41, 317, 190), (164, 190, 270, 197), (160, 41, 161, 199),
    )
    for x0, y0, x1, y1 in regions:
        for y in range(y0, y1):
            for x in range(x0, x1):
                if source.getpixel((x, y)) not in paper:
                    mask.putpixel((x, y), 1)
    source_bbox = mask.getbbox()
    # Include the anti-aliased edges, whose palette indices can match the paper.
    mask = mask.convert("L").filter(ImageFilter.MaxFilter(3)).convert("1")
    mask.paste(0, (0, 0, source.width, 41))
    mask.paste(0, (0, 199, source.width, source.height))
    mask.paste(0, (0, 0, 2, source.height))
    mask.paste(0, (317, 0, source.width, source.height))
    result = doubled(textured_fill(source, mask, paper, radius=8, phase=2))
    ImageDraw.Draw(result).line((320, 88, 320, 385), fill=0, width=2)
    areas = []
    rows = credit_rows()
    for column, (entries, x_role, x_name, x_limit, gap) in enumerate(
        ((rows[:11], 14, 147, 311, 10), (rows[11:], 330, 473, 622, 7))
    ):
        y = 89
        for role, names in entries:
            headings = list(wrap_names([role], x_name - x_role - 8))
            signatures = list(wrap_names(names, x_limit - x_name))
            for x, lines in ((x_role, headings), (x_name, signatures)):
                for index, line in enumerate(lines):
                    result.paste(0, (x, y + index * 15), text_mask(line))
            y += 15 * max(len(headings), len(signatures)) + gap
        bottom = y - gap - 15 + 12
        if bottom > 385:
            raise ValueError(f"Credit column {column + 1} exceeds the lower margin")
        areas.append({"column": column + 1, "output_bbox_2x": (x_role, 89, x_limit, bottom)})
    return result, {"source_bbox": source_bbox, "repair_bbox": mask.getbbox(), "columns": areas}


def reference_preview(result, size, key):
    """Average the four HR pixels while retaining the original index for flat areas."""
    preview = result.resize(size, NEAREST)
    indices, pixels = result.load(), preview.load()
    palette = result.getpalette()
    colors = [tuple(palette[i:i + 3]) for i in range(0, len(palette), 3)]
    available = [(i, rgb) for i, rgb in enumerate(colors) if i != key]

    @lru_cache(maxsize=None)
    def best_match(block):
        visible = [colors[i] for i in block if i != key]
        if len(visible) < 2:
            return key
        average = tuple(sum(channel) / len(visible) for channel in zip(*visible))
        return min(
            available, key=lambda item: sum((a - b) ** 2 for a, b in zip(item[1], average))
        )[0]

    for y in range(preview.height):
        for x in range(preview.width):
            u, v = 2 * x, 2 * y
            block = (indices[u, v], indices[u + 1, v], indices[u, v + 1], indices[u + 1, v + 1])
            if block.count(block[0]) != 4:
                pixels[x, y] = best_match(tuple(sorted(block)))
    return preview


def save_sprite(stem, original, result, areas, key):
    prefix = "_".join(stem.split("_")[:3]) + "_zh"
    palette = original.getpalette()
    metadata = {
        "source": f"extracted/ui_sprites/{stem}.png",
        "source_size": original.size,
        "original_png_transparency": original.info.get("transparency"),
        "original_key_pixel_count": (
            Counter(original.get_flattened_data())[key] if key is not None else None
        ),
        "engine_transparent_index": key,
        "engine_transparent_rgb": palette[key * 3:key * 3 + 3] if key is not None else None,
        "palette_rgb": [palette[i:i + 3] for i in range(0, len(palette), 3)],
        "edit_areas": areas,
        "files": {},
    }
    for scale, image in ((2, result), (1, reference_preview(result, original.size, key))):
        name = f"{prefix}_{scale}x.png"
        image.save(OUTPUT / name, **({"transparency": key} if key is not None else {}))
        with Image.open(OUTPUT / name) as saved:
            if (saved.mode, saved.size, saved.getpalette(), saved.info.get("transparency")) != (
                "P", image.size, palette, key
            ) or saved.tobytes() != image.tobytes():
                raise ValueError(f"Indexed PNG did not round-trip: {name}")
        metadata["files"][f"{scale}x"] = {"file": name, "size": image.size}
    return metadata


def main():
    OUTPUT.mkdir(exist_ok=True)
    metadata = {
        "bbox_format": "left, top, right (exclusive), bottom (exclusive)",
        "preview_resampling": "2x2 area average mapped to the original palette",
        "status_key_source": (
            "SKULLWIN/c_gui_draw.cpp DM2_DRAW_FOOD_WATER_POISON_PANEL, "
            "and SKWIN/SkWinCore.cpp DRAW_FOOD_WATER_POISON_PANEL"
        ),
        "sprites": {},
    }
    for stem, size, render in (
        (TITLE, (320, 200), menu_sprite),
        (PANEL, (224, 136), panel_sprite),
        (CREDITS, (320, 200), credits_sprite),
    ):
        original = source_sprite(stem, size)
        result, areas = render(original)
        metadata["sprites"][stem] = save_sprite(stem, original, result, areas, None)
    for stem, (size, *style) in STATUS.items():
        original = source_sprite(stem, size)
        result, areas = status_sprite(original, *style)
        metadata["sprites"][stem] = save_sprite(stem, original, result, areas, STATUS_KEY)
    (OUTPUT / "ui_meta.json").write_text(
        json.dumps(metadata, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )


if __name__ == "__main__":
    main()
