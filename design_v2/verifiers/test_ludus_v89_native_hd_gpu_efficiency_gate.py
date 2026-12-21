#!/usr/bin/env python3
"""
LUDUS-HARNESS v8.9 — Regression & Anti-Goodhart Tests for
`NATIVE-HD-GPU-EFFICIENCY-01` (`evaluate_native_hd_gpu_efficiency`
and CLI `--mode native-hd-gpu` in `verifiers/viewport_adaptation_gate.py`).
"""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Any, Dict

VERIFIERS_DIR = Path(__file__).resolve().parent
if str(VERIFIERS_DIR) not in sys.path:
    sys.path.insert(0, str(VERIFIERS_DIR))

from viewport_adaptation_gate import (
    DEFAULT_MOBILE_ZOOM_PERF_THRESHOLDS,
    NATIVE_HD_GPU_GATE_ID,
    evaluate_mobile_zoom_lock_and_perf_budget,
    evaluate_native_hd_gpu_efficiency,
)


def _make_healthy_native_hd_telemetry(*, with_vault: bool = False) -> Dict[str, Any]:
    tel: Dict[str, Any] = {
        "scene_width": 1280,
        "scene_height": 720,
        "main_pass_draw_calls": 78,
        "shadow_pass_draw_calls": 92,
        "continuous_cpu_vbo_uploads": 1,
        "backdrop_filter_overlays": 0,
        "canvas2d_shadow_blur_calls": 0,
    }
    if with_vault:
        tel["vault_eager_full_atlas_fetches"] = 1
        tel["vault_initial_transfer_mb"] = 3.2
    return tel


class TestNativeHdGpuEfficiencyGate(unittest.TestCase):
    # ---- 1. Positive: 1280x720 Native-HD batched GPU telemetry passes (with and without Vault) ----
    def test_healthy_native_hd_telemetry_passes(self) -> None:
        res = evaluate_native_hd_gpu_efficiency(_make_healthy_native_hd_telemetry(with_vault=False))
        self.assertEqual(res["gate"], NATIVE_HD_GPU_GATE_ID)
        self.assertTrue(res["passed"], f"Expected healthy Native-HD telemetry to pass, got: {res}")
        self.assertEqual(res["violations"], [])
        self.assertEqual(res["metrics"]["scene_short_edge_px"], 720)
        self.assertEqual(res["metrics"]["scene_pixels"], 921_600)
        self.assertEqual(res["metrics"]["main_pass_draw_calls"], 78)
        self.assertEqual(res["metrics"]["shadow_pass_draw_calls"], 92)
        self.assertFalse(res["metrics"]["vault_metrics_audited"])

        res_vault = evaluate_native_hd_gpu_efficiency(
            _make_healthy_native_hd_telemetry(with_vault=True), require_vault_metrics=True
        )
        self.assertTrue(res_vault["passed"], f"Expected healthy Native-HD + Vault telemetry to pass, got: {res_vault}")
        self.assertTrue(res_vault["metrics"]["vault_metrics_audited"])
        self.assertEqual(res_vault["metrics"]["vault_eager_full_atlas_fetches"], 1)
        self.assertAlmostEqual(res_vault["metrics"]["vault_initial_transfer_mb"], 3.2, places=3)

    # ---- 2. Positive: True Full-HD Retina mobile (1920x1080 = 2,073,600 px) permitted; 4K rejected ----
    def test_zoom_perf_permits_native_hd_mobile_resolution(self) -> None:
        self.assertGreaterEqual(DEFAULT_MOBILE_ZOOM_PERF_THRESHOLDS["max_mobile_scene_pixels"], 2_350_000.0)
        tel = {
            "viewport_meta_locks_scale": True,
            "touch_action_locked": True,
            "double_tap_zoom_blocked": True,
            "has_reset_view_control": True,
            "visual_viewport_scale": 1.0,
            "mobile_scene_pixels": 2_073_600,  # 1920x1080 Full-HD Retina
            "planar_reflection_pixel_ratio": 0.25,
            "volumetric_pixel_ratio": 0.16,
        }
        res = evaluate_mobile_zoom_lock_and_perf_budget(tel)
        self.assertTrue(res["passed"], f"Expected 1920x1080 Full-HD Retina mobile to pass zoom-perf, got: {res}")

        tel_4k = dict(tel)
        tel_4k["mobile_scene_pixels"] = 8_294_400  # 3840x2160 unthrottled 4K > 2,350,000
        res_4k = evaluate_mobile_zoom_lock_and_perf_budget(tel_4k)
        self.assertFalse(res_4k["passed"])
        self.assertIn("MOBILE_SCENE_PIXEL_BUDGET_EXCEEDED", " ".join(res_4k["violations"]))

    # ---- 3. Negative: 960x540 blurry mobile downgrade MUST FAIL with SUB_HD_BLURRY_RESOLUTION ----
    def test_rejects_960x540_blurry_sub_hd_downgrade(self) -> None:
        blurry = _make_healthy_native_hd_telemetry()
        blurry["scene_width"] = 960
        blurry["scene_height"] = 540
        res = evaluate_native_hd_gpu_efficiency(blurry)
        self.assertFalse(res["passed"])
        joined = " ".join(res["violations"])
        self.assertIn("SUB_HD_BLURRY_RESOLUTION", joined)
        self.assertEqual(res["metrics"]["scene_short_edge_px"], 540)
        self.assertEqual(res["metrics"]["scene_pixels"], 518_400)

    # ---- 4. Full-HD 1920x1080 PASSES; Unthrottled 4K (> 2,350,000 px) MUST FAIL ----
    def test_rejects_unbounded_overdraw_pixels(self) -> None:
        full_hd = _make_healthy_native_hd_telemetry()
        full_hd["scene_width"] = 1920
        full_hd["scene_height"] = 1080  # 2,073,600 <= 2,350,000 -> PASS
        res_fhd = evaluate_native_hd_gpu_efficiency(full_hd)
        self.assertTrue(res_fhd["passed"], f"Expected Full-HD 1920x1080 to pass Native-HD gate, got: {res_fhd}")
        self.assertEqual(res_fhd["metrics"]["scene_pixels"], 2_073_600)

        overdraw = _make_healthy_native_hd_telemetry()
        overdraw["scene_width"] = 3840
        overdraw["scene_height"] = 2160  # 8,294,400 > 2,350,000 -> FAIL
        res = evaluate_native_hd_gpu_efficiency(overdraw)
        self.assertFalse(res["passed"])
        self.assertIn("UNBOUNDED_OVERDRAW_PIXELS", " ".join(res["violations"]))

    # ---- 5. Draw-call boundary headroom (128/148 PASS; 135/155 FAIL) ----
    def test_rejects_unbatched_main_and_shadow_draw_calls(self) -> None:
        headroom = _make_healthy_native_hd_telemetry()
        headroom["main_pass_draw_calls"] = 128
        headroom["shadow_pass_draw_calls"] = 148
        res_ok = evaluate_native_hd_gpu_efficiency(headroom)
        self.assertTrue(res_ok["passed"], f"Expected 128/148 draw calls to pass v8.11 budget, got: {res_ok}")

        unbatched = _make_healthy_native_hd_telemetry()
        unbatched["main_pass_draw_calls"] = 135
        unbatched["shadow_pass_draw_calls"] = 155
        res = evaluate_native_hd_gpu_efficiency(unbatched)
        self.assertFalse(res["passed"])
        joined = " ".join(res["violations"])
        self.assertIn("UNBATCHED_MAIN_PASS_DRAW_CALLS", joined)
        self.assertIn("UNBATCHED_SHADOW_PASS_DRAW_CALLS", joined)

    # ---- 6. Negative: Continuous CPU VBO thrash MUST FAIL ----
    def test_rejects_continuous_cpu_vbo_thrash(self) -> None:
        thrash = _make_healthy_native_hd_telemetry()
        thrash["continuous_cpu_vbo_uploads"] = 5
        res = evaluate_native_hd_gpu_efficiency(thrash)
        self.assertFalse(res["passed"])
        self.assertIn("CONTINUOUS_CPU_VBO_THRASH", " ".join(res["violations"]))

    # ---- 7. Negative: DOM backdrop-filter blur and Canvas2D shadowBlur stalls MUST FAIL ----
    def test_rejects_backdrop_filter_and_canvas2d_shadow_blur(self) -> None:
        stalled = _make_healthy_native_hd_telemetry()
        stalled["backdrop_filter_overlays"] = 2
        stalled["canvas2d_shadow_blur_calls"] = 4
        res = evaluate_native_hd_gpu_efficiency(stalled)
        self.assertFalse(res["passed"])
        joined = " ".join(res["violations"])
        self.assertIn("DOM_BACKDROP_FILTER_BLUR_OVERHEAD", joined)
        self.assertIn("CANVAS2D_SHADOW_BLUR_STALL", joined)

    # ---- 8. Negative: Vault eager atlas fetches & transfer MB bloat with require_vault_metrics=True ----
    def test_rejects_vault_stampede_and_missing_required_vault_metrics(self) -> None:
        bloated = _make_healthy_native_hd_telemetry()
        bloated["vault_eager_full_atlas_fetches"] = 22
        bloated["vault_initial_transfer_mb"] = 42.0
        res = evaluate_native_hd_gpu_efficiency(bloated, require_vault_metrics=True)
        self.assertFalse(res["passed"])
        joined = " ".join(res["violations"])
        self.assertIn("VAULT_EAGER_ATLAS_FETCH_EXCEEDED", joined)
        self.assertIn("VAULT_INITIAL_TRANSFER_EXCEEDED", joined)

        missing_vault = evaluate_native_hd_gpu_efficiency(
            _make_healthy_native_hd_telemetry(with_vault=False), require_vault_metrics=True
        )
        self.assertFalse(missing_vault["passed"])
        joined_missing = " ".join(missing_vault["violations"])
        self.assertIn("NATIVE_HD_GPU_MISSING_VAULT_EAGER_ATLAS_FETCHES", joined_missing)
        self.assertIn("NATIVE_HD_GPU_MISSING_VAULT_INITIAL_TRANSFER_MB", joined_missing)

    # ---- 9. Negative: Empty/invalid telemetry cannot vacuously pass ----
    def test_rejects_empty_and_invalid_telemetry(self) -> None:
        res_empty = evaluate_native_hd_gpu_efficiency({})
        self.assertFalse(res_empty["passed"])
        self.assertGreaterEqual(len(res_empty["violations"]), 7)

        res_bad = evaluate_native_hd_gpu_efficiency("invalid")  # type: ignore[arg-type]
        self.assertFalse(res_bad["passed"])
        self.assertIn("NATIVE_HD_GPU_INVALID_TELEMETRY", res_bad["violations"])

    # ---- 10. CLI subprocess end-to-end (--mode native-hd-gpu --require-vault-metrics) ----
    def test_cli_subprocess_native_hd_gpu_mode(self) -> None:
        gate_script = VERIFIERS_DIR / "viewport_adaptation_gate.py"
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            pass_json = root / "pass_tel.json"
            fail_json = root / "fail_tel.json"
            out_json = root / "report.json"

            pass_json.write_text(json.dumps(_make_healthy_native_hd_telemetry(with_vault=True)), encoding="utf-8")
            bad_tel = _make_healthy_native_hd_telemetry(with_vault=True)
            bad_tel["scene_width"] = 960
            bad_tel["scene_height"] = 540
            fail_json.write_text(json.dumps(bad_tel), encoding="utf-8")

            proc_pass = subprocess.run(
                [
                    sys.executable,
                    str(gate_script),
                    "--mode",
                    "native-hd-gpu",
                    "--require-vault-metrics",
                    "--telemetry-json",
                    str(pass_json),
                    "--json-out",
                    str(out_json),
                ],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(proc_pass.returncode, 0, proc_pass.stderr)
            self.assertTrue(out_json.is_file())
            saved = json.loads(out_json.read_text(encoding="utf-8"))
            self.assertTrue(saved["passed"])
            self.assertEqual(saved["gate"], NATIVE_HD_GPU_GATE_ID)

            proc_fail = subprocess.run(
                [
                    sys.executable,
                    str(gate_script),
                    "--mode",
                    "native-hd-gpu",
                    "--require-vault-metrics",
                    "--telemetry-json",
                    str(fail_json),
                ],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(proc_fail.returncode, 1)
            fail_rep = json.loads(proc_fail.stdout)
            self.assertFalse(fail_rep["passed"])
            self.assertIn("SUB_HD_BLURRY_RESOLUTION", " ".join(fail_rep["violations"]))

    # ---- 11. Real-Time 3D GLB Actor Gate (--require-3d-actors API + CLI + backward compat) ----
    def test_require_3d_actors_gate_api_and_cli(self) -> None:
        ok_3d = _make_healthy_native_hd_telemetry()
        ok_3d["scene_width"] = 1920
        ok_3d["scene_height"] = 1080
        ok_3d["main_pass_draw_calls"] = 128
        ok_3d["shadow_pass_draw_calls"] = 148
        ok_3d["actor_render_mode"] = "realtime_3d_glb"
        ok_3d["actor_mesh_triangles"] = 2800
        res_ok = evaluate_native_hd_gpu_efficiency(ok_3d, require_3d_actors=True)
        self.assertTrue(res_ok["passed"], f"Expected valid 3D GLB actor telemetry to pass, got: {res_ok}")
        self.assertTrue(res_ok["metrics"]["actors_3d_audited"])
        self.assertEqual(res_ok["metrics"]["actor_render_mode"], "realtime_3d_glb")
        self.assertEqual(res_ok["metrics"]["actor_mesh_triangles"], 2800)

        # CamelCase keys also accepted
        ok_camel = _make_healthy_native_hd_telemetry()
        ok_camel["actorRenderMode"] = "realtime_3d_glb"
        ok_camel["actorMeshTriangles"] = 3400
        res_camel = evaluate_native_hd_gpu_efficiency(ok_camel, require_3d_actors=True)
        self.assertTrue(res_camel["passed"], f"Expected camelCase 3D actor telemetry to pass, got: {res_camel}")

        # Negative: pixel_sprite fallback fails with NON_3D_SPRITE_ACTOR_FALLBACK
        sprite_fallback = _make_healthy_native_hd_telemetry()
        sprite_fallback["actor_render_mode"] = "pixel_sprite"
        sprite_fallback["actor_mesh_triangles"] = 2800
        res_sprite = evaluate_native_hd_gpu_efficiency(sprite_fallback, require_3d_actors=True)
        self.assertFalse(res_sprite["passed"])
        self.assertIn("NON_3D_SPRITE_ACTOR_FALLBACK", " ".join(res_sprite["violations"]))
        self.assertNotIn("DEGENERATE_3D_ACTOR_GEOMETRY", " ".join(res_sprite["violations"]))

        # Negative: missing actor_render_mode and actor_mesh_triangles fails both codes
        missing_3d = _make_healthy_native_hd_telemetry()
        res_missing = evaluate_native_hd_gpu_efficiency(missing_3d, require_3d_actors=True)
        self.assertFalse(res_missing["passed"])
        joined_missing = " ".join(res_missing["violations"])
        self.assertIn("NON_3D_SPRITE_ACTOR_FALLBACK", joined_missing)
        self.assertIn("DEGENERATE_3D_ACTOR_GEOMETRY", joined_missing)

        # Negative: degenerate triangle count (< 500) or non-numeric fails with DEGENERATE_3D_ACTOR_GEOMETRY
        low_tris = _make_healthy_native_hd_telemetry()
        low_tris["actor_render_mode"] = "realtime_3d_glb"
        low_tris["actor_mesh_triangles"] = 120
        res_low = evaluate_native_hd_gpu_efficiency(low_tris, require_3d_actors=True)
        self.assertFalse(res_low["passed"])
        self.assertIn("DEGENERATE_3D_ACTOR_GEOMETRY", " ".join(res_low["violations"]))
        self.assertNotIn("NON_3D_SPRITE_ACTOR_FALLBACK", " ".join(res_low["violations"]))

        bad_tris = _make_healthy_native_hd_telemetry()
        bad_tris["actor_render_mode"] = "realtime_3d_glb"
        bad_tris["actor_mesh_triangles"] = "not_a_number"
        res_bad_tris = evaluate_native_hd_gpu_efficiency(bad_tris, require_3d_actors=True)
        self.assertFalse(res_bad_tris["passed"])
        self.assertIn("DEGENERATE_3D_ACTOR_GEOMETRY", " ".join(res_bad_tris["violations"]))

        # Backward compatibility: require_3d_actors=False allows legacy 2D sprite payloads
        legacy_2d = _make_healthy_native_hd_telemetry()
        legacy_2d["actor_render_mode"] = "pixel_sprite"
        legacy_2d["actor_mesh_triangles"] = 0
        res_legacy = evaluate_native_hd_gpu_efficiency(legacy_2d, require_3d_actors=False)
        self.assertTrue(res_legacy["passed"], f"Expected legacy 2D payload to pass when require_3d_actors=False: {res_legacy}")
        self.assertFalse(res_legacy["metrics"]["actors_3d_audited"])

        # CLI subprocess end-to-end (--mode native-hd-gpu --require-3d-actors)
        gate_script = VERIFIERS_DIR / "viewport_adaptation_gate.py"
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            ok_p = root / "ok_3d.json"
            sprite_p = root / "sprite.json"
            degen_p = root / "degen.json"
            ok_p.write_text(json.dumps(ok_3d), encoding="utf-8")
            sprite_p.write_text(json.dumps(sprite_fallback), encoding="utf-8")
            degen_p.write_text(json.dumps(low_tris), encoding="utf-8")

            p_ok = subprocess.run(
                [sys.executable, str(gate_script), "--mode", "native-hd-gpu", "--require-3d-actors", "--telemetry-json", str(ok_p)],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(p_ok.returncode, 0, p_ok.stderr)
            self.assertTrue(json.loads(p_ok.stdout)["passed"])

            p_sprite = subprocess.run(
                [sys.executable, str(gate_script), "--mode", "native-hd-gpu", "--require-3d-actors", "--telemetry-json", str(sprite_p)],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(p_sprite.returncode, 1)
            self.assertIn("NON_3D_SPRITE_ACTOR_FALLBACK", " ".join(json.loads(p_sprite.stdout)["violations"]))

            p_degen = subprocess.run(
                [sys.executable, str(gate_script), "--mode", "native-hd-gpu", "--require-3d-actors", "--telemetry-json", str(degen_p)],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(p_degen.returncode, 1)
            self.assertIn("DEGENERATE_3D_ACTOR_GEOMETRY", " ".join(json.loads(p_degen.stdout)["violations"]))


if __name__ == "__main__":
    unittest.main()
