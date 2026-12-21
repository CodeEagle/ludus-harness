#!/usr/bin/env python3
"""
LUDUS-HARNESS v7.2 — Universal North-Star Visual Convergence Comparator
(`verifiers/north_star_visual_loop_diff.py`, Tool ID: `VISUAL-LOOP-DIFF-V72-01`)

100% game-agnostic, pure NumPy + Pillow + OKLab/OKLCH perceptual comparator for iterative
Look-Dev convergence loops. Compares any North-Star reference image (`--ref`) against a live
game screenshot (`--live`), automatically stripping cinema letterbox bars before evaluation,
renders a stacked top-vs-bottom visual comparison sheet (`--out-sheet`), and reports 4
orthogonal cross-genre visual convergence metrics plus quadrant-level text diagnostics:

  1. 4-Quadrant OKLab Regional Color & Luminance Distance (TL / TR / BL / BR `ΔE_OK`)
  2. Global Exposure Mean Difference (`|ΔL_OKLab|`)
  3. OKLCH 2D Hue-Chroma Gamut Bhattacharyya Similarity (`0..1`)
  4. Mid-Frequency Detail Spectrum Ratio (DoG `σ=1..4px`, ideal `1.0`)

Produces a composite `visual_parity_score` (`0..100`) and actionable per-quadrant diagnostics
(too dark / too bright / too cool / too warm / low detail / noisy) to guide the next iteration.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
from PIL import Image, ImageDraw

VERIFIERS_DIR = Path(__file__).resolve().parent
if str(VERIFIERS_DIR) not in sys.path:
    sys.path.insert(0, str(VERIFIERS_DIR))

from detail_density_gate import _gaussian_blur_f32
from oklch_palette_engine import oklab_to_oklch, rgb_to_oklab
from readability_25d_gate import detect_active_viewport_bounds

TOOL_ID = "VISUAL-LOOP-DIFF-V72-01"

QUADRANT_NAMES = ("top_left", "top_right", "bottom_left", "bottom_right")


def _crop_active_viewport(rgb_arr: np.ndarray) -> Tuple[np.ndarray, Dict[str, Any]]:
    """Strip dark cinema letterbox bars while preserving full frame on degenerate/black inputs."""
    y0, y1, info = detect_active_viewport_bounds(rgb_arr)
    return rgb_arr[y0:y1, :, :], info


def _compute_oklch_2d_hist(oklab: np.ndarray, hue_bins: int = 18, chroma_bins: int = 6) -> np.ndarray:
    """
    Compute an L1-normalized joint OKLCH (hue, chroma) distribution with a dedicated
    achromatic bin for low-chroma pixels (`C < 0.018`), avoiding undefined hue jitter.
    """
    lch = oklab_to_oklch(oklab)
    C = lch[:, :, 1].ravel()
    H = lch[:, :, 2].ravel()

    achromatic_mask = C < 0.018
    achrom_count = float(np.sum(achromatic_mask))

    c_chrom = C[~achromatic_mask]
    h_chrom = H[~achromatic_mask]

    if c_chrom.size > 0:
        h_edges = np.linspace(0.0, 360.0, hue_bins + 1)
        c_edges = np.linspace(0.018, 0.34, chroma_bins + 1)
        hist2d, _, _ = np.histogram2d(
            h_chrom,
            np.clip(c_chrom, 0.018, 0.3399),
            bins=(h_edges, c_edges),
        )
        flat = np.concatenate([[achrom_count], hist2d.ravel().astype(np.float64)])
    else:
        flat = np.zeros(1 + hue_bins * chroma_bins, dtype=np.float64)
        flat[0] = achrom_count

    total = float(np.sum(flat))
    if total <= 0.0:
        return np.zeros_like(flat)
    return flat / total


def _bhattacharyya_similarity(p: np.ndarray, q: np.ndarray) -> float:
    return float(np.clip(np.sum(np.sqrt(np.maximum(p, 0.0) * np.maximum(q, 0.0))), 0.0, 1.0))


def _dog_bandpass_energy(L_field: np.ndarray, sigma_lo: float = 1.0, sigma_hi: float = 4.0) -> np.ndarray:
    """Mid-frequency Difference-of-Gaussians energy map on perceptual OKLab L."""
    g_lo = _gaussian_blur_f32(L_field, sigma_lo)
    g_hi = _gaussian_blur_f32(L_field, sigma_hi)
    return np.abs(g_lo - g_hi).astype(np.float32)


def _quantize_3tone_massing_grid(L_field: np.ndarray, grid_w: int = 32, grid_h: int = 18) -> np.ndarray:
    """Downsample luminance L to a coarse layout grid and quantize to 3 tonal tiers (-1, 0, +1)."""
    im = Image.fromarray(L_field.astype(np.float32), mode="F").resize((grid_w, grid_h), Image.Resampling.LANCZOS)
    g = np.asarray(im, dtype=np.float64).ravel()
    if float(np.std(g)) < 1e-6:
        return np.zeros_like(g)
    q33, q67 = np.percentile(g, [33.33, 66.67])
    if q67 - q33 < 1e-6:
        mu = float(np.mean(g))
        return np.where(g > mu + 1e-6, 1.0, np.where(g < mu - 1e-6, -1.0, 0.0))
    return np.where(g <= q33, -1.0, np.where(g >= q67, 1.0, 0.0))


def _pearson_corr(x: np.ndarray, y: np.ndarray) -> float:
    xz = x - float(np.mean(x))
    yz = y - float(np.mean(y))
    denom = math.sqrt(float(np.sum(xz * xz)) * float(np.sum(yz * yz)))
    if denom < 1e-9:
        return 0.0
    return float(np.clip(float(np.sum(xz * yz)) / denom, -1.0, 1.0))


def _diagnose_quadrant(
    name: str,
    dL: float,
    da: float,
    db: float,
    delta_e: float,
    dog_ratio: float,
) -> List[str]:
    notes: List[str] = []
    if dL < -0.055:
        notes.append(f"too dark (ΔL={dL:+.3f})")
    elif dL > 0.055:
        notes.append(f"too bright (ΔL={dL:+.3f})")

    # OKLab b+ = yellow/amber warmth, b- = blue/cool; a+ = red/magenta, a- = green/emerald
    if db < -0.030:
        notes.append(f"too cool/blue (Δb={db:+.3f})")
    elif db > 0.030:
        notes.append(f"too warm/yellow (Δb={db:+.3f})")

    if da < -0.028:
        notes.append(f"too green/cyan (Δa={da:+.3f})")
    elif da > 0.028:
        notes.append(f"too red/magenta (Δa={da:+.3f})")

    if dog_ratio < 0.65:
        notes.append(f"under-detailed/foggy (DoG ratio={dog_ratio:.2f})")
    elif dog_ratio > 1.55:
        notes.append(f"over-noisy/busy (DoG ratio={dog_ratio:.2f})")

    if not notes and delta_e < 0.06:
        notes.append("aligned")
    elif not notes:
        notes.append(f"mild tint drift (ΔE={delta_e:.3f})")
    return notes


def _render_comparison_sheet(
    ref_crop: np.ndarray,
    live_crop: np.ndarray,
    report: Dict[str, Any],
    out_sheet: Path,
    sheet_width: int = 960,
) -> None:
    """Stack Reference (top) and letterbox-stripped Live (bottom) at identical width with metric strip."""
    ref_im = Image.fromarray(ref_crop, mode="RGB")
    live_im = Image.fromarray(live_crop, mode="RGB")

    ref_h = max(120, int(round(sheet_width * ref_im.height / max(1, ref_im.width))))
    live_h = max(120, int(round(sheet_width * live_im.height / max(1, live_im.width))))

    ref_resized = ref_im.resize((sheet_width, ref_h), Image.Resampling.LANCZOS)
    live_resized = live_im.resize((sheet_width, live_h), Image.Resampling.LANCZOS)

    header_h = 26
    footer_h = 84
    total_h = header_h + ref_h + header_h + live_h + footer_h
    sheet = Image.new("RGB", (sheet_width, total_h), (11, 16, 22))
    draw = ImageDraw.Draw(sheet)

    # Top header + Reference
    draw.rectangle((0, 0, sheet_width, header_h), fill=(16, 28, 34))
    draw.text(
        (12, 7),
        f"NORTH-STAR REFERENCE ({ref_im.width}x{ref_im.height} active)",
        fill=(140, 232, 220),
    )
    sheet.paste(ref_resized, (0, header_h))

    # Mid header + Live
    mid_y = header_h + ref_h
    draw.rectangle((0, mid_y, sheet_width, mid_y + header_h), fill=(26, 22, 16))
    draw.text(
        (12, mid_y + 7),
        f"LIVE CAPTURE ({live_im.width}x{live_im.height} active, letterbox stripped)",
        fill=(255, 204, 108),
    )
    sheet.paste(live_resized, (0, mid_y + header_h))

    # Footer diagnostics strip
    foot_y = mid_y + header_h + live_h
    draw.rectangle((0, foot_y, sheet_width, total_h), fill=(12, 17, 23))
    draw.line((0, foot_y, sheet_width, foot_y), fill=(52, 92, 92), width=2)

    score = report["visual_parity_score"]
    m = report["metrics"]
    summary_line = (
        f"PARITY SCORE: {score:.1f}/100  |  "
        f"4-Quad ΔE_OK: {m['mean_quadrant_delta_e_ok']:.3f}  |  "
        f"|ΔL|: {m['global_exposure_abs_delta_l']:.3f} ({m['global_exposure_signed_delta_l']:+.3f})  |  "
        f"OKLCH BC: {m['oklch_bhattacharyya_similarity']:.3f}  |  "
        f"DoG Ratio: {m['mid_freq_dog_ratio']:.2f}"
    )
    score_col = (104, 244, 172) if score >= 78.0 else (255, 198, 96) if score >= 60.0 else (255, 108, 118)
    draw.text((12, foot_y + 8), summary_line, fill=score_col)

    quads = report["quadrants"]
    q_line_1 = (
        f"TL: {', '.join(quads['top_left']['diagnostics'][:2])}   ||   "
        f"TR: {', '.join(quads['top_right']['diagnostics'][:2])}"
    )
    q_line_2 = (
        f"BL: {', '.join(quads['bottom_left']['diagnostics'][:2])}   ||   "
        f"BR: {', '.join(quads['bottom_right']['diagnostics'][:2])}"
    )
    draw.text((12, foot_y + 32), q_line_1[:135], fill=(196, 214, 224))
    draw.text((12, foot_y + 54), q_line_2[:135], fill=(196, 214, 224))

    out_sheet.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out_sheet)


def compare_north_star_visual_loop(
    ref_path: Path,
    live_path: Path,
    *,
    out_sheet: Optional[Path] = None,
    eval_width: int = 640,
    sheet_width: int = 960,
) -> Dict[str, Any]:
    """
    Compare a North-Star reference image against a live capture in perceptual OKLab/OKLCH space.
    """
    ref_raw = np.asarray(Image.open(ref_path).convert("RGB"), dtype=np.uint8)
    live_raw = np.asarray(Image.open(live_path).convert("RGB"), dtype=np.uint8)

    ref_crop, ref_bounds = _crop_active_viewport(ref_raw)
    live_crop, live_bounds = _crop_active_viewport(live_raw)

    # Align both cropped viewports onto an identical evaluation grid (preserving ref aspect ratio)
    eval_w = max(64, int(eval_width))
    eval_h = max(48, int(round(eval_w * ref_crop.shape[0] / max(1, ref_crop.shape[1]))))
    # Ensure even dimensions for exact 2x2 quadrant split
    eval_w += eval_w % 2
    eval_h += eval_h % 2

    ref_eval = np.asarray(
        Image.fromarray(ref_crop, mode="RGB").resize((eval_w, eval_h), Image.Resampling.LANCZOS),
        dtype=np.float32,
    )
    live_eval = np.asarray(
        Image.fromarray(live_crop, mode="RGB").resize((eval_w, eval_h), Image.Resampling.LANCZOS),
        dtype=np.float32,
    )

    ref_lab = rgb_to_oklab(ref_eval)
    live_lab = rgb_to_oklab(live_eval)

    # 1. Global exposure difference
    ref_mean_L = float(np.mean(ref_lab[:, :, 0]))
    live_mean_L = float(np.mean(live_lab[:, :, 0]))
    signed_dL = live_mean_L - ref_mean_L
    abs_dL = abs(signed_dL)

    # 2. Resolution-fair Mid-frequency DoG (sigma = 1..4px) energy maps
    # When ref_crop is smaller than eval_w, downsample BOTH ref_crop and live_crop fairly to dog_w
    # so upscaling a lower-res ref never artificially inflates live's DoG ratio.
    dog_w = min(eval_w, max(64, int(ref_crop.shape[1])))
    dog_w -= dog_w % 2
    dog_h = max(48, int(round(dog_w * ref_crop.shape[0] / max(1, ref_crop.shape[1]))))
    dog_h += dog_h % 2

    if dog_w == eval_w and dog_h == eval_h:
        ref_dog_L = ref_lab[:, :, 0]
        live_dog_L = live_lab[:, :, 0]
    else:
        ref_dog_rgb = np.asarray(
            Image.fromarray(ref_crop, mode="RGB").resize((dog_w, dog_h), Image.Resampling.LANCZOS),
            dtype=np.float32,
        )
        live_dog_rgb = np.asarray(
            Image.fromarray(live_crop, mode="RGB").resize((dog_w, dog_h), Image.Resampling.LANCZOS),
            dtype=np.float32,
        )
        ref_dog_L = rgb_to_oklab(ref_dog_rgb)[:, :, 0]
        live_dog_L = rgb_to_oklab(live_dog_rgb)[:, :, 0]

    ref_dog_map = _dog_bandpass_energy(ref_dog_L, 1.0, 4.0)
    live_dog_map = _dog_bandpass_energy(live_dog_L, 1.0, 4.0)
    ref_dog_mean = float(np.mean(ref_dog_map))
    live_dog_mean = float(np.mean(live_dog_map))
    dog_ratio = float(live_dog_mean / max(ref_dog_mean, 1e-5))

    # 3. 4-Quadrant OKLab regional distance + per-quadrant diagnostics
    half_h = eval_h // 2
    half_w = eval_w // 2
    slices = {
        "top_left": (slice(0, half_h), slice(0, half_w)),
        "top_right": (slice(0, half_h), slice(half_w, eval_w)),
        "bottom_left": (slice(half_h, eval_h), slice(0, half_w)),
        "bottom_right": (slice(half_h, eval_h), slice(half_w, eval_w)),
    }
    dog_half_h = dog_h // 2
    dog_half_w = dog_w // 2
    dog_slices = {
        "top_left": (slice(0, dog_half_h), slice(0, dog_half_w)),
        "top_right": (slice(0, dog_half_h), slice(dog_half_w, dog_w)),
        "bottom_left": (slice(dog_half_h, dog_h), slice(0, dog_half_w)),
        "bottom_right": (slice(dog_half_h, dog_h), slice(dog_half_w, dog_w)),
    }

    quadrants: Dict[str, Any] = {}
    quad_delta_es: List[float] = []
    diagnostics_flat: List[str] = []

    for qname in QUADRANT_NAMES:
        ys, xs = slices[qname]
        dys, dxs = dog_slices[qname]
        r_q = ref_lab[ys, xs, :]
        l_q = live_lab[ys, xs, :]

        r_mu = np.mean(r_q, axis=(0, 1))
        l_mu = np.mean(l_q, axis=(0, 1))
        dL_q = float(l_mu[0] - r_mu[0])
        da_q = float(l_mu[1] - r_mu[1])
        db_q = float(l_mu[2] - r_mu[2])
        de_q = float(math.sqrt(dL_q * dL_q + da_q * da_q + db_q * db_q))
        quad_delta_es.append(de_q)

        r_dog_q = float(np.mean(ref_dog_map[dys, dxs]))
        l_dog_q = float(np.mean(live_dog_map[dys, dxs]))
        dog_ratio_q = float(l_dog_q / max(r_dog_q, 1e-5))

        q_notes = _diagnose_quadrant(qname, dL_q, da_q, db_q, de_q, dog_ratio_q)
        diagnostics_flat.append(f"{qname}: {'; '.join(q_notes)}")
        quadrants[qname] = {
            "ref_oklab_mean": [round(float(r_mu[0]), 4), round(float(r_mu[1]), 4), round(float(r_mu[2]), 4)],
            "live_oklab_mean": [round(float(l_mu[0]), 4), round(float(l_mu[1]), 4), round(float(l_mu[2]), 4)],
            "delta_L": round(dL_q, 4),
            "delta_a": round(da_q, 4),
            "delta_b": round(db_q, 4),
            "delta_e_ok": round(de_q, 4),
            "dog_ratio": round(dog_ratio_q, 4),
            "diagnostics": q_notes,
        }

    mean_quad_de = float(np.mean(quad_delta_es))

    # 4. 3 horizontal depth bands (top 30% / mid 40% / bottom 30%): exposure + DoG parity
    y_mid_start = max(1, int(round(eval_h * 0.30)))
    y_bot_start = max(y_mid_start + 1, int(round(eval_h * 0.70)))
    band_slices = {
        "top": slice(0, y_mid_start),
        "mid": slice(y_mid_start, y_bot_start),
        "bottom": slice(y_bot_start, eval_h),
    }
    dog_y_mid = max(1, int(round(dog_h * 0.30)))
    dog_y_bot = max(dog_y_mid + 1, int(round(dog_h * 0.70)))
    dog_band_slices = {
        "top": slice(0, dog_y_mid),
        "mid": slice(dog_y_mid, dog_y_bot),
        "bottom": slice(dog_y_bot, dog_h),
    }
    bands: Dict[str, Dict[str, float]] = {}
    for bname, ys in band_slices.items():
        dys = dog_band_slices[bname]
        r_b_L = float(np.mean(ref_lab[ys, :, 0]))
        l_b_L = float(np.mean(live_lab[ys, :, 0]))
        dL_b = l_b_L - r_b_L
        r_b_dog = float(np.mean(ref_dog_map[dys, :]))
        l_b_dog = float(np.mean(live_dog_map[dys, :]))
        dog_ratio_b = float(l_b_dog / max(r_b_dog, 1e-5))
        bands[bname] = {
            "ref_L": round(r_b_L, 4),
            "live_L": round(l_b_L, 4),
            "delta_L": round(dL_b, 4),
            "ref_dog": round(r_b_dog, 5),
            "live_dog": round(l_b_dog, 5),
            "dog_ratio": round(dog_ratio_b, 4),
        }

    band_diagnostics: List[str] = []
    if bands["top"]["dog_ratio"] > 1.75:
        band_diagnostics.append("background_over_busy")
    if bands["bottom"]["delta_L"] < -0.10:
        band_diagnostics.append("foreground_under_lit")

    # 4b. Generic 3-Tone Composition Massing Correlation on 32x18 grid
    ref_mass_grid = _quantize_3tone_massing_grid(ref_lab[:, :, 0], grid_w=32, grid_h=18)
    live_mass_grid = _quantize_3tone_massing_grid(live_lab[:, :, 0], grid_w=32, grid_h=18)
    composition_massing_corr = _pearson_corr(ref_mass_grid, live_mass_grid)
    if composition_massing_corr < 0.20:
        diagnostics_flat.append("massing_mismatch")

    # 5. OKLCH 2D hue-chroma histogram Bhattacharyya similarity
    ref_hist = _compute_oklch_2d_hist(ref_lab)
    live_hist = _compute_oklch_2d_hist(live_lab)
    gamut_bc = _bhattacharyya_similarity(ref_hist, live_hist)

    # Sub-scores (0..100) calibrated so self-compare == 100 and degenerate monochrome/black < 30
    quadrant_score = 100.0 * math.exp(-((mean_quad_de / 0.24) ** 1.35))
    exposure_score = 100.0 * math.exp(-((abs_dL / 0.20) ** 1.40))
    gamut_score = 100.0 * gamut_bc
    log_dog = abs(math.log(max(dog_ratio, 1e-4)))
    detail_score = 100.0 * math.exp(-log_dog / 0.78)

    visual_parity_score = float(
        np.clip(
            0.35 * quadrant_score
            + 0.20 * exposure_score
            + 0.25 * gamut_score
            + 0.20 * detail_score,
            0.0,
            100.0,
        )
    )

    report: Dict[str, Any] = {
        "tool_id": TOOL_ID,
        "ref_path": str(ref_path),
        "live_path": str(live_path),
        "eval_grid": [eval_w, eval_h],
        "ref_active_viewport": ref_bounds,
        "live_active_viewport": live_bounds,
        "visual_parity_score": round(visual_parity_score, 2),
        "sub_scores": {
            "quadrant_color_temp_score": round(quadrant_score, 2),
            "global_exposure_score": round(exposure_score, 2),
            "oklch_gamut_score": round(gamut_score, 2),
            "mid_freq_detail_score": round(detail_score, 2),
        },
        "metrics": {
            "mean_quadrant_delta_e_ok": round(mean_quad_de, 4),
            "max_quadrant_delta_e_ok": round(float(max(quad_delta_es)), 4),
            "ref_mean_L_oklab": round(ref_mean_L, 4),
            "live_mean_L_oklab": round(live_mean_L, 4),
            "global_exposure_abs_delta_l": round(abs_dL, 4),
            "global_exposure_signed_delta_l": round(signed_dL, 4),
            "oklch_bhattacharyya_similarity": round(gamut_bc, 4),
            "ref_dog_mid_energy": round(ref_dog_mean, 5),
            "live_dog_mid_energy": round(live_dog_mean, 5),
            "mid_freq_dog_ratio": round(dog_ratio, 4),
            "composition_massing_corr": round(composition_massing_corr, 4),
        },
        "quadrants": quadrants,
        "bands": bands,
        "band_diagnostics": band_diagnostics,
        "diagnostics": diagnostics_flat,
    }

    if out_sheet is not None:
        _render_comparison_sheet(ref_crop, live_crop, report, out_sheet, sheet_width=sheet_width)
        report["out_sheet"] = str(out_sheet)

    return report


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Universal North-Star Visual Loop Comparator (OKLab/OKLCH/DoG)")
    parser.add_argument("--ref", required=True, type=Path, help="North-Star reference PNG/JPG path")
    parser.add_argument("--live", required=True, type=Path, help="Live game screenshot PNG/JPG path")
    parser.add_argument("--out-sheet", type=Path, default=None, help="Output stacked comparison PNG path")
    parser.add_argument("--json-out", type=Path, default=None, help="Optional JSON metrics output path")
    parser.add_argument("--eval-width", type=int, default=640, help="Internal comparison width (default: 640)")
    parser.add_argument("--sheet-width", type=int, default=960, help="Comparison sheet width (default: 960)")
    args = parser.parse_args(argv)

    report = compare_north_star_visual_loop(
        args.ref,
        args.live,
        out_sheet=args.out_sheet,
        eval_width=args.eval_width,
        sheet_width=args.sheet_width,
    )
    payload = json.dumps(report, indent=2, ensure_ascii=False)
    if args.json_out is not None:
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        args.json_out.write_text(payload + "\n", encoding="utf-8")
    print(payload)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
