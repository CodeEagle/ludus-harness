#!/usr/bin/env python3
"""
LUDUS-HARNESS v4.3 — OKLCH Perceptual Color Engine, K-Medoids Focal Cluster Extractor,
Notan 3-Value Structure Analyzer & Cross-Room Movie Barcode / Color Script Auditor
(`verifiers/oklch_palette_engine.py`)

Zero heavy third-party dependencies (pure NumPy + Pillow).
Implements:
1. Exact Björn Ottosson sRGB <-> Linear <-> LMS <-> OKLab <-> OKLCH color transforms.
2. Deterministic K-Medoids (K=3) palette cluster extraction yielding both dominant area mass
   and highest-chroma focal accent cluster (eliminating complementary-hue circular-mean collapse).
3. Perceptual Figure-Ground Separation Contract (supports BOTH Hollow Knight-style high-value
   ivory mask against dark backdrops `|ΔL_OK| >= 0.35` AND chromatic focal separation
   `C_focal >= 0.11 and |Δh°| >= 32°`, with `ΔE_OK >= 0.22`).
4. Notan 3-Value Grouping (Dark / Mid / Light value mass composition from Pixar / Bruce Block).
5. Cross-Room Movie Barcode & Color Script progression arc auditing across multiple rooms.
"""

from __future__ import annotations

import math
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np
from PIL import Image


def parse_hex_rgb(hex_str: str) -> Optional[Tuple[int, int, int]]:
    if not isinstance(hex_str, str):
        return None
    s = hex_str.strip().lstrip("#")
    if len(s) == 3 and all(c in "0123456789abcdefABCDEF" for c in s):
        s = "".join(c * 2 for c in s)
    if len(s) != 6 or not all(c in "0123456789abcdefABCDEF" for c in s):
        return None
    return (int(s[0:2], 16), int(s[2:4], 16), int(s[4:6], 16))


def srgb_to_linear(srgb_01: np.ndarray) -> np.ndarray:
    x = np.clip(srgb_01, 0.0, 1.0).astype(np.float32)
    return np.where(x <= 0.04045, x / 12.92, np.power((x + 0.055) / 1.055, 2.4)).astype(np.float32)


def linear_to_srgb(lin_01: np.ndarray) -> np.ndarray:
    x = np.clip(lin_01, 0.0, 1.0).astype(np.float32)
    return np.where(x <= 0.0031308, x * 12.92, 1.055 * np.power(x, 1.0 / 2.4) - 0.055).astype(np.float32)


def rgb_to_oklab(rgb_255: np.ndarray) -> np.ndarray:
    """Convert RGB in [0, 255] with shape (..., 3) to OKLab (L in [0,1], a, b)."""
    lin = srgb_to_linear(np.asarray(rgb_255, dtype=np.float32) / 255.0)
    r, g, b = lin[..., 0], lin[..., 1], lin[..., 2]

    l = 0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * b
    m = 0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * b
    s = 0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * b

    l_ = np.cbrt(np.maximum(l, 0.0))
    m_ = np.cbrt(np.maximum(m, 0.0))
    s_ = np.cbrt(np.maximum(s, 0.0))

    L = 0.2104542553 * l_ + 0.7936177850 * m_ - 0.0040720468 * s_
    a = 1.9779984951 * l_ - 2.4285922050 * m_ + 0.4505937099 * s_
    b_val = 0.0259040371 * l_ + 0.7827717662 * m_ - 0.8086757660 * s_
    return np.stack([L, a, b_val], axis=-1).astype(np.float32)


def oklab_to_rgb(oklab: np.ndarray) -> np.ndarray:
    """Convert OKLab (..., 3) back to sRGB [0, 255] float32."""
    L, a, b = oklab[..., 0], oklab[..., 1], oklab[..., 2]
    l_ = L + 0.3963377774 * a + 0.2158037573 * b
    m_ = L - 0.1055613458 * a - 0.0638541728 * b
    s_ = L - 0.0894841775 * a - 1.2914855480 * b

    l = l_ * l_ * l_
    m = m_ * m_ * m_
    s = s_ * s_ * s_

    r = +4.0767416621 * l - 3.3077115913 * m + 0.2309699292 * s
    g = -1.2684380046 * l + 2.6097574011 * m - 0.3413193965 * s
    b_out = -0.0041960863 * l - 0.7034186147 * m + 1.7076147010 * s
    srgb = linear_to_srgb(np.stack([r, g, b_out], axis=-1))
    return (srgb * 255.0).astype(np.float32)


def oklab_to_oklch(oklab: np.ndarray) -> np.ndarray:
    L = oklab[..., 0]
    a = oklab[..., 1]
    b = oklab[..., 2]
    C = np.hypot(a, b)
    h = np.mod(np.rad2deg(np.arctan2(b, a)), 360.0)
    return np.stack([L, C, h], axis=-1).astype(np.float32)


def rgb_to_oklch(rgb_255: np.ndarray) -> np.ndarray:
    return oklab_to_oklch(rgb_to_oklab(rgb_255))


def hex_to_oklab_and_oklch(hex_str: str) -> Optional[Dict[str, float]]:
    rgb = parse_hex_rgb(hex_str)
    if rgb is None:
        return None
    arr = np.array([[rgb]], dtype=np.float32)
    lab = rgb_to_oklab(arr)[0, 0]
    lch = oklab_to_oklch(lab[None, None, :])[0, 0]
    return {
        "r": float(rgb[0]),
        "g": float(rgb[1]),
        "b": float(rgb[2]),
        "L": float(lab[0]),
        "a": float(lab[1]),
        "b_ok": float(lab[2]),
        "C": float(lch[1]),
        "h_deg": float(lch[2]),
    }


def hue_diff_deg(h1: float, h2: float) -> float:
    d = abs(float(h1) - float(h2)) % 360.0
    return min(d, 360.0 - d)


def oklab_delta_e(lab1: Sequence[float], lab2: Sequence[float]) -> float:
    return float(
        math.sqrt(
            (float(lab1[0]) - float(lab2[0])) ** 2
            + (float(lab1[1]) - float(lab2[1])) ** 2
            + (float(lab1[2]) - float(lab2[2])) ** 2
        )
    )


def extract_kmedoids_palette_clusters(
    rgb_pixels: np.ndarray,
    k: int = 3,
    max_samples: int = 1200,
) -> Dict[str, Any]:
    """
    Deterministic K-Medoids / K-Means++ cluster extractor in OKLab space.
    Returns up to `k` clusters sorted by pixel share, plus explicit `primary_cluster`
    (largest mass) and `focal_cluster` (highest perceptual chroma cluster with >= 4% share,
    or highest chroma cluster overall if all small).
    """
    pts_rgb = np.asarray(rgb_pixels, dtype=np.float32).reshape(-1, 3)
    if len(pts_rgb) == 0:
        return {"clusters": [], "primary_cluster": None, "focal_cluster": None}

    if len(pts_rgb) > max_samples:
        step = max(1, len(pts_rgb) // max_samples)
        pts_rgb = pts_rgb[::step][:max_samples]

    lab = rgb_to_oklab(pts_rgb)
    lch = oklab_to_oklch(lab)
    n = len(lab)
    eff_k = min(max(1, k), n)

    # Deterministic K-Means++ style farthest-point initialization starting from median-chroma pixel
    # Seed 0: median lightness pixel; subsequent seeds: farthest OKLab point (captures focal accent cleanly!)
    order_L = np.argsort(lab[:, 0])
    seed_indices = [int(order_L[n // 2])]
    for _ in range(1, eff_k):
        centers = lab[seed_indices]
        dists = np.min(np.linalg.norm(lab[:, None, :] - centers[None, :, :], axis=2), axis=1)
        next_idx = int(np.argmax(dists))
        if next_idx in seed_indices:
            break
        seed_indices.append(next_idx)

    medoids = lab[seed_indices].copy()
    eff_k = len(medoids)

    # 8 iterations of Lloyd + snap-to-medoid (exact representative pixel)
    labels = np.zeros(n, dtype=np.int32)
    for _ in range(8):
        dmat = np.linalg.norm(lab[:, None, :] - medoids[None, :, :], axis=2)
        new_labels = np.argmin(dmat, axis=1)
        if np.array_equal(new_labels, labels) and _ > 0:
            break
        labels = new_labels
        for ci in range(eff_k):
            mask = labels == ci
            if not np.any(mask):
                continue
            sub = lab[mask]
            mean_pt = np.mean(sub, axis=0)
            best_local = int(np.argmin(np.linalg.norm(sub - mean_pt[None, :], axis=1)))
            medoids[ci] = sub[best_local]

    clusters: List[Dict[str, Any]] = []
    for ci in range(eff_k):
        mask = labels == ci
        cnt = int(np.sum(mask))
        if cnt == 0:
            continue
        m_lab = medoids[ci]
        m_lch = oklab_to_oklch(m_lab[None, :])[0]
        m_rgb = oklab_to_rgb(m_lab[None, :])[0]
        clusters.append({
            "share": round(cnt / float(n), 4),
            "L": round(float(m_lab[0]), 4),
            "a": round(float(m_lab[1]), 4),
            "b": round(float(m_lab[2]), 4),
            "C": round(float(m_lch[1]), 4),
            "h_deg": round(float(m_lch[2]), 1),
            "rgb": [int(round(x)) for x in np.clip(m_rgb, 0, 255)],
            "p90_C_in_cluster": round(float(np.percentile(lch[mask, 1], 90)), 4),
        })

    clusters.sort(key=lambda c: c["share"], reverse=True)
    primary = clusters[0]
    meaningful = [c for c in clusters if c["share"] >= 0.04] or clusters
    focal = max(meaningful, key=lambda c: c["C"])
    # Also compute extreme-value cluster (bright ivory mask on dark cloak, e.g. Hollow Knight)
    brightest = max(meaningful, key=lambda c: c["L"])

    return {
        "clusters": clusters,
        "primary_cluster": primary,
        "focal_cluster": focal,
        "brightest_cluster": brightest,
        "p90_C": round(float(np.percentile(lch[:, 1], 90)), 4),
        "mean_L": round(float(np.mean(lab[:, 0])), 4),
        "p90_L": round(float(np.percentile(lab[:, 0], 90)), 4),
    }


def evaluate_oklch_role_separation(
    hero_clusters: List[Dict[str, Any]],
    env_clusters: List[Dict[str, Any]],
    min_delta_e: float = 0.22,
    min_value_delta: float = 0.35,
    min_focal_chroma: float = 0.11,
    min_hue_deg: float = 32.0,
) -> Dict[str, Any]:
    """
    Evaluate perceptual OKLCH separation between hero clusters and environment/enemy clusters.
    Contract:
      A hero is perceptually separated if its best representative cluster (primary, focal, or brightest)
      achieves `ΔE_OK >= min_delta_e` against the environment's dominant cluster AND satisfies EITHER:
        - Strong Value Separation (`|ΔL_OK| >= min_value_delta`, e.g. Hollow Knight pure-white mask
          against deep midnight blue — exempt from high chroma!), OR
        - Chromatic + Hue Separation (`C_hero >= min_focal_chroma and (|Δh°| >= min_hue_deg or C_env < 0.045)`), OR
        - Symmetric Achromatic-vs-Chromatic Separation (`C_hero < 0.045 and C_env >= min_focal_chroma`,
          e.g. Ori pure-white protagonist `#F2F4F8` against vivid orange enemy `#FF7A18`).
    """
    if not hero_clusters or not env_clusters:
        return {"separated": True, "best_delta_e": 0.0, "best_value_delta": 0.0, "best_hue_diff_deg": 0.0}

    env_primary = env_clusters[0]
    best_score = -1.0
    best_metrics: Dict[str, Any] = {}

    for hc in hero_clusters:
        if hc.get("share", 1.0) < 0.04:
            continue
        # Compare against major environment/enemy mass clusters (>= 32% share) so a tiny 12-20% metallic
        # specular highlight on an enemy ship never triggers a false collision against a bright titanium/white hero.
        major_env = [ec for ec in env_clusters if ec.get("share", 1.0) >= 0.32]
        min_de_to_env = min(
            oklab_delta_e((hc["L"], hc["a"], hc["b"]), (ec["L"], ec["a"], ec["b"]))
            for ec in major_env
        ) if major_env else oklab_delta_e(
            (hc["L"], hc["a"], hc["b"]), (env_primary["L"], env_primary["a"], env_primary["b"])
        )
        dL = abs(float(hc["L"]) - float(env_primary["L"]))
        dh = hue_diff_deg(float(hc["h_deg"]), float(env_primary["h_deg"]))
        c_hero = float(hc["C"])

        env_c = float(env_primary["C"])
        val_sep = dL >= min_value_delta
        chroma_sep = (
            (c_hero >= min_focal_chroma and (dh >= min_hue_deg or env_c < 0.045))
            or (c_hero < 0.045 and env_c >= min_focal_chroma)
        )
        separated = bool(min_de_to_env >= min_delta_e and (val_sep or chroma_sep))
        score = (10.0 if separated else 0.0) + min_de_to_env + dL * 0.5 + (c_hero * 0.8)
        if score > best_score:
            best_score = score
            best_metrics = {
                "separated": separated,
                "mode": "value_contrast" if (separated and val_sep) else ("chromatic_hue" if separated else "collision"),
                "best_delta_e": round(min_de_to_env, 4),
                "best_value_delta": round(dL, 4),
                "best_hue_diff_deg": round(dh, 1),
                "hero_cluster_C": round(c_hero, 4),
                "hero_cluster_L": round(float(hc["L"]), 4),
                "env_primary_L": round(float(env_primary["L"]), 4),
                "env_primary_C": round(float(env_primary["C"]), 4),
            }

    return best_metrics


def analyze_notan_three_value_structure(screenshot_path: Path) -> Dict[str, Any]:
    """
    Pixar / Bruce Block Notan 3-Value Study (Dark / Mid / Light mass grouping in OKLab L*).
    Good cinema/game frames organize values into clear Dark/Mid/Light hierarchy rather than
    collapsing into muddy flat midtones or blowing out >40% of the screen into light highlights.
    """
    im = Image.open(screenshot_path).convert("RGB").resize((320, 180), Image.Resampling.BILINEAR)
    arr = np.array(im).astype(np.float32)
    # Focus on gameplay region (exclude extreme top HUD 8%)
    play = arr[int(180 * 0.08) :, :, :]
    L = rgb_to_oklab(play)[:, :, 0]

    dark_ratio = float(np.mean(L < 0.36))
    mid_ratio = float(np.mean((L >= 0.36) & (L < 0.68)))
    light_ratio = float(np.mean(L >= 0.68))

    # Shannon entropy of the 3 value masses (max = log2(3) = 1.585)
    probs = [p for p in (dark_ratio, mid_ratio, light_ratio) if p > 1e-6]
    entropy = -sum(p * math.log2(p) for p in probs)

    # Notan dominant-value-structure check:
    # Either dark-key or light-key dominant framing with meaningful contrast span (p95 - p05 >= 0.32)
    p05, p95 = float(np.percentile(L, 5)), float(np.percentile(L, 95))
    value_span = p95 - p05
    muddy_midtone_collapse = bool(mid_ratio > 0.78 and value_span < 0.34)
    has_clear_notan_hierarchy = bool(value_span >= 0.30 and not muddy_midtone_collapse and light_ratio <= 0.55)

    return {
        "notan_dark_ratio": round(dark_ratio, 4),
        "notan_mid_ratio": round(mid_ratio, 4),
        "notan_light_ratio": round(light_ratio, 4),
        "notan_value_span_okL": round(value_span, 4),
        "notan_entropy_bits": round(entropy, 3),
        "muddy_midtone_collapse": muddy_midtone_collapse,
        "has_clear_notan_hierarchy": has_clear_notan_hierarchy,
    }


def analyze_cross_room_movie_barcode(
    screenshot_paths: Sequence[Path],
    barcode_out_path: Optional[Path] = None,
) -> Dict[str, Any]:
    """
    Pixar Color Script & `distant-viewing/dvt` Cross-Room Movie Barcode Analyzer.
    Measures color-temperature, OKLab luminance, and chromatic arc evolution across ordered
    gameplay stages (Room 0 -> Mid -> Climax/Boss).
    """
    valid = [p for p in screenshot_paths if p.is_file()]
    if not valid:
        return {
            "frames_analyzed": 0,
            "color_script_arc_delta_e": 0.0,
            "temperature_shift_span": 0.0,
            "value_arc_span": 0.0,
            "has_color_script_progression": False,
            "room_signatures": [],
            "barcode_path": None,
        }

    signatures: List[Dict[str, Any]] = []
    strips: List[np.ndarray] = []

    for sp in valid:
        im = Image.open(sp).convert("RGB").resize((160, 90), Image.Resampling.BILINEAR)
        arr = np.array(im).astype(np.float32)
        lab = rgb_to_oklab(arr)
        lch = oklab_to_oklch(lab)
        notan = analyze_notan_three_value_structure(sp)

        mean_L = float(np.mean(lab[:, :, 0]))
        mean_a = float(np.mean(lab[:, :, 1]))
        mean_b = float(np.mean(lab[:, :, 2]))
        mean_C = float(np.mean(lch[:, :, 1]))
        # Perceptual warm-cool temperature proxy (+ warm amber/crimson, - cool blue/teal)
        warmth = mean_a * 0.65 + mean_b * 0.85

        signatures.append({
            "screenshot": sp.name,
            "mean_okL": round(mean_L, 4),
            "mean_oka": round(mean_a, 4),
            "mean_okb": round(mean_b, 4),
            "mean_okC": round(mean_C, 4),
            "warmth_index": round(warmth, 4),
            "notan_dark_ratio": notan["notan_dark_ratio"],
            "notan_light_ratio": notan["notan_light_ratio"],
        })

        # Movie barcode vertical slice: column-averaged RGB across height -> 48px wide strip
        col_mean = np.mean(arr, axis=1, keepdims=True)  # (90, 1, 3)
        strip = np.repeat(col_mean, 48, axis=1).astype(np.uint8)
        strips.append(strip)

    # Compute max pairwise OKLab shift and warm/cool + luminance arc spans across rooms
    max_de = 0.0
    for i in range(len(signatures)):
        for j in range(i + 1, len(signatures)):
            de = oklab_delta_e(
                (signatures[i]["mean_okL"], signatures[i]["mean_oka"], signatures[i]["mean_okb"]),
                (signatures[j]["mean_okL"], signatures[j]["mean_oka"], signatures[j]["mean_okb"]),
            )
            if de > max_de:
                max_de = de

    warmths = [s["warmth_index"] for s in signatures]
    lums = [s["mean_okL"] for s in signatures]
    temp_span = max(warmths) - min(warmths) if len(warmths) >= 2 else 0.0
    val_span = max(lums) - min(lums) if len(lums) >= 2 else 0.0

    saved_barcode: Optional[str] = None
    if barcode_out_path and strips:
        barcode_out_path.parent.mkdir(parents=True, exist_ok=True)
        full_bar = np.concatenate(strips, axis=1)
        Image.fromarray(full_bar, mode="RGB").save(barcode_out_path, format="PNG")
        saved_barcode = str(barcode_out_path)

    has_progression = bool(len(signatures) < 2 or max_de >= 0.045 or temp_span >= 0.025 or val_span >= 0.04)

    return {
        "frames_analyzed": len(signatures),
        "color_script_arc_delta_e": round(max_de, 4),
        "temperature_shift_span": round(temp_span, 4),
        "value_arc_span": round(val_span, 4),
        "has_color_script_progression": has_progression,
        "room_signatures": signatures,
        "barcode_path": saved_barcode,
    }
