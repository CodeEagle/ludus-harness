#!/usr/bin/env python3
"""
LUDUS-HARNESS v4.4 — Look-Dev Style Coherence Pre-Integration Preview & Chroma/Additive Foundry
(`foundry/lookdev_coherence_preview.py`)

Implements Mechanisms 1 & 4 of v4.4 Aesthetic Guarantee:
1. Composites baked hero, enemies, boss, title nameplate, and additive pure-black fireball VFX
   directly onto the primary Act 1 backdrop BEFORE Wave-2B stage integration so style mismatches
   (e.g. cartoon ink-line map vs PBR metal ship, beige clay boss, halo fringes) are caught in 5s.
2. Provides reusable Magenta (#FF00FF) Chroma-Key + Despill (`extract_magenta_chroma_rgba`) and
   Pure-Black Additive VFX (`extract_black_additive_vfx`) helpers for all future games.
"""

from __future__ import annotations

import argparse
import json
from collections import deque
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
from PIL import Image, ImageDraw


def _dilate_bool(mask: np.ndarray, radius: int = 1) -> np.ndarray:
    out = mask.copy()
    for dy in range(-radius, radius + 1):
        for dx in range(-radius, radius + 1):
            if dx == 0 and dy == 0:
                continue
            shifted = np.roll(np.roll(mask, dy, axis=0), dx, axis=1)
            if dy > 0:
                shifted[:dy, :] = False
            elif dy < 0:
                shifted[dy:, :] = False
            if dx > 0:
                shifted[:, :dx] = False
            elif dx < 0:
                shifted[:, dx:] = False
            out |= shifted
    return out


def extract_magenta_chroma_rgba(crop_rgb: np.ndarray, choke_px: int = 1) -> np.ndarray:
    """Zero-halo Magenta (#FF00FF) chroma-key extractor with boundary spill decontamination."""
    pad = 4
    ph = crop_rgb.shape[0] + 2 * pad
    pw = crop_rgb.shape[1] + 2 * pad
    rgb = np.empty((ph, pw, 3), dtype=np.float32)
    rgb[:, :, 0] = 255.0
    rgb[:, :, 1] = 0.0
    rgb[:, :, 2] = 255.0
    rgb[pad:-pad, pad:-pad, :] = crop_rgb.astype(np.float32)

    r, g, b = rgb[:, :, 0], rgb[:, :, 1], rgb[:, :, 2]
    magenta_score = np.minimum(r, b) - g
    rb_balance = np.abs(r - b)
    bg_cand = (magenta_score > 48.0) & (rb_balance < 85.0) & (g < 170.0)

    exterior = np.zeros((ph, pw), dtype=bool)
    q: deque[Tuple[int, int]] = deque()
    for x in range(pw):
        for y in (0, ph - 1):
            if bg_cand[y, x] and not exterior[y, x]:
                exterior[y, x] = True
                q.append((y, x))
    for y in range(1, ph - 1):
        for x in (0, pw - 1):
            if bg_cand[y, x] and not exterior[y, x]:
                exterior[y, x] = True
                q.append((y, x))
    while q:
        cy, cx = q.popleft()
        for ny, nx in ((cy - 1, cx), (cy + 1, cx), (cy, cx - 1), (cy, cx + 1)):
            if 0 <= ny < ph and 0 <= nx < pw and bg_cand[ny, nx] and not exterior[ny, nx]:
                exterior[ny, nx] = True
                q.append((ny, nx))

    exterior |= (magenta_score > 110.0) & (rb_balance < 45.0) & (g < 75.0)
    alpha = np.where(exterior, 0.0, 255.0).astype(np.float32)

    for _ in range(choke_px):
        trans = alpha <= 20.0
        shell = (~trans) & _dilate_bool(trans, radius=1)
        alpha[shell & (magenta_score > 20.0) & (rb_balance < 90.0)] = 0.0

    trans = alpha <= 20.0
    boundary = (~trans) & _dilate_bool(trans, radius=3)
    spill = boundary & (magenta_score > 6.0)
    if np.any(spill):
        g_ref = rgb[spill, 1]
        rgb[spill, 0] = np.minimum(rgb[spill, 0], g_ref + 10.0)
        rgb[spill, 2] = np.minimum(rgb[spill, 2], g_ref + 10.0)

    alpha[alpha <= 20.0] = 0.0
    rgb[alpha == 0.0] = 0.0
    out = np.concatenate([np.clip(np.round(rgb), 0, 255), np.clip(np.round(alpha), 0, 255)[:, :, None]], axis=2)
    return out[pad:-pad, pad:-pad, :].astype(np.uint8)


def extract_black_additive_vfx(quad_rgb: np.ndarray, noise_floor: int = 10) -> np.ndarray:
    """Prepare pure-black (#000000) additive VFX frame with smooth radial edge falloff."""
    arr = quad_rgb.astype(np.float32)
    qh, qw = arr.shape[:2]
    yy = np.linspace(-1.0, 1.0, qh, dtype=np.float32)[:, None]
    xx = np.linspace(-1.0, 1.0, qw, dtype=np.float32)[None, :]
    rr = np.sqrt(xx * xx + yy * yy)
    fade = np.clip((0.96 - rr) / 0.16, 0.0, 1.0)[:, :, None]
    out = np.clip(np.round(arr * fade), 0, 255).astype(np.uint8)
    out[np.max(out, axis=2) < noise_floor] = 0
    return out


def _paste_centered_rgba(base: Image.Image, sprite_path: Path, cx: int, cy: int, max_w: int, max_h: int) -> bool:
    if not sprite_path.is_file():
        return False
    sp = Image.open(sprite_path).convert("RGBA")
    sp.thumbnail((max_w, max_h), Image.Resampling.LANCZOS)
    base.alpha_composite(sp, (cx - sp.width // 2, cy - sp.height // 2))
    return True


def _paste_additive_rgb(base: Image.Image, vfx_path: Path, cx: int, cy: int, size: int) -> bool:
    if not vfx_path.is_file():
        return False
    vfx = Image.open(vfx_path).convert("RGB")
    vfx.thumbnail((size, size), Image.Resampling.LANCZOS)
    bw, bh = base.size
    vw, vh = vfx.size
    x0 = max(0, cx - vw // 2)
    y0 = max(0, cy - vh // 2)
    x1 = min(bw, x0 + vw)
    y1 = min(bh, y0 + vh)
    if x1 <= x0 or y1 <= y0:
        return False
    base_arr = np.array(base.convert("RGB")).astype(np.int32)
    vfx_arr = np.array(vfx).astype(np.int32)[: y1 - y0, : x1 - x0]
    base_arr[y0:y1, x0:x1] = np.clip(base_arr[y0:y1, x0:x1] + vfx_arr, 0, 255)
    base.paste(Image.fromarray(base_arr.astype(np.uint8), mode="RGB").convert("RGBA"))
    return True


def build_lookdev_coherence_preview(project_root: Path, out_path: Optional[Path] = None) -> Dict[str, Any]:
    """
    Generate a 2-panel Look-Dev Style Coherence Preview (`audit/lookdev_coherence_preview.png`):
    - Left (540x960): Live in-world staging (Backdrop + Title Plaque + Hero + Enemies + Boss + Additive Fireball)
    - Right (540x960): Dark/mid-tone sprite turntable inspecting cutout quality & material unity across assets.
    """
    baked = project_root / "baked_assets"
    target_out = out_path or (project_root / "audit" / "lookdev_coherence_preview.png")
    target_out.parent.mkdir(parents=True, exist_ok=True)

    bg_candidates = sorted(p for p in baked.glob("bg_*.png") if not p.stem.endswith("_n"))
    left = Image.new("RGBA", (540, 960), (10, 20, 34, 255))
    if bg_candidates:
        bg = Image.open(bg_candidates[0]).convert("RGBA").resize((540, 960), Image.Resampling.LANCZOS)
        left.alpha_composite(bg)

    placed: List[str] = []
    # Title crest at top
    for cname in ("title_crest_emblem.png", "title_plaque.png"):
        if _paste_centered_rgba(left, baked / cname, 270, 92, 490, 175):
            placed.append(cname)
            break

    # Boss upper-center
    if _paste_centered_rgba(left, baked / "boss_hull.png", 270, 290, 165, 220):
        placed.append("boss_hull.png")
    _paste_centered_rgba(left, baked / "boss_wing_left.png", 172, 295, 96, 170)
    _paste_centered_rgba(left, baked / "boss_wing_right.png", 368, 295, 96, 170)

    # Enemy squadron mid-screen
    enemy_paths = [p for p in sorted(baked.glob("enemy_*.png")) if not p.stem.endswith("_n")][:4]
    xs = [95, 210, 330, 445]
    for ep, ex in zip(enemy_paths, xs):
        if _paste_centered_rgba(left, ep, ex, 505, 92, 92):
            placed.append(ep.name)

    # Additive fireball VFX mid-left
    vfx_paths = sorted(baked.glob("vfx_explosion_*.png"))
    if vfx_paths:
        pick_vfx = vfx_paths[1] if len(vfx_paths) > 1 else vfx_paths[0]
        if _paste_additive_rgb(left, pick_vfx, 150, 405, 165):
            placed.append(pick_vfx.name)

    # Hero fighter lower-center
    hero_candidates = [baked / "hero_run_0.png", baked / "hero_idle.png"]
    for hp in hero_candidates:
        if _paste_centered_rgba(left, hp, 270, 745, 118, 124):
            placed.append(hp.name)
            break

    # Right panel: dark turntable showing all key sprites side by side for halo/style inspection
    right = Image.new("RGBA", (540, 960), (14, 20, 30, 255))
    draw = ImageDraw.Draw(right)
    draw.rectangle([16, 16, 524, 54], fill=(22, 34, 52, 255), outline=(56, 189, 248, 255))
    draw.text((28, 28), "LUDUS v4.4 LOOK-DEV ASSET COHERENCE TURNTABLE", fill=(235, 246, 255, 255))

    turntable_items = [
        p for p in sorted(baked.glob("*.png"))
        if not p.stem.endswith("_n")
        and not p.name.startswith(("bg_", "hald_lut", "vfx_"))
    ][:12]
    cols = 3
    cell_w, cell_h = 166, 205
    for idx, sp_p in enumerate(turntable_items):
        r_idx, c_idx = divmod(idx, cols)
        cx = 22 + c_idx * cell_w + cell_w // 2
        cy = 76 + r_idx * cell_h + cell_h // 2
        draw.rectangle(
            [cx - cell_w // 2 + 4, cy - cell_h // 2 + 4, cx + cell_w // 2 - 4, cy + cell_h // 2 - 4],
            fill=(20, 28, 40, 255),
            outline=(48, 72, 102, 255),
        )
        _paste_centered_rgba(right, sp_p, cx, cy - 10, cell_w - 24, cell_h - 44)
        draw.text((cx - cell_w // 2 + 10, cy + cell_h // 2 - 22), sp_p.stem[:20], fill=(186, 214, 242, 255))

    sheet = Image.new("RGB", (1080, 960), (8, 14, 24))
    sheet.paste(left.convert("RGB"), (0, 0))
    sheet.paste(right.convert("RGB"), (540, 0))
    sheet.save(target_out, format="PNG")
    return {
        "preview_path": str(target_out),
        "width": 1080,
        "height": 960,
        "placed_in_stage": placed,
        "turntable_count": len(turntable_items),
        "has_additive_vfx": bool(vfx_paths),
    }


def main() -> int:
    ap = argparse.ArgumentParser(description="LUDUS-HARNESS v4.4 Look-Dev Style Coherence Preview Generator")
    ap.add_argument("--project-root", required=True)
    ap.add_argument("--out", default="")
    args = ap.parse_args()
    res = build_lookdev_coherence_preview(
        Path(args.project_root),
        Path(args.out) if args.out else None,
    )
    print(json.dumps(res, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
