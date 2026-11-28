#!/usr/bin/env python3
"""blockfig v0.5 — spec → paper-style neural-network block diagram (SVG + PNG) with constraint audits.

Skill home: ~/.dsh/skills/nn-block-svg (SKILL.md for the workflow, references/ for the spec language and rules).

Rules implemented (from refs/constraints.md, 27 published figures):
  C1  one block width per column (max over the column's blocks)          C4  two gap classes: stub / arrow
  C5  gaps are enlarged to hold annotations or residual taps             C7  three stroke weights (border/arrow/node)
  C8  filled triangular heads, Lh = 3.5 s, tip touches the edge          C9  k parallel lines attach symmetrically
  C11 residual bypass offset d = 0.6 h1, one value per figure, rounded   C12 taps only on head-free shafts, ≥ 1.5 Lh from a head
  C13 segments carrying a tap or shorter than 1.6 Lh + s get no head    C14 no line ends within 1.5 Lh of a foreign head
  C16 N× label outside the container on the lane-free side              C17 container padding p = 0.6 h1 (lane side d + p)
  C19-22 ⊕ = circle D = 1.0 h1, stroke 0.75 s, cross fills the circle   C23-27 annotation: 0.78 t, #808080, in the gap beside
      the arrow on the side opposite the lane, never touching anything      C30 ≤ 5 fills + gray, black text, white background
  C31-35 merges: centred joins, one arrow per bus, one role per edge, no isolated block, no bus overhang
  C36 containers painted first   C37 unknown key → audit error   C38 independent lanes ≥ lane_sep apart (buses included)
  C39 one restrained corner radius (0.2 h1) for every box   C40 a gap must have room for its lanes — never squeeze
  C41 a dims label that could never be drawn (no trunk enters the block) is an error, never dropped silently
Side exit ("exit": "side") and right-side output bus ("side": "right") keep one edge per role: inputs left, outputs right.
Usage: python blockfig.py spec.json [--out DIR] [--print-width-cm X] [--font PATH[:INDEX]] [--scale 2] [--no-png]
"""
from __future__ import annotations

import json
import math
import os
import shutil
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path as FsPath

from PIL import ImageFont

_FONT_CANDIDATES = [   # (path, ttc index of the "SC" face); first existing wins; override with --font PATH[:INDEX]
    ("/usr/share/fonts/google-noto-sans-cjk-vf-fonts/NotoSansCJK-VF.ttc", 2),           # Fedora
    ("/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc", 2),                      # Debian/Ubuntu noto-cjk
    ("/usr/share/fonts/noto-cjk/NotoSansCJK-Regular.ttc", 2),                           # Arch
    ("/usr/share/fonts/google-noto-cjk/NotoSansCJK-Regular.ttc", 2),
    ("/System/Library/Fonts/PingFang.ttc", 3),                                           # macOS (upright Regular)
]
FONT_PATH = None; FONT_INDEX = 0
_fonts: dict[int, ImageFont.FreeTypeFont] = {}


def resolve_font(spec: str | None = None):
    """Pick the CJK font used for both measurement (PIL) and rendering (SVG font-family)."""
    global FONT_PATH, FONT_INDEX, FONT_FAMILY
    cands = []
    if spec:
        path, _, idx = spec.partition(":"); cands.append((path, int(idx) if idx else 0))
    for path, idx in _FONT_CANDIDATES:
        if FsPath(path).exists():
            cands.append((path, idx)); break
    if not cands:
        sys.exit("ERROR no CJK font found; install Noto Sans CJK or pass --font /path/to/font.ttc:INDEX")
    FONT_PATH, FONT_INDEX = cands[0]
    try:
        name = ImageFont.truetype(FONT_PATH, 20, index=FONT_INDEX).getname()[0]
    except Exception:
        name = "Noto Sans CJK SC"
    FONT_FAMILY = name if "CJK" not in name else "Noto Sans CJK SC"


def font(size: int):
    if FONT_PATH is None:
        resolve_font()
    if size not in _fonts:
        _fonts[size] = ImageFont.truetype(FONT_PATH, size, index=FONT_INDEX)
    return _fonts[size]


def tw(s: str, size: int) -> float:
    return font(size).getlength(s)


def metrics(size: int):
    f = font(size); asc, desc = f.getmetrics(); bb = f.getbbox("H")
    return asc, desc, bb[3] - bb[1]


def esc(s: str) -> str:
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


@dataclass
class Rect:
    x: float; y: float; w: float; h: float; r: float; fill: str; stroke: str = "#111"; sw: float = 1.8; kind: str = "block"
@dataclass
class Text:
    x: float; y: float; s: str; size: int; anchor: str = "middle"; fill: str = "#111"; weight: str = "normal"; group: str = ""
@dataclass
class Circle:
    cx: float; cy: float; r: float; stroke: float
@dataclass
class Poly:
    pts: list; r: float = 0.0; arrow: bool = False; sw: float = 1.8; color: str = "#111"; role: str = ""; group: str = ""
    @property
    def tip(self): return self.pts[-1] if self.arrow else None
@dataclass
class Box:
    key: str; x: float; y: float; w: float; h: float
    @property
    def cx(self): return self.x + self.w / 2
    @property
    def cy(self): return self.y + self.h / 2
    @property
    def top(self): return self.y
    @property
    def bottom(self): return self.y + self.h
    @property
    def right(self): return self.x + self.w


class Params:
    A_RATIO = 0.83
    def __init__(self, font_px=18, print_cm=None, canvas_w=None):
        self.t_font = font_px; self.a_font = max(10, round(font_px * self.A_RATIO))
        self.asc, self.desc, self.cap = metrics(font_px)
        _, _, self.acap = metrics(self.a_font)
        self.line_h = round(1.45 * self.cap); self.py = max(round(0.30 * self.cap), math.ceil(0.25 * font_px) + 1)
        self.h1 = self.line_h + 2 * self.py
        self.s = min(2.0, max(1.0, 0.08 * self.h1)); self.border = round(1.15 * self.s, 2); self.node = round(0.75 * self.s, 2)
        self.Lh = max(3.5 * self.s, 0.3 * self.h1); self.Wh = self.Lh
        self.stub = round(0.30 * self.h1); self.gap = max(round(0.75 * self.h1), 1.6 * self.Lh + self.s)
        self.c = max(0.4 * self.acap, 2 * self.s)
        self.gap_annot = math.ceil(1.04 * self.a_font + self.Lh + 3 * self.c)
        self.gap_tap = math.ceil(2.5 * self.Lh + 0.35 * self.h1 + 6)
        self.d = max(0.6 * self.h1, 3 * self.s)
        # FIG-22: one restrained corner radius for every block, token, container and elbow — never a function of width
        self.rc = max(4, round(0.2 * self.h1))
        # FIG-21: independent lanes that share a gap and overlap along their run keep at least this far apart
        self.lane_sep = max(12, round(0.42 * self.h1))
        self.p = 0.6 * self.h1
        self.plus_D = self.h1; self.plus_cross = 0.90 * (self.plus_D - 2 * self.node)
        self.canvas_w = canvas_w; self.print_cm = print_cm
        self.min_w = 3 * self.h1; self.pad_text = 1.8 * self.cap


class Fig:
    def __init__(self, spec: dict):
        self.spec = spec; c = spec.get("canvas", {})
        self.P = Params(c.get("font", 18), c.get("print_width_cm"), c.get("width"))
        self.styles = spec.get("styles", {}); self.default_style = spec.get("default_style", "#F3F3F4")
        self.prims: list = []; self.boxes: dict[str, Box] = {}
        self.taps: list = []           # tap points (for C14)
        self.lane_offsets: list = []; self.gaps_by_class: dict = {}
        self.lanes: list = []        # (x, y0, y1, tag) every vertical lane, claimed at layout time (FIG-21)
        self.hlanes: list = []       # (y, x0, x1, tag) every lane along the top of the figure (FIG-24)
        self.col_bounds = {}; self.W = 0; self.H = 0

    # ---------------------------------------------------------------- primitives
    def text(self, x, y, s, size=None, anchor="middle", fill="#111", weight="normal", group=""):
        self.prims.append(Text(x, y, s, size or self.P.t_font, anchor, fill, weight, group))

    def block_text(self, box: Box, lines):
        P = self.P
        ink_h = 1.04 * P.t_font
        total = (len(lines) - 1) * P.line_h + ink_h
        first_baseline = box.y + (box.h - total) / 2 + 0.82 * P.t_font
        for i, line in enumerate(lines):
            self.text(box.cx, first_baseline + i * P.line_h, line, group=box.key)

    def path(self, pts, arrow=True, role="", r=None, sw=None, group=""):
        self.prims.append(Poly([tuple(p) for p in pts], self.P.rc if r is None else r, arrow, sw or self.P.s, "#111", role, group))

    def claim_lanes(self, xs, y0, y1, lo, hi, tag, lo_clear=None, hi_clear=None):
        """FIG-21: a link's lanes are claimed as one group inside the gap [lo, hi] they run in. Independent lanes that
        overlap along their run keep ≥ P.lane_sep apart and every lane keeps that distance from the gap's edges
        (half of it from the canvas edge); a group that does not fit is an audit error (C40), never a silent squeeze."""
        sep = self.P.lane_sep; lo_clear = sep if lo_clear is None else lo_clear; hi_clear = sep if hi_clear is None else hi_clear
        def fits(dx):
            for x in xs:
                x += dx
                if x < lo + lo_clear - 0.5 or x > hi - hi_clear + 0.5:
                    return False
                if any(t_ != tag and abs(x - lx) < sep - 0.5 and min(y1, ly1) - max(y0, ly0) > 1 for lx, ly0, ly1, t_ in self.lanes):
                    return False
            return True
        for k in range(0, 16):
            for dx in ((0,) if k == 0 else (k * sep, -k * sep)):
                if fits(dx):
                    self.lanes += [(x + dx, y0, y1, tag) for x in xs]
                    return [x + dx for x in xs]
        self._problems = getattr(self, "_problems", []) + [
            f"ERROR C40 the lanes of '{tag}' do not fit in the gap [{lo:.0f}, {hi:.0f}]: widen gap_after / col_gap"]
        self.lanes += [(x, y0, y1, tag) for x in xs]
        return list(xs)

    def claim_top(self, y, x0, x1, tag):
        """FIG-24: a link's lane along the top of the figure is claimed like a vertical lane. Two independent top
        lanes that overlap in x never run side by side: the later one steps up by whole lane_sep units."""
        sep = self.P.lane_sep
        while any(t_ != tag and abs(y - ly) < sep - 0.5 and min(x1, lx1) - max(x0, lx0) > 1 for ly, lx0, lx1, t_ in self.hlanes):
            y -= sep
        self.hlanes.append((y, x0, x1, tag))
        return y

    # ---------------------------------------------------------------- layout (y negative = up)
    def block_w(self, lines_list):
        P = self.P
        return max([max(tw(l, P.t_font) for l in lines) + P.pad_text for lines in lines_list] + [P.min_w])

    def column_width(self, items):
        def collect(its):
            out = []
            for it in its:
                if it["type"] in ("box", "text"): out.append(it["lines"])
                elif it["type"] == "container": out += collect(it["items"])
            return out
        return math.ceil(self.block_w(collect(items)))

    def place(self, items, cx, W, y_cursor, lane_side, prefix=""):
        """Place items bottom→top starting at y_cursor; returns y of the topmost element."""
        P = self.P
        prev = None
        for i, it in enumerate(items):
            key = prefix + it.get("key", str(i))
            kind = it["type"]
            # decide the gap between prev and this item
            if prev is None:
                gap = 0
            else:
                gap = P.gap
                if kind == "container":
                    first = next((b for b in it["items"] if b["type"] in ("box", "container")), None)
                    inner_tap = first is not None and any(r.get("into", "").startswith(key + ".") and r["below"] in ("", ) or False for r in self.spec.get("residuals", []))
                    # a residual that taps the trunk entering the container's first block is declared with below=<prev key outside>
                    first_key = key + "." + first.get("key", "0") if first else "\0"
                    gap = P.stub
                if kind == "box" and it.get("dims"):
                    gap = max(gap, P.gap_annot)
                if prev is not None and any(r["into"] == key for r in self.spec.get("residuals", [])):
                    gap = max(gap, P.gap_tap)
                if it.get("connect") in ("stub", "close"):
                    gap = P.stub
                self.gaps_by_class.setdefault("arrow" if gap >= P.gap else "stub", []).append(gap)
            if kind == "box":
                h = len(it["lines"]) * P.line_h + 2 * P.py
                if it.get("connect") == "close":
                    prev_key_before = prev_key if prev is not None else None
                    connect_mode = "none"
                else:
                    connect_mode = it.get("connect", True)
                top = y_cursor - gap - h
                b = Box(key, cx - W / 2, top, W, h); self.boxes[key] = b
                self.prims.append(Rect(b.x, b.y, W, h, P.rc, self.styles.get(it.get("style"), self.default_style), sw=P.border))
                self.block_text(b, it["lines"])
                if prev is not None and connect_mode != "none":
                    self.trunk(prev.top, b.bottom, cx, gap, it.get("connect") == "stub", it.get("dims"), lane_side, key)
                y_cursor = top
            elif kind == "plus":
                D = P.plus_D; r = D / 2
                cy = y_cursor - gap - r
                b = Box(key, cx - r, cy - r, D, D); self.boxes[key] = b
                self.prims.append(Circle(cx, cy, r, P.node))
                half = P.plus_cross / 2
                self.path([(cx - half, cy), (cx + half, cy)], arrow=False, role="cross", r=0, sw=P.node)
                self.path([(cx, cy - half), (cx, cy + half)], arrow=False, role="cross", r=0, sw=P.node)
                if prev is not None:
                    self.trunk(prev.top, b.bottom, cx, gap, False, None, lane_side, key)
                side = it.get("side", "left")
                label = it.get("left") or it.get("right")
                if label:
                    lw = tw(label, P.t_font); gapl = max(0.8 * P.h1, 6)
                    if side == "left":
                        xe = cx - r - 1; xs = xe - gapl
                        self.path([(xs, cy), (xe, cy)], arrow=True, role="side", r=0)
                        self.text(xs - 0.5 * P.cap, cy + P.cap / 2, label, anchor="end")
                    else:
                        xe = cx + r + 1; xs = xe + gapl
                        self.path([(xs, cy), (xe, cy)], arrow=True, role="side", r=0)
                        self.text(xs + 0.5 * P.cap, cy + P.cap / 2, label, anchor="start")
                y_cursor = cy - r
            elif kind == "container":
                pad_lane = P.d + P.p; pad_free = P.p
                first_inner = next((b for b in it["items"] if b["type"] in ("box", "container")), None)
                first_key0 = key + "." + first_inner.get("key", "0") if first_inner else None
                tapped_first = any(r.get("into") == first_key0 for r in self.spec.get("residuals", []))
                pad_bottom = max(P.p, 2.5 * P.Lh + 0.35 * P.h1 + 4) if tapped_first else P.p
                y_inner = y_cursor - gap - pad_bottom
                idx = len(self.prims)
                y_top = self.place(it["items"], cx, W, y_inner, lane_side, prefix=key + ".")
                top = y_top - P.p; bottom = y_cursor - gap
                x0 = cx - W / 2 - (pad_lane if lane_side == "left" else pad_free)
                x1 = cx + W / 2 + (pad_lane if lane_side == "right" else pad_free)
                b = Box(key, x0, top, x1 - x0, bottom - top); self.boxes[key] = b
                self.box_kind = getattr(self, "box_kind", {}); self.box_kind[key] = "container"
                self.prims.insert(idx, Rect(x0, top, x1 - x0, bottom - top, P.rc, self.styles.get("container", "#F3F3F4"), "#111", P.border, "container"))
                lbl = it.get("label", "")
                if lbl:
                    if lane_side == "left":
                        self.text(x0 - 0.8 * P.h1, (top + bottom) / 2 + P.cap / 2, lbl, anchor="end")
                    else:
                        self.text(x1 + 0.8 * P.h1, (top + bottom) / 2 + P.cap / 2, lbl, anchor="start")
                if prev is not None and it.get("connect", True) != "none":
                    # shaft through the container border to the first inner block
                    first = self.boxes.get(prefix + it.get("key", str(i)) + "." + it["items"][0].get("key", "0")) if it["items"] else None
                    first_key = key + "." + it["items"][0].get("key", "0") if it["items"] else key
                    self.trunk(prev.top, first.bottom if first else bottom + P.p, cx, gap, False, None, lane_side, first_key)
                y_cursor = top
            elif kind == "text":
                lines = it["lines"]; m = 0.35 * P.h1
                h = (len(lines) - 1) * P.line_h + 1.04 * P.t_font + 2 * m
                top = y_cursor - gap - h
                b = Box(key, cx - W / 2, top, W, h); self.boxes[key] = b
                base0 = top + m + 0.82 * P.t_font
                for j, line in enumerate(lines):
                    self.text(cx, base0 + j * P.line_h, line, weight="bold" if it.get("bold") else "normal", group=key)
                if prev is not None:
                    self.trunk(prev.top, b.bottom, cx, gap, False, None, lane_side, key)
                y_cursor = top
            prev = self.boxes[key]; prev_key = key
        return y_cursor

    def trunk(self, y_from, y_to, cx, gap, no_arrow, dims, lane_side, key, cross_border=()):
        """Vertical shaft from y_from (lower) up to y_to (the target's bottom edge); head unless no_arrow or tapped."""
        P = self.P
        tapped = any(r["into"] == key for r in self.spec.get("residuals", []))
        head = not no_arrow
        self.path([(cx, y_from), (cx, y_to)], arrow=head, role="trunk")
        if tapped:
            head_base = y_to + P.Lh
            low = y_from - 0.35 * P.h1
            y_tap = min(head_base + 1.5 * P.Lh + 2, low)
            self.taps.append((cx, y_tap))
            self._pending_tap = getattr(self, "_pending_tap", {}); self._pending_tap[key] = y_tap
        if dims:
            free0 = y_to + P.Lh + P.c; free1 = y_from - P.c
            ymid = (free0 + free1) / 2
            if lane_side == "left":
                self.text(cx + 0.5 * P.acap + 1, ymid + P.acap / 2, dims, P.a_font, anchor="start", fill="#808080")
            else:
                self.text(cx - 0.5 * P.acap - 1, ymid + P.acap / 2, dims, P.a_font, anchor="end", fill="#808080")

    def _box(self, key: str, what: str):
        """C37: a reference to an unknown key is an audit error, not a crash."""
        b = self.boxes.get(key)
        if b is None:
            self._problems = getattr(self, "_problems", []) + [f"ERROR C37 {what} references unknown block key '{key}'"]
            return Box(key, 0, 0, 0, 0)
        return b

    def residuals(self):
        P = self.P
        if os.environ.get("BLOCKFIG_DEBUG"):
            print("DEBUG taps:", sorted(getattr(self, "_pending_tap", {}).keys()), "wanted:", [r["into"] for r in self.spec.get("residuals", [])])
        for r in self.spec.get("residuals", []):
            tapped, enter = self._box(r["into"], "residual"), self._box(r.get("enter", r["into"]), "residual")
            y_tap = getattr(self, "_pending_tap", {}).get(r["into"])
            if y_tap is None:
                problems = getattr(self, "_problems", []); problems.append(f"ERROR C12 residual into {r['into']} has no head-free shaft to tap"); self._problems = problems
                continue
            side = r.get("side", -1)
            x_lane = (tapped.x - P.d) if side < 0 else (tapped.right + P.d)
            self.lane_offsets.append(P.d)
            y_enter = enter.cy
            xe = enter.x if side < 0 else enter.right
            self.path([(tapped.cx, y_tap), (x_lane, y_tap), (x_lane, y_enter), (xe, y_enter)], arrow=True, role="residual")

    def links(self):
        P = self.P
        spec_links = self.spec.get("links", [])
        for l in spec_links:                 # buses claim their gap first; link lanes are placed around them
            if isinstance(l.get("from"), list):
                self.merge(l)
        for l in spec_links:
            if isinstance(l.get("from"), list):
                continue
            a = self._box(l["from"], "link")
            targets = l["to"] if isinstance(l["to"], list) else [l["to"]]
            b = self._box(targets[0], "link")
            labels = l.get("labels", [])
            n = max(len(targets), len(labels), 2 if l.get("kind") == "kv" else 1)
            tag = f"link:{l['from']}->{'+'.join(targets)}"
            xa0, xa1 = self.col_bounds[l["from"].split(".")[0]]; xb0, xb1 = self.col_bounds[targets[0].split(".")[0]]
            right = xb0 > xa1; sgn = 1 if right else -1
            gap_c = ((xa1 + xb0) / 2) if right else ((xb1 + xa0) / 2)
            # a link that skips over intervening columns runs along the gap just before the target column
            # and crosses above every column in between (Transformer-style), never through them
            skipped = [cid for cid, cb in self.col_bounds.items() if cb[0] > xa1 + 1 and cb[1] < xb0 - 1]
            if skipped:
                gap_c = xb0 - max(18, 0.6 * P.h1)
            merge_srcs = {k for l_ in spec_links if isinstance(l_.get("from"), list)
                          and all(k.split(".")[0] == l_["to"].split(".")[0] for k in l_["from"]) for k in l_["from"]}
            tops = [a.top, b.top] + [min(bx.top for k, bx in self.boxes.items() if k.split(".")[0] == cid and bx.w) for cid in skipped]
            y_bus = min(tops) - (0.75 * P.h1 + P.Lh + P.s + 2)
            lane_dx = max(3 * P.s, 10)
            attach_dx = (0.95 * P.h1) if labels else max(P.Lh + 2, 2 * P.Lh)
            attach_dx = min(attach_dx, max(6.0, (b.h / 2 - 0.35 * P.h1) / max(1.0, (n - 1) / 2)))
            # the gap the lanes run in: before the target column (adjacent link) or just before it after a crossing
            lo_clear = hi_clear = None
            if right:
                lo = max([cb[1] for cb in self.col_bounds.values() if cb[1] < xb0 - 1] or [0]); hi = xb0   # 0 = canvas edge
                lo_clear = None if lo else 0.5 * P.lane_sep
            else:
                lo = xb1; hi = min([cb[0] for cb in self.col_bounds.values() if cb[0] > xa0 + 1] or [self.W])
                hi_clear = None if hi < self.W else 0.5 * P.lane_sep
            if l.get("exit") == "side" and len(targets) == 1 and right and b.key not in merge_srcs:
                # FIG-20: a block may leave straight from its free side edge instead of adding a top lane
                x_lane = self.claim_lanes([xa1 + max(18, 0.6 * P.h1)], min(a.cy, b.cy), max(a.cy, b.cy), lo, hi, tag)[0]
                self.path([(a.right, a.cy), (x_lane, a.cy), (x_lane, b.cy), (b.x, b.cy)], arrow=True, role="link", group=tag)
                continue
            y_lo, y_hi = y_bus, max(self._box(t, "link").cy for t in targets)
            if len(targets) == 1 and b.key in merge_srcs:
                y_hi = max(y_hi, b.bottom + 0.75 * P.h1)
            # FIG-21: a link's fan-out lanes are one group; independent lanes in the same gap keep ≥ lane_sep apart
            xs = self.claim_lanes([gap_c + (k - (n - 1) / 2) * lane_dx * sgn for k in range(n)], y_lo, y_hi, lo, hi, tag,
                                  lo_clear, hi_clear)
            # FIG-24: the lane along the top claims its height too (x extent: from the source block to the farthest lane)
            side = (self.col_bounds[a.key.split(".")[0]][1] + 0.6 * P.h1) if right else (self.col_bounds[a.key.split(".")[0]][0] - 0.6 * P.h1)
            x_from = min(a.cx + (a.w / n if n > 1 else 0), side) if right else max(a.cx - (a.w / n if n > 1 else 0), side)
            y_bus = self.claim_top(y_bus, x_from, max(xs) if right else min(xs), tag)
            self.y_bus_min = min(getattr(self, "y_bus_min", 0), y_bus)
            for k in range(n):
                off = (k - (n - 1) / 2)
                x_leave = a.cx + off * (a.w / n) if n > 1 else a.cx
                x_lane = xs[k]
                tk = self._box(targets[k], "link") if k < len(targets) else b
                y_enter = tk.cy if len(targets) > 1 else b.cy - off * attach_dx
                xe = tk.x if right else tk.right
                y_leave = a.top - 0.35 * P.h1
                blocked_above = any(isinstance(r, Rect) and r.kind == "block" and r.x <= a.cx <= r.x + r.w
                                    and -1.0 <= a.top - (r.y + r.h) <= P.gap_annot + 2 for r in self.prims)
                if len(targets) == 1 and tk.key in merge_srcs:
                    # the target's left edge is reserved for its own merge bus: enter from the bottom edge if the
                    # target sits at the column bottom, otherwise come around the far (right) side
                    xb0t, xb1t = self.col_bounds[tk.key.split(".")[0]]
                    col_bottom = max(bx.bottom for k, bx in self.boxes.items() if k.split(".")[0] == tk.key.split(".")[0])
                    if abs(tk.bottom - col_bottom) < 1.0:
                        y_below = tk.bottom + 0.75 * P.h1
                        self.path([(x_leave, y_leave), (x_leave, y_bus), (x_lane, y_bus), (x_lane, y_below), (tk.cx, y_below), (tk.cx, tk.bottom)], arrow=True, role="link", group=tag)
                    else:
                        x_right = xb1t + 0.6 * P.h1
                        self.path([(x_leave, y_leave), (x_leave, y_bus), (x_right, y_bus), (x_right, tk.cy), (tk.right, tk.cy)], arrow=True, role="link", group=tag)
                elif blocked_above:
                    # the side vertical the link leaves along is a lane in its own right and is claimed (FIG-21)
                    if right:
                        lo2, hi2 = xa1, min([cb[0] for cb in self.col_bounds.values() if cb[0] > xa1 + 1] or [self.W])
                        x_side = self.claim_lanes([xa1 + 0.6 * P.h1], min(a.cy, y_bus), max(a.cy, y_bus), lo2, hi2, tag,
                                                  None, None if hi2 < self.W else 0.5 * P.lane_sep)[0]
                    else:
                        lo2, hi2 = max([cb[1] for cb in self.col_bounds.values() if cb[1] < xa0 - 1] or [0]), xa0
                        x_side = self.claim_lanes([xa0 - 0.6 * P.h1], min(a.cy, y_bus), max(a.cy, y_bus), lo2, hi2, tag,
                                                  P.lane_sep if lo2 else 0.5 * P.lane_sep)[0]
                    self.path([(a.right if right else a.x, a.cy), (x_side, a.cy), (x_side, y_bus), (x_lane, y_bus), (x_lane, y_enter), (xe, y_enter)], arrow=True, role="link", group=tag)
                else:
                    self.path([(x_leave, y_leave), (x_leave, y_bus), (x_lane, y_bus), (x_lane, y_enter), (xe, y_enter)], arrow=True, role="link", group=tag)
                    self.path([(x_leave, a.top), (x_leave, y_leave)], arrow=False, role="link-stub", group=tag)
                if labels:
                    # connection name above the entering segment, black, label size (C24)
                    self.text(xe - sgn * 0.5 * P.cap, y_enter - 0.45 * P.cap, labels[k], P.a_font + 1, anchor="end" if right else "start", fill="#111")

    def merge(self, l):
        """Fan-in as a bus: every source joins a vertical bus with an arrowed horizontal segment; the bus carries
        exactly one arrow into the target. A left-side bus sits in the gap before the target column; a right-side
        output bus ("side": "right") sits inside the source column's bound, where layout() reserved room, so the
        next gap stays free for link lanes (FIG-20: inputs enter left, outputs leave right, never one shared edge).
        Sources leave from their mid-height; only a source whose left edge also receives a foreign arrow
        (it is the target of a cross-column link) leaves offset, to keep C14 clearances."""
        P = self.P
        srcs = [self._box(k, "merge") for k in l["from"]]; b = self._box(l["to"], "merge")
        xb0, xb1 = self.col_bounds.get(l["to"].split(".")[0], (0, 0))
        side = l.get("side", "left")
        sgn = 1 if side == "right" else -1
        tag = "merge:" + ",".join(l["from"]) + "->" + l["to"]
        same_col = all(k.split(".")[0] == l["to"].split(".")[0] for k in l["from"])
        link_targets = {l_["to"] for l_ in self.spec.get("links", []) if not isinstance(l_.get("from"), list)
                        and not isinstance(l_.get("to"), list)}
        dy = min(0.45 * P.h1, 1.5 * P.Lh + 3)
        ys = [s_.cy + (dy if (same_col and s_.key in link_targets and sgn < 0) else 0) for s_ in srcs]
        y_in = b.cy
        ys.append(y_in)
        if side == "right":
            x_bus = xb1 - 12          # inside the reserved strip: max(18, 0.6 h1) from the content, 12 from the bound
            self.lanes.append((x_bus, min(ys), max(ys), tag))
        else:
            lo = max([cb[1] for cb in self.col_bounds.values() if cb[1] < xb0 - 1] or [0])   # 0 = canvas edge
            x_bus = self.claim_lanes([xb0 - max(18, 0.6 * P.h1)], min(ys), max(ys), lo, xb0, tag,
                                     lo_clear=(P.lane_sep if lo else 0.5 * P.lane_sep))[0]
        for s_, y_leave in zip(srcs, ys):
            x_leave = (s_.x if sgn < 0 else s_.right) if same_col else s_.right
            self.path([(x_leave, y_leave), (x_bus, y_leave)], arrow=True, role="merge-in", r=0, group=tag)
        self.path([(x_bus, min(ys)), (x_bus, max(ys))], arrow=False, role="link", r=0, group=tag)
        self.path([(x_bus, y_in), (b.x if sgn < 0 else b.right, y_in)], arrow=True, role="link", r=0, group=tag)
        if l.get("labels"):
            self.text(b.x - 0.5 * P.cap, y_in - 0.6 * P.cap, l["labels"][0], P.a_font + 1, anchor="end", fill="#111")

    # ---------------------------------------------------------------- finalize + audits
    def shift(self, dy):
        for p in self.prims:
            if isinstance(p, (Rect,)): p.y += dy
            elif isinstance(p, Text): p.y += dy
            elif isinstance(p, Circle): p.cy += dy
            elif isinstance(p, Poly): p.pts = [(x, y + dy) for x, y in p.pts]
        for b in self.boxes.values(): b.y += dy

    def layout(self):
        cols = self.spec["columns"]; P = self.P
        widths = [self.column_width(c["items"]) for c in cols]
        col_gap = self.spec.get("canvas", {}).get("col_gap", 110)
        for c in cols:  # containers widen the column on their lane side
            if any(it["type"] == "container" for it in c["items"]):
                widths[cols.index(c)] += 0  # container padding is added around the block column, handled below
        def has_container(items): return any(it["type"] == "container" for it in items)
        def label_w(items):
            ws = [tw(it.get("label", ""), P.t_font) for it in items if it["type"] == "container"]
            return (max(ws) + 0.8 * P.h1 + 0.5 * P.cap) if ws else 0
        def drawn_dims(items):
            """FIG-23: a box's dims label the trunk entering it, so only a box that has a trunk (not the first item of
            its column / container, not connect none/close) reserves width — an undrawn label reserved 157 px once."""
            ws = [tw(it["dims"], P.a_font) for it in items[1:] if it["type"] == "box" and it.get("dims")
                  and it.get("connect", True) not in ("none", "close")]
            for it in items:
                if it["type"] == "container": ws += drawn_dims(it["items"])
            return ws
        def annot_w(items):
            ws = drawn_dims(items)
            return (max(ws) + 0.5 * P.acap + 2 * P.s) if ws else 0
        extra = P.d + P.p
        margins = 2 * 34
        totals = []
        for c in cols:
            lane = c.get("lane", "left"); hc = has_container(c["items"])
            if hc:
                free = max(annot_w(c["items"]), P.p)   # the container's own padding lives on its lane-free side too
                left = (extra + label_w(c["items"])) if lane == "left" else free
                right = (extra + label_w(c["items"])) if lane == "right" else free
            else:   # annotations sit on the lane-free side (default lane = left → right)
                left = annot_w(c["items"]) if lane == "right" else 0
                right = annot_w(c["items"]) if lane == "left" else 0
            if any(isinstance(l_.get("from"), list) and l_.get("side") == "right" and l_["to"].split(".")[0] == c["id"]
                   for l_ in self.spec.get("links", [])):
                right += max(18, 0.6 * P.h1) + 12   # room for a right-side output bus (inside the column bound)
            totals.append((left, right))
        gaps = [cols[i].get("gap_after", col_gap) for i in range(len(cols))]   # per-column gap override
        total = margins + sum(w for w in widths) + sum(l + r for l, r in totals) + sum(gaps[:-1])
        self.W = max(total, P.canvas_w or 0)   # the canvas hugs the content unless canvas.width is given
        x = 34; xs = []
        for c, w, (left_extra, right_extra), gap_after in zip(cols, widths, totals, gaps):
            cx = x + left_extra + w / 2
            xs.append((cx, w)); self.col_bounds[c["id"]] = (x, x + left_extra + w + right_extra)
            x += left_extra + w + right_extra + gap_after
        if os.environ.get("BLOCKFIG_DEBUG"):
            print("DEBUG widths:", widths, "extras:", totals, "bounds:", self.col_bounds, "W:", self.W, "col_gap:", col_gap)
        y_top_all = 0
        for c, (cx, w) in zip(cols, xs):
            y_top_all = min(y_top_all, self.place(c["items"], cx, w, 0, c.get("lane", "left"), prefix=c["id"] + "."))
        self.residuals(); self.links()
        min_y = min([p.y for p in self.prims if isinstance(p, Rect)] + [p.cy - p.r for p in self.prims if isinstance(p, Circle)]
                    + [min(y for _, y in p.pts) for p in self.prims if isinstance(p, Poly)] + [p.y - P.asc for p in self.prims if isinstance(p, Text)]
                    + [getattr(self, "y_bus_min", 0)])
        top_margin = 62 + 0.75 * P.h1
        self.shift(top_margin - min_y)
        max_y = max([p.y + p.h for p in self.prims if isinstance(p, Rect)] + [p.y for p in self.prims if isinstance(p, Text)]
                    + [max(y for _, y in p.pts) for p in self.prims if isinstance(p, Poly)])
        for c, (cx, w) in zip(cols, xs):
            self.text(cx, 40, c["title"], P.t_font + 3, weight="bold")
        self.H = int(max_y + 0.75 * P.h1)
        if os.environ.get("BLOCKFIG_DEBUG"):
            print("DEBUG H:", self.H, "max_y:", max_y, "lowest box bottom:", max(b.bottom for b in self.boxes.values()))

    def text_bbox(self, t: Text):
        """Ink box: CJK/Latin glyphs occupy ~0.82·size above and ~0.22·size below the baseline."""
        w = tw(t.s, t.size)
        x0 = t.x - w / 2 if t.anchor == "middle" else (t.x if t.anchor == "start" else t.x - w)
        return (x0, t.y - 0.82 * t.size, x0 + w, t.y + 0.22 * t.size)

    def path_points(self, p: Poly, step=3.0):
        pts = []
        for (x0, y0), (x1, y1) in zip(p.pts, p.pts[1:]):
            L = math.hypot(x1 - x0, y1 - y0); n = max(1, int(L / step))
            for i in range(n + 1):
                pts.append((x0 + (x1 - x0) * i / n, y0 + (y1 - y0) * i / n))
        return pts

    def check(self):
        P = self.P; problems = list(getattr(self, "_problems", []))
        rects = [r for r in self.prims if isinstance(r, Rect)]; texts = [t for t in self.prims if isinstance(t, Text)]
        paths = [p for p in self.prims if isinstance(p, Poly)]; circles = [c for c in self.prims if isinstance(c, Circle)]
        # C26 text clearances
        for t in texts:
            x0, y0, x1, y1 = self.text_bbox(t); m = max(0.25 * t.size, P.s)
            bx = (x0 - m, y0 - m, x1 + m, y1 + m); cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
            for r in rects:
                inside = r.x <= cx <= r.x + r.w and r.y <= cy <= r.y + r.h
                if inside and r.kind == "block":
                    m_in = 0.25 * t.size
                    if x0 < r.x + m_in or x1 > r.x + r.w - m_in or y0 < r.y + m_in or y1 > r.y + r.h - m_in:
                        problems.append(f"ERROR C27 text '{t.s}' does not fit inside its block with the required margin")
                if not inside and bx[0] < r.x + r.w and bx[2] > r.x and bx[1] < r.y + r.h and bx[3] > r.y:
                    problems.append(f"ERROR C26 text '{t.s}' overlaps rect at ({r.x:.0f},{r.y:.0f})")
            for c in circles:
                if bx[0] < c.cx + c.r and bx[2] > c.cx - c.r and bx[1] < c.cy + c.r and bx[3] > c.cy - c.r:
                    problems.append(f"ERROR C26 text '{t.s}' overlaps ⊕")
            for u in texts:
                if u is t or (t.group and u.group == t.group): continue
                ux0, uy0, ux1, uy1 = self.text_bbox(u)
                if bx[0] < ux1 and bx[2] > ux0 and bx[1] < uy1 and bx[3] > uy0:
                    problems.append(f"ERROR C26 text '{t.s}' overlaps text '{u.s}'")
            for p in paths:
                if p.role == "cross" and any(abs(x - c.cx) < c.r for c in circles for x, _ in [p.pts[0]]):
                    continue
                for (x, y) in self.path_points(p):
                    if bx[0] < x < bx[2] and bx[1] < y < bx[3]:
                        problems.append(f"ERROR C26 text '{t.s}' touched by a {p.role or 'line'}"); break
        # C15 lines must not cross block interiors (containers excluded)
        for p in paths:
            for (x, y) in self.path_points(p):
                for r in rects:
                    if r.kind == "block" and r.x + 1 < x < r.x + r.w - 1 and r.y + 1 < y < r.y + r.h - 1:
                        problems.append(f"ERROR C15 a {p.role or 'line'} crosses block interior at ({x:.0f},{y:.0f})"); break
                for c in circles:
                    if math.hypot(x - c.cx, y - c.cy) < c.r - 1 and p.role not in ("trunk", "cross") and not (p.role == "trunk"):
                        problems.append(f"ERROR C15 a {p.role or 'line'} crosses ⊕ interior"); break
        # C14 no endpoint within 1.5 Lh of a foreign head tip
        tips = [(p, p.tip) for p in paths if p.arrow]
        for p in paths:
            if p.role == "cross":
                continue
            ends = [p.pts[0]] + ([p.pts[-1]] if not p.arrow else [])
            for e in ends:
                for q, tip in tips:
                    if q is p: continue
                    if q.role == "merge-in" and math.hypot(e[0] - tip[0], e[1] - tip[1]) < 1.5:
                        continue   # the bus end where an arrowed merge join lands: intended junction (FIG-09)
                    on_q = any(abs(x - e[0]) < 1.5 and abs(y - e[1]) < 1.5 for x, y in self.path_points(q))
                    if on_q and math.hypot(e[0] - tip[0], e[1] - tip[1]) >= 1.5 * P.Lh:
                        continue   # T-junction onto the other path's shaft, clear of its head: intended
                    if math.hypot(e[0] - tip[0], e[1] - tip[1]) < 1.5 * P.Lh:
                        problems.append(f"ERROR C14 {p.role or 'line'} endpoint ({e[0]:.0f},{e[1]:.0f}) within 1.5 Lh of a foreign arrow tip at ({tip[0]:.0f},{tip[1]:.0f})")
        for i, (p, tip) in enumerate(tips):
            for q, tip2 in tips[i + 1:]:
                if math.hypot(tip[0] - tip2[0], tip[1] - tip2[1]) < 1.5 * P.Lh:
                    problems.append(f"ERROR C14 two arrow heads land within 1.5 Lh of each other at ({tip[0]:.0f},{tip[1]:.0f})")
        # C11 / C4 uniformity
        if self.lane_offsets and max(self.lane_offsets) - min(self.lane_offsets) > 0.5:
            problems.append("ERROR C11 residual offsets differ")
        for k, v in self.gaps_by_class.items():
            if v and (max(v) - min(v)) > 0.05 * max(v):
                problems.append(f"WARN C4 {k} gaps vary {min(v):.0f}–{max(v):.0f} (enlarged for taps/annotations by design)")
        problems += self.check_lessons()
        # C30 print size
        if P.print_cm:
            pt = (P.print_cm / 2.54 * 72) / self.W
            s_pt, t_pt, a_pt = P.s * pt, P.t_font * 0.72 * pt, P.a_font * 0.72 * pt
            if s_pt < 0.5: problems.append(f"ERROR C30 stroke {s_pt:.2f} pt < 0.5")
            if t_pt < 5.95: problems.append(f"ERROR C30 label cap {t_pt:.1f} pt < 6")
            if a_pt < 4.95: problems.append(f"ERROR C30 annotation cap {a_pt:.1f} pt < 5")
            problems.append(f"NOTE print {P.print_cm} cm → stroke {s_pt:.2f} pt, label cap {t_pt:.1f} pt, annotation cap {a_pt:.1f} pt")
        return problems

    def check_lessons(self):
        """C31–C38: rules distilled from review mistakes (see LESSONS.md); each one has failed on a real figure."""
        P = self.P; out = []
        paths = [p for p in self.prims if isinstance(p, Poly)]
        blocks = [r for r in self.prims if isinstance(r, Rect) and r.kind == "block"]
        link_targets = {l_["to"] for l_ in self.spec.get("links", []) if not isinstance(l_.get("from"), list)
                        and not isinstance(l_.get("to"), list)}
        merge_srcs = {k for l_ in self.spec.get("links", []) if isinstance(l_.get("from"), list) for k in l_["from"]}
        # C31 centred taps: a merge join leaves from the edge midpoint unless that edge also receives a foreign arrow
        for p in paths:
            if p.role != "merge-in":
                continue
            (x0, y0), _ = p.pts
            for b in self.boxes.values():
                if b.w and (abs(x0 - b.x) < 1.5 or abs(x0 - b.right) < 1.5) and b.y - 1.5 <= y0 <= b.bottom + 1.5:
                    if b.key not in link_targets and abs(y0 - b.cy) > 1.5:
                        out.append(f"ERROR C31 merge join for '{b.key}' leaves off-centre (dy={y0 - b.cy:+.1f})")
        # C32 arrowed joins: every merge join carries a head; the bus carries exactly one arrow
        joins = [p for p in paths if p.role == "merge-in"]
        if any(not p.arrow for p in joins):
            out.append("ERROR C32 a merge join has no arrowhead")
        if len(joins) != len(merge_srcs):
            out.append(f"ERROR C32 merge joins ({len(joins)}) != declared merge sources ({len(merge_srcs)})")
        buses = [p for p in paths if p.role == "link" and not p.arrow and len(p.pts) == 2 and abs(p.pts[0][0] - p.pts[1][0]) < 0.5]
        arrows_out = [p for p in paths if p.role == "link" and p.arrow and len(p.pts) == 2 and abs(p.pts[0][1] - p.pts[1][1]) < 0.5]
        if len(buses) != len(arrows_out):
            out.append(f"ERROR C32 buses ({len(buses)}) != bus arrows ({len(arrows_out)}): each bus carries exactly one arrow")
        # C33 one role per edge: no box edge carries both a foreign arrow tip and a merge join
        tips = [(p, p.tip) for p in paths if p.arrow]
        for b in self.boxes.values():
            if not b.w:
                continue
            edge_tips, edge_joins = set(), set()
            for p, (tx, ty) in tips:
                if abs(tx - b.x) < 1.5 and b.y <= ty <= b.bottom: edge_tips.add("L")
                if abs(tx - b.right) < 1.5 and b.y <= ty <= b.bottom: edge_tips.add("R")
            for p in joins:
                (x0, y0), _ = p.pts
                if abs(x0 - b.x) < 1.5 and b.y <= y0 <= b.bottom: edge_joins.add("L")
                if abs(x0 - b.right) < 1.5 and b.y <= y0 <= b.bottom: edge_joins.add("R")
            for e in edge_tips & edge_joins:
                out.append(f"ERROR C33 box '{b.key}' edge {e} both receives an arrow and hosts a merge join")
        # C34 no isolated block: every block (except a column's bottom input) is attached to some path
        col_bottom = {}
        for b in self.boxes.values():
            if b.w: col_bottom[b.key.split(".")[0]] = max(col_bottom.get(b.key.split(".")[0], 0), b.bottom)
        for b in self.boxes.values():
            if not b.w or getattr(self, "box_kind", {}).get(b.key) == "container":
                continue
            attached = any(min(math.hypot(x - px, y - py) for (px, py) in self.path_points(p)) < 2.5
                           for p in paths for (x, y) in [(b.x, b.cy), (b.right, b.cy), (b.cx, b.top), (b.cx, b.bottom)])
            if not attached and abs(b.bottom - col_bottom.get(b.key.split(".")[0], 0)) > 1.5:
                out.append(f"ERROR C34 block '{b.key}' is isolated: no merge or link attaches to it")
        # C35 buses do not overhang: each bus end coincides with a join tip or the bus arrow's start
        attach = [(p.pts[-1]) for p in joins] + [(p.pts[0]) for p in arrows_out]
        for p in buses:
            for e in (p.pts[0], p.pts[-1]):
                if all(math.hypot(e[0] - a[0], e[1] - a[1]) > 1.5 for a in attach):
                    out.append("ERROR C35 a bus overhangs past its attachment points")
        # C36 containers are painted before the blocks they contain
        for i, r in enumerate([q for q in self.prims if isinstance(q, Rect) and q.kind == "container"]):
            idx = self.prims.index(r)
            for q in blocks:
                if q.x > r.x and q.x + q.w < r.x + r.w and q.y > r.y and q.y + q.h < r.y + r.h and self.prims.index(q) < idx:
                    out.append("ERROR C36 a container is painted after a block it contains (hides it)")
        # C38 (FIG-13, FIG-21) lanes: parallel straight runs of *different* links / buses / residuals that overlap
        #   along their run keep ≥ P.lane_sep apart; a link's own fan-out lanes are one group and may sit closer.
        #   Buses count too: a link lane running 4 px beside a merge bus once read as one thick line.
        runs = []
        for p in paths:
            for (x0, y0), (x1, y1) in zip(p.pts, p.pts[1:]):
                if abs(x0 - x1) < 0.5 and abs(y1 - y0) > 2 * P.Lh:
                    runs.append(("vertical", x0, min(y0, y1), max(y0, y1), p.group or f"id{id(p)}"))
                elif abs(y0 - y1) < 0.5 and abs(x1 - x0) > 2 * P.Lh:
                    runs.append(("horizontal", y0, min(x0, x1), max(x0, x1), p.group or f"id{id(p)}"))
        for i, (o, c, a0, a1, g) in enumerate(runs):
            for o2, c2, b0, b1, g2 in runs[i + 1:]:
                if o != o2 or g == g2 or min(a1, b1) - max(a0, b0) <= 1:
                    continue
                d = abs(c - c2)
                if d < 0.5:
                    out.append(f"ERROR C38 two independent {o} runs coincide (a junction that does not exist): {g} / {g2}")
                elif d < P.lane_sep - 0.5:
                    out.append(f"ERROR C38 two independent {o} runs lie {d:.0f} px apart (< {P.lane_sep}) while overlapping: {g} / {g2}")
        # C41 (FIG-23) a dims label is drawn beside the trunk entering its block: one that can never be drawn (first item
        #   of a column / container, or connect none/close) is an instruction the generator cannot honour → error
        def undrawn(items):
            return [(it.get("key", "?"),) for i, it in enumerate(items) if it["type"] == "box" and it.get("dims")
                    and (i == 0 or it.get("connect", True) in ("none", "close"))] \
                + [u for it in items if it["type"] == "container" for u in undrawn(it["items"])]
        for c in self.spec.get("columns", []):
            for (k,) in undrawn(c["items"]):
                out.append(f"ERROR C41 dims on '{c['id']}.{k}' can never be drawn: no trunk enters it (first item, or connect "
                           "none/close); move the label to a block with a trunk or drop it")
        # C39 (FIG-22) one restrained corner radius per figure: every block, token and container uses P.rc = 0.2 h1
        for r in [q for q in self.prims if isinstance(q, Rect)]:
            if abs(r.r - P.rc) > 0.5:
                out.append(f"ERROR C39 corner radius {r.r:.1f} of a '{r.kind}' box is not the figure's radius {P.rc}")
            elif r.r > 0.25 * r.h + 0.5:
                out.append(f"ERROR C39 corner radius {r.r:.1f} exceeds a quarter of the box height {r.h:.0f} (too round)")
        return out

    # ---------------------------------------------------------------- SVG
    def rounded_d(self, pts, r):
        if len(pts) < 3 or r <= 0:
            return "M " + " L ".join(f"{x:.1f} {y:.1f}" for x, y in pts)
        d = [f"M {pts[0][0]:.1f} {pts[0][1]:.1f}"]
        for i in range(1, len(pts) - 1):
            (x0, y0), (x1, y1), (x2, y2) = pts[i - 1], pts[i], pts[i + 1]
            l0 = math.hypot(x1 - x0, y1 - y0); l1 = math.hypot(x2 - x1, y2 - y1)
            rr = min(r, l0 / 2, l1 / 2)
            ux, uy = (x1 - x0) / l0, (y1 - y0) / l0; vx, vy = (x2 - x1) / l1, (y2 - y1) / l1
            d.append(f"L {x1 - ux * rr:.1f} {y1 - uy * rr:.1f} Q {x1:.1f} {y1:.1f} {x1 + vx * rr:.1f} {y1 + vy * rr:.1f}")
        d.append(f"L {pts[-1][0]:.1f} {pts[-1][1]:.1f}")
        return " ".join(d)

    def svg(self):
        P = self.P; out = []
        for p in self.prims:
            if isinstance(p, Rect):
                out.append(f'<rect x="{p.x:.1f}" y="{p.y:.1f}" width="{p.w:.1f}" height="{p.h:.1f}" rx="{p.r:.1f}" fill="{p.fill}" stroke="{p.stroke}" stroke-width="{p.sw}"/>')
            elif isinstance(p, Text):
                w = ' font-weight="bold"' if p.weight == "bold" else ""
                out.append(f'<text x="{p.x:.1f}" y="{p.y:.1f}" text-anchor="{p.anchor}" font-size="{p.size}" fill="{p.fill}"{w}>{esc(p.s)}</text>')
            elif isinstance(p, Circle):
                out.append(f'<circle cx="{p.cx:.1f}" cy="{p.cy:.1f}" r="{p.r:.1f}" fill="#fff" stroke="#111" stroke-width="{p.stroke}"/>')
            elif isinstance(p, Poly):
                d = self.rounded_d(p.pts, p.r)
                out.append(f'<path d="{d}" fill="none" stroke="{p.color}" stroke-width="{p.sw}" stroke-linecap="round" stroke-linejoin="round"/>')
                if p.arrow:
                    (x0, y0), (x1, y1) = p.pts[-2], p.pts[-1]
                    # pull the tip so the head's base meets the shortened shaft
                    L = math.hypot(x1 - x0, y1 - y0) or 1; ux, uy = (x1 - x0) / L, (y1 - y0) / L
                    bx, by = x1 - ux * P.Lh, y1 - uy * P.Lh; px, py = -uy, ux
                    out.append(f'<polygon points="{x1:.1f},{y1:.1f} {bx + px * P.Wh / 2:.1f},{by + py * P.Wh / 2:.1f} {bx - px * P.Wh / 2:.1f},{by - py * P.Wh / 2:.1f}" fill="{p.color}"/>')
        return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{self.W}" height="{self.H}" viewBox="0 0 {self.W} {self.H}">'
                f'<rect width="100%" height="100%" fill="#ffffff"/><g font-family="{FONT_FAMILY}, Noto Sans CJK SC, Noto Sans, sans-serif">{"".join(out)}</g></svg>')


def find_chrome():
    for name in ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser", "chrome"):
        path = shutil.which(name)
        if path:
            return path
    return None


def main():
    argv = sys.argv[1:]
    opts = {"--out": None, "--font": None, "--print-width-cm": None, "--scale": "2"}
    flags = {"--no-png": False}
    positional = []
    i = 0
    while i < len(argv):
        a = argv[i]
        if a in ("--out", "--font", "--print-width-cm", "--scale"):
            opts[a] = argv[i + 1]; i += 2; continue
        if a.startswith("--") and "=" in a and a.split("=")[0] in opts:
            k, v = a.split("=", 1); opts[k] = v; i += 1; continue
        if a in flags:
            flags[a] = True; i += 1; continue
        positional.append(a); i += 1
    if not positional:
        sys.exit("usage: blockfig.py spec.json [--out DIR] [--print-width-cm X] [--font PATH[:INDEX]] [--scale 2] [--no-png]")
    spec_path = FsPath(positional[0]).resolve()
    resolve_font(opts["--font"])
    out = FsPath(opts["--out"]).resolve() if opts["--out"] else spec_path.parent / "out"
    out.mkdir(parents=True, exist_ok=True)
    spec = json.loads(spec_path.read_text(encoding="utf-8"))
    pcm = opts["--print-width-cm"] or spec.get("canvas", {}).get("print_width_cm")
    if pcm:
        spec.setdefault("canvas", {})["print_width_cm"] = float(pcm)
    fig = Fig(spec); fig.layout()
    problems = fig.check()
    for line in problems:
        print(line)
    svg = fig.svg(); svg_path = out / (spec_path.stem + ".svg"); svg_path.write_text(svg, encoding="utf-8")
    png = out / (spec_path.stem + ".png"); scale = float(opts["--scale"])
    chrome = None if flags["--no-png"] else find_chrome()
    if chrome:
        subprocess.run([chrome, "--headless=new", "--disable-gpu", "--hide-scrollbars", f"--force-device-scale-factor={scale:g}",
                        f"--window-size={int(fig.W)},{int(fig.H)}", f"--screenshot={png}", svg_path.as_uri()], check=True, capture_output=True)
    else:
        png = None
    errors = sum(1 for p_ in problems if p_.startswith("ERROR"))
    target = f"  png={png}" if png else "  png=skipped (no Chrome; pass --no-png to silence)"
    print(f"{'RESULT OK' if not errors else 'RESULT FAIL'} ({errors} errors) → {svg_path}{target} ({fig.W:.0f}x{fig.H} css px, {scale:g}x)")
    sys.exit(1 if errors else 0)


if __name__ == "__main__":
    main()
