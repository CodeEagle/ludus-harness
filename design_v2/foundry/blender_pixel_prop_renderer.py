#!/usr/bin/env python3
"""
LUDUS-HARNESS v7.6 — Universal Declarative Headless Blender 5.x Multi-Channel 3D-to-Pixel
Prop Foundry (`foundry/blender_pixel_prop_renderer.py`)

100% game-agnostic, genre-agnostic declarative prop renderer driven purely by an external
`*.prop.json` specification (`schema: "ludus.prop_spec.v1"`). Contains ZERO hardcoded
game assets, palettes, or prop definitions.

Key Architectural Guarantees:
  1. Exact Orthographic Texel Density Lock (`texel_density_tpm`, default 48 tpm):
     Camera vertical span is locked strictly to `height_px / texel_density_tpm` with
     `sensor_fit = "VERTICAL"`, guaranteeing exact pixel-per-meter fidelity on both axes.
  2. Declarative 3D Sculpted Primitives & Organic Clusters:
     Supports `box`, `bevel_box`, `cylinder`, `capsule`, `sphere`, `ellipsoid`, `cone`,
     `torus`, `prism` (N-gon or custom 2D extruded profile), `tube` (3D swept path / catenary),
     `arch`, and `foliage_cluster` (multi-tier deterministic leaf pods), organized via optional
     hierarchical `groups`.
  3. Rich Procedural Albedo + Spherical Normal Blending + Strict Emission Mask:
     Supports surface patterns (`gradient_z`, `gradient_x`, `gradient_y`, `bands_z`, `stripes_x`,
     `checker`, `brick`, `foliage_leaf`, `wood`, `weathering`, `glass_sheen`, `weave`),
     optional vertical hemisphere tonal separation (light-direction neutral), optional palette
     quantization, and per-part/per-group spherical normal blending for lush organic lighting.
  4. Crisp Pixel-Art Post-Processing & Manifest (`ludus.prop_asset.v1`):
     Outputs `<name>_albedo.png` (with OKLab L-only luminance quantization preserving hue/chroma),
     `<name>_normal.png` (OpenGL Y-up or DirectX Y-down), `<name>_emission.png` (Cycles Holdout
     occluded, black elsewhere), `<name>_orm.png` (Linear Raw: R=AO, G=Roughness, B=Metallic/Porosity,
     A=TintMask), and `<name>_prop.json` (including optional projected emitter sockets).

Usage:
  blender --background --python design_v2/foundry/blender_pixel_prop_renderer.py -- \\
    --spec path/to/prop.prop.json --out-dir public/assets/props
"""

from __future__ import annotations

import argparse
import json
import math
import os
import random
import shutil
import struct
import subprocess
import sys
import tempfile
import zlib
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple


# Hard-surface precision foundry constants (v8.6 parity with scene_prop_360_pipeline.py)
HARD_SURFACE_BEVEL_MIN_M = 0.010
HARD_SURFACE_BEVEL_MAX_M = 0.032
HARD_SURFACE_BEVEL_DIM_RATIO = 0.18
HARD_SURFACE_CREASE_ANGLE_DEG = 38.0

COMPOUND_HARD_SURFACE_SHAPES: Tuple[str, ...] = (
    "hvac_unit",
    "louver_vent",
    "corrugated_panel",
    "i_beam",
    "truss_span",
    "window_curtain_grid",
    "flanged_pipe",
    "ladder_cage",
)


def resolve_hard_surface_bevel(
    part: Dict[str, Any],
    world_dims: Tuple[float, float, float],
    *,
    default_bevel: float = 0.016,
    default_segments: int = 1,
) -> Tuple[float, int]:
    """
    Resolve world-space bevel width (meters) and segment count after scale baking.
    Unless `"organic": true`, clamps bevels to crisp architectural chamfers
    `0.010m..0.032m` safely capped at `<= 0.18 * min(world_dims)` with `segments` in `1..2`.
    """
    raw_bev = float(part.get("bevel", default_bevel))
    if raw_bev <= 1e-5:
        return 0.0, 1
    dims = [abs(float(d)) for d in world_dims]
    min_dim = min(dims) if dims else 1.0
    if min_dim <= 1e-4:
        return 0.0, 1
    is_organic = bool(part.get("organic", False))
    if is_organic:
        eff_bev = min(raw_bev, 0.42 * min_dim)
        eff_seg = max(1, min(6, int(part.get("bevel_segments", default_segments))))
        return eff_bev, eff_seg
    clamped = max(HARD_SURFACE_BEVEL_MIN_M, min(HARD_SURFACE_BEVEL_MAX_M, raw_bev))
    eff_bev = min(clamped, HARD_SURFACE_BEVEL_DIM_RATIO * min_dim)
    if eff_bev <= 1e-5:
        return 0.0, 1
    eff_seg = max(1, min(2, int(part.get("bevel_segments", default_segments))))
    return eff_bev, eff_seg


def expand_part_array(part: Dict[str, Any]) -> List[Dict[str, Any]]:
    """
    Expand optional `"array": {"count": N, "offset": [dx, dy, dz], "rot_step": [rx, ry, rz]}`
    repeater on any declarative part spec. Optional `"centered": true` centers around `loc`.
    """
    arr = part.get("array")
    if not isinstance(arr, dict):
        return [part]
    count = max(1, int(arr.get("count", 1)))
    if count <= 1:
        cleaned = dict(part)
        cleaned.pop("array", None)
        return [cleaned]

    raw_off = arr.get("offset") or [0.0, 0.0, 0.0]
    offset = [float(raw_off[i]) if i < len(raw_off) else 0.0 for i in range(3)]
    raw_rot = arr.get("rot_step") or [0.0, 0.0, 0.0]
    rot_step = [float(raw_rot[i]) if i < len(raw_rot) else 0.0 for i in range(3)]
    centered = bool(arr.get("centered", False))

    base_id = str(part.get("id") or "part")
    raw_loc = part.get("loc") or [0.0, 0.0, 0.0]
    base_loc = [float(raw_loc[i]) if i < len(raw_loc) else 0.0 for i in range(3)]
    raw_brot = part.get("rot_deg") or [0.0, 0.0, 0.0]
    base_rot = [float(raw_brot[i]) if i < len(raw_brot) else 0.0 for i in range(3)]

    expanded: List[Dict[str, Any]] = []
    for idx in range(count):
        step_k = (float(idx) - 0.5 * float(count - 1)) if centered else float(idx)
        clone = dict(part)
        clone.pop("array", None)
        clone["id"] = f"{base_id}_arr_{idx}"
        clone["loc"] = [round(base_loc[k] + offset[k] * step_k, 6) for k in range(3)]
        clone["rot_deg"] = [round(base_rot[k] + rot_step[k] * step_k, 6) for k in range(3)]
        expanded.append(clone)
    return expanded


# ---------------------------------------------------------------------------
# Pure-Python PNG Encoder (zero Pillow dependency inside Blender's Python)
# ---------------------------------------------------------------------------
def _write_png_rgba(path: Path, width: int, height: int, rgba_bytes: bytes) -> None:
    """Write an 8-bit RGBA PNG (top-to-bottom scanlines)."""
    stride = width * 4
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


def _linear_to_srgb_channel(v: float) -> float:
    vc = max(0.0, min(1.0, float(v)))
    if vc <= 0.0031308:
        return vc * 12.92
    return 1.055 * (vc ** (1.0 / 2.4)) - 0.055


def _cbrt(x: float) -> float:
    return math.copysign(abs(x) ** (1.0 / 3.0), x)


def _linear_rgb_to_oklab(lr: float, lg: float, lb: float) -> Tuple[float, float, float]:
    l = 0.4122214708 * lr + 0.5363325363 * lg + 0.0514459929 * lb
    m = 0.2119034982 * lr + 0.6806995451 * lg + 0.1073969566 * lb
    s = 0.0883024619 * lr + 0.2817188376 * lg + 0.6299787005 * lb
    l_ = _cbrt(l)
    m_ = _cbrt(m)
    s_ = _cbrt(s)
    L = 0.2104542553 * l_ + 0.7936177850 * m_ - 0.0040720468 * s_
    a = 1.9779984951 * l_ - 2.4285922050 * m_ + 0.4505937099 * s_
    b = 0.0259040371 * l_ + 0.7827717662 * m_ - 0.8086757660 * s_
    return (L, a, b)


def _oklab_to_linear_rgb(L: float, a: float, b: float) -> Tuple[float, float, float]:
    l_ = L + 0.3963377774 * a + 0.2158037573 * b
    m_ = L - 0.1055613458 * a - 0.0638541728 * b
    s_ = L - 0.0894841775 * a - 1.2914855480 * b
    l = l_ * l_ * l_
    m = m_ * m_ * m_
    s = s_ * s_ * s_
    lr = +4.0767416621 * l - 3.3077115913 * m + 0.2309699292 * s
    lg = -1.2684380046 * l + 2.6097574011 * m - 0.3413193965 * s
    lb = -0.0041960863 * l - 0.7034186147 * m + 1.7076147010 * s
    return (lr, lg, lb)


def _quantize_oklab_l_only(r: int, g: int, b: int, palette_steps: int) -> Tuple[int, int, int]:
    """
    OKLab luminance-only quantization: steps perceived lightness L into `palette_steps`
    bands while preserving chromaticity (a, b) with hue-preserving gamut clamping.
    Prevents dark tinted hues from collapsing into neutral grey.
    """
    lr = _srgb_to_linear_channel(r / 255.0)
    lg = _srgb_to_linear_channel(g / 255.0)
    lb = _srgb_to_linear_channel(b / 255.0)
    L, oa, ob = _linear_rgb_to_oklab(lr, lg, lb)
    step = 1.0 / float(max(2, palette_steps) - 1)
    L_q = max(0.0, min(1.0, round(L / step) * step))
    qr, qg, qb = _oklab_to_linear_rgb(L_q, oa, ob)
    if min(qr, qg, qb) < 0.0 or max(qr, qg, qb) > 1.0:
        # Hue-preserving chroma compression back into sRGB gamut
        lo, hi = 0.0, 1.0
        for _ in range(7):
            mid = 0.5 * (lo + hi)
            tr, tg, tb = _oklab_to_linear_rgb(L_q, oa * mid, ob * mid)
            if min(tr, tg, tb) >= 0.0 and max(tr, tg, tb) <= 1.0:
                lo = mid
            else:
                hi = mid
        qr, qg, qb = _oklab_to_linear_rgb(L_q, oa * lo, ob * lo)
    return (
        max(0, min(255, int(round(_linear_to_srgb_channel(qr) * 255.0)))),
        max(0, min(255, int(round(_linear_to_srgb_channel(qg) * 255.0)))),
        max(0, min(255, int(round(_linear_to_srgb_channel(qb) * 255.0)))),
    )


def _quantize_orm_channel(val: int, levels: int = 6, is_roughness: bool = False) -> int:
    """Quantize a 0..255 linear ORM byte into crisp pixel-art material clusters."""
    v = max(0, min(255, int(val)))
    if is_roughness and 0 < v <= 30:
        return 16
    lv = max(2, int(levels))
    step = 255.0 / float(lv - 1)
    q = int(round(round(v / step) * step))
    if is_roughness and v > 0 and q < 16:
        return 16
    return max(0, min(255, q))


def _hex_to_rgb_u8(hex_str: str) -> Tuple[int, int, int]:
    h = hex_str.lstrip("#").strip()
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))


def _hex_to_linear_rgba(hex_str: str) -> Tuple[float, float, float, float]:
    r, g, b = _hex_to_rgb_u8(hex_str)
    return (
        _srgb_to_linear_channel(r / 255.0),
        _srgb_to_linear_channel(g / 255.0),
        _srgb_to_linear_channel(b / 255.0),
        1.0,
    )


def _hash_noise_3d(x: float, y: float, z: float, seed: int) -> float:
    """Deterministic lightweight pseudo-noise in [-1, 1] for organic vertex displacement."""
    n = math.sin(x * 12.9898 + y * 78.233 + z * 37.719 + seed * 19.13) * 43758.5453
    f1 = (n - math.floor(n)) * 2.0 - 1.0
    n2 = math.cos(x * 23.1407 - y * 41.317 + z * 63.821 + seed * 7.31) * 19381.2317
    f2 = (n2 - math.floor(n2)) * 2.0 - 1.0
    return 0.65 * f1 + 0.35 * f2


# ---------------------------------------------------------------------------
# Post-Processing: Binary Alpha + Optional Palette Quantization
#                  + Interior Crease Lines + Normal-Safe 1px Outer Outline
# ---------------------------------------------------------------------------
def _quantize_rgb(
    r: int,
    g: int,
    b: int,
    palette_rgb: Optional[List[Tuple[int, int, int]]],
    palette_steps: int,
) -> Tuple[int, int, int]:
    if palette_rgb:
        best = palette_rgb[0]
        best_d = 10**9
        for pr, pg, pb in palette_rgb:
            dr = r - pr
            dg = g - pg
            db = b - pb
            d = dr * dr * 2 + dg * dg * 4 + db * db * 3
            if d < best_d:
                best_d = d
                best = (pr, pg, pb)
        return best
    if palette_steps > 1:
        return _quantize_oklab_l_only(r, g, b, palette_steps)
    return (r, g, b)


def _process_prop_passes(
    albedo_raw: bytearray,
    normal_raw: bytearray,
    emission_raw: bytearray,
    part_depth_raw: bytearray,
    w: int,
    h: int,
    outline_enabled: bool = True,
    outline_floor_rgb: Tuple[int, int, int] = (14, 21, 32),
    outline_strength: float = 0.30,
    interior_crease_darken: float = 0.48,
    depth_crease_threshold: float = 0.028,
    palette_rgb: Optional[List[Tuple[int, int, int]]] = None,
    palette_steps: int = 0,
    orm_raw: Optional[bytearray] = None,
    orm_levels: int = 6,
) -> Tuple[bytearray, bytearray, bytearray, bytearray, Dict[str, Any]]:
    """
    Enforces crisp pixel-art craft on rendered prop passes:
      1. Binarizes alpha (>= 128 -> 255, else 0) so zero fuzzy anti-aliased fringes remain.
      2. Applies optional palette or OKLab L-only quantization on non-emissive interior pixels.
      3. Synthesizes 1px selective interior crease lines on Part-ID / orthographic depth seams.
      4. Adds a 4-connected 1px selective outer outline with normal & ORM inheritance (zero rim noise).
      5. Produces strict black/transparent emission mask outside emissive regions.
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
        er, eg, eb, ea = emission_raw[p], emission_raw[p + 1], emission_raw[p + 2], emission_raw[p + 3]
        if ea >= 128 and (er > 8 or eg > 8 or eb > 8):
            emi[p : p + 4] = bytes((er, eg, eb, 255))
            is_emissive[idx] = True
        else:
            emi[p : p + 4] = b"\x00\x00\x00\x00"

        if albedo_raw[p + 3] >= 128:
            fg[idx] = True
            ar, ag, ab = albedo_raw[p], albedo_raw[p + 1], albedo_raw[p + 2]
            if not is_emissive[idx] and (palette_rgb or palette_steps > 1):
                ar, ag, ab = _quantize_rgb(ar, ag, ab, palette_rgb, palette_steps)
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

    # 1px Selective Interior Crease Lines from Part-ID & Depth discontinuities
    if interior_crease_darken < 0.99:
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
                        if dep_c > dep_n + 0.005:
                            draw_crease = True
                            break
                        if abs(dep_c - dep_n) <= 0.005 and (dx > 0 or dy > 0):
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

    # 4-connected 1px selective outer silhouette outline with NORMAL & ORM INHERITANCE
    if outline_enabled:
        out_keep = max(0.05, min(0.75, float(outline_strength)))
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
                    or_u = max(fl_r, min(255, int(round(avg_r * out_keep + fl_r * 0.35))))
                    og_u = max(fl_g, min(255, int(round(avg_g * (out_keep + 0.02) + fl_g * 0.35))))
                    ob_u = max(fl_b, min(255, int(round(avg_b * (out_keep + 0.06) + fl_b * 0.38))))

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

    # Compute pixel coverage metrics for automated verification
    opaque_count = 0
    emissive_count = 0
    min_x, min_y = w, h
    max_x, max_y = -1, -1
    for y in range(h):
        row_off = y * w
        for x in range(w):
            p = (row_off + x) * 4
            if alb[p + 3] >= 128:
                opaque_count += 1
                if x < min_x:
                    min_x = x
                if x > max_x:
                    max_x = x
                if y < min_y:
                    min_y = y
                if y > max_y:
                    max_y = y
            if emi[p + 3] >= 128:
                emissive_count += 1

    bbox = [min_x, min_y, max_x + 1, max_y + 1] if max_x >= 0 else [0, 0, 0, 0]
    metrics = {
        "opaque_pixels": opaque_count,
        "emissive_pixels": emissive_count,
        "bbox_px": bbox,
        "fill_ratio": round(opaque_count / float(max(1, n_px)), 4),
    }
    return alb, nrm, emi, orm, metrics


# ---------------------------------------------------------------------------
# Declarative Blender 5.x Prop Scene Builder & Multi-Pass Baker
# ---------------------------------------------------------------------------
def _run_blender_prop_bake(
    spec_path: Path,
    out_dir: Path,
    name_override: str = "",
    convention: str = "opengl",
    tpm_override: int = 0,
) -> Dict[str, Any]:
    import bpy
    import bmesh
    from bpy_extras.object_utils import world_to_camera_view
    from mathutils import Matrix, Vector

    spec = json.loads(spec_path.read_text(encoding="utf-8"))
    if not isinstance(spec, dict) or not spec.get("parts"):
        raise ValueError(f"Invalid declarative prop spec '{spec_path}': requires non-empty 'parts'.")

    name = name_override.strip() or str(spec.get("name") or spec_path.stem.split(".")[0])
    texel_density_tpm = tpm_override if tpm_override > 0 else int(spec.get("texel_density_tpm") or 48)
    world_width_m = float(spec.get("world_width_m") or 2.0)
    world_height_m = float(spec.get("world_height_m") or 1.5)
    width_px = int(spec.get("width_px") or max(8, int(round(world_width_m * texel_density_tpm))))
    height_px = int(spec.get("height_px") or max(8, int(round(world_height_m * texel_density_tpm))))
    anchor_y = float(spec.get("anchor_y") if spec.get("anchor_y") is not None else 0.0)
    contact_ao_width_m = float(
        spec.get("contact_ao_width_m")
        if spec.get("contact_ao_width_m") is not None
        else round(world_width_m * 0.85, 3)
    )

    bottom_pad_px = float(spec.get("bottom_pad_px") if spec.get("bottom_pad_px") is not None else 1.0)
    cam_pitch_deg = float(spec.get("camera_pitch_deg") or 0.0)
    cam_yaw_deg = float(spec.get("camera_yaw_deg") or 0.0)
    cam_x_offset = float(spec.get("camera_x_offset") or 0.0)
    cam_z_offset = float(spec.get("camera_z_offset") or 0.0)

    outline_enabled = bool(spec.get("outline_enabled", True))
    outline_floor = _hex_to_rgb_u8(str(spec.get("outline_color") or "#0E1520"))
    outline_strength = float(spec.get("outline_strength") if spec.get("outline_strength") is not None else 0.30)
    crease_darken = float(spec.get("interior_crease_darken") if spec.get("interior_crease_darken") is not None else 0.48)
    depth_thresh = float(spec.get("depth_crease_threshold") if spec.get("depth_crease_threshold") is not None else 0.028)
    emit_orm = bool(spec.get("emit_orm", True))
    keep_hemi_with_orm = bool(spec.get("keep_hemisphere_with_orm", False))
    ao_distance = float(spec.get("ao_distance_m") or 0.24)
    ao_samples = max(4, int(spec.get("ao_samples") or 12))
    orm_levels = max(2, int(spec.get("orm_levels") or 6))
    raw_hemisphere_shade = float(spec.get("hemisphere_shade") if spec.get("hemisphere_shade") is not None else 0.14)
    # Zero out baked hemisphere shading when ORM is emitted so runtime PBR lighting isn't double-baked
    hemisphere_shade = 0.0 if (emit_orm and not keep_hemi_with_orm) else raw_hemisphere_shade
    depth_range_m = float(spec.get("depth_range_m") or max(2.0, world_width_m * 0.9))

    palette_hex = spec.get("palette")
    palette_rgb: Optional[List[Tuple[int, int, int]]] = None
    if isinstance(palette_hex, list) and len(palette_hex) >= 2:
        palette_rgb = [_hex_to_rgb_u8(str(c)) for c in palette_hex]
    palette_steps = int(spec.get("palette_steps") or 0)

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
    sc.render.resolution_x = width_px
    sc.render.resolution_y = height_px
    sc.render.resolution_percentage = 100
    sc.render.image_settings.file_format = "PNG"
    sc.render.image_settings.color_mode = "RGBA"
    sc.render.image_settings.color_depth = "8"
    sc.render.image_settings.compression = 15

    world = bpy.data.worlds.new("DeclarativePropWorld")
    sc.world = world

    # Orthographic front camera locked to exact texel density on BOTH X and Y
    cam_data = bpy.data.cameras.new("OrthoPropCam")
    cam_data.type = "ORTHO"
    cam_data.sensor_fit = "VERTICAL"
    vis_height_m = float(height_px) / float(max(8, texel_density_tpm))
    cam_data.ortho_scale = vis_height_m
    cam_data.clip_start = 0.1
    cam_data.clip_end = 80.0
    cam_obj = bpy.data.objects.new("OrthoPropCam", cam_data)
    bpy.context.collection.objects.link(cam_obj)

    # Frame Z in [0, world_height_m] cleanly with bottom_pad_px margin for 1px outline
    pad_m = bottom_pad_px / float(max(8, texel_density_tpm))
    target_z = vis_height_m * 0.5 - pad_m + cam_z_offset
    cam_dist = 10.0
    pitch_rad = math.radians(cam_pitch_deg)
    yaw_rad = math.radians(cam_yaw_deg)
    # Orbit camera gently around (cam_x_offset, 0, target_z) when pitch/yaw are non-zero
    dx = math.sin(yaw_rad) * math.cos(pitch_rad) * cam_dist
    dy = -math.cos(yaw_rad) * math.cos(pitch_rad) * cam_dist
    dz = -math.sin(pitch_rad) * cam_dist
    cam_obj.location = (cam_x_offset + dx, dy, target_z + dz)
    cam_obj.rotation_euler = (math.pi / 2.0 + pitch_rad, 0.0, yaw_rad)
    sc.camera = cam_obj

    # ------------------------------------------------------------------
    # Material Factory: Rich Procedural Unlit Albedo / Emission / Normal / Part-Depth
    # ------------------------------------------------------------------
    def _ensure_nt(mat: Any) -> Any:
        if getattr(mat, "node_tree", None) is None and hasattr(mat, "use_nodes"):
            mat.use_nodes = True
        return mat.node_tree

    def _build_pattern_color_socket(nt: Any, mdef: Dict[str, Any], base_col: Tuple[float, float, float, float]) -> Any:
        """Build procedural object-space pattern color socket (returns None if solid base_col)."""
        pat = mdef.get("pattern")
        if not isinstance(pat, dict):
            return None

        ptype = str(pat.get("type") or "gradient_z").lower()
        col2 = _hex_to_linear_rgba(str(pat.get("color2") or mdef.get("color") or "#8090A0"))
        col3 = _hex_to_linear_rgba(str(pat.get("color3") or pat.get("color2") or mdef.get("color") or "#8090A0"))

        tc = nt.nodes.new("ShaderNodeTexCoord")
        sep = nt.nodes.new("ShaderNodeSeparateXYZ")
        coord_space = str(pat.get("coord") or "generated").lower()
        if coord_space == "object":
            nt.links.new(tc.outputs["Object"], sep.inputs["Vector"])
        else:
            nt.links.new(tc.outputs["Generated"], sep.inputs["Vector"])

        ramp = nt.nodes.new("ShaderNodeValToRGB")
        interp = str(pat.get("interpolation") or "CONSTANT").upper()
        ramp.color_ramp.interpolation = "LINEAR" if interp == "LINEAR" else "CONSTANT"
        e0 = ramp.color_ramp.elements[0]
        e0.position = 0.0
        e0.color = base_col
        e1 = ramp.color_ramp.elements[1]
        e1.position = float(pat.get("split", 0.50))
        e1.color = col2
        if "color3" in pat:
            e2 = ramp.color_ramp.elements.new(float(pat.get("split2", 0.78)))
            e2.color = col3

        if ptype == "gradient_z":
            nt.links.new(sep.outputs["Z"], ramp.inputs["Fac"])
            return ramp.outputs["Color"]
        if ptype == "gradient_x":
            nt.links.new(sep.outputs["X"], ramp.inputs["Fac"])
            return ramp.outputs["Color"]
        if ptype == "gradient_y":
            nt.links.new(sep.outputs["Y"], ramp.inputs["Fac"])
            return ramp.outputs["Color"]

        if ptype in {"bands_z", "stripes_z", "stripes_x", "bands_x"}:
            axis_out = sep.outputs["X"] if ptype.endswith("_x") else sep.outputs["Z"]
            mul = nt.nodes.new("ShaderNodeMath")
            mul.operation = "MULTIPLY"
            mul.inputs[1].default_value = float(pat.get("scale", 5.0))
            frac = nt.nodes.new("ShaderNodeMath")
            frac.operation = "FRACT"
            nt.links.new(axis_out, mul.inputs[0])
            nt.links.new(mul.outputs["Value"], frac.inputs[0])
            nt.links.new(frac.outputs["Value"], ramp.inputs["Fac"])
            return ramp.outputs["Color"]

        if ptype in {"checker", "weave"}:
            axis = str(pat.get("axis") or "xz").lower()
            a_key = axis[0].upper() if len(axis) >= 2 and axis[0] in "xyz" else "X"
            b_key = axis[1].upper() if len(axis) >= 2 and axis[1] in "xyz" else "Z"
            sx = float(pat.get("scale_x", pat.get("scale", 6.0)))
            sz = float(pat.get("scale_z", pat.get("scale", 2.0 if ptype == "checker" else 6.0)))
            mx = nt.nodes.new("ShaderNodeMath")
            mx.operation = "MULTIPLY"
            mx.inputs[1].default_value = sx
            mz = nt.nodes.new("ShaderNodeMath")
            mz.operation = "MULTIPLY"
            mz.inputs[1].default_value = sz
            fx = nt.nodes.new("ShaderNodeMath")
            fx.operation = "FLOOR"
            fz = nt.nodes.new("ShaderNodeMath")
            fz.operation = "FLOOR"
            add = nt.nodes.new("ShaderNodeMath")
            add.operation = "ADD"
            mod = nt.nodes.new("ShaderNodeMath")
            mod.operation = "MODULO"
            mod.inputs[1].default_value = 2.0
            nt.links.new(sep.outputs[a_key], mx.inputs[0])
            nt.links.new(sep.outputs[b_key], mz.inputs[0])
            nt.links.new(mx.outputs["Value"], fx.inputs[0])
            nt.links.new(mz.outputs["Value"], fz.inputs[0])
            nt.links.new(fx.outputs["Value"], add.inputs[0])
            nt.links.new(fz.outputs["Value"], add.inputs[1])
            nt.links.new(add.outputs["Value"], mod.inputs[0])
            e1.position = 0.5
            nt.links.new(mod.outputs["Value"], ramp.inputs["Fac"])
            return ramp.outputs["Color"]

        if ptype == "brick":
            brick = nt.nodes.new("ShaderNodeTexBrick")
            brick.offset = float(pat.get("offset", 0.5))
            brick.inputs["Color1"].default_value = base_col
            brick.inputs["Color2"].default_value = col3 if "color3" in pat else base_col
            brick.inputs["Mortar"].default_value = col2
            brick.inputs["Scale"].default_value = float(pat.get("scale", 5.0))
            brick.inputs["Mortar Size"].default_value = float(pat.get("mortar_width", 0.035))
            brick.inputs["Mortar Smooth"].default_value = 0.0
            brick.inputs["Brick Width"].default_value = float(pat.get("brick_width", 0.55))
            brick.inputs["Row Height"].default_value = float(pat.get("row_height", 0.25))
            # Project onto XZ plane so bricks appear on front vertical elevation
            comb = nt.nodes.new("ShaderNodeCombineXYZ")
            nt.links.new(sep.outputs["X"], comb.inputs["X"])
            nt.links.new(sep.outputs["Z"], comb.inputs["Y"])
            nt.links.new(sep.outputs["Y"], comb.inputs["Z"])
            nt.links.new(comb.outputs["Vector"], brick.inputs["Vector"])
            return brick.outputs["Color"]

        if ptype in {"foliage_leaf", "weathering", "grime", "wood"}:
            noise = nt.nodes.new("ShaderNodeTexNoise")
            noise.inputs["Scale"].default_value = float(pat.get("scale", 5.5 if ptype == "foliage_leaf" else 7.0))
            noise.inputs["Detail"].default_value = float(pat.get("detail", 3.0))
            noise.inputs["Roughness"].default_value = float(pat.get("noise_roughness", 0.55))

            if ptype == "wood":
                # Stretch noise along X for horizontal grain/planks
                mapping = nt.nodes.new("ShaderNodeMapping")
                mapping.inputs["Scale"].default_value = (1.0, 2.0, float(pat.get("grain_stretch", 8.0)))
                nt.links.new(tc.outputs["Generated"], mapping.inputs["Vector"])
                nt.links.new(mapping.outputs["Vector"], noise.inputs["Vector"])
                nt.links.new(noise.outputs["Fac"], ramp.inputs["Fac"])
                return ramp.outputs["Color"]

            nt.links.new(tc.outputs["Generated"], noise.inputs["Vector"])
            # Blend Z height with noise for organic crown/weathering tonal stepping
            z_mix = float(pat.get("z_mix", 0.55 if ptype == "foliage_leaf" else 0.45))
            mul_z = nt.nodes.new("ShaderNodeMath")
            mul_z.operation = "MULTIPLY"
            mul_z.inputs[1].default_value = z_mix
            mul_n = nt.nodes.new("ShaderNodeMath")
            mul_n.operation = "MULTIPLY"
            mul_n.inputs[1].default_value = 1.0 - z_mix
            add = nt.nodes.new("ShaderNodeMath")
            add.operation = "ADD"
            add.use_clamp = True
            nt.links.new(sep.outputs["Z"], mul_z.inputs[0])
            nt.links.new(noise.outputs["Fac"], mul_n.inputs[0])
            nt.links.new(mul_z.outputs["Value"], add.inputs[0])
            nt.links.new(mul_n.outputs["Value"], add.inputs[1])
            nt.links.new(add.outputs["Value"], ramp.inputs["Fac"])
            return ramp.outputs["Color"]

        if ptype == "glass_sheen":
            # Crisp diagonal reflection streak across dark tinted glass
            angle_rad = math.radians(float(pat.get("angle_deg", 35.0)))
            band_pos = float(pat.get("band_pos", 0.62))
            band_w = float(pat.get("band_width", 0.14))
            mx = nt.nodes.new("ShaderNodeMath")
            mx.operation = "MULTIPLY"
            mx.inputs[1].default_value = math.cos(angle_rad)
            mz = nt.nodes.new("ShaderNodeMath")
            mz.operation = "MULTIPLY"
            mz.inputs[1].default_value = math.sin(angle_rad)
            add = nt.nodes.new("ShaderNodeMath")
            add.operation = "ADD"
            sub = nt.nodes.new("ShaderNodeMath")
            sub.operation = "SUBTRACT"
            sub.inputs[1].default_value = band_pos
            absv = nt.nodes.new("ShaderNodeMath")
            absv.operation = "ABSOLUTE"
            lt = nt.nodes.new("ShaderNodeMath")
            lt.operation = "LESS_THAN"
            lt.inputs[1].default_value = band_w * 0.5
            nt.links.new(sep.outputs["X"], mx.inputs[0])
            nt.links.new(sep.outputs["Z"], mz.inputs[0])
            nt.links.new(mx.outputs["Value"], add.inputs[0])
            nt.links.new(mz.outputs["Value"], add.inputs[1])
            nt.links.new(add.outputs["Value"], sub.inputs[0])
            nt.links.new(sub.outputs["Value"], absv.inputs[0])
            nt.links.new(absv.outputs["Value"], lt.inputs[0])
            e1.position = 0.5
            nt.links.new(lt.outputs["Value"], ramp.inputs["Fac"])
            return ramp.outputs["Color"]

        nt.links.new(sep.outputs["Z"], ramp.inputs["Fac"])
        return ramp.outputs["Color"]

    def make_albedo_material(mat_name: str, mdef: Dict[str, Any]) -> Any:
        mat = bpy.data.materials.new(mat_name)
        nt = _ensure_nt(mat)
        nt.nodes.clear()
        out = nt.nodes.new("ShaderNodeOutputMaterial")
        emi = nt.nodes.new("ShaderNodeEmission")
        emi.inputs["Strength"].default_value = float(mdef.get("albedo_strength", 1.0))

        base_col = _hex_to_linear_rgba(str(mdef.get("color") or "#607080"))
        pat_sock = _build_pattern_color_socket(nt, mdef, base_col)

        is_pure_emissive = float(mdef.get("emission_strength", 0.0)) > 0.0 and bool(mdef.get("unshaded", False))
        hemi_amt = 0.0 if (emit_orm and not keep_hemi_with_orm) else float(mdef.get("hemisphere_shade", hemisphere_shade))
        metallic = max(0.0, min(1.0, float(mdef.get("metallic", 0.0))))
        roughness = max(0.05, min(1.0, float(mdef.get("roughness", 0.72))))

        if is_pure_emissive or (hemi_amt <= 1e-4 and (emit_orm and not keep_hemi_with_orm or metallic <= 1e-4)):
            if pat_sock is not None:
                nt.links.new(pat_sock, emi.inputs["Color"])
            else:
                emi.inputs["Color"].default_value = base_col
            nt.links.new(emi.outputs["Emission"], out.inputs["Surface"])
            return mat

        # Subtle light-direction-neutral vertical hemisphere tonal separation + metallic sheen.
        # Preserves 100% left/right directional symmetry for runtime 3D normal-mapped lighting.
        geo = nt.nodes.new("ShaderNodeNewGeometry")
        sep_n = nt.nodes.new("ShaderNodeSeparateXYZ")
        nt.links.new(geo.outputs["Normal"], sep_n.inputs["Vector"])

        # Map Normal.Z in [-1, 1] -> multiplier in [1 - hemi_amt*1.15, 1 + hemi_amt*0.95]
        # Metallic low-roughness surfaces get a crisper top bevel glint
        glint_boost = metallic * (1.0 - roughness) * 0.24
        mr = nt.nodes.new("ShaderNodeMapRange")
        mr.clamp = True
        mr.inputs["From Min"].default_value = -0.85
        mr.inputs["From Max"].default_value = 0.85
        mr.inputs["To Min"].default_value = max(0.55, 1.0 - hemi_amt * 1.15)
        mr.inputs["To Max"].default_value = min(1.45, 1.0 + hemi_amt * 0.90 + glint_boost)
        nt.links.new(sep_n.outputs["Z"], mr.inputs["Value"])

        # Multiply RGB color by vertical hemisphere factor
        mix_mul = nt.nodes.new("ShaderNodeMix")
        mix_mul.data_type = "RGBA"
        mix_mul.blend_type = "MULTIPLY"
        mix_mul.inputs["Factor"].default_value = 1.0
        if pat_sock is not None:
            nt.links.new(pat_sock, mix_mul.inputs["A"])
        else:
            mix_mul.inputs["A"].default_value = base_col

        comb_fac = nt.nodes.new("ShaderNodeCombineColor")
        nt.links.new(mr.outputs["Result"], comb_fac.inputs["Red"])
        nt.links.new(mr.outputs["Result"], comb_fac.inputs["Green"])
        nt.links.new(mr.outputs["Result"], comb_fac.inputs["Blue"])
        nt.links.new(comb_fac.outputs["Color"], mix_mul.inputs["B"])

        nt.links.new(mix_mul.outputs["Result"], emi.inputs["Color"])
        nt.links.new(emi.outputs["Emission"], out.inputs["Surface"])
        return mat

    def make_emission_material(mat_name: str, mdef: Dict[str, Any]) -> Optional[Any]:
        strength = float(mdef.get("emission_strength", 0.0))
        emi_hex = mdef.get("emission_color")
        if strength <= 0.0 and not emi_hex:
            return None
        if strength <= 0.0:
            strength = 1.0
        col_hex = str(emi_hex or mdef.get("color") or "#FFCC66")
        mat = bpy.data.materials.new(mat_name)
        nt = _ensure_nt(mat)
        nt.nodes.clear()
        out = nt.nodes.new("ShaderNodeOutputMaterial")
        emi = nt.nodes.new("ShaderNodeEmission")
        emi.inputs["Color"].default_value = _hex_to_linear_rgba(col_hex)
        emi.inputs["Strength"].default_value = min(1.0, max(0.05, strength))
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

    def make_normal_material(
        mat_name: str,
        conv: str,
        spherical_blend: float = 0.0,
        sphere_center: Tuple[float, float, float] = (0.0, 0.0, 0.0),
        sphere_radii: Tuple[float, float, float] = (1.0, 1.0, 1.0),
    ) -> Any:
        mat = bpy.data.materials.new(mat_name)
        nt = _ensure_nt(mat)
        nt.nodes.clear()
        out = nt.nodes.new("ShaderNodeOutputMaterial")
        emi = nt.nodes.new("ShaderNodeEmission")
        geo = nt.nodes.new("ShaderNodeNewGeometry")

        normal_world_sock = geo.outputs["Normal"]
        if spherical_blend > 1e-4:
            # Compute smooth spherical dome normal in world space:
            # N_sph = normalize((Pos - Center) / Radii + (0, -0.32, 0.08))
            sub = nt.nodes.new("ShaderNodeVectorMath")
            sub.operation = "SUBTRACT"
            sub.inputs[1].default_value = sphere_center
            nt.links.new(geo.outputs["Position"], sub.inputs[0])

            div = nt.nodes.new("ShaderNodeVectorMath")
            div.operation = "DIVIDE"
            div.inputs[1].default_value = (
                max(0.05, sphere_radii[0]),
                max(0.05, sphere_radii[1]),
                max(0.05, sphere_radii[2]),
            )
            nt.links.new(sub.outputs["Vector"], div.inputs[0])

            bias = nt.nodes.new("ShaderNodeVectorMath")
            bias.operation = "ADD"
            bias.inputs[1].default_value = (0.0, -0.35, 0.08)
            nt.links.new(div.outputs["Vector"], bias.inputs[0])

            norm_sph = nt.nodes.new("ShaderNodeVectorMath")
            norm_sph.operation = "NORMALIZE"
            nt.links.new(bias.outputs["Vector"], norm_sph.inputs[0])

            mix_v = nt.nodes.new("ShaderNodeMix")
            mix_v.data_type = "VECTOR"
            mix_v.inputs["Factor"].default_value = max(0.0, min(1.0, spherical_blend))
            nt.links.new(geo.outputs["Normal"], mix_v.inputs["A"])
            nt.links.new(norm_sph.outputs["Vector"], mix_v.inputs["B"])

            norm_out = nt.nodes.new("ShaderNodeVectorMath")
            norm_out.operation = "NORMALIZE"
            nt.links.new(mix_v.outputs["Result"], norm_out.inputs[0])
            normal_world_sock = norm_out.outputs["Vector"]

        vt = nt.nodes.new("ShaderNodeVectorTransform")
        vt.vector_type = "NORMAL"
        vt.convert_from = "WORLD"
        vt.convert_to = "CAMERA"
        vm = nt.nodes.new("ShaderNodeVectorMath")
        vm.operation = "MULTIPLY_ADD"
        y_mul = 0.5 if conv == "opengl" else -0.5
        vm.inputs[1].default_value = (0.5, y_mul, -0.5)
        vm.inputs[2].default_value = (0.5, 0.5, 0.5)
        nt.links.new(normal_world_sock, vt.inputs["Vector"])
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
        encoded = max(8, min(248, (int(pid) % 30 + 1) * 8))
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
        mr.inputs["From Min"].default_value = -depth_range_m * 0.6
        mr.inputs["From Max"].default_value = depth_range_m * 0.6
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
    m_normal_default = make_normal_material("Mat_NormalDefault", convention)

    albedo_materials: Dict[str, Any] = {}
    emission_materials: Dict[str, Optional[Any]] = {}
    orm_materials: Dict[str, Any] = {}
    material_tint_masks: Dict[str, float] = {}
    for mid, raw_mdef in (spec.get("materials") or {}).items():
        mdef = {"color": raw_mdef} if isinstance(raw_mdef, str) else dict(raw_mdef)
        albedo_materials[mid] = make_albedo_material(f"Mat_Alb_{mid}", mdef)
        emission_materials[mid] = make_emission_material(f"Mat_Emi_{mid}", mdef)
        orm_materials[mid] = make_orm_material(f"Mat_ORM_{mid}", mdef)
        material_tint_masks[mid] = float(mdef.get("tint_mask", 1.0))

    # ------------------------------------------------------------------
    # Build Hierarchical Groups (Optional)
    # ------------------------------------------------------------------
    groups_map: Dict[str, Any] = {}
    group_specs: Dict[str, Dict[str, Any]] = {}
    for gdef in (spec.get("groups") or []):
        gid = str(gdef["id"])
        empty = bpy.data.objects.new(f"Group_{gid}", None)
        bpy.context.collection.objects.link(empty)
        parent_gid = gdef.get("parent")
        if parent_gid and str(parent_gid) in groups_map:
            empty.parent = groups_map[str(parent_gid)]
        empty.location = tuple(float(v) for v in (gdef.get("loc") or [0.0, 0.0, 0.0]))
        empty.rotation_euler = tuple(math.radians(float(a)) for a in (gdef.get("rot_deg") or [0.0, 0.0, 0.0]))
        empty.scale = tuple(float(v) for v in (gdef.get("scale") or [1.0, 1.0, 1.0]))
        groups_map[gid] = empty
        group_specs[gid] = gdef

    # ------------------------------------------------------------------
    # Declarative BMesh Primitive & Hard-Surface Compound Builders (v8.6 Parity)
    # ------------------------------------------------------------------
    def _apply_bevel(bm: Any, offset: float, segments: int) -> None:
        if offset > 1e-5 and len(bm.edges) > 0:
            bmesh.ops.bevel(
                bm,
                geom=bm.edges[:],
                offset=offset,
                segments=max(1, segments),
                profile=0.5,
                affect="EDGES",
                clamp_overlap=True,
            )

    def _bmesh_extents(bm: Any, fallback: Tuple[float, float, float] = (1.0, 1.0, 1.0)) -> Tuple[float, float, float]:
        if len(bm.verts) == 0:
            return fallback
        xs = [v.co.x for v in bm.verts]
        ys = [v.co.y for v in bm.verts]
        zs = [v.co.z for v in bm.verts]
        return (
            max(1e-4, max(xs) - min(xs)),
            max(1e-4, max(ys) - min(ys)),
            max(1e-4, max(zs) - min(zs)),
        )

    def _bake_scale_into_bmesh(bm: Any, scale: Tuple[float, float, float]) -> Tuple[float, float, float]:
        sx, sy, sz = float(scale[0]), float(scale[1]), float(scale[2])
        if abs(sx) < 1e-5:
            sx = 1e-5
        if abs(sy) < 1e-5:
            sy = 1e-5
        if abs(sz) < 1e-5:
            sz = 1e-5
        if abs(sx - 1.0) > 1e-6 or abs(sy - 1.0) > 1e-6 or abs(sz - 1.0) > 1e-6:
            for v in bm.verts:
                v.co.x *= sx
                v.co.y *= sy
                v.co.z *= sz
            bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
        return _bmesh_extents(bm, fallback=(abs(sx), abs(sy), abs(sz)))

    def _merge_sub_bm(dst_bm: Any, src_bm: Any, mat_idx: int = 0) -> None:
        vert_map: Dict[Any, Any] = {}
        for v in src_bm.verts:
            vert_map[v] = dst_bm.verts.new(v.co)
        for f in src_bm.faces:
            try:
                nf = dst_bm.faces.new([vert_map[v] for v in f.verts])
                nf.material_index = mat_idx
                nf.smooth = f.smooth
            except ValueError:
                pass
        src_bm.free()

    def _bm_add_box(
        dst_bm: Any,
        center: Tuple[float, float, float],
        size: Tuple[float, float, float],
        *,
        rot_euler: Tuple[float, float, float] = (0.0, 0.0, 0.0),
        bevel: float = 0.0,
        bevel_seg: int = 1,
        mat_idx: int = 0,
    ) -> None:
        sx, sy, sz = abs(float(size[0])), abs(float(size[1])), abs(float(size[2]))
        if sx < 1e-4 or sy < 1e-4 or sz < 1e-4:
            return
        sub = bmesh.new()
        bmesh.ops.create_cube(sub, size=1.0)
        for v in sub.verts:
            v.co.x *= sx
            v.co.y *= sy
            v.co.z *= sz
        if bevel > 1e-5:
            safe_b = min(bevel, HARD_SURFACE_BEVEL_DIM_RATIO * min(sx, sy, sz))
            if safe_b > 1e-4:
                _apply_bevel(sub, safe_b, max(1, min(2, bevel_seg)))
        if any(abs(a) > 1e-6 for a in rot_euler):
            rot_m = (
                Matrix.Rotation(rot_euler[2], 3, "Z")
                @ Matrix.Rotation(rot_euler[1], 3, "Y")
                @ Matrix.Rotation(rot_euler[0], 3, "X")
            )
            bmesh.ops.rotate(sub, cent=(0.0, 0.0, 0.0), matrix=rot_m, verts=sub.verts)
        bmesh.ops.translate(sub, vec=center, verts=sub.verts)
        bmesh.ops.recalc_face_normals(sub, faces=sub.faces[:])
        _merge_sub_bm(dst_bm, sub, mat_idx=mat_idx)

    def _bm_add_cylinder(
        dst_bm: Any,
        center: Tuple[float, float, float],
        radius: float,
        depth: float,
        *,
        segments: int = 14,
        axis: str = "z",
        bevel: float = 0.0,
        bevel_seg: int = 1,
        rot_euler: Tuple[float, float, float] = (0.0, 0.0, 0.0),
        mat_idx: int = 0,
    ) -> None:
        r = abs(float(radius))
        d = abs(float(depth))
        if r < 1e-4 or d < 1e-4:
            return
        sub = bmesh.new()
        bmesh.ops.create_cone(
            sub,
            cap_ends=True,
            cap_tris=False,
            segments=max(6, int(segments)),
            radius1=r,
            radius2=r,
            depth=d,
        )
        if bevel > 1e-5:
            safe_b = min(bevel, HARD_SURFACE_BEVEL_DIM_RATIO * min(2.0 * r, d))
            if safe_b > 1e-4:
                _apply_bevel(sub, safe_b, max(1, min(2, bevel_seg)))
        ax = axis.lower()
        if ax == "x":
            bmesh.ops.rotate(sub, cent=(0.0, 0.0, 0.0), matrix=Matrix.Rotation(math.pi / 2.0, 3, "Y"), verts=sub.verts)
        elif ax == "y":
            bmesh.ops.rotate(sub, cent=(0.0, 0.0, 0.0), matrix=Matrix.Rotation(math.pi / 2.0, 3, "X"), verts=sub.verts)
        if any(abs(a) > 1e-6 for a in rot_euler):
            rot_m = (
                Matrix.Rotation(rot_euler[2], 3, "Z")
                @ Matrix.Rotation(rot_euler[1], 3, "Y")
                @ Matrix.Rotation(rot_euler[0], 3, "X")
            )
            bmesh.ops.rotate(sub, cent=(0.0, 0.0, 0.0), matrix=rot_m, verts=sub.verts)
        bmesh.ops.translate(sub, vec=center, verts=sub.verts)
        bmesh.ops.recalc_face_normals(sub, faces=sub.faces[:])
        _merge_sub_bm(dst_bm, sub, mat_idx=mat_idx)

    def _bm_add_hollow_ring_y(
        dst_bm: Any,
        center: Tuple[float, float, float],
        r_out: float,
        r_in: float,
        depth: float,
        *,
        segments: int = 16,
        mat_idx: int = 0,
    ) -> None:
        if r_out <= r_in + 1e-4 or depth < 1e-4:
            return
        sub = bmesh.new()
        hy = depth * 0.5
        n = max(8, int(segments))
        fo, fi, bo, bi = [], [], [], []
        for i in range(n):
            a = math.tau * (float(i) / float(n))
            ca, sa = math.cos(a), math.sin(a)
            fo.append(sub.verts.new((ca * r_out, -hy, sa * r_out)))
            fi.append(sub.verts.new((ca * r_in, -hy, sa * r_in)))
            bo.append(sub.verts.new((ca * r_out, hy, sa * r_out)))
            bi.append(sub.verts.new((ca * r_in, hy, sa * r_in)))
        for i in range(n):
            j = (i + 1) % n
            sub.faces.new((fo[i], fo[j], fi[j], fi[i]))
            sub.faces.new((bi[i], bi[j], bo[j], bo[i]))
            sub.faces.new((fo[i], bo[i], bo[j], fo[j]))
            sub.faces.new((fi[j], bi[j], bi[i], fi[i]))
        bmesh.ops.translate(sub, vec=center, verts=sub.verts)
        bmesh.ops.recalc_face_normals(sub, faces=sub.faces[:])
        _merge_sub_bm(dst_bm, sub, mat_idx=mat_idx)

    def _permute_bm_axes(bm: Any, axis: str, canonical: str = "x") -> None:
        ax = axis.lower()
        if ax == canonical:
            return
        if canonical == "x":
            if ax == "y":
                for v in bm.verts:
                    v.co.x, v.co.y = v.co.y, v.co.x
            elif ax == "z":
                for v in bm.verts:
                    v.co.x, v.co.y, v.co.z = v.co.y, v.co.z, v.co.x
        elif canonical == "z":
            if ax == "x":
                for v in bm.verts:
                    v.co.x, v.co.y, v.co.z = v.co.z, v.co.x, v.co.y
            elif ax == "y":
                for v in bm.verts:
                    v.co.x, v.co.y, v.co.z = v.co.x, v.co.z, v.co.y
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])

    def _build_compound_mesh_into_bm(
        bm: Any,
        shape: str,
        part: Dict[str, Any],
        scale: Tuple[float, float, float],
        sec_idx: int,
    ) -> None:
        sx = max(0.02, abs(float(scale[0])))
        sy = max(0.02, abs(float(scale[1])))
        sz = max(0.02, abs(float(scale[2])))
        bev_w, bev_seg = resolve_hard_surface_bevel(part, (sx, sy, sz), default_bevel=0.012, default_segments=1)

        if shape == "hvac_unit":
            rail_h = min(0.09 * sz, 0.08)
            rail_w = max(0.025, min(0.11 * sx, 0.09))
            for side in (-1.0, 1.0):
                _bm_add_box(
                    bm,
                    (side * (sx * 0.5 - rail_w * 0.95), 0.0, -sz * 0.5 + rail_h * 0.5),
                    (rail_w, sy * 0.96, rail_h),
                    bevel=bev_w * 0.6,
                    bevel_seg=1,
                    mat_idx=sec_idx,
                )
            z_bot = -sz * 0.5 + rail_h
            z_top = sz * 0.5
            cab_h = max(0.05, z_top - z_bot)
            cab_cz = 0.5 * (z_bot + z_top)
            cab_w = sx * 0.98
            cap_h = max(0.014, min(0.036, cab_h * 0.06))
            recess_d = max(0.04, min(sy * 0.26, 0.16))
            wall_t = max(0.022, min(0.065, min(cab_w, cab_h) * 0.075))

            rear_d = max(0.04, sy - recess_d)
            _bm_add_box(
                bm,
                (0.0, recess_d * 0.5, cab_cz),
                (cab_w, rear_d, cab_h - cap_h * 0.5),
                bevel=bev_w,
                bevel_seg=bev_seg,
                mat_idx=0,
            )
            _bm_add_box(
                bm,
                (0.0, 0.0, z_top - cap_h * 0.5),
                (sx, sy, cap_h),
                bevel=bev_w * 0.7,
                bevel_seg=1,
                mat_idx=0,
            )
            for side in (-1.0, 1.0):
                _bm_add_box(
                    bm,
                    (side * (cab_w * 0.5 + 0.005), recess_d * 0.35, cab_cz),
                    (0.012, rear_d * 0.68, cab_h * 0.62),
                    bevel=0.0,
                    mat_idx=sec_idx,
                )
            fy = -sy * 0.5 + recess_d * 0.5
            _bm_add_box(bm, (0.0, fy, z_top - cap_h - wall_t * 0.5), (cab_w, recess_d, wall_t), bevel=bev_w * 0.6, mat_idx=0)
            _bm_add_box(bm, (0.0, fy, z_bot + wall_t * 0.5), (cab_w, recess_d, wall_t), bevel=bev_w * 0.6, mat_idx=0)
            inner_h = max(0.04, cab_h - cap_h - 2.0 * wall_t)
            inner_cz = z_bot + wall_t + inner_h * 0.5
            for side in (-1.0, 1.0):
                _bm_add_box(
                    bm,
                    (side * (cab_w * 0.5 - wall_t * 0.5), fy, inner_cz),
                    (wall_t, recess_d, inner_h),
                    bevel=bev_w * 0.6,
                    mat_idx=0,
                )

            open_w = max(0.04, cab_w - 2.0 * wall_t)
            n_fans = max(1, min(4, int(part.get("fans") or (2 if open_w > inner_h * 1.45 else 1))))
            bay_w = open_w / float(n_fans)
            fan_r = max(0.03, 0.44 * min(bay_w, inner_h))
            n_blades = max(3, min(8, int(part.get("blades", 5))))
            n_bars = max(3, min(9, int(part.get("grille_bars", 5))))

            for fi in range(n_fans):
                fx = -open_w * 0.5 + (float(fi) + 0.5) * bay_w
                _bm_add_hollow_ring_y(
                    bm,
                    (fx, fy, inner_cz),
                    r_out=fan_r,
                    r_in=fan_r * 0.87,
                    depth=recess_d * 0.88,
                    segments=16,
                    mat_idx=sec_idx,
                )
                _bm_add_cylinder(
                    bm,
                    (fx, fy + recess_d * 0.14, inner_cz),
                    radius=fan_r * 0.23,
                    depth=recess_d * 0.45,
                    segments=12,
                    axis="y",
                    mat_idx=sec_idx,
                )
                blade_len = fan_r * 0.64
                blade_w = max(0.012, fan_r * 0.24)
                blade_t = max(0.006, fan_r * 0.045)
                blade_y = fy + recess_d * 0.16
                for bi in range(n_blades):
                    ang = math.tau * (float(bi) / float(n_blades))
                    r_mid = fan_r * 0.50
                    bx = fx + math.cos(ang) * r_mid
                    bz = inner_cz + math.sin(ang) * r_mid
                    sub = bmesh.new()
                    bmesh.ops.create_cube(sub, size=1.0)
                    for v in sub.verts:
                        v.co.x *= blade_len
                        v.co.y *= blade_t
                        v.co.z *= blade_w
                    rot_m = Matrix.Rotation(-ang, 3, "Y") @ Matrix.Rotation(math.radians(28.0), 3, "X")
                    bmesh.ops.rotate(sub, cent=(0.0, 0.0, 0.0), matrix=rot_m, verts=sub.verts)
                    bmesh.ops.translate(sub, vec=(bx, blade_y, bz), verts=sub.verts)
                    bmesh.ops.recalc_face_normals(sub, faces=sub.faces[:])
                    _merge_sub_bm(bm, sub, mat_idx=sec_idx)

                bar_t = max(0.006, min(0.014, fan_r * 0.045))
                grille_y = -sy * 0.5 + bar_t * 1.1
                for gi in range(n_bars):
                    frac = (float(gi) + 0.5) / float(n_bars)
                    gz = inner_cz - inner_h * 0.44 + frac * (inner_h * 0.88)
                    _bm_add_box(bm, (fx, grille_y, gz), (bay_w * 0.92, bar_t, bar_t), mat_idx=sec_idx)
                for vx_off in (-bay_w * 0.24, 0.0, bay_w * 0.24):
                    _bm_add_box(bm, (fx + vx_off, grille_y + bar_t * 0.6, inner_cz), (bar_t, bar_t, inner_h * 0.90), mat_idx=sec_idx)
                if fi < n_fans - 1:
                    div_x = -open_w * 0.5 + float(fi + 1) * bay_w
                    _bm_add_box(bm, (div_x, fy, inner_cz), (wall_t * 0.8, recess_d * 0.92, inner_h), mat_idx=0)

        elif shape == "louver_vent":
            fw = float(part.get("frame_width") or max(0.022, min(0.068, 0.11 * min(sx, sz))))
            fw = min(fw, 0.28 * min(sx, sz))
            inner_w = max(0.02, sx - 2.0 * fw)
            inner_h = max(0.02, sz - 2.0 * fw)
            _bm_add_box(bm, (0.0, 0.0, sz * 0.5 - fw * 0.5), (sx, sy, fw), bevel=bev_w * 0.6, mat_idx=0)
            _bm_add_box(bm, (0.0, 0.0, -sz * 0.5 + fw * 0.5), (sx, sy, fw), bevel=bev_w * 0.6, mat_idx=0)
            for side in (-1.0, 1.0):
                _bm_add_box(bm, (side * (sx * 0.5 - fw * 0.5), 0.0, 0.0), (fw, sy, inner_h), bevel=bev_w * 0.6, mat_idx=0)
            back_t = max(0.008, sy * 0.18)
            _bm_add_box(bm, (0.0, sy * 0.5 - back_t * 0.5, 0.0), (inner_w + fw * 0.4, back_t, inner_h + fw * 0.4), mat_idx=sec_idx)
            n_slats = max(3, min(18, int(part.get("slats") or round(inner_h / max(0.045, min(0.09, sy * 0.72))))))
            slat_ang = math.radians(float(part.get("slat_angle_deg", 32.0)))
            slat_d = max(0.015, (sy - back_t) * 0.86)
            slat_t = max(0.007, min(0.020, inner_h / (float(n_slats) * 3.0)))
            slat_y = -back_t * 0.5
            for si in range(n_slats):
                frac = (float(si) + 0.5) / float(n_slats)
                sz_p = -inner_h * 0.5 + frac * inner_h
                _bm_add_box(
                    bm,
                    (0.0, slat_y, sz_p),
                    (inner_w - 0.004, slat_d, slat_t),
                    rot_euler=(slat_ang, 0.0, 0.0),
                    bevel=0.0,
                    mat_idx=sec_idx,
                )
            if sx > 0.85 or bool(part.get("center_divider", False)):
                _bm_add_box(bm, (0.0, sy * 0.12, 0.0), (fw * 0.6, sy * 0.55, inner_h), mat_idx=0)

        elif shape == "corrugated_panel":
            orient = str(part.get("orientation") or "vertical").lower()
            has_frame = bool(part.get("frame", True))
            fw = min(0.045, 0.08 * min(sx, sz)) if has_frame else 0.0
            inner_x = max(0.04, sx - 2.0 * fw)
            inner_z = max(0.04, sz - 2.0 * fw)
            span_u = inner_x if orient == "vertical" else inner_z
            span_v = inner_z if orient == "vertical" else inner_x
            n_ribs = max(3, min(32, int(part.get("ribs") or round(span_u / 0.14))))
            sheet_t = max(0.008, min(0.024, sy * 0.28))
            half_amp = max(0.004, (sy - sheet_t) * 0.42)

            prof_u: List[float] = []
            prof_y: List[float] = []
            rib_w = span_u / float(n_ribs)
            u0 = -span_u * 0.5
            for ri in range(n_ribs):
                base_u = u0 + float(ri) * rib_w
                prof_u.extend([
                    base_u + rib_w * 0.00,
                    base_u + rib_w * 0.18,
                    base_u + rib_w * 0.50,
                    base_u + rib_w * 0.68,
                ])
                prof_y.extend([half_amp, -half_amp, -half_amp, half_amp])
            prof_u.append(u0 + span_u)
            prof_y.append(half_amp)

            sub = bmesh.new()
            hv = span_v * 0.5
            ht = sheet_t * 0.5
            front_a, front_b, back_a, back_b = [], [], [], []
            for pu, py in zip(prof_u, prof_y):
                if orient == "vertical":
                    front_a.append(sub.verts.new((pu, py - ht, -hv)))
                    front_b.append(sub.verts.new((pu, py - ht, hv)))
                    back_a.append(sub.verts.new((pu, py + ht, -hv)))
                    back_b.append(sub.verts.new((pu, py + ht, hv)))
                else:
                    front_a.append(sub.verts.new((-hv, py - ht, pu)))
                    front_b.append(sub.verts.new((hv, py - ht, pu)))
                    back_a.append(sub.verts.new((-hv, py + ht, pu)))
                    back_b.append(sub.verts.new((hv, py + ht, pu)))

            n_p = len(prof_u)
            for i in range(n_p - 1):
                sub.faces.new((front_a[i], front_a[i + 1], front_b[i + 1], front_b[i]))
                sub.faces.new((back_a[i + 1], back_a[i], back_b[i], back_b[i + 1]))
                sub.faces.new((front_a[i + 1], front_a[i], back_a[i], back_a[i + 1]))
                sub.faces.new((front_b[i], front_b[i + 1], back_b[i + 1], back_b[i]))
            sub.faces.new((front_a[0], front_b[0], back_b[0], back_a[0]))
            sub.faces.new((front_b[-1], front_a[-1], back_a[-1], back_b[-1]))
            bmesh.ops.recalc_face_normals(sub, faces=sub.faces[:])
            _merge_sub_bm(bm, sub, mat_idx=0)

            if has_frame and fw > 1e-4:
                _bm_add_box(bm, (0.0, 0.0, sz * 0.5 - fw * 0.5), (sx, sy, fw), bevel=bev_w * 0.5, mat_idx=sec_idx)
                _bm_add_box(bm, (0.0, 0.0, -sz * 0.5 + fw * 0.5), (sx, sy, fw), bevel=bev_w * 0.5, mat_idx=sec_idx)
                for side in (-1.0, 1.0):
                    _bm_add_box(bm, (side * (sx * 0.5 - fw * 0.5), 0.0, 0.0), (fw, sy, inner_z), bevel=bev_w * 0.5, mat_idx=sec_idx)

        elif shape == "i_beam":
            axis = str(part.get("axis") or "x").lower()
            if axis == "y":
                L, W, H = sy, sx, sz
            elif axis == "z":
                L, W, H = sz, sx, sy
            else:
                L, W, H = sx, sy, sz
            flange_t = max(0.012, min(0.30 * H, float(part.get("flange_ratio", 0.16)) * H))
            web_t = max(0.012, min(0.35 * W, float(part.get("web_ratio", 0.16)) * W))
            bolted = bool(part.get("bolted_ends", True))
            end_t = max(0.014, min(0.042, 0.04 * L)) if bolted else 0.0
            core_L = max(0.03, L - 2.0 * end_t)
            web_h = max(0.02, H - 2.0 * flange_t)

            _bm_add_box(bm, (0.0, 0.0, H * 0.5 - flange_t * 0.5), (core_L, W, flange_t), bevel=bev_w * 0.6, mat_idx=0)
            _bm_add_box(bm, (0.0, 0.0, -H * 0.5 + flange_t * 0.5), (core_L, W, flange_t), bevel=bev_w * 0.6, mat_idx=0)
            _bm_add_box(bm, (0.0, 0.0, 0.0), (core_L, web_t, web_h), bevel=0.0, mat_idx=0)

            n_gussets = max(2, min(10, int(part.get("gussets", 2))))
            gus_t = max(0.010, min(0.028, web_t * 0.85))
            gus_w = max(0.010, (W - web_t) * 0.46)
            for gi in range(n_gussets):
                if n_gussets == 2:
                    gx = (-0.5 + float(gi)) * (core_L - gus_t * 2.5)
                else:
                    gx = -core_L * 0.44 + (float(gi) / float(n_gussets - 1)) * (core_L * 0.88)
                for side in (-1.0, 1.0):
                    _bm_add_box(
                        bm,
                        (gx, side * (web_t * 0.5 + gus_w * 0.5), 0.0),
                        (gus_t, gus_w, web_h),
                        mat_idx=sec_idx,
                    )
            if bolted and end_t > 1e-4:
                for side in (-1.0, 1.0):
                    _bm_add_box(bm, (side * (L * 0.5 - end_t * 0.5), 0.0, 0.0), (end_t, W, H), bevel=bev_w * 0.5, mat_idx=sec_idx)
            _permute_bm_axes(bm, axis, canonical="x")

        elif shape == "truss_span":
            axis = str(part.get("axis") or "x").lower()
            if axis == "y":
                L, W, H = sy, sx, sz
            elif axis == "z":
                L, W, H = sz, sx, sy
            else:
                L, W, H = sx, sy, sz
            chord_t = float(part.get("chord_thickness") or max(0.020, min(0.075, 0.14 * min(W, H))))
            chord_t = min(chord_t, 0.32 * min(W, H))
            strut_t = float(part.get("strut_thickness") or (chord_t * 0.72))
            is_box = bool(part.get("double_sided", W >= chord_t * 2.2))
            bays = max(2, min(16, int(part.get("bays") or round(L / max(0.22, H * 1.05)))))

            y_offs = [-W * 0.5 + chord_t * 0.5, W * 0.5 - chord_t * 0.5] if is_box else [0.0]
            z_offs = [-H * 0.5 + chord_t * 0.5, H * 0.5 - chord_t * 0.5]

            for yo in y_offs:
                for zo in z_offs:
                    _bm_add_box(bm, (0.0, yo, zo), (L, chord_t, chord_t), bevel=bev_w * 0.5, mat_idx=0)

            span_eff = max(0.04, L - chord_t)
            x_stations = [-span_eff * 0.5 + span_eff * (float(bi) / float(bays)) for bi in range(bays + 1)]
            vert_h = max(0.02, H - 2.0 * chord_t)
            cross_w = max(0.02, W - 2.0 * chord_t)

            for xp in x_stations:
                for yo in y_offs:
                    _bm_add_box(bm, (xp, yo, 0.0), (strut_t, strut_t, vert_h), mat_idx=sec_idx)
                if is_box:
                    for zo in z_offs:
                        _bm_add_box(bm, (xp, 0.0, zo), (strut_t, cross_w, strut_t), mat_idx=sec_idx)

            z_lo, z_hi = z_offs[0], z_offs[1]
            for bi in range(bays):
                x0, x1 = x_stations[bi], x_stations[bi + 1]
                za, zb = (z_lo, z_hi) if (bi % 2 == 0) else (z_hi, z_lo)
                dx = x1 - x0
                dz = zb - za
                diag_len = math.hypot(dx, dz)
                pitch = math.atan2(dz, dx)
                mx = 0.5 * (x0 + x1)
                mz = 0.5 * (za + zb)
                for yo in y_offs:
                    _bm_add_box(
                        bm,
                        (mx, yo, mz),
                        (diag_len, strut_t * 0.88, strut_t * 0.88),
                        rot_euler=(0.0, -pitch, 0.0),
                        mat_idx=sec_idx,
                    )
            _permute_bm_axes(bm, axis, canonical="x")

        elif shape == "window_curtain_grid":
            cols = max(1, min(10, int(part.get("cols") or max(2, round(sx / 0.58)))))
            rows = max(1, min(8, int(part.get("rows") or max(1, round(sz / 0.65)))))
            fw = float(part.get("frame_width") or max(0.028, min(0.085, 0.065 * min(sx, sz))))
            fw = min(fw, 0.22 * min(sx, sz))
            mw = float(part.get("mullion_width") or (fw * 0.62))
            sill_h = min(fw * 0.90, 0.060)
            sill_proj = min(0.045, sy * 0.24)
            fd = max(0.02, sy - sill_proj)
            fy = sill_proj * 0.5

            _bm_add_box(bm, (0.0, fy, sz * 0.5 - fw * 0.5), (sx, fd, fw), bevel=bev_w * 0.6, mat_idx=0)
            _bm_add_box(bm, (0.0, 0.0, -sz * 0.5 + sill_h * 0.5), (sx, sy, sill_h), bevel=bev_w * 0.6, mat_idx=0)
            inner_h = max(0.02, sz - fw - sill_h)
            inner_cz = -sz * 0.5 + sill_h + inner_h * 0.5
            for side in (-1.0, 1.0):
                _bm_add_box(bm, (side * (sx * 0.5 - fw * 0.5), fy, inner_cz), (fw, fd, inner_h), bevel=bev_w * 0.6, mat_idx=0)

            glass_t = max(0.008, fd * 0.14)
            _bm_add_box(
                bm,
                (0.0, fy + fd * 0.24, inner_cz),
                (max(0.02, sx - 1.6 * fw), glass_t, inner_h + 0.15 * fw),
                mat_idx=sec_idx,
            )

            inner_w = max(0.02, sx - 2.0 * fw)
            mul_d = max(0.015, fd * 0.56)
            mul_y = fy - fd * 0.12
            for ci in range(1, cols):
                mx = -inner_w * 0.5 + inner_w * (float(ci) / float(cols))
                _bm_add_box(bm, (mx, mul_y, inner_cz), (mw, mul_d, inner_h), bevel=bev_w * 0.35, mat_idx=0)
            for ri in range(1, rows):
                mz = (-sz * 0.5 + sill_h) + inner_h * (float(ri) / float(rows))
                _bm_add_box(bm, (0.0, mul_y, mz), (inner_w, mul_d, mw), bevel=bev_w * 0.35, mat_idx=0)

        elif shape == "flanged_pipe":
            axis = str(part.get("axis") or "z").lower()
            if axis == "x":
                L, W, H = sx, sy, sz
            elif axis == "y":
                L, W, H = sy, sx, sz
            else:
                L, W, H = sz, sx, sy
            cross_min = min(W, H)
            pipe_r = float(part.get("pipe_radius") or (cross_min * 0.30))
            pipe_r = max(0.012, min(cross_min * 0.42, pipe_r))
            flange_r = min(cross_min * 0.49, pipe_r * 1.48)
            flange_t = max(0.018, min(0.055, pipe_r * 0.48))
            segs = max(8, min(20, int(part.get("segments", 14))))
            flange_count = max(2, min(10, int(part.get("flange_count") or (int(round(L / 0.85)) + 1))))
            bolts = max(0, min(10, int(part.get("bolts_per_flange", 6))))
            brackets = max(0, min(6, int(part.get("brackets", 2))))

            _bm_add_cylinder(bm, (0.0, 0.0, 0.0), pipe_r, L, segments=segs, axis="z", mat_idx=0)

            z_span = max(0.02, L - flange_t * 1.6)
            bolt_ring_r = 0.5 * (pipe_r + flange_r)
            bolt_r = max(0.004, min(0.014, (flange_r - pipe_r) * 0.25))
            for fi in range(flange_count):
                fz = -z_span * 0.5 + z_span * (float(fi) / float(max(1, flange_count - 1)))
                _bm_add_cylinder(
                    bm,
                    (0.0, 0.0, fz),
                    flange_r,
                    flange_t,
                    segments=segs,
                    axis="z",
                    bevel=bev_w * 0.4,
                    mat_idx=sec_idx,
                )
                for bi in range(bolts):
                    ang = math.tau * (float(bi) / float(bolts))
                    _bm_add_cylinder(
                        bm,
                        (math.cos(ang) * bolt_ring_r, math.sin(ang) * bolt_ring_r, fz),
                        bolt_r,
                        flange_t * 1.42,
                        segments=6,
                        axis="z",
                        mat_idx=sec_idx,
                    )

            if brackets > 0:
                neck_len = max(0.015, H * 0.48 - pipe_r)
                plate_t = max(0.012, flange_t * 0.45)
                for bi in range(brackets):
                    bz = -L * 0.34 + (float(bi) / float(max(1, brackets - 1))) * (L * 0.68) if brackets > 1 else 0.0
                    _bm_add_cylinder(bm, (0.0, 0.0, bz), pipe_r * 1.18, flange_t * 0.85, segments=segs, axis="z", mat_idx=sec_idx)
                    _bm_add_box(bm, (0.0, pipe_r + neck_len * 0.5, bz), (pipe_r * 0.75, neck_len, flange_t * 0.75), mat_idx=sec_idx)
                    _bm_add_box(bm, (0.0, H * 0.48 - plate_t * 0.5, bz), (flange_r * 1.65, plate_t, flange_t * 1.9), mat_idx=sec_idx)
            _permute_bm_axes(bm, axis, canonical="z")

        elif shape == "ladder_cage":
            lad_w = min(sx * 0.72, 0.56)
            rail_t = max(0.020, min(0.046, lad_w * 0.09))
            rail_d = rail_t * 1.35
            y_lad = sy * 0.34
            for side in (-1.0, 1.0):
                rx_pos = side * (lad_w * 0.5 - rail_t * 0.5)
                _bm_add_box(bm, (rx_pos, y_lad, 0.0), (rail_t, rail_d, sz), bevel=bev_w * 0.4, mat_idx=0)
                stand_len = max(0.015, sy * 0.5 - y_lad)
                for zf in (-0.42, 0.0, 0.42):
                    _bm_add_box(bm, (rx_pos, y_lad + stand_len * 0.5, zf * sz), (rail_t * 0.9, stand_len, rail_t * 1.4), mat_idx=0)

            n_rungs = max(3, min(20, int(part.get("rungs") or round(sz / 0.28))))
            rung_r = max(0.008, rail_t * 0.36)
            z_r0 = -sz * 0.5 + min(0.16, sz * 0.10)
            z_r1 = sz * 0.5 - min(0.16, sz * 0.10)
            for ri in range(n_rungs):
                rz = z_r0 + (z_r1 - z_r0) * (float(ri) / float(max(1, n_rungs - 1)))
                _bm_add_cylinder(bm, (0.0, y_lad, rz), rung_r, max(0.05, lad_w - rail_t), segments=8, axis="x", mat_idx=sec_idx)

            cage_start = max(0.0, min(0.75, float(part.get("cage_start_ratio", 0.26))))
            z_c0 = -sz * 0.5 + sz * cage_start
            z_c1 = sz * 0.5 - 0.03
            if z_c1 > z_c0 + 0.08:
                n_hoops = max(2, min(10, int(part.get("cage_hoops") or max(2, round((z_c1 - z_c0) / 0.52) + 1))))
                hoop_h = max(0.022, min(0.044, sz * 0.017))
                hoop_t = max(0.009, rail_t * 0.32)
                rx_c = sx * 0.48
                ry_c = max(0.08, y_lad + sy * 0.48)
                arc_segs = 10
                hoop_zs = [z_c0 + (z_c1 - z_c0) * (float(hi) / float(max(1, n_hoops - 1))) for hi in range(n_hoops)]
                for hz in hoop_zs:
                    pts_arc = []
                    for ai in range(arc_segs + 1):
                        ang = -math.pi * (float(ai) / float(arc_segs))
                        pts_arc.append((math.cos(ang) * rx_c, y_lad + math.sin(ang) * ry_c))
                    for ai in range(arc_segs):
                        p0, p1 = pts_arc[ai], pts_arc[ai + 1]
                        dx, dy = p1[0] - p0[0], p1[1] - p0[1]
                        seg_len = math.hypot(dx, dy) + hoop_t * 0.4
                        yaw = math.atan2(dy, dx)
                        _bm_add_box(
                            bm,
                            (0.5 * (p0[0] + p1[0]), 0.5 * (p0[1] + p1[1]), hz),
                            (seg_len, hoop_t, hoop_h),
                            rot_euler=(0.0, 0.0, yaw),
                            mat_idx=sec_idx,
                        )
                    for side in (-1.0, 1.0):
                        end_x = side * rx_c
                        rail_x = side * (lad_w * 0.5)
                        conn_w = abs(end_x - rail_x) + rail_t * 0.5
                        _bm_add_box(bm, (0.5 * (end_x + rail_x), y_lad, hz), (conn_w, hoop_t, hoop_h), mat_idx=sec_idx)

                n_straps = max(1, min(7, int(part.get("cage_straps", 3))))
                cage_h = z_c1 - z_c0 + hoop_h
                cage_cz = 0.5 * (z_c0 + z_c1)
                for si in range(n_straps):
                    ang = -math.pi * (float(si + 1) / float(n_straps + 1))
                    sx_p = math.cos(ang) * rx_c
                    sy_p = y_lad + math.sin(ang) * ry_c
                    _bm_add_box(
                        bm,
                        (sx_p, sy_p, cage_cz),
                        (hoop_h * 0.85, hoop_t * 1.1, cage_h),
                        rot_euler=(0.0, 0.0, ang + math.pi * 0.5),
                        mat_idx=sec_idx,
                    )

    def _resolve_secondary_mat_key(part: Dict[str, Any]) -> Optional[str]:
        for key in (
            "secondary_material",
            "glass_material",
            "slat_material",
            "fan_material",
            "grille_material",
            "frame_material",
            "gusset_material",
            "strut_material",
            "flange_material",
            "rung_material",
        ):
            val = part.get(key)
            if isinstance(val, str) and val.strip():
                return val.strip()
        return None

    def _build_primitive_mesh(
        part: Dict[str, Any],
        mesh_name: str,
        scale: Tuple[float, float, float] = (1.0, 1.0, 1.0),
        sec_idx: int = 0,
    ) -> Any:
        shape = str(part.get("shape") or "box").lower()
        me = bpy.data.meshes.new(mesh_name)
        bm = bmesh.new()

        if shape in COMPOUND_HARD_SURFACE_SHAPES:
            _build_compound_mesh_into_bm(bm, shape, part, scale, sec_idx=sec_idx)

        elif shape in {"box", "bevel_box", "wedge"}:
            bmesh.ops.create_cube(bm, size=1.0)
            taper_top = float(part.get("taper_top", 0.55 if shape == "wedge" else 1.0))
            taper_x = float(part.get("taper_x", taper_top))
            taper_y = float(part.get("taper_y", taper_top if shape != "wedge" else 1.0))
            taper_bot_x = float(part.get("taper_bot_x", 1.0))
            taper_bot_y = float(part.get("taper_bot_y", 1.0))
            shear_x = float(part.get("shear_x", 0.25 if shape == "wedge" else 0.0))
            shear_y = float(part.get("shear_y", 0.0))
            for v in bm.verts:
                if v.co.z > 0.0:
                    v.co.x = v.co.x * taper_x + shear_x
                    v.co.y = v.co.y * taper_y + shear_y
                else:
                    v.co.x *= taper_bot_x
                    v.co.y *= taper_bot_y

            world_dims = _bake_scale_into_bmesh(bm, scale)
            default_bev = 0.024 if shape == "bevel_box" else (0.020 if shape == "wedge" else 0.016)
            default_seg = 2 if shape == "bevel_box" else 1
            bevel, bevel_seg = resolve_hard_surface_bevel(
                part,
                world_dims,
                default_bevel=default_bev,
                default_segments=default_seg,
            )
            _apply_bevel(bm, bevel, bevel_seg)

            dome_z = float(part.get("dome_z", 0.0))
            if abs(dome_z) > 1e-4:
                hx = max(1e-4, abs(float(scale[0])) * 0.5)
                hy = max(1e-4, abs(float(scale[1])) * 0.5)
                sz_abs = abs(float(scale[2]))
                for v in bm.verts:
                    if v.co.z > 0.0:
                        r2 = min(1.0, (v.co.x / hx) ** 2 + (v.co.y / hy) ** 2)
                        v.co.z += dome_z * sz_abs * max(0.0, 1.0 - r2 * 0.65)

        elif shape == "cylinder":
            r_base = float(part.get("radius", 0.5))
            r1 = float(part.get("radius_bot", r_base))
            r2 = float(part.get("radius_top", r_base))
            depth = float(part.get("depth", 1.0))
            segs = max(6, int(part.get("segments", 18)))
            bmesh.ops.create_cone(
                bm,
                cap_ends=True,
                cap_tris=False,
                segments=segs,
                radius1=r1,
                radius2=r2,
                depth=depth,
            )
            axis = str(part.get("axis") or "z").lower()
            if axis == "x":
                bmesh.ops.rotate(bm, cent=(0, 0, 0), matrix=Matrix.Rotation(math.pi / 2.0, 3, "Y"), verts=bm.verts)
            elif axis == "y":
                bmesh.ops.rotate(bm, cent=(0, 0, 0), matrix=Matrix.Rotation(math.pi / 2.0, 3, "X"), verts=bm.verts)
            world_dims = _bake_scale_into_bmesh(bm, scale)
            bevel, bevel_seg = resolve_hard_surface_bevel(part, world_dims, default_bevel=0.014, default_segments=1)
            _apply_bevel(bm, bevel, bevel_seg)

        elif shape == "cone":
            r1 = float(part.get("radius1", part.get("radius_bot", 0.5)))
            r2 = float(part.get("radius2", part.get("radius_top", 0.0)))
            depth = float(part.get("depth", 1.0))
            segs = max(6, int(part.get("segments", 16)))
            bmesh.ops.create_cone(
                bm,
                cap_ends=True,
                cap_tris=False,
                segments=segs,
                radius1=r1,
                radius2=r2,
                depth=depth,
            )
            world_dims = _bake_scale_into_bmesh(bm, scale)
            if float(part.get("bevel", 0.0)) > 0.0:
                bevel, bevel_seg = resolve_hard_surface_bevel(part, world_dims, default_bevel=0.0, default_segments=1)
                _apply_bevel(bm, bevel, bevel_seg)

        elif shape == "capsule":
            radius = float(part.get("radius", 0.25))
            length = float(part.get("length", 1.0))
            taper_bot = float(part.get("taper_bot", 1.0))
            segs = max(8, int(part.get("segments", 16)))
            bmesh.ops.create_uvsphere(bm, u_segments=segs, v_segments=max(8, segs // 2), radius=radius)
            half_cyl = max(0.0, (length - 2.0 * radius) * 0.5)
            for v in bm.verts:
                if v.co.z >= 0.0:
                    v.co.z += half_cyl
                else:
                    v.co.z -= half_cyl
                    v.co.x *= taper_bot
                    v.co.y *= taper_bot
            axis = str(part.get("axis") or "z").lower()
            if axis == "x":
                bmesh.ops.rotate(bm, cent=(0, 0, 0), matrix=Matrix.Rotation(math.pi / 2.0, 3, "Y"), verts=bm.verts)
            elif axis == "y":
                bmesh.ops.rotate(bm, cent=(0, 0, 0), matrix=Matrix.Rotation(math.pi / 2.0, 3, "X"), verts=bm.verts)
            _bake_scale_into_bmesh(bm, scale)

        elif shape in {"sphere", "ellipsoid"}:
            u_seg = max(8, int(part.get("u_segments", 20)))
            v_seg = max(6, int(part.get("v_segments", 14)))
            rad = float(part.get("radius", 0.5))
            bmesh.ops.create_uvsphere(bm, u_segments=u_seg, v_segments=v_seg, radius=rad)
            radii = part.get("radii")
            if isinstance(radii, (list, tuple)) and len(radii) == 3:
                rx, ry, rz = float(radii[0]), float(radii[1]), float(radii[2])
                for v in bm.verts:
                    v.co.x *= rx / max(1e-4, rad)
                    v.co.y *= ry / max(1e-4, rad)
                    v.co.z *= rz / max(1e-4, rad)
            flat_bot = float(part.get("flatten_bottom", 0.0))
            flat_top = float(part.get("flatten_top", 0.0))
            pinch_x = float(part.get("pinch_x", 0.0))
            arch_z = float(part.get("arch_z", 0.0))
            noise_amp = float(part.get("noise_amp", 0.0))
            noise_freq = float(part.get("noise_freq", 3.0))
            noise_seed = int(part.get("noise_seed", 17))
            for v in bm.verts:
                if flat_bot > 0.0 and v.co.z < 0.0:
                    v.co.z *= (1.0 - max(0.0, min(0.95, flat_bot)))
                if flat_top > 0.0 and v.co.z > 0.0:
                    v.co.z *= (1.0 - max(0.0, min(0.95, flat_top)))
                if abs(pinch_x) > 1e-4:
                    t = max(0.0, min(1.0, (v.co.x / max(1e-4, rad)) * (1.0 if pinch_x > 0 else -1.0)))
                    s = 1.0 - abs(pinch_x) * 0.55 * t
                    v.co.y *= s
                    v.co.z *= s
                if abs(arch_z) > 1e-4:
                    xn = v.co.x / max(1e-4, rad)
                    v.co.z += arch_z * (1.0 - xn * xn)
                if noise_amp > 1e-5:
                    d = _hash_noise_3d(v.co.x * noise_freq, v.co.y * noise_freq, v.co.z * noise_freq, noise_seed)
                    v.co += v.co.normalized() * (d * noise_amp)
            _bake_scale_into_bmesh(bm, scale)

        elif shape == "torus":
            r_maj = float(part.get("major_radius", 0.42))
            r_min = float(part.get("minor_radius", 0.10))
            maj_seg = max(8, int(part.get("major_segments", 24)))
            min_seg = max(6, int(part.get("minor_segments", 12)))
            arc_deg = float(part.get("arc_deg", 360.0))
            closed = arc_deg >= 359.5
            n_rings = maj_seg if closed else maj_seg + 1
            rings: List[List[Any]] = []
            for i in range(n_rings):
                theta = math.radians(arc_deg) * (float(i) / float(maj_seg))
                ct, st = math.cos(theta), math.sin(theta)
                ring: List[Any] = []
                for j in range(min_seg):
                    phi = math.tau * (float(j) / float(min_seg))
                    cp, sp = math.cos(phi), math.sin(phi)
                    rr = r_maj + r_min * cp
                    ring.append(bm.verts.new((rr * ct, r_min * sp, rr * st)))
                rings.append(ring)
            ring_pairs = n_rings if closed else n_rings - 1
            for i in range(ring_pairs):
                r0 = rings[i]
                r1 = rings[(i + 1) % n_rings]
                for j in range(min_seg):
                    j2 = (j + 1) % min_seg
                    bm.faces.new((r0[j], r1[j], r1[j2], r0[j2]))
            if not closed:
                bm.faces.new(list(reversed(rings[0])))
                bm.faces.new(rings[-1])
            _bake_scale_into_bmesh(bm, scale)

        elif shape == "arch":
            r_mid = float(part.get("radius", 0.5))
            thick = float(part.get("thickness", 0.14))
            depth = float(part.get("depth", 0.35))
            arc_deg = max(15.0, min(360.0, float(part.get("arc_deg", 180.0))))
            segs = max(6, int(part.get("segments", 16)))
            r_in = max(0.02, r_mid - thick * 0.5)
            r_out = r_mid + thick * 0.5
            start_a = math.radians(90.0 - arc_deg * 0.5)
            pts_2d: List[Tuple[float, float]] = []
            for i in range(segs + 1):
                a = start_a + math.radians(arc_deg) * (float(i) / float(segs))
                pts_2d.append((math.cos(a) * r_out, math.sin(a) * r_out))
            for i in range(segs, -1, -1):
                a = start_a + math.radians(arc_deg) * (float(i) / float(segs))
                pts_2d.append((math.cos(a) * r_in, math.sin(a) * r_in))
            hy = depth * 0.5
            front_v = [bm.verts.new((px, -hy, pz)) for (px, pz) in pts_2d]
            back_v = [bm.verts.new((px, hy, pz)) for (px, pz) in pts_2d]
            n_p = len(pts_2d)
            for i in range(segs):
                i_out0, i_out1 = i, i + 1
                i_in0, i_in1 = n_p - 1 - i, n_p - 2 - i
                bm.faces.new((front_v[i_out0], front_v[i_out1], front_v[i_in1], front_v[i_in0]))
                bm.faces.new((back_v[i_in0], back_v[i_in1], back_v[i_out1], back_v[i_out0]))
                bm.faces.new((front_v[i_out0], back_v[i_out0], back_v[i_out1], front_v[i_out1]))
                bm.faces.new((front_v[i_in1], back_v[i_in1], back_v[i_in0], front_v[i_in0]))
            bm.faces.new((front_v[0], front_v[n_p - 1], back_v[n_p - 1], back_v[0]))
            bm.faces.new((front_v[segs], back_v[segs], back_v[segs + 1], front_v[segs + 1]))
            bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
            world_dims = _bake_scale_into_bmesh(bm, scale)
            bevel, bevel_seg = resolve_hard_surface_bevel(part, world_dims, default_bevel=0.014, default_segments=1)
            _apply_bevel(bm, bevel, bevel_seg)

        elif shape == "prism":
            profile = part.get("profile")
            depth = float(part.get("depth", 1.0))
            plane = str(part.get("plane") or "xz").lower()
            taper_back = float(part.get("taper_back", 1.0))
            if isinstance(profile, list) and len(profile) >= 3:
                pts = [(float(p[0]), float(p[1])) for p in profile]
            else:
                sides = max(3, int(part.get("sides", 3)))
                rad = float(part.get("radius", 0.5))
                pts = [
                    (math.cos(math.tau * i / sides + math.pi / 2.0) * rad, math.sin(math.tau * i / sides + math.pi / 2.0) * rad)
                    for i in range(sides)
                ]
            h_d = depth * 0.5
            if plane == "xy":
                f_verts = [bm.verts.new((u, v, -h_d)) for (u, v) in pts]
                b_verts = [bm.verts.new((u * taper_back, v * taper_back, h_d)) for (u, v) in pts]
            else:
                f_verts = [bm.verts.new((u, -h_d, v)) for (u, v) in pts]
                b_verts = [bm.verts.new((u * taper_back, h_d, v * taper_back)) for (u, v) in pts]
            bm.faces.new(f_verts)
            bm.faces.new(list(reversed(b_verts)))
            n_p = len(pts)
            for i in range(n_p):
                j = (i + 1) % n_p
                bm.faces.new((f_verts[i], f_verts[j], b_verts[j], b_verts[i]))
            bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
            world_dims = _bake_scale_into_bmesh(bm, scale)
            bevel, bevel_seg = resolve_hard_surface_bevel(part, world_dims, default_bevel=0.014, default_segments=1)
            _apply_bevel(bm, bevel, bevel_seg)

        elif shape == "tube":
            raw_pts = part.get("points") or [[0.0, 0.0, 0.0], [0.0, 0.0, 1.0]]
            pts_vec = [Vector((float(p[0]), float(p[1]), float(p[2]))) for p in raw_pts]
            sag = float(part.get("sag", 0.0))
            subdiv = int(part.get("subdivisions", 10 if abs(sag) > 1e-4 else 0))
            if len(pts_vec) == 2 and (subdiv > 1 or abs(sag) > 1e-4):
                n_s = max(2, subdiv)
                p0, p1 = pts_vec[0], pts_vec[1]
                pts_vec = []
                for i in range(n_s + 1):
                    t = float(i) / float(n_s)
                    p = p0.lerp(p1, t)
                    p.z -= math.sin(t * math.pi) * sag
                    pts_vec.append(p)
            r0 = float(part.get("radius", 0.04))
            r1 = float(part.get("radius_end", r0))
            segs = max(5, int(part.get("segments", 10)))
            rings = []
            n_pts = len(pts_vec)
            for i, p in enumerate(pts_vec):
                if i == 0:
                    tang = (pts_vec[1] - pts_vec[0]).normalized()
                elif i == n_pts - 1:
                    tang = (pts_vec[-1] - pts_vec[-2]).normalized()
                else:
                    tang = (pts_vec[i + 1] - pts_vec[i - 1]).normalized()
                if tang.length < 1e-6:
                    tang = Vector((0.0, 0.0, 1.0))
                up_ref = Vector((0.0, 1.0, 0.0)) if abs(tang.dot(Vector((0.0, 1.0, 0.0)))) < 0.92 else Vector((1.0, 0.0, 0.0))
                binorm = tang.cross(up_ref).normalized()
                norm = binorm.cross(tang).normalized()
                t = float(i) / float(max(1, n_pts - 1))
                rad = r0 + (r1 - r0) * t
                ring = []
                for j in range(segs):
                    ang = math.tau * (float(j) / float(segs))
                    offset = (binorm * math.cos(ang) + norm * math.sin(ang)) * rad
                    ring.append(bm.verts.new(p + offset))
                rings.append(ring)
            for i in range(len(rings) - 1):
                ra, rb = rings[i], rings[i + 1]
                for j in range(segs):
                    j2 = (j + 1) % segs
                    bm.faces.new((ra[j], rb[j], rb[j2], ra[j2]))
            if bool(part.get("cap_ends", True)) and len(rings) >= 2:
                bm.faces.new(list(reversed(rings[0])))
                bm.faces.new(rings[-1])
            bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
            _bake_scale_into_bmesh(bm, scale)

        else:
            bmesh.ops.create_cube(bm, size=1.0)
            _bake_scale_into_bmesh(bm, scale)

        smooth = bool(part.get("smooth", True))
        for f in bm.faces:
            f.smooth = smooth
        bm.to_mesh(me)
        bm.free()
        return me

    # ------------------------------------------------------------------
    # Expand `foliage_cluster` & Standard Parts into Blender Objects
    # ------------------------------------------------------------------
    mesh_records: List[Dict[str, Any]] = []
    normal_mat_cache: Dict[str, Any] = {}

    def _get_part_normal_material(part: Dict[str, Any], parent_group_id: Optional[str], default_center: Tuple[float, float, float], default_radii: Tuple[float, float, float]) -> Any:
        g_spec = group_specs.get(parent_group_id or "", {})
        s_blend = float(
            part.get("spherical_normal_blend")
            if part.get("spherical_normal_blend") is not None
            else (g_spec.get("spherical_normal_blend") or spec.get("spherical_normal_blend") or 0.0)
        )
        if s_blend <= 1e-4:
            return m_normal_default
        raw_c = part.get("normal_sphere_center") or g_spec.get("normal_sphere_center") or spec.get("normal_sphere_center")
        raw_r = part.get("normal_sphere_radius") or g_spec.get("normal_sphere_radius") or spec.get("normal_sphere_radius")
        center = (float(raw_c[0]), float(raw_c[1]), float(raw_c[2])) if isinstance(raw_c, (list, tuple)) and len(raw_c) == 3 else default_center
        if isinstance(raw_r, (list, tuple)) and len(raw_r) == 3:
            radii = (float(raw_r[0]), float(raw_r[1]), float(raw_r[2]))
        elif isinstance(raw_r, (int, float)):
            radii = (float(raw_r), float(raw_r), float(raw_r))
        else:
            radii = default_radii
        key = f"{s_blend:.3f}_{center[0]:.3f}_{center[1]:.3f}_{center[2]:.3f}_{radii[0]:.3f}_{radii[1]:.3f}_{radii[2]:.3f}"
        if key not in normal_mat_cache:
            normal_mat_cache[key] = make_normal_material(
                f"Mat_NormSph_{len(normal_mat_cache)}",
                convention,
                spherical_blend=s_blend,
                sphere_center=center,
                sphere_radii=radii,
            )
        return normal_mat_cache[key]

    def _register_mesh_obj(
        obj_name: str,
        mesh_data: Any,
        loc: Tuple[float, float, float],
        rot_deg: Tuple[float, float, float],
        scale: Tuple[float, float, float],
        parent_gid: Optional[str],
        alb_mat: Any,
        emi_mat: Optional[Any],
        norm_mat: Any,
        p_index: int,
        orm_mat: Any,
        tint_mask: float = 1.0,
        *,
        secondary_mats: Optional[Tuple[Any, Optional[Any], Any, float]] = None,
        is_organic: bool = False,
        smooth: bool = True,
        crease_angle_deg: float = HARD_SURFACE_CREASE_ANGLE_DEG,
    ) -> None:
        obj = bpy.data.objects.new(obj_name, mesh_data)
        bpy.context.collection.objects.link(obj)
        if parent_gid and parent_gid in groups_map:
            obj.parent = groups_map[parent_gid]
        obj.location = loc
        obj.rotation_euler = tuple(math.radians(a) for a in rot_deg)
        obj.scale = scale

        alb_mats = [alb_mat]
        emi_mats: List[Optional[Any]] = [emi_mat]
        orm_mats = [orm_mat]
        pd_mats = [get_part_depth_material(p_index, tint_mask)]
        if secondary_mats is not None:
            s_alb, s_emi, s_orm, s_tint = secondary_mats
            alb_mats.append(s_alb)
            emi_mats.append(s_emi)
            orm_mats.append(s_orm)
            pd_mats.append(get_part_depth_material(p_index + 1, s_tint))

        for am in alb_mats:
            obj.data.materials.append(am)

        if smooth and not is_organic:
            mod_es = obj.modifiers.new("HardSurfaceEdgeSplit", "EDGE_SPLIT")
            mod_es.use_edge_angle = True
            mod_es.split_angle = math.radians(float(crease_angle_deg))
            mod_es.use_edge_sharp = True
            mod_wn = obj.modifiers.new("HardSurfaceWeightedNormal", "WEIGHTED_NORMAL")
            mod_wn.weight = 50
            mod_wn.keep_sharp = True

        mesh_records.append({
            "obj": obj,
            "alb_mats": alb_mats,
            "emi_mats": emi_mats,
            "norm_mat": norm_mat,
            "orm_mats": orm_mats,
            "pd_mats": pd_mats,
        })

    def _expand_foliage_cluster(part: Dict[str, Any], base_part_idx: int) -> None:
        pid = str(part["id"])
        parent_gid = str(part["group"]) if part.get("group") else None
        rng = random.Random(int(part.get("seed", 101)))
        count = max(6, int(part.get("count", 42)))
        bounds = [float(v) for v in (part.get("bounds") or [0.85, 0.32, 0.65])]
        rx, ry, rz = bounds[0], bounds[1], bounds[2]
        base_loc = [float(v) for v in (part.get("loc") or [0.0, 0.0, rz])]
        shape_mode = str(part.get("shape_mode") or "canopy").lower()
        leaf_size = part.get("leaf_size") or [0.11, 0.22]
        l_min, l_max = float(leaf_size[0]), float(leaf_size[1])
        aspect = [float(v) for v in (part.get("leaf_aspect") or [1.28, 0.72, 0.85])]
        droop_deg = float(part.get("droop_deg", 20.0))
        tier_mats = [str(m) for m in (part.get("tier_materials") or [str(part.get("material"))])]
        light_bias = [float(v) for v in (part.get("light_bias") or [0.22, -0.35, 0.88])]
        lb_len = math.sqrt(sum(v * v for v in light_bias)) + 1e-6
        lb = [v / lb_len for v in light_bias]

        # Compute world-space cluster center & radii for spherical normal blending
        if parent_gid and parent_gid in groups_map:
            bpy.context.view_layer.update()
            g_mat = groups_map[parent_gid].matrix_world
            w_center = g_mat @ Vector(tuple(base_loc))
            w_center_t = (float(w_center.x), float(w_center.y), float(w_center.z))
        else:
            w_center_t = (base_loc[0], base_loc[1], base_loc[2])
        s_blend = float(part.get("spherical_normal_blend") if part.get("spherical_normal_blend") is not None else 0.78)
        part_for_norm = dict(part)
        part_for_norm["spherical_normal_blend"] = s_blend
        norm_mat = _get_part_normal_material(part_for_norm, parent_gid, w_center_t, (max(0.2, rx), max(0.2, ry), max(0.2, rz)))

        # Optional internal woody branches/vines
        stem_count = int(part.get("stems", 0))
        stem_mat_id = str(part.get("stem_material") or tier_mats[0])
        stem_alb = albedo_materials[stem_mat_id]
        for s_i in range(stem_count):
            t_x = (float(s_i) / float(max(1, stem_count - 1)) - 0.5) * 1.4 if stem_count > 1 else 0.0
            p_start = [base_loc[0] + t_x * rx * 0.4, base_loc[1] + ry * 0.25, base_loc[2] + (rz * 0.85 if shape_mode == "drape" else -rz * 0.85)]
            p_mid = [base_loc[0] + t_x * rx * 0.75 + rng.uniform(-0.08, 0.08), base_loc[1] + ry * 0.05, base_loc[2] + rng.uniform(-0.15, 0.15) * rz]
            p_end = [base_loc[0] + t_x * rx * 0.92 + rng.uniform(-0.1, 0.1), base_loc[1] - ry * 0.12, base_loc[2] + (-rz * 0.92 if shape_mode == "drape" else rz * 0.55)]
            stem_me = _build_primitive_mesh(
                {"shape": "tube", "points": [p_start, p_mid, p_end], "radius": 0.028, "radius_end": 0.012, "segments": 7, "organic": True},
                f"{pid}_stem_{s_i}_Mesh",
                scale=(1.0, 1.0, 1.0),
            )
            _register_mesh_obj(
                f"{pid}_stem_{s_i}",
                stem_me,
                (0.0, 0.0, 0.0),
                (0.0, 0.0, 0.0),
                (1.0, 1.0, 1.0),
                parent_gid,
                stem_alb,
                None,
                m_normal_default,
                base_part_idx,
                orm_materials[stem_mat_id],
                material_tint_masks.get(stem_mat_id, 1.0),
                is_organic=True,
            )

        # Generate deterministic sculpted leaf pods ordered across cluster volume
        # First lay down deep dark core pods, then mid-layer, then sunlit outer/upper tips
        pods_meta: List[Tuple[float, float, float, float, float]] = []
        for i in range(count):
            if shape_mode == "drape":
                # Dense top curtain tapering into hanging tendrils below
                u = rng.uniform(-1.0, 1.0)
                # Tendril envelope: 3-4 cascading curtains along X
                tendril_wave = 0.55 + 0.45 * math.cos(u * math.pi * 2.5 + float(part.get("seed", 101)) * 0.3)
                # Bias Z toward top with hanging tails down to -rz * tendril_wave
                v = 1.0 - (rng.random() ** 1.35) * (0.95 + 0.95 * tendril_wave)
                v = max(-1.0, min(1.0, v))
                lx = u * rx * (0.65 + 0.35 * max(0.0, (v + 1.0) * 0.5))
                lz = v * rz
                ly = rng.uniform(-0.85, 0.65) * ry * (0.55 + 0.45 * max(0.0, (v + 1.0) * 0.5))
            elif shape_mode == "creeping":
                # Spills across top rim and trails down front face
                u = rng.uniform(-1.0, 1.0)
                v = 1.0 - (rng.random() ** 1.5) * 1.95
                lx = u * rx
                lz = v * rz
                ly = -abs(rng.uniform(0.0, 0.85)) * ry + (0.25 * ry if v > 0.2 else -0.15 * ry)
            elif shape_mode == "bush":
                # Grounded rounded mound (flat base, dome top)
                ang = rng.uniform(0.0, math.tau)
                rad_f = rng.random() ** 0.55
                lx = math.cos(ang) * rad_f * rx
                ly = math.sin(ang) * rad_f * ry
                dome_h = math.sqrt(max(0.05, 1.0 - rad_f * rad_f * 0.72))
                lz = (rng.uniform(-0.85, 1.0) * dome_h) * rz
            else:
                # "canopy": lush multi-lobed bough silhouette
                # Create 3-4 overlapping sub-lobes so silhouette is organic, NOT an oval ball
                lobe_idx = i % 4
                lobe_centers = [(-0.48, -0.05, -0.08), (0.0, -0.12, 0.26), (0.50, -0.04, 0.04), (0.12, 0.15, -0.28)]
                lcx, lcy, lcz = lobe_centers[lobe_idx]
                ang = rng.uniform(0.0, math.tau)
                elev = rng.uniform(-0.85, 0.95)
                rad_f = (rng.random() ** 0.58) * 0.62
                lx = (lcx + math.cos(ang) * rad_f) * rx
                ly = (lcy + math.sin(ang) * rad_f * 0.9) * ry
                lz = (lcz + elev * 0.56) * rz

            # Exposure score in [0, 1] determines value tier (deep teal-black core -> sunlit moss-lime tips)
            nx = lx / max(0.05, rx)
            ny = ly / max(0.05, ry)
            nz = lz / max(0.05, rz)
            radial = min(1.0, math.sqrt(nx * nx + ny * ny * 0.6 + nz * nz))
            dir_score = nx * lb[0] + ny * lb[1] + nz * lb[2]
            exposure = max(0.0, min(1.0, 0.44 + 0.36 * dir_score + 0.22 * radial + rng.uniform(-0.12, 0.12)))
            pods_meta.append((lx, ly, lz, exposure, rng.uniform(l_min, l_max)))

        n_tiers = len(tier_mats)
        for idx_p, (lx, ly, lz, exposure, p_rad) in enumerate(pods_meta):
            t_idx = min(n_tiers - 1, max(0, int(exposure * n_tiers)))
            # Deeper background core pods slightly larger so cluster has zero pinholes
            size_boost = 1.22 if t_idx == 0 else (1.06 if t_idx == 1 else 0.92)
            pr = p_rad * size_boost
            leaf_pinch = float(part.get("leaf_pinch", 0.58))
            pod_scale = (pr * 2.0 * aspect[0], pr * 2.0 * aspect[1], pr * 2.0 * aspect[2])
            pod_me = _build_primitive_mesh(
                {
                    "shape": "ellipsoid",
                    "radius": 0.5,
                    "u_segments": 10,
                    "v_segments": 8,
                    "pinch_x": rng.choice([-leaf_pinch, leaf_pinch]),
                    "flatten_bottom": 0.24,
                    "noise_amp": 0.055,
                    "noise_freq": 4.6,
                    "noise_seed": int(part.get("seed", 101)) + idx_p * 13,
                    "organic": True,
                },
                f"{pid}_leaf_{idx_p}_Mesh",
                scale=pod_scale,
            )
            # Angle leaves outward & gently drooping
            rot_y = (lx / max(0.05, rx)) * droop_deg + rng.uniform(-16.0, 16.0)
            rot_x = rng.uniform(-18.0, 18.0) - (12.0 if shape_mode in {"drape", "creeping"} else 0.0)
            rot_z = rng.uniform(-24.0, 24.0)
            mat_id = tier_mats[t_idx]
            alb_m = albedo_materials[mat_id]
            emi_m = emission_materials.get(mat_id)
            # Group part_id by value tier so creases outline overlapping leaf clumps cleanly
            _register_mesh_obj(
                f"{pid}_leaf_{idx_p}",
                pod_me,
                (base_loc[0] + lx, base_loc[1] + ly, base_loc[2] + lz),
                (rot_x, rot_y, rot_z),
                (1.0, 1.0, 1.0),
                parent_gid,
                alb_m,
                emi_m,
                norm_mat,
                base_part_idx + t_idx,
                orm_materials[mat_id],
                material_tint_masks.get(mat_id, 1.0),
                is_organic=True,
            )

    def _expand_scatter(part: Dict[str, Any], base_part_idx: int) -> None:
        """
        Universal deterministic procedural micro-object scatter builder (`shape: "scatter"`).
        Distributes small geometric elements across `bounds` from an explicit `items` palette
        or `shapes`/`materials` lists, keeping every instance strictly deterministic via `seed`.
        """
        pid = str(part["id"])
        parent_gid = str(part["group"]) if part.get("group") else None
        rng = random.Random(int(part.get("seed", 404)))
        count = max(1, int(part.get("count", 24)))
        bounds = [float(v) for v in (part.get("bounds") or [1.2, 0.35, 0.12])]
        rx, ry, rz = bounds[0], bounds[1], bounds[2]
        base_loc = [float(v) for v in (part.get("loc") or [0.0, 0.0, 0.04])]
        ground_z = part.get("ground_z")
        items = part.get("items")
        if not isinstance(items, list) or not items:
            default_mat = str(part.get("material") or next(iter(albedo_materials.keys())))
            items = [{
                "shape": "ellipsoid",
                "material": default_mat,
                "scale_min": [0.06, 0.04, 0.03],
                "scale_max": [0.16, 0.10, 0.07],
                "flatten_bottom": 0.65,
                "noise_amp": 0.06,
            }]
        weights = [max(0.01, float(it.get("weight", 1.0))) for it in items]
        total_w = sum(weights)

        for idx_s in range(count):
            pick = rng.random() * total_w
            acc = 0.0
            chosen = items[-1]
            for it, wt in zip(items, weights):
                acc += wt
                if pick <= acc:
                    chosen = it
                    break

            lx = base_loc[0] + rng.uniform(-rx, rx)
            ly = base_loc[1] + rng.uniform(-ry, ry)
            s_min = [float(v) for v in (chosen.get("scale_min") or [0.05, 0.04, 0.03])]
            s_max = [float(v) for v in (chosen.get("scale_max") or [0.14, 0.09, 0.06])]
            sx = rng.uniform(s_min[0], s_max[0])
            sy = rng.uniform(s_min[1], s_max[1])
            sz = rng.uniform(s_min[2], s_max[2])
            if ground_z is not None:
                lz = float(ground_z) + sz * float(chosen.get("z_lift", 0.35)) + rng.uniform(0.0, max(0.0, rz))
            else:
                lz = base_loc[2] + rng.uniform(-rz, rz)

            rot_min = [float(v) for v in (chosen.get("rot_min") or [-12.0, -25.0, -35.0])]
            rot_max = [float(v) for v in (chosen.get("rot_max") or [12.0, 25.0, 35.0])]
            rot_deg = (
                rng.uniform(rot_min[0], rot_max[0]),
                rng.uniform(rot_min[1], rot_max[1]),
                rng.uniform(rot_min[2], rot_max[2]),
            )

            sub_spec = dict(chosen)
            sub_spec.setdefault("shape", "ellipsoid")
            if "noise_seed" not in sub_spec:
                sub_spec["noise_seed"] = int(part.get("seed", 404)) + idx_s * 17
            sec_key = _resolve_secondary_mat_key(sub_spec)
            sec_idx = 1 if (sec_key and sec_key in albedo_materials) else 0
            me = _build_primitive_mesh(sub_spec, f"{pid}_sc_{idx_s}_Mesh", scale=(sx, sy, sz), sec_idx=sec_idx)

            mat_key = str(chosen.get("material") or part.get("material") or next(iter(albedo_materials.keys())))
            alb_m = albedo_materials[mat_key]
            emi_m = emission_materials.get(mat_key)
            orm_m = orm_materials[mat_key]
            sec_tuple = (
                (
                    albedo_materials[sec_key],
                    emission_materials.get(sec_key),
                    orm_materials[sec_key],
                    material_tint_masks.get(sec_key, 1.0),
                )
                if (sec_idx == 1 and sec_key is not None)
                else None
            )
            norm_m = _get_part_normal_material(
                chosen,
                parent_gid,
                (lx, ly, lz),
                (max(0.08, sx * 0.5), max(0.08, sy * 0.5), max(0.08, sz * 0.5)),
            )
            _register_mesh_obj(
                f"{pid}_sc_{idx_s}",
                me,
                (lx, ly, lz),
                rot_deg,
                (1.0, 1.0, 1.0),
                parent_gid,
                alb_m,
                emi_m,
                norm_m,
                base_part_idx + (idx_s % 5),
                orm_m,
                material_tint_masks.get(mat_key, 1.0),
                secondary_mats=sec_tuple,
                is_organic=bool(sub_spec.get("organic", sub_spec["shape"] in {"ellipsoid", "sphere"})),
                smooth=bool(sub_spec.get("smooth", True)),
                crease_angle_deg=float(sub_spec.get("crease_angle_deg", HARD_SURFACE_CREASE_ANGLE_DEG)),
            )

    # Process all parts (with `"array"` repeater expansion)
    for p_ord, raw_part in enumerate(spec["parts"]):
        expanded_parts = expand_part_array(raw_part)
        for arr_i, part in enumerate(expanded_parts):
            shape = str(part.get("shape") or "box").lower()
            p_index = int(part.get("part_id") or (p_ord + 1)) + (arr_i % 4)
            if shape == "foliage_cluster":
                _expand_foliage_cluster(part, p_index)
                continue
            if shape == "scatter":
                _expand_scatter(part, p_index)
                continue

            pid = str(part["id"])
            parent_gid = str(part["group"]) if part.get("group") else None
            loc = tuple(float(v) for v in (part.get("loc") or [0.0, 0.0, 0.0]))
            rot_deg = tuple(float(a) for a in (part.get("rot_deg") or [0.0, 0.0, 0.0]))
            scale = tuple(float(v) for v in (part.get("scale") or [1.0, 1.0, 1.0]))

            mat_key = str(part["material"])
            alb_mat = albedo_materials[mat_key]
            orm_mat = orm_materials[mat_key]
            emi_key = part.get("emission")
            if emi_key is False:
                emi_mat = None
            elif isinstance(emi_key, str) and emi_key in albedo_materials:
                emi_mat = emission_materials.get(emi_key) or albedo_materials[emi_key]
            else:
                emi_mat = emission_materials.get(mat_key)

            sec_key = _resolve_secondary_mat_key(part)
            sec_idx = 1 if (sec_key and sec_key in albedo_materials) else 0
            sec_tuple = (
                (
                    albedo_materials[sec_key],
                    emission_materials.get(sec_key),
                    orm_materials[sec_key],
                    material_tint_masks.get(sec_key, 1.0),
                )
                if (sec_idx == 1 and sec_key is not None)
                else None
            )

            me = _build_primitive_mesh(part, f"{pid}_Mesh", scale=scale, sec_idx=sec_idx)

            norm_mat = _get_part_normal_material(
                part,
                parent_gid,
                (loc[0], loc[1], loc[2]),
                (max(0.15, abs(scale[0]) * 0.5), max(0.15, abs(scale[1]) * 0.5), max(0.15, abs(scale[2]) * 0.5)),
            )
            _register_mesh_obj(
                pid,
                me,
                loc,
                rot_deg,
                (1.0, 1.0, 1.0),
                parent_gid,
                alb_mat,
                emi_mat,
                norm_mat,
                p_index,
                orm_mat,
                material_tint_masks.get(mat_key, 1.0),
                secondary_mats=sec_tuple,
                is_organic=bool(part.get("organic", False)),
                smooth=bool(part.get("smooth", True)),
                crease_angle_deg=float(part.get("crease_angle_deg", HARD_SURFACE_CREASE_ANGLE_DEG)),
            )

    bpy.context.view_layer.update()

    # ------------------------------------------------------------------
    # Multi-Pass Orthographic Render (Albedo / Normal / Emission / Part-Depth)
    # ------------------------------------------------------------------
    def render_pass_bytes(tmp_png: Path, view_transform: str) -> bytearray:
        sc.view_settings.view_transform = view_transform
        sc.render.filepath = str(tmp_png)
        bpy.ops.render.render(write_still=True)
        img = bpy.data.images.load(str(tmp_png), check_existing=False)
        img.colorspace_settings.name = "Non-Color"
        px = img.pixels[:]
        bpy.data.images.remove(img)
        out = bytearray(width_px * height_px * 4)
        for y in range(height_px):
            src_y = height_px - 1 - y
            src_row = src_y * width_px * 4
            dst_row = y * width_px * 4
            for x in range(width_px * 4):
                v = px[src_row + x]
                out[dst_row + x] = 0 if v <= 0.0 else (255 if v >= 1.0 else int(round(v * 255.0)))
        return out

    def set_pass_materials(pass_mode: str) -> None:
        for rec in mesh_records:
            obj = rec["obj"]
            n_slots = len(rec["alb_mats"])
            for slot_i in range(n_slots):
                if pass_mode == "albedo":
                    mat_val = rec["alb_mats"][slot_i]
                elif pass_mode == "normal":
                    mat_val = rec["norm_mat"]
                elif pass_mode == "emission":
                    em = rec["emi_mats"][slot_i]
                    mat_val = em if em is not None else m_holdout
                elif pass_mode == "part_depth":
                    mat_val = rec["pd_mats"][slot_i]
                elif pass_mode == "orm":
                    mat_val = rec["orm_mats"][slot_i]
                else:
                    continue
                if slot_i < len(obj.data.materials):
                    obj.data.materials[slot_i] = mat_val
                else:
                    obj.data.materials.append(mat_val)

    with tempfile.TemporaryDirectory(prefix="ludus_blender_prop_") as tmp_dir:
        tmp_png = Path(tmp_dir) / "prop_pass.png"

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

    prop_alb, prop_nrm, prop_emi, prop_orm, metrics = _process_prop_passes(
        alb_raw,
        nrm_raw,
        emi_raw,
        pd_raw,
        width_px,
        height_px,
        outline_enabled=outline_enabled,
        outline_floor_rgb=outline_floor,
        outline_strength=outline_strength,
        interior_crease_darken=crease_darken,
        depth_crease_threshold=depth_thresh,
        palette_rgb=palette_rgb,
        palette_steps=palette_steps,
        orm_raw=orm_raw,
        orm_levels=orm_levels,
    )

    # Project optional declarative emitter sockets into orthographic sprite UV (u, v)
    projected_emitters: List[Dict[str, Any]] = []
    for em in (spec.get("emitters") or []):
        if not isinstance(em, dict):
            continue
        raw_pos = em.get("pos") or [0.0, 0.0, 0.0]
        p_vec = Vector((float(raw_pos[0]), float(raw_pos[1]), float(raw_pos[2])))
        raw_dir = em.get("dir")
        d_vec = Vector((float(raw_dir[0]), float(raw_dir[1]), float(raw_dir[2]))) if isinstance(raw_dir, (list, tuple)) and len(raw_dir) == 3 else None
        egid = em.get("group")
        if egid and str(egid) in groups_map:
            g_mat = groups_map[str(egid)].matrix_world
            w_pos = g_mat @ p_vec
            if d_vec is not None and d_vec.length > 1e-6:
                d_vec = (g_mat.to_3x3() @ d_vec).normalized()
        else:
            w_pos = p_vec
            if d_vec is not None and d_vec.length > 1e-6:
                d_vec = d_vec.normalized()
        co_ndc = world_to_camera_view(sc, cam_obj, w_pos)
        em_entry: Dict[str, Any] = {
            "id": str(em.get("id") or f"emitter_{len(projected_emitters)}"),
            "kind": str(em.get("kind") or "point"),
            "u": round(float(co_ndc.x), 4),
            "v": round(float(co_ndc.y), 4),
            "pos": [round(float(w_pos.x), 4), round(float(w_pos.y), 4), round(float(w_pos.z), 4)],
        }
        if d_vec is not None:
            em_entry["dir"] = [round(float(d_vec.x), 4), round(float(d_vec.y), 4), round(float(d_vec.z), 4)]
        for k_opt in ("cone_deg", "radius_m", "color", "intensity"):
            if em.get(k_opt) is not None:
                em_entry[k_opt] = em[k_opt]
        projected_emitters.append(em_entry)

    out_dir.mkdir(parents=True, exist_ok=True)
    albedo_path = out_dir / f"{name}_albedo.png"
    normal_path = out_dir / f"{name}_normal.png"
    emission_path = out_dir / f"{name}_emission.png"
    orm_path = out_dir / f"{name}_orm.png"
    manifest_path = out_dir / f"{name}_prop.json"

    _write_png_rgba(albedo_path, width_px, height_px, bytes(prop_alb))
    _write_png_rgba(normal_path, width_px, height_px, bytes(prop_nrm))
    _write_png_rgba(emission_path, width_px, height_px, bytes(prop_emi))
    if emit_orm:
        _write_png_rgba(orm_path, width_px, height_px, bytes(prop_orm))

    files_meta: Dict[str, str] = {
        "albedo": albedo_path.name,
        "normal": normal_path.name,
        "emission": emission_path.name,
    }
    if emit_orm:
        files_meta["orm"] = orm_path.name

    manifest: Dict[str, Any] = {
        "schema": "ludus.prop_asset.v1",
        "name": name,
        "spec_source": spec_path.name,
        "width_px": width_px,
        "height_px": height_px,
        "world_width_m": world_width_m,
        "world_height_m": world_height_m,
        "texel_density_tpm": texel_density_tpm,
        "anchor_y": anchor_y,
        "normal_convention": convention,
        "contact_ao_width_m": contact_ao_width_m,
        "files": files_meta,
        "metrics": metrics,
    }
    if projected_emitters:
        manifest["emitters"] = projected_emitters
    manifest_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    summary_out: Dict[str, Any] = {
        "ok": True,
        "name": name,
        "spec": str(spec_path),
        "albedo": str(albedo_path),
        "normal": str(normal_path),
        "emission": str(emission_path),
        "prop_json": str(manifest_path),
        "width_px": width_px,
        "height_px": height_px,
        "world_width_m": world_width_m,
        "world_height_m": world_height_m,
        "texel_density_tpm": texel_density_tpm,
        "normal_convention": convention,
        "metrics": metrics,
    }
    if emit_orm:
        summary_out["orm"] = str(orm_path)
    if projected_emitters:
        summary_out["emitters"] = projected_emitters
    return summary_out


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
        description="LUDUS-HARNESS v7.3 Universal Declarative Blender Multi-Channel 3D-to-Pixel Prop Foundry"
    )
    ap.add_argument("--spec", required=True, help="Path to declarative *.prop.json specification.")
    ap.add_argument("--out-dir", required=True, help="Output directory for albedo/normal/emission PNGs & prop JSON.")
    ap.add_argument("--name", default="", help="Optional asset stem override (defaults to spec.name).")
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
        raise FileNotFoundError(f"Prop spec not found: {spec_path}")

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
        if args.texel_density_tpm > 0:
            cmd.extend(["--texel-density-tpm", str(args.texel_density_tpm)])
        proc = subprocess.run(cmd, check=False)
        return proc.returncode

    summary = _run_blender_prop_bake(
        spec_path=spec_path,
        out_dir=Path(args.out_dir),
        name_override=args.name,
        convention=args.convention,
        tpm_override=args.texel_density_tpm,
    )
    print(json.dumps(summary, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
