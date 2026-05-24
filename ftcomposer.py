"""
FamiTracker txt 生成器 —— 只写音乐事件，其余自动填充。

用法:
    from ftcomposer import FtSong

    s = FtSong("Demo", rows=32, speed=6, tempo=150)
    s.add_instruments("string", "bass", "drums")

    # 引子: 四声道长音 + 鼓点
    intro = s.add_pattern(speed_effect="F09")
    intro.sq1.hold("D-4", 0, 32, vol=10)
    intro.sq2.hold("F-4", 0, 32, vol=8)
    intro.tri.hold("D-2", 0, 32, vol=15)
    intro.noise.beats({0:"D-# 0E", 2:"D-# 0B", 1:"7-# 04", 3:"5-# 04"})

    # 主旋律
    theme = s.add_pattern(speed_effect="F06")
    theme.sq1.notes("D-4 F-4 G-4 A-4 C-5 A-4 G-4 F-4", vol=12, step=4)
    theme.sq2.notes("F-4 D-4 E-4 F-4 A-4 F-4 E-4 D-4", vol=10, step=4)
    theme.tri.notes("D-2 . A-1 . G-2 . A-1 D-2", vol=15, step=4)
    theme.noise.beats({0:"D-# 0E", 2:"D-# 0B", 1:"3-# 09", 3:"5-# 04"})

    s.order("00 00 00 00 00", "01 01 01 01 00")
    s.export("output.txt")
"""

# ============================================================
# 默认模板
# ============================================================

HEADER_TEMPLATE = """# FamiTracker text export 0.4.2

# Song information
TITLE           "{project_title}"
AUTHOR          "{author}"
COPYRIGHT       "{copyright}"

# Song comment
COMMENT         ""
# Global settings
MACHINE         0
FRAMERATE       0
EXPANSION       {expansion}
VIBRATO         1
SPLIT           32

# Macros
{macros}
{dpcm}
# Instruments
{instruments}{keydpcm}{extra}

# Tracks
TRACK{rows:4}{speed:4}{tempo:4} "{title}"
COLUMNS : {columns}

{order}
{patterns}
# End of export
"""

# ============================================================
# 预置音色
# ============================================================

# 预置音色: 返回 (macro_line, inst_line) 元组
def _fmt_macro(mtype, idx, loop, release, arp, values):
    """FamiStudio 兼容的 MACRO 格式"""
    return f"MACRO{mtype:8} {idx:4} {loop:4} {release:4} {arp:4} : {' '.join(str(v) for v in values)}"

def _preset_string(name, values, loop=-1, release=-1):
    return _fmt_macro(0, "{idx}", loop, release, 0, values)

def _preset_inst(name):
    return 'INST2A03   {inst_idx}     {idx}  -1  -1  -1  -1 "{name}"'

PRESETS = {
    "string":       (_preset_string("string", [2,4,8,12,14,15,15,15,15,14,12,10,7,4,2,0]), _preset_inst("String")),
    "soft_string":  (_preset_string("soft", [3,7,10,12,12,12,12,12,10,7,3,0]), _preset_inst("Harmony")),
    "bass":         (_preset_string("bass", [15,15,15,15,14,14,13,13,12,12,11,11,10,10,10,10]), _preset_inst("Bass")),
    "drums":        (_preset_string("drums", [15,13,9,5,2,1,0], loop=0), _preset_inst("Drums")),
    "arp_dm":       (_fmt_macro(1, "{idx}", 0, -1, 0, [0, 3, 7]), None),
}

# ============================================================
# 辅助函数
# ============================================================

def _token(cell, fx_count=1):
    """格式化一个声道单元格，None 表示静默。fx_count=效果列数"""
    if cell is not None:
        # 补齐效果列到 fx_count
        tokens = cell.split()
        while len(tokens) < 3 + fx_count:
            tokens.append("...")
        return " ".join(tokens)
    # 静默：3 基本字段 + N 个 ...
    return "... .. . " + " ".join(["..."] * fx_count)


def _note_row(channels, num_ch=5, fx_per_ch=None):
    """生成一行 ROW 数据，channels 是每声道 cell 列表"""
    if fx_per_ch is None:
        fx_per_ch = [1] * num_ch
    parts = []
    for i in range(num_ch):
        cell = channels[i] if i < len(channels) else None
        fx = fx_per_ch[i] if i < len(fx_per_ch) else 1
        parts.append(_token(cell, fx))
    return f" : {' : '.join(parts)}"


def _parse_note_list(text, inst_idx=0, vol=None, step=None):
    """
    解析简写音符字符串，返回 [(row, cell_str), ...] 列表。
    例如: "D-4 . . F-4 G-4 A-4 . C-5"  (用空格分隔，. 表示跳过)
    step 默认为 4 (每拍占 4 行，适用于 rows=32, speed=6)
    """
    if step is None:
        step = 4
    tokens = text.split()
    result = []
    for i, t in enumerate(tokens):
        if t == ".":
            continue
        row = i * step
        vol_str = f"{vol:X}" if vol is not None else "."
        cell = f"{t} {inst_idx:02X} {vol_str} ..."
        result.append((row, cell))
    return result


# ============================================================
# 核心类
# ============================================================

class Channel:
    """单声道数据，存储 (row, cell_string) 事件"""
    def __init__(self):
        self._events = {}  # row -> cell_str

    def put(self, row, note, inst=0, vol=None, fx=None):
        """在指定行放置一个音符"""
        v = f"{vol:X}" if vol is not None else "."
        self._events[row] = f"{note} {inst:02X} {v} {fx if fx else '...'}"

    def hold(self, note, start_row, length, inst=0, vol=None):
        """长音: 只在起始行写音符，后续自动延续"""
        self.put(start_row, note, inst=inst, vol=vol)
        # 无需处理后续行, 输出时会自动填 ...

    def notes(self, text, inst=0, vol=None, step=4):
        """简写方式批量放置音符: "D-4 F-4 . G-4" """
        for row, cell in _parse_note_list(text, inst, vol, step):
            self._events[row] = cell

    def sequence(self, pairs, inst=0, vol=None):
        """
        手动方式批量放置: [(row, note), ...]
        例如: [(0,"D-4"), (8,"F-4"), (16,"G-4")]
        """
        for row, note in pairs:
            self.put(row, note, inst=inst, vol=vol)

    def beats(self, beat_map, rows=32, inst_idx=3):
        """
        按节拍放置打击乐。
        beat_map 值可以是 "D-#,0E" (逗号) 或 "D-# 0E" (空格) 格式
        """
        rows_per_beat = rows // len(beat_map) if beat_map else 8
        for beat, cell in beat_map.items():
            row = beat * rows_per_beat
            if not cell or cell == ".":
                continue
            # 支持 "D-#,0E" 和 "D-# 0E" 两种格式
            sep = "," if "," in cell else " "
            parts = cell.replace(",", " ").split()
            if len(parts) >= 2:
                note, vol = parts[0], parts[1]
                self.put(row, note, inst=inst_idx, vol=int(vol, 16))
            else:
                self._events[row] = cell

    def __getitem__(self, row):
        return self._events.get(row)


class Pattern:
    """一个 Pattern = N 个声道 × M 行"""
    def __init__(self, name, rows, speed_effect=None, num_channels=5, fx_per_ch=None):
        self.name = name
        self.rows = rows
        self.speed_effect = speed_effect
        self.num_channels = num_channels
        self.fx_per_ch = fx_per_ch or [1] * num_channels
        self.sq1 = Channel()
        self.sq2 = Channel()
        self.tri = Channel()
        self.noise = Channel()
        self.dpcm = Channel()
        self._ext = [Channel() for _ in range(max(0, num_channels - 5))]

    def _all_channels(self):
        return [self.sq1, self.sq2, self.tri, self.noise, self.dpcm] + self._ext

    def get_ch(self, name):
        """根据名称获取声道 Channel 对象"""
        if name == "sq1": return self.sq1
        if name == "sq2": return self.sq2
        if name == "tri": return self.tri
        if name == "noise": return self.noise
        if name == "dpcm": return self.dpcm
        if name.startswith("exp"):
            try:
                idx = int(name[3:]) - 5
                if 0 <= idx < len(self._ext):
                    return self._ext[idx]
            except ValueError:
                pass
        return None

    def generate_rows(self):
        """生成完整的 ROW 行列表"""
        lines = []
        all_ch = self._all_channels()
        for r in range(self.rows):
            sq1_cell = self.sq1[r]
            if r == 0 and self.speed_effect:
                if sq1_cell and sq1_cell != "... .. . ...":
                    parts = sq1_cell.split()
                    parts[3] = self.speed_effect
                    sq1_cell = " ".join(parts)
                else:
                    sq1_cell = f"... .. . {self.speed_effect}"
            cells = [sq1_cell] + [c[r] for c in all_ch[1:]]
            lines.append(_note_row(cells, self.num_channels, self.fx_per_ch))
        return lines


class FtSong:
    """FamiTracker 歌曲构建器"""
    def __init__(self, title="Untitled", author="Unknown",
                 rows=32, speed=6, tempo=150, num_channels=5):
        self.title = title
        self.project_title = title
        self.author = author
        self.rows = rows
        self.speed = speed
        self.tempo = tempo
        self.num_channels = num_channels
        self.columns_values = " ".join(["1"] * num_channels)
        self.fx_per_channel = [1] * num_channels
        self.copyright_str = ""
        self.expansion_str = "0"
        self._macros = []
        self._insts = []
        self._patterns = []
        self._order = []
        self._inst_counter = {}
        self._macro_count = {0: 0, 1: 0, 4: 0}  # 按 type 独立编号
        self._dpcm_lines = []   # DPCM 采样数据行
        self._keydpcm_lines = [] # KEYDPCM 映射行
        self._extra_lines = []   # N163CHANNELS 等额外行
        self._tracks = []        # 多曲: [(name, rows, speed, tempo)]
        self._track_orders = []  # 每曲的 order 列表
        self._track_patterns = [] # 每曲的 Pattern 列表

    # ---------- 音色 ----------
    def add_instruments(self, *names):
        """添加预置音色"""
        mc = self._macro_count
        for i, name in enumerate(names):
            p = PRESETS.get(name)
            if p is None:
                raise ValueError(f"Unknown preset: {name}. Available: {list(PRESETS.keys())}")
            macro_template, inst_template = p
            vol_idx = mc[0]
            mc[0] += 1
            self._macros.append(macro_template.format(idx=vol_idx))
            if inst_template:
                self._insts.append(
                    inst_template.format(idx=vol_idx, inst_idx=i, name=name.capitalize())
                )

    def add_macro(self, text):
        """手动添加 MACRO 行"""
        self._macros.append(text)

    def add_inst(self, text):
        """手动添加 INST 行"""
        self._insts.append(text)

    # ---------- Pattern ----------
    def add_pattern(self, name=None, speed_effect=None, rows=None):
        """创建一个新 Pattern"""
        idx = len(self._patterns)
        name = name or f"Pattern {idx:02X}"
        p = Pattern(name, rows or self.rows, speed_effect, self.num_channels, self.fx_per_channel)
        self._patterns.append(p)
        return p

    # ---------- 重复 ORDER ----------
    def order_repeat(self, *entries):
        """
        设置带循环的 ORDER。支持两种格式:
            s.order_repeat(("Intro",1), ("Theme",2))              # 所有声道相同
            s.order_repeat(("Intro:Intro:Intro:Intro:00", 2))     # 每声道独立
        """
        name_to_idx = {p.name: i for i, p in enumerate(self._patterns)}
        order_idx = 0
        for entry in entries:
            if isinstance(entry, str):
                name, count = entry, 1
            else:
                name, count = entry[0], entry[1] if len(entry) > 1 else 1
            # 解析 per-channel 格式 "A:B:C:D:E" → [A, B, C, D, E]
            if ":" in name:
                parts = name.split(":")
                if len(parts) >= 4:
                    pats = []
                    for pn in parts:
                        try:
                            pi = int(pn, 16)
                        except ValueError:
                            pi = name_to_idx.get(pn.strip(), 0)
                        pats.append(pi)
                    # 补齐 5 声道
                    while len(pats) < 4:
                        pats.append(0)
                    if len(pats) < 5:
                        pats.append(0)
                    # 补齐到 num_channels 个 pat_idx
                    while len(pats) < self.num_channels:
                        pats.append(0)
                    pats = pats[:self.num_channels]
                    for _ in range(count):
                        if order_idx >= 255:
                            break
                        self._order.append(" ".join(f"{x:02X}" for x in pats))
                        order_idx += 1
                    continue
            # 简单格式：所有声道同一个 pattern
            if name not in name_to_idx:
                raise ValueError(f"Unknown pattern: {name}")
            pat_idx = name_to_idx[name]
            pats = [pat_idx] * self.num_channels
            for _ in range(count):
                if order_idx >= 255:
                    break
                self._order.append(" ".join(f"{x:02X}" for x in pats))
                order_idx += 1

    def auto_order(self):
        """自动生成 ORDER，每个 pattern 独立索引"""
        for i in range(len(self._patterns)):
            pats = [i] * self.num_channels
            self._order.append(" ".join(f"{x:02X}" for x in pats))

    # ---------- 导出 ----------
    def export(self, filepath):
        """导出为 FamiTracker txt 文件"""
        # 共享头部（TITLE, MACRO, INST, DPCM, KEYDPCM）
        shared_header = HEADER_TEMPLATE.format(
            title=self.title,
            project_title=self.project_title,
            author=self.author,
            copyright=self.copyright_str,
            expansion=self.expansion_str,
            rows=self.rows,
            speed=self.speed,
            tempo=self.tempo,
            columns=self.columns_values,
            macros="\n".join(self._macros),
            instruments="\n".join(self._insts),
            extra=("\n" + "\n".join(self._extra_lines)) if self._extra_lines else "",
            dpcm=("\n" + "\n".join(self._dpcm_lines)) if self._dpcm_lines else "",
            keydpcm=("\n" + "\n".join(self._keydpcm_lines)) if self._keydpcm_lines else "",
            order="",
            patterns="",
        )

        # 生成每首的 TRACK + ORDER + PATTERN 块
        def _track_block(name, r, s, t, order_list, patterns, order_raw):
            # order_raw 是原始 ORDER 行 (FamiTracker 格式)
            olines = "\n".join(order_raw)
            plines = []
            for i, p in enumerate(patterns):
                plines.append(f"PATTERN {i:02X}")
                for row_idx, row in enumerate(p.generate_rows()):
                    plines.append(f"ROW {row_idx:02X}{row}")
                plines.append("")
            return f'TRACK{r:4}{s:4}{t:4} "{name}"\nCOLUMNS : {self.columns_values}\n\n{olines}\n\n' + "\n".join(plines)

        if self._tracks:
            # 多曲模式：每曲用独立的 orders + patterns
            track_blocks = []
            for ti, (t_name, t_rows, t_speed, t_tempo) in enumerate(self._tracks):
                t_orders = self._track_orders[ti] if ti < len(self._track_orders) else []
                t_patterns = self._track_patterns[ti] if ti < len(self._track_patterns) else []
                track_blocks.append(_track_block(t_name, t_rows, t_speed, t_tempo, t_orders, t_patterns,
                    [f"ORDER {i:02X} : {o}" for i, o in enumerate(t_orders)]))
            # 找到 "# Tracks" 行，替换为所有 track blocks
            content = shared_header.replace(
                f'TRACK{self.rows:4}{self.speed:4}{self.tempo:4} "{self.title}"\nCOLUMNS : {self.columns_values}\n\n',
                "\n".join(track_blocks) + "\n"
            )
            # 移除多余的 order/patterns 占位
            content = content.replace("{order}\n{patterns}\n", "")
        else:
            # 单曲模式
            order_lines = "\n".join(f"ORDER {i:02X} : {o}" for i, o in enumerate(self._order))
            pattern_lines = []
            for i, p in enumerate(self._patterns):
                pattern_lines.append(f"PATTERN {i:02X}")
                for r, row in enumerate(p.generate_rows()):
                    pattern_lines.append(f"ROW {r:02X}{row}")
                pattern_lines.append("")
            content = shared_header.replace(
                "{order}\n{patterns}\n",
                order_lines + "\n\n" + "\n".join(pattern_lines) + "\n"
            )

        with open(filepath, "w", encoding="utf-8") as f:
            f.write(content)
        return filepath


# ============================================================
# .ftc 格式解析器
# ============================================================

def _parse_note_seq(text, default_vol=None):
    """
    解析 .ftc 格式的音符序列，支持:
        D-4(0)          → row 0, default volume
        D-4(0,C)        → row 0, volume C
        D-4(0,C,F=XX,YY) → row 0, vol C, effects XX,YY
        vol=12          → 行尾设置默认音量
    返回 [(row, cell_str), ...] 列表。
    """
    tokens = text.split()
    result = []
    cursor = 0
    beat_step = None
    vol = default_vol

    for t in tokens:
        if t.startswith("vol="):
            vol = int(t[4:])
            continue
        if t == ".":
            if beat_step is None:
                beat_step = 4
            cursor += beat_step
            continue
        if t.startswith("...("):
            # 静默行带音量/效果: ...(ROW) ...(ROW,VOL) ...(ROW,F=XX)
            name, rest = t.split("(", 1)
            rest = rest.rstrip(")")
            parts = rest.split(",")
            row = int(parts[0])
            vol_char = "."; fx_str = ""
            for p in parts[1:]:
                if p.startswith("F="): fx_str = p[2:]
                elif len(p) == 1 and p in "0123456789ABCDEFabcdef": vol_char = p
            fx_tokens = fx_str.split(",") if fx_str else ["..."]
            cell = f"... .. {vol_char} {' '.join(fx_tokens)}"
            if beat_step is None and result:
                beat_step = row - result[-1][0]
            result.append((row, cell))
            continue
        if t.startswith("---") or t.startswith("==="):
            if "(" in t:
                name, rest = t.split("(", 1)
                rest = rest.rstrip(")")
                parts = rest.split(",")
                row = int(parts[0])
                vol_str = "."; fx_str = ""
                for p in parts[1:]:
                    if p.startswith("F="): fx_str = p[2:]
                    elif len(p) == 1 and p in "0123456789ABCDEFabcdef": vol_str = p
                fx_tokens = fx_str.split(",") if fx_str else ["..."]
                v = vol_str
                cell = f"{name} .. {v} {' '.join(fx_tokens)}"
            else:
                name, row = t, cursor
                cell = f"{name} .. . ..."
            result.append((row, cell))
            continue
        if "(" not in t:
            continue

        name, rest = t.split("(", 1)
        rest = rest.rstrip(")")
        # 提取 F= 和 i= 后缀
        fx_str = ""; inst_str = ""
        for suffix in [",F=", "F=", ",i=", "i="]:
            if suffix in rest:
                si = rest.index(suffix)
                val = rest[si + len(suffix):]
                # 找到下一个逗号或 )  或后缀结束
                end = len(val)
                for sep in [",F=", ",i="]:
                    if sep in val: end = min(end, val.index(sep))
                val = val[:end]
                if suffix in (",F=", "F="):
                    fx_str = val
                else:
                    inst_str = val
                rest = rest[:si] + rest[si+len(suffix)+len(val):]
                # 清理逗号
                rest = rest.rstrip(",")

        if rest.endswith(","): rest = rest[:-1]

        parts = rest.split(",") if rest else []
        row = int(parts[0]) if parts else 0
        note_vol = vol

        if len(parts) >= 2:
            p1 = parts[1].strip()
            if p1 and len(p1) == 1 and p1 in "0123456789ABCDEFabcdef":
                note_vol = int(p1, 16)

        if beat_step is None and len(result) >= 1:
            beat_step = row - result[-1][0]
        cursor = row

        v = f"{note_vol:X}" if note_vol is not None else "."
        inst = int(inst_str, 16) if inst_str else 0
        fx_tokens = fx_str.split(",") if fx_str else ["..."]
        cell = f"{name} {inst:02X} {v} {' '.join(fx_tokens)}"
        result.append((row, cell))

    return result


def _parse_beat_def(text):
    """解析节拍定义: '0:D-#,0E 1:3-#,09 2:D-#,0B 3:5-#,04'"""
    result = {}
    for pair in text.split():
        if ":" not in pair:
            continue
        beat_str, rest = pair.split(":", 1)
        beat = int(beat_str)
        result[beat] = rest
    return result


def _parse_ftc_section(filepath):
    """解析 .ftc 文件，返回 (sections_dict, ordered_section_names)"""
    with open(filepath, "r", encoding="utf-8") as f:
        lines = f.readlines()

    sections = {}
    order = []
    current_section = None
    current_lines = []

    for line in lines:
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("[") and line.endswith("]"):
            if current_section:
                sections[current_section] = current_lines
            current_section = line[1:-1].strip()
            order.append(current_section)
            current_lines = []
        elif current_section:
            current_lines.append(line)

    if current_section:
        sections[current_section] = current_lines

    return sections, order


def _is_channel_name(name):
    """判断是否是声道名 (sq1, sq2, tri, noise, dpcm, exp5, exp6, ...)"""
    if name in ("sq1", "sq2", "tri", "noise", "dpcm"):
        return True
    if name.startswith("exp") and name[3:].isdigit():
        return True
    return False


def load_ftc(filepath):
    """
    加载 .ftc 源文件，返回 (FtSong, output_path) 元组。
    输出路径为同目录下同名 .txt。
    """
    import os

    sec, sec_order = _parse_ftc_section(filepath)
    base = os.path.splitext(filepath)[0]
    out_path = base + ".txt"
    beats = {}
    patterns_data = []

    # --- [song] ---
    song_lines = sec.get("song", [])
    song_kv = {}
    for line in song_lines:
        if "=" in line:
            k, v = line.split("=", 1)
            song_kv[k.strip()] = v.strip().strip('"')

    title = song_kv.get("title", "Untitled")
    project_title = song_kv.get("project_title", title)
    author = song_kv.get("author", "Unknown")
    rows = int(song_kv.get("rows", 32))
    speed = int(song_kv.get("speed", 6))
    tempo = int(song_kv.get("tempo", 150))
    columns_val = song_kv.get("columns", "5")
    columns_parts = columns_val.split()
    declared_columns = int(columns_parts[0])
    columns_values = " ".join(columns_parts[1:]) if len(columns_parts) > 1 else " ".join(["1"] * declared_columns)
    copyright_str = song_kv.get("copyright", "")
    expansion_str = song_kv.get("expansion", "0")

    # 推断通道数: 优先用 song 段声明的 columns，否则从模式数据检测
    max_ch = declared_columns if declared_columns > 0 else 5
    if declared_columns == 0:
        for sec_name, sec_lines in sec.items():
            if sec_name.startswith("pattern "):
                for line in sec_lines:
                    if "=" in line:
                        k = line.split("=", 1)[0].strip()
                        if k.startswith("exp"):
                            try:
                                ch_idx = int(k[3:])
                                max_ch = max(max_ch, ch_idx + 1)
                            except ValueError:
                                pass

    s = FtSong(title, author, rows, speed, tempo, num_channels=max_ch)
    s.columns_values = columns_values
    s.fx_per_channel = [int(x) for x in columns_values.split()]
    s.project_title = project_title
    s.copyright_str = copyright_str
    s.expansion_str = expansion_str

    # 检查 [raw] 段：如果存在，后续跳过 MACRO/INST 生成，直接使用原始行
    raw_lines = sec.get("raw", [])
    use_raw = len(raw_lines) > 0
    if use_raw:
        s._macros = [l for l in raw_lines if l.startswith("MACRO")]
        s._insts = [l for l in raw_lines if l.startswith("INST") or l.startswith("KEYDPCM")]
        # 从 INST 行本身解析 inst 索引 (不依赖 enumerate 位置)
        inst_names = []
        for l in s._insts:
            if l.startswith("INST"):
                idx = int(l.split()[1], 16) if len(l.split()) > 1 else 0
                name = l.split('"')[1] if '"' in l else f"Inst{idx}"
                while len(inst_names) <= idx:
                    inst_names.append(f"Inst{len(inst_names)}")
                inst_names[idx] = name
        s._extra_lines = [l for l in raw_lines if l.startswith("N163CHANNELS")]
        s._keydpcm_lines = []  # KEYDPCM 已在 insts 中, 不重复输出

    # --- [dpcm] (可选) ---
    dpcm_data = []  # [(name, hex_string), ...]
    for line in sec.get("dpcm", []):
        if "=" in line:
            k, v = line.split("=", 1)
            dpcm_data.append((k.strip(), v.strip()))

    # --- [keydpcm] (可选) ---
    keydpcm_data = []  # [(inst_name, octave, semitone, sample_name, pitch, loop), ...]
    for line in sec.get("keydpcm", []):
        if "=" in line:
            inst_name, mappings = line.split("=", 1)
            inst_name = inst_name.strip()
            for m in mappings.strip().split():
                # 格式: oct,semi=sample,pitch,loop
                if "=" in m:
                    key_part, samp_part = m.split("=", 1)
                    oct_semi = key_part.split(",")
                    samp_params = samp_part.split(",")
                    if len(oct_semi) >= 2 and len(samp_params) >= 3:
                        octave = int(oct_semi[0])
                        semitone = int(oct_semi[1])
                        samp_name = samp_params[0]
                        pitch = int(samp_params[1])
                        loop = int(samp_params[2])
                        keydpcm_data.append((inst_name, octave, semitone, samp_name, pitch, loop))

    # --- [arpeggios] (可选) ---
    arpeggios = {}
    for line in sec.get("arpeggios", []):
        if "=" in line:
            k, v = line.split("=", 1)
            arp_vals = [int(x.strip()) for x in v.strip().split(",")]
            arpeggios[k.strip()] = arp_vals

    # --- [instruments] ---
    if not use_raw:
        inst_names = []
        for line in sec.get("instruments", []):
            if "=" not in line:
                continue
            k, v = line.split("=", 1)
            name = k.strip()
            inst_names.append(name)
            val_str = v.strip()

            vol_vals = None
            arp_vals = None
            duty_vals = None
            loop_val = -1
            release_val = -1

            for part in val_str.split():
                if part.startswith("vol:"):
                    vol_vals = [int(x) for x in part[4:].split(",")]
                elif part.startswith("arp:"):
                    arp_name = part[4:]
                    if arp_name in arpeggios:
                        arp_vals = arpeggios[arp_name]
                    elif "," in arp_name:
                        arp_vals = [int(x) for x in arp_name.split(",")]
                elif part.startswith("duty:"):
                    duty_vals = [int(x) for x in part[5:].split(",")]
                elif part.startswith("loop:"):
                    loop_val = int(part[5:])
                elif part.startswith("release:"):
                    release_val = int(part[8:])

            # DPCM 乐器：无包络，保留占位
            if vol_vals is None and arp_vals is None and duty_vals is None:
                s.add_inst(
                    f'INST2A03   {len(inst_names)-1}     -1  -1  -1  -1  -1 "{name.capitalize()}"'
                )
                continue

            if vol_vals is None:
                vol_vals = [15]

            mc = s._macro_count
            vol_env = mc[0]; mc[0] += 1
            s.add_macro(_preset_string(name, vol_vals, loop=loop_val, release=release_val).format(idx=vol_env))

            arp_env = -1
            if arp_vals:
                arp_env = mc[1]; mc[1] += 1
                arp_loop = 0 if len(arp_vals) > 2 else -1
                s.add_macro(_fmt_macro(1, arp_env, arp_loop, -1, 0, arp_vals))

            duty_env = -1
            if duty_vals is not None:
                duty_env = mc[4]; mc[4] += 1
                s.add_macro(_fmt_macro(4, duty_env, -1, -1, 0, duty_vals))

            s.add_inst(
                f'INST2A03   {len(inst_names)-1}     {vol_env}  {arp_env:4}  -1  -1  {duty_env:4} "{name.capitalize()}"'
            )

    # --- [beats] ---
    for line in sec.get("beats", []):
        if "=" in line:
            k, v = line.split("=", 1)
            beats[k.strip()] = _parse_beat_def(v.strip())

    # 构建 inst_name_to_idx (多曲和单曲都需要)
    inst_name_to_idx = {}
    for i, n in enumerate(inst_names):
        inst_name_to_idx[n.lower()] = i

    # --- 检测 [track] 段 (多曲) ---
    track_sections = [s for s in sec_order if s.startswith("track ")]
    if track_sections:
        s._tracks = []
        # 按 track 分组: 收集每个 track 的 [pattern] + [order] 段
        track_groups = {}  # name -> {rows, speed, tempo, patterns: {name: lines}, order_lines: []}
        cur_track = None
        for sname in sec_order:
            if sname.startswith("track "):
                cur_track = sname[6:].strip().strip('"')
                tg = {"rows": rows, "speed": speed, "tempo": tempo,
                      "patterns": {}, "order_lines": []}
                for line in sec.get(sname, []):
                    if "=" in line:
                        k, v = line.split("=", 1)
                        if k.strip() == "rows": tg["rows"] = int(v.strip())
                        elif k.strip() == "speed": tg["speed"] = int(v.strip())
                        elif k.strip() == "tempo": tg["tempo"] = int(v.strip())
                track_groups[cur_track] = tg
            elif sname.startswith("pattern ") and cur_track:
                # 去掉 track 前缀: "pattern Title:Pattern 00" → "Pattern 00"
                clean_name = sname
                if ":" in sname:
                    clean_name = "pattern " + sname.split(":", 1)[1].strip()
                track_groups[cur_track]["patterns"][clean_name] = sec.get(sname, [])
            elif sname.startswith("order") and cur_track:
                # 匹配 [order TrackName] 或 [order]
                if sname == "order" or sname == f"order {cur_track}":
                    track_groups[cur_track]["order_lines"] = sec.get(sname, [])

        # 为每个 track 独立处理 patterns 和 order
        all_track_orders = []
        all_track_patterns = []
        for tname, tg in track_groups.items():
            tr, ts, tt = tg["rows"], tg["speed"], tg["tempo"]
            s._tracks.append((tname, tr, ts, tt))

            # 处理这个 track 的 patterns
            track_patterns = []
            track_order = []
            pat_name_to_idx = {}
            for pname, plines in tg["patterns"].items():
                speed_eff = None
                channel_data = {}
                channel_insts = {}
                for line in plines:
                    if "=" in line:
                        k, v = line.split("=", 1)
                        k, v = k.strip(), v.strip()
                        if k == "speed": speed_eff = v
                        elif _is_channel_name(k): channel_data[k] = v
                        elif k.endswith("_inst") and _is_channel_name(k[:-5]):
                            channel_insts[k[:-5]] = v

                pat_name = pname[8:].strip() if pname.startswith("pattern ") else pname
                p = s.add_pattern(pat_name, speed_effect=speed_eff, rows=tr)
                pat_idx = len(track_patterns)
                pat_name_to_idx[pat_name] = pat_idx
                track_patterns.append(p)

                for ch_name, data in channel_data.items():
                    ch = p.get_ch(ch_name)
                    if ch is None: continue
                    inst_decl = channel_insts.get(ch_name, None)
                    if inst_decl is not None:
                        if inst_decl.isdigit() or (inst_decl.startswith("-") and inst_decl[1:].isdigit()):
                            def_inst = int(inst_decl)
                        else:
                            def_inst = inst_name_to_idx.get(inst_decl.lower(), 0)
                    else:
                        def_inst = {"sq1": 0, "sq2": 1, "tri": 2, "noise": 3, "dpcm": 4}.get(ch_name, 0)

                    if data.startswith("beat("):
                        beat_name = data[5:].rstrip(")")
                        if beat_name in beats:
                            ch.beats(beats[beat_name], rows=tr, inst_idx=def_inst)
                    else:
                        for row, cell in _parse_note_seq(data):
                            parts = cell.split()
                            if len(parts) >= 2 and parts[1] == "00":
                                parts[1] = f"{def_inst:02X}"
                                cell = " ".join(parts)
                            ch._events[row] = cell

            # 处理这个 track 的 order: 用 order_repeat 展开
            s._order = []  # 清空
            s._patterns = list(track_patterns)  # 复制，避免别名
            # 去掉 ORDER 引用中的 track 前缀以匹配 pattern 名
            track_prefix = f"{tname}:"
            entries = []
            for line in tg["order_lines"]:
                line = line.strip()
                if not line: continue
                # 去掉 track 前缀
                line = line.replace(track_prefix, "")
                if "*" in line:
                    np, count = line.rsplit("*", 1)
                    entries.append((np.strip(), int(count.strip())))
                else:
                    entries.append((line, 1))
            s.order_repeat(*entries)
            all_track_orders.append(list(s._order))  # 保存展开后的 FamiTracker 格式 ORDER
            all_track_patterns.append(track_patterns)
            s._order = []

        s._track_orders = all_track_orders
        s._track_patterns = all_track_patterns
        # 清空全局 patterns 避免重复输出
        s._patterns = []
        s._order = []

    # --- [pattern ...] (单曲模式) ---
    multi_track = len(track_sections) > 0
    if not multi_track:
     for sec_name, sec_lines in sec.items():
        if not sec_name.startswith("pattern "):
            continue
        pat_name = sec_name[8:].strip()
        speed_effect = None
        channel_data = {}   # "sq1" -> note_text
        channel_insts = {}  # "sq1" -> inst_index_or_name

        for line in sec_lines:
            if "=" in line:
                k, v = line.split("=", 1)
                k, v = k.strip(), v.strip()
                if k == "speed":
                    speed_effect = v
                elif _is_channel_name(k):
                    channel_data[k] = v
                elif k.endswith("_inst") and _is_channel_name(k[:-5]):
                    ch = k.replace("_inst", "")
                    channel_insts[ch] = v

        p = s.add_pattern(pat_name, speed_effect=speed_effect)
        patterns_data.append((pat_name, p))

        # 构建乐器名→索引映射
        inst_name_to_idx = {n.lower(): i for i, n in enumerate(inst_names)}

        # 声道默认乐器
        CH_DEFAULT = {"sq1": 0, "sq2": 1, "tri": 2, "noise": 3, "dpcm": 4}

        for ch_name, data in channel_data.items():
            ch = p.get_ch(ch_name)
            if ch is None:
                continue
            # 确定本声道乐器
            inst_decl = channel_insts.get(ch_name, None)
            if inst_decl is not None:
                if inst_decl.isdigit() or (inst_decl.startswith("-") and inst_decl[1:].isdigit()):
                    def_inst = int(inst_decl)
                else:
                    def_inst = inst_name_to_idx.get(inst_decl.lower(), CH_DEFAULT.get(ch_name, 0))
            else:
                def_inst = CH_DEFAULT.get(ch_name, 0)

            if data.startswith("beat("):
                beat_name = data[5:].rstrip(")")
                if beat_name in beats:
                    ch.beats(beats[beat_name], rows=rows, inst_idx=def_inst)
            else:
                for row, cell in _parse_note_seq(data):
                    parts = cell.split()
                    if len(parts) >= 2:
                        parts[1] = f"{def_inst:02X}"
                        cell = " ".join(parts)
                    ch._events[row] = cell

    # --- [order] ---
    if "order" in sec:
        entries = []
        for line in sec["order"]:
            line = line.strip()
            if not line:
                continue
            if "*" in line:
                name_part, count = line.rsplit("*", 1)
                name_part = name_part.strip()
                count = int(count.strip())
                entries.append((name_part, count))
            else:
                entries.append((line, 1))
        s.order_repeat(*entries)
    else:
        s.auto_order()

    # 生成 DPCM 采样数据（仅当有数据时）
    if dpcm_data:
        s._dpcm_lines.append("# DPCM samples")
        for i, (name, hex_str) in enumerate(dpcm_data):
            hex_bytes = [x.strip() for x in hex_str.split() if x.strip()]
            s._dpcm_lines.append(f'DPCMDEF{i:4}{len(hex_bytes):6} "{name}"')
            s._dpcm_lines.append(f"DPCM : {' '.join(hex_bytes)}")
        s._dpcm_lines.append("")

    # === 多曲 [track] 段解析 ===
    track_secs = [s for s in sec_order if s.startswith("track ")]
    if track_secs:
        s._tracks = []
        for ts_name in track_secs:
            track_name = ts_name[6:].strip().strip('"')
            tkv = {"rows": f"{rows}", "speed": f"{speed}", "tempo": f"{tempo}"}
            for line in sec.get(ts_name, []):
                if "=" in line:
                    k, v = line.split("=", 1)
                    tkv[k.strip()] = v.strip()
            tr = int(tkv.get("rows", rows))
            ts = int(tkv.get("speed", speed))
            tt = int(tkv.get("tempo", tempo))
            s._tracks.append((track_name, tr, ts, tt))

    # 生成 KEYDPCM 映射 (有 raw 则跳过, 已在 raw_keydpcm 中)
    if keydpcm_data and not use_raw:
        inst_name_to_idx = {n.lower(): i for i, n in enumerate(inst_names)}
        sample_names = [name for name, _ in dpcm_data]
        sample_name_to_idx = {n.lower(): i for i, n in enumerate(sample_names)}
        for inst_name, octave, semitone, samp_name, pitch, loop in keydpcm_data:
            inst_idx = inst_name_to_idx.get(inst_name.lower(), 0)
            samp_idx = sample_name_to_idx.get(samp_name.lower(), 0)
            s._keydpcm_lines.append(
                f"KEYDPCM  {inst_idx:4} {octave:4} {semitone:4}     {samp_idx}  {pitch:4} {loop:4}     0  -1"
            )

    return s, out_path


# ============================================================
# CLI 入口
# ============================================================
if __name__ == "__main__":
    import sys, os

    if len(sys.argv) > 1 and sys.argv[1] == "-r":
        # 反向转换: FamiTracker txt → .ftc
        import subprocess as sp
        from collections import defaultdict
        ft_path = sys.argv[2]
        base_fname = os.path.splitext(os.path.basename(ft_path))[0]
        out_dir = os.path.dirname(ft_path) or "."
        out_ftc = os.path.join(out_dir, base_fname + ".ftc")

        with open(ft_path, "r", encoding="utf-8") as f:
            txt = f.read()
        lines = txt.split("\n")

        # 提取各段
        song_info = {}
        macros = []
        insts = []
        song_name = "Unknown"
        song_rows, song_speed, song_tempo = 32, 6, 150
        orders = []
        patterns_raw = {}  # pat_idx -> list of row strings
        dpcm_samples = {}  # name -> hex_string
        keydpcm_entries = []  # [(inst_idx, oct, semi, sample_name, pitch, loop)]
        cur_pat = None
        cur_dpcm_name = None
        cur_dpcm_data = []
        all_tracks = []  # [(name, rows, speed, tempo, orders, patterns), ...]

        for line in lines:
            s = line.strip()
            if not s or s.startswith("#") or s.startswith("COMMENT"):
                continue
            if s.startswith("TITLE"):
                # TITLE 可能只是项目名，实际歌名从 TRACK 取得
                song_info["project_title"] = s.split('"')[1] if '"' in s else "Untitled"
            elif s.startswith("AUTHOR"):
                song_info["author"] = s.split('"')[1] if '"' in s else "Unknown"
            elif s.startswith("COPYRIGHT"):
                song_info["copyright"] = s.split('"')[1] if '"' in s else ""
            elif s.startswith("EXPANSION"):
                song_info["expansion"] = s.split()[1] if len(s.split()) > 1 else "0"
            elif s.startswith("DPCMDEF"):
                parts = s.split('"')
                cur_dpcm_name = parts[1] if len(parts) > 1 else "Sample"
                cur_dpcm_data = []
            elif s.startswith("DPCM :") or s.startswith("DPCM:"):
                cur_dpcm_data.extend(s.split(":")[1].strip().split())
                dpcm_samples[cur_dpcm_name] = " ".join(cur_dpcm_data)
            elif s.startswith("KEYDPCM"):
                insts.append(s)  # 存入 raw 保留原始位置
                parts = s.split()
                if len(parts) >= 8:
                    inst_idx = int(parts[1])
                    octave = int(parts[2])
                    semitone = int(parts[3])
                    sample_idx = int(parts[4])
                    pitch = int(parts[5])
                    loop = int(parts[6])
                    keydpcm_entries.append((inst_idx, octave, semitone, sample_idx, pitch, loop))
            elif s.startswith("MACRO"):
                macros.append(s)
            elif s.startswith("INST"):
                insts.append(s)
            elif s.startswith("N163CHANNELS"):
                insts.append(s)  # 存入 raw 段保留
            elif s.startswith("TRACK"):
                # 保存上一首
                if cur_pat is not None and orders:
                    all_tracks.append((song_name, song_rows, song_speed, song_tempo, list(orders), dict(patterns_raw)))
                    orders.clear(); patterns_raw.clear(); cur_pat = None
                parts = s.split()
                if len(parts) >= 4:
                    song_rows = int(parts[1])
                    song_speed = int(parts[2])
                    song_tempo = int(parts[3])
                    song_name = s.split('"')[1] if '"' in s else "Unknown"
            elif s.startswith("ORDER"):
                orders.append(s)
            elif s.startswith("PATTERN"):
                cur_pat = s[8:].strip()
                patterns_raw[cur_pat] = []
            elif s.startswith("ROW") and cur_pat is not None:
                patterns_raw[cur_pat].append(s)

        # 保存最后一首
        if cur_pat is not None and orders:
            all_tracks.append((song_name, song_rows, song_speed, song_tempo, list(orders), dict(patterns_raw)))

        # 如果多首，为每个 track 生成 [track] 段
        if len(all_tracks) > 1:
            # 使用第一首作为全局默认值
            song_name = all_tracks[0][0]
            song_rows = all_tracks[0][1]
            song_speed = all_tracks[0][2]
            song_tempo = all_tracks[0][3]

        # 解析 ORDER: 每个 pat_idx 对应的 pattern 引用
        order_entries = []
        for o in orders:
            parts = o.split(":")
            if len(parts) >= 2:
                refs = parts[1].strip().split()
                # Sq1 的引用决定播放哪个 pattern
                pat_ref = refs[0] if refs else "00"
                order_entries.append(pat_ref)

        # 将 pattern 合并（同名引用只保留第一次出现，后续标为重复）
        seen = {}
        order_pats = []
        for entry in order_entries:
            if entry not in seen:
                seen[entry] = entry
                order_pats.append(entry)

        # 从 COLUMNS 行解析通道数和效果列数
        num_channels = 5
        columns_values = "1 1 1 1 1"
        for s in lines:
            if s.startswith("COLUMNS"):
                parts = s.split(":")[1].strip().split() if ":" in s else []
                num_channels = len(parts)
                columns_values = " ".join(parts)
                break

        # 生成 .ftc
        ftc = []
        ftc.append(f"[song]")
        ftc.append(f'title = {song_name}')
        # 原始 TITLE（项目名）如果和歌名不同，单独保存
        project_title = song_info.get("project_title", "")
        if project_title and project_title != song_name:
            ftc.append(f'project_title = {project_title}')
        ftc.append(f'author = {song_info.get("author", "Unknown")}')
        ftc.append(f"rows = {song_rows}")
        ftc.append(f"speed = {song_speed}")
        ftc.append(f"tempo = {song_tempo}")
        if num_channels != 5 or columns_values != "1 1 1 1 1":
            ftc.append(f"columns = {num_channels} {columns_values}")
        if song_info.get("copyright", ""):
            ftc.append(f'copyright = {song_info["copyright"]}')
        if song_info.get("expansion", "0") != "0":
            ftc.append(f'expansion = {song_info["expansion"]}')
        ftc.append("")

        # 动态通道名: sq1,sq2,tri,noise,dpcm,exp5,exp6,...
        BASE_NAMES = ["sq1", "sq2", "tri", "noise", "dpcm"]
        CH_NAMES = BASE_NAMES[:num_channels]
        for i in range(5, num_channels):
            CH_NAMES.append(f"exp{i}")

        def parse_row_channels(row_line, num_ch=num_channels):
            """解析 ROW 行，返回 num_ch 个声道的 (note, inst, vol, fx_list) 元组"""
            parts = row_line.split(":")
            if len(parts) < num_ch + 1:
                return [None] * num_ch
            result = []
            for i in range(num_ch):
                tokens = parts[i + 1].strip().split()
                if not tokens:
                    result.append(None)
                elif tokens[0] == "...":
                    fx_list = tokens[3:] if len(tokens) > 3 else []
                    has_fx = any(f != "..." for f in fx_list)
                    vol_token = tokens[2] if len(tokens) > 2 else "."
                    has_vol = vol_token != "."
                    if has_fx or has_vol:
                        inst = int(tokens[1], 16) if len(tokens) > 1 and tokens[1] != ".." else None
                        vol = int(vol_token, 16) if has_vol else None
                        result.append(("...", inst, vol, fx_list))
                    else:
                        result.append(None)
                else:
                    note = tokens[0] if len(tokens) > 0 else "..."
                    inst = int(tokens[1], 16) if len(tokens) > 1 and tokens[1] != ".." else None
                    vol  = int(tokens[2], 16) if len(tokens) > 2 and tokens[2] != "." else None
                    # 所有效果（位置 3 及之后）
                    fx_list = tokens[3:] if len(tokens) > 3 else []
                    result.append((note, inst, vol, fx_list))
            return result

        # 处理 instruments: 解析 MACRO + INST2A03 → .ftc 格式
        # MACRO 索引是 (type, per_type_idx) 二维的
        macro_data = {}  # (type, idx) -> {vals, loop}
        for m in macros:
            parts = m.split()
            if len(parts) < 6:
                continue
            m_type = int(parts[1])
            m_idx = int(parts[2])
            m_loop = int(parts[3])
            colon_idx = m.find(":")
            if colon_idx < 0:
                continue
            vals = [int(x) for x in m[colon_idx+1:].strip().split()]
            macro_data[(m_type, m_idx)] = {"vals": vals, "loop": m_loop}

        inst_macros = {}  # inst_idx -> {vol_idx, arp_idx, duty_idx, name}
        for inst_line in insts:
            if not inst_line.startswith("INST"):
                continue  # 跳过 KEYDPCM/N163CHANNELS 等非 INST 行
            # 用引号分隔名称和数字字段
            quote_parts = inst_line.split('"')
            name = quote_parts[1] if len(quote_parts) > 1 else "Inst"
            # 数字字段在引号之前
            nums = quote_parts[0].strip().split()
            idx = int(nums[1], 16) if len(nums) > 1 else 0
            # INST2A03: INST_TYPE IDX VOL ARP PIT HIP DUTY (7 fields before name)
            # INSTVRC7: INST_TYPE IDX PATCH REGS[8] (10 fields before name)
            # 统一用相对位置: vol=2, arp=3, duty=6 (对 INST2A03 有效)
            # 对 INSTVRC7/INSTN163 等, vol/arp/duty 可能为 -1
            vol_idx = -1; arp_idx = -1; duty_idx = -1
            if nums[0] == "INST2A03":
                vol_idx  = int(nums[2]) if len(nums) > 2 and nums[2] != "-1" else -1
                arp_idx  = int(nums[3]) if len(nums) > 3 and nums[3] != "-1" else -1
                duty_idx = int(nums[6]) if len(nums) > 6 and nums[6] != "-1" else -1
            inst_macros[idx] = {"vol": vol_idx, "arp": arp_idx, "duty": duty_idx, "name": name}

        # 构建 inst_idx → name 列表（用于 _inst 声明）
        inst_names = [""] * (max(inst_macros.keys()) + 1) if inst_macros else []
        for idx, im in inst_macros.items():
            inst_names[idx] = im["name"]

        ftc.append("[instruments]")
        for idx in sorted(inst_macros.keys()):
            im = inst_macros[idx]
            parts_list = []
            # 音量包络 (type 0)
            md = macro_data.get((0, im["vol"]))
            if md:
                parts_list.append(f"vol:{','.join(str(x) for x in md['vals'])}")
                if md["loop"] >= 0:
                    parts_list.append(f"loop:{md['loop']}")
            # 琶音 (type 1)
            md = macro_data.get((1, im["arp"]))
            if md:
                parts_list.append(f"arp:{','.join(str(x) for x in md['vals'])}")
            # 占空比 (type 4)
            md = macro_data.get((4, im["duty"]))
            if md:
                parts_list.append(f"duty:{','.join(str(x) for x in md['vals'])}")
            ftc.append(f'{im["name"].lower()} = {" ".join(parts_list)}')
        ftc.append("")

        # 输出 [dpcm] 段
        # 保存原始 MACRO/INST 行保证 round-trip 一致
        if macros or insts:
            ftc.append("[raw]")
            for m in macros:
                ftc.append(m)
            for i in insts:
                ftc.append(i)
            ftc.append("")

        if dpcm_samples:
            ftc.append("[dpcm]")
            for name, data in dpcm_samples.items():
                ftc.append(f"{name} = {data}")
            ftc.append("")

        # 输出 [keydpcm] 段
        if keydpcm_entries:
            ftc.append("[keydpcm]")
            idx_to_name = {idx: im["name"] for idx, im in inst_macros.items()}
            sample_names = list(dpcm_samples.keys())
            for inst_idx, octave, semitone, sample_idx, pitch, loop in keydpcm_entries:
                inst_name = idx_to_name.get(inst_idx, f"inst{inst_idx}")
                samp_name = sample_names[sample_idx] if sample_idx < len(sample_names) else f"sample{sample_idx}"
                ftc.append(f'{inst_name} = {octave},{semitone}={samp_name},{pitch},{loop}')
            ftc.append("")

        # 辅助函数：生成一个 song 的 pattern + order 行
        def _emit_track_patterns_and_order(ftc_list, track_orders, track_patterns, track_name, track_rows, track_speed, track_tempo):
            # 解析 ORDER
            t_order_entries = []
            for o in track_orders:
                parts = o.split(":")
                if len(parts) >= 2:
                    refs = parts[1].strip().split()
                    t_order_entries.append(refs[0] if refs else "00")
            t_seen = {}
            t_order_pats = []
            for entry in t_order_entries:
                if entry not in t_seen:
                    t_seen[entry] = entry
                    t_order_pats.append(entry)

            ftc_list.append(f'[track "{track_name}"]')
            ftc_list.append(f"rows = {track_rows}")
            ftc_list.append(f"speed = {track_speed}")
            ftc_list.append(f"tempo = {track_tempo}")
            ftc_list.append("")

            for pat_idx in sorted(track_patterns.keys()):
                if pat_idx not in track_patterns:
                    continue
                rows = track_patterns[pat_idx]
                pat_name = f"Pattern {pat_idx}"
                speed_eff = None
                ch_events = {ch: [] for ch in CH_NAMES}

                for r, row_line in enumerate(rows):
                    ch_data = parse_row_channels(row_line)
                    for ci, ch_name in enumerate(CH_NAMES):
                        data = ch_data[ci]
                        if data is None: continue
                        note, inst, vol, fx_list = data
                        if note is None: continue

                        # 构建后缀参数: 音量 + 效果
                        extras = []
                        if vol is not None: extras.append(f"{vol:X}")
                        non_def = [f for f in fx_list if f != "..."]
                        if non_def: extras.append(f"F={','.join(fx_list)}")
                        suffix = "," + ",".join(extras) if extras else ""

                        if note == "---":
                            ch_events[ch_name].append((r, inst, f"---({r}{suffix})"))
                            continue
                        if note == "===":
                            ch_events[ch_name].append((r, inst, f"===({r}{suffix})"))
                            continue
                        if note == "...":
                            if suffix:
                                ch_events[ch_name].append((r, inst, f"...({r}{suffix})"))
                            continue
                        if ci == 0 and fx_list and fx_list[0].startswith("F") and speed_eff is None:
                            speed_eff = fx_list[0]
                        base = f"{note}({r}"
                        if vol is not None: base += f",{vol:X}"
                        non_def = [f for f in fx_list if f != "..."]
                        if non_def:
                            base += f",F={','.join(fx_list)}"
                        base += ")"
                        ch_events[ch_name].append((r, inst, base))

                # 多曲时加 track 前缀确保 pattern 名唯一
                prefix = f"{track_name}:" if len(all_tracks) > 1 else ""
                ftc_list.append(f"[pattern {prefix}{pat_name}]")
                if speed_eff: ftc_list.append(f"speed = {speed_eff}")

                CH_DEF_INSTS = {"sq1": 0, "sq2": 1, "tri": 2, "noise": 3, "dpcm": 4}
                for ch_name in CH_NAMES:
                    events = ch_events[ch_name]
                    if not events: continue
                    # 计算主要乐器
                    inst_counts = {}
                    for _, inst, _ in events:
                        if inst is not None: inst_counts[inst] = inst_counts.get(inst, 0) + 1
                    primary_inst = max(inst_counts, key=inst_counts.get) if inst_counts else None
                    def_inst = CH_DEF_INSTS.get(ch_name, 0)
                    if primary_inst is not None and primary_inst != def_inst and primary_inst < len(inst_names):
                        ftc_list.append(f"{ch_name}_inst = {inst_names[primary_inst].lower()}")
                    # 生成音符，不同乐器加 i= 覆写
                    note_strs = []
                    for row, inst, note_str in events:
                        if primary_inst is not None and inst is not None and inst != primary_inst \
                           and not note_str.startswith("---") and not note_str.startswith("==="):
                            if note_str.endswith(")"):
                                note_str = note_str[:-1] + f",i={inst:02X})"
                        note_strs.append(note_str)
                    ftc_list.append(f"{ch_name} = {' '.join(note_strs)}")
                ftc_list.append("")

            # ORDER (多曲加前缀防冲突)
            order_tag = f"order {track_name}" if len(all_tracks) > 1 else "order"
            ftc_list.append(f"[{order_tag}]")
            prev_ref = None; repeat_count = 0
            for i, entry in enumerate(t_order_entries):
                if i < len(track_orders) and track_orders[i]:
                    parts = track_orders[i].split(":")
                    if len(parts) >= 2:
                        refs = parts[1].strip().split()
                        pfx = f"{track_name}:" if len(all_tracks) > 1 else ""
                        ch_refs = [f"{pfx}Pattern {r}" if r in t_seen else r for r in refs]
                        while len(ch_refs) < num_channels: ch_refs.append("00")
                        cur_ref = ":".join(ch_refs[:num_channels])
                    else: cur_ref = entry
                else: cur_ref = entry
                if cur_ref == prev_ref: repeat_count += 1
                else:
                    if prev_ref is not None: ftc_list.append(f"{prev_ref} * {repeat_count}")
                    prev_ref = cur_ref; repeat_count = 1
            if prev_ref is not None: ftc_list.append(f"{prev_ref} * {repeat_count}")
            ftc_list.append("")

        # 输出每个 track
        if len(all_tracks) > 1:
            for t_name, t_rows, t_speed, t_tempo, t_orders, t_patterns in all_tracks:
                _emit_track_patterns_and_order(ftc, t_orders, t_patterns, t_name, t_rows, t_speed, t_tempo)
        else:
            _emit_track_patterns_and_order(ftc, orders, patterns_raw, song_name, song_rows, song_speed, song_tempo)

        with open(out_ftc, "w", encoding="utf-8") as f:
            f.write("\n".join(ftc))
        print(f"Done → {out_ftc}")

    elif len(sys.argv) > 1:
        # 从 .ftc 文件加载
        ftc_path = sys.argv[1]
        song, out_path = load_ftc(ftc_path)
        song.export(out_path)
        print(f"Done → {out_path}")
    else:
        # 运行内置 demo
        s = FtSong("D Minor Demo", "Claude", rows=32, speed=6, tempo=150)
        s.add_instruments("string", "soft_string", "bass", "drums")

        p00 = s.add_pattern("Intro", speed_effect="F09")
        p00.sq1.hold("D-4", 0, 32, inst=0, vol=10)
        p00.sq2.hold("F-4", 0, 32, inst=1, vol=8)
        p00.tri.hold("D-2", 0, 32, inst=2, vol=15)
        p00.noise.beats({0: "D-# 0E", 1: "7-# 04", 2: "D-# 0B", 3: "5-# 04"},
                         rows=32, inst_idx=3)

        p01 = s.add_pattern("Theme", speed_effect="F07")
        p01.sq1.notes("D-4 F-4 G-4 A-4 C-5 A-4 G-4 F-4", inst=0, vol=12, step=4)
        p01.sq2.notes("F-4 D-4 E-4 F-4 A-4 F-4 E-4 D-4", inst=1, vol=10, step=4)
        p01.tri.notes("D-2 . A-1 . G-2 . A-1 D-2", inst=2, vol=15, step=4)
        p01.noise.beats({0: "D-# 0E", 1: "3-# 09", 2: "D-# 0B", 3: "5-# 04"},
                         rows=32, inst_idx=3)

        p02 = s.add_pattern("Climax", speed_effect="F05")
        p02.sq1.notes("D-5 F-5 G-5 A-5 D-6 C-6 A-5 F-5", inst=0, vol=14, step=4)
        p02.sq2.notes("F-5 D-5 E-5 F-5 A-5 F-5 E-5 D-5", inst=1, vol=12, step=4)
        p02.tri.notes("D-3 D-2 G-2 A-2 D-2 A-1 D-2 D-2", inst=2, vol=15, step=4)
        p02.noise.beats({0: "D-# 0E", 1: "3-# 09", 2: "D-# 0E", 3: "3-# 09"},
                         rows=32, inst_idx=3)

        p03 = s.add_pattern("Outro", speed_effect="F08")
        p03.sq1.notes("D-5 . A#4 . A-4 . G-4 F-4", inst=0, vol=10, step=4)
        p03.sq2.notes("F-5 . D-5 . C-5 . A#4 A-4", inst=1, vol=8, step=4)
        p03.tri.notes("D-2 . . . . . . .", inst=2, vol=15, step=4)
        p03.noise.beats({0: "D-# 0D", 1: ".", 2: "D-# 09", 3: "."},
                         rows=32, inst_idx=3)

        s.order_repeat(("Intro",1), ("Theme",2), ("Climax",2), ("Outro",1))
        s.export("demo_output.txt")
        print("Done → demo_output.txt")
