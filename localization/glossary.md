# 《地下城主2：骷髅堡传奇》统一术语表

适用底本为本地 SkullWin V5（PC-DOS）英文资源。界面标签优先用短词，机关铭牌明确写出方位和动作，卷轴沿用「念诵」「门扉」「重返人世」等措辞。

## 地名与世界观

| 原文 | 标准译名 |
| --- | --- |
| Dungeon Master II: The Legend of Skullkeep | 地下城主2：骷髅堡传奇 |
| Skullkeep | 骷髅堡 |
| Torham | 托尔汉姆 |
| Dragoth | 德拉戈斯 |
| Void | 虚空 |
| Void Door | 虚空之门 |
| Portal | 传送门 |
| Champion | 英雄 |
| Minion | 仆从 |
| The Four Clans of Skullkeep | 骷髅堡四大氏族 |
| Clan Chief | 氏族首领 |

现有卷轴只合称「骷髅堡四大氏族」。氏族专名以各自有明确来源的名称为准。

## 职业、技能阶位与基础属性

| 原文 | 标准译名 |
| --- | --- |
| FIGHTER | 战士 |
| NINJA | 忍者 |
| PRIEST | 牧师 |
| WIZARD | 法师 |

术语表按未修习和十五个具名头衔列成十六档。底本的第一个可见头衔是 Neophyte，最后一个是 Archmaster。「未修习」是术语表中的零档说明。

| 顺位 | 原文 | 标准译名 |
| --- | --- | --- |
| 0 | — | 未修习 |
| 1 | NEOPHYTE | 入门 |
| 2 | NOVICE | 初阶 |
| 3 | APPRENTICE | 见习 |
| 4 | JOURNEYMAN | 熟练 |
| 5 | CRAFTSMAN | 巧技 |
| 6 | ARTISAN | 精艺 |
| 7 | ADEPT | 精通 |
| 8 | EXPERT | 资深 |
| 9 | `` ` `` MASTER | `` ` `` 大师 |
| 10 | `a` MASTER | `a` 大师 |
| 11 | `b` MASTER | `b` 大师 |
| 12 | `c` MASTER | `c` 大师 |
| 13 | `d` MASTER | `d` 大师 |
| 14 | `e` MASTER | `e` 大师 |
| 15 | ARCHMASTER | 宗师 |

大师六阶的字库图标从左到右为 `` ` ``、`a`、`b`、`c`、`d`、`e`。图标保持在字符串开头，原有空格照留，职业名槽位 `\x011` 接在中文头衔之后。

| 原文 | 标准译名 |
| --- | --- |
| STRENGTH | 力量 |
| DEXTERITY | 敏捷 |
| WISDOM | 智慧 |
| VITALITY | 活力 |
| ANTI-MAGIC | 魔抗 |
| ANTI-FIRE | 火抗 |
| HEALTH | 生命 |
| STAMINA | 体力 |
| MANA | 法力 |
| LOAD | 负重 |

属性 LOAD 用「负重」，读档按钮用「载入」。重量单位 KG 用「千克」，固定数字、斜杠及小数点沿用原排版。

## 魔法符文与引擎标记

24 个符文保留以下英文原名、大小写和拼写：

`LO`、`UM`、`ON`、`EE`、`PAL`、`MON`、`YA`、`VI`、`OH`、`FUL`、`DES`、`ZO`、`VEN`、`EW`、`KATH`、`IR`、`BRO`、`GOR`、`KU`、`ROS`、`DAIN`、`NETA`、`RA`、`SAR`

咒式中的符文按原顺序和空格抄录。`ZO EW KU`、`ZO EW NETA`、`ZO` 分别见于战斗仆从、护卫仆从和封闭传送门的卷轴。英雄姓氏 MON 译「蒙」，音量开关 ON 译「开启」。

提取文件用字面转义串保存控制符。保留 `\x01` 与其后紧接的一个字符，包括空格；保留 `\n` 及空行。动作条目只译显示标签，原冒号和参数后缀整段照录。Cat 23 的脚本串逐字符保留。

## 生物、怪物与商人

| 原文 | 标准译名 |
| --- | --- |
| THORN DEMON | 荆棘恶魔 |
| GLOP | 格洛普 |
| ROCKY | 洛基 |
| GIGGLER | 咯咯怪 |
| THICKET THEIF | 林丛窃贼 |
| TIGER STRIPED WORM | 虎纹蠕虫 |
| SPECTRE | 幽魂 |
| TREE GORGON | 蛇发妖树 |
| DRAGOTH | 德拉戈斯 |
| EVIL ATTACK MINION | 邪恶战斗仆从 |
| TOWER BAT | 塔楼蝠 |
| ARCHER-GUARD | 弓箭守卫 |
| VEXIRK KING | 维克瑟克王 |
| DARK VEXIRK | 暗影维克瑟克 |
| PIT GHOST | 深坑幽灵 |
| MERCHANT | 商人 |
| CAVERN BAT | 洞窟蝠 |
| MUMMY | 木乃伊 |
| SARDES MINION | 萨尔德斯仆从 |
| EVIL SCOUT MINION | 邪恶斥候仆从 |
| MERCHANT GUARD | 商人护卫 |
| SCOUT MINION | 斥候仆从 |
| ATTACK MINION | 战斗仆从 |
| CARRY MINION | 搬运仆从 |
| FETCH MINION | 拾取仆从 |
| GUARD MINION | 护卫仆从 |
| U-HAUL MINION | 拖运仆从 |
| FLAME ORB | 烈焰宝珠 |
| DIGGER WORM | 掘地蠕虫 |
| SKELETON | 骷髅 |
| AXEMAN | 斧兵 |
| BAD MERCHANT | 黑心商人 |
| MAGIC MERCHANT | 魔法商人 |
| EVIL GUARD MINION | 邪恶护卫仆从 |
| AXEMAN THIEF | 持斧窃贼 |
| GHOST | 幽灵 |
| WOLF | 狼 |
| DRAGOTH ATTACK MINION | 德拉戈斯的战斗仆从 |
| DOOR GHOST | 门扉幽灵 |
| DRU TAN | 德鲁·坦 |

咒式召唤的仆从与交易货品中的同名仆从采用同一名称。Ghost 统一作「幽灵」，Spectre 作「幽魂」。交易台上的出售、收购以商人为主语。

## 机关、商店设施与关键道具

| 原文 | 标准译名 |
| --- | --- |
| CAVERN TABLE | 洞窟石桌 |
| VORTEX | 漩涡 |
| BUSH | 灌木 |
| PILLAR | 立柱 |
| STALAGMITE | 石笋 |
| BOULDER | 巨石 |
| FACE PILLAR | 人面柱 |
| POWER CRYSTAL | 能量晶石 |
| FOUNTAIN | 喷泉 |
| TREE | 树木 |
| SKULL BRAZIER | 骷髅火盆 |
| CAVE IN | 塌方 |
| WOOD TABLE | 木桌 |
| MAGIK CAULDRON | 魔法坩埚 |
| SPIKED CAPSTAN | 尖刺绞盘 |
| EVIL FOUNTAIN | 邪恶喷泉 |
| PIPE SHAFT | 管道竖井 |
| LIGHTNING ROD | 避雷针 |
| BARREL | 木桶 |
| MAGIK REFLECTOR | 魔法反射镜 |
| BOILER | 锅炉 |
| TOMBSTONE | 墓碑 |
| MERCHANT TOMB | 商人墓 |
| TRADING TABLE (SELLS) | 交易台（出售） |
| TRADING TABLE (BUYS) | 交易台（收购） |
| OBELISK | 方尖碑 |
| VOID DOOR | 虚空之门 |
| STEAM ENGINE | 蒸汽机 |
| SPIKED WALL | 尖刺墙 |
| CHEST | 宝箱 |
| PEDISTAL | 台座 |
| Reflector | 反射镜 |
| Pump | 水泵 |
| Water Valve | 供水阀门 |
| Furnace | 火炉 |
| Staff | 手杖 |
| Snake Staff / Serpent Staff | 蛇杖 |
| Mana Blossom | 法力花 |
| Clan Key Piece | 氏族钥匙碎片 |
| Clan Chief Gem | 氏族首领宝石 |
| Master Key | 万能钥匙 |
| Rune Charm | 符文护符 |
| Sun Crest | 太阳纹章 |
| Moonstone | 月石 |
| Vacuum Fuse | 真空熔断器 |
| Large Gear | 大齿轮 |
| Cover Plate | 盖板 |
| Iron Key | 铁钥匙 |
| Blood Key | 血钥匙 |
| Moon Key | 月钥匙 |
| Lightning Key | 闪电钥匙 |
| Cross Key | 十字钥匙 |
| Onyx Key | 缟玛瑙钥匙 |
| Skull Key | 骷髅钥匙 |
| Gold Key | 金钥匙 |

卷轴上下文清楚时，氏族钥匙碎片可简称「钥匙碎片」。蛇杖配方的 GDAT 卷轴与地牢墙铭采用同一译文。

## 十六位英雄

姓名音译，含义明确的称号译成中文。英雄名用于人物选择及查看界面时沿用下列全名。

| 原文 | 标准译名 |
| --- | --- |
| ALIAI MON | 阿莱娅·蒙 |
| KOL DEL TAC | 科尔·德尔·塔克 |
| ANDERS LIGHT WIELDER | 执光者安德斯 |
| HET FARVIL | 赫特·法维尔 |
| EQUUS | 埃奎斯 |
| GRAEN OZBOR | 格雷恩·奥兹博 |
| CLETUS | 克莱图斯 |
| BANE BLADE CLEAVER | 断刃者贝恩 |
| ODO ALU KAILO | 奥多·阿卢·凯洛 |
| CORDAIN DAWNKEEPER | 守曦者科尔丹 |
| TRESA VULPES | 特蕾萨·武尔佩斯 |
| SERI FLAMEHAIR | 焰发塞莉 |
| UGGO THE MAD | 狂人乌戈 |
| JAROD NIGHTWIELDER | 御夜者贾罗德 |
| TORHAM ZED | 托尔汉姆·泽德 |
| SAROS SHADOW FOLLOWER | 逐影者萨罗斯 |

## 本批文本出处

- Part 1 的 204 条 GDAT 记录按源文件主键和 `skip == false` 筛选。其中 Cat 23 的 11 条是脚本串，其余 193 条译为中文。
- `DUNGEON.DAT` 的有效 5-bit 墙铭用 `dungeon:11` 标记，定位信息随条目保存。另有 24 条地牢记录引用相同的 GDAT 文本，使用相应 GDAT 行的译文。
- Cat 26 的结尾文字为 `THE END`，译「终章」。所给本地提取中未发现剧情字幕。制作名单另见 [制作人员表](credits.md)，源为单独的英文图块。
