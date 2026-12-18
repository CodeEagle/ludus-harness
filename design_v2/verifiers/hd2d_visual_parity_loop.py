#!/usr/bin/env python3
"""
LUDUS-HARNESS v7.3 — Universal Reference-Driven Visual Parity Loop (`HD2D-PARITY-LOOP-01`)

Measures live game renders directly against target art-direction reference frames (overworld diorama,
battle stage, etc.) using strictly universal computer-vision & composition metrics (ZERO game-specific
identifiers):
  1. 3-Band Vertical Value Architecture (top 25% sky/backdrop, mid 55% playfield, bot 20% fg framing)
  2. Exposure & Dynamic Range Parity (mean luminance, p90-p10 contrast span, focal-vs-border vignette)
  3. Telephoto Tilt-Shift DoF Focus Gradient (sharpness ratio: mid focal band vs top/bottom bokeh bands)
  4. Color Warmth & Saturation Harmony (HSV saturation mean, warm/cool balance)
  5. Automated Side-by-Side Comparison Sheet (`reference` vs `live` + delta scorecard) for closed-loop
     visual iteration until live builds achieve genuine reference parity.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any, Dict, List

import numpy as np
from PIL import Image, ImageDraw, ImageFont


def _load_rgb(path: Path, size: tuple[int, int] = (960, 540)) -> np.ndarray:
    with Image.open(path) as im:
        return np.asarray(im.convert("RGB").resize(size, Image.Resampling.LANCZOS), dtype=np.float32) / 255.0


def _luma(rgb: np.ndarray) -> np.ndarray:
    return 0.2126 * rgb[..., 0] + 0.7152 * rgb[..., 1] + 0.0722 * rgb[..., 2]


def _laplacian_var(gray: np.ndarray) -> float:
    lap = (
        -4.0 * gray[1:-1, 1:-1]
        + gray[:-2, 1:-1]
        + gray[2:, 1:-1]
        + gray[1:-1, :-2]
        + gray[1:-1, 2:]
    )
    return float(np.var(lap))


def _saturation(rgb: np.ndarray) -> np.ndarray:
    cmax = np.max(rgb, axis=-1)
    cmin = np.min(rgb, axis=-1)
    return np.where(cmax > 1e-5, (cmax - cmin) / np.maximum(cmax, 1e-5), 0.0)


def extract_visual_signature(path: Path) -> Dict[str, float]:
    rgb = _load_rgb(path)
    h, w, _ = rgb.shape
    y = _luma(rgb)
    sat = _saturation(rgb)

    top_y = y[: int(h * 0.25), :]
    mid_y = y[int(h * 0.25) : int(h * 0.80), :]
    bot_y = y[int(h * 0.80) :, :]

    # Focal center (middle 50% x 50%) vs outer 15% border vignette
    cy0, cy1 = int(h * 0.25), int(h * 0.75)
    cx0, cx1 = int(w * 0.22), int(w * 0.78)
    focal_luma = float(np.mean(y[cy0:cy1, cx0:cx1]))
    border_mask = np.ones((h, w), dtype=bool)
    border_mask[int(h * 0.15) : int(h * 0.85), int(w * 0.15) : int(w * 0.85)] = False
    border_luma = float(np.mean(y[border_mask]))

    # Tilt-shift sharpness ratio: center band vs top/bottom bokeh bands
    sharp_top = _laplacian_var(y[: int(h * 0.20), :])
    sharp_mid = _laplacian_var(y[int(h * 0.30) : int(h * 0.72), :])
    sharp_bot = _laplacian_var(y[int(h * 0.84) :, :])
    dof_ratio = sharp_mid / max(0.5 * (sharp_top + sharp_bot), 1e-6)

    p10, p90 = np.percentile(y, [10, 90])
    warm_bias = float(np.mean(rgb[..., 0] - rgb[..., 2]))

    return {
        "mean_luma": round(float(np.mean(y)), 4),
        "p90_p10_contrast": round(float(p90 - p10), 4),
        "top_band_luma": round(float(np.mean(top_y)), 4),
        "mid_band_luma": round(float(np.mean(mid_y)), 4),
        "bot_band_luma": round(float(np.mean(bot_y)), 4),
        "focal_vignette_ratio": round(focal_luma / max(border_luma, 1e-4), 3),
        "dof_sharpness_ratio": round(min(dof_ratio, 12.0), 3),
        "mean_saturation": round(float(np.mean(sat)), 4),
        "warm_cool_bias": round(warm_bias, 4),
        "dark_crush_pct": round(float(np.mean(y < 0.08)) * 100.0, 2),
    }


def compare_to_reference(
    ref_path: Path,
    live_path: Path,
    mode: str = "overworld",
    out_sheet: Path | None = None,
) -> Dict[str, Any]:
    ref_sig = extract_visual_signature(ref_path)
    live_sig = extract_visual_signature(live_path)

    # Compute weighted parity score (0..100) + concrete actionable deltas
    deltas: Dict[str, float] = {}
    for k in ref_sig:
        deltas[k] = round(live_sig[k] - ref_sig[k], 4)

    penalties: List[tuple[str, float, str]] = []

    def penalize(code: str, diff: float, tol: float, weight: float, advice: str) -> None:
        if diff > tol:
            p = min(weight, ((diff - tol) / max(tol, 1e-4)) * (weight * 0.65))
            penalties.append((code, round(p, 2), advice))

    penalize(
        "EXPOSURE_GAP",
        abs(deltas["mean_luma"]),
        0.055,
        22.0,
        f"Live mean_luma={live_sig['mean_luma']:.3f} vs ref={ref_sig['mean_luma']:.3f} (adjust sky/key light & ambient exposure).",
    )
    penalize(
        "TOP_SKY_BACKDROP_GAP",
        abs(deltas["top_band_luma"]),
        0.07,
        18.0,
        f"Top 25% sky/backdrop luma={live_sig['top_band_luma']:.3f} vs ref={ref_sig['top_band_luma']:.3f} (check camera pitch & visible sky/wall backdrop).",
    )
    penalize(
        "MID_PLAYFIELD_GAP",
        abs(deltas["mid_band_luma"]),
        0.06,
        18.0,
        f"Mid playfield luma={live_sig['mid_band_luma']:.3f} vs ref={ref_sig['mid_band_luma']:.3f} (check ground albedo & key spotlight pool).",
    )
    penalize(
        "VIGNETTE_HIERARCHY_GAP",
        abs(deltas["focal_vignette_ratio"]),
        0.35,
        14.0,
        f"Focal/border vignette ratio={live_sig['focal_vignette_ratio']:.2f} vs ref={ref_sig['focal_vignette_ratio']:.2f} (frame edges darker than lit center).",
    )
    penalize(
        "CONTRAST_SPAN_GAP",
        abs(deltas["p90_p10_contrast"]),
        0.08,
        12.0,
        f"Dynamic range p90-p10={live_sig['p90_p10_contrast']:.3f} vs ref={ref_sig['p90_p10_contrast']:.3f}.",
    )
    penalize(
        "SATURATION_GAP",
        abs(deltas["mean_saturation"]),
        0.09,
        10.0,
        f"Mean saturation={live_sig['mean_saturation']:.3f} vs ref={ref_sig['mean_saturation']:.3f}.",
    )
    penalize(
        "DARK_CRUSH_GAP",
        max(0.0, deltas["dark_crush_pct"]),
        12.0,
        14.0,
        f"Dark-crushed pixels (<8% luma)={live_sig['dark_crush_pct']:.1f}% vs ref={ref_sig['dark_crush_pct']:.1f}% (lift shadow detail / avoid black mud).",
    )
    # Tilt-shift DoF check (especially important for overworld dioramas)
    if ref_sig["dof_sharpness_ratio"] >= 1.35:
        penalize(
            "DOF_BOKEH_GAP",
            max(0.0, ref_sig["dof_sharpness_ratio"] - live_sig["dof_sharpness_ratio"]),
            0.35,
            10.0,
            f"DoF center-vs-edge sharpness={live_sig['dof_sharpness_ratio']:.2f} vs ref={ref_sig['dof_sharpness_ratio']:.2f} (strengthen tilt-shift near/far blur).",
        )

    total_penalty = sum(p[1] for p in penalties)
    score = round(max(0.0, 100.0 - total_penalty), 1)
    passed = score >= 78.0

    if out_sheet is not None:
        out_sheet.parent.mkdir(parents=True, exist_ok=True)
        w, h = 960, 540
        with Image.open(ref_path) as r_im, Image.open(live_path) as l_im:
            ref_img = r_im.convert("RGB").resize((w, h), Image.Resampling.LANCZOS)
            live_img = l_im.convert("RGB").resize((w, h), Image.Resampling.LANCZOS)
        header_h = 46
        sheet = Image.new("RGB", (w * 2, h + header_h), (14, 17, 24))
        sheet.paste(ref_img, (0, header_h))
        sheet.paste(live_img, (w, header_h))
        draw = ImageDraw.Draw(sheet)
        font = ImageFont.load_default()
        draw.text((16, 14), f"TARGET REFERENCE ({mode.upper()}) | luma={ref_sig['mean_luma']:.2f} top={ref_sig['top_band_luma']:.2f} mid={ref_sig['mid_band_luma']:.2f} dof={ref_sig['dof_sharpness_ratio']:.2f} crush={ref_sig['dark_crush_pct']:.0f}%", fill=(246, 214, 132), font=font)
        status_col = (110, 240, 175) if passed else (255, 132, 110)
        draw.text((w + 16, 14), f"LIVE RENDER | PARITY={score:.1f}/100 ({'PASS' if passed else 'ITERATE'}) | luma={live_sig['mean_luma']:.2f} top={live_sig['top_band_luma']:.2f} mid={live_sig['mid_band_luma']:.2f} dof={live_sig['dof_sharpness_ratio']:.2f} crush={live_sig['dark_crush_pct']:.0f}%", fill=status_col, font=font)
        sheet.save(out_sheet, quality=92)

    return {
        "mode": mode,
        "parity_score": score,
        "parity_ok": passed,
        "ref_signature": ref_sig,
        "live_signature": live_sig,
        "deltas": deltas,
        "top_gaps": [{"code": c, "penalty": p, "advice": a} for c, p, a in sorted(penalties, key=lambda x: -x[1])],
        "comparison_sheet": str(out_sheet) if out_sheet else None,
    }


def main() -> int:
    ap = argparse.ArgumentParser(description="LUDUS-HARNESS v7.3 Reference-Driven Visual Parity Loop Auditor")
    ap.add_argument("--ref", required=True, help="Target reference image path")
    ap.add_argument("--live", required=True, help="Live rendered screenshot path")
    ap.add_argument("--mode", choices=["overworld", "battle"], default="overworld")
    ap.add_argument("--out-sheet", default="", help="Optional side-by-side comparison JPG path")
    args = ap.parse_args()
    res = compare_to_reference(
        Path(args.ref),
        Path(args.live),
        mode=args.mode,
        out_sheet=Path(args.out_sheet) if args.out_sheet else None,
    )
    print(json.dumps(res, indent=2, ensure_ascii=False))
    return 0 if res["parity_ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
