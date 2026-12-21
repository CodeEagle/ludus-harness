#!/usr/bin/env python3
"""
LUDUS-HARNESS v8.8 — Regression & Anti-Goodhart Tests for
`MOBILE-TBDR-AND-INSTANT-OPEN-01` (`evaluate_mobile_tbdr_and_instant_open_budget`
and CLI `--mode mobile-tbdr-boot` in `verifiers/viewport_adaptation_gate.py`).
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
    DEFAULT_MOBILE_TBDR_BOOT_THRESHOLDS,
    MOBILE_TBDR_BOOT_GATE_ID,
    evaluate_mobile_tbdr_and_instant_open_budget,
    main as gate_cli_main,
)


def _make_healthy_game_only_tbdr_telemetry() -> Dict[str, Any]:
    return {
        "mobile_scene_pixels": 518_400,  # 960x540
        "post_fbo_passes": 13,
        "per_frame_mipgen_rts": 0,
        "live_scene_renders_per_frame": 3.0,
        "backdrop_filter_overlays": 0,
        "canvas2d_shadow_blur_calls": 0,
    }


def _make_healthy_camel_case_full_telemetry() -> Dict[str, Any]:
    return {
        "mobileScenePixels": 460_800,  # 960x480
        "postFboPasses": 12,
        "perFrameMipgenRts": 0,
        "liveSceneRendersPerFrame": 2.5,
        "backdropFilterOverlays": 0,
        "canvas2dShadowBlurCalls": 0,
        "vaultEagerFullAtlasFetches": 1,
        "vaultInitialTransferMb": 3.85,
    }


class TestMobileTbdrAndInstantOpenGate(unittest.TestCase):
    # ---- 1. Positive: Healthy game-only mobile TBDR payload (snake_case) ----
    def test_healthy_game_only_tbdr_telemetry_passes(self) -> None:
        res = evaluate_mobile_tbdr_and_instant_open_budget(_make_healthy_game_only_tbdr_telemetry())
        self.assertEqual(res["gate"], MOBILE_TBDR_BOOT_GATE_ID)
        self.assertTrue(res["passed"], f"Expected healthy TBDR telemetry to pass, got: {res}")
        self.assertEqual(res["violations"], [])
        self.assertEqual(res["metrics"]["mobile_scene_pixels"], 518_400)
        self.assertEqual(res["metrics"]["post_fbo_passes"], 13)
        self.assertEqual(res["metrics"]["per_frame_mipgen_rts"], 0)
        self.assertAlmostEqual(res["metrics"]["live_scene_renders_per_frame"], 3.0, places=4)
        self.assertEqual(res["metrics"]["backdrop_filter_overlays"], 0)
        self.assertEqual(res["metrics"]["canvas2d_shadow_blur_calls"], 0)
        self.assertFalse(res["metrics"]["vault_metrics_audited"])
        self.assertIsNone(res["metrics"]["vault_eager_full_atlas_fetches"])
        self.assertIsNone(res["metrics"]["vault_initial_transfer_mb"])

    # ---- 2. Positive: Healthy camelCase payload including vault instant-open metrics ----
    def test_healthy_camel_case_with_vault_metrics_passes(self) -> None:
        res = evaluate_mobile_tbdr_and_instant_open_budget(
            _make_healthy_camel_case_full_telemetry(), require_vault_metrics=True
        )
        self.assertTrue(res["passed"], f"Expected healthy camelCase full telemetry to pass, got: {res}")
        self.assertEqual(res["violations"], [])
        self.assertTrue(res["metrics"]["vault_metrics_audited"])
        self.assertEqual(res["metrics"]["vault_eager_full_atlas_fetches"], 1)
        self.assertAlmostEqual(res["metrics"]["vault_initial_transfer_mb"], 3.85, places=4)

    # ---- 3. Positive: Exact boundary thresholds pass cleanly ----
    def test_exact_boundary_thresholds_pass(self) -> None:
        boundary = {
            "mobile_scene_pixels": int(DEFAULT_MOBILE_TBDR_BOOT_THRESHOLDS["max_mobile_scene_pixels"]),
            "post_fbo_passes": int(DEFAULT_MOBILE_TBDR_BOOT_THRESHOLDS["max_post_fbo_passes"]),
            "per_frame_mipgen_rts": int(DEFAULT_MOBILE_TBDR_BOOT_THRESHOLDS["max_per_frame_mipgen_rts"]),
            "live_scene_renders_per_frame": DEFAULT_MOBILE_TBDR_BOOT_THRESHOLDS["max_live_scene_renders_per_frame"],
            "backdrop_filter_overlays": int(DEFAULT_MOBILE_TBDR_BOOT_THRESHOLDS["max_backdrop_filter_overlays"]),
            "canvas2d_shadow_blur_calls": int(DEFAULT_MOBILE_TBDR_BOOT_THRESHOLDS["max_canvas2d_shadow_blur_calls"]),
            "vault_eager_full_atlas_fetches": int(DEFAULT_MOBILE_TBDR_BOOT_THRESHOLDS["max_vault_eager_full_atlas_fetches"]),
            "vault_initial_transfer_mb": DEFAULT_MOBILE_TBDR_BOOT_THRESHOLDS["max_vault_initial_transfer_mb"],
        }
        res = evaluate_mobile_tbdr_and_instant_open_budget(boundary, require_vault_metrics=True)
        self.assertTrue(res["passed"], f"Expected exact boundary telemetry to pass, got: {res}")
        self.assertEqual(res["violations"], [])

    # ---- 4. Negative: Every core TBDR & compositor violation caught ----
    def test_rejects_all_core_tbdr_and_compositor_violations(self) -> None:
        bloated = {
            "mobile_scene_pixels": 921_600,  # 1280x720 > 560_000
            "post_fbo_passes": 19,  # > 14
            "per_frame_mipgen_rts": 2,  # > 0
            "live_scene_renders_per_frame": 6.0,  # > 3.5
            "backdrop_filter_overlays": 3,  # > 0
            "canvas2d_shadow_blur_calls": 5,  # > 0
        }
        res = evaluate_mobile_tbdr_and_instant_open_budget(bloated)
        self.assertFalse(res["passed"])
        joined = " ".join(res["violations"])
        self.assertIn("MOBILE_TBDR_SCENE_PIXELS_EXCEEDED", joined)
        self.assertIn("MOBILE_TBDR_POST_FBO_PASSES_EXCEEDED", joined)
        self.assertIn("MOBILE_TBDR_PER_FRAME_MIPGEN_EXCEEDED", joined)
        self.assertIn("MOBILE_TBDR_LIVE_SCENE_RENDERS_EXCEEDED", joined)
        self.assertIn("MOBILE_TBDR_BACKDROP_FILTER_OVERLAYS_EXCEEDED", joined)
        self.assertIn("MOBILE_TBDR_CANVAS2D_SHADOW_BLUR_EXCEEDED", joined)

    # ---- 5. Negative: Vault eager atlas fetch & transfer violations caught automatically when present ----
    def test_rejects_vault_instant_open_violations_when_present(self) -> None:
        tel = _make_healthy_game_only_tbdr_telemetry()
        tel["vault_eager_full_atlas_fetches"] = 18  # > 1
        tel["vault_initial_transfer_mb"] = 14.2  # > 6.0
        res = evaluate_mobile_tbdr_and_instant_open_budget(tel)
        self.assertFalse(res["passed"])
        joined = " ".join(res["violations"])
        self.assertIn("MOBILE_TBDR_VAULT_EAGER_ATLAS_FETCHES_EXCEEDED", joined)
        self.assertIn("MOBILE_TBDR_VAULT_INITIAL_TRANSFER_EXCEEDED", joined)
        self.assertTrue(res["metrics"]["vault_metrics_audited"])

    # ---- 6. Negative: Missing vault metrics fail when require_vault_metrics=True (or via payload flag) ----
    def test_rejects_missing_vault_metrics_when_required(self) -> None:
        res_kw = evaluate_mobile_tbdr_and_instant_open_budget(
            _make_healthy_game_only_tbdr_telemetry(), require_vault_metrics=True
        )
        self.assertFalse(res_kw["passed"])
        joined = " ".join(res_kw["violations"])
        self.assertIn("MOBILE_TBDR_MISSING_VAULT_EAGER_ATLAS_FETCHES", joined)
        self.assertIn("MOBILE_TBDR_MISSING_VAULT_INITIAL_TRANSFER_MB", joined)

        tel_flag = _make_healthy_game_only_tbdr_telemetry()
        tel_flag["requireVaultMetrics"] = True
        res_flag = evaluate_mobile_tbdr_and_instant_open_budget(tel_flag)
        self.assertFalse(res_flag["passed"])
        self.assertEqual(len(res_flag["violations"]), 2)

    # ---- 7. Negative: Empty / non-dict / invalid non-positive telemetry cannot vacuously pass ----
    def test_rejects_empty_and_invalid_telemetry(self) -> None:
        res_empty = evaluate_mobile_tbdr_and_instant_open_budget({})
        self.assertFalse(res_empty["passed"])
        joined = " ".join(res_empty["violations"])
        self.assertIn("MOBILE_TBDR_MISSING_SCENE_PIXELS", joined)
        self.assertIn("MOBILE_TBDR_MISSING_POST_FBO_PASSES", joined)
        self.assertIn("MOBILE_TBDR_MISSING_PER_FRAME_MIPGEN_RTS", joined)
        self.assertIn("MOBILE_TBDR_MISSING_LIVE_SCENE_RENDERS", joined)
        self.assertIn("MOBILE_TBDR_MISSING_BACKDROP_FILTER_OVERLAYS", joined)
        self.assertIn("MOBILE_TBDR_MISSING_CANVAS2D_SHADOW_BLUR", joined)

        res_bad_type = evaluate_mobile_tbdr_and_instant_open_budget("not-a-dict")  # type: ignore[arg-type]
        self.assertFalse(res_bad_type["passed"])
        self.assertIn("MOBILE_TBDR_INVALID_TELEMETRY", res_bad_type["violations"])

        zero_bad = _make_healthy_game_only_tbdr_telemetry()
        zero_bad["mobile_scene_pixels"] = 0
        zero_bad["live_scene_renders_per_frame"] = 0.0
        res_zero = evaluate_mobile_tbdr_and_instant_open_budget(zero_bad)
        self.assertFalse(res_zero["passed"])
        joined_zero = " ".join(res_zero["violations"])
        self.assertIn("MOBILE_TBDR_INVALID_SCENE_PIXELS", joined_zero)
        self.assertIn("MOBILE_TBDR_INVALID_LIVE_SCENE_RENDERS", joined_zero)

    # ---- 8. Custom thresholds override works cleanly ----
    def test_custom_thresholds_override(self) -> None:
        tel = _make_healthy_game_only_tbdr_telemetry()
        tel["post_fbo_passes"] = 16
        res = evaluate_mobile_tbdr_and_instant_open_budget(tel, thresholds={"max_post_fbo_passes": 16.0})
        self.assertTrue(res["passed"])

    # ---- 9. CLI end-to-end (--mode mobile-tbdr-boot, --require-vault-metrics, --json-out) ----
    def test_cli_mobile_tbdr_boot_mode_end_to_end(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            pass_tel = root / "tbdr_pass.json"
            fail_tel = root / "tbdr_fail.json"
            out_p = root / "tbdr_report.json"

            pass_tel.write_text(json.dumps(_make_healthy_camel_case_full_telemetry()), encoding="utf-8")
            bad_payload = _make_healthy_game_only_tbdr_telemetry()
            bad_payload["per_frame_mipgen_rts"] = 1
            fail_tel.write_text(json.dumps(bad_payload), encoding="utf-8")

            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                rc_pass = gate_cli_main([
                    "--mode",
                    "mobile-tbdr-boot",
                    "--require-vault-metrics",
                    "--telemetry-json",
                    str(pass_tel),
                    "--json-out",
                    str(out_p),
                ])
            self.assertEqual(rc_pass, 0)
            self.assertTrue(out_p.is_file())
            saved = json.loads(out_p.read_text(encoding="utf-8"))
            self.assertTrue(saved["passed"])
            self.assertEqual(saved["gate"], MOBILE_TBDR_BOOT_GATE_ID)

            buf_fail = io.StringIO()
            with contextlib.redirect_stdout(buf_fail):
                rc_fail = gate_cli_main([
                    "--mode",
                    "mobile-tbdr-boot",
                    "--telemetry-json",
                    str(fail_tel),
                ])
            self.assertEqual(rc_fail, 1)
            fail_saved = json.loads(buf_fail.getvalue())
            self.assertFalse(fail_saved["passed"])
            self.assertIn("MOBILE_TBDR_PER_FRAME_MIPGEN_EXCEEDED", " ".join(fail_saved["violations"]))


if __name__ == "__main__":
    unittest.main()
