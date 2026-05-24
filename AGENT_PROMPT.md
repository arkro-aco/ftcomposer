# Agent 编曲指令

## 任务
使用 FamiTracker Composer (ftcomposer) 工具，根据用户的需求创作 NES 8-bit 音乐。编写 `.ftc` 源文件，编译为 FamiTracker txt。

## 工具位置
```
Tools/ftcomposer.py          ← 引擎
Tools/ftcomposer-syntax.md   ← 详细语法
Music/*.ftc                  ← 已有示例
```

## 编译方式
```bash
# 源文件 → FamiTracker txt（可直接导入 FamiStudio）
python Tools/ftcomposer.py Music/歌名.ftc

# 验证导入
cd FamiStudio\bin\Release\net8.0
./FamiStudio.exe ..\..\..\..\Music\歌名.txt famistudio-txt-export ..\..\..\..\Music\歌名_verify.txt
```

## .ftc 文件格式

5 个段：`[song]` → `[instruments]` → `[beats]` → `[pattern ...]` → `[order]`

### [song]
```ini
[song]
title = 歌名
author = 作者
rows = 32          # 每 pattern 行数，偶数
speed = 6          # 全局速度 (1-31)，越小越快
tempo = 150        # FamiTracker tempo
```

### [instruments]
按顺序对应 Sq1(inst0)、Sq2(inst1)、Tri(inst2)、Noise(inst3)。

参数：`vol:值序列` `duty:N` `arp:半音序列` `loop:N` `release:N`
```ini
[instruments]
lead  = vol:2,4,8,12,14,15,15,15  duty:2       # Sq1: 慢启动弦乐, 50%方波
pad   = vol:1,2,4,7,9,11,12,12    duty:1       # Sq2: 柔垫音, 25%方波
bass  = vol:15,15,15,14,13,12                   # Tri: 贝斯
drums = vol:15,13,9,5,2,1,0  loop:0            # Noise: 打击乐衰减
```

### [beats] 可选
```ini
[beats]
basic   = 0:D-#,0E  1:3-#,09  2:D-#,0B  3:5-#,04    # 强/弱/强/弱
sparse  = 0:D-#,0D  2:D-#,09                          # 只有第1,3拍
```

鼓音色：`D-#`(低音鼓) `3-#`(军鼓) `0-#`(高音镲) `7-#`(中镲)
每拍间隔 = rows / 拍数（32行4拍 = 每8行一拍）

### [pattern Name]
4 声道写法：`sq1` `sq2` `tri` `noise`

音符格式：
```
NOTE(ROW)           # 单音符，指定行号触发
NOTE(ROW,VOL)       # 带音量（十六进制 0-F）
NOTE(ROW,LENGTH)    # 长音，持续 LENGTH 行
---                 # 停止音符
===                 # 释放音符
.                   # 跳过一个节拍位置
beat(NAME)          # 引用 [beats] 模板（仅 noise）
```

```ini
[pattern Intro]
sq1 = A-4(0,32) vol=8                    # 长音 drone，32行
sq2 = C-5(0,32) vol=6
tri = A-2(0,32) vol=13
noise = beat(sparse)

[pattern Theme]
sq1 = A-4(0) C-5(4) E-5(6) A-4(8)  F-4(12) A-4(14) C-5(16) F-4(20) vol=12
sq2 = E-4(0) A-4(4) C-5(6) E-4(8)  C-4(12) F-4(14) A-4(16) C-4(20) vol=10
tri = A-2(0) . A-2(8) .  F-2(12) . C-2(18) .  G-2(22) . C-3(28) . vol=14
noise = beat(basic)
```

### [order] 循环
```ini
[order]
Intro    * 1    # 1次
Theme    * 2    # 循环2次
Outro    * 1
```

## 音乐创作指南

### 调式与音域
常用调式及其音符（八度3）：
- C大: C-3 D-3 E-3 F-3 G-3 A-3 B-3
- D小: D-3 E-3 F-3 G-3 A-3 A#3 C-4
- A小: A-3 B-3 C-4 D-4 E-4 F-4 G-4

音域限制：C-0(1) 到 B-7(96)
贝斯通常用八度1-2（A-1~A-2），旋律用八度4-5（A-4~A-5）

### 和弦进行参考
```
经典进行：Am-F-C-G  /  Dm-Gm-Am-Dm  /  C-Am-F-G  /  Am-Dm-Em-Am
```

### 琶音编码（用于 arp 参数）
| 和弦 | arp值 | 类型 |
|------|-------|------|
| 小三 | `0,3,7` | 阴暗、忧伤 |
| 大三 | `0,4,7` | 明亮、辉煌 |
| 挂四 | `0,5,7` | 悬疑、未解决 |

### 鼓点节奏
每 pattern 32行 = 4拍，每拍8行（行号按8递增）：
- 第1拍(行0): 强拍打击 D-#,0E
- 第2拍(行8): 弱拍军鼓 3-#,09  
- 第3拍(行16): 强拍打击 D-#,0B
- 第4拍(行24): 弱拍镲音 5-#,04

### 避免事项
- **不要变速**：整个曲子用统一的 `speed`（在 [song] 设一次，不要在 pattern 里加 `speed = Fxx`），突然变速让歌曲割裂
- **不要超过音域**：C-0 到 B-7
- **贝斯不要太跳跃**：多用根音和五度（如 A-2→E-2），避免超过一个八度的跳跃
- **不要所有 pattern 都相同**：给每个 section 不同的旋律
- **鼓不要每行都打**：留空隙才有呼吸感

### 结构建议
```
Intro(drone) → Verse(主题) → PreChorus(推高) → Chorus(高潮,可循环)
→ Bridge(转折) → Solo(炫技) → Chorus(再现) → Outro(渐弱)
```

## 参考示例

### 最短示例 (4 pattern, 带循环)
```ini
[song]
title = Demo
rows = 32
speed = 6
tempo = 150

[instruments]
lead = vol:2,4,8,12,14,15  duty:2
bass = vol:15,15,14,13,12
drums = vol:15,12,8,4,0  loop:0

[beats]
basic = 0:D-#,0E  1:3-#,09  2:D-#,0B  3:5-#,04

[pattern A]
sq1 = D-4(0) F-4(4) G-4(8) A-4(12) C-5(16) A-4(20) G-4(24) F-4(28) vol=12
tri = D-2(0) . A-1(8) . G-2(16) . A-1(24) D-2(28) vol=14
noise = beat(basic)

[pattern B]
sq1 = D-5(0) F-5(4) G-5(8) A-5(12) vol=14
tri = D-3(0) D-2(4) G-2(8) A-2(12) vol=15
noise = beat(basic)

[pattern C]
sq1 = D-4(0,32) vol=8
tri = D-2(0,32) vol=13
noise = 0:D-#,0D  2:D-#,09

[order]
C * 1
A * 2
B * 2
A * 1
C * 1
```

## 工作流程

1. **理解需求**：调式、速度、情绪、是否要求特定结构
2. **设计音色**：根据情绪选 vol 包络（慢启动→庄严，快速→活泼）
3. **规划结构**：Intro→Verse→Chorus→Outro，标记哪些需要用循环
4. **写 .ftc**：先写 [song] + [instruments] + [beats]，再逐个 pattern，最后 [order]
5. **编译验证**：`python Tools/ftcomposer.py Music/歌名.ftc`，无报错后导入 FamiStudio 验证
6. **如报错**：检查音域、note 格式、括号匹配、音量值是否 0-F

## 已有的完整示例
- `Music/eternal_horizon.ftc` — D小调，10 pattern，弦乐+垫音
- `Music/midnight_voyage.ftc` — A小调，13 pattern + 循环 = 17 节
- `Tools/demo_song.ftc` — D小调，4 pattern 最简单示例
