# ftcomposer (.ftc) 语法手册

## 概述

`.ftc` 是 FamiTracker txt 的简化源格式。编译为 `.txt` 后可直接导入 FamiStudio。

```bash
python ftcomposer.py song.ftc          # → song.txt
python ftcomposer.py -r song.txt       # → song.ftc (反向)
```

核心简化：按声道独立写音符并自动合并、静默自动填充、ORDER 循环、乐器参数化、多曲支持。

---

## [song] 段

```ini
[song]
title = "歌名"          # 必填
author = "作者"          # 选填
rows = 32                # 每 pattern 行数
speed = 6                # FamiTracker speed (1-31)
tempo = 150              # FamiTracker tempo
columns = 8 3 3 3...     # 通道数和每通道效果列数 (可选, 默认 5)
expansion = 1            # 扩展芯片码 (可选)
copyright = "2024"       # 版权 (可选)
```

---

## [instruments] 段

每个乐器一行。第 1 个 → Sq1(inst 0)，第 2 个 → Sq2(inst 1)... 可通过 `_inst` 声明覆盖。

### 参数

| 参数 | 格式 | 示例 |
|------|------|------|
| `vol:V1,V2,...` | 音量包络值 | `vol:2,4,8,12,14,15` |
| `duty:N1,N2,...` | 占空比 | `duty:2` 或 `duty:2,0` (多值) |
| `arp:V1,V2,...` | 琶音半音差 | `arp:0,3,7` (小三和弦) |
| `loop:N` | 循环起始索引 | `loop:0` |
| `release:N` | 释放起始索引 | `release:8` |

```ini
[instruments]
lead  = vol:1,3,6,10,13,14,15,15  duty:2
bass  = vol:15,15,14,13,12
drums = vol:15,13,9,5,2,1,0  loop:0
arp   = vol:2,4,8,12  arp:0,3,7  duty:2
```

---

## [beats] 段（可选）

```ini
[beats]
basic   = 0:D-#,0E  1:3-#,09  2:D-#,0B  3:5-#,04
sparse  = 0:D-#,0D  2:D-#,09
```

格式：`拍号:音符,音量`，空格分隔。Noise 音色：`D-#`(低音鼓) `3-#`(军鼓) `0-#`(高音镲)。

---

## 音符格式

| 语法 | 含义 |
|------|------|
| `D-4(0)` | 第 0 行触发 |
| `D-4(0,C)` | 带音量 C (十六进制) |
| `D-4(0,C,F=V00,...)` | 带效果值 |
| `D-4(0,C,i=06)` | 指定乐器 (覆写 `_inst`) |
| `---(ROW)` | 停止音符 |
| `===`(ROW) | 释放音符 |
| `---(ROW,9,F=B00)` | 停止带音量+效果 |
| `...(ROW,4)` | 静默行带音量 |
| `beat(NAME)` | 引用鼓模板 |

### 声道

| 声道 | NES 通道 | 默认 inst |
|------|---------|----------|
| `sq1` | 方波 1 | 0 |
| `sq2` | 方波 2 | 1 |
| `tri` | 三角波 | 2 |
| `noise` | 噪音 | 3 |
| `dpcm` | DPCM | 4 |
| `exp5...` | 扩展芯片 | 5+ |

### 示例

```ini
[pattern Theme]
sq1 = D-4(0) F-4(4) G-4(8) A-4(12) vol=12
tri = D-2(0) A-1(8) G-2(16) A-1(24) vol=14
noise = beat(basic)
dpcm = C-3(0) . C-3(16)

[pattern Theme2]
sq1_inst = lead echo     # 用指定乐器名
sq1 = D-4(0) F-4(4,i=06) G-4(8)   # i=06 覆写单个音符乐器
```

---

## [order] 段

```ini
[order]
Intro    * 1
Theme    * 2     # 循环 2 次
Outro    * 1
```

每声道独立引用（多曲反向转换使用）：
```ini
[order]
P00:P00:P00:P00:P00 * 1
P01:P00:P00:P01:00 * 2
```

---

## 多曲支持 — [track] 段

一个 `.ftc` 可包含多首歌曲。共享 `[song]` 和 `[instruments]`，每首独立 `[track]`。

```ini
[song]
title = Nice OST
rows = 32
speed = 6
tempo = 150

[instruments]
lead = vol:2,4,8,12,14,15  duty:2
...

[track "Title"]
rows = 144
speed = 1
tempo = 150

[pattern Title:Pattern 00]
sq1 = ...

[order Title]
Title:Pattern 00 * 1

[track "Boss 1"]
rows = 128
speed = 1

[pattern Boss 1:Pattern 00]
sq1 = ...

[order Boss 1]
Boss 1:Pattern 00 * 1
```

---

## DPCM 采样

```ini
[dpcm]
kick = 0F 0E 0D 0C 0B FF FE FD FC ...
snare = AA 55 AA 55 ...

[keydpcm]
dpcm_inst = 3,0=kick,15,0  3,1=kick,15,0  3,2=snare,15,0
# 格式: 八度,半音=采样名,音高,循环
```

---

## 内置预置音色

```python
s.add_instruments("string", "bass", "drums")
```

| 预置名 | 音量包络 |
|--------|---------|
| `string` | 慢启动弦乐 |
| `soft_string` | 柔和垫音 |
| `bass` | 贝斯衰减 |
| `drums` | 打击乐 |

---

## 反向转换

```bash
python ftcomposer.py -r song.txt   # FamiTracker txt → .ftc
```

自动检测多曲、保留 MACRO/INST 原始行、保留 KEYDPCM、DPCM 采样、扩展芯片乐器。

---

## 和弦琶音速查

| 和弦 | arp 值 |
|------|--------|
| 大三 | `0,4,7` |
| 小三 | `0,3,7` |
| 减三 | `0,3,6` |
| 挂四 | `0,5,7` |
