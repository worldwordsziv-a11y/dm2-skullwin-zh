"""Pack raw row-major palette indices into a SKULLWIN .zhimg override."""

import argparse
from pathlib import Path
import struct


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("raw", type=Path, help="one byte per pixel, in top-down row order")
    parser.add_argument("output", type=Path)
    parser.add_argument("width", type=int)
    parser.add_argument("height", type=int)
    parser.add_argument("--bpp", type=int, choices=(4, 8), default=8)
    args = parser.parse_args()
    width, height = args.width, args.height
    pitch = (width + 1) // 2 if args.bpp == 4 else width
    if not (0 < width <= 1023 and 0 < height <= 1023 and pitch * height <= 65535):
        parser.error("dimensions exceed the GDAT bitmap limits")
    pixels = args.raw.read_bytes()
    if len(pixels) != width * height:
        parser.error(f"expected {width * height} input bytes")
    if args.bpp == 4:
        if max(pixels) > 15:
            parser.error("4-bit palette indices must be in 0..15")
        packed = bytearray(pitch * height)
        for y in range(height):
            for x in range(width):
                packed[y * pitch + x // 2] |= pixels[y * width + x] << (0 if x % 2 else 4)
        pixels = packed
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_bytes(struct.pack("<4sHHB", b"ZHI1", width, height, args.bpp) + pixels)


if __name__ == "__main__":
    main()
