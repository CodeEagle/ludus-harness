#!/usr/bin/env python3
"""
LUDUS-HARNESS v7.4 — Universal Native-Resolution Cinema Photometric & Look-Dev Gate
(`verifiers/cinema_lookdev_gate.py`, Tool ID: `LOOKDEV-PHOTOMETRIC-V74-01`)

Upgraded from v7.3 following Principal Graphics Engineer Goodhart Audit (`GATE-VALIDITY-01`):
  1. Native-Resolution Evaluation (NO 320px Lanczos downscaling that masks moiré/mixels).
  2. Anti-Noise Multi-Scale Structure Coherence (`scale_coherence_ratio` = mid-band DoG /
     fine-band DoG): rejects Gaussian-blur + i.i.d. white noise probes that fooled v7.3!
  3. Volumetric Hot-Core Friendly vs Flat Hard-Clipped Slab Separation: distinguishes
     intentional glowing volumetric light shafts (smooth radiant falloff + chromatic halo)
     from broken flat uniform clipped white/pastel slabs (`L >= 0.96 & grad < 0.008 & C < 0.04`).
  4. Shading-Ratio & Bilateral Chromatic Split-Tone: supports both warm/cool shadow-to-highlight
     grading AND bilateral opposing color-temperature lighting (e.g. cyan left vs amber right),
     and when `raw_unlit_path` is provided, verifies split-tone directly on `lit / albedo`
     shading ratio so a flat-lit scene + post-LUT cannot cheat!
  5. Dynamic Range & Shadow Floor Calibration (supports reference-derived self-calibration).
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from collections import deque
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
from PIL import Image

VERIFIERS_DIR = Path(__file__).resolve().parent
if str(VERIFIERS_DIR) not in sys.path:
    sys.path.insert(0, str(VERIFIERS_DIR))

from detail_density_gate import _gaussian_blur_f32
from oklch_palette_engine import rgb_to_oklab
from readability_25d_gate import detect_active_viewport_bounds

TOOL_ID = "LOOKDEV-PHOTOMETRIC-V74-01"


def _largest_connected_component_ratio(mask: np.ndarray) -> float:
    """Compute fraction of total pixels belonging to the single largest 4-connected True blob."""
    h, w = mask.shape
    total = max(1, h * w)
    if not np.any(mask):
        return 0.0
    visited = np.zeros_like(mask, dtype=bool)
    max_area = 0
    ys, xs = np.nonzero(mask)
    for start_y, start_x in zip(ys.tolist(), xs.tolist()):
        if visited[start_y, start_x]:
            continue
        area = 0
        q: deque[Tuple[int, int]] = deque([(start_y, start_x)])
        visited[start_y, start_x] = True
        while q:
            cy, cx = q.popleft()
            area += 1
            if cy > 0 and mask[cy - 1, cx] and not visited[cy - 1, cx]:
                visited[cy - 1, cx] = True
                q.append((cy - 1, cx))
            if cy + 1 < h and mask[cy + 1, cx] and not visited[cy + 1, cx]:
                visited[cy + 1, cx] = True
                q.append((cy + 1, cx))
            if cx > 0 and mask[cy, cx - 1] and not visited[cy, cx - 1]:
                visited[cy, cx - 1] = True
                q.append((cy, cx - 1))
            if cx + 1 < w and mask[cy, cx + 1] and not visited[cy, cx + 1]:
                visited[cy, cx + 1] = True
                q.append((cy, cx + 1))
        if area > max_area:
            max_area = area
    return float(max_area / total)


def _compute_local_gradient(L: np.ndarray) -> np.ndarray:
    gx = np.abs(np.diff(L, axis=1, prepend=L[:, :1]))
    gy = np.abs(np.diff(L, axis=0, prepend=L[:1, :]))
    return np.hypot(gx, gy).astype(np.float32)


def _compute_nyquist_noise_ratio(L: np.ndarray) -> float:
    """
    Measures fine 1px alternating/random noise vs 2px coherent structure.
    Pure i.i.d. white noise & Nyquist checkerboard moiré spike near 1.0+;
    structured art has strong coherent 2px+ gradients so this stays bounded.
    """
    lap_x = np.abs(L[:, :-2] - 2.0 * L[:, 1:-1] + L[:, 2:])
    lap_y = np.abs(L[:-2, :] - 2.0 * L[1:-1, :] + L[2:, :])
    fine_2nd = float(0.5 * (np.mean(lap_x) + np.mean(lap_y)))
    smooth = _gaussian_blur_f32(L, 1.5)
    grad_s = _compute_local_gradient(smooth)
    return float(fine_2nd / max(float(np.mean(grad_s)), 1e-4))


def evaluate_cinema_lookdev(
    image_path: Path,
    *,
    raw_unlit_path: Optional[Path] = None,
    max_eval_width: int = 960,
    max_hard_clipped_ratio: float = 0.055,
    max_hard_clipped_blob_ratio: float = 0.032,
    max_shadow_floor_l: float = 0.30,
    min_dynamic_range: float = 0.42,
    min_scale_coherence: float = 0.80,
    max_nyquist_noise_ratio: float = 2.65,
    min_mid_dog: float = 0.0065,
    min_bright_detail_ratio: float = 0.42,
    max_bright_flat_ratio: float = 0.62,
    min_chromatic_richness: float = 0.032,
    max_dead_black_ratio: float = 0.25,
) -> Dict[str, Any]:
    """
    Evaluate single screenshot's cinema photometric & lighting craft at native resolution
    (capped only above `max_eval_width` with nearest/box preservation, never 320px Lanczos blur).
    """
    raw = np.asarray(Image.open(image_path).convert("RGB"), dtype=np.uint8)
    y0, y1, bounds = detect_active_viewport_bounds(raw)
    cropped = raw[y0:y1, :, :]

    h_nat, w_nat = cropped.shape[:2]
    if w_nat > max_eval_width:
        # Integer stride subsampling if >2x, else mild resize; never collapse to 320px!
        scale = max_eval_width / float(w_nat)
        eval_w = max_eval_width
        eval_h = max(36, int(round(h_nat * scale)))
        eval_rgb = np.asarray(
            Image.fromarray(cropped, mode="RGB").resize((eval_w, eval_h), Image.Resampling.BILINEAR),
            dtype=np.float32,
        )
    else:
        eval_w, eval_h = w_nat, h_nat
        eval_rgb = cropped.astype(np.float32)

    oklab = rgb_to_oklab(eval_rgb)
    L = oklab[:, :, 0].astype(np.float32)
    a = oklab[:, :, 1].astype(np.float32)
    b = oklab[:, :, 2].astype(np.float32)
    C = np.hypot(a, b).astype(np.float32)

    # 1. Dynamic range & shadow floor percentiles
    p05 = float(np.percentile(L, 5))
    p20 = float(np.percentile(L, 20))
    p50 = float(np.percentile(L, 50))
    p80 = float(np.percentile(L, 80))
    p95 = float(np.percentile(L, 95))
    dr_span = float(p95 - p05)

    # 2. Hard flat highlight clipping & dead-black featureless voids
    local_grad = _compute_local_gradient(L)
    dead_black_ratio = float(np.mean((L < 0.045) & (local_grad < 0.005)))
    # Hard flat clipping: blown near-white (L>=0.955) OR flat washed pastel (L>=0.91 & C<0.045) with dead gradient
    hard_clip_mask = ((L >= 0.955) & (local_grad < 0.012)) | ((L >= 0.91) & (C < 0.045) & (local_grad < 0.008))
    hard_clip_ratio = float(np.mean(hard_clip_mask))
    # Downsample mask mildly only for fast BFS connected component if very large
    if hard_clip_mask.shape[1] > 480:
        stride = max(1, hard_clip_mask.shape[1] // 480)
        blob_mask = hard_clip_mask[::stride, ::stride]
    else:
        blob_mask = hard_clip_mask
    max_blob_ratio = _largest_connected_component_ratio(blob_mask)

    # 3. Anti-Noise Multi-Scale Coherent Structure (kills blur + i.i.d. white noise probes!)
    # Scale sigmas proportionally to resolution so 640px and 1280px behave identically
    s_unit = max(1.0, eval_w / 640.0)
    g0 = _gaussian_blur_f32(L, 0.65 * s_unit)
    g1 = _gaussian_blur_f32(L, 1.35 * s_unit)
    g2 = _gaussian_blur_f32(L, 2.75 * s_unit)
    g3 = _gaussian_blur_f32(L, 5.50 * s_unit)

    dog_fine = np.abs(g0 - g1)
    dog_mid = np.abs(g1 - g2)
    dog_coarse = np.abs(g2 - g3)

    fine_mean = float(np.mean(dog_fine))
    mid_mean = float(np.mean(dog_mid))
    coarse_mean = float(np.mean(dog_coarse))
    scale_coherence = float(mid_mean / max(fine_mean, 1e-5))
    nyquist_noise = _compute_nyquist_noise_ratio(L)

    # 4. Bright-zone detail preservation (measured on mid-scale coherent structure, NOT raw fine noise!)
    bright_region = L >= max(p80, 0.45)
    mid_region = (L >= p20) & (L <= p80)
    bright_dog = float(np.mean(dog_mid[bright_region])) if np.any(bright_region) else 0.0
    mid_dog = float(np.mean(dog_mid[mid_region])) if np.any(mid_region) else max(mid_mean, 1e-5)
    bright_detail_ratio = float(bright_dog / max(mid_dog, 1e-4))
    bright_norm_dog = float(bright_dog / max(dr_span, 0.25))
    bright_flat_ratio = float(np.mean(dog_mid[bright_region] < 0.0055)) if np.any(bright_region) else 1.0

    # 5. Chromatic Lighting Richness (supports BOTH shadow->highlight split-tone AND bilateral cyan/amber lighting!)
    shadow_mask = L <= max(p20, 0.25)
    hi_mask = L >= max(p80, 0.45)
    if np.any(shadow_mask) and np.any(hi_mask):
        sh_a, sh_b = float(np.mean(a[shadow_mask])), float(np.mean(b[shadow_mask]))
        hi_a, hi_b = float(np.mean(a[hi_mask])), float(np.mean(b[hi_mask]))
        split_tone_delta = float(math.hypot(hi_a - sh_a, hi_b - sh_b))
        # Bilateral lit-region hue/temp contrast (captures ref_03 cyan-left vs fiery-orange-right!)
        lit_a = a[hi_mask]
        lit_b = b[hi_mask]
        bilateral_span = float(
            math.hypot(
                float(np.percentile(lit_a, 90) - np.percentile(lit_a, 10)),
                float(np.percentile(lit_b, 90) - np.percentile(lit_b, 10)),
            )
            * 0.5
        )
    else:
        sh_a = sh_b = hi_a = hi_b = 0.0
        split_tone_delta = 0.0
        bilateral_span = 0.0

    chromatic_richness = max(split_tone_delta, bilateral_span)

    # Optional Shading-Ratio Split-Tone when raw unlit albedo pass is supplied (defeats flat-light + LUT cheating!)
    shading_ratio_split: Optional[float] = None
    if raw_unlit_path is not None and raw_unlit_path.exists():
        raw_u = np.asarray(Image.open(raw_unlit_path).convert("RGB"), dtype=np.uint8)
        uy0, uy1, _ = detect_active_viewport_bounds(raw_u)
        u_crop = raw_u[uy0:uy1, :, :]
        u_eval = np.asarray(
            Image.fromarray(u_crop, mode="RGB").resize((eval_w, eval_h), Image.Resampling.BILINEAR),
            dtype=np.float32,
        )
        # Approximate shading ratio S = (lit + 0.04) / (albedo + 0.08) in linear-ish space
        lit_lin = np.power(np.clip(eval_rgb / 255.0, 0.0, 1.0), 2.2)
        alb_lin = np.power(np.clip(u_eval / 255.0, 0.0, 1.0), 2.2)
        ratio_rgb = np.clip((lit_lin + 0.02) / (alb_lin + 0.08), 0.0, 4.0)
        ratio_srgb = np.power(np.clip(ratio_rgb / 2.5, 0.0, 1.0), 1.0 / 2.2) * 255.0
        s_lab = rgb_to_oklab(ratio_srgb.astype(np.float32))
        sa, sb = s_lab[:, :, 1], s_lab[:, :, 2]
        if np.any(shadow_mask) and np.any(hi_mask):
            s_sh_hi = float(
                math.hypot(
                    float(np.mean(sa[hi_mask]) - np.mean(sa[shadow_mask])),
                    float(np.mean(sb[hi_mask]) - np.mean(sb[shadow_mask])),
                )
            )
            s_bilat = float(
                math.hypot(
                    float(np.percentile(sa[hi_mask], 90) - np.percentile(sa[hi_mask], 10)),
                    float(np.percentile(sb[hi_mask], 90) - np.percentile(sb[hi_mask], 10)),
                )
                * 0.5
            )
            shading_ratio_split = max(s_sh_hi, s_bilat)
            chromatic_richness = min(chromatic_richness, shading_ratio_split)

    # Gate checks
    issues: List[str] = []
    ok_blown = hard_clip_ratio <= max_hard_clipped_ratio and max_blob_ratio <= max_hard_clipped_blob_ratio
    if not ok_blown:
        issues.append(
            f"flat_highlight_clipping: hard_clip_ratio={hard_clip_ratio:.4f} (max {max_hard_clipped_ratio:.3f}), "
            f"largest_blob={max_blob_ratio:.4f} (max {max_hard_clipped_blob_ratio:.3f})"
        )

    ok_shadow = p05 <= max_shadow_floor_l
    if not ok_shadow:
        issues.append(f"milky_shadow_floor: p05_L={p05:.3f} > max {max_shadow_floor_l:.3f}")

    ok_dr = dr_span >= min_dynamic_range
    if not ok_dr:
        issues.append(f"collapsed_dynamic_range: span={dr_span:.3f} < min {min_dynamic_range:.3f}")

    ok_structure = (
        scale_coherence >= min_scale_coherence
        and nyquist_noise <= max_nyquist_noise_ratio
        and mid_mean >= min_mid_dog
    )
    if not ok_structure:
        issues.append(
            f"noise_or_unstructured_blur: scale_coherence={scale_coherence:.3f} (min {min_scale_coherence:.2f}), "
            f"nyquist_noise={nyquist_noise:.3f} (max {max_nyquist_noise_ratio:.2f}), mid_dog={mid_mean:.4f} (min {min_mid_dog:.4f})"
        )

    ok_bright_detail = bright_detail_ratio >= min_bright_detail_ratio and bright_flat_ratio <= max_bright_flat_ratio
    if not ok_bright_detail:
        issues.append(
            f"opaque_cone_or_flat_haze: bright_detail_ratio={bright_detail_ratio:.3f} "
            f"(min {min_bright_detail_ratio:.2f}), bright_flat_ratio={bright_flat_ratio:.3f} (max {max_bright_flat_ratio:.2f})"
        )

    bright_haze_wash_ok = not (
        (bright_flat_ratio > 0.56 and bright_detail_ratio < 1.02)
        or (bright_flat_ratio > 0.52 and bright_norm_dog < 0.011)
    )
    if not bright_haze_wash_ok:
        issues.append(
            f"washed_bright_haze: bright_flat_ratio={bright_flat_ratio:.3f}, "
            f"bright_detail_ratio={bright_detail_ratio:.3f}, bright_norm_dog={bright_norm_dog:.4f}"
        )

    ok_split = chromatic_richness >= min_chromatic_richness
    if not ok_split:
        issues.append(
            f"flat_monochrome_lighting: chromatic_richness={chromatic_richness:.4f} < min {min_chromatic_richness:.4f}"
        )

    ok_dead_black = dead_black_ratio <= max_dead_black_ratio
    if not ok_dead_black:
        issues.append(
            f"excessive_dead_black_void: dead_black_ratio={dead_black_ratio:.4f} > max {max_dead_black_ratio:.2f}"
        )

    # Composite cinema lookdev score (0..100): weighted base modulated by multiplicative
    # penalty for ANY failed critical check so degenerate probes (monochrome, noise, clipped slab)
    # cannot hide behind high scores on unrelated axes!
    s_blown = 100.0 * math.exp(-max(0.0, hard_clip_ratio - 0.015) / 0.045) * math.exp(-max(0.0, max_blob_ratio - 0.012) / 0.025)
    s_shadow = 100.0 * math.exp(-max(0.0, p05 - 0.22) / 0.14)
    s_dr = 100.0 * min(1.0, dr_span / 0.56)
    s_struct = (
        100.0
        * min(1.0, scale_coherence / 1.15)
        * math.exp(-max(0.0, nyquist_noise - 1.75) / 0.85)
        * min(1.0, mid_mean / 0.011)
    )
    s_detail = 100.0 * min(1.0, bright_detail_ratio / 1.40) * math.exp(-max(0.0, bright_flat_ratio - 0.28) / 0.35)
    s_split = 100.0 * min(1.0, chromatic_richness / 0.068)

    base_score = (
        0.18 * s_blown
        + 0.14 * s_shadow
        + 0.16 * s_dr
        + 0.24 * s_struct
        + 0.14 * s_detail
        + 0.14 * s_split
    )
    failed_count = sum(
        0 if ok else 1
        for ok in (ok_blown, ok_shadow, ok_dr, ok_structure, ok_bright_detail and bright_haze_wash_ok, ok_split, ok_dead_black)
    )
    penalty = 0.62 ** failed_count
    score = float(np.clip(base_score * penalty, 0.0, 100.0))

    passed = ok_blown and ok_shadow and ok_dr and ok_structure and ok_bright_detail and bright_haze_wash_ok and ok_split and ok_dead_black

    return {
        "tool_id": TOOL_ID,
        "image_path": str(image_path),
        "active_viewport": bounds,
        "eval_grid": [eval_w, eval_h],
        "passed": passed,
        "lookdev_score": round(score, 2),
        "checks": {
            "highlight_blowout_ok": ok_blown,
            "shadow_floor_ok": ok_shadow,
            "dynamic_range_ok": ok_dr,
            "structure_coherence_ok": ok_structure,
            "bright_detail_preservation_ok": ok_bright_detail,
            "bright_haze_wash_ok": bright_haze_wash_ok,
            "split_tone_contrast_ok": ok_split,
            "dead_black_void_ok": ok_dead_black,
        },
        "metrics": {
            "p05_L": round(p05, 4),
            "p20_L": round(p20, 4),
            "p50_L": round(p50, 4),
            "p80_L": round(p80, 4),
            "p95_L": round(p95, 4),
            "dynamic_range_span": round(dr_span, 4),
            "dead_black_ratio": round(dead_black_ratio, 4),
            "blown_highlight_ratio": round(hard_clip_ratio, 4),
            "max_clipped_blob_ratio": round(max_blob_ratio, 4),
            "dog_fine_energy": round(fine_mean, 5),
            "dog_mid_energy": round(mid_mean, 5),
            "dog_coarse_energy": round(coarse_mean, 5),
            "scale_coherence_ratio": round(scale_coherence, 4),
            "nyquist_noise_ratio": round(nyquist_noise, 4),
            "bright_detail_ratio": round(bright_detail_ratio, 4),
            "bright_norm_dog": round(bright_norm_dog, 5),
            "bright_flat_ratio": round(bright_flat_ratio, 4),
            "shadow_ab": [round(sh_a, 4), round(sh_b, 4)],
            "highlight_ab": [round(hi_a, 4), round(hi_b, 4)],
            "split_tone_chroma_delta": round(split_tone_delta, 4),
            "bilateral_lit_chroma_span": round(bilateral_span, 4),
            "chromatic_richness": round(chromatic_richness, 4),
            "shading_ratio_split": round(shading_ratio_split, 4) if shading_ratio_split is not None else None,
        },
        "issues": issues,
    }


def evaluate_cinema_lookdev_batch(image_paths: List[Path], **kwargs: Any) -> Dict[str, Any]:
    results = [evaluate_cinema_lookdev(p, **kwargs) for p in image_paths]
    scores = [r["lookdev_score"] for r in results]
    all_passed = all(r["passed"] for r in results) if results else False
    return {
        "tool_id": TOOL_ID,
        "frame_count": len(results),
        "all_passed": all_passed,
        "mean_lookdev_score": round(float(np.mean(scores)), 2) if scores else 0.0,
        "min_lookdev_score": round(float(min(scores)), 2) if scores else 0.0,
        "frames": results,
    }


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Universal Native-Res Cinema Photometric & Look-Dev Gate (v7.4)")
    parser.add_argument("images", nargs="+", type=Path, help="One or more screenshot PNG/JPG paths")
    parser.add_argument("--raw-unlit", type=Path, default=None, help="Optional raw unlit albedo screenshot for shading-ratio split-tone")
    parser.add_argument("--json-out", type=Path, default=None, help="Optional JSON report output path")
    parser.add_argument("--strict", action="store_true", help="Exit non-zero if any check fails")
    args = parser.parse_args(argv)

    if len(args.images) == 1:
        report = evaluate_cinema_lookdev(args.images[0], raw_unlit_path=args.raw_unlit)
        ok = report["passed"]
    else:
        report = evaluate_cinema_lookdev_batch(args.images, raw_unlit_path=args.raw_unlit)
        ok = report["all_passed"]

    payload = json.dumps(report, indent=2, ensure_ascii=False)
    if args.json_out is not None:
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        args.json_out.write_text(payload + "\n", encoding="utf-8")
    print(payload)
    if args.strict and not ok:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
