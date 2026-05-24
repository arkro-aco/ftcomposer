# ftcomposer

FamiTracker txt 编译器。`.ftc` → `.txt`，可直接导入 FamiStudio。

## 用法

```bash
python ftcomposer.py song.ftc          # 编译
python ftcomposer.py -r song.txt       # 反向
```

## 最简示例

```ini
[song]
title = Demo
rows = 32
speed = 6
tempo = 150

[instruments]
lead  = vol:2,4,8,12,14,15  duty:2
bass  = vol:15,15,14,13,12
drums = vol:15,12,8,4,0  loop:0

[beats]
basic = 0:D-#,0E  1:3-#,09  2:D-#,0B  3:5-#,04

[pattern Theme]
sq1 = D-4(0) F-4(4) G-4(8) A-4(12) C-5(16) A-4(20) vol=12
sq2 = F-4(0) D-4(4) E-4(8) F-4(12) A-4(16) F-4(20) vol=10
tri = D-2(0) A-1(8) G-2(16) A-1(24) vol=14
noise = beat(basic)

[order]
Theme * 2
```

完整语法参考 [SYNTAX.md](SYNTAX.md)。
