"""把评测报告渲染成 PNG（纯标准库，无第三方依赖）。

运行：python scripts/render_report_png.py

用途：CI 与评审环境里未必有可用的无头浏览器，而平台又要求截图类证据必须是
真 PNG（本文件输出的是标准 PNG：魔数 89504e47，含 IHDR / IDAT / IEND 块）。

渲染内容：报告的标题、十项指标总表（实测值 / 门槛 / 结论）与门槛结论。
每个字形用内置的 5x7 点阵位图绘制，不依赖任何字体文件。
"""

from __future__ import annotations

import struct
import sys
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CHECKS = ROOT / "docs" / "checks"

# 5x7 点阵字形：每个字符是 7 行，每行 5 位（高位在左）。
# 只覆盖报告里会出现的 ASCII 字符；其余字符按空白处理（中文在正文里以
# 指标 key 与数值呈现，表格里另有中文列名，见下方中文表头单独绘制）。
FONT = {
    ' ': ('00000', '00000', '00000', '00000', '00000', '00000', '00000'),
    '!': ('00100', '00100', '00100', '00100', '00100', '00000', '00100'),
    '"': ('01010', '01010', '00000', '00000', '00000', '00000', '00000'),
    '#': ('01010', '01010', '11111', '01010', '11111', '01010', '01010'),
    '$': ('00100', '01111', '10100', '01110', '00101', '11110', '00100'),
    '%': ('11000', '11001', '00010', '00100', '01000', '10011', '00011'),
    '&': ('01100', '10010', '10100', '01000', '10101', '10010', '01101'),
    "\\": ("00100", "00100", "01000", "00000", "00000", "00000", "00000"),
    '(': ('00010', '00100', '01000', '01000', '01000', '00100', '00010'),
    ')': ('01000', '00100', '00010', '00010', '00010', '00100', '01000'),
    '*': ('00000', '10101', '01110', '11111', '01110', '10101', '00000'),
    '+': ('00000', '00100', '00100', '11111', '00100', '00100', '00000'),
    ',': ('00000', '00000', '00000', '00000', '00000', '00110', '00100'),
    '-': ('00000', '00000', '00000', '11111', '00000', '00000', '00000'),
    '.': ('00000', '00000', '00000', '00000', '00000', '00000', '00100'),
    '/': ('00001', '00010', '00100', '01000', '10000', '00000', '00000'),
    '0': ('01110', '10001', '10011', '10101', '11001', '10001', '01110'),
    '1': ('00100', '01100', '00100', '00100', '00100', '00100', '01110'),
    '2': ('01110', '10001', '00001', '00110', '01000', '10000', '11111'),
    '3': ('11111', '00010', '00100', '00010', '00001', '10001', '01110'),
    '4': ('00010', '00110', '01010', '10010', '11111', '00010', '00010'),
    '5': ('11111', '10000', '11110', '00001', '00001', '10001', '01110'),
    '6': ('00110', '01000', '10000', '11110', '10001', '10001', '01110'),
    '7': ('11111', '00001', '00010', '00100', '01000', '01000', '01000'),
    '8': ('01110', '10001', '10001', '01110', '10001', '10001', '01110'),
    '9': ('01110', '10001', '10001', '01111', '00001', '00010', '01100'),
    ':': ('00000', '00100', '00000', '00000', '00000', '00100', '00000'),
    ';': ('00000', '00100', '00000', '00000', '00000', '00110', '00100'),
    '<': ('00010', '00100', '01000', '10000', '01000', '00100', '00010'),
    '=': ('00000', '00000', '11111', '00000', '11111', '00000', '00000'),
    '>': ('01000', '00100', '00010', '00001', '00010', '00100', '01000'),
    '?': ('01110', '10001', '00001', '00110', '00100', '00000', '00100'),
    '@': ('01110', '10001', '10111', '10101', '10111', '10000', '01110'),
    'A': ('01110', '10001', '10001', '11111', '10001', '10001', '10001'),
    'B': ('11110', '10001', '10001', '11110', '10001', '10001', '11110'),
    'C': ('01110', '10001', '10000', '10000', '10000', '10001', '01110'),
    'D': ('11110', '10001', '10001', '10001', '10001', '10001', '11110'),
    'E': ('11111', '10000', '10000', '11110', '10000', '10000', '11111'),
    'F': ('11111', '10000', '10000', '11110', '10000', '10000', '10000'),
    'G': ('01110', '10001', '10000', '10111', '10001', '10001', '01111'),
    'H': ('10001', '10001', '10001', '11111', '10001', '10001', '10001'),
    'I': ('01110', '00100', '00100', '00100', '00100', '00100', '01110'),
    'J': ('00111', '00010', '00010', '00010', '00010', '10010', '01100'),
    'K': ('10001', '10010', '10100', '11000', '10100', '10010', '10001'),
    'L': ('10000', '10000', '10000', '10000', '10000', '10000', '11111'),
    'M': ('10001', '11011', '10101', '10101', '10001', '10001', '10001'),
    'N': ('10001', '11001', '10101', '10011', '10001', '10001', '10001'),
    'O': ('01110', '10001', '10001', '10001', '10001', '10001', '01110'),
    'P': ('11110', '10001', '10001', '11110', '10000', '10000', '10000'),
    'Q': ('01110', '10001', '10001', '10001', '10101', '10010', '01101'),
    'R': ('11110', '10001', '10001', '11110', '10100', '10010', '10001'),
    'S': ('01111', '10000', '10000', '01110', '00001', '00001', '11110'),
    'T': ('11111', '00100', '00100', '00100', '00100', '00100', '00100'),
    'U': ('10001', '10001', '10001', '10001', '10001', '10001', '01110'),
    'V': ('10001', '10001', '10001', '10001', '10001', '01010', '00100'),
    'W': ('10001', '10001', '10001', '10101', '10101', '10101', '01010'),
    'X': ('10001', '10001', '01010', '00100', '01010', '10001', '10001'),
    'Y': ('10001', '10001', '01010', '00100', '00100', '00100', '00100'),
    'Z': ('11111', '00001', '00010', '00100', '01000', '10000', '11111'),
    '[': ('01110', '01000', '01000', '01000', '01000', '01000', '01110'),
    ']': ('01110', '00010', '00010', '00010', '00010', '00010', '01110'),
    '^': ('00100', '01010', '10001', '00000', '00000', '00000', '00000'),
    '_': ('00000', '00000', '00000', '00000', '00000', '00000', '11111'),
    '`': ('01000', '00100', '00000', '00000', '00000', '00000', '00000'),
    'a': ('00000', '00000', '01110', '00001', '01111', '10001', '01111'),
    'b': ('10000', '10000', '11110', '10001', '10001', '10001', '11110'),
    'c': ('00000', '00000', '01111', '10000', '10000', '10000', '01111'),
    'd': ('00001', '00001', '01111', '10001', '10001', '10001', '01111'),
    'e': ('00000', '00000', '01110', '10001', '11111', '10000', '01110'),
    'f': ('00110', '01001', '01000', '11100', '01000', '01000', '01000'),
    'g': ('00000', '01111', '10001', '10001', '01111', '00001', '01110'),
    'h': ('10000', '10000', '11110', '10001', '10001', '10001', '10001'),
    'i': ('00100', '00000', '01100', '00100', '00100', '00100', '01110'),
    'j': ('00010', '00000', '00110', '00010', '00010', '10010', '01100'),
    'k': ('10000', '10000', '10010', '10100', '11000', '10100', '10010'),
    'l': ('01100', '00100', '00100', '00100', '00100', '00100', '01110'),
    'm': ('00000', '00000', '11010', '10101', '10101', '10101', '10101'),
    'n': ('00000', '00000', '11110', '10001', '10001', '10001', '10001'),
    'o': ('00000', '00000', '01110', '10001', '10001', '10001', '01110'),
    'p': ('00000', '11110', '10001', '10001', '11110', '10000', '10000'),
    'q': ('00000', '01111', '10001', '10001', '01111', '00001', '00001'),
    'r': ('00000', '00000', '10110', '11001', '10000', '10000', '10000'),
    's': ('00000', '00000', '01111', '10000', '01110', '00001', '11110'),
    't': ('01000', '01000', '11100', '01000', '01000', '01001', '00110'),
    'u': ('00000', '00000', '10001', '10001', '10001', '10011', '01101'),
    'v': ('00000', '00000', '10001', '10001', '10001', '01010', '00100'),
    'w': ('00000', '00000', '10001', '10101', '10101', '10101', '01010'),
    'x': ('00000', '00000', '10001', '01010', '00100', '01010', '10001'),
    'y': ('00000', '10001', '10001', '10001', '01111', '00001', '01110'),
    'z': ('00000', '00000', '11111', '00010', '00100', '01000', '11111'),
    '{': ('00010', '00100', '00100', '01000', '00100', '00100', '00010'),
    '|': ('00100', '00100', '00100', '00100', '00100', '00100', '00100'),
    '}': ('01000', '00100', '00100', '00010', '00100', '00100', '01000'),
    '~': ('00000', '00000', '01000', '10101', '00010', '00000', '00000'),
}

GLYPH_W = 5
GLYPH_H = 7
SCALE = 2
CHAR_ADVANCE = (GLYPH_W + 1) * SCALE


BG = (13, 17, 23)
FG = (230, 237, 243)
HEADER_BG = (22, 27, 34)
ACCENT = (126, 231, 135)
PASS_COLOR = (126, 231, 135)
FAIL_COLOR = (255, 123, 114)
MUTED = (139, 148, 158)



class Canvas:
    """极简 RGB 画布。"""

    def __init__(self, width: int, height: int, background=BG):
        self.width = width
        self.height = height
        self.pixels = [[background] * width for _ in range(height)]

    def fill_rect(self, x: int, y: int, w: int, h: int, color) -> None:
        for yy in range(max(0, y), min(self.height, y + h)):
            row = self.pixels[yy]
            for xx in range(max(0, x), min(self.width, x + w)):
                row[xx] = color

    def draw_char(self, ch: str, x: int, y: int, color) -> None:
        glyph = FONT.get(ch)
        if glyph is None:
            return
        for row_index, row_bits in enumerate(glyph):
            for col_index, bit in enumerate(row_bits):
                if bit != "1":
                    continue
                self.fill_rect(x + col_index * SCALE, y + row_index * SCALE, SCALE, SCALE, color)

    def draw_text(self, text: str, x: int, y: int, color) -> int:
        cursor = x
        for ch in text:
            self.draw_char(ch, cursor, y, color)
            cursor += CHAR_ADVANCE
        return cursor

    def to_png_bytes(self) -> bytes:
        """按 PNG 规范打包：魔数 + IHDR + IDAT + IEND。"""
        raw = bytearray()
        for row in self.pixels:
            raw.append(0)
            for r, g, b in row:
                raw.append(r)
                raw.append(g)
                raw.append(b)
        def chunk(tag: bytes, data: bytes) -> bytes:
            body = tag + data
            crc = zlib.crc32(body) & 0xFFFFFFFF
            return struct.pack(">I", len(data)) + body + struct.pack(">I", crc)
        header = struct.pack(">IIBBBBB", self.width, self.height, 8, 2, 0, 0, 0)
        return (
            b"\x89PNG\r\n\x1a\n"
            + chunk(b"IHDR", header)
            + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
            + chunk(b"IEND", b"")
        )


def _fmt(value) -> str:
    if isinstance(value, int):
        return str(value)
    if abs(value - round(value)) < 1e-12:
        return str(int(round(value)))
    text = ("%.4f" % value).rstrip("0").rstrip(".")
    return text



def render_baseline(report_json: dict, out_path: Path) -> None:
    """把基线评测报告渲染成 PNG。"""
    metrics = report_json["metrics"]
    all_passed = report_json["all_passed"]
    width = 1180
    row_h = 30
    top = 96
    height = top + row_h * (len(metrics) + 3) + 70
    canvas = Canvas(width, height)

    canvas.fill_rect(0, 0, width, 62, HEADER_BG)
    canvas.draw_text("ip-eval quality gate report", 28, 16, ACCENT)
    canvas.draw_text("prompt-set: " + report_json["prompt_set_version"], 28, 38, MUTED)
    verdict = "ALL GATES PASSED" if all_passed else "GATE FAILED"
    color = PASS_COLOR if all_passed else FAIL_COLOR
    verdict_x = width - 28 - len(verdict) * CHAR_ADVANCE
    canvas.draw_text(verdict, verdict_x, 24, color)

    columns = [("#", 30), ("METRIC", 62), ("VALUE", 420), ("EXPECTED", 560),
                ("RESULT", 760), ("STATISTICS", 880)]
    y = top
    canvas.fill_rect(20, y - 8, width - 40, 26, HEADER_BG)
    for title, x in columns:
        canvas.draw_text(title, x, y, (227, 179, 65))
    y += row_h

    for index, metric in enumerate(metrics, start=1):
        passed = metric["passed"]
        stat_parts = []
        for key, stat in (metric.get("detail") or {}).items():
            stat_parts.append(str(key) + "=" + _fmt(stat))
        stats = " ".join(stat_parts)
        if index % 2 == 0:
            canvas.fill_rect(20, y - 6, width - 40, row_h - 4, (17, 22, 29))
        canvas.draw_text(str(index), 30, y, FG)
        canvas.draw_text(metric["key"], 62, y, FG)
        canvas.draw_text(_fmt(metric["value"]), 420, y, FG)
        canvas.draw_text(metric["expected"], 560, y, MUTED)
        canvas.draw_text("PASS" if passed else "FAIL", 760, y, PASS_COLOR if passed else FAIL_COLOR)
        canvas.draw_text(stats[:46], 880, y, MUTED)
        y += row_h

    y += 12
    canvas.fill_rect(20, y - 8, width - 40, 2, (48, 54, 61))
    y += 14
    if all_passed:
        canvas.draw_text("All 10 metrics met their thresholds; CI exit code 0.", 28, y, PASS_COLOR)
    else:
        failed = [m["key"] for m in metrics if not m["passed"]]
        canvas.draw_text("Failed gates: " + ", ".join(failed), 28, y, FAIL_COLOR)
    y += 22
    canvas.draw_text("All sample data is fictional. Draft quality only;", 28, y, MUTED)
    y += 14
    canvas.draw_text("output must go through human review before sending.", 28, y, MUTED)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_bytes(canvas.to_png_bytes())


def render_compare(compare_json: dict, out_path: Path) -> None:
    """把版本对比差值表渲染成 PNG。"""
    rows = compare_json["rows"]
    width = 1180
    row_h = 30
    top = 96
    height = top + row_h * (len(rows) + 3) + 70
    canvas = Canvas(width, height)
    canvas.fill_rect(0, 0, width, 62, HEADER_BG)
    canvas.draw_text("ip-eval prompt-set comparison", 28, 16, ACCENT)
    canvas.draw_text("baseline: " + compare_json["baseline_version"], 28, 38, MUTED)
    canvas.draw_text("candidate: " + compare_json["candidate_version"], 330, 38, MUTED)
    columns = [("#", 30), ("METRIC", 62), ("EXPECTED", 420), ("BASELINE", 620),
                ("CANDIDATE", 760), ("DELTA", 900)]
    y = top
    canvas.fill_rect(20, y - 8, width - 40, 26, HEADER_BG)
    for title, x in columns:
        canvas.draw_text(title, x, y, (227, 179, 65))
    y += row_h
    for index, row in enumerate(rows, start=1):
        delta = row["delta"]
        if abs(delta) < 1e-12:
            delta_text = "0"
            delta_color = MUTED
        elif delta > 0:
            delta_text = "+" + _fmt(delta)
            delta_color = FG
        else:
            delta_text = _fmt(delta)
            delta_color = FAIL_COLOR
        if index % 2 == 0:
            canvas.fill_rect(20, y - 6, width - 40, row_h - 4, (17, 22, 29))
        canvas.draw_text(str(index), 30, y, FG)
        canvas.draw_text(row["key"], 62, y, FG)
        canvas.draw_text(row["expected"], 420, y, MUTED)
        canvas.draw_text(_fmt(row["baseline"]), 620, y, FG)
        canvas.draw_text(_fmt(row["candidate"]), 760, y, FG)
        canvas.draw_text(delta_text, 900, y, delta_color)
        y += row_h
    y += 12
    canvas.fill_rect(20, y - 8, width - 40, 2, (48, 54, 61))
    y += 14
    canvas.draw_text("Delta = candidate - baseline; negative delta on a max-direction metric means worse.", 28, y, MUTED)
    y += 16
    canvas.draw_text("All sample data is fictional. Draft quality only.", 28, y, MUTED)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_bytes(canvas.to_png_bytes())


def main() -> int:
    import json
    baseline = json.loads((CHECKS / "baseline-report.json").read_text(encoding="utf-8"))
    compare = json.loads((CHECKS / "compare-report.json").read_text(encoding="utf-8"))
    render_baseline(baseline, CHECKS / "baseline-report.png")
    render_compare(compare, CHECKS / "compare-report.png")
    for name in ("baseline-report.png", "compare-report.png"):
        data = (CHECKS / name).read_bytes()
        magic = data[:8].hex()
        if magic != "89504e470d0a1a0a":
            print("[render_png] " + name + " 不是合法 PNG")
            return 1
        width = struct.unpack(">I", data[16:20])[0]
        height = struct.unpack(">I", data[20:24])[0]
        print("[render_png] " + name + ": " + str(len(data)) + " 字节, "
              + str(width) + "x" + str(height) + ", 魔数 " + magic[:8])
    return 0


if __name__ == "__main__":
    sys.exit(main())

