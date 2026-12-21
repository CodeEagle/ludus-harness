#!/usr/bin/env python3
"""
LUDUS-HARNESS v8.5 — Regression & Anti-Goodhart Tests for
`MOBILE-ZOOM-LOCK-AND-PERF-BUDGET-01` (`evaluate_mobile_zoom_lock_and_perf_budget`
and CLI `--mode zoom-perf` in `verifiers/viewport_adaptation_gate.py`).
"""
from __future__ import annotations

import contextlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Any, Dict

VERIFIERS_DIR = Path(__file__).resolve().parent
if str(VERIFIERS_DIR) not in sys.path:
    sys.path.insert(0, str(VERIFIERS_DIR))

from viewport_adaptation_gate import (
    MOBILE_ZOOM_PERF_GATE_ID,
    evaluate_mobile_zoom_lock_and_perf_budget,
    main as gate_cli_main,
)


def _make_healthy_mobile_telemetry() -> Dict[str, Any]:
    return {
        "viewport_meta_locks_scale": True,
        "touch_action_locked": True,
        "double_tap_zoom_blocked": True,
        "has_reset_view_control": True,
        "visual_viewport_scale": 1.0,
        "mobile_scene_pixels": 921_600,  # 1280x720
        "planar_reflection_pixel_ratio": 0.25,
        "volumetric_pixel_ratio": 0.16,
    }


class TestMobileZoomLockAndPerfBudgetGate(unittest.TestCase):
    # ---- 1. Positive: Locked mobile viewport + lean GPU render-target budgets pass ----
    def test_healthy_mobile_zoom_lock_and_gpu_budget_passes(self) -> None:
        res = evaluate_mobile_zoom_lock_and_perf_budget(_make_healthy_mobile_telemetry())
        self.assertEqual(res["gate"], MOBILE_ZOOM_PERF_GATE_ID)
        self.assertTrue(res["passed"], f"Expected healthy mobile telemetry to pass, got: {res}")
        self.assertEqual(res["violations"], [])
        self.assertEqual(res["metrics"]["mobile_scene_pixels"], 921_600)
        self.assertAlmostEqual(res["metrics"]["planar_reflection_pixel_ratio"], 0.25, places=4)
        self.assertAlmostEqual(res["metrics"]["volumetric_pixel_ratio"], 0.16, places=4)

    # ---- 2. Negative: Unlocked zoom / double-tap zoom / missing reset control / zoomed-in scale ----
    def test_rejects_broken_zoom_lock_and_zoomed_viewport(self) -> None:
        bad = {
            "viewport_meta_locks_scale": False,
            "touch_action_locked": False,
            "double_tap_zoom_blocked": False,
            "has_reset_view_control": False,
            "visual_viewport_scale": 1.65,
            "mobile_scene_pixels": 921_600,
            "planar_reflection_pixel_ratio": 0.25,
            "volumetric_pixel_ratio": 0.16,
        }
        res = evaluate_mobile_zoom_lock_and_perf_budget(bad)
        self.assertFalse(res["passed"])
        joined = " ".join(res["violations"])
        self.assertIn("MOBILE_ZOOM_META_NOT_LOCKED", joined)
        self.assertIn("MOBILE_TOUCH_ACTION_NOT_LOCKED", joined)
        self.assertIn("MOBILE_DOUBLE_TAP_ZOOM_UNBLOCKED", joined)
        self.assertIn("MOBILE_MISSING_RESET_VIEW_CONTROL", joined)
        self.assertIn("MOBILE_VIEWPORT_ZOOMED_IN", joined)

    # ---- 3. Negative: Oversized GPU scene / reflection / volumetric pixel budgets ----
    def test_rejects_oversized_gpu_pixel_budgets(self) -> None:
        bloated = _make_healthy_mobile_telemetry()
        bloated["mobile_scene_pixels"] = 8_294_400  # 3840x2160 4K on mobile -> > 2_350_000
        bloated["planar_reflection_pixel_ratio"] = 0.56
        bloated["volumetric_pixel_ratio"] = 0.28
        res = evaluate_mobile_zoom_lock_and_perf_budget(bloated)
        self.assertFalse(res["passed"])
        joined = " ".join(res["violations"])
        self.assertIn("MOBILE_SCENE_PIXEL_BUDGET_EXCEEDED", joined)
        self.assertIn("MOBILE_PLANAR_REFLECTION_BUDGET_EXCEEDED", joined)
        self.assertIn("MOBILE_VOLUMETRIC_BUDGET_EXCEEDED", joined)

    # ---- 4. Negative: Empty / missing telemetry cannot vacuously pass ----
    def test_rejects_empty_telemetry_no_vacuous_pass(self) -> None:
        res = evaluate_mobile_zoom_lock_and_perf_budget({})
        self.assertFalse(res["passed"])
        joined = " ".join(res["violations"])
        self.assertIn("MOBILE_MISSING_VISUAL_VIEWPORT_SCALE", joined)
        self.assertIn("MOBILE_MISSING_SCENE_PIXEL_BUDGET", joined)
        self.assertIn("MOBILE_MISSING_PLANAR_REFLECTION_RATIO", joined)
        self.assertIn("MOBILE_MISSING_VOLUMETRIC_RATIO", joined)

    # ---- 5. CLI end-to-end (--mode zoom-perf --telemetry-json + --json-out) ----
    def test_cli_zoom_perf_mode_end_to_end(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            tel_p = root / "mobile_tel.json"
            out_p = root / "zoom_perf_report.json"
            tel_p.write_text(json.dumps(_make_healthy_mobile_telemetry()), encoding="utf-8")

            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                rc = gate_cli_main([
                    "--mode",
                    "zoom-perf",
                    "--telemetry-json",
                    str(tel_p),
                    "--json-out",
                    str(out_p),
                ])
            self.assertEqual(rc, 0)
            self.assertTrue(out_p.is_file())
            saved = json.loads(out_p.read_text(encoding="utf-8"))
            self.assertTrue(saved["passed"])
            self.assertEqual(saved["gate"], MOBILE_ZOOM_PERF_GATE_ID)


if __name__ == "__main__":
    unittest.main()
