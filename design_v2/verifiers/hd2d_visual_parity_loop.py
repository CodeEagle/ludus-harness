#!/usr/bin/env python3
"""
LUDUS-HARNESS v7.6 — Hardened Universal Reference-Driven Visual Parity Loop (`HD2D-PARITY-LOOP-01`)

Upgraded per Principal Art Director audit to eliminate blind spots in naive average-luma metrics
(strictly ZERO game-specific identifiers):
  1. Coarse 32x18 Structural Luminance Layout SSIM (`layout_ssim`) — catches wrong framing/blocked sky
  2. Circular 36-bin Saturation-Weighted Hue EMD (`hue_emd`) + bidirectional `warm_cool_bias`
  3. Bidirectional Shadow Tail (`dark_crush_pct`) + Highlight Blowout Clip Detection (`clip_pct`, >95% luma)
  4. Native-Resolution Focal Sharpness (`native_focus_energy`) + optional `--desktop-live` Mobile Fidelity Guard
  5. 3-Band Value Architecture + Focal Vignette + Tilt-Shift DoF Sharpness Ratio
  6. Hard Score Cap (<= 70.0) on catastrophic single-pillar failures so broken renders NEVER rubber-stamp PASS
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any, Dict, List

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont


def _load_rgb(path: Path, size: tuple[int, int] = (960, 540)) -> np.ndarray:
    with Image.open(path) as im:
        return np.asarray(im.convert("RGB").resize(size, Image.Resampling.LANCZOS), dtype=np.float32) / 255.0


def _load_native_luma(path: Path) -> np.ndarray:
    with Image.open(path) as im:
        arr = np.asarray(im.convert("RGB"), dtype=np.float32) / 255.0
    return 0.2126 * arr[..., 0] + 0.7152 * arr[..., 1] + 0.0722 * arr[..., 2]


def _luma(rgb: np.ndarray) -> np.ndarray:
    return 0.2126 * rgb[..., 0] + 0.7152 * rgb[..., 1] + 0.0722 * rgb[..., 2]


def _laplacian_var(gray: np.ndarray) -> float:
    if gray.shape[0] < 4 or gray.shape[1] < 4:
        return 0.0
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


def _hue_hist_36(rgb: np.ndarray) -> np.ndarray:
    r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
    cmax = np.maximum(np.maximum(r, g), b)
    cmin = np.minimum(np.minimum(r, g), b)
    delta = cmax - cmin
    sat = np.where(cmax > 1e-5, delta / np.maximum(cmax, 1e-5), 0.0)
    hue = np.zeros_like(cmax)
    mask = delta > 1e-5
    rm = mask & (cmax == r)
    gm = mask & (cmax == g) & (~rm)
    bm = mask & (~rm) & (~gm)
    hue[rm] = ((g[rm] - b[rm]) / delta[rm]) % 6.0
    hue[gm] = ((b[gm] - r[gm]) / delta[gm]) + 2.0
    hue[bm] = ((r[bm] - g[bm]) / delta[bm]) + 4.0
    hue = (hue / 6.0) % 1.0
    weights = sat * np.clip(cmax, 0.0, 1.0)
    hist, _ = np.histogram(hue[mask], bins=36, range=(0.0, 1.0), weights=weights[mask])
    total = float(np.sum(hist))
    return (hist / total) if total > 1e-6 else np.zeros(36, dtype=np.float64)


def _circular_emd(h1: np.ndarray, h2: np.ndarray) -> float:
    """Minimum Earth Mover's Distance across circular hue shifts (normalized 0..1)."""
    if np.sum(h1) <= 1e-6 or np.sum(h2) <= 1e-6:
        return 0.0
    best = 1.0
    for shift in range(0, len(h1), 3):
        c1 = np.cumsum(np.roll(h1, shift))
        c2 = np.cumsum(np.roll(h2, shift))
        d = float(np.mean(np.abs(c1 - c2)))
        if d < best:
            best = d
    return round(best, 4)


def _coarse_layout_map(path: Path) -> np.ndarray:
    with Image.open(path) as im:
        g = im.convert("L").filter(ImageFilter.GaussianBlur(radius=6)).resize((32, 18), Image.Resampling.BILINEAR)
        return np.asarray(g, dtype=np.float32) / 255.0


def _ssim_2d(a: np.ndarray, b: np.ndarray) -> float:
    mu_a, mu_b = float(np.mean(a)), float(np.mean(b))
    var_a, var_b = float(np.var(a)), float(np.var(b))
    cov = float(np.mean((a - mu_a) * (b - mu_b)))
    c1, c2 = 0.01**2, 0.03**2
    num = (2.0 * mu_a * mu_b + c1) * (2.0 * cov + c2)
    den = (mu_a**2 + mu_b**2 + c1) * (var_a + var_b + c2)
    return round(float(np.clip(num / max(den, 1e-8), -1.0, 1.0)), 4)


def _estimate_sky_fraction(rgb: np.ndarray) -> float:
    """Smooth bright/cool upper-band sky pixels in top 35% of frame."""
    h, w, _ = rgb.shape
    top = rgb[: int(h * 0.35), :, :]
    y = _luma(top)
    gx = np.abs(np.diff(y, axis=1, prepend=y[:, :1]))
    gy = np.abs(np.diff(y, axis=0, prepend=y[:1, :]))
    smooth = (gx + gy) < 0.055
    sky_tone = (y > 0.38) & ((top[..., 2] - top[..., 0]) > -0.04)
    return round(float(np.mean(smooth & sky_tone)) * 0.35, 4)


def extract_visual_signature(path: Path) -> Dict[str, float]:
    rgb = _load_rgb(path)
    h, w, _ = rgb.shape
    y = _luma(rgb)
    sat = _saturation(rgb)

    top_y = y[: int(h * 0.25), :]
    mid_y = y[int(h * 0.25) : int(h * 0.80), :]
    bot_y = y[int(h * 0.80) :, :]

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

    # Native-resolution center focus energy & lower-mid ground HF noise (catches stone aliasing/moire!)
    nat_y = _load_native_luma(path)
    nh, nw = nat_y.shape
    nat_focus = _laplacian_var(nat_y[int(nh * 0.32) : int(nh * 0.70), int(nw * 0.18) : int(nw * 0.82)])
    ground_hf = _laplacian_var(y[int(h * 0.52) : int(h * 0.82), int(w * 0.15) : int(w * 0.85)])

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
        "highlight_clip_pct": round(float(np.mean(y > 0.95)) * 100.0, 2),
        "sky_fraction": _estimate_sky_fraction(rgb),
        "native_focus_energy": round(nat_focus * 1000.0, 3),
        "ground_hf_noise": round(ground_hf * 1000.0, 3),
    }


def compare_to_reference(
    ref_path: Path,
    live_path: Path,
    mode: str = "overworld",
    out_sheet: Path | None = None,
    desktop_live_path: Path | None = None,
) -> Dict[str, Any]:
    ref_sig = extract_visual_signature(ref_path)
    live_sig = extract_visual_signature(live_path)

    ref_rgb = _load_rgb(ref_path)
    live_rgb = _load_rgb(live_path)
    layout_ssim = _ssim_2d(_coarse_layout_map(ref_path), _coarse_layout_map(live_path))
    hue_emd = _circular_emd(_hue_hist_36(ref_rgb), _hue_hist_36(live_rgb))

    deltas: Dict[str, float] = {}
    for k in ref_sig:
        deltas[k] = round(live_sig[k] - ref_sig[k], 4)

    penalties: List[tuple[str, float, str]] = []
    hard_cap = 100.0

    def penalize(code: str, diff: float, tol: float, weight: float, advice: str, cap_on_severe: float | None = None) -> None:
        nonlocal hard_cap
        if diff > tol:
            p = min(weight, ((diff - tol) / max(tol, 1e-4)) * (weight * 0.65))
            penalties.append((code, round(p, 2), advice))
            if cap_on_severe is not None and p >= weight * 0.85:
                hard_cap = min(hard_cap, cap_on_severe)

    penalize(
        "EXPOSURE_GAP",
        abs(deltas["mean_luma"]),
        0.055,
        24.0,
        f"Live mean_luma={live_sig['mean_luma']:.3f} vs ref={ref_sig['mean_luma']:.3f} (adjust sky/key light & ambient exposure).",
        cap_on_severe=70.0,
    )
    penalize(
        "TOP_SKY_BACKDROP_GAP",
        abs(deltas["top_band_luma"]),
        0.065,
        18.0,
        f"Top 25% sky/backdrop luma={live_sig['top_band_luma']:.3f} vs ref={ref_sig['top_band_luma']:.3f} (check camera pitch & visible sky/wall backdrop).",
        cap_on_severe=70.0,
    )
    penalize(
        "MID_PLAYFIELD_GAP",
        abs(deltas["mid_band_luma"]),
        0.06,
        18.0,
        f"Mid playfield luma={live_sig['mid_band_luma']:.3f} vs ref={ref_sig['mid_band_luma']:.3f} (check ground albedo & key spotlight pool).",
        cap_on_severe=70.0,
    )
    penalize(
        "VIGNETTE_HIERARCHY_GAP",
        abs(deltas["focal_vignette_ratio"]),
        0.32,
        16.0,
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
        0.085,
        10.0,
        f"Mean saturation={live_sig['mean_saturation']:.3f} vs ref={ref_sig['mean_saturation']:.3f}.",
    )
    # v7.6: Bidirectional dark crush (catches BOTH pitch-black mud AND washed-out flat caves!)
    penalize(
        "DARK_CRUSH_GAP",
        abs(deltas["dark_crush_pct"]),
        9.5,
        16.0,
        f"Dark-crushed pixels (<8% luma)={live_sig['dark_crush_pct']:.1f}% vs ref={ref_sig['dark_crush_pct']:.1f}% (match ref shadow depth — avoid both black mud and flat washout).",
        cap_on_severe=72.0,
    )
    # v7.6: Highlight clip blowout check (catches #FFFFFF blown-out lanterns/flames!)
    penalize(
        "HIGHLIGHT_CLIP_GAP",
        max(0.0, live_sig["highlight_clip_pct"] - max(ref_sig["highlight_clip_pct"], 0.5)),
        1.2,
        12.0,
        f"Clipped pure-white pixels (>95% luma)={live_sig['highlight_clip_pct']:.2f}% vs ref={ref_sig['highlight_clip_pct']:.2f}% (clamp lantern/flame emission <= 1.8).",
    )
    # v7.6: Warm/cool color temperature bias + circular hue EMD
    penalize(
        "COLOR_TEMP_BIAS_GAP",
        abs(deltas["warm_cool_bias"]),
        0.085,
        10.0,
        f"Warm/cool bias={live_sig['warm_cool_bias']:+.3f} vs ref={ref_sig['warm_cool_bias']:+.3f} (align sunlight warmth vs shadow coolness).",
    )
    penalize(
        "HUE_PALETTE_EMD_GAP",
        hue_emd,
        0.16,
        10.0,
        f"Circular hue EMD={hue_emd:.3f} (align foliage/stone/water hue family with reference).",
    )
    # v7.6: Structural coarse layout SSIM
    if layout_ssim < 0.42:
        penalize(
            "LAYOUT_SSIM_GAP",
            0.42 - layout_ssim,
            0.05,
            14.0,
            f"Coarse 32x18 luma layout SSIM={layout_ssim:.3f} < 0.42 (check horizon placement, framing silhouette, and light/dark massing).",
            cap_on_severe=72.0,
        )
    # Tilt-shift DoF check (hardened ceiling for overworld dioramas)
    if ref_sig["dof_sharpness_ratio"] >= 1.35:
        penalize(
            "DOF_BOKEH_GAP",
            max(0.0, ref_sig["dof_sharpness_ratio"] - live_sig["dof_sharpness_ratio"]),
            0.35,
            16.0,
            f"DoF center-vs-edge sharpness={live_sig['dof_sharpness_ratio']:.2f} vs ref={ref_sig['dof_sharpness_ratio']:.2f} (use resolution-independent golden-angle tilt-shift blur).",
        )

    # v7.7: Ground high-frequency texture aliasing/noise ratio (catches salt-and-pepper stone aliasing!)
    ground_hf_ratio = round(live_sig["ground_hf_noise"] / max(ref_sig["ground_hf_noise"], 0.05), 3)
    if ground_hf_ratio > 1.85:
        penalize(
            "GROUND_ALIASING_NOISE_GAP",
            ground_hf_ratio - 1.85,
            0.35,
            14.0,
            f"Ground HF noise is {ground_hf_ratio:.2f}x reference (>1.85x; enable mipmaps+anisotropic filtering, reduce stone seam contrast, and cap normal_scale <= 0.45).",
        )

    # v7.6: Optional Mobile-vs-Desktop native focal sharpness parity guard
    mobile_focus_ratio = None
    if desktop_live_path is not None and desktop_live_path.is_file():
        desk_sig = extract_visual_signature(desktop_live_path)
        mobile_focus_ratio = round(live_sig["native_focus_energy"] / max(desk_sig["native_focus_energy"], 1e-4), 3)
        if mobile_focus_ratio < 0.72:
            penalize(
                "MOBILE_BLUR_REGRESSION",
                0.72 - mobile_focus_ratio,
                0.04,
                20.0,
                f"Mobile native focal energy is {mobile_focus_ratio:.2f}x of desktop (< 0.72x; raise scaling_3d_scale / DPR cap and avoid stripping diorama detail).",
                cap_on_severe=68.0,
            )

    total_penalty = sum(p[1] for p in penalties)
    score = round(min(hard_cap, max(0.0, 100.0 - total_penalty)), 1)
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
        draw.text(
            (16, 14),
            f"TARGET REFERENCE ({mode.upper()}) | luma={ref_sig['mean_luma']:.2f} top={ref_sig['top_band_luma']:.2f} mid={ref_sig['mid_band_luma']:.2f} dof={ref_sig['dof_sharpness_ratio']:.2f} crush={ref_sig['dark_crush_pct']:.0f}%",
            fill=(246, 214, 132),
            font=font,
        )
        status_col = (110, 240, 175) if passed else (255, 132, 110)
        draw.text(
            (w + 16, 14),
            f"LIVE v7.6 | PARITY={score:.1f}/100 ({'PASS' if passed else 'ITERATE'}) | luma={live_sig['mean_luma']:.2f} top={live_sig['top_band_luma']:.2f} ssim={layout_ssim:.2f} clip={live_sig['highlight_clip_pct']:.1f}% crush={live_sig['dark_crush_pct']:.0f}%",
            fill=status_col,
            font=font,
        )
        sheet.save(out_sheet, quality=92)

    return {
        "mode": mode,
        "parity_score": score,
        "parity_ok": passed,
        "layout_ssim": layout_ssim,
        "hue_emd": hue_emd,
        "ground_hf_ratio": ground_hf_ratio,
        "mobile_focus_ratio": mobile_focus_ratio,
        "ref_signature": ref_sig,
        "live_signature": live_sig,
        "deltas": deltas,
        "top_gaps": [{"code": c, "penalty": p, "advice": a} for c, p, a in sorted(penalties, key=lambda x: -x[1])],
        "comparison_sheet": str(out_sheet) if out_sheet else None,
    }


def main() -> int:
    ap = argparse.ArgumentParser(description="LUDUS-HARNESS v7.6 Hardened Visual Parity Loop Auditor")
    ap.add_argument("--ref", required=True, help="Target reference image path")
    ap.add_argument("--live", required=True, help="Live rendered screenshot path")
    ap.add_argument("--mode", choices=["overworld", "battle"], default="overworld")
    ap.add_argument("--out-sheet", default="", help="Optional side-by-side comparison JPG path")
    ap.add_argument("--desktop-live", default="", help="Optional desktop screenshot for mobile focal-sharpness parity check")
    args = ap.parse_args()
    res = compare_to_reference(
        Path(args.ref),
        Path(args.live),
        mode=args.mode,
        out_sheet=Path(args.out_sheet) if args.out_sheet else None,
        desktop_live_path=Path(args.desktop_live) if args.desktop_live else None,
    )
    print(json.dumps(res, indent=2, ensure_ascii=False))
    return 0 if res["parity_ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
