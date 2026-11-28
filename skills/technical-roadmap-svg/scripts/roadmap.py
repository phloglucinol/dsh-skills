#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
roadmap.py —— 中文学术风格技术路线图生成器（单文件；度量只依赖 Pillow，渲染需要 Chrome/Chromium）

子命令
  build   spec.json -o 输出目录 [--name 文件名] [--render 3] [--preview 1.8]
          按 JSON 内容描述生成 SVG 并做几何审计；给了 --render 再渲染 PNG、做像素审计、出预览图。
          任一审计失败则退出码 1，先修 ERROR 再看图。
  check   file.svg
          对任意 SVG 做结构检查（统一字号、每框一个文字对象、框线箭头纯黑、无位图、连线正交）。
  render  file.svg [--scale 3] [--preview 1.8]
          只渲染。

为什么不会"字溢出、箭头不匹配"
  * 字宽用 Pillow 实测：中文替身字体必须是全角等宽（与宋体一致），拉丁替身字体必须与 Times New Roman
    度量兼容，否则直接报错；框高由行数推出，文字按可见墨迹居中。
  * 每根箭头的起止点都取自源、目标图形的边界坐标，内容描述里没有手填坐标的位置。
  * 生成后在几何模型上审计（文字越界、文字互压、线穿字、线穿框、端点不在边、出画布），
    渲染后在像素上复核（方框内沿无墨迹、判定框内文字不贴边）。
"""
from __future__ import annotations

import argparse
import json
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from functools import lru_cache
from pathlib import Path

try:
    from PIL import Image, ImageFont
except ImportError:  # pragma: no cover
    sys.exit("缺少 Pillow。本机可用: conda run -n document-skills python roadmap.py ...")

MS = 400                      # 度量用字号（放大后折算，减小取整误差）
BLACK, WHITE = "#000000", "#FFFFFF"
SVG_NS = "http://www.w3.org/2000/svg"

# ---------------------------------------------------------------- 版式常量（画布 px）
PADX, PADY = 14.0, 8.0        # 方框左右、上下内边距
LH_RATIO = 28 / 22            # 行高 / 字号
FRAME_INSET = 32.0            # 阶段外框（虚线）距画布边
SIDE = 64.0                   # 内容区距外框；左右对称，左侧同时是反馈线通道
TOP, BOTTOM = 16.0, 14.0      # 画布上下留白
TAB_H, TAB_OVER = 36.0, 12.0  # 阶段标签高度；骑在外框上边线之上的部分
HEAD = 36.0                   # 首行内容距外框顶
PAD_B = 10.0                  # 末行内容距外框底
BUS_OFF = 14.0                # 阶段间汇合母线距上一阶段外框底
LINE_W, FRAME_W, GATE_W = 1.25, 1.6, 1.6
ARROW_L, ARROW_HW = 10.0, 4.5
GATE_H = 128.0                # 判定菱形高度
CLEAR = 3.0                   # 判定框文字与边线净空
LABEL_GAP = 62.0              # 折线或分叉时，带文字标签的箭头所需最小间距（保证标签放得下）
LABEL_GAP_STRAIGHT = 38.0     # 直箭头时所需间距
MIN_FONT_RATIO = 0.0233       # 字号 / 画布宽 的下限（印出约 9.5pt @ 14.65cm）

CJK_CANDIDATES = [
    "/usr/share/fonts/google-noto-serif-cjk-vf-fonts/NotoSerifCJK-VF.ttc",
    "/usr/share/fonts/opentype/noto/NotoSerifCJK-Regular.ttc",
    "/usr/share/fonts/google-noto-cjk/NotoSerifCJK-Regular.ttc",
    "/usr/share/fonts/noto-cjk/NotoSerifCJK-Regular.ttc",
    "/usr/share/fonts/truetype/noto/NotoSerifCJK-Regular.ttc",
    "/usr/share/fonts/truetype/arphic/uming.ttc",
    "/System/Library/Fonts/Supplemental/Songti.ttc",
    "C:/Windows/Fonts/simsun.ttc",
]
LATIN_CANDIDATES = [
    "/usr/share/fonts/liberation-serif-fonts/LiberationSerif-Regular.ttf",
    "/usr/share/fonts/liberation/LiberationSerif-Regular.ttf",
    "/usr/share/fonts/TTF/LiberationSerif-Regular.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSerif-Regular.ttf",
    "/usr/share/fonts/truetype/msttcorefonts/Times_New_Roman.ttf",
    "/System/Library/Fonts/Supplemental/Times New Roman.ttf",
    "C:/Windows/Fonts/times.ttf",
]
LATIN_OK = {"liberation serif", "times new roman", "tinos", "nimbus roman"}
BROWSERS = ["google-chrome", "google-chrome-stable", "chromium", "chromium-browser", "chrome", "microsoft-edge",
            "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
            "/Applications/Chromium.app/Contents/MacOS/Chromium",
            "C:/Program Files/Google/Chrome/Application/chrome.exe",
    "C:/Program Files (x86)/Google/Chrome/Application/chrome.exe"]

WRAPS: list[str] = []         # 记录被自动折行的文字，供人工改词


class SpecError(Exception):
    """内容描述有误"""


class EnvError(Exception):
    """运行环境不满足"""


# ================================================================ 字体与度量
def fc_match(family):
    try:
        r = subprocess.run(["fc-match", "-f", "%{file}", family], capture_output=True, text=True, timeout=10)
        p = (r.stdout or "").strip().splitlines()[0].strip() if r.stdout else ""
        return p if p and os.path.isfile(p) else None
    except Exception:
        return None


def load_face(path):
    """打开字体文件；TTC 多面时优先简体中文面。返回 (font, family)"""
    last = None
    for idx in range(12):
        try:
            f = ImageFont.truetype(path, MS, index=idx)
        except Exception:
            break
        fam = f.getname()[0]
        last = (f, fam)
        if fam.rstrip().endswith(" SC"):
            break
    if last is None:
        raise EnvError(f"无法打开字体文件 {path}")
    try:
        last[0].set_variation_by_name("Regular")
    except Exception:
        pass
    return last


def is_fullwidth(font):
    a = [font.getlength(c) for c in "国，一"]
    return max(a) - min(a) <= 0.01 * MS and abs(a[0] - MS) <= 0.01 * MS


class Text:
    """字宽、墨迹与断行。所有长度单位为画布 px。"""

    def __init__(self, cjk_path=None, latin_path=None, fs=22.0):
        notes = []
        cands = ([cjk_path] if cjk_path else []) + [fc_match("SimSun"), fc_match("宋体")] + CJK_CANDIDATES
        self.cjk = self.cjk_family = self.cjk_path = None
        for p in cands:
            if not p or not os.path.isfile(p):
                continue
            try:
                f, fam = load_face(p)
            except EnvError:
                continue
            if is_fullwidth(f):
                self.cjk, self.cjk_family, self.cjk_path = f, fam, p
                break
            notes.append(f"跳过非全角等宽的中文字体 {fam} ({p})")
        if self.cjk is None:
            raise EnvError("找不到全角等宽的中文字体作宋体替身。请用 fonts.cjk 指定一个（如 Noto Serif CJK / 思源宋体 / simsun.ttc）")
        lcands = ([latin_path] if latin_path else []) + [fc_match("Times New Roman")] + LATIN_CANDIDATES
        for p in lcands:
            if p and os.path.isfile(p):
                self.lat, self.lat_family = load_face(p)
                self.lat_path = p
                break
        else:
            raise EnvError("找不到拉丁衬线字体作 Times New Roman 替身。请用 fonts.latin 指定（如 Liberation Serif / times.ttf）")
        if self.lat_family.lower() not in LATIN_OK:
            notes.append(f"拉丁替身字体 {self.lat_family} 与 Times New Roman 度量可能不兼容，印出宽度或有偏差")
        self.notes = notes
        self.fs = float(fs)
        _, y0, _, y1 = self.cjk.getbbox("国", anchor="ls")
        self.cjk_center = -(y0 + y1) / 2 / MS * self.fs            # 行中心到基线的距离
        self.ink_top = min(-0.86 * self.fs, y0 / MS * self.fs - 1.0)
        self.ink_bot = max(0.22 * self.fs, y1 / MS * self.fs + 1.0)
        self.lh = self.fs * LH_RATIO

    @lru_cache(maxsize=None)
    def cw(self, c):
        return (self.lat if ord(c) < 128 else self.cjk).getlength(c) * self.fs / MS

    @lru_cache(maxsize=None)
    def ink(self, c):
        """字符墨迹相对行进原点的 (左, 右)；空白返回 None"""
        if not c.strip():
            return None
        bb = (self.lat if ord(c) < 128 else self.cjk).getmask(c, mode="L").getbbox()
        return (bb[0] * self.fs / MS, bb[2] * self.fs / MS) if bb else None

    def width(self, s):
        return sum(self.cw(c) for c in s)

    def vis(self, s):
        x, lo, hi = 0.0, None, None
        for c in s:
            e = self.ink(c)
            if e:
                lo = x + e[0] if lo is None else lo
                hi = x + e[1]
            x += self.cw(c)
        return (0.0, x) if lo is None else (lo, hi)

    @staticmethod
    def fam(c):
        return "S" if c == " " else ("A" if 0x20 < ord(c) < 0x7F else "C")

    def runs(self, s):
        """切成 (family, text) 片段：A=ASCII(Times New Roman)，C=非 ASCII(SimSun)，S=空格（只占位不出对象）"""
        out = []
        for c in s:
            f = self.fam(c)
            if out and out[-1][0] == f:
                out[-1][1] += c
            else:
                out.append([f, c])
        return [(f, t) for f, t in out]

    NO_START = set("，。、；：？！”’）》』】,.;:?!)]}")
    NO_END = set("([（《「『【")

    @staticmethod
    def _break_ok(t, j):
        if j <= 0 or j >= len(t):
            return False
        a, b = t[j - 1], t[j]
        if b in Text.NO_START or a in Text.NO_END:
            return False
        return not (a.isascii() and a.isalnum() and b.isascii() and b.isalnum())

    def wrap(self, text, maxw):
        """最少行数前提下让各行宽度均衡；遵守标点禁则，不拆 ASCII 词。优先给 lines 手动分行，别依赖这里。"""
        if self.vis(text)[1] - self.vis(text)[0] <= maxw:
            return [text]
        WRAPS.append(text)
        n = len(text)
        pref = [0.0]
        for c in text:
            pref.append(pref[-1] + self.cw(c))
        seg = lambda a, b: pref[b] - pref[a]  # noqa: E731
        i, k = 0, 1
        while i < n:
            j = i + 1
            while j < n and seg(i, j + 1) <= maxw:
                j += 1
            if j >= n:
                break
            p = j
            while p > i + 1 and not self._break_ok(text, p):
                p -= 1
            i = p
            k += 1
        INF = 1e18

        @lru_cache(maxsize=None)
        def solve(a, left):
            if left == 1:
                return (seg(a, n), None) if seg(a, n) <= maxw else (INF, None)
            res = (INF, None)
            for b in range(a + 1, n):
                if seg(a, b) > maxw:
                    break
                if not self._break_ok(text, b):
                    continue
                cand = max(seg(a, b), solve(b, left - 1)[0])
                if cand < res[0]:
                    res = (cand, b)
            return res

        out, a, left = [], 0, k
        while left > 1:
            _, b = solve(a, left)
            if b is None:
                return [text[a:]]
            out.append(text[a:b])
            a, left = b, left - 1
        out.append(text[a:])
        return out


# ================================================================ 几何工具
def cx(n):
    return n["x"] + n["w"] / 2


def cy(n):
    return n["y"] + n["h"] / 2


def bot(n):
    return n["y"] + n["h"]


def outline_dist(px, py, n):
    """点到图形轮廓的距离（px，近似）；在轮廓上返回 ~0"""
    x, y, w, h = n["x"], n["y"], n["w"], n["h"]
    if n["shape"] == "rect":
        dx = max(x - px, 0.0, px - (x + w))
        dy = max(y - py, 0.0, py - (y + h))
        if dx > 0 or dy > 0:
            return math.hypot(dx, dy)
        return -min(px - x, x + w - px, py - y, y + h - py)
    a, b = w / 2, h / 2
    f = abs(px - (x + a)) / a + abs(py - (y + b)) / b
    return (f - 1.0) * min(a, b)


def seg_rect_penetration(p, q, x0, y0, x1, y1, shrink=0.5):
    """线段是否进入矩形内部（Liang-Barsky 裁剪）"""
    x0, y0, x1, y1 = x0 + shrink, y0 + shrink, x1 - shrink, y1 - shrink
    (ax, ay), (bx, by) = p, q
    t0, t1 = 0.0, 1.0
    for a, d, s, e in ((ax, bx - ax, x0, x1), (ay, by - ay, y0, y1)):
        if abs(d) < 1e-9:
            if not s < a < e:
                return False
            continue
        ta, tb = (s - a) / d, (e - a) / d
        if ta > tb:
            ta, tb = tb, ta
        t0, t1 = max(t0, ta), min(t1, tb)
        if t0 >= t1:
            return False
    return (t1 - t0) * math.hypot(bx - ax, by - ay) > 0.05


def seg_point_dist(p, q, r):
    (ax, ay), (bx, by) = p, q
    dx, dy = bx - ax, by - ay
    L2 = dx * dx + dy * dy
    t = 0.0 if L2 < 1e-9 else max(0.0, min(1.0, ((r[0] - ax) * dx + (r[1] - ay) * dy) / L2))
    return math.hypot(r[0] - (ax + t * dx), r[1] - (ay + t * dy))


def seg_bbox_dist(p, q, bb):
    if seg_rect_penetration(p, q, bb[0], bb[1], bb[2], bb[3], shrink=0.0):
        return 0.0
    return min(seg_point_dist(p, q, (x, y)) for x in bb[0::2] for y in bb[1::2])


def rect_gap(a, b):
    dx = max(b["x"] - (a["x"] + a["w"]), a["x"] - (b["x"] + b["w"]), 0.0)
    dy = max(b["y"] - (a["y"] + a["h"]), a["y"] - (b["y"] + b["h"]), 0.0)
    return math.hypot(dx, dy)


def rects_overlap(bb, x, y, w, h, grow=0.0):
    """文字框 (x0, y0, x1, y1) 与矩形向外扩 grow 后是否相交"""
    return bb[0] - grow < x + w and x < bb[2] + grow and bb[1] - grow < y + h and y < bb[3] + grow


def in_diamond(n, x, y, grow=0.0):
    a, b = n["w"] / 2 + grow, n["h"] / 2 + grow
    return abs(x - cx(n)) / a + abs(y - cy(n)) / b <= 1.0


# ================================================================ 生成器
class Block:
    """流程里的一个环节：单个整宽框 / 一排框 / 判定菱形（可带两个分支框）"""

    def __init__(self, kind, spec, stage, top, bottom, boxes, gate=None, link="none", enter=0, exit_="all"):
        self.kind, self.spec, self.stage, self.top, self.bottom = kind, spec, stage, top, bottom
        self.boxes, self.gate, self.link, self.enter, self.exit_ = boxes, gate, link, enter, exit_
        self.id = spec["id"]

    @property
    def outs(self):
        if self.gate is not None:
            return list(self.boxes) if self.boxes else [self.gate]
        if self.kind == "row":
            if self.exit_ == "last":
                return [self.boxes[-1]]
            if isinstance(self.exit_, int):
                return [self.boxes[self.exit_]]
        return list(self.boxes)

    @property
    def ins(self):
        if self.gate is not None:
            return [self.gate]
        if self.kind == "row" and self.link == "chain":
            return [self.boxes[self.enter]]
        return list(self.boxes)

    @property
    def labeled_gate(self):
        return self.gate is not None and not self.boxes and bool(self.spec.get("pass_label"))


class Roadmap:
    def __init__(self, spec):
        c = spec.get("canvas", {})
        self.W = float(c.get("width", 940))
        self.print_cm = c.get("print_width_cm")
        L = spec.get("layout", {})
        self.gap = float(L.get("gap", 26))
        self.fan = float(L.get("fan", 38))
        self.sgap = float(L.get("stage_gap", 42))
        self.rgap = float(L.get("row_gap", 24))
        s = spec.get("style", {})
        self.tab_fill = s.get("tab_fill", "#D3DDE8")
        self.gate_fill = s.get("gate_fill", "#F3F5F8")
        self.out_fill = s.get("out_fill", "#D3DDE8")
        self.weight = s.get("cjk_weight", 500)
        f = spec.get("fonts", {})
        self.T = Text(f.get("cjk"), f.get("latin"), c.get("font_size", 22))
        self.notes = list(self.T.notes)
        self.fx0, self.fx1 = FRAME_INSET, self.W - FRAME_INSET
        self.x0, self.x1 = self.fx0 + SIDE, self.fx1 - SIDE
        self.cx = self.W / 2
        self.chx = (self.fx0 + self.x0) / 2
        if self.x1 - self.x0 < 3 * 150:
            raise SpecError(f"画布太窄（内容区 {self.x1 - self.x0:.0f}px），一行放不下三个框")
        self.nodes, self.conns, self.frames, self.stages = [], [], [], []
        self._cnt, self.by_id = {}, {}
        self.spec = self.load(spec)

    # ---------- 内容描述校验
    @staticmethod
    def norm_box(b, where):
        if isinstance(b, str):
            b = {"text": b}
        if not isinstance(b, dict):
            raise SpecError(f"{where}: 方框须是对象或字符串")
        if b.get("lines") is not None:
            lines = b["lines"]
            if isinstance(lines, str):
                lines = [lines]
            if not isinstance(lines, list) or not lines or not all(isinstance(x, str) and x.strip() for x in lines):
                raise SpecError(f"{where}: lines 须为非空字符串数组")
            wrap = False
        elif isinstance(b.get("text"), str) and b["text"].strip():
            lines, wrap = [b["text"]], True
        else:
            raise SpecError(f"{where}: 需要 lines（手动分行）或 text（自动折行）")
        if len(lines) > 4:
            raise SpecError(f"{where}: 一个框最多 4 行（短节点）: {lines}")
        fill = b.get("fill")
        if fill is not None and fill != "out" and not re.fullmatch(r"#[0-9A-Fa-f]{6}", str(fill)):
            raise SpecError(f"{where}: fill 只能是 \"out\" 或 #RRGGBB")
        return {"lines": lines, "wrap": wrap, "fit": bool(b.get("fit", False)), "fill": fill}

    def load(self, spec):
        stages = spec.get("stages")
        if not isinstance(stages, list) or not 1 <= len(stages) <= 6:
            raise SpecError("stages 须为 1~6 个阶段")
        ids = set()
        for si, st in enumerate(stages, 1):
            if not isinstance(st, dict) or not isinstance(st.get("label"), str) or not st["label"].strip():
                raise SpecError(f"第 {si} 个阶段缺少 label（阶段标签）")
            flow = st.get("flow")
            if not isinstance(flow, list) or not 1 <= len(flow) <= 8:
                raise SpecError(f"阶段「{st['label']}」的 flow 须为 1~8 个环节")
            st["flow"] = [self.norm_node(nd, f"阶段「{st['label']}」第 {ni + 1} 个环节", si, ni, ids)
                          for ni, nd in enumerate(flow)]
        return stages

    def norm_node(self, nd, where, si, ni, ids):
        if not isinstance(nd, dict):
            raise SpecError(f"{where}: 须是对象")
        nd = dict(nd)
        nid = nd.get("id") or f"s{si}n{ni + 1}"
        if nid in ids:
            raise SpecError(f"{where}: id「{nid}」重复")
        ids.add(nid)
        nd["id"] = nid
        t = nd.get("type", "full" if ("lines" in nd or "text" in nd) else None)
        nd["type"] = t
        if t == "full":
            nd.update(self.norm_box(nd, where))
        elif t == "row":
            boxes = nd.get("boxes")
            if not isinstance(boxes, list) or not 2 <= len(boxes) <= 4:
                raise SpecError(f"{where}: row 需要 2~4 个 boxes（单个框请用 full）")
            nd["boxes"] = [self.norm_box(b, f"{where} 第 {i + 1} 个框") for i, b in enumerate(boxes)]
            link = nd.get("link", "none")
            if link not in ("chain", "none"):
                raise SpecError(f"{where}: link 只能是 chain（框间带箭头）或 none（并列）")
            nd["link"] = link
            ex = nd.get("exit", "last" if link == "chain" else "all")
            if ex not in ("last", "all") and not (isinstance(ex, int) and 0 <= ex < len(boxes)):
                raise SpecError(f"{where}: exit 只能是 last / all / 框序号")
            nd["exit"] = ex
            en = nd.get("enter", 0)
            if not (isinstance(en, int) and 0 <= en < len(boxes)):
                raise SpecError(f"{where}: enter 须是框序号")
            nd["enter"] = en
        elif t == "gate":
            if not isinstance(nd.get("text"), str) or not nd["text"].strip():
                raise SpecError(f"{where}: gate 需要 text（一句问话）")
            br = nd.get("branches")
            if br is not None:
                if not isinstance(br, list) or len(br) != 2:
                    raise SpecError(f"{where}: branches 须恰好 2 个（左、右各一），各含 label 与 lines/text")
                nb = []
                for i, b in enumerate(br):
                    if not isinstance(b, dict) or not isinstance(b.get("label"), str) or not b["label"].strip():
                        raise SpecError(f"{where}: 第 {i + 1} 个分支缺少 label")
                    nb.append(dict(self.norm_box(b, f"{where} 第 {i + 1} 个分支"), label=b["label"]))
                nd["branches"] = nb
                if nd.get("fail") or nd.get("pass_label"):
                    raise SpecError(f"{where}: 带 branches 的判定框不要再写 fail / pass_label")
        else:
            raise SpecError(f"{where}: type 只能是 full / row / gate")
        return nd

    # ---------- 模型
    def nid(self, kind):
        self._cnt[kind] = self._cnt.get(kind, 0) + 1
        return f"{kind}-{self._cnt[kind]:02d}"

    def add_node(self, kind, shape, x, y, w, h, lines, fill, sw, stage):
        T = self.T
        base0 = (y + h / 2) - (len(lines) - 1) * T.lh / 2 + T.cjk_center
        ln = []
        for i, s in enumerate(lines):
            rs = T.runs(s)
            wln = sum(T.width(t) for _, t in rs)
            vl, vr = T.vis(s)
            left = (x + w / 2) - (vr - vl) / 2 - vl
            base = base0 + i * T.lh
            ln.append(dict(runs=rs, x=left, base=base, w=wln,
                           bbox=(left + vl - 0.5, base + T.ink_top, left + vr + 0.5, base + T.ink_bot)))
        n = dict(id=self.nid("box" if kind != "gate" else "gate"), kind=kind, shape=shape, x=x, y=y, w=w, h=h,
                 lines=ln, fill=fill, sw=sw, stage=stage, text=" / ".join(lines))
        self.nodes.append(n)
        return n

    def fit_lines(self, lines, inner, where, wrap):
        """返回最终各行；手动分行的行放不下就报错，不偷偷折行"""
        T = self.T
        if wrap:
            return T.wrap(lines[0], inner)
        for s in lines:
            vl, vr = T.vis(s)
            if vr - vl > inner:
                need = math.ceil((vr - vl) / T.fs)
                raise SpecError(f"{where}: 「{s}」约 {need} 个字宽，框内只有 {inner:.0f}px（{inner / T.fs:.1f} 字）。"
                                "请精简文字、手动分行，或减少同排框数 / 加宽画布")
        return list(lines)

    def fill_of(self, b):
        f = b.get("fill")
        return self.out_fill if f == "out" else (f or WHITE)

    def tab(self, stage, top, label):
        w = self.T.width(label) + 28.0
        return self.add_node("tab", "rect", self.fx0 + 18.0, top - TAB_OVER, w, TAB_H, [label], self.tab_fill, LINE_W, stage)

    def label(self, xc, base, text, stage, align="center"):
        w = self.T.width(text) + 4.0
        h = self.T.fs + 4.0
        x = xc - w / 2 if align == "center" else (xc if align == "left" else xc - w)
        y = base - self.T.cjk_center - h / 2
        return self.add_node("label", "rect", x, y, w, h, [text], "none", 0.0, stage)

    def conn(self, pts, src=None, dst=None, arrow=True, dash=False):
        self.conns.append(dict(id=self.nid("conn"), pts=[(float(a), float(b)) for a, b in pts],
                               src=src["id"] if src else None, dst=dst["id"] if dst else None, arrow=arrow, dash=dash))

    def vjoin(self, o, i):
        """单出口到单入口：同一竖线用直箭头，否则用折线"""
        if abs(cx(o) - cx(i)) < 0.5:
            self.conn([(cx(o), bot(o)), (cx(i), i["y"])], src=o, dst=i)
        else:
            yb = (bot(o) + i["y"]) / 2
            self.conn([(cx(o), bot(o)), (cx(o), yb), (cx(i), yb), (cx(i), i["y"])], src=o, dst=i)

    def fan_out(self, src, targets):
        ys, yt = bot(src), targets[0]["y"]
        yb = (ys + yt) / 2
        xs = [cx(t) for t in targets]
        self.conn([(cx(src), ys), (cx(src), yb)], src=src, arrow=False)
        if max(xs) > min(xs):
            self.conn([(min(xs), yb), (max(xs), yb)], arrow=False)
        for t, x in zip(targets, xs):
            self.conn([(x, yb), (x, t["y"])], dst=t)

    def fan_in(self, sources, dst):
        ys, yt = bot(sources[0]), dst["y"]
        yb = (ys + yt) / 2
        xs = [cx(s) for s in sources]
        for s, x in zip(sources, xs):
            self.conn([(x, ys), (x, yb)], src=s, arrow=False)
        xd = cx(dst)
        if max(xs) > xd:
            self.conn([(xd, yb), (max(xs), yb)], arrow=False)
        if min(xs) < xd:
            self.conn([(min(xs), yb), (xd, yb)], arrow=False)
        self.conn([(xd, yb), (xd, yt)], dst=dst)

    # ---------- 环节放置
    def _gate_k(self):
        """菱形半高 b 时，文字框上角到菱形边的余量系数（与审计同口径：保守文字框 + 净空 + 2% 安全量）"""
        hh = (-self.T.ink_top - self.T.cjk_center) + CLEAR
        return 0.98 - hh / (GATE_H / 2)

    def gate_axes(self, s):
        vl, vr = self.T.vis(s)
        return ((vr - vl) / 2 + 0.5 + CLEAR) / self._gate_k(), GATE_H / 2

    def gate_max_chars(self):
        """判定框一行最多约多少个汉字（宽度同时受内容区和 3.2:1 长宽比限制，再宽就成了扁饼）"""
        a_max = min((self.x1 - self.x0) - 40, 3.2 * GATE_H) / 2
        return int((a_max * self._gate_k() - 0.5 - CLEAR) * 2 / self.T.fs)

    def row_widths(self, nd):
        """一排框各自的左边界与宽度：fit 的按内容宽，其余均分剩余宽度；全部 fit 时整排居中"""
        boxes, T = nd["boxes"], self.T
        n = len(boxes)
        inner = (self.x1 - self.x0) - self.rgap * (n - 1)
        w = {i: max(T.vis(s)[1] - T.vis(s)[0] for s in b["lines"]) + 2 * PADX
             for i, b in enumerate(boxes) if b["fit"]}
        others = [i for i in range(n) if i not in w]
        rest = inner - sum(w.values())
        if others:
            if rest < 90 * len(others):
                raise SpecError(f"环节「{nd['id']}」一排放不下 {n} 个框（剩余宽度 {rest:.0f}px）。减少框数或加宽画布")
            for i in others:
                w[i] = rest / len(others)
        xs, x = [], self.x0 + ((inner - sum(w.values())) / 2 if not others else 0.0)
        for i in range(n):
            xs.append(x)
            x += w[i] + self.rgap
        return xs, w

    def place_block(self, nd, si, top):
        T = self.T
        t = nd["type"]
        where = f"阶段 {si} 环节「{nd['id']}」"
        if t == "full":
            inner = (self.x1 - self.x0) - 2 * PADX
            lines = self.fit_lines(nd["lines"], inner, where, nd["wrap"])
            n = self.add_node("box", "rect", self.x0, top, self.x1 - self.x0, len(lines) * T.lh + 2 * PADY,
                              lines, self.fill_of(nd), LINE_W, si)
            return Block("full", nd, si, top, bot(n), [n])
        if t == "row":
            xs, w = self.row_widths(nd)
            placed = []
            for i, b in enumerate(nd["boxes"]):
                lines = self.fit_lines(b["lines"], w[i] - 2 * PADX, f"{where} 第 {i + 1} 个框", b["wrap"] and not b["fit"])
                placed.append((xs[i], lines, b))
            h = max(len(ln) for _, ln, _ in placed) * T.lh + 2 * PADY
            nodes = [self.add_node("box", "rect", x, top, w[i], h, lines, self.fill_of(b), LINE_W, si)
                     for i, (x, lines, b) in enumerate(placed)]
            if nd["link"] == "chain":
                for p, q in zip(nodes, nodes[1:]):
                    self.conn([(p["x"] + p["w"], cy(p)), (q["x"], cy(q))], src=p, dst=q)
            return Block("row", nd, si, top, top + h, nodes, link=nd["link"], enter=nd["enter"], exit_=nd["exit"])
        a, b = self.gate_axes(nd["text"])
        if 2 * a > min((self.x1 - self.x0) - 40, 3.2 * GATE_H):
            raise SpecError(f"{where}: 判定框文字太长「{nd['text']}」，请压到 {self.gate_max_chars()} 字左右（细节放到正文）")
        g = self.add_node("gate", "diamond", self.cx - a, top, 2 * a, 2 * b, [nd["text"]], self.gate_fill, GATE_W, si)
        blk = Block("gate", nd, si, top, top + 2 * b, [], gate=g)
        br = nd.get("branches")
        if not br:
            return blk
        wb = max(max(T.vis(x)[1] - T.vis(x)[0] for x in bb["lines"]) for bb in br) + 2 * PADX
        yb = top + 2 * b + self.gap
        L = self.add_node("box", "rect", self.x0, yb, wb, T.lh + 2 * PADY, br[0]["lines"], self.fill_of(br[0]), LINE_W, si)
        R = self.add_node("box", "rect", self.x1 - wb, yb, wb, T.lh + 2 * PADY, br[1]["lines"], self.fill_of(br[1]), LINE_W, si)
        for bb, vtx, tgt in ((br[0], g["x"], L), (br[1], g["x"] + g["w"], R)):
            if abs(vtx - cx(tgt)) < max(48.0, T.width(bb["label"]) + 16.0):
                raise SpecError(f"{where}: 分支标签「{bb['label']}」放不下（分支框太宽或判定框太宽）")
            self.conn([(vtx, cy(g)), (cx(tgt), cy(g)), (cx(tgt), tgt["y"])], src=g, dst=tgt)
            self.label((vtx + cx(tgt)) / 2, cy(g) - 7.0, bb["label"], si)
        blk.boxes, blk.bottom = [L, R], bot(L)
        return blk

    # ---------- 环节连接
    @staticmethod
    def _zippable(a, b_nd):
        """并排的一排对并排的一排且数量相同：按列各自直连，不走汇合母线"""
        return (a is not None and a.kind == "row" and a.link == "none" and b_nd["type"] == "row"
                and b_nd["link"] == "none" and len(a.boxes) == len(b_nd["boxes"]))

    @staticmethod
    def _drops_on(o, x):
        """竖直箭头能否从出口 o 的底边横坐标 x 处落下：同轴线；矩形还允许 x 落在其跨度内（离两边至少 10px）"""
        return abs(x - cx(o)) < 0.5 or (o["shape"] == "rect" and o["x"] + 10 <= x <= o["x"] + o["w"] - 10)

    def inlet_cx(self, b_nd):
        """入口中心的横坐标（放置前预判，用于决定间距）"""
        if b_nd["type"] in ("gate", "full"):
            return self.cx
        xs, w = self.row_widths(b_nd)
        return xs[b_nd["enter"]] + w[b_nd["enter"]] / 2

    def gap_between(self, a, b_nd):
        """按出、入口数量决定竖向间距；带"通过"标签的判定框要给标签留位置"""
        n_out = len(a.outs)
        n_in = 1 if (b_nd["type"] != "row" or b_nd["link"] == "chain") else len(b_nd["boxes"])
        if a.labeled_gate:                              # 直线时标签放在箭头旁，其余情况标签占一段竖线
            straight = n_out == 1 and n_in == 1 and self._drops_on(a.gate, self.inlet_cx(b_nd))
            return max(self.gap, LABEL_GAP_STRAIGHT) if straight else LABEL_GAP
        if n_out == 1 and n_in == 1:
            return self.gap if self._drops_on(a.outs[0], self.inlet_cx(b_nd)) else self.fan
        return self.fan if (n_out == 1 or n_in == 1 or self._zippable(a, b_nd)) else self.fan + 20

    def connect(self, a, b):
        outs, ins = a.outs, b.ins
        tail = None                                    # 可放"通过"标签的那段竖线 (x, y起, y止, 标签在哪侧)
        if len(outs) == 1 and len(ins) == 1:
            o, i = outs[0], ins[0]
            if self._drops_on(o, cx(i)):
                self.conn([(cx(i), bot(o)), (cx(i), i["y"])], src=o, dst=i)
                tail = (cx(i), bot(o), i["y"], "right")
            else:
                yb = (bot(o) + i["y"]) / 2
                self.conn([(cx(o), bot(o)), (cx(o), yb), (cx(i), yb), (cx(i), i["y"])], src=o, dst=i)
                tail = (cx(i), yb, i["y"], "right" if cx(o) < cx(i) else "left")
        elif len(outs) == 1:
            self.fan_out(outs[0], ins)
            tail = (cx(outs[0]), bot(outs[0]), bot(outs[0]) + self.fan / 2, "right")
        elif len(ins) == 1:
            self.fan_in(outs, ins[0])
        elif len(outs) == len(ins) and self._zippable(a, b.spec):
            for o, i in zip(outs, ins):
                self.vjoin(o, i)
        else:                                          # 多对多：先汇合再分配
            yb1, yb2 = bot(outs[0]) + self.fan / 2, ins[0]["y"] - self.fan / 2
            for o in outs:
                self.conn([(cx(o), bot(o)), (cx(o), yb1)], src=o, arrow=False)
            self.conn([(min(cx(o) for o in outs), yb1), (max(cx(o) for o in outs), yb1)], arrow=False)
            self.conn([(self.cx, yb1), (self.cx, yb2)], arrow=False)
            self.conn([(min(cx(i) for i in ins), yb2), (max(cx(i) for i in ins), yb2)], arrow=False)
            for i in ins:
                self.conn([(cx(i), yb2), (cx(i), i["y"])], dst=i)
        if a.labeled_gate and tail:
            x, y0, y1, side = tail
            self.label(x + (8.0 if side == "right" else -8.0), (y0 + y1) / 2 + 7.0,
                       a.spec["pass_label"], a.stage, "left" if side == "right" else "right")

    # ---------- 总装
    def build(self):
        y = TOP + TAB_OVER
        for si, st in enumerate(self.spec, 1):
            if si > 1:
                y = self.stages[-1]["bot"] + self.sgap
            top = y
            fr = dict(id=f"stage-{si}", x=self.fx0, y=top, w=self.fx1 - self.fx0, h=0.0, stage=si)
            self.frames.append(fr)
            tab = self.tab(si, top, st["label"])
            first = st["flow"][0]
            multi_in = first["type"] == "row" and first["link"] == "none"
            detour = False
            if si > 1 and not multi_in and self.inlet_cx(first) < tab["x"] + tab["w"] + 12:
                if tab["x"] + tab["w"] + 12 > self.cx:
                    raise SpecError(f"阶段「{st['label']}」的阶段标签太长，挡住了中线；请缩短标签")
                detour = True                                   # 进入箭头绕到阶段标签下方再横移进框
            head = HEAD + (self.fan + 6 if si > 1 and multi_in else 0) + (26 if detour else 0)
            cy_ = top + head
            blocks = []
            for nd in st["flow"]:
                g = self.gap_between(blocks[-1], nd) if blocks else 0.0
                blk = self.place_block(nd, si, cy_ + g)
                if blocks:
                    self.connect(blocks[-1], blk)
                blocks.append(blk)
                cy_ = blk.bottom
            self.feedback(blocks, si)
            bottom = blocks[-1].bottom + PAD_B
            fr["h"] = bottom - top
            self.stages.append(dict(top=top, bot=bottom, first=blocks[0], last=blocks[-1], detour=detour))
        for k in range(len(self.stages) - 1):
            self.link_stages(k)
        self.H = self.stages[-1]["bot"] + BOTTOM
        self.by_id = {n["id"]: n for n in self.nodes}
        return self

    def feedback(self, blocks, si):
        """判定框 fail: 虚线沿左侧通道回到同阶段更早的环节（进入其最左的框）"""
        T = self.T
        index = {b.id: b for b in blocks}
        for k, blk in enumerate(blocks):
            f = blk.spec.get("fail")
            if not f:
                continue
            if not isinstance(f, dict) or f.get("to") not in index:
                raise SpecError(f"阶段 {si}「{blk.id}」的 fail.to 须指向同阶段更早环节的 id")
            tgt = index[f["to"]]
            if tgt is blk or blocks.index(tgt) >= k:
                raise SpecError(f"阶段 {si}「{blk.id}」的 fail.to 必须指向它前面的环节")
            t = tgt.gate if tgt.gate is not None else (tgt.boxes[tgt.enter] if tgt.kind == "row" and tgt.link == "chain" else tgt.boxes[0])
            if t["x"] > self.x0 + 0.5:
                raise SpecError(f"阶段 {si}: 反馈线只能接到左边缘贴齐内容区的框，「{tgt.id}」不满足")
            g = blk.gate
            lab = f.get("label", "未通过")
            seg = g["x"] - self.chx
            if T.width(lab) + 16 > seg:
                raise SpecError(f"阶段 {si}「{blk.id}」: 反馈标签「{lab}」放不下")
            self.conn([(g["x"], cy(g)), (self.chx, cy(g)), (self.chx, cy(t)), (t["x"], cy(t))], src=g, dst=t, dash=True)
            self.label((g["x"] + self.chx) / 2, cy(g) - 7.0, lab, si)

    def link_stages(self, k):
        """上一阶段末环节 -> 下一阶段首环节：汇合母线落在阶段间隙；必要时绕到阶段标签下方再进框"""
        a, b = self.stages[k], self.stages[k + 1]
        outs, ins = a["last"].outs, b["first"].ins
        detour = b["detour"]
        yb = a["bot"] + BUS_OFF
        if len(ins) == 1 and len(outs) == 1 and not detour and self._drops_on(outs[0], cx(ins[0])):
            xi = cx(ins[0])
            self.conn([(xi, bot(outs[0])), (xi, ins[0]["y"])], src=outs[0], dst=ins[0])
        else:
            for o in outs:
                self.conn([(cx(o), bot(o)), (cx(o), yb)], src=o, arrow=False)
            xs = [cx(o) for o in outs]
            if len(ins) == 1:
                xi = cx(ins[0])
                lo, hi = min(xs + [self.cx] if detour else xs), max(xs + [self.cx] if detour else xs)
                if hi - lo > 0.5:
                    self.conn([(lo, yb), (hi, yb)], arrow=False)
                if detour:
                    ym = b["top"] + TAB_H - TAB_OVER + 8           # 阶段标签下沿再留 8px
                    self.conn([(self.cx, yb), (self.cx, ym), (xi, ym), (xi, ins[0]["y"])], dst=ins[0])
                else:
                    self.conn([(xi, yb), (xi, ins[0]["y"])], dst=ins[0])
            else:                                              # 首环节是并排的一排：进框后再分叉
                if max(xs) > min(xs):
                    self.conn([(min(xs), yb), (max(xs), yb)], arrow=False)
                yb2 = b["first"].top - self.fan / 2
                self.conn([(self.cx, yb), (self.cx, yb2)], arrow=False)
                xi_s = [cx(i) for i in ins]
                self.conn([(min(xi_s), yb2), (max(xi_s), yb2)], arrow=False)
                for i in ins:
                    self.conn([(cx(i), yb2), (cx(i), i["y"])], dst=i)
        if a["last"].labeled_gate:
            if detour:                                         # 标签放在绕行后入框前那段竖线旁（已在阶段外框内）
                self.label(cx(ins[0]) + 8.0, (b["top"] + TAB_H - TAB_OVER + 8 + ins[0]["y"]) / 2 + 7.0,
                           a["last"].spec["pass_label"], k + 2, "left")
            else:                                              # 标签放在阶段间隙正中、箭头右侧
                self.label(cx(ins[0]) + 8.0, (a["bot"] + b["top"]) / 2 + 7.0, a["last"].spec["pass_label"], k + 2, "left")

    # ================================================================ 输出 SVG
    @staticmethod
    def _f(v):
        s = f"{v:.2f}".rstrip("0").rstrip(".")
        return "0" if s in ("-0", "") else s

    @staticmethod
    def esc(t):
        return t.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")

    def rect_xml(self, rid, x, y, w, h, fill, stroke, sw, dash=None):
        s = (f'<rect id="{rid}" x="{self._f(x)}" y="{self._f(y)}" width="{self._f(w)}" height="{self._f(h)}" '
             f'fill="{fill}" stroke="{stroke}" stroke-width="{self._f(sw)}"')
        return s + (f' stroke-dasharray="{dash}"' if dash else "") + "/>"

    def text_xml(self, n):
        T, fs = self.T, self.T.fs
        l0 = n["lines"][0]
        spans = []
        for i, ln in enumerate(n["lines"]):
            x = ln["x"]
            for j, (fm, t) in enumerate(ln["runs"]):
                if fm == "S":
                    x += T.width(t)
                    continue
                fam = "Times New Roman" if fm == "A" else "SimSun"
                fw = "normal" if fm == "A" else f"{self.weight:g}"
                spans.append(
                    f'<tspan id="{n["id"]}-l{i}-r{j}" x="{self._f(x)}" y="{self._f(ln["base"])}" font-family="{fam}" '
                    f'font-size="{self._f(fs)}" font-weight="{fw}" fill="{BLACK}" xml:space="preserve" '
                    f'style="font-family:\'{fam}\';font-size:{self._f(fs)}px;font-weight:{fw};font-style:normal">{self.esc(t)}</tspan>')
                x += T.width(t)
        return (f'<text id="{n["id"]}-text" x="{self._f(l0["x"])}" y="{self._f(l0["base"])}" text-anchor="start" '
                f'font-family="SimSun" font-size="{self._f(fs)}" font-weight="{self.weight:g}" font-style="normal" '
                f'fill="{BLACK}" xml:space="preserve" font-kerning="none">' + "".join(spans) + "</text>")

    def emit(self):
        W, H = self.W, self.H
        o = ['<?xml version="1.0" encoding="UTF-8"?>',
             f'<svg xmlns="{SVG_NS}" width="{self._f(W)}" height="{self._f(H)}" viewBox="0 0 {self._f(W)} {self._f(H)}" version="1.1">',
             '<metadata>Editable native vectors. Chinese: SimSun; Latin: Times New Roman. One font size; one text object '
             'per box; black outlines and connectors. Generated by roadmap.py.</metadata>',
             self.rect_xml("canvas-bg", 0, 0, W, H, WHITE, BLACK, 0)]
        for f in self.frames:
            o.append(f'<g id="{f["id"]}" data-object-type="module-frame">'
                     + self.rect_xml(f'{f["id"]}-rect', f["x"], f["y"], f["w"], f["h"], "none", BLACK, FRAME_W, dash="11,6")
                     + "</g>")
        for c in self.conns:
            d = " ".join(("M" if i == 0 else "L") + f"{self._f(x)} {self._f(y)}" for i, (x, y) in enumerate(c["pts"]))
            p = (f'<path id="{c["id"]}-path" d="{d}" fill="none" stroke="{BLACK}" stroke-width="{self._f(LINE_W)}" '
                 f'stroke-linejoin="miter" stroke-linecap="butt"' + (' stroke-dasharray="6,4"' if c["dash"] else "") + "/>")
            if c["arrow"]:
                (x1, y1), (x2, y2) = c["pts"][-2], c["pts"][-1]
                if abs(x2 - x1) < 1e-6:
                    k = 1 if y2 > y1 else -1
                    head = (f'{self._f(x2)},{self._f(y2)} {self._f(x2 - ARROW_HW)},{self._f(y2 - k * ARROW_L)} '
                            f'{self._f(x2 + ARROW_HW)},{self._f(y2 - k * ARROW_L)}')
                else:
                    k = 1 if x2 > x1 else -1
                    head = (f'{self._f(x2)},{self._f(y2)} {self._f(x2 - k * ARROW_L)},{self._f(y2 - ARROW_HW)} '
                            f'{self._f(x2 - k * ARROW_L)},{self._f(y2 + ARROW_HW)}')
                p += f'<polygon id="{c["id"]}-head" points="{head}" fill="{BLACK}" stroke="none"/>'
            o.append(f'<g id="{c["id"]}" data-object-type="connector">{p}</g>')
        for n in self.nodes:
            if n["shape"] == "diamond":
                a, b = n["w"] / 2, n["h"] / 2
                pts = (f'{self._f(cx(n))},{self._f(n["y"])} {self._f(n["x"] + n["w"])},{self._f(cy(n))} '
                       f'{self._f(cx(n))},{self._f(bot(n))} {self._f(n["x"])},{self._f(cy(n))}')
                o.append(f'<g id="{n["id"]}-shape" data-object-type="decision"><polygon id="{n["id"]}-polygon" '
                         f'points="{pts}" fill="{n["fill"]}" stroke="{BLACK}" stroke-width="{self._f(n["sw"])}" '
                         f'stroke-linejoin="miter"/></g>')
                o.append(f'<g id="{n["id"]}" data-object-type="text-box" aria-label="{self.esc(n["text"])}">'
                         + self.rect_xml(f'{n["id"]}-rect', n["x"], n["y"], n["w"], n["h"], "none", BLACK, 0)
                         + self.text_xml(n) + "</g>")
            else:
                o.append(f'<g id="{n["id"]}" data-object-type="text-box" aria-label="{self.esc(n["text"])}">'
                         + self.rect_xml(f'{n["id"]}-rect', n["x"], n["y"], n["w"], n["h"], n["fill"], BLACK, n["sw"])
                         + self.text_xml(n) + "</g>")
        o.append("</svg>")
        return "\n".join(o)

    # ================================================================ 审计
    def audit(self):
        err, warn = [], []
        nodes = self.nodes
        for c in self.conns:
            for key, pt in (("src", c["pts"][0]), ("dst", c["pts"][-1])):
                if c[key] and abs(outline_dist(pt[0], pt[1], self.by_id[c[key]])) > 0.6:
                    err.append(f'{c["id"]}: {key} 端点 {pt} 不在 {c[key]} 轮廓上')
            for p, q in zip(c["pts"], c["pts"][1:]):
                if abs(p[0] - q[0]) > 1e-6 and abs(p[1] - q[1]) > 1e-6:
                    err.append(f'{c["id"]}: 非正交线段 {p}->{q}')
                elif math.hypot(q[0] - p[0], q[1] - p[1]) < ARROW_L + 4:
                    warn.append(f'{c["id"]}: 线段过短 {p}->{q}（箭头会显得挤）')
        for c in self.conns:                           # 线不穿框（含阶段标签与箭头旁的文字标签）
            for p, q in zip(c["pts"], c["pts"][1:]):
                for n in nodes:
                    if n["shape"] == "rect" and c["src"] != n["id"] and c["dst"] != n["id"] \
                            and seg_rect_penetration(p, q, n["x"], n["y"], n["x"] + n["w"], n["y"] + n["h"]):
                        err.append(f'{c["id"]}: 线段 {p}->{q} 穿过 {n["id"]} [{n["text"]}]')
        for n in nodes:                                # 文字在自己的图形内；线不贴字
            for ln in n["lines"]:
                x0, y0, x1, y1 = ln["bbox"]
                if n["shape"] == "rect":
                    if n["sw"] > 0 and (x0 < n["x"] + 3 or x1 > n["x"] + n["w"] - 3 or y0 < n["y"] + 2 or y1 > n["y"] + n["h"] - 2):
                        err.append(f'{n["id"]}: 文字越出方框 [{n["text"]}]')
                else:
                    a, b = n["w"] / 2 - CLEAR, n["h"] / 2 - CLEAR
                    for x in (x0, x1):
                        for y in (y0, min(y1, cy(n) + 0.09 * self.T.fs + 1)):
                            if abs(x - cx(n)) / a + abs(y - cy(n)) / b > 1.0:
                                err.append(f'{n["id"]}: 判定框文字贴边/越出 [{n["text"]}]')
                for c in self.conns:
                    for p, q in zip(c["pts"], c["pts"][1:]):
                        if seg_bbox_dist(p, q, ln["bbox"]) < 2.0:
                            err.append(f'{c["id"]}: 线段 {p}->{q} 贴近/穿过文字 [{n["id"]} {n["text"]}]')
        for i, a in enumerate(nodes):                  # 文字互不相压
            for b in nodes[i + 1:]:
                for la in a["lines"]:
                    ax0, ay0, ax1, ay1 = la["bbox"]
                    for lb in b["lines"]:
                        bx0, by0, bx1, by1 = lb["bbox"]
                        if ax0 - 4 < bx1 and bx0 - 4 < ax1 and ay0 - 3 < by1 and by0 - 3 < ay1:
                            err.append(f'文字相压: {a["id"]} [{a["text"]}] 与 {b["id"]} [{b["text"]}]')
        for lab in (n for n in nodes if n["kind"] == "label"):   # 箭头旁的文字标签不压在任何图形上
            bb = lab["lines"][0]["bbox"]
            for o in nodes:
                if o is lab:
                    continue
                if o["shape"] == "rect" and o["kind"] != "label" and rects_overlap(bb, o["x"], o["y"], o["w"], o["h"], 2.0):
                    err.append(f'标签 [{lab["text"]}] 压在 {o["id"]} [{o["text"]}] 上')
                if o["shape"] == "diamond" and any(in_diamond(o, x, y, CLEAR) for x in bb[0::2] for y in bb[1::2]):
                    err.append(f'标签 [{lab["text"]}] 压在判定框 [{o["text"]}] 上')
            for f in self.frames:
                inside = (bb[0] > f["x"] + 4 and bb[2] < f["x"] + f["w"] - 4
                          and bb[1] > f["y"] + 4 and bb[3] < f["y"] + f["h"] - 4)
                if not inside and rects_overlap(bb, f["x"] - 2, f["y"] - 2, f["w"] + 4, f["h"] + 4):
                    err.append(f'标签 [{lab["text"]}] 压在阶段外框 {f["id"]} 的边线上（加大 layout.stage_gap）')
        solid = [n for n in nodes if n["kind"] != "label"]
        for i, a in enumerate(solid):                  # 图形互不重叠
            for b in solid[i + 1:]:
                if rect_gap(a, b) < 8.0:
                    (err if rect_gap(a, b) < 1.0 else warn).append(f'图形间距过小: {a["id"]} [{a["text"]}] 与 {b["id"]} [{b["text"]}] ({rect_gap(a, b):.1f}px)')
        for n in nodes:                                # 全部在画布内，且在所属阶段外框内
            if n["x"] < 8 or n["y"] < 2 or n["x"] + n["w"] > self.W - 8 or n["y"] + n["h"] > self.H - 2:
                err.append(f'{n["id"]}: 越出画布')
            for f in self.frames:
                if f["stage"] == n["stage"] and n["kind"] not in ("tab", "label") \
                        and (n["x"] < f["x"] + 6 or n["x"] + n["w"] > f["x"] + f["w"] - 6
                             or n["y"] < f["y"] + 6 or n["y"] + n["h"] > f["y"] + f["h"] - 6):
                    err.append(f'{n["id"]}: 贴近/越出阶段外框 {f["id"]}')
        for i, a in enumerate(self.frames):
            for b in self.frames[i + 1:]:
                if rect_gap(a, b) < 20.0:
                    err.append(f'阶段外框间距过小: {a["id"]} 与 {b["id"]}')
        for t in (n for n in nodes if n["kind"] == "tab"):
            for f in self.frames:
                if f["stage"] != t["stage"] and rect_gap(t, f) < 6:
                    err.append(f'{t["id"]}: 阶段标签贴近其它阶段外框 {f["id"]}')
        used = {c[k] for c in self.conns for k in ("src", "dst") if c[k]}
        for n in nodes:                                # 每个方框、判定框都连着线
            if n["kind"] in ("box", "gate") and n["id"] not in used:
                err.append(f'{n["id"]}: 孤立图形（没有任何连线）[{n["text"]}]')
        return err, warn

    # ================================================================ 像素审计
    def pixel_audit(self, png, scale):
        err, info = [], []
        im = Image.open(png).convert("L")
        Wp, Hp = im.size
        if abs(Wp - self.W * scale) > 2 or abs(Hp - self.H * scale) > 2:
            return [f"渲染尺寸 {im.size} 与画布 {self.W:.0f}x{self.H:.0f} @{scale}x 不符（可能是浏览器窗口被裁切）"], info
        px, thr = im.load(), 140
        for n in self.nodes:
            if n["shape"] != "rect" or n["sw"] <= 0:
                continue
            x0, y0, x1, y1 = n["x"] * scale, n["y"] * scale, (n["x"] + n["w"]) * scale, (n["y"] + n["h"]) * scale
            r0, r1 = 2.5 * scale, 5.0 * scale
            ink = 0
            for yy in range(int(y0 + r0), int(math.ceil(y1 - r0))):
                for xx in range(int(x0 + r0), int(math.ceil(x1 - r0))):
                    if (xx < x0 + r1 or xx > x1 - r1 or yy < y0 + r1 or yy > y1 - r1) and px[xx, yy] < thr:
                        ink += 1
            if ink:
                err.append(f'{n["id"]}: 边线内侧有 {ink} 个墨迹像素（文字贴边，或箭头画进了框内）[{n["text"]}]')
        for n in self.nodes:
            if n["shape"] != "diamond":
                continue
            a, b = n["w"] / 2 * scale, n["h"] / 2 * scale
            c_x, c_y = cx(n) * scale, cy(n) * scale
            ft = max(abs(x * scale - c_x) / a + abs(y * scale - c_y) / b for ln in n["lines"] for x in ln["bbox"][0::2] for y in ln["bbox"][1::2])
            nlen = math.hypot(1 / a, 1 / b)
            inner, dtxt = GATE_W / 2 * scale + 1.5, (1.0 - ft) / nlen
            bad = 0
            for yy in range(int(c_y - b - 2), int(c_y + b + 3)):
                for xx in range(int(c_x - a - 2), int(c_x + a + 3)):
                    if 0 <= xx < Wp and 0 <= yy < Hp and px[xx, yy] < thr:
                        d = (1.0 - (abs(xx - c_x) / a + abs(yy - c_y) / b)) / nlen
                        if inner < d < dtxt - 2.0:
                            bad += 1
            info.append(f'{n["id"]} 文字距边线 {dtxt / scale:.1f}px')
            if bad > 12:
                err.append(f'{n["id"]}: 判定框内文字距边线过近（{bad} px）[{n["text"]}]')
        return err, info

    # ================================================================ 报告
    def report(self):
        r = self.H / self.W
        out = [f"画布 {self.W:.0f} x {self.H:.0f}（高宽比 {r:.3f}）"]
        if self.print_cm:
            pt = self.T.fs / self.W * self.print_cm / 2.54 * 72
            out.append(f"按 {self.print_cm} cm 宽印出: 高 {self.print_cm * r:.1f} cm, 字号 {pt:.1f} pt")
            if pt < 9.3:
                out.append("WARN 印出字号不足 9.5pt：加大 font_size 或收窄画布（先删字，不要靠缩字）")
            if r > 1.45:
                out.append("WARN 高宽比超过 1.45：连标题和图注放不进一页，考虑合并环节或改用横排")
        out.append(f"字体: 中文 {self.T.cjk_family}（{self.T.cjk_path}）; 拉丁 {self.T.lat_family}（{self.T.lat_path}）")
        out += [f"NOTE {n}" for n in self.notes]
        nb = sum(n["kind"] == "box" for n in self.nodes)
        out.append(f"对象: 阶段 {len(self.frames)}, 方框 {nb}, 判定框 {sum(n['kind'] == 'gate' for n in self.nodes)}, "
                   f"连线 {len(self.conns)}; 文字 {sum(len(n['lines']) for n in self.nodes)} 行 / "
                   f"{sum(len(n['text'].replace(' / ', '')) for n in self.nodes)} 字")
        return out


# ================================================================ 渲染与结构检查
def find_browser(explicit=None):
    for b in ([explicit] if explicit else []) + BROWSERS:
        if not b:
            continue
        p = shutil.which(b) or (b if os.path.isfile(b) else None)
        if p:
            return p
    raise EnvError("找不到 Chrome/Chromium。安装后重试，或用 --browser 指定可执行文件")


def svg_size(path):
    m = re.search(r'<svg[^>]*?\swidth="([\d.]+)"[^>]*?\sheight="([\d.]+)"', Path(path).read_text(encoding="utf-8"))
    if not m:
        raise EnvError(f"{path}: 读不到 svg 的 width/height")
    return float(m.group(1)), float(m.group(2))


def render(svg, scale=3.0, preview=0.0, browser=None):
    svg = Path(svg).resolve()
    out = svg.with_suffix(".png")
    w, h = svg_size(svg)
    br = find_browser(browser)
    with tempfile.TemporaryDirectory(prefix="roadmap-chrome-") as prof:
        cmd = [br, "--headless", "--disable-gpu", "--no-sandbox", f"--user-data-dir={prof}", "--hide-scrollbars",
               f"--force-device-scale-factor={scale:g}", f"--window-size={round(w)},{round(h)}",
               "--default-background-color=FFFFFFFF", f"--screenshot={out}", svg.as_uri()]
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=240)
    if not out.is_file():
        raise EnvError("渲染失败: " + (r.stderr.strip().splitlines() or ["（无输出）"])[-1][:300])
    if preview:
        im = Image.open(out)
        im.resize((round(im.width * preview / scale), round(im.height * preview / scale)), Image.LANCZOS).save(
            svg.with_name(svg.stem + "_preview.png"))
    return out


def check_svg(path):
    """对任意 SVG 做结构检查，返回错误列表（空列表即通过）"""
    errs = []
    try:
        root = ET.parse(path).getroot()
    except ET.ParseError as e:
        return [f"XML 解析失败: {e}"]
    S = "{" + SVG_NS + "}"
    if root.tag != S + "svg":
        errs.append("根元素不是 svg")
    if not all(k in root.attrib for k in ("width", "height", "viewBox")):
        errs.append("需要显式的 width / height / viewBox")
    for tag in ("image", "use", "script", "foreignObject"):
        if root.findall(".//" + S + tag):
            errs.append(f"含不适合可编辑路线图的元素 <{tag}>")
    ids = [e.get("id") for e in root.iter() if e.get("id")]
    if len(ids) != len(set(ids)):
        errs.append("存在重复 id")
    black = {"#000000", "#000", "black"}
    texts = root.findall(".//" + S + "text")
    boxes = [g for g in root.iter(S + "g") if g.get("data-object-type") == "text-box"]
    if len(texts) != len(boxes):
        errs.append(f"文字对象 {len(texts)} 个，text-box 分组 {len(boxes)} 个：应一一对应")
    sizes = set()
    for g in root.iter(S + "g"):
        if not g.get("id"):
            errs.append("分组缺少 id")
        if any(k in g.attrib for k in ("transform", "style", "fill", "stroke")):
            errs.append(f"分组 {g.get('id')} 带继承样式或变换: {g.get('id')}")
        if g.get("data-object-type") == "connector":
            for e in g.iter():
                fl = e.get("fill", "none").lower()
                if fl not in ("none",) + tuple(black):
                    errs.append(f"连线 {g.get('id')} 含非黑填充")
    for e in root.iter():
        st = e.get("stroke", "").lower()
        if st and st != "none" and st not in black:
            errs.append(f"线色不是纯黑: {e.get('id', e.tag.rsplit('}', 1)[-1])}")
        if e.tag == S + "rect" and st not in black:
            errs.append(f"矩形缺黑色描边: {e.get('id', '?')}")
    for g in boxes:
        t = g.find(S + "text")
        if len(g.findall(S + "rect")) != 1 or t is None:
            errs.append(f"text-box {g.get('id')} 应恰好一个 rect 加一个 text")
            continue
        if not t.get("font-size") or not t.get("font-family") or not t.get("fill"):
            errs.append(f"text-box {g.get('id')} 的 text 缺 font-size / font-family / fill")
        else:
            sizes.add(t.get("font-size"))
        for sp in t.findall(".//" + S + "tspan"):
            s = sp.text or ""
            fam = sp.get("font-family", "")
            exp = "Times New Roman" if s and all(32 <= ord(c) <= 126 for c in s) else "SimSun"
            if fam != exp or not all(k in sp.attrib for k in ("x", "y")):
                errs.append(f'{g.get("id")}: 片段「{s[:12]}」字体应为 {exp} 且需显式 x/y')
    if len(sizes) > 1:
        errs.append("字号不统一: " + ", ".join(sorted(sizes)))
    for p in root.iter(S + "path"):
        d = p.get("d", "")
        nums = [float(v) for v in re.findall(r"-?\d+\.?\d*", d)]
        pts = list(zip(nums[0::2], nums[1::2]))
        for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
            if abs(x0 - x1) > 1e-6 and abs(y0 - y1) > 1e-6:
                errs.append(f"连线 {p.get('id')} 不是正交线段")
                break
    return errs


# ================================================================ CLI
def build_cmd(a):
    spec = json.loads(Path(a.spec).read_text(encoding="utf-8-sig"))
    name = a.name or Path(a.spec).stem
    out_dir = Path(a.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    rm = Roadmap(spec).build()
    svg = out_dir / f"{name}.svg"
    svg.write_text(rm.emit(), encoding="utf-8")
    err, warn = rm.audit()
    cerr = check_svg(svg)
    lines = rm.report() + [f"NOTE 自动折行（建议手动分行）: {t}" for t in WRAPS]
    lines += [f"WARN {w}" for w in warn]
    if a.render:
        if err or cerr:
            lines.append("几何审计未通过，先不渲染")
        else:
            try:
                png = render(svg, a.render, a.preview, a.browser)
                perr, pinfo = rm.pixel_audit(png, a.render)
                err += perr
                lines += [f"PIXEL {i}" for i in pinfo] + [f"已渲染 {png.name}（{a.render:g}x）"]
                if a.preview:
                    lines.append(f"预览 {png.with_name(png.stem + '_preview.png').name}（{a.preview:g}x，用读图工具查看）")
            except EnvError as e:
                err.append(str(e))
    lines += [f"ERROR {e}" for e in err + cerr]
    lines.append(f"RESULT {'FAIL' if err or cerr else 'OK'}（{len(err) + len(cerr)} 项错误）→ {svg}")
    print("\n".join(lines))
    return 1 if err or cerr else 0


def main():
    ap = argparse.ArgumentParser(description="中文学术风格技术路线图生成器")
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("build", help="按 JSON 内容描述生成 SVG 并审计")
    b.add_argument("spec")
    b.add_argument("-o", "--out-dir", default=".")
    b.add_argument("--name", help="输出文件名（不含扩展名），默认同 spec")
    b.add_argument("--render", type=float, metavar="SCALE", help="审计通过后按此倍数渲染 PNG 并做像素审计")
    b.add_argument("--preview", type=float, default=0.0, metavar="SCALE", help="同时输出 _preview.png 的倍数")
    b.add_argument("--browser", help="Chrome/Chromium 可执行文件")
    c = sub.add_parser("check", help="对任意 SVG 做结构检查")
    c.add_argument("svg")
    r = sub.add_parser("render", help="只渲染")
    r.add_argument("svg")
    r.add_argument("--scale", type=float, default=3.0)
    r.add_argument("--preview", type=float, default=0.0)
    r.add_argument("--browser")
    a = ap.parse_args()
    try:
        if a.cmd == "build":
            return build_cmd(a)
        if a.cmd == "check":
            errs = check_svg(a.svg)
            print("\n".join(errs) if errs else f"结构检查通过 → {a.svg}")
            return 1 if errs else 0
        out = render(a.svg, a.scale, a.preview, a.browser)
        print(f"已渲染 {out}（{a.scale:g}x）")
        return 0
    except (SpecError, EnvError, json.JSONDecodeError, OSError) as e:
        print(f"ERROR {e}")
        return 2


if __name__ == "__main__":
    sys.exit(main())
