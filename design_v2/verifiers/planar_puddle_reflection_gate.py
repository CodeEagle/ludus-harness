#!/usr/bin/env python3
"""
LUDUS-HARNESS v8.3 — Universal Planar Puddle & Wet-Ground Mirror Reflection Gate
(`verifiers/planar_puddle_reflection_gate.py`, Gate ID: `PLANAR-PUDDLE-REFLECTION-01`)

100% game-agnostic, genre-agnostic, pure Python + NumPy + Pillow verifier adhering
strictly to AGENTS.md Iron Rule 1 (Zero Game-Specific Hacks).

Compares a pair of matched frames captured with planar reflection enabled (`refl_on`)
vs disabled (`refl_off`) inside a normalized ground/puddle ROI `ground_band = (u0, v0, u1, v1)`:
  - `ground_mean_delta`: mean per-pixel normalized RGB Euclidean delta across the ROI;
  - `puddle_p95_delta`: 95th-percentile normalized RGB delta (verifies bright mirrored
    neon/signage/character reflections inside wet puddle zones);
  - `active_mirror_pixel_ratio`: fraction of ground-band pixels whose normalized RGB delta
    meets or exceeds `active_pixel_delta_threshold` (verifies spatial mirror coverage and
    prevents placebo single-pixel specular tricks).
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple, Union

import numpy as np
from PIL import Image

GATE_ID = "PLANAR-PUDDLE-REFLECTION-01"

ImageInput = Union[Path, str, np.ndarray, Image.Image]

DEFAULT_THRESHOLDS: Dict[str, float] = {
    "min_ground_mean_delta": 0.012,
    "min_puddle_p95_delta": 0.045,
    "min_active_mirror_ratio": 0.08,
    "active_pixel_delta_threshold": 0.025,
}


def _load_rgb(source: ImageInput) -> np.ndarray:
    if isinstance(source, np.ndarray):
        arr = source
        if arr.ndim == 2:
            return np.repeat(arr[:, :, None], 3, axis=-1).astype(np.uint8)
        return np.ascontiguousarray(arr[:, :, :3].astype(np.uint8))
    im = source if isinstance(source, Image.Image) else Image.open(Path(source))
    return np.ascontiguousarray(np.asarray(im.convert("RGB"), dtype=np.uint8))


def _parse_ground_band(raw: str) -> Tuple[float, float, float, float]:
    parts = [float(p.strip()) for p in raw.split(",")]
    if len(parts) != 4:
        raise ValueError(f"--ground-band expects 4 comma-separated floats u0,v0,u1,v1; got {raw!r}")
    return (parts[0], parts[1], parts[2], parts[3])


def evaluate_planar_puddle_reflection(
    refl_on: ImageInput,
    refl_off: ImageInput,
    *,
    ground_band: Sequence[float] = (0.15, 0.64, 0.85, 0.90),
    thresholds: Optional[Dict[str, float]] = None,
) -> Dict[str, Any]:
    """
    `PLANAR-PUDDLE-REFLECTION-01`:
    Verifies real planar reflection signal inside normalized `ground_band = (u0, v0, u1, v1)`
    by contrasting `refl_on` vs `refl_off` captures.
    """
    th = dict(DEFAULT_THRESHOLDS)
    if thresholds:
        th.update(thresholds)

    rgb_on = _load_rgb(refl_on)
    rgb_off = _load_rgb(refl_off)

    if rgb_on.shape[:2] != rgb_off.shape[:2]:
        return {
            "gate": GATE_ID,
            "passed": False,
            "violations": [
                f"PUDDLE_DIMENSION_MISMATCH:refl_on={rgb_on.shape[1]}x{rgb_on.shape[0]} "
                f"!= refl_off={rgb_off.shape[1]}x{rgb_off.shape[0]}"
            ],
            "metrics": {
                "refl_on_wh": [int(rgb_on.shape[1]), int(rgb_on.shape[0])],
                "refl_off_wh": [int(rgb_off.shape[1]), int(rgb_off.shape[0])],
            },
        }

    if len(ground_band) != 4:
        return {
            "gate": GATE_ID,
            "passed": False,
            "violations": [f"PUDDLE_INVALID_GROUND_BAND:{list(ground_band)}"],
            "metrics": {},
        }

    u0, v0, u1, v1 = [float(v) for v in ground_band]
    if not (0.0 <= u0 < u1 <= 1.0 and 0.0 <= v0 < v1 <= 1.0):
        return {
            "gate": GATE_ID,
            "passed": False,
            "violations": [f"PUDDLE_INVALID_GROUND_BAND:{[u0, v0, u1, v1]}"],
            "metrics": {},
        }

    h, w = int(rgb_on.shape[0]), int(rgb_on.shape[1])
    x0 = max(0, min(w - 1, int(round(u0 * w))))
    x1 = max(x0 + 1, min(w, int(round(u1 * w))))
    y0 = max(0, min(h - 1, int(round(v0 * h))))
    y1 = max(y0 + 1, min(h, int(round(v1 * h))))

    crop_on = rgb_on[y0:y1, x0:x1, :].astype(np.float32)
    crop_off = rgb_off[y0:y1, x0:x1, :].astype(np.float32)

    # Normalized per-pixel Euclidean RGB difference in [0, sqrt(3)]
    delta = np.linalg.norm(crop_on - crop_off, axis=-1) / 255.0

    ground_mean_delta = float(np.mean(delta))
    puddle_p95_delta = float(np.percentile(delta, 95))
    puddle_max_delta = float(np.max(delta))
    active_thresh = float(th["active_pixel_delta_threshold"])
    active_mirror_ratio = float(np.mean(delta >= active_thresh))

    violations: List[str] = []
    if ground_mean_delta < th["min_ground_mean_delta"]:
        violations.append(
            f"PUDDLE_WEAK_GROUND_MEAN_DELTA:{ground_mean_delta:.4f} < {th['min_ground_mean_delta']:.4f}"
        )
    if puddle_p95_delta < th["min_puddle_p95_delta"]:
        violations.append(
            f"PUDDLE_WEAK_P95_MIRROR_DELTA:{puddle_p95_delta:.4f} < {th['min_puddle_p95_delta']:.4f}"
        )
    if active_mirror_ratio < th["min_active_mirror_ratio"]:
        violations.append(
            f"PUDDLE_INSUFFICIENT_MIRROR_COVERAGE:{active_mirror_ratio:.4f} < {th['min_active_mirror_ratio']:.4f}"
        )

    return {
        "gate": GATE_ID,
        "passed": len(violations) == 0,
        "violations": violations,
        "metrics": {
            "image_wh": [w, h],
            "ground_band_uv": [round(u0, 4), round(v0, 4), round(u1, 4), round(v1, 4)],
            "ground_band_px": [x0, y0, x1 - x0, y1 - y0],
            "ground_mean_delta": round(ground_mean_delta, 5),
            "puddle_p95_delta": round(puddle_p95_delta, 5),
            "puddle_max_delta": round(puddle_max_delta, 5),
            "active_pixel_delta_threshold": round(active_thresh, 5),
            "active_mirror_pixel_ratio": round(active_mirror_ratio, 5),
        },
    }


def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="LUDUS-HARNESS v8.3 Planar Puddle Reflection Gate")
    ap.add_argument("--refl-on", required=True, help="Screenshot with planar puddle reflection enabled")
    ap.add_argument("--refl-off", required=True, help="Matched screenshot with planar reflection disabled")
    ap.add_argument(
        "--ground-band",
        default="0.15,0.64,0.85,0.90",
        help="Normalized ground/puddle ROI as u0,v0,u1,v1 (default: 0.15,0.64,0.85,0.90)",
    )
    args = ap.parse_args(argv)

    band = _parse_ground_band(args.ground_band)
    res = evaluate_planar_puddle_reflection(args.refl_on, args.refl_off, ground_band=band)
    print(json.dumps(res, indent=2, ensure_ascii=False))
    return 0 if res["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
