#!/usr/bin/env python3
"""
LUDUS-HARNESS v7.7 — Universal Dynamic Environment, Weather & Actor Physical Coupling Gate
(`verifiers/environment_interaction_gate.py`, Gate ID: `ENVIRONMENT-INTERACTION-01`)

100% game-agnostic, genre-agnostic, name-agnostic, pure NumPy + Pillow counterfactual
verifier adhering strictly to AGENTS.md Iron Rule 1 (Zero Game-Specific Hacks).

Verifies genuine physical coupling between Time-of-Day, Weather, Ground Surfaces, Actors,
and Storm/Lightning events from real rendered RGB frames + optional ROI/telemetry dicts:

  1. `TOD-PHYSICAL-RESPONSE-01` (`evaluate_tod_physical_response`):
     Compares daytime (`day_clear`) vs nocturnal (`night_rain` / `night_clear`) frames.
     Verifies upper sky luminance shift, scene-wide luminance shift, warm/cool OKLab
     chromaticity shift, AND non-uniform spatial lighting response (sky-to-ground ratio
     change + non-affine spatial residual), rejecting flat uniform full-frame tint overlays.
  2. `WEATHER-SURFACE-PUDDLE-01` (`evaluate_weather_surface_puddle`):
     Compares dry vs wet/rain ground/road ROI (bottom 30% or caller-supplied `ground_roi`).
     Verifies measurable structural pixel change plus high-luminance specular/reflection
     tail boost (`p95 - p50`) and/or porous wet-surface midtone darkening with non-uniform
     surface response, rejecting static wet-only textures and flat global darkening.
  3. `ACTOR-WETNESS-INTERACTION-01` (`evaluate_actor_wetness_interaction`):
     Compares dry actor crop vs rain-soaked actor crop (direct crops or full frames with
     `actor_bbox`). Verifies porous-cloth midtone darkening (`>= 4%` relative drop) and/or
     wet-film specular/rim catch rise plus non-trivial visual diff, rejecting constant
     actor shading (`diff == 0`) and crude uniform blackening where specular collapses.
  4. `STORM-LIGHTNING-RESPONSE-01` (`evaluate_storm_lightning_response`):
     Compares thunderstorm ambient frame vs lightning-flash frame (and optional
     `reduced_motion` flash frame). Verifies directional/sky HDR flash boost without
     saturating the entire frame into a flat white rectangle (`clipped_white_ratio < 0.75`),
     and verifies `reduced_motion` flash peak clamping (`rm_delta <= normal_delta`).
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

from oklch_palette_engine import rgb_to_oklab
from readability_25d_gate import detect_active_viewport_bounds

GATE_ID = "ENVIRONMENT-INTERACTION-01"
SUBGATE_ID_TOD = "TOD-PHYSICAL-RESPONSE-01"
SUBGATE_ID_PUDDLE = "WEATHER-SURFACE-PUDDLE-01"
SUBGATE_ID_ACTOR_WET = "ACTOR-WETNESS-INTERACTION-01"
SUBGATE_ID_LIGHTNING = "STORM-LIGHTNING-RESPONSE-01"

ImageInput = Union[Path, str, np.ndarray, Image.Image]
ROISpec = Sequence[float]


# =============================================================================
# Shared Image, ROI & Counterfactual Signal Helpers
# =============================================================================
def _load_rgb_and_alpha(source: ImageInput) -> Tuple[np.ndarray, Optional[np.ndarray]]:
    """Load an image into contiguous RGB uint8 `(H, W, 3)` plus optional alpha `(H, W)`."""
    if isinstance(source, np.ndarray):
        arr = source
        if arr.ndim == 2:
            rgb = np.repeat(arr[:, :, None], 3, axis=-1)
            return np.ascontiguousarray(np.clip(rgb, 0, 255).astype(np.uint8)), None
        if arr.ndim == 3 and arr.shape[2] == 4:
            rgb = np.ascontiguousarray(np.clip(arr[:, :, :3], 0, 255).astype(np.uint8))
            alpha = np.ascontiguousarray(np.clip(arr[:, :, 3], 0, 255).astype(np.uint8))
            return rgb, alpha
        if arr.ndim == 3 and arr.shape[2] >= 3:
            return np.ascontiguousarray(np.clip(arr[:, :, :3], 0, 255).astype(np.uint8)), None
        raise ValueError(f"Unsupported ndarray shape for image: {arr.shape}")
    if isinstance(source, Image.Image):
        im = source
    else:
        im = Image.open(Path(source))
    if "A" in im.getbands():
        rgba = np.asarray(im.convert("RGBA"), dtype=np.uint8)
        return np.ascontiguousarray(rgba[:, :, :3]), np.ascontiguousarray(rgba[:, :, 3])
    return np.ascontiguousarray(np.asarray(im.convert("RGB"), dtype=np.uint8)), None


def _align_pair(
    img_a: ImageInput,
    img_b: ImageInput,
    *,
    letterbox_crop: bool = True,
) -> Tuple[np.ndarray, np.ndarray, Optional[np.ndarray], Optional[np.ndarray], Dict[str, Any]]:
    """Load and spatially align two frames (cropping shared active letterbox bounds)."""
    rgb_a, alpha_a = _load_rgb_and_alpha(img_a)
    rgb_b, alpha_b = _load_rgb_and_alpha(img_b)

    ha, wa = rgb_a.shape[:2]
    if letterbox_crop:
        y0, y1, bounds = detect_active_viewport_bounds(rgb_a)
        crop_a = rgb_a[y0:y1, :, :]
        alpha_a_c = alpha_a[y0:y1, :] if alpha_a is not None else None
    else:
        y0, y1 = 0, ha
        crop_a = rgb_a
        alpha_a_c = alpha_a
        bounds = {
            "image_height": int(ha),
            "image_width": int(wa),
            "active_y_top": 0,
            "active_y_bottom": int(ha),
            "active_height": int(ha),
            "excluded_letterbox_rows": 0,
            "letterbox_detected": False,
        }

    th, tw = crop_a.shape[:2]
    if rgb_b.shape[:2] == rgb_a.shape[:2]:
        crop_b = rgb_b[y0:y1, :, :]
        alpha_b_c = alpha_b[y0:y1, :] if alpha_b is not None else None
    else:
        if letterbox_crop:
            yb0, yb1, _ = detect_active_viewport_bounds(rgb_b)
            sub_b = rgb_b[yb0:yb1, :, :]
            sub_ab = alpha_b[yb0:yb1, :] if alpha_b is not None else None
        else:
            sub_b = rgb_b
            sub_ab = alpha_b
        crop_b = np.asarray(
            Image.fromarray(sub_b, mode="RGB").resize((tw, th), Image.Resampling.BILINEAR),
            dtype=np.uint8,
        )
        if sub_ab is not None:
            alpha_b_c = np.asarray(
                Image.fromarray(sub_ab, mode="L").resize((tw, th), Image.Resampling.NEAREST),
                dtype=np.uint8,
            )
        else:
            alpha_b_c = None

    return crop_a, crop_b, alpha_a_c, alpha_b_c, bounds


def _resolve_roi_slices(
    shape_hw: Tuple[int, int],
    roi: Optional[ROISpec],
    default_norm_box: Tuple[float, float, float, float],
) -> Tuple[slice, slice, List[int]]:
    """
    Resolve an ROI `(x0, y0, x1, y1)` in either normalized `[0, 1]` coordinates or pixel
    coordinates into clamped `(slice_y, slice_x, [x0, y0, x1, y1])`.
    """
    h, w = shape_hw
    if roi is None:
        nx0, ny0, nx1, ny1 = default_norm_box
        x0 = int(round(nx0 * w))
        y0 = int(round(ny0 * h))
        x1 = int(round(nx1 * w))
        y1 = int(round(ny1 * h))
    else:
        vals = [float(v) for v in roi]
        if len(vals) != 4:
            raise ValueError(f"ROI must have 4 elements (x0, y0, x1, y1), got {len(vals)}")
        is_norm = all(0.0 <= v <= 1.0 for v in vals) and (vals[2] <= 1.0 and vals[3] <= 1.0)
        if is_norm:
            x0 = int(round(vals[0] * w))
            y0 = int(round(vals[1] * h))
            x1 = int(round(vals[2] * w))
            y1 = int(round(vals[3] * h))
        else:
            x0, y0, x1, y1 = [int(round(v)) for v in vals]

    x0 = max(0, min(w - 1, x0))
    y0 = max(0, min(h - 1, y0))
    x1 = max(x0 + 1, min(w, x1))
    y1 = max(y0 + 1, min(h, y1))
    return slice(y0, y1), slice(x0, x1), [x0, y0, x1, y1]


def _per_channel_affine_residual_rmse(
    src_rgb01: np.ndarray,
    dst_rgb01: np.ndarray,
    mask: Optional[np.ndarray] = None,
) -> Tuple[float, float]:
    """
    Fit a global per-channel affine model `dst_c ≈ a_c * src_c + b_c` (capturing any uniform
    brightness scale, tint multiply, or uniform color-wash overlay) and return
    `(residual_rmse, r2_score)`.

    - Pure uniform tint overlay / multiplicative color grade: `residual_rmse ≈ 0.001..0.005`,
      `r2 ≈ 0.99+`.
    - Genuine spatially varying physical lighting / puddles / wet-film rim response:
      large `residual_rmse` and lower `r2`.
    """
    if mask is not None and np.any(mask):
        x = src_rgb01[mask].reshape(-1, 3).astype(np.float64)
        y = dst_rgb01[mask].reshape(-1, 3).astype(np.float64)
    else:
        x = src_rgb01.reshape(-1, 3).astype(np.float64)
        y = dst_rgb01.reshape(-1, 3).astype(np.float64)

    if x.shape[0] < 8:
        return 0.0, 1.0

    # Exclude hard-clipped endpoints on dst so saturation doesn't spoof non-linearity on flat overlays
    unclipped = np.all((y > 0.01) & (y < 0.99), axis=-1)
    if int(np.sum(unclipped)) >= max(16, int(0.15 * x.shape[0])):
        x = x[unclipped]
        y = y[unclipped]

    sq_errs = []
    ss_res_total = 0.0
    ss_tot_total = 0.0
    for c in range(3):
        xc = x[:, c]
        yc = y[:, c]
        xm = float(np.mean(xc))
        ym = float(np.mean(yc))
        var_x = float(np.mean((xc - xm) ** 2))
        if var_x > 1e-10:
            cov_xy = float(np.mean((xc - xm) * (yc - ym)))
            a = cov_xy / var_x
            b = ym - a * xm
        else:
            a = 0.0
            b = ym
        pred = a * xc + b
        err = yc - pred
        sq_errs.append(float(np.mean(err * err)))
        ss_res_total += float(np.sum(err * err))
        ss_tot_total += float(np.sum((yc - ym) ** 2))

    rmse = math.sqrt(sum(sq_errs) / 3.0)
    r2 = 1.0 - (ss_res_total / max(ss_tot_total, 1e-12)) if ss_tot_total > 1e-10 else 1.0
    return float(rmse), float(np.clip(r2, 0.0, 1.0))


# =============================================================================
# Sub-gate 1: TOD-PHYSICAL-RESPONSE-01
# =============================================================================
def evaluate_tod_physical_response(
    day_img: ImageInput,
    night_img: ImageInput,
    *,
    sky_roi: Optional[ROISpec] = None,
    ground_roi: Optional[ROISpec] = None,
    letterbox_crop: bool = True,
    min_sky_luma_delta: float = 0.06,
    min_scene_luma_delta: float = 0.03,
    min_mean_abs_diff: float = 0.03,
    min_chroma_shift: float = 0.012,
    min_ratio_rel_change: float = 0.08,
    min_band_delta_divergence: float = 0.035,
    min_affine_residual_rmse: float = 0.020,
) -> Dict[str, Any]:
    """
    `TOD-PHYSICAL-RESPONSE-01`:
      Verifies physical Time-of-Day lighting response between daytime (`day_clear`) and
      nocturnal (`night_rain` / `night_clear`) frames:
        1. Upper sky band daytime luminance delta >= `min_sky_luma_delta`
        2. Scene-wide mean luminance & visual pixel shift
        3. Warm/cool OKLab chromaticity shift
        4. Non-uniform spatial response (sky-vs-ground luminance ratio shifts non-uniformly
           AND global per-channel affine tint fit leaves significant spatial residual),
           blocking fake uniform full-frame tint/multiply overlays.
    """
    day_rgb, night_rgb, _, _, bounds = _align_pair(day_img, night_img, letterbox_crop=letterbox_crop)
    h, w = day_rgb.shape[:2]

    sky_sy, sky_sx, sky_px = _resolve_roi_slices((h, w), sky_roi, (0.0, 0.0, 1.0, 0.30))
    gnd_sy, gnd_sx, gnd_px = _resolve_roi_slices((h, w), ground_roi, (0.0, 0.70, 1.0, 1.0))

    day_f = day_rgb.astype(np.float32) / 255.0
    night_f = night_rgb.astype(np.float32) / 255.0
    mean_abs_diff = float(np.mean(np.abs(day_f - night_f)))

    day_lab = rgb_to_oklab(day_rgb.astype(np.float32))
    night_lab = rgb_to_oklab(night_rgb.astype(np.float32))

    day_L = day_lab[:, :, 0]
    night_L = night_lab[:, :, 0]

    day_sky_L = float(np.mean(day_L[sky_sy, sky_sx]))
    night_sky_L = float(np.mean(night_L[sky_sy, sky_sx]))
    sky_luma_delta = day_sky_L - night_sky_L

    day_gnd_L = float(np.mean(day_L[gnd_sy, gnd_sx]))
    night_gnd_L = float(np.mean(night_L[gnd_sy, gnd_sx]))
    ground_luma_delta = day_gnd_L - night_gnd_L

    day_scene_L = float(np.mean(day_L))
    night_scene_L = float(np.mean(night_L))
    scene_luma_delta = day_scene_L - night_scene_L

    # OKLab chromaticity shift on upper sky & full scene (warm +b / cool -b and a axis)
    day_sky_a = float(np.mean(day_lab[sky_sy, sky_sx, 1]))
    day_sky_b = float(np.mean(day_lab[sky_sy, sky_sx, 2]))
    night_sky_a = float(np.mean(night_lab[sky_sy, sky_sx, 1]))
    night_sky_b = float(np.mean(night_lab[sky_sy, sky_sx, 2]))
    sky_chroma_shift = math.hypot(day_sky_a - night_sky_a, day_sky_b - night_sky_b)

    day_sc_a = float(np.mean(day_lab[:, :, 1]))
    day_sc_b = float(np.mean(day_lab[:, :, 2]))
    night_sc_a = float(np.mean(night_lab[:, :, 1]))
    night_sc_b = float(np.mean(night_lab[:, :, 2]))
    scene_chroma_shift = math.hypot(day_sc_a - night_sc_a, day_sc_b - night_sc_b)
    eff_chroma_shift = max(sky_chroma_shift, scene_chroma_shift)

    # Anti-uniform-tint check: sky-to-ground luminance ratio change + spatial non-affine residual
    sky_gnd_ratio_day = day_sky_L / max(day_gnd_L, 0.03)
    sky_gnd_ratio_night = night_sky_L / max(night_gnd_L, 0.03)
    ratio_rel_change = abs(sky_gnd_ratio_day - sky_gnd_ratio_night) / max(
        sky_gnd_ratio_day, sky_gnd_ratio_night, 0.05
    )
    band_delta_divergence = abs(sky_luma_delta - ground_luma_delta)
    affine_rmse, affine_r2 = _per_channel_affine_residual_rmse(day_f, night_f)

    sky_shift_ok = sky_luma_delta >= min_sky_luma_delta
    scene_shift_ok = (scene_luma_delta >= min_scene_luma_delta) and (mean_abs_diff >= min_mean_abs_diff)
    chroma_shift_ok = eff_chroma_shift >= min_chroma_shift
    non_uniform_ratio_ok = (ratio_rel_change >= min_ratio_rel_change) or (
        band_delta_divergence >= min_band_delta_divergence
    )
    non_affine_ok = affine_rmse >= min_affine_residual_rmse
    non_uniform_lighting_ok = non_uniform_ratio_ok and non_affine_ok

    checks = {
        "sky_luma_shift_ok": sky_shift_ok,
        "scene_luma_shift_ok": scene_shift_ok,
        "chromaticity_shift_ok": chroma_shift_ok,
        "non_uniform_sky_ground_ratio_ok": non_uniform_ratio_ok,
        "non_uniform_spatial_response_ok": non_affine_ok,
    }
    passed = all(checks.values())

    reasons: List[str] = []
    if not sky_shift_ok:
        reasons.append(f"sky_luma_delta={sky_luma_delta:.4f} < min {min_sky_luma_delta:.4f}")
    if not scene_shift_ok:
        reasons.append(
            f"scene_shift_insufficient(scene_luma_delta={scene_luma_delta:.4f}, mean_abs_diff={mean_abs_diff:.4f})"
        )
    if not chroma_shift_ok:
        reasons.append(f"chromaticity_shift={eff_chroma_shift:.4f} < min {min_chroma_shift:.4f}")
    if not non_uniform_lighting_ok:
        reasons.append(
            f"uniform_tint_overlay_suspected(ratio_rel_change={ratio_rel_change:.4f}, "
            f"band_delta_divergence={band_delta_divergence:.4f}, affine_rmse={affine_rmse:.4f})"
        )

    return {
        "gate_id": SUBGATE_ID_TOD,
        "pass": passed,
        "passed": passed,
        "active_viewport": bounds,
        "checks": checks,
        "metrics": {
            "sky_roi_px": sky_px,
            "ground_roi_px": gnd_px,
            "day_sky_mean_luma": round(day_sky_L, 4),
            "night_sky_mean_luma": round(night_sky_L, 4),
            "sky_luma_delta": round(sky_luma_delta, 4),
            "day_ground_mean_luma": round(day_gnd_L, 4),
            "night_ground_mean_luma": round(night_gnd_L, 4),
            "ground_luma_delta": round(ground_luma_delta, 4),
            "day_scene_mean_luma": round(day_scene_L, 4),
            "night_scene_mean_luma": round(night_scene_L, 4),
            "scene_luma_delta": round(scene_luma_delta, 4),
            "mean_abs_diff": round(mean_abs_diff, 4),
            "sky_chroma_shift": round(sky_chroma_shift, 4),
            "scene_chroma_shift": round(scene_chroma_shift, 4),
            "sky_b_shift_warm_to_cool": round(day_sky_b - night_sky_b, 4),
            "sky_to_ground_ratio_day": round(sky_gnd_ratio_day, 4),
            "sky_to_ground_ratio_night": round(sky_gnd_ratio_night, 4),
            "sky_ground_ratio_rel_change": round(ratio_rel_change, 4),
            "band_delta_divergence": round(band_delta_divergence, 4),
            "affine_residual_rmse": round(affine_rmse, 4),
            "affine_r2": round(affine_r2, 4),
        },
        "reason": "ok" if passed else "; ".join(reasons),
    }


# =============================================================================
# Sub-gate 2: WEATHER-SURFACE-PUDDLE-01
# =============================================================================
def evaluate_weather_surface_puddle(
    dry_img: ImageInput,
    wet_img: ImageInput,
    *,
    ground_roi: Optional[ROISpec] = None,
    letterbox_crop: bool = True,
    min_mean_abs_diff: float = 0.025,
    min_spec_tail_delta: float = 0.015,
    min_midtone_darkening: float = 0.020,
    min_midtone_rel_drop: float = 0.04,
    min_affine_residual_rmse: float = 0.012,
) -> Dict[str, Any]:
    """
    `WEATHER-SURFACE-PUDDLE-01`:
      Compares dry vs wet/rain ground/road ROI (bottom 30% or caller-supplied `ground_roi`).
      Verifies measurable structural pixel delta (`mean_abs_diff >= 0.025`), non-uniform
      puddle/wetness spatial response (blocking flat constant darkening), AND physical wet
      response (increased specular/reflection tail `p95 - p50` and/or porous midtone
      darkening without collapsing specular highlights).
    """
    dry_rgb, wet_rgb, _, _, bounds = _align_pair(dry_img, wet_img, letterbox_crop=letterbox_crop)
    h, w = dry_rgb.shape[:2]
    g_sy, g_sx, g_px = _resolve_roi_slices((h, w), ground_roi, (0.0, 0.70, 1.0, 1.0))

    dry_roi = dry_rgb[g_sy, g_sx, :]
    wet_roi = wet_rgb[g_sy, g_sx, :]

    dry_f = dry_roi.astype(np.float32) / 255.0
    wet_f = wet_roi.astype(np.float32) / 255.0
    mean_abs_diff = float(np.mean(np.abs(wet_f - dry_f)))

    dry_L = rgb_to_oklab(dry_roi.astype(np.float32))[:, :, 0]
    wet_L = rgb_to_oklab(wet_roi.astype(np.float32))[:, :, 0]

    dry_p50 = float(np.percentile(dry_L, 50))
    dry_p95 = float(np.percentile(dry_L, 95))
    wet_p50 = float(np.percentile(wet_L, 50))
    wet_p95 = float(np.percentile(wet_L, 95))

    dry_spec_tail = dry_p95 - dry_p50
    wet_spec_tail = wet_p95 - wet_p50
    spec_tail_delta = wet_spec_tail - dry_spec_tail

    midtone_darkening = dry_p50 - wet_p50
    midtone_rel_drop = midtone_darkening / max(dry_p50, 0.05)

    # Reflection energy in upper 5% specular tail relative to median
    dry_hi_energy = float(np.mean(np.maximum(dry_L - dry_p50, 0.0) ** 2))
    wet_hi_energy = float(np.mean(np.maximum(wet_L - wet_p50, 0.0) ** 2))
    reflection_energy_ratio = wet_hi_energy / max(dry_hi_energy, 1e-6)

    affine_rmse, affine_r2 = _per_channel_affine_residual_rmse(dry_f, wet_f)

    pixel_delta_ok = mean_abs_diff >= min_mean_abs_diff
    specular_boost_ok = (spec_tail_delta >= min_spec_tail_delta) or (
        reflection_energy_ratio >= 1.25 and wet_spec_tail >= dry_spec_tail + 0.008
    )
    porous_darkening_ok = (
        (midtone_darkening >= min_midtone_darkening or midtone_rel_drop >= min_midtone_rel_drop)
        and (wet_spec_tail >= dry_spec_tail * 0.92)
    )
    physical_wet_response_ok = specular_boost_ok or porous_darkening_ok
    non_uniform_surface_ok = affine_rmse >= min_affine_residual_rmse

    checks = {
        "structural_pixel_delta_ok": pixel_delta_ok,
        "physical_wet_surface_response_ok": physical_wet_response_ok,
        "non_uniform_puddle_structure_ok": non_uniform_surface_ok,
    }
    passed = all(checks.values())

    reasons: List[str] = []
    if not pixel_delta_ok:
        reasons.append(f"static_or_weak_ground_diff: mean_abs_diff={mean_abs_diff:.4f} < min {min_mean_abs_diff:.4f}")
    if not physical_wet_response_ok:
        reasons.append(
            f"missing_wet_surface_physics: spec_tail_delta={spec_tail_delta:.4f}, "
            f"midtone_darkening={midtone_darkening:.4f}, reflection_energy_ratio={reflection_energy_ratio:.3f}"
        )
    if not non_uniform_surface_ok:
        reasons.append(
            f"uniform_ground_tint_suspected: affine_residual_rmse={affine_rmse:.4f} < min {min_affine_residual_rmse:.4f}"
        )

    return {
        "gate_id": SUBGATE_ID_PUDDLE,
        "pass": passed,
        "passed": passed,
        "active_viewport": bounds,
        "checks": checks,
        "metrics": {
            "ground_roi_px": g_px,
            "mean_abs_diff": round(mean_abs_diff, 4),
            "dry_median_luma": round(dry_p50, 4),
            "wet_median_luma": round(wet_p50, 4),
            "midtone_darkening": round(midtone_darkening, 4),
            "midtone_rel_drop": round(midtone_rel_drop, 4),
            "dry_spec_tail_p95_p50": round(dry_spec_tail, 4),
            "wet_spec_tail_p95_p50": round(wet_spec_tail, 4),
            "spec_tail_delta": round(spec_tail_delta, 4),
            "reflection_energy_ratio": round(reflection_energy_ratio, 4),
            "affine_residual_rmse": round(affine_rmse, 4),
            "affine_r2": round(affine_r2, 4),
            "specular_boost_detected": specular_boost_ok,
            "porous_darkening_detected": porous_darkening_ok,
        },
        "reason": "ok" if passed else "; ".join(reasons),
    }


# =============================================================================
# Sub-gate 3: ACTOR-WETNESS-INTERACTION-01
# =============================================================================
def evaluate_actor_wetness_interaction(
    actor_dry_img: ImageInput,
    actor_wet_img: ImageInput,
    *,
    actor_bbox: Optional[ROISpec] = None,
    letterbox_crop: bool = False,
    min_mean_abs_diff: float = 0.015,
    min_midtone_rel_drop: float = 0.04,
    min_spec_contrast_delta: float = 0.012,
    min_highlight_ratio_gain: float = 1.08,
    min_wet_spec_retention: float = 0.75,
    min_wet_p95_luma: float = 0.10,
    min_affine_residual_rmse: float = 0.008,
) -> Dict[str, Any]:
    """
    `ACTOR-WETNESS-INTERACTION-01`:
      Compares dry actor crop vs rain-soaked actor crop (or full frames with `actor_bbox`).
      Verifies:
        1. Non-trivial visual diff (`mean_abs_diff >= 0.015`) — rejects constant actor shading.
        2. Porous-cloth midtone darkening (`>= 4%` relative median luma drop) AND/OR
           wet-film specular/rim catch rise (`p95 - p50` increase or `p95 / p50` rise).
        3. Anti-blackening & anti-flat-dim guard: rejects crude uniform blackening where
           specular collapses to 0 or uniform flat dimming with zero wet-film highlight retention.
    """
    dry_rgb, wet_rgb, dry_a, wet_a, bounds = _align_pair(
        actor_dry_img, actor_wet_img, letterbox_crop=letterbox_crop
    )
    h, w = dry_rgb.shape[:2]

    if actor_bbox is not None:
        sy, sx, bbox_px = _resolve_roi_slices((h, w), actor_bbox, (0.0, 0.0, 1.0, 1.0))
        dry_roi = dry_rgb[sy, sx, :]
        wet_roi = wet_rgb[sy, sx, :]
        dry_a_roi = dry_a[sy, sx] if dry_a is not None else None
        wet_a_roi = wet_a[sy, sx] if wet_a is not None else None
    else:
        bbox_px = [0, 0, w, h]
        dry_roi = dry_rgb
        wet_roi = wet_rgb
        dry_a_roi = dry_a
        wet_a_roi = wet_a

    # If RGBA images with transparent background are passed, evaluate strictly on opaque actor pixels
    pixel_mask: Optional[np.ndarray] = None
    if dry_a_roi is not None and wet_a_roi is not None:
        opaque = (dry_a_roi >= 128) | (wet_a_roi >= 128)
        if 0.01 < float(np.mean(opaque)) < 0.98:
            pixel_mask = opaque

    dry_f = dry_roi.astype(np.float32) / 255.0
    wet_f = wet_roi.astype(np.float32) / 255.0
    dry_L = rgb_to_oklab(dry_roi.astype(np.float32))[:, :, 0]
    wet_L = rgb_to_oklab(wet_roi.astype(np.float32))[:, :, 0]

    if pixel_mask is not None:
        mean_abs_diff = float(np.mean(np.abs(wet_f[pixel_mask] - dry_f[pixel_mask])))
        d_vals = dry_L[pixel_mask]
        w_vals = wet_L[pixel_mask]
    else:
        mean_abs_diff = float(np.mean(np.abs(wet_f - dry_f)))
        d_vals = dry_L.reshape(-1)
        w_vals = wet_L.reshape(-1)

    dry_p50 = float(np.percentile(d_vals, 50))
    dry_p95 = float(np.percentile(d_vals, 95))
    wet_p50 = float(np.percentile(w_vals, 50))
    wet_p95 = float(np.percentile(w_vals, 95))

    midtone_rel_drop = (dry_p50 - wet_p50) / max(dry_p50, 0.05)
    dry_spec_contrast = dry_p95 - dry_p50
    wet_spec_contrast = wet_p95 - wet_p50
    spec_contrast_delta = wet_spec_contrast - dry_spec_contrast

    dry_hi_ratio = dry_p95 / max(dry_p50, 0.05)
    wet_hi_ratio = wet_p95 / max(wet_p50, 0.05)
    hi_ratio_gain = wet_hi_ratio / max(dry_hi_ratio, 1e-6)

    affine_rmse, affine_r2 = _per_channel_affine_residual_rmse(dry_f, wet_f, mask=pixel_mask)

    visual_diff_ok = mean_abs_diff >= min_mean_abs_diff
    porous_darkening_ok = midtone_rel_drop >= min_midtone_rel_drop
    spec_rise_ok = (spec_contrast_delta >= min_spec_contrast_delta) or (
        hi_ratio_gain >= min_highlight_ratio_gain and wet_spec_contrast >= 0.03
    )
    physical_wetness_ok = porous_darkening_ok or spec_rise_ok

    # Reject crude uniform blackening where specular collapses to 0
    min_allowed_spec = max(0.020, dry_spec_contrast * min_wet_spec_retention)
    no_specular_collapse_ok = (wet_spec_contrast >= min_allowed_spec) and (wet_p95 >= min_wet_p95_luma)
    # Reject trivial uniform scalar dimming with zero wet-film highlight / spatial response
    not_uniform_flat_dim_ok = spec_rise_ok or (affine_rmse >= min_affine_residual_rmse)

    checks = {
        "visual_diff_ok": visual_diff_ok,
        "physical_wetness_response_ok": physical_wetness_ok,
        "no_specular_collapse_ok": no_specular_collapse_ok,
        "non_uniform_wet_shading_ok": not_uniform_flat_dim_ok,
    }
    passed = all(checks.values())

    reasons: List[str] = []
    if not visual_diff_ok:
        reasons.append(f"constant_actor_shading: mean_abs_diff={mean_abs_diff:.4f} < min {min_mean_abs_diff:.4f}")
    if not physical_wetness_ok:
        reasons.append(
            f"missing_actor_wetness_response: midtone_rel_drop={midtone_rel_drop:.4f}, "
            f"spec_contrast_delta={spec_contrast_delta:.4f}, hi_ratio_gain={hi_ratio_gain:.3f}"
        )
    if not no_specular_collapse_ok:
        reasons.append(
            f"actor_specular_collapsed: wet_spec_contrast={wet_spec_contrast:.4f} "
            f"(min {min_allowed_spec:.4f}), wet_p95_luma={wet_p95:.4f}"
        )
    if not not_uniform_flat_dim_ok:
        reasons.append(
            f"uniform_flat_actor_dimming: affine_residual_rmse={affine_rmse:.4f} < min {min_affine_residual_rmse:.4f}"
        )

    return {
        "gate_id": SUBGATE_ID_ACTOR_WET,
        "pass": passed,
        "passed": passed,
        "active_viewport": bounds,
        "checks": checks,
        "metrics": {
            "actor_bbox_px": bbox_px,
            "alpha_masked": pixel_mask is not None,
            "mean_abs_diff": round(mean_abs_diff, 4),
            "dry_median_luma": round(dry_p50, 4),
            "wet_median_luma": round(wet_p50, 4),
            "midtone_rel_drop": round(midtone_rel_drop, 4),
            "dry_p95_luma": round(dry_p95, 4),
            "wet_p95_luma": round(wet_p95, 4),
            "dry_spec_contrast": round(dry_spec_contrast, 4),
            "wet_spec_contrast": round(wet_spec_contrast, 4),
            "spec_contrast_delta": round(spec_contrast_delta, 4),
            "dry_highlight_ratio": round(dry_hi_ratio, 4),
            "wet_highlight_ratio": round(wet_hi_ratio, 4),
            "highlight_ratio_gain": round(hi_ratio_gain, 4),
            "affine_residual_rmse": round(affine_rmse, 4),
            "affine_r2": round(affine_r2, 4),
            "porous_darkening_detected": porous_darkening_ok,
            "specular_rim_rise_detected": spec_rise_ok,
        },
        "reason": "ok" if passed else "; ".join(reasons),
    }


# =============================================================================
# Sub-gate 4: STORM-LIGHTNING-RESPONSE-01
# =============================================================================
def evaluate_storm_lightning_response(
    ambient_img: ImageInput,
    flash_img: ImageInput,
    *,
    reduced_motion_flash_img: Optional[ImageInput] = None,
    sky_roi: Optional[ROISpec] = None,
    letterbox_crop: bool = True,
    min_sky_luma_delta: float = 0.04,
    min_frame_luma_delta: float = 0.02,
    max_clipped_white_ratio: float = 0.75,
    min_flash_luma_std: float = 0.025,
    telemetry: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """
    `STORM-LIGHTNING-RESPONSE-01`:
      Compares thunderstorm ambient frame vs lightning-flash frame (and optional
      `reduced_motion` flash frame). Verifies:
        1. Directional/sky HDR flash boost (`sky_luma_delta >= 0.04` and
           `frame_luma_delta >= 0.02`).
        2. Preserves scene readability without saturating into a flat white rectangle
           (`clipped_white_ratio < 0.75` and non-degenerate scene contrast).
        3. When `reduced_motion_flash_img` (or telemetry clamp values) is provided,
           verifies `reduced_motion` flash delta <= normal flash delta.
    """
    amb_rgb, fl_rgb, _, _, bounds = _align_pair(ambient_img, flash_img, letterbox_crop=letterbox_crop)
    h, w = amb_rgb.shape[:2]
    sky_sy, sky_sx, sky_px = _resolve_roi_slices((h, w), sky_roi, (0.0, 0.0, 1.0, 0.30))

    amb_L = rgb_to_oklab(amb_rgb.astype(np.float32))[:, :, 0]
    fl_L = rgb_to_oklab(fl_rgb.astype(np.float32))[:, :, 0]

    amb_sky_L = float(np.mean(amb_L[sky_sy, sky_sx]))
    fl_sky_L = float(np.mean(fl_L[sky_sy, sky_sx]))
    sky_luma_delta = fl_sky_L - amb_sky_L

    amb_frame_L = float(np.mean(amb_L))
    fl_frame_L = float(np.mean(fl_L))
    frame_luma_delta = fl_frame_L - amb_frame_L

    clipped_white_ratio = float(np.mean(np.all(fl_rgb >= 250, axis=-1)))
    amb_luma_std = float(np.std(amb_L))
    fl_luma_std = float(np.std(fl_L))

    sky_boost_ok = sky_luma_delta >= min_sky_luma_delta
    frame_boost_ok = frame_luma_delta >= min_frame_luma_delta
    not_whiteout_ok = clipped_white_ratio < max_clipped_white_ratio
    scene_structure_preserved_ok = (fl_luma_std >= min_flash_luma_std) or (amb_luma_std < min_flash_luma_std)

    rm_frame_delta: Optional[float] = None
    rm_sky_delta: Optional[float] = None
    rm_clipped_white: Optional[float] = None
    reduced_motion_clamp_ok = True

    if reduced_motion_flash_img is not None:
        _, rm_rgb, _, _, _ = _align_pair(ambient_img, reduced_motion_flash_img, letterbox_crop=letterbox_crop)
        rm_L = rgb_to_oklab(rm_rgb.astype(np.float32))[:, :, 0]
        rm_frame_delta = float(np.mean(rm_L)) - amb_frame_L
        rm_sky_delta = float(np.mean(rm_L[sky_sy, sky_sx])) - amb_sky_L
        rm_clipped_white = float(np.mean(np.all(rm_rgb >= 250, axis=-1)))
        reduced_motion_clamp_ok = (
            (rm_frame_delta <= frame_luma_delta + 1e-4)
            and (rm_sky_delta <= sky_luma_delta + 1e-4)
            and (rm_clipped_white < max_clipped_white_ratio)
        )
    elif isinstance(telemetry, dict):
        rm_peak = telemetry.get("reduced_motion_flash_peak")
        norm_peak = telemetry.get("normal_flash_peak")
        if rm_peak is not None and norm_peak is not None:
            reduced_motion_clamp_ok = float(rm_peak) <= float(norm_peak) + 1e-4

    checks = {
        "sky_flash_boost_ok": sky_boost_ok,
        "frame_flash_boost_ok": frame_boost_ok,
        "not_flat_whiteout_ok": not_whiteout_ok and scene_structure_preserved_ok,
        "reduced_motion_clamp_ok": reduced_motion_clamp_ok,
    }
    passed = all(checks.values())

    reasons: List[str] = []
    if not sky_boost_ok:
        reasons.append(f"sky_luma_delta={sky_luma_delta:.4f} < min {min_sky_luma_delta:.4f}")
    if not frame_boost_ok:
        reasons.append(f"frame_luma_delta={frame_luma_delta:.4f} < min {min_frame_luma_delta:.4f}")
    if not not_whiteout_ok:
        reasons.append(f"flat_whiteout_flash: clipped_white_ratio={clipped_white_ratio:.4f} >= max {max_clipped_white_ratio:.2f}")
    if not scene_structure_preserved_ok:
        reasons.append(f"flat_uniform_flash_wash: flash_luma_std={fl_luma_std:.4f} < min {min_flash_luma_std:.4f}")
    if not reduced_motion_clamp_ok:
        reasons.append(
            f"reduced_motion_not_clamped: rm_frame_delta={rm_frame_delta}, normal_frame_delta={frame_luma_delta:.4f}"
        )

    return {
        "gate_id": SUBGATE_ID_LIGHTNING,
        "pass": passed,
        "passed": passed,
        "active_viewport": bounds,
        "checks": checks,
        "metrics": {
            "sky_roi_px": sky_px,
            "ambient_sky_mean_luma": round(amb_sky_L, 4),
            "flash_sky_mean_luma": round(fl_sky_L, 4),
            "sky_luma_delta": round(sky_luma_delta, 4),
            "ambient_frame_mean_luma": round(amb_frame_L, 4),
            "flash_frame_mean_luma": round(fl_frame_L, 4),
            "frame_luma_delta": round(frame_luma_delta, 4),
            "clipped_white_ratio": round(clipped_white_ratio, 4),
            "ambient_luma_std": round(amb_luma_std, 4),
            "flash_luma_std": round(fl_luma_std, 4),
            "reduced_motion_frame_luma_delta": round(rm_frame_delta, 4) if rm_frame_delta is not None else None,
            "reduced_motion_sky_luma_delta": round(rm_sky_delta, 4) if rm_sky_delta is not None else None,
            "reduced_motion_clipped_white_ratio": round(rm_clipped_white, 4) if rm_clipped_white is not None else None,
        },
        "reason": "ok" if passed else "; ".join(reasons),
    }


# =============================================================================
# Top-Level Orchestrator: ENVIRONMENT-INTERACTION-01
# =============================================================================
def evaluate_environment_interaction(
    *,
    day_clear: Optional[ImageInput] = None,
    night_rain: Optional[ImageInput] = None,
    night_clear: Optional[ImageInput] = None,
    night_dry: Optional[ImageInput] = None,
    day_rain_wet: Optional[ImageInput] = None,
    storm_ambient: Optional[ImageInput] = None,
    storm_flash: Optional[ImageInput] = None,
    storm_flash_reduced_motion: Optional[ImageInput] = None,
    actor_dry: Optional[ImageInput] = None,
    actor_wet: Optional[ImageInput] = None,
    sky_roi: Optional[ROISpec] = None,
    ground_roi: Optional[ROISpec] = None,
    actor_bbox: Optional[ROISpec] = None,
    telemetry: Optional[Dict[str, Any]] = None,
    letterbox_crop: bool = True,
) -> Dict[str, Any]:
    """
    Run all applicable `ENVIRONMENT-INTERACTION-01` sub-gates on supplied counterfactual
    frames and return a structured JSON-serializable report.
    """
    subgates: Dict[str, Dict[str, Any]] = {}
    issues: List[str] = []

    # 1. TOD-PHYSICAL-RESPONSE-01 (day_clear vs night_clear/night_dry/night_rain)
    tod_night = night_clear if night_clear is not None else (night_dry if night_dry is not None else night_rain)
    if day_clear is not None and tod_night is not None:
        rep_tod = evaluate_tod_physical_response(
            day_clear,
            tod_night,
            sky_roi=sky_roi,
            ground_roi=ground_roi,
            letterbox_crop=letterbox_crop,
        )
        subgates[SUBGATE_ID_TOD] = rep_tod
        if not rep_tod["pass"]:
            issues.append(f"{SUBGATE_ID_TOD}: {rep_tod['reason']}")

    # 2. WEATHER-SURFACE-PUDDLE-01 (prefer same-lighting dry vs wet pair when available)
    dry_for_puddle: Optional[ImageInput] = None
    wet_for_puddle: Optional[ImageInput] = None
    if (night_dry is not None or night_clear is not None) and night_rain is not None:
        dry_for_puddle = night_dry if night_dry is not None else night_clear
        wet_for_puddle = night_rain
    elif day_clear is not None and day_rain_wet is not None:
        dry_for_puddle = day_clear
        wet_for_puddle = day_rain_wet
    elif day_clear is not None and night_rain is not None:
        dry_for_puddle = day_clear
        wet_for_puddle = night_rain

    if dry_for_puddle is not None and wet_for_puddle is not None:
        rep_puddle = evaluate_weather_surface_puddle(
            dry_for_puddle,
            wet_for_puddle,
            ground_roi=ground_roi,
            letterbox_crop=letterbox_crop,
        )
        subgates[SUBGATE_ID_PUDDLE] = rep_puddle
        if not rep_puddle["pass"]:
            issues.append(f"{SUBGATE_ID_PUDDLE}: {rep_puddle['reason']}")

    # 3. ACTOR-WETNESS-INTERACTION-01
    if actor_dry is not None and actor_wet is not None:
        rep_actor = evaluate_actor_wetness_interaction(
            actor_dry,
            actor_wet,
            actor_bbox=actor_bbox,
            letterbox_crop=False if actor_bbox is None else letterbox_crop,
        )
        subgates[SUBGATE_ID_ACTOR_WET] = rep_actor
        if not rep_actor["pass"]:
            issues.append(f"{SUBGATE_ID_ACTOR_WET}: {rep_actor['reason']}")

    # 4. STORM-LIGHTNING-RESPONSE-01
    ambient_for_storm = (
        storm_ambient
        if storm_ambient is not None
        else (night_rain if night_rain is not None else (night_dry if night_dry is not None else night_clear))
    )
    if ambient_for_storm is not None and storm_flash is not None:
        rep_storm = evaluate_storm_lightning_response(
            ambient_for_storm,
            storm_flash,
            reduced_motion_flash_img=storm_flash_reduced_motion,
            sky_roi=sky_roi,
            letterbox_crop=letterbox_crop,
            telemetry=telemetry,
        )
        subgates[SUBGATE_ID_LIGHTNING] = rep_storm
        if not rep_storm["pass"]:
            issues.append(f"{SUBGATE_ID_LIGHTNING}: {rep_storm['reason']}")

    if not subgates:
        overall_pass = False
        issues.append("no_subgates_evaluated: supply at least one valid counterfactual image pair")
    else:
        overall_pass = all(bool(r["pass"]) for r in subgates.values())

    return {
        "gate_id": GATE_ID,
        "tool_id": GATE_ID,
        "overall_pass": overall_pass,
        "passed": overall_pass,
        "evaluated_subgates": list(subgates.keys()),
        "subgates": subgates,
        "issues": issues,
    }


# =============================================================================
# CLI Entrypoint
# =============================================================================
def _parse_roi_arg(vals: Optional[Sequence[float]]) -> Optional[List[float]]:
    if vals is None:
        return None
    if len(vals) != 4:
        raise ValueError(f"Expected 4 coordinates (x0 y0 x1 y1), got {len(vals)}")
    return [float(v) for v in vals]


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="LUDUS-HARNESS v7.7 — ENVIRONMENT-INTERACTION-01 Counterfactual Weather/ToD/Actor Coupling Gate"
    )
    parser.add_argument("--day-clear", type=Path, default=None, help="Daytime clear frame PNG")
    parser.add_argument("--night-rain", type=Path, default=None, help="Nocturnal rain/wet frame PNG")
    parser.add_argument("--night-clear", type=Path, default=None, help="Nocturnal clear frame PNG")
    parser.add_argument("--night-dry", type=Path, default=None, help="Nocturnal dry frame PNG")
    parser.add_argument("--day-rain-wet", type=Path, default=None, help="Daytime rain/wet frame PNG")
    parser.add_argument("--storm-ambient", type=Path, default=None, help="Thunderstorm ambient frame PNG")
    parser.add_argument("--storm-flash", type=Path, default=None, help="Thunderstorm lightning flash frame PNG")
    parser.add_argument(
        "--storm-flash-reduced-motion",
        type=Path,
        default=None,
        help="Optional reduced-motion lightning flash frame PNG",
    )
    parser.add_argument("--actor-dry", type=Path, default=None, help="Dry actor crop/frame PNG")
    parser.add_argument("--actor-wet", type=Path, default=None, help="Rain-soaked actor crop/frame PNG")
    parser.add_argument("--sky-roi", nargs=4, type=float, default=None, metavar=("X0", "Y0", "X1", "Y1"))
    parser.add_argument("--ground-roi", nargs=4, type=float, default=None, metavar=("X0", "Y0", "X1", "Y1"))
    parser.add_argument("--actor-bbox", nargs=4, type=float, default=None, metavar=("X0", "Y0", "X1", "Y1"))
    parser.add_argument("--telemetry", type=Path, default=None, help="Optional JSON telemetry file")
    parser.add_argument("--no-letterbox-crop", action="store_true")
    parser.add_argument("--out", type=Path, default=None, help="Optional path to write JSON report")

    args = parser.parse_args(argv)
    telemetry_data: Optional[Dict[str, Any]] = None
    if args.telemetry is not None:
        telemetry_data = json.loads(args.telemetry.read_text(encoding="utf-8"))

    report = evaluate_environment_interaction(
        day_clear=args.day_clear,
        night_rain=args.night_rain,
        night_clear=args.night_clear,
        night_dry=args.night_dry,
        day_rain_wet=args.day_rain_wet,
        storm_ambient=args.storm_ambient,
        storm_flash=args.storm_flash,
        storm_flash_reduced_motion=args.storm_flash_reduced_motion,
        actor_dry=args.actor_dry,
        actor_wet=args.actor_wet,
        sky_roi=_parse_roi_arg(args.sky_roi),
        ground_roi=_parse_roi_arg(args.ground_roi),
        actor_bbox=_parse_roi_arg(args.actor_bbox),
        telemetry=telemetry_data,
        letterbox_crop=not args.no_letterbox_crop,
    )

    payload = json.dumps(report, indent=2, ensure_ascii=False)
    if args.out is not None:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(payload + "\n", encoding="utf-8")
    print(payload)
    return 0 if report["overall_pass"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
