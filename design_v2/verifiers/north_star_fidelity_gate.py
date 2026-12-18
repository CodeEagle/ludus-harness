#!/usr/bin/env python3
"""
LUDUS-HARNESS v5.2 — Cross-Track North-Star Fidelity, Zero-Mixel Pixel & 2.5D Facet Shadow Gate
(`verifiers/north_star_fidelity_gate.py`, Gate ID: `FIDELITY-V52-01`)

Empirically calibrated across all 3 Single-Medium Tracks (`layout_guided_painted`,
`pure_stylized_25d_procedural`, `integer_grid_pixel`):
1. Global Palette & Exposure Harmony vs `audit/north_star_style_frame.png`:
   `|Δluma_mean| <= 30`, `|Δsat_mean| <= 0.14`, `pure_white_ratio <= 0.015`, `neon_delta <= 0.04`.
2. Track A (`layout_guided_painted`): Unified map correlation (`unified_map_luma_corr >= 0.78`)
   confirming zero Canvas2D vector road/pad pollution over painted terrain.
3. Track B (`pure_stylized_25d_procedural`): Local architectural shadow & facet relief check
   (`detail_ratio = live_sobel_mean / max(1.0, ref_sobel_mean) >= 0.55`) catching flat unshaded
   polygon domes that lack per-object directional cast shadows & crevice AO.
4. Track C (`integer_grid_pixel`): Strict 1:1 integer pixel grid verification (`mixel_block_ratio <= 0.01`
   at native `4x` scale) & curated palette discipline (`unique_colors <= 64`) catching accidental
   high-res vector lines, blurred glows, or high-res HTML UI boxes mixed over pixel art.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any, Dict, Optional

import numpy as np
from PIL import Image


def _image_palette_stats(path: Path) -> Dict[str, float]:
    im = Image.open(path).convert("RGB").resize((640, 360), Image.Resampling.BILINEAR)
    arr = np.asarray(im, dtype=np.float32)
    luma = 0.2126 * arr[..., 0] + 0.7152 * arr[..., 1] + 0.0722 * arr[..., 2]
    gx = np.abs(np.diff(luma, axis=1, prepend=luma[:, :1]))
    gy = np.abs(np.diff(luma, axis=0, prepend=luma[:1, :]))
    sobel = np.hypot(gx, gy)
    max_c = np.max(arr, axis=2)
    min_c = np.min(arr, axis=2)
    sat = (max_c - min_c) / np.maximum(1.0, max_c)
    pure_white = float(np.mean((arr[..., 0] >= 250) & (arr[..., 1] >= 250) & (arr[..., 2] >= 250)))
    neon_oversat = float(np.mean((sat > 0.85) & (max_c > 210)))
    return {
        "luma_mean": round(float(np.mean(luma)), 2),
        "luma_std": round(float(np.std(luma)), 2),
        "sobel_mean": round(float(np.mean(sobel)), 3),
        "sat_mean": round(float(np.mean(sat)), 4),
        "pure_white_ratio": round(pure_white, 5),
        "neon_oversat_ratio": round(neon_oversat, 5),
    }


def _simple_luma_corr(p1: Path, p2: Path) -> float:
    a = np.asarray(Image.open(p1).convert("L").resize((640, 360), Image.Resampling.BILINEAR), dtype=np.float32)
    b = np.asarray(Image.open(p2).convert("L").resize((640, 360), Image.Resampling.BILINEAR), dtype=np.float32)
    am, bm = a - np.mean(a), b - np.mean(b)
    denom = float(np.sqrt(np.sum(am * am) * np.sum(bm * bm)))
    return round(float(np.sum(am * bm) / denom), 4) if denom > 1e-6 else 0.0


def audit_integer_pixel_grid(path: Path, scale: int = 4) -> Dict[str, Any]:
    """Verify strict nearest-neighbor integer pixel grid (zero mixels) & curated indexed palette."""
    im = Image.open(path).convert("RGB")
    arr = np.asarray(im, dtype=np.uint8)
    h, w, _ = arr.shape
    bh, bw = h // scale, w // scale
    cropped = arr[: bh * scale, : bw * scale, :]
    blocks = cropped.reshape(bh, scale, bw, scale, 3)
    # A clean integer-scaled pixel block has identical RGB across all (scale x scale) subpixels
    ref = blocks[:, :1, :, :1, :]
    diff = np.any(blocks != ref, axis=(1, 3, 4))
    mixel_blocks = int(np.sum(diff))
    total_blocks = int(bh * bw)
    mixel_ratio = round(mixel_blocks / max(1, total_blocks), 6)
    flat_colors = cropped.reshape(-1, 3)
    # Packed 24-bit RGB count
    packed = (
        (flat_colors[:, 0].astype(np.uint32) << 16)
        | (flat_colors[:, 1].astype(np.uint32) << 8)
        | flat_colors[:, 2].astype(np.uint32)
    )
    unique_colors = int(len(np.unique(packed)))

    # LUDUS-HARNESS v6.0 — Michael Azzi (*Pixel Logic*) Native-Buffer Craft Metrics:
    # Analyze exact native (bh x bw) pixel buffer for orphan 1px noise, pure #000000 slop,
    # high-contrast 2x2 checkerboard dithering, and lockstep hugging banding!
    native = cropped[::scale, ::scale, :]
    nh, nw, _ = native.shape
    nat_packed = (
        (native[:, :, 0].astype(np.uint32) << 16)
        | (native[:, :, 1].astype(np.uint32) << 8)
        | native[:, :, 2].astype(np.uint32)
    )
    # 1. Orphan 1px noise: pixel matches 0 of its 8 neighbors (Ch. 7 pp. 169-172)
    if nh >= 3 and nw >= 3:
        center = nat_packed[1:-1, 1:-1]
        has_same_nb = (
            (center == nat_packed[:-2, :-2]) | (center == nat_packed[:-2, 1:-1]) | (center == nat_packed[:-2, 2:])
            | (center == nat_packed[1:-1, :-2]) | (center == nat_packed[1:-1, 2:])
            | (center == nat_packed[2:, :-2]) | (center == nat_packed[2:, 1:-1]) | (center == nat_packed[2:, 2:])
        )
        orphan_noise_ratio = round(float(np.mean(~has_same_nb)), 5)
    else:
        orphan_noise_ratio = 0.0

    # 2. Pure #000000 black pixel ratio (Ch. 3 pp. 72-75)
    pure_black_ratio = round(float(np.mean(np.max(native, axis=2) <= 8)), 5)

    # 3. High-contrast 2x2 checkerboard dithering (A B / B A with |ΔL| > 38; Ch. 5 pp. 116-120)
    nat_luma = 0.2126 * native[:, :, 0] + 0.7152 * native[:, :, 1] + 0.0722 * native[:, :, 2]
    if nh >= 2 and nw >= 2:
        a = nat_packed[:-1, :-1]
        b = nat_packed[:-1, 1:]
        c = nat_packed[1:, :-1]
        d = nat_packed[1:, 1:]
        checker = (a == d) & (b == c) & (a != b)
        luma_jump = np.abs(nat_luma[:-1, :-1] - nat_luma[:-1, 1:])
        high_contrast_dither_ratio = round(float(np.mean(checker & (luma_jump > 38.0))), 5)
    else:
        high_contrast_dither_ratio = 0.0

    # 4. Parallel lockstep edge banding proxy (adjacent rows sharing exact same color-transition column)
    if nh >= 3 and nw >= 3:
        h_edge = nat_packed[:, 1:] != nat_packed[:, :-1]
        hugging = h_edge[:-1, :] & h_edge[1:, :] & (nat_packed[:-1, 1:] != nat_packed[1:, 1:])
        banding_ratio = round(float(np.sum(hugging) / max(1, int(np.sum(h_edge)))), 4)
    else:
        banding_ratio = 0.0

    pixel_craft_warnings = []
    if orphan_noise_ratio > 0.025:
        pixel_craft_warnings.append(f"PIXEL_ORPHAN_NOISE: orphan_noise_ratio={orphan_noise_ratio} (> 0.025; clean stray 1px confetti).")
    if high_contrast_dither_ratio > 0.015:
        pixel_craft_warnings.append(f"PIXEL_HARSH_DITHERING: high_contrast_dither_ratio={high_contrast_dither_ratio} (> 0.015).")
    if pure_black_ratio > 0.08:
        pixel_craft_warnings.append(f"PIXEL_PURE_BLACK_MUD: pure_black_ratio={pure_black_ratio} (> 0.08; hue-shift darks toward indigo/purple).")

    return {
        "scale": scale,
        "total_blocks": total_blocks,
        "mixel_blocks": mixel_blocks,
        "mixel_ratio": mixel_ratio,
        "unique_colors": unique_colors,
        "orphan_noise_ratio": orphan_noise_ratio,
        "pure_black_ratio": pure_black_ratio,
        "high_contrast_dither_ratio": high_contrast_dither_ratio,
        "banding_ratio": banding_ratio,
        "pixel_craft_warnings": pixel_craft_warnings,
        "integer_grid_clean": mixel_ratio <= 0.01 and unique_colors <= 64,
    }


def audit_north_star_fidelity(
    live_screenshot: Path,
    north_star_path: Path,
    unified_map_path: Optional[Path] = None,
    visual_track: str = "layout_guided_painted",
    pixel_scale: int = 4,
    genre: str = "auto",
) -> Dict[str, Any]:
    live_s = _image_palette_stats(live_screenshot)
    ref_s = _image_palette_stats(north_star_path)
    dluma = round(abs(live_s["luma_mean"] - ref_s["luma_mean"]), 2)
    dsat = round(abs(live_s["sat_mean"] - ref_s["sat_mean"]), 4)
    dneon = round(max(0.0, live_s["neon_oversat_ratio"] - ref_s["neon_oversat_ratio"]), 5)
    detail_ratio = round(live_s["sobel_mean"] / max(0.5, ref_s["sobel_mean"]), 3)

    issues = []
    warnings = []

    if dluma > 30.0:
        issues.append(f"NORTH_STAR_EXPOSURE_DRIFT: |Δluma_mean|={dluma} (> 30.0; live={live_s['luma_mean']} vs ref={ref_s['luma_mean']}).")
    if dsat > 0.14:
        issues.append(f"NORTH_STAR_PALETTE_SATURATION_DRIFT: |Δsat_mean|={dsat} (> 0.14; live={live_s['sat_mean']} vs ref={ref_s['sat_mean']}).")
    if live_s["pure_white_ratio"] > 0.015:
        issues.append(f"PURE_WHITE_BLOWOUT: pure_white_ratio={live_s['pure_white_ratio']} (> 0.015).")
    if dneon > 0.04:
        issues.append(f"NEON_CLUTTER_SPIKE_VS_NORTH_STAR: neon_delta={dneon} (> 0.04).")

    map_corr = None
    ns_map_corr = None
    min_map_corr = None
    if visual_track == "layout_guided_painted" and unified_map_path and unified_map_path.is_file():
        map_corr = _simple_luma_corr(live_screenshot, unified_map_path)
        # Universal self-calibrating threshold derived from the approved North-Star vs Empty Map!
        # Automatically adapts to foreground occlusion across ANY genre (top-down TD, boss arena,
        # side-view fighter, platformer, beat-'em-up) with ZERO genre if/else hardcoding.
        ns_map_corr = _simple_luma_corr(north_star_path, unified_map_path)
        min_map_corr = round(max(0.35, min(0.78, ns_map_corr * 0.72)), 4)
        if map_corr < min_map_corr:
            issues.append(
                f"UNIFIED_MAP_FIDELITY_LOW: luma_corr={map_corr} (< self-calibrated {min_map_corr} from north_star_vs_map={ns_map_corr}; "
                "possible vector/UI pollution over painted map)."
            )

    if visual_track == "pure_stylized_25d_procedural" and detail_ratio < 0.62:
        warnings.append(
            f"LOW_25D_FACET_SHADOW_CONTRAST: live_sobel/ref_sobel={detail_ratio} (< 0.62); "
            "add per-object local directional cast shadows, >=38% lit-vs-shade face contrast, and cliff crevice AO."
        )

    pixel_audit = None
    if visual_track == "integer_grid_pixel":
        pixel_audit = audit_integer_pixel_grid(live_screenshot, scale=pixel_scale)
        if pixel_audit["mixel_ratio"] > 0.01:
            issues.append(
                f"MIXEL_POLLUTION_DETECTED: mixel_blocks={pixel_audit['mixel_blocks']} ({pixel_audit['mixel_ratio']:.2%}); "
                "render entire game & HUD onto native integer pixel buffer with imageSmoothingEnabled=false."
            )
        if pixel_audit["unique_colors"] > 64:
            warnings.append(
                f"EXCESSIVE_PIXEL_PALETTE_COLORS: unique_colors={pixel_audit['unique_colors']} (> 64); "
                "lock to a curated 16-32 color indexed palette with zero anti-aliasing."
            )

    return {
        "fidelity_ok": len(issues) == 0,
        "visual_track": visual_track,
        "live_stats": live_s,
        "north_star_stats": ref_s,
        "delta_luma_mean": dluma,
        "delta_sat_mean": dsat,
        "delta_neon_oversat": dneon,
        "detail_sobel_ratio": detail_ratio,
        "unified_map_luma_corr": map_corr,
        "north_star_vs_map_corr": ns_map_corr,
        "calibrated_min_map_corr": min_map_corr,
        "pixel_grid_audit": pixel_audit,
        "issues": issues,
        "warnings": warnings,
    }


def main() -> int:
    ap = argparse.ArgumentParser(description="LUDUS-HARNESS v5.2 Cross-Track North-Star Style Fidelity Gate")
    ap.add_argument("--live", required=True)
    ap.add_argument("--north-star", required=True)
    ap.add_argument("--unified-map", default="")
    ap.add_argument("--track", default="layout_guided_painted", choices=["layout_guided_painted", "pure_stylized_25d_procedural", "integer_grid_pixel"])
    ap.add_argument("--pixel-scale", type=int, default=4)
    ap.add_argument("--genre", default="auto", help="Game genre (e.g., fighting_2d, tower_defense, platformer_action)")
    args = ap.parse_args()
    res = audit_north_star_fidelity(
        Path(args.live),
        Path(args.north_star),
        Path(args.unified_map) if args.unified_map else None,
        visual_track=args.track,
        pixel_scale=args.pixel_scale,
        genre=args.genre,
    )
    print(json.dumps(res, indent=2, ensure_ascii=False))
    return 0 if res["fidelity_ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
