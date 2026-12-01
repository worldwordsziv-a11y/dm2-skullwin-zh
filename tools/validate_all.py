"""Validate both translation batches and export the merged GDAT catalog."""

import argparse
import json
import re
from collections import Counter
from pathlib import Path

from validate_part1 import CONTROL, EXTRACTED, FIELDS, HERE, RUNES, read_json
from validate_part1 import validate as validate_part1


PART2_CATS = set(range(16, 22))
ACTION_SUFFIX = re.compile(r":CM[+-]?\d+(?:[A-Z]{2}[+-]?\d+)*\Z")
SCRIPT = re.compile(r"(?:[A-Z]\d+(?:-[A-Z]?\d+)?\s*)+|(?:[a-z]{2}\d+)+")
GLYPH_PREFIX = re.compile(r"[\x60-w]+(?: [\x60-w]+)*(?= |$)")
GLYPH_NAMES = dict(zip(map(chr, range(0x60, 0x78)), RUNES))
CHINESE = re.compile(r"[\u3400-\u9fff]")
LOAD_TRANSLATIONS = {"07/00/1e": "负重", "1a/0f/00": "载入", "1a/80/00": "载入"}


def engine_key(key):
    return "/".join(f"{key[field]:02x}" for field in ("cat", "sub", "item"))


def glossary_names():
    glossary = (HERE / "glossary.md").read_text(encoding="utf-8")
    names = {en.upper(): zh for en, zh in re.findall(
        r"^\| ([^|]+?) \| ([^|]+?) \|$", glossary, re.MULTILINE
    )}
    for alias in ("SNAKE STAFF", "SERPENT STAFF"):
        names[alias] = names["SNAKE STAFF / SERPENT STAFF"]
    return names


def validate_and_merge():
    validate_part1()
    extracted = read_json(EXTRACTED / "gdat_texts_en.json")
    source = {row["id"]: row for row in extracted if row["skip"] is False}
    if len(source) != 526 or sum(row["skip"] is False for row in extracted) != len(source):
        raise ValueError("Expected 526 unique translatable GDAT records")

    part1 = read_json(HERE / "part1.json")
    part2 = read_json(HERE / "part2.json")
    expected_part2 = {id_ for id_, row in source.items() if row["cat"] in PART2_CATS}
    if len(part2) != 322 or {row["id"] for row in part2} != expected_part2:
        raise ValueError("Part 2 must cover exactly the 322 requested GDAT records")

    by_id = {row["id"]: row for row in part1 + part2}
    duplicates = [id_ for id_, count in Counter(row["id"] for row in part1 + part2).items()
                  if count > 1]
    expected_ids = source.keys() | {"dungeon:11"}
    if duplicates or by_id.keys() != expected_ids:
        raise ValueError(f"Duplicate IDs: {duplicates}. Missing IDs: {expected_ids - by_id.keys()}. "
                         f"Unexpected IDs: {by_id.keys() - expected_ids}.")

    names = glossary_names()
    errors = []
    counts = Counter()
    seen_keys = set()
    action_labels = {}
    merged = []
    for id_, original in source.items():
        row = by_id[id_]
        for field in FIELDS:
            if field not in row or row[field] != original[field]:
                errors.append(f"{id_}: source field {field} changed")

        part2_row = id_ in expected_part2
        zh = row.get("zh_text")
        if not isinstance(zh, str) or not zh.strip():
            errors.append(f"{id_}: empty translation")
            continue
        note = row.get("notes")
        if not isinstance(note, str):
            errors.append(f"{id_}: missing string notes")
            continue

        command = original["is_command_with_params"]
        param = original["param_part"]
        display = original["display_part"]
        if "is_command_with_params" in row or part2_row:
            if row.get("is_command_with_params") is not command:
                errors.append(f"{id_}: command flag changed")
        zh_display = row.get("zh_display") if part2_row else zh.removesuffix(param)
        if not isinstance(zh_display, str) or not zh_display.strip():
            errors.append(f"{id_}: empty display translation")
            continue
        if (zh != zh_display + param or command != bool(param)
                or original["decoded_text"] != display + param
                or (command and not ACTION_SUFFIX.fullmatch(param))):
            errors.append(f"{id_}: invalid action split or changed suffix")
        counts["actions"] += command

        controls = CONTROL.findall(original["decoded_text"])
        if controls != CONTROL.findall(zh) or re.search(r"[\x00-\x1f\x7f]", zh):
            errors.append(f"{id_}: escape or placeholder sequence changed")
        if [line == "" for line in original["decoded_text"].split(r"\n")] != [
            line == "" for line in zh.split(r"\n")
        ]:
            errors.append(f"{id_}: blank lines changed")
        counts["placeholders"] += sum(token.startswith(r"\x01") for token in controls)

        if part2_row:
            label = zh_display
            glyphs = GLYPH_PREFIX.match(display)
            if glyphs:
                prefix = glyphs[0]
                rune_names = " ".join(GLYPH_NAMES[glyph] for glyph in prefix if glyph != " ")
                if not label.startswith(prefix + " ") or not note.startswith(
                    f"保留原魔符字形，对应 {rune_names}。"
                ):
                    errors.append(f"{id_}: rune glyph prefix or canonical rune names changed")
                label = label.removeprefix(prefix + " ")
                counts["rune_labels"] += 1
                counts["rune_glyphs"] += len(rune_names.split())

            if not command and SCRIPT.fullmatch(display):
                counts["part2_scripts"] += 1
                if zh != original["decoded_text"] or "脚本" not in note:
                    errors.append(f"{id_}: technical script must be preserved and documented")
            elif not CHINESE.search(label):
                errors.append(f"{id_}: missing Chinese display label")

            if command:
                if not re.fullmatch(r"[\u3400-\u9fff]{2,4}", label):
                    errors.append(f"{id_}: action must have a 2–4 character Chinese label")
                if action_labels.setdefault(display, label) != label:
                    errors.append(f"{id_}: inconsistent translation for {display!r}")
            elif display in names and label != names[display]:
                errors.append(f"{id_}: {display!r} differs from the glossary")

        entry = {**row, "is_command_with_params": command, "zh_display": zh_display,
                 "keys": original["keys"]}
        keys = [engine_key(key) for key in entry["keys"]]
        if len(keys) != len(set(keys)) or seen_keys.intersection(keys):
            errors.append(f"{id_}: duplicate engine key")
        seen_keys.update(keys)
        if display == "LOAD":
            if set(keys) != LOAD_TRANSLATIONS.keys() or zh != LOAD_TRANSLATIONS[keys[0]]:
                errors.append(f"{id_}: LOAD primary translation or engine keys changed")
            else:
                entry["key_translations"] = LOAD_TRANSLATIONS.copy()
                counts["load_keys"] += len(keys)
        merged.append(entry)

    if counts["actions"] != 146 or counts["load_keys"] != 3:
        errors.append(f"Expected 146 action records and 3 LOAD keys. Found {dict(counts)}.")
    if errors:
        raise ValueError("\n".join(errors))

    wall = by_id["dungeon:11"]
    merged.append({**wall, "is_command_with_params": False, "zh_display": wall["zh_text"],
                   "keys": []})
    return merged, counts, len(seen_keys)


def write_engine_tsv(path, merged):
    """Use the engine's hex cat/sub/item key and original-text fallback for the wall."""
    with path.open("w", encoding="utf-8", newline="\n") as stream:
        stream.write("key\toriginal\ttranslation\n")
        for row in merged:
            keys = [engine_key(key) for key in row["keys"]] or [""]
            overrides = row.get("key_translations", {})
            for key in keys:
                translated = overrides.get(key, row["zh_text"])
                stream.write(f'{key}\t{row["decoded_text"]}\t{translated}\n')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--strings-tsv", type=Path, metavar="PATH",
                        help="also export the per-key engine table to PATH")
    args = parser.parse_args()
    merged, counts, key_count = validate_and_merge()
    output = HERE / "all_translations.json"
    output.write_text(json.dumps(merged, ensure_ascii=False, indent=2) + "\n",
                      encoding="utf-8", newline="\n")
    if args.strings_tsv:
        write_engine_tsv(args.strings_tsv, merged)
    print("PASS: 322/322 Part 2; 526/526 GDAT (100%); 0 missing, empty, or duplicate IDs")
    print(f'PASS: {counts["actions"]}/146 exact :CM suffixes; {counts["placeholders"]} '
          f'placeholders; {counts["rune_labels"]} Part 2 rune labels '
          f'({counts["rune_glyphs"]} glyphs); {counts["part2_scripts"]} Part 2 scripts')
    print(f'PASS: {key_count} GDAT keys, {counts["load_keys"]} contextual LOAD keys, '
          '1 preserved DUNGEON wall record')


if __name__ == "__main__":
    main()
