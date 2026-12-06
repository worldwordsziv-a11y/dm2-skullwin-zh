# 《地下城主2：骷髅堡传奇》简体中文汉化补丁（SKULLWIN）

[![Platform](https://img.shields.io/badge/Platform-Windows%20x86%2Fx64-0078D6)](#安装与使用)
[![Target](https://img.shields.io/badge/Engine-SKULLWIN%20V5%20(PC--DOS)-8A2BE2)](#技术架构)
[![Translation](https://img.shields.io/badge/Translation-100%25%20%E9%9B%B6%E6%9C%BA%E7%BF%BB%E7%B2%BE%E8%AF%91-2EA44F)](#汉化特色)
[![Font](https://img.shields.io/badge/Font-Fusion%20Pixel%2012px%20(OFL%201.1)-orange)](OFL-Fusion-Pixel.txt)
[![MadeBy](https://img.shields.io/badge/Made%20By-Gemini%20(Neon)%20%E2%86%92%20GPT%20(Sol)-74AA9C)](#致谢与许可)

> **制作说明**：本项目由 **Gemini (Neon)** 指挥 **GPT (Sol)** 制作。

本项目为经典地下城探索 RPG **《地下城主2：骷髅堡传奇》（Dungeon Master II: The Legend of Skullkeep）** Windows 开源移植版 **[SKULLWIN (gbsphenx/skproject)](https://github.com/gbsphenx/skproject)** 的完整简体中文汉化补丁与源码工程。

采用 **源码级 2× 高清 12px 像素中文字库渲染 + 非破坏式外置 UTF-8 词库与贴图覆盖层** 方案，**不修改原版 `GRAPHICS.DAT` / `DUNGEON.DAT`**，完整兼容原版存档，同时顺带修复了原 PC-DOS 移植版在 Windows 下的空指针崩溃与死循环卡死问题。

> **版权声明**：本仓库及 Release 补丁包**不包含任何原版商业游戏资源文件**（`GRAPHICS.DAT`、`DUNGEON.DAT`、原版音乐/音效及 DLL）。使用前请自备原版 *Dungeon Master II*（PC-DOS V5）或官方社区发布的 `skproject` 运行目录。

---

## 实机预览

| 主菜单（木牌重绘） | 进入地下城（顶栏英雄名） |
| :---: | :---: |
| ![主菜单](docs/screenshots/01_title_menu.png) | ![地下城主画面](docs/screenshots/02_dungeon.png) |

| 角色背包与装备面板 | 角色属性与职业技能 |
| :---: | :---: |
| ![角色背包面板](docs/screenshots/03_inventory.png) | ![角色属性面板](docs/screenshots/04_character_stats.png) |

| 武器动作菜单 | 存档/音量设置弹窗 |
| :---: | :---: |
| ![武器动作菜单](docs/screenshots/05_weapon_actions.png) | ![存档与音量菜单](docs/screenshots/06_save_menu.png) |

---

## 汉化特色

- **100% 全量零机翻精译**：
  - 完整覆盖 `GRAPHICS.DAT` 全部 **526 条英文文本（展开 689 个资源键）**、`DUNGEON.DAT` 独立墙铭及全部 **16 位英雄姓名与称号**。
  - 全作严守统一[术语表](localization/glossary.md)，按语境区分同词异义（如 `LOAD` 在人物面板译「负重」、在存取档界面译「载入」）。
  - **24 个经典魔法符文保留英文原名**（`LO, UM, ON, EE, PAL, MON, YA, VI, OH, FUL, DES, ZO, VEN, EW, KATH, IR, BRO, GOR, KU, ROS, DAIN, NETA, RA, SAR`），原版字库中的大师阶魔符图标及 146 条 `:CM...` 动作指令参数 100% 无损保留。
- **2× 高清 12×12 像素点阵字库**：
  - 原版 `320×200` 画布使用 `6×6` 拉丁字模，无法清晰显示汉字；本项目在 `640×400`（2×）及 `960×600`（3×）渲染层中内置 2× 高清索引色叠加层，使用开源像素字体 **Fusion Pixel 12px**（共 38,007 个字形，0 缺字），与原版调色板淡入淡出、阴影描边、按钮离屏缓存、底部消息滚动和 CJK 按字换行原生融合。
- **6 套关键 UI 贴图 2× 高清重绘**：
  - 主菜单木牌（`新游戏 / 继续游戏 / 退出游戏`）、角色背包面板（`生命 / 体力 / 法力 / 负重`）、状态标签（`饱食 / 水分 / 中毒`）及制作人员画面全部以无损 `ZHI2` 索引色覆盖层加载。
- **顺带修复 3 处原版移植稳定性 Bug**：
  - 修复静态场景生物（如木桶 `BARREL`）在无 AI 槽位时收到计时器导致 `DM2_THINK_CREATURE` 在 Windows 保护模式下空指针崩溃（`0xC0000005` 读 `0x1A`）；
  - 修复 `DM2_GET_NEXT_RECORD_LINK` 遇到 `OBJECT_NULL (0xFFFF)` 越界返回自身导致 `DM2_19f0_13aa` 100% CPU 死循环卡死；
  - 修复 Allegro 4 MIDI 辅助窗口在切歌时可能阻塞游戏线程的问题（主循环补充 `PeekMessageW` 消息泵）。

---

## 安装与使用（普通玩家）

1. 准备好可运行的原版 **`skproject`（包含 `SKULLWIN` 目录与 V5 `DATA\GRAPHICS.DAT`、`DATA\DUNGEON.DAT`）**。
2. 前往本仓库右侧 **[Releases](../../releases)** 下载最新补丁包 `DM2-SkullWin-ZH-Patch-v1.0.zip`（约 1.4 MB）。
3. （建议）先备份原版 `SKULLWIN\skull.exe` 为 `skull_orig.exe`，然后将压缩包解压覆盖到 `skproject` 根目录。
4. 进入 `SKULLWIN` 目录，双击以下任意中文启动脚本即可游玩：
   - `Skull V5 中文版 (PCDOS音乐 3x).bat` — **推荐**，`960×600` 3× 高清窗口 + PC-DOS MIDI 配乐
   - `Skull V5 中文版 (PCDOS音乐 2x).bat` — `640×400` 2× 经典窗口 + PC-DOS MIDI 配乐
   - `Skull V5 中文版 (Amiga音乐 3x).bat` — `960×600` 3× 高清窗口 + Amiga OGG 配乐

### 支持的命令行参数

| 参数 | 说明 |
| :--- | :--- |
| `-zh` | 启用简体中文（当存在 `DATA\zh_cn\strings.tsv` 且未传其他语言参数时默认启用） |
| `-en` | 切回原版英文界面，方便随时对照 |
| `-scale2` / `-scale3` | 切换 `640×400`（2×）或 `960×600`（3×）窗口分辨率，鼠标坐标自动适配 |
| `-zh-selftest` | 运行内置 11 项中文引擎渲染与覆盖层自检（结果写入 `logfile1.txt`） |

---

## 仓库目录结构

```text
dm2-skullwin-zh/
├── README.md                    # 项目说明
├── CHANGELOG.md                 # 更新日志
├── LICENSE                      # 本项目新增代码与译文许可（MIT）
├── THIRD_PARTY_LICENSES.md      # 上游项目、字体与依赖致谢及许可说明
├── OFL-Fusion-Pixel.txt         # Fusion Pixel 像素字体 SIL OFL 1.1 许可证
├── docs/screenshots/            # 实机验证截图
├── localization/                # 术语表、全量译文 JSON 与引擎词库 strings.tsv
├── src/SKULLWIN/                # 改造后的 SKULLWIN C++ 源码（核心新增 c_zh_loc.h/.cpp）
└── tools/                       # 文本提取、字库编译、UI 重绘、打包与自动化测试脚本
```

---

## 从源码自行构建（开发者）

本工程使用 **Zig 0.13.0**（`zig c++ -target x86-windows-gnu`）编译 32 位 Windows 可执行文件，无需安装完整 Visual Studio：

1. 准备依赖：
   - [Zig 0.13.0](https://ziglang.org/)（Windows x86_64）
   - [Allegro 5.0.10](https://github.com/liballeg/allegro5/releases/tag/5.0.10) 源码头文件及对应的 32 位 `.dll.a` 导入库
   - [Fusion Pixel 12px](https://github.com/TakWolf/fusion-pixel-font)（`fusion-pixel-12px-monospaced-zh_hans.bdf`）
   - Python 3.12+（含 `Pillow`，用于打包贴图与运行验证）
2. 按你的本机路径调整 `tools/build_zig.py` 与 `tools/pack_release.py` 顶部路径常量，将 `tools/` 下对应构建脚本置于 `src/SKULLWIN/` 同级即可执行：
   ```powershell
   python build_zig.py -j 8
   python pack_release.py --verify
   ```

---

## 致谢与许可

- **原版游戏**：*Dungeon Master II: The Legend of Skullkeep* © 1993–1995 FTL Games / Software Heaven, Inc. / Interplay Productions。
- **Windows 移植版上游**：[gbsphenx/skproject](https://github.com/gbsphenx/skproject)（Sphenx、Kentaro、Bit）。
- **像素中文字库**：[TakWolf/fusion-pixel-font](https://github.com/TakWolf/fusion-pixel-font)（Fusion Pixel 12px，SIL Open Font License 1.1）。
- **汉化制作**：[@worldwordsziv-a11y](https://github.com/worldwordsziv-a11y)（由 **Gemini (Neon)** 指挥 **GPT (Sol)** 制作）

详细第三方许可见 [THIRD_PARTY_LICENSES.md](THIRD_PARTY_LICENSES.md)。
