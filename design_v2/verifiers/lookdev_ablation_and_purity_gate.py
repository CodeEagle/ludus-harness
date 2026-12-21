#!/usr/bin/env python3
"""
LUDUS-HARNESS v7.4 — First-Principles Rendering Purity, Counterfactual Ablation,
Texel-Density Unity, Metric-Leak & Gate-Validity Meta-Verifier
(`verifiers/lookdev_ablation_and_purity_gate.py`)

100% game-agnostic, behavior-signal-driven verifiers adhering strictly to AGENTS.md Iron Rule 1:
  1. `GATE-VALIDITY-01` (`validate_visual_gate_against_refs_and_probes`):
     Meta-gate proving any visual gate passes ALL North-Star references, rejects ALL
     5 degenerate probes (empty black, heavy blur + white noise, milky wash, giant flat
     clipped slab, flat monochrome), and maintains strict score separation (`min(ref) > max(probe)`).
  2. `LOOKDEV-ABLATION-01` (`evaluate_lookdev_ablation`):
     Counterfactual A/B frame verification (`base` vs `ablated` via `__LUDUS_LOOKDEV__.toggle(...)`).
     Rejects no-op toggles AND pure global affine lift (`L_base ≈ a*L_ablated + b`), and for
     shadows verifies deltas concentrate near structural/depth discontinuities.
  3. `PAINTED-LIGHT-01` (`evaluate_draw_manifest_painted_light`):
     Inspects per-frame runtime draw manifest (`{id, blend, depthTest, depthWrite, lit,
     receivesFog, castsShadow, screenCoverage, transient}`) and flags persistent unlit
     `depthWrite=false` painted mist/light cards (`screenCoverage >= 0.02`, budget = 0).
  4. `TEXEL-UNITY-01` (`evaluate_texel_unity_from_debug`, `evaluate_texel_unity_from_screenshot`):
     Measures texel/pixel uniformity across 8x8 tiles from a `texel_id` debug pass (or
     native-resolution Nyquist moiré fallback) to eliminate 10x mixels & barcode aliasing.
  5. `METRIC-LEAK-01` (`audit_metric_leak_in_source`):
     Scans game rendering source files for verifier metric-name tuning comments/constants.
"""
from __future__ import annotations

import argparse
import json
import math
import re
import sys
import tempfile
from pathlib import Path
from typing import Any, Callable, Dict, Iterable, List, Optional, Sequence, Tuple

import numpy as np
from PIL import Image, ImageFilter

VERIFIERS_DIR = Path(__file__).resolve().parent
if str(VERIFIERS_DIR) not in sys.path:
    sys.path.insert(0, str(VERIFIERS_DIR))

from cinema_lookdev_gate import _compute_local_gradient, _compute_nyquist_noise_ratio, evaluate_cinema_lookdev
from oklch_palette_engine import rgb_to_oklab
from readability_25d_gate import detect_active_viewport_bounds

TOOL_ID_VALIDITY = "GATE-VALIDITY-01"
TOOL_ID_ABLATION = "LOOKDEV-ABLATION-01"
TOOL_ID_PAINTED = "PAINTED-LIGHT-01"
TOOL_ID_TEXEL = "TEXEL-UNITY-01"
TOOL_ID_LEAK = "METRIC-LEAK-01"

# Canonical metric IDs exported by LUDUS-HARNESS verifiers (game render code must NEVER tune to these!)
CANONICAL_METRIC_TOKENS: Tuple[str, ...] = (
    "R-SQUINT",
    "R_SQUINT",
    "R-NOTAN",
    "R_NOTAN",
    "R-FG1",
    "R_FG1",
    "R-LUM",
    "R_LUM",
    "R-OCC",
    "R_OCC",
    "hero_mean_L",
    "ring_median_L",
    "squint_delta_L",
    "squint_delta_E",
    "playable_to_bg_ratio",
    "split_tone_chroma_delta",
    "bright_detail_ratio",
    "bright_flat_ratio",
    "blown_highlight_ratio",
    "LOOKDEV-PHOTOMETRIC",
    "READABILITY-25D",
)


# =============================================================================
# 1. GATE-VALIDITY-01: Meta-Validator for Visual Gates
# =============================================================================
def _build_degenerate_probes(seed_image_path: Path, out_dir: Path) -> Dict[str, Path]:
    im = Image.open(seed_image_path).convert("RGB")
    arr = np.asarray(im, dtype=np.float32)
    h, w = arr.shape[:2]
    rng = np.random.default_rng(1337)

    probes: Dict[str, Path] = {}

    # 1. Empty dark frame
    p_black = out_dir / "probe_empty_black.png"
    Image.fromarray(np.full((h, w, 3), 8, dtype=np.uint8), mode="RGB").save(p_black)
    probes["empty_black"] = p_black

    # 2. Heavy Gaussian blur (sigma=12) + i.i.d. white noise (sigma=14) — Claude's lethal v7.3 killer!
    blurred = np.asarray(im.filter(ImageFilter.GaussianBlur(radius=12)), dtype=np.float32)
    noisy = np.clip(blurred + rng.normal(0.0, 14.0, size=blurred.shape), 0.0, 255.0).astype(np.uint8)
    p_bn = out_dir / "probe_blur_plus_noise.png"
    Image.fromarray(noisy, mode="RGB").save(p_bn)
    probes["blur_plus_noise"] = p_bn

    # 3. Milky washed-out grey fog
    milky = np.clip(arr * 0.35 + 125.0, 0.0, 255.0).astype(np.uint8)
    p_milky = out_dir / "probe_milky_wash.png"
    Image.fromarray(milky, mode="RGB").save(p_milky)
    probes["milky_wash"] = p_milky

    # 4. Giant flat clipped white billboard slab (~12% contiguous area)
    slab = arr.copy()
    y0, y1 = int(h * 0.22), int(h * 0.56)
    x0, x1 = int(w * 0.30), int(w * 0.66)
    slab[y0:y1, x0:x1, :] = [255.0, 254.0, 250.0]
    p_slab = out_dir / "probe_giant_clipped_slab.png"
    Image.fromarray(np.clip(slab, 0, 255).astype(np.uint8), mode="RGB").save(p_slab)
    probes["giant_clipped_slab"] = p_slab

    # 5. Flat monochrome greyscale (zero lighting color contrast)
    gray = np.mean(arr, axis=-1, keepdims=True)
    mono = np.repeat(gray, 3, axis=-1).astype(np.uint8)
    p_mono = out_dir / "probe_monochrome.png"
    Image.fromarray(mono, mode="RGB").save(p_mono)
    probes["monochrome"] = p_mono

    return probes


def validate_visual_gate_against_refs_and_probes(
    ref_paths: Sequence[Path],
    gate_fn: Callable[[Path], Dict[str, Any]] = evaluate_cinema_lookdev,
    score_key: str = "lookdev_score",
) -> Dict[str, Any]:
    """
    GATE-VALIDITY-01: Proves a visual gate passes ALL references, rejects ALL 5 degenerate probes,
    and maintains strict score separation `min(ref_scores) > max(probe_scores)`.
    """
    if not ref_paths:
        return {
            "tool_id": TOOL_ID_VALIDITY,
            "passed": False,
            "issues": ["no_reference_images_provided"],
        }

    ref_results: List[Dict[str, Any]] = []
    for rp in ref_paths:
        res = gate_fn(rp)
        ref_results.append({
            "path": str(rp),
            "passed": bool(res.get("passed", False)),
            "score": float(res.get(score_key, 0.0)),
            "issues": list(res.get("issues", [])),
        })

    probe_results: List[Dict[str, Any]] = []
    with tempfile.TemporaryDirectory() as td:
        probes = _build_degenerate_probes(ref_paths[0], Path(td))
        for pname, ppath in probes.items():
            res = gate_fn(ppath)
            probe_results.append({
                "probe": pname,
                "passed": bool(res.get("passed", False)),
                "score": float(res.get(score_key, 0.0)),
                "issues": list(res.get("issues", [])),
            })

    all_refs_pass = all(r["passed"] for r in ref_results)
    all_probes_fail = all(not p["passed"] for p in probe_results)
    min_ref_score = min(r["score"] for r in ref_results)
    max_probe_score = max(p["score"] for p in probe_results)
    strict_ordering = min_ref_score > max_probe_score

    issues: List[str] = []
    if not all_refs_pass:
        failed_refs = [f"{Path(r['path']).name}({r['score']:.1f}: {r['issues']})" for r in ref_results if not r["passed"]]
        issues.append(f"references_failed_gate: {', '.join(failed_refs)}")
    if not all_probes_fail:
        passed_probes = [f"{p['probe']}({p['score']:.1f})" for p in probe_results if p["passed"]]
        issues.append(f"degenerate_probes_bypassed_gate: {', '.join(passed_probes)}")
    if not strict_ordering:
        issues.append(
            f"ranking_inversion: min_ref_score={min_ref_score:.2f} <= max_probe_score={max_probe_score:.2f}"
        )

    return {
        "tool_id": TOOL_ID_VALIDITY,
        "passed": all_refs_pass and all_probes_fail and strict_ordering,
        "all_refs_pass": all_refs_pass,
        "all_probes_fail": all_probes_fail,
        "strict_ordering": strict_ordering,
        "min_ref_score": round(min_ref_score, 2),
        "max_probe_score": round(max_probe_score, 2),
        "margin": round(min_ref_score - max_probe_score, 2),
        "references": ref_results,
        "probes": probe_results,
        "issues": issues,
    }


# =============================================================================
# 2. LOOKDEV-ABLATION-01: Counterfactual Feature A/B Verification
# =============================================================================
def evaluate_lookdev_ablation(
    base_path: Path,
    ablated_path: Path,
    feature_name: str,
    *,
    min_affected_ratio: float = 0.025,
    min_non_affine_rms: float = 0.012,
    min_shadow_edge_concentration: float = 1.15,
) -> Dict[str, Any]:
    """
    Compare identical deterministic frame with `feature_name` ON (`base_path`) vs OFF (`ablated_path`).
    Rejects no-op toggles AND pure global affine lift (`L_base ≈ a * L_ablated + b`).
    """
    b_raw = np.asarray(Image.open(base_path).convert("RGB"), dtype=np.uint8)
    a_raw = np.asarray(Image.open(ablated_path).convert("RGB"), dtype=np.uint8)
    y0, y1, _ = detect_active_viewport_bounds(b_raw)
    b_crop = b_raw[y0:y1, :, :].astype(np.float32)
    a_crop = a_raw[y0:y1, :, :].astype(np.float32)
    if a_crop.shape != b_crop.shape:
        a_crop = np.asarray(
            Image.fromarray(a_raw[y0:y1, :, :], mode="RGB").resize((b_crop.shape[1], b_crop.shape[0]), Image.Resampling.NEAREST),
            dtype=np.float32,
        )

    b_lab = rgb_to_oklab(b_crop)
    a_lab = rgb_to_oklab(a_crop)
    Lb = b_lab[:, :, 0].astype(np.float32)
    La = a_lab[:, :, 0].astype(np.float32)
    delta_l = np.abs(Lb - La)
    delta_e = np.sqrt(np.sum((b_lab - a_lab) ** 2, axis=-1))

    affected_ratio = float(np.mean((delta_l > 0.02) | (delta_e > 0.028)))
    mean_delta_l = float(np.mean(delta_l))

    # Fit global affine model Lb ≈ alpha * La + beta; non-affine residual proves spatial localization!
    x = La.ravel()
    y = Lb.ravel()
    vx = float(np.var(x))
    if vx > 1e-8:
        alpha = float(np.cov(x, y, bias=True)[0, 1] / vx)
        beta = float(np.mean(y) - alpha * np.mean(x))
    else:
        alpha, beta = 1.0, float(np.mean(y - x))
    pred = alpha * La + beta
    non_affine_rms = float(np.sqrt(np.mean((Lb - pred) ** 2)))

    # For shadows, verify meaningful darkening AND sharp geometric shadow penumbra boundaries
    # (rejects uniform dimming AND smooth radial vignette cheats, while properly accepting sharp shadows cast onto smooth floors/water!)
    shadow_edge_conc: Optional[float] = None
    shadow_darkened_ratio: Optional[float] = None
    ok_shadow_extra = True
    if feature_name == "shadows":
        shadow_diff = np.maximum(0.0, La - Lb)
        darkened = shadow_diff > 0.02
        shadow_darkened_ratio = float(np.mean(darkened))
        # Albedo-invariant shadow attenuation field: atten ≈ 1 - V(x,y), immune to surface texture edges!
        lit_mask = La > 0.06
        atten_map = np.where(lit_mask, np.clip(1.0 - Lb / np.maximum(La, 0.06), 0.0, 1.0), 0.0).astype(np.float32)
        s_grad = _compute_local_gradient(atten_map)
        mean_sg = float(np.mean(s_grad))
        p99_sg = float(np.percentile(s_grad, 99))
        shadow_edge_conc = float(p99_sg / max(mean_sg, 1e-5)) if mean_sg > 1e-5 else 0.0
        # Real geometric shadows are localized (<= 65% of viewport) with sharp penumbra edges (p99/mean >= 3.5)
        ok_shadow_extra = (
            (min_affected_ratio * 0.6) <= shadow_darkened_ratio <= 0.65
            and shadow_edge_conc >= max(min_shadow_edge_concentration, 3.5)
        )

    ok_volumetric_extra = True
    ok_volumetric_shadow = True
    volumetric_beta_to_rms: Optional[float] = None
    volumetric_p05_lift: Optional[float] = None
    if feature_name == "volumetric":
        volumetric_beta_to_rms = float(abs(beta) / max(non_affine_rms, 1e-4))
        mean_signed_delta_l = float(np.mean(Lb - La))
        is_global_veil = (abs(beta) > 0.14 and non_affine_rms < 0.045) or (
            volumetric_beta_to_rms > 1.80
            and abs(beta) > 0.11
            and (alpha >= 0.72 or abs(mean_signed_delta_l) > 0.10)
        )
        ok_volumetric_extra = not is_global_veil

        # Shadow-floor lift guard: Lb = feature ON (`base_path`), La = feature OFF (`ablated_path`).
        p05_on = float(np.percentile(Lb, 5))
        p05_off = float(np.percentile(La, 5))
        volumetric_p05_lift = p05_on - p05_off
        if (
            p05_on > 0.18
            and volumetric_p05_lift > 0.065
            and (affected_ratio > 0.50 or float(np.median(Lb - La)) > 0.015)
        ):
            ok_volumetric_shadow = False

    eff_min_affected = max(min_affected_ratio, 0.035) if feature_name == "reflections" else min_affected_ratio

    issues: List[str] = []
    ok_aff = affected_ratio >= eff_min_affected
    ok_non_aff = non_affine_rms >= min_non_affine_rms
    if not ok_aff:
        issues.append(f"ablation_noop: affected_ratio={affected_ratio:.4f} < min {eff_min_affected:.4f}")
    if not ok_non_aff:
        issues.append(f"global_affine_cheat: non_affine_rms={non_affine_rms:.4f} < min {min_non_affine_rms:.4f}")
    if not ok_shadow_extra:
        issues.append(
            f"shadow_not_localized: darkened={shadow_darkened_ratio:.4f}, edge_conc={shadow_edge_conc:.3f}"
        )
    if not ok_volumetric_extra:
        issues.append(
            f"volumetric_global_veil: abs(beta)={abs(beta):.4f}, non_affine_rms={non_affine_rms:.4f}, "
            f"beta_to_rms={volumetric_beta_to_rms:.2f}"
        )
    if not ok_volumetric_shadow:
        issues.append(
            f"volumetric_lifts_shadow_floor: p05_on={p05_on:.4f} > 0.18, "
            f"volumetric_p05_lift={volumetric_p05_lift:.4f} > 0.065"
        )

    return {
        "tool_id": TOOL_ID_ABLATION,
        "feature": feature_name,
        "passed": ok_aff and ok_non_aff and ok_shadow_extra and ok_volumetric_extra and ok_volumetric_shadow,
        "metrics": {
            "affected_ratio": round(affected_ratio, 4),
            "mean_delta_l": round(mean_delta_l, 4),
            "affine_alpha": round(alpha, 4),
            "affine_beta": round(beta, 4),
            "non_affine_rms": round(non_affine_rms, 4),
            "volumetric_beta_to_rms": round(volumetric_beta_to_rms, 3) if volumetric_beta_to_rms is not None else None,
            "volumetric_p05_lift": round(volumetric_p05_lift, 4) if volumetric_p05_lift is not None else None,
            "shadow_darkened_ratio": round(shadow_darkened_ratio, 4) if shadow_darkened_ratio is not None else None,
            "shadow_edge_concentration": round(shadow_edge_conc, 3) if shadow_edge_conc is not None else None,
        },
        "issues": issues,
    }


# =============================================================================
# 3. PAINTED-LIGHT-01: Runtime Draw Manifest Painted-Mist/Light Detector
# =============================================================================
def evaluate_draw_manifest_painted_light(
    manifest: Sequence[Dict[str, Any]],
    *,
    max_unlit_card_coverage: float = 0.02,
    budget: int = 0,
) -> Dict[str, Any]:
    """
    Flags persistent, unlit, depthWrite=false primitives covering >= 2% of viewport area
    (purely by material/render behavior signals — zero name hardcoding!).
    """
    violations: List[Dict[str, Any]] = []
    for item in manifest:
        if not isinstance(item, dict):
            continue
        is_transient = bool(item.get("transient", False))
        is_lit = bool(item.get("lit", True))
        depth_write = bool(item.get("depthWrite", True))
        coverage = float(item.get("screenCoverage", 0.0))
        blend = str(item.get("blend", "normal")).lower()
        is_sky_or_bg_backdrop = bool(item.get("isSkyBackdrop", False))
        if is_transient or is_lit or depth_write or is_sky_or_bg_backdrop:
            continue
        if coverage >= max_unlit_card_coverage and blend in ("normal", "alpha", "additive", "screen"):
            violations.append({
                "id": str(item.get("id", "unnamed")),
                "blend": blend,
                "screenCoverage": round(coverage, 4),
                "depthTest": bool(item.get("depthTest", True)),
                "depthWrite": depth_write,
                "lit": is_lit,
            })

    passed = len(violations) <= budget
    return {
        "tool_id": TOOL_ID_PAINTED,
        "passed": passed,
        "total_draw_items": len(manifest),
        "painted_light_count": len(violations),
        "budget": budget,
        "violations": violations,
        "issues": [f"painted_unlit_card_violation: {len(violations)} > budget {budget}"] if not passed else [],
    }


# =============================================================================
# 4. TEXEL-UNITY-01: Native Texel Density & Moiré Audit
# =============================================================================
def evaluate_texel_unity_from_debug(
    texel_id_image_path: Path,
    *,
    min_median_ratio: float = 0.65,
    max_median_ratio: float = 1.45,
    max_p90_p10_spread: float = 2.20,
    tile_size: int = 16,
) -> Dict[str, Any]:
    """
    Reads a `texel_id` debug pass where each surface outputs a deterministic RGB color per
    integer texel `hash(floor(uv * texSize))` (black = sky/untextured).
    Measures effective texel-transitions per screen pixel across active tiles!
    """
    raw = np.asarray(Image.open(texel_id_image_path).convert("RGB"), dtype=np.uint8)
    y0, y1, _ = detect_active_viewport_bounds(raw)
    crop = raw[y0:y1, :, :]
    h, w = crop.shape[:2]

    # Active texel-mapped pixels (non-black)
    active = np.any(crop > 8, axis=-1)
    # Count horizontal & vertical texel-ID changes between adjacent screen pixels
    diff_x = np.any(crop[:, 1:, :] != crop[:, :-1, :], axis=-1) & active[:, 1:] & active[:, :-1]
    diff_y = np.any(crop[1:, :, :] != crop[:-1, :, :], axis=-1) & active[1:, :] & active[:-1, :]

    # Auto-detect integer nearest-neighbor display upscale factor k in {1, 2, 3, 4} purely from phase periodicity
    # (check smallest fundamental period first so k=2 is never misclassified as its harmonic k=4!)
    upscale_factor = 1
    for cand_k in (2, 3, 4):
        phase_rates = [float(np.mean(diff_x[:, p::cand_k])) for p in range(cand_k)]
        mx_p = max(phase_rates)
        mn_p = min(phase_rates)
        if mx_p > 0.25 and mn_p < mx_p * 0.22:
            upscale_factor = cand_k
            break

    tile_ratios: List[float] = []
    for ty in range(0, h - tile_size + 1, tile_size):
        for tx in range(0, w - tile_size + 1, tile_size):
            a_tile = active[ty : ty + tile_size, tx : tx + tile_size]
            if float(np.mean(a_tile)) < 0.55:
                continue
            rx = float(np.mean(diff_x[ty : ty + tile_size, tx : tx + tile_size - 1]))
            ry = float(np.mean(diff_y[ty : ty + tile_size - 1, tx : tx + tile_size]))
            # Multiply screen-pixel transition rate by detected integer display upscale factor -> texels per internal pixel!
            rate = 0.5 * (rx + ry) * float(upscale_factor)
            if rate > 0.02:
                tile_ratios.append(rate)

    if not tile_ratios:
        return {
            "tool_id": TOOL_ID_TEXEL,
            "passed": False,
            "issues": ["no_active_texel_id_tiles_found"],
        }

    arr_r = np.array(tile_ratios, dtype=np.float32)
    p10 = float(np.percentile(arr_r, 10))
    p50 = float(np.percentile(arr_r, 50))
    p90 = float(np.percentile(arr_r, 90))
    spread = float(p90 / max(p10, 0.05))

    issues: List[str] = []
    ok_med = min_median_ratio <= p50 <= max_median_ratio
    ok_spread = spread <= max_p90_p10_spread
    if not ok_med:
        issues.append(f"texel_density_off_target: median={p50:.3f} not in [{min_median_ratio:.2f}, {max_median_ratio:.2f}]")
    if not ok_spread:
        issues.append(f"mixels_spread_excessive: p90/p10={spread:.3f} > max {max_p90_p10_spread:.2f}")

    return {
        "tool_id": TOOL_ID_TEXEL,
        "mode": "texel_id_debug_pass",
        "passed": ok_med and ok_spread,
        "metrics": {
            "active_tiles": len(tile_ratios),
            "p10_texel_rate": round(p10, 4),
            "p50_texel_rate": round(p50, 4),
            "p90_texel_rate": round(p90, 4),
            "p90_p10_spread": round(spread, 3),
        },
        "issues": issues,
    }


def evaluate_texel_unity_from_screenshot(
    image_path: Path,
    *,
    max_nyquist_moire_ratio: float = 2.65,
) -> Dict[str, Any]:
    """Screenshot-only fallback: checks native-resolution Nyquist aliasing/moiré energy."""
    raw = np.asarray(Image.open(image_path).convert("RGB"), dtype=np.uint8)
    y0, y1, _ = detect_active_viewport_bounds(raw)
    crop = raw[y0:y1, :, :].astype(np.float32)
    L = rgb_to_oklab(crop)[:, :, 0].astype(np.float32)
    nyq = _compute_nyquist_noise_ratio(L)
    ok = nyq <= max_nyquist_moire_ratio
    return {
        "tool_id": TOOL_ID_TEXEL,
        "mode": "screenshot_nyquist_fallback",
        "passed": ok,
        "metrics": {"nyquist_moire_ratio": round(nyq, 4)},
        "issues": [f"nyquist_moire_excessive: {nyq:.3f} > {max_nyquist_moire_ratio:.2f}"] if not ok else [],
    }


# =============================================================================
# 5. METRIC-LEAK-01: Detect Verifier Metric-Name Gaming in Render Sources
# =============================================================================
def audit_metric_leak_in_source(
    source_paths: Sequence[Path],
    *,
    metric_tokens: Sequence[str] = CANONICAL_METRIC_TOKENS,
) -> Dict[str, Any]:
    """Scans game rendering source files for references to verifier metric IDs (Goodhart leak check)."""
    pattern = re.compile(r"\b(" + "|".join(re.escape(tok) for tok in metric_tokens) + r")\b")
    hits: List[Dict[str, Any]] = []
    for sp in source_paths:
        if not sp.exists() or not sp.is_file():
            continue
        text = sp.read_text(encoding="utf-8", errors="ignore")
        for lineno, line in enumerate(text.splitlines(), start=1):
            for m in pattern.finditer(line):
                hits.append({
                    "file": str(sp),
                    "line": lineno,
                    "token": m.group(1),
                    "snippet": line.strip()[:120],
                })
    return {
        "tool_id": TOOL_ID_LEAK,
        "passed": len(hits) == 0,
        "scanned_files": len(source_paths),
        "leak_count": len(hits),
        "hits": hits,
        "issues": [f"metric_leak_detected: {len(hits)} references to verifier metrics in render code"] if hits else [],
    }


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="LUDUS-HARNESS v7.4 Gate-Validity, Ablation, Painted-Light, Texel & Leak Audit")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_val = sub.add_parser("validate-gate", help="Run GATE-VALIDITY-01 on North-Star reference images")
    p_val.add_argument("refs", nargs="+", type=Path)

    p_abl = sub.add_parser("ablation", help="Run LOOKDEV-ABLATION-01 on base vs ablated frame")
    p_abl.add_argument("--base", required=True, type=Path)
    p_abl.add_argument("--ablated", required=True, type=Path)
    p_abl.add_argument("--feature", required=True, choices=["shadows", "volumetric", "reflections", "dof", "bloom"])

    p_paint = sub.add_parser("painted-light", help="Run PAINTED-LIGHT-01 on draw manifest JSON")
    p_paint.add_argument("manifest", type=Path)

    p_tex = sub.add_parser("texel-unity", help="Run TEXEL-UNITY-01 on texel_id debug PNG")
    p_tex.add_argument("image", type=Path)
    p_tex.add_argument("--fallback", action="store_true")

    p_leak = sub.add_parser("metric-leak", help="Run METRIC-LEAK-01 on render source files")
    p_leak.add_argument("files", nargs="+", type=Path)

    args = parser.parse_args(argv)
    if args.cmd == "validate-gate":
        rep = validate_visual_gate_against_refs_and_probes(args.refs)
    elif args.cmd == "ablation":
        rep = evaluate_lookdev_ablation(args.base, args.ablated, args.feature)
    elif args.cmd == "painted-light":
        data = json.loads(args.manifest.read_text(encoding="utf-8"))
        rep = evaluate_draw_manifest_painted_light(data if isinstance(data, list) else data.get("draws", []))
    elif args.cmd == "texel-unity":
        rep = evaluate_texel_unity_from_screenshot(args.image) if args.fallback else evaluate_texel_unity_from_debug(args.image)
    else:
        rep = audit_metric_leak_in_source(args.files)

    print(json.dumps(rep, indent=2, ensure_ascii=False))
    return 0 if rep.get("passed", False) else 1


if __name__ == "__main__":
    raise SystemExit(main())
