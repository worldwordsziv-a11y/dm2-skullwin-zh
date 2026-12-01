# Third-Party Licenses & Attributions

## 1. SKPROJECT / SKULLWIN
- Upstream Repository: https://github.com/gbsphenx/skproject
- Credits: Sphenx (enhancements & packaging), Kentaro (SkWin PC-9821 port), Bit (SkullWin / SkWinDOS PC-DOS port).
- All original `SKULLWIN` engine source files under `src/SKULLWIN/` originate from `gbsphenx/skproject`, with localized overlay hooks and stability bugfixes applied.

## 2. Fusion Pixel Font (12px)
- Repository: https://github.com/TakWolf/fusion-pixel-font
- License: SIL Open Font License 1.1 (full text in `OFL-Fusion-Pixel.txt`).
- Used to generate the compact 12×12 monochrome Chinese bitmap table (`font12.bin`) and 2× UI sprite labels.

## 3. Allegro 5 / Allegro 4
- Repository: https://github.com/liballeg/allegro5
- License: zlib/libpng license (Allegro 5) / Giftware license (Allegro 4).
- Linked dynamically at runtime against the user's existing `SKULLWIN` DLLs (`allegro-5.0.10-mt.dll`, `allegro_audio-5.0.10-mt.dll`, `allegro_acodec-5.0.10-mt.dll`, `alleg42.dll`).

## 4. Original Game Assets Disclaimer
- *Dungeon Master II: The Legend of Skullkeep* is copyright © FTL Games / Software Heaven, Inc. / Interplay Productions.
- No copyrighted game data files (`GRAPHICS.DAT`, `DUNGEON.DAT`, music, or sound assets) are distributed in this repository or its releases.
