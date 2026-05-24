# ftcomposer

FamiTracker txt 编译器。输入简化的 `.ftc` 源文件，输出标准 FamiTracker txt，可直接导入 FamiStudio。

## 快速开始

```bash
# 编译 .ftc → .txt
python ftcomposer.py my_song.ftc

# 反向转换 .txt → .ftc
python ftcomposer.py -r my_song.txt
```

## .ftc 格式

```ini
[song]
title = My Song
author = Composer
rows = 32
speed = 6
tempo = 150

[instruments]
lead  = vol:2,4,8,12,14,15  duty:2
bass  = vol:15,15,14,13,12
drums = vol:15,12,8,4,0  loop:0

[beats]
basic = 0:D-#,0E  1:3-#,09  2:D-#,0B  3:5-#,04

[pattern Intro]
sq1 = D-4(0,32) vol=10
sq2 = F-4(0,32) vol=8
tri = D-2(0,32) vol=14
noise = beat(basic)

[pattern Theme]
sq1 = D-4(0) F-4(4) G-4(8) A-4(12) C-5(16) A-4(20) vol=12
sq2 = F-4(0) D-4(4) E-4(8) F-4(12) A-4(16) F-4(20) vol=10
tri = D-2(0) A-1(8) G-2(16) A-1(24) vol=14
noise = beat(basic)

[order]
Intro  * 1
Theme  * 2
```

## 音符格式

| 语法 | 含义 |
|------|------|
| `D-4(0)` | 第 0 行触发 D-4 |
| `D-4(0,C)` | 带音量 C |
| `D-4(0,32)` | 长音 32 行 |
| `D-4(0,C,F=V00)` | 带效果 |
| `D-4(0,C,i=06)` | 指定乐器 |
| `---(ROW)` | 停止音符 |
| `beat(NAME)` | 引用鼓模板 |

## 多曲支持

```ini
[track "Song 1"]
rows = 160
speed = 1

[pattern Song1:Pattern 00]
sq1 = ...

[order Song1]
00 * 1

[track "Song 2"]
rows = 128
...
```

## 乐器参数

`vol:V1,V2,...` 音量包络 | `duty:N` 占空比 | `arp:V1,V2,V3` 琶音 | `loop:N` 循环点

```ini
lead = vol:1,3,6,10,13,14,15,15  duty:2
arp_lead = vol:2,4,8,12  arp:0,3,7  duty:2
```

## DPCM 采样

```ini
[dpcm]
kick = 0F 0E 0D 0C 0B FF FE FD ...

[keydpcm]
dpcm_inst = 3,0=kick,15,0

[pattern Theme]
dpcm = C-3(0) . C-3(8) . C-3(16)
```

## 语法手册

完整语法参考 [SYNTAX.md](SYNTAX.md)。

## License

MIT
