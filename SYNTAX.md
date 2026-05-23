# FamiTracker Composer (.ftc) 语法手册

## 概述

`.ftc` 是 FamiTracker txt 的简化源格式。用 `ftcomposer.py` 编译为 `.txt`：
```
python ftcomposer.py song.ftc          → song.txt
python ftcomposer.py -r song.txt       → song.ftc  (反向)
```

核心简化：
- 按声道独立写音符，自动合并为 5 声道 ROW
- 静默自动填充（`... .. . ...`）
- ORDER 支持循环（`* N`）
- 乐器参数化（一行描述完整音色）

---

## 文件结构

```
# 注释以 # 开头，空行忽略

[song]                  # 必选: 歌曲元数据
title = ...
author = ...
rows = 32
speed = 6
tempo = 150

[instruments]           # 必选: 乐器定义
name = vol:... [duty:N] [arp:...] [loop:N]

[beats]                 # 可选: 鼓点模板
name = 0:NOTE,VOL 1:NOTE,VOL ...

[pattern Name]          # 可选 speed= 和 4 声道
speed = Fxx
sq1 = NOTE(ROW[,VOL]) ...
sq2 = ...
tri = ...
noise = beat(name) | NOTE(ROW) ...

[order]                 # 必选: 排列 + 循环
Name * N
```

## [song] 段

```ini
[song]
title = "歌名"          # 必填
author = "作者"          # 选填
rows = 32                # 每 pattern 行数 (偶数)
speed = 6                # FamiTracker speed (1-31)
tempo = 150              # FamiTracker tempo
```

## [instruments] 段

每个乐器一行，格式 `名称 = 参数...`。**按定义顺序自动分配声道**：第 1 个 → Sq1(inst 0)，第 2 个 → Sq2(inst 1)，第 3 个 → Tri(inst 2)，第 4 个 → Noise(inst 3)。

### 参数

| 参数 | 格式 | 示例 | 生成 MACRO |
|------|------|------|-----------|
| `vol:V1,V2,...` | 音量包络值序列 | `vol:2,4,8,12,14,15,15` | type 0 |
| `duty:N` | 占空比 (0-3) | `duty:2` (50%方波) | type 4 |
| `arp:V1,V2,V3` | 琶音半音序列 | `arp:0,3,7` (小三和弦) | type 1 |
| `loop:N` | 循环起始索引 | `loop:0` | — |
| `release:N` | 释放起始索引 | `release:8` | — |

### 示例

```ini
[instruments]
lead  = vol:1,3,6,10,13,14,15,15,15  duty:2           # Sq1: 慢启动弦乐
pad   = vol:1,2,4,7,9,11,12,12,12    duty:1           # Sq2: 柔垫音
bass  = vol:15,15,14,13,12,11,10                        # Tri: 贝斯 (无 duty)
drums = vol:15,13,9,5,2,1,0  loop:0                    # Noise: 打击乐衰减
```

带琶音的乐器：
```ini
arp_lead = vol:2,4,8,12,14,15  arp:0,3,7  duty:2       # 小三和弦琶音
```

## [beats] 段（可选）

定义可复用的鼓点模板。

```ini
[beats]
basic   = 0:D-#,0E  1:3-#,09  2:D-#,0B  3:5-#,04
sparse  = 0:D-#,0D  2:D-#,09                    # 只打第 1、3 拍
```

格式：`拍号:音符,音量`，空格分隔。拍号从 0 开始，每拍间隔 `rows / 拍数` 行。
常用 Noise 音色：`D-#`(低音鼓) `3-#`(军鼓) `0-#`(高音镲) `7-#`(中高)

## [pattern Name] 段

### speed（可选）

在 pattern 第一行注入速度效果：
```ini
[pattern Climax]
speed = F04       # F04 → 高速，F09 → 慢速
```

### 声道语法

| 声道 | 对应 NES 通道 | 固定乐器索引 |
|------|-------------|-------------|
| `sq1` | 方波 1 | inst 0 |
| `sq2` | 方波 2 | inst 1 |
| `tri` | 三角波 | inst 2 |
| `noise` | 噪音 | inst 3 |

每声道一行，格式 `CH = 事件...`。

### 音符事件

```
NOTE(ROW)           # 单音符，在某行触发
NOTE(ROW,VOL)       # 带音量（十六进制 0-F）
NOTE(ROW,LENGTH)    # 长音，持续 LENGTH 行
---                 # 停止音符
===                 # 释放音符
.                   # 跳过一个节拍位置
beat(NAME)          # 引用 [beats] 模板（仅 noise）
```

#### 示例

```ini
# 长音 drone（持续 32 行）
tri = D-2(0,32) vol=15

# 旋律序列（每 4 行一个音）
sq1 = D-4(0) F-4(4) G-4(8) A-4(12) C-5(16) A-4(20) G-4(24) F-4(28) vol=12

# 带独立音量（十六进制）
sq1 = D-4(0,C) F-4(4,B) G-4(8,C) A-4(12,C)

# 有间隔（. 跳过）
sq1 = D-4(0) . . . A-4(16) . . . F-4(28)

# 贝斯（低八度）
tri = D-2(0) A-1(8) G-2(16) A-1(24) vol=15

# 引用鼓点模板
noise = beat(basic)

# 直接写鼓点序列
noise = D-#(0,E) 0-#(2,6) 3-#(4,A) 0-#(6,6)
```

### . 跳拍规则

`.` 自动按上一个相邻音符的间距跳进。无历史则默认 4 行/拍。

```ini
# 以下等价：
sq1 = D-4(0) . . . A-4(16)    # 三拍间隔
sq1 = D-4(0) . F-4(8) . A-4(16)   # 检测到 8 行间距
```

### vol= 后缀

行尾 `vol=N` 为该行所有未指定音量的音符设置默认音量。

```ini
sq1 = D-4(0) F-4(4) G-4(8) vol=12    # 全部音量 12
sq1 = D-4(0,E) F-4(4) G-4(8) vol=12 # 第一个音量 E，其余 12
```

## [order] 段

```ini
[order]
Intro   * 1        # 播放 1 次
Theme   * 2        # 循环 2 次
Climax  * 2        # 循环 2 次
Outro   * 1
```

- `* N` 表示该 pattern 在 ORDER 中连续重复 N 次
- 每个 pattern 名必须匹配 `[pattern Name]` 的 Name

## 完整示例

一个 D 小调 4 段曲：

```ini
[song]
title = D Minor Demo
author = Claude
rows = 32
speed = 6
tempo = 150

[instruments]
lead   = vol:2,4,8,12,14,15,15,15  duty:2
harmony = vol:3,7,10,12,12,12,12  duty:1
bass   = vol:15,15,15,14,13,12
drums  = vol:15,12,8,4,0  loop:0

[beats]
basic  = 0:D-#,0E  1:3-#,09  2:D-#,0B  3:5-#,04

[pattern Intro]
speed = F09
sq1 = D-4(0,32) vol=10
sq2 = F-4(0,32) vol=8
tri = D-2(0,32) vol=15
noise = beat(basic)

[pattern Theme]
speed = F06
sq1 = D-4(0) F-4(4) G-4(8) A-4(12) C-5(16) A-4(20) G-4(24) F-4(28) vol=12
sq2 = F-4(0) D-4(4) E-4(8) F-4(12) A-4(16) F-4(20) E-4(24) D-4(28) vol=10
tri = D-2(0) A-1(8) G-2(16) A-1(24) D-2(28) vol=15
noise = beat(basic)

[pattern Climax]
speed = F05
sq1 = D-5(0) F-5(4) G-5(8) A-5(12) vol=14
sq2 = F-5(0) D-5(4) E-5(8) F-5(12) vol=12
tri = D-3(0) D-2(4) G-2(8) A-2(12) vol=15
noise = beat(basic)

[pattern Outro]
speed = F08
sq1 = D-5(0) A#4(8) A-4(16) G-4(24) vol=10
sq2 = F-5(0) D-5(8) C-5(16) A#4(24) vol=8
tri = D-2(0,32) vol=15
noise = D-#(0,D) . D-#(16,9)

[order]
Intro   * 1
Theme   * 2
Climax  * 2
Outro   * 1
```

编译：
```
python ftcomposer.py song.ftc   →  song.txt (可直接导入 FamiStudio)
```

## 内置预置音色（Python API 用）

在 Python 代码中可直接引用预置名，无需手写 vol 参数：

| 预置名 | 等效参数 |
|--------|---------|
| `string` | `vol:2,4,8,12,14,15,15,15,15,14,12,10,7,4,2,0` |
| `soft_string` | `vol:3,7,10,12,12,12,12,12,10,7,3,0` |
| `bass` | `vol:15,15,15,15,14,14,13,13,12,12,11,11,10,10,10,10` |
| `drums` | `vol:15,13,9,5,2,1,0 loop:0` |

## 反向转换限制

`python ftcomposer.py -r song.txt` 可将现有 FamiTracker txt 转为 .ftc，但：
- 相邻音符间距不规律的 pattern 会产生冗长序列
- 密集鼓点（几乎每行都有）无法压缩为 beat 模板
- 原始 macro 数据完整保留至 `[instruments]`

## 常见和弦琶音速查

| 和弦 | arp 值 | 构成 |
|------|--------|------|
| 大三 | `0,4,7` | 根音 +4 +7 半音 |
| 小三 | `0,3,7` | 根音 +3 +7 半音 |
| 减三 | `0,3,6` | 根音 +3 +6 半音 |
| 挂四 | `0,5,7` | 根音 +5 +7 半音 |
