#!/usr/bin/env python3
"""
Regression suite for LUDUS-HARNESS v8.15:
  1. Modular `hd2d_godot_gate.py` orchestrator (<= 200 lines) + `hd2d_rules/` 5 domain modules
  2. `pyproject.toml` packaging metadata (`ludus-harness` + `ludus` console script)
  3. Unified `python3 -m ludus` CLI (`doctor --json`, `sync-godot-kits`, `--check` drift detection, pass-through)
"""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

VERIFIERS_DIR = Path(__file__).resolve().parent
REPO_ROOT = VERIFIERS_DIR.parent.parent

if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))
if str(VERIFIERS_DIR) not in sys.path:
    sys.path.insert(0, str(VERIFIERS_DIR))

import hd2d_godot_gate as gate  # noqa: E402
import hd2d_rules  # noqa: E402
import ludus  # noqa: E402


class TestLudusV815ModularGateAndCLI(unittest.TestCase):
    def test_hd2d_godot_gate_is_modular_and_concise(self) -> None:
        gate_path = VERIFIERS_DIR / "hd2d_godot_gate.py"
        line_count = len(gate_path.read_text(encoding="utf-8").splitlines())
        self.assertLessEqual(line_count, 200, f"hd2d_godot_gate.py should be <= 200 lines, got {line_count}")

        expected_modules = (
            "materials_and_pbr",
            "camera_and_cutaway",
            "combat_and_commercial",
            "actors_and_animation",
            "world_weather_and_safety",
        )
        for mod_name in expected_modules:
            self.assertTrue(hasattr(hd2d_rules, mod_name), f"hd2d_rules missing exported module {mod_name}")
            self.assertTrue(
                (VERIFIERS_DIR / "hd2d_rules" / f"{mod_name}.py").is_file(),
                f"Missing module file hd2d_rules/{mod_name}.py",
            )
        self.assertEqual(len(hd2d_rules.RULE_RUNNERS), 5)

    def test_audit_hd2d_godot_project_returns_all_expected_keys(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            proj = Path(td)
            (proj / "project.godot").write_text(
                '[rendering]\ntextures/canvas_textures/default_texture_filter=0\n'
                'textures/default_filters/anisotropic_filtering_level=3\n',
                encoding="utf-8",
            )
            (proj / "main.gd").write_text(
                'extends Node3D\n'
                'var pitch_degrees: float = -24.0\n'
                'var fov: float = 24.0\n'
                'var roughness := 0.96\n',
                encoding="utf-8",
            )
            res = gate.audit_hd2d_godot_project(proj)
            for key in (
                "hd2d_godot_ok",
                "godot_dir",
                "glb_assets_count",
                "gd_scripts_count",
                "shaders_count",
                "has_nearest_filter",
                "has_matte_roughness",
                "clay_sphere_tree_detected",
                "camera_pitch_deg",
                "camera_fov_deg",
                "has_tilt_shift_dof",
                "has_break_and_boost",
                "has_animated_actors",
                "has_adaptive_bgm",
                "has_3d_combat_juice",
                "has_zero_invisible_walls_physics",
                "has_mobile_touch_support",
                "has_dynamic_weather_system",
                "has_weather_ground_puddles",
                "has_day_night_cycle",
                "has_roof_cutaway_shader",
                "has_room_front_wall_cutaway",
                "has_mobile_thermal_gov",
                "party_scale_height_ratio",
                "issues",
                "warnings",
            ):
                self.assertIn(key, res, f"Missing audit result key: {key}")
            self.assertTrue(res["has_nearest_filter"])
            self.assertEqual(res["camera_pitch_deg"], [-24.0])
            self.assertEqual(res["camera_fov_deg"], [24.0])

    def test_pyproject_toml_metadata(self) -> None:
        pyproject_path = REPO_ROOT / "pyproject.toml"
        self.assertTrue(pyproject_path.is_file(), "pyproject.toml must exist at repo root")
        raw = pyproject_path.read_text(encoding="utf-8")
        try:
            import tomllib  # Python >= 3.11
        except ImportError:
            self.assertIn('name = "ludus-harness"', raw)
            self.assertIn('ludus = "ludus.cli:main"', raw)
            return

        data = tomllib.loads(raw)
        self.assertEqual(data["project"]["name"], "ludus-harness")
        self.assertEqual(data["project"]["version"], ludus.__version__)
        self.assertEqual(data["project"]["scripts"]["ludus"], "ludus.cli:main")
        self.assertIn("ludus*", data["tool"]["setuptools"]["packages"]["find"]["include"])

    def test_cli_doctor_json(self) -> None:
        proc = subprocess.run(
            [sys.executable, "-m", "ludus", "doctor", "--json"],
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, f"ludus doctor failed: {proc.stderr}\n{proc.stdout}")
        data = json.loads(proc.stdout)
        self.assertTrue(data["ok"])
        self.assertEqual(data["godot_kits"]["scripts_count"], 12)
        self.assertEqual(data["godot_kits"]["shaders_count"], 19)
        self.assertGreaterEqual(data["tests"]["design_v2_verifiers_count"], 10)

    def test_cli_sync_godot_kits_and_drift_check(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            target = Path(td) / "godot_project"

            # 1. Initial sync copies all 12 .gd + 19 .gdshader files and writes manifest
            sync1 = subprocess.run(
                [sys.executable, "-m", "ludus", "sync-godot-kits", "--godot-dir", str(target)],
                cwd=str(REPO_ROOT),
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(sync1.returncode, 0, sync1.stderr)
            sync1_data = json.loads(sync1.stdout)
            self.assertEqual(sync1_data["scripts_count"], 12)
            self.assertEqual(sync1_data["shaders_count"], 19)

            gd_copied = sorted((target / "scripts").glob("*.gd"))
            sh_copied = sorted((target / "shaders").glob("*.gdshader"))
            self.assertEqual(len(gd_copied), 12)
            self.assertEqual(len(sh_copied), 19)

            manifest_p = target / ".ludus_kits_manifest.json"
            self.assertTrue(manifest_p.is_file())
            manifest = json.loads(manifest_p.read_text(encoding="utf-8"))
            self.assertEqual(manifest["harness_version"], ludus.__version__)
            self.assertEqual(manifest["scripts_count"], 12)
            self.assertEqual(manifest["shaders_count"], 19)
            self.assertEqual(len(manifest["files"]), 31)

            # 2. --check passes immediately after sync
            chk1 = subprocess.run(
                [sys.executable, "-m", "ludus", "sync-godot-kits", "--godot-dir", str(target), "--check"],
                cwd=str(REPO_ROOT),
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(chk1.returncode, 0, chk1.stdout)
            chk1_data = json.loads(chk1.stdout)
            self.assertTrue(chk1_data["in_sync"])
            self.assertEqual(chk1_data["missing"], [])
            self.assertEqual(chk1_data["drifted"], [])

            # 3. Mutate 1 .gd file -> --check detects drift and exits 1
            mutated = gd_copied[0]
            mutated.write_text(mutated.read_text(encoding="utf-8") + "\n# local drift\n", encoding="utf-8")
            chk2 = subprocess.run(
                [sys.executable, "-m", "ludus", "sync-godot-kits", "--godot-dir", str(target), "--check"],
                cwd=str(REPO_ROOT),
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(chk2.returncode, 1, chk2.stdout)
            chk2_data = json.loads(chk2.stdout)
            self.assertFalse(chk2_data["in_sync"])
            self.assertIn(f"scripts/{mutated.name}", chk2_data["drifted"])

            # 4. Re-sync restores parity and --check passes again
            sync2 = subprocess.run(
                [sys.executable, "-m", "ludus", "sync-godot-kits", "--godot-dir", str(target)],
                cwd=str(REPO_ROOT),
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(sync2.returncode, 0, sync2.stderr)
            chk3 = subprocess.run(
                [sys.executable, "-m", "ludus", "sync-godot-kits", "--godot-dir", str(target), "--check"],
                cwd=str(REPO_ROOT),
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(chk3.returncode, 0, chk3.stdout)
            self.assertTrue(json.loads(chk3.stdout)["in_sync"])

    def test_cli_passthrough_godot_gate_help(self) -> None:
        proc = subprocess.run(
            [sys.executable, "-m", "ludus", "godot-gate", "--help"],
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("--project-root", proc.stdout)
        self.assertIn("--long-form", proc.stdout)

    def test_v839_resilient_pack_prefetch_and_no_fixed_http_timeout(self) -> None:
        from design_v2.verifiers.hd2d_rules.combat_and_commercial import run_combat_and_commercial_rules
        from design_v2.verifiers.hd2d_rules.context import build_context

        helpers_src = (REPO_ROOT / "design_v2" / "runtime" / "godot" / "hd2d_scene_helpers.gd").read_text(encoding="utf-8")
        self.assertIn("prefetch_packs_in_background", helpers_src)
        self.assertIn("req.timeout = 0.0", helpers_src)
        self.assertNotIn("req.timeout = 45.0", helpers_src)

        with tempfile.TemporaryDirectory(prefix="ludus_v839_stream_") as td:
            root = Path(td)
            gdir = root / "godot_project"
            (gdir / "scripts").mkdir(parents=True)
            (gdir / "project.godot").write_text('[application]\nconfig/name="Demo"\n', encoding="utf-8")
            (root / "dist" / "web" / "packs").mkdir(parents=True)
            (root / "dist" / "web" / "index.pck").write_bytes(b"GDPC" + b"\x00" * 64)
            (root / "dist" / "web" / "packs" / "packs_manifest.json").write_text('{"packs":{}}', encoding="utf-8")
            for i in range(2, 7):
                (root / "dist" / "web" / "packs" / f"ch{i:02d}.pck").write_bytes(b"GDPC" + b"\x00" * 16)

            # Negative: fixed req.timeout = 45.0 & missing prefetch_packs_in_background
            (gdir / "scripts" / "streamer.gd").write_text(
                'const CHAPTER_ORDER := ["ch1_a", "ch2_b", "ch3_c", "ch4_d", "ch5_e"]\n'
                'func ensure_packs_loaded():\n'
                '    var req = HTTPRequest.new()\n'
                '    req.timeout = 45.0\n'
                '    ProjectSettings.load_resource_pack("user://a.pck")\n',
                encoding="utf-8",
            )
            ctx_bad = build_context(root, enforce_strict=True, enforce_commercial=True, enforce_long_form=False)
            run_combat_and_commercial_rules(ctx_bad)
            self.assertFalse(ctx_bad.metrics.get("has_resilient_pack_prefetch"))
            self.assertTrue(any("HD2D_PACK_STREAM_FIXED_TIMEOUT" in x for x in ctx_bad.issues))
            self.assertTrue(any("HD2D_PACK_PREFETCH_MISSING" in x for x in ctx_bad.issues))

            # Positive: req.timeout = 0.0 with stall watchdog + prefetch_packs_in_background
            (gdir / "scripts" / "streamer.gd").write_text(
                'const CHAPTER_ORDER := ["ch1_a", "ch2_b", "ch3_c", "ch4_d", "ch5_e"]\n'
                'func ensure_packs_loaded():\n'
                '    var req = HTTPRequest.new()\n'
                '    req.timeout = 0.0\n'
                '    ProjectSettings.load_resource_pack("user://a.pck")\n'
                'func prefetch_packs_in_background():\n'
                '    pass\n',
                encoding="utf-8",
            )
            ctx_ok = build_context(root, enforce_strict=True, enforce_commercial=True, enforce_long_form=False)
            run_combat_and_commercial_rules(ctx_ok)
            self.assertTrue(ctx_ok.metrics.get("has_resilient_pack_prefetch"))
            self.assertFalse(any("HD2D_PACK_STREAM_FIXED_TIMEOUT" in x for x in ctx_ok.issues))
            self.assertFalse(any("HD2D_PACK_PREFETCH_MISSING" in x for x in ctx_ok.issues))


if __name__ == "__main__":
    unittest.main()
