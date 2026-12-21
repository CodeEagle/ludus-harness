#!/usr/bin/env python3
"""
LUDUS-HARNESS v4.3 — 2D Sprite Tangent-Space Normal Map Baker (`_n.png`)
(`foundry/sprite_normal_baker.py`)

Eliminates flat paper-doll 2D sprites and removes the temptation to paint cheap blown-out
`radialGradient` orbs over characters:
1. Auto-detects and bridges `Hugo-Dz/spritefusion-sprite-normals` CLI if installed on PATH.
2. Offline pure-NumPy deterministic fallback:
   - Computes an Alpha-Mask 2D Chamfer Distance Field (SDF bevel pillow heightfield) giving
     rounded 3D silhouette curvature along sprite boundaries.
   - Blends OKLab luminance `3x3` Scharr gradient micro-surface normals for armor/fabric detail.
   - Outputs standard tangent-space RGB normal map `baked_assets/<stem>_n.png` (preserving alpha).
"""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, Optional

import numpy as np
from PIL import Image

VERIFIERS_DIR = Path(__file__).resolve().parent.parent / "verifiers"
if str(VERIFIERS_DIR) not in sys.path:
    sys.path.insert(0, str(VERIFIERS_DIR))

from oklch_palette_engine import rgb_to_oklab


def _compute_alpha_sdf(alpha_mask: np.ndarray, max_bevel_px: int = 18) -> np.ndarray:
    """
    Fast two-pass 2D Chamfer distance transform inside `alpha_mask` (pure NumPy, zero scipy dependency).
    Returns normalized pillow heightfield in [0, 1].
    """
    h, w = alpha_mask.shape
    inf_val = float(max_bevel_px + 4)
    dist = np.where(alpha_mask, inf_val, 0.0).astype(np.float32)

    # Forward pass
    for y in range(1, h):
        d_up = dist[y - 1, :] + 1.0
        d_ul = np.concatenate(([inf_val], dist[y - 1, :-1] + 1.4142))
        d_ur = np.concatenate((dist[y - 1, 1:] + 1.4142, [inf_val]))
        dist[y, :] = np.minimum(dist[y, :], np.minimum(d_up, np.minimum(d_ul, d_ur)))
        # Horizontal left-to-right within row
        row = dist[y]
        for x in range(1, w):
            if row[x] > row[x - 1] + 1.0:
                row[x] = row[x - 1] + 1.0

    # Backward pass
    for y in range(h - 2, -1, -1):
        d_dn = dist[y + 1, :] + 1.0
        d_dl = np.concatenate(([inf_val], dist[y + 1, :-1] + 1.4142))
        d_dr = np.concatenate((dist[y + 1, 1:] + 1.4142, [inf_val]))
        dist[y, :] = np.minimum(dist[y, :], np.minimum(d_dn, np.minimum(d_dl, d_dr)))
        row = dist[y]
        for x in range(w - 2, -1, -1):
            if row[x] > row[x + 1] + 1.0:
                row[x] = row[x + 1] + 1.0

    # Spherical dome profile over bevel radius
    r = float(max(2, max_bevel_px))
    norm_d = np.clip(dist / r, 0.0, 1.0)
    # Smooth hemisphere bevel: sqrt(1 - (1 - d)^2)
    return np.sqrt(np.clip(1.0 - (1.0 - norm_d) ** 2, 0.0, 1.0)).astype(np.float32)


def _scharr_gradients(field: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    p = np.pad(field, 1, mode="edge")
    gx = (
        3.0 * p[:-2, 2:] + 10.0 * p[1:-1, 2:] + 3.0 * p[2:, 2:]
        - 3.0 * p[:-2, :-2] - 10.0 * p[1:-1, :-2] - 3.0 * p[2:, :-2]
    ) / 32.0
    gy = (
        3.0 * p[2:, :-2] + 10.0 * p[2:, 1:-1] + 3.0 * p[2:, 2:]
        - 3.0 * p[:-2, :-2] - 10.0 * p[:-2, 1:-1] - 3.0 * p[:-2, 2:]
    ) / 32.0
    return gx.astype(np.float32), gy.astype(np.float32)


def bake_sprite_normal_map(
    sprite_path: Path,
    out_normal_path: Optional[Path] = None,
    depth_strength: float = 1.6,
    detail_strength: float = 1.1,
    bevel_px: int = 16,
    convention: str = "opengl",
) -> Dict[str, Any]:
    """
    Generate a tangent-space 2D normal map `<stem>_n.png` for a sprite RGBA PNG.

    `convention`:
      - `"opengl"` (default, Y-up): top edges point +Y (G > 128), bottom edges point -Y (G < 128).
      - `"directx"` (Y-down): legacy inverted Y sign.
    """
    conv = str(convention or "opengl").strip().lower()
    if conv not in ("opengl", "directx"):
        raise ValueError(f"Unsupported normal convention '{convention}'; expected 'opengl' or 'directx'.")
    if not sprite_path.is_file():
        raise FileNotFoundError(f"Sprite not found: {sprite_path}")
    out_p = out_normal_path or sprite_path.with_name(f"{sprite_path.stem}_n.png")
    out_p.parent.mkdir(parents=True, exist_ok=True)

    # 1. Optional bridge to `Hugo-Dz/spritefusion-sprite-normals` CLI (OpenGL convention)
    cli_bin = shutil.which("spritefusion-sprite-normals") if conv == "opengl" else None
    if cli_bin:
        try:
            proc = subprocess.run(
                [cli_bin, "--input", str(sprite_path), "--output", str(out_p)],
                capture_output=True,
                text=True,
                timeout=30,
            )
            if proc.returncode == 0 and out_p.is_file():
                return {
                    "backend": "spritefusion-sprite-normals",
                    "sprite": str(sprite_path),
                    "normal_map": str(out_p),
                    "normal_convention": conv,
                }
        except Exception:
            pass

    # 2. Pure-NumPy deterministic SDF-bevel + OKLab Scharr normal baker
    im = Image.open(sprite_path).convert("RGBA")
    arr = np.array(im).astype(np.float32)
    rgb = arr[:, :, :3]
    alpha = arr[:, :, 3]
    fg_mask = alpha > 24.0

    sdf_height = _compute_alpha_sdf(fg_mask, max_bevel_px=bevel_px)
    ok_L = rgb_to_oklab(rgb)[:, :, 0]

    sdf_gx, sdf_gy = _scharr_gradients(sdf_height)
    det_gx, det_gy = _scharr_gradients(ok_L)

    nx = -(sdf_gx * float(depth_strength) + det_gx * float(detail_strength))
    if conv == "opengl":
        # OpenGL Y-up: top edges (sdf_gy > 0) point +Y (G > 128), bottom edges (sdf_gy < 0) point -Y (G < 128)
        ny = +(sdf_gy * float(depth_strength) + det_gy * float(detail_strength))
    else:
        # DirectX Y-down legacy sign
        ny = -(sdf_gy * float(depth_strength) + det_gy * float(detail_strength))
    nz = np.ones_like(nx, dtype=np.float32)

    inv_len = 1.0 / np.sqrt(nx * nx + ny * ny + nz * nz + 1e-8)
    nx *= inv_len
    ny *= inv_len
    nz *= inv_len

    # Flat default normal (0.5, 0.5, 1.0) outside sprite silhouette
    nx = np.where(fg_mask, nx, 0.0)
    ny = np.where(fg_mask, ny, 0.0)
    nz = np.where(fg_mask, nz, 1.0)

    out_r = np.clip(np.round((nx * 0.5 + 0.5) * 255.0), 0, 255)
    out_g = np.clip(np.round((ny * 0.5 + 0.5) * 255.0), 0, 255)
    out_b = np.clip(np.round((nz * 0.5 + 0.5) * 255.0), 0, 255)
    out_rgba = np.stack([out_r, out_g, out_b, alpha], axis=-1).astype(np.uint8)
    Image.fromarray(out_rgba, mode="RGBA").save(out_p, format="PNG")

    fg_xy_mag = float(np.mean(np.hypot(nx[fg_mask], ny[fg_mask]))) if np.any(fg_mask) else 0.0
    return {
        "backend": "numpy_sdf_oklab_scharr",
        "sprite": str(sprite_path),
        "normal_map": str(out_p),
        "normal_convention": conv,
        "width": im.width,
        "height": im.height,
        "fg_pixels": int(np.sum(fg_mask)),
        "mean_tangent_tilt": round(fg_xy_mag, 4),
    }


def main() -> int:
    ap = argparse.ArgumentParser(description="LUDUS-HARNESS v4.3 2D Sprite Normal Map Baker (_n.png)")
    ap.add_argument("--input", required=True, help="Input sprite RGBA PNG or directory")
    ap.add_argument("--out", default="", help="Output normal PNG path (single file mode)")
    ap.add_argument("--bevel-px", type=int, default=16)
    ap.add_argument("--convention", choices=("opengl", "directx"), default="opengl", help="Tangent-space normal Y convention (default: opengl)")
    args = ap.parse_args()

    inp = Path(args.input)
    if inp.is_dir():
        results = []
        for p in sorted(inp.glob("*.png")):
            if p.stem.endswith("_n") or "contact_sheet" in p.name.lower():
                continue
            results.append(bake_sprite_normal_map(p, bevel_px=args.bevel_px, convention=args.convention))
        print(json.dumps({"baked_count": len(results), "normal_convention": args.convention, "normals": results}, ensure_ascii=False, indent=2))
    else:
        res = bake_sprite_normal_map(
            inp,
            Path(args.out) if args.out else None,
            bevel_px=args.bevel_px,
            convention=args.convention,
        )
        print(json.dumps(res, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
