#!/usr/bin/env python3
"""
LUDUS-HARNESS v4.2 — Bruce Block Visual Layer Separation, Anti-Washout Lighting & Hodent/Anthropy Pacing Verifier
(`verifiers/visual_cognitive_pacing_verifier.py`)

Upgrades in v4.2:
1. `VIS-V4-01` [Bruce Block Digital Squint, Active-Zone Foreground Separation & Anti-Washout Lighting]:
   - Applies Gaussian blur (`radius=9`, Bruce Block Ch. 3 "Digital Squint") to live gameplay
     screenshots and raw background artworks (`raw_art/bg_*.png`).
   - Measures active gameplay zone contrast (`p95 - p15`), figure-ground pop (`p92`), AND now also
     integrates v4.2 `anti_cheap_radial_glow_washout`, `top_washout_band`, and monochrome foreground
     palette separation diagnostics with concrete remediation directives.

2. `PACING-V4-01` [Hodent Zero-Popup Onboarding-by-Doing & Anthropy/Sylvester Sawtooth Pacing Gate]:
   - Checks screen-1 entry word count from black-box DOM probe (`<= 180` effective words — blocks
     "Sargent Tutorial" text walls).
   - Extracts temporal density curve across `[0.0 .. 1.0]` progress from `SPACE_TIME_LOCK.json`,
     beatmap note timestamps, or wave spawn schedules.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, Dict, List, Optional

import numpy as np
from PIL import Image, ImageFilter

from art_taste_and_bible_verifier import (
    _detect_screenshot_monochrome_foreground,
    detect_cheap_radial_glow_and_top_washout,
)
from oklch_palette_engine import (
    analyze_cross_room_movie_barcode,
    analyze_notan_three_value_structure,
    audit_block_intensity_and_eye_trace,
)


def _luma_array(im: Image.Image) -> np.ndarray:
    arr = np.array(im.convert("RGB")).astype(np.float32)
    return 0.2126 * arr[:, :, 0] + 0.7152 * arr[:, :, 1] + 0.0722 * arr[:, :, 2]


def audit_block_visual_separation(
    screenshots: List[Path],
    project_root: Optional[Path] = None,
) -> Dict[str, Any]:
    """
    `VIS-V4-01`: Bruce Block Digital Squint & Foreground-Background Value Separation Operator.
    """
    if not screenshots:
        return {
            "visual_separation_ok": False,
            "reason": "no_screenshots_provided_for_block_squint_audit",
            "active_zone_metrics": {},
            "issues": ["no_screenshots_provided_for_block_squint_audit"],
        }

    # Measure raw background center glare if `raw_art/bg*.png` exists
    raw_bg_glare_ratios: Dict[str, float] = {}
    if project_root and (project_root / "raw_art").is_dir():
        for bg_p in sorted((project_root / "raw_art").glob("bg*.*")):
            if bg_p.suffix.lower() not in {".png", ".jpg", ".jpeg", ".webp"}:
                continue
            im = Image.open(bg_p).convert("RGB").resize((480, 270), Image.Resampling.BILINEAR)
            squint = im.filter(ImageFilter.GaussianBlur(radius=8))
            luma = _luma_array(squint)
            h, w = luma.shape
            center_crop = luma[int(h * 0.20) : int(h * 0.82), int(w * 0.28) : int(w * 0.72)]
            raw_bg_glare_ratios[bg_p.name] = round(float(np.mean(center_crop > 195.0)), 4)

    max_raw_center_glare = max(raw_bg_glare_ratios.values()) if raw_bg_glare_ratios else 0.0

    # Pick gameplay screenshots (prefer mid/stage/track/battle shots over title/results)
    gameplay_shots = [
        p
        for p in screenshots
        if p.is_file()
        and not any(k in p.name.lower() for k in ("01_title", "01_entry", "01_ready", "results", "mobile"))
    ]
    if not gameplay_shots:
        gameplay_shots = [p for p in screenshots if p.is_file()]

    shot_metrics: Dict[str, Dict[str, float]] = {}
    issues: List[str] = []

    for sp in gameplay_shots:
        im = Image.open(sp).convert("RGB").resize((640, 360), Image.Resampling.BILINEAR)
        raw_luma = _luma_array(im)
        squint_luma = _luma_array(im.filter(ImageFilter.GaussianBlur(radius=9)))

        h, w = raw_luma.shape
        y0, y1 = int(h * 0.18), int(h * 0.86)
        x0, x1 = int(w * 0.26), int(w * 0.74)

        act_raw = raw_luma[y0:y1, x0:x1]
        act_squint = squint_luma[y0:y1, x0:x1]

        # Local figure-ground pop = high-frequency sharp foreground delta over squinted local backdrop
        figure_ground_pop = float(np.percentile(np.abs(act_raw - act_squint), 92))
        active_contrast_p95_p15 = float(np.percentile(act_raw, 95) - np.percentile(act_raw, 15))
        squint_glare_ratio = float(np.mean(act_squint > 195.0))
        one_third_value_affinity_violated = active_contrast_p95_p15 < 58.0

        shot_metrics[sp.name] = {
            "active_contrast_p95_p15": round(active_contrast_p95_p15, 2),
            "figure_ground_pop_p92": round(figure_ground_pop, 2),
            "squinted_high_key_glare_ratio": round(squint_glare_ratio, 4),
        }

        washout = detect_cheap_radial_glow_and_top_washout(sp)
        palette_fg = _detect_screenshot_monochrome_foreground(sp)
        notan = analyze_notan_three_value_structure(sp)
        shot_metrics[sp.name].update({
            "squint_glow_peak_luma": washout["squint_peak_luma"],
            "smooth_hot_glow_ratio": washout["smooth_hot_ratio"],
            "has_cheap_radial_glow_washout": washout["has_cheap_radial_glow_washout"],
            "top_washout_gt170_ratio": washout["top_gt170_ratio"],
            "has_top_washout_band": washout["has_top_washout_band"],
            "fg_dominant_30deg_hue_share": palette_fg["dominant_30deg_hue_share"],
            "monochrome_mud_detected": palette_fg["monochrome_mud_detected"],
            "notan_dark_ratio": notan["notan_dark_ratio"],
            "notan_mid_ratio": notan["notan_mid_ratio"],
            "notan_light_ratio": notan["notan_light_ratio"],
            "notan_value_span_okL": notan["notan_value_span_okL"],
        })

        if one_third_value_affinity_violated:
            issues.append(
                f"{sp.name}: muddy_active_zone_contrast={active_contrast_p95_p15:.1f} (< 58.0 Block value separation minimum; deepen backdrop shadow values)"
            )
        if figure_ground_pop < 9.5:
            issues.append(
                f"{sp.name}: weak_foreground_silhouette_pop={figure_ground_pop:.2f} (< 9.5; add dark rim-edge separation and contact AO shadow)"
            )
        if squint_glare_ratio > 0.28:
            issues.append(
                f"{sp.name}: un_dimmed_background_glare_in_active_zone={squint_glare_ratio:.2%} (> 28%; apply recessed arena scrim)"
            )
        if washout["has_cheap_radial_glow_washout"]:
            issues.append(
                f"{sp.name}: cheap_radial_glow_silhouette_washout (squint_peak={washout['squint_peak_luma']:.1f}, "
                f"smooth_hot={washout['smooth_hot_ratio']:.4f}; remove oversized radialGradient yellow/white orb over gameplay plane and use subtle rim light + directional beams)"
            )
        if washout["has_top_washout_band"]:
            issues.append(
                f"{sp.name}: top_viewport_white_haze_band (top_gt170={washout['top_gt170_ratio']:.1%}, "
                f"top_minus_mid={washout['top_minus_mid_luma']:.1f}; eliminate flat top white-fog gradient so architecture frames the top cleanly)"
            )
        if palette_fg["monochrome_mud_detected"]:
            issues.append(
                f"{sp.name}: hero_enemy_terrain_palette_collapse (dominant_30deg_hue={palette_fg['dominant_30deg_hue_share']:.1%}, "
                f"sat_p95={palette_fg['fg_sat_p95']:.2f}; assign a high-contrast focal accent hue to protagonist and distinct threat color to enemies)"
            )

    movie_barcode = analyze_cross_room_movie_barcode(gameplay_shots)
    block_intensity_and_eye_trace = audit_block_intensity_and_eye_trace(gameplay_shots)
    return {
        "visual_separation_ok": len(issues) == 0,
        "raw_background_center_glare": raw_bg_glare_ratios,
        "max_raw_background_center_glare": max_raw_center_glare,
        "gameplay_shot_metrics": shot_metrics,
        "movie_barcode_color_script": movie_barcode,
        "block_intensity_and_eye_trace": block_intensity_and_eye_trace,
        "issues": issues,
    }


def _extract_event_timestamps_from_project(project_root: Optional[Path], source_files: List[Path]) -> List[float]:
    """Extract normalized or ms event timestamps from SPACE_TIME_LOCK.json, beatmaps, or wave definitions."""
    if project_root:
        lock_p = project_root / "SPACE_TIME_LOCK.json"
        if lock_p.is_file():
            try:
                d = json.loads(lock_p.read_text(encoding="utf-8"))
                for tr in d.get("tracks", []):
                    notes = tr.get("beatmap_note_times_ms") or tr.get("onset_grid_ms") or []
                    if len(notes) >= 24:
                        return [float(x) for x in notes]
                waves = d.get("wave_density_curve") or []
                if len(waves) >= 6:
                    # Synthetic timestamps proportional to bin density
                    ts: List[float] = []
                    for idx, count in enumerate(waves):
                        for k in range(max(0, int(round(float(count))))):
                            ts.append(idx * 1000.0 + k * 10.0)
                    if len(ts) >= 12:
                        return ts
            except Exception:
                pass

    # Fallback: extract `hitTimeMs` / `timeMs` / `spawnTime` arrays from project JS files
    candidates = list(source_files)
    if project_root and project_root.is_dir():
        candidates.extend(sorted(project_root.glob("tracks/**/*.js")))
    for p in candidates:
        if not p.is_file() or p.name.endswith("_assets.js"):
            continue
        txt = p.read_text(encoding="utf-8", errors="ignore")
        hits = [float(m) for m in re.findall(r"\bhitTimeMs\s*:\s*(\d+(?:\.\d+)?)", txt)]
        if len(hits) >= 30:
            # Take the first chart segment (monotonic prefix)
            mono: List[float] = []
            prev = -1.0
            for h in hits:
                if h >= prev:
                    mono.append(h)
                    prev = h
                elif len(mono) >= 30:
                    break
            if len(mono) >= 30:
                return mono

        # Procedural chart / wave section intensity fallback (e.g. `startBar: 0, endBar: 4, intensity: 0.35`)
        sec_matches = re.findall(
            r"startBar\s*:\s*(\d+)[\s\S]{0,60}?endBar\s*:\s*(\d+)[\s\S]{0,80}?intensity\s*:\s*(0\.\d+|1(?:\.0+)?)",
            txt,
        )
        if len(sec_matches) >= 5:
            ts_sec: List[float] = []
            prev_sb = -1
            for sb_s, eb_s, inten_s in sec_matches:
                sb, eb, inten = int(sb_s), int(eb_s), float(inten_s)
                if sb < prev_sb and len(ts_sec) >= 24:
                    break
                prev_sb = sb
                bars = max(1, eb - sb)
                events = max(1, int(round(bars * inten * 6.0)))
                for k in range(events):
                    ts_sec.append((sb + (k / float(events)) * bars) * 1000.0)
            if len(ts_sec) >= 24:
                return ts_sec
    return []


def audit_onboarding_and_sawtooth_pacing(
    project_root: Optional[Path],
    source_files: List[Path],
    blackbox_report: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """
    `PACING-V4-01`: Hodent Zero-Sargent-Tutorial Onboarding & Anthropy/Sylvester Sawtooth Pacing Gate.
    """
    issues: List[str] = []
    warnings: List[str] = []

    # 1. Entry Screen "Sargent Tutorial" Wall-of-Text Check (Hodent Gamer's Brain Ch. 11)
    entry_words = 0
    if blackbox_report and isinstance(blackbox_report.get("viewports"), dict):
        desk = blackbox_report["viewports"].get("desktop") or {}
        entry_words = int(desk.get("visibleEffectiveWords") or 0)
        if entry_words > 180:
            issues.append(
                f"sargent_tutorial_wall_of_text_on_entry ({entry_words} effective words > 180; teach by doing instead of prose walls)"
            )

    # 2. Temporal Sawtooth Density & Gentle Intro Onboarding Check
    timestamps = _extract_event_timestamps_from_project(project_root, source_files)
    density_bins: List[int] = []
    intro_to_peak_ratio: Optional[float] = None
    peak_to_trough_ratio: Optional[float] = None
    slope_sign_flips = 0

    if len(timestamps) >= 24:
        t_min, t_max = min(timestamps), max(timestamps)
        span = max(1.0, t_max - t_min)
        num_bins = 8
        bins = [0] * num_bins
        for t in timestamps:
            b = min(num_bins - 1, max(0, int(((t - t_min) / span) * num_bins)))
            bins[b] += 1
        density_bins = bins
        peak = max(bins)
        non_zero_trough = min([b for b in bins[1:] if b > 0] or [1])
        intro_to_peak_ratio = round(bins[0] / float(max(1, peak)), 3)
        peak_to_trough_ratio = round(peak / float(max(1, non_zero_trough)), 3)

        diffs = [bins[i + 1] - bins[i] for i in range(len(bins) - 1) if bins[i + 1] != bins[i]]
        for i in range(len(diffs) - 1):
            if (diffs[i] > 0 > diffs[i + 1]) or (diffs[i] < 0 < diffs[i + 1]):
                slope_sign_flips += 1

        if intro_to_peak_ratio > 0.92:
            issues.append(
                f"missing_gentle_onboarding_ramp (bin0/peak={intro_to_peak_ratio:.2f} > 0.92; first 12.5% starts at near-maximum density)"
            )
        if peak_to_trough_ratio < 1.20 or slope_sign_flips < 1:
            issues.append(
                f"flat_monotonous_pacing_curve (bins={bins}, peak_to_trough={peak_to_trough_ratio}, sign_flips={slope_sign_flips}; require sawtooth tension-release)"
            )

    fractal_interest_curve: Dict[str, Any] = {
        "evaluated": False,
        "opening_hook_ratio": None,
        "climax_in_second_half": None,
        "tail_collapse": False,
    }

    if len(density_bins) == 8:
        max_bin = max(1, max(density_bins))
        opening_hook_ratio = density_bins[0] / float(max_bin)
        second_half_peak = max(density_bins[4:])
        climax_in_second_half = bool(second_half_peak >= 0.85 * max(density_bins))
        tail_collapse = bool(density_bins[0] == max(density_bins) and second_half_peak < 0.60 * density_bins[0])
        fractal_interest_curve = {
            "evaluated": True,
            "opening_hook_ratio": round(opening_hook_ratio, 4),
            "climax_in_second_half": climax_in_second_half,
            "tail_collapse": tail_collapse,
        }
        if tail_collapse:
            warnings.append(
                f"SCHELL_ANTICLIMACTIC_TAIL_DECAY: Lens #68 fractal interest curve decays from opening peak "
                f"(bin0={density_bins[0]}, second_half_peak={second_half_peak} < 60% of bin0); escalate toward a late climax."
            )

    return {
        "pacing_ok": len(issues) == 0,
        "entry_screen_effective_words": entry_words,
        "sampled_event_count": len(timestamps),
        "density_8_bins": density_bins,
        "intro_to_peak_ratio": intro_to_peak_ratio,
        "peak_to_trough_ratio": peak_to_trough_ratio,
        "sawtooth_slope_sign_flips": slope_sign_flips,
        "fractal_interest_curve": fractal_interest_curve,
        "issues": issues,
        "warnings": warnings,
    }
