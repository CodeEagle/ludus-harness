#!/usr/bin/env python3
"""
LUDUS-HARNESS v8.0 — Universal Multi-Outfit Wardrobe Coherence & Distinctness Gate
(`verifiers/actor_wardrobe_gate.py`, Gate ID: `ACTOR-WARDROBE-SWITCH-01`)

100% game-agnostic, genre-agnostic, character-name-agnostic, pure NumPy + Pillow verifier
adhering strictly to AGENTS.md Iron Rule 1 (Zero Game-Specific Hacks).

Audits declarative multi-outfit character atlases to guarantee:
  1. Per-variant value & anatomical readability (`ACTOR-LAYER-SEPARATION-01`) so alternate
     dark/stylized skins never collapse into single-value blobs.
  2. Animation & foot-baseline registration lock across outfits (`|foot_y_i - foot_y_j| <= 2 px`
     and identical cell/clip frame counts) so hot-swapping mid-action causes zero jitter.
  3. Anti-Placebo pairwise perceptual & silhouette distinctness (each pair differs meaningfully
     in OKLab space or silhouette, and the wardrobe includes true 3D silhouette variation).
  4. Multi-material ORM differentiation (distinct metal/low-porosity vs cloth/high-porosity
     clusters) when ORM maps are present.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple, Union

import numpy as np
from PIL import Image

VERIFIERS_DIR = Path(__file__).resolve().parent
if str(VERIFIERS_DIR) not in sys.path:
    sys.path.insert(0, str(VERIFIERS_DIR))

from actor_craft_and_airborne_gate import (
    _extract_cell_if_requested,
    _load_rgba,
    evaluate_actor_layer_separation,
)
from character_craft_and_raster_gate import (
    evaluate_focal_dominance,
    evaluate_pixel_cluster_integrity,
)
from oklch_palette_engine import rgb_to_oklab

GATE_ID = "ACTOR-WARDROBE-SWITCH-01"

ImageInput = Union[Path, str, np.ndarray, Image.Image]

DEFAULT_WARDROBE_THRESHOLDS: Dict[str, float] = {
    "min_variants": 2.0,
    "max_foot_baseline_drift_px": 2.0,
    "min_pair_oklab_delta_e": 0.055,
    "min_pair_silhouette_xor": 0.045,
    "min_max_silhouette_xor": 0.035,
    "strict_min_pair_silhouette_xor": 0.08,
    "strict_min_max_silhouette_xor": 0.15,
    "min_orm_b_spread": 0.22,
}


def _extract_idle_cell(
    source: ImageInput,
    cell_rect: Optional[Sequence[int]],
    atlas_meta: Optional[Dict[str, Any]],
) -> Tuple[np.ndarray, np.ndarray]:
    rgb, alpha = _load_rgba(source)
    rect = cell_rect
    if rect is None and isinstance(atlas_meta, dict):
        cw = int(atlas_meta.get("cell_w") or 0)
        ch = int(atlas_meta.get("cell_h") or 0)
        if cw > 0 and ch > 0 and (cw < rgb.shape[1] or ch < rgb.shape[0]):
            rect = [0, 0, cw, ch]
    rgb_c, alpha_c = _extract_cell_if_requested(rgb, alpha, rect)
    if alpha_c is None:
        alpha_c = np.full(rgb_c.shape[:2], 255, dtype=np.uint8)
    return rgb_c, alpha_c


def _clip_signature(atlas_meta: Dict[str, Any]) -> Dict[str, int]:
    anims = atlas_meta.get("animations") or {}
    sig: Dict[str, int] = {}
    if isinstance(anims, dict):
        for k, v in anims.items():
            if isinstance(v, dict):
                fc = int(v.get("frame_count") or len(v.get("frames") or []))
                sig[str(k)] = fc
    return sig


def evaluate_actor_wardrobe_variants(
    variants: Sequence[Dict[str, Any]],
    *,
    thresholds: Optional[Dict[str, float]] = None,
    strict_silhouette: bool = False,
) -> Dict[str, Any]:
    """
    `ACTOR-WARDROBE-SWITCH-01`:
    Audits `N >= 2` outfit variant bundles (`{"id", "albedo", "orm"?, "emission"?, "cell_rect"?, "atlas_meta"?}`).
    When `strict_silhouette=True` (or auto-enabled when any variant declares
    `atlas_meta.wardrobe_mode == "geometry_slots_v2"`), enforces hard per-pair silhouette
    XOR >= 0.08, max silhouette XOR >= 0.15 regardless of OKLab ΔE, plus per-variant G-1 & G-2.
    """
    th = dict(DEFAULT_WARDROBE_THRESHOLDS)
    if thresholds:
        th.update(thresholds)

    first_tpm = 48.0
    for v in variants:
        am = v.get("atlas_meta")
        if isinstance(am, dict) and am.get("texel_density_tpm") is not None:
            first_tpm = float(am.get("texel_density_tpm") or 48.0)
            break
    tpm_scale = max(1.0, first_tpm / 48.0)
    eff_max_drift = (
        float(th["max_foot_baseline_drift_px"])
        if (thresholds is not None and "max_foot_baseline_drift_px" in thresholds)
        else float(th["max_foot_baseline_drift_px"]) * tpm_scale
    )

    auto_strict = any(
        isinstance(v.get("atlas_meta"), dict) and v["atlas_meta"].get("wardrobe_mode") == "geometry_slots_v2"
        for v in variants
    )
    eff_strict = bool(strict_silhouette or auto_strict)

    violations: List[str] = []
    if len(variants) < int(th["min_variants"]):
        return {
            "gate": GATE_ID,
            "passed": False,
            "violations": [f"WARDROBE_INSUFFICIENT_VARIANTS:count={len(variants)} < {int(th['min_variants'])}"],
            "metrics": {"variant_count": len(variants), "strict_silhouette": eff_strict},
        }

    loaded: List[Dict[str, Any]] = []
    per_variant_metrics: Dict[str, Any] = {}
    foot_rows: List[int] = []
    ref_cell_shape: Optional[Tuple[int, int]] = None
    ref_clip_sig: Optional[Dict[str, int]] = None

    for idx, v in enumerate(variants):
        vid = str(v.get("id") or f"variant_{idx}")
        meta = v.get("atlas_meta") if isinstance(v.get("atlas_meta"), dict) else None
        rgb_c, alpha_c = _extract_idle_cell(v["albedo"], v.get("cell_rect"), meta)
        fg = alpha_c >= 128

        # 1. Per-variant ACTOR-LAYER-SEPARATION-01 check
        layer_res = evaluate_actor_layer_separation(
            np.dstack([rgb_c, alpha_c]),
            lit_mode=False,
        )
        if not layer_res["passed"]:
            violations.append(
                f"WARDROBE_VARIANT_LAYER_COLLAPSE:{vid} ({';'.join(layer_res['violations'])})"
            )

        # 2. Cell shape, clip frame count, and foot baseline row
        if ref_cell_shape is None:
            ref_cell_shape = (int(rgb_c.shape[0]), int(rgb_c.shape[1]))
        elif (int(rgb_c.shape[0]), int(rgb_c.shape[1])) != ref_cell_shape:
            violations.append(
                f"WARDROBE_BASELINE_DRIFT:cell_shape_mismatch({vid}={rgb_c.shape[:2]} != {ref_cell_shape})"
            )

        if meta is not None:
            sig = _clip_signature(meta)
            if sig:
                if ref_clip_sig is None:
                    ref_clip_sig = sig
                elif sig != ref_clip_sig:
                    violations.append(f"WARDROBE_BASELINE_DRIFT:clip_frame_mismatch({vid})")

        ys = np.where(np.any(fg, axis=1))[0]
        foot_y = int(ys[-1]) if ys.size > 0 else -1
        if foot_y >= 0:
            foot_rows.append(foot_y)

        # 3. Optional multi-material ORM porosity/metallic spread
        orm_b_spread: Optional[float] = None
        if v.get("orm") is not None:
            orm_rgb, _ = _extract_idle_cell(v["orm"], v.get("cell_rect"), meta)
            if orm_rgb.shape[:2] == fg.shape and np.any(fg):
                b_vals = orm_rgb[fg, 2].astype(np.float32) / 255.0
                orm_b_spread = float(np.percentile(b_vals, 90) - np.percentile(b_vals, 10))
                if orm_b_spread < th["min_orm_b_spread"]:
                    violations.append(
                        f"WARDROBE_FLAT_ORM_RESPONSE:{vid}:b_spread={orm_b_spread:.3f} < {th['min_orm_b_spread']:.2f}"
                    )

        lab = rgb_to_oklab(rgb_c.astype(np.float32))
        loaded.append({"id": vid, "rgb": rgb_c, "fg": fg, "lab": lab, "foot_y": foot_y})
        v_metric: Dict[str, Any] = {
            "layer_sep_passed": bool(layer_res["passed"]),
            "oklab_l_span": layer_res["metrics"].get("oklab_l_span"),
            "max_zone_delta": layer_res["metrics"].get("max_zone_oklab_delta"),
            "interior_median_l": layer_res["metrics"].get("interior_median_l"),
            "foot_baseline_y": foot_y,
            "foreground_pixels": int(np.sum(fg)),
            "orm_b_spread": round(orm_b_spread, 4) if orm_b_spread is not None else None,
        }

        if eff_strict:
            g1_res = evaluate_focal_dominance(
                v["albedo"],
                emission=v.get("emission"),
                orm=v.get("orm"),
                cell_rect=v.get("cell_rect"),
                atlas_meta=meta,
            )
            g2_res = evaluate_pixel_cluster_integrity(
                v["albedo"],
                cell_rect=v.get("cell_rect"),
                atlas_meta=meta,
                check_outline_mode=meta is not None,
            )
            v_metric["g1_focal_passed"] = bool(g1_res["passed"])
            v_metric["g1_focal_metrics"] = g1_res["metrics"]
            v_metric["g2_cluster_passed"] = bool(g2_res["passed"])
            v_metric["g2_cluster_metrics"] = g2_res["metrics"]
            if not g1_res["passed"]:
                violations.append(f"WARDROBE_VARIANT_G1_FOCAL_FAIL:{vid} ({';'.join(g1_res['violations'])})")
            if not g2_res["passed"]:
                violations.append(f"WARDROBE_VARIANT_G2_CLUSTER_FAIL:{vid} ({';'.join(g2_res['violations'])})")

        per_variant_metrics[vid] = v_metric

    # Foot baseline drift check across all variants
    baseline_drift_px = (max(foot_rows) - min(foot_rows)) if len(foot_rows) >= 2 else 0
    if baseline_drift_px > eff_max_drift:
        violations.append(
            f"WARDROBE_BASELINE_DRIFT:foot_drift={baseline_drift_px}px > {eff_max_drift:.1f}px"
        )

    # 4. Pairwise perceptual & silhouette distinctness
    pair_metrics: List[Dict[str, Any]] = []
    max_sil_xor = 0.0
    for i in range(len(loaded)):
        for j in range(i + 1, len(loaded)):
            a = loaded[i]
            b = loaded[j]
            if a["fg"].shape != b["fg"].shape:
                continue
            union = a["fg"] | b["fg"]
            inter = a["fg"] & b["fg"]
            xor = a["fg"] ^ b["fg"]
            u_cnt = max(1, int(np.sum(union)))
            sil_xor = float(np.sum(xor)) / float(u_cnt)
            max_sil_xor = max(max_sil_xor, sil_xor)

            if np.any(inter):
                d_lab = a["lab"][inter] - b["lab"][inter]
                inter_de = np.sqrt(np.sum(d_lab * d_lab, axis=-1))
                # Count non-overlapping silhouette pixels as strong perceptual difference (~0.35 OKLab)
                mean_de = float((np.sum(inter_de) + float(np.sum(xor)) * 0.35) / float(u_cnt))
            else:
                mean_de = 0.35

            pair_metrics.append({
                "pair": f"{a['id']}_vs_{b['id']}",
                "mean_oklab_delta_e": round(mean_de, 4),
                "silhouette_xor_ratio": round(sil_xor, 4),
            })
            if eff_strict:
                if sil_xor < th["strict_min_pair_silhouette_xor"]:
                    violations.append(
                        f"WARDROBE_STRICT_SILHOUETTE_COLLAPSE:{a['id']}_vs_{b['id']}"
                        f"(silXor={sil_xor:.4f} < {th['strict_min_pair_silhouette_xor']:.3f})"
                    )
            elif mean_de < th["min_pair_oklab_delta_e"] and sil_xor < th["min_pair_silhouette_xor"]:
                violations.append(
                    f"WARDROBE_PLACEBO_DUPLICATE:{a['id']}_vs_{b['id']}"
                    f"(deltaE={mean_de:.4f} < {th['min_pair_oklab_delta_e']:.3f}, "
                    f"silXor={sil_xor:.4f} < {th['min_pair_silhouette_xor']:.3f})"
                )

    req_max_xor = th["strict_min_max_silhouette_xor"] if eff_strict else th["min_max_silhouette_xor"]
    if pair_metrics and max_sil_xor < req_max_xor:
        violations.append(
            f"WARDROBE_NO_SILHOUETTE_VARIETY:max_silhouette_xor={max_sil_xor:.4f} < {req_max_xor:.3f}"
        )

    return {
        "gate": GATE_ID,
        "passed": len(violations) == 0,
        "violations": violations,
        "metrics": {
            "strict_silhouette": eff_strict,
            "texel_density_tpm": first_tpm,
            "tpm_scale": round(tpm_scale, 4),
            "effective_max_foot_baseline_drift_px": round(eff_max_drift, 2),
            "variant_count": len(variants),
            "foot_baseline_drift_px": int(baseline_drift_px),
            "max_silhouette_xor_ratio": round(max_sil_xor, 4),
            "variants": per_variant_metrics,
            "pairs": pair_metrics,
        },
    }


def evaluate_wardrobe_from_atlas_json(
    primary_atlas_json: Union[Path, str],
    *,
    thresholds: Optional[Dict[str, float]] = None,
    strict_silhouette: bool = False,
) -> Dict[str, Any]:
    atlas_path = Path(primary_atlas_json).resolve()
    root_dir = atlas_path.parent
    primary_meta = json.loads(atlas_path.read_text(encoding="utf-8"))
    outfits_entries = primary_meta.get("outfits") or []
    variants: List[Dict[str, Any]] = []

    for entry in outfits_entries:
        oid = str(entry.get("id") or "default")
        sub_json_name = entry.get("atlas_json")
        sub_meta = primary_meta
        if sub_json_name and (root_dir / sub_json_name).is_file():
            sub_meta = json.loads((root_dir / sub_json_name).read_text(encoding="utf-8"))
        files = entry.get("files") or sub_meta.get("files") or {}
        alb_file = files.get("albedo")
        orm_file = files.get("orm")
        emi_file = files.get("emission")
        if not alb_file:
            continue
        item: Dict[str, Any] = {
            "id": oid,
            "albedo": root_dir / alb_file,
            "atlas_meta": sub_meta,
        }
        if orm_file and (root_dir / orm_file).is_file():
            item["orm"] = root_dir / orm_file
        if emi_file and (root_dir / emi_file).is_file():
            item["emission"] = root_dir / emi_file
        variants.append(item)

    return evaluate_actor_wardrobe_variants(
        variants,
        thresholds=thresholds,
        strict_silhouette=strict_silhouette,
    )


def main() -> int:
    ap = argparse.ArgumentParser(description="LUDUS-HARNESS v8.1 Multi-Outfit Actor Wardrobe Gate")
    ap.add_argument("--atlas-json", required=True, help="Primary multi-outfit *_atlas.json manifest")
    ap.add_argument(
        "--strict-silhouette",
        action="store_true",
        help="Enforce strict per-pair silhouette XOR >= 0.08, max >= 0.15, and per-variant G-1/G-2",
    )
    args = ap.parse_args()
    res = evaluate_wardrobe_from_atlas_json(args.atlas_json, strict_silhouette=args.strict_silhouette)
    print(json.dumps(res, indent=2, ensure_ascii=False))
    return 0 if res["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
