#!/usr/bin/env python3
"""
LUDUS-HARNESS v7.6 — Universal Foreground Craft, Optical Purity & Anti-Goodhart Gate
(`verifiers/foreground_craft_gate.py`)

100% game-agnostic, genre-agnostic, name-agnostic, pure NumPy + Pillow verifiers adhering
strictly to AGENTS.md Iron Rule 1 (Zero Game-Specific Hacks). Closes 6 visual-gate blind spots
where blurry low-res post-processing, untextured primitive boxes, fake world-coordinate
`texel_id` grids, and sparse foreground silhouettes could previously score 100/100:

  1. `DEPTH-BAND-DETAIL-PARITY-01` (`evaluate_depth_band_detail_parity`):
     Auto-detects integer pixel-upscale factor `k` and downsamples to the native pixel grid
     (so `2x NEAREST` stair-stepping never masquerades as high-frequency detail), splits the
     active frame into 3 horizontal depth bands (top 30%, middle 40%, bottom 30%), and audits
     per-band Sobel edge density, 16x16-block 5-bit color diversity, structure-tensor coherent
     edge energy (immune to i.i.d. white noise), and 2D normalized autocorrelation patch-cloning
     against North-Star reference self-calibration.
  2. `PRIMITIVE-COVERAGE-01` (`evaluate_primitive_coverage`):
     Audits extended `DrawManifestEntry` items on `playable + fg` planes for coverage-weighted
     untextured analytic primitives or fake flat textures (`textureEntropy < min_texture_entropy`).
  3. `TEXEL-ID-HONESTY-01` (`evaluate_texel_id_honesty`):
     Verifies `texel_id` debug pass carries genuine textured coverage (`>= min_authorized_ratio`,
     non-flat) AND cross-checks against `draw_manifest` to detect synthetic world-coordinate
     fake grids painted onto untextured primitives.
  4. `FG-PRESENCE-01` (`evaluate_fg_presence`):
     Complements `R-OCC` upper bound with a foreground presence lower bound, connected-component
     diversity (`>= min_components`), and silhouette complexity (blocking single solid black
     bars or trivial full-span framing rectangles).
  5. `BLUR-BUDGET-01` (`evaluate_blur_budget`):
     Evaluates per-band low-HF pixel ratio on the native grid and verifies pixels blurred by
     DOF (`|live - no_dof| > threshold`) actually possessed real high-frequency detail in
     `no_dof` (forbids fake bokeh/haze over empty flat planes).
  6. `POST-QUANTIZATION-01` (`evaluate_post_quantization`):
     Inspects optical delta `|bloom_on - bloom_off|` in smooth halo regions and measures what
     fraction of horizontal/vertical finite differences are phase-locked to `pixel_scale_k`
     (blocking low-res NEAREST-upscaled mosaic bloom/fog while passing true HD optics).

Also provides 3 local Anti-Goodhart degradation probes (`generate_local_degradation_probes`):
  - `band_blur`: Gaussian blur (sigma=8) on bottom 30% band only
  - `primitive_replace`: 4-color k-means blocky rectangles on bottom 30% band only
  - `region_clone`: tile-repeating a single small patch across bottom 30% band only
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from collections import deque
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple, Union

import numpy as np
from PIL import Image

VERIFIERS_DIR = Path(__file__).resolve().parent
if str(VERIFIERS_DIR) not in sys.path:
    sys.path.insert(0, str(VERIFIERS_DIR))

from detail_density_gate import _box_mean_2d, _gaussian_blur_f32
from oklch_palette_engine import oklab_to_oklch, rgb_to_oklab
from readability_25d_gate import classify_layer_mask, detect_active_viewport_bounds

TOOL_ID_DEPTH_BAND = "DEPTH-BAND-DETAIL-PARITY-01"
TOOL_ID_PRIMITIVE_COV = "PRIMITIVE-COVERAGE-01"
TOOL_ID_TEXEL_HONESTY = "TEXEL-ID-HONESTY-01"
TOOL_ID_FG_PRESENCE = "FG-PRESENCE-01"
TOOL_ID_BLUR_BUDGET = "BLUR-BUDGET-01"
TOOL_ID_POST_QUANT = "POST-QUANTIZATION-01"
TOOL_ID_NEAR_FIELD_MULTIEDGE = "NEAR-FIELD-MULTIEDGE-01"
TOOL_ID_CONTACT_GROUNDING = "CONTACT-GROUNDING-01"
TOOL_ID_TINT_CHROMA = "TINT-CHROMA-PRESERVATION-01"
TOOL_ID_MID_CLUTTER_CAP = "MID-BAND-CLUTTER-CAP-01"

ImageInput = Union[Path, str, np.ndarray, Image.Image]

_ANALYTIC_PRIMITIVE_KINDS = frozenset({
    "box",
    "cube",
    "plane",
    "quad",
    "cylinder",
    "sphere",
    "cone",
    "capsule",
    "torus",
    "primitive",
    "analytic",
    "rect",
})

_PLAYABLE_FG_PLANE_NAMES = frozenset({
    "playable",
    "fg",
    "foreground",
})

_PLAYABLE_FG_PLANE_IDS = frozenset({1, 2})


# =============================================================================
# Shared Image, Upscale-Factor & Signal Primitives
# =============================================================================
def _load_rgb_u8(source: ImageInput) -> np.ndarray:
    """Load an image from Path/str/PIL.Image/ndarray into contiguous RGB uint8 `(H, W, 3)`."""
    if isinstance(source, np.ndarray):
        arr = source
        if arr.ndim == 2:
            arr = np.repeat(arr[:, :, None], 3, axis=-1)
        elif arr.ndim == 3 and arr.shape[2] >= 3:
            arr = arr[:, :, :3]
        else:
            raise ValueError(f"Unsupported ndarray shape for RGB image: {arr.shape}")
        return np.ascontiguousarray(np.clip(arr, 0, 255).astype(np.uint8))
    if isinstance(source, Image.Image):
        return np.ascontiguousarray(np.asarray(source.convert("RGB"), dtype=np.uint8))
    p = Path(source)
    return np.ascontiguousarray(np.asarray(Image.open(p).convert("RGB"), dtype=np.uint8))


def _crop_active(rgb: np.ndarray, letterbox_crop: bool) -> Tuple[np.ndarray, Dict[str, Any]]:
    h, w = rgb.shape[:2]
    if not letterbox_crop:
        return rgb, {
            "image_height": int(h),
            "image_width": int(w),
            "active_y_top": 0,
            "active_y_bottom": int(h),
            "active_height": int(h),
            "excluded_letterbox_rows": 0,
            "letterbox_detected": False,
        }
    y0, y1, info = detect_active_viewport_bounds(rgb)
    return rgb[y0:y1, :, :], info


def detect_pixel_upscale_factor(
    rgb: np.ndarray,
    *,
    max_k: int = 6,
    diff_thresh: int = 2,
    min_peak_rate: float = 0.03,
    max_non_peak_ratio: float = 0.24,
) -> Tuple[int, int, int, Dict[str, Any]]:
    """
    Detect integer nearest-neighbor pixel upscale factor `k in {1..max_k}` and exact
    block-interior phase offsets `(oy, ox)` via horizontal & vertical zero-diff stride
    periodicity (aligning with `TEXEL-UNITY-01` while generalizing to arbitrary RGB frames).

    Checks smallest fundamental period first so `k=2` is never misclassified as `k=4`, and
    requires BOTH X and Y axes to exhibit strong phase locking at the same `k` so 1D stripes
    never cause false positives.
    """
    h, w = rgb.shape[:2]
    if h < 16 or w < 16:
        return 1, 0, 0, {"detected_k": 1, "offset_y": 0, "offset_x": 0}

    rgb_i16 = rgb.astype(np.int16)
    dx = np.max(np.abs(rgb_i16[:, 1:, :] - rgb_i16[:, :-1, :]), axis=-1)
    dy = np.max(np.abs(rgb_i16[1:, :, :] - rgb_i16[:-1, :, :]), axis=-1)

    changed_x = dx > diff_thresh
    changed_y = dy > diff_thresh

    for cand_k in range(2, max(2, int(max_k)) + 1):
        if h < cand_k * 8 or w < cand_k * 8:
            break
        rx = [float(np.mean(changed_x[:, p::cand_k])) for p in range(cand_k)]
        ry = [float(np.mean(changed_y[q::cand_k, :])) for q in range(cand_k)]

        # Also check mean absolute diff per phase so mild HD gradients/bloom over 2x pixel art
        # still cleanly isolate the dominant block-boundary phase
        mx = [float(np.mean(dx[:, p::cand_k])) for p in range(cand_k)]
        my = [float(np.mean(dy[q::cand_k, :])) for q in range(cand_k)]

        px_peak = int(np.argmax(rx))
        py_peak = int(np.argmax(ry))
        rx_peak = rx[px_peak]
        ry_peak = ry[py_peak]

        rx_others = [rx[i] for i in range(cand_k) if i != px_peak]
        ry_others = [ry[i] for i in range(cand_k) if i != py_peak]
        mx_others = [mx[i] for i in range(cand_k) if i != px_peak]
        my_others = [my[i] for i in range(cand_k) if i != py_peak]

        ok_rate = (
            rx_peak >= min_peak_rate
            and ry_peak >= min_peak_rate
            and max(rx_others) <= rx_peak * max_non_peak_ratio
            and max(ry_others) <= ry_peak * max_non_peak_ratio
        )
        ok_mag = (
            mx[px_peak] >= 1.5
            and my[py_peak] >= 1.5
            and max(mx_others) <= mx[px_peak] * max_non_peak_ratio
            and max(my_others) <= my[py_peak] * max_non_peak_ratio
        )
        ok_mag_dominant = (
            rx_peak >= 0.12
            and ry_peak >= 0.12
            and max(mx_others) <= mx[px_peak] * 0.22
            and max(my_others) <= my[py_peak] * 0.22
            and max(rx_others) <= rx_peak * 0.34
            and max(ry_others) <= ry_peak * 0.34
        )
        if (ok_rate and ok_mag) or ok_mag_dominant:
            # Boundary sits between p_peak and p_peak + 1 -> block starts at (p_peak + 1) % k
            block_start_x = (px_peak + 1) % cand_k
            block_start_y = (py_peak + 1) % cand_k
            # Sample strictly inside each k x k block
            ox = (block_start_x + cand_k // 2) % cand_k
            oy = (block_start_y + cand_k // 2) % cand_k
            return cand_k, oy, ox, {
                "detected_k": cand_k,
                "offset_y": oy,
                "offset_x": ox,
                "peak_rate_x": round(rx_peak, 4),
                "peak_rate_y": round(ry_peak, 4),
                "other_max_rate_x": round(max(rx_others), 4),
                "other_max_rate_y": round(max(ry_others), 4),
            }

    return 1, 0, 0, {"detected_k": 1, "offset_y": 0, "offset_x": 0}


def downsample_to_native_grid(
    rgb: np.ndarray,
    k: int,
    oy: int = 0,
    ox: int = 0,
) -> np.ndarray:
    """Subsample an integer `k`-upscaled image onto its native pixel grid without blending."""
    if k <= 1:
        return rgb
    return np.ascontiguousarray(rgb[oy::k, ox::k, :])


def _sobel_gradients(L: np.ndarray) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Compute normalized 3x3 Sobel gradients `(gx, gy, mag)` on a float32 scalar field."""
    p = np.pad(L.astype(np.float32), 1, mode="edge")
    gx = (
        (p[:-2, 2:] + 2.0 * p[1:-1, 2:] + p[2:, 2:])
        - (p[:-2, :-2] + 2.0 * p[1:-1, :-2] + p[2:, :-2])
    ) * 0.125
    gy = (
        (p[2:, :-2] + 2.0 * p[2:, 1:-1] + p[2:, 2:])
        - (p[:-2, :-2] + 2.0 * p[:-2, 1:-1] + p[:-2, 2:])
    ) * 0.125
    mag = np.hypot(gx, gy).astype(np.float32)
    return gx.astype(np.float32), gy.astype(np.float32), mag


def _compute_block_5bit_colors(rgb_u8: np.ndarray, block_size: int = 16) -> float:
    """Mean count of unique 5-bit quantized RGB colors across non-overlapping `block_size^2` tiles."""
    h, w = rgb_u8.shape[:2]
    bs = max(4, min(int(block_size), h, w))
    ny = h // bs
    nx = w // bs
    if ny == 0 or nx == 0:
        q = (rgb_u8 >> 3).astype(np.int32)
        codes = (q[:, :, 0] << 10) | (q[:, :, 1] << 5) | q[:, :, 2]
        return float(len(np.unique(codes)))

    cropped = rgb_u8[: ny * bs, : nx * bs, :]
    q = (cropped >> 3).astype(np.int32)
    codes = (q[:, :, 0] << 10) | (q[:, :, 1] << 5) | q[:, :, 2]
    # Reshape into (ny * nx, bs * bs), sort along axis=1, count transitions + 1 (fully vectorized!)
    blocks = codes.reshape(ny, bs, nx, bs).transpose(0, 2, 1, 3).reshape(ny * nx, bs * bs)
    blocks_sorted = np.sort(blocks, axis=1)
    uniq_counts = 1 + np.sum(blocks_sorted[:, 1:] != blocks_sorted[:, :-1], axis=1)
    return float(np.mean(uniq_counts))


def _compute_band_clone_repetition_score(
    L: np.ndarray,
    *,
    min_lag_px: int = 16,
    min_overlap_frac: float = 0.38,
) -> float:
    """
    Measure maximum off-origin 2D overlap-normalized autocorrelation (Pearson-like cosine
    similarity of zero-mean luminance) via zero-padded FFT.

    Detects arbitrary tile-repeating / patch-cloning cheats (e.g. `region_clone`) without
    knowing the cloned patch dimensions: tiled clones spike to 0.85..1.00, while natural
    varied artwork stays much lower.
    """
    h, w = L.shape
    if h < 12 or w < 32:
        return 0.0

    # Cap resolution gently for speed only if huge while preserving clone periodicity
    if w > 640:
        step = max(1, w // 640)
        Ls = L[::step, ::step].astype(np.float64)
        min_lag = max(8, min_lag_px // step)
    else:
        Ls = L.astype(np.float64)
        min_lag = min_lag_px

    hs, ws = Ls.shape
    # High-pass filter out smooth lighting gradients / horizontal horizon bands so
    # correlation measures genuine repeated micro-detail/textures rather than smooth lighting!
    hp = (Ls - _gaussian_blur_f32(Ls.astype(np.float32), sigma=3.5).astype(np.float64))
    Z = hp - float(np.mean(hp))
    total_energy = float(np.sum(Z * Z))
    if total_energy < 1e-6:
        return 0.0

    # Zero-padded sizes (next power of 2 >= 2*dim) for exact linear correlation
    fh = 1 << (2 * hs - 1).bit_length()
    fw = 1 << (2 * ws - 1).bit_length()

    Z_pad = np.zeros((fh, fw), dtype=np.float64)
    Z_pad[:hs, :ws] = Z
    Z2_pad = np.zeros((fh, fw), dtype=np.float64)
    Z2_pad[:hs, :ws] = Z * Z
    M_pad = np.zeros((fh, fw), dtype=np.float64)
    M_pad[:hs, :ws] = 1.0

    FZ = np.fft.rfft2(Z_pad)
    FZ2 = np.fft.rfft2(Z2_pad)
    FM = np.fft.rfft2(M_pad)

    # Numerator: sum_{y,x} Z(y,x) * Z(y+dy, x+dx)
    num = np.fft.irfft2(FZ * np.conj(FZ), s=(fh, fw))
    # Overlap energy for both shifted windows:
    # e1(dy, dx) = sum_{y,x} Z(y,x)^2 * M(y+dy, x+dx)
    # e2(dy, dx) = sum_{y,x} M(y,x) * Z(y+dy, x+dx)^2
    e1 = np.fft.irfft2(FZ2 * np.conj(FM), s=(fh, fw))
    e2 = np.fft.irfft2(FM * np.conj(FZ2), s=(fh, fw))
    ov = np.fft.irfft2(FM * np.conj(FM), s=(fh, fw))

    # Extract non-negative lags dy in [0, hs//2], dx in [0, ws//2] AND negative dy lags
    # (which wrap to fh - dy) so diagonal/2D clones are captured cleanly.
    max_dy = max(1, hs // 2)
    max_dx = max(1, ws // 2)
    min_ov = float(hs * ws) * min_overlap_frac

    best = 0.0
    for dy_slice in (slice(0, max_dy + 1), slice(fh - max_dy, fh)):
        n_sub = num[dy_slice, : max_dx + 1]
        e1_sub = e1[dy_slice, : max_dx + 1]
        e2_sub = e2[dy_slice, : max_dx + 1]
        ov_sub = ov[dy_slice, : max_dx + 1]

        if dy_slice.start == 0:
            dy_coords = np.arange(0, max_dy + 1, dtype=np.float64)[:, None]
        else:
            dy_coords = np.arange(-max_dy, 0, dtype=np.float64)[:, None]
        dx_coords = np.arange(0, max_dx + 1, dtype=np.float64)[None, :]
        lag_dist = np.hypot(dy_coords, dx_coords)

        denom = np.sqrt(np.maximum(e1_sub, 0.0) * np.maximum(e2_sub, 0.0))
        valid = (lag_dist >= float(min_lag)) & (ov_sub >= min_ov) & (denom > total_energy * 0.05)
        if np.any(valid):
            corr = np.where(valid, n_sub / np.maximum(denom, 1e-12), -1.0)
            cand = float(np.max(corr))
            if cand > best:
                best = cand

    return float(np.clip(best, 0.0, 1.0))


def _compute_bottom_periodicity_peak(L_bottom: np.ndarray) -> float:
    """
    High-pass-detrended 1D horizontal autocorrelation peak of the bottom band's row-mean
    luminance profile across medium lags `[max(8, w//32) .. w//4]`.
    Detects evenly spaced periodic horizontal stripes/dashes without false-triggering on
    broad lighting gradients or natural broken reflections.
    """
    h, w = L_bottom.shape
    if h < 4 or w < 32:
        return 0.0
    raw_p = np.mean(L_bottom.astype(np.float64), axis=0)
    win = max(9, (w // 10) | 1)
    pad = win // 2
    padded = np.pad(raw_p, pad, mode="edge")
    cs = np.pad(padded, (1, 0)).cumsum()
    smooth_p = (cs[win:] - cs[:-win]) / float(win)
    prof = raw_p - smooth_p
    if float(np.std(prof)) < 1e-4:
        return 0.0
    lo = max(8, w // 32)
    hi = max(lo + 1, w // 4)
    if hi >= w - 2:
        return 0.0
    best = 0.0
    for lag in range(lo, hi + 1):
        a = prof[:-lag]
        b = prof[lag:]
        denom = math.sqrt(float(np.sum(a * a)) * float(np.sum(b * b)))
        if denom > 1e-8:
            c = float(np.sum(a * b)) / denom
            if c > best:
                best = c
    return float(np.clip(best, 0.0, 1.0))


def _measure_depth_bands(
    rgb_native: np.ndarray,
    *,
    block_size: int = 16,
    edge_grad_thresh: float = 0.035,
    coherence_thresh: float = 0.48,
) -> Dict[str, Dict[str, float]]:
    """Split native RGB active frame into 3 horizontal depth bands and measure craft signals."""
    h, w = rgb_native.shape[:2]
    y_mid_start = max(1, int(round(h * 0.30)))
    y_bot_start = max(y_mid_start + 1, int(round(h * 0.70)))

    bands_rgb = {
        "top": rgb_native[:y_mid_start, :, :],
        "mid": rgb_native[y_mid_start:y_bot_start, :, :],
        "bottom": rgb_native[y_bot_start:, :, :],
    }

    out: Dict[str, Dict[str, float]] = {}
    for name, b_rgb in bands_rgb.items():
        lab = rgb_to_oklab(b_rgb.astype(np.float32))
        L = lab[:, :, 0].astype(np.float32)
        gx, gy, gmag = _sobel_gradients(L)

        # 2x2 structure tensor smoothed over 5x5 neighborhood (radius=2)
        jxx = _box_mean_2d(gx * gx, radius=2)
        jyy = _box_mean_2d(gy * gy, radius=2)
        jxy = _box_mean_2d(gx * gy, radius=2)
        trace = jxx + jyy
        coherence = (((jxx - jyy) ** 2 + 4.0 * (jxy ** 2)) / np.maximum(trace * trace, 1e-10)).astype(np.float32)

        edge_ratio = float(np.mean(gmag >= edge_grad_thresh))
        mean_block_colors = _compute_block_5bit_colors(b_rgb, block_size=block_size)

        coherent_mask = coherence >= coherence_thresh
        coherent_edge_energy = float(np.mean(np.where(coherent_mask, gmag, 0.0)))
        total_edge_energy = float(np.mean(gmag))
        coherent_edge_fraction = float(coherent_edge_energy / max(total_edge_energy, 1e-6))

        clone_score = _compute_band_clone_repetition_score(L) if name == "bottom" else 0.0
        periodicity_peak = _compute_bottom_periodicity_peak(L) if name == "bottom" else 0.0

        out[name] = {
            "edge_ratio": round(edge_ratio, 4),
            "mean_block_colors": round(mean_block_colors, 2),
            "coherent_edge_energy": round(coherent_edge_energy, 5),
            "total_edge_energy": round(total_edge_energy, 5),
            "coherent_edge_fraction": round(coherent_edge_fraction, 4),
            "clone_repetition_score": round(clone_score, 4),
            "periodicity_peak": round(periodicity_peak, 4),
        }
    return out


# =============================================================================
# 1. DEPTH-BAND-DETAIL-PARITY-01
# =============================================================================
def evaluate_depth_band_detail_parity(
    live_img_path: ImageInput,
    ref_img_paths: Union[ImageInput, Sequence[ImageInput]],
    letterbox_crop: bool = True,
    *,
    min_bottom_edge_ratio_vs_ref: float = 0.58,
    min_bottom_colors_ratio_vs_ref: float = 0.62,
    min_bottom_coherent_ratio_vs_ref: float = 0.55,
    min_bottom_coherent_fraction_vs_ref: float = 0.62,
    min_mid_edge_ratio_vs_ref: float = 0.52,
    min_mid_colors_ratio_vs_ref: float = 0.56,
    min_mid_coherent_ratio_vs_ref: float = 0.50,
    max_mid_edge_ratio_vs_ref: Optional[float] = None,
    max_clone_repetition_base: float = 0.72,
    max_clone_repetition_delta_vs_ref: float = 0.22,
    max_bottom_periodicity: Optional[float] = None,
    block_size: int = 16,
) -> Dict[str, Any]:
    """
    `DEPTH-BAND-DETAIL-PARITY-01`:
      1. Detects integer pixel-upscale factor `k` and downsamples to native grid so `2x NEAREST`
         stair-stepping never masquerades as real high-frequency detail.
      2. Splits active viewport into 3 horizontal depth bands (top 30%, middle 40%, bottom 30%).
      3. Computes Sobel edge density, 16x16-block 5-bit color diversity, structure-tensor coherent
         edge energy (filters out i.i.d. white noise), and bottom-band 2D clone-repetition score.
      4. Self-calibrates minimum floors from the median of `ref_img_paths`.
    """
    if isinstance(ref_img_paths, (Path, str, np.ndarray, Image.Image)):
        refs_seq: List[ImageInput] = [ref_img_paths]
    else:
        refs_seq = list(ref_img_paths)

    if not refs_seq:
        return {
            "tool_id": TOOL_ID_DEPTH_BAND,
            "passed": False,
            "issues": ["no_reference_images_provided"],
        }

    live_raw = _load_rgb_u8(live_img_path)
    live_crop, live_bounds = _crop_active(live_raw, letterbox_crop)
    live_k, live_oy, live_ox, live_k_info = detect_pixel_upscale_factor(live_crop)
    live_native = downsample_to_native_grid(live_crop, live_k, live_oy, live_ox)
    live_bands = _measure_depth_bands(live_native, block_size=block_size)

    ref_band_samples: List[Dict[str, Dict[str, float]]] = []
    ref_ks: List[int] = []
    for rp in refs_seq:
        r_raw = _load_rgb_u8(rp)
        r_crop, _ = _crop_active(r_raw, letterbox_crop)
        rk, roy, rox, _ = detect_pixel_upscale_factor(r_crop)
        r_native = downsample_to_native_grid(r_crop, rk, roy, rox)
        ref_ks.append(rk)
        ref_band_samples.append(_measure_depth_bands(r_native, block_size=block_size))

    ref_medians: Dict[str, Dict[str, float]] = {}
    for band_name in ("top", "mid", "bottom"):
        ref_medians[band_name] = {
            metric: round(float(np.median([s[band_name][metric] for s in ref_band_samples])), 5)
            for metric in (
                "edge_ratio",
                "mean_block_colors",
                "coherent_edge_energy",
                "coherent_edge_fraction",
                "clone_repetition_score",
            )
        }

    # Self-calibrated floors for bottom (foreground/ground) and mid (playable) bands
    rb = ref_medians["bottom"]
    rm = ref_medians["mid"]
    lb = live_bands["bottom"]
    lm = live_bands["mid"]

    floor_bot_edge = min_bottom_edge_ratio_vs_ref * rb["edge_ratio"]
    floor_bot_colors = min_bottom_colors_ratio_vs_ref * rb["mean_block_colors"]
    floor_bot_coh_energy = min_bottom_coherent_ratio_vs_ref * rb["coherent_edge_energy"]
    floor_bot_coh_frac = min(0.45, min_bottom_coherent_fraction_vs_ref * rb["coherent_edge_fraction"])
    ceil_bot_clone = min(0.86, max(max_clone_repetition_base, rb["clone_repetition_score"] + max_clone_repetition_delta_vs_ref))

    floor_mid_edge = min_mid_edge_ratio_vs_ref * rm["edge_ratio"]
    floor_mid_colors = min_mid_colors_ratio_vs_ref * rm["mean_block_colors"]
    floor_mid_coh_energy = min_mid_coherent_ratio_vs_ref * rm["coherent_edge_energy"]

    ok_bot_edge = lb["edge_ratio"] >= floor_bot_edge
    ok_bot_colors = lb["mean_block_colors"] >= floor_bot_colors
    ok_bot_coh_energy = lb["coherent_edge_energy"] >= floor_bot_coh_energy
    ok_bot_coh_frac = lb["coherent_edge_fraction"] >= floor_bot_coh_frac
    ok_bot_clone = lb["clone_repetition_score"] <= ceil_bot_clone

    ok_mid_edge = lm["edge_ratio"] >= floor_mid_edge
    ok_mid_colors = lm["mean_block_colors"] >= floor_mid_colors
    ok_mid_coh_energy = lm["coherent_edge_energy"] >= floor_mid_coh_energy

    issues: List[str] = []
    if not ok_bot_edge:
        issues.append(
            f"bottom_band_edge_deficit: {lb['edge_ratio']:.4f} < floor {floor_bot_edge:.4f} "
            f"({min_bottom_edge_ratio_vs_ref:.2f}x ref {rb['edge_ratio']:.4f})"
        )
    if not ok_bot_colors:
        issues.append(
            f"bottom_band_color_deficit: {lb['mean_block_colors']:.2f} < floor {floor_bot_colors:.2f} "
            f"({min_bottom_colors_ratio_vs_ref:.2f}x ref {rb['mean_block_colors']:.2f})"
        )
    if not ok_bot_coh_energy:
        issues.append(
            f"bottom_band_coherent_energy_deficit: {lb['coherent_edge_energy']:.5f} < floor {floor_bot_coh_energy:.5f}"
        )
    if not ok_bot_coh_frac:
        issues.append(
            f"bottom_band_incoherent_noise: coherent_fraction={lb['coherent_edge_fraction']:.4f} < floor {floor_bot_coh_frac:.4f}"
        )
    if not ok_bot_clone:
        issues.append(
            f"bottom_band_clone_repetition: clone_score={lb['clone_repetition_score']:.4f} > ceil {ceil_bot_clone:.4f} "
            f"(ref={rb['clone_repetition_score']:.4f})"
        )
    if not ok_mid_edge:
        issues.append(f"mid_band_edge_deficit: {lm['edge_ratio']:.4f} < floor {floor_mid_edge:.4f}")
    if not ok_mid_colors:
        issues.append(f"mid_band_color_deficit: {lm['mean_block_colors']:.2f} < floor {floor_mid_colors:.2f}")
    if not ok_mid_coh_energy:
        issues.append(f"mid_band_coherent_energy_deficit: {lm['coherent_edge_energy']:.5f} < floor {floor_mid_coh_energy:.5f}")

    checks = {
        "bottom_edge_ok": ok_bot_edge,
        "bottom_colors_ok": ok_bot_colors,
        "bottom_coherent_energy_ok": ok_bot_coh_energy,
        "bottom_coherent_fraction_ok": ok_bot_coh_frac,
        "bottom_non_clone_ok": ok_bot_clone,
        "mid_edge_ok": ok_mid_edge,
        "mid_colors_ok": ok_mid_colors,
        "mid_coherent_energy_ok": ok_mid_coh_energy,
    }
    warnings: List[str] = []
    periodicity_ceil = 0.72 if max_bottom_periodicity is None else float(max_bottom_periodicity)
    bot_periodicity = float(lb.get("periodicity_peak", 0.0))
    if bot_periodicity >= periodicity_ceil:
        warn_msg = (
            f"periodic_bottom_pattern: periodicity_peak={bot_periodicity:.4f} >= {periodicity_ceil:.2f}"
        )
        warnings.append(warn_msg)
        if max_bottom_periodicity is not None:
            checks["bottom_non_periodic_ok"] = False
            issues.append(warn_msg)
    elif max_bottom_periodicity is not None:
        checks["bottom_non_periodic_ok"] = True

    ceil_mid_edge: Optional[float] = None
    if max_mid_edge_ratio_vs_ref is not None:
        ceil_mid_edge = float(max_mid_edge_ratio_vs_ref) * rm["edge_ratio"]
        ok_mid_clutter = lm["edge_ratio"] <= ceil_mid_edge
        checks["mid_edge_clutter_ok"] = ok_mid_clutter
        if not ok_mid_clutter:
            issues.append(
                f"mid_band_edge_clutter_excess: {lm['edge_ratio']:.4f} > ceil {ceil_mid_edge:.4f} "
                f"({float(max_mid_edge_ratio_vs_ref):.2f}x ref {rm['edge_ratio']:.4f})"
            )

    passed = all(checks.values())

    return {
        "tool_id": TOOL_ID_DEPTH_BAND,
        "passed": passed,
        "active_viewport": live_bounds,
        "native_grid": [int(live_native.shape[1]), int(live_native.shape[0])],
        "detected_upscale_k": live_k,
        "upscale_info": live_k_info,
        "ref_count": len(refs_seq),
        "ref_upscale_ks": ref_ks,
        "checks": checks,
        "metrics": {
            "live_bands": live_bands,
            "ref_median_bands": ref_medians,
            "bottom_periodicity_peak": round(bot_periodicity, 4),
            "ratios_vs_ref": {
                "bottom_edge_ratio": round(lb["edge_ratio"] / max(rb["edge_ratio"], 1e-6), 4),
                "bottom_colors_ratio": round(lb["mean_block_colors"] / max(rb["mean_block_colors"], 1e-6), 4),
                "bottom_coherent_ratio": round(lb["coherent_edge_energy"] / max(rb["coherent_edge_energy"], 1e-6), 4),
                "bottom_coherent_fraction_ratio": round(
                    lb["coherent_edge_fraction"] / max(rb["coherent_edge_fraction"], 1e-6), 4
                ),
                "mid_edge_ratio": round(lm["edge_ratio"] / max(rm["edge_ratio"], 1e-6), 4),
                "mid_colors_ratio": round(lm["mean_block_colors"] / max(rm["mean_block_colors"], 1e-6), 4),
                "mid_coherent_ratio": round(lm["coherent_edge_energy"] / max(rm["coherent_edge_energy"], 1e-6), 4),
            },
            "calibrated_thresholds": {
                "floor_bottom_edge": round(floor_bot_edge, 4),
                "floor_bottom_colors": round(floor_bot_colors, 2),
                "floor_bottom_coherent_energy": round(floor_bot_coh_energy, 5),
                "floor_bottom_coherent_fraction": round(floor_bot_coh_frac, 4),
                "ceil_bottom_clone_score": round(ceil_bot_clone, 4),
                "floor_mid_edge": round(floor_mid_edge, 4),
                "ceil_mid_edge": round(ceil_mid_edge, 4) if ceil_mid_edge is not None else None,
                "floor_mid_colors": round(floor_mid_colors, 2),
                "floor_mid_coherent_energy": round(floor_mid_coh_energy, 5),
            },
        },
        "warnings": warnings,
        "issues": issues,
    }


# =============================================================================
# 2. PRIMITIVE-COVERAGE-01
# =============================================================================
def _is_playable_or_fg_entry(item: Dict[str, Any]) -> bool:
    plane = item.get("plane")
    if isinstance(plane, str) and plane.strip().lower() in _PLAYABLE_FG_PLANE_NAMES:
        return True
    if isinstance(plane, (int, float)) and int(plane) in _PLAYABLE_FG_PLANE_IDS:
        return True
    plane_id = item.get("planeId")
    if isinstance(plane_id, (int, float)) and int(plane_id) in _PLAYABLE_FG_PLANE_IDS:
        return True
    return False


def evaluate_primitive_coverage(
    draw_manifest: Sequence[Dict[str, Any]],
    *,
    max_untextured_ratio: float = 0.25,
    min_texture_entropy: float = 1.5,
) -> Dict[str, Any]:
    """
    `PRIMITIVE-COVERAGE-01`:
      Inspects extended `DrawManifestEntry` items (`{id, plane, planeId, geometryKind,
      triCount, hasAlbedo, hasNormal, textureEntropy, screenCoverage, isSkyBackdrop, transient}`)
      on `playable + fg` planes and computes coverage-weighted ratio of untextured primitives
      or fake flat textures (`textureEntropy < min_texture_entropy`).
    """
    total_cov = 0.0
    untextured_cov = 0.0
    fake_flat_cov = 0.0
    analytic_cov = 0.0
    normal_cov = 0.0
    evaluated_items = 0
    offenders: List[Dict[str, Any]] = []

    for item in draw_manifest:
        if not isinstance(item, dict):
            continue
        if bool(item.get("isSkyBackdrop", False)) or bool(item.get("transient", False)):
            continue
        if not _is_playable_or_fg_entry(item):
            continue
        cov = max(0.0, float(item.get("screenCoverage", 0.0)))
        if cov <= 0.0:
            continue

        evaluated_items += 1
        total_cov += cov

        geom_kind = str(item.get("geometryKind", "unknown")).strip().lower()
        is_analytic = geom_kind in _ANALYTIC_PRIMITIVE_KINDS
        if is_analytic:
            analytic_cov += cov

        has_albedo = bool(item.get("hasAlbedo", False))
        has_normal = bool(item.get("hasNormal", False))
        if has_normal:
            normal_cov += cov

        raw_entropy = item.get("textureEntropy", None)
        entropy_val: Optional[float] = float(raw_entropy) if raw_entropy is not None else None

        reason: Optional[str] = None
        if not has_albedo:
            untextured_cov += cov
            reason = "no_albedo_texture"
        elif entropy_val is not None and entropy_val < min_texture_entropy:
            fake_flat_cov += cov
            reason = f"low_texture_entropy({entropy_val:.2f}<{min_texture_entropy:.2f})"

        if reason is not None:
            offenders.append({
                "id": str(item.get("id", "unnamed")),
                "plane": item.get("plane", item.get("planeId")),
                "geometryKind": geom_kind,
                "triCount": int(item.get("triCount", 0)),
                "hasAlbedo": has_albedo,
                "textureEntropy": round(entropy_val, 3) if entropy_val is not None else None,
                "screenCoverage": round(cov, 4),
                "reason": reason,
            })

    offenders.sort(key=lambda x: x["screenCoverage"], reverse=True)

    if total_cov <= 1e-9:
        return {
            "tool_id": TOOL_ID_PRIMITIVE_COV,
            "passed": False,
            "evaluated_items": 0,
            "metrics": {
                "total_playable_fg_coverage": 0.0,
                "untextured_or_flat_ratio": 1.0,
                "untextured_ratio": 1.0,
                "fake_flat_texture_ratio": 0.0,
                "analytic_primitive_ratio": 0.0,
                "normal_mapped_ratio": 0.0,
            },
            "offenders": [],
            "issues": ["no_playable_or_fg_draw_items"],
        }

    bad_cov = untextured_cov + fake_flat_cov
    bad_ratio = bad_cov / total_cov
    passed = bad_ratio <= max_untextured_ratio

    issues: List[str] = []
    if not passed:
        issues.append(
            f"excessive_untextured_or_flat_coverage: ratio={bad_ratio:.4f} > max {max_untextured_ratio:.4f} "
            f"(no_albedo={untextured_cov / total_cov:.4f}, fake_flat={fake_flat_cov / total_cov:.4f})"
        )

    return {
        "tool_id": TOOL_ID_PRIMITIVE_COV,
        "passed": passed,
        "evaluated_items": evaluated_items,
        "metrics": {
            "total_playable_fg_coverage": round(total_cov, 4),
            "untextured_or_flat_ratio": round(bad_ratio, 4),
            "untextured_ratio": round(untextured_cov / total_cov, 4),
            "fake_flat_texture_ratio": round(fake_flat_cov / total_cov, 4),
            "analytic_primitive_ratio": round(analytic_cov / total_cov, 4),
            "normal_mapped_ratio": round(normal_cov / total_cov, 4),
        },
        "offenders": offenders,
        "issues": issues,
    }


# =============================================================================
# 3. TEXEL-ID-HONESTY-01
# =============================================================================
def evaluate_texel_id_honesty(
    texel_id_img_path: ImageInput,
    *,
    min_authorized_ratio: float = 0.35,
    draw_manifest: Optional[Sequence[Dict[str, Any]]] = None,
    max_manifest_overclaim_ratio: float = 1.45,
    max_manifest_overclaim_margin: float = 0.15,
    min_texture_entropy: float = 1.5,
    min_unique_active_colors: int = 16,
    letterbox_crop: bool = True,
) -> Dict[str, Any]:
    """
    `TEXEL-ID-HONESTY-01`:
      1. Verifies `texel_id` debug pass carries authentic non-black textured coverage
         (`>= min_authorized_ratio`) with real color diversity (blocks flat-color spoofing).
      2. When `draw_manifest` is supplied, verifies `texel_id` coverage does not wildly
         exceed the actual textured-mesh coverage reported by the draw manifest (blocking
         synthetic world-coordinate hash grids painted onto untextured primitive boxes).
    """
    raw = _load_rgb_u8(texel_id_img_path)
    crop, bounds = _crop_active(raw, letterbox_crop)

    active = np.any(crop > 8, axis=-1)
    texel_coverage = float(np.mean(active))

    if np.any(active):
        act_px = crop[active]
        # Pack exact 24-bit RGB to verify non-flat hash variation
        codes = (
            (act_px[:, 0].astype(np.int32) << 16)
            | (act_px[:, 1].astype(np.int32) << 8)
            | act_px[:, 2].astype(np.int32)
        )
        unique_colors = int(len(np.unique(codes)))
    else:
        unique_colors = 0

    ok_coverage = texel_coverage >= min_authorized_ratio
    ok_non_flat = unique_colors >= min_unique_active_colors

    manifest_textured_cov: Optional[float] = None
    overclaim_excess: Optional[float] = None
    overclaim_ratio: Optional[float] = None
    ok_manifest_honesty = True

    if draw_manifest is not None:
        raw_tex_cov = 0.0
        for item in draw_manifest:
            if not isinstance(item, dict):
                continue
            if bool(item.get("isSkyBackdrop", False)) or bool(item.get("transient", False)):
                continue
            cov = max(0.0, float(item.get("screenCoverage", 0.0)))
            if cov <= 0.0:
                continue
            has_albedo = bool(item.get("hasAlbedo", False))
            raw_ent = item.get("textureEntropy", None)
            ent_ok = (raw_ent is None) or (float(raw_ent) >= min_texture_entropy)
            if has_albedo and ent_ok:
                raw_tex_cov += cov
        manifest_textured_cov = min(1.0, raw_tex_cov)
        overclaim_excess = texel_coverage - manifest_textured_cov
        overclaim_ratio = texel_coverage / max(manifest_textured_cov, 0.01)
        if (overclaim_excess > max_manifest_overclaim_margin) or (
            overclaim_excess > 0.08 and overclaim_ratio > max_manifest_overclaim_ratio
        ):
            ok_manifest_honesty = False

    issues: List[str] = []
    if not ok_coverage:
        issues.append(
            f"insufficient_texel_id_coverage: {texel_coverage:.4f} < min {min_authorized_ratio:.4f}"
        )
    if not ok_non_flat:
        issues.append(
            f"texel_id_flat_spoof: unique_active_colors={unique_colors} < min {min_unique_active_colors}"
        )
    if not ok_manifest_honesty:
        issues.append(
            f"synthetic_texel_id_overclaim: texel_id_coverage={texel_coverage:.4f} vs "
            f"manifest_textured_coverage={manifest_textured_cov:.4f} "
            f"(excess={overclaim_excess:.4f}, ratio={overclaim_ratio:.2f}x)"
        )

    checks = {
        "authorized_coverage_ok": ok_coverage,
        "non_flat_hash_ok": ok_non_flat,
        "manifest_consistency_ok": ok_manifest_honesty,
    }

    return {
        "tool_id": TOOL_ID_TEXEL_HONESTY,
        "passed": all(checks.values()),
        "active_viewport": bounds,
        "checks": checks,
        "metrics": {
            "texel_id_coverage": round(texel_coverage, 4),
            "unique_active_colors": unique_colors,
            "manifest_textured_coverage": round(manifest_textured_cov, 4) if manifest_textured_cov is not None else None,
            "overclaim_excess": round(overclaim_excess, 4) if overclaim_excess is not None else None,
            "overclaim_ratio": round(overclaim_ratio, 3) if overclaim_ratio is not None else None,
        },
        "issues": issues,
    }


# =============================================================================
# 4. FG-PRESENCE-01
# =============================================================================
def _analyze_connected_components(
    mask: np.ndarray,
    *,
    min_area_ratio: float = 0.0025,
) -> Tuple[List[Dict[str, float]], int]:
    """
    Fast pure-Python BFS 4-connected component analysis (downsampled mildly if wide > 320px).
    Returns meaningful component descriptors (area_ratio, bbox_fill, perim_to_bbox_ratio,
    width_frac, height_frac) and total component count.
    """
    h0, w0 = mask.shape
    stride = max(1, w0 // 320)
    m = mask[::stride, ::stride] if stride > 1 else mask
    h, w = m.shape
    total = max(1, h * w)
    min_px = max(4, int(round(total * min_area_ratio)))

    if not np.any(m):
        return [], 0

    visited = np.zeros_like(m, dtype=bool)
    components: List[Dict[str, float]] = []

    ys, xs = np.nonzero(m)
    for sy, sx in zip(ys.tolist(), xs.tolist()):
        if visited[sy, sx]:
            continue
        q: deque[Tuple[int, int]] = deque([(sy, sx)])
        visited[sy, sx] = True
        area = 0
        perim = 0
        min_y = max_y = sy
        min_x = max_x = sx

        while q:
            cy, cx = q.popleft()
            area += 1
            if cy < min_y:
                min_y = cy
            if cy > max_y:
                max_y = cy
            if cx < min_x:
                min_x = cx
            if cx > max_x:
                max_x = cx

            # 4-neighbor check: count boundary edges (both non-mask neighbors & image edge)
            if cy > 0 and m[cy - 1, cx]:
                if not visited[cy - 1, cx]:
                    visited[cy - 1, cx] = True
                    q.append((cy - 1, cx))
            else:
                perim += 1

            if cy + 1 < h and m[cy + 1, cx]:
                if not visited[cy + 1, cx]:
                    visited[cy + 1, cx] = True
                    q.append((cy + 1, cx))
            else:
                perim += 1

            if cx > 0 and m[cy, cx - 1]:
                if not visited[cy, cx - 1]:
                    visited[cy, cx - 1] = True
                    q.append((cy, cx - 1))
            else:
                perim += 1

            if cx + 1 < w and m[cy, cx + 1]:
                if not visited[cy, cx + 1]:
                    visited[cy, cx + 1] = True
                    q.append((cy, cx + 1))
            else:
                perim += 1

        if area >= min_px:
            bw = max_x - min_x + 1
            bh = max_y - min_y + 1
            bbox_area = max(1, bw * bh)
            bbox_perim = max(4, 2 * (bw + bh))
            components.append({
                "area_ratio": round(float(area / total), 5),
                "bbox_fill": round(float(area / bbox_area), 4),
                "perim_to_bbox_ratio": round(float(perim / bbox_perim), 4),
                "width_frac": round(float(bw / w), 4),
                "height_frac": round(float(bh / h), 4),
            })

    components.sort(key=lambda c: c["area_ratio"], reverse=True)
    return components, len(components)


def evaluate_fg_presence(
    layer_mask_img_path: ImageInput,
    *,
    min_fg_ratio: float = 0.05,
    max_fg_ratio: float = 0.28,
    min_components: int = 2,
    min_component_area_ratio: float = 0.0025,
    palette_hex: Optional[Dict[str, str]] = None,
    letterbox_crop: bool = True,
    min_edge_framing_share: float = 0.22,
) -> Dict[str, Any]:
    """
    `FG-PRESENCE-01`:
      Complements `R-OCC` upper bound with a lower bound on foreground silhouette presence,
      connected-component count (`>= min_components`), and anti-solid-bar shape complexity
      (blocks single giant black framing bars or trivial full-span solid rectangles).
      Accepts canonical 5-class layer masks (matching `readability_25d_gate.py`) or grayscale
      binary foreground masks.
    """
    raw = _load_rgb_u8(layer_mask_img_path)
    crop, bounds = _crop_active(raw, letterbox_crop)

    masks, cls_meta = classify_layer_mask(crop, palette_hex=palette_hex)
    fg_mask = masks["foreground"]
    mask_mode = "5class_layer_mask"

    # Transparent binary/grayscale fallback ONLY when image is strictly grayscale and unclassified
    is_grayscale = bool(np.all(crop[:, :, 0] == crop[:, :, 1]) and np.all(crop[:, :, 1] == crop[:, :, 2]))
    if cls_meta["unclassified_ratio"] > 0.80 and is_grayscale:
        fg_mask = crop[:, :, 0] > 127
        mask_mode = "binary_grayscale_mask"

    # Strip uniform non-black letterbox border bands on 5-class semantic masks
    # when detect_active_viewport_bounds did not detect dark letterbox bars.
    if letterbox_crop and (not bounds["letterbox_detected"]) and mask_mode == "5class_layer_mask":
        ch, cw = crop.shape[:2]
        min_bar_rows = max(1, int(math.ceil(ch * 0.02)))
        max_bar_rows = max(min_bar_rows, int(ch * 0.25))
        row_std = np.std(crop.astype(np.float32), axis=1)
        row_is_const = np.max(row_std, axis=1) == 0.0
        top_border = crop[0, 0, :]
        bot_border = crop[ch - 1, 0, :]
        if np.array_equal(top_border, bot_border) and (not bool(fg_mask[0, 0])):
            u_top = 0
            for y in range(min(ch, max_bar_rows)):
                if row_is_const[y] and np.array_equal(crop[y, 0, :], top_border):
                    u_top = y + 1
                else:
                    break
            u_bot = ch
            for y in range(ch - 1, max(-1, ch - max_bar_rows - 1), -1):
                if row_is_const[y] and np.array_equal(crop[y, 0, :], bot_border):
                    u_bot = y
                else:
                    break
            bot_bar_rows = ch - u_bot
            if u_top >= min_bar_rows and bot_bar_rows >= min_bar_rows and (u_bot - u_top) >= int(ch * 0.45):
                crop = crop[u_top:u_bot, :, :]
                fg_mask = fg_mask[u_top:u_bot, :]
                excluded = u_top + bot_bar_rows
                bounds = {
                    "image_height": int(raw.shape[0]),
                    "image_width": int(raw.shape[1]),
                    "active_y_top": int(bounds["active_y_top"] + u_top),
                    "active_y_bottom": int(bounds["active_y_top"] + u_bot),
                    "active_height": int(u_bot - u_top),
                    "excluded_letterbox_rows": int(bounds["excluded_letterbox_rows"] + excluded),
                    "letterbox_detected": True,
                }

    fg_ratio = float(np.mean(fg_mask))
    components, comp_count = _analyze_connected_components(fg_mask, min_area_ratio=min_component_area_ratio)

    # Silhouette complexity / anti-solid-bar check:
    # A solid axis-aligned full-width (or full-height) black framing bar has bbox_fill ~ 1.0,
    # perim_to_bbox_ratio ~ 1.0, and spans >= 80% of the viewport width or height.
    if components:
        tot_w = sum(c["area_ratio"] for c in components)
        mean_bbox_fill = sum(c["bbox_fill"] * c["area_ratio"] for c in components) / max(tot_w, 1e-9)
        mean_perim_ratio = sum(c["perim_to_bbox_ratio"] * c["area_ratio"] for c in components) / max(tot_w, 1e-9)
        max_span_frac = max(max(c["width_frac"], c["height_frac"]) for c in components)
    else:
        mean_bbox_fill = 0.0
        mean_perim_ratio = 0.0
        max_span_frac = 0.0

    is_solid_bar_hack = (
        len(components) > 0
        and mean_bbox_fill >= 0.96
        and mean_perim_ratio <= 1.03
        and max_span_frac >= 0.80
    )

    slab_area_ratio = sum(
        c["area_ratio"]
        for c in components
        if max(c["width_frac"], c["height_frac"]) >= 0.92 and c["bbox_fill"] >= 0.65
    )
    non_slab_fg_ratio = max(0.0, fg_ratio - slab_area_ratio)
    slab_dominance_ratio = min(1.0, slab_area_ratio / fg_ratio) if fg_ratio > 1e-9 else 0.0
    is_slab_dominant = (fg_ratio > 1e-9) and (slab_dominance_ratio > 0.92) and (non_slab_fg_ratio < 0.015)

    strip_area_ratio = sum(
        c["area_ratio"]
        for c in components
        if max(c["width_frac"], c["height_frac"]) >= 0.94 and c["bbox_fill"] >= 0.42
    )
    non_strip_fg_ratio = max(0.0, fg_ratio - strip_area_ratio)
    is_strip_without_clusters = (
        (fg_ratio > 1e-9)
        and ((strip_area_ratio / fg_ratio) > 0.92)
        and (non_strip_fg_ratio < 0.012)
        and (comp_count <= 2)
    )

    wire_fg_ratio = sum(
        c["area_ratio"]
        for c in components
        if c["bbox_fill"] < 0.12 and max(c["width_frac"], c["height_frac"]) >= 0.25
    )
    substantive_fg_ratio = max(0.0, non_slab_fg_ratio - wire_fg_ratio)
    is_wire_padding = (
        fg_ratio >= min_fg_ratio
        and (wire_fg_ratio / max(fg_ratio, 1e-9)) > 0.55
        and substantive_fg_ratio < 0.025
    )

    ok_min_ratio = fg_ratio >= min_fg_ratio
    ok_max_ratio = fg_ratio <= max_fg_ratio
    ok_components = comp_count >= min_components
    ok_complexity = (len(components) > 0) and (not is_solid_bar_hack)
    ok_non_slab = (not is_slab_dominant) and (not is_strip_without_clusters)
    ok_non_wire = not is_wire_padding

    fh, fw = fg_mask.shape
    left_end = max(1, int(round(fw * 0.22)))
    right_start = min(fw - 1, int(round(fw * 0.78)))
    top_end = max(1, int(round(fh * 0.16)))
    bot_start = min(fh - 1, int(round(fh * 0.84)))
    edge_band_mask = np.zeros((fh, fw), dtype=bool)
    edge_band_mask[:, :left_end] = True
    edge_band_mask[:, right_start:] = True
    edge_band_mask[:top_end, :] = True
    edge_band_mask[bot_start:, :] = True
    edge_framing_share = float(np.sum(fg_mask & edge_band_mask) / max(int(np.sum(fg_mask)), 1))
    ok_edge_framing = not (fg_ratio >= min_fg_ratio and edge_framing_share < min_edge_framing_share)

    issues: List[str] = []
    if not ok_min_ratio:
        issues.append(f"fg_presence_too_sparse: fg_ratio={fg_ratio:.4f} < min {min_fg_ratio:.4f}")
    if not ok_max_ratio:
        issues.append(f"fg_presence_excessive: fg_ratio={fg_ratio:.4f} > max {max_fg_ratio:.4f}")
    if not ok_components:
        issues.append(f"fg_insufficient_components: count={comp_count} < min {min_components}")
    if is_solid_bar_hack:
        issues.append(
            f"fg_solid_bar_degenerate: mean_bbox_fill={mean_bbox_fill:.3f}, "
            f"perim_to_bbox={mean_perim_ratio:.3f}, max_span={max_span_frac:.3f}"
        )
    if is_slab_dominant:
        issues.append(
            f"fg_slab_dominant_without_silhouettes: slab_dominance_ratio={slab_dominance_ratio:.4f} > 0.92, "
            f"non_slab_fg_ratio={non_slab_fg_ratio:.4f} < 0.015"
        )
    if is_strip_without_clusters:
        issues.append(
            f"fg_full_width_strip_without_clusters: strip_dominance={strip_area_ratio / fg_ratio:.4f} > 0.92, "
            f"non_strip_fg_ratio={non_strip_fg_ratio:.4f} < 0.012, comp_count={comp_count} <= 2"
        )
    if not ok_non_wire:
        issues.append(
            f"fg_wire_only_padding: wire_fg_ratio={wire_fg_ratio:.4f} "
            f"({wire_fg_ratio / max(fg_ratio, 1e-9):.2%} of fg_ratio), "
            f"substantive_fg_ratio={substantive_fg_ratio:.4f} < 0.025"
        )
    if not ok_edge_framing:
        issues.append(
            f"fg_missing_edge_framing: edge_framing_share={edge_framing_share:.4f} < min {min_edge_framing_share:.2f}"
        )

    checks = {
        "fg_min_ratio_ok": ok_min_ratio,
        "fg_max_ratio_ok": ok_max_ratio,
        "fg_component_count_ok": ok_components,
        "fg_silhouette_complexity_ok": ok_complexity,
        "fg_non_slab_presence_ok": ok_non_slab,
        "fg_non_wire_mass_ok": ok_non_wire,
        "fg_edge_framing_ok": ok_edge_framing,
    }

    return {
        "tool_id": TOOL_ID_FG_PRESENCE,
        "passed": all(checks.values()),
        "mask_mode": mask_mode,
        "active_viewport": bounds,
        "checks": checks,
        "metrics": {
            "fg_ratio": round(fg_ratio, 4),
            "non_slab_fg_ratio": round(non_slab_fg_ratio, 4),
            "slab_dominance_ratio": round(slab_dominance_ratio, 4),
            "non_strip_fg_ratio": round(non_strip_fg_ratio, 4),
            "wire_fg_ratio": round(wire_fg_ratio, 4),
            "substantive_fg_ratio": round(substantive_fg_ratio, 4),
            "edge_framing_share": round(edge_framing_share, 4),
            "component_count": comp_count,
            "mean_bbox_fill": round(mean_bbox_fill, 4),
            "mean_perim_to_bbox_ratio": round(mean_perim_ratio, 4),
            "max_component_span_frac": round(max_span_frac, 4),
            "components": components[:12],
        },
        "issues": issues,
    }


# =============================================================================
# 5. BLUR-BUDGET-01
# =============================================================================
def _compute_band_low_hf_ratios(
    rgb_native: np.ndarray,
    *,
    low_hf_grad_threshold: float = 0.018,
) -> Dict[str, float]:
    lab = rgb_to_oklab(rgb_native.astype(np.float32))
    L = lab[:, :, 0].astype(np.float32)
    _, _, gmag = _sobel_gradients(L)
    local_hf = _box_mean_2d(gmag, radius=2)

    h = L.shape[0]
    y_mid = max(1, int(round(h * 0.30)))
    y_bot = max(y_mid + 1, int(round(h * 0.70)))
    return {
        "top": round(float(np.mean(local_hf[:y_mid, :] < low_hf_grad_threshold)), 4),
        "mid": round(float(np.mean(local_hf[y_mid:y_bot, :] < low_hf_grad_threshold)), 4),
        "bottom": round(float(np.mean(local_hf[y_bot:, :] < low_hf_grad_threshold)), 4),
    }


def evaluate_blur_budget(
    live_img_path: ImageInput,
    no_dof_img_path: ImageInput,
    ref_img_paths: Optional[Union[ImageInput, Sequence[ImageInput]]] = None,
    *,
    letterbox_crop: bool = True,
    max_mid_low_hf_ratio: float = 0.72,
    max_bottom_low_hf_ratio: float = 0.72,
    low_hf_grad_threshold: float = 0.018,
    dof_diff_threshold: float = 0.025,
    min_dof_source_detail_ratio: float = 0.35,
    min_dof_source_grad: float = 0.020,
) -> Dict[str, Any]:
    """
    `BLUR-BUDGET-01`:
      1. Evaluates per-band low-HF pixel ratio on the native grid (optionally self-calibrated
         from `ref_img_paths`).
      2. Checks that pixels significantly modified by DOF (`|live - no_dof| > dof_diff_threshold`
         in OKLab) actually possessed real high-frequency detail in `no_dof` (forbids fake
         bokeh/haze over empty flat planes).
    """
    live_raw = _load_rgb_u8(live_img_path)
    nodof_raw = _load_rgb_u8(no_dof_img_path)

    live_crop, bounds = _crop_active(live_raw, letterbox_crop)
    y0, y1 = bounds["active_y_top"], bounds["active_y_bottom"]
    if nodof_raw.shape[:2] == live_raw.shape[:2]:
        nodof_crop = nodof_raw[y0:y1, :, :]
    else:
        nodof_crop = np.asarray(
            Image.fromarray(nodof_raw, mode="RGB").resize(
                (live_crop.shape[1], live_crop.shape[0]), Image.Resampling.NEAREST
            ),
            dtype=np.uint8,
        )

    # Prefer upscale factor detected on `no_dof` (since HD optical blur on `live` can mask
    # the underlying pixel grid); fall back to `live` if `no_dof` is native.
    k_nd, oy_nd, ox_nd, _ = detect_pixel_upscale_factor(nodof_crop)
    if k_nd > 1:
        k, oy, ox = k_nd, oy_nd, ox_nd
    else:
        k, oy, ox, _ = detect_pixel_upscale_factor(live_crop)

    live_native = downsample_to_native_grid(live_crop, k, oy, ox)
    nodof_native = downsample_to_native_grid(nodof_crop, k, oy, ox)

    live_low_hf = _compute_band_low_hf_ratios(live_native, low_hf_grad_threshold=low_hf_grad_threshold)
    nodof_low_hf = _compute_band_low_hf_ratios(nodof_native, low_hf_grad_threshold=low_hf_grad_threshold)

    # Optional self-calibration against North-Star reference images
    ref_low_hf_med: Optional[Dict[str, float]] = None
    eff_max_mid = max_mid_low_hf_ratio
    eff_max_bottom = max_bottom_low_hf_ratio
    if ref_img_paths is not None:
        refs_seq = (
            [ref_img_paths]
            if isinstance(ref_img_paths, (Path, str, np.ndarray, Image.Image))
            else list(ref_img_paths)
        )
        if refs_seq:
            ref_samples = []
            for rp in refs_seq:
                rr = _load_rgb_u8(rp)
                rc, _ = _crop_active(rr, letterbox_crop)
                rk, roy, rox, _ = detect_pixel_upscale_factor(rc)
                rn = downsample_to_native_grid(rc, rk, roy, rox)
                ref_samples.append(_compute_band_low_hf_ratios(rn, low_hf_grad_threshold=low_hf_grad_threshold))
            ref_low_hf_med = {
                b: round(float(np.median([s[b] for s in ref_samples])), 4)
                for b in ("top", "mid", "bottom")
            }
            eff_max_mid = float(np.clip(ref_low_hf_med["mid"] + 0.18, 0.25, 0.85))
            eff_max_bottom = float(np.clip(ref_low_hf_med["bottom"] + 0.18, 0.25, 0.85))

    # DOF source-detail check: pixels altered by DOF must have had real structure in `no_dof`
    lab_live = rgb_to_oklab(live_native.astype(np.float32))
    lab_nodof = rgb_to_oklab(nodof_native.astype(np.float32))
    dof_delta = np.sqrt(np.sum((lab_live - lab_nodof) ** 2, axis=-1))
    dof_mask = dof_delta > dof_diff_threshold
    dof_affected_ratio = float(np.mean(dof_mask))

    _, _, nodof_gmag = _sobel_gradients(lab_nodof[:, :, 0].astype(np.float32))
    nodof_local_hf = _box_mean_2d(nodof_gmag, radius=2)

    if dof_affected_ratio >= 0.008:
        src_vals = nodof_local_hf[dof_mask]
        dof_source_detail_ratio = float(np.mean(src_vals >= min_dof_source_grad))
        dof_source_mean_grad = float(np.mean(src_vals))
        ok_dof_source = (dof_source_detail_ratio >= min_dof_source_detail_ratio) and (
            dof_source_mean_grad >= min_dof_source_grad * 0.85
        )
    else:
        # DOF inactive or negligible (<0.8% pixels) -> no fake bokeh over flat planes
        dof_source_detail_ratio = 1.0
        dof_source_mean_grad = float(np.mean(nodof_local_hf))
        ok_dof_source = True

    ok_mid_hf = live_low_hf["mid"] <= eff_max_mid
    ok_bot_hf = live_low_hf["bottom"] <= eff_max_bottom

    issues: List[str] = []
    if not ok_mid_hf:
        issues.append(
            f"playable_band_over_blurred: mid_low_hf_ratio={live_low_hf['mid']:.4f} > max {eff_max_mid:.4f}"
        )
    if not ok_bot_hf:
        issues.append(
            f"bottom_band_over_blurred: bottom_low_hf_ratio={live_low_hf['bottom']:.4f} > max {eff_max_bottom:.4f}"
        )
    if not ok_dof_source:
        issues.append(
            f"dof_over_flat_empty_plane: dof_source_detail_ratio={dof_source_detail_ratio:.4f} "
            f"(min {min_dof_source_detail_ratio:.2f}), source_mean_grad={dof_source_mean_grad:.4f}"
        )

    checks = {
        "mid_band_sharpness_ok": ok_mid_hf,
        "bottom_band_blur_budget_ok": ok_bot_hf,
        "dof_source_detail_ok": ok_dof_source,
    }

    return {
        "tool_id": TOOL_ID_BLUR_BUDGET,
        "passed": all(checks.values()),
        "active_viewport": bounds,
        "detected_upscale_k": k,
        "native_grid": [int(live_native.shape[1]), int(live_native.shape[0])],
        "checks": checks,
        "metrics": {
            "live_band_low_hf": live_low_hf,
            "no_dof_band_low_hf": nodof_low_hf,
            "ref_median_band_low_hf": ref_low_hf_med,
            "eff_max_mid_low_hf": round(eff_max_mid, 4),
            "eff_max_bottom_low_hf": round(eff_max_bottom, 4),
            "dof_affected_ratio": round(dof_affected_ratio, 4),
            "dof_source_detail_ratio": round(dof_source_detail_ratio, 4),
            "dof_source_mean_grad": round(dof_source_mean_grad, 5),
        },
        "issues": issues,
    }


# =============================================================================
# 6. POST-QUANTIZATION-01
# =============================================================================
def evaluate_post_quantization(
    bloom_on_img_path: ImageInput,
    bloom_off_img_path: ImageInput,
    pixel_scale_k: int = 2,
    *,
    letterbox_crop: bool = True,
    max_phase_lock_ratio: float = 0.85,
    hd_optics_threshold: float = 0.65,
    halo_diff_threshold: float = 1.5,
    smooth_base_grad_max: float = 8.0,
    min_active_halo_pixels: int = 64,
) -> Dict[str, Any]:
    """
    `POST-QUANTIZATION-01`:
      Computes the optical delta `delta = |bloom_on - bloom_off|` in smooth halo regions and
      checks what fraction of non-zero horizontal/vertical finite differences fall strictly on
      a single phase modulo `pixel_scale_k`.

      - If `phase_lock_ratio >= 0.85`: bloom/fog/optics were rendered at low-res and
        NEAREST-upscaled into `k x k` mosaic blocks -> `passed=False`, `hd_optics=False`.
      - True HD optical compositing produces smooth per-display-pixel ramps across all phases
        (`phase_lock_ratio < 0.65`) -> `passed=True`, `hd_optics=True`.
    """
    k = int(pixel_scale_k)
    on_raw = _load_rgb_u8(bloom_on_img_path)
    off_raw = _load_rgb_u8(bloom_off_img_path)

    on_crop, bounds = _crop_active(on_raw, letterbox_crop)
    y0, y1 = bounds["active_y_top"], bounds["active_y_bottom"]
    if off_raw.shape[:2] == on_raw.shape[:2]:
        off_crop = off_raw[y0:y1, :, :]
    else:
        off_crop = np.asarray(
            Image.fromarray(off_raw, mode="RGB").resize(
                (on_crop.shape[1], on_crop.shape[0]), Image.Resampling.NEAREST
            ),
            dtype=np.uint8,
        )

    if k <= 1:
        k_det, _, _, _ = detect_pixel_upscale_factor(off_crop)
        k = k_det
        if k <= 1:
            return {
                "tool_id": TOOL_ID_POST_QUANT,
                "passed": True,
                "hd_optics": True,
                "pixel_scale_k": 1,
                "active_viewport": bounds,
                "checks": {"not_nearest_quantized": True, "hd_optics_smooth": True},
                "metrics": {"phase_lock_ratio": 0.0, "active_halo_pixels": 0},
                "issues": [],
            }

    on_f = on_crop.astype(np.float32)
    off_f = off_crop.astype(np.float32)
    delta_rgb = np.abs(on_f - off_f)
    delta = np.max(delta_rgb, axis=-1)

    not_clipped = np.max(on_f, axis=-1) < 253.0
    halo_mask = (delta >= halo_diff_threshold) & not_clipped
    active_halo_px = int(np.sum(halo_mask))

    if active_halo_px < min_active_halo_pixels:
        return {
            "tool_id": TOOL_ID_POST_QUANT,
            "passed": False,
            "hd_optics": False,
            "pixel_scale_k": k,
            "active_viewport": bounds,
            "checks": {"halo_present": False, "not_nearest_quantized": False, "hd_optics_smooth": False},
            "metrics": {
                "phase_lock_ratio": 0.0,
                "phase_lock_x": 0.0,
                "phase_lock_y": 0.0,
                "active_halo_pixels": active_halo_px,
            },
            "issues": [f"no_optical_halo_detected: active_halo_pixels={active_halo_px} < min {min_active_halo_pixels}"],
        }

    # Restrict finite differences to pairs inside halo where the underlying `bloom_off` scene
    # is locally smooth (avoids nonlinear tonemap cross-talk at sharp 2x base-pixel edges!)
    off_dx = np.max(np.abs(off_f[:, 1:, :] - off_f[:, :-1, :]), axis=-1)
    off_dy = np.max(np.abs(off_f[1:, :, :] - off_f[:-1, :, :]), axis=-1)

    pair_halo_x = halo_mask[:, 1:] & halo_mask[:, :-1]
    pair_halo_y = halo_mask[1:, :] & halo_mask[:-1, :]

    smooth_x = pair_halo_x & (off_dx <= smooth_base_grad_max)
    smooth_y = pair_halo_y & (off_dy <= smooth_base_grad_max)

    # Fall back to all non-clipped halo pairs if base scene has ultra-dense micro-contrast everywhere
    use_x = smooth_x if int(np.sum(smooth_x)) >= 32 else pair_halo_x
    use_y = smooth_y if int(np.sum(smooth_y)) >= 32 else pair_halo_y

    # Non-zero finite differences in optical delta
    ddx = (np.max(np.abs(delta_rgb[:, 1:, :] - delta_rgb[:, :-1, :]), axis=-1) >= 1.0) & use_x
    ddy = (np.max(np.abs(delta_rgb[1:, :, :] - delta_rgb[:-1, :, :]), axis=-1) >= 1.0) & use_y

    phase_counts_x = [int(np.sum(ddx[:, p::k])) for p in range(k)]
    phase_counts_y = [int(np.sum(ddy[q::k, :])) for q in range(k)]
    tot_x = sum(phase_counts_x)
    tot_y = sum(phase_counts_y)

    lock_x = (max(phase_counts_x) / float(tot_x)) if tot_x >= 16 else None
    lock_y = (max(phase_counts_y) / float(tot_y)) if tot_y >= 16 else None

    if lock_x is not None and lock_y is not None:
        phase_lock_ratio = 0.5 * (lock_x + lock_y)
    elif lock_x is not None:
        phase_lock_ratio = lock_x
    elif lock_y is not None:
        phase_lock_ratio = lock_y
    else:
        return {
            "tool_id": TOOL_ID_POST_QUANT,
            "passed": False,
            "hd_optics": False,
            "pixel_scale_k": k,
            "active_viewport": bounds,
            "checks": {"halo_present": True, "not_nearest_quantized": False, "hd_optics_smooth": False},
            "metrics": {
                "phase_lock_ratio": 1.0,
                "phase_lock_x": None,
                "phase_lock_y": None,
                "active_halo_pixels": active_halo_px,
                "nonzero_diff_x": tot_x,
                "nonzero_diff_y": tot_y,
            },
            "issues": ["flat_constant_optical_delta: no smooth optical gradient transitions found"],
        }

    not_quantized = phase_lock_ratio < max_phase_lock_ratio
    hd_optics = phase_lock_ratio < hd_optics_threshold

    issues: List[str] = []
    if not not_quantized:
        issues.append(
            f"lowres_nearest_post_quantization_detected: phase_lock_ratio={phase_lock_ratio:.4f} "
            f">= max {max_phase_lock_ratio:.2f} at k={k}"
        )

    return {
        "tool_id": TOOL_ID_POST_QUANT,
        "passed": not_quantized,
        "hd_optics": hd_optics,
        "pixel_scale_k": k,
        "active_viewport": bounds,
        "checks": {
            "halo_present": True,
            "not_nearest_quantized": not_quantized,
            "hd_optics_smooth": hd_optics,
        },
        "metrics": {
            "phase_lock_ratio": round(phase_lock_ratio, 4),
            "phase_lock_x": round(lock_x, 4) if lock_x is not None else None,
            "phase_lock_y": round(lock_y, 4) if lock_y is not None else None,
            "phase_counts_x": phase_counts_x,
            "phase_counts_y": phase_counts_y,
            "active_halo_pixels": active_halo_px,
            "smooth_halo_pairs_x": int(np.sum(use_x)),
            "smooth_halo_pairs_y": int(np.sum(use_y)),
        },
        "issues": issues,
    }


# =============================================================================
# Local Degradation Probes (Anti-Goodhart Suite)
# =============================================================================
def _kmeans_4_colors(pixels_f32: np.ndarray, *, seed: int = 42, iters: int = 12) -> np.ndarray:
    """Deterministic pure-NumPy 4-color k-means returning `(4, 3)` float32 centroids."""
    rng = np.random.default_rng(seed)
    n = pixels_f32.shape[0]
    if n <= 4:
        out = np.zeros((4, 3), dtype=np.float32)
        out[:n] = pixels_f32
        return out
    sample_n = min(n, 4096)
    idx = rng.choice(n, size=sample_n, replace=False)
    pts = pixels_f32[idx]
    # Spread initial centroids via quantiles of luminance for determinism & stability
    lum = 0.299 * pts[:, 0] + 0.587 * pts[:, 1] + 0.114 * pts[:, 2]
    order = np.argsort(lum)
    init_idx = [order[int(round(q * (sample_n - 1)))] for q in (0.12, 0.37, 0.63, 0.88)]
    centroids = pts[init_idx].copy()

    for _ in range(iters):
        d2 = np.sum((pts[:, None, :] - centroids[None, :, :]) ** 2, axis=-1)
        labels = np.argmin(d2, axis=1)
        for c in range(4):
            sel = pts[labels == c]
            if len(sel) > 0:
                centroids[c] = np.mean(sel, axis=0)
    return centroids


def generate_local_degradation_probes(
    ref_img: ImageInput,
    *,
    letterbox_crop: bool = True,
    blur_sigma: float = 8.0,
    seed: int = 42,
) -> Dict[str, np.ndarray]:
    """
    Generate the 3 local bottom-30%-band Anti-Goodhart degradation probes while leaving
    the top 70% of the active viewport (and any letterbox bars) untouched:
      - `band_blur`: Gaussian blur `sigma=8` on bottom 30% band only
      - `primitive_replace`: 4-color k-means blocky rectangles on bottom 30% band only
      - `region_clone`: tile-repeating a single small patch across bottom 30% band only
    """
    raw = _load_rgb_u8(ref_img)
    h, w = raw.shape[:2]
    if letterbox_crop:
        y0, y1, _ = detect_active_viewport_bounds(raw)
    else:
        y0, y1 = 0, h

    active_h = max(1, y1 - y0)
    yb0 = y0 + int(round(0.70 * active_h))
    yb1 = y1
    band = raw[yb0:yb1, :, :].copy()
    bh, bw = band.shape[:2]

    # 1. `band_blur`: Gaussian blur sigma=8 on bottom 30% band only
    blurred_band = np.empty_like(band, dtype=np.float32)
    for c in range(3):
        blurred_band[:, :, c] = _gaussian_blur_f32(band[:, :, c].astype(np.float32), sigma=blur_sigma)
    probe_blur = raw.copy()
    probe_blur[yb0:yb1, :, :] = np.clip(np.round(blurred_band), 0, 255).astype(np.uint8)

    # 2. `primitive_replace`: 4-color k-means blocky rectangles on bottom 30% band only
    centroids = _kmeans_4_colors(band.reshape(-1, 3).astype(np.float32), seed=seed)
    rect_w = max(16, bw // 10)
    rect_h = max(12, bh // 3)
    prim_band = np.empty_like(band)
    for ry in range(0, bh, rect_h):
        ry_end = min(bh, ry + rect_h)
        for rx in range(0, bw, rect_w):
            rx_end = min(bw, rx + rect_w)
            mean_col = np.mean(band[ry:ry_end, rx:rx_end, :].astype(np.float32), axis=(0, 1))
            ci = int(np.argmin(np.sum((centroids - mean_col[None, :]) ** 2, axis=1)))
            prim_band[ry:ry_end, rx:rx_end, :] = np.clip(np.round(centroids[ci]), 0, 255).astype(np.uint8)
    probe_prim = raw.copy()
    probe_prim[yb0:yb1, :, :] = prim_band

    # 3. `region_clone`: tile-repeat a single small high-detail patch across bottom 30% band
    pw = max(24, min(64, bw // 6))
    ph = max(20, min(48, max(20, bh // 2)))
    # Choose the richest-variance patch in the bottom band so naive edge/color stats stay high!
    best_var = -1.0
    best_patch = band[:ph, :pw, :]
    stride_y = max(8, ph // 2)
    stride_x = max(8, pw // 2)
    for py in range(0, max(1, bh - ph + 1), stride_y):
        for px in range(0, max(1, bw - pw + 1), stride_x):
            patch = band[py : py + ph, px : px + pw, :]
            if patch.shape[0] < ph or patch.shape[1] < pw:
                continue
            v = float(np.var(patch.astype(np.float32)))
            if v > best_var:
                best_var = v
                best_patch = patch

    reps_y = int(math.ceil(bh / float(best_patch.shape[0])))
    reps_x = int(math.ceil(bw / float(best_patch.shape[1])))
    tiled = np.tile(best_patch, (reps_y, reps_x, 1))[:bh, :bw, :]
    probe_clone = raw.copy()
    probe_clone[yb0:yb1, :, :] = tiled

    return {
        "band_blur": probe_blur,
        "primitive_replace": probe_prim,
        "region_clone": probe_clone,
    }


def save_local_degradation_probes(
    ref_img_path: Path,
    out_dir: Path,
    *,
    letterbox_crop: bool = True,
) -> Dict[str, Path]:
    """Generate and save the 3 local degradation probe PNGs into `out_dir`."""
    out_dir.mkdir(parents=True, exist_ok=True)
    probes = generate_local_degradation_probes(ref_img_path, letterbox_crop=letterbox_crop)
    saved: Dict[str, Path] = {}
    for name, arr in probes.items():
        p = out_dir / f"probe_{name}.png"
        Image.fromarray(arr, mode="RGB").save(p)
        saved[name] = p
    return saved


# =============================================================================
# 7. v7.7 Generic Additions: Multi-Edge Near-Field Framing, Contact Grounding,
#    OKLab Tint/Chroma Preservation & Mid-Band Clutter Cap
# =============================================================================
def evaluate_near_field_multiedge_framing(
    live_img: ImageInput,
    no_dof_img: ImageInput,
    ref_img: Optional[Union[ImageInput, Sequence[ImageInput]]] = None,
    *,
    letterbox_crop: bool = True,
    min_active_edges: int = 2,
    dof_diff_threshold: float = 0.020,
    min_edge_dof_ratio: float = 0.06,
    min_source_detail_ratio: float = 0.30,
    min_source_grad: float = 0.015,
    min_bidirectional_frac: float = 0.08,
) -> Dict[str, Any]:
    """
    `NEAR-FIELD-MULTIEDGE-01` (v7.7):
      Audits all 4 peripheral edge bands (top 12%, bottom 15%, left 8%, right 8%) for
      genuine optical DoF modulation (`|live - no_dof|` in OKLab) over real high-frequency
      structure in `no_dof`.

      Rejects plain black vignette borders and flat dark edge overlays by requiring:
        1. Real high-frequency structure in `no_dof` inside the DoF-modified edge pixels.
        2. Bidirectional luminance redistribution (`live` both brightens dark-side neighbors
           and darkens bright-side neighbors across blurred edges, whereas a black vignette
           only darkens).
        3. Genuine optical softening (`live` edge HF gradient < `no_dof` edge HF gradient).
      Requires `>= min_active_edges` (default 2) genuine active near-field framing edges.
    """
    live_raw = _load_rgb_u8(live_img)
    nodof_raw = _load_rgb_u8(no_dof_img)

    live_crop, bounds = _crop_active(live_raw, letterbox_crop)
    y0, y1 = bounds["active_y_top"], bounds["active_y_bottom"]
    if nodof_raw.shape[:2] == live_raw.shape[:2]:
        nodof_crop = nodof_raw[y0:y1, :, :]
    else:
        nodof_crop = np.asarray(
            Image.fromarray(nodof_raw, mode="RGB").resize(
                (live_crop.shape[1], live_crop.shape[0]), Image.Resampling.NEAREST
            ),
            dtype=np.uint8,
        )

    k_nd, oy_nd, ox_nd, _ = detect_pixel_upscale_factor(nodof_crop)
    if k_nd > 1:
        k, oy, ox = k_nd, oy_nd, ox_nd
    else:
        k, oy, ox, _ = detect_pixel_upscale_factor(live_crop)

    live_native = downsample_to_native_grid(live_crop, k, oy, ox)
    nodof_native = downsample_to_native_grid(nodof_crop, k, oy, ox)

    # Optional self-calibration of source gradient floor from reference image(s)
    eff_min_source_grad = float(min_source_grad)
    ref_edge_grad: Optional[float] = None
    if ref_img is not None:
        refs_seq = (
            [ref_img]
            if isinstance(ref_img, (Path, str, np.ndarray, Image.Image))
            else list(ref_img)
        )
        if refs_seq:
            ref_grads: List[float] = []
            for rp in refs_seq:
                rr = _load_rgb_u8(rp)
                rc, _ = _crop_active(rr, letterbox_crop)
                rk, roy, rox, _ = detect_pixel_upscale_factor(rc)
                rn = downsample_to_native_grid(rc, rk, roy, rox)
                r_lab = rgb_to_oklab(rn.astype(np.float32))
                _, _, r_gmag = _sobel_gradients(r_lab[:, :, 0].astype(np.float32))
                r_hf = _box_mean_2d(r_gmag, radius=2)
                rh, rw = r_hf.shape
                r_mask = np.zeros((rh, rw), dtype=bool)
                r_mask[: max(1, int(round(rh * 0.12))), :] = True
                r_mask[max(0, int(round(rh * 0.85))) :, :] = True
                r_mask[:, : max(1, int(round(rw * 0.08)))] = True
                r_mask[:, max(0, int(round(rw * 0.92))) :] = True
                ref_grads.append(float(np.mean(r_hf[r_mask])))
            ref_edge_grad = float(np.median(ref_grads))
            eff_min_source_grad = float(np.clip(ref_edge_grad * 0.45, 0.012, 0.030))

    lab_live = rgb_to_oklab(live_native.astype(np.float32))
    lab_nodof = rgb_to_oklab(nodof_native.astype(np.float32))

    live_L = lab_live[:, :, 0].astype(np.float32)
    nodof_L = lab_nodof[:, :, 0].astype(np.float32)
    dof_delta = np.sqrt(np.sum((lab_live - lab_nodof) ** 2, axis=-1))
    luma_diff = live_L - nodof_L

    _, _, live_gmag = _sobel_gradients(live_L)
    _, _, nodof_gmag = _sobel_gradients(nodof_L)
    live_local_hf = _box_mean_2d(live_gmag, radius=2)
    nodof_local_hf = _box_mean_2d(nodof_gmag, radius=2)

    h, w = live_L.shape
    top_end = max(1, int(round(h * 0.12)))
    bot_start = min(h - 1, int(round(h * 0.85)))
    left_end = max(1, int(round(w * 0.08)))
    right_start = min(w - 1, int(round(w * 0.92)))

    edge_slices = {
        "top": (slice(0, top_end), slice(0, w)),
        "bottom": (slice(bot_start, h), slice(0, w)),
        "left": (slice(top_end, bot_start), slice(0, left_end)),
        "right": (slice(top_end, bot_start), slice(right_start, w)),
    }

    edge_reports: Dict[str, Dict[str, Any]] = {}
    active_edges: List[str] = []
    vignette_flagged_edges: List[str] = []

    for edge_name, (sy, sx) in edge_slices.items():
        e_delta = dof_delta[sy, sx]
        e_mask = e_delta > dof_diff_threshold
        dof_ratio = float(np.mean(e_mask))

        if int(np.sum(e_mask)) >= 8:
            src_hf = nodof_local_hf[sy, sx][e_mask]
            live_hf = live_local_hf[sy, sx][e_mask]
            ld = luma_diff[sy, sx][e_mask]
            src_detail_ratio = float(np.mean(src_hf >= eff_min_source_grad))
            src_mean_grad = float(np.mean(src_hf))
            live_mean_grad = float(np.mean(live_hf))
            brighter_frac = float(np.mean(ld > 0.004))
            darker_frac = float(np.mean(ld < -0.004))
            mean_luma_drop = float(np.mean(nodof_L[sy, sx][e_mask] - live_L[sy, sx][e_mask]))
        else:
            src_detail_ratio = 0.0
            src_mean_grad = 0.0
            live_mean_grad = 0.0
            brighter_frac = 0.0
            darker_frac = 0.0
            mean_luma_drop = 0.0

        has_dof_coverage = dof_ratio >= min_edge_dof_ratio
        has_real_detail = (src_detail_ratio >= min_source_detail_ratio) and (
            src_mean_grad >= eff_min_source_grad
        )
        bidirectional_blur_ok = (brighter_frac >= min_bidirectional_frac) and (
            darker_frac >= min_bidirectional_frac
        )
        softens_hf_ok = live_mean_grad < src_mean_grad * 0.96
        is_vignette_like = has_dof_coverage and (not bidirectional_blur_ok) and (mean_luma_drop > 0.025)

        if is_vignette_like:
            vignette_flagged_edges.append(edge_name)

        edge_active = has_dof_coverage and has_real_detail and bidirectional_blur_ok and softens_hf_ok
        if edge_active:
            active_edges.append(edge_name)

        edge_reports[edge_name] = {
            "active": edge_active,
            "dof_affected_ratio": round(dof_ratio, 4),
            "source_detail_ratio": round(src_detail_ratio, 4),
            "source_mean_grad": round(src_mean_grad, 5),
            "live_mean_grad": round(live_mean_grad, 5),
            "brighter_frac": round(brighter_frac, 4),
            "darker_frac": round(darker_frac, 4),
            "mean_luma_drop": round(mean_luma_drop, 4),
            "vignette_suspected": is_vignette_like,
        }

    active_edge_count = len(active_edges)
    ok_active_edges = active_edge_count >= min_active_edges
    ok_no_vignette_only = not (len(vignette_flagged_edges) > 0 and active_edge_count < min_active_edges)

    issues: List[str] = []
    if not ok_active_edges:
        issues.append(
            f"insufficient_near_field_dof_edges: active={active_edge_count} ({active_edges}) < min {min_active_edges}"
        )
    if vignette_flagged_edges and not ok_active_edges:
        issues.append(
            f"plain_vignette_border_detected: edges={vignette_flagged_edges} show one-sided darkening without bidirectional optical DoF"
        )

    checks = {
        "min_active_edges_ok": ok_active_edges,
        "non_vignette_optical_dof_ok": ok_no_vignette_only,
    }

    return {
        "tool_id": TOOL_ID_NEAR_FIELD_MULTIEDGE,
        "passed": all(checks.values()),
        "active_viewport": bounds,
        "detected_upscale_k": k,
        "native_grid": [int(live_native.shape[1]), int(live_native.shape[0])],
        "checks": checks,
        "metrics": {
            "active_edge_count": active_edge_count,
            "active_edges": active_edges,
            "vignette_flagged_edges": vignette_flagged_edges,
            "eff_min_source_grad": round(eff_min_source_grad, 5),
            "ref_edge_mean_grad": round(ref_edge_grad, 5) if ref_edge_grad is not None else None,
            "edges": edge_reports,
        },
        "issues": issues,
    }


def evaluate_contact_grounding(
    manifest_entries: Sequence[Dict[str, Any]],
    *,
    max_float_gap: float = 0.04,
    min_sink_offset: float = -0.25,
    require_entries: bool = True,
) -> Dict[str, Any]:
    """
    `CONTACT-GROUNDING-01` (v7.7):
      Audits generic manifest entries declaring `contactSurfaceY` and `bottomY`.
      Enforces:
        - No floating props: `bottomY - contactSurfaceY <= max_float_gap` (default `0.04`)
        - No excessive sinking: `bottomY - contactSurfaceY >= min_sink_offset` (default `-0.25`)
      Automatically ignores sky backdrops, transient VFX, and explicitly airborne/ignored entries.
    """
    evaluated_items = 0
    grounded_items = 0
    floating_offenders: List[Dict[str, Any]] = []
    sunk_offenders: List[Dict[str, Any]] = []
    deltas: List[float] = []

    for item in manifest_entries:
        if not isinstance(item, dict):
            continue
        if (
            bool(item.get("isSkyBackdrop", False))
            or bool(item.get("transient", False))
            or bool(item.get("airborne", False))
            or bool(item.get("ignoreGrounding", False))
        ):
            continue
        if "contactSurfaceY" not in item or "bottomY" not in item:
            continue
        if item["contactSurfaceY"] is None or item["bottomY"] is None:
            continue

        contact_y = float(item["contactSurfaceY"])
        bottom_y = float(item["bottomY"])
        delta_y = bottom_y - contact_y
        evaluated_items += 1
        deltas.append(delta_y)

        entry_id = str(item.get("id", f"entry_{evaluated_items}"))
        if delta_y > max_float_gap:
            floating_offenders.append({
                "id": entry_id,
                "bottomY": round(bottom_y, 4),
                "contactSurfaceY": round(contact_y, 4),
                "deltaY": round(delta_y, 4),
                "reason": f"floating_prop({delta_y:.4f} > {max_float_gap:.4f})",
            })
        elif delta_y < min_sink_offset:
            sunk_offenders.append({
                "id": entry_id,
                "bottomY": round(bottom_y, 4),
                "contactSurfaceY": round(contact_y, 4),
                "deltaY": round(delta_y, 4),
                "reason": f"excessively_sunk_prop({delta_y:.4f} < {min_sink_offset:.4f})",
            })
        else:
            grounded_items += 1

    if evaluated_items == 0:
        passed = not require_entries
        return {
            "tool_id": TOOL_ID_CONTACT_GROUNDING,
            "passed": passed,
            "evaluated_items": 0,
            "checks": {
                "has_grounding_entries_ok": passed,
                "no_floating_props_ok": True,
                "no_excessive_sinking_ok": True,
            },
            "metrics": {
                "grounded_items": 0,
                "floating_count": 0,
                "sunk_count": 0,
                "max_float_delta": None,
                "min_sink_delta": None,
            },
            "floating_offenders": [],
            "sunk_offenders": [],
            "issues": [] if passed else ["no_contact_grounding_entries_found"],
        }

    ok_no_float = len(floating_offenders) == 0
    ok_no_sink = len(sunk_offenders) == 0

    issues: List[str] = []
    if not ok_no_float:
        issues.append(
            f"floating_props_detected: {len(floating_offenders)} entries exceed bottomY - contactSurfaceY <= {max_float_gap:.2f}"
        )
    if not ok_no_sink:
        issues.append(
            f"excessively_sunk_props_detected: {len(sunk_offenders)} entries below bottomY - contactSurfaceY >= {min_sink_offset:.2f}"
        )

    checks = {
        "has_grounding_entries_ok": True,
        "no_floating_props_ok": ok_no_float,
        "no_excessive_sinking_ok": ok_no_sink,
    }

    return {
        "tool_id": TOOL_ID_CONTACT_GROUNDING,
        "passed": all(checks.values()),
        "evaluated_items": evaluated_items,
        "checks": checks,
        "metrics": {
            "grounded_items": grounded_items,
            "grounded_ratio": round(grounded_items / float(evaluated_items), 4),
            "floating_count": len(floating_offenders),
            "sunk_count": len(sunk_offenders),
            "max_float_delta": round(max(deltas), 4),
            "min_sink_delta": round(min(deltas), 4),
        },
        "floating_offenders": floating_offenders,
        "sunk_offenders": sunk_offenders,
        "issues": issues,
    }


def _load_rgb_array_flexible(source: ImageInput) -> np.ndarray:
    """Load an image or `(N, 3)` color list into float32 RGB `[0, 255]` with shape `(N, 3)`."""
    if isinstance(source, np.ndarray):
        arr = source
        if arr.ndim == 2 and arr.shape[1] >= 3:
            return np.clip(arr[:, :3].astype(np.float32), 0.0, 255.0)
        return _load_rgb_u8(arr).reshape(-1, 3).astype(np.float32)
    return _load_rgb_u8(source).reshape(-1, 3).astype(np.float32)


def evaluate_tint_chroma_preservation(
    pre_rgb: ImageInput,
    post_rgb: ImageInput,
    *,
    min_source_chroma: float = 0.05,
    min_chroma_retention: float = 0.55,
    max_grey_collapse_ratio: float = 0.25,
    max_median_hue_drift_deg: float = 22.0,
    max_mean_hue_drift_deg: float = 28.0,
) -> Dict[str, Any]:
    """
    `TINT-CHROMA-PRESERVATION-01` (v7.7):
      Verifies OKLab hue & chroma preservation between `pre_rgb` and `post_rgb` after
      palette quantization or color tinting. Catches sRGB grey collapse and destructive
      per-channel sRGB tint multiplies that wash out saturation or violently rotate hues.
    """
    pre_pts = _load_rgb_array_flexible(pre_rgb)
    post_pts = _load_rgb_array_flexible(post_rgb)

    if pre_pts.shape[0] != post_pts.shape[0]:
        # Align as 2D images if shapes differed
        im_pre = _load_rgb_u8(pre_rgb)
        im_post = _load_rgb_u8(post_rgb)
        im_post_r = np.asarray(
            Image.fromarray(im_post, mode="RGB").resize(
                (im_pre.shape[1], im_pre.shape[0]), Image.Resampling.NEAREST
            ),
            dtype=np.uint8,
        )
        pre_pts = im_pre.reshape(-1, 3).astype(np.float32)
        post_pts = im_post_r.reshape(-1, 3).astype(np.float32)

    pre_lch = oklab_to_oklch(rgb_to_oklab(pre_pts))
    post_lch = oklab_to_oklch(rgb_to_oklab(post_pts))

    pre_L, pre_C, pre_h = pre_lch[:, 0], pre_lch[:, 1], pre_lch[:, 2]
    post_L, post_C, post_h = post_lch[:, 0], post_lch[:, 1], post_lch[:, 2]

    chromatic_mask = pre_C >= min_source_chroma
    chromatic_count = int(np.sum(chromatic_mask))
    if chromatic_count == 0:
        return {
            "tool_id": TOOL_ID_TINT_CHROMA,
            "passed": False,
            "checks": {
                "has_chromatic_source_ok": False,
                "chroma_retention_ok": False,
                "non_grey_collapse_ok": False,
                "hue_preservation_ok": False,
            },
            "metrics": {
                "chromatic_pixel_count": 0,
                "chroma_retention_ratio": 0.0,
                "grey_collapse_ratio": 1.0,
                "median_hue_drift_deg": 0.0,
                "mean_hue_drift_deg": 0.0,
            },
            "issues": ["no_chromatic_source_pixels"],
        }

    p_c_src = pre_C[chromatic_mask]
    p_c_dst = post_C[chromatic_mask]
    pre_mean_c = float(np.mean(p_c_src))
    post_mean_c = float(np.mean(p_c_dst))
    chroma_retention_ratio = post_mean_c / max(pre_mean_c, 1e-6)

    # Pixels that collapsed to achromatic/muddy grey
    collapsed = (p_c_dst < np.maximum(0.025, p_c_src * 0.35))
    grey_collapse_ratio = float(np.mean(collapsed))

    raw_dh = np.abs(post_h[chromatic_mask] - pre_h[chromatic_mask]) % 360.0
    dh = np.minimum(raw_dh, 360.0 - raw_dh)
    median_hue_drift = float(np.median(dh))
    mean_hue_drift = float(np.mean(dh))
    p90_hue_drift = float(np.percentile(dh, 90))

    pre_mean_L = float(np.mean(pre_L[chromatic_mask]))
    post_mean_L = float(np.mean(post_L[chromatic_mask]))

    ok_chroma = chroma_retention_ratio >= min_chroma_retention
    ok_non_grey = grey_collapse_ratio <= max_grey_collapse_ratio
    ok_hue = (median_hue_drift <= max_median_hue_drift_deg) and (mean_hue_drift <= max_mean_hue_drift_deg)
    ok_luma = not (pre_mean_L > 0.25 and post_mean_L < 0.08)

    issues: List[str] = []
    if not ok_chroma:
        issues.append(
            f"chroma_collapse_detected: retention={chroma_retention_ratio:.4f} < min {min_chroma_retention:.2f}"
        )
    if not ok_non_grey:
        issues.append(
            f"srgb_grey_collapse: grey_collapse_ratio={grey_collapse_ratio:.4f} > max {max_grey_collapse_ratio:.2f}"
        )
    if not ok_hue:
        issues.append(
            f"destructive_hue_drift: median={median_hue_drift:.2f}deg (max {max_median_hue_drift_deg:.1f}), "
            f"mean={mean_hue_drift:.2f}deg (max {max_mean_hue_drift_deg:.1f})"
        )
    if not ok_luma:
        issues.append(f"lightness_collapse: post_mean_L={post_mean_L:.4f} from pre_mean_L={pre_mean_L:.4f}")

    checks = {
        "has_chromatic_source_ok": True,
        "chroma_retention_ok": ok_chroma,
        "non_grey_collapse_ok": ok_non_grey,
        "hue_preservation_ok": ok_hue,
        "lightness_retention_ok": ok_luma,
    }

    return {
        "tool_id": TOOL_ID_TINT_CHROMA,
        "passed": all(checks.values()),
        "checks": checks,
        "metrics": {
            "chromatic_pixel_count": chromatic_count,
            "pre_mean_chroma": round(pre_mean_c, 4),
            "post_mean_chroma": round(post_mean_c, 4),
            "chroma_retention_ratio": round(chroma_retention_ratio, 4),
            "grey_collapse_ratio": round(grey_collapse_ratio, 4),
            "median_hue_drift_deg": round(median_hue_drift, 2),
            "mean_hue_drift_deg": round(mean_hue_drift, 2),
            "p90_hue_drift_deg": round(p90_hue_drift, 2),
            "pre_mean_luma": round(pre_mean_L, 4),
            "post_mean_luma": round(post_mean_L, 4),
        },
        "issues": issues,
    }


def evaluate_mid_band_clutter_cap(
    live_img_path: ImageInput,
    ref_img_paths: Union[ImageInput, Sequence[ImageInput]],
    *,
    max_mid_edge_ratio_vs_ref: float = 1.55,
    letterbox_crop: bool = True,
    block_size: int = 16,
) -> Dict[str, Any]:
    """
    `MID-BAND-CLUTTER-CAP-01` (v7.7):
      Reference-calibrated upper cap on playable mid-band edge density
      (`mid_edge_ratio <= ref_mid_edge_ratio * max_mid_edge_ratio_vs_ref`, default `1.55`)
      to catch noisy visual clutter without affecting existing v7.6 lower-bound parity checks.
    """
    base = evaluate_depth_band_detail_parity(
        live_img_path,
        ref_img_paths,
        letterbox_crop=letterbox_crop,
        max_mid_edge_ratio_vs_ref=max_mid_edge_ratio_vs_ref,
        block_size=block_size,
    )
    if "metrics" not in base:
        return {
            "tool_id": TOOL_ID_MID_CLUTTER_CAP,
            "passed": False,
            "issues": base.get("issues", ["no_reference_images_provided"]),
        }
    live_mid_edge = float(base["metrics"]["live_bands"]["mid"]["edge_ratio"])
    ref_mid_edge = float(base["metrics"]["ref_median_bands"]["mid"]["edge_ratio"])
    ceil_mid_edge = float(base["metrics"]["calibrated_thresholds"]["ceil_mid_edge"])
    ratio_vs_ref = float(base["metrics"]["ratios_vs_ref"]["mid_edge_ratio"])
    ok_clutter = bool(base["checks"]["mid_edge_clutter_ok"])
    issues = [iss for iss in base["issues"] if "mid_band_edge_clutter_excess" in iss]
    return {
        "tool_id": TOOL_ID_MID_CLUTTER_CAP,
        "passed": ok_clutter,
        "detected_upscale_k": base["detected_upscale_k"],
        "checks": {"mid_edge_clutter_ok": ok_clutter},
        "metrics": {
            "live_mid_edge_ratio": round(live_mid_edge, 4),
            "ref_mid_edge_ratio": round(ref_mid_edge, 4),
            "mid_edge_ratio_vs_ref": round(ratio_vs_ref, 4),
            "ceil_mid_edge": round(ceil_mid_edge, 4),
            "max_mid_edge_ratio_vs_ref": float(max_mid_edge_ratio_vs_ref),
        },
        "issues": issues,
    }


# =============================================================================
# CLI Entrypoint
# =============================================================================
def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="LUDUS-HARNESS v7.6 — Foreground Craft & Optical Purity Gate"
    )
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_db = sub.add_parser("depth-band", help="Run DEPTH-BAND-DETAIL-PARITY-01")
    p_db.add_argument("--live", required=True, type=Path)
    p_db.add_argument("--refs", required=True, nargs="+", type=Path)
    p_db.add_argument("--no-letterbox-crop", action="store_true")

    p_pc = sub.add_parser("primitive-coverage", help="Run PRIMITIVE-COVERAGE-01 on draw manifest JSON")
    p_pc.add_argument("manifest", type=Path)
    p_pc.add_argument("--max-untextured", type=float, default=0.25)
    p_pc.add_argument("--min-entropy", type=float, default=1.5)

    p_th = sub.add_parser("texel-honesty", help="Run TEXEL-ID-HONESTY-01 on texel_id debug PNG")
    p_th.add_argument("image", type=Path)
    p_th.add_argument("--manifest", type=Path, default=None)
    p_th.add_argument("--min-ratio", type=float, default=0.35)
    p_th.add_argument("--no-letterbox-crop", action="store_true")

    p_fg = sub.add_parser("fg-presence", help="Run FG-PRESENCE-01 on layer mask PNG")
    p_fg.add_argument("mask", type=Path)
    p_fg.add_argument("--min-ratio", type=float, default=0.05)
    p_fg.add_argument("--max-ratio", type=float, default=0.28)
    p_fg.add_argument("--min-components", type=int, default=2)
    p_fg.add_argument("--no-letterbox-crop", action="store_true")

    p_bb = sub.add_parser("blur-budget", help="Run BLUR-BUDGET-01 on live vs no-DOF frames")
    p_bb.add_argument("--live", required=True, type=Path)
    p_bb.add_argument("--no-dof", required=True, type=Path)
    p_bb.add_argument("--refs", nargs="*", type=Path, default=None)
    p_bb.add_argument("--no-letterbox-crop", action="store_true")

    p_pq = sub.add_parser("post-quantization", help="Run POST-QUANTIZATION-01 on bloom-on vs bloom-off frames")
    p_pq.add_argument("--bloom-on", required=True, type=Path)
    p_pq.add_argument("--bloom-off", required=True, type=Path)
    p_pq.add_argument("--pixel-scale-k", type=int, default=2)
    p_pq.add_argument("--no-letterbox-crop", action="store_true")

    p_pr = sub.add_parser("gen-probes", help="Generate the 3 local degradation probes from a reference image")
    p_pr.add_argument("ref", type=Path)
    p_pr.add_argument("--out-dir", required=True, type=Path)
    p_pr.add_argument("--no-letterbox-crop", action="store_true")

    p_nf = sub.add_parser("near-field-multiedge", help="Run NEAR-FIELD-MULTIEDGE-01 on live vs no-DOF frames")
    p_nf.add_argument("--live", required=True, type=Path)
    p_nf.add_argument("--no-dof", required=True, type=Path)
    p_nf.add_argument("--ref", nargs="*", type=Path, default=None)
    p_nf.add_argument("--min-edges", type=int, default=2)
    p_nf.add_argument("--no-letterbox-crop", action="store_true")

    p_cg = sub.add_parser("contact-grounding", help="Run CONTACT-GROUNDING-01 on manifest JSON")
    p_cg.add_argument("manifest", type=Path)
    p_cg.add_argument("--max-float", type=float, default=0.04)
    p_cg.add_argument("--min-sink", type=float, default=-0.25)

    p_tc = sub.add_parser("tint-chroma", help="Run TINT-CHROMA-PRESERVATION-01 on pre vs post RGB images")
    p_tc.add_argument("--pre", required=True, type=Path)
    p_tc.add_argument("--post", required=True, type=Path)

    p_mc = sub.add_parser("mid-clutter", help="Run MID-BAND-CLUTTER-CAP-01 on live vs ref images")
    p_mc.add_argument("--live", required=True, type=Path)
    p_mc.add_argument("--refs", required=True, nargs="+", type=Path)
    p_mc.add_argument("--max-ratio", type=float, default=1.55)
    p_mc.add_argument("--no-letterbox-crop", action="store_true")

    args = parser.parse_args(argv)

    if args.cmd == "depth-band":
        rep = evaluate_depth_band_detail_parity(
            args.live,
            args.refs,
            letterbox_crop=not args.no_letterbox_crop,
        )
    elif args.cmd == "primitive-coverage":
        data = json.loads(args.manifest.read_text(encoding="utf-8"))
        entries = data if isinstance(data, list) else data.get("draws", [])
        rep = evaluate_primitive_coverage(
            entries,
            max_untextured_ratio=args.max_untextured,
            min_texture_entropy=args.min_entropy,
        )
    elif args.cmd == "texel-honesty":
        manifest_entries = None
        if args.manifest is not None:
            data = json.loads(args.manifest.read_text(encoding="utf-8"))
            manifest_entries = data if isinstance(data, list) else data.get("draws", [])
        rep = evaluate_texel_id_honesty(
            args.image,
            min_authorized_ratio=args.min_ratio,
            draw_manifest=manifest_entries,
            letterbox_crop=not args.no_letterbox_crop,
        )
    elif args.cmd == "fg-presence":
        rep = evaluate_fg_presence(
            args.mask,
            min_fg_ratio=args.min_ratio,
            max_fg_ratio=args.max_ratio,
            min_components=args.min_components,
            letterbox_crop=not args.no_letterbox_crop,
        )
    elif args.cmd == "blur-budget":
        rep = evaluate_blur_budget(
            args.live,
            args.no_dof,
            ref_img_paths=args.refs if args.refs else None,
            letterbox_crop=not args.no_letterbox_crop,
        )
    elif args.cmd == "post-quantization":
        rep = evaluate_post_quantization(
            args.bloom_on,
            args.bloom_off,
            pixel_scale_k=args.pixel_scale_k,
            letterbox_crop=not args.no_letterbox_crop,
        )
    elif args.cmd == "near-field-multiedge":
        rep = evaluate_near_field_multiedge_framing(
            args.live,
            args.no_dof,
            ref_img=args.ref if args.ref else None,
            min_active_edges=args.min_edges,
            letterbox_crop=not args.no_letterbox_crop,
        )
    elif args.cmd == "contact-grounding":
        data = json.loads(args.manifest.read_text(encoding="utf-8"))
        entries = data if isinstance(data, list) else data.get("draws", data.get("entries", []))
        rep = evaluate_contact_grounding(
            entries,
            max_float_gap=args.max_float,
            min_sink_offset=args.min_sink,
        )
    elif args.cmd == "tint-chroma":
        rep = evaluate_tint_chroma_preservation(args.pre, args.post)
    elif args.cmd == "mid-clutter":
        rep = evaluate_mid_band_clutter_cap(
            args.live,
            args.refs,
            max_mid_edge_ratio_vs_ref=args.max_ratio,
            letterbox_crop=not args.no_letterbox_crop,
        )
    else:
        saved = save_local_degradation_probes(
            args.ref,
            args.out_dir,
            letterbox_crop=not args.no_letterbox_crop,
        )
        rep = {"passed": True, "probes": {k: str(v) for k, v in saved.items()}}

    print(json.dumps(rep, indent=2, ensure_ascii=False))
    return 0 if rep.get("passed", False) else 1


if __name__ == "__main__":
    raise SystemExit(main())
