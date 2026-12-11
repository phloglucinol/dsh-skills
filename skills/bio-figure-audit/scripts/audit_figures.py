#!/usr/bin/env python3
"""Biomedical figure integrity & forensic audit toolkit (local, offline).

Subcommands:
  grid           Overlay a coordinate grid on a composite figure to locate panel boxes.
  panel-overlap  Detect exact duplication, partial overlap, rotation/mirroring, and
                 intra-panel copy-move cloning across microscopy / histology / IF / wound panels.
  wb-audit       Cross-check Western blot strips (single or multi-figure) for loading-control
                 reuse, single-lane cloning, splicing, oversaturation, and OD densitometry.
  wound-gap      Measure vertical black-line scratch widths and compute 0h -> 24h healing rates.
  bar-check      Estimate bar heights, error bars, and approximate two-sample t-tests vs control.
"""

from __future__ import annotations

import argparse
import json
import math
import os
import sys
from pathlib import Path
from typing import Any

import cv2
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from scipy import stats
from skimage.metrics import structural_similarity as ssim


def _read_bgr(path: str) -> np.ndarray:
    im = cv2.imread(path)
    if im is None:
        raise FileNotFoundError(f"Cannot read image: {path}")
    return im


def _crop_box(img: np.ndarray, box: list[int] | None, trim: int = 0) -> np.ndarray:
    if not box:
        return img.copy()
    x1, y1, x2, y2 = [int(v) for v in box]
    h, w = img.shape[:2]
    x1 = max(0, min(w - 1, x1 + trim))
    y1 = max(0, min(h - 1, y1 + trim))
    x2 = max(x1 + 1, min(w, x2 - trim))
    y2 = max(y1 + 1, min(h, y2 - trim))
    return img[y1:y2, x1:x2].copy()


def _load_image_map(spec: dict[str, Any], base_dir: Path) -> dict[str, np.ndarray]:
    images: dict[str, np.ndarray] = {}
    for key, raw_path in spec.get("images", {}).items():
        p = Path(raw_path)
        if not p.is_absolute():
            p = (base_dir / p).resolve()
        images[key] = _read_bgr(str(p))
    return images


# ---------------------------------------------------------------------------
# 1. grid
# ---------------------------------------------------------------------------
def cmd_grid(args: argparse.Namespace) -> int:
    im = _read_bgr(args.image)
    h, w = im.shape[:2]
    step = args.step
    vis = im.copy()
    for x in range(0, w, step):
        cv2.line(vis, (x, 0), (x, h), (200, 200, 0), 1)
        if x % (step * 2) == 0:
            cv2.putText(vis, str(x), (x + 2, 22), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (0, 0, 255), 1)
    for y in range(0, h, step):
        cv2.line(vis, (0, y), (w, y), (200, 200, 0), 1)
        if y % (step * 2) == 0:
            cv2.putText(vis, str(y), (2, y + 16), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (0, 0, 255), 1)
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(out), vis)
    print(f"Grid saved: {out} ({w}x{h}, step={step})")
    return 0


# ---------------------------------------------------------------------------
# 2. panel-overlap
# ---------------------------------------------------------------------------
def _detect_vertical_black_lines(gray: np.ndarray, thresh: int = 80, min_frac: float = 0.40) -> list[list[int]]:
    col_dark = (gray < thresh).mean(axis=0)
    cols = np.where(col_dark > min_frac)[0]
    groups: list[list[int]] = []
    for c in cols:
        if not groups or c > groups[-1][-1] + 5:
            groups.append([int(c)])
        else:
            groups[-1].append(int(c))
    return groups


def _prep_panel_for_sift(
    img: np.ndarray,
    wound_mode: bool = False,
    mask_scalebar: bool = True,
    upscale: float = 2.0,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    h, w = gray.shape
    mask = np.ones((h, w), dtype=np.uint8) * 255
    if mask_scalebar:
        mask[int(h * 0.80):, int(w * 0.68):] = 0

    proc = gray.copy()
    if wound_mode:
        line_mask = np.zeros_like(gray)
        for grp in _detect_vertical_black_lines(gray):
            c0 = max(0, grp[0] - 3)
            c1 = min(w, grp[-1] + 4)
            line_mask[:, c0:c1] = 255
            mask[:, c0:c1] = 0
        if line_mask.any():
            proc = cv2.inpaint(gray, line_mask, 3, cv2.INPAINT_TELEA)
        clahe = cv2.createCLAHE(clipLimit=4.0, tileGridSize=(8, 8))
        proc = clahe.apply(proc)

    if upscale != 1.0:
        up = cv2.resize(proc, None, fx=upscale, fy=upscale, interpolation=cv2.INTER_CUBIC)
        up_mask = cv2.resize(mask, (up.shape[1], up.shape[0]), interpolation=cv2.INTER_NEAREST)
    else:
        up = proc
        up_mask = mask
    return up, up_mask, proc


def _sift_pair_homography(
    u1: np.ndarray,
    kp1: tuple,
    des1: np.ndarray | None,
    u2: np.ndarray,
    kp2: tuple,
    des2: np.ndarray | None,
    ratio: float = 0.72,
    ransac_px: float = 5.0,
) -> tuple[int, int, np.ndarray | None]:
    if des1 is None or des2 is None or len(kp1) < 6 or len(kp2) < 6:
        return 0, 0, None
    bf = cv2.BFMatcher(cv2.NORM_L2)
    matches = bf.knnMatch(des1, des2, k=2)
    good = [p[0] for p in matches if len(p) == 2 and p[0].distance < ratio * p[1].distance]
    if len(good) < 6:
        return 0, len(good), None
    pts1 = np.float32([kp1[m.queryIdx].pt for m in good]).reshape(-1, 1, 2)
    pts2 = np.float32([kp2[m.trainIdx].pt for m in good]).reshape(-1, 1, 2)
    # Map img2 -> img1
    H, rmask = cv2.findHomography(pts2, pts1, cv2.RANSAC, ransac_px)
    if rmask is None or H is None:
        return 0, len(good), None
    det = float(np.linalg.det(H[:2, :2]))
    if not (0.15 < abs(det) < 6.5):
        return 0, len(good), None
    return int(rmask.sum()), len(good), H


def _sliding_patch_ncc(
    g1: np.ndarray,
    g2: np.ndarray,
    patch_size: int = 24,
    stride: int = 10,
    mask_scalebar: bool = True,
) -> tuple[float, str]:
    h1 = int(g1.shape[0] * 0.80) if mask_scalebar else g1.shape[0]
    h2 = int(g2.shape[0] * 0.80) if mask_scalebar else g2.shape[0]
    g1u = g1[:h1, :]
    g2u = g2[:h2, :]
    ps = min(patch_size, g1u.shape[0] - 2, g1u.shape[1] - 2, g2u.shape[0] - 2, g2u.shape[1] - 2)
    if ps < 12:
        return 0.0, "none"
    tfs = [
        ("orig", g2u),
        ("flipH", cv2.flip(g2u, 1)),
        ("flipV", cv2.flip(g2u, 0)),
        ("rot180", cv2.rotate(g2u, cv2.ROTATE_180)),
        ("rot90", cv2.rotate(g2u, cv2.ROTATE_90_CLOCKWISE)),
        ("rot270", cv2.rotate(g2u, cv2.ROTATE_90_COUNTERCLOCKWISE)),
    ]
    best = (0.0, "none")
    for py in range(2, g1u.shape[0] - ps - 1, stride):
        for px in range(2, g1u.shape[1] - ps - 1, stride):
            patch = g1u[py:py + ps, px:px + ps]
            if float(patch.std()) < 12.0:
                continue
            for tname, g2t in tfs:
                if g2t.shape[0] < ps or g2t.shape[1] < ps:
                    continue
                mv = float(cv2.matchTemplate(g2t, patch, cv2.TM_CCOEFF_NORMED).max())
                if mv > best[0]:
                    best = (mv, tname)
    return best


def _self_clone_cluster(kp: tuple, des: np.ndarray | None, min_dist_px: float = 24.0) -> int:
    if des is None or len(kp) < 10:
        return 0
    bf = cv2.BFMatcher(cv2.NORM_L2)
    matches = bf.knnMatch(des, des, k=4)
    clones = []
    for row in matches:
        q = row[0].queryIdx
        pt_q = np.array(kp[q].pt)
        far = [m for m in row[1:] if np.linalg.norm(pt_q - np.array(kp[m.trainIdx].pt)) > min_dist_px]
        if len(far) >= 2 and far[0].distance < 0.60 * far[1].distance:
            clones.append((pt_q, np.array(kp[far[0].trainIdx].pt)))
    if len(clones) < 5:
        return 0
    vecs = np.array([c[1] - c[0] for c in clones])
    return max(int(np.sum(np.linalg.norm(vecs - v, axis=1) < 6.0)) for v in vecs)


def _save_overlap_evidence(
    out_path: Path,
    name1: str,
    img1: np.ndarray,
    name2: str,
    img2: np.ndarray,
    mode: str,
    H_up: np.ndarray,
    upscale: float,
    inliers: int,
    ngood: int,
    wound_mode: bool = False,
) -> tuple[float, float]:
    img2_use = cv2.flip(img2, 1) if mode == "flipH" else img2
    S = np.diag([1.0 / upscale, 1.0 / upscale, 1.0])
    Sinv = np.diag([upscale, upscale, 1.0])
    H_orig = S @ H_up @ Sinv

    h1, w1 = img1.shape[:2]
    h2, w2 = img2_use.shape[:2]
    img2_warp = cv2.warpPerspective(img2_use, H_orig, (w1, h1))
    mask2_warp = cv2.warpPerspective(np.ones((h2, w2), dtype=np.uint8) * 255, H_orig, (w1, h1)) > 128
    overlap_pct = float(mask2_warp.mean() * 100.0)

    g1 = cv2.cvtColor(img1, cv2.COLOR_BGR2GRAY)
    g2w = cv2.cvtColor(img2_warp, cv2.COLOR_BGR2GRAY)
    if wound_mode:
        clahe = cv2.createCLAHE(clipLimit=4.0, tileGridSize=(8, 8))
        g1_vis = clahe.apply(g1)
        g2_vis = clahe.apply(g2w)
    else:
        g1_vis = g1
        g2_vis = g2w

    valid = mask2_warp.copy()
    valid[int(h1 * 0.80):, int(w1 * 0.65):] = False
    if wound_mode:
        for grp in _detect_vertical_black_lines(g1):
            valid[:, max(0, grp[0] - 3):min(w1, grp[-1] + 4)] = False
        for grp in _detect_vertical_black_lines(g2w):
            valid[:, max(0, grp[0] - 3):min(w1, grp[-1] + 4)] = False
    if valid.sum() > 20 and g1[valid].std() > 1e-5 and g2w[valid].std() > 1e-5:
        ncc_ov = float(np.corrcoef(g1[valid].ravel(), g2w[valid].ravel())[0, 1])
    else:
        ncc_ov = 0.0

    # Bounding rectangles of shared overlap on both panels
    corners2 = np.float32([[0, 0], [w2, 0], [w2, h2], [0, h2]]).reshape(-1, 1, 2)
    c2_in_1 = cv2.perspectiveTransform(corners2, H_orig).reshape(-1, 2)
    corners1 = np.float32([[0, 0], [w1, 0], [w1, h1], [0, h1]]).reshape(-1, 1, 2)
    c1_in_2 = cv2.perspectiveTransform(corners1, np.linalg.inv(H_orig)).reshape(-1, 2)

    vis1 = cv2.cvtColor(img1, cv2.COLOR_BGR2RGB).copy() if not wound_mode else cv2.cvtColor(g1_vis, cv2.COLOR_GRAY2RGB)
    vis2_base = cv2.cvtColor(img2_use, cv2.COLOR_BGR2RGB).copy() if not wound_mode else cv2.cvtColor(
        cv2.createCLAHE(clipLimit=4.0, tileGridSize=(8, 8)).apply(cv2.cvtColor(img2_use, cv2.COLOR_BGR2GRAY)),
        cv2.COLOR_GRAY2RGB,
    )

    x1a, y1a = max(0, int(np.ceil(c2_in_1[:, 0].min()))), max(0, int(np.ceil(c2_in_1[:, 1].min())))
    x1b, y1b = min(w1 - 1, int(np.floor(c2_in_1[:, 0].max()))), min(h1 - 1, int(np.floor(c2_in_1[:, 1].max())))
    if x1b > x1a + 4 and y1b > y1a + 4:
        cv2.rectangle(vis1, (x1a, y1a), (x1b, y1b), (255, 0, 0), 2)

    x2a, y2a = max(0, int(np.ceil(c1_in_2[:, 0].min()))), max(0, int(np.ceil(c1_in_2[:, 1].min())))
    x2b, y2b = min(w2 - 1, int(np.floor(c1_in_2[:, 0].max()))), min(h2 - 1, int(np.floor(c1_in_2[:, 1].max())))
    if x2b > x2a + 4 and y2b > y2a + 4:
        cv2.rectangle(vis2_base, (x2a, y2a), (x2b, y2b), (255, 0, 0), 2)

    ov_rgb = np.zeros((h1, w1, 3), dtype=np.uint8)
    ov_rgb[:, :, 0] = g1_vis
    ov_rgb[:, :, 1] = np.where(mask2_warp, g2_vis, g1_vis)
    ov_rgb[:, :, 2] = np.where(mask2_warp, g2_vis, g1_vis)
    diff_vis = np.where(mask2_warp, np.abs(g1_vis.astype(int) - g2_vis.astype(int)), 0).astype(np.uint8)

    fig, axes = plt.subplots(2, 2, figsize=(11, 9))
    axes[0, 0].imshow(vis1)
    axes[0, 0].set_title(f"{name1}\n(Red box = shared region, {overlap_pct:.1f}% overlap)")
    axes[0, 1].imshow(vis2_base)
    tf_note = " [Horizontally Flipped]" if mode == "flipH" else ""
    axes[0, 1].set_title(f"{name2}{tf_note}\n(Red box = matching tissue/cell region)")
    axes[1, 0].imshow(ov_rgb)
    axes[1, 0].set_title(f"Aligned Red-Cyan Overlay (Gray = Identical)\n{inliers}/{ngood} SIFT Inliers | Overlap NCC = {ncc_ov:.4f}")
    axes[1, 1].imshow(diff_vis, cmap="hot", vmin=0, vmax=60)
    axes[1, 1].set_title("Aligned Absolute Difference (Dark = Identical)")
    for ax in axes.ravel():
        ax.axis("off")
    plt.tight_layout()
    plt.savefig(str(out_path), dpi=150)
    plt.close(fig)
    return overlap_pct, ncc_ov


def cmd_panel_overlap(args: argparse.Namespace) -> int:
    outdir = Path(args.out)
    outdir.mkdir(parents=True, exist_ok=True)

    panels: list[tuple[str, np.ndarray, str]] = []
    if args.spec:
        spec_path = Path(args.spec)
        spec = json.loads(spec_path.read_text(encoding="utf-8"))
        img_map = _load_image_map(spec, spec_path.parent)
        for item in spec["panels"]:
            crop = _crop_box(img_map[item["image"]], item.get("box"), trim=item.get("trim", 0))
            panels.append((item["name"], crop, item.get("group", "all")))
    elif args.images:
        for raw in args.images:
            p = Path(raw)
            panels.append((p.stem, _read_bgr(str(p)), "all"))
    else:
        raise ValueError("Provide either --spec or --images")

    sift = cv2.SIFT_create(
        nfeatures=3000,
        contrastThreshold=0.008 if args.wound_mode else 0.015,
        edgeThreshold=15 if args.wound_mode else 10,
    )
    upscale = args.upscale

    feats_orig = {}
    feats_flip = {}
    proc_gray = {}
    self_clones = {}

    for name, img, _ in panels:
        u, m, proc = _prep_panel_for_sift(img, wound_mode=args.wound_mode, mask_scalebar=not args.no_mask_scalebar, upscale=upscale)
        kp, des = sift.detectAndCompute(u, m)
        feats_orig[name] = (u, kp, des)
        proc_gray[name] = proc
        self_clones[name] = _self_clone_cluster(kp, des)

        uf, mf, _ = _prep_panel_for_sift(cv2.flip(img, 1), wound_mode=args.wound_mode, mask_scalebar=not args.no_mask_scalebar, upscale=upscale)
        kpf, desf = sift.detectAndCompute(uf, mf)
        feats_flip[name] = (uf, kpf, desf)

    hits = []
    pair_results = []
    for i in range(len(panels)):
        for j in range(i + 1, len(panels)):
            n1, im1, g1_grp = panels[i]
            n2, im2, g2_grp = panels[j]
            u1, kp1, des1 = feats_orig[n1]

            best_inl, best_good, best_mode, best_H = 0, 0, "orig", None
            for mode, fdict in [("orig", feats_orig), ("flipH", feats_flip)]:
                u2, kp2, des2 = fdict[n2]
                inl, ngood, H = _sift_pair_homography(u1, kp1, des1, u2, kp2, des2)
                if inl > best_inl:
                    best_inl, best_good, best_mode, best_H = inl, ngood, mode, H

            patch_ncc, patch_tf = (0.0, "none")
            if not args.skip_patch and (g1_grp == g2_grp or args.cross_group_patch):
                patch_ncc, patch_tf = _sliding_patch_ncc(
                    proc_gray[n1], proc_gray[n2], mask_scalebar=not args.no_mask_scalebar
                )

            rec: dict[str, Any] = {
                "panel_a": n1,
                "panel_b": n2,
                "sift_inliers": best_inl,
                "sift_good": best_good,
                "sift_mode": best_mode,
                "max_patch_ncc": round(patch_ncc, 4),
                "patch_mode": patch_tf,
                "flagged": best_inl >= args.min_inliers,
            }

            if best_inl >= args.min_inliers and best_H is not None:
                ev_name = f"evidence_{len(hits)}_{n1}_vs_{n2}_{best_mode}.png".replace("/", "_")
                ev_path = outdir / ev_name
                ov_pct, ov_ncc = _save_overlap_evidence(
                    ev_path, n1, im1, n2, im2, best_mode, best_H, upscale, best_inl, best_good, wound_mode=args.wound_mode
                )
                rec["overlap_pct"] = round(ov_pct, 1)
                rec["overlap_ncc"] = round(ov_ncc, 4)
                rec["evidence_image"] = str(ev_path)
                hits.append(rec)
                print(
                    f"[ALERT] {n1} vs {n2} ({best_mode}): inliers={best_inl}/{best_good}, "
                    f"overlap={ov_pct:.1f}%, overlap_NCC={ov_ncc:.4f} -> {ev_path.name}"
                )
            pair_results.append(rec)

    # Save overview zoom grid
    n_p = len(panels)
    ncols = min(5, max(1, n_p))
    nrows = math.ceil(n_p / ncols)
    fig, axes = plt.subplots(nrows, ncols, figsize=(3.6 * ncols, 3.2 * nrows))
    axes_flat = np.array(axes).reshape(-1)
    for idx, (name, img, _) in enumerate(panels):
        vis = proc_gray[name] if args.wound_mode else cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
        axes_flat[idx].imshow(vis, cmap="gray" if args.wound_mode else None)
        sc = self_clones[name]
        title = f"{name}" + (f" [self-clone={sc}]" if sc >= 6 else "")
        axes_flat[idx].set_title(title, fontsize=9)
        axes_flat[idx].axis("off")
    for idx in range(n_p, len(axes_flat)):
        axes_flat[idx].axis("off")
    plt.tight_layout()
    zoom_path = outdir / "panels_zoom.png"
    plt.savefig(str(zoom_path), dpi=150)
    plt.close(fig)

    report = {
        "panel_count": n_p,
        "wound_mode": args.wound_mode,
        "min_inliers": args.min_inliers,
        "flagged_pairs": hits,
        "self_clone_clusters": {k: v for k, v in self_clones.items() if v >= 5},
        "all_pairs": pair_results,
        "zoom_image": str(zoom_path),
    }
    rep_path = outdir / "panel_report.json"
    rep_path.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Panel audit done: {n_p} panels, {len(hits)} flagged pair(s). Report: {rep_path}")
    return 0


# ---------------------------------------------------------------------------
# 3. wb-audit
# ---------------------------------------------------------------------------
def _measure_wb_lanes(gray: np.ndarray, n_lanes: int) -> tuple[np.ndarray, float, float]:
    bg = float(np.percentile(np.vstack([gray[:2, :], gray[-2:, :]]), 85))
    inv = np.clip(bg - gray.astype(float), 0.0, None)
    w = gray.shape[1]
    lw = w / float(n_lanes)
    vals = []
    for l in range(n_lanes):
        x0 = int(l * lw + lw * 0.06)
        x1 = int((l + 1) * lw - lw * 0.06)
        vals.append(float(inv[:, x0:x1].sum()))
    sat_frac = float((gray <= 2).mean())
    return np.array(vals), bg, sat_frac


def cmd_wb_audit(args: argparse.Namespace) -> int:
    outdir = Path(args.out)
    outdir.mkdir(parents=True, exist_ok=True)

    strips: list[dict[str, Any]] = []
    if args.spec:
        spec_path = Path(args.spec)
        spec = json.loads(spec_path.read_text(encoding="utf-8"))
        img_map = _load_image_map(spec, spec_path.parent)
        for item in spec["strips"]:
            bgr = _crop_box(img_map[item["image"]], item.get("box"), trim=item.get("trim", 0))
            strips.append({
                "name": item["name"],
                "gray": cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY),
                "lanes": int(item.get("lanes", args.lanes)),
                "ref": item.get("ref"),
                "is_ref": bool(item.get("is_ref", False)),
            })
    elif args.strips:
        for raw in args.strips:
            p = Path(raw)
            bgr = _read_bgr(str(p))
            strips.append({
                "name": p.stem,
                "gray": cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY),
                "lanes": args.lanes,
                "ref": None,
                "is_ref": False,
            })
    else:
        raise ValueError("Provide either --spec or --strips")

    tf_map = {
        "orig": lambda x: x,
        "flipH": lambda x: cv2.flip(x, 1),
        "flipV": lambda x: cv2.flip(x, 0),
        "rot180": lambda x: cv2.rotate(x, cv2.ROTATE_180),
    }

    # 1. Pairwise WB strip comparison (aligned template match across 4 orientations)
    suspect_pairs = []
    pair_rows = []
    for i in range(len(strips)):
        for j in range(i + 1, len(strips)):
            a = strips[i]["gray"]
            b = strips[j]["gray"]
            n1, n2 = strips[i]["name"], strips[j]["name"]
            best = (-1.0, "orig", 0.0, 255.0, (0, 0))
            for tname, tf in tf_map.items():
                bt = cv2.resize(tf(b), (a.shape[1], a.shape[0]))
                th, tw = bt.shape
                py, px = max(2, th // 7), max(4, tw // 12)
                if th - 2 * py < 4 or tw - 2 * px < 8:
                    py, px = 1, 1
                tpl = bt[py:th - py, px:tw - px]
                res = cv2.matchTemplate(a, tpl, cv2.TM_CCOEFF_NORMED)
                _, mv, _, ml = cv2.minMaxLoc(res)
                if mv > best[0]:
                    dx, dy = ml[0] - px, ml[1] - py
                    M = np.float32([[1, 0, dx], [0, 1, dy]])
                    b_sh = cv2.warpAffine(bt, M, (tw, th))
                    ov_a = a[py:th - py, px:tw - px]
                    ov_b = b_sh[py:th - py, px:tw - px]
                    sv = float(ssim(ov_a, ov_b))
                    md = float(np.abs(ov_a.astype(float) - ov_b.astype(float)).mean())
                    best = (float(mv), tname, sv, md, (dx, dy))
            row = {
                "strip_a": n1,
                "strip_b": n2,
                "aligned_ncc": round(best[0], 4),
                "ssim": round(best[2], 4),
                "mean_abs_diff": round(best[3], 2),
                "transform": best[1],
                "shift_xy": list(best[4]),
                "suspect": bool(best[0] >= args.ncc_thresh and best[3] <= args.diff_thresh),
                "visual_review_needed": bool(best[0] >= args.ncc_thresh),
            }
            pair_rows.append(row)
            if best[0] >= args.ncc_thresh:
                suspect_pairs.append((strips[i], strips[j], row))
                tag = "SUSPECT" if row["suspect"] else "REVIEW"
                print(
                    f"[{tag}] {n1} vs {n2} ({best[1]}): NCC={best[0]:.4f}, SSIM={best[2]:.4f}, diff={best[3]:.2f}/255"
                )

    # 2. Densitometry, oversaturation, and vertical splice gradient check
    od_map: dict[str, np.ndarray] = {}
    strip_metrics = []
    for s in strips:
        g = s["gray"]
        od, bg, sat_frac = _measure_wb_lanes(g, s["lanes"])
        od_map[s["name"]] = od
        col_diff = np.abs(np.diff(g.astype(float), axis=1)).mean(axis=0)
        splice_ratio = float(col_diff.max() / (np.median(col_diff) + 1e-5))
        strip_metrics.append({
            "name": s["name"],
            "shape": list(g.shape),
            "lanes": s["lanes"],
            "bg_est": round(bg, 1),
            "oversaturated_pixel_pct": round(sat_frac * 100.0, 2),
            "raw_od": [round(float(v), 1) for v in od],
            "max_col_gradient_ratio": round(splice_ratio, 2),
            "ref": s["ref"],
        })

    # Compute normalized ratios relative to ref & Lane 1
    for m in strip_metrics:
        ref_name = m["ref"]
        od = od_map[m["name"]]
        if ref_name and ref_name in od_map and len(od_map[ref_name]) == len(od):
            ratio = od / (od_map[ref_name] + 1e-8)
            norm = ratio / (ratio[0] + 1e-8)
            m["ratio_norm_lane1"] = [round(float(v), 2) for v in norm]
            print(f"  Densitometry {m['name']} / {ref_name} (L1=1.0): {m['ratio_norm_lane1']}")

    # 3. Save full WB forensics figure
    n_s = len(strips)
    fig, axes = plt.subplots(n_s, 3, figsize=(15, max(3.0, 2.2 * n_s)))
    if n_s == 1:
        axes = np.array([axes])
    for idx, s in enumerate(strips):
        g = s["gray"]
        p_lo, p_hi = np.percentile(g, [1, 99])
        st = np.clip((g.astype(float) - p_lo) / (p_hi - p_lo + 1e-5) * 255.0, 0, 255).astype(np.uint8)
        cl = cv2.createCLAHE(clipLimit=4.0, tileGridSize=(4, 4)).apply(g)
        axes[idx, 0].imshow(g, cmap="gray", vmin=0, vmax=255)
        axes[idx, 0].set_title(f"{s['name']} (Original)")
        axes[idx, 1].imshow(st, cmap="gray", vmin=0, vmax=255)
        axes[idx, 1].set_title(f"{s['name']} (Contrast Stretched 1-99%)")
        axes[idx, 2].imshow(cl, cmap="turbo")
        axes[idx, 2].set_title(f"{s['name']} (CLAHE + Turbo)")
        for c in range(3):
            axes[idx, c].axis("off")
    plt.tight_layout()
    forensics_path = outdir / "wb_forensics.png"
    plt.savefig(str(forensics_path), dpi=150)
    plt.close(fig)

    # 4. Save suspect pair comparison figure (red-cyan overlay + abs diff)
    pairs_img_path = None
    if suspect_pairs:
        np_cnt = len(suspect_pairs)
        fig, axes = plt.subplots(np_cnt, 3, figsize=(14, max(3.0, 2.8 * np_cnt)))
        if np_cnt == 1:
            axes = np.array([axes])
        for idx, (s1, s2, row) in enumerate(suspect_pairs):
            a = s1["gray"]
            b = s2["gray"]
            bt = cv2.resize(tf_map[row["transform"]](b), (a.shape[1], a.shape[0]))
            dx, dy = row["shift_xy"]
            M = np.float32([[1, 0, dx], [0, 1, dy]])
            b_sh = cv2.warpAffine(bt, M, (a.shape[1], a.shape[0]))
            ov = np.zeros((a.shape[0], a.shape[1], 3), dtype=np.uint8)
            ov[:, :, 0] = a
            ov[:, :, 1] = b_sh
            ov[:, :, 2] = b_sh
            diff = np.abs(a.astype(int) - b_sh.astype(int)).astype(np.uint8)
            axes[idx, 0].imshow(np.vstack([a, np.full((3, a.shape[1]), 255, dtype=np.uint8), b_sh]), cmap="gray")
            axes[idx, 0].set_title(f"Top={s1['name']}, Bot={s2['name']} ({row['transform']})")
            axes[idx, 1].imshow(ov)
            axes[idx, 1].set_title(f"Overlay: NCC={row['aligned_ncc']:.4f}, SSIM={row['ssim']:.4f}")
            axes[idx, 2].imshow(diff, cmap="hot", vmin=0, vmax=50)
            axes[idx, 2].set_title(f"Abs Diff (mean={row['mean_abs_diff']:.2f}/255)")
            for c in range(3):
                axes[idx, c].axis("off")
        plt.tight_layout()
        pairs_img_path = outdir / "wb_suspect_pairs.png"
        plt.savefig(str(pairs_img_path), dpi=150)
        plt.close(fig)

    report = {
        "strip_count": n_s,
        "strips": strip_metrics,
        "suspect_pairs": [r for _, _, r in suspect_pairs],
        "forensics_image": str(forensics_path),
        "suspect_pairs_image": str(pairs_img_path) if pairs_img_path else None,
    }
    rep_path = outdir / "wb_report.json"
    rep_path.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"WB audit done: {n_s} strips, {len(suspect_pairs)} review pair(s). Report: {rep_path}")
    return 0


# ---------------------------------------------------------------------------
# 4. wound-gap
# ---------------------------------------------------------------------------
def cmd_wound_gap(args: argparse.Namespace) -> int:
    spec_path = Path(args.spec)
    spec = json.loads(spec_path.read_text(encoding="utf-8"))
    img_map = _load_image_map(spec, spec_path.parent)

    widths: dict[str, float] = {}
    details: dict[str, Any] = {}
    for item in spec["panels"]:
        crop = _crop_box(img_map[item["image"]], item.get("box"), trim=item.get("trim", 0))
        gray = cv2.cvtColor(crop, cv2.COLOR_BGR2GRAY)
        lines = _detect_vertical_black_lines(gray, thresh=args.thresh, min_frac=args.min_frac)
        centers = [float(np.mean(g)) for g in lines]
        if len(centers) == 2:
            gap = centers[1] - centers[0]
            widths[item["name"]] = gap
            details[item["name"]] = {"lines_x": [round(c, 1) for c in centers], "gap_px": round(gap, 1)}
            print(f"  {item['name']:18s}: lines={[round(c,1) for c in centers]}, gap={gap:.1f} px")
        else:
            details[item["name"]] = {"lines_x": [round(c, 1) for c in centers], "gap_px": None}
            print(f"  [WARN] {item['name']:18s}: expected 2 lines, found {len(centers)} ({centers})")

    rates = []
    for pair in spec.get("wound_pairs", []):
        w0 = widths.get(pair["t0"])
        w24 = widths.get(pair["t24"])
        rate = ((w0 - w24) / w0 * 100.0) if (w0 and w24 is not None and w0 > 0) else None
        rates.append({
            "group": pair["group"],
            "t0_px": round(w0, 1) if w0 else None,
            "t24_px": round(w24, 1) if w24 is not None else None,
            "healing_rate_pct": round(rate, 1) if rate is not None else None,
        })
        if rate is not None:
            print(f"  => {pair['group']:12s}: {w0:.1f}px -> {w24:.1f}px => Healing rate = {rate:.1f}%")

    report = {"panels": details, "healing_rates": rates}
    if args.out:
        out_path = Path(args.out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
        print(f"Wound gap report saved: {out_path}")
    return 0


# ---------------------------------------------------------------------------
# 5. bar-check
# ---------------------------------------------------------------------------
def cmd_bar_check(args: argparse.Namespace) -> int:
    im = _read_bgr(args.image)
    box = [int(v) for v in args.box.split(",")] if args.box else None
    sub = _crop_box(im, box)
    sg = cv2.cvtColor(sub, cv2.COLOR_BGR2GRAY)

    y_bot = int(np.argmax((sg < 80).sum(axis=1)))
    x_col = int(np.argmax((sg < 80).sum(axis=0)))
    dark_ys = np.where(sg[:, x_col] < 100)[0]
    y_top = int(dark_ys[0])
    span = max(1, y_bot - y_top)

    scan_row = max(y_top + 1, y_bot - 15)
    xs = np.where(sg[scan_row, x_col + 5:] < 235)[0] + x_col + 5
    bars = []
    for x in xs:
        if not bars or x > bars[-1][-1] + 2:
            bars.append([int(x)])
        else:
            bars[-1].append(int(x))
    bars = [b for b in bars if len(b) >= 6]

    labels = [s.strip() for s in args.labels.split(",")] if args.labels else [f"Bar{i+1}" for i in range(len(bars))]
    results = []
    for idx, b in enumerate(bars):
        xc = int(np.mean(b))
        col_l = sg[:y_bot - 1, b[min(2, len(b) - 1)]]
        col_r = sg[:y_bot - 1, b[max(0, len(b) - 3)]]

        def _find_top(col_arr: np.ndarray) -> int:
            y = y_bot - 2
            while y > y_top and col_arr[y] < 240:
                y -= 1
            return y + 1

        top_y = min(_find_top(col_l), _find_top(col_r))
        err_y = top_y
        for y in range(top_y - 1, max(y_top, top_y - 50), -1):
            if sg[y, max(0, xc - 1):xc + 2].min() < 235:
                err_y = y
            elif y > 1 and sg[y - 1, max(0, xc - 1):xc + 2].min() >= 235:
                break

        val = (y_bot - top_y) / span * args.ymax
        sd = (top_y - err_y) / span * args.ymax
        lbl = labels[idx] if idx < len(labels) else f"Bar{idx+1}"
        rec = {"label": lbl, "value": round(val, 3), "error_bar": round(sd, 3)}
        if idx > 0 and args.n >= 2:
            m0, s0 = results[0]["value"], max(results[0]["error_bar"], 1e-3)
            t_stat, p_val = stats.ttest_ind_from_stats(m0, s0, args.n, val, max(sd, 1e-3), args.n, equal_var=True)
            rec["approx_p_vs_bar1"] = round(float(p_val), 4)
        results.append(rec)
        p_str = f", approx_p={rec['approx_p_vs_bar1']}" if "approx_p_vs_bar1" in rec else ""
        print(f"  {lbl:10s}: value ≈ {val:.3f}, err ≈ {sd:.3f}{p_str}")

    if args.out:
        out_path = Path(args.out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(results, indent=2, ensure_ascii=False), encoding="utf-8")
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="Biomedical paper figure integrity audit CLI")
    sub = p.add_subparsers(dest="cmd", required=True)

    g = sub.add_parser("grid", help="Draw coordinate grid on an image")
    g.add_argument("image")
    g.add_argument("--out", required=True)
    g.add_argument("--step", type=int, default=50)
    g.set_defaults(func=cmd_grid)

    po = sub.add_parser("panel-overlap", help="Detect duplication, overlap, flip/rotate, and self-cloning")
    po.add_argument("--spec", help="JSON spec listing images and panel boxes")
    po.add_argument("--images", nargs="+", help="Direct list of pre-cropped panel image files")
    po.add_argument("--out", required=True, help="Output directory")
    po.add_argument("--wound-mode", action="store_true", help="Remove vertical black lines + CLAHE for low-contrast wound assays")
    po.add_argument("--no-mask-scalebar", action="store_true")
    po.add_argument("--upscale", type=float, default=2.0)
    po.add_argument("--min-inliers", type=int, default=8)
    po.add_argument("--skip-patch", action="store_true")
    po.add_argument("--cross-group-patch", action="store_true")
    po.set_defaults(func=cmd_panel_overlap)

    wb = sub.add_parser("wb-audit", help="Western blot duplication, splicing, oversaturation, and densitometry audit")
    wb.add_argument("--spec", help="JSON spec listing images and WB strip boxes")
    wb.add_argument("--strips", nargs="+", help="Direct list of pre-cropped WB strip files")
    wb.add_argument("--lanes", type=int, default=4, help="Default lane count when using --strips")
    wb.add_argument("--ncc-thresh", type=float, default=0.92)
    wb.add_argument("--diff-thresh", type=float, default=8.0, help="Mean pixel abs diff threshold for strong duplicate alert")
    wb.add_argument("--out", required=True, help="Output directory")
    wb.set_defaults(func=cmd_wb_audit)

    wg = sub.add_parser("wound-gap", help="Measure scratch black-line gaps and compute healing rates")
    wg.add_argument("--spec", required=True)
    wg.add_argument("--thresh", type=int, default=65)
    wg.add_argument("--min-frac", type=float, default=0.45)
    wg.add_argument("--out", help="Optional output JSON path")
    wg.set_defaults(func=cmd_wound_gap)

    bc = sub.add_parser("bar-check", help="Estimate bar chart values and approximate t-tests vs Bar 1")
    bc.add_argument("image")
    bc.add_argument("--box", help="Crop box x1,y1,x2,y2")
    bc.add_argument("--ymax", type=float, required=True)
    bc.add_argument("--labels", help="Comma-separated bar labels")
    bc.add_argument("--n", type=int, default=3)
    bc.add_argument("--out", help="Optional output JSON path")
    bc.set_defaults(func=cmd_bar_check)

    return p


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    sys.exit(main())
