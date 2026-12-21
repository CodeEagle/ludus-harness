#!/usr/bin/env python3
"""
LUDUS-HARNESS v7.8 — Universal Actor Clothing Layer Separation & Airborne Arc Phase Gate
(`verifiers/actor_craft_and_airborne_gate.py`)

100% game-agnostic, genre-agnostic, name-agnostic, pure NumPy + Pillow verifier adhering
strictly to AGENTS.md Iron Rule 1 (Zero Game-Specific Hacks).

Two orthogonal first-principles craft sub-gates:

  1. `ACTOR-LAYER-SEPARATION-01` (`evaluate_actor_layer_separation`):
     Grounded in Bruce Block (*The Visual Story*) value-structure separation and pixel-art
     silhouette/plane readability. Audits an actor RGBA sprite cell or lit in-engine actor
     crop in perceptual OKLab space to ensure:
       - Multi-tier value separation (`p90(L) - p15(L)`), preventing single-value dark blobs;
       - Vertical anatomical band differentiation (upper / mid / lower body bands exhibit
         distinct median OKLab `(L, a, b)` centroids);
       - Interior plane coherence (strictly eroded interior pixels are readable planes, not
         black-crushed interiors laced with bright wireframe edge noise).

  2. `AIRBORNE-ARC-PHASE-01` (`evaluate_airborne_arc_phase`):
     Grounded in Richard Williams (*The Animator's Survival Kit*) and Steve Swink (*Game Feel*).
     Audits declarative character specs (`ludus.character_spec.v1`) and optional runtime
     airborne `(vy, clip, frameIndex)` telemetry traces to verify:
       - Multi-phase ascent arc (`>= 4` distinct ascent poses with genuine joint progression);
       - Clear silhouette/posture differentiation between ascent and descent clips;
       - Weighted, non-collapsing landing COM absorption (`-0.26m <= min_com <= -0.04m`);
       - Velocity-synchronized runtime playback (ascent frames span the full `vy > 0` arc
         without freezing on the final frame while still rising rapidly).
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple, Union

import numpy as np
from PIL import Image

VERIFIERS_DIR = Path(__file__).resolve().parent
if str(VERIFIERS_DIR) not in sys.path:
    sys.path.insert(0, str(VERIFIERS_DIR))

from oklch_palette_engine import rgb_to_oklab

GATE_ID = "ACTOR-CRAFT-AND-AIRBORNE-01"
SUBGATE_ID_LAYER_SEP = "ACTOR-LAYER-SEPARATION-01"
SUBGATE_ID_AIRBORNE = "AIRBORNE-ARC-PHASE-01"

ImageInput = Union[Path, str, np.ndarray, Image.Image]

ASCENT_TOKENS = ("jump", "leap", "launch", "airborne", "ascend", "rise")
DESCENT_TOKENS = ("fall", "descend", "drop", "glide", "air")
LAND_TOKENS = ("land", "touchdown", "impact_land", "absorb")

DEFAULT_LAYER_THRESHOLDS: Dict[str, float] = {
    "min_oklab_l_span": 0.24,
    "min_zone_oklab_delta": 0.10,
    "min_interior_median_l": 0.24,
    "max_wireframe_crush_ratio": 3.8,
    "min_foreground_pixels": 40.0,
}

DEFAULT_LIT_LAYER_THRESHOLDS: Dict[str, float] = {
    "min_oklab_l_span": 0.16,
    "min_zone_oklab_delta": 0.075,
    "min_interior_median_l": 0.18,
    "max_wireframe_crush_ratio": 4.2,
    "min_foreground_pixels": 30.0,
}

DEFAULT_AIRBORNE_THRESHOLDS: Dict[str, float] = {
    "min_ascent_frames": 4.0,
    "min_ascent_joint_span_deg": 25.0,
    "min_ascent_vs_descent_delta_deg": 14.0,
    "min_land_com_drop_m": 0.04,
    "max_land_com_drop_m": 0.26,
    "min_runtime_frame_coverage": 0.70,
    "max_early_saturation_vy_frac": 0.35,
}


def _load_rgba(source: ImageInput) -> Tuple[np.ndarray, Optional[np.ndarray]]:
    """Load an image into contiguous `(rgb_u8, alpha_u8_or_none)`."""
    if isinstance(source, np.ndarray):
        arr = source
        if arr.ndim == 2:
            rgb = np.repeat(arr[:, :, None], 3, axis=-1)
            return np.ascontiguousarray(np.clip(rgb, 0, 255).astype(np.uint8)), None
        if arr.ndim == 3 and arr.shape[2] == 4:
            return (
                np.ascontiguousarray(np.clip(arr[:, :, :3], 0, 255).astype(np.uint8)),
                np.ascontiguousarray(np.clip(arr[:, :, 3], 0, 255).astype(np.uint8)),
            )
        if arr.ndim == 3 and arr.shape[2] >= 3:
            return np.ascontiguousarray(np.clip(arr[:, :, :3], 0, 255).astype(np.uint8)), None
        raise ValueError(f"Unsupported array shape: {arr.shape}")
    im = source if isinstance(source, Image.Image) else Image.open(Path(source))
    if "A" in im.getbands():
        rgba = np.asarray(im.convert("RGBA"), dtype=np.uint8)
        return np.ascontiguousarray(rgba[:, :, :3]), np.ascontiguousarray(rgba[:, :, 3])
    return np.ascontiguousarray(np.asarray(im.convert("RGB"), dtype=np.uint8)), None


def _erode_binary_mask(mask: np.ndarray, iterations: int = 1) -> np.ndarray:
    """Pure-NumPy 4-connected binary erosion (no scipy dependency)."""
    cur = mask.astype(bool, copy=True)
    for _ in range(max(0, iterations)):
        if cur.shape[0] < 3 or cur.shape[1] < 3:
            return np.zeros_like(cur)
        nxt = np.zeros_like(cur)
        nxt[1:-1, 1:-1] = (
            cur[1:-1, 1:-1]
            & cur[:-2, 1:-1]
            & cur[2:, 1:-1]
            & cur[1:-1, :-2]
            & cur[1:-1, 2:]
        )
        cur = nxt
    return cur


def _extract_cell_if_requested(
    rgb: np.ndarray,
    alpha: Optional[np.ndarray],
    cell_rect: Optional[Sequence[int]],
) -> Tuple[np.ndarray, Optional[np.ndarray]]:
    if cell_rect is None:
        return rgb, alpha
    x, y, w, h = [int(v) for v in cell_rect]
    x0 = max(0, min(rgb.shape[1] - 1, x))
    y0 = max(0, min(rgb.shape[0] - 1, y))
    x1 = max(x0 + 1, min(rgb.shape[1], x + w))
    y1 = max(y0 + 1, min(rgb.shape[0], y + h))
    return rgb[y0:y1, x0:x1, :], (alpha[y0:y1, x0:x1] if alpha is not None else None)


def evaluate_actor_layer_separation(
    image: ImageInput,
    *,
    cell_rect: Optional[Sequence[int]] = None,
    alpha_mask: Optional[np.ndarray] = None,
    lit_mode: bool = False,
    thresholds: Optional[Dict[str, float]] = None,
) -> Dict[str, Any]:
    """
    `ACTOR-LAYER-SEPARATION-01`:
    Audits perceptual OKLab layer separation & interior coherence on an actor sprite cell
    or lit actor crop.
    """
    th = dict(DEFAULT_LIT_LAYER_THRESHOLDS if lit_mode else DEFAULT_LAYER_THRESHOLDS)
    if thresholds:
        th.update(thresholds)

    rgb, alpha = _load_rgba(image)
    rgb, alpha = _extract_cell_if_requested(rgb, alpha, cell_rect)

    if alpha_mask is not None:
        fg_mask = np.asarray(alpha_mask, dtype=bool)
        if fg_mask.shape != rgb.shape[:2]:
            raise ValueError(f"alpha_mask shape {fg_mask.shape} != image shape {rgb.shape[:2]}")
    elif alpha is not None:
        fg_mask = alpha >= 128
    else:
        # Fallback for unmasked RGB crops: exclude pure near-black letterbox/bg corners
        fg_mask = np.max(rgb, axis=-1) > 4

    fg_count = int(np.sum(fg_mask))
    if fg_count < int(th["min_foreground_pixels"]):
        return {
            "gate": SUBGATE_ID_LAYER_SEP,
            "passed": False,
            "violations": [f"ACTOR_INSUFFICIENT_FOREGROUND_PIXELS:{fg_count}"],
            "metrics": {"foreground_pixels": fg_count},
        }

    ys, xs = np.where(fg_mask)
    y_min, y_max = int(ys.min()), int(ys.max())
    x_min, x_max = int(xs.min()), int(xs.max())
    crop_rgb = rgb[y_min : y_max + 1, x_min : x_max + 1, :]
    crop_mask = fg_mask[y_min : y_max + 1, x_min : x_max + 1]

    # Convert to perceptual OKLab `(L, a, b)` (rgb_to_oklab expects 0..255 sRGB uint8/float)
    oklab = rgb_to_oklab(crop_rgb)
    fg_lab = oklab[crop_mask]
    fg_l = fg_lab[:, 0]

    # Strict interior pixels (eroded by 1-2px so outer 1px outline/rim does not mask a dark interior blob)
    eroded_2 = _erode_binary_mask(crop_mask, iterations=2)
    eroded_1 = _erode_binary_mask(crop_mask, iterations=1)
    interior_mask = eroded_2 if int(np.sum(eroded_2)) >= 20 else (eroded_1 if int(np.sum(eroded_1)) >= 12 else crop_mask)
    int_lab = oklab[interior_mask]
    int_l = int_lab[:, 0]

    l_p15 = float(np.percentile(int_l, 15))
    l_p50 = float(np.percentile(int_l, 50))
    l_p90 = float(np.percentile(int_l, 90))
    l_p95_all = float(np.percentile(fg_l, 95))
    l_span = l_p90 - l_p15
    wireframe_ratio = l_p95_all / max(l_p50, 0.015)

    # Vertical 3-band anatomical differentiation (upper 0..28%, mid 28..62%, lower 62..100%)
    bh = crop_mask.shape[0]
    b1 = max(1, int(round(bh * 0.28)))
    b2 = max(b1 + 1, int(round(bh * 0.62)))
    band_slices = [slice(0, b1), slice(b1, b2), slice(b2, bh)]
    band_centroids: List[np.ndarray] = []
    band_medians_l: List[Optional[float]] = []
    for sl in band_slices:
        bm = interior_mask[sl, :]
        if int(np.sum(bm)) < 4:
            bm = crop_mask[sl, :]
        if int(np.sum(bm)) >= 4:
            blab = oklab[sl, :, :][bm]
            med = np.median(blab, axis=0)
            band_centroids.append(med)
            band_medians_l.append(round(float(med[0]), 4))
        else:
            band_medians_l.append(None)

    max_zone_de = 0.0
    for i in range(len(band_centroids)):
        for j in range(i + 1, len(band_centroids)):
            de = float(np.linalg.norm(band_centroids[i] - band_centroids[j]))
            if de > max_zone_de:
                max_zone_de = de

    violations: List[str] = []
    if l_span < th["min_oklab_l_span"]:
        violations.append(
            f"ACTOR_FLAT_VALUE_BLOB:oklab_l_span={l_span:.4f} < {th['min_oklab_l_span']:.4f}"
        )
    if max_zone_de < th["min_zone_oklab_delta"]:
        violations.append(
            f"ACTOR_UNIFORM_BODY_ZONES:max_zone_de={max_zone_de:.4f} < {th['min_zone_oklab_delta']:.4f}"
        )
    if l_p50 < th["min_interior_median_l"]:
        violations.append(
            f"ACTOR_CRUSHED_DARK_INTERIOR:interior_median_l={l_p50:.4f} < {th['min_interior_median_l']:.4f}"
        )
    if l_p50 < 0.20 and l_p95_all > 0.55 and wireframe_ratio > th["max_wireframe_crush_ratio"]:
        violations.append(
            f"ACTOR_WIREFRAME_RIM_NOISE:ratio={wireframe_ratio:.2f} > {th['max_wireframe_crush_ratio']:.2f}"
        )

    return {
        "gate": SUBGATE_ID_LAYER_SEP,
        "passed": len(violations) == 0,
        "violations": violations,
        "metrics": {
            "foreground_pixels": fg_count,
            "interior_pixels": int(np.sum(interior_mask)),
            "bbox_wh": [int(x_max - x_min + 1), int(y_max - y_min + 1)],
            "interior_l_p15": round(l_p15, 4),
            "interior_median_l": round(l_p50, 4),
            "interior_l_p90": round(l_p90, 4),
            "oklab_l_span": round(l_span, 4),
            "all_l_p95": round(l_p95_all, 4),
            "wireframe_ratio": round(wireframe_ratio, 3),
            "zone_medians_l": band_medians_l,
            "max_zone_oklab_de": round(max_zone_de, 4),
        },
    }


def _find_clip_by_tokens(
    animations: Sequence[Dict[str, Any]],
    tokens: Sequence[str],
    *,
    prefer_loop: Optional[bool] = None,
) -> Optional[Dict[str, Any]]:
    candidates: List[Dict[str, Any]] = []
    for a in animations:
        if not isinstance(a, dict):
            continue
        name = str(a.get("name") or "").strip().lower()
        role = str(a.get("role") or "").strip().lower()
        if any(tok == name or tok in name or tok == role for tok in tokens):
            candidates.append(a)
    if not candidates:
        return None
    if prefer_loop is not None:
        for c in candidates:
            if bool(c.get("loop", False)) == prefer_loop:
                return c
    return candidates[0]


def _mean_pose_dict(frames: Sequence[Dict[str, Any]]) -> Dict[str, float]:
    acc: Dict[str, List[float]] = {}
    for fr in frames:
        pose = fr.get("pose") or {}
        if not isinstance(pose, dict):
            continue
        for k, v in pose.items():
            if ".rot_" in k and not k.startswith("root."):
                acc.setdefault(k, []).append(float(v))
    return {k: sum(vs) / len(vs) for k, vs in acc.items() if vs}


def _extract_root_up_series(frames: Sequence[Dict[str, Any]]) -> List[float]:
    vals: List[float] = []
    for fr in frames:
        pose = fr.get("pose") or {}
        if not isinstance(pose, dict):
            vals.append(0.0)
            continue
        val = pose.get("root.loc_z")
        if val is None:
            val = pose.get("root.loc_y")
        vals.append(float(val) if val is not None else 0.0)
    return vals


def evaluate_airborne_arc_phase(
    spec: Dict[str, Any],
    *,
    runtime_trace: Optional[Sequence[Dict[str, Any]]] = None,
    thresholds: Optional[Dict[str, float]] = None,
) -> Dict[str, Any]:
    """
    `AIRBORNE-ARC-PHASE-01`:
    Audits jump/fall/land pose progression, ascent-vs-descent silhouette distinction,
    landing COM absorption bounds, and optional runtime `(vy, clip, frameIndex)` sync.
    """
    th = dict(DEFAULT_AIRBORNE_THRESHOLDS)
    if thresholds:
        th.update(thresholds)

    animations = spec.get("animations") or []
    if not isinstance(animations, list):
        return {
            "gate": SUBGATE_ID_AIRBORNE,
            "passed": False,
            "violations": ["AIRBORNE_INVALID_SPEC"],
            "metrics": {},
        }

    ascent_clip = _find_clip_by_tokens(animations, ASCENT_TOKENS, prefer_loop=False)
    descent_clip = _find_clip_by_tokens(animations, DESCENT_TOKENS, prefer_loop=True)
    if descent_clip is ascent_clip:
        descent_clip = None
    land_clip = _find_clip_by_tokens(animations, LAND_TOKENS, prefer_loop=False)

    violations: List[str] = []
    metrics: Dict[str, Any] = {
        "ascent_clip": ascent_clip.get("name") if ascent_clip else None,
        "descent_clip": descent_clip.get("name") if descent_clip else None,
        "land_clip": land_clip.get("name") if land_clip else None,
    }

    # 1. Ascent pose progression
    if ascent_clip is not None:
        a_frames = ascent_clip.get("frames") or []
        n_ascent = len(a_frames)
        metrics["ascent_frame_count"] = n_ascent
        if n_ascent < int(th["min_ascent_frames"]):
            violations.append(
                f"AIRBORNE_UNDER_SAMPLED_ASCENT:frames={n_ascent} < {int(th['min_ascent_frames'])}"
            )
        rot_keys: set[str] = set()
        for fr in a_frames:
            for k in (fr.get("pose") or {}):
                if ".rot_" in k and not k.startswith("root."):
                    rot_keys.add(k)
        max_joint_span = 0.0
        total_joint_span = 0.0
        for k in sorted(rot_keys):
            seq = [float((fr.get("pose") or {}).get(k, 0.0)) for fr in a_frames]
            if len(seq) >= 2:
                rng = max(seq) - min(seq)
                total_joint_span += rng
                max_joint_span = max(max_joint_span, rng)
        mean_joint_span = total_joint_span / max(1, len(rot_keys))
        metrics["ascent_max_joint_span_deg"] = round(max_joint_span, 2)
        metrics["ascent_mean_joint_span_deg"] = round(mean_joint_span, 2)
        if max_joint_span < th["min_ascent_joint_span_deg"]:
            violations.append(
                f"AIRBORNE_STATIC_ASCENT_POSE:max_joint_span={max_joint_span:.1f}deg < {th['min_ascent_joint_span_deg']:.1f}deg"
            )
    else:
        violations.append("AIRBORNE_MISSING_ASCENT_CLIP")

    # 2. Ascent vs descent silhouette differentiation
    if ascent_clip is not None and descent_clip is not None:
        mean_a = _mean_pose_dict(ascent_clip.get("frames") or [])
        mean_d = _mean_pose_dict(descent_clip.get("frames") or [])
        shared = sorted(set(mean_a.keys()) & set(mean_d.keys()))
        if shared:
            diffs = [abs(mean_a[k] - mean_d[k]) for k in shared]
            # Focus on the top-6 most expressive limb/head joints (avoids dilution from static weapon pivots)
            top_diffs = sorted(diffs, reverse=True)[: min(6, len(diffs))]
            ascent_descent_delta = sum(top_diffs) / max(1, len(top_diffs))
            metrics["ascent_vs_descent_top6_delta_deg"] = round(ascent_descent_delta, 2)
            if ascent_descent_delta < th["min_ascent_vs_descent_delta_deg"]:
                violations.append(
                    f"AIRBORNE_IDENTICAL_ASCENT_DESCENT:top6_delta={ascent_descent_delta:.1f}deg < {th['min_ascent_vs_descent_delta_deg']:.1f}deg"
                )

    # 3. Landing COM absorption bounds
    if land_clip is not None:
        l_frames = land_clip.get("frames") or []
        com_series = _extract_root_up_series(l_frames)
        min_com = min(com_series) if com_series else 0.0
        drop_mag = -min_com
        metrics["land_min_com_m"] = round(min_com, 4)
        if drop_mag < th["min_land_com_drop_m"]:
            violations.append(
                f"AIRBORNE_STIFF_LANDING:drop={drop_mag:.4f}m < {th['min_land_com_drop_m']:.4f}m"
            )
        elif drop_mag > th["max_land_com_drop_m"]:
            violations.append(
                f"AIRBORNE_OVERCOLLAPSED_LANDING:drop={drop_mag:.4f}m > {th['max_land_com_drop_m']:.4f}m"
            )

    # 4. Optional runtime `(vy, clip, frameIndex)` velocity-phase synchronization check
    if runtime_trace is not None and ascent_clip is not None:
        a_name = str(ascent_clip.get("name") or "")
        n_ascent = max(1, len(ascent_clip.get("frames") or []))
        ascent_samples = [
            s for s in runtime_trace
            if isinstance(s, dict) and str(s.get("clip") or "") == a_name and float(s.get("vy", 0.0)) > 0.0
        ]
        metrics["runtime_ascent_samples"] = len(ascent_samples)
        if len(ascent_samples) >= 4:
            vy_peak = max(float(s["vy"]) for s in ascent_samples)
            unique_frames = sorted({int(s.get("frameIndex", 0)) for s in ascent_samples})
            coverage = len(unique_frames) / float(n_ascent)
            last_idx = n_ascent - 1
            early_last_vys = [
                float(s["vy"]) for s in ascent_samples if int(s.get("frameIndex", 0)) >= last_idx
            ]
            max_last_frame_vy_frac = (max(early_last_vys) / max(vy_peak, 1e-4)) if early_last_vys else 0.0
            metrics["runtime_ascent_unique_frames"] = unique_frames
            metrics["runtime_ascent_coverage"] = round(coverage, 3)
            metrics["runtime_max_last_frame_vy_frac"] = round(max_last_frame_vy_frac, 3)
            if coverage < th["min_runtime_frame_coverage"]:
                violations.append(
                    f"AIRBORNE_RUNTIME_LOW_FRAME_COVERAGE:{coverage:.2f} < {th['min_runtime_frame_coverage']:.2f}"
                )
            if max_last_frame_vy_frac > th["max_early_saturation_vy_frac"]:
                violations.append(
                    f"AIRBORNE_PREMATURE_ASCENT_FREEZE:last_frame_vy_frac={max_last_frame_vy_frac:.2f} > {th['max_early_saturation_vy_frac']:.2f}"
                )

    return {
        "gate": SUBGATE_ID_AIRBORNE,
        "passed": len(violations) == 0,
        "violations": violations,
        "metrics": metrics,
    }


def main() -> int:
    ap = argparse.ArgumentParser(description="LUDUS-HARNESS v7.8 Actor Craft & Airborne Arc Gate")
    ap.add_argument("--spec", type=str, help="Path to *.character.json spec")
    ap.add_argument("--sprite", type=str, help="Path to baked actor *_albedo.png or lit actor crop")
    ap.add_argument("--atlas-json", type=str, help="Optional *_atlas.json to audit idle[0] cell automatically")
    ap.add_argument("--trace-json", type=str, help="Optional runtime airborne trace JSON array")
    ap.add_argument("--lit", action="store_true", help="Use lit nocturnal thresholds for sprite/crop audit")
    args = ap.parse_args()

    results: Dict[str, Any] = {"gate": GATE_ID, "subgates": {}}
    all_passed = True

    if args.sprite:
        rect = None
        if args.atlas_json:
            atlas = json.loads(Path(args.atlas_json).read_text(encoding="utf-8"))
            anims = atlas.get("animations") or {}
            first_clip = anims.get("idle") or (next(iter(anims.values())) if anims else None)
            if first_clip and first_clip.get("frames"):
                rect = first_clip["frames"][0].get("rect")
        res_layer = evaluate_actor_layer_separation(args.sprite, cell_rect=rect, lit_mode=args.lit)
        results["subgates"][SUBGATE_ID_LAYER_SEP] = res_layer
        all_passed = all_passed and bool(res_layer["passed"])

    if args.spec:
        spec = json.loads(Path(args.spec).read_text(encoding="utf-8"))
        trace = json.loads(Path(args.trace_json).read_text(encoding="utf-8")) if args.trace_json else None
        res_air = evaluate_airborne_arc_phase(spec, runtime_trace=trace)
        results["subgates"][SUBGATE_ID_AIRBORNE] = res_air
        all_passed = all_passed and bool(res_air["passed"])

    results["passed"] = all_passed
    print(json.dumps(results, indent=2, ensure_ascii=False))
    return 0 if all_passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
