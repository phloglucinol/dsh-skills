#!/usr/bin/env python3
"""selftest for blockfig (encode-lesson §3): the real specs are green, and every lesson check is shown RED on a
reproduction of its original defect before it is trusted. Mutations act on in-memory copies only."""
from __future__ import annotations
import copy, json, sys
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parent))
import blockfig

HERE = Path(__file__).resolve().parent
EXAMPLES = HERE.parent / "examples"
SPECS = ["multicolumn_overview", "multi_task_heads", "encoder_decoder", "tensor_anatomy", "minimal_transformer"]


def load(name):
    return json.loads((EXAMPLES / f"{name}.spec.json").read_text(encoding="utf-8"))


def build(spec):
    fig = blockfig.Fig(copy.deepcopy(spec)); fig.layout(); return fig


def errors(fig):
    return [p for p in fig.check() if p.startswith("ERROR")]


RESULTS = []


def record(ok, label, hits=()):
    RESULTS.append(ok)
    print(f"  {'OK  ' if ok else 'FAIL'} {label}" + (f"  → {hits[0][:100]}" if hits else ""))


def spec_case(label, spec, mutate, code):
    """Mutate a spec copy, build, and expect the named check to fire."""
    s = copy.deepcopy(spec); mutate(s)
    hits = [e for e in errors(build(s)) if code in e]
    record(bool(hits), f"{label}: {code} {'fired' if hits else 'DID NOT FIRE'}", hits)


def geo_case(label, spec, mutate, code):
    """Build the spec, mutate the generator's output in memory, and expect the named check to fire."""
    fig = build(spec); mutate(fig)
    hits = [e for e in errors(fig) if code in e]
    record(bool(hits), f"{label}: {code} {'fired' if hits else 'DID NOT FIRE'}", hits)


def paths(fig, role=None, arrow=None, npts=None):
    return [p for p in fig.prims if isinstance(p, blockfig.Poly) and (role is None or p.role == role)
            and (arrow is None or p.arrow == arrow) and (npts is None or len(p.pts) == npts)]


def main() -> int:
    print("green: the five examples")
    for name in SPECS:
        errs = errors(build(load(name))); record(not errs, f"{name}: 0 errors" if not errs else f"{name}: {len(errs)} errors", errs)
    anatomy = load("tensor_anatomy")
    print("red: each lesson on a reproduction of its defect (spec level)")
    spec_case("parallel group without its merge (FIG-11)", anatomy, lambda s: s.__setitem__("links", [l for l in s["links"] if l.get("to") != "tgt.x1"]), "C34")
    spec_case("unknown key reference (FIG-03)", anatomy, lambda s: s["links"].append({"from": "tgt.nope", "to": "loss.lt"}), "C37")
    spec_case("residual without a head-free shaft (FIG-04)", enc_spec := load("encoder_decoder"),
              lambda s: s["residuals"][0].__setitem__("into", "enc.emb"), "C12")
    print("red: each lesson on a reproduction of its defect (geometry level)")
    geo_case("off-centre merge join (FIG-09)", anatomy, lambda f: paths(f, "merge-in")[0].pts.__setitem__(0, (paths(f, "merge-in")[0].pts[0][0], paths(f, "merge-in")[0].pts[0][1] + 12)), "C31")
    geo_case("merge join loses its arrowhead (FIG-09)", anatomy, lambda f: setattr(paths(f, "merge-in")[0], "arrow", False), "C32")
    geo_case("bus overhangs past its entry (FIG-12)", anatomy, lambda f: paths(f, "link", False, 2)[0].pts.__setitem__(0, (paths(f, "link", False, 2)[0].pts[0][0], paths(f, "link", False, 2)[0].pts[0][1] - 10)), "C35")
    def paint_container_last(f):
        c = next(r for r in f.prims if isinstance(r, blockfig.Rect) and r.kind == "container"); f.prims.remove(c); f.prims.append(c)
    geo_case("container painted after its blocks (FIG-02)", load("encoder_decoder"), paint_container_last, "C36")
    def bury_annotation(f):
        t = next(t for t in f.prims if isinstance(t, blockfig.Text) and t.fill == "#808080"); t.y += 22
    geo_case("dimension annotation buried under a box (FIG-05)", anatomy, bury_annotation, "C26")
    def near_duplicate_lane(f):
        v = paths(f, None, None, 2); v = [p for p in v if abs(p.pts[0][0] - p.pts[1][0]) < 0.5 and abs(p.pts[0][1] - p.pts[1][1]) > 20]
        d = copy.deepcopy(v[0]); d.pts = [(d.pts[0][0] + 2, d.pts[0][1]), (d.pts[1][0] + 2, d.pts[1][1])]; f.prims.append(d)
    geo_case("lanes closer than 3 s (FIG-13)", anatomy, near_duplicate_lane, "C38")
    enc = load("encoder_decoder")
    def arrow_onto_another_head(f):
        cadd = f.boxes["enc.cadd"]
        side = next(p for p in paths(f, "side"))
        side.pts = [side.pts[0], (cadd.cx, cadd.bottom)]
    geo_case("arrow landing on another arrow's head (FIG-04)", enc, arrow_onto_another_head, "C14")
    def move_tap_onto_head(f):
        r = f.prims[0]; tapped = next(p for p in paths(f, "trunk") if abs(p.pts[1][1] - f.boxes["enc.mpnn.mp"].bottom) < 1)
        res = next(p for p in paths(f, "residual") if abs(p.pts[0][0] - tapped.pts[0][0]) < 1)
        res.pts = [(res.pts[0][0], tapped.pts[1][1] + 2)] + res.pts[1:]
    geo_case("residual tapped on the arrowhead (FIG-04)", enc, move_tap_onto_head, "C14")
    def shrink_block_under_text(f):
        b = next(r for r in f.prims if isinstance(r, blockfig.Rect) and r.kind == "block"); b.w *= 0.6
    geo_case("text wider than its block (FIG-06)", enc, shrink_block_under_text, "C27")
    over = load("multicolumn_overview"); anatomy = load("tensor_anatomy")
    print("red: lanes, corner radius, gap capacity (FIG-20..24)")
    spec_case("gap too narrow for a bus and a link lane (FIG-21)", anatomy, lambda s: s["columns"][0].__setitem__("gap_after", 42), "C40")
    spec_case("gap too narrow for two link lanes (FIG-21)", over, lambda s: s["columns"][2].__setitem__("gap_after", 40), "C40")
    def coincide_lanes(f):
        bus = next(p for p in paths(f, "link", False, 2)); d = copy.deepcopy(bus); d.group = "another-link"; f.prims.append(d)
    geo_case("two independent lanes coincide (FIG-21)", over, coincide_lanes, "C38")
    def squeeze_top_lane(f):
        p = next(p for p in paths(f, "link") if (p.group or "").startswith("link:data.edit"))
        p.pts[1] = (p.pts[1][0], p.pts[1][1] + 12); p.pts[2] = (p.pts[2][0], p.pts[2][1] + 12)
    geo_case("top lanes 12 px apart (FIG-24)", over, squeeze_top_lane, "C38")
    def re_round_block(f):
        r = next(r for r in f.prims if isinstance(r, blockfig.Rect) and r.kind == "block"); r.r = 0.5 * r.h
    geo_case("block corner radius not the figure's / too round (FIG-22)", over, re_round_block, "C39")
    def re_round_container(f):
        r = next(r for r in f.prims if isinstance(r, blockfig.Rect) and r.kind == "container"); r.r *= 2.5
    geo_case("container corner radius not the figure's (FIG-22)", over, re_round_container, "C39")
    print("green: the properties those audits protect")
    fig = build(over); w0 = fig.W
    bus = next(p for p in paths(fig, "link", False, 2) if (p.group or "").startswith("merge:"))
    record(bus.pts[0][0] < fig.col_bounds["arms"][1] - 5, "right-side output bus sits inside its column bound (FIG-20)")
    side = next(p for p in paths(fig, "link") if (p.group or "").startswith("link:arms.cand"))
    record(len(side.pts) == 4 and side.pts[0][1] != side.pts[3][1], "a side exit leaves the free edge without a top lane (FIG-20)")
    body = next(r for r in fig.prims if isinstance(r, blockfig.Rect) and r.kind == "container")
    record(body.x + body.w <= fig.col_bounds["enc"][1] + 0.5, "a container never sticks out of its column bound")
    s = copy.deepcopy(over); s["columns"][0]["items"][0]["dims"] = "999×999 · 888×888 · 777×777"          # first item: no trunk
    record(build(s).W == w0, "an undrawn dims label reserves no width (FIG-23)")
    spec_case("dims on a block no trunk enters (FIG-23)", over, lambda s: s["columns"][0]["items"][0].__setitem__("dims", "64×64"), "C41")
    s = copy.deepcopy(over); s["columns"][0]["items"][1]["dims"] = "999×999 · 888×888 · 777×777"          # drawn beside its trunk
    record(build(s).W > w0, "a drawn dims label reserves width")
    # FIG-18 (architecture level): the primitive class is `Poly`, so `Path` can only mean pathlib in blockfig
    src = (Path(__file__).resolve().parent / "blockfig.py").read_text(encoding="utf-8")
    record("class Poly:" in src and "class Path:" not in src, "no primitive class named Path (FIG-18, architectural)")
    ok = all(RESULTS)
    print("SELFTEST", "PASS" if ok else "FAIL", f"({sum(RESULTS)}/{len(RESULTS)})")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
