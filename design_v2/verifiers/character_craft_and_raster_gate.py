#!/usr/bin/env python3
"""
LUDUS-HARNESS v8.2 — Universal Character Craft, Ground Contact, Phase Silhouette,
Runtime Raster Integrity & Biomechanical Gait/Arm Discipline Gate
(`verifiers/character_craft_and_raster_gate.py`)

100% game-agnostic, genre-agnostic, character-name-agnostic, pure Python + NumPy + Pillow
verifier adhering strictly to AGENTS.md Iron Rule 1 (Zero Game-Specific Hacks).

Six orthogonal first-principles sub-gates:
  - G-1 (`FOCAL-DOMINANCE-01`, `evaluate_focal_dominance`):
      Focal region contrast dominance over non-focal body bands, readable focal feature
      pixel budget & non-emissive guard (for non-helmet archetypes), anti-high-value cloth
      pelvis band guard, and optional hero-vs-enemy focal separability.
  - G-2 (`PIXEL-CLUSTER-INTEGRITY-01`, `evaluate_pixel_cluster_integrity`):
      Pure-NumPy 4-connected same-RGB cluster analysis: palette count cap, orphan pixel
      ratio (<=2px speckles), dark-pixel ratio cap, OKLab L dynamic span, and inward
      selective outline (`inward_selout`) perimeter color/luminance diversity.
  - G-3 (`GROUND-CONTACT-STRIDE-01`, `evaluate_ground_contact_and_stride`):
      Foot-baseline penetration/hover bounds, stance foot-lock skate ratio against
      declared `ref_speed_mps * texel_density_tpm`, and full-cycle stride-speed closure.
  - G-4 (`PHASE-SILHOUETTE-SYNC-01`, `evaluate_phase_silhouette_sync`):
      Rendered binary silhouette XOR distinctness between airborne (jump/fall) and run
      cycles, ascent vs descent distinctness, non-looping fall enforcement, multi-stage
      combo contact-frame silhouette distinctness, and contact-frame-to-hitbox tick sync.
  - G-5 (`RUNTIME-RASTER-INTEGRITY-01`, `evaluate_runtime_raster_integrity`):
      Audits runtime `texel_id` pass (`uRenderPassMode == 3`) for strictly axis-aligned
      rectangular texel footprints and uniform texel width/height CV, plus optional
      runtime transform telemetry (`rotationZ == 0`, `scaleX == 1`, `scaleY == 1`).
  - G-6 (`ANATOMICAL-GAIT-SANITY-01`, `evaluate_anatomical_gait_sanity`):
      Biomechanical joint-angle and idle head-proportion sanity across idle, walk, run,
      jump, horizontal ranged shooting, and melee contact frames.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple, Union

import numpy as np
from PIL import Image

VERIFIERS_DIR = Path(__file__).resolve().parent
if str(VERIFIERS_DIR) not in sys.path:
    sys.path.insert(0, str(VERIFIERS_DIR))

from actor_craft_and_airborne_gate import (
    _erode_binary_mask,
    _extract_cell_if_requested,
    _load_rgba,
)
from oklch_palette_engine import rgb_to_oklab

GATE_ID = "CHARACTER-CRAFT-AND-RASTER-01"
SUBGATE_G1 = "FOCAL-DOMINANCE-01"
SUBGATE_G2 = "PIXEL-CLUSTER-INTEGRITY-01"
SUBGATE_G3 = "GROUND-CONTACT-STRIDE-01"
SUBGATE_G4 = "PHASE-SILHOUETTE-SYNC-01"
SUBGATE_G5 = "RUNTIME-RASTER-INTEGRITY-01"
SUBGATE_G6_GAIT_SANITY = "ANATOMICAL-GAIT-SANITY-01"
SUBGATE_G6 = SUBGATE_G6_GAIT_SANITY

ImageInput = Union[Path, str, np.ndarray, Image.Image]

DEFAULT_G1_THRESHOLDS: Dict[str, float] = {
    "min_focal_contrast_dominance": 1.15,
    "min_focal_readable_ratio": 0.22,
    "min_focal_readable_px": 24.0,
    "min_focal_readable_l": 0.44,
    "min_focal_readable_de": 0.14,
    "max_focal_emissive_px": 4.0,
    "max_pelvis_bright_cloth_ratio": 0.08,
    "pelvis_bright_l_threshold": 0.80,
    "metal_porosity_cutoff": 0.20,
    "min_hero_enemy_sep_ratio": 0.85,
}

DEFAULT_G2_THRESHOLDS: Dict[str, float] = {
    "max_palette_colors": 28.0,
    "max_orphan_pixel_ratio": 0.08,
    "max_dark_pixel_ratio": 0.28,
    "dark_l_threshold": 0.25,
    "min_oklab_l_span": 0.24,
    "min_perimeter_unique_colors": 3.0,
    "min_perimeter_lit_ratio": 0.15,
    "perimeter_lit_l_threshold": 0.25,
}

DEFAULT_G3_THRESHOLDS: Dict[str, float] = {
    "max_ground_penetration_px": 1.0,
    "max_contact_hover_px": 1.5,
    "max_stance_skate_ratio": 0.18,
    "min_stride_speed_ratio": 0.82,
    "max_stride_speed_ratio": 1.18,
}

DEFAULT_G4_THRESHOLDS: Dict[str, float] = {
    "min_ascent_descent_xor": 0.10,
    "min_combo_pair_xor": 0.10,
    "max_contact_hitbox_tick_delta": 1.0,
}

DEFAULT_G5_THRESHOLDS: Dict[str, float] = {
    "min_block_rect_fill": 0.92,
    "max_non_axis_aligned_ratio": 0.02,
    "max_texel_size_cv": 0.14,
    "max_rotation_z_abs": 1e-4,
    "max_scale_dev_abs": 1e-4,
}

DEFAULT_G6_THRESHOLDS: Dict[str, float] = {
    "max_idle_head_aspect_wh": 1.22,
    "min_head_to_body_height_ratio": 0.10,
    "max_head_to_body_height_ratio": 0.19,
    "max_idle_knee_flex_deg": 20.0,
    "max_walk_stance_knee_deg": 20.0,
    "min_walk_swing_knee_deg": 38.0,
    "max_walk_swing_knee_deg": 88.0,
    "min_walk_knee_excursion_deg": 28.0,
    "min_run_swing_knee_deg": 72.0,
    "min_run_elbow_flex_deg": 40.0,
    "max_run_elbow_flex_deg": 135.0,
    "max_jump_shoulder_raise_deg": 112.0,
    "max_shoot_aim_pitch_abs_deg": 20.0,
    "min_melee_contact_elbow_flex_deg": 12.0,
    "max_melee_shoulder_raise_deg": 118.0,
}


# ---------------------------------------------------------------------------
# Pure-NumPy 4-Connected Same-RGB Component Analysis
# ---------------------------------------------------------------------------
def _connected_same_rgb_components(
    rgb: np.ndarray,
    fg_mask: np.ndarray,
) -> List[Dict[str, Any]]:
    """
    Find all 4-connected components of identical `(R, G, B)` tuples within `fg_mask`.
    Returns a list of dicts: `{"area", "rgb", "bbox": (x0, y0, x1, y1), "touches_bg"}`.
    Fast BFS over foreground pixels only (pure Python + NumPy, zero scipy).
    """
    h, w = fg_mask.shape
    packed = (
        (rgb[:, :, 0].astype(np.int32) << 16)
        | (rgb[:, :, 1].astype(np.int32) << 8)
        | rgb[:, :, 2].astype(np.int32)
    )
    visited = np.zeros((h, w), dtype=np.bool_)
    ys, xs = np.where(fg_mask)
    comps: List[Dict[str, Any]] = []

    fg_arr = fg_mask
    for sy, sx in zip(ys.tolist(), xs.tolist()):
        if visited[sy, sx]:
            continue
        col = int(packed[sy, sx])
        visited[sy, sx] = True
        stack = [(sy, sx)]
        area = 0
        x0 = x1 = sx
        y0 = y1 = sy
        touches_bg = False

        while stack:
            cy, cx = stack.pop()
            area += 1
            if cx < x0:
                x0 = cx
            if cx > x1:
                x1 = cx
            if cy < y0:
                y0 = cy
            if cy > y1:
                y1 = cy

            if cy == 0 or cy == h - 1 or cx == 0 or cx == w - 1:
                touches_bg = True

            # 4-connected neighbors
            if cy > 0:
                ny = cy - 1
                if not fg_arr[ny, cx]:
                    touches_bg = True
                elif not visited[ny, cx] and int(packed[ny, cx]) == col:
                    visited[ny, cx] = True
                    stack.append((ny, cx))
            if cy + 1 < h:
                ny = cy + 1
                if not fg_arr[ny, cx]:
                    touches_bg = True
                elif not visited[ny, cx] and int(packed[ny, cx]) == col:
                    visited[ny, cx] = True
                    stack.append((ny, cx))
            if cx > 0:
                nx = cx - 1
                if not fg_arr[cy, nx]:
                    touches_bg = True
                elif not visited[cy, nx] and int(packed[cy, nx]) == col:
                    visited[cy, nx] = True
                    stack.append((cy, nx))
            if cx + 1 < w:
                nx = cx + 1
                if not fg_arr[cy, nx]:
                    touches_bg = True
                elif not visited[cy, nx] and int(packed[cy, nx]) == col:
                    visited[cy, nx] = True
                    stack.append((cy, nx))

        comps.append({
            "area": area,
            "rgb": ((col >> 16) & 255, (col >> 8) & 255, col & 255),
            "bbox": (x0, y0, x1, y1),
            "touches_bg": touches_bg,
        })
    return comps


def _extract_idle_rect(atlas_meta: Optional[Dict[str, Any]], img_shape: Tuple[int, int]) -> Optional[List[int]]:
    if not isinstance(atlas_meta, dict):
        return None
    anims = atlas_meta.get("animations") or {}
    if isinstance(anims, dict):
        clip = anims.get("idle") or (next(iter(anims.values())) if anims else None)
        if isinstance(clip, dict):
            frames = clip.get("frames") or []
            if frames and isinstance(frames[0], dict) and frames[0].get("rect"):
                return [int(v) for v in frames[0]["rect"]]
    cw = int(atlas_meta.get("cell_w") or 0)
    ch = int(atlas_meta.get("cell_h") or 0)
    if cw > 0 and ch > 0 and (cw < img_shape[1] or ch < img_shape[0]):
        return [0, 0, cw, ch]
    return None


def _extract_idle_focal_bbox(atlas_meta: Optional[Dict[str, Any]]) -> Optional[List[int]]:
    if not isinstance(atlas_meta, dict):
        return None
    if isinstance(atlas_meta.get("focal_bbox_px"), (list, tuple)) and len(atlas_meta["focal_bbox_px"]) == 4:
        return [int(round(float(v))) for v in atlas_meta["focal_bbox_px"]]
    anims = atlas_meta.get("animations") or {}
    if isinstance(anims, dict):
        clip = anims.get("idle") or (next(iter(anims.values())) if anims else None)
        if isinstance(clip, dict):
            frames = clip.get("frames") or []
            if frames and isinstance(frames[0], dict):
                fb = frames[0].get("focal_bbox_px")
                if isinstance(fb, (list, tuple)) and len(fb) == 4:
                    return [int(round(float(v))) for v in fb]
    return None


def _region_local_contrast(oklab: np.ndarray, mask: np.ndarray) -> float:
    """
    Compute perceptual local contrast inside a masked region:
    combines luminance dynamic range (P90(L) - P10(L)) with mean 4-neighbor OKLab ΔE.
    """
    cnt = int(np.sum(mask))
    if cnt < 4:
        return 0.0
    labs = oklab[mask]
    l_vals = labs[:, 0]
    l_range = float(np.percentile(l_vals, 90) - np.percentile(l_vals, 10))

    # Mean adjacent OKLab gradient within region
    grad_sum = 0.0
    grad_cnt = 0
    if mask.shape[1] >= 2:
        m_h = mask[:, :-1] & mask[:, 1:]
        if np.any(m_h):
            dh = oklab[:, 1:, :][m_h] - oklab[:, :-1, :][m_h]
            grad_sum += float(np.sum(np.linalg.norm(dh, axis=-1)))
            grad_cnt += int(np.sum(m_h))
    if mask.shape[0] >= 2:
        m_v = mask[:-1, :] & mask[1:, :]
        if np.any(m_v):
            dv = oklab[1:, :, :][m_v] - oklab[:-1, :, :][m_v]
            grad_sum += float(np.sum(np.linalg.norm(dv, axis=-1)))
            grad_cnt += int(np.sum(m_v))

    mean_grad = (grad_sum / float(grad_cnt)) if grad_cnt > 0 else 0.0
    return 0.65 * l_range + 0.35 * mean_grad


def _focal_descriptor(
    rgb: np.ndarray,
    alpha: Optional[np.ndarray],
    emission: Optional[Tuple[np.ndarray, Optional[np.ndarray]]] = None,
    focal_bbox_px: Optional[Sequence[int]] = None,
) -> np.ndarray:
    """Extract a 6D perceptual descriptor for a focal region (used for hero-vs-enemy separability)."""
    fg = (alpha >= 128) if alpha is not None else (np.max(rgb, axis=-1) > 4)
    if not np.any(fg):
        return np.zeros(6, dtype=np.float32)
    h, w = fg.shape
    if focal_bbox_px is not None and len(focal_bbox_px) == 4:
        fx, fy, fw, fh = [int(v) for v in focal_bbox_px]
        x0, y0 = max(0, fx), max(0, fy)
        x1, y1 = min(w, fx + max(1, fw)), min(h, fy + max(1, fh))
    else:
        ys, xs = np.where(fg)
        y_min, y_max = int(ys.min()), int(ys.max())
        x_min, x_max = int(xs.min()), int(xs.max())
        fg_h = y_max - y_min + 1
        x0, x1 = x_min, x_max + 1
        y0, y1 = y_min, min(h, y_min + max(4, int(round(fg_h * 0.18))))

    fmask = fg[y0:y1, x0:x1]
    if not np.any(fmask):
        fmask = fg
        frgb = rgb
    else:
        frgb = rgb[y0:y1, x0:x1, :]
    flab = rgb_to_oklab(frgb)[fmask]
    med = np.median(flab, axis=0)
    p90_l = float(np.percentile(flab[:, 0], 90))
    readable_ratio = float(np.mean(flab[:, 0] >= 0.44))
    emi_ratio = 0.0
    if emission is not None:
        e_rgb, e_a = emission
        e_sub_rgb = e_rgb[y0:y1, x0:x1, :]
        e_sub_a = e_a[y0:y1, x0:x1] if e_a is not None else np.full(e_sub_rgb.shape[:2], 255, dtype=np.uint8)
        e_mask = (e_sub_a >= 128) & (np.max(e_sub_rgb, axis=-1) > 16)
        emi_ratio = float(np.sum(e_mask)) / float(max(1, int(np.sum(fmask))))
    return np.array([med[0], med[1], med[2], p90_l, readable_ratio, emi_ratio], dtype=np.float32)


# ---------------------------------------------------------------------------
# G-1: FOCAL-DOMINANCE-01
# ---------------------------------------------------------------------------
def evaluate_focal_dominance(
    albedo: ImageInput,
    *,
    emission: Optional[ImageInput] = None,
    orm: Optional[ImageInput] = None,
    cell_rect: Optional[Sequence[int]] = None,
    atlas_meta: Optional[Dict[str, Any]] = None,
    focal_bbox_px: Optional[Sequence[int]] = None,
    focal_archetype: Optional[str] = None,
    enemy_focal_crops: Optional[Sequence[Dict[str, Any]]] = None,
    thresholds: Optional[Dict[str, float]] = None,
) -> Dict[str, Any]:
    """
    `FOCAL-DOMINANCE-01` (G-1):
    Verifies focal contrast dominance, readable focal feature pixel budget & emissive cap,
    anti-white-diaper pelvis band guard, and optional hero-vs-enemy focal separability.
    """
    th = dict(DEFAULT_G1_THRESHOLDS)
    if thresholds:
        th.update(thresholds)
    tpm = float((atlas_meta or {}).get("texel_density_tpm") or 48.0)
    tpm_scale = max(1.0, tpm / 48.0)
    if thresholds is None or "max_focal_emissive_px" not in thresholds:
        th["max_focal_emissive_px"] = float(th["max_focal_emissive_px"]) * (tpm_scale ** 2)

    rgb, alpha = _load_rgba(albedo)
    rect = cell_rect if cell_rect is not None else _extract_idle_rect(atlas_meta, rgb.shape[:2])
    rgb, alpha = _extract_cell_if_requested(rgb, alpha, rect)
    fg = (alpha >= 128) if alpha is not None else (np.max(rgb, axis=-1) > 4)

    fg_cnt = int(np.sum(fg))
    if fg_cnt < 40:
        return {
            "gate": SUBGATE_G1,
            "passed": False,
            "violations": [f"FOCAL_INSUFFICIENT_FOREGROUND:{fg_cnt}"],
            "metrics": {"foreground_pixels": fg_cnt},
        }

    h, w = fg.shape
    ys, xs = np.where(fg)
    y_min, y_max = int(ys.min()), int(ys.max())
    x_min, x_max = int(xs.min()), int(xs.max())
    fg_h = y_max - y_min + 1

    fb = focal_bbox_px if focal_bbox_px is not None else _extract_idle_focal_bbox(atlas_meta)
    if fb is not None and len(fb) == 4:
        fx, fy, fw, fh = [int(round(float(v))) for v in fb]
        fx0, fy0 = max(0, fx), max(0, fy)
        fx1, fy1 = min(w, fx + max(1, fw)), min(h, fy + max(1, fh))
        focal_source = "atlas_meta"
    else:
        fx0, fx1 = x_min, x_max + 1
        fy0 = y_min
        fy1 = min(h, y_min + max(4, int(round(fg_h * 0.18))))
        focal_source = "top_18pct_fallback"

    oklab = rgb_to_oklab(rgb)
    focal_mask = np.zeros_like(fg, dtype=bool)
    focal_mask[fy0:fy1, fx0:fx1] = fg[fy0:fy1, fx0:fx1]
    focal_fg_px = int(np.sum(focal_mask))

    if focal_fg_px < 4:
        return {
            "gate": SUBGATE_G1,
            "passed": False,
            "violations": [f"FOCAL_EMPTY_REGION:pixels={focal_fg_px}"],
            "metrics": {"focal_fg_px": focal_fg_px, "focal_bbox_px": [fx0, fy0, fx1 - fx0, fy1 - fy0]},
        }

    # 1. Focal contrast dominance vs median non-focal body bands
    focal_contrast = _region_local_contrast(oklab, focal_mask)
    non_focal_top = min(y_max, max(fy1, y_min + 1))
    rem_h = max(1, y_max + 1 - non_focal_top)
    n_bands = 4
    band_contrasts: List[float] = []
    for bi in range(n_bands):
        by0 = non_focal_top + int(round(rem_h * bi / n_bands))
        by1 = non_focal_top + int(round(rem_h * (bi + 1) / n_bands))
        if by1 <= by0:
            continue
        bmask = np.zeros_like(fg, dtype=bool)
        bmask[by0:by1, x_min : x_max + 1] = fg[by0:by1, x_min : x_max + 1] & (~focal_mask[by0:by1, x_min : x_max + 1])
        if int(np.sum(bmask)) >= 8:
            band_contrasts.append(_region_local_contrast(oklab, bmask))

    median_non_focal = float(np.median(band_contrasts)) if band_contrasts else 0.05
    focal_dominance = focal_contrast / max(0.03, median_non_focal)

    violations: List[str] = []
    if focal_dominance < th["min_focal_contrast_dominance"]:
        violations.append(
            f"FOCAL_LOW_CONTRAST_DOMINANCE:FD={focal_dominance:.3f} < {th['min_focal_contrast_dominance']:.2f}"
        )

    # 2. Focal readability & emissive guard (unless helmet_visor archetype)
    archetype = str(
        focal_archetype
        or (atlas_meta.get("focal_archetype") if isinstance(atlas_meta, dict) else None)
        or "humanoid_face"
    ).strip().lower()

    focal_lab = oklab[focal_mask]
    focal_l = focal_lab[:, 0]
    p25_l = float(np.percentile(focal_l, 25))
    dark_subset = focal_lab[focal_l <= p25_l]
    floor_lab = np.median(dark_subset, axis=0) if len(dark_subset) > 0 else np.array([0.20, 0.0, 0.0], dtype=np.float32)
    # If the focal region has no dark hair/outline at all, anchor floor lightness against dark baseline
    if float(floor_lab[0]) > 0.34:
        floor_lab = np.array([0.22, 0.0, 0.0], dtype=np.float32)

    de_from_floor = np.linalg.norm(focal_lab - floor_lab[None, :], axis=-1)
    readable_mask = (focal_l >= th["min_focal_readable_l"]) & (de_from_floor >= th["min_focal_readable_de"])
    focal_readable_px = int(np.sum(readable_mask))
    focal_readable_ratio = float(focal_readable_px) / float(max(1, focal_fg_px))

    focal_emissive_px: Optional[int] = None
    emi_tuple: Optional[Tuple[np.ndarray, Optional[np.ndarray]]] = None
    if emission is not None:
        e_rgb, e_a = _load_rgba(emission)
        e_rgb, e_a = _extract_cell_if_requested(e_rgb, e_a, rect)
        emi_tuple = (e_rgb, e_a)
        if e_rgb.shape[:2] == fg.shape:
            e_active = (np.max(e_rgb, axis=-1) > 16)
            if e_a is not None:
                e_active &= (e_a >= 128)
            focal_emissive_px = int(np.sum(e_active[fy0:fy1, fx0:fx1]))

    if archetype != "helmet_visor":
        if focal_readable_ratio < th["min_focal_readable_ratio"]:
            violations.append(
                f"FOCAL_UNREADABLE_FEATURE_RATIO:{focal_readable_ratio:.3f} < {th['min_focal_readable_ratio']:.2f}"
            )
        if focal_readable_px < int(th["min_focal_readable_px"]):
            violations.append(
                f"FOCAL_UNREADABLE_FEATURE_PX:{focal_readable_px} < {int(th['min_focal_readable_px'])}"
            )
        if focal_emissive_px is not None and focal_emissive_px > int(th["max_focal_emissive_px"]):
            violations.append(
                f"FOCAL_EXCESSIVE_EMISSIVE_PX:{focal_emissive_px} > {int(th['max_focal_emissive_px'])}"
            )

    # 3. Anti-"white-diaper" pelvis band guard (height 45%..62%)
    py0 = y_min + int(round(fg_h * 0.45))
    py1 = max(py0 + 1, y_min + int(round(fg_h * 0.62)))
    pelvis_fg = fg[py0:py1, x_min : x_max + 1]
    pelvis_fg_cnt = int(np.sum(pelvis_fg))
    pelvis_l = oklab[py0:py1, x_min : x_max + 1, 0]
    pelvis_bright = pelvis_fg & (pelvis_l > th["pelvis_bright_l_threshold"])

    if orm is not None:
        orm_rgb, _ = _load_rgba(orm)
        orm_rgb, _ = _extract_cell_if_requested(orm_rgb, None, rect)
        if orm_rgb.shape[:2] == fg.shape:
            porosity_b = orm_rgb[py0:py1, x_min : x_max + 1, 2].astype(np.float32) / 255.0
            # Exclude low-porosity metallic parts (e.g. chrome forearm passing pelvis)
            pelvis_bright &= (porosity_b >= th["metal_porosity_cutoff"])

    pelvis_bright_ratio = float(np.sum(pelvis_bright)) / float(max(1, pelvis_fg_cnt))
    if pelvis_fg_cnt >= 8 and pelvis_bright_ratio > th["max_pelvis_bright_cloth_ratio"]:
        violations.append(
            f"FOCAL_PELVIS_BRIGHT_CLOTH_DISTRACTION:{pelvis_bright_ratio:.3f} > {th['max_pelvis_bright_cloth_ratio']:.2f}"
        )

    # 4. Optional hero-vs-enemy focal separability
    enemy_sep_metrics: Optional[Dict[str, Any]] = None
    if enemy_focal_crops:
        hero_desc = _focal_descriptor(rgb, alpha, emission=emi_tuple, focal_bbox_px=[fx0, fy0, fx1 - fx0, fy1 - fy0])
        enemy_descs: List[np.ndarray] = []
        for ec in enemy_focal_crops:
            if isinstance(ec, dict):
                e_alb_rgb, e_alb_a = _load_rgba(ec["albedo"])
                e_rect = ec.get("cell_rect") or _extract_idle_rect(ec.get("atlas_meta"), e_alb_rgb.shape[:2])
                e_alb_rgb, e_alb_a = _extract_cell_if_requested(e_alb_rgb, e_alb_a, e_rect)
                e_em_t = None
                if ec.get("emission") is not None:
                    er, ea = _load_rgba(ec["emission"])
                    er, ea = _extract_cell_if_requested(er, ea, e_rect)
                    e_em_t = (er, ea)
                e_fb = ec.get("focal_bbox_px") or _extract_idle_focal_bbox(ec.get("atlas_meta"))
                enemy_descs.append(_focal_descriptor(e_alb_rgb, e_alb_a, emission=e_em_t, focal_bbox_px=e_fb))
            else:
                e_alb_rgb, e_alb_a = _load_rgba(ec)
                enemy_descs.append(_focal_descriptor(e_alb_rgb, e_alb_a))

        if enemy_descs:
            hero_dists = [float(np.linalg.norm(hero_desc - ed)) for ed in enemy_descs]
            min_hero_enemy = min(hero_dists)
            pair_enemy_dists: List[float] = []
            for i in range(len(enemy_descs)):
                for j in range(i + 1, len(enemy_descs)):
                    pair_enemy_dists.append(float(np.linalg.norm(enemy_descs[i] - enemy_descs[j])))
            med_enemy_pair = float(np.median(pair_enemy_dists)) if pair_enemy_dists else 0.14
            req_dist = max(0.10, th["min_hero_enemy_sep_ratio"] * med_enemy_pair)
            enemy_sep_metrics = {
                "min_hero_enemy_dist": round(min_hero_enemy, 4),
                "median_enemy_pair_dist": round(med_enemy_pair, 4),
                "required_min_dist": round(req_dist, 4),
            }
            if min_hero_enemy < req_dist:
                violations.append(
                    f"FOCAL_IDENTITY_COLLISION_WITH_ENEMY:min_dist={min_hero_enemy:.4f} < {req_dist:.4f}"
                )

    return {
        "gate": SUBGATE_G1,
        "passed": len(violations) == 0,
        "violations": violations,
        "metrics": {
            "texel_density_tpm": tpm,
            "tpm_scale": round(tpm_scale, 4),
            "focal_source": focal_source,
            "focal_archetype": archetype,
            "focal_bbox_px": [fx0, fy0, fx1 - fx0, fy1 - fy0],
            "focal_fg_px": focal_fg_px,
            "focal_local_contrast": round(focal_contrast, 4),
            "median_non_focal_band_contrast": round(median_non_focal, 4),
            "focal_contrast_dominance": round(focal_dominance, 4),
            "focal_readable_px": focal_readable_px,
            "focal_readable_ratio": round(focal_readable_ratio, 4),
            "focal_emissive_px": focal_emissive_px,
            "pelvis_bright_cloth_ratio": round(pelvis_bright_ratio, 4),
            "enemy_separability": enemy_sep_metrics,
        },
    }


# ---------------------------------------------------------------------------
# G-2: PIXEL-CLUSTER-INTEGRITY-01
# ---------------------------------------------------------------------------
def evaluate_pixel_cluster_integrity(
    albedo: ImageInput,
    *,
    cell_rect: Optional[Sequence[int]] = None,
    atlas_meta: Optional[Dict[str, Any]] = None,
    check_outline_mode: bool = True,
    thresholds: Optional[Dict[str, float]] = None,
) -> Dict[str, Any]:
    """
    `PIXEL-CLUSTER-INTEGRITY-01` (G-2):
    Audits palette compactness, 4-connected orphan speckle ratio, dark-pixel floor,
    OKLab luminance dynamic range, and inward selective outline (`inward_selout`) perimeter.
    """
    th = dict(DEFAULT_G2_THRESHOLDS)
    if thresholds:
        th.update(thresholds)

    rgb, alpha = _load_rgba(albedo)
    rect = cell_rect if cell_rect is not None else _extract_idle_rect(atlas_meta, rgb.shape[:2])
    rgb, alpha = _extract_cell_if_requested(rgb, alpha, rect)
    fg = (alpha >= 128) if alpha is not None else (np.max(rgb, axis=-1) > 4)

    fg_cnt = int(np.sum(fg))
    if fg_cnt < 40:
        return {
            "gate": SUBGATE_G2,
            "passed": False,
            "violations": [f"CLUSTER_INSUFFICIENT_FOREGROUND:{fg_cnt}"],
            "metrics": {"foreground_pixels": fg_cnt},
        }

    fg_rgb = rgb[fg]
    packed_fg = (
        (fg_rgb[:, 0].astype(np.int32) << 16)
        | (fg_rgb[:, 1].astype(np.int32) << 8)
        | fg_rgb[:, 2].astype(np.int32)
    )
    palette_color_count = int(len(np.unique(packed_fg)))

    comps = _connected_same_rgb_components(rgb, fg)
    orphan_px = sum(c["area"] for c in comps if c["area"] <= 2)
    orphan_pixel_ratio = float(orphan_px) / float(fg_cnt)

    oklab = rgb_to_oklab(rgb)
    fg_l = oklab[fg, 0]
    dark_pixel_ratio = float(np.mean(fg_l < th["dark_l_threshold"]))
    oklab_l_span = float(np.percentile(fg_l, 92) - np.percentile(fg_l, 10))

    # Outermost 1px foreground perimeter (inward selective outline check)
    eroded = _erode_binary_mask(fg, iterations=1)
    perim_mask = fg & (~eroded)
    perim_cnt = int(np.sum(perim_mask))
    if perim_cnt > 0:
        p_rgb = rgb[perim_mask]
        p_packed = (
            (p_rgb[:, 0].astype(np.int32) << 16)
            | (p_rgb[:, 1].astype(np.int32) << 8)
            | p_rgb[:, 2].astype(np.int32)
        )
        perimeter_unique_colors = int(len(np.unique(p_packed)))
        perimeter_lit_ratio = float(np.mean(oklab[perim_mask, 0] >= th["perimeter_lit_l_threshold"]))
    else:
        perimeter_unique_colors = 0
        perimeter_lit_ratio = 0.0

    violations: List[str] = []
    if palette_color_count > int(th["max_palette_colors"]):
        violations.append(
            f"CLUSTER_PALETTE_BLOAT:colors={palette_color_count} > {int(th['max_palette_colors'])}"
        )
    if orphan_pixel_ratio > th["max_orphan_pixel_ratio"]:
        violations.append(
            f"CLUSTER_ORPHAN_SPECKLES:ratio={orphan_pixel_ratio:.4f} > {th['max_orphan_pixel_ratio']:.2f}"
        )
    if dark_pixel_ratio > th["max_dark_pixel_ratio"]:
        violations.append(
            f"CLUSTER_DARK_PIXEL_OVERFLOW:ratio={dark_pixel_ratio:.4f} > {th['max_dark_pixel_ratio']:.2f}"
        )
    if oklab_l_span < th["min_oklab_l_span"]:
        violations.append(
            f"CLUSTER_FLAT_LUMINANCE_SPAN:span={oklab_l_span:.4f} < {th['min_oklab_l_span']:.2f}"
        )
    if perimeter_unique_colors < int(th["min_perimeter_unique_colors"]):
        violations.append(
            f"CLUSTER_MONOCHROME_OUTLINE:unique_colors={perimeter_unique_colors} < {int(th['min_perimeter_unique_colors'])}"
        )
    if perimeter_lit_ratio < th["min_perimeter_lit_ratio"]:
        violations.append(
            f"CLUSTER_DARK_WRAPPED_OUTLINE:lit_ratio={perimeter_lit_ratio:.4f} < {th['min_perimeter_lit_ratio']:.2f}"
        )

    outline_mode: Optional[str] = None
    if isinstance(atlas_meta, dict):
        outline_mode = atlas_meta.get("outline_mode")
        if check_outline_mode and outline_mode != "inward_selout":
            violations.append(
                f"CLUSTER_INVALID_OUTLINE_MODE:outline_mode={outline_mode!r} != 'inward_selout'"
            )

    return {
        "gate": SUBGATE_G2,
        "passed": len(violations) == 0,
        "violations": violations,
        "metrics": {
            "foreground_pixels": fg_cnt,
            "component_count": len(comps),
            "palette_color_count": palette_color_count,
            "orphan_pixels": orphan_px,
            "orphan_pixel_ratio": round(orphan_pixel_ratio, 4),
            "dark_pixel_ratio": round(dark_pixel_ratio, 4),
            "oklab_l_span": round(oklab_l_span, 4),
            "perimeter_pixels": perim_cnt,
            "perimeter_unique_colors": perimeter_unique_colors,
            "perimeter_lit_ratio": round(perimeter_lit_ratio, 4),
            "outline_mode": outline_mode,
        },
    }


# ---------------------------------------------------------------------------
# G-3: GROUND-CONTACT-STRIDE-01
# ---------------------------------------------------------------------------
def _is_loco_meta_clip(name: str, anim: Dict[str, Any]) -> bool:
    if anim.get("ref_speed_mps") is not None and float(anim.get("ref_speed_mps") or 0.0) > 0.0:
        return True
    role = str(anim.get("role") or "").strip().lower()
    if role in {"locomotion", "run", "walk", "jog", "sprint"}:
        return True
    nl = name.strip().lower()
    return nl in {"run", "walk", "jog", "sprint"}


def evaluate_ground_contact_and_stride(
    atlas_meta: Dict[str, Any],
    *,
    thresholds: Optional[Dict[str, float]] = None,
) -> Dict[str, Any]:
    """
    `GROUND-CONTACT-STRIDE-01` (G-3):
    Audits foot-baseline penetration/hover, stance foot-lock skate ratio, and full-cycle
    stride-speed closure from exported `atlas_meta` kinematics.
    """
    th = dict(DEFAULT_G3_THRESHOLDS)
    if thresholds:
        th.update(thresholds)

    violations: List[str] = []
    if not isinstance(atlas_meta, dict):
        return {
            "gate": SUBGATE_G3,
            "passed": False,
            "violations": ["GROUND_CONTACT_INVALID_MANIFEST"],
            "metrics": {},
        }

    foot_baseline = atlas_meta.get("foot_baseline_px")
    if foot_baseline is None:
        return {
            "gate": SUBGATE_G3,
            "passed": False,
            "violations": ["GROUND_CONTACT_MISSING_FOOT_BASELINE_PX"],
            "metrics": {},
        }
    foot_baseline_px = float(foot_baseline)
    tpm = float(atlas_meta.get("texel_density_tpm") or 48.0)
    tpm_scale = max(1.0, tpm / 48.0)
    if thresholds is None or "max_ground_penetration_px" not in thresholds:
        th["max_ground_penetration_px"] = float(th["max_ground_penetration_px"]) * tpm_scale
    if thresholds is None or "max_contact_hover_px" not in thresholds:
        th["max_contact_hover_px"] = float(th["max_contact_hover_px"]) * tpm_scale
    anims = atlas_meta.get("animations") or {}

    loco_clips = [(k, v) for k, v in anims.items() if isinstance(v, dict) and _is_loco_meta_clip(k, v)]
    if not loco_clips:
        return {
            "gate": SUBGATE_G3,
            "passed": False,
            "violations": ["GROUND_CONTACT_NO_LOCOMOTION_CLIPS"],
            "metrics": {"foot_baseline_px": foot_baseline_px},
        }

    max_pen = 0.0
    max_hover = 0.0
    max_skate = 0.0
    clip_reports: Dict[str, Any] = {}

    for cname, anim in loco_clips:
        ref_speed = anim.get("ref_speed_mps")
        contacts = anim.get("contacts")
        frames = anim.get("frames") or []
        if ref_speed is None or float(ref_speed) <= 0.0 or not isinstance(contacts, dict) or not frames:
            violations.append(f"GROUND_CONTACT_MISSING_LOCO_CONTRACT:{cname}")
            clip_reports[cname] = {"passed": False, "error": "missing ref_speed_mps or contacts"}
            continue

        ref_speed_mps = float(ref_speed)
        expected_px_per_tick = ref_speed_mps * tpm / 60.0
        n_frames = len(frames)

        # Verify per-frame foot coords exist
        foot_coords: Dict[str, List[Optional[Tuple[float, float]]]] = {"foot_l": [], "foot_r": []}
        missing_coords = False
        for fr in frames:
            fl = fr.get("foot_l_px")
            fr_px = fr.get("foot_r_px")
            if not (isinstance(fl, (list, tuple)) and len(fl) >= 2 and isinstance(fr_px, (list, tuple)) and len(fr_px) >= 2):
                missing_coords = True
                break
            foot_coords["foot_l"].append((float(fl[0]), float(fl[1])))
            foot_coords["foot_r"].append((float(fr_px[0]), float(fr_px[1])))

        if missing_coords:
            violations.append(f"GROUND_CONTACT_MISSING_FOOT_COORDS:{cname}")
            clip_reports[cname] = {"passed": False, "error": "missing per-frame foot_l_px/foot_r_px"}
            continue

        clip_max_pen = 0.0
        clip_max_hover = 0.0
        clip_max_skate = 0.0
        stance_backward_dx_total = 0.0
        stance_ticks_total = 0.0
        stance_transitions = 0

        # 1. Ground penetration across all frames of locomotion clip
        for foot_key in ("foot_l", "foot_r"):
            for pt in foot_coords[foot_key]:
                assert pt is not None
                pen = max(0.0, pt[1] - foot_baseline_px)
                clip_max_pen = max(clip_max_pen, pen)

        # 2 & 3. Contact hover & stance skate across declared contact frames
        for foot_key in ("foot_l", "foot_r"):
            c_indices = [int(i) for i in (contacts.get(foot_key) or []) if 0 <= int(i) < n_frames]
            c_set = set(c_indices)
            for idx in c_indices:
                pt = foot_coords[foot_key][idx]
                assert pt is not None
                hover = abs(pt[1] - foot_baseline_px)
                clip_max_hover = max(clip_max_hover, hover)

            # Consecutive contact transitions (including wrap if loop and same stance sweep)
            for idx in c_indices:
                nxt = (idx + 1) % n_frames
                if nxt == 0 and not bool(anim.get("loop", True)):
                    continue
                if nxt not in c_set:
                    continue
                p0 = foot_coords[foot_key][idx]
                p1 = foot_coords[foot_key][nxt]
                assert p0 is not None and p1 is not None
                dur_ticks = max(1, int(frames[idx].get("duration_frames") or 1))
                dx_expected = -expected_px_per_tick * dur_ticks
                dx_actual = p1[0] - p0[0]
                skate = abs(dx_actual - dx_expected) / max(1.0, abs(dx_expected))
                clip_max_skate = max(clip_max_skate, skate)
                stance_backward_dx_total += -dx_actual
                stance_ticks_total += float(dur_ticks)
                stance_transitions += 1

        if stance_transitions == 0 or stance_ticks_total <= 0.0:
            violations.append(f"GROUND_CONTACT_NO_STANCE_TRANSITIONS:{cname}")
            stride_ratio = 0.0
        else:
            actual_stance_px_per_tick = stance_backward_dx_total / stance_ticks_total
            stride_ratio = actual_stance_px_per_tick / max(1e-6, expected_px_per_tick)

        clip_ok = True
        if clip_max_pen > th["max_ground_penetration_px"]:
            clip_ok = False
            violations.append(
                f"GROUND_PENETRATION:{cname}:max_pen={clip_max_pen:.2f}px > {th['max_ground_penetration_px']:.2f}px"
            )
        if clip_max_hover > th["max_contact_hover_px"]:
            clip_ok = False
            violations.append(
                f"GROUND_CONTACT_HOVER:{cname}:max_hover={clip_max_hover:.2f}px > {th['max_contact_hover_px']:.2f}px"
            )
        if clip_max_skate > th["max_stance_skate_ratio"]:
            clip_ok = False
            violations.append(
                f"GROUND_STANCE_SKATE:{cname}:max_skate={clip_max_skate:.3f} > {th['max_stance_skate_ratio']:.2f}"
            )
        if stance_transitions > 0 and not (th["min_stride_speed_ratio"] <= stride_ratio <= th["max_stride_speed_ratio"]):
            clip_ok = False
            violations.append(
                f"GROUND_STRIDE_SPEED_MISMATCH:{cname}:ratio={stride_ratio:.3f} not in "
                f"[{th['min_stride_speed_ratio']:.2f}, {th['max_stride_speed_ratio']:.2f}]"
            )

        max_pen = max(max_pen, clip_max_pen)
        max_hover = max(max_hover, clip_max_hover)
        max_skate = max(max_skate, clip_max_skate)
        clip_reports[cname] = {
            "ref_speed_mps": ref_speed_mps,
            "stance_transitions": stance_transitions,
            "max_ground_penetration_px": round(clip_max_pen, 3),
            "max_contact_hover_px": round(clip_max_hover, 3),
            "max_stance_skate_ratio": round(clip_max_skate, 4),
            "stride_speed_ratio": round(stride_ratio, 4),
            "passed": clip_ok,
        }

    return {
        "gate": SUBGATE_G3,
        "passed": len(violations) == 0,
        "violations": violations,
        "metrics": {
            "foot_baseline_px": foot_baseline_px,
            "texel_density_tpm": tpm,
            "tpm_scale": round(tpm_scale, 4),
            "max_ground_penetration_px": round(max_pen, 3),
            "max_contact_hover_px": round(max_hover, 3),
            "max_stance_skate_ratio": round(max_skate, 4),
            "clips": clip_reports,
        },
    }


# ---------------------------------------------------------------------------
# G-4: PHASE-SILHOUETTE-SYNC-01
# ---------------------------------------------------------------------------
def _extract_centered_silhouette(
    atlas_alpha: np.ndarray,
    rect: Sequence[int],
    foot_baseline_px: Optional[float],
) -> np.ndarray:
    """
    Extract binary fg mask for a cell, horizontally centered on its fg x-centroid while
    preserving vertical registration relative to `foot_baseline_px` (cell y coordinates).
    """
    x, y, w, h = [int(v) for v in rect]
    sub = atlas_alpha[y : y + h, x : x + w] >= 128
    ys, xs = np.where(sub)
    out = np.zeros((h, w), dtype=bool)
    if xs.size == 0:
        return out
    cx = int(round(float(np.mean(xs))))
    shift_x = (w // 2) - cx
    # Vertical coordinates remain locked to cell/foot_baseline frame of reference
    _ = foot_baseline_px
    nx = xs + shift_x
    valid = (nx >= 0) & (nx < w)
    out[ys[valid], nx[valid]] = True
    return out


def _sil_xor(a: np.ndarray, b: np.ndarray) -> float:
    u = int(np.sum(a | b))
    if u == 0:
        return 0.0
    return float(np.sum(a ^ b)) / float(u)


def evaluate_phase_silhouette_sync(
    albedo: ImageInput,
    atlas_meta: Dict[str, Any],
    *,
    thresholds: Optional[Dict[str, float]] = None,
) -> Dict[str, Any]:
    """
    `PHASE-SILHOUETTE-SYNC-01` (G-4):
    Audits rendered atlas binary silhouettes for airborne-vs-run distinctness, non-looping
    fall, ascent-vs-descent distinctness, multi-stage combo distinctness, and hitbox sync.
    """
    th = dict(DEFAULT_G4_THRESHOLDS)
    if thresholds:
        th.update(thresholds)

    rgb, alpha = _load_rgba(albedo)
    if alpha is None:
        alpha = np.where(np.max(rgb, axis=-1) > 4, 255, 0).astype(np.uint8)

    anims = atlas_meta.get("animations") or {}
    foot_baseline = atlas_meta.get("foot_baseline_px")
    violations: List[str] = []
    metrics: Dict[str, Any] = {}

    def get_clip_sils(cname: str) -> List[np.ndarray]:
        c = anims.get(cname)
        if not isinstance(c, dict):
            return []
        sils: List[np.ndarray] = []
        for fr in c.get("frames") or []:
            rect = fr.get("rect")
            if isinstance(rect, (list, tuple)) and len(rect) == 4:
                sils.append(_extract_centered_silhouette(alpha, rect, foot_baseline))
        return sils

    run_name = "run" if "run" in anims else next(
        (k for k, v in anims.items() if isinstance(v, dict) and str(v.get("role") or "").lower() in {"locomotion", "run", "active"}),
        None,
    )
    jump_name = "jump" if "jump" in anims else next(
        (k for k, v in anims.items() if isinstance(v, dict) and str(v.get("role") or "").lower() == "airborne"),
        None,
    )
    fall_name = "fall" if "fall" in anims else next(
        (k for k, v in anims.items() if isinstance(v, dict) and str(v.get("role") or "").lower() in {"air", "fall"}),
        None,
    )

    run_sils = get_clip_sils(run_name) if run_name else []
    jump_sils = get_clip_sils(jump_name) if jump_name else []
    fall_sils = get_clip_sils(fall_name) if fall_name else []

    # 1. Airborne vs Run distinctness & fall.loop == False
    if run_sils and len(run_sils) >= 2:
        run_internal: List[float] = []
        for i in range(len(run_sils)):
            for j in range(i + 1, len(run_sils)):
                run_internal.append(_sil_xor(run_sils[i], run_sils[j]))
        run_p75 = float(np.percentile(run_internal, 75)) if run_internal else 0.0
        metrics["run_internal_xor_p75"] = round(run_p75, 4)

        if jump_sils:
            # Mid/apex jump frames (exclude launch push frame 0 when >= 3 frames)
            jump_air = jump_sils[1:] if len(jump_sils) >= 3 else jump_sils
            min_jump_run = min(_sil_xor(js, rs) for js in jump_air for rs in run_sils)
            metrics["min_jump_air_vs_run_xor"] = round(min_jump_run, 4)
            if min_jump_run <= run_p75:
                violations.append(
                    f"PHASE_JUMP_NOT_DISTINCT_FROM_RUN:min_xor={min_jump_run:.4f} <= run_p75={run_p75:.4f}"
                )

        if fall_sils:
            min_fall_run = min(_sil_xor(fs, rs) for fs in fall_sils for rs in run_sils)
            metrics["min_fall_vs_run_xor"] = round(min_fall_run, 4)
            if min_fall_run <= run_p75:
                violations.append(
                    f"PHASE_FALL_NOT_DISTINCT_FROM_RUN:min_xor={min_fall_run:.4f} <= run_p75={run_p75:.4f}"
                )

    if fall_name and isinstance(anims.get(fall_name), dict):
        fall_loop = bool(anims[fall_name].get("loop", False))
        metrics["fall_loop"] = fall_loop
        if fall_loop:
            violations.append("PHASE_FALL_CLIP_MUST_NOT_LOOP:fall.loop=True")

    # 2. Ascent vs Descent distinctness
    if jump_sils and fall_sils:
        mean_jf = float(np.mean([_sil_xor(js, fs) for js in jump_sils for fs in fall_sils]))
        metrics["mean_jump_vs_fall_xor"] = round(mean_jf, 4)
        if mean_jf < th["min_ascent_descent_xor"]:
            violations.append(
                f"PHASE_ASCENT_DESCENT_COLLAPSE:mean_xor={mean_jf:.4f} < {th['min_ascent_descent_xor']:.2f}"
            )

    # 3. Multi-stage combo distinctness
    combo_names = sorted(k for k in anims if k.lower().startswith("combo") and isinstance(anims[k], dict))
    if len(combo_names) >= 2:
        combo_contact_sils: Dict[str, np.ndarray] = {}
        for cn in combo_names:
            sils = get_clip_sils(cn)
            if not sils:
                continue
            cf = anims[cn].get("contact_frame")
            c_idx = int(cf) if cf is not None and 0 <= int(cf) < len(sils) else (len(sils) // 2)
            combo_contact_sils[cn] = sils[c_idx]

        combo_pairs: Dict[str, float] = {}
        c_keys = sorted(combo_contact_sils.keys())
        for i in range(len(c_keys)):
            for j in range(i + 1, len(c_keys)):
                ka, kb = c_keys[i], c_keys[j]
                xv = _sil_xor(combo_contact_sils[ka], combo_contact_sils[kb])
                combo_pairs[f"{ka}_vs_{kb}"] = round(xv, 4)
                if xv < th["min_combo_pair_xor"]:
                    violations.append(
                        f"PHASE_COMBO_COLLAPSE:{ka}_vs_{kb}:xor={xv:.4f} < {th['min_combo_pair_xor']:.2f}"
                    )
        metrics["combo_contact_pair_xors"] = combo_pairs

    # 4. Contact-frame-to-hitbox sync
    sync_checks: Dict[str, Any] = {}
    for cname, anim in anims.items():
        if not isinstance(anim, dict):
            continue
        if anim.get("contact_frame") is None or anim.get("startup_ticks") is None:
            continue
        frames = anim.get("frames") or []
        cf = int(anim["contact_frame"])
        startup = int(anim["startup_ticks"])
        if cf < 0 or cf >= len(frames):
            violations.append(f"PHASE_INVALID_CONTACT_FRAME:{cname}:contact_frame={cf}")
            continue
        ticks_before = sum(max(1, int(frames[k].get("duration_frames") or 1)) for k in range(cf))
        delta = abs(ticks_before - startup)
        sync_checks[cname] = {
            "contact_frame": cf,
            "ticks_before_contact": ticks_before,
            "startup_ticks": startup,
            "tick_delta": delta,
        }
        if delta > int(th["max_contact_hitbox_tick_delta"]):
            violations.append(
                f"PHASE_CONTACT_HITBOX_DESYNC:{cname}:ticks_before={ticks_before} vs startup={startup} (delta={delta})"
            )
    if sync_checks:
        metrics["contact_hitbox_sync"] = sync_checks

    return {
        "gate": SUBGATE_G4,
        "passed": len(violations) == 0,
        "violations": violations,
        "metrics": metrics,
    }


# ---------------------------------------------------------------------------
# G-5: RUNTIME-RASTER-INTEGRITY-01
# ---------------------------------------------------------------------------
def evaluate_runtime_raster_integrity(
    texel_id_image: Optional[ImageInput] = None,
    *,
    telemetry: Optional[Union[Dict[str, Any], Sequence[Dict[str, Any]]]] = None,
    thresholds: Optional[Dict[str, float]] = None,
) -> Dict[str, Any]:
    """
    `RUNTIME-RASTER-INTEGRITY-01` (G-5):
    Audits runtime `texel_id` pass (`uRenderPassMode == 3`) for axis-aligned rectangular
    texel blocks & uniform screen footprint CV, plus optional runtime transform telemetry.
    """
    th = dict(DEFAULT_G5_THRESHOLDS)
    if thresholds:
        th.update(thresholds)

    violations: List[str] = []
    metrics: Dict[str, Any] = {}

    if texel_id_image is not None:
        rgb, alpha = _load_rgba(texel_id_image)
        if alpha is not None:
            fg = (alpha >= 128) & (np.max(rgb, axis=-1) > 4)
        else:
            fg = np.max(rgb, axis=-1) > 4
        fg_cnt = int(np.sum(fg))
        metrics["foreground_pixels"] = fg_cnt

        if fg_cnt < 16:
            violations.append(f"RASTER_INSUFFICIENT_TEXEL_ID_PIXELS:{fg_cnt}")
        else:
            comps = _connected_same_rgb_components(rgb, fg)
            native_1to1_texel_mode = False
            interior = [c for c in comps if not c["touches_bg"] and c["area"] >= 4]
            if not interior:
                interior = [c for c in comps if c["area"] >= 4]
            if not interior:
                native_1to1_texel_mode = True
                interior = [c for c in comps if not c["touches_bg"] and c["area"] >= 1]
                if not interior:
                    interior = [c for c in comps if c["area"] >= 1]
            if not interior:
                violations.append("RASTER_NO_RESOLVABLE_TEXEL_BLOCKS")
            else:
                bws: List[float] = []
                bhs: List[float] = []
                non_rect = 0
                for c in interior:
                    x0, y0, x1, y1 = c["bbox"]
                    bw = float(x1 - x0 + 1)
                    bh = float(y1 - y0 + 1)
                    rect_fill = float(c["area"]) / max(1.0, bw * bh)
                    bws.append(bw)
                    bhs.append(bh)
                    if rect_fill < th["min_block_rect_fill"]:
                        non_rect += 1

                non_axis_ratio = float(non_rect) / float(len(interior))
                w_arr = np.array(bws, dtype=np.float32)
                h_arr = np.array(bhs, dtype=np.float32)
                w_cv = float(np.std(w_arr) / max(1e-6, float(np.mean(w_arr))))
                h_cv = float(np.std(h_arr) / max(1e-6, float(np.mean(h_arr))))

                metrics.update({
                    "native_1to1_texel_mode": native_1to1_texel_mode,
                    "interior_block_count": len(interior),
                    "non_axis_aligned_blocks": non_rect,
                    "non_axis_aligned_ratio": round(non_axis_ratio, 4),
                    "mean_texel_block_w": round(float(np.mean(w_arr)), 3),
                    "mean_texel_block_h": round(float(np.mean(h_arr)), 3),
                    "texel_width_cv": round(w_cv, 4),
                    "texel_height_cv": round(h_cv, 4),
                })

                if non_axis_ratio > th["max_non_axis_aligned_ratio"]:
                    violations.append(
                        f"RASTER_NON_AXIS_ALIGNED_TEXELS:ratio={non_axis_ratio:.4f} > {th['max_non_axis_aligned_ratio']:.3f}"
                    )
                if w_cv > th["max_texel_size_cv"]:
                    violations.append(
                        f"RASTER_NON_UNIFORM_TEXEL_WIDTH:cv={w_cv:.4f} > {th['max_texel_size_cv']:.2f}"
                    )
                if h_cv > th["max_texel_size_cv"]:
                    violations.append(
                        f"RASTER_NON_UNIFORM_TEXEL_HEIGHT:cv={h_cv:.4f} > {th['max_texel_size_cv']:.2f}"
                    )

    if telemetry is not None:
        samples = [telemetry] if isinstance(telemetry, dict) else list(telemetry)
        max_rot = 0.0
        max_sx = 0.0
        max_sy = 0.0
        for s in samples:
            if not isinstance(s, dict):
                continue
            if "rotationZ" in s:
                max_rot = max(max_rot, abs(float(s["rotationZ"])))
            if "scaleX" in s:
                max_sx = max(max_sx, abs(float(s["scaleX"]) - 1.0))
            if "scaleY" in s:
                max_sy = max(max_sy, abs(float(s["scaleY"]) - 1.0))
        metrics["telemetry"] = {
            "sample_count": len(samples),
            "max_abs_rotation_z": round(max_rot, 6),
            "max_abs_scale_x_dev": round(max_sx, 6),
            "max_abs_scale_y_dev": round(max_sy, 6),
        }
        if max_rot > th["max_rotation_z_abs"]:
            violations.append(f"RASTER_TELEMETRY_ROTATION_Z_NONZERO:{max_rot:.5f}")
        if max_sx > th["max_scale_dev_abs"]:
            violations.append(f"RASTER_TELEMETRY_SCALE_X_DISTORTION:{max_sx:.5f}")
        if max_sy > th["max_scale_dev_abs"]:
            violations.append(f"RASTER_TELEMETRY_SCALE_Y_DISTORTION:{max_sy:.5f}")

    return {
        "gate": SUBGATE_G5,
        "passed": len(violations) == 0,
        "violations": violations,
        "metrics": metrics,
    }


# ---------------------------------------------------------------------------
# G-6: ANATOMICAL-GAIT-SANITY-01
# ---------------------------------------------------------------------------
def _opt_float(val: Any) -> Optional[float]:
    if val is None or isinstance(val, bool):
        return None
    try:
        f = float(val)
        return f if math.isfinite(f) else None
    except (TypeError, ValueError):
        return None


def _atlas_has_joint_angles(atlas_meta: Optional[Dict[str, Any]]) -> bool:
    if not isinstance(atlas_meta, dict):
        return False
    anims = atlas_meta.get("animations")
    if not isinstance(anims, dict):
        return False
    for anim in anims.values():
        if not isinstance(anim, dict):
            continue
        for fr in anim.get("frames") or []:
            if isinstance(fr, dict) and isinstance(fr.get("joint_angles"), dict) and len(fr["joint_angles"]) > 0:
                return True
    return False


def _is_idle_clip(name: str, anim: Dict[str, Any]) -> bool:
    nl = name.strip().lower()
    role = str(anim.get("role") or "").strip().lower()
    return nl == "idle" or nl.startswith("idle_") or role == "idle"


def _is_walk_clip(name: str, anim: Dict[str, Any]) -> bool:
    nl = name.strip().lower()
    role = str(anim.get("role") or "").strip().lower()
    return nl == "walk" or nl.startswith("walk_") or role == "walk"


def _is_run_clip(name: str, anim: Dict[str, Any]) -> bool:
    nl = name.strip().lower()
    role = str(anim.get("role") or "").strip().lower()
    if nl in {"run", "sprint", "jog"} or nl.startswith("run_") or nl.startswith("sprint_") or nl.startswith("jog_"):
        return True
    if role in {"run", "sprint", "jog"}:
        return True
    if role == "locomotion" and "walk" not in nl and any(tok in nl for tok in ("run", "sprint", "jog")):
        return True
    return False


def _is_jump_clip(name: str, anim: Dict[str, Any]) -> bool:
    nl = name.strip().lower()
    role = str(anim.get("role") or "").strip().lower()
    return nl == "jump" or nl.startswith("jump_") or role in {"jump", "airborne", "jump_ascent"}


def _is_shoot_clip(name: str, anim: Dict[str, Any]) -> bool:
    nl = name.strip().lower()
    role = str(anim.get("role") or "").strip().lower()
    if any(tok in nl for tok in ("shoot", "ranged", "fire", "aim")) or role in {"shoot", "ranged", "fire", "aim"}:
        return True
    for fr in anim.get("frames") or []:
        if isinstance(fr, dict):
            ja = fr.get("joint_angles")
            if isinstance(ja, dict) and _opt_float(ja.get("aim_pitch_deg")) is not None:
                return True
    return False


def _is_melee_clip(name: str, anim: Dict[str, Any]) -> bool:
    if _is_shoot_clip(name, anim):
        return False
    nl = name.strip().lower()
    role = str(anim.get("role") or "").strip().lower()
    if nl.startswith("combo") or any(tok in nl for tok in ("attack", "melee", "slash", "strike", "punch", "kick")):
        return True
    return role in {"attack", "melee", "combo"}


def evaluate_anatomical_gait_sanity(
    atlas_meta: Dict[str, Any],
    albedo_atlas: Optional[ImageInput] = None,
    *,
    thresholds: Optional[Dict[str, float]] = None,
) -> Dict[str, Any]:
    """
    `ANATOMICAL-GAIT-SANITY-01` (G-6):
    Audits biomechanical joint angles (`joint_angles`) across idle, walk, run, jump,
    horizontal ranged shooting, and melee contact frames, plus idle head aspect ratio
    and head-to-body height proportion from `focal_bbox_px` / `albedo_atlas`.
    """
    th = dict(DEFAULT_G6_THRESHOLDS)
    if thresholds:
        th.update(thresholds)

    if not isinstance(atlas_meta, dict):
        return {
            "gate": SUBGATE_G6_GAIT_SANITY,
            "passed": False,
            "violations": ["GAIT_INVALID_MANIFEST"],
            "metrics": {},
        }

    anims = atlas_meta.get("animations")
    if not isinstance(anims, dict):
        anims = {}

    violations: List[str] = []
    clip_metrics: Dict[str, Any] = {}
    metrics: Dict[str, Any] = {"clips": clip_metrics}

    # --- 1A. Idle head aspect ratio & head-to-body height ratio ---
    fb = _extract_idle_focal_bbox(atlas_meta)
    head_aspect_wh: Optional[float] = None
    head_h_for_ratio: Optional[float] = None
    body_h: Optional[float] = None

    if albedo_atlas is not None:
        rgb, alpha = _load_rgba(albedo_atlas)
        rect = _extract_idle_rect(atlas_meta, rgb.shape[:2])
        rgb_c, alpha_c = _extract_cell_if_requested(rgb, alpha, rect)
        fg = (alpha_c >= 128) if alpha_c is not None else (np.max(rgb_c, axis=-1) > 4)
        if np.any(fg):
            ys, _ = np.where(fg)
            body_h = float(int(ys.max()) - int(ys.min()) + 1)
            if fb is not None:
                fx, fy, fw, fh = [float(v) for v in fb]
                fb_aspect = fw / max(1.0, fh)
                h_cell, w_cell = fg.shape
                fx0, fy0 = max(0, int(round(fx))), max(0, int(round(fy)))
                fx1, fy1 = min(w_cell, int(round(fx + max(1.0, fw)))), min(h_cell, int(round(fy + max(1.0, fh))))
                fmask = fg[fy0:fy1, fx0:fx1]
                if int(np.sum(fmask)) >= 12:
                    fys, fxs = np.where(fmask)
                    tight_w = float(int(fxs.max()) - int(fxs.min()) + 1)
                    tight_h = float(int(fys.max()) - int(fys.min()) + 1)
                    if tight_w >= 4.0 and tight_h >= 4.0:
                        tight_aspect = tight_w / tight_h
                        head_aspect_wh = max(fb_aspect, tight_aspect)
                        head_h_for_ratio = tight_h
                    else:
                        head_aspect_wh = fb_aspect
                        head_h_for_ratio = fh
                else:
                    head_aspect_wh = fb_aspect
                    head_h_for_ratio = fh
    elif fb is not None:
        fx, fy, fw, fh = [float(v) for v in fb]
        head_aspect_wh = fw / max(1.0, fh)
        head_h_for_ratio = fh
        explicit_body_h = _opt_float(atlas_meta.get("body_height_px"))
        foot_baseline = _opt_float(atlas_meta.get("foot_baseline_px"))
        if explicit_body_h is not None and explicit_body_h > 0.0:
            body_h = explicit_body_h
        elif foot_baseline is not None and foot_baseline > fy + fh:
            body_h = foot_baseline - fy

    if head_aspect_wh is not None:
        metrics["idle_head_aspect_wh"] = round(head_aspect_wh, 4)
        if head_aspect_wh > th["max_idle_head_aspect_wh"]:
            violations.append(
                f"GAIT_DISTORTED_HEAD_ASPECT:wh={head_aspect_wh:.3f} > {th['max_idle_head_aspect_wh']:.2f}"
            )

    if head_h_for_ratio is not None and body_h is not None and body_h > 0.0:
        head_body_ratio = head_h_for_ratio / body_h
        metrics["idle_head_to_body_height_ratio"] = round(head_body_ratio, 4)
        if not (th["min_head_to_body_height_ratio"] <= head_body_ratio <= th["max_head_to_body_height_ratio"]):
            violations.append(
                f"GAIT_HEAD_PROPORTION_OUT_OF_RANGE:ratio={head_body_ratio:.4f} not in "
                f"[{th['min_head_to_body_height_ratio']:.2f}, {th['max_head_to_body_height_ratio']:.2f}]"
            )

    joint_angle_frame_count = 0
    max_idle_min_knee_th = th["max_idle_knee_flex_deg"]
    max_idle_max_knee_th = float(th.get("max_idle_max_knee_flex_deg", max_idle_min_knee_th + 4.0))

    for cname, anim in anims.items():
        if not isinstance(anim, dict):
            continue
        frames = anim.get("frames") or []
        ja_frames: List[Tuple[int, Dict[str, Any], Dict[str, Any]]] = []
        for idx, fr in enumerate(frames):
            if not isinstance(fr, dict):
                continue
            ja = fr.get("joint_angles")
            if isinstance(ja, dict) and len(ja) > 0:
                ja_frames.append((idx, fr, ja))
                joint_angle_frame_count += 1

        if not ja_frames:
            continue

        # --- 1B. Idle neutral knees ---
        if _is_idle_clip(cname, anim):
            frame_min_knees: List[float] = []
            frame_max_knees: List[float] = []
            for _, _, ja in ja_frames:
                ks = [v for v in (_opt_float(ja.get("knee_l_deg")), _opt_float(ja.get("knee_r_deg"))) if v is not None]
                if ks:
                    frame_min_knees.append(min(ks))
                    frame_max_knees.append(max(ks))
            if frame_min_knees:
                worst_min_k = max(frame_min_knees)
                worst_max_k = max(frame_max_knees)
                clip_ok = True
                if worst_min_k > max_idle_min_knee_th or worst_max_k > max_idle_max_knee_th:
                    clip_ok = False
                    violations.append(
                        f"GAIT_BENT_IDLE_KNEES:{cname}:min_knee={worst_min_k:.1f}deg (max {max_idle_min_knee_th:.1f}), "
                        f"max_knee={worst_max_k:.1f}deg (max {max_idle_max_knee_th:.1f})"
                    )
                clip_metrics[cname] = {
                    "category": "idle",
                    "worst_frame_min_knee_deg": round(worst_min_k, 2),
                    "worst_frame_max_knee_deg": round(worst_max_k, 2),
                    "passed": clip_ok,
                }

        # --- 2. Walk stride knee extension & swing flexion ---
        if _is_walk_clip(cname, anim):
            knees: List[float] = []
            for _, _, ja in ja_frames:
                for key in ("knee_l_deg", "knee_r_deg"):
                    v = _opt_float(ja.get(key))
                    if v is not None:
                        knees.append(v)
            if knees:
                min_k = min(knees)
                max_k = max(knees)
                excursion = max_k - min_k
                clip_ok = True
                if min_k > th["max_walk_stance_knee_deg"]:
                    clip_ok = False
                    violations.append(
                        f"GAIT_BENT_WALK_STANCE_KNEE:{cname}:min_knee={min_k:.1f}deg > {th['max_walk_stance_knee_deg']:.1f}deg"
                    )
                if max_k < th["min_walk_swing_knee_deg"] or excursion < th["min_walk_knee_excursion_deg"]:
                    clip_ok = False
                    violations.append(
                        f"GAIT_STIFF_WALK_KNEES:{cname}:max_knee={max_k:.1f}deg (min {th['min_walk_swing_knee_deg']:.1f}), "
                        f"excursion={excursion:.1f}deg (min {th['min_walk_knee_excursion_deg']:.1f})"
                    )
                if max_k > th["max_walk_swing_knee_deg"]:
                    clip_ok = False
                    violations.append(
                        f"GAIT_EXCESSIVE_WALK_KNEE_FLEX:{cname}:max_knee={max_k:.1f}deg > {th['max_walk_swing_knee_deg']:.1f}deg"
                    )
                clip_metrics[cname] = {
                    "category": "walk",
                    "min_knee_deg": round(min_k, 2),
                    "max_knee_deg": round(max_k, 2),
                    "knee_excursion_deg": round(excursion, 2),
                    "passed": clip_ok,
                }

        # --- 3. Run heel-kick swing knee & bent pumping elbows ---
        if _is_run_clip(cname, anim):
            knees = []
            elbows: List[float] = []
            for _, _, ja in ja_frames:
                for key in ("knee_l_deg", "knee_r_deg"):
                    v = _opt_float(ja.get(key))
                    if v is not None:
                        knees.append(v)
                for key in ("elbow_l_deg", "elbow_r_deg"):
                    v = _opt_float(ja.get(key))
                    if v is not None:
                        elbows.append(v)
            if knees or elbows:
                clip_ok = True
                rep: Dict[str, Any] = {"category": "run"}
                if knees:
                    max_k = max(knees)
                    rep["max_knee_deg"] = round(max_k, 2)
                    if max_k < th["min_run_swing_knee_deg"]:
                        clip_ok = False
                        violations.append(
                            f"GAIT_FLAT_RUN_RECOVERY:{cname}:max_knee={max_k:.1f}deg < {th['min_run_swing_knee_deg']:.1f}deg"
                        )
                if elbows:
                    mean_e = float(np.mean(elbows))
                    rep["mean_elbow_flex_deg"] = round(mean_e, 2)
                    if mean_e < th["min_run_elbow_flex_deg"]:
                        clip_ok = False
                        violations.append(
                            f"GAIT_STRAIGHT_RUN_ELBOWS:{cname}:mean_elbow={mean_e:.1f}deg < {th['min_run_elbow_flex_deg']:.1f}deg"
                        )
                    elif mean_e > th["max_run_elbow_flex_deg"]:
                        clip_ok = False
                        violations.append(
                            f"GAIT_OVERFLEXED_RUN_ELBOWS:{cname}:mean_elbow={mean_e:.1f}deg > {th['max_run_elbow_flex_deg']:.1f}deg"
                        )
                rep["passed"] = clip_ok
                clip_metrics[cname] = rep

        # --- 4. Jump shoulder raise discipline (no overhead HURRAY arms) ---
        if _is_jump_clip(cname, anim):
            raises: List[float] = []
            for _, _, ja in ja_frames:
                for key in ("shoulder_raise_l_deg", "shoulder_raise_r_deg"):
                    v = _opt_float(ja.get(key))
                    if v is not None:
                        raises.append(v)
            if raises:
                max_raise = max(raises)
                clip_ok = max_raise <= th["max_jump_shoulder_raise_deg"]
                if not clip_ok:
                    violations.append(
                        f"GAIT_OVERHEAD_JUMP_ARMS:{cname}:max_shoulder_raise={max_raise:.1f}deg > {th['max_jump_shoulder_raise_deg']:.1f}deg"
                    )
                clip_metrics[cname] = {
                    "category": "jump",
                    "max_shoulder_raise_deg": round(max_raise, 2),
                    "passed": clip_ok,
                }

        # --- 5. Shoot horizontal aim discipline ---
        if _is_shoot_clip(cname, anim):
            pitch_entries: List[Tuple[int, str, float]] = []
            for idx, fr, ja in ja_frames:
                p = _opt_float(ja.get("aim_pitch_deg"))
                if p is not None:
                    phase_s = str(fr.get("phase") or "").strip().lower()
                    pitch_entries.append((idx, phase_s, p))
            if pitch_entries:
                aim_fire = [e for e in pitch_entries if any(tok in e[1] for tok in ("aim", "fire", "shoot"))]
                recoil = [e for e in pitch_entries if "recoil" in e[1]]
                no_phase = [e for e in pitch_entries if not e[1]]
                if aim_fire:
                    audited = aim_fire + no_phase
                elif recoil:
                    audited = recoil + no_phase
                else:
                    audited = pitch_entries
                max_abs_pitch = max(abs(e[2]) for e in audited)
                clip_ok = max_abs_pitch <= th["max_shoot_aim_pitch_abs_deg"]
                if not clip_ok:
                    violations.append(
                        f"GAIT_NON_HORIZONTAL_SHOOT_AIM:{cname}:max_abs_pitch={max_abs_pitch:.1f}deg > {th['max_shoot_aim_pitch_abs_deg']:.1f}deg"
                    )
                clip_metrics[cname] = {
                    "category": "shoot",
                    "audited_frame_count": len(audited),
                    "max_abs_aim_pitch_deg": round(max_abs_pitch, 2),
                    "passed": clip_ok,
                }

        # --- 6. Melee contact-frame arm discipline ---
        if _is_melee_clip(cname, anim):
            contact_indices: List[int] = []
            cf = anim.get("contact_frame")
            if cf is not None and 0 <= int(cf) < len(frames):
                contact_indices.append(int(cf))
            for idx, fr in enumerate(frames):
                if isinstance(fr, dict) and bool(fr.get("hold")) and idx not in contact_indices:
                    contact_indices.append(idx)
            if not contact_indices:
                for idx, fr in enumerate(frames):
                    if isinstance(fr, dict):
                        ph = str(fr.get("phase") or "").strip().lower()
                        if any(tok in ph for tok in ("contact", "impact")) and idx not in contact_indices:
                            contact_indices.append(idx)

            audited_contacts: List[Dict[str, Any]] = []
            clip_ok = True
            for c_idx in contact_indices:
                fr = frames[c_idx]
                if not isinstance(fr, dict):
                    continue
                ja = fr.get("joint_angles")
                if not isinstance(ja, dict) or not ja:
                    continue
                el = _opt_float(ja.get("elbow_l_deg"))
                er = _opt_float(ja.get("elbow_r_deg"))
                srl = _opt_float(ja.get("shoulder_raise_l_deg"))
                srr = _opt_float(ja.get("shoulder_raise_r_deg"))

                active_arm_hint = str(
                    ja.get("active_arm") or fr.get("active_arm") or anim.get("active_arm") or ""
                ).strip().lower()
                if active_arm_hint in {"l", "left"}:
                    active_elbow = el
                    active_raise = srl
                elif active_arm_hint in {"r", "right"}:
                    active_elbow = er
                    active_raise = srr
                elif srl is not None and srr is not None and abs(srl - srr) > 5.0:
                    if srl > srr:
                        active_elbow = el
                        active_raise = srl
                    else:
                        active_elbow = er
                        active_raise = srr
                else:
                    elbows_avail = [v for v in (el, er) if v is not None]
                    raises_avail = [v for v in (srl, srr) if v is not None]
                    active_elbow = min(elbows_avail) if elbows_avail else None
                    active_raise = max(raises_avail) if raises_avail else None

                if active_elbow is not None and active_elbow < th["min_melee_contact_elbow_flex_deg"]:
                    clip_ok = False
                    violations.append(
                        f"GAIT_LOCKED_MELEE_ELBOW:{cname}:frame={c_idx}:elbow={active_elbow:.1f}deg < {th['min_melee_contact_elbow_flex_deg']:.1f}deg"
                    )
                if active_raise is not None and active_raise > th["max_melee_shoulder_raise_deg"]:
                    clip_ok = False
                    violations.append(
                        f"GAIT_OVERHEAD_MELEE_SHOULDER:{cname}:frame={c_idx}:shoulder_raise={active_raise:.1f}deg > {th['max_melee_shoulder_raise_deg']:.1f}deg"
                    )
                audited_contacts.append({
                    "frame": c_idx,
                    "active_elbow_deg": round(active_elbow, 2) if active_elbow is not None else None,
                    "active_shoulder_raise_deg": round(active_raise, 2) if active_raise is not None else None,
                })

            if audited_contacts:
                clip_metrics[cname] = {
                    "category": "melee",
                    "contact_frames": audited_contacts,
                    "passed": clip_ok,
                }

    metrics["joint_angle_frame_count"] = joint_angle_frame_count
    if joint_angle_frame_count == 0:
        violations.append("GAIT_MISSING_JOINT_ANGLES_TELEMETRY:no frames with joint_angles found")

    return {
        "gate": SUBGATE_G6_GAIT_SANITY,
        "passed": len(violations) == 0,
        "violations": violations,
        "metrics": metrics,
    }


# ---------------------------------------------------------------------------
# Unified Atlas + Optional Runtime Audit Entrypoint
# ---------------------------------------------------------------------------
def evaluate_character_craft_and_raster_suite(
    atlas_json_path: Union[Path, str],
    *,
    texel_id_png: Optional[Union[Path, str]] = None,
    telemetry_json: Optional[Union[Path, str]] = None,
    enemy_atlases: Optional[Sequence[Union[Path, str]]] = None,
    require_gait_sanity: bool = False,
) -> Dict[str, Any]:
    atlas_path = Path(atlas_json_path).resolve()
    root_dir = atlas_path.parent
    meta = json.loads(atlas_path.read_text(encoding="utf-8"))
    files = meta.get("files") or {}
    alb_path = root_dir / str(files["albedo"])
    emi_path = (root_dir / str(files["emission"])) if files.get("emission") and (root_dir / str(files["emission"])).is_file() else None
    orm_path = (root_dir / str(files["orm"])) if files.get("orm") and (root_dir / str(files["orm"])).is_file() else None

    enemy_crops: List[Dict[str, Any]] = []
    for ep in enemy_atlases or []:
        epath = Path(ep).resolve()
        if not epath.is_file():
            continue
        emeta = json.loads(epath.read_text(encoding="utf-8"))
        efiles = emeta.get("files") or {}
        if not efiles.get("albedo"):
            continue
        entry: Dict[str, Any] = {
            "albedo": epath.parent / efiles["albedo"],
            "atlas_meta": emeta,
        }
        if efiles.get("emission") and (epath.parent / efiles["emission"]).is_file():
            entry["emission"] = epath.parent / efiles["emission"]
        enemy_crops.append(entry)

    g1 = evaluate_focal_dominance(
        alb_path,
        emission=emi_path,
        orm=orm_path,
        atlas_meta=meta,
        enemy_focal_crops=enemy_crops or None,
    )
    g2 = evaluate_pixel_cluster_integrity(alb_path, atlas_meta=meta)
    g3 = evaluate_ground_contact_and_stride(meta)
    g4 = evaluate_phase_silhouette_sync(alb_path, meta)

    subgates: Dict[str, Any] = {
        SUBGATE_G1: g1,
        SUBGATE_G2: g2,
        SUBGATE_G3: g3,
        SUBGATE_G4: g4,
    }

    if texel_id_png is not None or telemetry_json is not None:
        telem = json.loads(Path(telemetry_json).read_text(encoding="utf-8")) if telemetry_json else None
        g5 = evaluate_runtime_raster_integrity(texel_id_png, telemetry=telem)
        subgates[SUBGATE_G5] = g5

    if require_gait_sanity or _atlas_has_joint_angles(meta):
        g6 = evaluate_anatomical_gait_sanity(meta, albedo_atlas=alb_path)
        subgates[SUBGATE_G6_GAIT_SANITY] = g6

    all_passed = all(bool(sg["passed"]) for sg in subgates.values())
    all_violations: List[str] = []
    for sg_name, sg in subgates.items():
        for v in sg.get("violations") or []:
            all_violations.append(f"[{sg_name}] {v}")

    return {
        "gate": GATE_ID,
        "atlas": atlas_path.name,
        "outfit_id": meta.get("outfit_id"),
        "passed": all_passed,
        "violation_count": len(all_violations),
        "violations": all_violations,
        "subgates": subgates,
    }


evaluate_character_atlas_suite = evaluate_character_craft_and_raster_suite


def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="LUDUS-HARNESS v8.2 Character Craft, Contact, Silhouette, Raster & Gait Gate")
    ap.add_argument("--atlas-json", required=True, help="Path to *_atlas.json manifest")
    ap.add_argument("--texel-id-png", default=None, help="Optional runtime uRenderPassMode==3 texel-ID PNG")
    ap.add_argument("--telemetry-json", default=None, help="Optional runtime transform telemetry JSON")
    ap.add_argument("--enemy-atlases", nargs="*", default=None, help="Optional enemy *_atlas.json paths for G-1 separability")
    ap.add_argument(
        "--require-gait-sanity",
        action="store_true",
        help="Require G-6 (ANATOMICAL-GAIT-SANITY-01) even if atlas_meta omits joint_angles",
    )
    args = ap.parse_args(argv)

    res = evaluate_character_craft_and_raster_suite(
        args.atlas_json,
        texel_id_png=args.texel_id_png,
        telemetry_json=args.telemetry_json,
        enemy_atlases=args.enemy_atlases,
        require_gait_sanity=bool(args.require_gait_sanity),
    )
    print(json.dumps(res, indent=2, ensure_ascii=False))
    return 0 if res["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
