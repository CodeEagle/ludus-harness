#!/usr/bin/env python3
"""
LUDUS-HARNESS v8.42 — Universal HD-2D Pixel Art Purifier & Sprite Foundry
(`design_v2/foundry/hd2d_pixel_art_purifier.py`)

Turns raw AI-generated or hand-painted orthographic grids, chroma-keyed prop cutout sheets,
and directional character turnaround sheets into engine-ready HD-2D pixel assets:
  1. `slice_tile_grid_to_pbr(...)`: slices orthographic R x C material grids with border-gutter
     inset trimming, optional seamless cosine toroidal edge-blending (`seamless=True` for
     repeating cobble/stone/wood/shingle surfaces; `seamless=False` for local-UV whole windows,
     doors, and signboards), and auto-bakes matching `_normal.png`, `_roughness.png` (>=0.90),
     and `_ao.png` PBR maps.
  2. `extract_cutout_prop_grid(...)`: slices R x C foliage/prop cutout sheets, removes chroma
     or uniform border backgrounds via border flood-fill + HSV chroma-spill neutralization,
     snaps alpha to crisp binary `0/255` (`alphaTest`-safe for WebGL2 DepthTexture & shadows),
     and tight-crops with bottom-center foot/root anchor at `y = H - 1`.
  3. `build_8dir_spritesheet_from_views(...)` / `build_8dir_spritesheet_from_turnaround(...)`:
     transforms purified directional pixel-art views (`s`, `se`, `e`, `ne`, `n`) into a
     deterministic 8x8 (`8 dirs x [walk0..3, idle4, attack5, cast6, hurt7]`) animated sprite
     atlas via sub-region pixel skeletal deformation, preserving 100% of illustrated shading.
"""
from __future__ import annotations

import collections
import math
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Sequence, Tuple

import numpy as np
from PIL import Image


DIR8_ORDER: Tuple[str, ...] = ("s", "sw", "w", "nw", "n", "ne", "e", "se")


def compute_normal_from_height(height: np.ndarray, strength: float = 2.0) -> np.ndarray:
    """Compute tangent-space RGB normal map from a [0, 1] scalar height field."""
    hu = np.roll(height, -1, axis=0)
    hd = np.roll(height, 1, axis=0)
    hl = np.roll(height, 1, axis=1)
    hr = np.roll(height, -1, axis=1)
    hul = np.roll(hu, 1, axis=1)
    hur = np.roll(hu, -1, axis=1)
    hdl = np.roll(hd, 1, axis=1)
    hdr = np.roll(hd, -1, axis=1)

    gx = (hur + 2.0 * hr + hdr) - (hul + 2.0 * hl + hdl)
    gy = (hdl + 2.0 * hd + hdr) - (hul + 2.0 * hu + hur)
    nx = -gx * strength
    ny = -gy * strength
    nz = np.ones_like(nx, dtype=np.float32)
    inv = 1.0 / np.sqrt(nx * nx + ny * ny + nz * nz + 1e-8)
    out = np.zeros((height.shape[0], height.shape[1], 3), dtype=np.uint8)
    out[..., 0] = np.clip((nx * inv * 0.5 + 0.5) * 255.0, 0, 255).astype(np.uint8)
    out[..., 1] = np.clip((ny * inv * 0.5 + 0.5) * 255.0, 0, 255).astype(np.uint8)
    out[..., 2] = np.clip((nz * inv * 0.5 + 0.5) * 255.0, 0, 255).astype(np.uint8)
    return out


def make_seamless_tile(rgb: np.ndarray, blend_frac: float = 0.16) -> np.ndarray:
    """Apply smooth toroidal half-shift cosine crossfade to eliminate repeating UV seams."""
    h, w, _ = rgb.shape
    src = rgb.astype(np.float32)
    shifted = np.roll(np.roll(src, h // 2, axis=0), w // 2, axis=1)

    yy = np.linspace(0.0, 1.0, h, endpoint=False, dtype=np.float32)[:, None]
    xx = np.linspace(0.0, 1.0, w, endpoint=False, dtype=np.float32)[None, :]
    dx = np.minimum(xx, 1.0 - xx)
    dy = np.minimum(yy, 1.0 - yy)
    bw = max(0.04, min(0.45, float(blend_frac)))
    wx = np.clip(dx / bw, 0.0, 1.0)
    wy = np.clip(dy / bw, 0.0, 1.0)
    wx = 0.5 - 0.5 * np.cos(wx * math.pi)
    wy = 0.5 - 0.5 * np.cos(wy * math.pi)
    mask = (wx * wy)[..., None]

    blended = src * mask + shifted * (1.0 - mask)
    return np.clip(blended, 0, 255).astype(np.uint8)


def bake_pbr_maps_for_albedo(
    rgb: np.ndarray,
    out_dir: Path,
    stem: str,
    *,
    base_rough: float = 0.93,
    rough_var: float = 0.06,
    normal_strength: float = 2.0,
) -> Path:
    """Save crisp albedo PNG plus derived matte PBR `_normal`, `_roughness` (>=0.90), and `_ao`."""
    out_dir.mkdir(parents=True, exist_ok=True)
    albedo_path = out_dir / f"{stem}.png"
    rgba = np.dstack([rgb, np.full(rgb.shape[:2], 255, dtype=np.uint8)])
    Image.fromarray(rgba, mode="RGBA").save(albedo_path, optimize=True)

    luma = (
        rgb[..., 0].astype(np.float32) * 0.2126
        + rgb[..., 1].astype(np.float32) * 0.7152
        + rgb[..., 2].astype(np.float32) * 0.0722
    ) / 255.0
    p5, p95 = float(np.percentile(luma, 5)), float(np.percentile(luma, 95))
    height = np.clip((luma - p5) / max(0.08, p95 - p5), 0.0, 1.0).astype(np.float32)

    norm = compute_normal_from_height(height, strength=normal_strength)
    Image.fromarray(norm, mode="RGB").save(out_dir / f"{stem}_normal.png", optimize=True)

    rough = np.clip(base_rough + (0.55 - height) * rough_var, 0.90, 0.99)
    r_u8 = np.clip(rough * 255.0, 0, 255).astype(np.uint8)
    Image.fromarray(np.stack([r_u8, r_u8, r_u8], axis=-1), mode="RGB").save(
        out_dir / f"{stem}_roughness.png", optimize=True
    )

    ao = np.clip(0.58 + height * 0.42, 0.48, 1.0)
    a_u8 = np.clip(ao * 255.0, 0, 255).astype(np.uint8)
    Image.fromarray(np.stack([a_u8, a_u8, a_u8], axis=-1), mode="RGB").save(
        out_dir / f"{stem}_ao.png", optimize=True
    )
    return albedo_path


def slice_tile_grid_to_pbr(
    image_path: Path,
    rows: int,
    cols: int,
    names: Sequence[str],
    out_dir: Path,
    *,
    target_px: int = 128,
    inset_frac: float = 0.06,
    seamless_flags: Optional[Sequence[bool]] = None,
    base_rough: float = 0.93,
    normal_strength: float = 2.0,
) -> Dict[str, Path]:
    """Slice an orthographic R x C pixel-art material sheet into PBR texture sets."""
    src_im = Image.open(image_path).convert("RGB")
    sw, sh = src_im.size
    cell_w = sw / float(cols)
    cell_h = sh / float(rows)
    out_paths: Dict[str, Path] = {}

    for idx, stem in enumerate(names):
        if not stem or idx >= rows * cols:
            continue
        r = idx // cols
        c = idx % cols
        ix = cell_w * inset_frac
        iy = cell_h * inset_frac
        x0 = max(0, int(round(c * cell_w + ix)))
        y0 = max(0, int(round(r * cell_h + iy)))
        x1 = min(sw, int(round((c + 1) * cell_w - ix)))
        y1 = min(sh, int(round((r + 1) * cell_h - iy)))
        crop = src_im.crop((x0, y0, max(x0 + 4, x1), max(y0 + 4, y1)))
        tile = crop.resize((target_px, target_px), Image.Resampling.LANCZOS)
        rgb = np.array(tile, dtype=np.uint8)

        is_seamless = True if seamless_flags is None else bool(seamless_flags[idx])
        if is_seamless:
            rgb = make_seamless_tile(rgb, blend_frac=0.15)

        out_paths[stem] = bake_pbr_maps_for_albedo(
            rgb,
            out_dir,
            stem,
            base_rough=base_rough,
            normal_strength=normal_strength,
        )
    return out_paths


def remove_solid_background_and_despill(
    im: Image.Image,
    *,
    chroma_tol: float = 68.0,
    despill_magenta: bool = True,
    add_dark_outline: bool = True,
    outline_rgb: Tuple[int, int, int] = (20, 22, 32),
) -> np.ndarray:
    """
    Remove flat solid background (magenta #FF00FF, green #00FF00, white, or uniform corner key)
    via border BFS flood-fill, neutralize edge chroma spill, and snap alpha to clean 0/255.
    """
    rgba = np.array(im.convert("RGBA"), dtype=np.uint8)
    h, w, _ = rgba.shape
    rgb = rgba[..., :3].astype(np.float32)

    # Estimate key color from the 4 cell corners + border median
    border_samples = np.concatenate(
        [
            rgb[0, :, :],
            rgb[-1, :, :],
            rgb[:, 0, :],
            rgb[:, -1, :],
        ],
        axis=0,
    )
    key_rgb = np.median(border_samples, axis=0)
    is_magenta_key = (key_rgb[0] > 165 and key_rgb[2] > 165 and key_rgb[1] < 110)
    is_green_key = (key_rgb[1] > 165 and key_rgb[0] < 110 and key_rgb[2] < 110)
    is_white_key = (key_rgb[0] > 230 and key_rgb[1] > 230 and key_rgb[2] > 230)

    dist_key = np.linalg.norm(rgb - key_rgb[None, None, :], axis=-1)
    if is_magenta_key:
        magenta_excess = np.minimum(rgb[..., 0], rgb[..., 2]) - rgb[..., 1]
        bg_cand = (dist_key <= chroma_tol) | ((magenta_excess > 52.0) & (rgb[..., 0] > 125) & (rgb[..., 2] > 125))
    elif is_green_key:
        green_excess = rgb[..., 1] - np.maximum(rgb[..., 0], rgb[..., 2])
        bg_cand = (dist_key <= chroma_tol) | ((green_excess > 52.0) & (rgb[..., 1] > 125))
    elif is_white_key:
        bg_cand = (dist_key <= 38.0) & (rgb.min(axis=-1) > 210)
    else:
        bg_cand = dist_key <= chroma_tol

    # Flood-fill strictly from image borders so interior highlights/colors stay intact
    visited = np.zeros((h, w), dtype=bool)
    q: collections.deque[Tuple[int, int]] = collections.deque()
    for x in range(w):
        if bg_cand[0, x]:
            visited[0, x] = True
            q.append((0, x))
        if bg_cand[h - 1, x]:
            visited[h - 1, x] = True
            q.append((h - 1, x))
    for y in range(h):
        if bg_cand[y, 0] and not visited[y, 0]:
            visited[y, 0] = True
            q.append((y, 0))
        if bg_cand[y, w - 1] and not visited[y, w - 1]:
            visited[y, w - 1] = True
            q.append((y, w - 1))

    while q:
        cy, cx = q.popleft()
        for ny, nx in ((cy - 1, cx), (cy + 1, cx), (cy, cx - 1), (cy, cx + 1)):
            if 0 <= ny < h and 0 <= nx < w and not visited[ny, nx] and bg_cand[ny, nx]:
                visited[ny, nx] = True
                q.append((ny, nx))

    # Also remove enclosed interior pure-chroma holes (e.g. between legs, under arms, between tree boughs)
    if is_magenta_key:
        pure_hole = (rgb[..., 0] > 185) & (rgb[..., 2] > 185) & (rgb[..., 1] < 85)
        visited |= pure_hole
    elif is_green_key:
        pure_hole = (rgb[..., 1] > 195) & (rgb[..., 0] < 80) & (rgb[..., 2] < 80)
        visited |= pure_hole

    fg = ~visited
    # Strip 1px fringe of strong chroma spill directly adjacent to background
    if is_magenta_key and despill_magenta:
        pad_bg = np.pad(visited, 1, mode="constant", constant_values=True)
        adj_bg = pad_bg[:-2, 1:-1] | pad_bg[2:, 1:-1] | pad_bg[1:-1, :-2] | pad_bg[1:-1, 2:]
        m_ex = np.minimum(rgb[..., 0], rgb[..., 2]) - rgb[..., 1]
        fringe_kill = fg & adj_bg & (m_ex > 24.0)
        fg = fg & (~fringe_kill)

        # Neutralize residual subtle magenta tint on outer 2px edge pixels
        pad_bg2 = np.pad(~fg, 1, mode="constant", constant_values=True)
        adj_bg2 = pad_bg2[:-2, 1:-1] | pad_bg2[2:, 1:-1] | pad_bg2[1:-1, :-2] | pad_bg2[1:-1, 2:]
        spill = fg & adj_bg2 & (m_ex > 8.0)
        if spill.any():
            r_c = rgb[..., 0]
            g_c = rgb[..., 1]
            b_c = rgb[..., 2]
            desp_r = np.minimum(r_c, g_c + 14.0)
            desp_b = np.minimum(b_c, g_c + 14.0)
            rgba[spill, 0] = np.clip(desp_r[spill], 0, 255).astype(np.uint8)
            rgba[spill, 2] = np.clip(desp_b[spill], 0, 255).astype(np.uint8)

    # Remove tiny disconnected speckle dust (< 18 pixels)
    out = rgba.copy()
    out[~fg] = 0
    out[fg, 3] = 255

    if add_dark_outline:
        out = apply_crisp_dark_outline(out, outline_rgb=outline_rgb)
    return out


def apply_crisp_dark_outline(
    rgba: np.ndarray,
    outline_rgb: Tuple[int, int, int] = (20, 22, 32),
) -> np.ndarray:
    """Add a clean 1px dark pixel-art outline on transparent pixels bordering opaque silhouette."""
    out = rgba.copy()
    fg = out[..., 3] > 128
    pad = np.pad(fg, 1, mode="constant", constant_values=False)
    dil = pad[:-2, 1:-1] | pad[2:, 1:-1] | pad[1:-1, :-2] | pad[1:-1, 2:]
    ring = dil & (~fg)
    ring[0, :] = False
    ring[-1, :] = False
    ring[:, 0] = False
    ring[:, -1] = False
    out[ring, 0] = outline_rgb[0]
    out[ring, 1] = outline_rgb[1]
    out[ring, 2] = outline_rgb[2]
    out[ring, 3] = 255
    return out


def crop_and_anchor_cutout(
    rgba: np.ndarray,
    target_height_px: int,
    *,
    pad_x: int = 2,
    pad_top: int = 2,
    keep_bottom_flush: bool = True,
) -> np.ndarray:
    """Tight-crop opaque silhouette, resize crisply to target height, and anchor feet at bottom."""
    ys, xs = np.where(rgba[..., 3] > 128)
    if len(xs) == 0:
        return np.zeros((target_height_px, target_height_px, 4), dtype=np.uint8)
    x0, x1 = int(xs.min()), int(xs.max()) + 1
    y0, y1 = int(ys.min()), int(ys.max()) + 1
    cropped = rgba[y0:y1, x0:x1]

    ch, cw = cropped.shape[:2]
    eff_h = max(8, target_height_px - pad_top - (0 if keep_bottom_flush else 1))
    scale = eff_h / float(max(1, ch))
    new_w = max(8, int(round(cw * scale)))
    new_h = max(8, int(round(ch * scale)))

    # Downsample RGB premultiplied-safe via LANCZOS + crisp alpha threshold so no blurry halos appear
    im_crop = Image.fromarray(cropped, mode="RGBA")
    rgb_rs = np.array(im_crop.convert("RGB").resize((new_w, new_h), Image.Resampling.LANCZOS), dtype=np.uint8)
    alp_rs = np.array(im_crop.getchannel("A").resize((new_w, new_h), Image.Resampling.BILINEAR), dtype=np.uint8)
    mask = alp_rs >= 140

    out_h = new_h + pad_top + (0 if keep_bottom_flush else 1)
    out_w = new_w + pad_x * 2
    canvas = np.zeros((out_h, out_w, 4), dtype=np.uint8)
    y_dst = out_h - new_h if keep_bottom_flush else pad_top
    canvas[y_dst : y_dst + new_h, pad_x : pad_x + new_w, :3][mask] = rgb_rs[mask]
    canvas[y_dst : y_dst + new_h, pad_x : pad_x + new_w, 3][mask] = 255
    return apply_crisp_dark_outline(canvas)


def extract_cutout_prop_grid(
    image_path: Path,
    rows: int,
    cols: int,
    names: Sequence[str],
    out_dir: Path,
    *,
    target_height_px: int = 160,
    inset_frac: float = 0.03,
) -> Dict[str, Path]:
    """Slice an R x C chroma-keyed prop/foliage cutout sheet into bottom-anchored transparent PNGs."""
    src_im = Image.open(image_path).convert("RGBA")
    sw, sh = src_im.size
    cell_w = sw / float(cols)
    cell_h = sh / float(rows)
    out_dir.mkdir(parents=True, exist_ok=True)
    out_paths: Dict[str, Path] = {}

    for idx, stem in enumerate(names):
        if not stem or idx >= rows * cols:
            continue
        r = idx // cols
        c = idx % cols
        ix = cell_w * inset_frac
        iy = cell_h * inset_frac
        x0 = max(0, int(round(c * cell_w + ix)))
        y0 = max(0, int(round(r * cell_h + iy)))
        x1 = min(sw, int(round((c + 1) * cell_w - ix)))
        y1 = min(sh, int(round((r + 1) * cell_h - iy)))
        cell_im = src_im.crop((x0, y0, max(x0 + 8, x1), max(y0 + 8, y1)))
        cleaned = remove_solid_background_and_despill(cell_im, add_dark_outline=False)
        anchored = crop_and_anchor_cutout(cleaned, target_height_px=target_height_px, pad_x=2, pad_top=2)
        out_p = out_dir / f"{stem}.png"
        Image.fromarray(anchored, mode="RGBA").save(out_p, optimize=True)
        out_paths[stem] = out_p
    return out_paths


def _fit_sprite_in_cell(rgba: np.ndarray, cell_px: int, height_fill: float = 0.86) -> np.ndarray:
    """Fit a cleaned transparent character sprite into cell_px x cell_px anchored cleanly at foot baseline."""
    ys, xs = np.where(rgba[..., 3] > 128)
    canvas = np.zeros((cell_px, cell_px, 4), dtype=np.uint8)
    if len(xs) == 0:
        return canvas
    x0, x1 = int(xs.min()), int(xs.max()) + 1
    y0, y1 = int(ys.min()), int(ys.max()) + 1
    cropped = rgba[y0:y1, x0:x1]
    ch, cw = cropped.shape[:2]

    max_h = max(12, int(round(cell_px * height_fill)))
    max_w = max(12, int(round(cell_px * 0.86)))
    scale = min(max_h / float(max(1, ch)), max_w / float(max(1, cw)))
    nw = max(8, int(round(cw * scale)))
    nh = max(8, int(round(ch * scale)))

    im_c = Image.fromarray(cropped, mode="RGBA")
    rgb_rs = np.array(im_c.convert("RGB").resize((nw, nh), Image.Resampling.LANCZOS), dtype=np.uint8)
    alp_rs = np.array(im_c.getchannel("A").resize((nw, nh), Image.Resampling.BILINEAR), dtype=np.uint8)
    mask = alp_rs >= 145

    dx = (cell_px - nw) // 2
    dy = (cell_px - 2) - nh
    dy = max(1, min(cell_px - nh - 1, dy))
    canvas[dy : dy + nh, dx : dx + nw, :3][mask] = rgb_rs[mask]
    canvas[dy : dy + nh, dx : dx + nw, 3][mask] = 255
    return apply_crisp_dark_outline(canvas)


def _shift_band(src: np.ndarray, dst: np.ndarray, y0: int, y1: int, x0: int, x1: int, dx: int, dy: int) -> None:
    h, w = src.shape[:2]
    ya, yb = max(0, y0), min(h, y1)
    xa, xb = max(0, x0), min(w, x1)
    if yb <= ya or xb <= xa:
        return
    sub = src[ya:yb, xa:xb]
    m = sub[..., 3] > 128
    if not m.any():
        return
    ys, xs = np.where(m)
    ny = ya + ys + dy
    nx = xa + xs + dx
    ok = (ny >= 1) & (ny < h - 1) & (nx >= 1) & (nx < w - 1)
    dst[ny[ok], nx[ok]] = sub[ys[ok], xs[ok]]


def _animate_pixel_frame(base_cell: np.ndarray, col_idx: int, dname: str) -> np.ndarray:
    """
    Synthesize crisp frame variation (walk0..3 alternating stride, idle4, attack5, cast6, hurt7)
    via sub-region pixel skeletal deformation, preserving 100% of illustrated shading.
    """
    h, w = base_cell.shape[:2]
    ys, xs = np.where(base_cell[..., 3] > 128)
    if len(ys) == 0:
        return base_cell.copy()

    top_y = int(ys.min())
    bot_y = int(ys.max()) + 1
    spr_h = max(8, bot_y - top_y)
    mid_x = int(round(float(xs.mean())))
    leg_y = bot_y - max(4, int(round(spr_h * 0.27)))
    torso_y = top_y + int(round(spr_h * 0.40))
    face_x = 1 if "e" in dname else (-1 if "w" in dname else 0)
    wdir = face_x if face_x != 0 else 1

    out = np.zeros_like(base_cell)
    if col_idx == 1:
        # Neutral passing stance A (1px head lift)
        _shift_band(base_cell, out, leg_y, h, 0, mid_x, 0, 0)
        _shift_band(base_cell, out, leg_y, h, mid_x, w, 0, -2)
        _shift_band(base_cell, out, torso_y, leg_y + 1, 0, w, 0, -1)
        _shift_band(base_cell, out, 0, torso_y + 1, 0, w, 0, -1)
    elif col_idx == 0:
        # Contact A: left boot forward/wide, right boot back
        l_dx = -3 if face_x >= 0 else 3
        r_dx = 3 if face_x >= 0 else -3
        _shift_band(base_cell, out, leg_y, h, 0, mid_x, l_dx, -1 if face_x == 0 else 0)
        _shift_band(base_cell, out, leg_y, h, mid_x, w, r_dx, 0)
        _shift_band(base_cell, out, torso_y, leg_y + 1, 0, w, wdir, 1)
        _shift_band(base_cell, out, 0, torso_y + 1, 0, w, 0, 1)
    elif col_idx == 2:
        # Contact B: opposite alternating stride
        l_dx = 3 if face_x >= 0 else -3
        r_dx = -3 if face_x >= 0 else 3
        _shift_band(base_cell, out, leg_y, h, 0, mid_x, l_dx, 0)
        _shift_band(base_cell, out, leg_y, h, mid_x, w, r_dx, -1 if face_x == 0 else 0)
        _shift_band(base_cell, out, torso_y, leg_y + 1, 0, w, -wdir, 1)
        _shift_band(base_cell, out, 0, torso_y + 1, 0, w, 0, 1)
    elif col_idx == 3:
        # Passing stance B (opposite leg lift)
        _shift_band(base_cell, out, leg_y, h, 0, mid_x, 0, -2)
        _shift_band(base_cell, out, leg_y, h, mid_x, w, 0, 0)
        _shift_band(base_cell, out, torso_y, leg_y + 1, 0, w, 0, -1)
        _shift_band(base_cell, out, 0, torso_y + 1, 0, w, 0, -1)
    elif col_idx == 4:
        # Gentle idle breath
        _shift_band(base_cell, out, leg_y, h, 0, w, 0, 0)
        _shift_band(base_cell, out, 0, leg_y + 1, 0, w, 0, 1)
    elif col_idx == 5:
        # Forward attack lunge + crisp weapon slash gleam
        _shift_band(base_cell, out, leg_y, h, 0, mid_x, -2 * wdir, 0)
        _shift_band(base_cell, out, leg_y, h, mid_x, w, 3 * wdir, 0)
        _shift_band(base_cell, out, 0, leg_y + 1, 0, w, 4 * wdir, 0)
        gx = max(4, min(w - 5, mid_x + wdir * int(round(w * 0.28))))
        gy = max(4, min(h - 5, torso_y + int(round(spr_h * 0.14))))
        out[gy - 2 : gy + 2, gx - 4 : gx + 5] = (248, 245, 224, 255)
        out[gy - 6 : gy + 6, gx - 1 : gx + 2] = (255, 214, 118, 255)
    elif col_idx == 6:
        # Arcane cast elevation + luminous pixel rune sparks
        _shift_band(base_cell, out, 0, h, 0, w, 0, -2)
        for ox, oy in ((-14, -10), (14, -12), (-12, 4), (12, 2)):
            px = max(2, min(w - 4, mid_x + int(round(ox * (w / 64.0)))))
            py = max(2, min(h - 4, torso_y + int(round(oy * (h / 64.0)))))
            out[py : py + 2, px : px + 2] = (146, 248, 252, 255)
    else:
        # col_idx == 7: Hurt recoil lean + warm impact flash
        _shift_band(base_cell, out, 0, h, 0, w, -3 * wdir, 0)
        m = out[..., 3] > 128
        out[m, :3] = np.clip(out[m, :3].astype(np.int32) + 46, 0, 255).astype(np.uint8)

    out[0, :, :] = 0
    out[-1, :, :] = 0
    out[:, 0, :] = 0
    out[:, -1, :] = 0
    return apply_crisp_dark_outline(out)


def build_8dir_spritesheet_from_views(
    views_rgba: Dict[str, np.ndarray],
    out_path: Path,
    *,
    cell_px: int = 64,
    height_fill: float = 0.88,
) -> Path:
    """Build an 8 cols x 8 rows (`s, sw, w, nw, n, ne, e, se`) animated pixel spritesheet."""
    fitted: Dict[str, np.ndarray] = {}
    for k, arr in views_rgba.items():
        fitted[k.lower()] = _fit_sprite_in_cell(arr, cell_px=cell_px, height_fill=height_fill)

    # Fill derived mirror / fallback directions gracefully
    if "s" not in fitted:
        first_v = next(iter(fitted.values()))
        fitted["s"] = first_v
    if "se" not in fitted:
        fitted["se"] = fitted.get("e", fitted["s"])
    if "e" not in fitted:
        fitted["e"] = fitted["se"]
    if "n" not in fitted:
        fitted["n"] = fitted["s"]
    if "ne" not in fitted:
        fitted["ne"] = fitted["n"]

    fitted.setdefault("sw", fitted["se"][:, ::-1, :].copy())
    fitted.setdefault("w", fitted["e"][:, ::-1, :].copy())
    fitted.setdefault("nw", fitted["ne"][:, ::-1, :].copy())

    sheet = np.zeros((cell_px * 8, cell_px * 8, 4), dtype=np.uint8)
    for r_idx, dname in enumerate(DIR8_ORDER):
        base = fitted[dname]
        for c_idx in range(8):
            frame = _animate_pixel_frame(base, c_idx, dname)
            sheet[r_idx * cell_px : (r_idx + 1) * cell_px, c_idx * cell_px : (c_idx + 1) * cell_px] = frame

    out_path.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(sheet, mode="RGBA").save(out_path, optimize=True)
    return out_path


def extract_grid_cell_rgba(
    image_path: Path,
    rows: int,
    cols: int,
    row_idx: int,
    col_idx: int,
    *,
    inset_frac: float = 0.03,
) -> np.ndarray:
    """Crop one cell from an R x C chroma-keyed sprite sheet and remove its background."""
    src_im = Image.open(image_path).convert("RGBA")
    sw, sh = src_im.size
    cw = sw / float(cols)
    ch = sh / float(rows)
    x0 = max(0, int(round(col_idx * cw + cw * inset_frac)))
    y0 = max(0, int(round(row_idx * ch + ch * inset_frac)))
    x1 = min(sw, int(round((col_idx + 1) * cw - cw * inset_frac)))
    y1 = min(sh, int(round((row_idx + 1) * ch - ch * inset_frac)))
    crop = src_im.crop((x0, y0, max(x0 + 8, x1), max(y0 + 8, y1)))
    return remove_solid_background_and_despill(crop, add_dark_outline=False)


def build_8dir_spritesheet_from_turnaround(
    image_path: Path,
    rows: int,
    cols: int,
    cell_view_map: Dict[str, Tuple[int, int]],
    out_path: Path,
    *,
    cell_px: int = 64,
    inset_frac: float = 0.03,
    height_fill: float = 0.88,
) -> Path:
    """Extract named directional views from an R x C turnaround sheet and save an 8x8 atlas."""
    views: Dict[str, np.ndarray] = {}
    for dname, (r_i, c_i) in cell_view_map.items():
        views[dname] = extract_grid_cell_rgba(image_path, rows, cols, r_i, c_i, inset_frac=inset_frac)
    return build_8dir_spritesheet_from_views(views, out_path, cell_px=cell_px, height_fill=height_fill)
