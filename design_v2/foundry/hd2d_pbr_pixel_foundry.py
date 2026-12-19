#!/usr/bin/env python3
"""
LUDUS-HARNESS v7.0 — Universal HD-2D Pixel-Art PBR Map Foundry
(`foundry/hd2d_pbr_pixel_foundry.py`)

Converts ANY crisp artist-painted pixel-art albedo texture into an Octopath-grade
pixel-aligned PBR texture set for Godot 4 & Blender 5.x:
  1. `<name>.png`           — crisp nearest-neighbor quantized seamless albedo (`--size 256`)
  2. `<name>_normal.png`    — tangent-space OpenGL normal map (`RGB`) so 3D lanterns rake across
                              every cobblestone bevel, mortar crevice, timber grain, and roof tile!
  3. `<name>_roughness.png` — selective wetness roughness map (dry matte `0.82..0.95` + optional
                              rain-puddle mirror pockets `0.16..0.30` via `--wetness 0.0..1.0`)!
  4. `<name>_ao.png`        — crevice ambient occlusion map accentuating dark stone/tile joints.

100% pure Pillow + NumPy, zero ML dependencies, strictly universal across all Track-D HD-2D games.
"""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
from typing import Any, Dict, List, Optional

import numpy as np
from PIL import Image


def _make_tileable(arr: np.ndarray, margin_frac: float = 0.10) -> np.ndarray:
    """Subtle mirror-free border crossfade ensuring seamless UV tiling without visible seams."""
    h, w = arr.shape[:2]
    m = max(4, int(round(min(h, w) * margin_frac)))
    out = arr.astype(np.float32).copy()
    # Horizontal wrap blend across right->left seam
    t_x = np.linspace(0.0, 1.0, m, dtype=np.float32)[None, :, None]
    left = out[:, :m, :].copy()
    right = out[:, w - m :, :].copy()
    out[:, :m, :] = left * t_x + right * (1.0 - t_x)
    # Vertical wrap blend across bottom->top seam
    t_y = np.linspace(0.0, 1.0, m, dtype=np.float32)[:, None, None]
    top = out[:m, :, :].copy()
    bot = out[h - m :, :, :].copy()
    out[:m, :, :] = top * t_y + bot * (1.0 - t_y)
    return np.clip(out, 0.0, 255.0).astype(np.uint8)


def _quantize_pixel_albedo(im: Image.Image, target_size: int, palette_colors: int = 48) -> np.ndarray:
    """Downsamples to authentic Octopath pixel-tile density while preserving crisp pixel clusters."""
    rgb = im.convert("RGB")
    # Crisp box-average downsample to native pixel-art tile size (256px)
    small = rgb.resize((target_size, target_size), Image.Resampling.BOX)
    if palette_colors > 0:
        q = small.quantize(colors=palette_colors, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE).convert("RGB")
        arr = np.asarray(q, dtype=np.uint8)
    else:
        arr = np.asarray(small, dtype=np.uint8)
    return _make_tileable(arr, margin_frac=0.06)


def _compute_height_from_albedo(rgb: np.ndarray) -> np.ndarray:
    """Derives normalized 0..1 micro-relief height field from pixel luminance with crevice emphasis."""
    f = rgb.astype(np.float32) / 255.0
    lum = 0.299 * f[..., 0] + 0.587 * f[..., 1] + 0.114 * f[..., 2]
    # Normalize contrast gently so deep mortar cracks sink cleanly to 0.0 and stone bevels rise to 1.0
    lo, hi = float(np.percentile(lum, 3)), float(np.percentile(lum, 97))
    span = max(0.08, hi - lo)
    h = np.clip((lum - lo) / span, 0.0, 1.0)
    return h


def _compute_normal_map(height: np.ndarray, strength: float = 2.4) -> np.ndarray:
    """Wrap-aware Sobel tangent-space OpenGL normal map (R=+X, G=+Y, B=+Z)."""
    h_u = np.roll(height, -1, axis=0)
    h_d = np.roll(height, 1, axis=0)
    h_l = np.roll(height, 1, axis=1)
    h_r = np.roll(height, -1, axis=1)
    h_ul = np.roll(h_u, 1, axis=1)
    h_ur = np.roll(h_u, -1, axis=1)
    h_dl = np.roll(h_d, 1, axis=1)
    h_dr = np.roll(h_d, -1, axis=1)

    gx = (h_ur + 2.0 * h_r + h_dr) - (h_ul + 2.0 * h_l + h_dl)
    gy = (h_dl + 2.0 * h_d + h_dr) - (h_ul + 2.0 * h_u + h_ur)

    nx = -gx * float(strength)
    ny = -gy * float(strength)
    nz = np.ones_like(nx, dtype=np.float32)
    inv_len = 1.0 / np.sqrt(nx * nx + ny * ny + nz * nz + 1e-8)
    nx *= inv_len
    ny *= inv_len
    nz *= inv_len

    out = np.zeros((height.shape[0], height.shape[1], 3), dtype=np.uint8)
    out[..., 0] = np.clip((nx * 0.5 + 0.5) * 255.0, 0, 255).astype(np.uint8)
    out[..., 1] = np.clip((ny * 0.5 + 0.5) * 255.0, 0, 255).astype(np.uint8)
    out[..., 2] = np.clip((nz * 0.5 + 0.5) * 255.0, 0, 255).astype(np.uint8)
    return out


def _periodic_puddle_mask(size: int, seed: int = 17) -> np.ndarray:
    """Generates a seamless periodic multi-octave organic rain-puddle mask in 0..1."""
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32)
    u = (xx / float(size)) * 2.0 * math.pi
    v = (yy / float(size)) * 2.0 * math.pi
    rng = np.random.default_rng(seed)
    field = np.zeros((size, size), dtype=np.float32)
    for freq, amp in ((1, 0.45), (2, 0.30), (3, 0.15), (5, 0.10)):
        px = float(rng.uniform(0.0, 2.0 * math.pi))
        py = float(rng.uniform(0.0, 2.0 * math.pi))
        field += amp * np.sin(u * freq + px) * np.cos(v * freq + py)
        field += (amp * 0.6) * np.cos((u + v) * freq + px * 0.7)
    lo, hi = float(field.min()), float(field.max())
    return np.clip((field - lo) / max(1e-5, hi - lo), 0.0, 1.0)


def _compute_roughness_map(
    height: np.ndarray,
    base_roughness: float = 0.88,
    wetness: float = 0.0,
    seed: int = 17,
) -> np.ndarray:
    """
    Selective wetness roughness map:
    - Crevices stay rough/dark; worn stone crests get subtle matte specular variation.
    - When `wetness > 0`, organic rain puddles drop to smooth mirror-like sheen (`0.16..0.28`)
      while dry surrounding masonry remains tactile matte (`0.82..0.94`), creating iconic
      Octopath rainy lantern reflections on dark flagstones!
    """
    # Dry tactile variation: crevices rougher (+0.07), raised worn edges slightly smoother (-0.06)
    rough = np.clip(base_roughness + (0.5 - height) * 0.14, 0.65, 0.98)
    if wetness > 0.01:
        puddles = _periodic_puddle_mask(height.shape[0], seed=seed)
        # Puddles pool naturally in lower depressions & flat stone faces
        puddle_score = puddles * 0.72 + (1.0 - height) * 0.28
        threshold = max(0.30, 0.80 - 0.38 * float(wetness))
        wet_blend = np.clip((puddle_score - threshold) / 0.16, 0.0, 1.0)
        puddle_rough = 0.16 + 0.10 * (1.0 - wet_blend)
        rough = rough * (1.0 - wet_blend * float(wetness)) + puddle_rough * (wet_blend * float(wetness))
    return np.clip(rough * 255.0, 0, 255).astype(np.uint8)


def _compute_ao_map(height: np.ndarray) -> np.ndarray:
    """Crevice ambient occlusion map (darkens deep stone joints & under-tile shadows)."""
    ao = np.clip(0.52 + 0.48 * np.power(height, 0.65), 0.38, 1.0)
    return np.clip(ao * 255.0, 0, 255).astype(np.uint8)


def build_pbr_pixel_set(
    input_path: Path,
    out_dir: Path,
    name: str,
    target_size: int = 256,
    palette_colors: int = 48,
    normal_strength: float = 2.4,
    base_roughness: float = 0.88,
    wetness: float = 0.0,
    seed: int = 17,
) -> Dict[str, Any]:
    out_dir.mkdir(parents=True, exist_ok=True)
    im = Image.open(input_path)
    albedo = _quantize_pixel_albedo(im, target_size=target_size, palette_colors=palette_colors)
    height = _compute_height_from_albedo(albedo)
    normal = _compute_normal_map(height, strength=normal_strength)
    roughness = _compute_roughness_map(height, base_roughness=base_roughness, wetness=wetness, seed=seed)
    ao = _compute_ao_map(height)

    # Bake subtle crevice AO into albedo for richer Octopath shadow depth even in WebGL2
    ao_f = (ao.astype(np.float32) / 255.0)[..., None]
    albedo_rich = np.clip(albedo.astype(np.float32) * (0.76 + 0.24 * ao_f), 0, 255).astype(np.uint8)

    p_albedo = out_dir / f"{name}.png"
    p_normal = out_dir / f"{name}_normal.png"
    p_rough = out_dir / f"{name}_roughness.png"
    p_ao = out_dir / f"{name}_ao.png"

    Image.fromarray(albedo_rich, "RGB").save(p_albedo, optimize=True)
    Image.fromarray(normal, "RGB").save(p_normal, optimize=True)
    Image.fromarray(roughness, "L").save(p_rough, optimize=True)
    Image.fromarray(ao, "L").save(p_ao, optimize=True)

    return {
        "ok": True,
        "name": name,
        "size": target_size,
        "wetness": wetness,
        "albedo": str(p_albedo),
        "normal": str(p_normal),
        "roughness": str(p_rough),
        "ao": str(p_ao),
        "roughness_range": [round(float(roughness.min()) / 255.0, 3), round(float(roughness.max()) / 255.0, 3)],
    }


def _tileable_fbm(w: int, h: int, freq_x: int, freq_y: int, seed: int, octaves: int = 3) -> np.ndarray:
    rng = np.random.default_rng(seed)
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    u, v = xx / float(w), yy / float(h)
    acc = np.zeros((h, w), dtype=np.float32)
    amp, norm = 1.0, 0.0
    fx, fy = max(1, int(freq_x)), max(1, int(freq_y))
    for _ in range(octaves):
        grid = rng.random((fy, fx), dtype=np.float32)
        gu, gv = u * fx, v * fy
        x0, y0 = np.floor(gu).astype(np.int32) % fx, np.floor(gv).astype(np.int32) % fy
        x1, y1 = (x0 + 1) % fx, (y0 + 1) % fy
        tx, ty = gu - np.floor(gu), gv - np.floor(gv)
        sx, sy = tx * tx * (3.0 - 2.0 * tx), ty * ty * (3.0 - 2.0 * ty)
        top = grid[y0, x0] * (1.0 - sx) + grid[y0, x1] * sx
        bot = grid[y1, x0] * (1.0 - sx) + grid[y1, x1] * sx
        acc += (top * (1.0 - sy) + bot * sy) * amp
        norm += amp
        amp *= 0.5
        fx *= 2
        fy *= 2
    return acc / max(1e-6, norm)


def build_anti_aliased_preset(out_dir: Path, preset: str, size: int = 256) -> Dict[str, Any]:
    """
    HD2D-TEX-AA-01 (v7.9): Built-in low-contrast painterly HD-2D PBR presets:
      - `stone_flag`: hand-laid rounded limestone flagstones (mortar 76% stone brightness, <=24% contrast!)
      - `sanctum_floor`: dusty cavern packed earth / sandstone (horizontal grain, ZERO tile/brick grid!)
      - `roof_slate`: broad 32px scalloped slate roof tiles (ZERO 1px pinstripe moire!)
    """
    from PIL import ImageFilter

    out_dir.mkdir(parents=True, exist_ok=True)
    g = max(64, size // 2)

    def _save_smooth_pbr(stem: str, alb: np.ndarray, h_arr: np.ndarray, rough: np.ndarray, ao: np.ndarray, n_str: float) -> Dict[str, Any]:
        p_a = out_dir / f"{stem}.png"
        p_n = out_dir / f"{stem}_normal.png"
        p_r = out_dir / f"{stem}_roughness.png"
        p_o = out_dir / f"{stem}_ao.png"
        Image.fromarray(np.clip(alb * 255.0, 0, 255).astype(np.uint8), mode="RGB").save(p_a)
        h_im = Image.fromarray(np.clip(h_arr * 255.0, 0, 255).astype(np.uint8), mode="L")
        tiled = Image.new("L", (size * 3, size * 3))
        for dy in range(3):
            for dx in range(3):
                tiled.paste(h_im, (dx * size, dy * size))
        hs = np.asarray(tiled.filter(ImageFilter.GaussianBlur(radius=1.0)).crop((size, size, size * 2, size * 2)), dtype=np.float32) / 255.0
        gx = (np.roll(hs, -1, axis=1) - np.roll(hs, 1, axis=1)) * n_str
        gy = (np.roll(hs, -1, axis=0) - np.roll(hs, 1, axis=0)) * n_str
        inv = 1.0 / np.sqrt(gx * gx + gy * gy + 1.0)
        n_rgb = np.clip(np.stack([(-gx * inv * 0.5 + 0.5), (-gy * inv * 0.5 + 0.5), (inv * 0.5 + 0.5)], axis=-1) * 255.0, 0, 255).astype(np.uint8)
        Image.fromarray(n_rgb, mode="RGB").save(p_n)
        r_u8 = np.clip(rough * 255.0, 0, 255).astype(np.uint8)
        o_u8 = np.clip(ao * 255.0, 0, 255).astype(np.uint8)
        Image.fromarray(np.stack([r_u8, r_u8, r_u8], axis=-1), mode="RGB").save(p_r)
        Image.fromarray(np.stack([o_u8, o_u8, o_u8], axis=-1), mode="RGB").save(p_o)
        return {"ok": True, "name": stem, "size": size, "albedo": str(p_a), "normal": str(p_n), "roughness": str(p_r), "ao": str(p_o)}

    if preset == "sanctum_floor":
        macro = _tileable_fbm(g, g, 3, 3, 7711, 3)
        streaks = _tileable_fbm(g, g, 4, 22, 7712, 3)
        grit = _tileable_fbm(g, g, 14, 38, 7713, 2)
        blend = np.clip((0.34 * macro + 0.48 * streaks + 0.18 * grit - 0.5) * 1.25 + 0.5, 0.0, 1.0)
        blend = blend * 0.56 + (np.floor(blend * 11.0) / 11.0) * 0.44
        c0, c1, c2 = np.array([0.20, 0.19, 0.15]), np.array([0.33, 0.31, 0.24]), np.array([0.46, 0.43, 0.34])
        lo = np.clip(blend * 2.0, 0, 1)[..., None]
        hi = np.clip((blend - 0.5) * 2.0, 0, 1)[..., None]
        alb_g = np.where((blend < 0.5)[..., None], c0 * (1 - lo) + c1 * lo, c1 * (1 - hi) + c2 * hi)
        ig = Image.fromarray(np.clip(alb_g * 255.0, 0, 255).astype(np.uint8), "RGB")
        alb = (np.asarray(ig.resize((size, size), Image.Resampling.NEAREST), np.float32) * 0.65 + np.asarray(ig.resize((size, size), Image.Resampling.BILINEAR), np.float32) * 0.35) / 255.0
        h256 = np.asarray(Image.fromarray(np.clip(blend * 255.0, 0, 255).astype(np.uint8), "L").resize((size, size), Image.Resampling.BILINEAR), np.float32) / 255.0
        return _save_smooth_pbr("px_sanctum_floor", alb, h256, np.clip(0.90 + 0.06 * (1 - h256), 0.88, 0.97), np.clip(0.86 + 0.14 * h256, 0.84, 1.0), 0.55)

    if preset == "roof_slate":
        yy, xx = np.mgrid[0:g, 0:g].astype(np.float32)
        tw, th = g / 8.0, g / 8.0
        u_t = (xx % tw) / tw
        sy = (yy + np.sin(u_t * math.pi) * 2.6) % g
        v_t = (sy % th) / th
        arch = np.sin(u_t * math.pi) ** 0.68
        lip = np.where(v_t < 0.22, 0.74 + 0.26 * (v_t / 0.22), 1.0)
        rng = np.random.default_rng(7723)
        tvar = rng.uniform(-0.06, 0.06, size=(8, 8)).astype(np.float32)[np.floor(sy / th).astype(np.int32) % 8, np.floor(xx / tw).astype(np.int32) % 8]
        lit = np.clip(arch * lip + tvar + (_tileable_fbm(g, g, 4, 4, 7721, 2) - 0.5) * 0.06, 0.0, 1.0)
        c0, c1, c2 = np.array([0.14, 0.16, 0.20]), np.array([0.21, 0.23, 0.28]), np.array([0.29, 0.31, 0.36])
        lo, hi = np.clip(lit * 2.0, 0, 1)[..., None], np.clip((lit - 0.5) * 2.0, 0, 1)[..., None]
        alb_g = np.where((lit < 0.5)[..., None], c0 * (1 - lo) + c1 * lo, c1 * (1 - hi) + c2 * hi)
        ig = Image.fromarray(np.clip(alb_g * 255.0, 0, 255).astype(np.uint8), "RGB")
        alb = (np.asarray(ig.resize((size, size), Image.Resampling.NEAREST), np.float32) * 0.58 + np.asarray(ig.resize((size, size), Image.Resampling.BILINEAR), np.float32) * 0.42) / 255.0
        h256 = np.asarray(Image.fromarray(np.clip((0.28 + 0.55 * arch * lip) * 255.0, 0, 255).astype(np.uint8), "L").resize((size, size), Image.Resampling.BILINEAR), np.float32) / 255.0
        return _save_smooth_pbr("px_roof_slate", alb, h256, np.clip(0.84 + 0.09 * (1 - h256), 0.82, 0.95), np.clip(0.76 + 0.24 * h256, 0.74, 1.0), 1.00)

    # Default: `stone_flag` low-contrast organic running-bond flagstones
    rng = np.random.default_rng(7701)
    albedo = np.zeros((g, g, 3), dtype=np.float32)
    hmap = np.ones((g, g), dtype=np.float32) * 0.80
    ao = np.ones((g, g), dtype=np.float32)
    wx = (_tileable_fbm(g, g, 12, 12, 7704, 2) - 0.5) * 1.8
    wy = (_tileable_fbm(g, g, 12, 12, 7706, 2) - 0.5) * 1.5
    macro = _tileable_fbm(g, g, 4, 4, 7702, 3)
    base_s, mort_s = np.array([0.44, 0.41, 0.37], np.float32), np.array([0.34, 0.31, 0.28], np.float32)
    rh = g // 8
    rows = []
    for r in range(8):
        nc = 5 if r % 2 == 0 else 6
        rw = rng.uniform(0.78, 1.24, size=nc)
        ws = np.maximum(14, np.round(rw / rw.sum() * g).astype(np.int32))
        ws[-1] += g - int(ws.sum())
        edges = [0]
        for wv in ws:
            edges.append(edges[-1] + int(wv))
        cols = [base_s + float(rng.uniform(-0.05, 0.05)) for _ in range(nc)]
        rows.append((int(rng.integers(0, g)), edges, cols))
    for py in range(g):
        for px in range(g):
            yy_w, xx_w = (py + wy[py, px]) % g, (px + wx[py, px]) % g
            r_idx = int(yy_w // rh) % 8
            sh, edges, cols = rows[r_idx]
            sx = (xx_w - sh) % g
            bi = next((i for i in range(len(edges) - 1) if edges[i] <= sx < edges[i + 1]), 0)
            bw, lx, ly = float(edges[bi + 1] - edges[bi]), sx - edges[bi], yy_w - r_idx * rh
            d_e = min(min(lx, bw - lx), min(ly, rh - ly))
            bc = cols[bi] + (macro[py, px] - 0.5) * 0.07
            if d_e <= 0.8:
                albedo[py, px], hmap[py, px], ao[py, px] = mort_s, 0.32, 0.82
            elif d_e <= 2.4:
                t = (d_e - 0.8) / 1.6
                albedo[py, px] = mort_s * (1 - t) * 0.24 + bc * (0.76 + 0.24 * t)
                hmap[py, px], ao[py, px] = 0.46 + 0.36 * t, 0.88 + 0.12 * t
            else:
                albedo[py, px], hmap[py, px], ao[py, px] = bc, 0.82, 1.0
    ig = Image.fromarray(np.clip(albedo * 255.0, 0, 255).astype(np.uint8), "RGB")
    alb = (np.asarray(ig.resize((size, size), Image.Resampling.NEAREST), np.float32) * 0.62 + np.asarray(ig.resize((size, size), Image.Resampling.BILINEAR), np.float32) * 0.38) / 255.0
    h256 = np.asarray(Image.fromarray(np.clip(hmap * 255.0, 0, 255).astype(np.uint8), "L").resize((size, size), Image.Resampling.BILINEAR), np.float32) / 255.0
    ao256 = np.asarray(Image.fromarray(np.clip(ao * 255.0, 0, 255).astype(np.uint8), "L").resize((size, size), Image.Resampling.BILINEAR), np.float32) / 255.0
    return _save_smooth_pbr("px_stone_flag", alb, h256, np.clip(0.86 + 0.08 * _tileable_fbm(size, size, 4, 4, 7705, 2), 0.84, 0.96), ao256, 1.05)


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="LUDUS-HARNESS v7.9 Universal HD-2D Pixel PBR Map Foundry")
    ap.add_argument("--input", default="", help="Artist pixel-art albedo texture PNG/JPG (omit if using --preset)")
    ap.add_argument("--preset", choices=("", "stone_flag", "sanctum_floor", "roof_slate", "all"), default="", help="Generate built-in anti-aliased v7.9 PBR preset(s)")
    ap.add_argument("--out-dir", required=True, help="Output directory for albedo + normal + roughness + AO")
    ap.add_argument("--name", default="px_tile", help="Output stem (e.g., px_stone_flag)")
    ap.add_argument("--size", type=int, default=256, help="Target tile pixel size (default: 256)")
    ap.add_argument("--colors", type=int, default=48, help="Indexed palette count (0 = keep full RGB, default: 48)")
    ap.add_argument("--normal-strength", type=float, default=1.1, help="Normal map bevel strength (default: 1.1)")
    ap.add_argument("--base-roughness", type=float, default=0.88, help="Dry surface roughness (default: 0.88)")
    ap.add_argument("--wetness", type=float, default=0.0, help="Selective rain-puddle wetness 0..1 (default: 0.0)")
    ap.add_argument("--seed", type=int, default=17, help="Deterministic puddle mask seed")
    args = ap.parse_args(argv)

    if args.preset:
        targets = ("stone_flag", "sanctum_floor", "roof_slate") if args.preset == "all" else (args.preset,)
        out = [build_anti_aliased_preset(Path(args.out_dir), p, size=args.size) for p in targets]
        print(json.dumps(out, indent=2, ensure_ascii=True))
        return 0
    if not args.input:
        ap.error("either --input or --preset is required")

    res = build_pbr_pixel_set(
        input_path=Path(args.input),
        out_dir=Path(args.out_dir),
        name=args.name,
        target_size=args.size,
        palette_colors=args.colors,
        normal_strength=args.normal_strength,
        base_roughness=args.base_roughness,
        wetness=args.wetness,
        seed=args.seed,
    )
    print(json.dumps(res, indent=2, ensure_ascii=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
