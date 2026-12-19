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


# ---------------------------------------------------------------------------
# LUDUS-HARNESS v6.0 — James Gurney (*Color and Light*) Gamut Masking &
# Shadow Chromaticity / Warm-Cool Polarity Auditors
# ---------------------------------------------------------------------------

def _convex_hull_2d(points: np.ndarray) -> np.ndarray:
    """Pure-NumPy monotone chain 2D convex hull returning CCW vertices (K, 2)."""
    if len(points) <= 2:
        return points.copy()
    pts = points[np.lexsort((points[:, 1], points[:, 0]))]
    # Remove near-duplicates
    uniq = [pts[0]]
    for p in pts[1:]:
        if abs(p[0] - uniq[-1][0]) > 1e-6 or abs(p[1] - uniq[-1][1]) > 1e-6:
            uniq.append(p)
    if len(uniq) <= 2:
        return np.array(uniq, dtype=np.float32)

    def cross(o: np.ndarray, a: np.ndarray, b: np.ndarray) -> float:
        return float((a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0]))

    lower: List[np.ndarray] = []
    for p in uniq:
        while len(lower) >= 2 and cross(lower[-2], lower[-1], p) <= 0.0:
            lower.pop()
        lower.append(p)
    upper: List[np.ndarray] = []
    for p in reversed(uniq):
        while len(upper) >= 2 and cross(upper[-2], upper[-1], p) <= 0.0:
            upper.pop()
        upper.append(p)
    return np.array(lower[:-1] + upper[:-1], dtype=np.float32)


def _polygon_area_2d(poly: np.ndarray) -> float:
    if len(poly) < 3:
        return 0.0
    x, y = poly[:, 0], poly[:, 1]
    return float(0.5 * abs(np.dot(x, np.roll(y, -1)) - np.dot(y, np.roll(x, -1))))


def _points_to_convex_polygon_dist(pts: np.ndarray, poly: np.ndarray) -> np.ndarray:
    """Vectorized Euclidean distance from points (N, 2) to a CCW convex polygon (M, 2); 0 inside."""
    n = len(pts)
    if len(poly) == 0 or n == 0:
        return np.zeros(n, dtype=np.float32)
    if len(poly) == 1:
        return np.linalg.norm(pts - poly[0], axis=1)
    if len(poly) == 2:
        a, b = poly[0], poly[1]
        ab = b - a
        denom = max(1e-9, float(np.dot(ab, ab)))
        t = np.clip(np.sum((pts - a) * ab, axis=1) / denom, 0.0, 1.0)
        proj = a + t[:, None] * ab[None, :]
        return np.linalg.norm(pts - proj, axis=1)

    inside = np.ones(n, dtype=bool)
    min_d2 = np.full(n, np.inf, dtype=np.float32)
    m = len(poly)
    for i in range(m):
        a = poly[i]
        b = poly[(i + 1) % m]
        ab = b - a
        ap = pts - a
        # CCW polygon: interior lies on left side (cross >= 0)
        cr = ab[0] * ap[:, 1] - ab[1] * ap[:, 0]
        inside &= (cr >= -1e-6)
        denom = max(1e-9, float(np.dot(ab, ab)))
        t = np.clip((ap[:, 0] * ab[0] + ap[:, 1] * ab[1]) / denom, 0.0, 1.0)
        dx = ap[:, 0] - t * ab[0]
        dy = ap[:, 1] - t * ab[1]
        d2 = dx * dx + dy * dy
        min_d2 = np.minimum(min_d2, d2)
    dist = np.sqrt(np.maximum(0.0, min_d2))
    dist[inside] = 0.0
    return dist


def _hex_to_oklab_ab(hex_str: str) -> Optional[Tuple[float, float]]:
    try:
        rgb = hex_to_rgb(hex_str)
    except Exception:
        return None
    lab = rgb_to_oklab(np.array([[rgb]], dtype=np.float32))[0, 0]
    return (float(lab[1]), float(lab[2]))


def build_gamut_mask_from_bible(art_bible: Dict[str, Any]) -> Dict[str, Any]:
    """
    Construct a James Gurney OKLab (a, b) Gamut Mask polygon + optional disjoint accent disks
    directly from `ART_BIBLE.json` (`gamut_and_lighting_rig` or `palette_60_30_10`).
    """
    rig = art_bible.get("gamut_and_lighting_rig") if isinstance(art_bible, dict) else None
    pal = art_bible.get("palette_60_30_10") if isinstance(art_bible, dict) else None

    mood_hexes: List[str] = []
    accent_hexes: List[str] = []
    mask_type = "mood_and_accent"
    derived_from = "none"

    if isinstance(rig, dict) and rig.get("mood_primaries_hex"):
        mood_hexes = list(rig.get("mood_primaries_hex") or [])
        accent_hexes = list(rig.get("accent_hex") or [])
        mask_type = str(rig.get("mask_type") or "mood_and_accent")
        derived_from = "gamut_and_lighting_rig"
    elif isinstance(pal, dict):
        mood_hexes = list(pal.get("dominant_60_ground") or []) + list(pal.get("secondary_30_structure") or [])
        accent_hexes = list(pal.get("accent_10_focal") or [])
        derived_from = "palette_60_30_10"

    mood_pts = [pt for hx in mood_hexes if (pt := _hex_to_oklab_ab(hx)) is not None]
    accent_pts = [pt for hx in accent_hexes if (pt := _hex_to_oklab_ab(hx)) is not None]

    # Include origin (0, 0) lightly for non-atmospheric masks so neutrals remain inside
    if mood_pts and mask_type != "atmospheric_triad":
        mood_pts.append((0.0, 0.0))
    hull = _convex_hull_2d(np.array(mood_pts, dtype=np.float32)) if mood_pts else np.zeros((0, 2), dtype=np.float32)
    centroid = [round(float(np.mean(hull[:, 0])), 4), round(float(np.mean(hull[:, 1])), 4)] if len(hull) else [0.0, 0.0]

    return {
        "mask_type": mask_type,
        "mood_polygon_ab": [[round(float(p[0]), 4), round(float(p[1]), 4)] for p in hull],
        "accent_disks_ab": [[round(float(p[0]), 4), round(float(p[1]), 4), 0.045] for p in accent_pts],
        "subjective_neutral_ab": centroid,
        "derived_from": derived_from,
    }


def audit_screenshot_gamut_mask(
    screenshot_path: Path,
    gamut_mask: Optional[Dict[str, Any]] = None,
    tolerance_ab: float = 0.032,
) -> Dict[str, Any]:
    """
    James Gurney (*Color and Light* Ch. 4 & Ch. 7) OKLab Gamut Mask & Anti-Rainbow-Soup Auditor.
    Works both with an explicit Gamut Mask (from ART_BIBLE) AND reference-free on any frame!
    """
    im = Image.open(screenshot_path).convert("RGB").resize((240, 135), Image.Resampling.BILINEAR)
    arr = np.array(im, dtype=np.float32)[int(135 * 0.08) :, :, :]  # exclude top HUD 8%
    lab = rgb_to_oklab(arr)
    lch = oklab_to_oklch(lab)
    ab = lab[:, :, 1:3].reshape(-1, 2)
    C = lch[:, :, 1].reshape(-1)
    H = lch[:, :, 2].reshape(-1)

    chroma_mask = C > 0.04
    ab_c = ab[chroma_mask]
    C_c = C[chroma_mask]
    H_c = H[chroma_mask]

    # 1. Reference-free Fruit Salad / Rainbow Soup index (12 x 30-deg hue bins + 90%-mass hull area)
    if len(C_c) >= 24:
        bins = np.floor((H_c % 360.0) / 30.0).astype(int) % 12
        sector_mass = np.bincount(bins, weights=C_c, minlength=12)
        total_mass = float(np.sum(sector_mass)) + 1e-9
        active_sectors = int(np.sum((sector_mass / total_mass) >= 0.05))
        c90 = float(np.percentile(C_c, 92))
        core_pts = ab_c[C_c <= c90]
        hull = _convex_hull_2d(core_pts[:: max(1, len(core_pts) // 800)]) if len(core_pts) >= 3 else np.zeros((0, 2))
        hull_coverage = _polygon_area_2d(hull) / (math.pi * 0.22 * 0.22)
        median_chroma = float(np.median(C_c))
        subj_neutral = [round(float(np.mean(ab[:, 0])), 4), round(float(np.mean(ab[:, 1])), 4)]
    else:
        active_sectors = 0
        hull_coverage = 0.0
        median_chroma = 0.0
        subj_neutral = [0.0, 0.0]

    rainbow_soup = bool(active_sectors >= 7 and hull_coverage > 0.48 and median_chroma > 0.095)

    # 2. Gurney "The Green Problem" (uniform artificial high-chroma yellow-green dominance)
    green_mask = (H >= 115.0) & (H <= 155.0) & (C > 0.14)
    green_ratio = float(np.mean(green_mask))
    green_hue_std = float(np.std(H[green_mask])) if np.sum(green_mask) > 20 else 99.0
    raw_green_monotony = bool(green_ratio > 0.45 and green_hue_std < 6.0)

    # 3. Declared Gamut Mask inlier evaluation (if provided)
    inlier_ratio = None
    mean_oob_dist = None
    if gamut_mask and gamut_mask.get("mood_polygon_ab") and len(ab_c) > 0:
        poly = np.array(gamut_mask["mood_polygon_ab"], dtype=np.float32)
        d = _points_to_convex_polygon_dist(ab_c, poly)
        for ax, ay, ar in gamut_mask.get("accent_disks_ab") or []:
            da = np.maximum(0.0, np.hypot(ab_c[:, 0] - ax, ab_c[:, 1] - ay) - ar)
            d = np.minimum(d, da)
        inlier_ratio = round(float(np.mean(d <= tolerance_ab)), 4)
        mean_oob_dist = round(float(np.mean(np.maximum(0.0, d - tolerance_ab))), 5)

    gamut_ok = not rainbow_soup and not raw_green_monotony and (inlier_ratio is None or inlier_ratio >= 0.78)
    return {
        "gamut_inlier_ratio": inlier_ratio,
        "mean_oob_distance": mean_oob_dist,
        "active_hue_sectors_30deg": active_sectors,
        "chroma_hull_coverage": round(float(hull_coverage), 4),
        "median_chroma": round(float(median_chroma), 4),
        "subjective_neutral_ab": subj_neutral,
        "rainbow_soup_detected": rainbow_soup,
        "raw_green_monotony_detected": raw_green_monotony,
        "gamut_cohesion_ok": gamut_ok,
    }


def audit_lighting_and_shadow_physics(
    screenshot_path: Path,
    lighting_mode: str = "direct",
) -> Dict[str, Any]:
    """
    James Gurney (*Color and Light* Ch. 3 & Ch. 6) Shadow Chromaticity, Anti-Pure-Black &
    Warm-Key <-> Cool-Shadow Temperature Polarity Auditor.
    """
    im = Image.open(screenshot_path).convert("RGB").resize((240, 135), Image.Resampling.BILINEAR)
    arr = np.array(im, dtype=np.float32)[int(135 * 0.08) :, :, :]
    lab = rgb_to_oklab(arr)
    L = lab[:, :, 0].reshape(-1)
    a = lab[:, :, 1].reshape(-1)
    b = lab[:, :, 2].reshape(-1)
    C = np.sqrt(a * a + b * b)

    # Orange (55 deg) <-> Blue (235 deg) perceptual warm-cool thermal axis
    temp = 0.5736 * a + 0.8192 * b

    p10, p20, p80, p90 = [float(np.percentile(L, p)) for p in (10, 20, 80, 90)]
    shadow_mask = L <= max(0.28, p20)
    lit_mask = L >= min(0.75, p80)

    dark_pool = L < 0.28
    clipped_black_ratio = (
        float(np.mean((L[dark_pool] < 0.07) & (C[dark_pool] < 0.012)))
        if np.any(dark_pool)
        else 0.0
    )
    shadow_mean_chroma = float(np.mean(C[shadow_mask])) if np.any(shadow_mask) else 0.0
    lit_temp = float(np.mean(temp[lit_mask])) if np.any(lit_mask) else 0.0
    shadow_temp = float(np.mean(temp[shadow_mask])) if np.any(shadow_mask) else 0.0
    temp_delta = lit_temp - shadow_temp

    if temp_delta >= 0.016:
        polarity = "warm_key_cool_shadow"
    elif temp_delta <= -0.016:
        polarity = "cool_key_warm_shadow"
    else:
        polarity = "flat_achromatic" if shadow_mean_chroma < 0.018 else "monotone_temp"

    lighting_ratio = p90 - p10
    min_ratio = 0.22 if lighting_mode in {"overcast", "nocturne"} else 0.28
    has_chromatic_shadows = bool(clipped_black_ratio <= 0.35 and (shadow_mean_chroma >= 0.014 or abs(temp_delta) >= 0.016))
    lighting_ok = bool(clipped_black_ratio <= 0.42 and lighting_ratio >= min_ratio)

    return {
        "lighting_mode": lighting_mode,
        "clipped_black_shadow_ratio": round(clipped_black_ratio, 4),
        "shadow_mean_chroma": round(shadow_mean_chroma, 4),
        "lit_temp": round(lit_temp, 4),
        "shadow_temp": round(shadow_temp, 4),
        "key_shadow_temp_delta": round(temp_delta, 4),
        "temp_polarity": polarity,
        "lighting_ratio_okL": round(lighting_ratio, 4),
        "has_chromatic_shadows": has_chromatic_shadows,
        "lighting_physics_ok": lighting_ok,
    }


# ---------------------------------------------------------------------------
# LUDUS-HARNESS v8.16 — Hodent Color-Vision Deficiency (Viénot 1999) &
# Bruce Block Visual Color-Value Hierarchy / Intensity / Eye-Trace Auditors
# ---------------------------------------------------------------------------

# Viénot, Brettel & Mollon (1999) linear-sRGB dichromat simulation matrices
_VIENOT_1999_MATRICES: Dict[str, np.ndarray] = {
    "deuteranopia": np.array(
        [
            [0.367322, 0.860646, -0.227968],
            [0.280085, 0.672501, 0.047413],
            [-0.011820, 0.042940, 0.968881],
        ],
        dtype=np.float32,
    ),
    "protanopia": np.array(
        [
            [0.152286, 1.052583, -0.204868],
            [0.114503, 0.786281, 0.099216],
            [-0.003882, -0.048116, 1.051998],
        ],
        dtype=np.float32,
    ),
    "tritanopia": np.array(
        [
            [1.255528, -0.076749, -0.178779],
            [-0.078411, 0.930809, 0.147602],
            [0.004733, 0.691367, 0.303900],
        ],
        dtype=np.float32,
    ),
}


def simulate_cvd_rgb(rgb_255: np.ndarray, mode: str = "deuteranopia") -> np.ndarray:
    """
    Viénot (1999) Linear-RGB Color-Vision Deficiency (CVD) simulator.
    Converts sRGB [0, 255] via `srgb_to_linear`, applies the linear-RGB dichromat
    projection matrix for `deuteranopia`, `protanopia` (or `tritanopia`), and
    converts back via `linear_to_srgb * 255.0` clamped to [0, 255].
    """
    arr = np.asarray(rgb_255, dtype=np.float32)
    m = str(mode).strip().lower()
    if m == "normal":
        return np.clip(arr, 0.0, 255.0).astype(np.float32)
    mat = _VIENOT_1999_MATRICES.get(m)
    if mat is None:
        raise ValueError(f"Unsupported CVD simulation mode: {mode!r}")

    lin = srgb_to_linear(arr / 255.0)
    sim_lin = np.einsum("...j,ij->...i", lin, mat)
    sim_srgb = linear_to_srgb(np.clip(sim_lin, 0.0, 1.0)) * 255.0
    return np.clip(sim_srgb, 0.0, 255.0).astype(np.float32)


def _extract_hex_list(val: Any) -> List[str]:
    if isinstance(val, str):
        return [val] if parse_hex_rgb(val) is not None else []
    if isinstance(val, (list, tuple)):
        return [v for v in val if isinstance(v, str) and parse_hex_rgb(v) is not None]
    return []


def audit_colorblind_palette_and_frame(
    screenshot_path: Optional[Path] = None,
    art_bible: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """
    Celia Hodent (*The Gamer's Brain*, ~8% male red-green CVD) Colorblindness Auditor.
    1. Audits `art_bible["palette_roles"]` hero/player vs enemy/threat/danger hex pairs under
       Viénot 1999 Protanopia & Deuteranopia (`HODENT_COLORBLIND_ROLE_COLLISION`).
    2. Audits gameplay screenshot chroma retention & OKLab luminance span under CVD
       (`HODENT_COLORBLIND_RED_GREEN_FLAT_VALUE`).
    """
    issues: List[str] = []
    warnings: List[str] = []
    role_audits: List[Dict[str, Any]] = []

    hero_tokens = ("hero", "player", "protagonist", "ally")
    enemy_tokens = ("enemy", "threat", "danger", "hazard", "boss", "hostile")

    if isinstance(art_bible, dict) and isinstance(art_bible.get("palette_roles"), dict):
        roles = art_bible["palette_roles"]
        hero_entries: List[Tuple[str, str]] = []
        enemy_entries: List[Tuple[str, str]] = []
        for k, v in roles.items():
            kl = str(k).lower()
            hexes = _extract_hex_list(v)
            if not hexes:
                continue
            if any(tok in kl for tok in hero_tokens):
                for hx in hexes:
                    hero_entries.append((str(k), hx))
            elif any(tok in kl for tok in enemy_tokens):
                for hx in hexes:
                    enemy_entries.append((str(k), hx))

        for h_role, h_hex in hero_entries:
            h_rgb_tuple = parse_hex_rgb(h_hex)
            if h_rgb_tuple is None:
                continue
            h_rgb = np.array(h_rgb_tuple, dtype=np.float32)
            h_orig_lab = rgb_to_oklab(h_rgb)
            for e_role, e_hex in enemy_entries:
                e_rgb_tuple = parse_hex_rgb(e_hex)
                if e_rgb_tuple is None:
                    continue
                e_rgb = np.array(e_rgb_tuple, dtype=np.float32)
                e_orig_lab = rgb_to_oklab(e_rgb)

                h_prot_lab = rgb_to_oklab(simulate_cvd_rgb(h_rgb, "protanopia"))
                e_prot_lab = rgb_to_oklab(simulate_cvd_rgb(e_rgb, "protanopia"))
                h_deut_lab = rgb_to_oklab(simulate_cvd_rgb(h_rgb, "deuteranopia"))
                e_deut_lab = rgb_to_oklab(simulate_cvd_rgb(e_rgb, "deuteranopia"))

                prot_de = oklab_delta_e(h_prot_lab, e_prot_lab)
                deut_de = oklab_delta_e(h_deut_lab, e_deut_lab)
                prot_dL = abs(float(h_prot_lab[0]) - float(e_prot_lab[0]))
                deut_dL = abs(float(h_deut_lab[0]) - float(e_deut_lab[0]))
                orig_dL = abs(float(h_orig_lab[0]) - float(e_orig_lab[0]))

                min_cvd_delta_e = min(prot_de, deut_de)
                min_value_delta = min(prot_dL, deut_dL)
                collision = bool(min_cvd_delta_e < 0.11 and min_value_delta < 0.16)

                role_audits.append({
                    "hero_role": h_role,
                    "hero_hex": h_hex,
                    "enemy_role": e_role,
                    "enemy_hex": e_hex,
                    "orig_value_delta": round(orig_dL, 4),
                    "protanopia_delta_e": round(prot_de, 4),
                    "protanopia_value_delta": round(prot_dL, 4),
                    "deuteranopia_delta_e": round(deut_de, 4),
                    "deuteranopia_value_delta": round(deut_dL, 4),
                    "min_cvd_delta_e": round(min_cvd_delta_e, 4),
                    "min_value_delta": round(min_value_delta, 4),
                    "collision": collision,
                })
                if collision:
                    issues.append(
                        f"HODENT_COLORBLIND_ROLE_COLLISION: {h_role}({h_hex}) vs {e_role}({e_hex}) "
                        f"collapses under CVD (min_cvd_delta_e={min_cvd_delta_e:.4f} < 0.11, "
                        f"min_value_delta={min_value_delta:.4f} < 0.16); separate luminance (|ΔL_OK| >= 0.16) "
                        f"or shift hue onto blue-yellow axis."
                    )

    min_chroma_retention: Optional[float] = None
    l_span: Optional[float] = None
    orig_c: Optional[float] = None
    deut_c: Optional[float] = None
    prot_c: Optional[float] = None

    sp = Path(screenshot_path) if screenshot_path is not None else None
    if sp is not None and sp.is_file():
        im = Image.open(sp).convert("RGB").resize((240, 135), Image.Resampling.BILINEAR)
        arr = np.array(im, dtype=np.float32)[int(135 * 0.08) :, :, :]  # exclude top 8% HUD
        orig_lab = rgb_to_oklab(arr)
        orig_lch = oklab_to_oklch(orig_lab)
        deut_lch = rgb_to_oklch(simulate_cvd_rgb(arr, "deuteranopia"))
        prot_lch = rgb_to_oklch(simulate_cvd_rgb(arr, "protanopia"))

        orig_c = float(np.percentile(orig_lch[:, :, 1], 90))
        deut_c = float(np.percentile(deut_lch[:, :, 1], 90))
        prot_c = float(np.percentile(prot_lch[:, :, 1], 90))
        min_chroma_retention = min(deut_c, prot_c) / max(1e-4, orig_c)
        l_span = float(np.percentile(orig_lab[:, :, 0], 90) - np.percentile(orig_lab[:, :, 0], 10))

        if orig_c >= 0.11 and min_chroma_retention < 0.45 and l_span < 0.18:
            msg = (
                f"HODENT_COLORBLIND_RED_GREEN_FLAT_VALUE: frame loses chromatic separation under CVD "
                f"(orig_p90_C={orig_c:.4f}, min_chroma_retention={min_chroma_retention:.3f} < 0.45, "
                f"L_span={l_span:.4f} < 0.18); reinforce value contrast so red-green players retain figure-ground clarity."
            )
            warnings.append(msg)
            if l_span < 0.12:
                issues.append(msg)

    return {
        "cvd_ok": len(issues) == 0,
        "role_audits": role_audits,
        "min_chroma_retention": round(min_chroma_retention, 4) if min_chroma_retention is not None else None,
        "luminance_span_okL": round(l_span, 4) if l_span is not None else None,
        "orig_p90_C": round(orig_c, 4) if orig_c is not None else None,
        "deuteranopia_p90_C": round(deut_c, 4) if deut_c is not None else None,
        "protanopia_p90_C": round(prot_c, 4) if prot_c is not None else None,
        "issues": issues,
        "warnings": warnings,
    }


def audit_block_color_value_hierarchy(screenshot_path: Path) -> Dict[str, Any]:
    """
    Bruce Block (*The Visual Story* Ch. 6) Yellow-Lightness / Blue-Darkness Physical Law Auditor.
    Detects high-chroma bright yellow along the outer 18% perimeter border hijacking first eye
    fixation away from the inner active playfield.
    """
    sp = Path(screenshot_path)
    issues: List[str] = []
    warnings: List[str] = []
    if not sp.is_file():
        return {
            "color_value_ok": True,
            "perimeter_bright_yellow_ratio": 0.0,
            "center_p95_L": 0.0,
            "center_max_chroma": 0.0,
            "issues": issues,
            "warnings": warnings,
        }

    im = Image.open(sp).convert("RGB").resize((240, 135), Image.Resampling.BILINEAR)
    arr = np.array(im, dtype=np.float32)[int(135 * 0.08) :, :, :]  # exclude top 8% HUD
    h_px, w_px = arr.shape[:2]

    bh = max(1, int(round(h_px * 0.18)))
    bw = max(1, int(round(w_px * 0.18)))
    center_mask = np.zeros((h_px, w_px), dtype=bool)
    center_mask[bh : h_px - bh, bw : w_px - bw] = True
    perim_mask = ~center_mask

    lch = rgb_to_oklch(arr)
    L = lch[:, :, 0]
    C = lch[:, :, 1]
    H = lch[:, :, 2]

    perim_L = L[perim_mask]
    perim_C = C[perim_mask]
    perim_H = H[perim_mask]
    bright_yellow_mask = (perim_H >= 75.0) & (perim_H <= 118.0) & (perim_C > 0.13) & (perim_L > 0.78)
    perimeter_bright_yellow_ratio = float(np.mean(bright_yellow_mask))
    perimeter_bright_yellow_mean_L = (
        float(np.mean(perim_L[bright_yellow_mask])) if np.any(bright_yellow_mask) else 0.0
    )

    center_L = L[center_mask]
    center_C = C[center_mask]
    center_p95_L = float(np.percentile(center_L, 95))
    center_max_chroma = float(np.max(center_C))

    if perimeter_bright_yellow_ratio >= 0.06 and perimeter_bright_yellow_mean_L > (center_p95_L - 0.02):
        warnings.append(
            f"BLOCK_PERIMETER_YELLOW_FIXATION_HIJACK: outer 18% perimeter contains "
            f"{perimeter_bright_yellow_ratio:.1%} bright yellow (mean L={perimeter_bright_yellow_mean_L:.3f} vs "
            f"center p95 L={center_p95_L:.3f}); dim or desaturate perimeter yellow so the active center keeps first fixation."
        )

    return {
        "color_value_ok": len(issues) == 0,
        "perimeter_bright_yellow_ratio": round(perimeter_bright_yellow_ratio, 4),
        "perimeter_bright_yellow_mean_L": round(perimeter_bright_yellow_mean_L, 4),
        "center_p95_L": round(center_p95_L, 4),
        "center_max_chroma": round(center_max_chroma, 4),
        "issues": issues,
        "warnings": warnings,
    }


def audit_block_intensity_and_eye_trace(screenshots: Sequence[Path]) -> Dict[str, Any]:
    """
    Bruce Block (*The Visual Story* Ch. 2 & Ch. 9) Story-Visual Intensity Progression &
    3x3 Eye-Trace Quadrant Continuity Auditor across ordered gameplay screenshots.
    """
    valid = [Path(p) for p in screenshots if Path(p).is_file()]
    if not valid:
        return {
            "intensity_arc_ok": True,
            "shots": [],
            "intensities": [],
            "eye_trace_quadrants": [],
            "eye_trace_max_quadrant_jump": 0,
            "premature_climax_detected": False,
            "warnings": [],
        }

    shots: List[Dict[str, Any]] = []
    intensities: List[float] = []
    quadrants: List[List[int]] = []
    warnings: List[str] = []

    for sp in valid:
        im = Image.open(sp).convert("RGB").resize((240, 135), Image.Resampling.BILINEAR)
        arr = np.array(im, dtype=np.float32)[int(135 * 0.08) :, :, :]  # exclude top 8% HUD
        lab = rgb_to_oklab(arr)
        lch = oklab_to_oklch(lab)
        L = lab[:, :, 0]
        C = lch[:, :, 1]

        gx = np.abs(np.diff(L, axis=1, prepend=L[:, :1]))
        gy = np.abs(np.diff(L, axis=0, prepend=L[:1, :]))
        mean_sobel = float(np.mean(np.hypot(gx, gy)))

        p95_L = float(np.percentile(L, 95))
        p10_L = float(np.percentile(L, 10))
        p90_C = float(np.percentile(C, 90))
        i_vis = float(
            np.clip(
                0.45 * ((p95_L - p10_L) / 0.85)
                + 0.30 * min(1.0, mean_sobel / 0.09)
                + 0.25 * min(1.0, p90_C / 0.22),
                0.0,
                1.0,
            )
        )

        # 3x3 Eye-Trace grid (row 0..2, col 0..2): highest local tonal contrast (p95_L - p5_L)
        h_px, w_px = L.shape
        best_r, best_c = 0, 0
        best_contrast = -1.0
        for r in range(3):
            r0 = (r * h_px) // 3
            r1 = ((r + 1) * h_px) // 3
            for c in range(3):
                c0 = (c * w_px) // 3
                c1 = ((c + 1) * w_px) // 3
                cell_L = L[r0:r1, c0:c1]
                contrast = float(np.percentile(cell_L, 95) - np.percentile(cell_L, 5))
                if contrast > best_contrast:
                    best_contrast = contrast
                    best_r, best_c = r, c

        i_vis_r = round(i_vis, 4)
        intensities.append(i_vis_r)
        quadrants.append([best_r, best_c])
        shots.append({
            "screenshot": sp.name,
            "intensity": i_vis_r,
            "luma_contrast_p95_p10": round(p95_L - p10_L, 4),
            "mean_sobel": round(mean_sobel, 4),
            "p90_C": round(p90_C, 4),
            "eye_trace_quadrant": [best_r, best_c],
            "eye_trace_quadrant_contrast": round(best_contrast, 4),
        })

    max_jump = 0
    for idx in range(1, len(quadrants)):
        jump = abs(quadrants[idx][0] - quadrants[idx - 1][0]) + abs(quadrants[idx][1] - quadrants[idx - 1][1])
        if jump > max_jump:
            max_jump = jump

    premature_climax = False
    if len(intensities) >= 3 and intensities[0] > intensities[-1] + 0.16:
        premature_climax = True
        warnings.append(
            f"BLOCK_PREMATURE_VISUAL_CLIMAX: opening shot visual intensity ({intensities[0]:.3f}) exceeds "
            f"final shot ({intensities[-1]:.3f}) by > 0.16; escalate contrast, line energy, and chroma toward the climax."
        )

    return {
        "intensity_arc_ok": len(warnings) == 0,
        "shots": shots,
        "intensities": intensities,
        "eye_trace_quadrants": quadrants,
        "eye_trace_max_quadrant_jump": max_jump,
        "premature_climax_detected": premature_climax,
        "warnings": warnings,
    }


# ---------------------------------------------------------------------------
# LUDUS-HARNESS v8.19 — Bruce Block 26-D Visual Structure Lock (`VIS-GATE-01`)
# ---------------------------------------------------------------------------

BLOCK_26_VISUAL_VARIABLES: Tuple[str, ...] = (
    # 0. STORY (1)
    "story.conflict_intensity",
    # 1. SPACE (4)
    "space.depth_type",
    "space.recognizability",
    "space.frame_openness",
    "space.surface_divisions",
    # 2. LINE (3)
    "line.orientation_static",
    "line.direction_motion",
    "line.quality_curvature",
    # 3. SHAPE (1)
    "shape.basic_silhouette",
    # 4. COLOR (4)
    "color.hue_8basic",
    "color.brightness",
    "color.saturation",
    "color.warm_cool",
    # 5. TONE (2)
    "tone.control_method",
    "tone.subject_coincidence",
    # 6. MOVEMENT (4)
    "movement.object_track_bg",
    "movement.object_speed",
    "movement.eye_trace_q1_q9",
    "movement.camera_stability",
    # 7. RHYTHM (7)
    "rhythm.stationary_tempo",
    "rhythm.stationary_regularity",
    "rhythm.moving_tempo",
    "rhythm.moving_regularity",
    "rhythm.editorial_tempo",
    "rhythm.editorial_regularity",
    "rhythm.event_continuity",
)


def _extract_axis_names(raw: Any) -> List[str]:
    if isinstance(raw, dict):
        return [str(k).strip() for k in raw.keys() if str(k).strip()]
    if isinstance(raw, (list, tuple, set)):
        out: List[str] = []
        seen: set[str] = set()
        for item in raw:
            name = str(item).strip()
            if name and name not in seen:
                seen.add(name)
                out.append(name)
        return out
    return []


def audit_block_26d_visual_manifest(manifest: Dict[str, Any]) -> Dict[str, Any]:
    """
    Bruce Block (*The Visual Story* Appendix A) 26-D Visual Structure Lock (`VIS-GATE-01`):
      1. Enforces "Don't Go Crazy" Rule: `constants_lock` must hold `21..23` locked variables,
         `dynamic_axes` must hold `2..4` dynamic visual axes, with ZERO overlap between them
         (`BLOCK_DONT_GO_CRAZY_VIOLATION`).
      2. Audits optional `color_script` entries (hex strings, `{"hex": ...}` dicts, or explicit
         OKLCH dicts `{"L", "C", "h_deg"}`) for Bruce Block's Yellow-Lightness / Blue-Darkness
         physical law (`BLOCK_YELLOW_BLUE_VALUE_PARADOX`).
    """
    src: Dict[str, Any] = manifest if isinstance(manifest, dict) else {}
    if "constants_lock" not in src and "dynamic_axes" not in src:
        for nested_key in ("visual_structure_manifest", "block_visual_constants"):
            if isinstance(src.get(nested_key), dict):
                src = src[nested_key]
                break

    constants_lock = _extract_axis_names(src.get("constants_lock"))
    dynamic_raw = src.get("dynamic_axes")
    if dynamic_raw is None:
        dynamic_raw = src.get("dynamic_visual_axes")
    dynamic_axes = _extract_axis_names(dynamic_raw)

    issues: List[str] = []
    warnings: List[str] = []

    const_count = len(constants_lock)
    dyn_count = len(dynamic_axes)
    overlap = sorted(set(constants_lock) & set(dynamic_axes))

    if not (21 <= const_count <= 23):
        issues.append(
            f"BLOCK_DONT_GO_CRAZY_VIOLATION: constants_lock count={const_count} "
            f"(must lock 21-23 of the 26 Bruce Block visual variables)."
        )
    if not (2 <= dyn_count <= 4):
        issues.append(
            f"BLOCK_DONT_GO_CRAZY_VIOLATION: dynamic_axes count={dyn_count} "
            f"(must vary only 2-4 primary visual axes)."
        )
    if overlap:
        issues.append(
            f"BLOCK_DONT_GO_CRAZY_VIOLATION: variables cannot be both constant and dynamic: {overlap}."
        )

    canonical_set = set(BLOCK_26_VISUAL_VARIABLES)
    unknown_keys = sorted((set(constants_lock) | set(dynamic_axes)) - canonical_set)
    if unknown_keys:
        warnings.append(
            f"BLOCK_26D_NON_CANONICAL_KEYS: unrecognized keys outside BLOCK_26_VISUAL_VARIABLES: {unknown_keys[:6]}"
        )

    # Optional color_script yellow-dark / blue-bright paradox audit
    color_script_raw = src.get("color_script")
    if color_script_raw is None:
        color_script_raw = src.get("color_script_8hue")
    color_entries = color_script_raw if isinstance(color_script_raw, (list, tuple)) else []

    color_audits: List[Dict[str, Any]] = []
    paradox_violations: List[Dict[str, Any]] = []
    for idx, entry in enumerate(color_entries):
        hx: Optional[str] = None
        L: Optional[float] = None
        C: Optional[float] = None
        h_deg: Optional[float] = None
        rgb_tuple: Optional[Tuple[int, int, int]] = None

        if isinstance(entry, str):
            hx = entry
        elif isinstance(entry, dict):
            hx_cand = entry.get("hex") or entry.get("color") or entry.get("primary_hex")
            if isinstance(hx_cand, str):
                hx = hx_cand
            oklch_arr = entry.get("oklch")
            if isinstance(oklch_arr, (list, tuple)) and len(oklch_arr) == 3:
                L, C, h_deg = float(oklch_arr[0]), float(oklch_arr[1]), float(oklch_arr[2]) % 360.0
            else:
                if "L" in entry and "C" in entry and ("h_deg" in entry or "h" in entry):
                    L = float(entry["L"])
                    C = float(entry["C"])
                    h_deg = float(entry.get("h_deg", entry.get("h"))) % 360.0

        if hx is not None:
            rgb_tuple = parse_hex_rgb(hx)
            if L is None or C is None or h_deg is None:
                info = hex_to_oklab_and_oklch(hx)
                if info is not None:
                    L = info["L"]
                    C = info["C"]
                    h_deg = info["h_deg"]

        if L is None or C is None or h_deg is None:
            continue

        # Evaluate both exact OKLCH high-chroma paradox and sRGB gamut-ceiling dark-yellow / bright-blue paradox
        hsv_sat = 0.0
        rgb_span = 0
        if rgb_tuple is not None:
            mx = max(rgb_tuple)
            mn = min(rgb_tuple)
            rgb_span = mx - mn
            hsv_sat = (rgb_span / float(mx)) if mx > 0 else 0.0

        yellow_paradox = bool(
            75.0 <= h_deg <= 115.0
            and L < 0.55
            and (C >= 0.14 or (rgb_tuple is not None and C >= 0.095 and hsv_sat >= 0.80))
        )
        blue_paradox = bool(
            240.0 <= h_deg <= 285.0
            and L > 0.82
            and (C >= 0.14 or (rgb_tuple is not None and C >= 0.085 and rgb_span >= 95))
        )

        rec = {
            "index": idx,
            "hex": hx,
            "L": round(L, 4),
            "C": round(C, 4),
            "h_deg": round(h_deg, 1),
            "paradox": "dark_yellow" if yellow_paradox else ("bright_blue" if blue_paradox else None),
        }
        color_audits.append(rec)
        if yellow_paradox:
            paradox_violations.append(rec)
            issues.append(
                f"BLOCK_YELLOW_BLUE_VALUE_PARADOX: color_script[{idx}] ({hx or 'oklch'}) attempts dark "
                f"high-chroma yellow (L={L:.3f} < 0.55, C={C:.3f}, h={h_deg:.1f} deg); pure yellow is inherently bright."
            )
        elif blue_paradox:
            paradox_violations.append(rec)
            issues.append(
                f"BLOCK_YELLOW_BLUE_VALUE_PARADOX: color_script[{idx}] ({hx or 'oklch'}) attempts ultra-bright "
                f"high-chroma blue (L={L:.3f} > 0.82, C={C:.3f}, h={h_deg:.1f} deg); pure blue is inherently dark."
            )

    return {
        "block_26d_ok": len(issues) == 0,
        "total_canonical_variables": len(BLOCK_26_VISUAL_VARIABLES),
        "constants_count": const_count,
        "dynamic_axes_count": dyn_count,
        "overlap": overlap,
        "unknown_keys": unknown_keys,
        "color_script_audited": len(color_audits),
        "color_script_audits": color_audits,
        "paradox_violations": paradox_violations,
        "issues": issues,
        "warnings": warnings,
    }
