# ftcomposer 架构

## 项目定位

FamiTracker txt 编译器。输入 `.ftc` 源文件，输出可直接导入 FamiStudio 的 `.txt`。支持反向转换（`-r`）。

## 数据流

```
.ftc 源文件                    FamiTracker .txt
    │                              ▲
    ▼                              │
 load_ftc()  ───► FtSong ───► export()
    │               ▲              
    │               │              
    └─── _parse_ftc_section()
         解析 7 个段:
         [song]          → 元数据
         [instruments]   → MACRO + INST2A03
         [dpcm]          → DPCMDEF/DPCM
         [keydpcm]       → KEYDPCM
         [beats]         → 鼓模板 (内部)
         [pattern ...]   → ROW 行
         [order]         → ORDER 行

反向: -r 模式
  FamiTracker txt → 逐行解析 → .ftc 七段输出
```

## 核心类

### FtSong
```
属性: title, author, rows, speed, tempo, num_channels
列表: _macros[], _insts[], _patterns[], _order[]
DPCM: _dpcm_lines[], _keydpcm_lines[]
计数器: _macro_count = {0: N_vol, 1: N_arp, 4: N_duty}
方法: add_pattern(), order_repeat(), export()
```

### Pattern
```
属性: name, rows, speed_effect, num_channels
声道: sq1, sq2, tri, noise, dpcm (Channel 对象)
扩展: _ext[N] (exp5, exp6, ...)
方法: generate_rows(), get_ch(name)
```

### Channel
```
存储: _events = {row: cell_str}
方法: put(row, note, inst, vol, fx)
      hold(note, start, len, inst, vol)
      notes("D-4 F-4 . G-4", step=4, vol=12)
      beats({0: "D-#,0E", ...}, rows=32)
      sequence([(0,"D-4"), (8,"F-4")])
```

## 关键设计

### MACRO 按 type 独立编号
FamiTracker 的 INST2A03 包络引用是 per-type 索引（不跨 type 编号）。
ftcomposer 维护三个计数器 `_macro_count = {0:N, 1:N, 4:N}`。

### ORDER 每声道独立引用
- 简单: `Chorus * 2` (全声道同一 pattern)
- 每声道: `P0:P1:P2:P3:P4 * 1` (5个声道各用不同 pattern)
- 扩展: `P0:P1:...:P12 * 1` (13声道, 如 N163)
反向转换自动检测并输出正确格式。

### 通道数动态
从 COLUMNS 行 / `columns = N` 声明读取。所有硬编码 `5` 已去除。支持 5ch~20ch。

### 音符格式
```
NOTE(ROW)         # 单音符
NOTE(ROW,VOL)     # 带音量
NOTE(ROW,LENGTH)  # 长音
--- / ===         # 停止/释放
.                 # 跳拍
beat(NAME)        # 鼓模板
```

## 测试

27 首 Demo Songs 完整 round-trip 通过 (fms→txt→ftc→txt→FamiStudio导入):
5ch 标准 12首 + 6~8ch 8首 + 11ch VRC7 2首 + 13~20ch N163/其他 5首。Zero Error。
