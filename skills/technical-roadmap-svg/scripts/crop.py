#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""把渲染图的一块裁出来放大看（读图检查用：读图工具会把整张大图自动缩小，阶段交界、判定框的细节要裁出来才看得清）。

用法:
  crop.py 渲染图.png 输出.png X0 Y0 X1 Y1 [输出倍数=1.5]
坐标是 SVG 画布坐标（px）。渲染倍数从同名 .svg 的 width 与 PNG 的实际宽度自动推算。
"""
import argparse
import re
import sys
from pathlib import Path

try:
    from PIL import Image
except ImportError:  # pragma: no cover
    sys.exit("缺少 Pillow")


def main():
    ap = argparse.ArgumentParser(description="裁出渲染图的一块并放大")
    ap.add_argument("src", help="渲染得到的 PNG，旁边应有同名 .svg")
    ap.add_argument("dst", help="输出 PNG")
    ap.add_argument("box", nargs=4, type=float, metavar=("X0", "Y0", "X1", "Y1"), help="画布坐标(px)")
    ap.add_argument("scale", nargs="?", type=float, default=1.5, help="输出相对画布坐标的倍数，默认 1.5")
    a = ap.parse_args()
    svg = Path(a.src).with_suffix(".svg")
    m = re.search(r'<svg[^>]*?\swidth="([\d.]+)"', svg.read_text(encoding="utf-8")) if svg.is_file() else None
    im = Image.open(a.src)
    r = im.width / float(m.group(1)) if m else None       # 渲染倍数
    if not r or abs(r - round(r)) > 0.01:
        sys.exit(f"无法从 {svg.name} 推算渲染倍数（PNG 宽 {im.width}）")
    x0, y0, x1, y1 = (v * r for v in a.box)
    c = im.crop((int(x0), int(y0), int(x1), int(y1)))
    c = c.resize((round(c.width * a.scale / r), round(c.height * a.scale / r)), Image.LANCZOS)
    c.save(a.dst)
    print(f"{a.dst}  {c.size[0]}x{c.size[1]}  （渲染倍数 {r:g}，输出 {a.scale:g}x）")


if __name__ == "__main__":
    main()
