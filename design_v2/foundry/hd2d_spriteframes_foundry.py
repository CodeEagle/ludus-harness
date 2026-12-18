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


ANIMATION_SPECS: Tuple[AnimationSpec, ...] = (
    AnimationSpec(name="idle", frame_count=4, fps=5.0, loop=True, grounded=True),
    AnimationSpec(name="walk", frame_count=6, fps=9.0, loop=True, grounded=True),
    AnimationSpec(name="attack", frame_count=5, fps=12.0, loop=False, grounded=False),
    AnimationSpec(name="cast", frame_count=4, fps=8.0, loop=False, grounded=False),
    AnimationSpec(name="hurt", frame_count=3, fps=10.0, loop=False, grounded=False),
    AnimationSpec(name="victory", frame_count=4, fps=7.0, loop=True, grounded=False),
)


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


def _draw_pixel_sparkle(canvas: np.ndarray, cx: int, cy: int, radius: int, color_rgba: Tuple[int, int, int, int]) -> None:
    """Draws a crisp pixel-art diamond/cross sparkle directly onto an RGBA canvas."""
    h, w = canvas.shape[:2]
    r = max(1, int(radius))
    for d in range(-r, r + 1):
        px, py = cx + d, cy
        if 0 <= px < w and 0 <= py < h and canvas[py, px, 3] == 0:
            canvas[py, px] = color_rgba
        px, py = cx, cy + d
        if 0 <= px < w and 0 <= py < h and canvas[py, px, 3] == 0:
            canvas[py, px] = color_rgba
    if 0 <= cx < w and 0 <= cy < h:
        canvas[cy, cx] = (255, 255, 255, 255)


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
    Overlays a crisp nearest-neighbor pixel-art crescent slash arc in front of
    the character's facing direction during attack strike frames.
    """
    out = frame.copy()
    h, w = out.shape[:2]
    pixel_step = max(1, int(round(src_h / 96.0)))

    # Arc center sits slightly forward of the torso at mid-upper height, clamped safely inside cell bounds
    arc_cx = anchor_x + facing * (src_w * (0.20 + 0.08 * phase))
    arc_cy = ground_y - src_h * 0.54
    rx = max(6.0, src_w * (0.24 + 0.08 * phase))
    ry = max(8.0, src_h * (0.34 + 0.06 * phase))
    # Ensure outer crescent stays strictly inside [3, w - 4]
    max_rx_fwd = (w - 5 - arc_cx) if facing > 0 else (arc_cx - 4)
    rx = min(rx, max(6.0, max_rx_fwd * 0.92))
    thickness = max(2.0, src_h * (0.044 if phase < 0.7 else 0.034))

    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    # Quantize to pixel-art block grid so slash edges look hand-pixeled, never blurry
    qx = np.floor(xx / pixel_step) * pixel_step + pixel_step * 0.5
    qy = np.floor(yy / pixel_step) * pixel_step + pixel_step * 0.5

    nx = (qx - arc_cx) / rx
    ny = (qy - arc_cy) / ry
    rad = np.sqrt(nx * nx + ny * ny)
    ang = np.arctan2(ny, nx * facing)  # forward direction = angle 0

    # Crescent band sweeping across the forward hemisphere
    ang_lo = -1.25 + 0.25 * phase
    ang_hi = 1.05 + 0.20 * phase
    in_arc = (ang >= ang_lo) & (ang <= ang_hi)
    taper = np.clip(1.0 - np.abs(ang - 0.5 * (ang_lo + ang_hi)) / max(0.3, 0.55 * (ang_hi - ang_lo)), 0.0, 1.0)
    band_half = (thickness / max(rx, ry)) * (0.35 + 0.85 * taper)

    core_mask = in_arc & (np.abs(rad - 1.0) <= band_half * 0.55)
    rim_mask = in_arc & (np.abs(rad - 1.0) <= band_half) & (~core_mask)

    # Crisp golden-amber rim and hot ivory core (no semi-transparent blur)
    out[rim_mask] = np.array([255, 198, 86, 255], dtype=np.uint8)
    out[core_mask] = np.array([255, 252, 232, 255], dtype=np.uint8)

    # Leading-edge bright weapon glint on sprite pixels touching the strike
    opaque = frame[..., 3] > ALPHA_SOLID_THRESHOLD
    front_edge = opaque & (((xx - anchor_x) * facing) > src_w * 0.12)
    if np.any(front_edge):
        rgb = out[front_edge, :3].astype(np.int16)
        out[front_edge, :3] = np.clip(rgb + int(34 * (1.0 - 0.35 * phase)), 0, 255).astype(np.uint8)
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
    Adds a crisp pixel-art luminous cyan/gold aura outline + rising energy motes
    around the silhouette for `cast` frames.
    """
    out = frame.copy()
    opaque = out[..., 3] > ALPHA_SOLID_THRESHOLD
    pixel_step = max(1, int(round(src_h / 96.0)))

    # Crisp outer aura ring around silhouette (clean 2-tone cyan/gold pixel halo, no noisy speckle)
    if intensity >= 0.45:
        ring_r = max(1, min(3, pixel_step))
        ring1 = _alpha_dilate(opaque, ring_r) & (~opaque)
        ring2 = _alpha_dilate(ring1 | opaque, max(1, ring_r - 1)) & (~opaque) & (~ring1)
        cyan = np.array([92, 242, 232, 255], dtype=np.uint8)
        bright_cyan = np.array([185, 255, 248, 255], dtype=np.uint8)
        gold = np.array([255, 218, 108, 255], dtype=np.uint8)
        out[ring1] = cyan if intensity < 0.85 else bright_cyan
        if intensity >= 0.8:
            out[ring2] = gold
            # Subtle cool-luminous highlight boost on character body
            rgb = out[opaque, :3].astype(np.float32)
            tint = np.array([150.0, 245.0, 240.0], dtype=np.float32)
            out[opaque, :3] = np.clip(rgb * 0.85 + tint * 0.15, 0, 255).astype(np.uint8)

    # Rising crisp pixel sparkles orbiting the caster
    mote_specs = [
        (-0.34, 0.22, (92, 242, 232, 255)),
        (0.32, 0.30, (255, 218, 108, 255)),
        (-0.24, 0.56, (255, 218, 108, 255)),
        (0.28, 0.64, (92, 242, 232, 255)),
        (0.02, 0.86, (180, 255, 248, 255)),
    ]
    rise = 0.08 * step_idx
    spark_r = max(1, int(round(pixel_step * (1.2 if intensity >= 0.8 else 0.9))))
    for mx, my, col in mote_specs:
        sx = int(round(anchor_x + mx * src_w))
        sy = int(round(ground_y - (my + rise) * src_h))
        _draw_pixel_sparkle(out, sx, sy, spark_r, col)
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


def synthesize_animation_frames(
    src_cropped: np.ndarray,
    anatomy: Dict[str, Any],
    cell_w: int,
    cell_h: int,
    anchor_x: float,
    ground_y: int,
    facing: int,
) -> Tuple[Dict[str, List[np.ndarray]], Dict[str, Any]]:
    """
    Synthesizes all 6 animation clips (`idle`, `walk`, `attack`, `cast`, `hurt`, `victory`)
    with strict bottom-center foot pinning on grounded clips and honest QC telemetry.
    """
    src_w = int(anatomy["src_w"])
    src_h = int(anatomy["src_h"])
    # Center source horizontally inside padded cell around blended mid/torso pivot
    mid_x = (src_w - 1) * 0.5
    src_pivot_x = 0.65 * mid_x + 0.35 * float(anatomy["torso_cx"])

    # Reference neutral frame (idle frame 0) establishes the canonical foot anchor
    neutral_frame = _warp_sprite_nearest(
        src_cropped, cell_w, cell_h, anchor_x, ground_y, src_pivot_x, anatomy
    )
    ref_foot_x, ref_foot_y1 = _measure_foot_anchor(neutral_frame)
    # Pin neutral frame vertically to exact ground_y
    if ref_foot_y1 != ground_y:
        neutral_frame = _shift_frame_int(neutral_frame, 0, int(ground_y - ref_foot_y1))
        ref_foot_x, ref_foot_y1 = _measure_foot_anchor(neutral_frame)

    def render_pose(**kwargs: Any) -> np.ndarray:
        return _warp_sprite_nearest(
            src_cropped, cell_w, cell_h, anchor_x, ground_y, src_pivot_x, anatomy, **kwargs
        )

    # Scale kinematic amplitudes proportionally to sprite dimensions so both 48px and 384px sprites read cleanly
    u_x = max(1.5, src_w * 0.012)
    u_y = max(1.5, src_h * 0.012)

    clips: Dict[str, List[np.ndarray]] = {}

    # 1. IDLE (4 frames, fps=5, loop=true) — subtle volume-preserving breathing & cloak sway
    idle_params = [
        dict(scale_x=1.000, scale_y=1.000, cloak_sway_x=0.0, head_bob_y=0.0, torso_breathe_x=0.0),
        dict(scale_x=0.980, scale_y=1.022, cloak_sway_x=1.4 * u_x, head_bob_y=-0.6 * u_y, torso_breathe_x=0.6 * u_x),
        dict(scale_x=0.968, scale_y=1.034, cloak_sway_x=2.2 * u_x, head_bob_y=-1.0 * u_y, torso_breathe_x=1.1 * u_x),
        dict(scale_x=1.016, scale_y=0.984, cloak_sway_x=-1.2 * u_x, head_bob_y=0.4 * u_y, torso_breathe_x=-0.4 * u_x),
    ]
    idle_frames: List[np.ndarray] = [neutral_frame]
    for p in idle_params[1:]:
        fr = _pin_frame_feet(render_pose(**p), ref_foot_x, ground_y)
        idle_frames.append(fr)
    clips["idle"] = idle_frames

    # 2. WALK (6 frames, fps=9, loop=true) — rhythmic stride bob, forward lean, alternating leg shear
    walk_params = [
        # F0: Contact L
        dict(scale_x=0.982, scale_y=1.018, upper_lean_x=facing * 2.0 * u_x, head_bob_y=-0.5 * u_y, cloak_sway_x=-facing * 2.4 * u_x, leg_stride_dx=3.4 * u_x, leg_lift_left=0.0, leg_lift_right=0.9 * u_y),
        # F1: Down L (absorb squash)
        dict(scale_x=1.044, scale_y=0.958, upper_lean_x=facing * 2.8 * u_x, head_bob_y=1.2 * u_y, cloak_sway_x=-facing * 3.4 * u_x, leg_stride_dx=4.6 * u_x, leg_lift_left=0.0, leg_lift_right=1.4 * u_y),
        # F2: Passing L (rebound stretch)
        dict(scale_x=0.968, scale_y=1.033, upper_lean_x=facing * 1.6 * u_x, head_bob_y=-1.2 * u_y, cloak_sway_x=-facing * 1.8 * u_x, leg_stride_dx=1.4 * u_x, leg_lift_left=0.0, leg_lift_right=1.8 * u_y),
        # F3: Contact R
        dict(scale_x=0.982, scale_y=1.018, upper_lean_x=facing * 2.0 * u_x, head_bob_y=-0.5 * u_y, cloak_sway_x=-facing * 2.0 * u_x, leg_stride_dx=-3.4 * u_x, leg_lift_left=0.9 * u_y, leg_lift_right=0.0),
        # F4: Down R (absorb squash)
        dict(scale_x=1.044, scale_y=0.958, upper_lean_x=facing * 2.8 * u_x, head_bob_y=1.2 * u_y, cloak_sway_x=-facing * 3.2 * u_x, leg_stride_dx=-4.6 * u_x, leg_lift_left=1.4 * u_y, leg_lift_right=0.0),
        # F5: Passing R (rebound stretch)
        dict(scale_x=0.968, scale_y=1.033, upper_lean_x=facing * 1.6 * u_x, head_bob_y=-1.2 * u_y, cloak_sway_x=-facing * 1.6 * u_x, leg_stride_dx=-1.4 * u_x, leg_lift_left=1.8 * u_y, leg_lift_right=0.0),
    ]
    clips["walk"] = [_pin_frame_feet(render_pose(**p), ref_foot_x, ground_y) for p in walk_params]

    # 3. ATTACK (5 frames, fps=12, loop=false) — anticipation -> lunge + slash -> follow-through -> recovery
    atk_f0 = render_pose(
        scale_x=1.060, scale_y=0.942,
        offset_x=-facing * src_w * 0.055,
        upper_lean_x=-facing * src_w * 0.065,
        head_nod_x=-facing * 1.5 * u_x,
        cloak_sway_x=facing * 2.5 * u_x,
    )
    atk_f1 = render_pose(
        scale_x=0.955, scale_y=1.048,
        offset_x=facing * src_w * 0.115,
        upper_lean_x=facing * src_w * 0.095,
        head_nod_x=facing * 2.0 * u_x,
        cloak_sway_x=-facing * 5.0 * u_x,
        leg_stride_dx=facing * 4.2 * u_x,
    )
    atk_f1 = _apply_slash_highlight(atk_f1, facing, anchor_x + facing * src_w * 0.10, ground_y, src_w, src_h, phase=0.25)

    atk_f2 = render_pose(
        scale_x=1.032, scale_y=0.968,
        offset_x=facing * src_w * 0.140,
        upper_lean_x=facing * src_w * 0.115,
        head_nod_x=facing * 2.4 * u_x,
        cloak_sway_x=-facing * 6.0 * u_x,
        leg_stride_dx=facing * 5.0 * u_x,
    )
    atk_f2 = _apply_slash_highlight(atk_f2, facing, anchor_x + facing * src_w * 0.13, ground_y, src_w, src_h, phase=0.80)

    atk_f3 = render_pose(
        scale_x=1.020, scale_y=0.980,
        offset_x=facing * src_w * 0.055,
        upper_lean_x=facing * src_w * 0.045,
        cloak_sway_x=-facing * 2.8 * u_x,
    )
    atk_f4 = _pin_frame_feet(
        render_pose(
            scale_x=0.992, scale_y=1.008,
            offset_x=facing * src_w * 0.010,
            upper_lean_x=facing * src_w * 0.010,
            cloak_sway_x=-facing * 0.8 * u_x,
        ),
        ref_foot_x,
        ground_y,
    )
    clips["attack"] = [atk_f0, atk_f1, atk_f2, atk_f3, atk_f4]

    # 4. CAST (4 frames, fps=8, loop=false) — gather energy float + luminous cyan/gold aura pulse
    cast_specs = [
        (dict(scale_x=1.048, scale_y=0.954, lift_y=0.0, cloak_sway_x=1.6 * u_x), 0.30, 0),
        (dict(scale_x=0.964, scale_y=1.038, lift_y=src_h * 0.032, head_bob_y=-1.0 * u_y, cloak_sway_x=-2.4 * u_x), 0.68, 1),
        (dict(scale_x=0.946, scale_y=1.056, lift_y=src_h * 0.055, head_bob_y=-1.5 * u_y, cloak_sway_x=3.0 * u_x), 1.00, 2),
        (dict(scale_x=0.990, scale_y=1.010, lift_y=src_h * 0.015, cloak_sway_x=-1.0 * u_x), 0.45, 3),
    ]
    cast_frames: List[np.ndarray] = []
    for pose_kw, aura_int, step_idx in cast_specs:
        fr = render_pose(**pose_kw)
        fr = _apply_cast_aura(fr, anchor_x, ground_y - int(round(pose_kw.get("lift_y", 0.0))), src_w, src_h, aura_int, step_idx)
        cast_frames.append(fr)
    clips["cast"] = cast_frames

    # 5. HURT (3 frames, fps=10, loop=false) — knockback lean + high-contrast white hit-flash frame
    hurt_f0 = render_pose(
        scale_x=1.080, scale_y=0.925,
        offset_x=-facing * src_w * 0.085,
        upper_lean_x=-facing * src_w * 0.095,
        head_nod_x=-facing * 2.5 * u_x,
        cloak_sway_x=facing * 4.0 * u_x,
    )
    hurt_f0 = _apply_hit_flash(hurt_f0, blend=0.86, tint_rgb=(255, 255, 255))

    hurt_f1 = render_pose(
        scale_x=1.045, scale_y=0.955,
        offset_x=-facing * src_w * 0.110,
        upper_lean_x=-facing * src_w * 0.080,
        head_nod_x=-facing * 2.0 * u_x,
        cloak_sway_x=facing * 4.5 * u_x,
    )
    hurt_f1 = _apply_hit_flash(hurt_f1, blend=0.22, tint_rgb=(255, 215, 200))

    hurt_f2 = render_pose(
        scale_x=1.018, scale_y=0.982,
        offset_x=-facing * src_w * 0.032,
        upper_lean_x=-facing * src_w * 0.025,
        cloak_sway_x=facing * 1.5 * u_x,
    )
    clips["hurt"] = [hurt_f0, hurt_f1, hurt_f2]

    # 6. VICTORY (4 frames, fps=7, loop=true) — celebratory hop & flourish
    vic_f0 = _pin_frame_feet(
        render_pose(scale_x=1.062, scale_y=0.942, cloak_sway_x=-1.8 * u_x, head_bob_y=0.8 * u_y),
        ref_foot_x,
        ground_y,
    )
    vic_f1 = render_pose(
        scale_x=0.938, scale_y=1.066,
        lift_y=src_h * 0.085,
        upper_lean_x=-facing * 1.2 * u_x,
        head_bob_y=-1.4 * u_y,
        cloak_sway_x=3.2 * u_x,
    )
    vic_f1 = _apply_victory_flourish(vic_f1, anchor_x, ground_y - int(round(src_h * 0.085)), src_w, src_h, phase=1)

    vic_f2 = _pin_frame_feet(
        render_pose(scale_x=1.044, scale_y=0.958, cloak_sway_x=-2.2 * u_x, head_bob_y=0.6 * u_y),
        ref_foot_x,
        ground_y,
    )
    vic_f2 = _apply_victory_flourish(vic_f2, anchor_x, ground_y, src_w, src_h, phase=2)

    vic_f3 = _pin_frame_feet(
        render_pose(scale_x=0.976, scale_y=1.026, head_bob_y=-0.6 * u_y, cloak_sway_x=1.6 * u_x),
        ref_foot_x,
        ground_y,
    )
    vic_f3 = _apply_victory_flourish(vic_f3, anchor_x, ground_y, src_w, src_h, phase=3)
    clips["victory"] = [vic_f0, vic_f1, vic_f2, vic_f3]

    # Honest QC telemetry across all clips
    qc_per_anim: Dict[str, Any] = {}
    grounded_drifts: List[float] = []
    for spec in ANIMATION_SPECS:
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
) -> str:
    """
    Generates a valid Godot 4 native `SpriteFrames` `.tres` file (`format=3`) using
    `AtlasTexture` sub-resources referencing `<res_prefix>/<actor_name>_anim_sheet.png`.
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
        for col_idx in range(spec.frame_count):
            sub_id = f"AtlasTexture_{spec.name}_{col_idx}"
            ids.append(sub_id)
            rx = col_idx * cell_w
            ry = row_idx * cell_h
            lines.extend([
                f'[sub_resource type="AtlasTexture" id="{sub_id}"]',
                'atlas = ExtResource("1")',
                f"region = Rect2({rx}, {ry}, {cell_w}, {cell_h})",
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


def build_spriteframes_bundle(
    input_path: Path,
    actor_name: str,
    out_dir: Path,
    res_prefix: str,
    facing_mode: str = "auto",
) -> Dict[str, Any]:
    """
    End-to-end universal pipeline:
      single transparent RGBA PNG -> multi-animation sheet PNG + Godot 4 `.tres` + metadata JSON.
    """
    out_dir.mkdir(parents=True, exist_ok=True)
    raw = Image.open(input_path).convert("RGBA")
    raw_arr = np.asarray(raw, dtype=np.uint8)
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
    ground_y = cell_h - 1 - pad_bottom

    clips, qc_summary = synthesize_animation_frames(
        src_cropped=cropped,
        anatomy=anatomy,
        cell_w=cell_w,
        cell_h=cell_h,
        anchor_x=anchor_x,
        ground_y=ground_y,
        facing=facing,
    )

    max_cols = max(s.frame_count for s in ANIMATION_SPECS)
    num_rows = len(ANIMATION_SPECS)
    sheet_w = max_cols * cell_w
    sheet_h = num_rows * cell_h
    sheet_arr = np.zeros((sheet_h, sheet_w, 4), dtype=np.uint8)

    anim_regions: Dict[str, Any] = {}
    for row_idx, spec in enumerate(ANIMATION_SPECS):
        frames = clips[spec.name]
        rects: List[Dict[str, int]] = []
        for col_idx, fr in enumerate(frames):
            x0 = col_idx * cell_w
            y0 = row_idx * cell_h
            sheet_arr[y0 : y0 + cell_h, x0 : x0 + cell_w] = fr
            rects.append({"x": x0, "y": y0, "w": cell_w, "h": cell_h})
        anim_regions[spec.name] = {
            "row": row_idx,
            "frames": spec.frame_count,
            "fps": spec.fps,
            "loop": spec.loop,
            "grounded": spec.grounded,
            "regions": rects,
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
        specs=ANIMATION_SPECS,
    )
    tres_path.write_text(tres_text, encoding="utf-8")

    meta: Dict[str, Any] = {
        "schema": "ludus.hd2d_spriteframes.v1",
        "actor_name": actor_name,
        "res_prefix": res_prefix.rstrip("/"),
        "sheet_res_path": f"{res_prefix.rstrip('/')}/{actor_name}_anim_sheet.png",
        "tres_res_path": f"{res_prefix.rstrip('/')}/{actor_name}_frames.tres",
        "facing": "left" if facing < 0 else "right",
        "source_crop_bbox": crop_bbox,
        "anatomy": anatomy,
        "cell_width": cell_w,
        "cell_height": cell_h,
        "pad_bottom_px": pad_bottom,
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
        "sheet_path": str(sheet_path),
        "tres_path": str(tres_path),
        "meta_path": str(meta_path),
        "cell_size": [cell_w, cell_h],
        "sheet_size": [sheet_w, sheet_h],
        "grounded_max_foot_drift_px": qc_summary["grounded_max_foot_drift_px"],
        "animations": [s.name for s in ANIMATION_SPECS],
    }


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(
        description="LUDUS-HARNESS v6.3 Universal HD-2D Multi-Animation SpriteFrames Foundry"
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
    args = ap.parse_args(argv)

    result = build_spriteframes_bundle(
        input_path=Path(args.input),
        actor_name=args.name,
        out_dir=Path(args.out_dir),
        res_prefix=args.res_prefix,
        facing_mode=args.facing,
    )
    print(json.dumps(result, indent=2, ensure_ascii=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
