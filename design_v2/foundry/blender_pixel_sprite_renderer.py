#!/usr/bin/env python3
"""
LUDUS-HARNESS v7.6 — Universal Declarative Headless Blender 5.x Multi-Channel 3D-to-Pixel
Sprite Atlas Foundry (`foundry/blender_pixel_sprite_renderer.py`)

100% game-agnostic, character-agnostic declarative sprite renderer driven purely by an external
`*.character.json` cartridge (`--spec`). Contains ZERO hardcoded character geometry, palettes,
or animation poses.

Key Architectural Guarantees (v7.2):
  1. Pure Unlit Albedo (Zero Double Lighting):
     Albedo pass renders pure object-space material colors and optional object-space surface
     patterns (stripes/bands/weave/gradient_z) with ZERO baked directional shading, leaving all
     3D lighting to the runtime engine's normal-mapped lights.
  2. True Part-ID + Depth Interior Crease Lines & Normal-Safe Outer Outlines:
     Renders an exact orthographic Part-ID + Camera-Depth pass to synthesize crisp 1px selective
     interior structural seams where distinct body/costume parts overlap or meet. Outer 1px
     silhouette outline pixels inherit neighboring interior normals (preventing grazing rim noise).
  3. Universal Second-Order Spring Lag Solver (Secondary Motion):
     Automatically simulates second-order spring dynamics + phase lag for any pivot declared
     with a `secondary` block (cloth, tails, capes, cables, antennae), looping seamlessly on
     cyclic clips and generating natural follow-through on action clips.
  4. Clean Multi-Channel `ludus.actor_atlas.v2` Output:
     Outputs `<name>_albedo.png`, `<name>_normal.png` (OpenGL Y-up or DirectX Y-down),
     `<name>_emission.png` (Cycles Holdout occluded), `<name>_orm.png` (Linear Raw:
     R=Ambient Occlusion, G=Roughness, B=Metallic/Porosity, A=TintMask), and `<name>_atlas.json`.

Usage:
  blender --background --python design_v2/foundry/blender_pixel_sprite_renderer.py -- \\
    --spec path/to/actor.character.json --out-dir public/assets
"""

from __future__ import annotations

import argparse
import json
import math
import os
import shutil
import struct
import subprocess
import sys
import tempfile
import zlib
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple


# ---------------------------------------------------------------------------
# Pure-Python PNG Encoder (zero Pillow dependency inside Blender's Python)
# ---------------------------------------------------------------------------
def _write_png_rgba(path: Path, width: int, height: int, rgba_bytes: bytes) -> None:
    """Write an 8-bit RGBA PNG (top-to-bottom scanlines) using PNG Sub filter (type 1)."""
    stride = width * 4
    try:
        import numpy as np  # type: ignore

        arr = np.frombuffer(rgba_bytes, dtype=np.uint8).reshape(height, stride)
        filtered = np.empty((height, stride + 1), dtype=np.uint8)
        filtered[:, 0] = 1  # PNG filter type 1 (Sub: horizontal 4-byte pixel delta)
        if stride > 0:
            bpp = min(4, stride)
            filtered[:, 1 : 1 + bpp] = arr[:, :bpp]
            if stride > 4:
                np.subtract(arr[:, 4:], arr[:, :-4], out=filtered[:, 5:])
        raw = filtered.tobytes()
    except Exception:
        rows = [b"\x00" + rgba_bytes[y * stride : (y + 1) * stride] for y in range(height)]
        raw = b"".join(rows)

    def chunk(tag: bytes, data: bytes) -> bytes:
        return struct.pack("!I", len(data)) + tag + data + struct.pack("!I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    ihdr = struct.pack("!IIBBBBB", width, height, 8, 6, 0, 0, 0)
    png = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", zlib.compress(raw, 6)) + chunk(b"IEND", b"")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(png)


def _srgb_to_linear_channel(v: float) -> float:
    if v <= 0.04045:
        return v / 12.92
    return ((v + 0.055) / 1.055) ** 2.4


def _hex_to_rgb_u8(hex_str: str) -> Tuple[int, int, int]:
    h = hex_str.lstrip("#")
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))


def _hex_to_linear_rgba(hex_str: str) -> Tuple[float, float, float, float]:
    r, g, b = _hex_to_rgb_u8(hex_str)
    return (_srgb_to_linear_channel(r / 255.0), _srgb_to_linear_channel(g / 255.0), _srgb_to_linear_channel(b / 255.0), 1.0)


# ---------------------------------------------------------------------------
# Universal Second-Order Spring Lag Solver (Engine-Neutral Motion Math)
# Matches `createSecondOrderValue(f, z, r)` in `ludus_living_character_kit.js`
# ---------------------------------------------------------------------------
class _SecondOrderSpring:
    def __init__(self, freq: float, damping: float, response: float, x0: float = 0.0) -> None:
        f = max(0.2, float(freq))
        z = max(0.05, float(damping))
        r = float(response)
        self.k1 = z / (math.pi * f)
        self.k2 = 1.0 / ((2.0 * math.pi * f) ** 2)
        self.k3 = (r * z) / (2.0 * math.pi * f)
        self.xp = float(x0)
        self.y = float(x0)
        self.yd = 0.0

    def step(self, dt: float, x: float) -> float:
        if dt <= 0.0:
            return self.y
        xd = (x - self.xp) / dt
        self.xp = x
        k2_stable = max(self.k2, dt * dt / 2.0 + dt * self.k1 / 2.0, dt * self.k1)
        self.y += dt * self.yd
        self.yd += dt * (x + self.k3 * xd - self.y - self.k1 * self.yd) / k2_stable
        return self.y


def _read_pose_channel(pose: Dict[str, Any], channel: str, default: float = 0.0) -> float:
    if channel in pose:
        return float(pose[channel])
    if "." in channel:
        piv, field = channel.split(".", 1)
        sub = pose.get(piv)
        if isinstance(sub, dict):
            if field in sub:
                return float(sub[field])
            axis_map = {"loc_x": ("loc", 0), "loc_y": ("loc", 1), "loc_z": ("loc", 2),
                        "rot_x": ("rot_deg", 0), "rot_y": ("rot_deg", 1), "rot_z": ("rot_deg", 2)}
            if field in axis_map:
                arr_key, idx = axis_map[field]
                arr = sub.get(arr_key)
                if isinstance(arr, (list, tuple)) and len(arr) > idx:
                    return float(arr[idx])
    return default


def _solve_secondary_motion_for_clip(
    pivots_spec: List[Dict[str, Any]],
    frames_spec: List[Dict[str, Any]],
    loop_flag: bool,
    clip_secondary_overrides: Optional[Dict[str, Any]] = None,
) -> List[Dict[str, Dict[str, float]]]:
    """
    Compute automatic second-order lagged rotation angles for every pivot that declares
    a `secondary` specification. Returns a per-frame dict: `[{pivot_id: {axis: deg}}]`.
    """
    n_frames = len(frames_spec)
    per_frame_out: List[Dict[str, Dict[str, float]]] = [{} for _ in range(n_frames)]
    if n_frames == 0:
        return per_frame_out

    sec_pivots = [pv for pv in pivots_spec if isinstance(pv.get("secondary"), dict)]
    if not sec_pivots:
        return per_frame_out

    ov = clip_secondary_overrides or {}
    durations = [max(1, int(fr.get("duration_frames", 4))) for fr in frames_spec]
    total_ticks = max(1, sum(durations))

    for pv in sec_pivots:
        pid = str(pv["id"])
        scfg = pv["secondary"]
        piv_ov = ov.get(pid) if isinstance(ov.get(pid), dict) else {}
        driver_ch = str(scfg.get("driver", "torso.rot_y"))
        vel_driver_ch = str(scfg.get("vel_driver", driver_ch))
        pos_gain = float(piv_ov.get("pos_gain", scfg.get("pos_gain", 0.35)))
        vel_gain = float(piv_ov.get("vel_gain", scfg.get("vel_gain", -0.45)))
        bias_deg = float(scfg.get("bias_deg", 0.0)) + float(ov.get("bias_offset_deg", 0.0)) + float(piv_ov.get("bias_offset_deg", 0.0))
        if "bias_deg" in piv_ov:
            bias_deg = float(piv_ov["bias_deg"])
        freq = float(piv_ov.get("freq", scfg.get("freq", 2.4)))
        damping = float(piv_ov.get("damping", scfg.get("damping", 0.45)))
        response = float(piv_ov.get("response", scfg.get("response", 0.25)))
        lag_frames = max(0, int(piv_ov.get("lag_frames", scfg.get("lag_frames", 2))))
        wind_amp = float(scfg.get("wind_amp_deg", 0.0)) * float(ov.get("wind_amp_mult", 1.0))
        if "wind_amp_deg" in piv_ov:
            wind_amp = float(piv_ov["wind_amp_deg"])
        wind_phase = float(scfg.get("wind_phase_rad", 0.0))
        axis = str(scfg.get("axis", "y")).lower()
        clamp_pair = scfg.get("clamp_deg", [-85.0, 85.0])
        lo_deg, hi_deg = float(clamp_pair[0]), float(clamp_pair[1])

        # Build driver value sequence across frames
        pos_vals = [_read_pose_channel(fr.get("pose") or {}, driver_ch, 0.0) for fr in frames_spec]
        vdrv_vals = [_read_pose_channel(fr.get("pose") or {}, vel_driver_ch, 0.0) for fr in frames_spec]

        targets: List[float] = []
        acc_tick = 0
        for i in range(n_frames):
            prev_i = (i - 1) % n_frames if loop_flag else max(0, i - 1)
            dt_f = max(1.0, float(durations[prev_i])) / 60.0
            vel = (vdrv_vals[i] - vdrv_vals[prev_i]) / max(dt_f, 1.0 / 60.0)
            # Clamp extreme finite-difference impulse on frame transitions
            vel_clamped = max(-240.0, min(240.0, vel))
            t_norm = float(acc_tick) / float(total_ticks)
            wind = wind_amp * math.sin(t_norm * math.tau + wind_phase)
            tgt = bias_deg + pos_gain * pos_vals[i] + vel_gain * (vel_clamped * 0.12) + wind
            targets.append(tgt)
            acc_tick += durations[i]

        # Run second-order spring (3 passes on cyclic clips so seam loops cleanly)
        spring = _SecondOrderSpring(freq=freq, damping=damping, response=response, x0=targets[0])
        cycles = 3 if loop_flag else 1
        solved_raw: List[float] = []
        for c in range(cycles):
            cycle_vals: List[float] = []
            for i in range(n_frames):
                sub_ticks = max(1, durations[i])
                val = spring.y
                for _ in range(sub_ticks):
                    val = spring.step(1.0 / 60.0, targets[i])
                cycle_vals.append(val)
            if c == cycles - 1:
                solved_raw = cycle_vals

        # Apply explicit integer frame phase lag (default 2 frames) for unmistakable follow-through
        for i in range(n_frames):
            src_idx = (i - lag_frames) % n_frames if loop_flag else max(0, i - lag_frames)
            ang = max(lo_deg, min(hi_deg, solved_raw[src_idx]))
            per_frame_out[i].setdefault(pid, {})[axis] = ang

    return per_frame_out


# ---------------------------------------------------------------------------
# Frame Post-Processing: Binary Alpha + Interior Part-ID/Depth Crease Lines
#                        + Normal-Inherited 1px Selective Outer Outline
#                        + Crisp Quantized Linear ORM Channel
# ---------------------------------------------------------------------------
def _quantize_orm_channel(val: int, levels: int = 6, is_roughness: bool = False) -> int:
    """Quantize a 0..255 linear ORM byte into crisp pixel-art material clusters."""
    v = max(0, min(255, int(val)))
    if is_roughness and 0 < v <= 30:
        # Preserve glossy dielectric/glass cluster (~0.06) without collapsing to 0.0
        return 16
    lv = max(2, int(levels))
    step = 255.0 / float(lv - 1)
    q = int(round(round(v / step) * step))
    if is_roughness and v > 0 and q < 16:
        return 16
    return max(0, min(255, q))


def _process_cell_passes(
    albedo_raw: bytearray,
    normal_raw: bytearray,
    emission_raw: bytearray,
    part_depth_raw: bytearray,
    w: int,
    h: int,
    outline_floor_rgb: Tuple[int, int, int] = (15, 22, 34),
    interior_crease_darken: float = 0.46,
    depth_crease_threshold: float = 0.032,
    orm_raw: Optional[bytearray] = None,
    orm_levels: int = 6,
) -> Tuple[bytearray, bytearray, bytearray, bytearray]:
    """
    Enforces crisp pixel-art craft on a single rendered cell:
      1. Binarizes alpha (>= 128 -> 255, else 0) so ZERO fuzzy anti-aliased fringes remain.
      2. Lifts any accidental pure #000000 interior pixels to chromatic dark slate.
      3. Synthesizes 1px selective interior crease lines strictly on part-ID or orthographic
         depth discontinuities (skipping emissive pixels so glowing accents remain crisp).
      4. Adds a 4-connected 1px selective outer silhouette outline whose normal & ORM directly
         inherit neighboring interior samples (eliminating grazing rim-light halo noise).
      5. Cleans emission map to pure (0, 0, 0, 0) wherever non-emissive.
      6. Quantizes ORM (R=AO, G=Roughness, B=Metallic/Porosity, A=TintMask) cleanly.
    """
    n_px = w * h
    fg = [False] * n_px
    is_emissive = [False] * n_px
    part_id = [0] * n_px
    depth_val = [1.0] * n_px

    alb = bytearray(n_px * 4)
    nrm = bytearray(n_px * 4)
    emi = bytearray(n_px * 4)
    orm = bytearray(n_px * 4)

    fl_r, fl_g, fl_b = outline_floor_rgb

    for idx in range(n_px):
        p = idx * 4
        if albedo_raw[p + 3] >= 128:
            fg[idx] = True
            ar, ag, ab = albedo_raw[p], albedo_raw[p + 1], albedo_raw[p + 2]
            if ar < fl_r and ag < fl_g and ab < fl_b:
                ar, ag, ab = fl_r, fl_g, fl_b
            alb[p : p + 4] = bytes((ar, ag, ab, 255))
            if normal_raw[p + 3] >= 128:
                nrm[p : p + 4] = bytes((normal_raw[p], normal_raw[p + 1], normal_raw[p + 2], 255))
            else:
                nrm[p : p + 4] = bytes((128, 128, 255, 255))
            tint_a = 255
            if part_depth_raw[p + 3] >= 128:
                part_id[idx] = int(part_depth_raw[p])
                depth_val[idx] = float(part_depth_raw[p + 1]) / 255.0
                tint_a = 255 if part_depth_raw[p + 2] >= 128 else 0
            if orm_raw is not None and orm_raw[p + 3] >= 128:
                or_q = _quantize_orm_channel(orm_raw[p], orm_levels, is_roughness=False)
                og_q = _quantize_orm_channel(orm_raw[p + 1], orm_levels, is_roughness=True)
                ob_q = _quantize_orm_channel(orm_raw[p + 2], orm_levels, is_roughness=False)
                orm[p : p + 4] = bytes((or_q, og_q, ob_q, tint_a))
            else:
                orm[p : p + 4] = bytes((255, _quantize_orm_channel(184, orm_levels, is_roughness=True), 0, tint_a))

        er, eg, eb, ea = emission_raw[p], emission_raw[p + 1], emission_raw[p + 2], emission_raw[p + 3]
        if ea >= 128 and (er > 10 or eg > 10 or eb > 10):
            emi[p : p + 4] = bytes((er, eg, eb, 255))
            is_emissive[idx] = True
        else:
            emi[p : p + 4] = b"\x00\x00\x00\x00"

    # 1px Selective Interior Crease Lines from Part-ID & Depth discontinuities
    crease_mask = [False] * n_px
    for y in range(h):
        row_off = y * w
        for x in range(w):
            idx = row_off + x
            if not fg[idx] or is_emissive[idx]:
                continue
            pid_c = part_id[idx]
            dep_c = depth_val[idx]
            draw_crease = False
            for dx, dy in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                nx, ny = x + dx, y + dy
                if not (0 <= nx < w and 0 <= ny < h):
                    continue
                nidx = ny * w + nx
                if not fg[nidx]:
                    continue
                pid_n = part_id[nidx]
                dep_n = depth_val[nidx]
                if pid_n != pid_c and pid_n > 0 and pid_c > 0 and abs(pid_n - pid_c) >= 4:
                    # Draw strictly 1px crease: on the deeper overlapping pixel, or on right/bottom side when coplanar
                    if dep_c > dep_n + 0.006:
                        draw_crease = True
                        break
                    if abs(dep_c - dep_n) <= 0.006 and (dx > 0 or dy > 0):
                        draw_crease = True
                        break
                elif (dep_c - dep_n) > depth_crease_threshold:
                    draw_crease = True
                    break
            if draw_crease:
                crease_mask[idx] = True

    for idx in range(n_px):
        if crease_mask[idx]:
            p = idx * 4
            cr = max(fl_r, int(round(alb[p] * interior_crease_darken + fl_r * 0.14)))
            cg = max(fl_g, int(round(alb[p + 1] * interior_crease_darken + fl_g * 0.16)))
            cb = max(fl_b, int(round(alb[p + 2] * (interior_crease_darken + 0.05) + fl_b * 0.18)))
            alb[p : p + 4] = bytes((min(255, cr), min(255, cg), min(255, cb), 255))

    # 4-connected 1px selective outer silhouette outline with NORMAL & ORM INHERITANCE (zero rim-noise!)
    for y in range(h):
        for x in range(w):
            idx = y * w + x
            if fg[idx]:
                continue
            sum_r = 0.0
            sum_g = 0.0
            sum_b = 0.0
            ref_nx = 0.0
            ref_ny = 0.0
            ref_nz = 0.0
            sum_or = 0.0
            sum_og = 0.0
            sum_ob = 0.0
            sum_oa = 0.0
            n_count = 0
            for dx, dy in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                nx_i, ny_i = x + dx, y + dy
                if 0 <= nx_i < w and 0 <= ny_i < h and fg[ny_i * w + nx_i]:
                    np_off = (ny_i * w + nx_i) * 4
                    sum_r += float(alb[np_off])
                    sum_g += float(alb[np_off + 1])
                    sum_b += float(alb[np_off + 2])
                    ref_nx += (nrm[np_off] / 255.0) * 2.0 - 1.0
                    ref_ny += (nrm[np_off + 1] / 255.0) * 2.0 - 1.0
                    ref_nz += (nrm[np_off + 2] / 255.0) * 2.0 - 1.0
                    sum_or += float(orm[np_off])
                    sum_og += float(orm[np_off + 1])
                    sum_ob += float(orm[np_off + 2])
                    sum_oa += float(orm[np_off + 3])
                    n_count += 1
            if n_count > 0:
                avg_r = sum_r / n_count
                avg_g = sum_g / n_count
                avg_b = sum_b / n_count
                or_u = max(fl_r, min(255, int(round(avg_r * 0.30 + fl_r * 0.35))))
                og_u = max(fl_g, min(255, int(round(avg_g * 0.32 + fl_g * 0.35))))
                ob_u = max(fl_b, min(255, int(round(avg_b * 0.38 + fl_b * 0.38))))

                # Inherit smooth interior normal directly (keep Z positive facing camera)
                ix = ref_nx / n_count
                iy = ref_ny / n_count
                iz = max(0.35, ref_nz / n_count)
                length = math.sqrt(ix * ix + iy * iy + iz * iz) + 1e-8
                ix /= length
                iy /= length
                iz /= length
                nr = max(0, min(255, int(round((ix * 0.5 + 0.5) * 255.0))))
                ng = max(0, min(255, int(round((iy * 0.5 + 0.5) * 255.0))))
                nb = max(0, min(255, int(round((iz * 0.5 + 0.5) * 255.0))))

                orm_r = _quantize_orm_channel(int(round(sum_or / n_count)), orm_levels, is_roughness=False)
                orm_g = _quantize_orm_channel(int(round(sum_og / n_count)), orm_levels, is_roughness=True)
                orm_b = _quantize_orm_channel(int(round(sum_ob / n_count)), orm_levels, is_roughness=False)
                orm_a = 255 if (sum_oa / n_count) >= 128.0 else 0

                p = idx * 4
                alb[p : p + 4] = bytes((or_u, og_u, ob_u, 255))
                nrm[p : p + 4] = bytes((nr, ng, nb, 255))
                orm[p : p + 4] = bytes((orm_r, orm_g, orm_b, orm_a))

    return alb, nrm, emi, orm


# ---------------------------------------------------------------------------
# Declarative Blender 5.x Scene Builder & Multi-Pass Atlas Renderer
# ---------------------------------------------------------------------------
def _run_blender_render_from_spec(
    spec_path: Path,
    out_dir: Path,
    name_override: str = "",
    cell_w_override: int = 0,
    cell_h_override: int = 0,
    convention: str = "opengl",
    tpm_override: int = 0,
) -> Dict[str, Any]:
    import bpy
    import bmesh

    spec = json.loads(spec_path.read_text(encoding="utf-8"))
    if isinstance(spec, dict) and str(spec.get("mesh_mode") or "") == "gltf_humanoid_v3":
        foundry_dir = str(Path(__file__).resolve().parent)
        if foundry_dir not in sys.path:
            sys.path.insert(0, foundry_dir)
        from gltf_character_foundry import run_blender_gltf_v3_from_spec

        return run_blender_gltf_v3_from_spec(
            spec=spec,
            spec_path=spec_path,
            out_dir=out_dir,
            write_png_rgba_fn=_write_png_rgba,
            name_override=name_override,
            cell_w_override=cell_w_override,
            cell_h_override=cell_h_override,
            convention=convention,
            tpm_override=tpm_override,
        )
    if isinstance(spec, dict) and str(spec.get("mesh_mode") or "") == "skinned_humanoid_v2":
        return _run_blender_skinned_v2_from_spec(
            spec=spec,
            spec_path=spec_path,
            out_dir=out_dir,
            name_override=name_override,
            cell_w_override=cell_w_override,
            cell_h_override=cell_h_override,
            convention=convention,
            tpm_override=tpm_override,
        )
    if not isinstance(spec, dict) or not spec.get("pivots") or not spec.get("parts") or not spec.get("animations"):
        raise ValueError(f"Invalid declarative character spec '{spec_path}': requires pivots, parts, animations.")

    name = name_override.strip() or str(spec.get("name") or spec_path.stem.split(".")[0])
    cell_w = cell_w_override if cell_w_override > 0 else int(spec.get("cell_w") or 96)
    cell_h = cell_h_override if cell_h_override > 0 else int(spec.get("cell_h") or 128)
    texel_density_tpm = tpm_override if tpm_override > 0 else int(spec.get("texel_density_tpm") or 54)
    world_height_m = float(spec.get("world_height_m") or round(cell_h / float(max(16, texel_density_tpm)), 3))
    cam_z_factor = float(spec.get("camera_z_factor") or 0.46)
    outline_floor = _hex_to_rgb_u8(str(spec.get("outline_color") or "#0F1622"))
    crease_darken = float(spec.get("interior_crease_darken") or 0.46)
    depth_thresh = float(spec.get("depth_crease_threshold") or 0.032)
    emit_orm = bool(spec.get("emit_orm", True))
    ao_distance = float(spec.get("ao_distance_m") or 0.18)
    ao_samples = max(4, int(spec.get("ao_samples") or 12))
    orm_levels = max(2, int(spec.get("orm_levels") or 6))

    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene

    # Deterministic noise-free pixel-snapped Cycles CPU renderer
    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    sc.cycles.samples = 1
    sc.cycles.use_adaptive_sampling = False
    sc.cycles.use_denoising = False
    sc.cycles.max_bounces = 0
    sc.cycles.diffuse_bounces = 0
    sc.cycles.glossy_bounces = 0
    sc.cycles.transparent_max_bounces = 2
    sc.cycles.pixel_filter_type = "BOX"
    sc.cycles.filter_width = 0.01
    sc.render.filter_size = 0.01
    sc.render.film_transparent = True
    sc.render.dither_intensity = 0.0
    sc.render.resolution_x = cell_w
    sc.render.resolution_y = cell_h
    sc.render.resolution_percentage = 100
    sc.render.image_settings.file_format = "PNG"
    sc.render.image_settings.color_mode = "RGBA"
    sc.render.image_settings.color_depth = "8"
    sc.render.image_settings.compression = 15

    world = bpy.data.worlds.new("DeclarativePixelWorld")
    sc.world = world

    # Orthographic side-view camera looking along +Y, locked to exact texel density
    cam_data = bpy.data.cameras.new("OrthoPixelCam")
    cam_data.type = "ORTHO"
    cam_data.sensor_fit = "VERTICAL"
    base_span = float(cell_h) / float(max(16, texel_density_tpm))
    cam_data.ortho_scale = base_span * float(spec.get("ortho_pad") or 1.04)
    cam_data.clip_start = 0.1
    cam_data.clip_end = 50.0
    cam_obj = bpy.data.objects.new("OrthoPixelCam", cam_data)
    bpy.context.collection.objects.link(cam_obj)
    cam_obj.location = (0.0, -6.0, cam_data.ortho_scale * cam_z_factor)
    cam_obj.rotation_euler = (math.pi / 2.0, 0.0, 0.0)
    sc.camera = cam_obj

    # ------------------------------------------------------------------
    # Pure Unlit Albedo / Normal / Holdout / Part-ID+Depth Material Factory
    # ------------------------------------------------------------------
    def _ensure_nt(mat):
        if getattr(mat, "node_tree", None) is None and hasattr(mat, "use_nodes"):
            mat.use_nodes = True
        return mat.node_tree

    def make_unlit_material(mat_name: str, mdef: Dict[str, Any]) -> Any:
        mat = bpy.data.materials.new(mat_name)
        nt = _ensure_nt(mat)
        nt.nodes.clear()
        out = nt.nodes.new("ShaderNodeOutputMaterial")
        emi = nt.nodes.new("ShaderNodeEmission")
        emi.inputs["Strength"].default_value = float(mdef.get("strength", 1.0))

        base_col = _hex_to_linear_rgba(str(mdef.get("color") or "#607080"))
        pat = mdef.get("pattern")
        if not isinstance(pat, dict):
            emi.inputs["Color"].default_value = base_col
            nt.links.new(emi.outputs["Emission"], out.inputs["Surface"])
            return mat

        # Pure object-local Generated-coordinate pattern (100% light-independent Unlit Albedo!)
        ptype = str(pat.get("type") or "gradient_z").lower()
        col2 = _hex_to_linear_rgba(str(pat.get("color2") or mdef.get("color") or "#8090A0"))
        col3 = _hex_to_linear_rgba(str(pat.get("color3") or pat.get("color2") or mdef.get("color") or "#8090A0"))
        tc = nt.nodes.new("ShaderNodeTexCoord")
        sep = nt.nodes.new("ShaderNodeSeparateXYZ")
        nt.links.new(tc.outputs["Generated"], sep.inputs["Vector"])

        ramp = nt.nodes.new("ShaderNodeValToRGB")
        ramp.color_ramp.interpolation = "CONSTANT"
        e0 = ramp.color_ramp.elements[0]
        e0.position = 0.0
        e0.color = base_col
        e1 = ramp.color_ramp.elements[1]
        e1.position = float(pat.get("split", 0.52))
        e1.color = col2
        if "color3" in pat:
            e2 = ramp.color_ramp.elements.new(float(pat.get("split2", 0.78)))
            e2.color = col3

        if ptype == "gradient_z":
            nt.links.new(sep.outputs["Z"], ramp.inputs["Fac"])
        elif ptype == "gradient_x":
            nt.links.new(sep.outputs["X"], ramp.inputs["Fac"])
        elif ptype in {"bands_z", "stripes_z", "stripes_x"}:
            axis_out = sep.outputs["X"] if ptype == "stripes_x" else sep.outputs["Z"]
            mul = nt.nodes.new("ShaderNodeMath")
            mul.operation = "MULTIPLY"
            mul.inputs[1].default_value = float(pat.get("scale", 5.0))
            frac = nt.nodes.new("ShaderNodeMath")
            frac.operation = "FRACT"
            nt.links.new(axis_out, mul.inputs[0])
            nt.links.new(mul.outputs["Value"], frac.inputs[0])
            nt.links.new(frac.outputs["Value"], ramp.inputs["Fac"])
        elif ptype == "weave":
            # Crisp 2-tone stepped object-space paneling using X + Z mod
            mx = nt.nodes.new("ShaderNodeMath")
            mx.operation = "MULTIPLY"
            mx.inputs[1].default_value = float(pat.get("scale", 4.0))
            mz = nt.nodes.new("ShaderNodeMath")
            mz.operation = "MULTIPLY"
            mz.inputs[1].default_value = float(pat.get("scale", 4.0))
            fx = nt.nodes.new("ShaderNodeMath")
            fx.operation = "FLOOR"
            fz = nt.nodes.new("ShaderNodeMath")
            fz.operation = "FLOOR"
            add = nt.nodes.new("ShaderNodeMath")
            add.operation = "ADD"
            mod = nt.nodes.new("ShaderNodeMath")
            mod.operation = "MODULO"
            mod.inputs[1].default_value = 2.0
            nt.links.new(sep.outputs["X"], mx.inputs[0])
            nt.links.new(sep.outputs["Z"], mz.inputs[0])
            nt.links.new(mx.outputs["Value"], fx.inputs[0])
            nt.links.new(mz.outputs["Value"], fz.inputs[0])
            nt.links.new(fx.outputs["Value"], add.inputs[0])
            nt.links.new(fz.outputs["Value"], add.inputs[1])
            nt.links.new(add.outputs["Value"], mod.inputs[0])
            nt.links.new(mod.outputs["Value"], ramp.inputs["Fac"])
        else:
            nt.links.new(sep.outputs["Z"], ramp.inputs["Fac"])

        nt.links.new(ramp.outputs["Color"], emi.inputs["Color"])
        nt.links.new(emi.outputs["Emission"], out.inputs["Surface"])
        return mat

    def make_holdout_material() -> Any:
        mat = bpy.data.materials.new("Mat_Holdout")
        nt = _ensure_nt(mat)
        nt.nodes.clear()
        out = nt.nodes.new("ShaderNodeOutputMaterial")
        hold = nt.nodes.new("ShaderNodeHoldout")
        nt.links.new(hold.outputs["Holdout"], out.inputs["Surface"])
        return mat

    def make_normal_material(conv: str) -> Any:
        mat = bpy.data.materials.new("Mat_NormalOverride")
        nt = _ensure_nt(mat)
        nt.nodes.clear()
        out = nt.nodes.new("ShaderNodeOutputMaterial")
        emi = nt.nodes.new("ShaderNodeEmission")
        geo = nt.nodes.new("ShaderNodeNewGeometry")
        vt = nt.nodes.new("ShaderNodeVectorTransform")
        vt.vector_type = "NORMAL"
        vt.convert_from = "WORLD"
        vt.convert_to = "CAMERA"
        vm = nt.nodes.new("ShaderNodeVectorMath")
        vm.operation = "MULTIPLY_ADD"
        y_mul = 0.5 if conv == "opengl" else -0.5
        vm.inputs[1].default_value = (0.5, y_mul, -0.5)
        vm.inputs[2].default_value = (0.5, 0.5, 0.5)
        nt.links.new(geo.outputs["Normal"], vt.inputs["Vector"])
        nt.links.new(vt.outputs["Vector"], vm.inputs[0])
        nt.links.new(vm.outputs["Vector"], emi.inputs["Color"])
        nt.links.new(emi.outputs["Emission"], out.inputs["Surface"])
        return mat

    def make_orm_material(mat_name: str, mdef: Dict[str, Any]) -> Any:
        mat = bpy.data.materials.new(mat_name)
        nt = _ensure_nt(mat)
        nt.nodes.clear()
        out = nt.nodes.new("ShaderNodeOutputMaterial")
        emi = nt.nodes.new("ShaderNodeEmission")
        emi.inputs["Strength"].default_value = 1.0
        comb = nt.nodes.new("ShaderNodeCombineColor")
        rough = max(0.0, min(1.0, float(mdef.get("roughness", 0.72))))
        porosity_or_metal = max(
            0.0,
            min(1.0, float(mdef.get("porosity") if mdef.get("porosity") is not None else mdef.get("metallic", 0.0))),
        )
        comb.inputs["Green"].default_value = rough
        comb.inputs["Blue"].default_value = porosity_or_metal
        try:
            ao = nt.nodes.new("ShaderNodeAmbientOcclusion")
            ao.samples = ao_samples
            ao.only_local = False
            ao.inputs["Distance"].default_value = ao_distance
            nt.links.new(ao.outputs["AO"], comb.inputs["Red"])
        except Exception:
            comb.inputs["Red"].default_value = 1.0
        nt.links.new(comb.outputs["Color"], emi.inputs["Color"])
        nt.links.new(emi.outputs["Emission"], out.inputs["Surface"])
        return mat

    part_depth_cache: Dict[Tuple[int, int], Any] = {}

    def get_part_depth_material(pid: int, tint_mask: float = 1.0) -> Any:
        # Encode Part-ID with 8-step spacing (8, 16, ..., 248) so 8-bit quantization is 100% noise-immune
        # Encode binarized tint_mask (0 or 1) in Blue channel for zero-extra-pass ORM alpha transfer
        encoded = max(8, min(248, int(pid) * 8))
        tint_bit = 1 if float(tint_mask) >= 0.5 else 0
        key = (encoded, tint_bit)
        if key in part_depth_cache:
            return part_depth_cache[key]
        mat = bpy.data.materials.new(f"Mat_PartDepth_{encoded}_{tint_bit}")
        nt = _ensure_nt(mat)
        nt.nodes.clear()
        out = nt.nodes.new("ShaderNodeOutputMaterial")
        emi = nt.nodes.new("ShaderNodeEmission")
        geo = nt.nodes.new("ShaderNodeNewGeometry")
        sep = nt.nodes.new("ShaderNodeSeparateXYZ")
        mr = nt.nodes.new("ShaderNodeMapRange")
        mr.clamp = True
        mr.inputs["From Min"].default_value = -1.2
        mr.inputs["From Max"].default_value = 1.2
        mr.inputs["To Min"].default_value = 0.0
        mr.inputs["To Max"].default_value = 1.0
        comb = nt.nodes.new("ShaderNodeCombineColor")
        comb.inputs["Red"].default_value = float(encoded) / 255.0
        comb.inputs["Blue"].default_value = float(tint_bit)
        nt.links.new(geo.outputs["Position"], sep.inputs["Vector"])
        nt.links.new(sep.outputs["Y"], mr.inputs["Value"])
        nt.links.new(mr.outputs["Result"], comb.inputs["Green"])
        nt.links.new(comb.outputs["Color"], emi.inputs["Color"])
        nt.links.new(emi.outputs["Emission"], out.inputs["Surface"])
        part_depth_cache[key] = mat
        return mat

    m_holdout = make_holdout_material()
    m_normal = make_normal_material(convention)

    materials_map: Dict[str, Any] = {}
    orm_materials_map: Dict[str, Any] = {}
    material_tint_masks: Dict[str, float] = {}
    for mid, mdef in (spec.get("materials") or {}).items():
        if isinstance(mdef, str):
            mdef = {"color": mdef}
        materials_map[mid] = make_unlit_material(f"Mat_{mid}", mdef)
        orm_materials_map[mid] = make_orm_material(f"Mat_ORM_{mid}", mdef)
        material_tint_masks[mid] = float(mdef.get("tint_mask", 1.0))

    # ------------------------------------------------------------------
    # Build Articulated Pivot Tree from Spec
    # ------------------------------------------------------------------
    pivots_spec: List[Dict[str, Any]] = list(spec["pivots"])
    pivots_map: Dict[str, Any] = {}
    pivot_defaults: Dict[str, Tuple[List[float], List[float]]] = {}

    for pv in pivots_spec:
        pid = str(pv["id"])
        empty = bpy.data.objects.new(f"Pivot_{pid}", None)
        empty.empty_display_size = 0.08
        bpy.context.collection.objects.link(empty)
        parent_id = pv.get("parent")
        if parent_id and parent_id in pivots_map:
            empty.parent = pivots_map[parent_id]
        loc = [float(v) for v in (pv.get("loc") or [0.0, 0.0, 0.0])]
        rot_deg = [float(v) for v in (pv.get("default_rot_deg") or [0.0, 0.0, 0.0])]
        empty.location = tuple(loc)
        empty.rotation_euler = tuple(math.radians(a) for a in rot_deg)
        pivots_map[pid] = empty
        pivot_defaults[pid] = (loc, rot_deg)

    # ------------------------------------------------------------------
    # Build Procedural BMesh Parts from Spec (Universal Primitives)
    # ------------------------------------------------------------------
    mesh_records: List[Dict[str, Any]] = []

    def _build_primitive_mesh(part: Dict[str, Any]) -> Any:
        shape = str(part.get("shape") or "box").lower()
        me = bpy.data.meshes.new(f"{part['id']}_Mesh")
        bm = bmesh.new()

        if shape == "box":
            bmesh.ops.create_cube(bm, size=1.0)
            taper_top = float(part.get("taper_top", 1.0))
            taper_x = float(part.get("taper_x", taper_top))
            taper_y = float(part.get("taper_y", taper_top))
            if abs(taper_x - 1.0) > 1e-4 or abs(taper_y - 1.0) > 1e-4:
                for v in bm.verts:
                    if v.co.z > 0.0:
                        v.co.x *= taper_x
                        v.co.y *= taper_y
            taper_bot_x = float(part.get("taper_bot_x", 1.0))
            if abs(taper_bot_x - 1.0) > 1e-4:
                for v in bm.verts:
                    if v.co.z < 0.0:
                        v.co.x *= taper_bot_x
            bevel = float(part.get("bevel", 0.14))
            if bevel > 0.0:
                bmesh.ops.bevel(
                    bm,
                    geom=bm.edges[:] + bm.verts[:],
                    offset=bevel,
                    segments=2,
                    affect="EDGES",
                    clamp_overlap=True,
                )
        elif shape == "wedge":
            bmesh.ops.create_cube(bm, size=1.0)
            shear_x = float(part.get("shear_x", 0.25))
            taper_top = float(part.get("taper_top", 0.55))
            for v in bm.verts:
                if v.co.z > 0.0:
                    v.co.x = v.co.x * taper_top + shear_x
            bevel = float(part.get("bevel", 0.08))
            if bevel > 0.0:
                bmesh.ops.bevel(bm, geom=bm.edges[:], offset=bevel, segments=2, affect="EDGES", clamp_overlap=True)
        elif shape == "capsule":
            radius = float(part.get("radius", 0.05))
            length = float(part.get("length", 0.30))
            taper_bot = float(part.get("taper_bot", 0.85))
            bmesh.ops.create_cone(
                bm,
                cap_ends=True,
                cap_tris=False,
                segments=14,
                radius1=radius * taper_bot,
                radius2=radius,
                depth=length,
            )
            bmesh.ops.bevel(
                bm,
                geom=bm.edges[:],
                offset=radius * 0.22,
                segments=2,
                affect="EDGES",
                clamp_overlap=True,
            )
        elif shape == "sphere":
            bmesh.ops.create_uvsphere(bm, u_segments=16, v_segments=12, radius=0.5)
        elif shape == "ring":
            # Low-poly circular band (collar/buckles/joints)
            r_out = float(part.get("radius", 0.12))
            depth = float(part.get("length", 0.06))
            bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=14, radius1=r_out, radius2=r_out, depth=depth)
            bmesh.ops.bevel(bm, geom=bm.edges[:], offset=min(r_out, depth) * 0.2, segments=2, affect="EDGES", clamp_overlap=True)
        else:
            bmesh.ops.create_cube(bm, size=1.0)

        for f in bm.faces:
            f.smooth = True
        bm.to_mesh(me)
        bm.free()
        return me

    for part in spec["parts"]:
        pid = str(part["id"])
        parent_id = str(part.get("parent") or pivots_spec[0]["id"])
        me = _build_primitive_mesh(part)
        obj = bpy.data.objects.new(pid, me)
        bpy.context.collection.objects.link(obj)
        obj.parent = pivots_map[parent_id]
        base_loc = tuple(float(v) for v in (part.get("loc") or [0.0, 0.0, 0.0]))
        base_scale = tuple(float(v) for v in (part.get("scale") or [1.0, 1.0, 1.0]))
        base_rot = tuple(math.radians(float(a)) for a in (part.get("rot_deg") or [0.0, 0.0, 0.0]))
        obj.location = base_loc
        obj.scale = base_scale
        obj.rotation_euler = base_rot

        mat_key = str(part["material"])
        alb_mat = materials_map[mat_key]
        orm_mat = orm_materials_map[mat_key]
        emi_key = part.get("emission")
        emi_mat = materials_map.get(str(emi_key)) if emi_key else None
        p_index = int(part.get("part_id") or 1)
        pd_mat = get_part_depth_material(p_index, material_tint_masks.get(mat_key, 1.0))

        obj.data.materials.append(alb_mat)
        mesh_records.append({
            "obj": obj,
            "part_index": p_index,
            "mat_key": mat_key,
            "emi_key": str(emi_key) if emi_key else None,
            "base_loc": base_loc,
            "base_scale": base_scale,
            "base_alb": alb_mat,
            "base_orm": orm_mat,
            "base_emi": emi_mat,
            "base_pd": pd_mat,
            "cur_alb": alb_mat,
            "cur_orm": orm_mat,
            "cur_emi": emi_mat,
            "cur_pd": pd_mat,
            "visible_when": part.get("visible_when"),
            "hidden_when": part.get("hidden_when"),
            "overrides": part.get("material_overrides") or {},
        })

    def _cond_matches(cond: Any, flags: Dict[str, Any]) -> bool:
        if isinstance(cond, str):
            return bool(flags.get(cond, False))
        if isinstance(cond, (list, tuple)):
            return any(bool(flags.get(str(c), False)) for c in cond)
        return False

    def apply_frame_pose(
        pose: Dict[str, Any],
        flags: Dict[str, Any],
        sec_angles: Dict[str, Dict[str, float]],
        mat_remaps: Optional[Dict[str, str]] = None,
        emi_remaps: Optional[Dict[str, Optional[str]]] = None,
    ) -> None:
        for pid, empty in pivots_map.items():
            def_loc, def_rot = pivot_defaults[pid]
            lx = _read_pose_channel(pose, f"{pid}.loc_x", def_loc[0])
            ly = _read_pose_channel(pose, f"{pid}.loc_y", def_loc[1])
            lz = _read_pose_channel(pose, f"{pid}.loc_z", def_loc[2])
            rx = _read_pose_channel(pose, f"{pid}.rot_x", def_rot[0])
            ry = _read_pose_channel(pose, f"{pid}.rot_y", def_rot[1])
            rz = _read_pose_channel(pose, f"{pid}.rot_z", def_rot[2])

            if pid in sec_angles:
                sa = sec_angles[pid]
                if "x" in sa and f"{pid}.rot_x" not in pose:
                    rx = sa["x"]
                if "y" in sa and f"{pid}.rot_y" not in pose:
                    ry = sa["y"]
                if "z" in sa and f"{pid}.rot_z" not in pose:
                    rz = sa["z"]

            empty.location = (lx, ly, lz)
            empty.rotation_euler = (math.radians(rx), math.radians(ry), math.radians(rz))

        m_remap = mat_remaps or {}
        e_remap = emi_remaps or {}
        for rec in mesh_records:
            obj = rec["obj"]
            vis = True
            if rec["visible_when"] is not None:
                vis = _cond_matches(rec["visible_when"], flags)
            if vis and rec["hidden_when"] is not None:
                if _cond_matches(rec["hidden_when"], flags):
                    vis = False

            eff_mat_key = m_remap.get(rec["mat_key"], rec["mat_key"])
            if eff_mat_key in materials_map and eff_mat_key != rec["mat_key"]:
                cur_alb = materials_map[eff_mat_key]
                cur_orm = orm_materials_map[eff_mat_key]
                cur_pd = get_part_depth_material(rec["part_index"], material_tint_masks.get(eff_mat_key, 1.0))
            else:
                cur_alb = rec["base_alb"]
                cur_orm = rec["base_orm"]
                cur_pd = rec["base_pd"]

            if rec["mat_key"] in e_remap:
                mapped_emi = e_remap[rec["mat_key"]]
                cur_emi = materials_map.get(str(mapped_emi)) if mapped_emi else None
            else:
                cur_emi = rec["base_emi"]
            cur_scale = rec["base_scale"]
            cur_loc = rec["base_loc"]

            for flg_name, ov in rec["overrides"].items():
                if bool(flags.get(flg_name, False)) and isinstance(ov, dict):
                    if "material" in ov and ov["material"] in materials_map:
                        ov_m = ov["material"]
                        cur_alb = materials_map[ov_m]
                        cur_orm = orm_materials_map[ov_m]
                        cur_pd = get_part_depth_material(rec["part_index"], material_tint_masks.get(ov_m, 1.0))
                    if "emission" in ov:
                        cur_emi = materials_map.get(ov["emission"]) if ov["emission"] else None
                    if "scale" in ov:
                        cur_scale = tuple(float(v) for v in ov["scale"])
                    if "loc" in ov:
                        cur_loc = tuple(float(v) for v in ov["loc"])

            rec["cur_alb"] = cur_alb
            rec["cur_orm"] = cur_orm
            rec["cur_emi"] = cur_emi
            rec["cur_pd"] = cur_pd
            obj.location = cur_loc
            obj.scale = cur_scale if vis else (0.0, 0.0, 0.0)

    # Normalize animations list & pre-solve universal secondary motion once for all outfits
    raw_anims = spec["animations"]
    anim_list: List[Dict[str, Any]] = []
    if isinstance(raw_anims, dict):
        for aname, adef in raw_anims.items():
            entry = dict(adef)
            entry.setdefault("name", aname)
            anim_list.append(entry)
    elif isinstance(raw_anims, list):
        anim_list = [dict(a) for a in raw_anims]

    max_atlas_dim = max(512, int(spec.get("max_atlas_dim") or 4096))
    max_frames_per_anim = max((len(a.get("frames") or []) for a in anim_list), default=1)
    n_anims = len(anim_list)
    if n_anims * cell_h > max_atlas_dim:
        max_rows_per_bank = max(1, max_atlas_dim // cell_h)
        num_banks = math.ceil(n_anims / max_rows_per_bank)
        rows_per_bank = math.ceil(n_anims / num_banks)
        cols = num_banks * max_frames_per_anim
        rows = rows_per_bank
    else:
        num_banks = 1
        rows_per_bank = max(1, n_anims)
        cols = max_frames_per_anim
        rows = n_anims
    atlas_w = cols * cell_w
    atlas_h = rows * cell_h

    pre_solved_sec: List[List[Dict[str, Dict[str, float]]]] = []
    for anim_def in anim_list:
        pre_solved_sec.append(
            _solve_secondary_motion_for_clip(
                pivots_spec,
                list(anim_def.get("frames") or []),
                loop_flag=bool(anim_def.get("loop", False)),
                clip_secondary_overrides=anim_def.get("secondary_overrides"),
            )
        )

    # Normalize optional declarative multi-outfit catalog (`outfits` + `default_outfit`)
    raw_outfits = spec.get("outfits")
    outfits_list: List[Dict[str, Any]] = []
    if isinstance(raw_outfits, dict) and len(raw_outfits) > 0:
        for oid, odef in raw_outfits.items():
            entry = dict(odef or {})
            entry["id"] = str(entry.get("id") or oid)
            outfits_list.append(entry)
    elif isinstance(raw_outfits, list) and len(raw_outfits) > 0:
        for idx, odef in enumerate(raw_outfits):
            entry = dict(odef or {})
            entry["id"] = str(entry.get("id") or f"outfit_{idx}")
            outfits_list.append(entry)

    is_multi_outfit = len(outfits_list) > 0
    if not is_multi_outfit:
        outfits_list = [
            {
                "id": "default",
                "is_default": True,
                "label": {},
                "flags": {},
                "material_remaps": {},
                "emission_remaps": {},
            }
        ]
        default_outfit_id = "default"
    else:
        default_outfit_id = str(spec.get("default_outfit") or outfits_list[0]["id"])
        if not any(o["id"] == default_outfit_id for o in outfits_list):
            default_outfit_id = outfits_list[0]["id"]
        # Ensure default outfit is placed first so primary `<name>_atlas.json` is written consistently
        outfits_list.sort(key=lambda o: (0 if o["id"] == default_outfit_id else 1))
        for o in outfits_list:
            o["is_default"] = o["id"] == default_outfit_id

    def render_pass_bytes(tmp_png: Path, view_transform: str) -> bytearray:
        sc.view_settings.view_transform = view_transform
        sc.render.filepath = str(tmp_png)
        bpy.ops.render.render(write_still=True)
        img = bpy.data.images.load(str(tmp_png), check_existing=False)
        img.colorspace_settings.name = "Non-Color"
        px = img.pixels[:]
        bpy.data.images.remove(img)
        out = bytearray(cell_w * cell_h * 4)
        for y in range(cell_h):
            src_y = cell_h - 1 - y
            src_row = src_y * cell_w * 4
            dst_row = y * cell_w * 4
            for x in range(cell_w * 4):
                v = px[src_row + x]
                out[dst_row + x] = 0 if v <= 0.0 else (255 if v >= 1.0 else int(round(v * 255.0)))
        return out

    def set_pass_materials(pass_mode: str) -> None:
        for rec in mesh_records:
            obj = rec["obj"]
            if pass_mode == "albedo":
                obj.data.materials[0] = rec["cur_alb"]
            elif pass_mode == "normal":
                obj.data.materials[0] = m_normal
            elif pass_mode == "emission":
                obj.data.materials[0] = rec["cur_emi"] if rec["cur_emi"] is not None else m_holdout
            elif pass_mode == "part_depth":
                obj.data.materials[0] = rec["cur_pd"]
            elif pass_mode == "orm":
                obj.data.materials[0] = rec["cur_orm"]

    def blit_cell(dst_atlas: bytearray, cell_bytes: bytearray, col: int, row: int) -> None:
        ox = col * cell_w
        oy = row * cell_h
        row_len = cell_w * 4
        for y in range(cell_h):
            dst_off = ((oy + y) * atlas_w + ox) * 4
            src_off = y * row_len
            dst_atlas[dst_off : dst_off + row_len] = cell_bytes[src_off : src_off + row_len]

    # Pre-compute outfits manifest table so every written atlas JSON exposes the full catalog
    outfits_catalog: List[Dict[str, Any]] = []
    if is_multi_outfit:
        for odef in outfits_list:
            oid = str(odef["id"])
            stem = name if odef["is_default"] else f"{name}__{oid}"
            f_meta: Dict[str, str] = {
                "albedo": f"{stem}_albedo.png",
                "normal": f"{stem}_normal.png",
                "emission": f"{stem}_emission.png",
            }
            if emit_orm:
                f_meta["orm"] = f"{stem}_orm.png"
            outfits_catalog.append({
                "id": oid,
                "label": dict(odef.get("label") or {}),
                "is_default": bool(odef["is_default"]),
                "atlas_json": f"{stem}_atlas.json",
                "files": f_meta,
            })

    out_dir.mkdir(parents=True, exist_ok=True)
    baked_outfits_summary: List[Dict[str, Any]] = []
    primary_summary: Optional[Dict[str, Any]] = None

    with tempfile.TemporaryDirectory(prefix="ludus_blender_sprite_") as tmp_dir:
        tmp_png = Path(tmp_dir) / "frame.png"
        for odef in outfits_list:
            oid = str(odef["id"])
            is_def = bool(odef["is_default"])
            stem = name if is_def else f"{name}__{oid}"
            outfit_flags = dict(odef.get("flags") or {})
            mat_remaps = dict(odef.get("material_remaps") or {})
            emi_remaps = dict(odef.get("emission_remaps") or {})

            atlas_albedo = bytearray(atlas_w * atlas_h * 4)
            atlas_normal = bytearray(atlas_w * atlas_h * 4)
            atlas_emission = bytearray(atlas_w * atlas_h * 4)
            atlas_orm = bytearray(atlas_w * atlas_h * 4)
            animations_meta: Dict[str, Any] = {}

            for anim_idx, anim_def in enumerate(anim_list):
                bank_idx = anim_idx // rows_per_bank
                bank_row_idx = anim_idx % rows_per_bank
                start_col = bank_idx * max_frames_per_anim
                anim_name = str(anim_def["name"])
                fps = int(anim_def.get("fps") or 12)
                loop_flag = bool(anim_def.get("loop", False))
                frames_spec = list(anim_def.get("frames") or [])
                sec_per_frame = pre_solved_sec[anim_idx]

                frame_entries: List[Dict[str, Any]] = []
                for col_idx, fr in enumerate(frames_spec):
                    pose_dict = fr.get("pose") or {}
                    merged_flags = dict(outfit_flags)
                    merged_flags.update(fr.get("flags") or {})
                    apply_frame_pose(
                        pose_dict,
                        merged_flags,
                        sec_per_frame[col_idx],
                        mat_remaps=mat_remaps,
                        emi_remaps=emi_remaps,
                    )
                    bpy.context.view_layer.update()

                    set_pass_materials("albedo")
                    alb_raw = render_pass_bytes(tmp_png, "Standard")

                    set_pass_materials("normal")
                    nrm_raw = render_pass_bytes(tmp_png, "Raw")

                    set_pass_materials("emission")
                    emi_raw = render_pass_bytes(tmp_png, "Standard")

                    set_pass_materials("part_depth")
                    pd_raw = render_pass_bytes(tmp_png, "Raw")

                    orm_raw: Optional[bytearray] = None
                    if emit_orm:
                        set_pass_materials("orm")
                        orm_raw = render_pass_bytes(tmp_png, "Raw")

                    cell_alb, cell_nrm, cell_emi, cell_orm = _process_cell_passes(
                        alb_raw,
                        nrm_raw,
                        emi_raw,
                        pd_raw,
                        cell_w,
                        cell_h,
                        outline_floor_rgb=outline_floor,
                        interior_crease_darken=crease_darken,
                        depth_crease_threshold=depth_thresh,
                        orm_raw=orm_raw,
                        orm_levels=orm_levels,
                    )
                    blit_cell(atlas_albedo, cell_alb, start_col + col_idx, bank_row_idx)
                    blit_cell(atlas_normal, cell_nrm, start_col + col_idx, bank_row_idx)
                    blit_cell(atlas_emission, cell_emi, start_col + col_idx, bank_row_idx)
                    if emit_orm:
                        blit_cell(atlas_orm, cell_orm, start_col + col_idx, bank_row_idx)

                    f_entry: Dict[str, Any] = {
                        "index": col_idx,
                        "rect": [(start_col + col_idx) * cell_w, bank_row_idx * cell_h, cell_w, cell_h],
                        "duration_frames": int(fr.get("duration_frames") or 4),
                        "phase": str(fr.get("phase") or f"{anim_name}_{col_idx}"),
                    }
                    if fr.get("hold") is not None:
                        f_entry["hold"] = bool(fr["hold"])
                    frame_entries.append(f_entry)

                anim_entry: Dict[str, Any] = {
                    "row": bank_row_idx,
                    "start_col": start_col,
                    "fps": fps,
                    "loop": loop_flag,
                    "frame_count": len(frame_entries),
                    "frames": frame_entries,
                }
                if anim_def.get("role"):
                    anim_entry["role"] = str(anim_def["role"])
                animations_meta[anim_name] = anim_entry

            albedo_path = out_dir / f"{stem}_albedo.png"
            normal_path = out_dir / f"{stem}_normal.png"
            emission_path = out_dir / f"{stem}_emission.png"
            orm_path = out_dir / f"{stem}_orm.png"
            atlas_json_path = out_dir / f"{stem}_atlas.json"

            _write_png_rgba(albedo_path, atlas_w, atlas_h, bytes(atlas_albedo))
            _write_png_rgba(normal_path, atlas_w, atlas_h, bytes(atlas_normal))
            _write_png_rgba(emission_path, atlas_w, atlas_h, bytes(atlas_emission))
            if emit_orm:
                _write_png_rgba(orm_path, atlas_w, atlas_h, bytes(atlas_orm))

            files_meta: Dict[str, str] = {
                "albedo": albedo_path.name,
                "normal": normal_path.name,
                "emission": emission_path.name,
            }
            if emit_orm:
                files_meta["orm"] = orm_path.name

            manifest: Dict[str, Any] = {
                "schema": "ludus.actor_atlas.v2",
                "name": name,
                "spec_source": spec_path.name,
                "albedo_mode": "unlit_interior_creased_v76",
                "normal_convention": convention,
                "texel_density_tpm": texel_density_tpm,
                "world_height_m": world_height_m,
                "cell_w": cell_w,
                "cell_h": cell_h,
                "cols": cols,
                "rows": rows,
                "atlas_w": atlas_w,
                "atlas_h": atlas_h,
                "files": files_meta,
                "animations": animations_meta,
            }
            if is_multi_outfit:
                manifest["outfit_id"] = oid
                manifest["default_outfit"] = default_outfit_id
                manifest["outfits"] = outfits_catalog
            atlas_json_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

            entry_sum: Dict[str, Any] = {
                "ok": True,
                "name": name,
                "outfit_id": oid,
                "spec": str(spec_path),
                "albedo": str(albedo_path),
                "normal": str(normal_path),
                "emission": str(emission_path),
                "atlas_json": str(atlas_json_path),
                "cell_w": cell_w,
                "cell_h": cell_h,
                "cols": cols,
                "rows": rows,
                "atlas_w": atlas_w,
                "atlas_h": atlas_h,
                "normal_convention": convention,
                "total_frames": sum(len(v["frames"]) for v in animations_meta.values()),
            }
            if emit_orm:
                entry_sum["orm"] = str(orm_path)
            baked_outfits_summary.append(entry_sum)
            if is_def:
                primary_summary = dict(entry_sum)

    assert primary_summary is not None
    if is_multi_outfit:
        primary_summary["default_outfit"] = default_outfit_id
        primary_summary["outfits"] = baked_outfits_summary
    return primary_summary


# ---------------------------------------------------------------------------
# LUDUS-HARNESS v8.1 — Continuous Skinned Humanoid + Contact IK + 4x Quantizer
# ---------------------------------------------------------------------------
def _run_blender_skinned_v2_from_spec(
    spec: Dict[str, Any],
    spec_path: Path,
    out_dir: Path,
    name_override: str = "",
    cell_w_override: int = 0,
    cell_h_override: int = 0,
    convention: str = "opengl",
    tpm_override: int = 0,
) -> Dict[str, Any]:
    import time
    import bpy
    import numpy as np

    foundry_dir = str(Path(__file__).resolve().parent)
    if foundry_dir not in sys.path:
        sys.path.insert(0, foundry_dir)

    from rig.humanoid_rig_builder import (
        build_armature_from_spec,
        compute_focal_bbox_px,
        compute_foot_baseline_px,
        project_world_to_cell_px,
    )
    from rig.contact_ik_solver import (
        apply_frame_contact_ik,
        compute_clip_stance_targets,
    )
    from mesh.continuous_body_mesher import (
        build_attachment_meshes,
        build_continuous_body_mesh,
    )
    from mesh.garment_layers import build_garment_layers
    from pixel.cluster_quantizer import quantize_4x_cell_to_1x

    t_start = time.monotonic()

    name = name_override.strip() or str(spec.get("name") or spec_path.stem.split(".")[0])
    cell_w = cell_w_override if cell_w_override > 0 else int(spec.get("cell_w") or 96)
    cell_h = cell_h_override if cell_h_override > 0 else int(spec.get("cell_h") or 128)
    ssaa = max(1, int(spec.get("ssaa") or 4))
    render_w = cell_w * ssaa
    render_h = cell_h * ssaa
    texel_density_tpm = tpm_override if tpm_override > 0 else int(spec.get("texel_density_tpm") or 48)
    world_height_m = float(spec.get("world_height_m") or round(cell_h / float(max(16, texel_density_tpm)), 4))
    cam_z_factor = float(spec.get("camera_z_factor") if spec.get("camera_z_factor") is not None else 0.4609375)
    ortho_pad = float(spec.get("ortho_pad") if spec.get("ortho_pad") is not None else 1.0)
    depth_thresh = float(spec.get("depth_crease_threshold") or 0.045)
    emit_orm = bool(spec.get("emit_orm", True))
    ao_distance = float(spec.get("ao_distance_m") or 0.22)
    ao_node_samples = max(2, int(spec.get("ao_samples") or 4))
    ao_render_samples = max(1, int(spec.get("ao_render_samples") or 4))
    orm_levels = max(2, int(spec.get("orm_levels") or 6))
    focal_archetype = str(spec.get("focal_archetype") or "humanoid_face")
    focal_pad_m = float(spec.get("focal_pad_m") or 0.13)

    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene

    # High-speed persistent-data Cycles CPU renderer at 4x SSAA
    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    sc.cycles.samples = 1
    sc.cycles.use_adaptive_sampling = False
    sc.cycles.use_denoising = False
    sc.cycles.max_bounces = 0
    sc.cycles.diffuse_bounces = 0
    sc.cycles.glossy_bounces = 0
    sc.cycles.transparent_max_bounces = 2
    sc.cycles.pixel_filter_type = "BOX"
    sc.cycles.filter_width = 0.01
    sc.render.filter_size = 0.01
    sc.render.film_transparent = True
    sc.render.dither_intensity = 0.0
    sc.render.use_persistent_data = True
    sc.render.resolution_x = render_w
    sc.render.resolution_y = render_h
    sc.render.resolution_percentage = 100
    sc.render.image_settings.file_format = "PNG"
    sc.render.image_settings.color_mode = "RGBA"
    sc.render.image_settings.color_depth = "8"
    sc.render.image_settings.compression = 0  # Fast uncompressed temp PNG I/O

    world = bpy.data.worlds.new("SkinnedV2PixelWorld")
    sc.world = world

    cam_data = bpy.data.cameras.new("OrthoPixelCam")
    cam_data.type = "ORTHO"
    cam_data.sensor_fit = "VERTICAL"
    base_span = float(cell_h) / float(max(16, texel_density_tpm))
    cam_data.ortho_scale = base_span * ortho_pad
    cam_data.clip_start = 0.1
    cam_data.clip_end = 50.0
    cam_obj = bpy.data.objects.new("OrthoPixelCam", cam_data)
    bpy.context.collection.objects.link(cam_obj)
    cam_obj.location = (0.0, -6.0, cam_data.ortho_scale * cam_z_factor)
    cam_obj.rotation_euler = (math.pi / 2.0, 0.0, 0.0)
    sc.camera = cam_obj

    foot_baseline_px = compute_foot_baseline_px(cam_obj, cell_w, cell_h)

    # ------------------------------------------------------------------
    # Build Armature + Continuous Body + Attachments + Garment Shells
    # ------------------------------------------------------------------
    rig = build_armature_from_spec(spec)
    mesh_records: List[Dict[str, Any]] = []
    body_rec = build_continuous_body_mesh(spec, rig)
    if body_rec is not None:
        mesh_records.append(body_rec)
    mesh_records.extend(build_attachment_meshes(spec, rig))
    mesh_records.extend(build_garment_layers(spec, rig))

    # ------------------------------------------------------------------
    # Material Table & Pass Shaders (id_depth, normal, ao, emission)
    # ------------------------------------------------------------------
    def _ensure_nt(mat: Any) -> Any:
        if getattr(mat, "node_tree", None) is None and hasattr(mat, "use_nodes"):
            mat.use_nodes = True
        return mat.node_tree

    raw_materials: Dict[str, Any] = dict(spec.get("materials") or {})
    mat_key_to_id: Dict[str, int] = {}
    sem_group_to_id: Dict[str, int] = {}
    material_table: Dict[int, Dict[str, Any]] = {}
    id_depth_mats: Dict[str, Any] = {}
    emi_mats: Dict[str, Any] = {}

    def _make_id_depth_mat(mat_key: str, mid: int, sem_id: int) -> Any:
        mat = bpy.data.materials.new(f"Mat_IDDepth_{mat_key}")
        nt = _ensure_nt(mat)
        nt.nodes.clear()
        out = nt.nodes.new("ShaderNodeOutputMaterial")
        emi = nt.nodes.new("ShaderNodeEmission")
        geo = nt.nodes.new("ShaderNodeNewGeometry")
        sep = nt.nodes.new("ShaderNodeSeparateXYZ")
        mr = nt.nodes.new("ShaderNodeMapRange")
        mr.clamp = True
        mr.inputs["From Min"].default_value = -1.2
        mr.inputs["From Max"].default_value = 1.2
        mr.inputs["To Min"].default_value = 0.0
        mr.inputs["To Max"].default_value = 1.0
        comb = nt.nodes.new("ShaderNodeCombineColor")
        comb.inputs["Red"].default_value = min(1.0, float(mid * 4) / 255.0)
        comb.inputs["Green"].default_value = min(1.0, float(sem_id * 8) / 255.0)
        nt.links.new(geo.outputs["Position"], sep.inputs["Vector"])
        nt.links.new(sep.outputs["Y"], mr.inputs["Value"])
        nt.links.new(mr.outputs["Result"], comb.inputs["Blue"])
        nt.links.new(comb.outputs["Color"], emi.inputs["Color"])
        nt.links.new(emi.outputs["Emission"], out.inputs["Surface"])
        return mat

    def _make_flat_emi_mat(mat_key: str, mdef: Dict[str, Any]) -> Any:
        mat = bpy.data.materials.new(f"Mat_Emi_{mat_key}")
        nt = _ensure_nt(mat)
        nt.nodes.clear()
        out = nt.nodes.new("ShaderNodeOutputMaterial")
        emi = nt.nodes.new("ShaderNodeEmission")
        emi.inputs["Strength"].default_value = float(mdef.get("strength", 1.0))
        hex_c = str(mdef.get("color") or (mdef.get("ramp") or ["#FFFFFF"])[-1])
        emi.inputs["Color"].default_value = _hex_to_linear_rgba(hex_c)
        nt.links.new(emi.outputs["Emission"], out.inputs["Surface"])
        return mat

    for idx_m, (mkey, mdef_raw) in enumerate(raw_materials.items(), start=1):
        mdef = {"color": mdef_raw} if isinstance(mdef_raw, str) else dict(mdef_raw)
        sem_name = str(mdef.get("semantic_group") or mkey)
        if sem_name not in sem_group_to_id:
            sem_group_to_id[sem_name] = len(sem_group_to_id) + 1
        sem_id = sem_group_to_id[sem_name]
        mat_key_to_id[mkey] = idx_m
        mcfg = dict(mdef)
        mcfg["name"] = mkey
        mcfg["semantic_group_id"] = sem_id
        material_table[idx_m] = mcfg
        id_depth_mats[mkey] = _make_id_depth_mat(mkey, idx_m, sem_id)
        emi_mats[mkey] = _make_flat_emi_mat(mkey, mdef)

    # Normal override material (smooth camera-space normals)
    m_normal = bpy.data.materials.new("Mat_V2_Normal")
    nt_n = _ensure_nt(m_normal)
    nt_n.nodes.clear()
    out_n = nt_n.nodes.new("ShaderNodeOutputMaterial")
    emi_n = nt_n.nodes.new("ShaderNodeEmission")
    geo_n = nt_n.nodes.new("ShaderNodeNewGeometry")
    vt_n = nt_n.nodes.new("ShaderNodeVectorTransform")
    vt_n.vector_type = "NORMAL"
    vt_n.convert_from = "WORLD"
    vt_n.convert_to = "CAMERA"
    vm_n = nt_n.nodes.new("ShaderNodeVectorMath")
    vm_n.operation = "MULTIPLY_ADD"
    vm_n.inputs[1].default_value = (0.5, 0.5 if convention == "opengl" else -0.5, -0.5)
    vm_n.inputs[2].default_value = (0.5, 0.5, 0.5)
    nt_n.links.new(geo_n.outputs["Normal"], vt_n.inputs["Vector"])
    nt_n.links.new(vt_n.outputs["Vector"], vm_n.inputs[0])
    nt_n.links.new(vm_n.outputs["Vector"], emi_n.inputs["Color"])
    nt_n.links.new(emi_n.outputs["Emission"], out_n.inputs["Surface"])

    # Cavity AO override material
    m_ao = bpy.data.materials.new("Mat_V2_AO")
    nt_a = _ensure_nt(m_ao)
    nt_a.nodes.clear()
    out_a = nt_a.nodes.new("ShaderNodeOutputMaterial")
    emi_a = nt_a.nodes.new("ShaderNodeEmission")
    ao_node = nt_a.nodes.new("ShaderNodeAmbientOcclusion")
    ao_node.samples = ao_node_samples
    ao_node.only_local = False
    ao_node.inputs["Distance"].default_value = ao_distance
    nt_a.links.new(ao_node.outputs["AO"], emi_a.inputs["Color"])
    nt_a.links.new(emi_a.outputs["Emission"], out_a.inputs["Surface"])

    # Holdout material for occluded emission pass
    m_holdout = bpy.data.materials.new("Mat_V2_Holdout")
    nt_h = _ensure_nt(m_holdout)
    nt_h.nodes.clear()
    out_h = nt_h.nodes.new("ShaderNodeOutputMaterial")
    hold_h = nt_h.nodes.new("ShaderNodeHoldout")
    nt_h.links.new(hold_h.outputs["Holdout"], out_h.inputs["Surface"])

    # Attach optional `emission_color` directly onto material_table entries for zero-swap occluded emission
    for rec in mesh_records:
        ek = rec.get("emi_key")
        if ek and rec.get("slot_mat_keys"):
            base_mk = rec["slot_mat_keys"][0]
            em_def = raw_materials.get(ek)
            em_hex = em_def if isinstance(em_def, str) else (em_def.get("color") if isinstance(em_def, dict) else None)
            if em_hex and base_mk in mat_key_to_id:
                material_table[mat_key_to_id[base_mk]]["emission_color"] = str(em_hex)

    # Initialize immutable `id_depth` material slots ONCE on every mesh object (100% persistent-data safe!)
    for rec in mesh_records:
        obj = rec["obj"]
        obj.data.materials.clear()
        for mk in rec["slot_mat_keys"]:
            obj.data.materials.append(id_depth_mats[mk])
        if rec.get("poly_mat_indices"):
            for poly, m_idx in zip(obj.data.polygons, rec["poly_mat_indices"]):
                poly.material_index = m_idx
        obj.data.update()
        rec["visible"] = True

    def _cond_matches(cond: Any, flags: Dict[str, Any]) -> bool:
        if isinstance(cond, str):
            return bool(flags.get(cond, False))
        if isinstance(cond, (list, tuple)):
            return any(bool(flags.get(str(c), False)) for c in cond)
        return False

    def _build_outfit_material_table(
        mat_remaps: Dict[str, str],
        emi_remaps: Dict[str, Optional[str]],
    ) -> Dict[int, Dict[str, Any]]:
        """Remap material ramps/properties purely in NumPy LUT (ZERO Cycles slot mutation!)."""
        eff_table: Dict[int, Dict[str, Any]] = {}
        for mid, base_cfg in material_table.items():
            mk = str(base_cfg["name"])
            target_mk = mat_remaps.get(mk, mk)
            if target_mk in mat_key_to_id:
                cfg = dict(material_table[mat_key_to_id[target_mk]])
            else:
                cfg = dict(base_cfg)
            if mk in emi_remaps:
                mapped_e = emi_remaps[mk]
                if mapped_e and mapped_e in raw_materials:
                    em_d = raw_materials[mapped_e]
                    cfg["emission_color"] = em_d if isinstance(em_d, str) else em_d.get("color")
                else:
                    cfg.pop("emission_color", None)
            eff_table[mid] = cfg
        return eff_table

    def _apply_visibility(
        flags: Dict[str, Any],
        active_slots: Dict[str, Any],
    ) -> None:
        for rec in mesh_records:
            vis = True
            sg = rec.get("slot_group")
            gid = rec.get("garment_id")
            if sg and gid and active_slots:
                chosen = active_slots.get(sg)
                if isinstance(chosen, (list, tuple, set)):
                    vis = gid in chosen
                elif chosen is not None:
                    vis = (str(chosen) == gid)
                else:
                    vis = False
            if vis and rec["visible_when"] is not None:
                vis = _cond_matches(rec["visible_when"], flags)
            if vis and rec["hidden_when"] is not None:
                if _cond_matches(rec["hidden_when"], flags):
                    vis = False

            rec["visible"] = vis
            obj = rec["obj"]
            obj.hide_render = not vis
            obj.hide_viewport = not vis

    def _set_pass_mode(pass_mode: str) -> None:
        vl = bpy.context.view_layer
        if pass_mode == "normal":
            vl.material_override = m_normal
            sc.cycles.samples = 1
        elif pass_mode == "ao":
            vl.material_override = m_ao
            sc.cycles.samples = ao_render_samples
        else:
            vl.material_override = None
            sc.cycles.samples = 1

    px_buf = np.empty(render_w * render_h * 4, dtype=np.float32)

    def _render_4x_np(tmp_png: Path, view_transform: str) -> np.ndarray:
        sc.view_settings.view_transform = view_transform
        sc.render.filepath = str(tmp_png)
        bpy.ops.render.render(write_still=True)
        img = bpy.data.images.load(str(tmp_png), check_existing=False)
        img.colorspace_settings.name = "Non-Color"
        img.pixels.foreach_get(px_buf)
        bpy.data.images.remove(img)
        arr = px_buf.reshape(render_h, render_w, 4)
        arr_u8 = np.clip(np.rint(arr * 255.0), 0.0, 255.0).astype(np.uint8)
        return np.ascontiguousarray(arr_u8[::-1, :, :])

    # Normalize animations list & pre-solve universal secondary motion + Contact IK targets
    raw_anims = spec["animations"]
    anim_list: List[Dict[str, Any]] = []
    if isinstance(raw_anims, dict):
        for aname, adef in raw_anims.items():
            entry = dict(adef)
            entry.setdefault("name", aname)
            anim_list.append(entry)
    elif isinstance(raw_anims, list):
        anim_list = [dict(a) for a in raw_anims]

    max_atlas_dim = max(512, int(spec.get("max_atlas_dim") or 4096))
    max_frames_per_anim = max((len(a.get("frames") or []) for a in anim_list), default=1)
    n_anims = len(anim_list)
    if n_anims * cell_h > max_atlas_dim:
        max_rows_per_bank = max(1, max_atlas_dim // cell_h)
        num_banks = math.ceil(n_anims / max_rows_per_bank)
        rows_per_bank = math.ceil(n_anims / num_banks)
        cols = num_banks * max_frames_per_anim
        rows = rows_per_bank
    else:
        num_banks = 1
        rows_per_bank = max(1, n_anims)
        cols = max_frames_per_anim
        rows = n_anims
    atlas_w = cols * cell_w
    atlas_h = rows * cell_h

    pre_solved_sec: List[List[Dict[str, Dict[str, float]]]] = []
    pre_solved_ik: List[Dict[int, Dict[str, Tuple[float, float]]]] = []
    for anim_def in anim_list:
        pre_solved_sec.append(
            _solve_secondary_motion_for_clip(
                rig.pivots_spec,
                list(anim_def.get("frames") or []),
                loop_flag=bool(anim_def.get("loop", False)),
                clip_secondary_overrides=anim_def.get("secondary_overrides"),
            )
        )
        pre_solved_ik.append(compute_clip_stance_targets(anim_def))

    # Normalize outfits catalog
    raw_outfits = spec.get("outfits")
    outfits_list: List[Dict[str, Any]] = []
    if isinstance(raw_outfits, dict) and len(raw_outfits) > 0:
        for oid, odef in raw_outfits.items():
            entry = dict(odef or {})
            entry["id"] = str(entry.get("id") or oid)
            outfits_list.append(entry)
    elif isinstance(raw_outfits, list) and len(raw_outfits) > 0:
        for idx_o, odef in enumerate(raw_outfits):
            entry = dict(odef or {})
            entry["id"] = str(entry.get("id") or f"outfit_{idx_o}")
            outfits_list.append(entry)

    is_multi_outfit = len(outfits_list) > 0
    has_geometry_slots = any(isinstance(o.get("slots"), dict) and len(o["slots"]) > 0 for o in outfits_list)
    if not is_multi_outfit:
        outfits_list = [{
            "id": "default",
            "is_default": True,
            "label": {},
            "flags": {},
            "slots": {},
            "material_remaps": {},
            "emission_remaps": {},
        }]
        default_outfit_id = "default"
    else:
        default_outfit_id = str(spec.get("default_outfit") or outfits_list[0]["id"])
        if not any(o["id"] == default_outfit_id for o in outfits_list):
            default_outfit_id = outfits_list[0]["id"]
        outfits_list.sort(key=lambda o: (0 if o["id"] == default_outfit_id else 1))
        for o in outfits_list:
            o["is_default"] = (o["id"] == default_outfit_id)

    outfits_catalog: List[Dict[str, Any]] = []
    if is_multi_outfit:
        for odef in outfits_list:
            oid = str(odef["id"])
            stem = name if odef["is_default"] else f"{name}__{oid}"
            f_meta: Dict[str, str] = {
                "albedo": f"{stem}_albedo.png",
                "normal": f"{stem}_normal.png",
                "emission": f"{stem}_emission.png",
            }
            if emit_orm:
                f_meta["orm"] = f"{stem}_orm.png"
            outfits_catalog.append({
                "id": oid,
                "label": dict(odef.get("label") or {}),
                "is_default": bool(odef["is_default"]),
                "atlas_json": f"{stem}_atlas.json",
                "files": f_meta,
            })

    out_dir.mkdir(parents=True, exist_ok=True)
    baked_outfits_summary: List[Dict[str, Any]] = []
    primary_summary: Optional[Dict[str, Any]] = None

    with tempfile.TemporaryDirectory(prefix="ludus_blender_v2_") as tmp_dir:
        tmp_png = Path(tmp_dir) / "frame.png"

        # Allocate per-outfit atlas buffers so each pose is evaluated ONCE and rendered across all outfits!
        outfit_buffers: Dict[str, Dict[str, Any]] = {}
        for odef in outfits_list:
            oid = str(odef["id"])
            outfit_buffers[oid] = {
                "albedo": np.zeros((atlas_h, atlas_w, 4), dtype=np.uint8),
                "normal": np.zeros((atlas_h, atlas_w, 4), dtype=np.uint8),
                "emission": np.zeros((atlas_h, atlas_w, 4), dtype=np.uint8),
                "orm": np.zeros((atlas_h, atlas_w, 4), dtype=np.uint8),
                "animations_meta": {},
            }

        outfit_mat_tables: Dict[str, Dict[int, Dict[str, Any]]] = {}
        for odef in outfits_list:
            oid = str(odef["id"])
            outfit_mat_tables[oid] = _build_outfit_material_table(
                dict(odef.get("material_remaps") or {}),
                dict(odef.get("emission_remaps") or {}),
            )

        for anim_idx, anim_def in enumerate(anim_list):
            bank_idx = anim_idx // rows_per_bank
            bank_row_idx = anim_idx % rows_per_bank
            start_col = bank_idx * max_frames_per_anim
            anim_name = str(anim_def["name"])
            fps = int(anim_def.get("fps") or 12)
            loop_flag = bool(anim_def.get("loop", False))
            frames_spec = list(anim_def.get("frames") or [])
            sec_per_frame = pre_solved_sec[anim_idx]
            ik_per_frame = pre_solved_ik[anim_idx]
            ground_clamp = bool(anim_def.get("ground_clamp", anim_name not in {"jump", "fall", "mantle", "dodge", "dead"}))

            shared_frame_entries: List[Dict[str, Any]] = []
            for col_idx, fr in enumerate(frames_spec):
                pose_dict = fr.get("pose") or {}
                rig.apply_fk_pose(pose_dict, sec_per_frame[col_idx])
                world_soles = apply_frame_contact_ik(
                    rig,
                    ik_per_frame.get(col_idx),
                    ground_clamp_non_contact=ground_clamp,
                )
                bpy.context.view_layer.update()

                fl_w = world_soles.get("foot_l", (0.0, 0.0, 0.0))
                fr_w = world_soles.get("foot_r", (0.0, 0.0, 0.0))
                fl_px = project_world_to_cell_px(fl_w, cam_obj, cell_w, cell_h)
                fr_px = project_world_to_cell_px(fr_w, cam_obj, cell_w, cell_h)
                focal_bbox = compute_focal_bbox_px(rig, cam_obj, cell_w, cell_h, pad_m=focal_pad_m)

                oy = bank_row_idx * cell_h
                ox = (start_col + col_idx) * cell_w

                f_entry: Dict[str, Any] = {
                    "index": col_idx,
                    "rect": [ox, oy, cell_w, cell_h],
                    "duration_frames": int(fr.get("duration_frames") or 4),
                    "phase": str(fr.get("phase") or f"{anim_name}_{col_idx}"),
                    "foot_l_px": [round(fl_px[0], 2), round(fl_px[1], 2)],
                    "foot_r_px": [round(fr_px[0], 2), round(fr_px[1], 2)],
                    "focal_bbox_px": focal_bbox,
                }
                if fr.get("hold") is not None:
                    f_entry["hold"] = bool(fr["hold"])
                shared_frame_entries.append(f_entry)

                for odef in outfits_list:
                    oid = str(odef["id"])
                    merged_flags = dict(odef.get("flags") or {})
                    merged_flags.update(fr.get("flags") or {})
                    _apply_visibility(
                        merged_flags,
                        dict(odef.get("slots") or {}),
                    )
                    bpy.context.view_layer.update()

                    _set_pass_mode("id_depth")
                    id_dep_4x = _render_4x_np(tmp_png, "Raw")

                    _set_pass_mode("normal")
                    nrm_4x = _render_4x_np(tmp_png, "Raw")

                    _set_pass_mode("ao")
                    ao_4x = _render_4x_np(tmp_png, "Raw")

                    c_alb, c_nrm, c_emi, c_orm = quantize_4x_cell_to_1x(
                        id_dep_4x,
                        nrm_4x,
                        ao_4x,
                        outfit_mat_tables[oid],
                        emi_4x=None,
                        ssaa=ssaa,
                        depth_crease_threshold=depth_thresh,
                        orm_levels=orm_levels,
                    )

                    obuf = outfit_buffers[oid]
                    obuf["albedo"][oy : oy + cell_h, ox : ox + cell_w] = c_alb
                    obuf["normal"][oy : oy + cell_h, ox : ox + cell_w] = c_nrm
                    obuf["emission"][oy : oy + cell_h, ox : ox + cell_w] = c_emi
                    if emit_orm:
                        obuf["orm"][oy : oy + cell_h, ox : ox + cell_w] = c_orm

            anim_entry: Dict[str, Any] = {
                "row": bank_row_idx,
                "start_col": start_col,
                "fps": fps,
                "loop": loop_flag,
                "frame_count": len(shared_frame_entries),
                "frames": shared_frame_entries,
            }
            for opt_k in ("role", "ref_speed_mps", "contact_frame", "startup_ticks", "contacts", "arc"):
                if anim_def.get(opt_k) is not None:
                    anim_entry[opt_k] = anim_def[opt_k]

            for odef in outfits_list:
                outfit_buffers[str(odef["id"])]["animations_meta"][anim_name] = anim_entry

    # Write PNGs & v8.1 manifests per outfit
    bake_seconds = round(time.monotonic() - t_start, 2)
    for odef in outfits_list:
        oid = str(odef["id"])
        is_def = bool(odef["is_default"])
        stem = name if is_def else f"{name}__{oid}"
        obuf = outfit_buffers[oid]

        albedo_path = out_dir / f"{stem}_albedo.png"
        normal_path = out_dir / f"{stem}_normal.png"
        emission_path = out_dir / f"{stem}_emission.png"
        orm_path = out_dir / f"{stem}_orm.png"
        atlas_json_path = out_dir / f"{stem}_atlas.json"

        _write_png_rgba(albedo_path, atlas_w, atlas_h, obuf["albedo"].tobytes())
        _write_png_rgba(normal_path, atlas_w, atlas_h, obuf["normal"].tobytes())
        _write_png_rgba(emission_path, atlas_w, atlas_h, obuf["emission"].tobytes())
        if emit_orm:
            _write_png_rgba(orm_path, atlas_w, atlas_h, obuf["orm"].tobytes())

        files_meta: Dict[str, str] = {
            "albedo": albedo_path.name,
            "normal": normal_path.name,
            "emission": emission_path.name,
        }
        if emit_orm:
            files_meta["orm"] = orm_path.name

        manifest: Dict[str, Any] = {
            "schema": "ludus.actor_atlas.v2",
            "name": name,
            "spec_source": spec_path.name,
            "mesh_mode": "skinned_humanoid_v2",
            "albedo_mode": "unlit_cluster_quantized_v81",
            "outline_mode": "inward_selout",
            "wardrobe_mode": "geometry_slots_v2" if has_geometry_slots else "material_remap_v1",
            "focal_archetype": focal_archetype,
            "normal_convention": convention,
            "texel_density_tpm": texel_density_tpm,
            "world_height_m": world_height_m,
            "foot_baseline_px": round(foot_baseline_px, 3),
            "cell_w": cell_w,
            "cell_h": cell_h,
            "cols": cols,
            "rows": rows,
            "atlas_w": atlas_w,
            "atlas_h": atlas_h,
            "files": files_meta,
            "animations": obuf["animations_meta"],
        }
        if is_multi_outfit:
            manifest["outfit_id"] = oid
            manifest["default_outfit"] = default_outfit_id
            manifest["outfits"] = outfits_catalog
        atlas_json_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

        entry_sum: Dict[str, Any] = {
            "ok": True,
            "name": name,
            "outfit_id": oid,
            "mesh_mode": "skinned_humanoid_v2",
            "spec": str(spec_path),
            "albedo": str(albedo_path),
            "normal": str(normal_path),
            "emission": str(emission_path),
            "atlas_json": str(atlas_json_path),
            "cell_w": cell_w,
            "cell_h": cell_h,
            "cols": cols,
            "rows": rows,
            "atlas_w": atlas_w,
            "atlas_h": atlas_h,
            "foot_baseline_px": round(foot_baseline_px, 3),
            "bake_seconds": bake_seconds,
            "normal_convention": convention,
            "total_frames": sum(len(v["frames"]) for v in obuf["animations_meta"].values()),
        }
        if emit_orm:
            entry_sum["orm"] = str(orm_path)
        baked_outfits_summary.append(entry_sum)
        if is_def:
            primary_summary = dict(entry_sum)

    assert primary_summary is not None
    if is_multi_outfit:
        primary_summary["default_outfit"] = default_outfit_id
        primary_summary["outfits"] = baked_outfits_summary
    return primary_summary


def _find_blender_executable() -> str:
    env_bin = os.environ.get("BLENDER_BIN")
    if env_bin and Path(env_bin).is_file():
        return env_bin
    on_path = shutil.which("blender")
    if on_path:
        return on_path
    for cand in (
        "/opt/homebrew/bin/blender",
        "/usr/local/bin/blender",
        "/Applications/Blender.app/Contents/MacOS/Blender",
    ):
        try:
            if Path(cand).is_file():
                return cand
        except OSError:
            continue
    raise FileNotFoundError("Blender executable not found on PATH or /opt/homebrew/bin/blender.")


def main() -> int:
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else sys.argv[1:]
    ap = argparse.ArgumentParser(
        description="LUDUS-HARNESS v7.2 Universal Declarative Blender Multi-Channel 3D-to-Pixel Sprite Atlas Foundry"
    )
    ap.add_argument("--spec", required=True, help="Path to declarative *.character.json cartridge.")
    ap.add_argument("--out-dir", required=True, help="Output directory for albedo/normal/emission PNGs & atlas JSON.")
    ap.add_argument("--name", default="", help="Optional asset stem override (defaults to spec.name).")
    ap.add_argument("--cell-w", type=int, default=0, help="Optional single cell width override (0 = spec default).")
    ap.add_argument("--cell-h", type=int, default=0, help="Optional single cell height override (0 = spec default).")
    ap.add_argument(
        "--convention",
        choices=("opengl", "directx"),
        default="opengl",
        help="Camera-space normal Y convention (default: opengl).",
    )
    ap.add_argument("--texel-density-tpm", type=int, default=0, help="Optional texel density override (0 = spec default).")
    args = ap.parse_args(argv)

    spec_path = Path(args.spec).resolve()
    if not spec_path.is_file():
        raise FileNotFoundError(f"Character spec not found: {spec_path}")

    try:
        import bpy  # noqa: F401
        in_blender = True
    except ImportError:
        in_blender = False

    if not in_blender:
        blender_bin = _find_blender_executable()
        cmd = [
            blender_bin,
            "--background",
            "--python",
            str(Path(__file__).resolve()),
            "--",
            "--spec",
            str(spec_path),
            "--out-dir",
            args.out_dir,
            "--convention",
            args.convention,
        ]
        if args.name:
            cmd.extend(["--name", args.name])
        if args.cell_w > 0:
            cmd.extend(["--cell-w", str(args.cell_w)])
        if args.cell_h > 0:
            cmd.extend(["--cell-h", str(args.cell_h)])
        if args.texel_density_tpm > 0:
            cmd.extend(["--texel-density-tpm", str(args.texel_density_tpm)])
        proc = subprocess.run(cmd, check=False)
        return proc.returncode

    summary = _run_blender_render_from_spec(
        spec_path=spec_path,
        out_dir=Path(args.out_dir),
        name_override=args.name,
        cell_w_override=args.cell_w,
        cell_h_override=args.cell_h,
        convention=args.convention,
        tpm_override=args.texel_density_tpm,
    )
    print(json.dumps(summary, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
