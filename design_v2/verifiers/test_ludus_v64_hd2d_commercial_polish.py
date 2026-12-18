#!/usr/bin/env python3
"""
LUDUS-HARNESS v6.4 — Universal Unit Tests for HD-2D Commercial Polish Gate
(`verifiers/test_ludus_v64_hd2d_commercial_polish.py`)

Verifies `HD2D-AUDIO-01` (adaptive BGM with mood/scene switching + impact ducking) and
`HD2D-JUICE-01` (world-space 3D Label3D damage popups + elemental skill VFX emitters +
diegetic title/continue entry flow) in `hd2d_godot_gate.py`, including non-breaking
v6.2/v6.3 compatibility and strict `--commercial` enforcement.
"""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

VERIFIERS_DIR = Path(__file__).resolve().parent
GATE_SCRIPT = VERIFIERS_DIR / "hd2d_godot_gate.py"

if str(VERIFIERS_DIR) not in sys.path:
    sys.path.insert(0, str(VERIFIERS_DIR))

import hd2d_godot_gate as gate  # noqa: E402


BASE_HD2D_SCRIPT = """extends Node3D

var pitch_degrees := -29.0
var default_fov := 24.5
var roof_dissolve := 0.45
var boost_level := 0
var shield := 5
var revealed_weaknesses := {}

func setup_hd2d_rig(mat: StandardMaterial3D, lens: CameraAttributesPractical) -> void:
\tmat.roughness = 0.96
\tlens.dof_blur_near_enabled = true
\tlens.dof_blur_far_enabled = true

func rack_focus() -> void:
\tpass

func play_footstep() -> void:
\tvar surfaces := "stone_wood_grass"
\tprint(surfaces)

func save_game() -> void:
\tvar _f := FileAccess.open("user://slot_0.json", FileAccess.WRITE)

class HeroVisual extends AnimatedSprite3D:
\tpass
"""

ADAPTIVE_BGM_SCRIPT = """extends Node

var bgm_player := AudioStreamPlayer.new()
var synth_gen := AudioStreamGenerator.new()
var current_mood := "town"

func set_mood(mood: String) -> void:
\tcurrent_mood = mood
\tcrossfade_bgm(mood)

func crossfade_bgm(_mood: String) -> void:
\tbgm_player.volume_db = -6.0

func duck_bgm(duration: float = 0.25) -> void:
\tbgm_player.volume_db = -14.0
\tprint(duration)
"""

COMBAT_JUICE_SCRIPT = """extends Node3D

func spawn_damage_popup(amount: int, pos: Vector3) -> void:
\tvar lbl := Label3D.new()
\tlbl.text = str(amount)
\tlbl.position = pos
\tadd_child(lbl)

func emit_elemental_vfx(pos: Vector3) -> void:
\tvar particles := GPUParticles3D.new()
\tparticles.position = pos
\tparticles.emitting = true
\tadd_child(particles)
"""

TITLE_FLOW_SCRIPT = """extends Control

var title_screen: Control = null

func start_new_game() -> void:
\tif title_screen:
\t\ttitle_screen.visible = false

func continue_game() -> void:
\tif title_screen:
\t\ttitle_screen.visible = false
"""


def _scaffold_base_hd2d_project(root: Path) -> Path:
    gd_dir = root / "godot_project"
    (gd_dir / "scripts").mkdir(parents=True, exist_ok=True)
    (root / "docs").mkdir(parents=True, exist_ok=True)
    for doc in ("PROJECT_SPEC.md", "ASSET_MANIFEST.md", "MILESTONES.md", "PROGRESS_LOG.md"):
        (root / "docs" / doc).write_text(f"# {doc}\n", encoding="utf-8")
    (gd_dir / "project.godot").write_text(
        "config_version=5\n"
        "[rendering]\n"
        "textures/canvas_textures/default_texture_filter=0\n"
        "[input]\n"
        "confirm={\"events\":[InputEventJoypadButton]}\n",
        encoding="utf-8",
    )
    (gd_dir / "scripts" / "core_hd2d.gd").write_text(BASE_HD2D_SCRIPT, encoding="utf-8")
    return gd_dir


class TestLudusV64HD2DCommercialPolish(unittest.TestCase):
    def test_v64_commercial_checks_are_non_breaking_by_default(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _scaffold_base_hd2d_project(root)

            res = gate.audit_hd2d_godot_project(root, enforce_strict=True)
            self.assertTrue(res["hd2d_godot_ok"], res)
            self.assertFalse(res["has_adaptive_bgm"])
            self.assertFalse(res["has_3d_combat_juice"])
            self.assertFalse(res["has_title_flow"])
            self.assertTrue(any("HD2D_AUDIO_MISSING_ADAPTIVE_BGM" in w for w in res["warnings"]))
            self.assertTrue(any("HD2D_JUICE_MISSING_3D_COMBAT_FEEDBACK" in w for w in res["warnings"]))
            self.assertTrue(any("HD2D_JUICE_MISSING_TITLE_FLOW" in w for w in res["warnings"]))

    def test_v64_commercial_enforcement_blocks_missing_or_partial_polish(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            gd_dir = _scaffold_base_hd2d_project(root)

            # Missing all 3 commercial signals -> fails under enforce_commercial=True
            res_missing = gate.audit_hd2d_godot_project(root, enforce_strict=True, enforce_commercial=True)
            self.assertFalse(res_missing["hd2d_godot_ok"])
            self.assertFalse(res_missing["has_adaptive_bgm"])
            self.assertFalse(res_missing["has_3d_combat_juice"])
            self.assertFalse(res_missing["has_title_flow"])
            self.assertTrue(any("HD2D_AUDIO_MISSING_ADAPTIVE_BGM" in i for i in res_missing["issues"]))
            self.assertTrue(any("HD2D_JUICE_MISSING_3D_COMBAT_FEEDBACK" in i for i in res_missing["issues"]))
            self.assertTrue(any("HD2D_JUICE_MISSING_TITLE_FLOW" in i for i in res_missing["issues"]))

            # Partial BGM (player + mood switching, but missing impact ducking) must still report False
            (gd_dir / "scripts" / "partial_audio.gd").write_text(
                "extends Node\nvar p := AudioStreamPlayer.new()\nfunc set_mood(m: String): pass\n",
                encoding="utf-8",
            )
            # Partial combat juice (Label3D damage without elemental VFX emitter) must still report False
            (gd_dir / "scripts" / "partial_vfx.gd").write_text(
                "extends Node3D\nfunc show_damage(n: int):\n\tvar l := Label3D.new()\n\tl.text = str(n)\n",
                encoding="utf-8",
            )
            res_partial = gate.audit_hd2d_godot_project(root, enforce_strict=True, enforce_commercial=True)
            self.assertFalse(res_partial["hd2d_godot_ok"])
            self.assertFalse(res_partial["has_adaptive_bgm"])
            self.assertFalse(res_partial["has_3d_combat_juice"])
            self.assertFalse(res_partial["has_title_flow"])

    def test_v64_commercial_enforcement_passes_with_full_polish_and_cli_flag(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            gd_dir = _scaffold_base_hd2d_project(root)

            # CLI fails with exit code 1 when --commercial is enabled on bare fixture
            fail_proc = subprocess.run(
                [sys.executable, str(GATE_SCRIPT), "--project-root", str(root), "--strict", "--commercial"],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(fail_proc.returncode, 1)
            fail_payload = json.loads(fail_proc.stdout)
            self.assertFalse(fail_payload["hd2d_godot_ok"])
            self.assertFalse(fail_payload["has_adaptive_bgm"])
            self.assertFalse(fail_payload["has_3d_combat_juice"])
            self.assertFalse(fail_payload["has_title_flow"])

            # Add full commercial polish scripts
            (gd_dir / "scripts" / "adaptive_bgm.gd").write_text(ADAPTIVE_BGM_SCRIPT, encoding="utf-8")
            (gd_dir / "scripts" / "combat_juice_3d.gd").write_text(COMBAT_JUICE_SCRIPT, encoding="utf-8")
            (gd_dir / "scripts" / "title_flow.gd").write_text(TITLE_FLOW_SCRIPT, encoding="utf-8")

            ok_res = gate.audit_hd2d_godot_project(root, enforce_strict=True, enforce_commercial=True)
            self.assertTrue(ok_res["hd2d_godot_ok"], ok_res)
            self.assertTrue(ok_res["has_adaptive_bgm"])
            self.assertTrue(ok_res["has_3d_combat_juice"])
            self.assertTrue(ok_res["has_title_flow"])
            self.assertEqual(ok_res["issues"], [])

            # CLI passes with exit code 0 when --commercial is enabled on polished fixture
            pass_proc = subprocess.run(
                [sys.executable, str(GATE_SCRIPT), "--project-root", str(root), "--strict", "--commercial"],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(pass_proc.returncode, 0, pass_proc.stdout + pass_proc.stderr)
            pass_payload = json.loads(pass_proc.stdout)
            self.assertTrue(pass_payload["hd2d_godot_ok"])
            self.assertTrue(pass_payload["has_adaptive_bgm"])
            self.assertTrue(pass_payload["has_3d_combat_juice"])
            self.assertTrue(pass_payload["has_title_flow"])

    def test_v65_export_io_and_web_cjk_font_gates(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            gd_dir = root / "godot_project"
            (gd_dir / "scripts").mkdir(parents=True)
            (root / "docs").mkdir(parents=True)
            for doc in ("PROJECT_SPEC.md", "ASSET_MANIFEST.md", "MILESTONES.md", "PROGRESS_LOG.md"):
                (root / "docs" / doc).write_text("# Doc\n", encoding="utf-8")
            (gd_dir / "project.godot").write_text(
                "textures/canvas_textures/default_texture_filter=0\nInputEventJoypadButton\n",
                encoding="utf-8",
            )
            (gd_dir / "scripts" / "base.gd").write_text(BASE_HD2D_SCRIPT, encoding="utf-8")
            (gd_dir / "scripts" / "bgm.gd").write_text(ADAPTIVE_BGM_SCRIPT, encoding="utf-8")
            (gd_dir / "scripts" / "juice.gd").write_text(COMBAT_JUICE_SCRIPT, encoding="utf-8")
            (gd_dir / "scripts" / "title.gd").write_text(
                'extends Node\nsignal start_new_game\nsignal continue_game\nvar title_screen := true\n',
                encoding="utf-8",
            )
            # Inject unsafe disk load + CJK UI without bundled font -> MUST HARD BLOCK!
            (gd_dir / "scripts" / "unsafe.gd").write_text(
                'func load_bad(p: String):\n'
                '\tvar abs_path := ProjectSettings.globalize_path(p)\n'
                '\tvar img := Image.load_from_file(abs_path)\n'
                '\tvar label := "中文界面测试"\n',
                encoding="utf-8",
            )
            bad = gate.audit_hd2d_godot_project(root, enforce_strict=True, enforce_commercial=True)
            self.assertFalse(bad["hd2d_godot_ok"])
            self.assertTrue(bad["unsafe_export_io_detected"])
            self.assertFalse(bad["has_bundled_cjk_font"])
            self.assertTrue(any("HD2D_EXPORT_IO_UNSAFE_DISK_LOAD" in s for s in bad["issues"]))
            self.assertTrue(any("HD2D_WEB_FONT_MISSING_CJK" in s for s in bad["issues"]))

            # Fix both: ResourceLoader.load + bundled CJK font -> MUST PASS!
            (gd_dir / "scripts" / "unsafe.gd").write_text(
                'func load_ok(p: String):\n\tvar tex := ResourceLoader.load(p)\n\tvar label := "中文界面测试"\n',
                encoding="utf-8",
            )
            (gd_dir / "assets" / "fonts").mkdir(parents=True, exist_ok=True)
            (gd_dir / "assets" / "fonts" / "ui_cjk.ttf").write_bytes(b"FAKEFONT")
            proj_file = gd_dir / "project.godot"
            proj_file.write_text(
                proj_file.read_text(encoding="utf-8") + '\n[gui]\ntheme/custom_font="res://assets/fonts/ui_cjk.ttf"\n',
                encoding="utf-8",
            )
            good = gate.audit_hd2d_godot_project(root, enforce_strict=True, enforce_commercial=True)
            self.assertTrue(good["hd2d_godot_ok"], good)
            self.assertFalse(good["unsafe_export_io_detected"])
            self.assertTrue(good["has_bundled_cjk_font"])


if __name__ == "__main__":
    unittest.main()
