#!/usr/bin/env python3
"""
LUDUS-HARNESS v4.3 — 3D Hald-LUT Unified Environment Color Grading, Cinematic Hue-Shifting
& Troy Sobotka AgX Filmic Highlight Roll-Off Foundry (`foundry/lut_and_agx_foundry.py`)

Solves two chronic 2D/2.5D game Look-Dev defects:
1. "Cutout paper-doll lighting split" across multiple multimodal artworks -> unified via a
   Level-8 (512x512, 64^3) Hald-LUT derived from `ART_BIBLE.json` palette roles with cinematic
   Shadow-Cool / Highlight-Warm Hue-Shifting (auto-bridges `ozwaldorf/lutgen-rs` CLI if installed,
   otherwise uses pure-NumPy OKLab Shepard IDW + Split-Toning + Trilinear 3D LUT interpolation).
2. Blown-out RGB `(255,255,255)` yellow/white radial glow clipping -> Troy Sobotka AgX Log-Inset
   Matrix + Sigmoid Shoulder smoothly rolls highlights below `L <= 0.94` with filmic desaturation.
"""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

import numpy as np
from PIL import Image

VERIFIERS_DIR = Path(__file__).resolve().parent.parent / "verifiers"
if str(VERIFIERS_DIR) not in sys.path:
    sys.path.insert(0, str(VERIFIERS_DIR))

from oklch_palette_engine import (
    linear_to_srgb,
    oklab_to_rgb,
    parse_hex_rgb,
    rgb_to_oklab,
    srgb_to_linear,
)

# Troy Sobotka AgX Inset & Outset Matrices (approximated for linear sRGB working space)
_AGX_INSET_MATRIX = np.array(
    [
        [0.842479062253094, 0.0784335999999992, 0.0792237451477643],
        [0.0423282422610123, 0.878468636469772, 0.0791661274605434],
        [0.0423756549057051, 0.0784336, 0.879142973793104],
    ],
    dtype=np.float32,
)

_AGX_OUTSET_MATRIX = np.array(
    [
        [1.19687900512017, -0.0980208811401368, -0.0990297440797205],
        [-0.0528968517574562, 1.15190312990417, -0.0989611768448433],
        [-0.0529716355144438, -0.0980434501171241, 1.15107367264116],
    ],
    dtype=np.float32,
)


def apply_agx_filmic_tonemap_rgb(rgb_255: np.ndarray, exposure: float = 1.0, shoulder_cap: float = 0.94) -> np.ndarray:
    """
    Pure-NumPy Troy Sobotka AgX Filmic Log-Inset + Sigmoid Shoulder highlight roll-off.
    Preserves midtone richness while smoothly compressing bright highlights into <= shoulder_cap
    with natural filmic highlight desaturation (zero hard RGB clipping).
    """
    lin = srgb_to_linear(np.asarray(rgb_255, dtype=np.float32) / 255.0) * float(exposure)
    # Apply AgX inset matrix (rotates primaries inward for smooth highlight hue-pathing)
    inset = np.tensordot(lin, _AGX_INSET_MATRIX.T, axes=1)
    inset = np.maximum(inset, 1e-6)

    # Log2 encoding in [-10.0, +4.0] dynamic range
    min_ev, max_ev = -10.0, 4.0
    log_v = np.clip((np.log2(inset) - min_ev) / (max_ev - min_ev), 0.0, 1.0)

    # 6th-order AgX default contrast sigmoid polynomial
    x = log_v
    x2 = x * x
    x4 = x2 * x2
    curved = (
        +15.5 * x4 * x2
        - 40.14 * x4 * x
        + 31.96 * x4
        - 6.868 * x2 * x
        + 0.4298 * x2
        + 0.1191 * x
        - 0.00232
    )
    curved = np.clip(curved, 0.0, 1.0)

    # Apply outset matrix and smooth shoulder cap
    out_lin = np.tensordot(curved, _AGX_OUTSET_MATRIX.T, axes=1)
    out_lin = np.clip(out_lin, 0.0, 1.0)
    # Soft-knee shoulder compression so highlights gracefully roll below `shoulder_cap`
    srgb = linear_to_srgb(out_lin)
    srgb = np.where(
        srgb > 0.78,
        0.78 + (shoulder_cap - 0.78) * np.tanh((srgb - 0.78) / max(0.08, 1.0 - 0.78)),
        srgb,
    )
    return np.clip(srgb * 255.0, 0.0, 255.0).astype(np.float32)


def _extract_palette_rgb_from_art_bible(art_bible: Dict[str, Any]) -> Dict[str, np.ndarray]:
    roles = art_bible.get("palette_roles") or {}
    out: Dict[str, np.ndarray] = {}
    for k, v in roles.items():
        hx = v.get("hex") if isinstance(v, dict) else v
        rgb = parse_hex_rgb(str(hx or ""))
        if rgb:
            out[k] = np.array(rgb, dtype=np.float32)
    return out


def generate_hald_lut_from_art_bible(
    art_bible: Dict[str, Any],
    out_lut_path: Path,
    level: int = 8,
    hue_shift_strength: float = 0.22,
    palette_pull_strength: float = 0.26,
    enable_agx_shoulder: bool = True,
) -> Dict[str, Any]:
    """
    Generate a standard Level-N Hald CLUT PNG (level=8 => 512x512 encoding a 64^3 RGB cube).
    Bridges `ozwaldorf/lutgen-rs` CLI automatically if detected on PATH; otherwise executes
    deterministic pure-NumPy OKLab Shepard IDW palette harmony + shadow/highlight Hue-Shifting
    + AgX filmic shoulder.
    """
    out_lut_path.parent.mkdir(parents=True, exist_ok=True)
    role_rgbs = _extract_palette_rgb_from_art_bible(art_bible)
    hex_list: List[str] = []
    for k, v in (art_bible.get("palette_roles") or {}).items():
        hx = v.get("hex") if isinstance(v, dict) else v
        if isinstance(hx, str) and parse_hex_rgb(hx):
            hex_list.append(hx.strip().lstrip("#"))

    lutgen_bin = shutil.which("lutgen")
    if lutgen_bin and len(hex_list) >= 3:
        cmd = [lutgen_bin, "generate", "--level", str(level), "-o", str(out_lut_path), "--", *hex_list]
        try:
            proc = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
            if proc.returncode == 0 and out_lut_path.is_file():
                return {
                    "backend": "lutgen-rs",
                    "lut_path": str(out_lut_path),
                    "level": level,
                    "cube_size": level * level,
                    "image_size": [level**3, level**3],
                    "palette_hexes": hex_list,
                }
        except Exception:
            pass

    # Pure-NumPy deterministic Hald CLUT generator (level=8 -> cube_size=64, image 512x512)
    cube_n = level * level
    side = level * level * level
    # Build identity 3D cube in standard Hald layout: B slowest, G middle, R fastest
    axis = np.linspace(0.0, 255.0, cube_n, dtype=np.float32)
    bb, gg, rr = np.meshgrid(axis, axis, axis, indexing="ij")
    identity_rgb = np.stack([rr, gg, bb], axis=-1).reshape(-1, 3)

    # 1. OKLab Shepard inverse-distance-weighted gentle pull toward ART_BIBLE palette
    lab = rgb_to_oklab(identity_rgb)
    if len(role_rgbs) >= 2 and palette_pull_strength > 0.0:
        pal_arr = np.stack(list(role_rgbs.values()), axis=0)
        pal_lab = rgb_to_oklab(pal_arr)
        # Compute weights in chunks to keep RAM tiny
        out_lab = lab.copy()
        chunk = 16384
        for start in range(0, len(lab), chunk):
            sub = lab[start : start + chunk]
            diff = sub[:, None, :] - pal_lab[None, :, :]
            dist2 = np.sum(diff * diff, axis=2) + 0.035
            w = 1.0 / (dist2 * dist2)
            w /= np.sum(w, axis=1, keepdims=True)
            attracted = np.matmul(w, pal_lab)
            # Pull chroma (a, b) softly while preserving perceptual luminance L
            out_lab[start : start + chunk, 1:] = (
                (1.0 - palette_pull_strength) * sub[:, 1:] + palette_pull_strength * attracted[:, 1:]
            )
        lab = out_lab

    # 2. Cinematic Hue-Shifting (Split-Toning): cool shadows toward backdrop_base, warm highlights toward warm gold/accent
    shadow_rgb = role_rgbs.get("backdrop_base", np.array([22.0, 32.0, 56.0], dtype=np.float32))
    highlight_rgb = role_rgbs.get("interactive_glow", np.array([240.0, 200.0, 130.0], dtype=np.float32))
    shadow_lab = rgb_to_oklab(shadow_rgb[None, :])[0]
    highlight_lab = rgb_to_oklab(highlight_rgb[None, :])[0]

    L_norm = np.clip(lab[:, 0], 0.0, 1.0)
    shadow_w = np.clip((0.45 - L_norm) / 0.45, 0.0, 1.0) ** 1.5 * hue_shift_strength
    high_w = np.clip((L_norm - 0.58) / 0.42, 0.0, 1.0) ** 1.5 * (hue_shift_strength * 0.75)

    lab[:, 1] = lab[:, 1] + shadow_w * (shadow_lab[1] - lab[:, 1]) + high_w * (highlight_lab[1] - lab[:, 1])
    lab[:, 2] = lab[:, 2] + shadow_w * (shadow_lab[2] - lab[:, 2]) + high_w * (highlight_lab[2] - lab[:, 2])

    graded_rgb = oklab_to_rgb(lab)
    if enable_agx_shoulder:
        # Gentle AgX highlight rolloff ONLY on extreme top-end (L > 0.72) so metallic speculars & emissives stay crisp
        agx_rgb = apply_agx_filmic_tonemap_rgb(graded_rgb, exposure=1.08, shoulder_cap=0.96)
        hi_blend = np.clip((L_norm - 0.72) / 0.28, 0.0, 1.0)[:, None] * 0.48
        graded_rgb = (1.0 - hi_blend) * graded_rgb + hi_blend * agx_rgb

    lut_img = np.clip(np.round(graded_rgb), 0, 255).astype(np.uint8).reshape(side, side, 3)
    Image.fromarray(lut_img, mode="RGB").save(out_lut_path, format="PNG")
    return {
        "backend": "numpy_oklab_shepard_agx",
        "lut_path": str(out_lut_path),
        "level": level,
        "cube_size": cube_n,
        "image_size": [side, side],
        "palette_hexes": hex_list,
    }


def apply_hald_lut_and_agx(
    image_path: Path,
    lut_path: Path,
    out_path: Path,
    strength: float = 1.0,
    shadow_tint_weight: float = 0.40,
    is_sprite: bool = False,
    apply_agx: bool = True,
) -> Dict[str, Any]:
    """
    Apply a Level-N Hald CLUT PNG to a backdrop (`is_sprite=False`, full strength) or
    foreground sprite (`is_sprite=True`, shadow-weighted atmospheric integration preserving
    high-chroma focal highlights & RGBA alpha).
    """
    out_path.parent.mkdir(parents=True, exist_ok=True)
    im = Image.open(image_path).convert("RGBA")
    arr = np.array(im).astype(np.float32)
    rgb = arr[:, :, :3]
    alpha = arr[:, :, 3]

    lut_im = Image.open(lut_path).convert("RGB")
    lut_arr = np.array(lut_im).astype(np.float32)
    side = lut_arr.shape[0]
    level = int(round(side ** (1.0 / 3.0)))
    cube_n = level * level
    cube = lut_arr.reshape(cube_n, cube_n, cube_n, 3)  # indexed [b, g, r]

    # Trilinear interpolation in 3D LUT cube
    coords = np.clip(rgb / 255.0, 0.0, 1.0) * float(cube_n - 1)
    r0 = np.floor(coords[:, :, 0]).astype(np.int32)
    g0 = np.floor(coords[:, :, 1]).astype(np.int32)
    b0 = np.floor(coords[:, :, 2]).astype(np.int32)
    r1 = np.minimum(r0 + 1, cube_n - 1)
    g1 = np.minimum(g0 + 1, cube_n - 1)
    b1 = np.minimum(b0 + 1, cube_n - 1)

    fr = (coords[:, :, 0] - r0)[:, :, None]
    fg = (coords[:, :, 1] - g0)[:, :, None]
    fb = (coords[:, :, 2] - b0)[:, :, None]

    c000 = cube[b0, g0, r0]
    c001 = cube[b0, g0, r1]
    c010 = cube[b0, g1, r0]
    c011 = cube[b0, g1, r1]
    c100 = cube[b1, g0, r0]
    c101 = cube[b1, g0, r1]
    c110 = cube[b1, g1, r0]
    c111 = cube[b1, g1, r1]

    c00 = c000 * (1.0 - fr) + c001 * fr
    c01 = c010 * (1.0 - fr) + c011 * fr
    c10 = c100 * (1.0 - fr) + c101 * fr
    c11 = c110 * (1.0 - fr) + c111 * fr
    c0 = c00 * (1.0 - fg) + c01 * fg
    c1 = c10 * (1.0 - fg) + c11 * fg
    graded = c0 * (1.0 - fb) + c1 * fb

    # v4.3.2: Avoid double-AgX mud crushing! Only apply subtle highlight shoulder on backdrops;
    # on sprites, protect metallic specular peaks and glowing emissive cores (cockpits, reactors, thrusters).
    if apply_agx and not is_sprite:
        graded = 0.80 * graded + 0.20 * apply_agx_filmic_tonemap_rgb(graded, exposure=1.06, shoulder_cap=0.96)

    if is_sprite:
        # Compute OKLab L & Chroma C to protect metallic speculars (L > 0.70) & emissive glows (C > 0.11 & L > 0.50)
        lab_px = rgb_to_oklab(rgb)
        L = lab_px[:, :, 0]
        C = np.sqrt(lab_px[:, :, 1] ** 2 + lab_px[:, :, 2] ** 2)
        spec_protect = np.clip((0.76 - L) / 0.34, 0.0, 1.0)
        emissive_protect = 1.0 - np.clip((C - 0.10) / 0.10, 0.0, 1.0) * np.clip((L - 0.46) / 0.22, 0.0, 1.0)
        w_map = np.clip(shadow_tint_weight * 0.65 * spec_protect * emissive_protect, 0.0, 0.28) * float(strength)
        final_rgb = (1.0 - w_map[:, :, None]) * rgb + w_map[:, :, None] * graded
    else:
        w = float(np.clip(strength, 0.0, 1.0))
        final_rgb = (1.0 - w) * rgb + w * graded

    out_rgba = np.concatenate([np.clip(np.round(final_rgb), 0, 255), alpha[:, :, None]], axis=2).astype(np.uint8)
    Image.fromarray(out_rgba, mode="RGBA").save(out_path, format="PNG")
    return {
        "input": str(image_path),
        "output": str(out_path),
        "lut": str(lut_path),
        "is_sprite": is_sprite,
        "peak_luma_after": round(
            float(np.max(0.2126 * final_rgb[:, :, 0] + 0.7152 * final_rgb[:, :, 1] + 0.0722 * final_rgb[:, :, 2])), 2
        ),
    }


def main() -> int:
    ap = argparse.ArgumentParser(description="LUDUS-HARNESS v4.3 3D Hald-LUT & AgX Filmic Foundry")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p_gen = sub.add_parser("generate-lut")
    p_gen.add_argument("--art-bible", required=True)
    p_gen.add_argument("--out", required=True)
    p_gen.add_argument("--level", type=int, default=8)

    p_app = sub.add_parser("apply")
    p_app.add_argument("--input", required=True)
    p_app.add_argument("--lut", required=True)
    p_app.add_argument("--out", required=True)
    p_app.add_argument("--sprite", action="store_true")
    p_app.add_argument("--strength", type=float, default=1.0)

    args = ap.parse_args()
    if args.cmd == "generate-lut":
        bible = json.loads(Path(args.art_bible).read_text(encoding="utf-8"))
        res = generate_hald_lut_from_art_bible(bible, Path(args.out), level=args.level)
    else:
        res = apply_hald_lut_and_agx(
            Path(args.input),
            Path(args.lut),
            Path(args.out),
            strength=args.strength,
            is_sprite=args.sprite,
        )
    print(json.dumps(res, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
