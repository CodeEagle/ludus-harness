"""Screenshot-level CV anti-slop forensics: lighting washout, monochrome mud, pill UI, HP bars, tiling & contact AO."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
from PIL import Image, ImageFilter

from .constants_and_color import _hsv_arrays, _luma_array
from oklch_palette_engine import hue_diff_deg, oklab_delta_e, oklab_to_oklch, rgb_to_oklab


def detect_cheap_radial_glow_and_top_washout(screenshot_path: Path) -> Dict[str, Any]:
    """
    Detect two classic AI/Canvas2D lighting taste killers while avoiding outdoor sunset/moon false positives:
    1. `anti_cheap_radial_glow_washout`: oversized smooth isotropic blown-out `radialGradient` orbs
       clipping silhouettes (high squint peak AND low internal edge texture inside the hot blob).
    2. `top_washout_band`: low-saturation bleached white/cream top fog masks overlaid over dark
       interior scenes (exempts richly chromatic golden/amber/blue outdoor sunset skies!).
    """
    with Image.open(screenshot_path) as _im:
        im = _im.convert("RGB")
    full_arr = np.array(im).astype(np.float32)
    fh, fw, _ = full_arr.shape
    full_luma = _luma_array(full_arr)

    # 1. Cheap radial glow washout on standardized 640x360 gameplay band (y: 14%..88%)
    gp_im = im.resize((640, 360), Image.Resampling.BILINEAR)
    garr = np.array(gp_im).astype(np.float32)
    gluma = _luma_array(garr)
    gy0, gy1 = int(360 * 0.14), int(360 * 0.88)
    gplay = gluma[gy0:gy1, :]
    gx = np.abs(np.diff(gplay, axis=1, prepend=gplay[:, :1]))
    gy = np.abs(np.diff(gplay, axis=0, prepend=gplay[:1, :]))
    grad = np.hypot(gx, gy)

    smooth_hot_mask = (gplay > 215.0) & (grad < 8.0)
    core_hot_mask = (gplay > 238.0) & (grad < 6.0)
    smooth_hot_ratio = float(np.mean(smooth_hot_mask))
    core_hot_ratio = float(np.mean(core_hot_mask))

    squint_im = gp_im.filter(ImageFilter.GaussianBlur(radius=14))
    sluma = _luma_array(np.array(squint_im).astype(np.float32))
    splay = sluma[gy0:gy1, :]
    squint_peak_luma = float(np.max(splay))
    squint_hot_mask = splay > 190.0
    squint_hot_ratio = float(np.mean(squint_hot_mask))

    # Distinguish isotropic featureless radial washout blob vs crisp-edged stained-glass / neon sign
    hot_region = gplay > 215.0
    if int(np.sum(hot_region)) >= 80:
        hot_edge_density = float(np.mean(grad[hot_region] > 14.0))
    else:
        hot_edge_density = 1.0

    has_cheap_radial_glow = bool(
        squint_peak_luma >= 198.0
        and (
            (hot_edge_density < 0.12 and smooth_hot_ratio >= 0.0055 and squint_hot_ratio >= 0.003)
            or (core_hot_ratio >= 0.0035 and smooth_hot_ratio >= 0.0065 and squint_hot_ratio >= 0.006)
        )
    )

    # 2. Top washout haze band (y: 0..13% excluding dark HUD boxes luma <= 55)
    top_h = max(8, int(fh * 0.13))
    top_rgb = full_arr[:top_h, :, :]
    top_slice = full_luma[:top_h, :]
    mid_slice = full_luma[int(fh * 0.22) : int(fh * 0.72), :]
    mid_median = float(np.median(mid_slice))
    non_hud_top = top_slice[top_slice > 55.0]
    if non_hud_top.size > 64:
        top_nonhud_p75 = float(np.percentile(non_hud_top, 75))
        top_gt170_ratio = float(np.mean(non_hud_top > 170.0))
    else:
        top_nonhud_p75 = float(np.percentile(top_slice, 75))
        top_gt170_ratio = float(np.mean(top_slice > 170.0))

    tgx = np.abs(np.diff(top_slice, axis=1, prepend=top_slice[:, :1]))
    tgy = np.abs(np.diff(top_slice, axis=0, prepend=top_slice[:1, :]))
    tgrad = np.hypot(tgx, tgy)
    top_bright_mask = top_slice > 165.0
    if int(np.sum(top_bright_mask)) >= 50:
        top_bright_smooth_ratio = float(np.mean(tgrad[top_bright_mask] < 12.0))
        b_rgb = top_rgb[top_bright_mask]
        b_mx = np.maximum(np.max(b_rgb, axis=1), 1.0)
        b_mn = np.min(b_rgb, axis=1)
        top_bright_sat_med = float(np.median((b_mx - b_mn) / b_mx))
        t_w = top_slice.shape[1]
        thirds_bright = [
            float(np.mean(top_slice[:, i * (t_w // 3) : (i + 1) * (t_w // 3)] > 165.0))
            for i in range(3)
        ]
        spans_full_width = all(tb >= 0.08 for tb in thirds_bright)
    else:
        top_bright_smooth_ratio = 0.0
        top_bright_sat_med = 1.0
        spans_full_width = False

    top_minus_mid = top_nonhud_p75 - mid_median
    has_top_washout_band = bool(
        top_gt170_ratio >= 0.14
        and top_minus_mid >= 115.0
        and top_bright_smooth_ratio >= 0.65
        and top_bright_sat_med <= 0.29
        and spans_full_width
    )

    return {
        "smooth_hot_ratio": round(smooth_hot_ratio, 4),
        "core_hot_ratio": round(core_hot_ratio, 4),
        "squint_peak_luma": round(squint_peak_luma, 2),
        "squint_hot_ratio": round(squint_hot_ratio, 4),
        "hot_interior_edge_density": round(hot_edge_density, 4),
        "has_cheap_radial_glow_washout": has_cheap_radial_glow,
        "top_nonhud_p75": round(top_nonhud_p75, 2),
        "mid_median_luma": round(mid_median, 2),
        "top_minus_mid_luma": round(top_minus_mid, 2),
        "top_gt170_ratio": round(top_gt170_ratio, 4),
        "top_bright_smooth_ratio": round(top_bright_smooth_ratio, 4),
        "top_bright_sat_med": round(top_bright_sat_med, 4),
        "has_top_washout_band": has_top_washout_band,
    }


def _detect_screenshot_monochrome_foreground(screenshot_path: Path) -> Dict[str, Any]:
    """
    Detect collapsed monochrome foreground palette (BOTH washed-out beige mud AND saturated
    all-purple/all-cyan AI monochrome slop!) while using local 32x32 OKLCH saliency patches so
    small-area (<5% screen) high-contrast protagonists in warm scenes are NOT falsely flagged.
    """
    with Image.open(screenshot_path) as _im:
        im = _im.convert("RGB").resize((640, 360), Image.Resampling.BILINEAR)
    arr = np.array(im).astype(np.float32)
    h, w, _ = arr.shape
    play = arr[int(h * 0.14) : int(h * 0.86), :, :]
    luma = _luma_array(play)
    hue, sat, mx = _hsv_arrays(play)
    delta = mx - np.minimum(np.minimum(play[:, :, 0], play[:, :, 1]), play[:, :, 2])

    fg_chroma_mask = (luma > 80.0) & (delta > 15.0)
    fg_px = int(np.sum(fg_chroma_mask))
    if fg_px < 120:
        return {
            "fg_bright_chromatic_px": fg_px,
            "dominant_30deg_hue_share": 0.0,
            "warm_beige_mud_share": 0.0,
            "distinct_hue_bins_ge5pct": 0,
            "fg_sat_p95": 0.0,
            "salient_focal_patch_delta_e": 0.0,
            "monochrome_mud_detected": False,
        }

    hues = hue[fg_chroma_mask]
    hist, _ = np.histogram(hues, bins=12, range=(0.0, 360.0))
    frac = hist.astype(np.float32) / float(max(1, fg_px))
    dominant_bin_idx = int(np.argmax(frac))
    dominant_bin_share = float(frac[dominant_bin_idx])
    warm_beige_share = float(np.mean((hues >= 18.0) & (hues <= 68.0)))
    distinct_bins = int(np.sum(frac >= 0.05))
    sat_p95 = float(np.percentile(sat[luma > 80.0], 95))

    lab = rgb_to_oklab(play)
    lch = oklab_to_oklch(lab)
    ph, pw = play.shape[:2]
    dom_lab_med = np.median(lab[fg_chroma_mask], axis=0)
    dom_h_ok = float(oklab_to_oklch(dom_lab_med[None, :])[0, 2])
    has_small_focal_pop = False
    best_focal_de = 0.0

    for y0 in range(0, ph - 24, 24):
        for x0 in range(0, pw - 24, 24):
            patch_lab = lab[y0 : y0 + 24, x0 : x0 + 24]
            patch_lch = lch[y0 : y0 + 24, x0 : x0 + 24]
            distinct_c = (patch_lch[:, :, 1] >= 0.11) & (patch_lch[:, :, 0] >= 0.35)
            if int(np.sum(distinct_c)) >= 45:
                p_med = np.median(patch_lab[distinct_c], axis=0)
                p_lch = oklab_to_oklch(p_med[None, :])[0]
                de = oklab_delta_e(p_med, dom_lab_med)
                dh = hue_diff_deg(float(p_lch[2]), dom_h_ok)
                if de > best_focal_de:
                    best_focal_de = de
                if de >= 0.24 and dh >= 42.0 and float(p_lch[1]) >= 0.11:
                    has_small_focal_pop = True
                    break
            ivory_mask = (patch_lch[:, :, 0] >= 0.88) & (patch_lch[:, :, 1] <= 0.05)
            if 45 <= int(np.sum(ivory_mask)) <= 420 and float(dom_lab_med[0]) <= 0.52:
                de = abs(0.92 - float(dom_lab_med[0]))
                if de > best_focal_de:
                    best_focal_de = de
                has_small_focal_pop = True
                break
        if has_small_focal_pop:
            break

    monochrome_mud = bool(
        (dominant_bin_share >= 0.78 or warm_beige_share >= 0.85)
        and distinct_bins <= 2
        and not has_small_focal_pop
    )

    return {
        "fg_bright_chromatic_px": fg_px,
        "dominant_30deg_hue_share": round(dominant_bin_share, 4),
        "warm_beige_mud_share": round(warm_beige_share, 4),
        "distinct_hue_bins_ge5pct": distinct_bins,
        "fg_sat_p95": round(sat_p95, 4),
        "salient_focal_patch_delta_e": round(best_focal_de, 4),
        "has_small_focal_pop": has_small_focal_pop,
        "monochrome_mud_detected": monochrome_mud,
    }


def _detect_screenshot_saas_pill_chrome(screenshot_path: Path) -> Dict[str, Any]:
    """
    Offline screenshot-level SaaS web pill chrome fallback detector.
    Requires BOTH rounded-corner width recess (`>= 4px`) AND absence of high-chroma
    metallic/gold filigree border ornament (`< 0.045`).
    """
    with Image.open(screenshot_path) as _im:
        arr = np.array(_im.convert("RGB")).astype(np.float32)
    h, w, _ = arr.shape
    luma = _luma_array(arr)
    is_title_shot = any(k in screenshot_path.name.lower() for k in ("01_title", "01_entry", "01_ready"))

    top_h = max(12, int(h * 0.085))
    top_rgb = arr[:top_h, :, :]
    top_luma = luma[:top_h, :]
    top_chroma = top_rgb.max(axis=2) - top_rgb.min(axis=2)
    gx = np.abs(np.diff(top_luma, axis=1, prepend=top_luma[:, :1]))
    gy = np.abs(np.diff(top_luma, axis=0, prepend=top_luma[:1, :]))
    grad = np.hypot(gx, gy)
    dark_uniform = (top_luma > 10.0) & (top_luma < 50.0) & (top_chroma < 18.0) & (grad < 2.4)
    col_frac = np.mean(dark_uniform, axis=0)
    in_span = col_frac > 0.34
    raw_spans: List[Tuple[int, int]] = []
    start: Optional[int] = None
    min_span_w = max(40, int(w * 0.045))
    for x, val in enumerate(in_span):
        if val and start is None:
            start = x
        elif not val and start is not None:
            if x - start >= min_span_w:
                raw_spans.append((start, x))
            start = None
    if start is not None and w - start >= min_span_w:
        raw_spans.append((start, w))

    rounded_pill_spans: List[Tuple[int, int]] = []
    for s, e in raw_spans:
        patch = dark_uniform[:, s:e]
        row_cov = np.mean(patch, axis=1)
        ys = np.where(row_cov > 0.5)[0]
        if len(ys) < 8:
            continue
        y0, y1 = int(ys[0]), int(ys[-1])
        mid_y = (y0 + y1) // 2
        pad_x0, pad_x1 = max(0, s - 12), min(w, e + 12)

        def _row_w(yy: int) -> int:
            xs = np.where(top_luma[yy, pad_x0:pad_x1] < 55.0)[0]
            return int(xs[-1] - xs[0] + 1) if len(xs) >= 2 else 0

        w_top = _row_w(y0)
        w_mid = _row_w(mid_y)
        w_bot = _row_w(y1)
        recess = max(w_mid - w_top, w_mid - w_bot)

        border_band = top_chroma[max(0, y0 - 2) : min(top_h, y1 + 3), max(0, s - 2) : min(w, e + 3)]
        ornament_ratio = float(np.mean(border_band > 35.0)) if border_band.size > 0 else 0.0

        if recess >= 4 and ornament_ratio < 0.045:
            rounded_pill_spans.append((s, e))

    total_span_ratio = sum(e - s for s, e in rounded_pill_spans) / float(max(1, w))
    has_top_saas_hud_pills = bool(len(rounded_pill_spans) >= 2 and total_span_ratio < 0.72)

    title_smooth_pill_ratio = 0.0
    has_title_saas_pill = False
    if is_title_shot:
        mid_rgb = arr[int(h * 0.44) : int(h * 0.67), int(w * 0.30) : int(w * 0.70), :]
        mid_luma = luma[int(h * 0.44) : int(h * 0.67), int(w * 0.30) : int(w * 0.70)]
        mid_chroma = mid_rgb.max(axis=2) - mid_rgb.min(axis=2)
        mgx = np.abs(np.diff(mid_luma, axis=1, prepend=mid_luma[:, :1]))
        mgy = np.abs(np.diff(mid_luma, axis=0, prepend=mid_luma[:1, :]))
        smooth_pill_px = (
            (mgx < 1.2)
            & (mgy < 2.0)
            & (((mid_luma > 140.0) & (mid_chroma > 40.0)) | ((mid_luma > 10.0) & (mid_luma < 42.0) & (mid_chroma < 15.0)))
        )
        title_smooth_pill_ratio = float(np.mean(smooth_pill_px))
        has_title_saas_pill = bool(title_smooth_pill_ratio >= 0.11)

    return {
        "top_dark_raw_span_count": len(raw_spans),
        "top_dark_pill_span_count": len(rounded_pill_spans),
        "top_dark_pill_coverage": round(total_span_ratio, 4),
        "has_top_saas_hud_pills": has_top_saas_hud_pills,
        "title_smooth_pill_ratio": round(title_smooth_pill_ratio, 4),
        "has_title_saas_pill": has_title_saas_pill,
    }


def detect_unframed_canvas_hp_bars(screenshot_path: Path) -> Dict[str, Any]:
    """
    `P1-10`: Detect raw unframed Canvas2D `ctx.fillRect` Boss/Enemy HP bars inside the gameplay
    plane (`y: 14%..84%`): horizontal chromatic solid rectangles `width >= 50px`, `height in [3..14]px`,
    near-zero internal RGB variance, without surrounding dark metallic/ornate bezel.
    """
    with Image.open(screenshot_path) as _im:
        arr = np.array(_im.convert("RGB")).astype(np.float32)
    h, w, _ = arr.shape
    y_start, y_end = int(h * 0.14), int(h * 0.84)
    play = arr[y_start:y_end, :, :]
    dx = np.max(np.abs(np.diff(play, axis=1, prepend=play[:, :1, :])), axis=2)
    max_c = np.max(play, axis=2)
    chroma = max_c - np.min(play, axis=2)
    sat = chroma / np.maximum(1.0, max_c)
    luma = _luma_array(play)
    flat_row_px = (dx < 2.0) & (chroma > 62.0) & (sat > 0.44) & (luma > 75.0)

    active_bars: List[Dict[str, Any]] = []
    finished_bars: List[Dict[str, Any]] = []

    for r in range(flat_row_px.shape[0]):
        row = flat_row_px[r]
        cur_spans: List[Tuple[int, int, np.ndarray]] = []
        if int(np.sum(row)) >= 50:
            diff = np.diff(np.concatenate(([0], row.astype(np.int8), [0])))
            starts = np.where(diff == 1)[0]
            ends = np.where(diff == -1)[0]
            for s, e in zip(starts, ends):
                if e - s >= 50:
                    seg = play[r, s:e]
                    if float(np.max(np.std(seg, axis=0))) < 2.5:
                        cur_spans.append((int(s), int(e), np.mean(seg, axis=0)))

        matched_active = set()
        for s, e, col in cur_spans:
            merged = False
            for idx, b in enumerate(active_bars):
                if abs(b["x0"] - s) <= 3 and abs(b["x1"] - e) <= 3 and float(np.linalg.norm(b["col"] - col)) < 6.0:
                    b["y1"] = r + y_start
                    b["h"] = b["y1"] - b["y0"] + 1
                    matched_active.add(idx)
                    merged = True
                    break
            if not merged:
                active_bars.append({
                    "x0": s, "x1": e, "w": e - s,
                    "y0": r + y_start, "y1": r + y_start, "h": 1, "col": col,
                })
                matched_active.add(len(active_bars) - 1)

        next_active = []
        for idx, b in enumerate(active_bars):
            if idx in matched_active:
                next_active.append(b)
            else:
                finished_bars.append(b)
        active_bars = next_active

    finished_bars.extend(active_bars)
    offending: List[Dict[str, Any]] = []
    for b in finished_bars:
        if 3 <= b["h"] <= 14 and b["w"] >= 50:
            ry0 = max(0, b["y0"] - 2)
            ry1 = min(h - 1, b["y1"] + 2)
            above = arr[ry0, b["x0"] : b["x1"]]
            below = arr[ry1, b["x0"] : b["x1"]]
            diff_ab = float(np.mean(np.linalg.norm(above - b["col"][None, :], axis=1)))
            diff_bl = float(np.mean(np.linalg.norm(below - b["col"][None, :], axis=1)))
            if diff_ab > 35.0 and diff_bl > 35.0:
                offending.append({
                    "bbox_px": [b["x0"], b["y0"], b["x1"], b["y1"]],
                    "width": b["w"],
                    "height": b["h"],
                    "rgb": [int(round(x)) for x in b["col"]],
                })

    return {
        "unframed_canvas_hp_bar_count": len(offending),
        "bars": offending[:6],
        "has_unframed_canvas_hp_bar": len(offending) > 0,
    }


def detect_ground_wallpaper_repetition(screenshot_path: Path) -> Dict[str, Any]:
    """
    `P1-10`: Detect 1D/2D mechanical wallpaper tile repetition along the bottom ground band
    (`y: 74%..96%`, horizontal lag in `[32..160]px`). Flags normalized autocorrelation `> 0.92`.
    """
    with Image.open(screenshot_path) as _im:
        arr = np.array(_im.convert("RGB")).astype(np.float32)
    luma = _luma_array(arr)
    h, w = luma.shape
    x0, x1 = int(w * 0.08), int(w * 0.92)
    best_corr = 0.0
    best_lag = 0
    best_y = 0

    for y0 in range(int(h * 0.74), max(int(h * 0.74) + 1, int(h * 0.94)), 16):
        band = luma[y0 : min(h, y0 + 36), x0:x1]
        if band.shape[0] < 12 or band.shape[1] < 128 or float(np.std(band)) < 10.0:
            continue
        max_lag = min(160, band.shape[1] // 2)
        for lag in range(32, max_lag + 1, 2):
            a1 = band[:, :-lag]
            a2 = band[:, lag:]
            a1z = a1 - np.mean(a1)
            a2z = a2 - np.mean(a2)
            denom = float(np.sqrt(np.sum(a1z * a1z) * np.sum(a2z * a2z))) + 1e-8
            c = float(np.sum(a1z * a2z)) / denom
            if c > best_corr:
                best_corr, best_lag, best_y = c, lag, y0

    return {
        "ground_max_autocorr": round(best_corr, 4),
        "ground_repeat_lag_px": best_lag,
        "ground_band_y": best_y,
        "has_wallpaper_tile_repeat": bool(best_corr > 0.92),
    }


def detect_foot_contact_ao_defects(screenshot_path: Path) -> Dict[str, Any]:
    """
    `P1-10`: Detect bright anti-pattern white underfoot discs ("floating cutout with white oval
    instead of dark Contact AO shadow") along the ground contact horizon (`y: 68%..88%`).
    """
    with Image.open(screenshot_path) as _im:
        im = _im.convert("RGB").resize((640, 360), Image.Resampling.BILINEAR)
    arr = np.array(im).astype(np.float32)
    luma = _luma_array(arr)
    chroma = np.max(arr, axis=2) - np.min(arr, axis=2)
    h, w = luma.shape
    y0, y1 = int(h * 0.68), int(h * 0.88)
    band_l = luma[y0:y1, :]
    band_c = chroma[y0:y1, :]
    bright_white = (band_l > 215.0) & (band_c < 22.0)
    inverted_discs = 0
    for yy in range(4, band_l.shape[0] - 4, 2):
        row = bright_white[yy]
        if int(np.sum(row)) < 10:
            continue
        diff = np.diff(np.concatenate(([0], row.astype(np.int8), [0])))
        starts = np.where(diff == 1)[0]
        ends = np.where(diff == -1)[0]
        for s, e in zip(starts, ends):
            if 10 <= (e - s) <= 42:
                flank_l = float(np.median(band_l[yy : yy + 4, max(0, s - 12) : max(1, s)])) if s > 4 else 120.0
                flank_r = float(np.median(band_l[yy : yy + 4, min(w - 1, e) : min(w, e + 12)])) if e < w - 4 else 120.0
                if flank_l < 115.0 and flank_r < 115.0:
                    inverted_discs += 1
    return {
        "inverted_white_foot_disc_hits": inverted_discs,
        "has_inverted_foot_ao_disc": bool(inverted_discs >= 2),
    }


def _collect_cv_taste_issues(
    gcfg: Dict[str, Any],
    lighting_metrics: Dict[str, Dict[str, Any]],
    palette_shot_metrics: Dict[str, Dict[str, Any]],
    canvas_bar_metrics: Dict[str, Dict[str, Any]],
    wallpaper_metrics: Dict[str, Dict[str, Any]],
    foot_ao_metrics: Dict[str, Dict[str, Any]],
    baked_palette_audit: Dict[str, Any],
    pill_shot_metrics: Dict[str, Dict[str, Any]],
    ui_chrome_audit: Optional[Dict[str, Any]],
    source_ui_audit: Dict[str, Any],
) -> List[str]:
    """Aggregate ART-V42-02 CV taste defect messages from screenshot and source forensics."""
    cv_taste_issues: List[str] = []
    for name, lm in lighting_metrics.items():
        if gcfg.get("forbid_cheap_radial_glow_washout", True) and lm["has_cheap_radial_glow_washout"]:
            cv_taste_issues.append(
                f"ANTI_CHEAP_RADIAL_GLOW_WASHOUT({name}): squint_peak_luma={lm['squint_peak_luma']}, "
                f"smooth_hot_ratio={lm['smooth_hot_ratio']:.4f}, interior_edges={lm['hot_interior_edge_density']:.4f}; "
                f"replace giant radialGradient orb with AgX tonemap + normal-mapped rim light."
            )
        if gcfg.get("forbid_top_washout_band", True) and lm["has_top_washout_band"]:
            cv_taste_issues.append(
                f"TOP_WASHOUT_HAZE_BAND({name}): top_nonhud_p75={lm['top_nonhud_p75']} vs mid={lm['mid_median_luma']} "
                f"(sat_med={lm['top_bright_sat_med']:.3f}, top_gt170={lm['top_gt170_ratio']:.2%}); remove bleached top haze strip."
            )
    for name, pm in palette_shot_metrics.items():
        if pm["monochrome_mud_detected"]:
            cv_taste_issues.append(
                f"MONOCHROME_FOREGROUND_MUD({name}): dominant_30deg_hue={pm['dominant_30deg_hue_share']:.1%}, "
                f"sat_p95={pm['fg_sat_p95']:.2f}, focal_de={pm['salient_focal_patch_delta_e']:.3f}; "
                f"separate hero focal accent (value or hue) from enemies and terrain."
            )
    for name, bm in canvas_bar_metrics.items():
        if bm["has_unframed_canvas_hp_bar"]:
            cv_taste_issues.append(
                f"UNFRAMED_CANVAS_HP_BAR({name}): detected {bm['unframed_canvas_hp_bar_count']} raw solid-color Canvas fillRect HP bar(s) "
                f"{bm['bars'][:2]}; replace with framed ornamental Boss/enemy health gauge."
            )
    for name, wm in wallpaper_metrics.items():
        if wm["has_wallpaper_tile_repeat"]:
            cv_taste_issues.append(
                f"WALLPAPER_TILE_REPEAT({name}): ground band normalized autocorrelation={wm['ground_max_autocorr']:.4f} (> 0.92 at lag={wm['ground_repeat_lag_px']}px); "
                f"break periodicity with >= 3 tile variants, 9-slice endcaps & foreground decals."
            )
    for name, fm in foot_ao_metrics.items():
        if fm["has_inverted_foot_ao_disc"]:
            cv_taste_issues.append(
                f"INVERTED_WHITE_FOOT_AO_DISC({name}): detected bright white oval underfoot ({fm['inverted_white_foot_disc_hits']} hits); "
                f"replace with dark grounded Contact AO shadow."
            )
    cv_taste_issues.extend(baked_palette_audit.get("issues", []))

    if ui_chrome_audit is None and gcfg.get("forbid_css_pill_chrome", True):
        for name, uim in pill_shot_metrics.items():
            if uim["has_top_saas_hud_pills"]:
                cv_taste_issues.append(
                    f"ANTI_WEB_PILL_CHROME_HUD({name}): detected {uim['top_dark_pill_span_count']} flat rounded SaaS pill HUD cards; "
                    f"replace with diegetic engraved/metallic game HUD frames."
                )
            if uim["has_title_saas_pill"]:
                cv_taste_issues.append(
                    f"ANTI_WEB_PILL_CHROME_TITLE({name}): detected smooth SaaS pill button/bar (ratio={uim['title_smooth_pill_ratio']:.3f}); "
                    f"use ornate diegetic crest button & game display typography."
                )
    if ui_chrome_audit and ui_chrome_audit.get("issues"):
        cv_taste_issues.extend([f"DOM_UI_CHROME:{x}" for x in ui_chrome_audit["issues"]])
    cv_taste_issues.extend(source_ui_audit.get("issues", []))
    return cv_taste_issues
