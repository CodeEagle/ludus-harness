#!/usr/bin/env python3
"""
Unit tests for LUDUS-HARNESS v8.16 Block Visual, Hodent CVD & Schell Pacing Books:
  1. Viénot 1999 Linear-RGB CVD simulator & Hodent colorblind palette/frame auditor
  2. Bruce Block Ch. 6 Yellow-Lightness / Blue-Darkness perimeter fixation hijack auditor
  3. Bruce Block Ch. 2 & 9 Visual Intensity progression arc & 3x3 Eye-Trace quadrant jump auditor
  4. Schell Lens #68 Fractal Interest Curve inside `audit_onboarding_and_sawtooth_pacing`
  5. `ux_audio_a11y_gate` v8.16 `book_fidelity_signals`
"""

from __future__ import annotations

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

from oklch_palette_engine import (  # noqa: E402
    audit_block_color_value_hierarchy,
    audit_block_intensity_and_eye_trace,
    audit_colorblind_palette_and_frame,
    simulate_cvd_rgb,
)
from ux_audio_a11y_gate import audit_ux_audio_a11y_v58  # noqa: E402
from visual_cognitive_pacing_verifier import (  # noqa: E402
    audit_block_visual_separation,
    audit_onboarding_and_sawtooth_pacing,
)


def _save_rgb_png(path: Path, arr: np.ndarray) -> Path:
    Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), mode="RGB").save(path, format="PNG")
    return path


class TestLudusV816VisualCvdPacingBooks(unittest.TestCase):
    def test_vienot_cvd_simulator_invariants(self) -> None:
        white = np.array([255.0, 255.0, 255.0], dtype=np.float32)
        black = np.array([0.0, 0.0, 0.0], dtype=np.float32)
        for mode in ("deuteranopia", "protanopia"):
            sim_w = simulate_cvd_rgb(white, mode)
            sim_b = simulate_cvd_rgb(black, mode)
            self.assertEqual(sim_w.shape, (3,))
            self.assertTrue(np.allclose(sim_w, white, atol=1.0), f"{mode} white drift: {sim_w}")
            self.assertTrue(np.allclose(sim_b, black, atol=1e-3), f"{mode} black drift: {sim_b}")

        img = np.full((16, 24, 3), [220, 40, 40], dtype=np.float32)
        sim_img = simulate_cvd_rgb(img, "deuteranopia")
        self.assertEqual(sim_img.shape, img.shape)
        self.assertGreaterEqual(float(np.min(sim_img)), 0.0)
        self.assertLessEqual(float(np.max(sim_img)), 255.0)

        with self.assertRaises(ValueError):
            simulate_cvd_rgb(white, "invalid_mode")

    def test_hodent_cvd_red_green_equal_luminance_collision_vs_separated_pass(self) -> None:
        # Equal-luminance saturated red vs green collapses under Deuteranopia
        bad_bible = {
            "palette_roles": {
                "hero_focal_accent": "#4E9A46",
                "enemy_threat": ["#C75B39"],
                "backdrop_base": "#18202C",
            }
        }
        bad_res = audit_colorblind_palette_and_frame(art_bible=bad_bible)
        self.assertFalse(bad_res["cvd_ok"])
        self.assertTrue(
            any("HODENT_COLORBLIND_ROLE_COLLISION" in iss for iss in bad_res["issues"]),
            f"Expected HODENT_COLORBLIND_ROLE_COLLISION, got: {bad_res}",
        )
        self.assertEqual(len(bad_res["role_audits"]), 1)
        self.assertTrue(bad_res["role_audits"][0]["collision"])

        # Luminance-separated hero (bright ivory) vs enemy (deep crimson / vivid amber) passes CVD
        good_bible = {
            "palette_roles": {
                "hero_focal_accent": "#F2F4F8",
                "enemy_threat": ["#A61C28", "#FF7A18"],
                "backdrop_base": "#121826",
            }
        }
        good_res = audit_colorblind_palette_and_frame(art_bible=good_bible)
        self.assertTrue(good_res["cvd_ok"], f"Expected luminance-separated palette to pass: {good_res}")
        self.assertEqual(good_res["issues"], [])
        self.assertEqual(len(good_res["role_audits"]), 2)

    def test_hodent_cvd_frame_flat_value_red_green_vs_high_value_pass(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            td = Path(tmp)
            # Equal-luminance red-green confusion-axis frame (low L_span, high original chroma, low CVD chroma retention)
            flat_rg = np.zeros((135, 240, 3), dtype=np.uint8)
            flat_rg[:, :120] = [208, 76, 122]
            flat_rg[:, 120:] = [52, 146, 122]
            flat_path = _save_rgb_png(td / "flat_rg.png", flat_rg)

            bad_res = audit_colorblind_palette_and_frame(screenshot_path=flat_path)
            self.assertFalse(bad_res["cvd_ok"], f"Expected flat red-green frame to fail: {bad_res}")
            self.assertTrue(
                any("HODENT_COLORBLIND_RED_GREEN_FLAT_VALUE" in w for w in bad_res["warnings"]),
                f"Expected flat-value warning, got: {bad_res}",
            )
            self.assertTrue(
                any("HODENT_COLORBLIND_RED_GREEN_FLAT_VALUE" in i for i in bad_res["issues"]),
                f"Expected flat-value issue when L_span < 0.12, got: {bad_res}",
            )

            # High luminance contrast + blue-yellow axis passes cleanly
            clear_img = np.zeros((135, 240, 3), dtype=np.uint8)
            clear_img[:, :120] = [20, 42, 92]
            clear_img[:, 120:] = [245, 212, 72]
            clear_path = _save_rgb_png(td / "clear_by.png", clear_img)

            good_res = audit_colorblind_palette_and_frame(screenshot_path=clear_path)
            self.assertTrue(good_res["cvd_ok"], f"Expected clear blue-yellow frame to pass: {good_res}")
            self.assertEqual(good_res["warnings"], [])
            self.assertGreater(good_res["luminance_span_okL"], 0.30)

    def test_block_perimeter_bright_yellow_fixation_hijack_vs_quiet_perimeter(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            td = Path(tmp)
            # Outer perimeter flooded with bright high-chroma yellow around a dark/mid center
            hijack = np.full((135, 240, 3), [255, 240, 20], dtype=np.uint8)
            hijack[32:108, 48:192] = [28, 42, 68]
            hijack[55:85, 100:140] = [90, 125, 165]
            hijack_path = _save_rgb_png(td / "perimeter_yellow.png", hijack)

            bad = audit_block_color_value_hierarchy(hijack_path)
            self.assertGreaterEqual(bad["perimeter_bright_yellow_ratio"], 0.06)
            self.assertTrue(
                any("BLOCK_PERIMETER_YELLOW_FIXATION_HIJACK" in w for w in bad["warnings"]),
                f"Expected BLOCK_PERIMETER_YELLOW_FIXATION_HIJACK warning, got: {bad}",
            )

            # Quiet dark blue perimeter + bright focal center passes without warning
            clean = np.full((135, 240, 3), [18, 28, 48], dtype=np.uint8)
            clean[45:95, 85:155] = [246, 242, 224]
            clean_path = _save_rgb_png(td / "quiet_perimeter.png", clean)

            good = audit_block_color_value_hierarchy(clean_path)
            self.assertTrue(good["color_value_ok"])
            self.assertEqual(good["warnings"], [])
            self.assertLess(good["perimeter_bright_yellow_ratio"], 0.01)

    def test_block_intensity_arc_and_eye_trace_quadrant_jumps(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            td = Path(tmp)

            # Shot A (low intensity: calm muted dark-blue)
            calm = np.full((135, 240, 3), [36, 44, 58], dtype=np.uint8)
            calm[50:80, 95:145] = [64, 74, 90]
            p_calm = _save_rgb_png(td / "02_open.png", calm)

            # Shot B (medium intensity: sharper midtone contrast & color)
            mid = np.full((135, 240, 3), [24, 34, 56], dtype=np.uint8)
            mid[40:100, 60:180] = [120, 150, 190]
            mid[55:85, 100:140] = [215, 145, 55]
            p_mid = _save_rgb_png(td / "03_mid.png", mid)

            # Shot C (high intensity climax: crisp checkerboard high edges + vivid chroma + full value span)
            climax = np.full((135, 240, 3), [10, 12, 22], dtype=np.uint8)
            for y in range(16, 130, 6):
                for x in range(10, 230, 6):
                    if ((y // 6) + (x // 6)) % 2 == 0:
                        climax[y : y + 3, x : x + 3] = [255, 210, 30]
                    else:
                        climax[y : y + 3, x : x + 3] = [255, 45, 95]
            p_climax = _save_rgb_png(td / "04_climax.png", climax)

            # Rising arc passes
            rising = audit_block_intensity_and_eye_trace([p_calm, p_mid, p_climax])
            self.assertTrue(rising["intensity_arc_ok"], f"Expected rising arc to pass: {rising}")
            self.assertFalse(rising["premature_climax_detected"])
            self.assertLess(rising["intensities"][0], rising["intensities"][-1])

            # Premature climax (high-intensity open -> flat dull ending) triggers warning
            premature = audit_block_intensity_and_eye_trace([p_climax, p_mid, p_calm])
            self.assertFalse(premature["intensity_arc_ok"])
            self.assertTrue(premature["premature_climax_detected"])
            self.assertTrue(
                any("BLOCK_PREMATURE_VISUAL_CLIMAX" in w for w in premature["warnings"]),
                f"Expected BLOCK_PREMATURE_VISUAL_CLIMAX warning, got: {premature}",
            )

            # 3x3 Eye-Trace quadrant jump: top-left (0,0) -> bottom-right (2,2) => Manhattan jump = 4
            q_tl = np.full((135, 240, 3), [40, 44, 52], dtype=np.uint8)
            q_tl[16:48, 10:70] = [12, 12, 16]
            q_tl[20:42, 20:60] = [250, 250, 252]
            p_tl = _save_rgb_png(td / "05_tl.png", q_tl)

            q_br = np.full((135, 240, 3), [40, 44, 52], dtype=np.uint8)
            q_br[96:130, 170:232] = [12, 12, 16]
            q_br[102:124, 180:222] = [250, 250, 252]
            p_br = _save_rgb_png(td / "06_br.png", q_br)

            trace = audit_block_intensity_and_eye_trace([p_tl, p_br])
            self.assertEqual(trace["eye_trace_quadrants"], [[0, 0], [2, 2]])
            self.assertEqual(trace["eye_trace_max_quadrant_jump"], 4)

            # Non-breaking wiring inside audit_block_visual_separation
            vis = audit_block_visual_separation([p_calm, p_mid, p_climax])
            self.assertIn("block_intensity_and_eye_trace", vis)
            self.assertEqual(len(vis["block_intensity_and_eye_trace"]["intensities"]), 3)

    def test_schell_fractal_interest_curve_tail_decay_vs_rising_sawtooth(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            td = Path(tmp)
            # Anticlimactic tail decay: [20, 12, 8, 6, 4, 3, 2, 1]
            decay_dir = td / "decay_proj"
            decay_dir.mkdir()
            (decay_dir / "SPACE_TIME_LOCK.json").write_text(
                json.dumps({"wave_density_curve": [20, 12, 8, 6, 4, 3, 2, 1]}),
                encoding="utf-8",
            )
            decay_res = audit_onboarding_and_sawtooth_pacing(decay_dir, [])
            self.assertEqual(decay_res["density_8_bins"], [20, 12, 8, 6, 4, 3, 2, 1])
            self.assertTrue(decay_res["fractal_interest_curve"]["tail_collapse"])
            self.assertFalse(decay_res["fractal_interest_curve"]["climax_in_second_half"])
            self.assertTrue(
                any("SCHELL_ANTICLIMACTIC_TAIL_DECAY" in w for w in decay_res["warnings"]),
                f"Expected SCHELL_ANTICLIMACTIC_TAIL_DECAY warning, got: {decay_res}",
            )

            # Rising sawtooth climax: gentle intro -> tension/release -> late climax
            rise_dir = td / "rise_proj"
            rise_dir.mkdir()
            (rise_dir / "SPACE_TIME_LOCK.json").write_text(
                json.dumps({"wave_density_curve": [4, 7, 5, 10, 8, 14, 11, 20]}),
                encoding="utf-8",
            )
            rise_res = audit_onboarding_and_sawtooth_pacing(rise_dir, [])
            self.assertTrue(rise_res["pacing_ok"], f"Expected rising sawtooth to pass: {rise_res}")
            self.assertFalse(rise_res["fractal_interest_curve"]["tail_collapse"])
            self.assertTrue(rise_res["fractal_interest_curve"]["climax_in_second_half"])
            self.assertEqual(rise_res["warnings"], [])

    def test_ux_audio_a11y_gate_book_fidelity_signals(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            td = Path(tmp)

            rich_js = td / "rich.js"
            rich_js.write_text(
                """
                const bgm = createAdaptiveBgmEngine();
                bgm.setIntensity(0.6);
                bgm.setMidrangeCarveDb(-4.5);
                bgm.scheduleOnNextBeat(() => {});
                const ob = createContextualOnboarding();
                ob.setNarrativeActive(true);
                ob.markDone('move');
                function setKeyBindings(map) { return map; }
                function toggleMute() {}
                function togglePause() {}
                const prefersReducedMotion = false;
                function emitNegativeFeedback() {}
                """,
                encoding="utf-8",
            )
            res_rich = audit_ux_audio_a11y_v58([rich_js], enforce_strict=True)
            self.assertTrue(res_rich["ux_a11y_ok"])
            sig = res_rich["book_fidelity_signals"]
            self.assertTrue(sig["has_rebindable_controls"])
            self.assertTrue(sig["has_subtractive_eq_or_lifo_mix"])
            self.assertTrue(sig["has_dual_task_narrative_guard"])
            self.assertTrue(sig["has_beat_quantized_events"])

            alt_js = td / "alt.js"
            alt_js.write_text(
                """
                InputMap.action_add_event('jump');
                const stack = createMixSnapshotStack();
                let dialogueActive = false;
                const nextMs = getNextBeatMs(120);
                """,
                encoding="utf-8",
            )
            res_alt = audit_ux_audio_a11y_v58([alt_js], enforce_strict=False)
            sig_alt = res_alt["book_fidelity_signals"]
            self.assertTrue(sig_alt["has_rebindable_controls"])
            self.assertTrue(sig_alt["has_subtractive_eq_or_lifo_mix"])
            self.assertTrue(sig_alt["has_dual_task_narrative_guard"])
            self.assertTrue(sig_alt["has_beat_quantized_events"])

            bare_js = td / "bare.js"
            bare_js.write_text("console.log('minimal game');\n", encoding="utf-8")
            res_bare = audit_ux_audio_a11y_v58([bare_js], enforce_strict=False)
            self.assertTrue(res_bare["ux_a11y_ok"])
            self.assertEqual(
                res_bare["book_fidelity_signals"],
                {
                    "has_rebindable_controls": False,
                    "has_subtractive_eq_or_lifo_mix": False,
                    "has_dual_task_narrative_guard": False,
                    "has_beat_quantized_events": False,
                },
            )


if __name__ == "__main__":
    unittest.main()
