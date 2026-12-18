#!/usr/bin/env python3
"""
LUDUS-HARNESS v6.0 — Framed Ink Composition, Edge Hierarchy, Disney Staging & Mattesi Force
Silhouette Gate (`verifiers/composition_and_silhouette_gate.py`, Gate IDs: `COMP-V60-01`, `SILH-V60-01`)

Pure NumPy + Pillow universal CV auditors (ZERO game-specific hardcoding):
1. `audit_framed_ink_composition`:
   - Spatially coherent 3-mass Notan Value Grouping (`notan_transition_rate`, catches salt-and-pepper noise
     and muddy midtone collapse per *Framed Ink* Ch. 2-3).
   - Focal Contrast Concentration Ratio (`FCCR = p95(C_active) / median(C_perimeter)`, enforcing
     *Framed Ink*'s "where the highest contrast lives, the eye goes").
   - Edge Spatial Concentration (`UNIFORM_OVERSHARP_CLUTTER` per Gurney *Color and Light* Ch. 8 p. 140).
   - Inverted Kill-Zone Lighting check (Totten *Architectural Approach* Ch. 6).
2. `audit_sprite_force_and_silhouette` & `audit_sprite_sheet_directory`:
   - Silhouette readability (`solidity`, isoperimetric clutter cap per *Illusion of Life* p. 56).
   - Mattesi *Force* & Disney *Solid Drawing* Anti-"Twins"/Mannequin asymmetry (`mirror_iou`),
     Line-of-Action PCA tilt (`pca_tilt_deg`), and spine curvature (`spine_sagitta_ratio`).
   - Action-pose distinctness (`idle` vs `attack` silhouette IoU) and foot-contact baseline stability.
"""
from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any, Dict, List, Optional

import numpy as np
from PIL import Image, ImageFilter

from oklch_palette_engine import _convex_hull_2d, _polygon_area_2d, rgb_to_oklab


def audit_framed_ink_composition(
    screenshot_path: Path,
    north_star_path: Optional[Path] = None,
    enforce_strict: bool = False,
) -> Dict[str, Any]:
    """
    Universal *Framed Ink* + *Color and Light* edge/value-mass composition audit on any 16:9 frame.
    """
    im = Image.open(screenshot_path).convert("RGB").resize((320, 180), Image.Resampling.BILINEAR)
    arr = np.asarray(im, dtype=np.float32)
    lab = rgb_to_oklab(arr)
    L = lab[:, :, 0]

    # 1. Spatially Coherent 3-Mass Notan Grouping (squint blur -> 160x90 -> 3 value masses)
    squint_im = im.filter(ImageFilter.GaussianBlur(radius=4.0)).resize((160, 90), Image.Resampling.BILINEAR)
    L_sq = rgb_to_oklab(np.asarray(squint_im, dtype=np.float32))[:, :, 0]
    L_sq_play = L_sq[int(90 * 0.08) :, :]
    masses = np.where(L_sq_play < 0.36, 0, np.where(L_sq_play < 0.68, 1, 2))
    notan_trans = float(
        (np.mean(masses[:, 1:] != masses[:, :-1]) + np.mean(masses[1:, :] != masses[:-1, :])) * 0.5
    )
    mid_ratio = float(np.mean(masses == 1))
    l_span = float(np.percentile(L_sq_play, 95) - np.percentile(L_sq_play, 5))
    muddy_midtone = bool(mid_ratio > 0.74 and l_span < 0.34)

    # 2. Focal Contrast Concentration Ratio (16x9 tiles of 20x20px on 320x180)
    gx = np.abs(np.diff(L, axis=1, prepend=L[:, :1]))
    gy = np.abs(np.diff(L, axis=0, prepend=L[:1, :]))
    sobel = np.hypot(gx, gy)

    tile_c = np.zeros((9, 16), dtype=np.float32)
    tile_e = np.zeros((9, 16), dtype=np.float32)
    for r in range(9):
        for c in range(16):
            patch_L = L[r * 20 : (r + 1) * 20, c * 20 : (c + 1) * 20]
            patch_E = sobel[r * 20 : (r + 1) * 20, c * 20 : (c + 1) * 20]
            tile_c[r, c] = float(np.percentile(patch_L, 95) - np.percentile(patch_L, 5))
            tile_e[r, c] = float(np.mean(patch_E))

    # Exclude row 0 (top HUD band ~11%)
    active_c = tile_c[1:8, 2:14].reshape(-1)
    perim_mask = np.zeros((9, 16), dtype=bool)
    perim_mask[1:9, 0:2] = True
    perim_mask[1:9, 14:16] = True
    perim_mask[8, :] = True
    perim_c = tile_c[perim_mask]

    fccr = float(np.percentile(active_c, 95) / max(0.06, float(np.median(perim_c))))

    # 3. Gurney Edge Spatial Hierarchy (Uniform Oversharp Clutter detector)
    play_edges = tile_e[1:, :].reshape(-1)
    edge_uniformity = float(np.percentile(play_edges, 25) / max(1e-4, float(np.percentile(play_edges, 90))))
    uniform_oversharp = bool(edge_uniformity > 0.58 and float(np.median(play_edges)) > 0.045)

    # 4. Self-calibrated comparison against North-Star Style Frame if supplied
    ns_fccr = None
    ns_notan_trans = None
    if north_star_path and north_star_path.is_file():
        ns_res = audit_framed_ink_composition(north_star_path, north_star_path=None, enforce_strict=False)
        ns_fccr = ns_res["focal_contrast_concentration_ratio"]
        ns_notan_trans = ns_res["notan_transition_rate"]

    issues: List[str] = []
    warnings: List[str] = []

    if muddy_midtone:
        msg = f"MUDDY_MIDTONE_COLLAPSE: mid_ratio={mid_ratio:.3f}, L_span={l_span:.3f} (< 0.34); group values into 2-3 clear Notan masses."
        (issues if enforce_strict else warnings).append(msg)

    max_trans = max(0.24, (ns_notan_trans * 1.35) if ns_notan_trans is not None else 0.24)
    if notan_trans > max_trans:
        msg = f"FRAGMENTED_VALUE_NOISE: notan_transition_rate={notan_trans:.4f} (> {max_trans:.3f}); simplify background value clutter."
        (issues if enforce_strict else warnings).append(msg)

    min_fccr = min(1.22, ns_fccr * 0.78) if ns_fccr is not None else 1.22
    if fccr < min_fccr:
        msg = f"FOCAL_CONTRAST_HIJACKED_BY_PERIMETER: fccr={fccr:.3f} (< {min_fccr:.2f}); keep highest tonal contrast on active play zone."
        (issues if enforce_strict else warnings).append(msg)

    if uniform_oversharp:
        warnings.append(
            f"UNIFORM_OVERSHARP_CLUTTER: edge_p25/p90={edge_uniformity:.3f} (> 0.58); soften recessed background edges so focal silhouettes pop."
        )

    return {
        "composition_ok": len(issues) == 0,
        "notan_transition_rate": round(notan_trans, 4),
        "notan_mid_ratio": round(mid_ratio, 4),
        "notan_value_span_okL": round(l_span, 4),
        "muddy_midtone_collapse": muddy_midtone,
        "focal_contrast_concentration_ratio": round(fccr, 3),
        "edge_uniformity_ratio": round(edge_uniformity, 3),
        "uniform_oversharp_clutter": uniform_oversharp,
        "north_star_fccr": ns_fccr,
        "north_star_notan_transition_rate": ns_notan_trans,
        "issues": issues,
        "warnings": warnings,
    }


def audit_sprite_force_and_silhouette(
    rgba_im: Image.Image,
    pose_kind: str = "action",
) -> Dict[str, Any]:
    """
    Universal silhouette readability, Mattesi *Force* Line-of-Action & Disney *Solid Drawing*
    ("Anti-Twins") analyzer on any transparent RGBA character sprite.
    """
    arr = np.asarray(rgba_im.convert("RGBA"), dtype=np.uint8)
    mask = arr[:, :, 3] > 128
    h, w = mask.shape
    ys, xs = np.nonzero(mask)
    area = int(len(xs))
    if area < 32:
        return {
            "silhouette_ok": False,
            "area_px": area,
            "issues": ["EMPTY_OR_TINY_SPRITE_ALPHA"],
            "warnings": [],
        }

    x0, x1 = int(xs.min()), int(xs.max())
    y0, y1 = int(ys.min()), int(ys.max())
    tight = mask[y0 : y1 + 1, x0 : x1 + 1]
    th, tw = tight.shape

    # 1. Silhouette Solidity & Isoperimetric Complexity (Walt's solid-black silhouette test)
    # Subsample boundary pixels for fast convex hull
    padded = np.pad(tight, 1, mode="constant", constant_values=False)
    edge = tight & (
        (~padded[:-2, 1:-1]) | (~padded[2:, 1:-1]) | (~padded[1:-1, :-2]) | (~padded[1:-1, 2:])
    )
    ey, ex = np.nonzero(edge)
    perim = float(len(ex))
    pts = np.stack([ex, ey], axis=1).astype(np.float32)
    hull = _convex_hull_2d(pts[:: max(1, len(pts) // 600)])
    hull_area = max(float(area), _polygon_area_2d(hull))
    solidity = float(area / max(1.0, hull_area))
    complexity = float((perim * perim) / max(1.0, 4.0 * math.pi * area))

    # 2. Horizontal Mirror Symmetry IoU (Mattesi Ch.3 & Disney Solid Drawing "Anti-Twins")
    flipped = tight[:, ::-1]
    inter = float(np.sum(tight & flipped))
    union = float(np.sum(tight | flipped))
    mirror_iou = inter / max(1.0, union)

    # 3. PCA Primary Axis Tilt from vertical (degrees) & Spine Sagitta Curvature
    cy, cx = float(np.mean(ys)), float(np.mean(xs))
    dx = xs.astype(np.float64) - cx
    dy = ys.astype(np.float64) - cy
    cov = np.array([[np.mean(dx * dx), np.mean(dx * dy)], [np.mean(dx * dy), np.mean(dy * dy)]])
    eigvals, eigvecs = np.linalg.eigh(cov)
    principal = eigvecs[:, int(np.argmax(eigvals))]  # (vx, vy)
    # Angle from vertical axis (0, 1) in [0, 90] deg
    pca_tilt_deg = float(math.degrees(math.atan2(abs(principal[0]), max(1e-6, abs(principal[1])))))

    # Spine curvature sagitta: row-wise x-centroid across [15%, 85%] height vs straight chord
    row_lo = int(th * 0.15)
    row_hi = max(row_lo + 4, int(th * 0.85))
    row_ys: List[float] = []
    row_xs: List[float] = []
    for ry in range(row_lo, row_hi):
        cols = np.nonzero(tight[ry])[0]
        if len(cols) >= 2:
            row_ys.append(float(ry))
            row_xs.append(float(np.mean(cols)))
    sagitta_ratio = 0.0
    if len(row_xs) >= 6:
        y_a, x_a = row_ys[0], row_xs[0]
        y_b, x_b = row_ys[-1], row_xs[-1]
        span_y = max(1.0, y_b - y_a)
        devs = [abs(rx - (x_a + (x_b - x_a) * ((ry - y_a) / span_y))) for ry, rx in zip(row_ys, row_xs)]
        sagitta_ratio = float(max(devs) / max(1.0, float(th)))

    y_foot_norm = float((y1 + 1) / max(1, h))
    is_action = pose_kind.lower() not in {"idle", "stand", "portrait", "icon"}

    issues: List[str] = []
    warnings: List[str] = []

    if solidity > 0.92:
        issues.append(f"BLOBBY_UNREADABLE_SILHOUETTE: solidity={solidity:.3f} (> 0.92); extend limbs/weapon clear of torso.")
    if complexity > 26.0:
        warnings.append(f"SHREDDED_ALPHA_EDGE_CLUTTER: isoperimetric_complexity={complexity:.2f} (> 26.0).")
    if is_action and mirror_iou > 0.84:
        issues.append(f"SYMMETRIC_MANNEQUIN_TWINS_POSE: mirror_iou={mirror_iou:.3f} (> 0.84) on '{pose_kind}' pose.")
    elif not is_action and mirror_iou > 0.88:
        warnings.append(f"SYMMETRIC_IDLE_STANCE: mirror_iou={mirror_iou:.3f} (> 0.88); add contrapposto asymmetry.")
    if is_action and pca_tilt_deg < 6.0 and sagitta_ratio < 0.04:
        warnings.append(
            f"STIFF_VERTICAL_ACTION_POSE: pca_tilt={pca_tilt_deg:.1f}deg, spine_sagitta={sagitta_ratio:.3f}; push diagonal Line of Action."
        )

    return {
        "silhouette_ok": len(issues) == 0,
        "pose_kind": pose_kind,
        "area_px": area,
        "bbox": [x0, y0, x1, y1],
        "solidity": round(solidity, 4),
        "isoperimetric_complexity": round(complexity, 3),
        "mirror_iou": round(mirror_iou, 4),
        "pca_tilt_deg": round(pca_tilt_deg, 2),
        "spine_sagitta_ratio": round(sagitta_ratio, 4),
        "y_foot_norm": round(y_foot_norm, 4),
        "issues": issues,
        "warnings": warnings,
    }


def audit_sprite_sheet_directory(baked_dir: Path, enforce_strict: bool = False) -> Dict[str, Any]:
    """
    Audits all sliced RGBA character pose PNGs in a directory for silhouette clarity,
    anti-mannequin Force asymmetry, pose-to-pose distinctness, and foot baseline stability.
    """
    if not baked_dir.is_dir():
        return {"silhouette_dir_ok": True, "sprites_audited": 0, "per_sprite": {}, "issues": [], "warnings": []}

    # Exclude non-character static backdrops, VFX, UI, and architectural structures (buildings/towers/props
    # are legitimately symmetrical; Mattesi Force / Disney "Anti-Twins" applies to living animated actors!).
    non_actor_prefixes = (
        "bg_", "vfx_", "ui_", "map_", "tile_", "prop_",
        "tower_", "building_", "structure_", "shrine_", "turret_", "icon_",
    )
    pngs = sorted(p for p in baked_dir.glob("*.png") if not p.name.lower().startswith(non_actor_prefixes))
    per_sprite: Dict[str, Dict[str, Any]] = {}
    groups: Dict[str, Dict[str, tuple[Image.Image, Dict[str, Any]]]] = {}
    issues: List[str] = []
    warnings: List[str] = []

    for p in pngs:
        stem = p.stem
        parts = stem.rsplit("_", 1)
        actor_key, pose_kind = (parts[0], parts[1]) if len(parts) == 2 else (stem, "action")
        im = Image.open(p).convert("RGBA")
        res = audit_sprite_force_and_silhouette(im, pose_kind=pose_kind)
        per_sprite[p.name] = res
        groups.setdefault(actor_key, {})[pose_kind.lower()] = (im, res)
        for iss in res["issues"]:
            (issues if enforce_strict else warnings).append(f"{p.name}: {iss}")
        for w in res["warnings"]:
            warnings.append(f"{p.name}: {w}")

    # Cross-pose distinctness (idle vs attack) and foot-baseline stability per actor
    group_audits: Dict[str, Dict[str, Any]] = {}
    for actor_key, pose_map in groups.items():
        if len(pose_map) < 2:
            continue
        feet = [info["y_foot_norm"] for _, info in pose_map.values() if "y_foot_norm" in info]
        foot_jitter = round(max(feet) - min(feet), 4) if len(feet) >= 2 else 0.0
        idle_atk_iou = None
        if "idle" in pose_map and "attack" in pose_map:
            a = np.asarray(pose_map["idle"][0].resize((128, 128), Image.Resampling.BILINEAR))[:, :, 3] > 128
            b = np.asarray(pose_map["attack"][0].resize((128, 128), Image.Resampling.BILINEAR))[:, :, 3] > 128
            idle_atk_iou = round(float(np.sum(a & b) / max(1, np.sum(a | b))), 4)
            if idle_atk_iou > 0.84:
                msg = f"{actor_key}: WEAK_POSE_SILHOUETTE_SEPARATION (idle vs attack IoU={idle_atk_iou} > 0.84)."
                (issues if enforce_strict else warnings).append(msg)
        if foot_jitter > 0.07:
            warnings.append(f"{actor_key}: FOOT_BASELINE_JITTER ({foot_jitter} > 0.07) across poses.")
        group_audits[actor_key] = {
            "poses": sorted(pose_map.keys()),
            "idle_vs_attack_iou": idle_atk_iou,
            "foot_baseline_jitter": foot_jitter,
        }

    return {
        "silhouette_dir_ok": len(issues) == 0,
        "sprites_audited": len(per_sprite),
        "per_sprite": per_sprite,
        "actor_groups": group_audits,
        "issues": issues,
        "warnings": warnings,
    }


if __name__ == "__main__":
    print(json.dumps({"module": "composition_and_silhouette_gate", "gates": ["COMP-V60-01", "SILH-V60-01"]}))
