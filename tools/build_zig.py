"""Build the 32-bit SKULLWIN Chinese edition with the local Zig and Allegro SDK."""

import argparse
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import xml.etree.ElementTree as ET


ROOT = Path(__file__).resolve().parent
BUILD = ROOT / "build_zig"
GENERATED = BUILD / "gen_include"
ZIG = Path("D:/Codextool/Zig/zig-windows-x86_64-0.13.0/zig.exe")
ALLEGRO = Path("D:/Codextool/allegro5-5.0.10")
REFERENCE = Path("D:/game/skproject/SKULLWIN")
FONT_BDF = Path("D:/Codextool/FontTools/fusion-pixel-12px/12px-monospaced-bdf/"
                "fusion-pixel-12px-monospaced-zh_hans.bdf")
ALLEGRO_LIBS = ["allegro", "allegro_audio", "allegro_acodec"]
TARGET = ["-target", "x86-windows-gnu"]
ENV = os.environ | {
    "ZIG_GLOBAL_CACHE_DIR": str(BUILD / "zig-global-cache"),
    "ZIG_LOCAL_CACHE_DIR": str(BUILD / "zig-cache"),
}


def write_changed(path, content):
    path.parent.mkdir(parents=True, exist_ok=True)
    if not path.exists() or path.read_text(encoding="utf-8") != content:
        path.write_text(content, encoding="utf-8")


def run(command, log):
    result = subprocess.run(command, cwd=ROOT, env=ENV, stdout=subprocess.PIPE,
                            stderr=subprocess.STDOUT, text=True, errors="replace")
    log.write_text(subprocess.list2cmdline(command) + "\n\n" + result.stdout,
                   encoding="utf-8")
    if result.returncode:
        raise RuntimeError(f"{log.name}: {result.stdout.rstrip()}")


def current(output, inputs):
    return output.exists() and all(
        path.exists() and path.stat().st_mtime_ns <= output.stat().st_mtime_ns
        for path in inputs
    )


def copy_runtime(source, destination):
    if (not destination.exists()
            or source.stat().st_size != destination.stat().st_size
            or source.stat().st_mtime_ns != destination.stat().st_mtime_ns):
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, destination)


def prepare():
    (BUILD / "obj").mkdir(parents=True, exist_ok=True)
    (BUILD / "logs").mkdir(exist_ok=True)
    platform = ALLEGRO / "include/allegro5/platform/alplatf.h"
    if not platform.exists():
        write_changed(GENERATED / "allegro5/platform/alplatf.h", """\
#pragma once
#define ALLEGRO_MINGW32
#define ALLEGRO_CFG_D3D
#define ALLEGRO_HAVE_STDBOOL_H 1
#define ALLEGRO_HAVE_STDINT_H 1
#define ALLEGRO_HAVE_SYS_TYPES_H 1
#define ALLEGRO_LITTLE_ENDIAN
""")
    # The original binary imports the version-checked Allegro 4.2.2 MIDI API.
    write_changed(GENERATED / "allegro/include/allegro.h", """\
#pragma once
#include <errno.h>
#include <stdlib.h>
struct MIDI;
extern "C" {
__declspec(dllimport) int _install_allegro_version_check(
    int system_id, int* errno_ptr, int (*atexit_ptr)(void (*)(void)), int version);
__declspec(dllimport) int install_sound(int digi, int midi, const char* config);
__declspec(dllimport) MIDI* load_midi(const char* filename);
__declspec(dllimport) int play_midi(MIDI* midi, int loop);
__declspec(dllimport) void destroy_midi(MIDI* midi);
__declspec(dllimport) void set_volume(int digi, int midi);
}
#define MIDI_AUTODETECT (-1)
#define allegro_init() _install_allegro_version_check(0, &errno, atexit, 0x040202)
""")
    # Load external layouts under the Windows SDK's default pack. The
    # compiler's pack(1) default then applies to the game, even after pack().
    abi_header = GENERATED / "external_abi.h"
    write_changed(abi_header, """\
#pragma once
#pragma pack(push, 8)
#include <errno.h>
#include <process.h>
#include <stddef.h>
#include <stdarg.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#ifdef __cplusplus
#include <windows.h>
#include "allegro5/allegro5.h"
#include "allegro5/allegro_audio.h"
#include "allegro5/allegro_acodec.h"
#include "allegro5/allegro_direct3d.h"
#include "allegro/include/allegro.h"
static_assert(sizeof(void*) == 4, "32-bit pointers");
static_assert(sizeof(ALLEGRO_EVENT) == 64 && alignof(ALLEGRO_EVENT) == 8,
              "Allegro event ABI");
static_assert(offsetof(ALLEGRO_MOUSE_EVENT, button) == 52,
              "Allegro mouse event ABI");
static_assert(sizeof(ALLEGRO_LOCKED_REGION) == 16 &&
              alignof(ALLEGRO_LOCKED_REGION) == 4 &&
              offsetof(ALLEGRO_LOCKED_REGION, pitch) == 8, "Allegro bitmap ABI");
static_assert(sizeof(ALLEGRO_COLOR) == 16 && alignof(ALLEGRO_COLOR) == 4,
              "Allegro color ABI");
static_assert(sizeof(BITMAP) == 24 && alignof(BITMAP) == 4, "Win32 GDI ABI");
#endif
#pragma pack(pop)
struct skull_game_pack_check { char byte; void* pointer; };
#ifdef __cplusplus
static_assert(sizeof(skull_game_pack_check) == 5, "game uses byte packing");
#else
_Static_assert(sizeof(struct skull_game_pack_check) == 5, "game uses byte packing");
#endif
""")

    definition = BUILD / "alleg42.def"
    legacy_lib = BUILD / "liballeg42.dll.a"
    write_changed(definition, """\
LIBRARY alleg42.dll
EXPORTS
_install_allegro_version_check @1383 NONAME
install_sound @417 NONAME
set_volume @721 NONAME
destroy_midi @179 NONAME
load_midi @462 NONAME
play_midi @579 NONAME
""")
    library_stamp = BUILD / "alleg42.json"
    temporary = legacy_lib.with_suffix(".tmp")
    command = [str(ZIG), "dlltool", "-m", "i386", "-d", str(definition),
               "-l", str(temporary)]
    signature = json.dumps(command) + "\n"
    if (not library_stamp.exists() or library_stamp.read_text() != signature
            or not current(legacy_lib, [definition, ZIG])):
        run(command, BUILD / "logs/alleg42.log")
        temporary.replace(legacy_lib)
        write_changed(library_stamp, signature)
    return abi_header, legacy_lib


def compile_source(source, common):
    obj = BUILD / "obj" / (source.name + ".o")
    depfile = obj.with_suffix(".d")
    stamp = obj.with_suffix(".json")
    temporary = obj.with_suffix(".tmp")
    temporary_deps = depfile.with_suffix(".d.tmp")
    cpp = source.suffix == ".cpp"
    command = [str(ZIG), "c++" if cpp else "cc", *common,
               "-std=gnu++14" if cpp else "-std=gnu11",
               "-MMD", "-MF", temporary_deps.as_posix(), "-MT", "object",
               "-c", source.as_posix(), "-o", temporary.as_posix()]
    signature = json.dumps(command) + "\n"
    if depfile.exists() and stamp.exists() and stamp.read_text() == signature:
        dependencies = depfile.read_text().split(":", 1)[1].replace("\\\n", " ")
        paths = [Path(re.sub(r"\\([ #])", r"\1", token).replace("$$", "$"))
                 for token in re.findall(r"(?:\\ |\\#|[^\s])+", dependencies)]
        if current(obj, [ZIG, source, *paths]):
            return obj, False
    run(command, BUILD / "logs" / (source.name + ".log"))
    temporary_deps.replace(depfile)
    temporary.replace(obj)
    write_changed(stamp, signature)
    return obj, True


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("-j", "--jobs", type=int, default=min(8, os.cpu_count() or 1))
    args = parser.parse_args()
    abi_header, legacy_lib = prepare()

    project = ET.parse(ROOT / "skull.vcxproj")
    sources = [ROOT / item.attrib["Include"]
               for item in project.findall(".//{*}ClCompile") if "Include" in item.attrib]
    sources.extend([ROOT / "dm2debug.cpp", ROOT / "c_music_wav.cpp", ROOT / "c_zh_loc.cpp"])
    includes = [GENERATED, ALLEGRO / "include", ALLEGRO / "addons/audio",
                ALLEGRO / "addons/acodec"]
    common = [
        *TARGET, "-O0", "-DNDEBUG", "-DWIN32", "-D_CONSOLE", "-DALLEGRO_USE_CONSOLE",
        "-fms-extensions", "-fpack-struct=1", "-mms-bitfields", "-fno-sanitize=undefined",
        "-include", abi_header.as_posix(),
        *(f"-I{path.as_posix()}" for path in includes),
    ]
    with ThreadPoolExecutor(max_workers=args.jobs) as workers:
        results = list(workers.map(lambda source: compile_source(source, common), sources))
    objects = [obj for obj, _ in results]
    print(f"Compiled {sum(built for _, built in results)}/{len(objects)} translation units")

    libraries = [ALLEGRO / "lib32" / f"lib{name}-5.0.10-mt.dll.a" for name in ALLEGRO_LIBS]
    exe = BUILD / "skull_zh.exe"
    temporary = BUILD / "skull_zh.tmp.exe"
    stamp = BUILD / "link.json"
    command = [str(ZIG), "c++", *TARGET, *(str(obj) for obj in objects),
               *(str(lib) for lib in [*libraries, legacy_lib]), "-luser32", "-o", str(temporary)]
    signature = json.dumps(command) + "\n"
    if (not stamp.exists() or stamp.read_text() != signature
            or not current(exe, [ZIG, legacy_lib, *objects, *libraries])):
        run(command, BUILD / "logs/link.log")
        temporary.replace(exe)
        write_changed(stamp, signature)
        print(f"Linked {exe}")

    copy_runtime(ROOT / "alleg42.dll", BUILD / "alleg42.dll")
    for name in ALLEGRO_LIBS:
        filename = f"{name}-5.0.10-mt.dll"
        local = ROOT / filename
        copy_runtime(local if local.exists() else REFERENCE / filename, BUILD / filename)
    game_data = {
        ROOT / "Data" / name: REFERENCE / "DATA" / name
        for name in ("GRAPHICS.DAT", "DUNGEON.DAT")
    }
    for source in [*ROOT.glob("*.dat"), ROOT / "music.bin", *(ROOT / "Data").rglob("*")]:
        if source.is_file():
            preferred = game_data.get(source, source)
            copy_runtime(preferred if preferred.is_file() else source, BUILD / source.relative_to(ROOT))

    font_tool = ROOT / "build_zh_font.py"
    font = BUILD / "Data" / "zh_cn" / "font12.bin"
    if not current(font, [font_tool, FONT_BDF]):
        run([sys.executable, str(font_tool), "--bdf", str(FONT_BDF), "--output", str(font)],
            BUILD / "logs/font12.log")
    copy_runtime(FONT_BDF.with_name("OFL.txt"), font.with_name("OFL-Fusion-Pixel.txt"))
    print(exe)


if __name__ == "__main__":
    try:
        main()
    except (OSError, RuntimeError) as error:
        sys.exit(str(error))
