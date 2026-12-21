#!/usr/bin/env python3
"""
LUDUS-HARNESS v7.2 — Universal Micro-Detail, Interior Structural Coherence & Depth-Plane
Bandpass Spectrum Gate (`verifiers/detail_density_gate.py`, Gate ID: `DETAIL-DENSITY-V72-01`)

100% game-agnostic, pure NumPy + Pillow + OKLab perceptual detail verifier closing the
"clean silhouette but flat solid interior / blurred-out background" blind spot:

  1. Actor Interior Structural Density (`audit_actor_detail_density`):
     - 5-bit quantized interior effective color count `>= 10` AND OKLab `L` value tier count `>= 3`
       (with L span `p95 - p05 >= 0.12`) -> blocks flat solid-color rectangles & low-detail blobs.
     - Structure-Tensor Coherence-Filtered Interior Line Density:
       Computes 2D gradients `(gx, gy)` of perceptual OKLab `L` + weighted chroma inside the
       eroded silhouette interior, smooths the 2x2 structure tensor `J = [[Jxx, Jxy], [Jxy, Jyy]]`
       over a local window, and measures directional coherence:
         `C = ((Jxx - Jyy)^2 + 4 * Jxy^2) / (Jxx + Jyy + eps)^2`
       Counts coherent interior structural edges (`grad >= 0.055` and `C > 0.45`) normalized by
       outer silhouette perimeter:
         `rho = coherent_interior_edges / outer_perimeter >= 0.25`
       Because random i.i.d. +/-20 pixel noise is isotropic (`Jxx ≈ Jyy, Jxy ≈ 0 -> C ≈ 0`), this
       cleanly separates true interior craft (limb seams, lapels, belts, armor plates) from
       Goodhart noise-injection cheats!

  2. Scene Depth-Plane Mid-Frequency Bandpass Spectrum (`audit_scene_bandpass_detail`):
     - Uses Difference-of-Gaussians (DoG, `sigma = 1..4px`) on OKLab `L` over active playable
       and background layer masks.
     - Enforces `bg_mid_energy >= 0.004` (blocks blurred-out / flat background cheats!) and
       reports North-Star self-calibrated ratios when a North-Star reference is provided.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
from PIL import Image, ImageFilter

VERIFIERS_DIR = Path(__file__).resolve().parent
if str(VERIFIERS_DIR) not in sys.path:
    sys.path.insert(0, str(VERIFIERS_DIR))

from oklch_palette_engine import rgb_to_oklab

GATE_ID = "DETAIL-DENSITY-V72-01"

DEFAULT_DETAIL_THRESHOLDS: Dict[str, float] = {
    "min_interior_colors_5bit": 10.0,
    "min_oklab_l_tiers": 3.0,
    "min_oklab_l_span": 0.12,
    "tensor_window_radius": 2.0,
    "coherent_edge_min_grad": 0.055,
    "coherent_edge_min_coherence": 0.45,
    "min_interior_line_density_rho": 0.25,
    "min_bg_dog_mid_energy": 0.004,
    "min_playable_dog_mid_energy": 0.006,
}


def _box_mean_2d(arr: np.ndarray, radius: int) -> np.ndarray:
    r = max(1, int(radius))
    arr64 = np.asarray(arr, dtype=np.float64)
    H, W = arr64.shape
    padded = np.pad(arr64, ((r, r), (r, r)), mode="edge")
    cs = np.pad(padded, ((1, 0), (1, 0)), mode="constant").cumsum(axis=0).cumsum(axis=1)
    k = 2 * r + 1
    s = cs[k : k + H, k : k + W] - cs[:H, k : k + W] - cs[k : k + H, :W] + cs[:H, :W]
    return (s / float(k * k)).astype(np.float32)


def _erode_binary(mask: np.ndarray, radius: int = 1) -> np.ndarray:
    if not np.any(mask):
        return np.zeros_like(mask, dtype=bool)
    r = max(1, int(radius))
    im = Image.fromarray((mask.astype(np.uint8) * 255), mode="L")
    im = im.filter(ImageFilter.MinFilter(2 * r + 1))
    return np.asarray(im) > 127


def _gaussian_blur_f32(arr: np.ndarray, sigma: float) -> np.ndarray:
    """Exact pure-NumPy separable 2D Gaussian blur on float32 scalar fields (zero scipy dependency)."""
    s = max(0.25, float(sigma))
    rad = max(1, int(round(3.0 * s)))
    x = np.arange(-rad, rad + 1, dtype=np.float64)
    k = np.exp(-0.5 * (x / s) ** 2)
    k /= np.sum(k)

    src = np.asarray(arr, dtype=np.float64)
    # Horizontal pass
    pad_x = np.pad(src, ((0, 0), (rad, rad)), mode="edge")
    tmp = np.zeros_like(src)
    for i, w in enumerate(k):
        tmp += w * pad_x[:, i : i + src.shape[1]]
    # Vertical pass
    pad_y = np.pad(tmp, ((rad, rad), (0, 0)), mode="edge")
    out = np.zeros_like(src)
    for i, w in enumerate(k):
        out += w * pad_y[i : i + src.shape[0], :]
    return out.astype(np.float32)


def _analyze_actor_patch(
    rgb: np.ndarray,
    mask: np.ndarray,
    cfg: Dict[str, float],
) -> Dict[str, Any]:
    area = int(np.sum(mask))
    if area < 32:
        return {
            "valid": False,
            "area_px": area,
            "interior_colors_5bit": 0,
            "oklab_l_tiers": 0,
            "oklab_l_span": 0.0,
            "coherent_interior_edges": 0,
            "outer_perimeter": 0,
            "rho": 0.0,
            "mean_edge_coherence": 0.0,
        }

    # Crop tightly with 3px padding for fast gradient + structure tensor computation
    ys, xs = np.nonzero(mask)
    H, W = mask.shape
    y0 = max(0, int(ys.min()) - 3)
    y1 = min(H, int(ys.max()) + 4)
    x0 = max(0, int(xs.min()) - 3)
    x1 = min(W, int(xs.max()) + 4)

    rgb_c = np.asarray(rgb[y0:y1, x0:x1], dtype=np.float32)
    mask_c = mask[y0:y1, x0:x1]

    # Outer 4-connected perimeter & eroded interior (excludes outer silhouette contour)
    padded = np.pad(mask_c, 1, mode="constant", constant_values=False)
    outer_edge = mask_c & (
        (~padded[:-2, 1:-1]) | (~padded[2:, 1:-1]) | (~padded[1:-1, :-2]) | (~padded[1:-1, 2:])
    )
    outer_perim = max(1, int(np.sum(outer_edge)))
    interior = mask_c & (~outer_edge)
    if int(np.sum(interior)) < 16:
        interior = mask_c

    # 1. 5-bit quantized interior effective color count
    rgb_u8 = np.clip(rgb_c, 0, 255).astype(np.uint8)
    q_rgb = (rgb_u8[interior] >> 3).astype(np.int32)
    codes = (q_rgb[:, 0] << 10) | (q_rgb[:, 1] << 5) | q_rgb[:, 2]
    uniq, counts = np.unique(codes, return_counts=True)
    # Count colors with meaningful support (>= 2 px or >= 0.15% of interior, capped at 2)
    min_px = 2 if int(np.sum(interior)) >= 120 else 1
    effective_colors = int(np.sum(counts >= min_px))

    # 2. OKLab luminance value tiers
    lab = rgb_to_oklab(rgb_c)
    L = lab[:, :, 0]
    a_ch = lab[:, :, 1]
    b_ch = lab[:, :, 2]

    L_int = L[interior]
    l_span = float(np.percentile(L_int, 95) - np.percentile(L_int, 5))
    # Quantize L into 20 bins (0.05 width); a tier is populated if >= 2.5% of interior pixels fall in it
    bins = np.clip((L_int * 20.0).astype(np.int32), 0, 19)
    bin_counts = np.bincount(bins, minlength=20)
    tier_min = max(3, int(round(0.025 * len(L_int))))
    # Merge adjacent heavily-populated bins only? No, 0.05 OKLab L steps ARE distinct perceptual value tiers!
    # Also ensure non-trivial span so 3 tight bins inside noisy flat color don't spoof value hierarchy
    l_tiers = int(np.sum(bin_counts >= tier_min))

    # 3. Structure-tensor coherence-filtered interior structural lines
    # Fill exterior with nearest interior mean so exterior jump doesn't leak into eroded interior gradients
    L_fill = np.where(mask_c, L, float(np.median(L_int)))
    a_fill = np.where(mask_c, a_ch, float(np.median(a_ch[interior])))
    b_fill = np.where(mask_c, b_ch, float(np.median(b_ch[interior])))

    # Central differences for isotropic gradient estimation
    gx_L = np.zeros_like(L_fill)
    gy_L = np.zeros_like(L_fill)
    gx_L[:, 1:-1] = 0.5 * (L_fill[:, 2:] - L_fill[:, :-2])
    gy_L[1:-1, :] = 0.5 * (L_fill[2:, :] - L_fill[:-2, :])

    # Add forward-difference detail term so crisp 1px interior crease lines never cancel out in central diff
    fx_L = np.diff(L_fill, axis=1, append=L_fill[:, -1:])
    fy_L = np.diff(L_fill, axis=0, append=L_fill[-1:, :])
    # Pick stronger signed derivative per pixel for crease sharpness
    gx = np.where(np.abs(fx_L) >= np.abs(gx_L), fx_L, gx_L)
    gy = np.where(np.abs(fy_L) >= np.abs(gy_L), fy_L, gy_L)

    # Chromatic gradient magnitude boost (for same-L hue boundaries like red scarf on dark blue coat)
    fx_a = np.diff(a_fill, axis=1, append=a_fill[:, -1:])
    fy_a = np.diff(a_fill, axis=0, append=a_fill[-1:, :])
    fx_b = np.diff(b_fill, axis=1, append=b_fill[:, -1:])
    fy_b = np.diff(b_fill, axis=0, append=b_fill[-1:, :])

    # Zero out gradients outside eroded interior so silhouette boundary doesn't inflate interior coherence
    inner_core = _erode_binary(mask_c, 1)
    if int(np.sum(inner_core)) < 16:
        inner_core = interior
    valid_grad = inner_core.astype(np.float32)

    gx_v = gx * valid_grad
    gy_v = gy * valid_grad
    # Combine luminance + chroma tensors (multi-channel Di Zenzo structure tensor!)
    w_c = 0.75
    Jxx_raw = gx_v * gx_v + (w_c * (fx_a * valid_grad)) ** 2 + (w_c * (fx_b * valid_grad)) ** 2
    Jyy_raw = gy_v * gy_v + (w_c * (fy_a * valid_grad)) ** 2 + (w_c * (fy_b * valid_grad)) ** 2
    Jxy_raw = (
        gx_v * gy_v
        + (w_c ** 2) * (fx_a * valid_grad) * (fy_a * valid_grad)
        + (w_c ** 2) * (fx_b * valid_grad) * (fy_b * valid_grad)
    )

    tw_r = max(1, int(round(cfg["tensor_window_radius"])))
    Jxx = _box_mean_2d(Jxx_raw, tw_r)
    Jyy = _box_mean_2d(Jyy_raw, tw_r)
    Jxy = _box_mean_2d(Jxy_raw, tw_r)

    trace = Jxx + Jyy
    coherence = ((Jxx - Jyy) ** 2 + 4.0 * (Jxy ** 2)) / ((trace + 1e-8) ** 2)
    grad_mag = np.sqrt(np.maximum(0.0, Jxx_raw + Jyy_raw))

    raw_edge_mask = inner_core & (grad_mag >= cfg["coherent_edge_min_grad"])
    coh_edge_mask = raw_edge_mask & (coherence > cfg["coherent_edge_min_coherence"])

    raw_edge_count = int(np.sum(raw_edge_mask))
    coh_edge_count = int(np.sum(coh_edge_mask))
    rho = float(coh_edge_count) / float(outer_perim)
    mean_edge_coh = float(np.mean(coherence[raw_edge_mask])) if raw_edge_count > 0 else 0.0

    return {
        "valid": True,
        "area_px": area,
        "interior_colors_5bit": effective_colors,
        "oklab_l_tiers": l_tiers,
        "oklab_l_span": round(l_span, 4),
        "raw_interior_edges": raw_edge_count,
        "coherent_interior_edges": coh_edge_count,
        "outer_perimeter": outer_perim,
        "rho": round(rho, 4),
        "mean_edge_coherence": round(mean_edge_coh, 4),
    }


def audit_actor_detail_density(
    image_path: Path,
    atlas_json_path: Optional[Path] = None,
    hero_mask: Optional[np.ndarray] = None,
    thresholds: Optional[Dict[str, float]] = None,
) -> Dict[str, Any]:
    """
    Audit interior micro-detail density of an actor sprite, actor atlas (with `*_atlas.json`),
    or live screenshot + `hero_mask`.
    """
    cfg = dict(DEFAULT_DETAIL_THRESHOLDS)
    if thresholds:
        for k, v in thresholds.items():
            if k in cfg:
                cfg[k] = float(v)

    im = Image.open(image_path).convert("RGBA")
    arr = np.asarray(im, dtype=np.uint8)
    rgb = arr[:, :, :3]
    alpha = arr[:, :, 3]

    samples: List[Dict[str, Any]] = []
    if atlas_json_path and atlas_json_path.is_file():
        manifest = json.loads(atlas_json_path.read_text(encoding="utf-8"))
        anims = manifest.get("animations") if isinstance(manifest.get("animations"), dict) else {}
        H, W = alpha.shape
        for cname, cdata in anims.items():
            if not isinstance(cdata, dict):
                continue
            frames = cdata.get("frames") or []
            if not frames:
                continue
            # Sample first and middle frame of each animation for representative coverage
            pick_indices = sorted(set([0, len(frames) // 2]))
            for fi in pick_indices:
                fr = frames[fi]
                rect = fr.get("rect") if isinstance(fr, dict) else None
                if not (isinstance(rect, list) and len(rect) == 4):
                    continue
                x, y, w, h = [int(v) for v in rect]
                x0, y0 = max(0, x), max(0, y)
                x1, y1 = min(W, x + w), min(H, y + h)
                patch_rgb = rgb[y0:y1, x0:x1]
                patch_mask = alpha[y0:y1, x0:x1] >= 128
                res = _analyze_actor_patch(patch_rgb, patch_mask, cfg)
                if res["valid"]:
                    res["clip"] = cname
                    res["frame_index"] = fi
                    samples.append(res)
    else:
        mask = hero_mask if hero_mask is not None else (alpha >= 128)
        res = _analyze_actor_patch(rgb, mask, cfg)
        if res["valid"]:
            samples.append(res)

    issues: List[str] = []
    warnings: List[str] = []

    if not samples:
        issues.append("DETAIL_EMPTY_ACTOR_SILHOUETTE: no opaque actor pixels found to audit.")
        return {
            "gate_id": GATE_ID,
            "actor_detail_ok": False,
            "samples_analyzed": 0,
            "interior_colors_5bit": 0,
            "oklab_l_tiers": 0,
            "oklab_l_span": 0.0,
            "rho": 0.0,
            "mean_edge_coherence": 0.0,
            "issues": issues,
            "warnings": warnings,
        }

    med_colors = float(np.median([s["interior_colors_5bit"] for s in samples]))
    med_tiers = float(np.median([s["oklab_l_tiers"] for s in samples]))
    med_span = float(np.median([s["oklab_l_span"] for s in samples]))
    med_rho = float(np.median([s["rho"] for s in samples]))
    med_coh = float(np.median([s["mean_edge_coherence"] for s in samples]))
    med_raw_edges = float(np.median([s["raw_interior_edges"] for s in samples]))

    if med_colors < cfg["min_interior_colors_5bit"]:
        issues.append(
            f"DETAIL_LOW_COLOR_RICHNESS: actor interior has only {med_colors:.1f} effective 5-bit colors "
            f"(< {int(cfg['min_interior_colors_5bit'])}); add material layering, trim & surface variation."
        )
    if med_tiers < cfg["min_oklab_l_tiers"] or med_span < cfg["min_oklab_l_span"]:
        issues.append(
            f"DETAIL_FLAT_VALUE_TIERS: actor interior has {med_tiers:.1f} OKLab L tiers (need >= {int(cfg['min_oklab_l_tiers'])}) "
            f"and L span={med_span:.3f} (need >= {cfg['min_oklab_l_span']:.2f}); break up solid-color blocks."
        )
    if med_rho < cfg["min_interior_line_density_rho"]:
        if med_raw_edges > 20 and med_coh < cfg["coherent_edge_min_coherence"]:
            issues.append(
                f"DETAIL_INCOHERENT_NOISE_CHEAT: actor has raw interior edges ({med_raw_edges:.0f}) with low "
                f"structure-tensor coherence ({med_coh:.3f} < {cfg['coherent_edge_min_coherence']:.2f}), "
                f"yielding coherent rho={med_rho:.3f} < {cfg['min_interior_line_density_rho']:.2f}."
            )
        else:
            issues.append(
                f"DETAIL_LOW_INTERIOR_STRUCTURE: coherent interior structural line density rho={med_rho:.3f} "
                f"< {cfg['min_interior_line_density_rho']:.2f}; add Part-ID / depth interior crease lines."
            )

    return {
        "gate_id": GATE_ID,
        "actor_detail_ok": len(issues) == 0,
        "samples_analyzed": len(samples),
        "interior_colors_5bit": round(med_colors, 2),
        "oklab_l_tiers": round(med_tiers, 2),
        "oklab_l_span": round(med_span, 4),
        "rho": round(med_rho, 4),
        "mean_edge_coherence": round(med_coh, 4),
        "issues": issues,
        "warnings": warnings,
    }


def _compute_dog_mid_energy(L: np.ndarray, mask: np.ndarray) -> float:
    if not np.any(mask):
        return 0.0
    g1 = _gaussian_blur_f32(L, 1.0)
    g2 = _gaussian_blur_f32(L, 2.0)
    g4 = _gaussian_blur_f32(L, 4.0)
    e12 = float(np.mean(np.abs(g1[mask] - g2[mask])))
    e24 = float(np.mean(np.abs(g2[mask] - g4[mask])))
    return 0.5 * (e12 + e24)


def audit_scene_bandpass_detail(
    live_path: Path,
    mask_path: Path,
    north_star_path: Optional[Path] = None,
    palette_hex: Optional[Dict[str, str]] = None,
    thresholds: Optional[Dict[str, float]] = None,
) -> Dict[str, Any]:
    """
    Audit per-depth-plane DoG mid-frequency (sigma=1..4px) detail spectrum on a live screenshot
    and its 5-class layer mask. Blocks blurred-out / featureless background cheats!
    """
    from readability_25d_gate import classify_layer_mask, detect_active_viewport_bounds

    cfg = dict(DEFAULT_DETAIL_THRESHOLDS)
    if thresholds:
        for k, v in thresholds.items():
            if k in cfg:
                cfg[k] = float(v)

    live_im = Image.open(live_path).convert("RGB")
    mask_im = Image.open(mask_path).convert("RGB")
    if mask_im.size != live_im.size:
        mask_im = mask_im.resize(live_im.size, Image.NEAREST)

    live_arr = np.asarray(live_im, dtype=np.float32)
    mask_arr = np.asarray(mask_im, dtype=np.float32)
    H, W = live_arr.shape[:2]

    y_top, y_bot, _ = detect_active_viewport_bounds(live_arr)
    active = np.zeros((H, W), dtype=bool)
    active[y_top:y_bot, :] = True

    masks, _ = classify_layer_mask(mask_arr, palette_hex=palette_hex)
    m_hero = masks["hero"] & active
    m_play = masks["playable"] & active
    m_bg = masks["background"] & active

    lab = rgb_to_oklab(live_arr)
    L = lab[:, :, 0]

    bg_mid_energy = _compute_dog_mid_energy(L, m_bg) if np.any(m_bg) else None
    playable_mid_energy = _compute_dog_mid_energy(L, m_play) if np.any(m_play) else None

    ns_mid_energy = None
    if north_star_path and north_star_path.is_file():
        ns_im = Image.open(north_star_path).convert("RGB").resize((W, H), Image.BILINEAR)
        ns_L = rgb_to_oklab(np.asarray(ns_im, dtype=np.float32))[:, :, 0]
        ns_mid_energy = round(_compute_dog_mid_energy(ns_L, active), 6)

    issues: List[str] = []
    warnings: List[str] = []

    if bg_mid_energy is not None and bg_mid_energy < cfg["min_bg_dog_mid_energy"]:
        issues.append(
            f"DETAIL_BLURRED_FLAT_BACKGROUND: background DoG mid-frequency energy={bg_mid_energy:.5f} "
            f"< {cfg['min_bg_dog_mid_energy']:.4f}; background is over-blurred or featureless."
        )
    if playable_mid_energy is not None and playable_mid_energy < cfg["min_playable_dog_mid_energy"]:
        warnings.append(
            f"DETAIL_LOW_PLAYABLE_TEXTURE: playable plane DoG mid-frequency energy={playable_mid_energy:.5f} "
            f"< {cfg['min_playable_dog_mid_energy']:.4f}."
        )

    hero_crop_res = None
    if np.any(m_hero):
        hero_crop_res = _analyze_actor_patch(live_arr, m_hero, cfg)

    return {
        "gate_id": GATE_ID,
        "scene_detail_ok": len(issues) == 0,
        "live_screenshot": str(live_path),
        "layer_mask": str(mask_path),
        "bg_mid_energy": round(bg_mid_energy, 6) if bg_mid_energy is not None else None,
        "playable_mid_energy": round(playable_mid_energy, 6) if playable_mid_energy is not None else None,
        "north_star_mid_energy": ns_mid_energy,
        "hero_live_detail": hero_crop_res,
        "issues": issues,
        "warnings": warnings,
    }


def main() -> int:
    ap = argparse.ArgumentParser(
        description="LUDUS-HARNESS v7.2 — Universal Micro-Detail Density Gate (DETAIL-DENSITY-V72-01)"
    )
    ap.add_argument("--albedo", default="", help="Actor sprite or atlas albedo PNG.")
    ap.add_argument("--atlas", default="", help="Optional paired *_atlas.json.")
    ap.add_argument("--live", default="", help="Optional live gameplay screenshot PNG.")
    ap.add_argument("--mask", default="", help="Optional matching 5-class layer mask PNG.")
    ap.add_argument("--north-star", default="", help="Optional North-Star style frame PNG.")
    ap.add_argument("--json-out", default="", help="Optional JSON report output path.")
    args = ap.parse_args()

    out: Dict[str, Any] = {"gate_id": GATE_ID, "detail_density_ok": True, "issues": [], "warnings": []}
    if args.albedo:
        actor_res = audit_actor_detail_density(
            Path(args.albedo),
            atlas_json_path=Path(args.atlas) if args.atlas else None,
        )
        out["actor_detail"] = actor_res
        out["issues"].extend(actor_res["issues"])
        out["warnings"].extend(actor_res["warnings"])
    if args.live and args.mask:
        scene_res = audit_scene_bandpass_detail(
            Path(args.live),
            Path(args.mask),
            north_star_path=Path(args.north_star) if args.north_star else None,
        )
        out["scene_detail"] = scene_res
        out["issues"].extend(scene_res["issues"])
        out["warnings"].extend(scene_res["warnings"])

    out["detail_density_ok"] = len(out["issues"]) == 0
    if args.json_out:
        op = Path(args.json_out)
        op.parent.mkdir(parents=True, exist_ok=True)
        op.write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(out, indent=2, ensure_ascii=False))
    return 0 if out["detail_density_ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
