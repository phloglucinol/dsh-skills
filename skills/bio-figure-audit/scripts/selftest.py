#!/usr/bin/env python3
"""Synthetic self-test suite for bio-figure-audit (zero real/private study data).

Verifies that:
  1. Independent synthetic histology tiles produce 0 false alarms.
  2. A 45% shifted partial overlap between two tiles is caught with evidence image.
  3. A horizontally mirrored duplicate tile is caught under flipH.
  4. A low-contrast wound-healing duplicate with brightness shift & redrawn black lines is caught.
  5. Wound black-line gap measurement recovers exact synthetic healing rate.
  6. WB audit distinguishes a true duplicated loading control from an independent blot,
     and recovers accurate background-subtracted densitometry ratios.
"""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from pathlib import Path

import cv2
import numpy as np

SCRIPT = Path(__file__).resolve().parent / "audit_figures.py"


def _make_tissue_canvas(seed: int, h: int = 240, w: int = 280) -> np.ndarray:
    rng = np.random.default_rng(seed)
    base = np.full((h, w, 3), (235, 228, 225), dtype=np.uint8)
    # Draw distinct alveolar-like rings, nuclei dots, and fibrous streaks
    for _ in range(90):
        cx, cy = int(rng.integers(10, w - 10)), int(rng.integers(10, h - 10))
        rx, ry = int(rng.integers(6, 22)), int(rng.integers(6, 22))
        ang = float(rng.uniform(0, 180))
        col = tuple(int(v) for v in rng.integers(110, 195, size=3))
        cv2.ellipse(base, (cx, cy), (rx, ry), ang, 0, 360, col, int(rng.integers(1, 3)))
    for _ in range(320):
        cx, cy = int(rng.integers(4, w - 4)), int(rng.integers(4, h - 4))
        r = int(rng.integers(1, 4))
        col = (int(rng.integers(70, 140)), int(rng.integers(90, 150)), int(rng.integers(120, 180)))
        cv2.circle(base, (cx, cy), r, col, -1)
    noise = rng.normal(0, 8, base.shape)
    out = np.clip(base.astype(float) + noise, 0, 255).astype(np.uint8)
    return cv2.GaussianBlur(out, (3, 3), 0.7)


def _make_wound_tile(seed: int, gap_left: int, gap_right: int, h: int = 110, w: int = 160) -> np.ndarray:
    rng = np.random.default_rng(seed)
    # Low-contrast brightfield-like cellular monolayer
    bg = np.full((h, w), 220.0, dtype=float)
    for _ in range(500):
        x = int(rng.integers(2, w - 2))
        if gap_left + 2 < x < gap_right - 2:
            continue
        y = int(rng.integers(2, h - 2))
        cv2.circle(bg, (x, y), int(rng.integers(2, 5)), float(rng.uniform(192, 212)), -1)
    bg += rng.normal(0, 3.0, bg.shape)
    img = np.clip(bg, 0, 255).astype(np.uint8)
    img = cv2.GaussianBlur(img, (3, 3), 0.6)
    bgr = cv2.cvtColor(img, cv2.COLOR_GRAY2BGR)
    cv2.line(bgr, (gap_left, 0), (gap_left, h - 1), (10, 10, 10), 2)
    cv2.line(bgr, (gap_right, 0), (gap_right, h - 1), (10, 10, 10), 2)
    return bgr


def _make_wb_strip(amplitudes: list[float], y_offsets: list[float], seed: int, h: int = 34, w: int = 180) -> np.ndarray:
    rng = np.random.default_rng(seed)
    canvas = np.full((h, w), 228.0, dtype=float)
    n = len(amplitudes)
    lw = w / float(n)
    yy, xx = np.mgrid[0:h, 0:w]
    for idx, (amp, yoff) in enumerate(zip(amplitudes, y_offsets)):
        cx = (idx + 0.5) * lw
        cy = h / 2.0 + yoff
        sx = lw * 0.30
        sy = h * 0.16
        band = amp * np.exp(-0.5 * (((xx - cx) / sx) ** 4 + ((yy - cy) / sy) ** 2))
        canvas -= band
    canvas += rng.normal(0, 2.5, canvas.shape)
    g = np.clip(canvas, 0, 255).astype(np.uint8)
    return cv2.cvtColor(g, cv2.COLOR_GRAY2BGR)


def _run(args: list[str]) -> subprocess.CompletedProcess:
    cmd = [sys.executable, str(SCRIPT), *args]
    res = subprocess.run(cmd, capture_output=True, text=True)
    if res.returncode != 0:
        print("STDOUT:", res.stdout)
        print("STDERR:", res.stderr)
        raise AssertionError(f"Command failed ({res.returncode}): {' '.join(cmd)}")
    return res


def main() -> int:
    with tempfile.TemporaryDirectory(prefix="bio_audit_selftest_") as td:
        tmp = Path(td)

        # --- Test 1, 2, 3: Histology panel overlap (independent vs 45% overlap vs mirrored) ---
        bigA = _make_tissue_canvas(seed=101, h=220, w=240)
        bigB = _make_tissue_canvas(seed=202, h=220, w=240)

        t_ctrl = bigA[0:120, 0:120]          # Panel A
        t_ovlp = bigA[35:155, 25:145]        # ~56% overlap with t_ctrl (shifted +25,+35)
        t_ind  = bigB[0:120, 0:120]          # Completely independent tissue
        t_mirr = cv2.flip(bigB[10:130, 10:130], 1)  # Mirrored + shifted from t_ind

        p_ctrl = tmp / "hist_ctrl.png"
        p_ovlp = tmp / "hist_ovlp.png"
        p_ind  = tmp / "hist_ind.png"
        p_mirr = tmp / "hist_mirr.png"
        for p, arr in [(p_ctrl, t_ctrl), (p_ovlp, t_ovlp), (p_ind, t_ind), (p_mirr, t_mirr)]:
            cv2.imwrite(str(p), arr)

        hist_out = tmp / "hist_out"
        _run(["panel-overlap", "--images", str(p_ctrl), str(p_ovlp), str(p_ind), str(p_mirr), "--out", str(hist_out)])
        rep = json.loads((hist_out / "panel_report.json").read_text(encoding="utf-8"))
        flagged = {(r["panel_a"], r["panel_b"]): r for r in rep["flagged_pairs"]}

        assert ("hist_ctrl", "hist_ovlp") in flagged, f"Failed to detect partial overlap! Flagged={list(flagged)}"
        assert 35.0 <= flagged[("hist_ctrl", "hist_ovlp")]["overlap_pct"] <= 70.0
        assert Path(flagged[("hist_ctrl", "hist_ovlp")]["evidence_image"]).exists()

        assert ("hist_ind", "hist_mirr") in flagged, f"Failed to detect mirrored duplicate! Flagged={list(flagged)}"
        assert flagged[("hist_ind", "hist_mirr")]["sift_mode"] == "flipH"

        # Independent cross-pairs must NOT be flagged
        assert ("hist_ctrl", "hist_ind") not in flagged, "False positive on independent histology tiles!"
        assert ("hist_ctrl", "hist_mirr") not in flagged, "False positive on independent histology tiles!"
        print("[PASS] Tests 1-3: independent green, partial overlap red, mirrored duplicate red")

        # --- Test 4 & 5: Wound-healing duplicate (--wound-mode) + healing rate measurement ---
        w_ctrl0 = _make_wound_tile(seed=303, gap_left=40, gap_right=120)     # gap = 80px
        w_ctrl24 = _make_wound_tile(seed=304, gap_left=70, gap_right=90)     # gap = 20px -> 75% healing
        # Duplicate of w_ctrl0 with -8 brightness shift and redrawn left line shifted by +2px
        w_dup0 = np.clip(w_ctrl0.astype(int) - 8, 0, 255).astype(np.uint8)
        cv2.line(w_dup0, (42, 0), (42, w_dup0.shape[0] - 1), (10, 10, 10), 2)

        pw0 = tmp / "w_ctrl0.png"
        pw24 = tmp / "w_ctrl24.png"
        pwd = tmp / "w_dup0.png"
        cv2.imwrite(str(pw0), w_ctrl0)
        cv2.imwrite(str(pw24), w_ctrl24)
        cv2.imwrite(str(pwd), w_dup0)

        wspec = tmp / "wound_spec.json"
        wspec.write_text(json.dumps({
            "images": {"ctrl0": str(pw0), "ctrl24": str(pw24), "dup0": str(pwd)},
            "panels": [
                {"name": "Ctrl_0h", "image": "ctrl0", "group": "wound"},
                {"name": "Ctrl_24h", "image": "ctrl24", "group": "wound"},
                {"name": "Drug_0h", "image": "dup0", "group": "wound"},
            ],
            "wound_pairs": [{"group": "Ctrl", "t0": "Ctrl_0h", "t24": "Ctrl_24h"}],
        }), encoding="utf-8")

        wound_out = tmp / "wound_out"
        _run(["panel-overlap", "--spec", str(wspec), "--wound-mode", "--out", str(wound_out)])
        wrep = json.loads((wound_out / "panel_report.json").read_text(encoding="utf-8"))
        wflag = {(r["panel_a"], r["panel_b"]): r for r in wrep["flagged_pairs"]}
        assert ("Ctrl_0h", "Drug_0h") in wflag, f"Failed to detect wound duplicate! Flagged={list(wflag)}"
        assert ("Ctrl_0h", "Ctrl_24h") not in wflag, "False positive between 0h and 24h independent wound tiles!"

        gap_json = tmp / "wound_gap.json"
        _run(["wound-gap", "--spec", str(wspec), "--out", str(gap_json)])
        grep = json.loads(gap_json.read_text(encoding="utf-8"))
        rate = grep["healing_rates"][0]["healing_rate_pct"]
        assert abs(rate - 75.0) < 2.5, f"Expected ~75.0% healing rate, got {rate}"
        print(f"[PASS] Tests 4-5: wound duplicate caught ({wflag[('Ctrl_0h','Drug_0h')]['sift_inliers']} inliers), healing rate={rate:.1f}%")

        # --- Test 6: WB audit (duplicated loading control vs independent blot + densitometry) ---
        ref1 = _make_wb_strip([150, 148, 152, 149], [0, -1, 1, -2], seed=401)
        # Duplicated loading control with 1px horizontal shift & slight noise
        M = np.float32([[1, 0, 1], [0, 1, 0]])
        ref_dup = cv2.warpAffine(ref1, M, (ref1.shape[1], ref1.shape[0]), borderMode=cv2.BORDER_REPLICATE)
        # Truly independent loading control with different band tilt/profile
        ref_ind = _make_wb_strip([120, 175, 130, 180], [-4, 4, -3, 5], seed=402)
        # Target protein with known relative strengths [1x, 2.5x, 1.5x, 0.5x]
        target = _make_wb_strip([60, 150, 90, 30], [0, 0, 0, 0], seed=403)

        wb_files = {}
        for name, arr in [("ref1", ref1), ("ref_dup", ref_dup), ("ref_ind", ref_ind), ("target", target)]:
            fp = tmp / f"{name}.png"
            cv2.imwrite(str(fp), arr)
            wb_files[name] = str(fp)

        wbspec = tmp / "wb_spec.json"
        wbspec.write_text(json.dumps({
            "images": wb_files,
            "strips": [
                {"name": "Target",  "image": "target",  "lanes": 4, "ref": "Ref1"},
                {"name": "Ref1",    "image": "ref1",    "lanes": 4, "is_ref": True},
                {"name": "Ref_Dup", "image": "ref_dup", "lanes": 4, "is_ref": True},
                {"name": "Ref_Ind", "image": "ref_ind", "lanes": 4, "is_ref": True},
            ],
        }), encoding="utf-8")

        wb_out = tmp / "wb_out"
        _run(["wb-audit", "--spec", str(wbspec), "--out", str(wb_out)])
        wbrep = json.loads((wb_out / "wb_report.json").read_text(encoding="utf-8"))
        spairs = {(r["strip_a"], r["strip_b"]): r for r in wbrep["suspect_pairs"]}
        assert ("Ref1", "Ref_Dup") in spairs and spairs[("Ref1", "Ref_Dup")]["suspect"] is True, \
            f"Failed to flag true WB duplicate! {spairs}"
        assert not (spairs.get(("Ref1", "Ref_Ind"), {}).get("suspect", False)), \
            "False positive suspect alert on independent WB strip!"

        t_metric = [m for m in wbrep["strips"] if m["name"] == "Target"][0]
        ratios = t_metric["ratio_norm_lane1"]
        assert ratios[1] > 2.0 and ratios[2] > 1.2 and ratios[3] < 0.7, \
            f"Unexpected densitometry ratios: {ratios}"
        assert Path(wbrep["forensics_image"]).exists()
        assert Path(wbrep["suspect_pairs_image"]).exists()
        print(f"[PASS] Test 6: WB duplicate flagged, independent passed, densitometry={ratios}")

    print("\nSELFTEST OK (all 6 synthetic checks passed)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
