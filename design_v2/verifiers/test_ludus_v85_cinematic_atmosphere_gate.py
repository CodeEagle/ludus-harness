#!/usr/bin/env python3
"""
LUDUS-HARNESS v8.5 — Regression & Anti-Goodhart Tests for
`verifiers/cinematic_atmosphere_gate.py` (`CINEMATIC-ATMOSPHERE-HALATION-01`).
"""
from __future__ import annotations

import contextlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np
from PIL import Image

VERIFIERS_DIR = Path(__file__).resolve().parent
if str(VERIFIERS_DIR) not in sys.path:
    sys.path.insert(0, str(VERIFIERS_DIR))

from cinematic_atmosphere_gate import (
    GATE_ID,
    LENS_WEATHER_GATE_ID,
    evaluate_camera_lens_weather_response,
    evaluate_cinematic_atmosphere,
    main as gate_cli_main,
)


def _make_rich_atmospheric_frame(
    width: int = 320,
    height: int = 180,
    *,
    letterbox_px: int = 18,
) -> np.ndarray:
    """
    Synthesize a rich atmospheric night frame with cinema letterbox bars, deep-navy
    atmospheric shadows (no dead-black crush), volumetric midtones, and warm amber/cyan
    neon emitters with smooth chromatic halation falloff.
    """
    yy, xx = np.mgrid[0:height, 0:width].astype(np.float32)
    u = xx / float(max(1, width - 1))
    v = yy / float(max(1, height - 1))

    # Deep atmospheric night gradient + structured horizontal skyline & street reflections
    skyline_band = (np.sin(u * 14.0 * np.pi) > 0.0).astype(np.float32)
    r = 0.025 + 0.12 * np.exp(-((v - 0.55) / 0.24) ** 2) + 0.06 * skyline_band
    g = 0.040 + 0.18 * np.exp(-((v - 0.52) / 0.26) ** 2) + 0.07 * skyline_band
    b = 0.065 + 0.22 * np.exp(-((v - 0.48) / 0.30) ** 2) + 0.12 * skyline_band

    # Add 2 luminous neon/headlight emitters with smooth Gaussian chromatic halation
    for cx, cy, core_r, halo_sig, tint in (
        (0.30 * width, 0.45 * height, 5.5, 9.0, (1.00, 0.55, 0.18)),  # warm amber halation
        (0.72 * width, 0.40 * height, 5.0, 8.5, (0.18, 0.88, 1.00)),  # cool cyan halation
    ):
        dist = np.hypot(xx - cx, yy - cy)
        core = np.clip(1.0 - np.maximum(0.0, dist - core_r) / 2.2, 0.0, 1.0)
        halo = 0.72 * np.exp(-((dist / halo_sig) ** 2))
        r += core * 0.98 + halo * tint[0]
        g += core * 0.94 + halo * tint[1]
        b += core * 0.88 + halo * tint[2]

    # Add broad atmospheric mist/street reflection highlight band so p95 is rich
    mist = 0.38 * np.exp(-((v - 0.68) / 0.14) ** 2) * (0.6 + 0.4 * np.sin(u * np.pi))
    r += mist * 0.95
    g += mist * 0.78
    b += mist * 0.62

    img = np.stack([r, g, b], axis=-1)
    img = np.clip(np.rint(img * 255.0), 0, 255).astype(np.uint8)

    if letterbox_px > 0:
        img[:letterbox_px, :, :] = 0
        img[-letterbox_px:, :, :] = 0
    return img


class TestCinematicAtmosphereGate(unittest.TestCase):
    # ---- 1. Positive: Rich atmospheric frame with glowing neon halation & letterbox bars ----
    def test_rich_atmospheric_frame_with_letterbox_passes(self) -> None:
        frame = _make_rich_atmospheric_frame(320, 180, letterbox_px=18)
        res = evaluate_cinematic_atmosphere(frame)
        self.assertEqual(res["gate"], GATE_ID)
        self.assertTrue(res["passed"], f"Expected rich atmospheric frame to pass, got: {res}")
        self.assertEqual(res["violations"], [])
        self.assertEqual(res["metrics"]["letterbox_trim_rows"], [18, 18])
        self.assertEqual(res["metrics"]["active_frame_wh"], [320, 144])
        self.assertLessEqual(res["metrics"]["max_dead_black_blob_ratio"], 0.14)
        self.assertTrue(res["metrics"]["halation_evaluated"])
        self.assertGreaterEqual(res["metrics"]["halo_to_core_luma_ratio"], 0.20)
        self.assertGreaterEqual(res["metrics"]["halo_mean_chroma"], 0.04)
        self.assertGreaterEqual(res["metrics"]["atmospheric_luma_span"], 0.30)
        self.assertGreaterEqual(res["metrics"]["native_hd_gradient_parity_ratio"], 0.72)

    # ---- 2. Negative: 2x2 nearest-upscaled low-res framebuffer (even & odd letterbox alignment) ----
    def test_rejects_2x2_nearest_upscaled_low_res_framebuffer(self) -> None:
        # Render at half resolution (160x90) and 2x2 nearest-upscale to 320x180
        low_res = _make_rich_atmospheric_frame(160, 90, letterbox_px=9)
        upscaled = np.repeat(np.repeat(low_res, 2, axis=0), 2, axis=1)
        res = evaluate_cinematic_atmosphere(upscaled)
        self.assertFalse(res["passed"])
        self.assertTrue(
            any("ATMO_LOW_RES_UPSCALED_FRAMEBUFFER" in v for v in res["violations"]),
            f"Expected ATMO_LOW_RES_UPSCALED_FRAMEBUFFER, got: {res}",
        )
        self.assertLess(res["metrics"]["native_hd_gradient_parity_ratio"], 0.35)

        # Also verify odd-row letterbox trim still catches 2x2 nearest-upscaling (phase-invariant)
        upscaled_odd = upscaled.copy()
        upscaled_odd[:19, :, :] = 0
        upscaled_odd[-19:, :, :] = 0
        res_odd = evaluate_cinematic_atmosphere(upscaled_odd)
        self.assertFalse(res_odd["passed"])
        self.assertTrue(
            any("ATMO_LOW_RES_UPSCALED_FRAMEBUFFER" in v for v in res_odd["violations"]),
            f"Expected odd-trimmed 2x2 upscale rejection, got: {res_odd}",
        )
        self.assertLess(res_odd["metrics"]["native_hd_gradient_parity_ratio"], 0.35)

    # ---- 2. Negative: Crushed pitch-black silhouette blob (> 14% contiguous active area) ----
    def test_rejects_crushed_pitch_black_blob_frame(self) -> None:
        frame = _make_rich_atmospheric_frame(320, 180, letterbox_px=18)
        # Inject a large pitch-black (#000000) cutout blob covering ~30% of the active frame
        frame[24:130, 10:155, :] = 0
        res = evaluate_cinematic_atmosphere(frame)
        self.assertFalse(res["passed"])
        self.assertTrue(
            any("ATMO_DEAD_BLACK_SILHOUETTE_CRUSH" in v for v in res["violations"]),
            f"Expected ATMO_DEAD_BLACK_SILHOUETTE_CRUSH, got: {res}",
        )
        self.assertGreater(res["metrics"]["max_dead_black_blob_ratio"], 0.14)

    # ---- 3. Negative: Harsh un-bloomed clipped white dots (zero halation & zero chroma) ----
    def test_rejects_harsh_unbloomed_clipped_white_dots(self) -> None:
        h, w = 180, 320
        # Dim neutral dark-grey gradient background with rich span via mid-grey blocks,
        # plus sharp pure-white #FFFFFF squares with ZERO bloom/halation and ZERO chroma!
        frame = np.full((h, w, 3), [14, 14, 14], dtype=np.uint8)
        # Add grey bright strip far away so luma span passes (>= 0.30)
        frame[140:168, 20:300, :] = [120, 120, 120]
        # Add sharp un-bloomed pure white squares (>= 40px) directly on dark neutral background
        frame[40:50, 60:70, :] = [255, 255, 255]
        frame[40:50, 160:170, :] = [255, 255, 255]

        res = evaluate_cinematic_atmosphere(frame)
        self.assertFalse(res["passed"])
        joined = " ".join(res["violations"])
        self.assertIn("ATMO_HARSH_UNBLOOMED_HIGHLIGHTS", joined)
        self.assertIn("ATMO_ACHROMATIC_CLIPPED_HALO", joined)
        self.assertTrue(res["metrics"]["halation_evaluated"])
        self.assertLess(res["metrics"]["halo_to_core_luma_ratio"], 0.20)
        self.assertLess(res["metrics"]["halo_mean_chroma"], 0.04)

    # ---- 4. Negative: Flat washed-out grey frame (luma span < 0.30) ----
    def test_rejects_flat_grey_washed_out_frame(self) -> None:
        rng = np.random.default_rng(85)
        frame = rng.integers(105, 138, size=(180, 320, 3), dtype=np.uint8)
        res = evaluate_cinematic_atmosphere(frame)
        self.assertFalse(res["passed"])
        self.assertTrue(
            any("ATMO_FLAT_LUMINANCE_SPAN" in v for v in res["violations"]),
            f"Expected ATMO_FLAT_LUMINANCE_SPAN, got: {res}",
        )
        self.assertLess(res["metrics"]["atmospheric_luma_span"], 0.30)

    # ---- 5. CLI end-to-end test (--image + --json-out) ----
    def test_cli_image_and_json_out(self) -> None:
        frame = _make_rich_atmospheric_frame(320, 180, letterbox_px=16)
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            img_p = root / "showcase.png"
            out_p = root / "out" / "atmo_report.json"
            Image.fromarray(frame, mode="RGB").save(img_p)

            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                rc = gate_cli_main(["--image", str(img_p), "--json-out", str(out_p)])
            self.assertEqual(rc, 0)
            self.assertTrue(out_p.is_file())
            saved = json.loads(out_p.read_text(encoding="utf-8"))
            self.assertTrue(saved["passed"])
            self.assertEqual(saved["gate"], GATE_ID)
            self.assertEqual(saved["metrics"]["letterbox_trim_rows"], [16, 16])


class TestCameraLensWeatherOpticsGate(unittest.TestCase):
    def _paint_droplets(
        self,
        base: np.ndarray,
        centers_uv_r: list,
        *,
        letterbox_px: int = 18,
    ) -> np.ndarray:
        out = base.copy().astype(np.float32)
        h, w, _ = out.shape
        ah = h - 2 * letterbox_px
        yy, xx = np.mgrid[0:ah, 0:w].astype(np.float32)
        u = xx / float(max(1, w - 1))
        v = yy / float(max(1, ah - 1))
        active = out[letterbox_px : h - letterbox_px, :, :]
        for cu, cv, rad, tint in centers_uv_r:
            dist = np.hypot(u - cu, v - cv)
            mask = np.clip(1.0 - dist / rad, 0.0, 1.0)
            active[:, :, 0] += mask * tint[0]
            active[:, :, 1] += mask * tint[1]
            active[:, :, 2] += mask * tint[2]
        out[letterbox_px : h - letterbox_px, :, :] = np.clip(active, 0.0, 255.0)
        return out.astype(np.uint8)

    # ---- 1. Positive: Periphery refracting droplets with clean center combat zone ----
    def test_periphery_droplets_with_clean_center_passes(self) -> None:
        lens_off = _make_rich_atmospheric_frame(320, 180, letterbox_px=18)
        # Place bright neon-refracting beads strictly in outer corners / periphery (radial >= 0.35)
        lens_on = self._paint_droplets(
            lens_off,
            [
                (0.10, 0.16, 0.055, (90.0, 55.0, 25.0)),
                (0.88, 0.18, 0.055, (25.0, 85.0, 105.0)),
                (0.12, 0.84, 0.055, (30.0, 75.0, 95.0)),
                (0.90, 0.82, 0.055, (95.0, 50.0, 30.0)),
                (0.08, 0.50, 0.045, (70.0, 60.0, 40.0)),
                (0.92, 0.48, 0.045, (40.0, 80.0, 90.0)),
            ],
            letterbox_px=18,
        )
        res = evaluate_camera_lens_weather_response(lens_on, lens_off)
        self.assertEqual(res["gate"], LENS_WEATHER_GATE_ID)
        self.assertTrue(res["passed"], f"Expected periphery lens droplets to pass, got: {res}")
        self.assertEqual(res["violations"], [])
        self.assertGreaterEqual(res["metrics"]["periphery_mean_delta"], 0.0020)
        self.assertGreaterEqual(res["metrics"]["periphery_changed_px_ratio"], 0.012)
        self.assertLessEqual(res["metrics"]["center_mean_delta"], 0.0006)
        self.assertGreaterEqual(res["metrics"]["periphery_to_center_ratio"], 4.0)

    # ---- 2. Negative: No droplets rendered in rain (identical A/B frames) ----
    def test_rejects_missing_droplets_in_rain(self) -> None:
        lens_off = _make_rich_atmospheric_frame(320, 180, letterbox_px=18)
        res = evaluate_camera_lens_weather_response(lens_off.copy(), lens_off)
        self.assertFalse(res["passed"])
        joined = " ".join(res["violations"])
        self.assertIn("LENS_WEATHER_WEAK_PERIPHERY_REFRACTION", joined)
        self.assertIn("LENS_WEATHER_INSUFFICIENT_DROPLET_COVERAGE", joined)

    # ---- 3. Negative: Droplets obscuring central combat focal zone ----
    def test_rejects_droplets_obscuring_center_combat_zone(self) -> None:
        lens_off = _make_rich_atmospheric_frame(320, 180, letterbox_px=18)
        lens_on = self._paint_droplets(
            lens_off,
            [
                (0.10, 0.16, 0.055, (85.0, 55.0, 25.0)),
                (0.90, 0.82, 0.055, (40.0, 80.0, 95.0)),
                # Obscuring hero/enemy center matte-box zone!
                (0.50, 0.50, 0.09, (110.0, 90.0, 80.0)),
            ],
            letterbox_px=18,
        )
        res = evaluate_camera_lens_weather_response(lens_on, lens_off)
        self.assertFalse(res["passed"])
        joined = " ".join(res["violations"])
        self.assertIn("LENS_WEATHER_CENTER_COMBAT_OBSCURED", joined)
        self.assertIn("LENS_WEATHER_POOR_PERIPHERY_CONCENTRATION", joined)

    # ---- 4. CLI --lens-on / --lens-off end-to-end test ----
    def test_cli_lens_on_off_end_to_end(self) -> None:
        lens_off = _make_rich_atmospheric_frame(320, 180, letterbox_px=16)
        lens_on = self._paint_droplets(
            lens_off,
            [
                (0.10, 0.16, 0.06, (95.0, 60.0, 30.0)),
                (0.90, 0.18, 0.06, (30.0, 85.0, 105.0)),
                (0.10, 0.84, 0.06, (35.0, 80.0, 95.0)),
                (0.90, 0.84, 0.06, (95.0, 55.0, 30.0)),
            ],
            letterbox_px=16,
        )
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            p_on = root / "lens_on.png"
            p_off = root / "lens_off.png"
            out_j = root / "lens_report.json"
            Image.fromarray(lens_on, mode="RGB").save(p_on)
            Image.fromarray(lens_off, mode="RGB").save(p_off)

            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                rc = gate_cli_main(["--lens-on", str(p_on), "--lens-off", str(p_off), "--json-out", str(out_j)])
            self.assertEqual(rc, 0)
            saved = json.loads(out_j.read_text(encoding="utf-8"))
            self.assertTrue(saved["passed"])
            self.assertEqual(saved["gate"], LENS_WEATHER_GATE_ID)


if __name__ == "__main__":
    unittest.main()
