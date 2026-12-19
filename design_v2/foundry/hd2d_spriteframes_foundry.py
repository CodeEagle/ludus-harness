#!/usr/bin/env python3
"""
LUDUS-HARNESS v6.3 — Universal HD-2D Multi-Animation SpriteFrames Foundry
(`foundry/hd2d_spriteframes_foundry.py`)

Takes ANY single transparent RGBA character PNG (humanoid or towering creature/boss)
and synthesizes:
  1. `<name>_anim_sheet.png`  — crisp nearest-neighbor multi-row sprite sheet
  2. `<name>_frames.tres`     — native Godot 4 `SpriteFrames` resource (`format=3`)
                                referencing `AtlasTexture` sub-resources
  3. `<name>_anim_meta.json`  — animation layout, frame bounds, and honest foot-pin
                                stability / motion QC metrics

Pure Pillow + NumPy, zero ML models, 100% universal and game-agnostic.

Synthesized animations (6 rows):
  - `idle`    (4 frames, fps=5,  loop=true)  — subtle breathing & cloak/appendage sway
  - `walk`    (6 frames, fps=9,  loop=true)  — rhythmic stride bob, forward lean, alternating leg shear
  - `attack`  (5 frames, fps=12, loop=false) — anticipation pull-back -> lunge + crisp slash highlight -> recovery
  - `cast`    (4 frames, fps=8,  loop=false) — gather energy float + luminous cyan/gold aura pulse
  - `hurt`    (3 frames, fps=10, loop=false) — knockback lean + high-contrast white hit-flash frame
  - `victory` (4 frames, fps=7,  loop=true)  — celebratory hop & golden flourish
"""
from __future__ import annotations

import argparse
import json
import math
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
from PIL import Image


ALPHA_SOLID_THRESHOLD = 24


@dataclass(frozen=True)
class AnimationSpec:
    name: str
    frame_count: int
    fps: float
    loop: bool
    grounded: bool


DIR8_ORDER: Tuple[str, ...] = ("s", "sw", "w", "nw", "n", "ne", "e", "se")
DIR5_ROW_ORDER: Tuple[str, ...] = ("s", "sw", "w", "nw", "n")

ANIMATION_SPECS: Tuple[AnimationSpec, ...] = (
    AnimationSpec(name="idle", frame_count=4, fps=5.0, loop=True, grounded=True),
    AnimationSpec(name="walk", frame_count=6, fps=9.0, loop=True, grounded=True),
    AnimationSpec(name="attack", frame_count=5, fps=12.0, loop=False, grounded=False),
    AnimationSpec(name="cast", frame_count=4, fps=8.0, loop=False, grounded=False),
    AnimationSpec(name="hurt", frame_count=3, fps=10.0, loop=False, grounded=False),
    AnimationSpec(name="victory", frame_count=4, fps=7.0, loop=True, grounded=False),
)

SKILL_SPEC = AnimationSpec(name="skill", frame_count=5, fps=11.0, loop=False, grounded=False)


def _enforce_1px_border(arr: np.ndarray) -> np.ndarray:
    """Ensures strict 1px transparent outer border on all 4 cell edges and strips isolated 1px border flecks."""
    h, w = arr.shape[:2]
    if h < 3 or w < 3:
        return arr
    out = arr.copy()
    out[0, :, :] = 0
    out[-1, :, :] = 0
    out[:, 0, :] = 0
    out[:, -1, :] = 0
    if h >= 5 and w >= 5:
        a = out[..., 3] > 8
        pad = np.pad(a.astype(np.uint8), 1, mode="constant", constant_values=0)
        nbrs = (
            pad[:-2, :-2] + pad[:-2, 1:-1] + pad[:-2, 2:]
            + pad[1:-1, :-2] + pad[1:-1, 2:]
            + pad[2:, :-2] + pad[2:, 1:-1] + pad[2:, 2:]
        )
        ring = np.zeros_like(a)
        ring[1, 1:-1] = True
        ring[-2, 1:-1] = True
        ring[1:-1, 1] = True
        ring[1:-1, -2] = True
        isolated_flecks = ring & a & (nbrs == 0)
        if np.any(isolated_flecks):
            out[isolated_flecks] = 0
    return out


def _clamp(val: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, val))


def _shift_frame_int(arr: np.ndarray, dx: int, dy: int) -> np.ndarray:
    """Pure integer-pixel translation with transparent fill (zero blur)."""
    if dx == 0 and dy == 0:
        return arr.copy()
    h, w = arr.shape[:2]
    out = np.zeros_like(arr)
    src_y0 = max(0, -dy)
    src_y1 = min(h, h - dy)
    src_x0 = max(0, -dx)
    src_x1 = min(w, w - dx)
    dst_y0 = max(0, dy)
    dst_y1 = dst_y0 + (src_y1 - src_y0)
    dst_x0 = max(0, dx)
    dst_x1 = dst_x0 + (src_x1 - src_x0)
    if src_y1 > src_y0 and src_x1 > src_x0:
        out[dst_y0:dst_y1, dst_x0:dst_x1] = arr[src_y0:src_y1, src_x0:src_x1]
    return out


def _crop_to_opaque_bbox(rgba_arr: np.ndarray) -> Tuple[np.ndarray, Dict[str, int]]:
    """Crops input RGBA array tightly to opaque pixels (alpha > threshold)."""
    mask = rgba_arr[..., 3] > ALPHA_SOLID_THRESHOLD
    ys, xs = np.where(mask)
    if len(ys) < 8:
        raise ValueError("Input sprite has insufficient opaque pixels to animate.")
    y0, y1 = int(ys.min()), int(ys.max())
    x0, x1 = int(xs.min()), int(xs.max())
    cropped = rgba_arr[y0 : y1 + 1, x0 : x1 + 1].copy()
    # Crisp alpha cleanup: remove near-invisible fringe noise while preserving crisp art
    cropped[cropped[..., 3] <= 8] = 0
    return cropped, {"x0": x0, "y0": y0, "x1": x1, "y1": y1, "w": x1 - x0 + 1, "h": y1 - y0 + 1}


def _analyze_anatomy(cropped: np.ndarray) -> Dict[str, Any]:
    """
    Universal silhouette anatomy analyzer (works on humanoids, robed figures,
    and towering multi-limbed creatures).
    """
    h, w = cropped.shape[:2]
    a = cropped[..., 3] > ALPHA_SOLID_THRESHOLD

    # Auto-detect neck constriction in [20%, 40%] (inspired by stabilize_strip.py)
    lo_y = max(2, int(round(h * 0.20)))
    hi_y = min(h - 3, int(round(h * 0.40)))
    target_neck = h * 0.30
    best_neck = int(round(target_neck))
    best_score = 1e18
    for y in range(lo_y, hi_y + 1):
        w_cur = int(a[y, :].sum())
        w_above = float(np.mean([a[yy, :].sum() for yy in range(max(0, y - 3), y)])) if y > 0 else float(w_cur)
        w_below = float(np.mean([a[yy, :].sum() for yy in range(y + 1, min(h, y + 4))])) if y + 1 < h else float(w_cur)
        pinch = w_cur - 0.5 * (w_above + w_below)
        score = pinch + abs(y - target_neck) * 0.40
        if score < best_score:
            best_score = score
            best_neck = y

    neck_frac = _clamp(best_neck / float(max(1, h)), 0.22, 0.38)
    waist_frac = _clamp(neck_frac + 0.36, 0.58, 0.72)

    # Torso center X (core band 35%..68%)
    ty0 = int(round(h * 0.35))
    ty1 = max(ty0 + 1, int(round(h * 0.68)))
    _, txs = np.where(a[ty0:ty1, :])
    torso_cx = float(np.median(txs)) if len(txs) else (w - 1) * 0.5

    # Head center X (0%..neck_frac)
    hy1 = max(2, int(round(h * neck_frac)))
    _, hxs = np.where(a[:hy1, :])
    head_cx = float(np.median(hxs)) if len(hxs) else torso_cx

    # Foot-span midpoint across bottom contact rows
    foot_rows = max(2, int(round(h * 0.06)))
    foot_band = a[max(0, h - foot_rows) :, :]
    _, fxs = np.where(foot_band)
    if len(fxs):
        foot_span_mid_x = 0.5 * (float(fxs.min()) + float(fxs.max()))
    else:
        foot_span_mid_x = (w - 1) * 0.5

    # Horizontal facing heuristic: compare upper-body protrusion relative to torso core
    mid_x = (w - 1) * 0.5
    left_reach = torso_cx - 0.0
    right_reach = (w - 1) - torso_cx
    if abs(left_reach - right_reach) > w * 0.08:
        auto_facing = -1 if left_reach > right_reach else 1
    elif abs(head_cx - mid_x) > w * 0.04:
        auto_facing = 1 if head_cx > mid_x else -1
    else:
        auto_facing = -1

    return {
        "src_w": w,
        "src_h": h,
        "neck_frac": round(neck_frac, 4),
        "waist_frac": round(waist_frac, 4),
        "torso_cx": round(torso_cx, 2),
        "head_cx": round(head_cx, 2),
        "foot_span_mid_x": round(foot_span_mid_x, 2),
        "auto_facing": auto_facing,
    }


def _measure_foot_anchor(frame: np.ndarray) -> Tuple[float, int]:
    """
    Measures honest foot contact anchor `(foot_span_mid_x, foot_y1)` on a single frame:
      - `foot_y1`: bottommost opaque pixel Y coordinate
      - `foot_span_mid_x`: horizontal midpoint of opaque pixels in bottom 6% (min 3px) rows
    """
    a = frame[..., 3] > ALPHA_SOLID_THRESHOLD
    ys, xs = np.where(a)
    if len(ys) == 0:
        return (frame.shape[1] * 0.5, frame.shape[0] - 1)
    y0, y1 = int(ys.min()), int(ys.max())
    h = max(1, y1 - y0 + 1)
    band_h = max(3, int(round(h * 0.06)))
    foot_band = a[max(y0, y1 - band_h + 1) : y1 + 1, :]
    _, fxs = np.where(foot_band)
    if len(fxs) == 0:
        return (0.5 * (float(xs.min()) + float(xs.max())), y1)
    return (0.5 * (float(fxs.min()) + float(fxs.max())), y1)


def _warp_sprite_nearest(
    src: np.ndarray,
    cell_w: int,
    cell_h: int,
    anchor_x: float,
    ground_y: int,
    src_pivot_x: float,
    anatomy: Dict[str, Any],
    *,
    scale_x: float = 1.0,
    scale_y: float = 1.0,
    offset_x: float = 0.0,
    lift_y: float = 0.0,
    upper_lean_x: float = 0.0,
    head_bob_y: float = 0.0,
    head_nod_x: float = 0.0,
    cloak_sway_x: float = 0.0,
    leg_stride_dx: float = 0.0,
    leg_lift_left: float = 0.0,
    leg_lift_right: float = 0.0,
    torso_breathe_x: float = 0.0,
) -> np.ndarray:
    """
    Piecewise-smooth nearest-neighbor inverse kinematic warp anchored at `(anchor_x, ground_y)`.
    Guarantees zero interpolation blur, zero horizontal tear cracks between body bands,
    and strict pixel-palette fidelity.
    """
    src_h, src_w = src.shape[:2]
    src_ground_y = float(src_h - 1)
    neck_frac = float(anatomy["neck_frac"])
    waist_frac = float(anatomy["waist_frac"])

    # Output pixel grid
    yy, xx = np.mgrid[0:cell_h, 0:cell_w].astype(np.float32)

    # 1. Global volume-preserving squash/stretch + translation around bottom-center pivot
    sy = max(0.5, float(scale_y))
    sx = max(0.5, float(scale_x))
    # Map destination coordinates back into normalized source sprite space
    local_y = (yy - (float(ground_y) - float(lift_y))) / sy + src_ground_y
    local_x = (xx - (float(anchor_x) + float(offset_x))) / sx + float(src_pivot_x)

    rel_y = np.clip(local_y / float(max(1, src_h - 1)), 0.0, 1.0)
    dx_inv = np.zeros_like(local_x, dtype=np.float32)
    dy_inv = np.zeros_like(local_y, dtype=np.float32)

    # 2. Upper-body progressive spine lean above waist (smooth cubic ramp, 0 at waist & below)
    if abs(upper_lean_x) > 1e-4:
        t_upper = np.clip((waist_frac - rel_y) / max(0.08, waist_frac), 0.0, 1.0)
        lean_curve = t_upper * t_upper * (3.0 - 2.0 * t_upper)
        dx_inv -= float(upper_lean_x) * lean_curve

    # 3. Head secondary follow-through (bob & nod above neck)
    if abs(head_bob_y) > 1e-4 or abs(head_nod_x) > 1e-4:
        t_head = np.clip((neck_frac - rel_y) / max(0.06, neck_frac), 0.0, 1.0)
        head_curve = t_head * t_head
        dy_inv -= float(head_bob_y) * head_curve
        dx_inv -= float(head_nod_x) * head_curve

    # 4. Subtle chest/torso breath expansion in mid-body band
    if abs(torso_breathe_x) > 1e-4:
        chest_center = 0.5 * (neck_frac + waist_frac)
        chest_half = max(0.08, 0.5 * (waist_frac - neck_frac))
        chest_w = np.clip(1.0 - np.abs(rel_y - chest_center) / chest_half, 0.0, 1.0)
        side_norm = np.clip((local_x - float(src_pivot_x)) / max(4.0, src_w * 0.35), -1.0, 1.0)
        dx_inv -= float(torso_breathe_x) * chest_w * side_norm

    # 5. Cloak / scarf / outer silhouette flutter wave (peaks away from spine center)
    if abs(cloak_sway_x) > 1e-4:
        dist_from_spine = np.abs(local_x - float(src_pivot_x)) / max(4.0, src_w * 0.38)
        outer_w = np.clip((dist_from_spine - 0.30) / 0.70, 0.0, 1.0)
        # Keep bottom foot contact band immune from cloak sway
        above_feet = np.clip((0.92 - rel_y) / 0.14, 0.0, 1.0)
        wave = np.sin(rel_y * math.pi * 2.2)
        dx_inv -= float(cloak_sway_x) * outer_w * above_feet * (0.65 + 0.35 * wave)

    # 6. Lower-body alternating stride shear & single-foot lift (strictly protects planted sole!)
    if abs(leg_stride_dx) > 1e-4 or abs(leg_lift_left) > 1e-4 or abs(leg_lift_right) > 1e-4:
        # Smooth bell peaking around knees/shins (waist..0.94), tapering softly at very bottom contact
        t_leg_top = np.clip((rel_y - waist_frac) / max(0.05, 0.12), 0.0, 1.0)
        t_sole_guard = np.clip((0.985 - rel_y) / 0.055, 0.0, 1.0)
        leg_band = t_leg_top * (0.20 + 0.80 * t_sole_guard)

        # Split smoothly across stance center so left leg and right leg counter-stride
        side_sign = np.clip((local_x - float(src_pivot_x)) / max(2.0, src_w * 0.08), -1.0, 1.0)
        if abs(leg_stride_dx) > 1e-4:
            # Counter-balanced shear keeps overall horizontal foot centroid centered!
            dx_inv -= float(leg_stride_dx) * leg_band * side_sign

        if abs(leg_lift_left) > 1e-4:
            left_mask = np.clip((float(src_pivot_x) - local_x) / max(2.0, src_w * 0.12), 0.0, 1.0)
            dy_inv += float(leg_lift_left) * leg_band * left_mask
        if abs(leg_lift_right) > 1e-4:
            right_mask = np.clip((local_x - float(src_pivot_x)) / max(2.0, src_w * 0.12), 0.0, 1.0)
            dy_inv += float(leg_lift_right) * leg_band * right_mask

    sx_coord = np.rint(local_x + dx_inv).astype(np.int32)
    sy_coord = np.rint(local_y + dy_inv).astype(np.int32)

    valid = (sx_coord >= 0) & (sx_coord < src_w) & (sy_coord >= 0) & (sy_coord < src_h)
    out = np.zeros((cell_h, cell_w, 4), dtype=np.uint8)
    out[valid] = src[sy_coord[valid], sx_coord[valid]]
    return out


def _pin_frame_feet(
    frame: np.ndarray,
    ref_foot_x: float,
    ground_y: int,
    max_horiz_drift: float = 0.9,
    max_horiz_shift: int = 4,
) -> np.ndarray:
    """
    Strict bottom-center foot pinning pass (inspired by stabilize_strip.py):
    Pins bottommost opaque row to `ground_y` (0.0px vertical drift) and gently aligns
    horizontal foot-span midpoint within `max_horiz_drift` px of `ref_foot_x`
    without ever jumping the body across the cell.
    """
    fx, fy1 = _measure_foot_anchor(frame)
    dy = int(ground_y - fy1)
    dx = 0
    if abs(fx - ref_foot_x) > max_horiz_drift:
        raw_dx = int(round(ref_foot_x - fx))
        dx = max(-max_horiz_shift, min(max_horiz_shift, raw_dx))
    if dx == 0 and dy == 0:
        return frame
    return _shift_frame_int(frame, dx, dy)


def _alpha_dilate(mask: np.ndarray, radius: int) -> np.ndarray:
    """Crisp binary morphological dilation in pure NumPy."""
    dil = mask.copy()
    for _ in range(max(0, radius)):
        pad = np.pad(dil, 1, mode="constant", constant_values=False)
        dil = (
            dil
            | pad[:-2, 1:-1]
            | pad[2:, 1:-1]
            | pad[1:-1, :-2]
            | pad[1:-1, 2:]
            | pad[:-2, :-2]
            | pad[:-2, 2:]
            | pad[2:, :-2]
            | pad[2:, 2:]
        )
    return dil


def _draw_pixel_sparkle(
    canvas: np.ndarray,
    cx: int,
    cy: int,
    radius: int,
    color_rgba: Tuple[int, int, int, int],
    core_alpha: int = 255,
) -> None:
    """Draws a crisp pixel-art diamond/cross sparkle clamped strictly inside [1, w-2] x [1, h-2]."""
    h, w = canvas.shape[:2]
    r = max(1, int(radius))
    for d in range(-r, r + 1):
        px, py = cx + d, cy
        if 1 <= px <= w - 2 and 1 <= py <= h - 2 and canvas[py, px, 3] == 0:
            canvas[py, px] = color_rgba
        px, py = cx, cy + d
        if 1 <= px <= w - 2 and 1 <= py <= h - 2 and canvas[py, px, 3] == 0:
            canvas[py, px] = color_rgba
    if 1 <= cx <= w - 2 and 1 <= cy <= h - 2 and canvas[cy, cx, 3] == 0:
        canvas[cy, cx] = (255, 255, 255, max(0, min(255, int(core_alpha))))


def _apply_slash_highlight(
    frame: np.ndarray,
    facing: int,
    anchor_x: float,
    ground_y: int,
    src_w: int,
    src_h: int,
    phase: float,
) -> np.ndarray:
    """
    Overlays a crisp nearest-neighbor multi-tone pixel-art crescent slash arc in front of
    the character's facing direction during attack strike frames (clamped inside [1, w-2] x [1, h-2]).
    """
    out = frame.copy()
    h, w = out.shape[:2]
    pixel_step = max(1, int(round(src_h / 96.0)))

    # Arc center sits slightly forward of the torso at mid-upper height, clamped safely inside cell bounds
    arc_cx = _clamp(anchor_x + facing * (src_w * (0.20 + 0.08 * phase)), 6.0, float(w - 7))
    arc_cy = _clamp(ground_y - src_h * 0.54, 6.0, float(h - 7))
    rx = max(6.0, src_w * (0.24 + 0.08 * phase))
    ry = max(8.0, src_h * (0.34 + 0.06 * phase))
    # Ensure outer crescent stays strictly inside [2, w - 3] x [2, h - 3]
    max_rx_fwd = (w - 5 - arc_cx) if facing > 0 else (arc_cx - 4)
    rx = min(rx, max(6.0, max_rx_fwd * 0.90))
    max_ry_vert = min(arc_cy - 3.0, (h - 4.0) - arc_cy)
    ry = min(ry, max(6.0, max_ry_vert * 0.90))
    thickness = max(2.0, src_h * (0.048 if phase < 0.7 else 0.036))

    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    interior = (xx >= 1.0) & (xx <= float(w - 2)) & (yy >= 1.0) & (yy <= float(h - 2))
    # Quantize to pixel-art block grid so slash edges look hand-pixeled, never blurry
    qx = np.floor(xx / pixel_step) * pixel_step + pixel_step * 0.5
    qy = np.floor(yy / pixel_step) * pixel_step + pixel_step * 0.5

    nx = (qx - arc_cx) / rx
    ny = (qy - arc_cy) / ry
    rad = np.sqrt(nx * nx + ny * ny)
    ang = np.arctan2(ny, nx * facing)  # forward direction = angle 0

    # Crescent band sweeping across the forward hemisphere (multi-tone amber -> gold -> ivory core)
    ang_lo = -1.25 + 0.25 * phase
    ang_hi = 1.05 + 0.20 * phase
    in_arc = interior & (ang >= ang_lo) & (ang <= ang_hi)
    taper = np.clip(1.0 - np.abs(ang - 0.5 * (ang_lo + ang_hi)) / max(0.3, 0.55 * (ang_hi - ang_lo)), 0.0, 1.0)
    band_half = (thickness / max(rx, ry)) * (0.35 + 0.85 * taper)

    core_mask = in_arc & (np.abs(rad - 1.0) <= band_half * 0.45)
    mid_mask = in_arc & (np.abs(rad - 1.0) <= band_half * 0.80) & (~core_mask)
    rim_mask = in_arc & (np.abs(rad - 1.0) <= band_half) & (~core_mask) & (~mid_mask)

    out[rim_mask] = np.array([232, 134, 48, 255], dtype=np.uint8)
    out[mid_mask] = np.array([255, 206, 88, 255], dtype=np.uint8)
    out[core_mask] = np.array([255, 252, 232, 255], dtype=np.uint8)

    # Leading-edge glint sparkles along strike tip
    spark_r = max(1, pixel_step)
    tip_x = int(round(arc_cx + facing * rx * 0.92))
    tip_y = int(round(arc_cy - ry * (0.35 if phase < 0.5 else -0.28)))
    _draw_pixel_sparkle(out, tip_x, tip_y, spark_r, (255, 224, 128, 255))

    # Leading-edge bright weapon glint on sprite pixels touching the strike
    opaque = frame[..., 3] > ALPHA_SOLID_THRESHOLD
    front_edge = opaque & (((xx - anchor_x) * facing) > src_w * 0.12)
    if np.any(front_edge):
        rgb = out[front_edge, :3].astype(np.int16)
        out[front_edge, :3] = np.clip(rgb + int(36 * (1.0 - 0.35 * phase)), 0, 255).astype(np.uint8)
    return out


def _apply_cast_aura(
    frame: np.ndarray,
    anchor_x: float,
    ground_y: int,
    src_w: int,
    src_h: int,
    intensity: float,
    step_idx: int,
) -> np.ndarray:
    """
    Adds a thin, lower-alpha peripheral cyan/gold aura rim + orbiting edge sparkles
    around the silhouette for `cast` frames (alpha <= 135, never obscuring torso/face;
    strictly inside [1, w-2] x [1, h-2]).
    """
    out = frame.copy()
    h, w = out.shape[:2]
    opaque = out[..., 3] > ALPHA_SOLID_THRESHOLD
    interior = np.zeros_like(opaque)
    if h >= 3 and w >= 3:
        interior[1:-1, 1:-1] = True
    pixel_step = max(1, int(round(src_h / 96.0)))

    # Thin peripheral aura rim strictly outside opaque silhouette (alpha <= 130)
    if intensity >= 0.45:
        ring1 = _alpha_dilate(opaque, 1) & (~opaque) & interior
        cyan = np.array([92, 242, 232, 108], dtype=np.uint8)
        bright_cyan = np.array([185, 255, 248, 130], dtype=np.uint8)
        out[ring1] = cyan if intensity < 0.85 else bright_cyan
        if intensity >= 0.8:
            ring2 = _alpha_dilate(ring1 | opaque, 1) & (~opaque) & (~ring1) & interior
            out[ring2] = np.array([255, 218, 108, 96], dtype=np.uint8)

    # Peripheral orbiting pixel sparkles around outer silhouette edges (alpha <= 135)
    mote_specs = [
        (-0.42, 0.24, (92, 242, 232, 125)),
        (0.42, 0.30, (255, 218, 108, 125)),
        (-0.38, 0.62, (255, 218, 108, 120)),
        (0.40, 0.68, (92, 242, 232, 120)),
        (0.02, 0.94, (180, 255, 248, 130)),
    ]
    if intensity >= 0.65:
        mote_specs.extend([
            (-0.48, 0.44, (180, 255, 248, 115)),
            (0.48, 0.48, (255, 234, 152, 115)),
        ])
    rise = 0.06 * step_idx
    spark_r = max(1, min(2, int(round(pixel_step))))
    for mx, my, col in mote_specs:
        sx = int(_clamp(round(anchor_x + mx * src_w), 2.0, float(w - 3)))
        sy = int(_clamp(round(ground_y - (my + rise) * src_h), 2.0, float(h - 3)))
        _draw_pixel_sparkle(out, sx, sy, spark_r, col, core_alpha=135)
    return out


def _apply_skill_burst(
    frame: np.ndarray,
    facing: int,
    anchor_x: float,
    ground_y: int,
    src_w: int,
    src_h: int,
    step_idx: int,
) -> np.ndarray:
    """
    Overlays a thin, lower-alpha peripheral skill rim + edge flare/sparkles onto `skill` frames
    (alpha <= 135, never drawing opaque shapes over the character torso/face; strictly inside [1, w-2] x [1, h-2]).
    """
    out = frame.copy()
    h, w = out.shape[:2]
    opaque = out[..., 3] > ALPHA_SOLID_THRESHOLD
    interior = np.zeros_like(opaque)
    if h >= 3 and w >= 3:
        interior[1:-1, 1:-1] = True
    pixel_step = max(1, int(round(src_h / 96.0)))

    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    in_bg = (~opaque) & (xx >= 1.0) & (xx <= float(w - 2)) & (yy >= 1.0) & (yy <= float(h - 2))

    # Thin 1px peripheral energy rim outside the silhouette (alpha <= 132)
    if step_idx in (1, 2):
        ring1 = _alpha_dilate(opaque, 1) & in_bg
        out[ring1] = np.array([255, 224, 118, 132], dtype=np.uint8) if step_idx == 2 else np.array([112, 240, 255, 118], dtype=np.uint8)

    if step_idx in (2, 3):
        # Thin peripheral energy shock arc strictly in background pixels (never over sprite torso!)
        flare_cx = _clamp(anchor_x + facing * src_w * (0.28 if step_idx == 2 else 0.34), 6.0, float(w - 7))
        flare_cy = _clamp(ground_y - src_h * 0.52, 6.0, float(h - 7))
        rx = min(max(8.0, src_w * 0.44), max(6.0, min(flare_cx - 3.0, (w - 4.0) - flare_cx)))
        ry = min(max(8.0, src_h * 0.44), max(6.0, min(flare_cy - 3.0, (h - 4.0) - flare_cy)))

        qx = np.floor(xx / pixel_step) * pixel_step + pixel_step * 0.5
        qy = np.floor(yy / pixel_step) * pixel_step + pixel_step * 0.5
        nx = (qx - flare_cx) / max(1.0, rx)
        ny = (qy - flare_cy) / max(1.0, ry)
        rad = np.sqrt(nx * nx + ny * ny)
        # Forward-hemisphere thin shock arc on background pixels only, alpha <= 128
        ang = np.arctan2(ny, nx * facing)
        ring_band = in_bg & (ang >= -1.15) & (ang <= 1.15) & (np.abs(rad - 0.92) <= 0.09)
        out[ring_band] = np.array([255, 198, 92, 128], dtype=np.uint8) if step_idx == 2 else np.array([128, 224, 255, 108], dtype=np.uint8)

    # Peripheral edge sparkles (alpha <= 135)
    pts = [
        (-0.44, 0.28, (112, 240, 255, 120)),
        (0.44, 0.34, (255, 212, 96, 125)),
        (-0.38, 0.80, (255, 242, 182, 125)),
        (0.40, 0.84, (112, 240, 255, 120)),
    ]
    spark_r = max(1, min(2, pixel_step))
    for mx, my, col in pts:
        sx = int(_clamp(round(anchor_x + mx * src_w), 2.0, float(w - 3)))
        sy = int(_clamp(round(ground_y - (my + 0.04 * step_idx) * src_h), 2.0, float(h - 3)))
        _draw_pixel_sparkle(out, sx, sy, spark_r, col, core_alpha=135)
    return out


def _apply_hit_flash(frame: np.ndarray, blend: float, tint_rgb: Tuple[int, int, int]) -> np.ndarray:
    """Blends opaque sprite pixels toward a crisp flash/stun color while keeping exact silhouette."""
    out = frame.copy()
    opaque = out[..., 3] > ALPHA_SOLID_THRESHOLD
    if np.any(opaque):
        rgb = out[opaque, :3].astype(np.float32)
        target = np.array(tint_rgb, dtype=np.float32)
        out[opaque, :3] = np.clip(rgb * (1.0 - blend) + target * blend, 0, 255).astype(np.uint8)
    return out


def apply_combat_lunge_and_squash(
    frame: np.ndarray,
    facing_sign: int,
    ground_y: int,
    squash_x: float = 1.12,
    lunge_px: int = 3,
) -> np.ndarray:
    """Volume-conserving nearest-neighbor combat squash/stretch + forward lunge (v8.21, Williams principles).

    Preserves pixel crispness (NEAREST), keeps feet grounded at `ground_y`, and enforces a 1px transparent border.
    """
    h, w = frame.shape[:2]
    mask = frame[..., 3] > ALPHA_SOLID_THRESHOLD
    ys, xs = np.where(mask)
    if len(ys) < 8:
        return frame.copy()

    sx = _clamp(float(squash_x), 0.82, 1.24)
    sy = 1.0 / sx
    y0, y1 = int(ys.min()), int(ys.max()) + 1
    x0, x1 = int(xs.min()), int(xs.max()) + 1
    crop = frame[y0:y1, x0:x1]
    cw, ch = x1 - x0, y1 - y0
    nw = max(2, int(round(cw * sx)))
    nh = max(2, int(round(ch * sy)))
    resized = np.asarray(
        Image.fromarray(crop, mode="RGBA").resize((nw, nh), Image.Resampling.NEAREST),
        dtype=np.uint8,
    )

    cx = 0.5 * (x0 + x1)
    shift_x = int(round((1 if facing_sign >= 0 else -1) * lunge_px))
    dst_x0 = int(round(cx - nw * 0.5)) + shift_x
    dst_y1 = int(_clamp(float(ground_y), 2.0, float(h - 2)))
    dst_y0 = dst_y1 - nh

    out = np.zeros_like(frame)
    sx0 = max(0, -dst_x0)
    sy0 = max(0, -dst_y0)
    dx0 = max(0, dst_x0)
    dy0 = max(0, dst_y0)
    copy_w = min(nw - sx0, w - dx0)
    copy_h = min(nh - sy0, h - dy0)
    if copy_w > 0 and copy_h > 0:
        out[dy0 : dy0 + copy_h, dx0 : dx0 + copy_w] = resized[sy0 : sy0 + copy_h, sx0 : sx0 + copy_w]
    return _enforce_1px_border(out)


def _apply_victory_flourish(
    frame: np.ndarray,
    anchor_x: float,
    ground_y: int,
    src_w: int,
    src_h: int,
    phase: int,
) -> np.ndarray:
    """Adds crisp golden victory sparkles around the upper silhouette during celebratory frames."""
    out = frame.copy()
    pixel_step = max(1, int(round(src_h / 96.0)))
    gold = (255, 226, 118, 255)
    ivory = (255, 250, 214, 255)
    if phase == 1:
        pts = [(-0.34, 0.88, gold), (0.34, 0.92, ivory), (0.0, 1.02, gold)]
    elif phase == 2:
        pts = [(-0.40, 0.74, ivory), (0.38, 0.78, gold)]
    else:
        pts = [(0.26, 0.94, gold)]
    for mx, my, col in pts:
        sx = int(round(anchor_x + mx * src_w))
        sy = int(round(ground_y - my * src_h))
        _draw_pixel_sparkle(out, sx, sy, max(1, pixel_step), col)
    return out


def _render_rigid_pixel_pose(
    src: np.ndarray,
    cell_w: int,
    cell_h: int,
    anchor_x: float,
    ground_y: int,
    src_pivot_x: float,
    anatomy: Dict[str, Any],
    *,
    offset_x: float = 0.0,
    lift_y: float = 0.0,
    upper_shift_x: int = 0,
    upper_drop_y: int = 0,
    cloak_tail_shift_x: int = 0,
    left_leg_dx: int = 0,
    left_leg_lift: int = 0,
    right_leg_dx: int = 0,
    right_leg_lift: int = 0,
) -> np.ndarray:
    """
    Pixel-Logic Authentic Rigid-Part Integer Animator (LUDUS-HARNESS v6.5):
    ZERO rubbery scale_x/scale_y stretching, ZERO continuous row-shearing across faces/eyes/weapons!
    Every pixel cluster of the head, torso, and weapon stays 1:1 sharp (integer translations only),
    while upper-body breathing, cloak flutter, and alternating rigid legs create crisp Octopath-grade motion.
    """
    src_h, src_w = src.shape[:2]
    waist_y = int(round(src_h * float(anatomy["waist_frac"])))
    split_x = int(round(src_pivot_x))
    base_x0 = int(round(anchor_x + offset_x - src_pivot_x))
    base_y0 = int(round(ground_y - lift_y - (src_h - 1)))

    out = np.zeros((cell_h, cell_w, 4), dtype=np.uint8)

    def blit_mask(mask: np.ndarray, dx: int, dy: int) -> None:
        ys, xs = np.where(mask)
        if len(ys) == 0:
            return
        ty = ys + base_y0 + dy
        tx = xs + base_x0 + dx
        ok = (tx >= 1) & (tx <= cell_w - 2) & (ty >= 1) & (ty <= cell_h - 2)
        out[ty[ok], tx[ok]] = src[ys[ok], xs[ok]]

    opaque = src[..., 3] > 8
    yy, xx = np.mgrid[0:src_h, 0:src_w]

    # 1. Lower body (waist down): keep thighs/cape 100% intact; only shift lowest boot band (yy >= 0.86*h)
    lower_mask = opaque & (yy >= waist_y)
    boot_y = int(round(src_h * 0.86))
    thigh_mask = lower_mask & (yy < boot_y)
    boot_mask = lower_mask & (yy >= boot_y)
    left_boot = boot_mask & (xx < split_x)
    right_boot = boot_mask & (xx >= split_x)
    blit_mask(thigh_mask, 0, 0)
    if left_leg_lift >= right_leg_lift:
        blit_mask(right_boot, right_leg_dx, -right_leg_lift)
        blit_mask(left_boot, left_leg_dx, -left_leg_lift)
    else:
        blit_mask(left_boot, left_leg_dx, -left_leg_lift)
        blit_mask(right_boot, right_leg_dx, -right_leg_lift)

    # 2. Upper body intact (ZERO vertical transparent tear slits through arms/lanterns/sleeves!)
    upper_mask = opaque & (yy < waist_y)
    blit_mask(upper_mask, upper_shift_x, upper_drop_y)
    if cloak_tail_shift_x != 0:
        # Subtle 1px outer hem/cloak flutter on top of intact base (never creates a hollow vertical slit!)
        dist_x = np.abs(xx - split_x)
        tail_thresh = max(8, int(round(src_w * 0.42)))
        tail_mask = upper_mask & (dist_x >= tail_thresh) & (yy >= int(round(src_h * float(anatomy["neck_frac"]))))
        edge_dx = 1 if cloak_tail_shift_x > 0 else -1
        blit_mask(tail_mask, upper_shift_x + edge_dx, upper_drop_y)

    # 3. Seamless 1-2px waist bridge if upper body shifted or lifted relative to lower body (prevents any hairline gap or coiled-tail step)
    if upper_drop_y < 0 or upper_shift_x != 0:
        seam_y0 = max(0, waist_y - 2)
        seam_y1 = min(src_h, waist_y + 2)
        seam_mask = opaque & (yy >= seam_y0) & (yy < seam_y1)
        blit_mask(seam_mask, int(round(upper_shift_x * 0.5)), 0)

    return out


def synthesize_animation_frames(
    src_cropped: np.ndarray,
    anatomy: Dict[str, Any],
    cell_w: int,
    cell_h: int,
    anchor_x: float,
    ground_y: int,
    facing: int,
    include_skill: bool = False,
    locomotion_style: str = "biped",
) -> Tuple[Dict[str, List[np.ndarray]], Dict[str, Any]]:
    """
    Synthesizes all 6 animation clips (`idle`, `walk`, `attack`, `cast`, `hurt`, `victory`)
    plus optional `skill` clip when `include_skill=True`, using crisp Pixel-Logic rigid-part
    integer animation with strict bottom-center foot pinning and honest QC telemetry.
    Supports `locomotion_style="biped"` (default) and `"hover"` (serpentine/floating bob without leg slicing).
    """
    src_w = int(anatomy["src_w"])
    src_h = int(anatomy["src_h"])
    mid_x = (src_w - 1) * 0.5
    src_pivot_x = 0.65 * mid_x + 0.35 * float(anatomy["torso_cx"])

    neutral_frame = _render_rigid_pixel_pose(
        src_cropped, cell_w, cell_h, anchor_x, ground_y, src_pivot_x, anatomy
    )
    ref_foot_x, ref_foot_y1 = _measure_foot_anchor(neutral_frame)
    if ref_foot_y1 != ground_y:
        neutral_frame = _shift_frame_int(neutral_frame, 0, int(ground_y - ref_foot_y1))
        ref_foot_x, ref_foot_y1 = _measure_foot_anchor(neutral_frame)

    def render_pose(**kwargs: Any) -> np.ndarray:
        return _render_rigid_pixel_pose(
            src_cropped, cell_w, cell_h, anchor_x, ground_y, src_pivot_x, anatomy, **kwargs
        )

    # Integer pixel step unit scaled to sprite resolution (~1px on 64px, ~2px on 128px, ~3-4px on 256px)
    px = max(1, int(round(src_h / 72.0)))

    clips: Dict[str, List[np.ndarray]] = {}

    # 1. IDLE (4 frames, fps=5, loop=true) — crisp Octopath integer breathing (ZERO jelly scaling!)
    idle_specs = [
        dict(upper_drop_y=0, cloak_tail_shift_x=0),
        dict(upper_drop_y=px, cloak_tail_shift_x=-facing * px),
        dict(upper_drop_y=px, cloak_tail_shift_x=-facing * (2 * px)),
        dict(upper_drop_y=0, cloak_tail_shift_x=-facing * px),
    ]
    idle_frames: List[np.ndarray] = [neutral_frame]
    for p in idle_specs[1:]:
        idle_frames.append(_pin_frame_feet(render_pose(**p), ref_foot_x, ground_y))
    clips["idle"] = idle_frames

    # 2. WALK (6 frames, fps=9, loop=true)
    if locomotion_style == "hover":
        # Smooth floating/serpentine bob + gentle sway/lean WITHOUT slicing/shifting lower 22% legs
        hover_specs = [
            dict(offset_x=-facing * px, lift_y=0.0, upper_shift_x=0, upper_drop_y=0, cloak_tail_shift_x=-facing * px),
            dict(offset_x=0.0, lift_y=float(px), upper_shift_x=facing * px, upper_drop_y=0, cloak_tail_shift_x=-facing * (2 * px)),
            dict(offset_x=facing * px, lift_y=float(2 * px), upper_shift_x=facing * px, upper_drop_y=-px, cloak_tail_shift_x=-facing * px),
            dict(offset_x=facing * px, lift_y=float(px), upper_shift_x=0, upper_drop_y=0, cloak_tail_shift_x=facing * px),
            dict(offset_x=0.0, lift_y=0.0, upper_shift_x=-facing * px, upper_drop_y=px, cloak_tail_shift_x=facing * (2 * px)),
            dict(offset_x=-facing * px, lift_y=float(px), upper_shift_x=-facing * px, upper_drop_y=0, cloak_tail_shift_x=facing * px),
        ]
        clips["walk"] = [render_pose(**p) for p in hover_specs]
    else:
        # Crisp classic JRPG rigid stride (<=1px foot stability, ZERO jelly!)
        walk_specs = [
            # F0: Contact L
            dict(upper_shift_x=facing * px, upper_drop_y=0, cloak_tail_shift_x=-facing * (2 * px), left_leg_dx=-px, left_leg_lift=0, right_leg_dx=px, right_leg_lift=0),
            # F1: Down / Pass R
            dict(upper_shift_x=facing * px, upper_drop_y=px, cloak_tail_shift_x=-facing * (3 * px), left_leg_dx=0, left_leg_lift=0, right_leg_dx=px, right_leg_lift=px),
            # F2: Crest / Pass R
            dict(upper_shift_x=facing * (2 * px), upper_drop_y=-px, cloak_tail_shift_x=-facing * (2 * px), left_leg_dx=0, left_leg_lift=0, right_leg_dx=px, right_leg_lift=px),
            # F3: Contact R
            dict(upper_shift_x=facing * px, upper_drop_y=0, cloak_tail_shift_x=-facing * (2 * px), left_leg_dx=px, left_leg_lift=0, right_leg_dx=-px, right_leg_lift=0),
            # F4: Down / Pass L
            dict(upper_shift_x=facing * px, upper_drop_y=px, cloak_tail_shift_x=-facing * (3 * px), left_leg_dx=px, left_leg_lift=px, right_leg_dx=0, right_leg_lift=0),
            # F5: Crest / Pass L
            dict(upper_shift_x=facing * (2 * px), upper_drop_y=-px, cloak_tail_shift_x=-facing * (2 * px), left_leg_dx=px, left_leg_lift=px, right_leg_dx=0, right_leg_lift=0),
        ]
        clips["walk"] = [_pin_frame_feet(render_pose(**p), ref_foot_x, ground_y) for p in walk_specs]

    # 3. ATTACK (5 frames, fps=12, loop=false) — coil-back -> forward lunge + 2-tone energy crescent & core glint -> follow-through -> settle
    leg_atk_kw = {} if locomotion_style == "hover" else dict(left_leg_dx=-px, right_leg_dx=2 * px)
    atk_f0 = render_pose(offset_x=-facing * (4 * px), upper_shift_x=-facing * (2 * px), upper_drop_y=px, cloak_tail_shift_x=facing * (3 * px))
    atk_f1 = render_pose(offset_x=facing * (5 * px), upper_shift_x=facing * (2 * px), upper_drop_y=0, cloak_tail_shift_x=-facing * (3 * px), **leg_atk_kw)
    atk_f1 = _apply_slash_highlight(atk_f1, facing, anchor_x + facing * src_w * 0.11, ground_y, src_w, src_h, phase=0.22)

    atk_f2 = render_pose(offset_x=facing * (8 * px), upper_shift_x=facing * (3 * px), upper_drop_y=px, cloak_tail_shift_x=-facing * (4 * px), **leg_atk_kw)
    atk_f2 = _apply_slash_highlight(atk_f2, facing, anchor_x + facing * src_w * 0.14, ground_y, src_w, src_h, phase=0.82)

    atk_f3 = render_pose(offset_x=facing * (4 * px), upper_shift_x=facing * px, upper_drop_y=0, cloak_tail_shift_x=-facing * (2 * px))
    for gx, gy, gr in ((0.38, 0.50, max(1, px)), (0.30, 0.34, max(1, px - 1))):
        _draw_pixel_sparkle(
            atk_f3,
            int(_clamp(round(anchor_x + facing * src_w * gx), 2.0, float(cell_w - 3))),
            int(_clamp(round(ground_y - src_h * gy), 2.0, float(cell_h - 3))),
            gr,
            (255, 226, 132, 255),
        )
    atk_f4 = _pin_frame_feet(render_pose(offset_x=facing * px, upper_drop_y=0), ref_foot_x, ground_y)
    clips["attack"] = [atk_f0, atk_f1, atk_f2, atk_f3, atk_f4]

    # 4. CAST (4 frames, fps=8, loop=false) — pulsing aura halo + ascending rune motes
    cast_specs = [
        (dict(lift_y=0.0, upper_drop_y=px, cloak_tail_shift_x=-facing * px), 0.46, 0),
        (dict(lift_y=float(2 * px), upper_drop_y=-px, cloak_tail_shift_x=facing * (2 * px)), 0.76, 1),
        (dict(lift_y=float(4 * px), upper_drop_y=-px, cloak_tail_shift_x=-facing * (2 * px)), 1.00, 2),
        (dict(lift_y=float(px), upper_drop_y=0, cloak_tail_shift_x=facing * px), 0.52, 3),
    ]
    cast_frames: List[np.ndarray] = []
    for pose_kw, aura_int, step_idx in cast_specs:
        fr = render_pose(**pose_kw)
        fr = _apply_cast_aura(fr, anchor_x, ground_y - int(round(pose_kw.get("lift_y", 0.0))), src_w, src_h, aura_int, step_idx)
        cast_frames.append(fr)
    clips["cast"] = cast_frames

    # 5. HURT (3 frames, fps=10, loop=false) — 2-stage hit-flash + recoil stagger
    hurt_f0 = _apply_hit_flash(
        render_pose(offset_x=-facing * (4 * px), upper_shift_x=-facing * (2 * px), upper_drop_y=px, cloak_tail_shift_x=facing * (3 * px)),
        blend=0.86,
        tint_rgb=(255, 255, 255),
    )
    hurt_f1 = _apply_hit_flash(
        render_pose(offset_x=-facing * (6 * px), upper_shift_x=-facing * (3 * px), upper_drop_y=2 * px, cloak_tail_shift_x=facing * (4 * px)),
        blend=0.38,
        tint_rgb=(255, 168, 142),
    )
    hurt_f2 = render_pose(offset_x=-facing * (2 * px), upper_shift_x=-facing * px, upper_drop_y=0, cloak_tail_shift_x=facing * px)
    clips["hurt"] = [hurt_f0, hurt_f1, hurt_f2]

    # 6. VICTORY (4 frames, fps=7, loop=true) — crisp celebratory hop & golden sparkles
    vic_f0 = _pin_frame_feet(render_pose(upper_drop_y=px, cloak_tail_shift_x=-facing * px), ref_foot_x, ground_y)
    vic_f1 = _apply_victory_flourish(
        render_pose(lift_y=float(5 * px), upper_drop_y=-px, cloak_tail_shift_x=facing * (2 * px)),
        anchor_x,
        ground_y - (5 * px),
        src_w,
        src_h,
        phase=1,
    )
    vic_f2 = _apply_victory_flourish(
        _pin_frame_feet(render_pose(upper_drop_y=px, cloak_tail_shift_x=-facing * (2 * px)), ref_foot_x, ground_y),
        anchor_x,
        ground_y,
        src_w,
        src_h,
        phase=2,
    )
    vic_f3 = _apply_victory_flourish(
        _pin_frame_feet(render_pose(upper_drop_y=0, cloak_tail_shift_x=facing * px), ref_foot_x, ground_y),
        anchor_x,
        ground_y,
        src_w,
        src_h,
        phase=3,
    )
    clips["victory"] = [vic_f0, vic_f1, vic_f2, vic_f3]

    qc_specs: List[AnimationSpec] = [
        AnimationSpec(name=s.name, frame_count=s.frame_count, fps=s.fps, loop=s.loop, grounded=False)
        if (s.name == "walk" and locomotion_style == "hover")
        else s
        for s in ANIMATION_SPECS
    ]
    if include_skill:
        skill_specs = [
            (dict(offset_x=-facing * (3 * px), upper_shift_x=-facing * px, upper_drop_y=2 * px, cloak_tail_shift_x=facing * (3 * px)), 0),
            (dict(offset_x=-facing * px, lift_y=float(2 * px), upper_drop_y=-px, cloak_tail_shift_x=-facing * (2 * px)), 1),
            (dict(offset_x=facing * (7 * px), lift_y=float(3 * px), upper_shift_x=facing * (3 * px), cloak_tail_shift_x=-facing * (4 * px)), 2),
            (dict(offset_x=facing * (4 * px), lift_y=float(px), upper_shift_x=facing * px, cloak_tail_shift_x=-facing * (2 * px)), 3),
            (dict(offset_x=facing * px, upper_drop_y=0), 4),
        ]
        skill_frames: List[np.ndarray] = []
        for pose_kw, step_idx in skill_specs:
            fr = render_pose(**pose_kw)
            if step_idx == 4:
                fr = _pin_frame_feet(fr, ref_foot_x, ground_y)
            else:
                fr = _apply_skill_burst(
                    fr, facing, anchor_x,
                    ground_y - int(round(pose_kw.get("lift_y", 0.0))),
                    src_w, src_h, step_idx,
                )
            skill_frames.append(fr)
        clips["skill"] = skill_frames
        qc_specs.append(SKILL_SPEC)

    # Enforce strict 1px transparent outer border on every synthesized frame
    for cname, flist in clips.items():
        clips[cname] = [_enforce_1px_border(fr) for fr in flist]

    # Honest QC telemetry across all clips
    qc_per_anim: Dict[str, Any] = {}
    grounded_drifts: List[float] = []
    for spec in qc_specs:
        fr_list = clips[spec.name]
        foot_xs: List[float] = []
        foot_y1s: List[int] = []
        drifts: List[float] = []
        pair_diffs: List[float] = []
        for idx, fr in enumerate(fr_list):
            fx, fy1 = _measure_foot_anchor(fr)
            foot_xs.append(round(fx, 2))
            foot_y1s.append(int(fy1))
            drift = math.hypot(fx - ref_foot_x, float(fy1 - ref_foot_y1))
            drifts.append(round(drift, 3))
            if spec.grounded:
                grounded_drifts.append(drift)
            if idx > 0:
                prev = fr_list[idx - 1]
                union = (fr[..., 3] > ALPHA_SOLID_THRESHOLD) | (prev[..., 3] > ALPHA_SOLID_THRESHOLD)
                if np.any(union):
                    diff_px = np.any(fr != prev, axis=-1) & union
                    pair_diffs.append(round(float(diff_px.sum() / union.sum() * 100.0), 2))
        qc_per_anim[spec.name] = {
            "frames": len(fr_list),
            "fps": spec.fps,
            "loop": spec.loop,
            "grounded": spec.grounded,
            "foot_x_per_frame": foot_xs,
            "foot_y1_per_frame": foot_y1s,
            "max_foot_drift_px": round(max(drifts) if drifts else 0.0, 3),
            "mean_frame_delta_pct": round(float(np.mean(pair_diffs)) if pair_diffs else 0.0, 2),
        }

    qc_summary = {
        "ref_foot_x": round(ref_foot_x, 2),
        "ref_foot_y1": int(ref_foot_y1),
        "ground_y": int(ground_y),
        "grounded_max_foot_drift_px": round(max(grounded_drifts) if grounded_drifts else 0.0, 3),
        "per_animation": qc_per_anim,
    }
    return clips, qc_summary


def build_godot_spriteframes_tres(
    actor_name: str,
    res_prefix: str,
    cell_w: int,
    cell_h: int,
    specs: Tuple[AnimationSpec, ...] = ANIMATION_SPECS,
    anim_regions: Optional[Dict[str, Any]] = None,
) -> str:
    """
    Generates a valid Godot 4 native `SpriteFrames` `.tres` file (`format=3`) using
    `AtlasTexture` sub-resources referencing `<res_prefix>/<actor_name>_anim_sheet.png`.
    Supports both 1-column vertical sheets and compact 2D WebGL2-safe atlases (`<= 4096px`).
    """
    clean_prefix = res_prefix.rstrip("/")
    sheet_res_path = f"{clean_prefix}/{actor_name}_anim_sheet.png"

    total_frames = sum(s.frame_count for s in specs)
    # load_steps = 1 (SpriteFrames root) + 1 (ext_resource Texture2D) + total_frames (AtlasTexture sub_resources)
    load_steps = 2 + total_frames

    lines: List[str] = [
        f'[gd_resource type="SpriteFrames" load_steps={load_steps} format=3]',
        "",
        f'[ext_resource type="Texture2D" path="{sheet_res_path}" id="1"]',
        "",
    ]

    sub_ids_by_anim: Dict[str, List[str]] = {}
    for row_idx, spec in enumerate(specs):
        ids: List[str] = []
        reg_list = (anim_regions or {}).get(spec.name, {}).get("regions")
        for col_idx in range(spec.frame_count):
            sub_id = f"AtlasTexture_{spec.name}_{col_idx}"
            ids.append(sub_id)
            if reg_list and col_idx < len(reg_list):
                rx = int(reg_list[col_idx]["x"])
                ry = int(reg_list[col_idx]["y"])
                rw = int(reg_list[col_idx]["w"])
                rh = int(reg_list[col_idx]["h"])
            else:
                rx = col_idx * cell_w
                ry = row_idx * cell_h
                rw = cell_w
                rh = cell_h
            lines.extend([
                f'[sub_resource type="AtlasTexture" id="{sub_id}"]',
                'atlas = ExtResource("1")',
                f"region = Rect2({rx}, {ry}, {rw}, {rh})",
                "",
            ])
        sub_ids_by_anim[spec.name] = ids

    lines.append("[resource]")
    anim_entries: List[str] = []
    for spec in specs:
        frame_blocks: List[str] = []
        for sub_id in sub_ids_by_anim[spec.name]:
            frame_blocks.append(
                '{\n"duration": 1.0,\n"texture": SubResource("' + sub_id + '")\n}'
            )
        frames_str = ", ".join(frame_blocks)
        loop_str = "true" if spec.loop else "false"
        entry = (
            '{\n'
            f'"frames": [{frames_str}],\n'
            f'"loop": {loop_str},\n'
            f'"name": &"{spec.name}",\n'
            f'"speed": {spec.fps:.1f}\n'
            '}'
        )
        anim_entries.append(entry)

    lines.append("animations = [" + ", ".join(anim_entries) + "]")
    lines.append("")
    return "\n".join(lines)


def _chroma_key_and_fit_cell(
    crop_im: Image.Image,
    target_h: int,
    cell_w: int,
    cell_h: int,
    anchor_x: float,
    ground_y: int,
    flip_h: bool = False,
) -> np.ndarray:
    """
    Universal chroma-key + nearest-neighbor foot-pinned cell fitter (v6.8):
    Removes solid magenta (#FF00FF) exterior + enclosed holes + 1px JPEG halo,
    scales cleanly to `target_h` (clamping width inside `cell_w - 4`), and pins
    feet flush to `(anchor_x, ground_y)` with 0.0px vertical drift.
    """
    from collections import deque

    arr = np.asarray(crop_im.convert("RGBA"), dtype=np.uint8).copy()
    h, w = arr.shape[:2]
    r, g, b = arr[..., 0].astype(np.int32), arr[..., 1].astype(np.int32), arr[..., 2].astype(np.int32)
    bg_like = (r > 170) & (b > 170) & (g < 115) & (np.abs(r - b) < 70)

    visited = np.zeros((h, w), dtype=bool)
    q: deque = deque()
    for x in range(w):
        for y in (0, h - 1):
            if bg_like[y, x] and not visited[y, x]:
                visited[y, x] = True
                q.append((y, x))
    for y in range(h):
        for x in (0, w - 1):
            if bg_like[y, x] and not visited[y, x]:
                visited[y, x] = True
                q.append((y, x))
    while q:
        cy, cx = q.popleft()
        for ny, nx in ((cy - 1, cx), (cy + 1, cx), (cy, cx - 1), (cy, cx + 1)):
            if 0 <= ny < h and 0 <= nx < w and not visited[ny, nx] and bg_like[ny, nx]:
                visited[ny, nx] = True
                q.append((ny, nx))
    inner_mag = (r > 195) & (b > 195) & (g < 75) & (np.abs(r - b) < 42)
    kill = visited | inner_mag
    arr[kill, 3] = 0
    alpha_fg = arr[..., 3] > 20
    halo = alpha_fg & (r > 155) & (b > 155) & (g < 125) & (np.abs(r - b) < 80)
    arr[halo, 3] = 0
    # 2-pass boundary magenta despill: strips 1-2px residual pink/purple JPEG compression halos around sprite edges!
    for _pass in range(2):
        a_mask = arr[..., 3] > 20
        pad_a = np.pad(a_mask, 1, mode="constant", constant_values=False)
        is_border = a_mask & (~pad_a[:-2, 1:-1] | ~pad_a[2:, 1:-1] | ~pad_a[1:-1, :-2] | ~pad_a[1:-1, 2:])
        r_c = arr[..., 0].astype(np.int32)
        g_c = arr[..., 1].astype(np.int32)
        b_c = arr[..., 2].astype(np.int32)
        purple_bleed = is_border & (r_c > g_c + 22) & (b_c > g_c + 22) & (np.abs(r_c - b_c) < 95)
        if not np.any(purple_bleed):
            break
        kill_soft = purple_bleed & (r_c > 115) & (b_c > 115) & (g_c < 105)
        arr[kill_soft, 3] = 0
        despill = purple_bleed & ~kill_soft
        if np.any(despill):
            g_ref = arr[despill, 1].astype(np.int32)
            arr[despill, 0] = np.minimum(arr[despill, 0], np.clip(g_ref + 10, 0, 255)).astype(np.uint8)
            arr[despill, 2] = np.minimum(arr[despill, 2], np.clip(g_ref + 10, 0, 255)).astype(np.uint8)

    if flip_h:
        arr = arr[:, ::-1, :].copy()

    cropped_f, _ = _crop_to_opaque_bbox(arr)
    ch, cw = cropped_f.shape[:2]
    safe_ground_y = min(cell_h - 2, ground_y)
    max_h = max(8, safe_ground_y)
    scale = float(min(target_h, max_h)) / float(max(1, ch))
    max_w = max(8, cell_w - 4)
    if cw * scale > max_w:
        scale = float(max_w) / float(max(1, cw))
    nw = max(1, int(round(cw * scale)))
    nh = max(1, int(round(ch * scale)))
    scaled = np.asarray(
        Image.fromarray(cropped_f, "RGBA").resize((nw, nh), Image.Resampling.NEAREST),
        dtype=np.uint8,
    )
    # Pin horizontally by foot-span midpoint so strides never jitter sideways, keeping 1px outer border
    foot_mid_x, _ = _measure_foot_anchor(scaled)
    canvas = np.zeros((cell_h, cell_w, 4), dtype=np.uint8)
    fx0 = int(_clamp(round(anchor_x - foot_mid_x), 1.0, float(max(1, cell_w - 1 - nw))))
    fy0 = int(safe_ground_y - (nh - 1))
    for sy in range(nh):
        ty = fy0 + sy
        if 1 <= ty <= cell_h - 2:
            sx0 = max(0, 1 - fx0)
            sx1 = min(nw, (cell_w - 1) - fx0)
            if sx1 > sx0:
                canvas[ty, fx0 + sx0 : fx0 + sx1] = scaled[sy, sx0:sx1]
    return canvas


def _find_grid_cuts(fg_mask: np.ndarray, count: int, axis: int) -> List[int]:
    """
    Bounded projection-valley grid cutter: searches +/-12% around uniform splits
    for the scanline with minimum foreground pixels so heads/feet never clip across rows.
    """
    length = fg_mask.shape[axis]
    # Sum over the orthogonal axis
    proj = fg_mask.sum(axis=1 - axis)
    cuts = [0]
    step = length / float(max(1, count))
    radius = max(2, int(round(step * 0.12)))
    for i in range(1, count):
        center = int(round(i * step))
        lo = max(cuts[-1] + 4, center - radius)
        hi = min(length - 4, center + radius)
        if lo >= hi:
            cuts.append(center)
        else:
            window = proj[lo : hi + 1]
            min_val = int(window.min())
            # Prefer cut closest to uniform center among ties
            best_rel = min(
                (idx for idx, val in enumerate(window) if int(val) == min_val),
                key=lambda idx: abs((lo + idx) - center),
            )
            cuts.append(lo + best_rel)
    cuts.append(length)
    return cuts


def _synthesize_idle_from_keyframe(base_frame: np.ndarray, ground_y: int) -> List[np.ndarray]:
    """
    Pixel-Logic 4-frame idle breathing loop built from a single directional keyframe:
    shifts upper torso/head (above 74% height) down by 1px on exhale while feet remain 100% locked.
    """
    a = base_frame[..., 3] > ALPHA_SOLID_THRESHOLD
    ys, _ = np.where(a)
    if len(ys) == 0:
        return [base_frame.copy() for _ in range(4)]
    y0, y1 = int(ys.min()), int(ys.max())
    split_y = y0 + int(round((y1 - y0) * 0.74))
    inhale = base_frame.copy()
    exhale = base_frame.copy()
    if split_y > y0 + 2:
        exhale[y0 + 1 : split_y + 1, :] = base_frame[y0:split_y, :]
        exhale[y0, :] = 0
    return [inhale, exhale.copy(), exhale.copy(), inhale.copy()]


def measure_stride_span_ratio(frames: List[np.ndarray]) -> Tuple[float, List[float]]:
    """
    HD2D-LOCO-STRIDE-01 (v7.8): Measures lower-boot horizontal span oscillation across walk frames.
    Returns `(min_span / max_span, spans_px)`. A real 4-phase Contact-Passing-Contact-Passing
    cycle oscillates wide -> narrow -> wide -> narrow (`span_ratio <= 0.74`). Frozen AI walk rows
    keep legs rigidly separated on every frame (`span_ratio > 0.80`).
    """
    spans: List[float] = []
    for fr in frames:
        a = fr[..., 3] > ALPHA_SOLID_THRESHOLD
        ys, xs = np.where(a)
        if len(ys) == 0:
            spans.append(0.0)
            continue
        y0, y1 = int(ys.min()), int(ys.max())
        h = max(1, y1 - y0 + 1)
        boot_y0 = max(y0, y1 - max(4, int(round(h * 0.14))))
        _, bxs = np.where(a[boot_y0 : y1 + 1, :])
        if len(bxs) == 0:
            spans.append(0.0)
        else:
            spans.append(float(int(bxs.max()) - int(bxs.min()) + 1))
    valid = [s for s in spans if s > 0.0]
    if len(valid) < 2:
        return (1.0, spans)
    mx = max(valid)
    mn = min(valid)
    return (mn / max(1.0, mx), spans)


def _shade_rgba(arr: np.ndarray, factor: float) -> np.ndarray:
    out = arr.copy()
    mask = out[..., 3] > ALPHA_SOLID_THRESHOLD
    if mask.any():
        rgb = out[mask, :3].astype(np.float32) * float(factor)
        out[mask, :3] = np.clip(np.rint(rgb), 0, 255).astype(np.uint8)
    return out


def _composite_shifted(dst: np.ndarray, src: np.ndarray, mask: np.ndarray, dx: int, dy: int, shade: float = 1.0) -> None:
    h, w = dst.shape[:2]
    ys, xs = np.where(mask)
    if len(ys) == 0:
        return
    ny = ys + int(dy)
    nx = xs + int(dx)
    valid = (ny >= 0) & (ny < h) & (nx >= 0) & (nx < w)
    if not valid.any():
        return
    sy, sx = ys[valid], xs[valid]
    ty, tx = ny[valid], nx[valid]
    px = src[sy, sx].copy()
    if abs(shade - 1.0) > 1e-3:
        px[:, :3] = np.clip(np.rint(px[:, :3].astype(np.float32) * float(shade)), 0, 255).astype(np.uint8)
    dst[ty, tx] = px


def enhance_frozen_side_walk_stride(frames: List[np.ndarray], facing_sign: int, ground_y: int) -> List[np.ndarray]:
    """
    HD2D-LOCO-STRIDE-01 (v7.8): Universal Seamless 4-Phase Pixel-Art Stride Repair.
    Works cleanly on BOTH long-robed characters (scholars, mages, ladies) AND armored/trousered
    characters with ZERO rectangular seam cuts!
      - Upper body & face/weapon (`y < 68% h`): 100% unwarped crisp pixel art with Contact-down / Passing-up bounce.
      - Lower robe/hip skirt (`68%..84% h`): continuous nearest-neighbor horizontal gather/flare (smoothly narrows
        on Passing frames & sways on Contact frames with ZERO hard vertical seams!).
      - Exposed boots (`84%..100% h`, naturally separated blobs below the hem): crisp articulated 4-phase
        Contact-A -> Passing-A (narrow, rear boot lifted) -> Contact-B (OPPOSITE boot forward + depth shading) -> Passing-B!
    """
    if len(frames) < 4:
        return frames
    base = frames[0]
    a = base[..., 3] > ALPHA_SOLID_THRESHOLD
    ys, xs = np.where(a)
    if len(ys) == 0:
        return frames
    y0, y1 = int(ys.min()), int(ys.max())
    h = max(16, y1 - y0 + 1)
    cell_h, cell_w = base.shape[:2]

    # Auto-detect exposed boot zone: find the lowest row above boots where opaque width is wide (hem line),
    # defaulting safely to 84% of sprite height so robes/dresses are NEVER hard-sliced!
    hem_y = y0 + int(round(h * 0.84))
    waist_y = y0 + int(round(h * 0.66))
    # Refine hem_y by scanning upward from y1 - 8% to y1 - 24% for the sharp hem-to-ankle width drop
    best_hem = hem_y
    row_widths = np.array([int(a[r, :].sum()) for r in range(cell_h)], dtype=np.float32)
    scan_lo = max(waist_y + 2, y0 + int(round(h * 0.76)))
    scan_hi = min(y1 - 4, y0 + int(round(h * 0.90)))
    if scan_hi > scan_lo:
        # Pick row right below widest lower-hem row where width drops cleanly onto the two ankles/boots
        hem_peak_y = scan_lo + int(np.argmax(row_widths[scan_lo:scan_hi]))
        peak_w = max(1.0, float(row_widths[hem_peak_y]))
        for ry in range(hem_peak_y + 1, min(y1 - 2, hem_peak_y + int(round(h * 0.12)))):
            if row_widths[ry] < peak_w * 0.72:
                best_hem = ry
                break
    hem_y = max(y0 + int(round(h * 0.83)), min(y0 + int(round(h * 0.90)), best_hem))

    boot_a = a[hem_y : y1 + 1, :]
    _, bxs = np.where(boot_a)
    if len(bxs) < 4:
        return frames
    b_min, b_max = int(bxs.min()), int(bxs.max())
    boot_span = max(12.0, float(b_max - b_min + 1))
    boot_mid = 0.5 * (b_min + b_max)

    # Smooth horizontal center for skirt gather/flare
    waist_a = a[waist_y:hem_y, :]
    _, wxs = np.where(waist_a)
    hip_cx = float(wxs.mean()) if len(wxs) > 0 else boot_mid

    yy, xx = np.mgrid[0:cell_h, 0:cell_w]
    # Keep ONLY connected boot/shoe pixels strictly below hem_y + 2 that reach the bottom 9% sole rows
    # (prevents any stray 1px robe-hem tip speck from ever tagging along with a moving boot!)
    raw_boot_zone = a & (yy >= min(y1 - 3, hem_y + 2))
    sole_seed_y = max(hem_y, y1 - max(3, int(round(h * 0.09))))
    boot_zone = np.zeros_like(raw_boot_zone)
    # Lightweight pure-NumPy 4-connected flood fill seeded from sole rows inside raw_boot_zone
    seed = raw_boot_zone & (yy >= sole_seed_y)
    cur = seed.copy()
    for _ in range(int(y1 - hem_y + 4)):
        dil = cur.copy()
        dil[1:, :] |= cur[:-1, :]
        dil[:-1, :] |= cur[1:, :]
        dil[:, 1:] |= cur[:, :-1]
        dil[:, :-1] |= cur[:, 1:]
        nxt = dil & raw_boot_zone
        if np.array_equal(nxt, cur):
            break
        cur = nxt
    boot_zone = cur if cur.any() else raw_boot_zone

    if facing_sign >= 0:
        front_boot = boot_zone & (xx >= boot_mid)
        back_boot = boot_zone & (xx < boot_mid)
    else:
        front_boot = boot_zone & (xx <= boot_mid)
        back_boot = boot_zone & (xx > boot_mid)

    f_sign = 1 if facing_sign >= 0 else -1
    wide_push = max(3, int(round(boot_span * 0.07)))
    pass_pull = max(8, int(round(boot_span * 0.27)))
    swap_reach = max(14, int(round(boot_span * 0.68)))
    pass_lift_foot = max(4, int(round(h * 0.042)))
    contact_heel_lift = max(2, int(round(h * 0.016)))
    body_pass_lift = max(3, int(round(h * 0.022)))
    body_contact_drop = max(2, int(round(h * 0.012)))

    def _warp_body_and_skirt(src_f: np.ndarray, udx: int, udy: int, skirt_scale_x: float, skirt_sway_x: float) -> np.ndarray:
        """Crisp nearest-neighbor upper body (`y < waist_y`) + smooth seam-free robe gather/sway (`waist_y..hem_y`)."""
        out_b = np.zeros_like(src_f)
        yy_f = yy.astype(np.float32) - float(udy)
        xx_f = xx.astype(np.float32) - float(udx)
        # Smooth 0..1 ramp from waist_y down to hem_y (0 above waist -> upper body/face/hands 100% untouched!)
        t_skirt = np.clip((yy_f - float(waist_y)) / max(4.0, float(hem_y - waist_y)), 0.0, 1.0)
        t_s = t_skirt * t_skirt * (3.0 - 2.0 * t_skirt)
        # Inverse-map horizontal skirt gather/flare & gentle pendulum sway
        local_scale = 1.0 + (float(skirt_scale_x) - 1.0) * t_s
        sx = np.rint(hip_cx + (xx_f - hip_cx) / np.maximum(0.65, local_scale) - float(skirt_sway_x) * t_s).astype(np.int32)
        sy = np.rint(yy_f).astype(np.int32)
        valid = (sy >= 0) & (sy < hem_y) & (sx >= 0) & (sx < cell_w)
        out_b[valid] = src_f[sy[valid], sx[valid]]
        return out_b

    # 4-Phase Richard Williams Stride:
    # (udx, udy, skirt_scale_x, skirt_sway_x, leg_order, fdx, fdy, fshade, bdx, bdy, bshade)
    phases = [
        # Frame 0: Contact A — Wide open stride, front boot forward, back boot extended behind
        (0, body_contact_drop, 1.05, f_sign * 2.0, ("back", "front"), f_sign * wide_push, 0, 1.04, -f_sign * wide_push, -contact_heel_lift, 0.84),
        # Frame 1: Passing A — Boots meet tightly under center, robe gathers neatly, back boot lifts off ground!
        (0, -body_pass_lift, 0.84, 0.0, ("front", "back"), -f_sign * pass_pull, 0, 0.96, f_sign * (pass_pull + 2), -pass_lift_foot, 1.05),
        # Frame 2: Contact B — OPPOSITE boot swung far forward (lit) & original front boot swung far back (shaded)!
        (-f_sign * 2, body_contact_drop, 1.05, -f_sign * 3.0, ("front", "back"), -f_sign * swap_reach, -contact_heel_lift, 0.78, f_sign * swap_reach, 0, 1.08),
        # Frame 3: Passing B — Opposite boots cross tightly under center, robe gathers neatly, opposite boot lifts!
        (0, -body_pass_lift, 0.84, 0.0, ("back", "front"), -f_sign * (pass_pull - 2), -pass_lift_foot, 1.05, f_sign * pass_pull, 0, 0.94),
    ]

    out_frames: List[np.ndarray] = []
    for idx, (udx, udy, s_scale, s_sway, order, fdx, fdy, fshade, bdx, bdy, bshade) in enumerate(phases):
        src_f = frames[idx % len(frames)]
        canvas = np.zeros_like(base)
        # 1. Composite articulated boots cleanly first (under the robe hem!)
        for which in order:
            if which == "front":
                _composite_shifted(canvas, base, front_boot, fdx, fdy, shade=fshade)
            else:
                _composite_shifted(canvas, base, back_boot, bdx, bdy, shade=bshade)
        # 2. Composite seamless upper body + smoothly gathered/flared robe hem cleanly ON TOP of ankles!
        body_layer = _warp_body_and_skirt(src_f, udx, udy, s_scale, s_sway)
        bm = body_layer[..., 3] > ALPHA_SOLID_THRESHOLD
        canvas[bm] = body_layer[bm]
        # 3. Pin bottommost planted sole cleanly to ground_y (zero foot float!)
        _, fy1 = _measure_foot_anchor(canvas)
        if fy1 != ground_y:
            canvas = _shift_frame_int(canvas, 0, int(ground_y - fy1))
        out_frames.append(canvas)

    return out_frames


def enhance_frozen_front_back_walk_stride(frames: List[np.ndarray], ground_y: int) -> List[np.ndarray]:
    """
    HD2D-LOCO-STRIDE-02 (v8.2): Universal 4-Phase Front/Back (`walk_s` / `walk_n`) Stride Repair.
    When an AI-generated front or back walk row has nearly identical static boots across all 4 frames,
    cleanly separates left/right boots below the auto-detected hem and alternates crisp heel lifts
    (Left step up -> Passing body bob -> Right step up -> Passing body bob) with zero upper-body warp.
    """
    if len(frames) < 4:
        return frames
    base = frames[0]
    a = base[..., 3] > ALPHA_SOLID_THRESHOLD
    ys, xs = np.where(a)
    if len(ys) == 0:
        return frames
    y0, y1 = int(ys.min()), int(ys.max())
    h = max(16, y1 - y0 + 1)
    cell_h, cell_w = base.shape[:2]
    boot_y0 = max(y0, y1 - max(6, int(round(h * 0.16))))

    # Measure lower-boot motion across the 4 frames; skip if artist already drew alternating feet!
    diffs: List[float] = []
    b0 = (frames[0][boot_y0 : y1 + 1, :, 3] > ALPHA_SOLID_THRESHOLD).astype(np.float32)
    area0 = max(1.0, float(b0.sum()))
    for fr in frames[1:4]:
        bi = (fr[boot_y0 : y1 + 1, :, 3] > ALPHA_SOLID_THRESHOLD).astype(np.float32)
        diffs.append(float(np.abs(bi - b0).sum()) / area0)
    if max(diffs) >= 0.22:
        return frames

    _, bxs = np.where(a[boot_y0 : y1 + 1, :])
    if len(bxs) < 6:
        return frames
    mid_x = 0.5 * (int(bxs.min()) + int(bxs.max()))
    yy, xx = np.mgrid[0:cell_h, 0:cell_w]
    raw_boots = a & (yy >= boot_y0)
    left_boot = raw_boots & (xx <= mid_x)
    right_boot = raw_boots & (xx > mid_x)
    lift_px = max(3, int(round(h * 0.036)))
    body_mask = a & (yy < boot_y0)

    # 4-Phase Front/Back Cycle: (body_dy, left_dy, left_shade, right_dy, right_shade)
    phases = [
        (0, -lift_px, 0.88, 0, 1.04),
        (-1, 0, 1.0, 0, 1.0),
        (0, 0, 1.04, -lift_px, 0.88),
        (-1, 0, 1.0, 0, 1.0),
    ]
    out_frames: List[np.ndarray] = []
    for idx, (bdy, ldy, lsh, rdy, rsh) in enumerate(phases):
        src_f = frames[idx % len(frames)]
        canvas = np.zeros_like(base)
        _composite_shifted(canvas, base, left_boot, 0, ldy, shade=lsh)
        _composite_shifted(canvas, base, right_boot, 0, rdy, shade=rsh)
        _composite_shifted(canvas, src_f, body_mask, 0, bdy, shade=1.0)
        _, fy1 = _measure_foot_anchor(canvas)
        if fy1 != ground_y:
            canvas = _shift_frame_int(canvas, 0, int(ground_y - fy1))
        out_frames.append(canvas)
    return out_frames


def _ingest_directional_sheet(
    sheet_path: Path,
    mode: str,
    cols: int,
    target_h: int,
    cell_w: int,
    cell_h: int,
    anchor_x: float,
    ground_y: int,
) -> Dict[str, List[np.ndarray]]:
    """
    Ingests a 5-direction (S, SW, W, NW, N -> mirrored to 8-way) or 8-direction
    (S, SW, W, NW, N, NE, E, SE) multi-frame artist sprite sheet into 16 directional
    clips (`idle_<dir>` & `walk_<dir>` for all 8 compass directions).
    """
    row_names = DIR5_ROW_ORDER if mode == "dir5" else DIR8_ORDER
    expected_rows = len(row_names)
    im = Image.open(sheet_path).convert("RGBA")
    arr = np.asarray(im, dtype=np.uint8)
    r, g, b = arr[..., 0].astype(np.int32), arr[..., 1].astype(np.int32), arr[..., 2].astype(np.int32)
    fg_mask = ~((r > 170) & (b > 170) & (g < 115) & (np.abs(r - b) < 70))

    y_cuts = _find_grid_cuts(fg_mask, expected_rows, axis=0)
    x_cuts = _find_grid_cuts(fg_mask, cols, axis=1)

    walk_by_dir: Dict[str, List[np.ndarray]] = {}
    for r_idx, dname in enumerate(row_names):
        y0, y1 = y_cuts[r_idx], y_cuts[r_idx + 1]
        frames: List[np.ndarray] = []
        for c_idx in range(cols):
            x0, x1 = x_cuts[c_idx], x_cuts[c_idx + 1]
            crop = im.crop((x0, y0, x1, y1))
            frames.append(
                _chroma_key_and_fit_cell(
                    crop, target_h=target_h, cell_w=cell_w, cell_h=cell_h,
                    anchor_x=anchor_x, ground_y=ground_y, flip_h=False,
                )
            )
        walk_by_dir[dname] = frames

    if mode == "dir5":
        mirror_map = (("se", "sw"), ("e", "w"), ("ne", "nw"))
        for dst_dir, src_dir in mirror_map:
            mirrored: List[np.ndarray] = []
            for fr in walk_by_dir[src_dir]:
                flipped = fr[:, ::-1, :].copy()
                # Re-pin flipped frame foot midpoint to anchor_x
                fx, fy1 = _measure_foot_anchor(flipped)
                dx = int(round(anchor_x - fx))
                dy = int(ground_y - fy1)
                mirrored.append(_shift_frame_int(flipped, dx, dy))
            walk_by_dir[dst_dir] = mirrored

    dir_clips: Dict[str, List[np.ndarray]] = {}
    side_facing = {"e": 1, "se": 1, "ne": 1, "w": -1, "sw": -1, "nw": -1}
    for dname in DIR8_ORDER:
        wframes = walk_by_dir[dname]
        # HD2D-LOCO-STRIDE-01 & 02: Auto-detect and repair frozen AI side/diagonal AND front/back walk cycles!
        if dname in side_facing and len(wframes) >= 4:
            span_ratio, _ = measure_stride_span_ratio(wframes)
            if span_ratio > 0.76:
                wframes = enhance_frozen_side_walk_stride(wframes, side_facing[dname], ground_y)
        elif dname in ("s", "n") and len(wframes) >= 4:
            wframes = enhance_frozen_front_back_walk_stride(wframes, ground_y)
        dir_clips[f"walk_{dname}"] = wframes
        idle_key = wframes[1] if len(wframes) >= 2 else wframes[0]
        dir_clips[f"idle_{dname}"] = _synthesize_idle_from_keyframe(idle_key, ground_y)
    return dir_clips


def _ingest_artist_strip_frames(
    strip_path: Path,
    cols: int,
    target_h: int,
    cell_w: int,
    cell_h: int,
    anchor_x: float,
    ground_y: int,
    target_count: int,
    flip_h: bool = False,
) -> List[np.ndarray]:
    """
    Universal artist multi-frame strip ingester (v8.1):
    Uses `_find_grid_cuts(fg_mask, cols, axis=1)` bounded +/-12% projection-valley cutter so
    wide asymmetric swings never clip across cell edges, chroma-keys solid magenta (#FF00FF) or
    transparent RGBA, nearest-neighbor scales to target_h, and pins every frame bottom-center
    to `(anchor_x, ground_y)` with strict 1px outer-border clearance.
    """
    im = Image.open(strip_path).convert("RGBA")
    arr = np.asarray(im, dtype=np.uint8)
    sh, sw = arr.shape[:2]
    r, g, b, a = (
        arr[..., 0].astype(np.int32),
        arr[..., 1].astype(np.int32),
        arr[..., 2].astype(np.int32),
        arr[..., 3].astype(np.int32),
    )
    is_magenta = (r > 170) & (b > 170) & (g < 115) & (np.abs(r - b) < 70)
    fg_mask = (a > 20) & (~is_magenta)
    if not np.any(fg_mask):
        fg_mask = ~is_magenta

    n_cols = max(1, int(cols))
    x_cuts = _find_grid_cuts(fg_mask, n_cols, axis=1)
    raw_frames: List[np.ndarray] = []

    for c in range(n_cols):
        x0, x1 = x_cuts[c], x_cuts[c + 1]
        crop = im.crop((x0, 0, x1, sh))
        fitted = _chroma_key_and_fit_cell(
            crop, target_h=target_h, cell_w=cell_w, cell_h=cell_h,
            anchor_x=anchor_x, ground_y=ground_y, flip_h=flip_h,
        )
        raw_frames.append(_enforce_1px_border(fitted))

    # Map N artist frames cleanly to target_count
    if len(raw_frames) == target_count:
        return raw_frames
    if len(raw_frames) == 4 and target_count == 6:
        return [
            _enforce_1px_border(raw_frames[0]),
            _enforce_1px_border(raw_frames[1]),
            _enforce_1px_border(_shift_frame_int(raw_frames[1], 0, -2)),
            _enforce_1px_border(raw_frames[2]),
            _enforce_1px_border(raw_frames[3]),
            _enforce_1px_border(_shift_frame_int(raw_frames[3], 0, -2)),
        ]
    if len(raw_frames) == 4 and target_count == 5:
        return [
            raw_frames[0],
            raw_frames[1],
            raw_frames[2],
            _enforce_1px_border(_shift_frame_int(raw_frames[2], 0, -1)),
            raw_frames[3],
        ]
    return [
        raw_frames[min(len(raw_frames) - 1, int(i * len(raw_frames) / max(1, target_count)))]
        for i in range(target_count)
    ]


def build_spriteframes_bundle(
    input_path: Path,
    actor_name: str,
    out_dir: Path,
    res_prefix: str,
    facing_mode: str = "auto",
    walk_strip: Optional[Path] = None,
    walk_cols: int = 4,
    walk_flip_h: bool = False,
    dir5_sheet: Optional[Path] = None,
    dir8_sheet: Optional[Path] = None,
    dir_cols: int = 4,
    include_skill: bool = False,
    attack_strip: Optional[Path] = None,
    attack_cols: int = 5,
    hurt_strip: Optional[Path] = None,
    hurt_cols: int = 3,
    cast_strip: Optional[Path] = None,
    cast_cols: int = 4,
    skill_strip: Optional[Path] = None,
    skill_cols: int = 5,
    locomotion_style: str = "biped",
) -> Dict[str, Any]:
    """
    End-to-end universal pipeline:
      single transparent RGBA PNG (+ optional --walk-strip / --attack-strip / --hurt-strip /
      --cast-strip / --skill-strip / --include-skill or --dir5-sheet / --dir8-sheet)
      -> multi-animation sheet PNG + Godot 4 `.tres` + metadata JSON.
    """
    out_dir.mkdir(parents=True, exist_ok=True)
    raw = Image.open(input_path).convert("RGBA")
    raw_arr = np.asarray(raw, dtype=np.uint8).copy()
    # Auto chroma-key & despill `--input` too if it has an opaque #FF00FF magenta corner background!
    corners = [raw_arr[0, 0], raw_arr[0, -1], raw_arr[-1, 0], raw_arr[-1, -1]]
    if any(int(c[3]) > 200 and int(c[0]) > 165 and int(c[2]) > 165 and int(c[1]) < 115 for c in corners):
        rh, rw = raw_arr.shape[:2]
        raw_arr = _chroma_key_and_fit_cell(
            raw, target_h=rh, cell_w=rw, cell_h=rh, anchor_x=rw * 0.5, ground_y=rh - 2, flip_h=False
        )
    cropped, crop_bbox = _crop_to_opaque_bbox(raw_arr)
    anatomy = _analyze_anatomy(cropped)

    if facing_mode == "left":
        facing = -1
    elif facing_mode == "right":
        facing = 1
    else:
        facing = int(anatomy["auto_facing"])

    src_w = int(anatomy["src_w"])
    src_h = int(anatomy["src_h"])

    # Generous padding for lunge, slash arcs, cast aura, and victory hop; even cell dimensions
    pad_x = max(16, int(round(src_w * 0.34)))
    pad_top = max(14, int(round(src_h * 0.22)))
    pad_bottom = max(2, int(round(src_h * 0.02)))

    cell_w = src_w + 2 * pad_x
    cell_h = src_h + pad_top + pad_bottom
    if cell_w % 2 != 0:
        cell_w += 1
    if cell_h % 2 != 0:
        cell_h += 1

    anchor_x = cell_w * 0.5
    ground_y = min(cell_h - 2, cell_h - 1 - pad_bottom)

    use_skill = bool(include_skill) or (skill_strip is not None and skill_strip.is_file())
    clips, qc_summary = synthesize_animation_frames(
        src_cropped=cropped,
        anatomy=anatomy,
        cell_w=cell_w,
        cell_h=cell_h,
        anchor_x=anchor_x,
        ground_y=ground_y,
        facing=facing,
        include_skill=use_skill,
        locomotion_style=locomotion_style,
    )
    if walk_strip is not None and walk_strip.is_file():
        clips["walk"] = _ingest_artist_strip_frames(
            strip_path=walk_strip,
            cols=walk_cols,
            target_h=src_h,
            cell_w=cell_w,
            cell_h=cell_h,
            anchor_x=anchor_x,
            ground_y=ground_y,
            target_count=6,
            flip_h=walk_flip_h,
        )

    active_specs: List[AnimationSpec] = [
        AnimationSpec(name=s.name, frame_count=s.frame_count, fps=s.fps, loop=s.loop, grounded=False)
        if (s.name == "walk" and locomotion_style == "hover")
        else s
        for s in ANIMATION_SPECS
    ]
    if use_skill:
        active_specs.append(SKILL_SPEC)

    strip_overrides: Tuple[Tuple[str, Optional[Path], int], ...] = (
        ("attack", attack_strip, attack_cols),
        ("hurt", hurt_strip, hurt_cols),
        ("cast", cast_strip, cast_cols),
        ("skill", skill_strip, skill_cols),
    )
    for clip_name, strip_p, strip_cols in strip_overrides:
        if strip_p is not None and strip_p.is_file():
            base_spec = next(s for s in active_specs if s.name == clip_name)
            t_count = max(base_spec.frame_count, int(strip_cols)) if int(strip_cols) > 0 else base_spec.frame_count
            clips[clip_name] = _ingest_artist_strip_frames(
                strip_path=strip_p,
                cols=max(1, int(strip_cols)),
                target_h=src_h,
                cell_w=cell_w,
                cell_h=cell_h,
                anchor_x=anchor_x,
                ground_y=ground_y,
                target_count=t_count,
                flip_h=False,
            )
            active_specs = [
                AnimationSpec(name=s.name, frame_count=len(clips[clip_name]), fps=s.fps, loop=s.loop, grounded=s.grounded)
                if s.name == clip_name
                else s
                for s in active_specs
            ]

    has_dir8 = False
    dir_source = dir8_sheet if (dir8_sheet is not None and dir8_sheet.is_file()) else (
        dir5_sheet if (dir5_sheet is not None and dir5_sheet.is_file()) else None
    )
    if dir_source is not None:
        dir_mode = "dir8" if (dir8_sheet is not None and dir8_sheet.is_file()) else "dir5"
        dir_clips = _ingest_directional_sheet(
            sheet_path=dir_source,
            mode=dir_mode,
            cols=dir_cols,
            target_h=src_h,
            cell_w=cell_w,
            cell_h=cell_h,
            anchor_x=anchor_x,
            ground_y=ground_y,
        )
        has_dir8 = True
        for dname in DIR8_ORDER:
            clips[f"idle_{dname}"] = [_enforce_1px_border(fr) for fr in dir_clips[f"idle_{dname}"]]
            clips[f"walk_{dname}"] = [_enforce_1px_border(fr) for fr in dir_clips[f"walk_{dname}"]]
            active_specs.append(AnimationSpec(name=f"idle_{dname}", frame_count=len(clips[f"idle_{dname}"]), fps=4.5, loop=True, grounded=True))
            active_specs.append(AnimationSpec(name=f"walk_{dname}", frame_count=len(clips[f"walk_{dname}"]), fps=8.0, loop=True, grounded=True))
        # Upgrade legacy `idle` / `walk` aliases to real directional frames too
        clips["idle"] = clips["idle_s"]
        base_walk = clips["walk_se"] if facing > 0 else clips["walk_sw"]
        clips["walk"] = [base_walk[i % len(base_walk)] for i in range(6)]

    specs_tuple = tuple(active_specs)
    # WebGL2-safe compact 2D atlas packing (guarantees width & height <= 4096px for 8-way sheets!)
    max_frames_per_anim = max(s.frame_count for s in specs_tuple)
    num_anims = len(specs_tuple)
    atlas_cols_of_strips = 2 if num_anims > 10 else 1
    atlas_rows_of_strips = (num_anims + atlas_cols_of_strips - 1) // atlas_cols_of_strips

    # If packing would still exceed 4096px on either axis (common on high-res 8-way bosses),
    # nearest-neighbor downscale cell dimensions cleanly to fit strictly inside 4096x4096.
    raw_sheet_w = atlas_cols_of_strips * max_frames_per_anim * cell_w
    raw_sheet_h = atlas_rows_of_strips * cell_h
    pack_scale = 1.0
    if raw_sheet_w > 4096 or raw_sheet_h > 4096:
        pack_scale = min(4096.0 / float(raw_sheet_w), 4096.0 / float(raw_sheet_h))
        new_cw = max(16, int(math.floor(cell_w * pack_scale)) & ~1)
        new_ch = max(16, int(math.floor(cell_h * pack_scale)) & ~1)
        pad_bottom_eff = max(1, int(round(pad_bottom * pack_scale)))
        new_ground_y = min(new_ch - 2, new_ch - 1 - pad_bottom_eff)
        for s_name, f_list in list(clips.items()):
            resized_list: List[np.ndarray] = []
            for fr in f_list:
                r_fr = np.asarray(Image.fromarray(fr, "RGBA").resize((new_cw, new_ch), Image.Resampling.NEAREST), dtype=np.uint8)
                if np.any(r_fr[-1, :, 3] > 8):
                    r_fr = _shift_frame_int(r_fr, 0, -1)
                resized_list.append(_enforce_1px_border(r_fr))
            clips[s_name] = resized_list
        cell_w, cell_h = new_cw, new_ch
        anchor_x = cell_w * 0.5
        ground_y = new_ground_y

    sheet_w = atlas_cols_of_strips * max_frames_per_anim * cell_w
    sheet_h = atlas_rows_of_strips * cell_h
    sheet_arr = np.zeros((sheet_h, sheet_w, 4), dtype=np.uint8)

    anim_regions: Dict[str, Any] = {}
    for anim_idx, spec in enumerate(specs_tuple):
        strip_col = anim_idx // atlas_rows_of_strips
        strip_row = anim_idx % atlas_rows_of_strips
        base_x = strip_col * max_frames_per_anim * cell_w
        base_y = strip_row * cell_h
        frames = clips[spec.name]
        rects: List[Dict[str, int]] = []
        for col_idx, fr in enumerate(frames):
            clean_fr = _enforce_1px_border(fr)
            x0 = base_x + col_idx * cell_w
            y0 = base_y
            sheet_arr[y0 : y0 + cell_h, x0 : x0 + cell_w] = clean_fr
            rects.append({"x": x0, "y": y0, "w": cell_w, "h": cell_h})
        anim_regions[spec.name] = {
            "row": strip_row,
            "strip_col": strip_col,
            "frames": spec.frame_count,
            "fps": spec.fps,
            "loop": spec.loop,
            "grounded": spec.grounded,
            "regions": rects,
        }

    # Final UV bounds, non-empty frame & 1px border integrity audit
    out_of_bounds_uvs = 0
    empty_frames = 0
    border_clipped_frames = 0
    for ameta in anim_regions.values():
        for r_rect in ameta["regions"]:
            rx, ry, rw, rh = int(r_rect["x"]), int(r_rect["y"]), int(r_rect["w"]), int(r_rect["h"])
            if rw <= 0 or rh <= 0 or rx < 0 or ry < 0 or (rx + rw) > sheet_w or (ry + rh) > sheet_h:
                out_of_bounds_uvs += 1
                continue
            cell = sheet_arr[ry : ry + rh, rx : rx + rw]
            alpha_m = cell[..., 3] > 8
            if not np.any(alpha_m):
                empty_frames += 1
            elif alpha_m[0, :].any() or alpha_m[-1, :].any() or alpha_m[:, 0].any() or alpha_m[:, -1].any():
                border_clipped_frames += 1

    qc_summary["ground_y"] = int(ground_y)
    qc_summary["integrity"] = {
        "out_of_bounds_uvs": out_of_bounds_uvs,
        "empty_frames": empty_frames,
        "border_clipped_frames": border_clipped_frames,
        "within_webgl2_4096": bool(sheet_w <= 4096 and sheet_h <= 4096),
    }

    sheet_path = out_dir / f"{actor_name}_anim_sheet.png"
    tres_path = out_dir / f"{actor_name}_frames.tres"
    meta_path = out_dir / f"{actor_name}_anim_meta.json"

    Image.fromarray(sheet_arr, "RGBA").save(sheet_path, optimize=True)
    tres_text = build_godot_spriteframes_tres(
        actor_name=actor_name,
        res_prefix=res_prefix,
        cell_w=cell_w,
        cell_h=cell_h,
        specs=specs_tuple,
        anim_regions=anim_regions,
    )
    tres_path.write_text(tres_text, encoding="utf-8")

    meta: Dict[str, Any] = {
        "schema": "ludus.hd2d_spriteframes.v2" if has_dir8 else "ludus.hd2d_spriteframes.v1",
        "actor_name": actor_name,
        "res_prefix": res_prefix.rstrip("/"),
        "sheet_res_path": f"{res_prefix.rstrip('/')}/{actor_name}_anim_sheet.png",
        "tres_res_path": f"{res_prefix.rstrip('/')}/{actor_name}_frames.tres",
        "facing": "left" if facing < 0 else "right",
        "directional_8way": has_dir8,
        "directions": list(DIR8_ORDER) if has_dir8 else [],
        "source_crop_bbox": crop_bbox,
        "anatomy": anatomy,
        "cell_width": cell_w,
        "cell_height": cell_h,
        "pad_bottom_px": int(cell_h - 1 - ground_y),
        "anchor_x": anchor_x,
        "ground_y": ground_y,
        "sheet_width": sheet_w,
        "sheet_height": sheet_h,
        "animations": anim_regions,
        "qc": qc_summary,
    }
    meta_path.write_text(json.dumps(meta, indent=2, ensure_ascii=True), encoding="utf-8")

    return {
        "ok": True,
        "actor_name": actor_name,
        "directional_8way": has_dir8,
        "sheet_path": str(sheet_path),
        "tres_path": str(tres_path),
        "meta_path": str(meta_path),
        "cell_size": [cell_w, cell_h],
        "sheet_size": [sheet_w, sheet_h],
        "grounded_max_foot_drift_px": qc_summary["grounded_max_foot_drift_px"],
        "integrity": qc_summary["integrity"],
        "animations": [s.name for s in specs_tuple],
    }


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(
        description="LUDUS-HARNESS v8.1 Universal HD-2D 8-Direction Multi-Animation SpriteFrames Foundry"
    )
    ap.add_argument("--input", required=True, help="Single transparent character RGBA PNG")
    ap.add_argument("--name", required=True, help="Actor identifier (output prefix)")
    ap.add_argument("--out-dir", required=True, help="Output directory for sheet PNG, .tres, and meta JSON")
    ap.add_argument("--res-prefix", required=True, help="Godot resource path prefix (e.g., res://assets/sprites/animated)")
    ap.add_argument(
        "--facing",
        choices=("auto", "left", "right"),
        default="auto",
        help="Optional character facing direction for lunge/recoil (default: auto)",
    )
    ap.add_argument("--walk-strip", default="", help="Optional artist-drawn 1xN walk cycle strip (pure #FF00FF bg or transparent)")
    ap.add_argument("--walk-cols", type=int, default=4, help="Columns in --walk-strip (default: 4)")
    ap.add_argument("--walk-flip-h", action="store_true", help="Flip --walk-strip horizontally to match base facing")
    ap.add_argument("--include-skill", action="store_true", help="Include synthesized 5-frame `skill` clip")
    ap.add_argument("--attack-strip", default="", help="Optional artist-drawn 1xN attack strip")
    ap.add_argument("--attack-cols", type=int, default=5, help="Columns in --attack-strip (default: 5)")
    ap.add_argument("--hurt-strip", default="", help="Optional artist-drawn 1xN hurt strip")
    ap.add_argument("--hurt-cols", type=int, default=3, help="Columns in --hurt-strip (default: 3)")
    ap.add_argument("--cast-strip", default="", help="Optional artist-drawn 1xN cast strip")
    ap.add_argument("--cast-cols", type=int, default=4, help="Columns in --cast-strip (default: 4)")
    ap.add_argument("--skill-strip", default="", help="Optional artist-drawn 1xN skill strip (implies --include-skill)")
    ap.add_argument("--skill-cols", type=int, default=5, help="Columns in --skill-strip (default: 5)")
    ap.add_argument(
        "--locomotion-style",
        choices=("biped", "hover"),
        default="biped",
        help="Locomotion synthesis mode: biped (default) or hover (floating/serpentine without leg slicing)",
    )
    ap.add_argument("--dir5-sheet", default="", help="Optional 5-row (S,SW,W,NW,N) x N-col walk sheet expanded to full 8-way animations")
    ap.add_argument("--dir8-sheet", default="", help="Optional 8-row (S,SW,W,NW,N,NE,E,SE) x N-col walk sheet")
    ap.add_argument("--dir-cols", type=int, default=4, help="Columns per direction row in --dir5-sheet/--dir8-sheet (default: 4)")
    args = ap.parse_args(argv)

    result = build_spriteframes_bundle(
        input_path=Path(args.input),
        actor_name=args.name,
        out_dir=Path(args.out_dir),
        res_prefix=args.res_prefix,
        facing_mode=args.facing,
        walk_strip=Path(args.walk_strip) if args.walk_strip else None,
        walk_cols=args.walk_cols,
        walk_flip_h=bool(args.walk_flip_h),
        dir5_sheet=Path(args.dir5_sheet) if args.dir5_sheet else None,
        dir8_sheet=Path(args.dir8_sheet) if args.dir8_sheet else None,
        dir_cols=args.dir_cols,
        include_skill=bool(args.include_skill),
        attack_strip=Path(args.attack_strip) if args.attack_strip else None,
        attack_cols=args.attack_cols,
        hurt_strip=Path(args.hurt_strip) if args.hurt_strip else None,
        hurt_cols=args.hurt_cols,
        cast_strip=Path(args.cast_strip) if args.cast_strip else None,
        cast_cols=args.cast_cols,
        skill_strip=Path(args.skill_strip) if args.skill_strip else None,
        skill_cols=args.skill_cols,
        locomotion_style=args.locomotion_style,
    )
    print(json.dumps(result, indent=2, ensure_ascii=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
