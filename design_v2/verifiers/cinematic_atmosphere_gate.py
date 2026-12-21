#!/usr/bin/env python3
"""
LUDUS-HARNESS v8.5 — Universal Cinematic Atmosphere & Halation Gate
(`verifiers/cinematic_atmosphere_gate.py`, Gate ID: `CINEMATIC-ATMOSPHERE-HALATION-01`)

100% game-agnostic, genre-agnostic, pure Python + NumPy + Pillow verifier
adhering strictly to AGENTS.md Iron Rule 1 (Zero Game-Specific Hacks).

Auto-detects and excludes uniform top/bottom cinema letterbox bars (<= 12% height per
edge with row luminance std < 0.015), then audits 3 universal cinematic rendering metrics:
  1. Anti-Dead-Black Silhouette Crush:
       Largest 4-connected contiguous region of pitch-black pixels (`luma < 0.012`)
       must cover `<= 0.14` of the active frame area (`max_dead_black_blob_ratio <= 0.14`).
  2. Highlight Chromatic Halation Roll-Off:
       Around bright emitter cores (`luma > 0.84`, when present `>= 40px`), the 2..6px
       Euclidean dilated halo ring must exhibit smooth energy roll-off
       (`halo_to_core_luma_ratio >= 0.20`) and chromatic retention
       (`halo_mean_chroma >= 0.04`) instead of harsh clipped white aliasing.
  3. Atmospheric Luminance Span:
       `p95(luma) - p05(luma) >= 0.30` (rich dynamic range without muddy grey wash).
  4. Native-HD Gradient Parity Ratio:
       `native_hd_gradient_parity_ratio >= 0.72` (phase-invariant min(even, odd)/max(even, odd)
       adjacent-pixel luma gradient ratio across X & Y; automatically catches 2x2 nearest-upscaled
       low-res framebuffers while passing Hybrid Native-HD lighting/water/volumetrics/DoF).
"""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple, Union

import numpy as np
from PIL import Image

GATE_ID = "CINEMATIC-ATMOSPHERE-HALATION-01"
LENS_WEATHER_GATE_ID = "CAMERA-LENS-WEATHER-OPTICS-01"

ImageInput = Union[Path, str, np.ndarray, Image.Image]

DEFAULT_THRESHOLDS: Dict[str, float] = {
    "letterbox_max_edge_ratio": 0.12,
    "letterbox_row_std_max": 0.015,
    "dead_black_luma_threshold": 0.012,
    "max_dead_black_blob_ratio": 0.14,
    "emitter_core_luma_threshold": 0.84,
    "min_emitter_core_pixels": 40.0,
    "halo_inner_radius_px": 1.0,
    "halo_outer_radius_px": 6.0,
    "min_halo_to_core_luma_ratio": 0.20,
    "min_halo_mean_chroma": 0.04,
    "min_atmospheric_luma_span": 0.30,
    "min_native_hd_gradient_parity_ratio": 0.72,
}

DEFAULT_LENS_WEATHER_THRESHOLDS: Dict[str, float] = {
    "letterbox_max_edge_ratio": 0.12,
    "letterbox_row_std_max": 0.015,
    "periphery_radial_min": 0.30,
    "center_radial_max": 0.15,
    "changed_pixel_delta_threshold": 0.008,
    "min_periphery_mean_delta": 0.0020,
    "min_periphery_changed_px_ratio": 0.012,
    "max_center_mean_delta": 0.0006,
    "min_periphery_to_center_ratio": 4.0,
}


def _load_rgb_f32(source: ImageInput) -> np.ndarray:
    if isinstance(source, np.ndarray):
        arr = source
        if arr.ndim == 2:
            arr = np.repeat(arr[:, :, None], 3, axis=-1)
        arr3 = arr[:, :, :3]
        if np.issubdtype(arr3.dtype, np.floating):
            max_v = float(np.max(arr3)) if arr3.size > 0 else 1.0
            scale = 255.0 if max_v > 1.001 else 1.0
            return np.clip(arr3.astype(np.float32) / scale, 0.0, 1.0)
        return np.clip(arr3.astype(np.float32) / 255.0, 0.0, 1.0)
    im = source if isinstance(source, Image.Image) else Image.open(Path(source))
    arr_u8 = np.asarray(im.convert("RGB"), dtype=np.uint8)
    return arr_u8.astype(np.float32) / 255.0


def _detect_letterbox_rows(
    luma: np.ndarray,
    *,
    max_edge_ratio: float = 0.12,
    row_std_max: float = 0.015,
) -> Tuple[int, int]:
    """Detect uniform top & bottom letterbox bars up to `max_edge_ratio` of height each."""
    h = int(luma.shape[0])
    if h < 8:
        return 0, h
    max_rows = int(math.floor(h * max_edge_ratio))
    if max_rows <= 0:
        return 0, h

    row_std = np.std(luma, axis=1)
    top_trim = 0
    while top_trim < max_rows and float(row_std[top_trim]) < row_std_max:
        top_trim += 1

    bot_trim = 0
    while bot_trim < max_rows and float(row_std[h - 1 - bot_trim]) < row_std_max:
        bot_trim += 1

    y0 = top_trim
    y1 = h - bot_trim
    if y1 <= y0:
        return 0, h
    return y0, y1


def _largest_4connected_blob_pixels(mask: np.ndarray) -> int:
    """Exact 4-connected largest component size via linear-time horizontal run Union-Find."""
    h, w = mask.shape
    if h == 0 or w == 0 or not np.any(mask):
        return 0

    parent: List[int] = []
    size: List[int] = []

    def find(a: int) -> int:
        while parent[a] != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a

    def union(a: int, b: int) -> None:
        ra, rb = find(a), find(b)
        if ra == rb:
            return
        if size[ra] < size[rb]:
            ra, rb = rb, ra
        parent[rb] = ra
        size[ra] += size[rb]

    prev_runs: List[Tuple[int, int, int]] = []
    for y in range(h):
        row = mask[y]
        if not np.any(row):
            prev_runs = []
            continue
        padded = np.empty(w + 2, dtype=np.uint8)
        padded[0] = 0
        padded[1:-1] = row.view(np.uint8)
        padded[-1] = 0
        diff = np.diff(padded.astype(np.int8))
        starts = np.flatnonzero(diff == 1)
        ends = np.flatnonzero(diff == -1)

        cur_runs: List[Tuple[int, int, int]] = []
        for s_i, e_i in zip(starts.tolist(), ends.tolist()):
            rid = len(parent)
            parent.append(rid)
            size.append(e_i - s_i)
            cur_runs.append((s_i, e_i, rid))

        if prev_runs and cur_runs:
            pi = 0
            ci = 0
            n_prev = len(prev_runs)
            n_cur = len(cur_runs)
            while pi < n_prev and ci < n_cur:
                p0, p1, prid = prev_runs[pi]
                c0, c1, crid = cur_runs[ci]
                if p0 < c1 and c0 < p1:
                    union(prid, crid)
                if p1 <= c1:
                    pi += 1
                else:
                    ci += 1

        prev_runs = cur_runs

    return max(size) if size else 0


def _dilate_euclidean_disk(mask: np.ndarray, radius: int) -> np.ndarray:
    """Exact Euclidean disk binary dilation using per-row 1D prefix sums (pure NumPy)."""
    r = int(max(0, radius))
    if r == 0 or not np.any(mask):
        return mask.copy()

    h, w = mask.shape
    out = np.zeros((h, w), dtype=np.bool_)
    m_i32 = mask.astype(np.int32)
    # Row prefix sums with leading zero column: shape (h, w + 1)
    cs = np.zeros((h, w + 1), dtype=np.int32)
    np.cumsum(m_i32, axis=1, out=cs[:, 1:])

    xs = np.arange(w, dtype=np.int32)
    for dy in range(-r, r + 1):
        dx_max = int(math.isqrt(r * r - dy * dy))
        left = np.clip(xs - dx_max, 0, w)
        right = np.clip(xs + dx_max + 1, 0, w)

        y_src_start = max(0, -dy)
        y_src_end = min(h, h - dy)
        if y_src_end <= y_src_start:
            continue
        y_dst_start = y_src_start + dy
        y_dst_end = y_src_end + dy

        # Slice cs[y_src_start:y_src_end, right] - cs[y_src_start:y_src_end, left] > 0
        row_hits = (cs[y_src_start:y_src_end, right] - cs[y_src_start:y_src_end, left]) > 0
        out[y_dst_start:y_dst_end, :] |= row_hits

    return out


def evaluate_cinematic_atmosphere(
    image: ImageInput,
    *,
    thresholds: Optional[Dict[str, float]] = None,
) -> Dict[str, Any]:
    """
    `CINEMATIC-ATMOSPHERE-HALATION-01`:
    Audits any 2D/2.5D game screenshot for anti-dead-black silhouette crush,
    highlight chromatic halation roll-off, and atmospheric luminance span.
    """
    th = dict(DEFAULT_THRESHOLDS)
    if thresholds:
        th.update(thresholds)

    rgb = _load_rgb_f32(image)
    h, w = int(rgb.shape[0]), int(rgb.shape[1])
    if h == 0 or w == 0:
        return {
            "gate": GATE_ID,
            "passed": False,
            "violations": ["ATMO_EMPTY_IMAGE"],
            "metrics": {"image_wh": [w, h]},
        }

    full_luma = 0.2126 * rgb[:, :, 0] + 0.7152 * rgb[:, :, 1] + 0.0722 * rgb[:, :, 2]
    y0, y1 = _detect_letterbox_rows(
        full_luma,
        max_edge_ratio=float(th["letterbox_max_edge_ratio"]),
        row_std_max=float(th["letterbox_row_std_max"]),
    )

    active_rgb = rgb[y0:y1, :, :]
    active_luma = full_luma[y0:y1, :]
    active_chroma = np.max(active_rgb, axis=-1) - np.min(active_rgb, axis=-1)
    active_h = int(active_luma.shape[0])
    active_area = max(1, active_h * w)

    violations: List[str] = []

    # 1. Anti-Dead-Black Silhouette Crush
    dead_mask = active_luma < float(th["dead_black_luma_threshold"])
    dead_black_total_px = int(np.sum(dead_mask))
    largest_blob_px = _largest_4connected_blob_pixels(dead_mask)
    max_dead_black_blob_ratio = float(largest_blob_px) / float(active_area)
    if max_dead_black_blob_ratio > float(th["max_dead_black_blob_ratio"]):
        violations.append(
            f"ATMO_DEAD_BLACK_SILHOUETTE_CRUSH:max_blob_ratio={max_dead_black_blob_ratio:.4f} "
            f"> {float(th['max_dead_black_blob_ratio']):.4f} (pixels={largest_blob_px})"
        )

    # 2. Highlight Chromatic Halation Roll-Off
    core_mask = active_luma > float(th["emitter_core_luma_threshold"])
    emitter_core_px = int(np.sum(core_mask))
    min_core_px = int(th["min_emitter_core_pixels"])
    halation_evaluated = False
    core_mean_luma = 0.0
    halo_mean_luma = 0.0
    halo_to_core_luma_ratio = 0.0
    halo_mean_chroma = 0.0
    halo_ring_px = 0

    if emitter_core_px >= min_core_px:
        inner_r = int(round(float(th["halo_inner_radius_px"])))
        outer_r = int(round(float(th["halo_outer_radius_px"])))
        inner_mask = _dilate_euclidean_disk(core_mask, inner_r)
        outer_mask = _dilate_euclidean_disk(core_mask, outer_r)
        halo_ring = outer_mask & (~inner_mask)
        halo_ring_px = int(np.sum(halo_ring))

        if halo_ring_px > 0:
            halation_evaluated = True
            core_mean_luma = float(np.mean(active_luma[core_mask]))
            halo_mean_luma = float(np.mean(active_luma[halo_ring]))
            halo_to_core_luma_ratio = halo_mean_luma / max(1e-6, core_mean_luma)
            halo_mean_chroma = float(np.mean(active_chroma[halo_ring]))

            if halo_to_core_luma_ratio < float(th["min_halo_to_core_luma_ratio"]):
                violations.append(
                    f"ATMO_HARSH_UNBLOOMED_HIGHLIGHTS:halo_to_core_luma_ratio={halo_to_core_luma_ratio:.4f} "
                    f"< {float(th['min_halo_to_core_luma_ratio']):.4f}"
                )
            if halo_mean_chroma < float(th["min_halo_mean_chroma"]):
                violations.append(
                    f"ATMO_ACHROMATIC_CLIPPED_HALO:halo_mean_chroma={halo_mean_chroma:.4f} "
                    f"< {float(th['min_halo_mean_chroma']):.4f}"
                )

    # 3. Atmospheric Luminance Span
    luma_p05 = float(np.percentile(active_luma, 5))
    luma_p95 = float(np.percentile(active_luma, 95))
    luma_span = luma_p95 - luma_p05
    if luma_span < float(th["min_atmospheric_luma_span"]):
        violations.append(
            f"ATMO_FLAT_LUMINANCE_SPAN:p95_minus_p05={luma_span:.4f} "
            f"< {float(th['min_atmospheric_luma_span']):.4f}"
        )

    # 4. Native-HD Gradient Parity Ratio (catches 2x2 nearest-upscaled low-res framebuffers)
    if active_h >= 4 and w >= 4:
        h_diffs = np.abs(active_luma[:, 1:] - active_luma[:, :-1])
        h_even = float(np.mean(h_diffs[:, 0::2]))
        h_odd = float(np.mean(h_diffs[:, 1::2]))
        h_parity = min(h_even, h_odd) / max(h_even, h_odd, 1e-6)

        v_diffs = np.abs(active_luma[1:, :] - active_luma[:-1, :])
        v_even = float(np.mean(v_diffs[0::2, :]))
        v_odd = float(np.mean(v_diffs[1::2, :]))
        v_parity = min(v_even, v_odd) / max(v_even, v_odd, 1e-6)

        native_hd_parity = min(h_parity, v_parity)
    else:
        h_even = h_odd = v_even = v_odd = 0.0
        h_parity = v_parity = native_hd_parity = 1.0

    if native_hd_parity < float(th["min_native_hd_gradient_parity_ratio"]):
        violations.append(
            f"ATMO_LOW_RES_UPSCALED_FRAMEBUFFER:native_hd_gradient_parity_ratio={native_hd_parity:.4f} "
            f"< {float(th['min_native_hd_gradient_parity_ratio']):.4f} "
            f"(h_parity={h_parity:.4f}, v_parity={v_parity:.4f})"
        )

    return {
        "gate": GATE_ID,
        "passed": len(violations) == 0,
        "violations": violations,
        "metrics": {
            "image_wh": [w, h],
            "letterbox_trim_rows": [int(y0), int(h - y1)],
            "active_frame_wh": [w, active_h],
            "dead_black_total_ratio": round(float(dead_black_total_px) / float(active_area), 5),
            "largest_dead_black_blob_px": int(largest_blob_px),
            "max_dead_black_blob_ratio": round(max_dead_black_blob_ratio, 5),
            "emitter_core_pixels": int(emitter_core_px),
            "halo_ring_pixels": int(halo_ring_px),
            "halation_evaluated": halation_evaluated,
            "core_mean_luma": round(core_mean_luma, 5),
            "halo_mean_luma": round(halo_mean_luma, 5),
            "halo_to_core_luma_ratio": round(halo_to_core_luma_ratio, 5),
            "halo_mean_chroma": round(halo_mean_chroma, 5),
            "luma_p05": round(luma_p05, 5),
            "luma_p95": round(luma_p95, 5),
            "atmospheric_luma_span": round(luma_span, 5),
            "horizontal_gradient_parity_ratio": round(h_parity, 5),
            "vertical_gradient_parity_ratio": round(v_parity, 5),
            "native_hd_gradient_parity_ratio": round(native_hd_parity, 5),
        },
    }


def evaluate_camera_lens_weather_response(
    lens_on_png: ImageInput,
    lens_off_png: ImageInput,
    thresholds: Optional[Dict[str, float]] = None,
) -> Dict[str, Any]:
    """
    `CAMERA-LENS-WEATHER-OPTICS-01`:
    Contrasts matched A/B frames (`lens_on_png` vs `lens_off_png`) after auto-excluding
    uniform top/bottom letterbox bars to verify:
      1. Periphery Optical Refraction Active (`radial >= 0.30`):
         `periphery_mean_delta >= 0.0020` and `periphery_changed_px_ratio >= 0.012`.
      2. Center Matte-Box Readability Guard (`radial <= 0.15`):
         `center_mean_delta <= 0.0006` and `periphery_to_center_ratio >= 4.0`.
    """
    th = dict(DEFAULT_LENS_WEATHER_THRESHOLDS)
    if thresholds:
        th.update(thresholds)

    rgb_on = _load_rgb_f32(lens_on_png)
    rgb_off = _load_rgb_f32(lens_off_png)

    if rgb_on.shape[:2] != rgb_off.shape[:2]:
        return {
            "gate": LENS_WEATHER_GATE_ID,
            "passed": False,
            "violations": [
                f"LENS_WEATHER_DIMENSION_MISMATCH:lens_on={rgb_on.shape[1]}x{rgb_on.shape[0]} "
                f"!= lens_off={rgb_off.shape[1]}x{rgb_off.shape[0]}"
            ],
            "metrics": {
                "lens_on_wh": [int(rgb_on.shape[1]), int(rgb_on.shape[0])],
                "lens_off_wh": [int(rgb_off.shape[1]), int(rgb_off.shape[0])],
            },
        }

    h, w = int(rgb_off.shape[0]), int(rgb_off.shape[1])
    if h == 0 or w == 0:
        return {
            "gate": LENS_WEATHER_GATE_ID,
            "passed": False,
            "violations": ["LENS_WEATHER_EMPTY_IMAGE"],
            "metrics": {"image_wh": [w, h]},
        }

    luma_off = 0.2126 * rgb_off[:, :, 0] + 0.7152 * rgb_off[:, :, 1] + 0.0722 * rgb_off[:, :, 2]
    y0, y1 = _detect_letterbox_rows(
        luma_off,
        max_edge_ratio=float(th["letterbox_max_edge_ratio"]),
        row_std_max=float(th["letterbox_row_std_max"]),
    )

    active_on = rgb_on[y0:y1, :, :]
    active_off = rgb_off[y0:y1, :, :]
    active_h = int(active_off.shape[0])

    # Per-pixel mean absolute RGB delta in [0, 1]
    delta_map = np.mean(np.abs(active_on - active_off), axis=-1)

    u = np.linspace(0.0, 1.0, w, dtype=np.float32)
    v = np.linspace(0.0, 1.0, active_h, dtype=np.float32)
    uu, vv = np.meshgrid(u, v)
    radial = np.hypot(uu - 0.5, vv - 0.5)

    periphery_mask = radial >= float(th["periphery_radial_min"])
    center_mask = radial <= float(th["center_radial_max"])

    periphery_mean_delta = float(np.mean(delta_map[periphery_mask])) if np.any(periphery_mask) else 0.0
    periphery_changed_px_ratio = (
        float(np.mean(delta_map[periphery_mask] >= float(th["changed_pixel_delta_threshold"])))
        if np.any(periphery_mask)
        else 0.0
    )
    center_mean_delta = float(np.mean(delta_map[center_mask])) if np.any(center_mask) else 0.0
    periphery_to_center_ratio = periphery_mean_delta / max(center_mean_delta, 1e-6)

    violations: List[str] = []
    if periphery_mean_delta < float(th["min_periphery_mean_delta"]):
        violations.append(
            f"LENS_WEATHER_WEAK_PERIPHERY_REFRACTION:periphery_mean_delta={periphery_mean_delta:.5f} "
            f"< {float(th['min_periphery_mean_delta']):.5f}"
        )
    if periphery_changed_px_ratio < float(th["min_periphery_changed_px_ratio"]):
        violations.append(
            f"LENS_WEATHER_INSUFFICIENT_DROPLET_COVERAGE:periphery_changed_px_ratio={periphery_changed_px_ratio:.5f} "
            f"< {float(th['min_periphery_changed_px_ratio']):.5f}"
        )
    if center_mean_delta > float(th["max_center_mean_delta"]):
        violations.append(
            f"LENS_WEATHER_CENTER_COMBAT_OBSCURED:center_mean_delta={center_mean_delta:.5f} "
            f"> {float(th['max_center_mean_delta']):.5f}"
        )
    if periphery_to_center_ratio < float(th["min_periphery_to_center_ratio"]):
        violations.append(
            f"LENS_WEATHER_POOR_PERIPHERY_CONCENTRATION:periphery_to_center_ratio={periphery_to_center_ratio:.3f} "
            f"< {float(th['min_periphery_to_center_ratio']):.2f}"
        )

    return {
        "gate": LENS_WEATHER_GATE_ID,
        "passed": len(violations) == 0,
        "violations": violations,
        "metrics": {
            "image_wh": [w, h],
            "letterbox_trim_rows": [int(y0), int(h - y1)],
            "active_frame_wh": [w, active_h],
            "periphery_pixel_count": int(np.sum(periphery_mask)),
            "center_pixel_count": int(np.sum(center_mask)),
            "periphery_mean_delta": round(periphery_mean_delta, 6),
            "periphery_changed_px_ratio": round(periphery_changed_px_ratio, 5),
            "center_mean_delta": round(center_mean_delta, 6),
            "periphery_to_center_ratio": round(periphery_to_center_ratio, 3),
        },
    }


def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = argparse.ArgumentParser(
        description="LUDUS-HARNESS v8.5 Universal Cinematic Atmosphere, Halation & Lens Weather Optics Gate"
    )
    ap.add_argument("--image", default="", help="Path to rendered 2D/2.5D screenshot PNG (CINEMATIC-ATMOSPHERE-HALATION-01)")
    ap.add_argument("--lens-on", default="", help="Screenshot with camera lens rain/weather optics enabled (CAMERA-LENS-WEATHER-OPTICS-01)")
    ap.add_argument("--lens-off", default="", help="Matched screenshot with camera lens weather optics disabled")
    ap.add_argument("--json-out", default="", help="Optional output path to save JSON gate report")
    ap.add_argument(
        "--max-dead-black-blob",
        type=float,
        default=DEFAULT_THRESHOLDS["max_dead_black_blob_ratio"],
    )
    ap.add_argument(
        "--min-halo-luma-ratio",
        type=float,
        default=DEFAULT_THRESHOLDS["min_halo_to_core_luma_ratio"],
    )
    ap.add_argument(
        "--min-halo-chroma",
        type=float,
        default=DEFAULT_THRESHOLDS["min_halo_mean_chroma"],
    )
    ap.add_argument(
        "--min-luma-span",
        type=float,
        default=DEFAULT_THRESHOLDS["min_atmospheric_luma_span"],
    )
    ap.add_argument(
        "--min-hd-parity-ratio",
        type=float,
        default=DEFAULT_THRESHOLDS["min_native_hd_gradient_parity_ratio"],
    )
    args = ap.parse_args(argv)

    has_image = bool(str(args.image).strip())
    has_lens = bool(str(args.lens_on).strip() or str(args.lens_off).strip())
    if has_lens and not (str(args.lens_on).strip() and str(args.lens_off).strip()):
        ap.error("Both --lens-on and --lens-off must be provided together.")
    if not has_image and not has_lens:
        ap.error("Provide --image <png> and/or --lens-on <png> --lens-off <png>.")

    atmo_res: Optional[Dict[str, Any]] = None
    lens_res: Optional[Dict[str, Any]] = None

    if has_image:
        thresholds = {
            "max_dead_black_blob_ratio": args.max_dead_black_blob,
            "min_halo_to_core_luma_ratio": args.min_halo_luma_ratio,
            "min_halo_mean_chroma": args.min_halo_chroma,
            "min_atmospheric_luma_span": args.min_luma_span,
            "min_native_hd_gradient_parity_ratio": args.min_hd_parity_ratio,
        }
        atmo_res = evaluate_cinematic_atmosphere(args.image, thresholds=thresholds)

    if has_lens:
        lens_res = evaluate_camera_lens_weather_response(args.lens_on, args.lens_off)

    if atmo_res is not None and lens_res is not None:
        res: Dict[str, Any] = {
            "gate": f"{GATE_ID}+{LENS_WEATHER_GATE_ID}",
            "passed": bool(atmo_res["passed"] and lens_res["passed"]),
            "violations": list(atmo_res["violations"]) + list(lens_res["violations"]),
            "subgates": {
                GATE_ID: atmo_res,
                LENS_WEATHER_GATE_ID: lens_res,
            },
        }
    elif lens_res is not None:
        res = lens_res
    else:
        assert atmo_res is not None
        res = atmo_res

    payload = json.dumps(res, indent=2, ensure_ascii=False)
    if args.json_out:
        out_p = Path(args.json_out)
        out_p.parent.mkdir(parents=True, exist_ok=True)
        out_p.write_text(payload + "\n", encoding="utf-8")
    print(payload)
    return 0 if res["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
