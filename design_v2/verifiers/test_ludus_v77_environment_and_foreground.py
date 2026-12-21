#!/usr/bin/env python3
"""
LUDUS-HARNESS v7.7 — Comprehensive Unit & Anti-Goodhart Test Suite for:
  1. `environment_interaction_gate.py` (`ENVIRONMENT-INTERACTION-01`):
     - `TOD-PHYSICAL-RESPONSE-01`
     - `WEATHER-SURFACE-PUDDLE-01`
     - `ACTOR-WETNESS-INTERACTION-01`
     - `STORM-LIGHTNING-RESPONSE-01`
     - Top-level orchestrator + CLI entrypoint + `METRIC-LEAK-01` zero-leak verification
  2. `foreground_craft_gate.py` v7.7 upgrades:
     - `NEAR-FIELD-MULTIEDGE-01` (`evaluate_near_field_multiedge_framing`)
     - `CONTACT-GROUNDING-01` (`evaluate_contact_grounding`)
     - `TINT-CHROMA-PRESERVATION-01` (`evaluate_tint_chroma_preservation`)
     - `MID-BAND-CLUTTER-CAP-01` (`evaluate_mid_band_clutter_cap` & optional `max_mid_edge_ratio_vs_ref`)
"""
from __future__ import annotations

import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

import numpy as np
from PIL import Image

VERIFIERS_DIR = Path(__file__).resolve().parent
if str(VERIFIERS_DIR) not in sys.path:
    sys.path.insert(0, str(VERIFIERS_DIR))

import environment_interaction_gate as eig  # noqa: E402
import foreground_craft_gate as fcg  # noqa: E402
from detail_density_gate import _gaussian_blur_f32  # noqa: E402
from lookdev_ablation_and_purity_gate import audit_metric_leak_in_source  # noqa: E402
from oklch_palette_engine import oklab_to_rgb, rgb_to_oklab  # noqa: E402


def _save_rgb(arr: np.ndarray, path: Path) -> Path:
    Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), mode="RGB").save(path)
    return path


def _make_environment_scene(
    *,
    mode: str = "day_clear",
    h: int = 240,
    w: int = 400,
    seed: int = 21,
) -> np.ndarray:
    """
    Build a 100% generic synthetic outdoor scene with sky (top 30%), architectural mid-band
    (30..70%), and stone/road ground (bottom 30%) supporting physically distinct lighting
    and surface-wetness modes:
      - `day_clear`: warm daylight sky, sunlit architecture, dry matte porous road
      - `night_dry`: deep cool indigo sky, darker walls with practical warm windows/lamps, dry road
      - `night_rain`: nocturnal rain scene with wet darkened porous ground + bright puddle speculars
      - `storm_flash`: thunderstorm HDR lightning flash illuminating sky & silhouettes (non-whiteout)
      - `storm_flash_rm`: reduced-motion clamped lightning flash
    """
    rng = np.random.default_rng(seed)
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    xn = xx / float(w)
    yn = yy / float(h)

    y_sky = int(h * 0.30)
    y_gnd = int(h * 0.70)

    # Deterministic base albedo texture for walls and porous road
    wall_noise = rng.normal(0.0, 12.0, size=(h, w)).astype(np.float32)
    brick_seam = ((np.sin(yy * 0.45) > 0.85) | (np.sin(xx * 0.25 + (yy // 12) * 1.1) > 0.90)).astype(np.float32)
    pave_var = 0.5 + 0.5 * np.sin(xx * 0.08 + np.cos(yy * 0.14) * 1.8) + 0.25 * np.sin(xx * 0.23 - yy * 0.19)
    puddle_mask = (
        (yy >= y_gnd + 8)
        & (
            (((xx - w * 0.28) / 52.0) ** 2 + ((yy - h * 0.84) / 15.0) ** 2 < 1.0)
            | (((xx - w * 0.70) / 64.0) ** 2 + ((yy - h * 0.88) / 17.0) ** 2 < 1.0)
        )
    )

    img = np.zeros((h, w, 3), dtype=np.float32)

    if mode == "day_clear":
        # Warm golden-azure daylight sky (high luminance, warm horizon glow)
        img[:y_sky, :, 0] = 178.0 + 48.0 * (yn[:y_sky, :] / 0.30) + 12.0 * np.sin(xn[:y_sky, :] * 4.0)
        img[:y_sky, :, 1] = 192.0 + 28.0 * (yn[:y_sky, :] / 0.30)
        img[:y_sky, :, 2] = 195.0 - 30.0 * (yn[:y_sky, :] / 0.30)

        # Mid-band sunlit buildings
        img[y_sky:y_gnd, :, 0] = 132.0 + wall_noise[y_sky:y_gnd] - 24.0 * brick_seam[y_sky:y_gnd]
        img[y_sky:y_gnd, :, 1] = 122.0 + wall_noise[y_sky:y_gnd] - 22.0 * brick_seam[y_sky:y_gnd]
        img[y_sky:y_gnd, :, 2] = 108.0 + wall_noise[y_sky:y_gnd] - 18.0 * brick_seam[y_sky:y_gnd]

        # Dry porous stone/asphalt road (midtone matte, low specular tail)
        img[y_gnd:, :, 0] = 112.0 + 18.0 * pave_var[y_gnd:] + wall_noise[y_gnd:] * 0.5
        img[y_gnd:, :, 1] = 106.0 + 16.0 * pave_var[y_gnd:] + wall_noise[y_gnd:] * 0.5
        img[y_gnd:, :, 2] = 98.0 + 14.0 * pave_var[y_gnd:] + wall_noise[y_gnd:] * 0.5
        return np.clip(img, 0, 255).astype(np.uint8)

    # Nocturnal base (`night_dry`, `night_rain`, `storm_flash`, `storm_flash_rm`)
    # Deep cool slate-indigo sky
    img[:y_sky, :, 0] = 16.0 + 10.0 * (yn[:y_sky, :] / 0.30)
    img[:y_sky, :, 1] = 24.0 + 14.0 * (yn[:y_sky, :] / 0.30)
    img[:y_sky, :, 2] = 52.0 + 24.0 * (yn[:y_sky, :] / 0.30)

    # Mid-band darkened walls + warm practical lit windows (non-uniform nocturnal bounce!)
    img[y_sky:y_gnd, :, 0] = 32.0 + wall_noise[y_sky:y_gnd] * 0.35 - 8.0 * brick_seam[y_sky:y_gnd]
    img[y_sky:y_gnd, :, 1] = 38.0 + wall_noise[y_sky:y_gnd] * 0.35 - 8.0 * brick_seam[y_sky:y_gnd]
    img[y_sky:y_gnd, :, 2] = 54.0 + wall_noise[y_sky:y_gnd] * 0.35 - 8.0 * brick_seam[y_sky:y_gnd]

    for wx in (60, 140, 240, 320):
        img[y_sky + 22 : y_sky + 48, wx : wx + 22, 0] = 232.0
        img[y_sky + 22 : y_sky + 48, wx : wx + 22, 1] = 178.0
        img[y_sky + 22 : y_sky + 48, wx : wx + 22, 2] = 88.0

    # Dry nocturnal ground base
    img[y_gnd:, :, 0] = 52.0 + 10.0 * pave_var[y_gnd:] + wall_noise[y_gnd:] * 0.3
    img[y_gnd:, :, 1] = 56.0 + 10.0 * pave_var[y_gnd:] + wall_noise[y_gnd:] * 0.3
    img[y_gnd:, :, 2] = 66.0 + 11.0 * pave_var[y_gnd:] + wall_noise[y_gnd:] * 0.3

    if mode in ("night_rain", "storm_flash", "storm_flash_rm"):
        # Porous wet darkening of surrounding road + bright puddle specular reflections!
        img[y_gnd:, :, 0] = 30.0 + 7.0 * pave_var[y_gnd:] + wall_noise[y_gnd:] * 0.25
        img[y_gnd:, :, 1] = 34.0 + 7.0 * pave_var[y_gnd:] + wall_noise[y_gnd:] * 0.25
        img[y_gnd:, :, 2] = 44.0 + 9.0 * pave_var[y_gnd:] + wall_noise[y_gnd:] * 0.25

        ripple = 0.60 + 0.40 * np.sin(yy * 0.85 + np.sin(xx * 0.14) * 2.0)
        img[:, :, 0] = np.where(puddle_mask, 168.0 * ripple, img[:, :, 0])
        img[:, :, 1] = np.where(puddle_mask, 148.0 * ripple, img[:, :, 1])
        img[:, :, 2] = np.where(puddle_mask, 126.0 * ripple, img[:, :, 2])

    if mode in ("storm_flash", "storm_flash_rm"):
        gain = 1.0 if mode == "storm_flash" else 0.42
        # Directional lightning bolt & sky cloud HDR illumination (preserves dark midground silhouettes)
        bolt = np.exp(-(((xx - w * 0.62) / 55.0) ** 2 + ((yy - h * 0.14) / 42.0) ** 2))
        sky_boost = (1.0 - np.clip(yn / 0.55, 0.0, 1.0)) * 95.0 * gain
        img[:, :, 0] += sky_boost * 0.85 + bolt * 135.0 * gain
        img[:, :, 1] += sky_boost * 0.92 + bolt * 145.0 * gain
        img[:, :, 2] += sky_boost * 1.15 + bolt * 165.0 * gain
        # Ground puddle flash reflection bounce
        img[:, :, 0] = np.where(puddle_mask, img[:, :, 0] + 45.0 * gain, img[:, :, 0])
        img[:, :, 1] = np.where(puddle_mask, img[:, :, 1] + 52.0 * gain, img[:, :, 1])
        img[:, :, 2] = np.where(puddle_mask, img[:, :, 2] + 68.0 * gain, img[:, :, 2])

    return np.clip(img, 0, 255).astype(np.uint8)


def _make_actor_crop(*, wet: bool = False, h: int = 96, w: int = 64) -> np.ndarray:
    """
    Build a generic synthetic actor crop with porous fabric torso/cloak + shoulder/head rim
    geometry. In wet mode, porous cloth darkens while wet-film shoulder/rim highlights rise.
    """
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    img = np.zeros((h, w, 3), dtype=np.float32)

    # Dark subtle neutral backdrop around tight actor silhouette (~70% actor fill)
    img[:, :, :] = np.array([28.0, 32.0, 40.0], dtype=np.float32)

    body = (xx >= 6) & (xx <= 57) & (yy >= 20) & (yy <= 92)
    head = ((xx - 32.0) ** 2 + (yy - 13.0) ** 2) <= 11.0 ** 2
    rim = (
        ((xx >= 6) & (xx <= 11) & (yy >= 20) & (yy <= 68))
        | ((xx >= 52) & (xx <= 57) & (yy >= 20) & (yy <= 60))
        | (((xx - 32.0) ** 2 + (yy - 13.0) ** 2 <= 11.0 ** 2) & (yy <= 10))
    )

    fold = 0.85 + 0.15 * np.sin(xx * 0.45 + yy * 0.18)
    if not wet:
        cloth = np.array([124.0, 96.0, 82.0], dtype=np.float32)
        head_c = np.array([152.0, 128.0, 114.0], dtype=np.float32)
        rim_c = np.array([164.0, 150.0, 140.0], dtype=np.float32)
    else:
        # Porous wet cloth darkens noticeably (~22% drop in midtones)
        cloth = np.array([84.0, 66.0, 60.0], dtype=np.float32)
        head_c = np.array([132.0, 112.0, 102.0], dtype=np.float32)
        # Wet-film specular rim catch rises sharply!
        rim_c = np.array([224.0, 232.0, 246.0], dtype=np.float32)

    for c in range(3):
        img[:, :, c] = np.where(body, cloth[c] * fold, img[:, :, c])
        img[:, :, c] = np.where(head, head_c[c] * fold, img[:, :, c])
        img[:, :, c] = np.where(rim, rim_c[c], img[:, :, c])

    return np.clip(img, 0, 255).astype(np.uint8)


def _make_detailed_scene_with_all_edges(h: int = 240, w: int = 400, seed: int = 41) -> np.ndarray:
    """Create a rich detailed scene where all 4 outer edge bands contain crisp high-frequency structure."""
    rng = np.random.default_rng(seed)
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    r = 45.0 + 55.0 * (0.5 + 0.5 * np.sin(xx * 0.24 + yy * 0.17))
    g = 55.0 + 50.0 * (0.5 + 0.5 * np.cos(xx * 0.19 - yy * 0.23))
    b = 70.0 + 55.0 * (0.5 + 0.5 * np.sin(xx * 0.31 - yy * 0.11))

    # Crisp high-contrast structural silhouettes across all 4 edges + interior
    for _ in range(90):
        px = int(rng.integers(0, w - 18))
        py = int(rng.integers(0, h - 14))
        pw = int(rng.integers(8, 34))
        ph = int(rng.integers(6, 26))
        col = rng.uniform(25, 235, size=3)
        r[py : py + ph, px : px + pw] = col[0]
        g[py : py + ph, px : px + pw] = col[1]
        b[py : py + ph, px : px + pw] = col[2]

    # Add explicit high-frequency beams/foliage textures along all 4 borders
    for x in range(0, w, 10):
        r[:34, x : x + 4] = 210.0 if (x // 10) % 2 == 0 else 28.0
        g[:34, x : x + 4] = 170.0 if (x // 10) % 2 == 0 else 36.0
        b[:34, x : x + 4] = 95.0 if (x // 10) % 2 == 0 else 58.0

        r[h - 40 :, x : x + 5] = 205.0 if (x // 10) % 2 == 0 else 24.0
        g[h - 40 :, x : x + 5] = 160.0 if (x // 10) % 2 == 0 else 32.0
        b[h - 40 :, x : x + 5] = 110.0 if (x // 10) % 2 == 0 else 48.0

    for y in range(0, h, 10):
        r[y : y + 4, :38] = 215.0 if (y // 10) % 2 == 0 else 25.0
        g[y : y + 4, :38] = 155.0 if (y // 10) % 2 == 0 else 35.0
        b[y : y + 4, :38] = 85.0 if (y // 10) % 2 == 0 else 60.0

        r[y : y + 4, w - 38 :] = 215.0 if (y // 10) % 2 == 0 else 25.0
        g[y : y + 4, w - 38 :] = 155.0 if (y // 10) % 2 == 0 else 35.0
        b[y : y + 4, w - 38 :] = 85.0 if (y // 10) % 2 == 0 else 60.0

    return np.clip(np.stack([r, g, b], axis=-1), 0, 255).astype(np.uint8)


class TestLudusV77EnvironmentInteractionGate(unittest.TestCase):
    # =========================================================================
    # 1. TOD-PHYSICAL-RESPONSE-01
    # =========================================================================
    def test_tod_physical_response_passes_genuine_shift_and_rejects_uniform_tint_cheat(self) -> None:
        day = _make_environment_scene(mode="day_clear")
        night = _make_environment_scene(mode="night_rain")

        # Positive: genuine physical Time-of-Day lighting shift -> PASS
        rep_ok = eig.evaluate_tod_physical_response(day, night, letterbox_crop=False)
        self.assertTrue(rep_ok["pass"], f"Genuine day vs night should pass: {rep_ok}")
        self.assertGreaterEqual(rep_ok["metrics"]["sky_luma_delta"], 0.06)
        self.assertGreaterEqual(rep_ok["metrics"]["affine_residual_rmse"], 0.020)

        # Anti-Goodhart 1: Flat uniform full-frame multiplicative blue tint overlay -> MUST FAIL
        fake_tint = np.clip(
            day.astype(np.float32) * np.array([0.38, 0.46, 0.68], dtype=np.float32),
            0,
            255,
        ).astype(np.uint8)
        rep_tint = eig.evaluate_tod_physical_response(day, fake_tint, letterbox_crop=False)
        self.assertFalse(rep_tint["pass"], f"Flat uniform tint multiply must fail: {rep_tint}")
        self.assertFalse(rep_tint["checks"]["non_uniform_spatial_response_ok"])

        # Anti-Goodhart 2: Flat uniform affine color-wash overlay (`0.55 * day + [4, 8, 22]`) -> MUST FAIL
        fake_affine = np.clip(
            day.astype(np.float32) * 0.55 + np.array([4.0, 8.0, 22.0], dtype=np.float32),
            0,
            255,
        ).astype(np.uint8)
        rep_aff = eig.evaluate_tod_physical_response(day, fake_affine, letterbox_crop=False)
        self.assertFalse(rep_aff["pass"], f"Flat uniform affine overlay must fail: {rep_aff}")
        self.assertFalse(rep_aff["checks"]["non_uniform_spatial_response_ok"])

        # Anti-Goodhart 3: Identical frames -> MUST FAIL
        rep_same = eig.evaluate_tod_physical_response(day, day, letterbox_crop=False)
        self.assertFalse(rep_same["pass"])
        self.assertFalse(rep_same["checks"]["sky_luma_shift_ok"])

    # =========================================================================
    # 2. WEATHER-SURFACE-PUDDLE-01
    # =========================================================================
    def test_weather_surface_puddle_passes_wet_reflections_and_rejects_static_or_flat_darkening(self) -> None:
        night_dry = _make_environment_scene(mode="night_dry")
        night_rain = _make_environment_scene(mode="night_rain")

        # Positive: dry vs rain-soaked ground with porous darkening + puddle reflections -> PASS
        rep_ok = eig.evaluate_weather_surface_puddle(night_dry, night_rain, letterbox_crop=False)
        self.assertTrue(rep_ok["pass"], f"Genuine dry vs wet ground should pass: {rep_ok}")
        self.assertGreaterEqual(rep_ok["metrics"]["mean_abs_diff"], 0.025)
        self.assertGreater(rep_ok["metrics"]["spec_tail_delta"], 0.015)
        self.assertTrue(rep_ok["metrics"]["specular_boost_detected"])
        self.assertTrue(rep_ok["metrics"]["porous_darkening_detected"])

        # Custom normalized ground_roi works identically
        rep_roi = eig.evaluate_weather_surface_puddle(
            night_dry, night_rain, ground_roi=(0.05, 0.72, 0.95, 0.98), letterbox_crop=False
        )
        self.assertTrue(rep_roi["pass"], f"Custom ground_roi should pass: {rep_roi}")

        # Anti-Goodhart 1: Identical dry vs wet frames (static wet-only texture) -> MUST FAIL
        rep_static = eig.evaluate_weather_surface_puddle(night_rain, night_rain, letterbox_crop=False)
        self.assertFalse(rep_static["pass"], f"Static dry==wet must fail: {rep_static}")
        self.assertFalse(rep_static["checks"]["structural_pixel_delta_ok"])

        # Anti-Goodhart 2: Uniform flat darkening of ground (`wet = 0.70 * dry`) -> MUST FAIL
        flat_dark = np.clip(night_dry.astype(np.float32) * 0.70, 0, 255).astype(np.uint8)
        rep_flat = eig.evaluate_weather_surface_puddle(night_dry, flat_dark, letterbox_crop=False)
        self.assertFalse(rep_flat["pass"], f"Uniform flat ground darkening must fail: {rep_flat}")
        self.assertFalse(rep_flat["checks"]["non_uniform_puddle_structure_ok"])

    # =========================================================================
    # 3. ACTOR-WETNESS-INTERACTION-01
    # =========================================================================
    def test_actor_wetness_passes_porous_cloth_and_rim_and_rejects_constant_or_blackening(self) -> None:
        dry_actor = _make_actor_crop(wet=False)
        wet_actor = _make_actor_crop(wet=True)

        # Positive 1: Direct cropped actor images -> PASS
        rep_ok = eig.evaluate_actor_wetness_interaction(dry_actor, wet_actor)
        self.assertTrue(rep_ok["pass"], f"Wet actor with darkened cloth + specular rim should pass: {rep_ok}")
        self.assertGreaterEqual(rep_ok["metrics"]["midtone_rel_drop"], 0.04)
        self.assertGreater(rep_ok["metrics"]["spec_contrast_delta"], 0.012)

        # Positive 2: Embedded inside full frames using normalized `actor_bbox` -> PASS
        bg_dry = _make_environment_scene(mode="night_dry")
        bg_wet = _make_environment_scene(mode="night_rain")
        bg_dry[90:186, 168:232] = dry_actor
        bg_wet[90:186, 168:232] = wet_actor
        rep_bbox = eig.evaluate_actor_wetness_interaction(
            bg_dry,
            bg_wet,
            actor_bbox=(168 / 400.0, 90 / 240.0, 232 / 400.0, 186 / 240.0),
        )
        self.assertTrue(rep_bbox["pass"], f"Full-frame actor_bbox should pass: {rep_bbox}")

        # Anti-Goodhart 1: Zero wetness change (`dry == wet`) -> MUST FAIL
        rep_zero = eig.evaluate_actor_wetness_interaction(dry_actor, dry_actor)
        self.assertFalse(rep_zero["pass"], f"Constant actor shading must fail: {rep_zero}")
        self.assertFalse(rep_zero["checks"]["visual_diff_ok"])

        # Anti-Goodhart 2: Crude uniform blackening (specular collapses to 0) -> MUST FAIL
        blackened = np.clip(dry_actor.astype(np.float32) * 0.08, 0, 255).astype(np.uint8)
        rep_black = eig.evaluate_actor_wetness_interaction(dry_actor, blackened)
        self.assertFalse(rep_black["pass"], f"Crude uniform actor blackening must fail: {rep_black}")
        self.assertFalse(rep_black["checks"]["no_specular_collapse_ok"])

        # Anti-Goodhart 3: Trivial uniform flat dimming (`0.82 * dry` everywhere) -> MUST FAIL
        flat_dim = np.clip(dry_actor.astype(np.float32) * 0.82, 0, 255).astype(np.uint8)
        rep_flat_dim = eig.evaluate_actor_wetness_interaction(dry_actor, flat_dim)
        self.assertFalse(rep_flat_dim["pass"], f"Uniform flat dimming without wet film must fail: {rep_flat_dim}")
        self.assertFalse(rep_flat_dim["checks"]["non_uniform_wet_shading_ok"])

    # =========================================================================
    # 4. STORM-LIGHTNING-RESPONSE-01
    # =========================================================================
    def test_storm_lightning_passes_hdr_flash_and_reduced_motion_and_rejects_whiteout(self) -> None:
        ambient = _make_environment_scene(mode="night_rain")
        flash = _make_environment_scene(mode="storm_flash")
        flash_rm = _make_environment_scene(mode="storm_flash_rm")

        # Positive: HDR lightning flash + clamped reduced_motion flash -> PASS
        rep_ok = eig.evaluate_storm_lightning_response(
            ambient, flash, reduced_motion_flash_img=flash_rm, letterbox_crop=False
        )
        self.assertTrue(rep_ok["pass"], f"Directional storm flash + reduced_motion should pass: {rep_ok}")
        self.assertGreaterEqual(rep_ok["metrics"]["sky_luma_delta"], 0.04)
        self.assertGreaterEqual(rep_ok["metrics"]["frame_luma_delta"], 0.02)
        self.assertLess(rep_ok["metrics"]["clipped_white_ratio"], 0.75)
        self.assertLessEqual(
            rep_ok["metrics"]["reduced_motion_frame_luma_delta"],
            rep_ok["metrics"]["frame_luma_delta"],
        )

        # Anti-Goodhart 1: Flat white screen rectangle flash -> MUST FAIL
        whiteout = np.full_like(ambient, 255)
        rep_white = eig.evaluate_storm_lightning_response(ambient, whiteout, letterbox_crop=False)
        self.assertFalse(rep_white["pass"], f"Flat white screen flash must fail: {rep_white}")
        self.assertFalse(rep_white["checks"]["not_flat_whiteout_ok"])
        self.assertGreaterEqual(rep_white["metrics"]["clipped_white_ratio"], 0.75)

        # Anti-Goodhart 2: No-op flash (ambient == flash) -> MUST FAIL
        rep_noop = eig.evaluate_storm_lightning_response(ambient, ambient, letterbox_crop=False)
        self.assertFalse(rep_noop["pass"])
        self.assertFalse(rep_noop["checks"]["sky_flash_boost_ok"])

        # Anti-Goodhart 3: Reduced-motion flash brighter than normal flash -> MUST FAIL
        rep_bad_rm = eig.evaluate_storm_lightning_response(
            ambient, flash_rm, reduced_motion_flash_img=flash, letterbox_crop=False
        )
        self.assertFalse(rep_bad_rm["pass"], f"Unclamped reduced_motion flash must fail: {rep_bad_rm}")
        self.assertFalse(rep_bad_rm["checks"]["reduced_motion_clamp_ok"])

    # =========================================================================
    # 5. Orchestrator, CLI & METRIC-LEAK-01 Self-Audit
    # =========================================================================
    def test_orchestrator_cli_and_zero_metric_leak(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            tdp = Path(td)
            p_day = _save_rgb(_make_environment_scene(mode="day_clear"), tdp / "day_clear.png")
            p_ndry = _save_rgb(_make_environment_scene(mode="night_dry"), tdp / "night_dry.png")
            p_nrain = _save_rgb(_make_environment_scene(mode="night_rain"), tdp / "night_rain.png")
            p_flash = _save_rgb(_make_environment_scene(mode="storm_flash"), tdp / "storm_flash.png")
            p_flash_rm = _save_rgb(_make_environment_scene(mode="storm_flash_rm"), tdp / "storm_flash_rm.png")
            p_adry = _save_rgb(_make_actor_crop(wet=False), tdp / "actor_dry.png")
            p_awet = _save_rgb(_make_actor_crop(wet=True), tdp / "actor_wet.png")
            out_json = tdp / "env_report.json"

            buf = io.StringIO()
            with redirect_stdout(buf):
                rc = eig.main([
                    "--day-clear", str(p_day),
                    "--night-dry", str(p_ndry),
                    "--night-rain", str(p_nrain),
                    "--storm-flash", str(p_flash),
                    "--storm-flash-reduced-motion", str(p_flash_rm),
                    "--actor-dry", str(p_adry),
                    "--actor-wet", str(p_awet),
                    "--no-letterbox-crop",
                    "--out", str(out_json),
                ])
            self.assertEqual(rc, 0, f"CLI should exit 0 on healthy counterfactual suite: {buf.getvalue()}")
            self.assertTrue(out_json.exists())
            data = json.loads(out_json.read_text(encoding="utf-8"))
            self.assertEqual(data["gate_id"], eig.GATE_ID)
            self.assertTrue(data["overall_pass"])
            self.assertEqual(
                set(data["evaluated_subgates"]),
                {
                    eig.SUBGATE_ID_TOD,
                    eig.SUBGATE_ID_PUDDLE,
                    eig.SUBGATE_ID_ACTOR_WET,
                    eig.SUBGATE_ID_LIGHTNING,
                },
            )

        # METRIC-LEAK-01: zero banned metric-name tokens inside `environment_interaction_gate.py`
        leak_rep = audit_metric_leak_in_source([VERIFIERS_DIR / "environment_interaction_gate.py"])
        self.assertTrue(leak_rep["passed"], f"METRIC-LEAK-01 found leaks: {leak_rep}")


class TestLudusV77ForegroundCraftUpgrades(unittest.TestCase):
    # =========================================================================
    # 1. NEAR-FIELD-MULTIEDGE-01
    # =========================================================================
    def test_near_field_multiedge_passes_genuine_dof_and_rejects_black_vignette_and_single_edge(self) -> None:
        no_dof = _make_detailed_scene_with_all_edges(240, 400, seed=41)
        h, w = no_dof.shape[:2]
        blurred = np.stack([_gaussian_blur_f32(no_dof[:, :, c].astype(np.float32), 2.8) for c in range(3)], axis=-1)

        # Positive: genuine optical DoF on top, left, and right peripheral edge bands (>= 2 edges)
        live_good = no_dof.copy().astype(np.float32)
        live_good[: int(h * 0.12), :, :] = blurred[: int(h * 0.12), :, :]
        live_good[:, : int(w * 0.08), :] = blurred[:, : int(w * 0.08), :]
        live_good[:, int(w * 0.92) :, :] = blurred[:, int(w * 0.92) :, :]
        rep_good = fcg.evaluate_near_field_multiedge_framing(
            live_good.astype(np.uint8), no_dof, ref_img=no_dof, letterbox_crop=False
        )
        self.assertTrue(rep_good["passed"], f"Genuine 3-edge optical DoF should pass: {rep_good}")
        self.assertGreaterEqual(rep_good["metrics"]["active_edge_count"], 3)

        # Anti-Goodhart 1: Plain black vignette border over detailed edges -> MUST FAIL
        yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
        xn = xx / float(w)
        yn = yy / float(h)
        vig_x = np.clip(np.minimum(xn / 0.10, (1.0 - xn) / 0.10), 0.0, 1.0)
        vig_y = np.clip(np.minimum(yn / 0.14, (1.0 - yn) / 0.16), 0.0, 1.0)
        vig = np.minimum(vig_x, vig_y)
        live_vignette = np.clip(no_dof.astype(np.float32) * vig[:, :, None], 0, 255).astype(np.uint8)
        rep_vig = fcg.evaluate_near_field_multiedge_framing(
            live_vignette, no_dof, ref_img=no_dof, letterbox_crop=False
        )
        self.assertFalse(rep_vig["passed"], f"Plain black vignette border cheat must fail: {rep_vig}")
        self.assertEqual(rep_vig["metrics"]["active_edge_count"], 0)
        self.assertGreaterEqual(len(rep_vig["metrics"]["vignette_flagged_edges"]), 2)

        # Anti-Goodhart 2: Only 1 active edge (< 2 required) -> MUST FAIL
        live_one = no_dof.copy().astype(np.float32)
        live_one[: int(h * 0.12), :, :] = blurred[: int(h * 0.12), :, :]
        rep_one = fcg.evaluate_near_field_multiedge_framing(
            live_one.astype(np.uint8), no_dof, letterbox_crop=False
        )
        self.assertFalse(rep_one["passed"], f"Only 1 active edge must fail: {rep_one}")
        self.assertEqual(rep_one["metrics"]["active_edge_count"], 1)

        # Anti-Goodhart 3: Flat empty border with painted glow overlay -> MUST FAIL
        flat_nodof = no_dof.copy()
        flat_nodof[: int(h * 0.15), :, :] = [20, 24, 30]
        flat_nodof[int(h * 0.82) :, :, :] = [20, 24, 30]
        flat_nodof[:, : int(w * 0.10), :] = [20, 24, 30]
        flat_nodof[:, int(w * 0.90) :, :] = [20, 24, 30]
        fake_edge_glow = flat_nodof.copy()
        fake_edge_glow[: int(h * 0.12), :, :] = [80, 90, 110]
        fake_edge_glow[int(h * 0.85) :, :, :] = [80, 90, 110]
        rep_flat = fcg.evaluate_near_field_multiedge_framing(
            fake_edge_glow, flat_nodof, letterbox_crop=False
        )
        self.assertFalse(rep_flat["passed"], f"Flat empty border overlay must fail: {rep_flat}")

    # =========================================================================
    # 2. CONTACT-GROUNDING-01
    # =========================================================================
    def test_contact_grounding_passes_grounded_and_rejects_floating_or_sunk_props(self) -> None:
        good_manifest = [
            {"id": "SkyDome", "isSkyBackdrop": True, "contactSurfaceY": 0.0, "bottomY": 10.0},
            {"id": "Sparks", "transient": True, "contactSurfaceY": 0.0, "bottomY": 2.5},
            {"id": "CrateA", "contactSurfaceY": 0.0, "bottomY": 0.01},
            {"id": "LampPost", "contactSurfaceY": 0.5, "bottomY": 0.42},
            {"id": "Bench", "contactSurfaceY": -1.0, "bottomY": -1.18},
        ]
        rep_ok = fcg.evaluate_contact_grounding(good_manifest)
        self.assertTrue(rep_ok["passed"], f"Properly grounded props should pass: {rep_ok}")
        self.assertEqual(rep_ok["evaluated_items"], 3)

        # Anti-Goodhart / defect 1: Floating prop (`bottomY - contactSurfaceY = 0.18 > 0.04`) -> MUST FAIL
        floating_manifest = good_manifest + [
            {"id": "FloatingSign", "contactSurfaceY": 0.0, "bottomY": 0.18},
        ]
        rep_float = fcg.evaluate_contact_grounding(floating_manifest)
        self.assertFalse(rep_float["passed"], f"Floating prop must fail: {rep_float}")
        self.assertFalse(rep_float["checks"]["no_floating_props_ok"])
        self.assertEqual(rep_float["floating_offenders"][0]["id"], "FloatingSign")

        # Anti-Goodhart / defect 2: Excessively sunk prop (`bottomY - contactSurfaceY = -0.45 < -0.25`) -> MUST FAIL
        sunk_manifest = good_manifest + [
            {"id": "SunkPillar", "contactSurfaceY": 1.0, "bottomY": 0.55},
        ]
        rep_sunk = fcg.evaluate_contact_grounding(sunk_manifest)
        self.assertFalse(rep_sunk["passed"], f"Excessively sunk prop must fail: {rep_sunk}")
        self.assertFalse(rep_sunk["checks"]["no_excessive_sinking_ok"])
        self.assertEqual(rep_sunk["sunk_offenders"][0]["id"], "SunkPillar")

        # Empty manifest fails safely
        self.assertFalse(fcg.evaluate_contact_grounding([])["passed"])

    # =========================================================================
    # 3. TINT-CHROMA-PRESERVATION-01
    # =========================================================================
    def test_tint_chroma_preservation_passes_oklab_tint_and_rejects_grey_collapse_and_srgb_multiply(self) -> None:
        # Build a rich multi-hue stained-glass / saturated color swatch grid (red, amber, emerald, cyan, cobalt)
        pre = np.zeros((80, 120, 3), dtype=np.uint8)
        swatches = [
            (225, 58, 52),   # crimson red
            (236, 168, 42),  # warm amber
            (46, 188, 112),  # emerald green
            (42, 186, 224),  # cyan
            (72, 108, 232),  # cobalt blue
            (196, 72, 212),  # magenta
        ]
        for idx, col in enumerate(swatches):
            x0 = idx * 20
            pre[:, x0 : x0 + 20] = col

        # Positive: clean OKLab-preserving mild tint / luminance adjustment (preserves hue & chroma!)
        lab = rgb_to_oklab(pre.astype(np.float32))
        lab_ok = lab.copy()
        lab_ok[:, :, 0] = np.clip(lab_ok[:, :, 0] * 0.90 + 0.02, 0.0, 1.0)
        lab_ok[:, :, 1] *= 0.92
        lab_ok[:, :, 2] *= 0.92
        post_ok = np.clip(oklab_to_rgb(lab_ok), 0, 255).astype(np.uint8)

        rep_ok = fcg.evaluate_tint_chroma_preservation(pre, post_ok)
        self.assertTrue(rep_ok["passed"], f"OKLab-preserving tint should pass: {rep_ok}")
        self.assertGreaterEqual(rep_ok["metrics"]["chroma_retention_ratio"], 0.80)
        self.assertLessEqual(rep_ok["metrics"]["median_hue_drift_deg"], 5.0)

        # Anti-Goodhart 1: sRGB grey collapse (desaturated muddy grey stained glass) -> MUST FAIL
        luma = (0.299 * pre[:, :, 0] + 0.587 * pre[:, :, 1] + 0.114 * pre[:, :, 2])[:, :, None]
        post_grey = np.clip(pre.astype(np.float32) * 0.15 + luma * 0.85, 0, 255).astype(np.uint8)
        rep_grey = fcg.evaluate_tint_chroma_preservation(pre, post_grey)
        self.assertFalse(rep_grey["passed"], f"sRGB grey collapse must fail: {rep_grey}")
        self.assertFalse(rep_grey["checks"]["chroma_retention_ok"])
        self.assertFalse(rep_grey["checks"]["non_grey_collapse_ok"])

        # Anti-Goodhart 2: Destructive sRGB per-channel tint multiply (`[0.12, 0.28, 0.95]`) -> MUST FAIL
        post_mult = np.clip(
            pre.astype(np.float32) * np.array([0.12, 0.28, 0.95], dtype=np.float32),
            0,
            255,
        ).astype(np.uint8)
        rep_mult = fcg.evaluate_tint_chroma_preservation(pre, post_mult)
        self.assertFalse(rep_mult["passed"], f"Destructive sRGB tint multiply must fail: {rep_mult}")
        self.assertFalse(rep_mult["checks"]["hue_preservation_ok"])

    # =========================================================================
    # 4. MID-BAND-CLUTTER-CAP-01 & CLI Smoke Tests
    # =========================================================================
    def test_mid_band_clutter_cap_and_v77_cli_subcommands(self) -> None:
        # Build a clean mid-band reference with moderate structured architecture
        h, w = 240, 400
        yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
        ref = np.zeros((h, w, 3), dtype=np.uint8)
        ref[:, :, 0] = np.clip(55 + 45 * np.sin(xx * 0.06), 0, 255)
        ref[:, :, 1] = np.clip(62 + 40 * np.cos(yy * 0.07), 0, 255)
        ref[:, :, 2] = np.clip(82 + 45 * np.sin((xx + yy) * 0.05), 0, 255)
        # Add structured arches/beams in mid-band (edge_ratio ~0.20)
        y_m0, y_m1 = int(h * 0.30), int(h * 0.70)
        for x in range(16, w - 16, 40):
            ref[y_m0 + 8 : y_m1 - 8, x : x + 12] = [180, 145, 95]
        # Rich bottom band
        y_b0 = int(h * 0.70)
        for x in range(8, w - 8, 24):
            ref[y_b0 + 6 : h - 6, x : x + 10] = [165, 130, 88]

        # Positive: clean sibling within 1.55x mid-band edge ratio -> PASS
        rep_ok = fcg.evaluate_mid_band_clutter_cap(ref, [ref], max_mid_edge_ratio_vs_ref=1.55, letterbox_crop=False)
        self.assertTrue(rep_ok["passed"], f"Clean mid-band should pass clutter cap: {rep_ok}")

        # Negative: severely cluttered/noisy mid-band (> 1.55x ref edge ratio) -> MUST FAIL
        cluttered = ref.copy()
        rng = np.random.default_rng(77)
        # Dense high-contrast 4x4 busy visual clutter across entire playable mid-band
        mh = y_m1 - y_m0
        gy_idx, gx_idx = np.indices((mh, w))
        busy = (((gy_idx // 3) + (gx_idx // 3)) % 2) == 0
        cluttered[y_m0:y_m1, :, 0] = np.where(busy, 232, 24)
        cluttered[y_m0:y_m1, :, 1] = np.where(busy, 212, 30)
        cluttered[y_m0:y_m1, :, 2] = np.where(busy, 180, 38)
        cluttered[y_m0:y_m1] = np.clip(
            cluttered[y_m0:y_m1].astype(np.int16) + rng.integers(-18, 18, size=cluttered[y_m0:y_m1].shape),
            0,
            255,
        ).astype(np.uint8)

        rep_clutter = fcg.evaluate_mid_band_clutter_cap(
            cluttered, [ref], max_mid_edge_ratio_vs_ref=1.55, letterbox_crop=False
        )
        self.assertFalse(rep_clutter["passed"], f"Cluttered mid-band must fail cap: {rep_clutter}")
        self.assertGreater(rep_clutter["metrics"]["mid_edge_ratio_vs_ref"], 1.55)

        # CLI smoke test for `contact-grounding`
        with tempfile.TemporaryDirectory() as td:
            mpath = Path(td) / "grounding.json"
            mpath.write_text(
                json.dumps([{"id": "Prop1", "contactSurfaceY": 0.0, "bottomY": 0.02}]),
                encoding="utf-8",
            )
            buf = io.StringIO()
            with redirect_stdout(buf):
                rc = fcg.main(["contact-grounding", str(mpath)])
            self.assertEqual(rc, 0)
            payload = json.loads(buf.getvalue())
            self.assertEqual(payload["tool_id"], fcg.TOOL_ID_CONTACT_GROUNDING)
            self.assertTrue(payload["passed"])


if __name__ == "__main__":
    unittest.main()
