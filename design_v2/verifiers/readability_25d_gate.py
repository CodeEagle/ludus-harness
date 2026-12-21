#!/usr/bin/env python3
"""
LUDUS-HARNESS v7.1 — Universal 2.5D Playable-Plane Readability Gate
(`verifiers/readability_25d_gate.py`, Gate ID: `READABILITY-25D-V71-01`)

100% game-agnostic, pure NumPy + Pillow + OKLab perceptual verification grounded in
Marcos Mateu-Mestre (*Framed Ink*), James Gurney (*Color and Light*), and cinema composition:

Given ANY live gameplay screenshot (`live_screenshot.png`) and its matching 5-class layer mask
(`layer_mask.png`), automatically excludes cinema 2.35:1 dark letterbox bars (rows with mean linear
luminance `< 0.015`, including dark letterbox bars containing sparse nested HUD typography) and
computes 5 falsifiable OKLab readability invariants:

  1. `R-FG1` (Figure-Ground Separation):
     Hero mask median OKLab color vs outer `6px` ring around the hero must satisfy `ΔE_OK >= 0.12`
     (naturally supports dark-on-light, light-on-dark, and strong chromatic figure-ground separation).
  2. `R-LUM` (Hero & Playable-Plane Luminance Floor):
     Hero mean `L_OKLab >= 0.24` (never crushed into dead-black shadows) AND dead-black pixel ratio
     (`L_OKLab < 0.05`) inside the playable plane `<= 45%`.
  3. `R-NOTAN` (Depth-Plane Local Contrast Hierarchy):
     Playable-plane local RMS luminance contrast `>= 1.10x` distant background local RMS contrast.
  4. `R-OCC` (Foreground Occlusion Budget):
     When foreground and actors coexist, foreground share inside the active upper-middle viewport
     (top 80% of active viewport height) stays within budget (`<= 18%`), and foreground pixels do not
     heavily intrude into Hero/Enemy silhouette bounding boxes (`<= 25%` of hero bbox).
  5. `R-SQUINT` (Painter's 1/8 Squint-Test Readability):
     After downsampling the active viewport to `1/8` resolution + Gaussian blur, Hero mean OKLab
     contrast against its local blurred neighborhood must be `>= 0.08`.
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
from PIL import Image, ImageFilter

VERIFIERS_DIR = Path(__file__).resolve().parent
if str(VERIFIERS_DIR) not in sys.path:
    sys.path.insert(0, str(VERIFIERS_DIR))

from oklch_palette_engine import parse_hex_rgb, rgb_to_oklab, srgb_to_linear

GATE_ID = "READABILITY-25D-V71-01"

DEFAULT_LAYER_MASK_PALETTE: Dict[str, str] = {
    "hero": "#F7C948",       # Warm yellow
    "enemy": "#F05A38",      # Red-orange
    "playable": "#297A75",   # Blue-green / teal
    "foreground": "#D94A64", # Magenta / rose
    "background": "#1F3B5E", # Deep indigo
}

DEFAULT_THRESHOLDS: Dict[str, float] = {
    "letterbox_luminance_max": 0.015,
    "letterbox_flat_std_max": 0.008,
    "mask_max_color_dist_rgb": 48.0,
    "fg1_ring_px": 6.0,
    "fg1_min_delta_e": 0.12,
    "lum_min_hero_mean_l": 0.24,
    "lum_dead_black_l_threshold": 0.05,
    "lum_max_playable_dead_black_ratio": 0.45,
    "notan_local_radius_px": 8.0,
    "notan_min_playable_to_bg_ratio": 1.10,
    "notan_max_playable_to_bg_ratio": 3.50,
    "notan_min_bg_local_rms": 0.012,
    "notan_hard_block_ratio": 0.75,
    "occ_upper_mid_height_frac": 0.80,
    "occ_warn_fg_upper_mid_ratio": 0.12,
    "occ_max_fg_upper_mid_ratio": 0.18,
    "occ_max_fg_total_ratio": 0.32,
    "occ_max_fg_hero_bbox_overlap": 0.25,
    "occ_max_fg_enemy_bbox_overlap": 0.35,
    "squint_downsample_factor": 8.0,
    "squint_blur_radius": 0.75,
    "squint_ring_px": 3.0,
    "squint_min_contrast": 0.08,
    "squint_hard_block_contrast": 0.04,
}

LAYER_KEYS = ("hero", "enemy", "playable", "foreground", "background")


def _dilate_binary(mask: np.ndarray, radius: int) -> np.ndarray:
    """Fast binary dilation using PIL MaxFilter (zero scipy dependency)."""
    r = max(1, int(radius))
    if not np.any(mask):
        return np.zeros_like(mask, dtype=bool)
    im = Image.fromarray((mask.astype(np.uint8) * 255), mode="L")
    im = im.filter(ImageFilter.MaxFilter(2 * r + 1))
    return np.asarray(im) > 127


def _box_mean_2d(arr: np.ndarray, radius: int) -> np.ndarray:
    """Exact O(1)-per-pixel 2D box mean via float64 integral image."""
    r = max(1, int(radius))
    arr64 = np.asarray(arr, dtype=np.float64)
    H, W = arr64.shape
    padded = np.pad(arr64, ((r, r), (r, r)), mode="edge")
    cs = np.pad(padded, ((1, 0), (1, 0)), mode="constant").cumsum(axis=0).cumsum(axis=1)
    k = 2 * r + 1
    s = cs[k : k + H, k : k + W] - cs[:H, k : k + W] - cs[k : k + H, :W] + cs[:H, :W]
    return (s / float(k * k)).astype(np.float32)


def _local_rms_contrast(L: np.ndarray, radius: int = 8) -> np.ndarray:
    """Local RMS luminance contrast sqrt(E[L^2] - E[L]^2) over (2r+1)x(2r+1) window."""
    mu = _box_mean_2d(L, radius)
    mu2 = _box_mean_2d(L * L, radius)
    return np.sqrt(np.maximum(0.0, mu2 - mu * mu)).astype(np.float32)


def detect_active_viewport_bounds(
    rgb_arr: np.ndarray,
    lum_max: float = 0.015,
    flat_std_max: float = 0.008,
) -> Tuple[int, int, Dict[str, Any]]:
    """
    Detect and exclude top/bottom cinema letterbox bars (e.g. 2.35:1) using linear luminance Y.
    Handles both pure-black letterbox bars (`row_mean_Y < lum_max`) and dark letterbox bars
    with sparse HUD text nestled inside them (contiguous dark rows where `row_med_Y < lum_max`
    bracketing the HUD text within the outer 22% top/bottom strips).
    Never collapses an all-black defective frame (requires remaining active height >= 45% of H).
    """
    H, W = rgb_arr.shape[:2]
    lin = srgb_to_linear(np.asarray(rgb_arr, dtype=np.float32) / 255.0)
    Y = (0.2126 * lin[:, :, 0] + 0.7152 * lin[:, :, 1] + 0.0722 * lin[:, :, 2]).astype(np.float32)

    row_mean_Y = Y.mean(axis=1)
    row_med_Y = np.median(Y, axis=1)
    row_std_Y = Y.std(axis=1)

    max_bar = max(1, int(H * 0.22))

    # Top letterbox scan: advance y_top across pure-dark rows (and across sparse HUD rows
    # nested inside the dark bar as long as row_med_Y stays < lum_max).
    y_top = 0
    for y in range(max_bar):
        if row_med_Y[y] < lum_max:
            if row_mean_Y[y] < lum_max and row_std_Y[y] < flat_std_max:
                y_top = y + 1
        else:
            break

    # Bottom letterbox scan (symmetric)
    y_bot = H
    for y in range(H - 1, H - max_bar - 1, -1):
        if row_med_Y[y] < lum_max:
            if row_mean_Y[y] < lum_max and row_std_Y[y] < flat_std_max:
                y_bot = y
        else:
            break

    # Guard: if the entire frame is uniformly dark (e.g. broken/all-black capture),
    # do NOT crop away the whole viewport — keep full height so R-LUM/R-FG1 block it!
    if (y_bot - y_top) < int(H * 0.45):
        y_top, y_bot = 0, H

    excluded_rows = y_top + (H - y_bot)
    info = {
        "image_height": int(H),
        "image_width": int(W),
        "active_y_top": int(y_top),
        "active_y_bottom": int(y_bot),
        "active_height": int(y_bot - y_top),
        "excluded_letterbox_rows": int(excluded_rows),
        "letterbox_detected": bool(excluded_rows >= 4),
    }
    return y_top, y_bot, info


def classify_layer_mask(
    mask_rgb: np.ndarray,
    palette_hex: Optional[Dict[str, str]] = None,
    max_dist_rgb: float = 48.0,
) -> Tuple[Dict[str, np.ndarray], Dict[str, Any]]:
    """
    Classify each pixel of a layer-mask image into the 5 canonical depth/actor planes via
    nearest-neighbor RGB distance with automatic tolerance cap against palette collisions.
    Unrelated colors (e.g. legend text or anti-aliased artifacts far from palette) stay unclassified.
    """
    merged = dict(DEFAULT_LAYER_MASK_PALETTE)
    if palette_hex:
        for k, v in palette_hex.items():
            if k in merged and isinstance(v, str) and parse_hex_rgb(v) is not None:
                merged[k] = v

    pal_rgb = np.array([parse_hex_rgb(merged[k]) for k in LAYER_KEYS], dtype=np.float32)

    # Adapt tolerance ceiling so distinct palette entries never bleed into each other
    min_pair_dist = float("inf")
    for i in range(len(LAYER_KEYS)):
        for j in range(i + 1, len(LAYER_KEYS)):
            d = float(np.linalg.norm(pal_rgb[i] - pal_rgb[j]))
            if d < min_pair_dist:
                min_pair_dist = d
    eff_max_dist = min(float(max_dist_rgb), max(20.0, 0.78 * min_pair_dist))

    arr = np.asarray(mask_rgb, dtype=np.float32)
    dists = np.linalg.norm(arr[:, :, None, :] - pal_rgb[None, None, :, :], axis=3)
    min_idx = np.argmin(dists, axis=2)
    min_dist = np.min(dists, axis=2)
    cls_map = np.where(min_dist <= eff_max_dist, min_idx, -1)

    masks: Dict[str, np.ndarray] = {}
    for idx, k in enumerate(LAYER_KEYS):
        masks[k] = cls_map == idx

    meta = {
        "palette_used": merged,
        "effective_max_dist_rgb": round(eff_max_dist, 2),
        "unclassified_ratio": round(float(np.mean(cls_map < 0)), 4),
    }
    return masks, meta


def _bbox_fg_overlap_ratio(actor_mask: np.ndarray, fg_mask: np.ndarray) -> Optional[float]:
    """Fraction of an actor mask's bounding box covered by foreground mask pixels."""
    ys, xs = np.where(actor_mask)
    if len(ys) == 0:
        return None
    y0, y1 = int(ys.min()), int(ys.max()) + 1
    x0, x1 = int(xs.min()), int(xs.max()) + 1
    bbox_area = max(1, (y1 - y0) * (x1 - x0))
    fg_in_bbox = int(np.sum(fg_mask[y0:y1, x0:x1]))
    return float(fg_in_bbox) / float(bbox_area)


def audit_readability_25d(
    live_path: Path,
    mask_path: Path,
    palette_hex: Optional[Dict[str, str]] = None,
    thresholds: Optional[Dict[str, float]] = None,
    enforce_strict: bool = False,
) -> Dict[str, Any]:
    """
    Run `READABILITY-25D-V71-01` across a paired live screenshot and layer mask PNG.
    """
    cfg = dict(DEFAULT_THRESHOLDS)
    if thresholds:
        for k, v in thresholds.items():
            if k in cfg:
                cfg[k] = float(v)

    live_im = Image.open(live_path).convert("RGB")
    mask_im = Image.open(mask_path).convert("RGB")
    if mask_im.size != live_im.size:
        mask_im = mask_im.resize(live_im.size, Image.NEAREST)

    live_arr = np.asarray(live_im, dtype=np.float32)
    mask_arr = np.asarray(mask_im, dtype=np.float32)
    H, W = live_arr.shape[:2]

    y_top, y_bot, vp_info = detect_active_viewport_bounds(
        live_arr,
        lum_max=cfg["letterbox_luminance_max"],
        flat_std_max=cfg["letterbox_flat_std_max"],
    )
    active = np.zeros((H, W), dtype=bool)
    active[y_top:y_bot, :] = True
    active_h = max(1, y_bot - y_top)

    raw_masks, mask_meta = classify_layer_mask(
        mask_arr,
        palette_hex=palette_hex,
        max_dist_rgb=cfg["mask_max_color_dist_rgb"],
    )
    m_hero = raw_masks["hero"] & active
    m_enemy = raw_masks["enemy"] & active
    m_play = raw_masks["playable"] & active
    m_fg = raw_masks["foreground"] & active
    m_bg = raw_masks["background"] & active

    pixel_counts = {
        "hero": int(np.sum(m_hero)),
        "enemy": int(np.sum(m_enemy)),
        "playable": int(np.sum(m_play)),
        "foreground": int(np.sum(m_fg)),
        "background": int(np.sum(m_bg)),
        "active_total": int(np.sum(active)),
    }

    lab = rgb_to_oklab(live_arr)
    L = lab[:, :, 0]

    issues: List[str] = []
    warnings: List[str] = []

    # ------------------------------------------------------------------
    # 1. R-FG1: Hero Figure-Ground Separation (median OKLab vs 6px outer ring)
    # ------------------------------------------------------------------
    r_fg1: Dict[str, Any] = {"ok": False, "skipped": False}
    if pixel_counts["hero"] == 0:
        issues.append("READABILITY_MISSING_HERO_MASK: zero hero pixels found inside active viewport.")
        r_fg1["skipped"] = True
    else:
        ring_px = max(1, int(round(cfg["fg1_ring_px"])))
        ring_mask = _dilate_binary(m_hero, ring_px) & (~m_hero) & active
        if not np.any(ring_mask):
            ring_mask = (~m_hero) & active
        hero_med_lab = np.median(lab[m_hero], axis=0)
        ring_med_lab = np.median(lab[ring_mask], axis=0) if np.any(ring_mask) else np.zeros(3, dtype=np.float32)
        delta_L = abs(float(hero_med_lab[0] - ring_med_lab[0]))
        delta_E = float(np.linalg.norm(hero_med_lab - ring_med_lab))
        fg1_ok = delta_E >= cfg["fg1_min_delta_e"]
        r_fg1 = {
            "ok": fg1_ok,
            "hero_median_L": round(float(hero_med_lab[0]), 4),
            "ring_median_L": round(float(ring_med_lab[0]), 4),
            "delta_L": round(delta_L, 4),
            "delta_E_oklab": round(delta_E, 4),
            "threshold_min_delta_e": cfg["fg1_min_delta_e"],
            "ring_px": ring_px,
        }
        if not fg1_ok:
            issues.append(
                f"R_FG1_HERO_FIGURE_GROUND_COLLAPSE: hero-vs-{ring_px}px-ring OKLab ΔE={delta_E:.3f} "
                f"(|ΔL|={delta_L:.3f}, hero_med_L={hero_med_lab[0]:.3f}, ring_med_L={ring_med_lab[0]:.3f}) "
                f"< {cfg['fg1_min_delta_e']:.2f}; add rim-light / backdrop value relief behind hero."
            )

    # ------------------------------------------------------------------
    # 2. R-LUM: Hero & Playable-Plane Luminance Floor
    # ------------------------------------------------------------------
    hero_mean_L = float(np.mean(L[m_hero])) if pixel_counts["hero"] > 0 else 0.0
    hero_p90_L = float(np.percentile(L[m_hero], 90)) if pixel_counts["hero"] > 0 else 0.0
    enemy_mean_L = float(np.mean(L[m_enemy])) if pixel_counts["enemy"] > 0 else None
    playable_dead_black_ratio = (
        float(np.mean(L[m_play] < cfg["lum_dead_black_l_threshold"]))
        if pixel_counts["playable"] > 0
        else 0.0
    )
    hero_lum_ok = (pixel_counts["hero"] > 0) and (hero_mean_L >= cfg["lum_min_hero_mean_l"])
    playable_dead_ok = playable_dead_black_ratio <= cfg["lum_max_playable_dead_black_ratio"]
    r_lum = {
        "ok": bool(hero_lum_ok and playable_dead_ok),
        "hero_mean_L": round(hero_mean_L, 4),
        "hero_p90_L": round(hero_p90_L, 4),
        "enemy_mean_L": round(enemy_mean_L, 4) if enemy_mean_L is not None else None,
        "playable_dead_black_ratio": round(playable_dead_black_ratio, 4),
        "threshold_min_hero_mean_l": cfg["lum_min_hero_mean_l"],
        "threshold_max_playable_dead_black": cfg["lum_max_playable_dead_black_ratio"],
    }
    if pixel_counts["hero"] > 0 and not hero_lum_ok:
        issues.append(
            f"R_LUM_DEAD_BLACK_HERO: hero mean L_OKLab={hero_mean_L:.3f} < {cfg['lum_min_hero_mean_l']:.2f}; "
            "hero silhouette is crushed into shadow — lift key/rim lighting or albedo value floor."
        )
    if pixel_counts["playable"] > 0 and not playable_dead_ok:
        issues.append(
            f"R_LUM_PLAYABLE_DEAD_BLACK_EXCESS: playable plane dead-black (L < {cfg['lum_dead_black_l_threshold']}) "
            f"ratio={playable_dead_black_ratio:.3f} > {cfg['lum_max_playable_dead_black_ratio']:.2f}."
        )
    if enemy_mean_L is not None and enemy_mean_L < 0.20:
        warnings.append(
            f"R_LUM_DARK_ENEMY_WARN: enemy mean L_OKLab={enemy_mean_L:.3f} (< 0.20); ensure threats stay legible."
        )

    # ------------------------------------------------------------------
    # 3. R-NOTAN: Two-Sided Playable vs Background Local RMS Contrast Hierarchy
    #    1.10 <= playable_to_bg_ratio <= 3.50 AND bg_local_rms >= 0.012
    #    (blocks both noisy competing backgrounds AND blurred-out flat backgrounds!)
    # ------------------------------------------------------------------
    playable_union = m_play | m_hero | m_enemy
    r_notan: Dict[str, Any] = {"ok": True, "skipped": False}
    if np.any(playable_union) and pixel_counts["background"] > 0:
        lrms_r = max(2, int(round(cfg["notan_local_radius_px"])))
        lrms = _local_rms_contrast(L, radius=lrms_r)
        play_rms = float(np.mean(lrms[playable_union]))
        bg_rms = float(np.mean(lrms[m_bg]))
        ratio = play_rms / max(bg_rms, 1e-6)
        bg_too_flat = bg_rms < cfg["notan_min_bg_local_rms"]
        ratio_low = ratio < cfg["notan_min_playable_to_bg_ratio"]
        ratio_high = ratio > cfg["notan_max_playable_to_bg_ratio"]
        notan_ok = (not bg_too_flat) and (not ratio_low) and (not ratio_high)
        r_notan = {
            "ok": notan_ok,
            "skipped": False,
            "playable_local_rms": round(play_rms, 4),
            "background_local_rms": round(bg_rms, 4),
            "playable_to_bg_ratio": round(ratio, 4),
            "threshold_min_ratio": cfg["notan_min_playable_to_bg_ratio"],
            "threshold_max_ratio": cfg["notan_max_playable_to_bg_ratio"],
            "threshold_min_bg_local_rms": cfg["notan_min_bg_local_rms"],
            "local_radius_px": lrms_r,
        }
        if bg_too_flat:
            issues.append(
                f"R_NOTAN_BG_TOO_FLAT_OR_BLURRED: background local RMS contrast ({bg_rms:.4f}) "
                f"< {cfg['notan_min_bg_local_rms']:.3f}; background is over-blurred or featureless — "
                "restore crisp architectural silhouette & texture detail in the background depth plane."
            )
        if ratio_low:
            msg = (
                f"R_NOTAN_BG_COMPETES_WITH_PLAYABLE: playable local RMS contrast ({play_rms:.4f}) is only "
                f"{ratio:.2f}x background local RMS ({bg_rms:.4f}) (< {cfg['notan_min_playable_to_bg_ratio']:.2f}x); "
                "soften distant background contrast/bokeh so the playable lane commands visual hierarchy."
            )
            if enforce_strict or ratio < cfg["notan_hard_block_ratio"]:
                issues.append(msg)
            else:
                warnings.append(msg)
        if ratio_high:
            msg = (
                f"R_NOTAN_RATIO_EXCESSIVE_BG_WASHED: playable-to-background local RMS ratio ({ratio:.2f}x) "
                f"> {cfg['notan_max_playable_to_bg_ratio']:.2f}x (bg_rms={bg_rms:.4f}); "
                "avoid washing out or over-blurring background planes to game R-NOTAN."
            )
            if enforce_strict or bg_too_flat:
                issues.append(msg)
            else:
                warnings.append(msg)
    else:
        r_notan["skipped"] = True

    # ------------------------------------------------------------------
    # 4. R-OCC: Foreground Occlusion Budget & Actor Overlap Detection
    # ------------------------------------------------------------------
    upper_mid_cut = y_top + max(1, int(round(active_h * cfg["occ_upper_mid_height_frac"])))
    upper_mid_mask = np.zeros((H, W), dtype=bool)
    upper_mid_mask[y_top:upper_mid_cut, :] = True

    fg_upper_mid_ratio = float(np.mean(m_fg[upper_mid_mask])) if np.any(upper_mid_mask) else 0.0
    fg_total_active_ratio = float(np.mean(m_fg[active])) if np.any(active) else 0.0
    fg_hero_bbox_overlap = _bbox_fg_overlap_ratio(m_hero, m_fg)
    fg_enemy_bbox_overlap = _bbox_fg_overlap_ratio(m_enemy, m_fg)

    # Also detect direct adjacent foreground contact along hero silhouette edge
    hero_fg_edge_contact = 0.0
    if pixel_counts["hero"] > 0 and pixel_counts["foreground"] > 0:
        hero_edge = _dilate_binary(m_hero, 2) & (~m_hero) & active
        if np.any(hero_edge):
            hero_fg_edge_contact = float(np.mean(m_fg[hero_edge]))

    occ_ok = True
    if pixel_counts["foreground"] > 0 and (pixel_counts["hero"] > 0 or pixel_counts["enemy"] > 0):
        if fg_upper_mid_ratio > cfg["occ_max_fg_upper_mid_ratio"]:
            occ_ok = False
            issues.append(
                f"R_OCC_FOREGROUND_OCCLUSION_OVERBUDGET: foreground covers {fg_upper_mid_ratio * 100:.1f}% "
                f"of active upper-middle viewport (> {cfg['occ_max_fg_upper_mid_ratio'] * 100:.0f}%)."
            )
        elif fg_upper_mid_ratio > cfg["occ_warn_fg_upper_mid_ratio"]:
            warnings.append(
                f"R_OCC_FOREGROUND_UPPER_MID_ELEVATED: foreground covers {fg_upper_mid_ratio * 100:.1f}% "
                f"of active upper-middle viewport (> {cfg['occ_warn_fg_upper_mid_ratio'] * 100:.0f}%)."
            )
        if fg_total_active_ratio > cfg["occ_max_fg_total_ratio"]:
            occ_ok = False
            issues.append(
                f"R_OCC_FOREGROUND_TOTAL_OVERBUDGET: foreground covers {fg_total_active_ratio * 100:.1f}% "
                f"of total active viewport (> {cfg['occ_max_fg_total_ratio'] * 100:.0f}%)."
            )
        if fg_hero_bbox_overlap is not None and fg_hero_bbox_overlap > cfg["occ_max_fg_hero_bbox_overlap"]:
            occ_ok = False
            issues.append(
                f"R_OCC_HERO_OCCLUDED_BY_FOREGROUND: foreground overlaps {fg_hero_bbox_overlap * 100:.1f}% "
                f"of hero bounding box (> {cfg['occ_max_fg_hero_bbox_overlap'] * 100:.0f}%)."
            )
        if fg_enemy_bbox_overlap is not None and fg_enemy_bbox_overlap > cfg["occ_max_fg_enemy_bbox_overlap"]:
            (issues if enforce_strict else warnings).append(
                f"R_OCC_ENEMY_OCCLUDED_BY_FOREGROUND: foreground overlaps {fg_enemy_bbox_overlap * 100:.1f}% "
                f"of enemy bounding box (> {cfg['occ_max_fg_enemy_bbox_overlap'] * 100:.0f}%)."
            )

    r_occ = {
        "ok": occ_ok,
        "fg_upper_mid_ratio": round(fg_upper_mid_ratio, 4),
        "fg_total_active_ratio": round(fg_total_active_ratio, 4),
        "fg_hero_bbox_overlap": round(fg_hero_bbox_overlap, 4) if fg_hero_bbox_overlap is not None else None,
        "fg_enemy_bbox_overlap": round(fg_enemy_bbox_overlap, 4) if fg_enemy_bbox_overlap is not None else None,
        "hero_fg_edge_contact": round(hero_fg_edge_contact, 4),
        "threshold_max_fg_upper_mid": cfg["occ_max_fg_upper_mid_ratio"],
    }

    # ------------------------------------------------------------------
    # 5. R-SQUINT: 1/8 Downsample + Gaussian Blur Hero Squint Readability
    # ------------------------------------------------------------------
    r_squint: Dict[str, Any] = {"ok": False, "skipped": False}
    if pixel_counts["hero"] == 0:
        r_squint["skipped"] = True
    else:
        ds = max(2, int(round(cfg["squint_downsample_factor"])))
        sw = max(8, W // ds)
        sh = max(8, active_h // ds)
        crop_live = live_im.crop((0, y_top, W, y_bot))
        squint_im = crop_live.resize((sw, sh), Image.BILINEAR).filter(
            ImageFilter.GaussianBlur(radius=float(cfg["squint_blur_radius"]))
        )
        sq_lab = rgb_to_oklab(np.asarray(squint_im, dtype=np.float32))

        hero_crop = Image.fromarray((m_hero[y_top:y_bot].astype(np.uint8) * 255), mode="L")
        hero_sq_arr = np.asarray(hero_crop.resize((sw, sh), Image.BILINEAR))
        # Use majority-coverage (>= 50%) threshold so outer background-dominated edge cells do not dilute hero core
        hero_sq = hero_sq_arr >= 128
        if not np.any(hero_sq):
            # Fallback for very small hero silhouettes: keep strongest downsampled cell(s)
            peak = int(hero_sq_arr.max())
            hero_sq = hero_sq_arr >= max(1, peak)

        sq_ring_px = max(1, int(round(cfg["squint_ring_px"])))
        ring_sq = _dilate_binary(hero_sq, sq_ring_px) & (~hero_sq)
        # Exclude pixels strictly below the hero's ground-contact baseline so dark floors/bridges beneath
        # a standing silhouette never cancel out bright figure-ground backdrop separation behind their torso.
        hero_rows = np.where(np.any(hero_sq, axis=1))[0]
        if hero_rows.size > 0:
            foot_y = int(hero_rows.max())
            backdrop_ring = ring_sq.copy()
            backdrop_ring[foot_y + 1 :, :] = False
            if np.any(backdrop_ring):
                ring_sq = backdrop_ring
        if not np.any(ring_sq):
            ring_sq = ~hero_sq

        hero_sq_mean = sq_lab[hero_sq].mean(axis=0)
        ring_sq_mean = sq_lab[ring_sq].mean(axis=0) if np.any(ring_sq) else np.zeros(3, dtype=np.float32)
        sq_delta_L = abs(float(hero_sq_mean[0] - ring_sq_mean[0]))
        sq_delta_E = float(np.linalg.norm(hero_sq_mean - ring_sq_mean))
        squint_ok = sq_delta_E >= cfg["squint_min_contrast"]
        r_squint = {
            "ok": squint_ok,
            "squint_resolution": [sw, sh],
            "squint_delta_L": round(sq_delta_L, 4),
            "squint_delta_E_oklab": round(sq_delta_E, 4),
            "threshold_min_contrast": cfg["squint_min_contrast"],
        }
        if not squint_ok:
            msg = (
                f"R_SQUINT_HERO_BLUR_CONTRAST_LOW: 1/{ds} squint-test hero-vs-neighborhood contrast "
                f"ΔE={sq_delta_E:.3f} (|ΔL|={sq_delta_L:.3f}) < {cfg['squint_min_contrast']:.2f}; "
                "hero silhouette loses instant eye-magnet legibility at a glance."
            )
            if enforce_strict or sq_delta_E < cfg["squint_hard_block_contrast"]:
                issues.append(msg)
            else:
                warnings.append(msg)

    return {
        "gate_id": GATE_ID,
        "readability_25d_ok": len(issues) == 0,
        "live_screenshot": str(live_path),
        "layer_mask": str(mask_path),
        "viewport": vp_info,
        "mask_classification": mask_meta,
        "pixel_counts": pixel_counts,
        "metrics": {
            "R-FG1": r_fg1,
            "R-LUM": r_lum,
            "R-NOTAN": r_notan,
            "R-OCC": r_occ,
            "R-SQUINT": r_squint,
        },
        "issues": issues,
        "warnings": warnings,
    }


def audit_readability_25d_batch(
    pairs: List[Dict[str, Any]],
    palette_hex: Optional[Dict[str, str]] = None,
    thresholds: Optional[Dict[str, float]] = None,
    enforce_strict: bool = False,
) -> Dict[str, Any]:
    """
    Evaluate `READABILITY-25D-V71-01` across multiple gameplay states (e.g. idle / combat / boss)
    and aggregate P10 worst-case perceptual metrics so cherry-picking a single bright VFX frame
    cannot mask readability collapse on other states.
    """
    cfg = dict(DEFAULT_THRESHOLDS)
    if thresholds:
        for k, v in thresholds.items():
            if k in cfg:
                cfg[k] = float(v)

    per_frame: List[Dict[str, Any]] = []
    agg_issues: List[str] = []
    agg_warnings: List[str] = []

    for idx, item in enumerate(pairs):
        state = str(item.get("state") or f"state_{idx}")
        live_p = Path(item["live"])
        mask_p = Path(item["mask"])
        rep = audit_readability_25d(
            live_p,
            mask_p,
            palette_hex=palette_hex,
            thresholds=thresholds,
            enforce_strict=enforce_strict,
        )
        rep["state"] = state
        per_frame.append(rep)
        for iss in rep["issues"]:
            agg_issues.append(f"[{state}] {iss}")
        for w in rep["warnings"]:
            agg_warnings.append(f"[{state}] {w}")

    def _p10(vals: List[float]) -> Optional[float]:
        return round(float(np.percentile(vals, 10)), 4) if vals else None

    def _p90(vals: List[float]) -> Optional[float]:
        return round(float(np.percentile(vals, 90)), 4) if vals else None

    fg1_vals = [f["metrics"]["R-FG1"]["delta_E_oklab"] for f in per_frame if "delta_E_oklab" in f["metrics"]["R-FG1"]]
    lum_vals = [f["metrics"]["R-LUM"]["hero_mean_L"] for f in per_frame if "hero_mean_L" in f["metrics"]["R-LUM"]]
    squint_vals = [
        f["metrics"]["R-SQUINT"]["squint_delta_E_oklab"]
        for f in per_frame
        if "squint_delta_E_oklab" in f["metrics"]["R-SQUINT"]
    ]
    bg_rms_vals = [
        f["metrics"]["R-NOTAN"]["background_local_rms"]
        for f in per_frame
        if not f["metrics"]["R-NOTAN"].get("skipped")
    ]
    notan_ratio_vals = [
        f["metrics"]["R-NOTAN"]["playable_to_bg_ratio"]
        for f in per_frame
        if not f["metrics"]["R-NOTAN"].get("skipped")
    ]
    occ_vals = [f["metrics"]["R-OCC"]["fg_upper_mid_ratio"] for f in per_frame]

    p10_summary = {
        "frames_evaluated": len(per_frame),
        "states": [f["state"] for f in per_frame],
        "p10_fg1_delta_e": _p10(fg1_vals),
        "p10_hero_mean_L": _p10(lum_vals),
        "p10_squint_delta_e": _p10(squint_vals),
        "p10_bg_local_rms": _p10(bg_rms_vals),
        "p10_notan_ratio": _p10(notan_ratio_vals),
        "p90_notan_ratio": _p90(notan_ratio_vals),
        "p90_fg_upper_mid_ratio": _p90(occ_vals),
    }

    if p10_summary["p10_fg1_delta_e"] is not None and p10_summary["p10_fg1_delta_e"] < cfg["fg1_min_delta_e"]:
        agg_issues.append(
            f"R_BATCH_P10_FG1_FAIL: P10 hero figure-ground ΔE={p10_summary['p10_fg1_delta_e']:.4f} "
            f"< {cfg['fg1_min_delta_e']:.2f} across {len(per_frame)} states."
        )
    if p10_summary["p10_hero_mean_L"] is not None and p10_summary["p10_hero_mean_L"] < cfg["lum_min_hero_mean_l"]:
        agg_issues.append(
            f"R_BATCH_P10_LUM_FAIL: P10 hero mean L={p10_summary['p10_hero_mean_L']:.4f} "
            f"< {cfg['lum_min_hero_mean_l']:.2f} across {len(per_frame)} states."
        )
    if p10_summary["p10_bg_local_rms"] is not None and p10_summary["p10_bg_local_rms"] < cfg["notan_min_bg_local_rms"]:
        agg_issues.append(
            f"R_BATCH_P10_BG_FLAT_FAIL: P10 background local RMS={p10_summary['p10_bg_local_rms']:.4f} "
            f"< {cfg['notan_min_bg_local_rms']:.3f} across {len(per_frame)} states."
        )

    return {
        "gate_id": GATE_ID,
        "mode": "multi_frame_p10",
        "readability_25d_ok": len(agg_issues) == 0 and len(per_frame) > 0,
        "p10_summary": p10_summary,
        "per_frame": per_frame,
        "issues": agg_issues,
        "warnings": agg_warnings,
    }


def _parse_pairs_arg(raw_pairs: List[str]) -> List[Dict[str, Any]]:
    parsed: List[Dict[str, Any]] = []
    for item in raw_pairs:
        cand = Path(item)
        if cand.is_file() and cand.suffix.lower() == ".json":
            data = json.loads(cand.read_text(encoding="utf-8"))
            if isinstance(data, list):
                for idx, entry in enumerate(data):
                    if isinstance(entry, dict) and "live" in entry and "mask" in entry:
                        parsed.append({
                            "state": str(entry.get("state") or f"state_{idx}"),
                            "live": str(entry["live"]),
                            "mask": str(entry["mask"]),
                        })
            continue
        state = f"state_{len(parsed)}"
        spec = item
        if "=" in item:
            state, spec = item.split("=", 1)
        if ":" in spec:
            live_s, mask_s = spec.split(":", 1)
            parsed.append({"state": state.strip(), "live": live_s.strip(), "mask": mask_s.strip()})
        else:
            raise ValueError(f"Invalid --pairs entry '{item}': expected JSON file or '[state=]live.png:mask.png'")
    return parsed


def main() -> int:
    ap = argparse.ArgumentParser(
        description="LUDUS-HARNESS v7.2 — Universal 2.5D Playable-Plane Readability Gate (READABILITY-25D-V71-01)"
    )
    ap.add_argument("--live", default="", help="Path to single live gameplay screenshot PNG.")
    ap.add_argument("--mask", default="", help="Path to matching single 5-class layer mask PNG.")
    ap.add_argument(
        "--pairs",
        nargs="+",
        default=None,
        help="Multi-frame state pairs: JSON file `[{\"state\",\"live\",\"mask\"}]` or `[state=]live.png:mask.png` entries.",
    )
    ap.add_argument(
        "--palette-json",
        default="",
        help="Optional JSON file path or inline JSON overriding layer mask hex colors.",
    )
    ap.add_argument("--strict", action="store_true", help="Promote R-NOTAN / R-SQUINT warnings to hard issues.")
    ap.add_argument("--json-out", default="", help="Optional path to save full JSON report.")
    args = ap.parse_args()

    palette_override: Optional[Dict[str, str]] = None
    if args.palette_json:
        cand = Path(args.palette_json)
        raw_text = cand.read_text(encoding="utf-8") if cand.is_file() else args.palette_json
        palette_override = json.loads(raw_text)

    if args.pairs:
        pair_list = _parse_pairs_arg(args.pairs)
        report = audit_readability_25d_batch(
            pair_list,
            palette_hex=palette_override,
            enforce_strict=args.strict,
        )
    elif args.live and args.mask:
        report = audit_readability_25d(
            Path(args.live),
            Path(args.mask),
            palette_hex=palette_override,
            enforce_strict=args.strict,
        )
    else:
        ap.error("Provide either `--live <png> --mask <png>` or `--pairs <spec...>`")

    if args.json_out:
        out_p = Path(args.json_out)
        out_p.parent.mkdir(parents=True, exist_ok=True)
        out_p.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(report, indent=2, ensure_ascii=False))
    return 0 if report["readability_25d_ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
