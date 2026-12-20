#!/usr/bin/env python3
"""
LUDUS-HARNESS v8.1 — Universal Acceptance & Regression Tests for:
  1. `hd2d_spriteframes_foundry.py`: `--include-skill`, `--attack-strip`/`--skill-strip`
     valley-cut slicing (`_find_grid_cuts`), 1px transparent outer-border invariant, and `qc["integrity"]`
  2. `hd2d_godot_gate.py`: `HD2D-ANIM-INTEGRITY-01` & `HD2D-CHAR-DISTINCT-01`
  3. `hd2d_particle_vfx_kit.gd` & `hd2d_vfx_particle.gdshader`: structural + Godot headless `--check-only`

100% generic and game-agnostic (`AGENTS.md` Law 1).
"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Dict, List, Tuple

import numpy as np
from PIL import Image

REPO_DESIGN_V2 = Path(__file__).resolve().parent.parent
FOUNDRY_DIR = REPO_DESIGN_V2 / "foundry"
VERIFIERS_DIR = REPO_DESIGN_V2 / "verifiers"
RUNTIME_GODOT_DIR = REPO_DESIGN_V2 / "runtime" / "godot"

FOUNDRY_SCRIPT = FOUNDRY_DIR / "hd2d_spriteframes_foundry.py"
VFX_KIT_GD = RUNTIME_GODOT_DIR / "hd2d_particle_vfx_kit.gd"
VFX_SHADER = RUNTIME_GODOT_DIR / "shaders" / "hd2d_vfx_particle.gdshader"

for _p in (str(FOUNDRY_DIR), str(VERIFIERS_DIR)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import hd2d_godot_gate as gate  # noqa: E402
import hd2d_spriteframes_foundry as foundry  # noqa: E402


DEFAULT_CLIPS = ("idle", "walk", "attack", "cast", "hurt", "victory")
SKILL_CLIPS = DEFAULT_CLIPS + ("skill",)


def _make_synthetic_character(w: int = 96, h: int = 128) -> Image.Image:
    """Synthesizes a crisp transparent RGBA humanoid sprite for generic foundry testing."""
    arr = np.zeros((h, w, 4), dtype=np.uint8)
    arr[10:36, 36:60] = (230, 188, 150, 255)
    arr[8:18, 34:62] = (52, 46, 70, 255)
    arr[36:42, 43:53] = (210, 162, 126, 255)
    arr[42:86, 30:66] = (64, 96, 144, 255)
    arr[50:90, 66:78] = (156, 54, 62, 255)
    arr[52:60, 12:30] = (210, 222, 236, 255)
    arr[86:112, 34:45] = (46, 52, 68, 255)
    arr[112:120, 31:46] = (92, 64, 48, 255)
    arr[86:112, 51:62] = (46, 52, 68, 255)
    arr[112:120, 50:65] = (92, 64, 48, 255)
    return Image.fromarray(arr, "RGBA")


def _make_asymmetric_strip(
    cols: int = 4,
    cell_w: int = 100,
    h: int = 128,
    magenta_bg: bool = True,
) -> Tuple[Image.Image, List[Tuple[int, int]]]:
    """
    Creates a 1xN horizontal strip where frame 1 has a wide asymmetric lunge/weapon swing
    crossing the uniform `cell_w` boundary (x=100) while clean 4px valleys separate frames
    shifted off uniform cuts (within +/-12% so `_find_grid_cuts` finds the true valley
    and never clips the wide swing).
    """
    total_w = cols * cell_w
    arr = np.zeros((h, total_w, 4), dtype=np.uint8)
    if magenta_bg:
        arr[:, :] = (255, 0, 255, 255)

    # Shifted frame intervals: frame 1 expands right to x=110 (past uniform 100, valley at x=111..114)
    # Note: 112 is +12% of 100, well within `_find_grid_cuts` +/-12% search radius!
    spans: List[Tuple[int, int]] = [
        (6, 86),
        (115, 210),  # wide asymmetric swing crossing uniform 200 -> valley at 211..214? wait: 200 + 12 = 212
        (215, 290),
        (314, 392),
    ]
    # Ensure exact valley centers lie strictly within +/-12% of uniform cuts (100, 200, 300):
    # Frame 0..1 valley around 94 (within [88, 112]); Frame 1..2 valley around 210 (within [188, 212]),
    # so Frame 1 spans x=[96..208] crossing uniform x=200 cleanly!
    spans = [
        (8, 92),     # valley at 93..96 (uniform cut 100 -> -6px)
        (97, 207),   # crosses uniform cut 200! valley at 208..211 (uniform cut 200 -> +9px)
        (212, 292),  # valley at 293..296 (uniform cut 300 -> -5px)
        (297, 390),
    ]
    colors = [
        (70, 130, 190, 255),
        (220, 160, 60, 255),
        (90, 190, 140, 255),
        (170, 95, 200, 255),
    ]
    for idx, ((x0, x1), col) in enumerate(zip(spans, colors)):
        mid = (x0 + x1) // 2
        # Body block
        arr[20:118, mid - 14 : mid + 14] = col
        # Wide asymmetric horizontal swing/arc spanning the entire [x0, x1] interval
        arr[48:66, x0:x1] = (240, 244, 250, 255)
        # Distinct marker height per frame
        arr[14 : 20 + idx * 2, mid - 8 : mid + 8] = (250, 210, 120, 255)
    return Image.fromarray(arr, "RGBA"), spans


def _assert_1px_transparent_border(
    testcase: unittest.TestCase,
    sheet_arr: np.ndarray,
    animations: Dict[str, Dict],
) -> None:
    for anim_name, ameta in animations.items():
        for idx, r in enumerate(ameta["regions"]):
            rx, ry, rw, rh = int(r["x"]), int(r["y"]), int(r["w"]), int(r["h"])
            cell = sheet_arr[ry : ry + rh, rx : rx + rw]
            alpha = cell[..., 3] > 8
            testcase.assertTrue(bool(alpha.any()), f"{anim_name}[{idx}] must not be empty")
            testcase.assertFalse(bool(alpha[0, :].any()), f"{anim_name}[{idx}] clips top 1px border")
            testcase.assertFalse(bool(alpha[-1, :].any()), f"{anim_name}[{idx}] clips bottom 1px border")
            testcase.assertFalse(bool(alpha[:, 0].any()), f"{anim_name}[{idx}] clips left 1px border")
            testcase.assertFalse(bool(alpha[:, -1].any()), f"{anim_name}[{idx}] clips right 1px border")


def _build_minimal_godot_project(root: Path) -> Path:
    gp = root / "godot_project"
    (gp / "scripts").mkdir(parents=True, exist_ok=True)
    (gp / "assets" / "sprites" / "animated").mkdir(parents=True, exist_ok=True)
    (gp / "project.godot").write_text(
        "config_version=5\n"
        "[rendering]\n"
        "textures/canvas_textures/default_texture_filter=0\n",
        encoding="utf-8",
    )
    return gp


class TestLudusV81AnimIntegrityAndVfx(unittest.TestCase):
    # ------------------------------------------------------------------
    # 1. hd2d_spriteframes_foundry.py: default vs --include-skill, strips,
    #    1px border invariant, and qc["integrity"]
    # ------------------------------------------------------------------
    def test_foundry_default_6_clips_vs_include_skill_and_integrity(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            src_png = tmp_dir / "actor.png"
            _make_synthetic_character().save(src_png)

            # A. Default build: strictly 6 clips (no `skill`)
            out_default = tmp_dir / "out_default"
            proc_def = subprocess.run(
                [
                    sys.executable,
                    str(FOUNDRY_SCRIPT),
                    "--input",
                    str(src_png),
                    "--name",
                    "unit_default",
                    "--out-dir",
                    str(out_default),
                    "--res-prefix",
                    "res://assets/sprites/animated",
                ],
                capture_output=True,
                text=True,
                check=True,
            )
            res_def = json.loads(proc_def.stdout)
            self.assertTrue(res_def["ok"])
            self.assertEqual(tuple(res_def["animations"]), DEFAULT_CLIPS)
            self.assertNotIn("skill", res_def["animations"])

            meta_def = json.loads((out_default / "unit_default_anim_meta.json").read_text(encoding="utf-8"))
            self.assertEqual(set(meta_def["animations"].keys()), set(DEFAULT_CLIPS))
            integ_def = meta_def["qc"]["integrity"]
            self.assertEqual(integ_def["out_of_bounds_uvs"], 0)
            self.assertEqual(integ_def["empty_frames"], 0)
            self.assertEqual(integ_def["border_clipped_frames"], 0)
            self.assertTrue(integ_def["within_webgl2_4096"])

            sheet_def = np.asarray(
                Image.open(out_default / "unit_default_anim_sheet.png").convert("RGBA"),
                dtype=np.uint8,
            )
            _assert_1px_transparent_border(self, sheet_def, meta_def["animations"])

            # B. --include-skill build: adds 5-frame `skill` clip + 1px border on all 7 clips
            out_skill = tmp_dir / "out_skill"
            proc_sk = subprocess.run(
                [
                    sys.executable,
                    str(FOUNDRY_SCRIPT),
                    "--input",
                    str(src_png),
                    "--name",
                    "unit_skill",
                    "--out-dir",
                    str(out_skill),
                    "--res-prefix",
                    "res://assets/sprites/animated",
                    "--include-skill",
                ],
                capture_output=True,
                text=True,
                check=True,
            )
            res_sk = json.loads(proc_sk.stdout)
            self.assertTrue(res_sk["ok"])
            self.assertEqual(tuple(res_sk["animations"]), SKILL_CLIPS)

            meta_sk = json.loads((out_skill / "unit_skill_anim_meta.json").read_text(encoding="utf-8"))
            tres_sk = (out_skill / "unit_skill_frames.tres").read_text(encoding="utf-8")
            self.assertEqual(set(meta_sk["animations"].keys()), set(SKILL_CLIPS))
            self.assertEqual(meta_sk["animations"]["skill"]["frames"], 5)
            self.assertIn('"name": &"skill"', tres_sk)
            # 26 default frames + 5 skill frames = 31 -> load_steps = 2 + 31 = 33
            self.assertIn('[gd_resource type="SpriteFrames" load_steps=33 format=3]', tres_sk)

            integ_sk = meta_sk["qc"]["integrity"]
            self.assertEqual(integ_sk["out_of_bounds_uvs"], 0)
            self.assertEqual(integ_sk["empty_frames"], 0)
            self.assertEqual(integ_sk["border_clipped_frames"], 0)
            self.assertTrue(integ_sk["within_webgl2_4096"])

            sheet_sk = np.asarray(
                Image.open(out_skill / "unit_skill_anim_sheet.png").convert("RGBA"),
                dtype=np.uint8,
            )
            _assert_1px_transparent_border(self, sheet_sk, meta_sk["animations"])

    def test_foundry_asymmetric_attack_and_skill_strips_slice_without_clipping(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            src_png = tmp_dir / "actor.png"
            atk_strip_png = tmp_dir / "attack_strip.png"
            skl_strip_png = tmp_dir / "skill_strip.png"
            out_dir = tmp_dir / "out_strips"

            _make_synthetic_character().save(src_png)
            strip_im, spans = _make_asymmetric_strip(cols=4, cell_w=100, h=128, magenta_bg=True)
            strip_im.save(atk_strip_png)
            strip_im.save(skl_strip_png)

            # Verify `_find_grid_cuts` directly avoids slicing through the wide swing in frame 1 (x=97..207)
            strip_arr = np.asarray(strip_im.convert("RGBA"), dtype=np.uint8)
            r, g, b = strip_arr[..., 0].astype(np.int32), strip_arr[..., 1].astype(np.int32), strip_arr[..., 2].astype(np.int32)
            fg_mask = ~((r > 170) & (b > 170) & (g < 115) & (np.abs(r - b) < 70))
            cuts = foundry._find_grid_cuts(fg_mask, 4, axis=1)
            self.assertEqual(len(cuts), 5)
            # Frame 1 spans [97, 207]; uniform cut at 200 would slice frame 1! Valley cut must stay outside [97, 207].
            self.assertLessEqual(cuts[1], spans[1][0], "Cut 1 must not clip into frame 1")
            self.assertGreaterEqual(cuts[2], spans[1][1], "Cut 2 must not clip wide swing at x=207")
            self.assertEqual(int(fg_mask[:, cuts[1]].sum()), 0)
            self.assertEqual(int(fg_mask[:, cuts[2]].sum()), 0)

            # End-to-end CLI with --attack-strip and --skill-strip (note: --skill-strip implies skill clip)
            proc = subprocess.run(
                [
                    sys.executable,
                    str(FOUNDRY_SCRIPT),
                    "--input",
                    str(src_png),
                    "--name",
                    "unit_strips",
                    "--out-dir",
                    str(out_dir),
                    "--res-prefix",
                    "res://assets/sprites/animated",
                    "--attack-strip",
                    str(atk_strip_png),
                    "--attack-cols",
                    "4",
                    "--skill-strip",
                    str(skl_strip_png),
                    "--skill-cols",
                    "4",
                ],
                capture_output=True,
                text=True,
                check=True,
            )
            res = json.loads(proc.stdout)
            self.assertTrue(res["ok"])
            self.assertIn("skill", res["animations"])
            self.assertEqual(res["integrity"]["out_of_bounds_uvs"], 0)
            self.assertEqual(res["integrity"]["empty_frames"], 0)
            self.assertEqual(res["integrity"]["border_clipped_frames"], 0)
            self.assertTrue(res["integrity"]["within_webgl2_4096"])

            meta = json.loads((out_dir / "unit_strips_anim_meta.json").read_text(encoding="utf-8"))
            sheet_arr = np.asarray(
                Image.open(out_dir / "unit_strips_anim_sheet.png").convert("RGBA"),
                dtype=np.uint8,
            )
            _assert_1px_transparent_border(self, sheet_arr, meta["animations"])

            # Verify wide asymmetric frame 1 in attack & skill occupies wider horizontal span than narrow frame 0
            for clip_name in ("attack", "skill"):
                regs = meta["animations"][clip_name]["regions"]
                self.assertEqual(len(regs), 5)
                widths = []
                for rg in regs[:2]:
                    cell = sheet_arr[rg["y"] : rg["y"] + rg["h"], rg["x"] : rg["x"] + rg["w"]]
                    _, xs = np.where(cell[..., 3] > 24)
                    widths.append(int(xs.max()) - int(xs.min()) + 1)
                self.assertGreater(
                    widths[1],
                    widths[0],
                    f"{clip_name} wide asymmetric frame 1 should preserve wider span than frame 0",
                )

    # ------------------------------------------------------------------
    # 2. hd2d_godot_gate.py: HD2D-ANIM-INTEGRITY-01
    # ------------------------------------------------------------------
    def test_gate_anim_integrity_vacuous_partial_valid_and_corrupt_cases(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)

            # A. Vacuous pass: no *_anim_meta.json and no *_frames.tres
            root_vac = tmp_dir / "vacuous"
            _build_minimal_godot_project(root_vac)
            rep_vac = gate.audit_hd2d_godot_project(root_vac, enforce_strict=False, enforce_commercial=False)
            self.assertTrue(rep_vac["has_anim_integrity"])
            self.assertEqual(rep_vac["anim_integrity_errors"], [])
            self.assertFalse(any("HD2D_ANIM_FRAME_INTEGRITY_FAIL" in m for m in rep_vac["issues"] + rep_vac["warnings"]))

            # B. Valid bundle pass
            root_ok = tmp_dir / "valid"
            gp_ok = _build_minimal_godot_project(root_ok)
            anim_dir = gp_ok / "assets" / "sprites" / "animated"
            src_png = tmp_dir / "actor_ok.png"
            _make_synthetic_character().save(src_png)
            foundry.build_spriteframes_bundle(
                input_path=src_png,
                actor_name="actor_ok",
                out_dir=anim_dir,
                res_prefix="res://assets/sprites/animated",
                include_skill=True,
            )
            rep_ok = gate.audit_hd2d_godot_project(root_ok, enforce_strict=False, enforce_commercial=False)
            self.assertTrue(rep_ok["has_anim_integrity"])
            self.assertEqual(rep_ok["anim_integrity_errors"], [])

            # C. Partial meta-only fixture (no *_frames.tres): skips .tres check cleanly
            root_meta_only = tmp_dir / "meta_only"
            gp_mo = _build_minimal_godot_project(root_meta_only)
            mo_dir = gp_mo / "assets" / "sprites" / "animated"
            shutil.copy2(anim_dir / "actor_ok_anim_sheet.png", mo_dir / "actor_ok_anim_sheet.png")
            shutil.copy2(anim_dir / "actor_ok_anim_meta.json", mo_dir / "actor_ok_anim_meta.json")
            rep_mo = gate.audit_hd2d_godot_project(root_meta_only, enforce_strict=False, enforce_commercial=False)
            self.assertTrue(rep_mo["has_anim_integrity"])
            self.assertEqual(rep_mo["anim_integrity_errors"], [])

            # D. Negative: Rect2 out of bounds in *_frames.tres under --strict --commercial
            root_oob = tmp_dir / "oob_tres"
            shutil.copytree(root_ok, root_oob)
            tres_p = root_oob / "godot_project" / "assets" / "sprites" / "animated" / "actor_ok_frames.tres"
            tres_txt = tres_p.read_text(encoding="utf-8")
            tres_bad = re.sub(r"region = Rect2\([^)]+\)", "region = Rect2(9999, 0, 64, 64)", tres_txt, count=1)
            tres_p.write_text(tres_bad, encoding="utf-8")
            rep_oob = gate.audit_hd2d_godot_project(root_oob, enforce_strict=True, enforce_commercial=True)
            self.assertFalse(rep_oob["hd2d_godot_ok"])
            self.assertFalse(rep_oob["has_anim_integrity"])
            self.assertTrue(any("HD2D_ANIM_FRAME_INTEGRITY_FAIL" in x for x in rep_oob["issues"]))

            # E. Negative: Completely transparent frame region under --strict --commercial
            root_empty = tmp_dir / "empty_frame"
            shutil.copytree(root_ok, root_empty)
            empty_meta_p = root_empty / "godot_project" / "assets" / "sprites" / "animated" / "actor_ok_anim_meta.json"
            empty_sheet_p = root_empty / "godot_project" / "assets" / "sprites" / "animated" / "actor_ok_anim_sheet.png"
            mdata = json.loads(empty_meta_p.read_text(encoding="utf-8"))
            r0 = mdata["animations"]["idle"]["regions"][0]
            with Image.open(empty_sheet_p) as sim:
                sarr = np.asarray(sim.convert("RGBA"), dtype=np.uint8).copy()
            sarr[r0["y"] : r0["y"] + r0["h"], r0["x"] : r0["x"] + r0["w"], :] = 0
            Image.fromarray(sarr, "RGBA").save(empty_sheet_p)
            rep_empty = gate.audit_hd2d_godot_project(root_empty, enforce_strict=True, enforce_commercial=True)
            self.assertFalse(rep_empty["hd2d_godot_ok"])
            self.assertFalse(rep_empty["has_anim_integrity"])
            self.assertTrue(any("HD2D_ANIM_FRAME_INTEGRITY_FAIL" in x for x in rep_empty["issues"]))

    # ------------------------------------------------------------------
    # 3. hd2d_godot_gate.py: HD2D-CHAR-DISTINCT-01
    # ------------------------------------------------------------------
    def test_gate_char_distinct_detects_clone_reuse_and_passes_distinct_bundles(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)

            # A. Negative 1: Distinct named/tinted world actors reusing the same .tres path
            root_clone = tmp_dir / "clone_reuse"
            gp_clone = _build_minimal_godot_project(root_clone)
            (gp_clone / "scripts" / "town_hub.gd").write_text(
                "extends Node3D\n"
                'const SHARED_FRAMES := "res://assets/sprites/animated/unit_a_frames.tres"\n'
                "func _spawn_townsfolk() -> void:\n"
                "\t_spawn_actor(\"GuideAlpha\", SHARED_FRAMES, Color(1.0, 0.9, 0.8))\n"
                "\t_spawn_actor(\"VendorBeta\", SHARED_FRAMES, Color(0.6, 0.85, 1.0))\n"
                "func _spawn_actor(display_name: String, frames_path: String, tint: Color) -> void:\n"
                "\tvar a := Node3D.new()\n"
                "\ta.setup(frames_path, 0.02, 0.4, tint)\n",
                encoding="utf-8",
            )
            rep_clone = gate.audit_hd2d_godot_project(root_clone, enforce_strict=False, enforce_commercial=False)
            self.assertTrue(rep_clone["npc_clone_reuse_detected"])
            self.assertTrue(any("HD2D_NPC_CLONE_REUSE" in w for w in rep_clone["warnings"]))

            # B. Negative 2: >= 3 portraits with <= 1 *_frames.tres
            root_port = tmp_dir / "portrait_mismatch"
            gp_port = _build_minimal_godot_project(root_port)
            sprites_dir = gp_port / "assets" / "sprites"
            for pname in ("p1_portrait.png", "p2_portrait.png", "p3_portrait.png"):
                Image.new("RGBA", (16, 16), (200, 180, 160, 255)).save(sprites_dir / pname)
            (sprites_dir / "animated" / "solo_frames.tres").write_text('[gd_resource type="SpriteFrames" format=3]\n', encoding="utf-8")
            rep_port = gate.audit_hd2d_godot_project(root_port, enforce_strict=False, enforce_commercial=False)
            self.assertTrue(rep_port["npc_clone_reuse_detected"])
            self.assertEqual(rep_port["distinct_spriteframes_count"], 1)
            self.assertTrue(any("HD2D_NPC_CLONE_REUSE" in w for w in rep_port["warnings"]))

            # C. Positive: distinct .tres files for each actor & matching portrait count
            root_distinct = tmp_dir / "distinct"
            gp_dist = _build_minimal_godot_project(root_distinct)
            d_sprites = gp_dist / "assets" / "sprites"
            for pname in ("p1_portrait.png", "p2_portrait.png", "p3_portrait.png"):
                Image.new("RGBA", (16, 16), (200, 180, 160, 255)).save(d_sprites / pname)
            for fname in ("unit_a_frames.tres", "unit_b_frames.tres", "unit_c_frames.tres"):
                (d_sprites / "animated" / fname).write_text('[gd_resource type="SpriteFrames" format=3]\n', encoding="utf-8")
            (gp_dist / "scripts" / "town_hub.gd").write_text(
                "extends Node3D\n"
                'const GUIDE_FRAMES := "res://assets/sprites/animated/unit_a_frames.tres"\n'
                'const VENDOR_FRAMES := "res://assets/sprites/animated/unit_b_frames.tres"\n'
                "func _spawn_townsfolk() -> void:\n"
                "\t_spawn_actor(\"GuideAlpha\", GUIDE_FRAMES, Color(1.0, 1.0, 1.0))\n"
                "\t_spawn_actor(\"VendorBeta\", VENDOR_FRAMES, Color(1.0, 1.0, 1.0))\n"
                "func _spawn_actor(display_name: String, frames_path: String, tint: Color) -> void:\n"
                "\tvar a := Node3D.new()\n"
                "\ta.setup(frames_path, 0.02, 0.4, tint)\n",
                encoding="utf-8",
            )
            rep_dist = gate.audit_hd2d_godot_project(root_distinct, enforce_strict=False, enforce_commercial=False)
            self.assertFalse(rep_dist["npc_clone_reuse_detected"])
            self.assertEqual(rep_dist["distinct_spriteframes_count"], 3)
            self.assertFalse(any("HD2D_NPC_CLONE_REUSE" in w for w in rep_dist["warnings"]))

    # ------------------------------------------------------------------
    # 4. hd2d_particle_vfx_kit.gd & hd2d_vfx_particle.gdshader:
    #    structural + Godot headless `--check-only` verification
    # ------------------------------------------------------------------
    def test_vfx_kit_and_shader_contracts_and_godot_headless_check(self) -> None:
        shader_src = VFX_SHADER.read_text(encoding="utf-8")
        kit_src = VFX_KIT_GD.read_text(encoding="utf-8")

        # Shader shape_mode 0..5 & billboard_mode_flag 0..2 (including Y-axis cylindrical billboarding)
        self.assertRegex(shader_src, r"uniform\s+int\s+shape_mode\s*:\s*hint_range\s*\(\s*0\s*,\s*[5-9]\s*\)")
        for mode_idx in range(5):
            self.assertIn(f"shape_mode == {mode_idx}", shader_src)
        self.assertRegex(shader_src, r"\belse\s*\{[\s\S]*?Organic Drifting Leaf")
        self.assertRegex(shader_src, r"uniform\s+float\s+billboard_mode_flag\s*:\s*hint_range\s*\(\s*0\.0\s*,\s*2\.0\s*\)")
        self.assertIn("billboard_mode_flag > 1.5", shader_src)
        self.assertIn("billboard_mode_flag > 0.5", shader_src)
        self.assertRegex(shader_src, r"cross\((?:tilted_)?up,\s*horiz_fwd\)")

        # GDScript contracts: hurt recoil wrapper + rest-pose anchor + tween kill, hitstop safety, light cap <= 2
        self.assertIn("func _find_sprite_base_3d(", kit_src)
        self.assertIn('"_ludus_hurt_base_pos"', kit_src)
        self.assertIn('"_ludus_hurt_base_scale"', kit_src)
        self.assertIn('"_ludus_hurt_tween"', kit_src)
        self.assertRegex(kit_src, r"prev_tw\.kill\s*\(\s*\)")

        self.assertIn("static var _hitstop_token: int", kit_src)
        self.assertIn("static func trigger_hitstop(", kit_src)
        self.assertRegex(kit_src, r"tree\.create_timer\([^\n]*,\s*true\s*,\s*false\s*,\s*true\s*\)")
        self.assertRegex(kit_src, r"func _exit_tree\s*\(\s*\)\s*->\s*void\s*:\s*\n\s*Engine\.time_scale\s*=\s*1\.0")
        self.assertRegex(kit_src, r"while\s+_lights\.size\(\)\s*>=\s*2")
        self.assertIn("func spawn_elemental_skill_burst(", kit_src)
        self.assertIn('"max_alpha"', kit_src)
        self.assertIn("static func make_dust_motes(", kit_src)
        self.assertIn("static func make_weather_precipitation(", kit_src)
        self.assertIn("static func make_drifting_foliage_motes(", kit_src)

        # Godot headless `--check-only` & lightweight runtime smoke check
        godot_bin = shutil.which("godot")
        if godot_bin is None:
            self.skipTest("godot binary not found on PATH")

        with tempfile.TemporaryDirectory() as tmp:
            proj = Path(tmp) / "vfx_check"
            (proj / "shaders").mkdir(parents=True)
            (proj / "project.godot").write_text(
                'config_version=5\n[application]\nconfig/name="VFXCheck"\n',
                encoding="utf-8",
            )
            shutil.copy2(VFX_KIT_GD, proj / "hd2d_particle_vfx_kit.gd")
            shutil.copy2(VFX_SHADER, proj / "shaders" / "hd2d_vfx_particle.gdshader")

            # 1) `--check-only` syntax/type check on hd2d_particle_vfx_kit.gd
            chk = subprocess.run(
                [godot_bin, "--headless", "--path", str(proj), "--check-only", "--script", "res://hd2d_particle_vfx_kit.gd"],
                capture_output=True,
                text=True,
                timeout=20,
            )
            self.assertEqual(chk.returncode, 0, f"Godot --check-only failed:\n{chk.stdout}\n{chk.stderr}")

            # 2) Headless SceneTree smoke check exercising shader load, transient light cap <= 2,
            #    wrapper Node3D hurt recoil, dust/weather/foliage emitters, max_alpha cap, and hitstop exit reset
            smoke_gd = proj / "smoke_check.gd"
            smoke_gd.write_text(
                "extends SceneTree\n"
                "const Kit = preload(\"res://hd2d_particle_vfx_kit.gd\")\n"
                "var _done := false\n"
                "func _process(_delta: float) -> bool:\n"
                "\tif _done:\n"
                "\t\treturn true\n"
                "\t_done = true\n"
                "\tvar k := Kit.new()\n"
                "\troot.add_child(k)\n"
                "\tk.spawn_elemental_skill_burst(Vector3.ZERO, \"thunder\", 1.5, Vector3.LEFT)\n"
                "\tvar capped_cnt := 0\n"
                "\tfor p in k._particles:\n"
                "\t\tif p.has(\"max_alpha\"):\n"
                "\t\t\tassert(float(p[\"max_alpha\"]) <= 0.781)\n"
                "\t\t\tcapped_cnt += 1\n"
                "\tassert(capped_cnt > 0)\n"
                "\tk._process(0.02)\n"
                "\tfor p in k._particles:\n"
                "\t\tif p.has(\"max_alpha\") and p[\"mat\"] is ShaderMaterial:\n"
                "\t\t\tvar tc: Color = (p[\"mat\"] as ShaderMaterial).get_shader_parameter(\"tint_color\")\n"
                "\t\t\tassert(tc.a <= 0.785)\n"
                "\tk.spawn_hurt_impact(Vector3.ZERO, Vector3.LEFT, \"blade\", 1.0)\n"
                "\tk.spawn_hurt_impact(Vector3.ZERO, Vector3.LEFT, \"fire\", 1.0)\n"
                "\tassert(k._lights.size() <= 2)\n"
                "\tvar wrapper := Node3D.new()\n"
                "\tvar spr := Sprite3D.new()\n"
                "\twrapper.add_child(spr)\n"
                "\troot.add_child(wrapper)\n"
                "\tKit.apply_hurt_recoil(wrapper, Vector3.LEFT, 0.4)\n"
                "\tKit.apply_hurt_recoil(wrapper, Vector3.LEFT, 0.4)\n"
                "\tassert(wrapper.has_meta(\"_ludus_hurt_base_pos\"))\n"
                "\tassert(wrapper.has_meta(\"_ludus_hurt_tween\"))\n"
                "\tassert(spr.modulate != Color.WHITE)\n"
                "\tvar dust := Kit.make_dust_motes(\"res://shaders/hd2d_vfx_particle.gdshader\")\n"
                "\tassert(dust != null and dust.name == \"HD2DStrideDust\" and not dust.emitting)\n"
                "\tvar dust_mat := (dust.mesh as QuadMesh).material as ShaderMaterial\n"
                "\tassert(dust_mat != null and int(dust_mat.get_shader_parameter(\"shape_mode\")) == 0)\n"
                "\tvar rain := Kit.make_weather_precipitation(\"res://shaders/hd2d_vfx_particle.gdshader\")\n"
                "\tvar leaves := Kit.make_drifting_foliage_motes(\"res://shaders/hd2d_vfx_particle.gdshader\")\n"
                "\tassert(rain != null and leaves != null)\n"
                "\tvar rain_mat := (rain.mesh as QuadMesh).material as ShaderMaterial\n"
                "\tassert(rain_mat != null)\n"
                "\tassert(int(rain_mat.get_shader_parameter(\"shape_mode\")) == 4)\n"
                "\tassert(float(rain_mat.get_shader_parameter(\"billboard_mode_flag\")) == 2.0)\n"
                "\tKit.trigger_hitstop(self, 0.05, 0.1)\n"
                "\tassert(Engine.time_scale < 0.5)\n"
                "\tdust.free()\n"
                "\train.free()\n"
                "\tleaves.free()\n"
                "\tk.free()\n"
                "\twrapper.free()\n"
                "\tassert(Engine.time_scale == 1.0)\n"
                "\treturn true\n",
                encoding="utf-8",
            )
            smoke = subprocess.run(
                [godot_bin, "--headless", "--path", str(proj), "--script", "res://smoke_check.gd"],
                capture_output=True,
                text=True,
                timeout=20,
            )
            self.assertEqual(smoke.returncode, 0, f"Godot smoke_check failed:\n{smoke.stdout}\n{smoke.stderr}")
            self.assertNotIn("SCRIPT ERROR", smoke.stdout + smoke.stderr)
            self.assertNotIn("Assertion failed", smoke.stdout + smoke.stderr)

    # ------------------------------------------------------------------
    # 5. hd2d_spriteframes_foundry.py: --locomotion-style {biped,hover}
    #    and isolated 1px border fleck stripping in `_enforce_1px_border`
    # ------------------------------------------------------------------
    def test_foundry_locomotion_style_hover_vs_biped_and_1px_fleck_stripping(self) -> None:
        # A. Isolated 1px border fleck stripping in `_enforce_1px_border`
        cell = np.zeros((24, 24, 4), dtype=np.uint8)
        # Outer 1px perimeter specks (must be cleared)
        cell[0, 5] = (255, 0, 0, 255)
        cell[-1, 5] = (255, 0, 0, 255)
        cell[5, 0] = (255, 0, 0, 255)
        cell[5, -1] = (255, 0, 0, 255)
        # Isolated 1px flecks on the inner 1px ring (zero 8-connected neighbors -> must be stripped)
        cell[1, 1] = (200, 200, 200, 255)
        cell[-2, 10] = (200, 200, 200, 255)
        cell[10, -2] = (200, 200, 200, 255)
        # Contiguous interior silhouette block touching inner ring (must be preserved!)
        cell[1:5, 16:20] = (60, 140, 220, 255)

        cleaned = foundry._enforce_1px_border(cell)
        self.assertEqual(int(cleaned[0, :, 3].sum()), 0)
        self.assertEqual(int(cleaned[-1, :, 3].sum()), 0)
        self.assertEqual(int(cleaned[:, 0, 3].sum()), 0)
        self.assertEqual(int(cleaned[:, -1, 3].sum()), 0)
        self.assertEqual(int(cleaned[1, 1, 3]), 0)
        self.assertEqual(int(cleaned[-2, 10, 3]), 0)
        self.assertEqual(int(cleaned[10, -2, 3]), 0)
        self.assertEqual(int(cleaned[1, 17, 3]), 255)
        self.assertEqual(int(cleaned[3, 18, 3]), 255)

        # B. `--locomotion-style hover` vs `biped`
        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            # Synthesize a contiguous serpentine/floating creature silhouette
            arr = np.zeros((128, 96, 4), dtype=np.uint8)
            arr[14:44, 34:62] = (95, 150, 175, 255)   # head/crest
            arr[44:96, 28:68] = (70, 120, 145, 255)   # torso
            arr[96:120, 22:74] = (55, 95, 120, 255)   # continuous lower coil/robe (no split legs)
            src_png = tmp_dir / "serpentine.png"
            Image.fromarray(arr, "RGBA").save(src_png)

            out_hover = tmp_dir / "out_hover"
            proc_hover = subprocess.run(
                [
                    sys.executable,
                    str(FOUNDRY_SCRIPT),
                    "--input",
                    str(src_png),
                    "--name",
                    "unit_hover",
                    "--out-dir",
                    str(out_hover),
                    "--res-prefix",
                    "res://assets/sprites/animated",
                    "--locomotion-style",
                    "hover",
                ],
                capture_output=True,
                text=True,
                check=True,
            )
            res_hover = json.loads(proc_hover.stdout)
            self.assertTrue(res_hover["ok"])
            meta_hover = json.loads((out_hover / "unit_hover_anim_meta.json").read_text(encoding="utf-8"))
            self.assertFalse(meta_hover["animations"]["walk"]["grounded"])
            self.assertFalse(meta_hover["qc"]["per_animation"]["walk"]["grounded"])
            # Hover walk bobs vertically (`foot_y1_per_frame` varies) without slicing legs
            hover_y1s = meta_hover["qc"]["per_animation"]["walk"]["foot_y1_per_frame"]
            self.assertGreater(max(hover_y1s) - min(hover_y1s), 0, "hover walk should exhibit vertical bobbing")
            self.assertEqual(meta_hover["qc"]["integrity"]["border_clipped_frames"], 0)
            self.assertEqual(meta_hover["qc"]["integrity"]["out_of_bounds_uvs"], 0)
            self.assertEqual(meta_hover["qc"]["integrity"]["empty_frames"], 0)

            sheet_hover = np.asarray(
                Image.open(out_hover / "unit_hover_anim_sheet.png").convert("RGBA"),
                dtype=np.uint8,
            )
            _assert_1px_transparent_border(self, sheet_hover, meta_hover["animations"])

            # Contrast with default `--locomotion-style biped`
            out_biped = tmp_dir / "out_biped"
            subprocess.run(
                [
                    sys.executable,
                    str(FOUNDRY_SCRIPT),
                    "--input",
                    str(src_png),
                    "--name",
                    "unit_biped",
                    "--out-dir",
                    str(out_biped),
                    "--res-prefix",
                    "res://assets/sprites/animated",
                    "--locomotion-style",
                    "biped",
                ],
                capture_output=True,
                text=True,
                check=True,
            )
            meta_biped = json.loads((out_biped / "unit_biped_anim_meta.json").read_text(encoding="utf-8"))
            self.assertTrue(meta_biped["animations"]["walk"]["grounded"])
            self.assertTrue(meta_biped["qc"]["per_animation"]["walk"]["grounded"])
            self.assertLessEqual(float(meta_biped["qc"]["per_animation"]["walk"]["max_foot_drift_px"]), 1.5)

    # ------------------------------------------------------------------
    # 6. hd2d_godot_gate.py: HD2D-UI-READABILITY-01
    # ------------------------------------------------------------------
    def test_gate_ui_readability_font_size_thresholds_and_vacuous_pass(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)

            # A. Vacuous pass: no font size overrides or Label3D font_size assignments
            root_vac = tmp_dir / "ui_vacuous"
            gp_vac = _build_minimal_godot_project(root_vac)
            (gp_vac / "scripts" / "hud.gd").write_text("extends Control\nfunc _ready(): pass\n", encoding="utf-8")
            rep_vac = gate.audit_hd2d_godot_project(root_vac, enforce_strict=False, enforce_commercial=False)
            self.assertIsNone(rep_vac["min_ui_font_size"])
            self.assertEqual(rep_vac["small_font_locations"], [])
            self.assertFalse(any("HD2D_SMALL_FONT_SIZE" in w for w in rep_vac["warnings"]))

            # B. Positive pass: HUD Control font_size >= 13 and Label3D font_size >= 13
            root_ok = tmp_dir / "ui_ok"
            gp_ok = _build_minimal_godot_project(root_ok)
            (gp_ok / "scripts" / "hud.gd").write_text(
                "extends Control\n"
                "func _ready() -> void:\n"
                "\tvar lbl := Label.new()\n"
                '\tlbl.add_theme_font_size_override("font_size", 14)\n'
                "\tvar pop := Label3D.new()\n"
                "\tpop.font_size = 24\n",
                encoding="utf-8",
            )
            rep_ok = gate.audit_hd2d_godot_project(root_ok, enforce_strict=False, enforce_commercial=False)
            self.assertEqual(rep_ok["min_ui_font_size"], 14)
            self.assertEqual(rep_ok["small_font_locations"], [])
            self.assertFalse(any("HD2D_SMALL_FONT_SIZE" in w for w in rep_ok["warnings"]))

            # C. Negative fail (warning): HUD Control font_size < 13 emits HD2D_SMALL_FONT_SIZE
            root_bad = tmp_dir / "ui_small"
            gp_bad = _build_minimal_godot_project(root_bad)
            (gp_bad / "scripts" / "hud.gd").write_text(
                "extends Control\n"
                "func _ready() -> void:\n"
                "\tvar lbl := Label.new()\n"
                '\tlbl.add_theme_font_size_override("font_size", 10)\n'
                "\tvar title := Label.new()\n"
                '\ttitle.add_theme_font_size_override("font_size", 18)\n',
                encoding="utf-8",
            )
            rep_bad = gate.audit_hd2d_godot_project(root_bad, enforce_strict=False, enforce_commercial=False)
            self.assertEqual(rep_bad["min_ui_font_size"], 10)
            self.assertEqual(len(rep_bad["small_font_locations"]), 1)
            self.assertIn("hud.gd:4(font_size=10)", rep_bad["small_font_locations"])
            self.assertTrue(any("HD2D_SMALL_FONT_SIZE" in w for w in rep_bad["warnings"]))

    # ------------------------------------------------------------------
    # 7. Peripheral cast/skill overlay protection & emoji glyph check
    # ------------------------------------------------------------------
    def test_foundry_peripheral_cast_skill_overlays_preserve_torso_and_cap_alpha(self) -> None:
        base = np.zeros((128, 120, 4), dtype=np.uint8)
        # Solid opaque character torso/head silhouette (x: 46..74 -> width 28, height 86)
        base[24:110, 46:74] = (118, 144, 186, 255)
        opaque = base[..., 3] > foundry.ALPHA_SOLID_THRESHOLD

        for step_idx in (0, 1, 2, 3):
            cast_out = foundry._apply_cast_aura(
                base, anchor_x=60.0, ground_y=110, src_w=44, src_h=86, intensity=0.95, step_idx=step_idx
            )
            self.assertTrue(
                np.array_equal(cast_out[opaque], base[opaque]),
                f"cast step {step_idx} overwrote opaque character pixels",
            )
            overlay_mask = (~opaque) & (cast_out[..., 3] > 0)
            self.assertTrue(bool(overlay_mask.any()), f"cast step {step_idx} should emit peripheral overlay")
            self.assertLessEqual(int(cast_out[overlay_mask, 3].max()), 135)

            skill_out = foundry._apply_skill_burst(
                base, facing=1, anchor_x=60.0, ground_y=110, src_w=44, src_h=86, step_idx=step_idx
            )
            self.assertTrue(
                np.array_equal(skill_out[opaque], base[opaque]),
                f"skill step {step_idx} overwrote opaque character pixels",
            )
            sk_overlay = (~opaque) & (skill_out[..., 3] > 0)
            self.assertTrue(bool(sk_overlay.any()), f"skill step {step_idx} should emit peripheral overlay")
            self.assertLessEqual(int(skill_out[sk_overlay, 3].max()), 135)

    def test_gate_ui_readability_detects_emoji_with_bundled_ttf_and_passes_cjk_ascii(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)

            # A. Positive: bundled .ttf with ASCII + CJK strings only -> zero emoji warnings
            root_clean = tmp_dir / "emoji_clean"
            gp_clean = _build_minimal_godot_project(root_clean)
            (gp_clean / "assets" / "fonts").mkdir(parents=True)
            (gp_clean / "assets" / "fonts" / "ui.ttf").write_bytes(b"\x00\x01\x00\x00")
            (gp_clean / "project.godot").write_text(
                'config_version=5\n[gui]\ntheme/custom_font="res://assets/fonts/ui.ttf"\n',
                encoding="utf-8",
            )
            (gp_clean / "scripts" / "hud.gd").write_text(
                "extends Control\n"
                "func _ready() -> void:\n"
                '\tvar msg := "HP 100 / 状态正常 [ATK]"\n',
                encoding="utf-8",
            )
            rep_clean = gate.audit_hd2d_godot_project(root_clean, enforce_strict=False, enforce_commercial=False)
            self.assertEqual(rep_clean["emoji_glyph_locations"], [])
            self.assertFalse(any("HD2D_UNSUPPORTED_EMOJI_GLYPH" in w for w in rep_clean["warnings"]))

            # B. Negative: bundled .ttf with emoji codepoints in .gd string literals -> warns
            root_emoji = tmp_dir / "emoji_bad"
            shutil.copytree(root_clean, root_emoji)
            (root_emoji / "godot_project" / "scripts" / "hud.gd").write_text(
                "extends Control\n"
                "func _ready() -> void:\n"
                '\tvar icon := "\u2694 \U0001f525"\n',
                encoding="utf-8",
            )
            rep_emoji = gate.audit_hd2d_godot_project(root_emoji, enforce_strict=False, enforce_commercial=False)
            self.assertGreaterEqual(len(rep_emoji["emoji_glyph_locations"]), 1)
            self.assertTrue(any("HD2D_UNSUPPORTED_EMOJI_GLYPH" in w for w in rep_emoji["warnings"]))

    # ------------------------------------------------------------------
    # 8. hd2d_godot_gate.py: HD2D-GDSCRIPT-FMT-01
    # ------------------------------------------------------------------
    def test_gate_gdscript_format_ternary_mismatch_positive_and_negative(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)

            # A. Positive: safe ternary formatting (both branches match, or `%` applied inside branch)
            root_ok = tmp_dir / "fmt_ok"
            gp_ok = _build_minimal_godot_project(root_ok)
            (gp_ok / "scripts" / "ui_fmt.gd").write_text(
                "extends Node\n"
                "func _fmt(flag: bool, val: String) -> String:\n"
                '\tvar a := ("%s +" if flag else "%s -") % val\n'
                '\tvar b := (("Mode %s" % val) if flag else "Default Mode")\n'
                "\treturn a + b\n",
                encoding="utf-8",
            )
            rep_ok = gate.audit_hd2d_godot_project(root_ok, enforce_strict=True, enforce_commercial=True)
            self.assertEqual(rep_ok["format_ternary_mismatch_locations"], [])
            self.assertFalse(any("HD2D_FORMAT_TERNARY_MISMATCH" in x for x in rep_ok["issues"] + rep_ok["warnings"]))

            # B. Negative: parenthesized ternary `%` where one branch lacks `%[sdfoxX]`
            root_bad = tmp_dir / "fmt_bad"
            gp_bad = _build_minimal_godot_project(root_bad)
            (gp_bad / "scripts" / "ui_fmt.gd").write_text(
                "extends Node\n"
                "func _fmt(flag: bool, val: int) -> String:\n"
                '\treturn ("Cost %d" if flag else "Free") % val\n',
                encoding="utf-8",
            )
            rep_bad_warn = gate.audit_hd2d_godot_project(root_bad, enforce_strict=False, enforce_commercial=False)
            self.assertEqual(rep_bad_warn["format_ternary_mismatch_locations"], ["ui_fmt.gd:3"])
            self.assertTrue(any("HD2D_FORMAT_TERNARY_MISMATCH" in w for w in rep_bad_warn["warnings"]))

            rep_bad_strict = gate.audit_hd2d_godot_project(root_bad, enforce_strict=True, enforce_commercial=True)
            self.assertFalse(rep_bad_strict["hd2d_godot_ok"])
            self.assertEqual(rep_bad_strict["format_ternary_mismatch_locations"], ["ui_fmt.gd:3"])
            self.assertTrue(any("HD2D_FORMAT_TERNARY_MISMATCH" in e for e in rep_bad_strict["issues"]))

    def test_v82_char_style_blender_doll_ban_and_front_back_walk_stride(self) -> None:
        """Verifies HD2D-CHAR-STYLE-01 blocks Blender primitive-doll sprite renderers and HD2D-LOCO-STRIDE-02 repairs frozen front/back walk rows."""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _build_minimal_godot_project(root)
            scripts_dir = root / "scripts"
            scripts_dir.mkdir(parents=True, exist_ok=True)
            (scripts_dir / "render_sprites_blender.py").write_text(
                "import bpy\n"
                "bpy.ops.mesh.primitive_uv_sphere_add()\n"
                "OUT = 'godot_project/assets/sprites/animated/npc_sheet.png'\n",
                encoding="utf-8",
            )
            bad = gate.audit_hd2d_godot_project(root, enforce_strict=True, enforce_commercial=True)
            self.assertFalse(bad["hd2d_godot_ok"])
            self.assertIn("render_sprites_blender.py", bad["blender_doll_sprite_scripts"])
            self.assertTrue(any("HD2D_CHAR_BLENDER_DOLL_STYLE_CLASH" in e for e in bad["issues"]))

            # Verify front/back frozen stride repair creates real alternating boot lift
            cw, ch = 80, 120
            fr = np.zeros((ch, cw, 4), dtype=np.uint8)
            fr[16:96, 24:56] = (180, 200, 220, 255)   # Torso
            fr[96:116, 26:37] = (60, 45, 35, 255)     # Left boot
            fr[96:116, 43:54] = (60, 45, 35, 255)     # Right boot
            repaired = foundry.enhance_frozen_front_back_walk_stride([fr.copy() for _ in range(4)], ground_y=115)
            self.assertEqual(len(repaired), 4)
            # Frame 0 lifts left boot, Frame 2 lifts right boot -> distinct boot silhouettes!
            diff_0_2 = float(np.abs((repaired[0][94:117, :, 3] > 24).astype(np.float32) - (repaired[2][94:117, :, 3] > 24).astype(np.float32)).sum())
            self.assertGreater(diff_0_2, 20.0)

    def test_v83_zone_spawn_parity_and_slit_free_cloak_sway(self) -> None:
        """Verifies HD2D-ZONE-SPAWN-01 catches missing return-spawn routing and rigid pose cloak sway never tears vertical slits."""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            gp = _build_minimal_godot_project(root)
            (gp / "scripts" / "zone_a.gd").write_text(
                "extends Node3D\nfunc _ready():\n\tHD2DPhysicsBoundaryKit.add_zone_exit_trigger(self, 'ExitE', Vector3.ZERO, Vector3.ONE)\n",
                encoding="utf-8",
            )
            (gp / "scripts" / "zone_b.gd").write_text(
                "extends Node3D\nfunc _ready():\n\tHD2DPhysicsBoundaryKit.add_zone_exit_trigger(self, 'ExitW', Vector3.ZERO, Vector3.ONE)\n",
                encoding="utf-8",
            )
            bad = gate.audit_hd2d_godot_project(root, enforce_strict=False, enforce_commercial=False)
            self.assertFalse(bad["has_zone_spawn_routing"])
            self.assertTrue(any("HD2D_ZONE_MISSING_SPAWN_PARITY" in w for w in bad["warnings"]))

            (gp / "scripts" / "zone_a.gd").write_text(
                "extends Node3D\nvar entry_spawn: String = 'default'\nfunc _ready():\n\tHD2DPhysicsBoundaryKit.add_zone_exit_trigger(self, 'ExitE', Vector3.ZERO, Vector3.ONE)\n",
                encoding="utf-8",
            )
            good = gate.audit_hd2d_godot_project(root, enforce_strict=False, enforce_commercial=False)
            self.assertTrue(good["has_zone_spawn_routing"])
            self.assertFalse(any("HD2D_ZONE_MISSING_SPAWN_PARITY" in w for w in good["warnings"]))

            # Verify rigid pose with cloak_tail_shift_x=3 leaves ZERO interior hollow vertical slits!
            src = np.zeros((100, 60, 4), dtype=np.uint8)
            src[10:95, 6:54] = (140, 120, 100, 255)
            anatomy = foundry._analyze_anatomy(src)
            posed = foundry._render_rigid_pixel_pose(
                src, 100, 130, 50.0, 125, 30.0, anatomy, cloak_tail_shift_x=3
            )
            # Every horizontal scanline in mid-torso [35..65] must remain a single contiguous opaque run (0 interior holes!)
            for y in range(55, 85):
                row = posed[y, :, 3] > 24
                xs = np.where(row)[0]
                if len(xs) > 4:
                    self.assertEqual(int(row[xs[0] : xs[-1] + 1].sum()), int(xs[-1] - xs[0] + 1))

    def test_v83_no_dev_cheat_hud_exposed(self) -> None:
        """Verifies HD2D-NO-DEV-CHEAT-HUD-01 rejects shipped dev-skip hotkey labels like [F2] in commercial HUDs."""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            gp = _build_minimal_godot_project(root)
            (gp / "scripts" / "hud_dev.gd").write_text(
                'extends Node\nfunc _ready():\n\tvar b := Button.new()\n\tb.text = "Skip to Boss [F2]"\n',
                encoding="utf-8",
            )
            bad = gate.audit_hd2d_godot_project(root, enforce_strict=True, enforce_commercial=True)
            self.assertFalse(bad["hd2d_godot_ok"])
            self.assertEqual(bad["dev_cheat_hud_locations"], ["hud_dev.gd:4"])
            self.assertTrue(any("HD2D_DEV_CHEAT_HUD_EXPOSED" in e for e in bad["issues"]))

            (gp / "scripts" / "hud_dev.gd").write_text(
                'extends Node\nfunc _ready():\n\tvar b := Button.new()\n\tb.text = "Pause / Save [ESC]"\n',
                encoding="utf-8",
            )
            good = gate.audit_hd2d_godot_project(root, enforce_strict=True, enforce_commercial=True)
            self.assertEqual(good["dev_cheat_hud_locations"], [])
            self.assertFalse(any("HD2D_DEV_CHEAT_HUD_EXPOSED" in e for e in good["issues"]))

    def test_v84_occlusion_rim_and_mobile_responsive_gates(self) -> None:
        """Verifies HD2D-OCCLUSION-RIM-01 and HD2D-MOBILE-RESPONSIVE-01 catch missing occlusion rim & mobile touch dev clutter."""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            gp = _build_minimal_godot_project(root)
            (gp / "scripts" / "actor.gd").write_text(
                "extends Node3D\nvar s := AnimatedSprite3D.new()\n",
                encoding="utf-8",
            )
            (gp / "scripts" / "touch.gd").write_text(
                "extends CanvasLayer\nsignal quick_battle_pressed\nfunc _ready():\n\tvar _x := InputEventScreenTouch.new()\n",
                encoding="utf-8",
            )
            bad = gate.audit_hd2d_godot_project(root, enforce_strict=True, enforce_commercial=True)
            self.assertFalse(bad["has_occlusion_rim_pass"])
            self.assertTrue(bad["mobile_touch_dev_clutter"])
            self.assertTrue(any("HD2D_OCCLUSION_RIM_MISSING" in w for w in bad["warnings"]))
            self.assertTrue(any("HD2D_MOBILE_TOUCH_DEV_CLUTTER" in e for e in bad["issues"]))

            (gp / "shaders").mkdir(parents=True, exist_ok=True)
            (gp / "shaders" / "hd2d_occluded_silhouette.gdshader").write_text(
                "shader_type spatial;\nrender_mode unshaded, depth_test_disabled, depth_draw_never;\n",
                encoding="utf-8",
            )
            (gp / "scripts" / "touch.gd").write_text(
                "extends CanvasLayer\nfunc _ready():\n\tvar _x := InputEventScreenTouch.new()\n\tget_viewport().size_changed.connect(_update_responsive_layout)\nfunc _update_responsive_layout(): pass\n",
                encoding="utf-8",
            )
            good = gate.audit_hd2d_godot_project(root, enforce_strict=True, enforce_commercial=True)
            self.assertTrue(good["has_occlusion_rim_pass"])
            self.assertTrue(good["has_mobile_responsive_hud"])
            self.assertFalse(good["mobile_touch_dev_clutter"])

    def test_v85_dynamic_weather_system_gate(self) -> None:
        """Verifies HD2D-WEATHER-SYS-01 warns when exploration lacks a dynamic multi-state weather controller and passes once wired."""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            gp = _build_minimal_godot_project(root)
            (gp / "scripts" / "walk.gd").write_text(
                'extends Node3D\nfunc _physics_process(_d):\n\tvar _v := Input.get_vector("move_left", "move_right", "move_up", "move_down")\n',
                encoding="utf-8",
            )
            bad = gate.audit_hd2d_godot_project(root, enforce_strict=False, enforce_commercial=False)
            self.assertFalse(bad["has_dynamic_weather_system"])
            self.assertTrue(any("HD2D_WEATHER_SYSTEM_STATIC" in w for w in bad["warnings"]))

            (gp / "scripts" / "weather.gd").write_text(
                "class_name HD2DWeatherController\nextends Node3D\nfunc trigger_lightning_strike(): pass\nfunc get_wind_sway(t: float) -> float: return sin(t)\nfunc setup(): var c := Curve.new(); var p := CPUParticles3D.new(); p.scale_amount_curve = c\n",
                encoding="utf-8",
            )
            (gp / "shaders").mkdir(parents=True, exist_ok=True)
            (gp / "shaders" / "hd2d_vfx_particle.gdshader").write_text(
                "shader_type spatial;\nuniform float slant_rad = 0.0;\n",
                encoding="utf-8",
            )
            good = gate.audit_hd2d_godot_project(root, enforce_strict=False, enforce_commercial=False)
            self.assertTrue(good["has_dynamic_weather_system"])
            self.assertTrue(good["has_weather_particle_craft"])
            self.assertFalse(any("HD2D_WEATHER_SYSTEM_STATIC" in w for w in good["warnings"]))
            self.assertFalse(any("HD2D_WEATHER_PARTICLE_CRAFT_MISSING" in w for w in good["warnings"]))

    def test_v88_weather_world_and_character_interaction_gate(self) -> None:
        """Verifies HD2D-WEATHER-INTERACTION-01 catches uncoupled weather-on-actor projects and passes with puddles + actor wetness/shelter."""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            gp = _build_minimal_godot_project(root)
            (gp / "scripts" / "actor.gd").write_text(
                "extends Node3D\nvar s := AnimatedSprite3D.new()\n",
                encoding="utf-8",
            )
            (gp / "scripts" / "weather.gd").write_text(
                "class_name HD2DWeatherController\nextends Node3D\nfunc trigger_lightning_strike(): pass\nfunc get_wind_sway(t: float) -> float: return sin(t)\nfunc setup(): var c := Curve.new(); var p := CPUParticles3D.new(); p.scale_amount_curve = c\n",
                encoding="utf-8",
            )
            (gp / "shaders").mkdir(parents=True, exist_ok=True)
            (gp / "shaders" / "hd2d_vfx_particle.gdshader").write_text(
                "shader_type spatial;\nuniform float slant_rad = 0.0;\n",
                encoding="utf-8",
            )
            bad = gate.audit_hd2d_godot_project(root, enforce_strict=False, enforce_commercial=False)
            self.assertFalse(bad["has_weather_ground_puddles"])
            self.assertFalse(bad["has_weather_character_coupling"])
            self.assertTrue(any("HD2D_WEATHER_WORLD_CHAR_UNCOUPLED" in w for w in bad["warnings"]))

            (gp / "shaders" / "hd2d_rain_puddle.gdshader").write_text(
                "shader_type spatial;\nuniform float puddle_amount = 0.8;\n",
                encoding="utf-8",
            )
            (gp / "shaders" / "hd2d_actor_weather.gdshader").write_text(
                "shader_type spatial;\nuniform float wetness = 0.0;\nuniform float snow_frost = 0.0;\n",
                encoding="utf-8",
            )
            (gp / "scripts" / "weather.gd").write_text(
                "class_name HD2DWeatherController\nextends Node3D\nfunc trigger_lightning_strike(): pass\nfunc get_wind_sway(t: float) -> float: return sin(t)\nfunc add_puddle_zone(_p, _s): pass\nfunc is_position_sheltered(_p) -> bool: return false\nfunc setup(): var c := Curve.new(); var p := CPUParticles3D.new(); p.scale_amount_curve = c\n",
                encoding="utf-8",
            )
            good = gate.audit_hd2d_godot_project(root, enforce_strict=False, enforce_commercial=False)
            self.assertTrue(good["has_weather_ground_puddles"])
            self.assertTrue(good["has_weather_character_coupling"])
            self.assertFalse(any("HD2D_WEATHER_WORLD_CHAR_UNCOUPLED" in w for w in good["warnings"]))

    def test_v89_day_night_planar_reflection_and_clear_water_gates(self) -> None:
        """Verifies HD2D-DAYNIGHT-WATER-REFLECTION-01 catches missing Day/Night cycle, planar puddle reflections, and opaque murky water."""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            gp = _build_minimal_godot_project(root)
            (gp / "scripts" / "actor.gd").write_text(
                "extends Node3D\nvar s := AnimatedSprite3D.new()\n",
                encoding="utf-8",
            )
            (gp / "scripts" / "weather.gd").write_text(
                "class_name HD2DWeatherController\nextends Node3D\nfunc trigger_lightning_strike(): pass\nfunc get_wind_sway(t: float) -> float: return sin(t)\nfunc add_puddle_zone(_p, _s): pass\nfunc is_position_sheltered(_p) -> bool: return false\nfunc setup(): var c := Curve.new(); var p := CPUParticles3D.new(); p.scale_amount_curve = c\n",
                encoding="utf-8",
            )
            (gp / "shaders").mkdir(parents=True, exist_ok=True)
            (gp / "shaders" / "hd2d_vfx_particle.gdshader").write_text("shader_type spatial;\nuniform float slant_rad = 0.0;\n", encoding="utf-8")
            (gp / "shaders" / "hd2d_rain_puddle.gdshader").write_text("shader_type spatial;\nuniform float puddle_amount = 0.8;\n", encoding="utf-8")
            (gp / "shaders" / "hd2d_actor_weather.gdshader").write_text("shader_type spatial;\nuniform float snow_frost = 0.0;\n", encoding="utf-8")
            (gp / "shaders" / "hd2d_water.gdshader").write_text("shader_type spatial;\nvoid fragment() { ALBEDO = vec3(0.05); }\n", encoding="utf-8")

            bad = gate.audit_hd2d_godot_project(root, enforce_strict=False, enforce_commercial=False)
            self.assertFalse(bad["has_day_night_cycle"])
            self.assertFalse(bad["has_planar_puddle_reflection"])
            self.assertFalse(bad["has_translucent_clear_water"])
            self.assertTrue(any("HD2D_DAY_NIGHT_CYCLE_MISSING" in w for w in bad["warnings"]))
            self.assertTrue(any("HD2D_PUDDLE_PLANAR_REFLECTION_MISSING" in w for w in bad["warnings"]))
            self.assertTrue(any("HD2D_WATER_OPAQUE_MURKY" in w for w in bad["warnings"]))

            (gp / "scripts" / "weather.gd").write_text(
                "class_name HD2DWeatherController\nextends Node3D\nvar vp := SubViewport.new()\nfunc trigger_lightning_strike(): pass\nfunc get_wind_sway(t: float) -> float: return sin(t)\nfunc add_puddle_zone(_p, _s): pass\nfunc is_position_sheltered(_p) -> bool: return false\nfunc cycle_time_of_day() -> String: return 'day'\nfunc setup(): var c := Curve.new(); var p := CPUParticles3D.new(); p.scale_amount_curve = c\n",
                encoding="utf-8",
            )
            (gp / "shaders" / "hd2d_rain_puddle.gdshader").write_text(
                "shader_type spatial;\nuniform sampler2D planar_refl_tex;\n",
                encoding="utf-8",
            )
            (gp / "shaders" / "hd2d_water.gdshader").write_text(
                "shader_type spatial;\nvoid fragment() { ALBEDO = vec3(0.1, 0.4, 0.5); ALPHA = 0.42; }\n",
                encoding="utf-8",
            )
            (gp / "shaders" / "hd2d_riverbed_caustics.gdshader").write_text(
                "shader_type spatial;\nuniform float caustic_strength = 1.0;\n",
                encoding="utf-8",
            )
            good = gate.audit_hd2d_godot_project(root, enforce_strict=False, enforce_commercial=False)
            self.assertTrue(good["has_day_night_cycle"])
            self.assertTrue(good["has_planar_puddle_reflection"])
            self.assertTrue(good["has_translucent_clear_water"])
            self.assertFalse(any("HD2D_DAY_NIGHT_CYCLE_MISSING" in w for w in good["warnings"]))
            self.assertFalse(any("HD2D_PUDDLE_PLANAR_REFLECTION_MISSING" in w for w in good["warnings"]))
            self.assertFalse(any("HD2D_WATER_OPAQUE_MURKY" in w for w in good["warnings"]))

    def test_v811_roof_cutaway_gate_and_headless_builder(self) -> None:
        """Verifies HD2D-ROOF-CUTAWAY-01 bans roof scale shrink, requires opaque cutaway shader for .glb worlds, and tests godot_headless_builder GST2/PCK v4."""
        import struct
        sys.path.insert(0, str(FOUNDRY_DIR))
        import godot_headless_builder as ghb

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            gp = _build_minimal_godot_project(root)
            (gp / "assets" / "models").mkdir(parents=True, exist_ok=True)
            (gp / "assets" / "models" / "inn.glb").write_bytes(b"glTF")
            (gp / "assets" / "models" / "stall.glb").write_bytes(b"glTF")
            (gp / "scripts" / "town.gd").write_text(
                'extends Node3D\nvar _inn_roof_node: Node3D = null\nfunc _physics_process(_d):\n\tvar _v := Input.get_vector("move_left", "move_right", "move_up", "move_down")\nfunc _fade():\n\tvar tw := create_tween()\n\ttw.tween_property(_inn_roof_node, "scale", Vector3.ONE * 0.01, 0.45)\n',
                encoding="utf-8",
            )
            bad = gate.audit_hd2d_godot_project(root, enforce_strict=True, enforce_commercial=True)
            self.assertFalse(bad["hd2d_godot_ok"])
            self.assertEqual(bad["roof_scale_shrink_files"], ["town.gd"])
            self.assertFalse(bad["has_roof_cutaway_shader"])
            self.assertTrue(any("HD2D_ROOF_SCALE_SHRINK_BANNED" in e for e in bad["issues"]))
            self.assertTrue(any("HD2D_ROOF_CUTAWAY_MISSING" in w for w in bad["warnings"]))

            (gp / "scripts" / "town.gd").write_text(
                'class_name TownWorld\nextends Node3D\nvar rc := HD2DRoofCutawayController.new()\nfunc _physics_process(_d):\n\tvar _v := Input.get_vector("move_left", "move_right", "move_up", "move_down")\n',
                encoding="utf-8",
            )
            (gp / "shaders").mkdir(parents=True, exist_ok=True)
            (gp / "shaders" / "hd2d_roof_cutaway.gdshader").write_text(
                "shader_type spatial;\nuniform float cutaway_amount = 0.0;\n",
                encoding="utf-8",
            )
            good = gate.audit_hd2d_godot_project(root, enforce_strict=True, enforce_commercial=True)
            self.assertEqual(good["roof_scale_shrink_files"], [])
            self.assertTrue(good["has_roof_cutaway_shader"])
            self.assertFalse(any("HD2D_ROOF_SCALE_SHRINK_BANNED" in x for x in good["issues"] + good["warnings"]))
            self.assertFalse(any("HD2D_ROOF_CUTAWAY_MISSING" in w for w in good["warnings"]))

            # Test godot_headless_builder GST2 .ctex + global_script_class_cache + PCK v4
            (gp / "assets" / "textures").mkdir(parents=True, exist_ok=True)
            img = Image.new("RGBA", (32, 32), (120, 150, 180, 255))
            png_p = gp / "assets" / "textures" / "stone.png"
            img.save(png_p)
            ctex_p = gp / ".godot" / "imported" / "stone.ctex"
            w, h, lvls = ghb.compile_png_to_ctex(png_p, ctex_p, generate_mipmaps=True)
            self.assertEqual((w, h, lvls), (32, 32, 6))
            raw_ctex = ctex_p.read_bytes()
            self.assertEqual(raw_ctex[:4], b"GST2")
            cc = ghb.generate_global_script_class_cache(gp)
            self.assertGreaterEqual(cc, 1)
            pck_p = root / "dist" / "index.pck"
            n_ent, n_sz = ghb.pack_pck_v4(gp, pck_p)
            self.assertGreaterEqual(n_ent, 3)
            self.assertEqual(pck_p.read_bytes()[:4], b"GDPC")
            _, ver, _, _, _, flags, fbase, _ = struct.unpack("<4sIIIIIQQ", pck_p.read_bytes()[:40])
            self.assertEqual((ver, flags, fbase), (4, 2, 112))

    def test_v812_cleanroom_introspection_gates(self) -> None:
        """Verifies v8.12 gates: HD2D-GDSCRIPT-TYPED-ARR-01, HD2D-BATTLE-FLOOR-01, and HD2D-OVERWORLD-CAM-FRAMING-01."""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            gp = _build_minimal_godot_project(root)
            (gp / "scripts" / "overworld.gd").write_text(
                'extends Node3D\nfunc _ready():\n\tvar arr: Array[String] = ["a"] if true else ["b"]\n\tcamera_rig.configure_mode("overworld", -24.0, 26.0, 14.5)\n',
                encoding="utf-8",
            )
            (gp / "scripts" / "battle.gd").write_text(
                'extends Node3D\nconst FLOOR := "res://assets/textures/hd2d/px_stone_flag.png"\nvar boost_level := 0\nvar revealed_weaknesses := []\n',
                encoding="utf-8",
            )
            bad = gate.audit_hd2d_godot_project(root, enforce_strict=True, enforce_commercial=True)
            self.assertFalse(bad["hd2d_godot_ok"])
            self.assertEqual(bad["typed_array_ternary_locations"], ["overworld.gd:3"])
            self.assertEqual(bad["battle_brick_floor_files"], ["battle.gd"])
            self.assertEqual(bad["tight_overworld_cam_files"], ["overworld.gd(dist=14.5)"])
            self.assertTrue(any("HD2D_TYPED_ARRAY_TERNARY_CRASH" in e for e in bad["issues"]))
            self.assertTrue(any("HD2D_BATTLE_ARENA_BRICK_FLOOR" in w for w in bad["warnings"]))
            self.assertTrue(any("HD2D_TOWN_CAM_TOO_TIGHT" in w for w in bad["warnings"]))

            (gp / "scripts" / "overworld.gd").write_text(
                'extends Node3D\nfunc _ready():\n\tvar arr: Array[String] = ["a"]\n\tcamera_rig.configure_mode("overworld", -21.5, 26.5, 20.6)\n',
                encoding="utf-8",
            )
            (gp / "scripts" / "battle.gd").write_text(
                'extends Node3D\nconst FLOOR := "res://assets/textures/hd2d/px_sanctum_floor.png"\nvar boost_level := 0\nvar revealed_weaknesses := []\n',
                encoding="utf-8",
            )
            good = gate.audit_hd2d_godot_project(root, enforce_strict=True, enforce_commercial=True)
            self.assertEqual(good["typed_array_ternary_locations"], [])
            self.assertEqual(good["battle_brick_floor_files"], [])
            self.assertEqual(good["tight_overworld_cam_files"], [])

    def test_v813_multi_chapter_dedup_and_party_texel_unification(self) -> None:
        """Verifies v8.13 gates: HD2D-MULTI-SCENE-DEDUP-01 and HD2D-TEXEL-UNIFY-01."""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            gp = _build_minimal_godot_project(root)
            (gp / "scripts" / "overworld_ch1.gd").write_text("extends Node3D\n", encoding="utf-8")
            (gp / "scripts" / "overworld_ch2.gd").write_text("extends Node3D\n", encoding="utf-8")

            anim_dir = gp / "assets" / "sprites" / "animated"
            anim_dir.mkdir(parents=True, exist_ok=True)
            dir8_keys = ("walk_s", "walk_n", "walk_e", "walk_w", "walk_ne", "walk_nw", "walk_se", "walk_sw")

            def _write_dir8_actor(stem: str, cell_h: int) -> None:
                im = Image.new("RGBA", (128, cell_h), (80, 140, 200, 255))
                im.save(anim_dir / f"{stem}_anim_sheet.png")
                meta = {
                    "animations": {
                        k: {"regions": [{"x": 0, "y": 0, "w": 64, "h": cell_h}]}
                        for k in dir8_keys
                    }
                }
                (anim_dir / f"{stem}_anim_meta.json").write_text(json.dumps(meta), encoding="utf-8")

            _write_dir8_actor("hero_alpha", 140)
            _write_dir8_actor("hero_beta", 320)

            bad = gate.audit_hd2d_godot_project(root, enforce_strict=True, enforce_commercial=True)
            self.assertFalse(bad["hd2d_godot_ok"])
            self.assertEqual(bad["duplicate_scene_clone_files"], ["overworld_ch1.gd", "overworld_ch2.gd"])
            self.assertGreater(bad["party_scale_height_ratio"], 2.0)
            self.assertTrue(any("HD2D_DUPLICATE_SCENE_CLONE_RISK" in w for w in bad["warnings"]))
            self.assertTrue(any("HD2D_PARTY_SCALE_MISMATCH" in e for e in bad["issues"]))

            # Fix both: consolidate to single parameterized script + normalize second actor height to 160px
            (gp / "scripts" / "overworld_ch1.gd").unlink()
            (gp / "scripts" / "overworld_ch2.gd").unlink()
            (gp / "scripts" / "overworld_scene.gd").write_text("extends Node3D\n", encoding="utf-8")
            _write_dir8_actor("hero_beta", 160)

            good = gate.audit_hd2d_godot_project(root, enforce_strict=True, enforce_commercial=True)
            self.assertEqual(good["duplicate_scene_clone_files"], [])
            self.assertLessEqual(good["party_scale_height_ratio"], 1.2)
            self.assertFalse(any("HD2D_DUPLICATE_SCENE_CLONE_RISK" in w for w in good["warnings"]))
            self.assertFalse(any("HD2D_PARTY_SCALE_MISMATCH" in x for x in good["issues"] + good["warnings"]))

    def test_v814_room_cutaway_and_mobile_thermal_gate(self) -> None:
        """Verifies v8.14 gates: HD2D-ROOM-FRONT-CUTAWAY-01 and HD2D-MOBILE-THERMAL-GOV-01."""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            gp = _build_minimal_godot_project(root)
            (gp / "scripts" / "overworld.gd").write_text(
                "extends Node3D\n"
                "var rc := HD2DRoofCutawayController.new()\n"
                "var cam := HD2DCameraRig.new()\n"
                "var wc := HD2DWeatherController.new()\n"
                "var touch := HD2DMobileTouchOverlay.new()\n",
                encoding="utf-8",
            )
            bad = gate.audit_hd2d_godot_project(root, enforce_strict=True, enforce_commercial=True)
            self.assertFalse(bad["has_room_front_wall_cutaway"])
            self.assertFalse(bad["has_mobile_thermal_gov"])
            self.assertTrue(any("HD2D_ROOM_FRONT_WALL_OPAQUE" in w for w in bad["warnings"]))
            self.assertTrue(any("HD2D_MOBILE_THERMAL_OR_FRUSTUM_MISSING" in w for w in bad["warnings"]))

            (gp / "scripts" / "overworld.gd").write_text(
                "extends Node3D\n"
                "var rc := HD2DRoofCutawayController.new()\n"
                "var cam := HD2DCameraRig.new()\n"
                "var wc := HD2DWeatherController.new()\n"
                "var touch := HD2DMobileTouchOverlay.new()\n"
                "func _ready():\n"
                "\tEngine.max_fps = 45\n"
                "\trc.register_building_cutaway(self, AABB())\n"
                "\tcam.set_follow_actor(Vector3.ZERO, Vector3.ZERO)\n"
                "\tvar mode := SubViewport.UPDATE_DISABLED\n",
                encoding="utf-8",
            )
            good = gate.audit_hd2d_godot_project(root, enforce_strict=True, enforce_commercial=True)
            self.assertTrue(good["has_room_front_wall_cutaway"])
            self.assertTrue(good["has_mobile_thermal_gov"])
            self.assertFalse(any("HD2D_ROOM_FRONT_WALL_OPAQUE" in w for w in good["warnings"]))
            self.assertFalse(any("HD2D_MOBILE_THERMAL_OR_FRUSTUM_MISSING" in w for w in good["warnings"]))

    def test_v817_longform_jrpg_campaign_kit_and_gate(self) -> None:
        """Verifies v8.17 hd2d_jrpg_campaign_kit.gd & --long-form gate (HD2D-LONGFORM-PROGRESSION-01 / EXPLORATION-01)."""
        kit_path = RUNTIME_GODOT_DIR / "hd2d_jrpg_campaign_kit.gd"
        self.assertTrue(kit_path.is_file(), f"Missing canonical kit: {kit_path}")
        kit_src = kit_path.read_text(encoding="utf-8")
        self.assertIn("class_name HD2DJRPGCampaignKit", kit_src)
        self.assertIn("static func exp_for_next_level", kit_src)
        self.assertIn("static func award_party_exp", kit_src)
        self.assertIn("static func format_playtime", kit_src)

        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)

            # 1. Short 1-chapter project: default enforce_long_form=False passes with 0 long-form errors
            short_root = tmp_dir / "short_demo"
            gp_short = _build_minimal_godot_project(short_root)
            (gp_short / "scripts" / "demo.gd").write_text("extends Node3D\n", encoding="utf-8")

            short_default = gate.audit_hd2d_godot_project(short_root, enforce_long_form=False)
            self.assertEqual(short_default["chapter_count"], 1)
            self.assertFalse(
                any(
                    "HD2D_LONGFORM_SYSTEMS_INCOMPLETE" in e or "HD2D_LONGFORM_CAMPAIGN_TOO_SHORT" in e
                    for e in short_default["issues"]
                )
            )

            # 2. Same 1-chapter short project fails with enforce_long_form=True
            short_lf = gate.audit_hd2d_godot_project(short_root, enforce_long_form=True)
            self.assertFalse(short_lf["hd2d_godot_ok"])
            self.assertTrue(any("HD2D_LONGFORM_SYSTEMS_INCOMPLETE" in e for e in short_lf["issues"]))
            self.assertTrue(any("HD2D_LONGFORM_CAMPAIGN_TOO_SHORT" in e for e in short_lf["issues"]))
            self.assertLess(short_lf["estimated_campaign_hours"], 12.0)

            # 3. Battle script mutating Engine.time_scale outside hitstop emits HD2D_GLOBAL_TIMESCALE_MUTATION
            (gp_short / "scripts" / "battle_scene.gd").write_text(
                "extends Node3D\n"
                "var battle_speed_mult := 2.0\n"
                "func _on_toggle_speed() -> void:\n"
                "\tEngine.time_scale = 2.0\n"
                "func trigger_hitstop() -> void:\n"
                "\tEngine.time_scale = 0.08\n",
                encoding="utf-8",
            )
            ts_rep = gate.audit_hd2d_godot_project(short_root, enforce_long_form=False)
            self.assertTrue(any("HD2D_GLOBAL_TIMESCALE_MUTATION" in w for w in ts_rep["warnings"]))
            self.assertTrue(any("battle_scene.gd:4" in w for w in ts_rep["warnings"]))
            self.assertFalse(any("battle_scene.gd:6" in w for w in ts_rep["warnings"]))

            # 4. 12-chapter synthetic long-form fixture passes enforce_long_form=True cleanly
            lf_root = tmp_dir / "longform_jrpg"
            gp_lf = _build_minimal_godot_project(lf_root)
            chapters_lit = ", ".join(f'"ch{i}_arc"' for i in range(1, 13))
            quests_lit = ", ".join(f'"sq_quest_{i}"' for i in range(1, 16))
            (gp_lf / "scripts" / "campaign_registry.gd").write_text(
                "extends Node\n"
                f"const CHAPTER_ORDER: Array[String] = [{chapters_lit}]\n"
                f"const SIDE_QUEST_IDS: Array[String] = [{quests_lit}]\n"
                "const SAVE_SLOT_FMT := 'user://save_slot_%d.json'\n"
                "var opened_chests := {}\n"
                "var quests_state := {}\n"
                "var bestiary_seen := {}\n"
                "var abyss_highest_cleared := 0\n"
                "var playtime_sec := 0.0\n"
                "var battle_speed_mult := 1.0\n"
                "var battle_auto_mode := false\n"
                "func _setup() -> void:\n"
                '\tvar slots := ["weapon", "armor", "accessory"]\n'
                "\tvar _next := HD2DJRPGCampaignKit.exp_for_next_level(1)\n"
                "\tvar _t := HD2DJRPGCampaignKit.format_playtime(playtime_sec)\n"
                "func buy_shop_item(_id: String) -> bool: return true\n"
                "func get_roaming_pack(_ch: String) -> Dictionary: return {}\n"
                "func claim_chest_loot(_id: String) -> Dictionary: return {}\n"
                "func get_all_side_quests() -> Array: return SIDE_QUEST_IDS\n"
                "func get_abyss_floor_cfg(fl: int) -> Dictionary: return {'floor': fl}\n"
                "func save_game_slot(slot: int) -> bool: return slot > 0\n",
                encoding="utf-8",
            )
            lf_rep = gate.audit_hd2d_godot_project(lf_root, enforce_long_form=True)
            self.assertEqual(lf_rep["chapter_count"], 12)
            self.assertTrue(lf_rep["has_exp_level_curve"])
            self.assertTrue(lf_rep["has_equipment_and_shop"])
            self.assertTrue(lf_rep["has_roaming_and_chest_loop"])
            self.assertTrue(lf_rep["has_sidequests_and_compendium"])
            self.assertTrue(lf_rep["has_playtime_multisave"])
            self.assertTrue(lf_rep["has_battle_speed_qol"])
            self.assertGreaterEqual(lf_rep["estimated_campaign_hours"], 12.0)
            self.assertFalse(
                any(
                    "HD2D_LONGFORM_SYSTEMS_INCOMPLETE" in e or "HD2D_LONGFORM_CAMPAIGN_TOO_SHORT" in e
                    for e in lf_rep["issues"]
                )
            )
            self.assertTrue(lf_rep["hd2d_godot_ok"], f"Unexpected issues: {lf_rep['issues']}")

    def test_v818_crisp_dpr_actor_height_and_hd_dialogue_busts(self) -> None:
        """Verifies v8.18 crisp HiDPI DPR cap, portrait mipmaps, HD2D-TILTSHIFT-CRISP-01, HD2D-ACTOR-HEIGHT-01 & HD2D-DIALOGUE-BUST-HD-01."""
        import godot_headless_builder as ghb
        import godot_web_and_import_prep as prep

        # 1. Verify DPR cap upgraded to 1.75 (mobile) / 2.0 (desktop)
        self.assertIn("var cap = isMob ? 1.75 : 2.0;", prep.DPR_CAP_SCRIPT)

        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)

            # 2. Verify godot_headless_builder generates mipmaps for HD portraits (>= 192px) but NOT 2D pixel sprites
            imp_root = tmp_dir / "imp_proj"
            gp_imp = _build_minimal_godot_project(imp_root)
            (gp_imp / "assets" / "portraits").mkdir(parents=True, exist_ok=True)
            (gp_imp / "assets" / "sprites" / "ui_icons").mkdir(parents=True, exist_ok=True)
            Image.new("RGBA", (384, 512), (210, 185, 165, 255)).save(gp_imp / "assets" / "portraits" / "bust_hero.png")
            Image.new("RGBA", (96, 96), (120, 150, 200, 255)).save(gp_imp / "assets" / "portraits" / "mini_icon.png")
            Image.new("RGBA", (256, 256), (90, 140, 180, 255)).save(gp_imp / "assets" / "sprites" / "hero_sheet.png")
            ghb.build_headless_imports(gp_imp)

            bust_imp = (gp_imp / "assets" / "portraits" / "bust_hero.png.import").read_text(encoding="utf-8")
            mini_imp = (gp_imp / "assets" / "portraits" / "mini_icon.png.import").read_text(encoding="utf-8")
            spr_imp = (gp_imp / "assets" / "sprites" / "hero_sheet.png.import").read_text(encoding="utf-8")
            self.assertIn("mipmaps/generate=true", bust_imp)
            self.assertIn("mipmaps/generate=false", mini_imp)
            self.assertIn("mipmaps/generate=false", spr_imp)

            # 3. Vacuous pass on empty minimal project for all 3 v8.18 rules
            vac_root = tmp_dir / "vac_v818"
            _build_minimal_godot_project(vac_root)
            vac = gate.audit_hd2d_godot_project(vac_root, enforce_strict=False, enforce_commercial=False)
            self.assertTrue(vac["has_crisp_tilt_shift_band"])
            self.assertTrue(vac["has_actor_height_presence"])
            self.assertTrue(vac["has_hd_dialogue_busts"])

            # 4. Negative cases for all 3 v8.18 rules
            bad_root = tmp_dir / "bad_v818"
            gp_bad = _build_minimal_godot_project(bad_root)
            # 4a. Blurry tilt-shift band in overworld
            (gp_bad / "scripts" / "hd2d_tilt_shift_lens.gd").write_text(
                "class_name HD2DTiltShiftLens\nextends CanvasLayer\n"
                "func set_lens_mode(mode: String, is_mobile: bool = false) -> void:\n"
                "\tmatch mode:\n"
                '\t\t"overworld":\n'
                '\t\t\t_mat.set_shader_parameter("top_blur_end", 0.16 if is_mobile else 0.24)\n'
                '\t\t\t_mat.set_shader_parameter("bottom_blur_start", 0.85 if is_mobile else 0.81)\n',
                encoding="utf-8",
            )
            # 4b. Compact 140px 8-dir actor meta + HD2DAnimatedActor without oblique_height_compensation + tiny pixel_size
            anim_bad = gp_bad / "assets" / "sprites" / "animated"
            Image.new("RGBA", (128, 140), (100, 160, 210, 255)).save(anim_bad / "hero_anim_sheet.png")
            (anim_bad / "hero_anim_meta.json").write_text(
                json.dumps({"animations": {"walk_s": {"regions": [{"x": 0, "y": 0, "w": 64, "h": 140}]}}}),
                encoding="utf-8",
            )
            (gp_bad / "scripts" / "hd2d_animated_actor.gd").write_text(
                "class_name HD2DAnimatedActor\nextends Node3D\n"
                "func setup(p: String, pixel_size: float = 0.0115) -> void: pass\n",
                encoding="utf-8",
            )
            (gp_bad / "scripts" / "town.gd").write_text(
                "extends Node3D\nfunc _ready():\n"
                '\thero.setup("res://assets/sprites/animated/hero_frames.tres", 0.0115, 0.52)\n',
                encoding="utf-8",
            )
            # 4c. Low-res bust (< 420px) + TEXTURE_FILTER_NEAREST on DialogueBust
            (gp_bad / "assets" / "portraits").mkdir(parents=True, exist_ok=True)
            Image.new("RGBA", (220, 260), (200, 170, 150, 255)).save(gp_bad / "assets" / "portraits" / "bust_guide.png")
            (gp_bad / "scripts" / "dialogue_ui.gd").write_text(
                "extends CanvasLayer\nfunc _ready():\n"
                "\tvar br := TextureRect.new()\n"
                '\tbr.name = "DialogueBustLeft"\n'
                "\tbr.texture_filter = CanvasItem.TEXTURE_FILTER_NEAREST\n",
                encoding="utf-8",
            )

            bad = gate.audit_hd2d_godot_project(bad_root, enforce_strict=False, enforce_commercial=False)
            self.assertFalse(bad["has_crisp_tilt_shift_band"])
            self.assertFalse(bad["has_actor_height_presence"])
            self.assertFalse(bad["has_hd_dialogue_busts"])
            self.assertTrue(any("HD2D_TILTSHIFT_BLURS_PLAYFIELD" in w for w in bad["warnings"]))
            self.assertTrue(any("HD2D_ACTOR_WORLD_SCALE_TOO_SMALL" in w for w in bad["warnings"]))
            self.assertTrue(any("HD2D_DIALOGUE_BUST_LOWRES_OR_NEAREST" in w for w in bad["warnings"]))

            # 5. Positive cases: crisp lens, oblique_height_compensation + >=0.0138 pixel_size, HD >= 420px linear bust
            shutil.copy2(RUNTIME_GODOT_DIR / "hd2d_tilt_shift_lens.gd", gp_bad / "scripts" / "hd2d_tilt_shift_lens.gd")
            shutil.copy2(RUNTIME_GODOT_DIR / "hd2d_animated_actor.gd", gp_bad / "scripts" / "hd2d_animated_actor.gd")
            (gp_bad / "scripts" / "town.gd").write_text(
                "extends Node3D\nfunc _ready():\n"
                '\thero.setup("res://assets/sprites/animated/hero_frames.tres", 0.0138, 0.56)\n',
                encoding="utf-8",
            )
            Image.new("RGBA", (420, 560), (200, 170, 150, 255)).save(gp_bad / "assets" / "portraits" / "bust_guide.png")
            (gp_bad / "scripts" / "dialogue_ui.gd").write_text(
                "extends CanvasLayer\nfunc _ready():\n"
                "\tvar br := TextureRect.new()\n"
                '\tbr.name = "DialogueBustLeft"\n'
                "\tbr.texture_filter = CanvasItem.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS\n",
                encoding="utf-8",
            )

            good = gate.audit_hd2d_godot_project(bad_root, enforce_strict=False, enforce_commercial=False)
            self.assertTrue(good["has_crisp_tilt_shift_band"])
            self.assertTrue(good["has_actor_height_presence"])
            self.assertTrue(good["has_hd_dialogue_busts"])
            self.assertFalse(any("HD2D_TILTSHIFT_BLURS_PLAYFIELD" in w for w in good["warnings"]))
            self.assertFalse(any("HD2D_ACTOR_WORLD_SCALE_TOO_SMALL" in w for w in good["warnings"]))
            self.assertFalse(any("HD2D_DIALOGUE_BUST_LOWRES_OR_NEAREST" in w for w in good["warnings"]))

    def test_v819_magic_circle_ultimate_cutin_and_bonds(self) -> None:
        """Verifies v8.19 canonical kits & commercial gates: has_magic_circle_vfx, has_ultimate_cutin & has_character_bonds_and_choices."""
        # 1. Verify canonical v8.19 runtime kits & shader contracts
        mc_shader = RUNTIME_GODOT_DIR / "shaders" / "vfx_magic_circle.gdshader"
        self.assertTrue(mc_shader.is_file(), f"Missing canonical magic circle shader: {mc_shader}")
        mc_src = mc_shader.read_text(encoding="utf-8")
        self.assertIn("shader_type spatial;", mc_src)
        self.assertIn("peak_alpha", mc_src)
        self.assertIn("0.50", mc_src)

        vfx_src = (RUNTIME_GODOT_DIR / "hd2d_combat_vfx.gd").read_text(encoding="utf-8")
        self.assertIn("func spawn_ultimate_cutin_vfx(", vfx_src)
        self.assertIn("func spawn_shield_shatter_vfx(", vfx_src)
        self.assertIn("func spawn_dual_bond_assist_vfx(", vfx_src)

        camp_src = (RUNTIME_GODOT_DIR / "hd2d_jrpg_campaign_kit.gd").read_text(encoding="utf-8")
        self.assertIn("static func compute_bond_rank(", camp_src)
        self.assertIn("static func compute_bond_stat_bonus(", camp_src)

        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)

            # 2. Negative case: multi-chapter JRPG with combat VFX & Break/Boost but missing magic circle, ultimate cut-in, and bonds/choices
            bad_root = tmp_dir / "bad_v819"
            gp_bad = _build_minimal_godot_project(bad_root)
            (gp_bad / "shaders").mkdir(parents=True, exist_ok=True)
            (gp_bad / "shaders" / "vfx_slash_arc.gdshader").write_text("shader_type spatial;\n", encoding="utf-8")
            chapters_lit = ", ".join(f'"ch{i}_arc"' for i in range(1, 7))
            (gp_bad / "scripts" / "jrpg_core.gd").write_text(
                "extends Node3D\n"
                f"const CHAPTER_ORDER: Array[String] = [{chapters_lit}]\n"
                "var boost_level := 0\n"
                "var shield := 3\n"
                "var revealed_weaknesses := []\n"
                "func opening_prologue(): pass\n"
                "func ending_epilogue(): pass\n"
                "func spawn_damage_num():\n"
                "\tvar _s := ShaderMaterial.new()\n"
                "\tvar _l := Label3D.new()\n"
                "\tvar _p := CPUParticles3D.new()\n",
                encoding="utf-8",
            )
            bad = gate.audit_hd2d_godot_project(bad_root, enforce_strict=False, enforce_commercial=False)
            self.assertFalse(bad["has_magic_circle_vfx"])
            self.assertFalse(bad["has_ultimate_cutin"])
            self.assertFalse(bad["has_character_bonds_and_choices"])
            self.assertTrue(any("HD2D_VFX_MAGIC_CIRCLE_MISSING" in w for w in bad["warnings"]))
            self.assertTrue(any("HD2D_COMBAT_ULTIMATE_CUTIN_MISSING" in w for w in bad["warnings"]))
            self.assertTrue(any("HD2D_CHAR_BONDS_CHOICES_MISSING" in w for w in bad["warnings"]))

            # 3. Positive case: wire vfx_magic_circle.gdshader, ultimate cut-in VFX, bond rank & moral choices
            shutil.copy2(mc_shader, gp_bad / "shaders" / "vfx_magic_circle.gdshader")
            (gp_bad / "scripts" / "jrpg_v819.gd").write_text(
                "extends Node3D\n"
                "const MAGIC_CIRCLE := 'res://shaders/vfx_magic_circle.gdshader'\n"
                "var party_bonds := {'ally_1': 65}\n"
                "var moral_alignment := {'compassion': 0, 'conviction': 0}\n"
                "var chapter_choices := {}\n"
                "func spawn_ultimate_cutin_vfx(_c: Vector3, _t: Vector3, _s: String = 'slash') -> void: pass\n"
                "func record_story_choice(cid: String, opt: int) -> void:\n"
                "\tchapter_choices[cid] = opt\n",
                encoding="utf-8",
            )
            good = gate.audit_hd2d_godot_project(bad_root, enforce_strict=False, enforce_commercial=False)
            self.assertTrue(good["has_magic_circle_vfx"])
            self.assertTrue(good["has_ultimate_cutin"])
            self.assertTrue(good["has_character_bonds_and_choices"])
            self.assertFalse(any("HD2D_VFX_MAGIC_CIRCLE_MISSING" in w for w in good["warnings"]))
            self.assertFalse(any("HD2D_COMBAT_ULTIMATE_CUTIN_MISSING" in w for w in good["warnings"]))
            self.assertFalse(any("HD2D_CHAR_BONDS_CHOICES_MISSING" in w for w in good["warnings"]))

    def test_v820_seamless_battle_transition_rich_hud_and_cast_parity(self) -> None:
        """Verifies v8.20 canonical prewarm/lazy-actor kits & 4 commercial checks: has_transition_resource_cache, has_seamless_battle_transition, has_rich_tactical_battle_hud & has_bust_sprite_palette_parity."""
        helpers_src = (RUNTIME_GODOT_DIR / "hd2d_scene_helpers.gd").read_text(encoding="utf-8")
        self.assertIn("static func load_cached_resource(", helpers_src)
        self.assertIn("static func prewarm_resources(", helpers_src)
        actor_src = (RUNTIME_GODOT_DIR / "hd2d_animated_actor.gd").read_text(encoding="utf-8")
        self.assertIn("weather_particles_enabled", actor_src)

        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)

            # 1. Negative case: 6-chapter JRPG missing resource cache, seamless battle, rich HUD, and shipping 128x128 chibi portrait
            bad_root = tmp_dir / "bad_v820"
            gp_bad = _build_minimal_godot_project(bad_root)
            (gp_bad / "assets" / "portraits").mkdir(parents=True, exist_ok=True)
            Image.new("RGBA", (128, 128), (180, 120, 90, 255)).save(gp_bad / "assets" / "portraits" / "portrait_hero.png")
            chapters_lit = ", ".join(f'"ch{i}_arc"' for i in range(1, 7))
            (gp_bad / "scripts" / "rpg_plain.gd").write_text(
                "extends Node3D\n"
                f"const CHAPTER_ORDER: Array[String] = [{chapters_lit}]\n"
                'const HERO_PORTRAIT := "res://assets/portraits/portrait_hero.png"\n'
                "var boost_level := 0\n"
                "var shield := 4\n"
                "var revealed_weaknesses := []\n"
                "func _ready():\n"
                "\tvar _h := HD2DSceneHelpers\n"
                "\tvar _l := Label3D.new()\n"
                "\tvar _p := CPUParticles3D.new()\n"
                "func spawn_damage_num(): pass\n",
                encoding="utf-8",
            )
            bad = gate.audit_hd2d_godot_project(bad_root, enforce_strict=False, enforce_commercial=False)
            self.assertFalse(bad["has_transition_resource_cache"])
            self.assertFalse(bad["has_seamless_battle_transition"])
            self.assertFalse(bad["has_rich_tactical_battle_hud"])
            self.assertFalse(bad["has_bust_sprite_palette_parity"])
            self.assertTrue(any("HD2D_TRANSITION_CACHE_MISSING" in w for w in bad["warnings"]))
            self.assertTrue(any("HD2D_SEAMLESS_BATTLE_MISSING" in w for w in bad["warnings"]))
            self.assertTrue(any("HD2D_BATTLE_HUD_TOO_PLAIN" in w for w in bad["warnings"]))
            self.assertTrue(any("HD2D_CAST_PORTRAIT_PARITY_FAIL" in w for w in bad["warnings"]))

            # 2. Positive case: add resource cache/prewarm, seamless world host, rich tactical HUD & 192x192 HD portrait
            Image.new("RGBA", (192, 192), (180, 120, 90, 255)).save(gp_bad / "assets" / "portraits" / "portrait_hero.png")
            (gp_bad / "scripts" / "rpg_v820.gd").write_text(
                "extends Node3D\n"
                "var _timeline_bar: HBoxContainer = null\n"
                "var _cmd_panel: PanelContainer = null\n"
                "var _enemy_hp_bar: ProgressBar = null\n"
                "func _setup_ui():\n"
                "\tvar _t := TextureRect.new()\n"
                "\tvar _sb := StyleBoxFlat.new()\n"
                "\tvar _bp_orb := Panel.new()\n"
                "func load_cached_resource(p: String) -> Resource: return null\n"
                "func prewarm_resources(_arr: Array) -> int: return 0\n"
                "func suspend_for_seamless_battle() -> Dictionary: return {}\n"
                "func resume_from_seamless_battle(_v: bool, _t: String) -> void: pass\n"
                "func configure_seamless_host(_ctx: Dictionary) -> void: pass\n",
                encoding="utf-8",
            )
            good = gate.audit_hd2d_godot_project(bad_root, enforce_strict=False, enforce_commercial=False)
            self.assertTrue(good["has_transition_resource_cache"])
            self.assertTrue(good["has_seamless_battle_transition"])
            self.assertTrue(good["has_rich_tactical_battle_hud"])
            self.assertTrue(good["has_bust_sprite_palette_parity"])
            self.assertFalse(any("HD2D_TRANSITION_CACHE_MISSING" in w for w in good["warnings"]))
            self.assertFalse(any("HD2D_SEAMLESS_BATTLE_MISSING" in w for w in good["warnings"]))
            self.assertFalse(any("HD2D_BATTLE_HUD_TOO_PLAIN" in w for w in good["warnings"]))
            self.assertFalse(any("HD2D_CAST_PORTRAIT_PARITY_FAIL" in w for w in good["warnings"]))

    def test_v821_attack_choreo_dash_weapon_and_projectiles(self) -> None:
        """Verifies v8.21 multi-phase combat attack choreography kits, foundry squash/lunge helper, playbook & Rules 51-52."""
        # 1. Verify canonical v8.21 runtime kits, shader & playbook contracts
        beam_sh = RUNTIME_GODOT_DIR / "shaders" / "vfx_energy_beam.gdshader"
        self.assertTrue(beam_sh.is_file(), f"Missing canonical shader: {beam_sh}")
        beam_src = beam_sh.read_text(encoding="utf-8")
        self.assertIn("shader_type spatial;", beam_src)
        self.assertIn("uniform float beam_mode", beam_src)
        self.assertIn("peak_alpha", beam_src)

        wkit_p = RUNTIME_GODOT_DIR / "hd2d_weapon_visual_kit.gd"
        self.assertTrue(wkit_p.is_file(), f"Missing canonical weapon visual kit: {wkit_p}")
        wkit_src = wkit_p.read_text(encoding="utf-8")
        self.assertIn("class_name HD2DWeaponVisualKit", wkit_src)
        self.assertIn("func spawn_weapon_windup_glint(", wkit_src)
        self.assertIn("func spawn_melee_weapon_swing(", wkit_src)
        self.assertIn("func spawn_finisher_cross_cleave(", wkit_src)
        self.assertNotIn("OmniLight3D", wkit_src, "HD2DWeaponVisualKit must spawn 0 OmniLight3Ds (WebGL2 8-light cap)")

        actor_src = (RUNTIME_GODOT_DIR / "hd2d_animated_actor.gd").read_text(encoding="utf-8")
        for sym in ("afterimages_spawned", "spawn_dash_afterimage(", "play_combat_windup(", "play_combat_dash_to(", "play_combo_strike_pose(", "play_combat_return(", "play_hurt_shudder("):
            self.assertIn(sym, actor_src)

        vfx_src = (RUNTIME_GODOT_DIR / "hd2d_combat_vfx.gd").read_text(encoding="utf-8")
        for sym in ("spawn_cast_charge_vfx(", "spawn_dash_takeoff_vfx(", "spawn_combo_hit_vfx(", "spawn_traveling_projectile_vfx("):
            self.assertIn(sym, vfx_src)

        playbook_p = Path(__file__).resolve().parents[2] / "design" / "combat_attack_choreography_playbook.md"
        self.assertTrue(playbook_p.is_file(), f"Missing playbook: {playbook_p}")
        self.assertIn("HD2D-COMBAT-CHOREO-01", playbook_p.read_text(encoding="utf-8"))

        # 2. Verify foundry apply_combat_lunge_and_squash preserves 1px border, volume & ground pin
        fr = np.zeros((120, 96, 4), dtype=np.uint8)
        fr[20:112, 32:64] = (140, 180, 220, 255)
        squashed = foundry.apply_combat_lunge_and_squash(fr, facing_sign=-1, ground_y=114, squash_x=1.14, lunge_px=4)
        self.assertEqual(squashed.shape, fr.shape)
        self.assertEqual(int(squashed[0, :, 3].max()), 0)
        self.assertEqual(int(squashed[-1, :, 3].max()), 0)
        ys_sq, xs_sq = np.where(squashed[..., 3] > 24)
        self.assertGreater(len(ys_sq), 100)
        self.assertLess(float(xs_sq.mean()), 48.0, "Left-facing lunge should shift centroid left")
        self.assertLessEqual(abs(int(ys_sq.max()) - 113), 2, "Squashed frame must remain foot-pinned near ground_y")

        # 3. Negative & Positive gate checks for Rules 51-52
        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            bad_root = tmp_dir / "bad_v821"
            gp_bad = _build_minimal_godot_project(bad_root)
            chapters_lit = ", ".join(f'"ch{i}_arc"' for i in range(1, 7))
            (gp_bad / "scripts" / "static_battle.gd").write_text(
                "extends Node3D\n"
                f"const CHAPTER_ORDER: Array[String] = [{chapters_lit}]\n"
                "var boost_level := 0\n"
                "var shield := 4\n"
                "var revealed_weaknesses := []\n"
                "func spawn_damage_num():\n"
                "\tvar _l := Label3D.new()\n"
                "\tvar _p := CPUParticles3D.new()\n",
                encoding="utf-8",
            )
            bad = gate.audit_hd2d_godot_project(bad_root, enforce_strict=False, enforce_commercial=False)
            self.assertFalse(bad["has_forward_dash_attack_choreo"])
            self.assertFalse(bad["has_weapon_and_projectile_vfx"])
            self.assertTrue(any("HD2D_COMBAT_DASH_CHOREO_MISSING" in w for w in bad["warnings"]))
            self.assertTrue(any("HD2D_WEAPON_PROJECTILE_VFX_MISSING" in w for w in bad["warnings"]))

            (gp_bad / "shaders").mkdir(parents=True, exist_ok=True)
            shutil.copy2(beam_sh, gp_bad / "shaders" / "vfx_energy_beam.gdshader")
            (gp_bad / "scripts" / "choreo_battle.gd").write_text(
                "extends Node3D\n"
                "var wkit := HD2DWeaponVisualKit.new()\n"
                "func _attack(a: Node3D, t: Vector3):\n"
                "\ta.play_combat_dash_to(t)\n"
                "\ta.spawn_dash_afterimage()\n"
                "\ta.play_combat_return(Vector3.ZERO)\n"
                "\twkit.spawn_melee_weapon_swing(t)\n"
                "\tspawn_traveling_projectile_vfx(Vector3.ZERO, t)\n"
                "func spawn_traveling_projectile_vfx(_a: Vector3, _b: Vector3) -> void: pass\n",
                encoding="utf-8",
            )
            good = gate.audit_hd2d_godot_project(bad_root, enforce_strict=False, enforce_commercial=False)
            self.assertTrue(good["has_forward_dash_attack_choreo"])
            self.assertTrue(good["has_weapon_and_projectile_vfx"])
            self.assertFalse(any("HD2D_COMBAT_DASH_CHOREO_MISSING" in w for w in good["warnings"]))
            self.assertFalse(any("HD2D_WEAPON_PROJECTILE_VFX_MISSING" in w for w in good["warnings"]))

    def test_v822_seamless_signal_guard_follower_facing_and_rpg_depth(self) -> None:
        """Verifies v8.22 canonical actor/campaign kits & Rules 53-55 (suspended signal guard, follower facing & 8-stat/JP tactical depth)."""
        # 1. Verify canonical v8.22 runtime kits contracts
        actor_src = (RUNTIME_GODOT_DIR / "hd2d_animated_actor.gd").read_text(encoding="utf-8")
        for sym in ("func get_facing_dir8(", "static func dir8_to_vec3(", "func clear_combat_transients("):
            self.assertIn(sym, actor_src)

        camp_src = (RUNTIME_GODOT_DIR / "hd2d_jrpg_campaign_kit.gd").read_text(encoding="utf-8")
        for sym in ("static func compute_battle_jp_gain(", "weapon_plus", "nut_bonuses", '"edef"', '"crit"', '"eva"', "learned_skill_ids"):
            self.assertIn(sym, camp_src)

        # 2. Negative & Positive gate checks for Rules 53-55
        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            bad_root = tmp_dir / "bad_v822"
            gp_bad = _build_minimal_godot_project(bad_root)
            chapters_lit = ", ".join(f'"ch{i}_arc"' for i in range(1, 7))
            (gp_bad / "scripts" / "world_plain.gd").write_text(
                "extends Node3D\n"
                f"const CHAPTER_ORDER: Array[String] = [{chapters_lit}]\n"
                "var boost_level := 0\n"
                "var shield := 4\n"
                "var revealed_weaknesses := []\n"
                "var follower_actors: Array = []\n"
                "func spawn_damage_num():\n"
                "\tvar _l := Label3D.new()\n"
                "\tvar _p := CPUParticles3D.new()\n"
                "func suspend_for_seamless_battle() -> Dictionary: return {}\n"
                "func resume_from_seamless_battle(_v: bool, _t: String) -> void: pass\n"
                "func _refresh_active_party_visuals() -> void: pass\n"
                "func _update_followers(_dt: float) -> void: pass\n",
                encoding="utf-8",
            )
            bad = gate.audit_hd2d_godot_project(bad_root, enforce_strict=False, enforce_commercial=False)
            self.assertFalse(bad["has_suspended_battle_signal_guard"])
            self.assertFalse(bad["has_directional_follower_alignment"])
            self.assertFalse(bad["has_tactical_rpg_stat_and_command_depth"])
            self.assertTrue(any("HD2D_SEAMLESS_SIGNAL_GUARD_MISSING" in w for w in bad["warnings"]))
            self.assertTrue(any("HD2D_FOLLOWER_FACING_UNALIGNED" in w for w in bad["warnings"]))
            self.assertTrue(any("HD2D_RPG_STAT_CMD_DEPTH_MISSING" in w for w in bad["warnings"]))

            (gp_bad / "scripts" / "world_v822.gd").write_text(
                "extends Node3D\n"
                "var _battle_suspended: bool = false\n"
                "var _pending_party_refresh: bool = false\n"
                "func _refresh_active_party_visuals() -> void:\n"
                "\tif _battle_suspended:\n"
                "\t\t_pending_party_refresh = true\n"
                "\t\treturn\n"
                "func _align_followers(hero: Node3D) -> Vector3:\n"
                "\tvar d: String = hero.get_facing_dir8()\n"
                "\treturn -HD2DAnimatedActor.dir8_to_vec3(d)\n"
                "func _tactical_step(u: Dictionary) -> void:\n"
                '\tvar _s := {"edef": 24, "crit": 16, "eva": 10}\n'
                "\tvar _jp := HD2DJRPGCampaignKit.compute_battle_jp_gain(120, false)\n"
                '\tu["defending"] = true\n'
                '\tu["limit"] = 100\n'
                "\tvar _synergy_pips := 2\n",
                encoding="utf-8",
            )
            good = gate.audit_hd2d_godot_project(bad_root, enforce_strict=False, enforce_commercial=False)
            self.assertTrue(good["has_suspended_battle_signal_guard"])
            self.assertTrue(good["has_directional_follower_alignment"])
            self.assertTrue(good["has_tactical_rpg_stat_and_command_depth"])
            self.assertFalse(any("HD2D_SEAMLESS_SIGNAL_GUARD_MISSING" in w for w in good["warnings"]))
            self.assertFalse(any("HD2D_FOLLOWER_FACING_UNALIGNED" in w for w in good["warnings"]))
            self.assertFalse(any("HD2D_RPG_STAT_CMD_DEPTH_MISSING" in w for w in good["warnings"]))

    def test_v823_audio_treasury_icons_and_boss_phase2_morph(self) -> None:
        """Verifies v8.23 Rules 56-57: HD2D-AUDIO-TREASURY-01 (pre-baked audio + jukebox) and HD2D-ICONS-BOSS-P2-01 (item icons + boss P2 morph)."""
        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            bad_root = tmp_dir / "bad_v823"
            gp_bad = _build_minimal_godot_project(bad_root)
            chapters_lit = ", ".join(f'"ch{i}_arc"' for i in range(1, 7))
            (gp_bad / "scripts" / "campaign_plain.gd").write_text(
                "extends Node3D\n"
                f"const CHAPTER_ORDER: Array[String] = [{chapters_lit}]\n"
                "var boost_level := 0\n"
                "var shield := 4\n"
                "var revealed_weaknesses := []\n"
                'var slots := ["weapon", "armor", "accessory"]\n'
                "func buy_shop_item(_id: String) -> bool: return true\n"
                "func set_mood(_m: String) -> void: var _a := AudioStreamPlayer.new()\n"
                "func duck_bgm() -> void: pass\n",
                encoding="utf-8",
            )
            bad = gate.audit_hd2d_godot_project(bad_root, enforce_strict=False, enforce_commercial=False)
            self.assertFalse(bad["has_prebaked_audio_treasury_and_jukebox"])
            self.assertFalse(bad["has_rpg_item_icons_and_boss_phase2_morph"])
            self.assertTrue(any("HD2D_AUDIO_TREASURY_MISSING" in w for w in bad["warnings"]))
            self.assertTrue(any("HD2D_ICONS_OR_BOSS_P2_MISSING" in w for w in bad["warnings"]))

            audio_dir = gp_bad / "assets" / "audio"
            audio_dir.mkdir(parents=True, exist_ok=True)
            for idx in range(6):
                (audio_dir / f"bgm_track_{idx}.wav").write_bytes(b"RIFF\x24\x00\x00\x00WAVE")
            icons_dir = gp_bad / "assets" / "icons"
            icons_dir.mkdir(parents=True, exist_ok=True)
            for idx in range(16):
                Image.new("RGBA", (64, 64), (180, 140, 80, 255)).save(icons_dir / f"icon_wpn_{idx + 1:02d}.png")
            (gp_bad / "scripts" / "v823_treasury.gd").write_text(
                "extends Node\n"
                'const ICON_DEMO := "res://assets/icons/icon_wpn_01.png"\n'
                "func get_jukebox_tracks() -> Array: return []\n"
                "func play_jukebox_track(_i: int) -> Dictionary: return {}\n"
                "func play_bgm(_k: String) -> void:\n"
                "\tvar _m := AudioStreamWAV.LOOP_FORWARD\n"
                "func trigger_phase2(boss: Dictionary) -> void:\n"
                '\tvar _mf := String(boss.get("morph_frames", ""))\n'
                '\tvar _pp := String(boss.get("phase2_portrait", ""))\n',
                encoding="utf-8",
            )
            good = gate.audit_hd2d_godot_project(bad_root, enforce_strict=False, enforce_commercial=False)
            self.assertTrue(good["has_prebaked_audio_treasury_and_jukebox"])
            self.assertTrue(good["has_rpg_item_icons_and_boss_phase2_morph"])
            self.assertFalse(any("HD2D_AUDIO_TREASURY_MISSING" in w for w in good["warnings"]))
            self.assertFalse(any("HD2D_ICONS_OR_BOSS_P2_MISSING" in w for w in good["warnings"]))

    def test_v824_world_map_continent_and_minimap_radar(self) -> None:
        """Verifies v8.24 Rules 58-59: HD2D-WORLD-MAP-ATLAS-01 (interactive continent & world map) and HD2D-MINIMAP-RADAR-01 (live corner minimap)."""
        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            bad_root = tmp_dir / "bad_v824"
            gp_bad = _build_minimal_godot_project(bad_root)
            chapters_lit = ", ".join(f'"ch{i}_arc"' for i in range(1, 7))
            (gp_bad / "scripts" / "campaign_flat.gd").write_text(
                "extends Node3D\n"
                f"const CHAPTER_ORDER: Array[String] = [{chapters_lit}]\n"
                "var opened_chests := {}\n"
                "func get_roaming_pack(_c: String) -> Dictionary: return {}\n"
                "func claim_chest_loot(_id: String) -> Dictionary: return {}\n",
                encoding="utf-8",
            )
            bad = gate.audit_hd2d_godot_project(bad_root, enforce_strict=False, enforce_commercial=False)
            self.assertFalse(bad["has_interactive_world_map_and_continent"])
            self.assertFalse(bad["has_live_exploration_minimap_radar"])
            self.assertTrue(any("HD2D_WORLD_MAP_CONTINENT_MISSING" in w for w in bad["warnings"]))

            # Add WorldAtlasRegistry + GrandWorldContinentScene without minimap -> Rule 58 passes, Rule 59 warns
            (gp_bad / "scripts" / "world_atlas.gd").write_text(
                "class_name WorldAtlasRegistry\n"
                "extends RefCounted\n"
                "const WORLD_NODES := []\n"
                "const WORLD_ROUTES := []\n"
                "func discover_world_node(_id: String) -> void: pass\n"
                "var _scene := 'grand_world'\n",
                encoding="utf-8",
            )
            mid = gate.audit_hd2d_godot_project(bad_root, enforce_strict=False, enforce_commercial=False)
            self.assertTrue(mid["has_interactive_world_map_and_continent"])
            self.assertFalse(mid["has_live_exploration_minimap_radar"])
            self.assertFalse(any("HD2D_WORLD_MAP_CONTINENT_MISSING" in w for w in mid["warnings"]))
            self.assertTrue(any("HD2D_MINIMAP_RADAR_MISSING" in w for w in mid["warnings"]))

            # Add HD2DMiniMapRadar + get_minimap_markers + get_world_bounds -> both Rules 58 & 59 pass
            (gp_bad / "scripts" / "minimap_radar.gd").write_text(
                "class_name HD2DMiniMapRadar\n"
                "extends Control\n"
                "func get_minimap_markers() -> Array: return []\n"
                "func get_world_bounds() -> Rect2: return Rect2(-44, -32, 88, 64)\n",
                encoding="utf-8",
            )
            good = gate.audit_hd2d_godot_project(bad_root, enforce_strict=False, enforce_commercial=False)
            self.assertTrue(good["has_interactive_world_map_and_continent"])
            self.assertTrue(good["has_live_exploration_minimap_radar"])
            self.assertFalse(any("HD2D_WORLD_MAP_CONTINENT_MISSING" in w for w in good["warnings"]))
            self.assertFalse(any("HD2D_MINIMAP_RADAR_MISSING" in w for w in good["warnings"]))

    def test_v825_story_cg_lore_gallery_regional_bgm_and_weapon_arsenal(self) -> None:
        """Verifies v8.25 Rules 60-62: HD2D-STORY-CG-LORE-GALLERY-01, HD2D-REGIONAL-BGM-OVERLORDS-01 and HD2D-WEAPON-ARSENAL-MANIFEST-01."""
        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            bad_root = tmp_dir / "bad_v825"
            gp_bad = _build_minimal_godot_project(bad_root)
            chapters_lit = ", ".join(f'"ch{i}_arc"' for i in range(1, 7))
            (gp_bad / "scripts" / "story_plain.gd").write_text(
                "extends Node3D\n"
                f"const CHAPTER_ORDER: Array[String] = [{chapters_lit}]\n"
                "var boost_level := 0\n"
                "var shield := 4\n"
                "var revealed_weaknesses := []\n"
                "func opening_prologue(): pass\n"
                "func ending_epilogue(): pass\n"
                "func spawn_damage_num():\n"
                "\tvar _l := Label3D.new()\n"
                "\tvar _p := CPUParticles3D.new()\n",
                encoding="utf-8",
            )
            bad = gate.audit_hd2d_godot_project(bad_root, enforce_strict=False, enforce_commercial=False)
            self.assertFalse(bad["has_illustrated_story_cg_and_lore_gallery"])
            self.assertFalse(bad["has_weapon_glb_arsenal_manifest"])
            self.assertFalse(bad["has_regional_bgm_and_endgame_overlords"])
            self.assertTrue(any("HD2D_STORY_CG_LORE_GALLERY_MISSING" in w for w in bad["warnings"]))

            # Add 4 chapter CG PNGs + cg path wiring -> Rule 60 passes
            cg_dir = gp_bad / "assets" / "textures" / "cg"
            cg_dir.mkdir(parents=True, exist_ok=True)
            for idx in range(1, 5):
                Image.new("RGBA", (64, 36), (60, 90, 120, 255)).save(cg_dir / f"cg_ch{idx:02d}_demo.png")
            (gp_bad / "scripts" / "cg_wiring.gd").write_text(
                "extends Node\n"
                "const CHAPTER_CG_CAPTIONS := {}\n"
                "func get_chapter_cg_path(idx: int) -> String:\n"
                '\treturn "res://assets/textures/cg/cg_ch%02d_demo.png" % idx\n',
                encoding="utf-8",
            )
            mid = gate.audit_hd2d_godot_project(bad_root, enforce_strict=False, enforce_commercial=False)
            self.assertTrue(mid["has_illustrated_story_cg_and_lore_gallery"])
            self.assertFalse(any("HD2D_STORY_CG_LORE_GALLERY_MISSING" in w for w in mid["warnings"]))

            # Weapon arsenal: 3D weapon swing VFX + shader present but no wpn_*.glb manifest -> Rule 61 warns
            (gp_bad / "shaders").mkdir(parents=True, exist_ok=True)
            (gp_bad / "shaders" / "vfx_energy_beam.gdshader").write_text(
                "shader_type spatial;\nuniform float beam_mode = 0.0;\n", encoding="utf-8"
            )
            (gp_bad / "scripts" / "swing.gd").write_text(
                "extends Node3D\n"
                "var wkit := HD2DWeaponVisualKit.new()\n"
                "func _hit(t: Vector3):\n"
                "\twkit.spawn_melee_weapon_swing(t)\n"
                "\tspawn_traveling_projectile_vfx(Vector3.ZERO, t)\n"
                "func spawn_traveling_projectile_vfx(_a: Vector3, _b: Vector3) -> void: pass\n",
                encoding="utf-8",
            )
            warn61 = gate.audit_hd2d_godot_project(bad_root, enforce_strict=False, enforce_commercial=False)
            self.assertFalse(warn61["has_weapon_glb_arsenal_manifest"])
            self.assertTrue(any("HD2D_WEAPON_ARSENAL_MANIFEST_MISSING" in w for w in warn61["warnings"]))

            # Add 4 wpn_*.glb + manifest lookup -> Rule 61 passes
            models_dir = gp_bad / "assets" / "models"
            models_dir.mkdir(parents=True, exist_ok=True)
            for idx in range(1, 5):
                (models_dir / f"wpn_demo_{idx}.glb").write_bytes(b"glTF")
            (gp_bad / "scripts" / "weapon_manifest.gd").write_text(
                "class_name WeaponArsenalManifest\n"
                "extends RefCounted\n"
                "const HERO_TO_WEAPON_ID := {}\n"
                "static func resolve_weapon_path(_id: String) -> String: return ''\n",
                encoding="utf-8",
            )
            audio_dir = gp_bad / "assets" / "audio"
            audio_dir.mkdir(parents=True, exist_ok=True)
            for idx in range(1, 4):
                (audio_dir / f"bgm_region_demo_{idx}.wav").write_bytes(b"RIFF\x24\x00\x00\x00WAVE")
            (gp_bad / "scripts" / "regional_bgm.gd").write_text(
                "extends Node\n"
                "const ABYSSAL_OVERLORD_IDS: Array[String] = ['lord_a']\n"
                "func set_mood_for(region_id: String) -> String: return 'region_' + region_id\n"
                "func region_demo_mood() -> String: return 'region_demo'\n",
                encoding="utf-8",
            )
            good = gate.audit_hd2d_godot_project(bad_root, enforce_strict=False, enforce_commercial=False)
            self.assertTrue(good["has_regional_bgm_and_endgame_overlords"])
            self.assertTrue(good["has_illustrated_story_cg_and_lore_gallery"])
            self.assertTrue(good["has_weapon_glb_arsenal_manifest"])
            self.assertFalse(any("HD2D_STORY_CG_LORE_GALLERY_MISSING" in w for w in good["warnings"]))
            self.assertFalse(any("HD2D_WEAPON_ARSENAL_MANIFEST_MISSING" in w for w in good["warnings"]))

    def test_v826_epilogue_cgs_and_culinary_buffs(self) -> None:
        """Verifies v8.26 Rule 63: HD2D-EPILOGUE-CG-BANQUET-01 (chapter epilogue CG panels & regional banquet meal buffs)."""
        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            bad_root = tmp_dir / "bad_v826"
            gp_bad = _build_minimal_godot_project(bad_root)
            chapters_lit = ", ".join(f'"ch{i}_arc"' for i in range(1, 7))
            cg_dir = gp_bad / "assets" / "textures" / "cg"
            cg_dir.mkdir(parents=True, exist_ok=True)
            for idx in range(1, 5):
                Image.new("RGBA", (64, 36), (60, 90, 120, 255)).save(cg_dir / f"cg_ch{idx:02d}_demo.png")
            (gp_bad / "scripts" / "story_no_epilogue.gd").write_text(
                "extends Node3D\n"
                f"const CHAPTER_ORDER: Array[String] = [{chapters_lit}]\n"
                'const SLOTS := ["weapon", "armor", "accessory"]\n'
                "const CHAPTER_CG_CAPTIONS := {}\n"
                "func buy_shop_item(_id: String) -> bool: return true\n"
                "func get_chapter_cg_path(idx: int) -> String: return 'res://assets/textures/cg/cg_ch%02d_demo.png' % idx\n",
                encoding="utf-8",
            )
            bad = gate.audit_hd2d_godot_project(bad_root, enforce_strict=False, enforce_commercial=False)
            self.assertTrue(bad["has_illustrated_story_cg_and_lore_gallery"])
            self.assertFalse(bad["has_epilogue_cgs_and_culinary_buff_system"])
            self.assertTrue(any("HD2D_EPILOGUE_CG_OR_BANQUET_MISSING" in w for w in bad["warnings"]))

            for idx in range(1, 5):
                Image.new("RGBA", (64, 36), (120, 90, 60, 255)).save(cg_dir / f"cg_epilogue_ch{idx:02d}_demo.png")
            ico_dir = gp_bad / "assets" / "icons"
            ico_dir.mkdir(parents=True, exist_ok=True)
            for idx in range(1, 5):
                Image.new("RGBA", (64, 64), (190, 130, 70, 255)).save(ico_dir / f"icon_food_{idx:02d}.png")
            (gp_bad / "scripts" / "epilogue_banquet.gd").write_text(
                "extends Node\n"
                "const BANQUET_DISHES := []\n"
                "var active_banquet_buff: Dictionary = {}\n"
                "func get_chapter_epilogue_cg_path(idx: int) -> String: return 'res://assets/textures/cg/cg_epilogue_ch%02d_demo.png' % idx\n"
                "func order_banquet_dish(_id: String) -> Dictionary: return {'ok': true}\n",
                encoding="utf-8",
            )
            good = gate.audit_hd2d_godot_project(bad_root, enforce_strict=False, enforce_commercial=False)
            self.assertTrue(good["has_epilogue_cgs_and_culinary_buff_system"])
            self.assertFalse(any("HD2D_EPILOGUE_CG_OR_BANQUET_MISSING" in w for w in good["warnings"]))

    def test_v827_achievement_seals_and_named_dual_techs(self) -> None:
        """Verifies v8.27 Rule 64: HD2D-ACHIEVEMENT-SEALS-DUAL-TECHS-01 (chronicle achievement seals & named bond dual-strike techs)."""
        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            root = tmp_dir / "v827_check"
            gp = _build_minimal_godot_project(root)
            chapters_lit = ", ".join(f'"ch{i}_arc"' for i in range(1, 7))
            cg_dir = gp / "assets" / "textures" / "cg"
            cg_dir.mkdir(parents=True, exist_ok=True)
            for idx in range(1, 5):
                Image.new("RGBA", (64, 36), (60, 90, 120, 255)).save(cg_dir / f"cg_ch{idx:02d}_demo.png")
                Image.new("RGBA", (64, 36), (120, 90, 60, 255)).save(cg_dir / f"cg_epilogue_ch{idx:02d}_demo.png")
            ico_dir = gp / "assets" / "icons"
            ico_dir.mkdir(parents=True, exist_ok=True)
            for idx in range(1, 5):
                Image.new("RGBA", (64, 64), (190, 130, 70, 255)).save(ico_dir / f"icon_food_{idx:02d}.png")
            (gp / "scripts" / "campaign_base.gd").write_text(
                "extends Node3D\n"
                f"const CHAPTER_ORDER: Array[String] = [{chapters_lit}]\n"
                'const SLOTS := ["weapon", "armor", "accessory"]\n'
                "const CHAPTER_CG_CAPTIONS := {}\n"
                "const BANQUET_DISHES := []\n"
                "var active_banquet_buff: Dictionary = {}\n"
                "var moral_alignment: int = 0\n"
                "func buy_shop_item(_id: String) -> bool: return true\n"
                "func get_chapter_cg_path(idx: int) -> String: return 'res://assets/textures/cg/cg_ch%02d_demo.png' % idx\n"
                "func get_chapter_epilogue_cg_path(idx: int) -> String: return 'res://assets/textures/cg/cg_epilogue_ch%02d_demo.png' % idx\n"
                "func order_banquet_dish(_id: String) -> Dictionary: return {'ok': true}\n"
                "func compute_bond_rank(_pts: int) -> int: return 1\n"
                "func record_story_choice(_ch: String, _id: String) -> void: pass\n",
                encoding="utf-8",
            )
            bad = gate.audit_hd2d_godot_project(root, enforce_strict=False, enforce_commercial=False)
            self.assertTrue(bad["has_epilogue_cgs_and_culinary_buff_system"])
            self.assertTrue(bad["has_character_bonds_and_choices"])
            self.assertFalse(bad["has_achievement_seals_and_named_dual_techs"])
            self.assertTrue(any("HD2D_ACHIEVEMENT_SEALS_OR_DUAL_TECHS_MISSING" in w for w in bad["warnings"]))

            for idx in range(1, 5):
                Image.new("RGBA", (64, 64), (220, 180, 60, 255)).save(ico_dir / f"icon_trophy_{idx:02d}.png")
            (gp / "scripts" / "seals_and_dual_techs.gd").write_text(
                "extends Node\n"
                "const ACHIEVEMENT_SEALS: Array[Dictionary] = []\n"
                "const BOND_DUAL_TECHS: Array[Dictionary] = []\n"
                "func get_unlocked_achievement_seals() -> Array[Dictionary]: return []\n"
                "func get_dual_tech_for_pair(_a: String, _b: String) -> Dictionary: return {}\n",
                encoding="utf-8",
            )
            good = gate.audit_hd2d_godot_project(root, enforce_strict=False, enforce_commercial=False)
            self.assertTrue(good["has_achievement_seals_and_named_dual_techs"])
            self.assertFalse(any("HD2D_ACHIEVEMENT_SEALS_OR_DUAL_TECHS_MISSING" in w for w in good["warnings"]))

    def test_v828_bond_cgs_and_fishing_alchemy_loop(self) -> None:
        """Verifies v8.28 Rule 65: HD2D-BOND-CGS-CRAFTING-01 (companion bond memory CGs & waterside fishing/herb-alchemy loop)."""
        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            root = tmp_dir / "v828_check"
            gp = _build_minimal_godot_project(root)
            chapters_lit = ", ".join(f'"ch{i}_arc"' for i in range(1, 7))
            cg_dir = gp / "assets" / "textures" / "cg"
            cg_dir.mkdir(parents=True, exist_ok=True)
            for idx in range(1, 5):
                Image.new("RGBA", (64, 36), (60, 90, 120, 255)).save(cg_dir / f"cg_ch{idx:02d}_demo.png")
                Image.new("RGBA", (64, 36), (120, 90, 60, 255)).save(cg_dir / f"cg_epilogue_ch{idx:02d}_demo.png")
            ico_dir = gp / "assets" / "icons"
            ico_dir.mkdir(parents=True, exist_ok=True)
            for idx in range(1, 5):
                Image.new("RGBA", (64, 64), (190, 130, 70, 255)).save(ico_dir / f"icon_food_{idx:02d}.png")
                Image.new("RGBA", (64, 64), (220, 180, 60, 255)).save(ico_dir / f"icon_trophy_{idx:02d}.png")
            (gp / "scripts" / "campaign_v827.gd").write_text(
                "extends Node3D\n"
                f"const CHAPTER_ORDER: Array[String] = [{chapters_lit}]\n"
                'const SLOTS := ["weapon", "armor", "accessory"]\n'
                "const CHAPTER_CG_CAPTIONS := {}\n"
                "const BANQUET_DISHES := []\n"
                "const ACHIEVEMENT_SEALS: Array[Dictionary] = []\n"
                "const BOND_DUAL_TECHS: Array[Dictionary] = []\n"
                "var active_banquet_buff: Dictionary = {}\n"
                "var moral_alignment: int = 0\n"
                "func buy_shop_item(_id: String) -> bool: return true\n"
                "func get_chapter_cg_path(idx: int) -> String: return 'res://assets/textures/cg/cg_ch%02d_demo.png' % idx\n"
                "func get_chapter_epilogue_cg_path(idx: int) -> String: return 'res://assets/textures/cg/cg_epilogue_ch%02d_demo.png' % idx\n"
                "func order_banquet_dish(_id: String) -> Dictionary: return {'ok': true}\n"
                "func compute_bond_rank(_pts: int) -> int: return 1\n"
                "func record_story_choice(_ch: String, _id: String) -> void: pass\n"
                "func get_unlocked_achievement_seals() -> Array[Dictionary]: return []\n"
                "func get_dual_tech_for_pair(_a: String, _b: String) -> Dictionary: return {}\n",
                encoding="utf-8",
            )
            bad = gate.audit_hd2d_godot_project(root, enforce_strict=False, enforce_commercial=False)
            self.assertTrue(bad["has_achievement_seals_and_named_dual_techs"])
            self.assertFalse(bad["has_bond_cgs_and_fishing_alchemy_loop"])
            self.assertTrue(any("HD2D_BOND_CGS_OR_CRAFTING_LOOP_MISSING" in w for w in bad["warnings"]))

            for idx in range(1, 5):
                Image.new("RGBA", (64, 36), (110, 80, 140, 255)).save(cg_dir / f"cg_bond_{idx:02d}.png")
                Image.new("RGBA", (64, 64), (70, 160, 190, 255)).save(ico_dir / f"icon_fish_{idx:02d}.png")
                Image.new("RGBA", (64, 64), (80, 180, 90, 255)).save(ico_dir / f"icon_herb_{idx:02d}.png")
            (gp / "scripts" / "bond_cgs_crafting.gd").write_text(
                "extends Node\n"
                "const BOND_CG_CATALOG: Array[Dictionary] = []\n"
                "const SPIRIT_FISH_CATALOG: Array[Dictionary] = []\n"
                "const ALCHEMY_ELIXIR_CATALOG: Array[Dictionary] = []\n"
                "func get_bond_cg_for_hero(_id: String) -> Dictionary: return {}\n"
                "func catch_spirit_fish(_r: String = '') -> Dictionary: return {}\n"
                "func brew_alchemy_elixir(_id: String) -> Dictionary: return {'ok': true}\n",
                encoding="utf-8",
            )
            good = gate.audit_hd2d_godot_project(root, enforce_strict=False, enforce_commercial=False)
            self.assertTrue(good["has_bond_cgs_and_fishing_alchemy_loop"])
            self.assertFalse(any("HD2D_BOND_CGS_OR_CRAFTING_LOOP_MISSING" in w for w in good["warnings"]))

    def test_v829_boss_awakening_cutin_and_rematch_mirror(self) -> None:
        """Verifies v8.29 Rule 66: HD2D-BOSS-AWAKENING-REMATCH-01 (Boss Phase-2 awakening splash cut-in CGs & chronicle rematch mirror)."""
        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            root = tmp_dir / "v829_check"
            gp = _build_minimal_godot_project(root)
            chapters_lit = ", ".join(f'"ch{i}_arc"' for i in range(1, 7))
            cg_dir = gp / "assets" / "textures" / "cg"
            cg_dir.mkdir(parents=True, exist_ok=True)
            for idx in range(1, 5):
                Image.new("RGBA", (64, 36), (60, 90, 120, 255)).save(cg_dir / f"cg_ch{idx:02d}_demo.png")
                Image.new("RGBA", (64, 36), (120, 90, 60, 255)).save(cg_dir / f"cg_epilogue_ch{idx:02d}_demo.png")
                Image.new("RGBA", (64, 36), (110, 80, 140, 255)).save(cg_dir / f"cg_bond_{idx:02d}.png")
            ico_dir = gp / "assets" / "icons"
            ico_dir.mkdir(parents=True, exist_ok=True)
            for idx in range(1, 5):
                Image.new("RGBA", (64, 64), (190, 130, 70, 255)).save(ico_dir / f"icon_food_{idx:02d}.png")
                Image.new("RGBA", (64, 64), (220, 180, 60, 255)).save(ico_dir / f"icon_trophy_{idx:02d}.png")
                Image.new("RGBA", (64, 64), (70, 160, 190, 255)).save(ico_dir / f"icon_fish_{idx:02d}.png")
                Image.new("RGBA", (64, 64), (80, 180, 90, 255)).save(ico_dir / f"icon_herb_{idx:02d}.png")
            (gp / "scripts" / "campaign_v828.gd").write_text(
                "extends Node3D\n"
                f"const CHAPTER_ORDER: Array[String] = [{chapters_lit}]\n"
                'const SLOTS := ["weapon", "armor", "accessory"]\n'
                "const CHAPTER_CG_CAPTIONS := {}\n"
                "const BANQUET_DISHES := []\n"
                "const ACHIEVEMENT_SEALS: Array[Dictionary] = []\n"
                "const BOND_DUAL_TECHS: Array[Dictionary] = []\n"
                "const BOND_CG_CATALOG: Array[Dictionary] = []\n"
                "const SPIRIT_FISH_CATALOG: Array[Dictionary] = []\n"
                "const ALCHEMY_ELIXIR_CATALOG: Array[Dictionary] = []\n"
                "var active_banquet_buff: Dictionary = {}\n"
                "var moral_alignment: int = 0\n"
                'var boss_cfg := {"morph_frames": "res://a.tres", "phase2_portrait": "res://b.png", "icon": "res://assets/icons/icon_food_01.png"}\n'
                "func buy_shop_item(_id: String) -> bool: return true\n"
                "func get_chapter_cg_path(idx: int) -> String: return 'res://assets/textures/cg/cg_ch%02d_demo.png' % idx\n"
                "func get_chapter_epilogue_cg_path(idx: int) -> String: return 'res://assets/textures/cg/cg_epilogue_ch%02d_demo.png' % idx\n"
                "func order_banquet_dish(_id: String) -> Dictionary: return {'ok': true}\n"
                "func compute_bond_rank(_pts: int) -> int: return 1\n"
                "func record_story_choice(_ch: String, _id: String) -> void: pass\n"
                "func get_unlocked_achievement_seals() -> Array[Dictionary]: return []\n"
                "func get_dual_tech_for_pair(_a: String, _b: String) -> Dictionary: return {}\n"
                "func get_bond_cg_for_hero(_id: String) -> Dictionary: return {}\n"
                "func catch_spirit_fish(_r: String = '') -> Dictionary: return {}\n"
                "func brew_alchemy_elixir(_id: String) -> Dictionary: return {'ok': true}\n",
                encoding="utf-8",
            )
            bad = gate.audit_hd2d_godot_project(root, enforce_strict=False, enforce_commercial=False)
            self.assertTrue(bad["has_bond_cgs_and_fishing_alchemy_loop"])
            self.assertTrue(bad["has_rpg_item_icons_and_boss_phase2_morph"])
            self.assertFalse(bad["has_boss_awakening_cutin_and_rematch_mirror"])
            self.assertTrue(any("HD2D_BOSS_AWAKENING_OR_REMATCH_MISSING" in w for w in bad["warnings"]))

            for idx in range(1, 5):
                Image.new("RGBA", (64, 36), (170, 40, 40, 255)).save(cg_dir / f"cg_boss_p2_ch{idx:02d}.png")
            (gp / "scripts" / "boss_awakening_rematch.gd").write_text(
                "extends Node\n"
                "const BOSS_PHASE2_SPLASH_CATALOG: Array[Dictionary] = []\n"
                "const BOSS_REMATCH_TRIALS: Array[Dictionary] = []\n"
                "var boss_rematch_records: Dictionary = {}\n"
                "func get_boss_phase2_splash(_id: String) -> Dictionary: return {}\n"
                "func record_boss_rematch_victory(_id: String, _turns: int) -> Dictionary: return {}\n",
                encoding="utf-8",
            )
            good = gate.audit_hd2d_godot_project(root, enforce_strict=False, enforce_commercial=False)
            self.assertTrue(good["has_boss_awakening_cutin_and_rematch_mirror"])
            self.assertFalse(any("HD2D_BOSS_AWAKENING_OR_REMATCH_MISSING" in w for w in good["warnings"]))

    def test_v830_curio_appraisal_and_tea_ceremony_system(self) -> None:
        """Verifies v8.30 Rule 67: HD2D-CURIO-APPRAISAL-TEA-CEREMONY-01 (antique curio appraisal & tea-ceremony spirit resonance)."""
        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            root = tmp_dir / "v830_check"
            gp = _build_minimal_godot_project(root)
            chapters_lit = ", ".join(f'"ch{i}_arc"' for i in range(1, 7))
            cg_dir = gp / "assets" / "textures" / "cg"
            cg_dir.mkdir(parents=True, exist_ok=True)
            for idx in range(1, 5):
                Image.new("RGBA", (64, 36), (60, 90, 120, 255)).save(cg_dir / f"cg_ch{idx:02d}_demo.png")
                Image.new("RGBA", (64, 36), (120, 90, 60, 255)).save(cg_dir / f"cg_epilogue_ch{idx:02d}_demo.png")
                Image.new("RGBA", (64, 36), (110, 80, 140, 255)).save(cg_dir / f"cg_bond_{idx:02d}.png")
                Image.new("RGBA", (64, 36), (170, 40, 40, 255)).save(cg_dir / f"cg_boss_p2_ch{idx:02d}.png")
            ico_dir = gp / "assets" / "icons"
            ico_dir.mkdir(parents=True, exist_ok=True)
            for idx in range(1, 5):
                Image.new("RGBA", (64, 64), (190, 130, 70, 255)).save(ico_dir / f"icon_food_{idx:02d}.png")
                Image.new("RGBA", (64, 64), (220, 180, 60, 255)).save(ico_dir / f"icon_trophy_{idx:02d}.png")
                Image.new("RGBA", (64, 64), (70, 160, 190, 255)).save(ico_dir / f"icon_fish_{idx:02d}.png")
                Image.new("RGBA", (64, 64), (80, 180, 90, 255)).save(ico_dir / f"icon_herb_{idx:02d}.png")
            (gp / "scripts" / "campaign_v829.gd").write_text(
                "extends Node3D\n"
                f"const CHAPTER_ORDER: Array[String] = [{chapters_lit}]\n"
                'const SLOTS := ["weapon", "armor", "accessory"]\n'
                "const CHAPTER_CG_CAPTIONS := {}\n"
                "const BANQUET_DISHES := []\n"
                "const ACHIEVEMENT_SEALS: Array[Dictionary] = []\n"
                "const BOND_DUAL_TECHS: Array[Dictionary] = []\n"
                "const BOND_CG_CATALOG: Array[Dictionary] = []\n"
                "const SPIRIT_FISH_CATALOG: Array[Dictionary] = []\n"
                "const ALCHEMY_ELIXIR_CATALOG: Array[Dictionary] = []\n"
                "const BOSS_PHASE2_SPLASH_CATALOG: Array[Dictionary] = []\n"
                "const BOSS_REMATCH_TRIALS: Array[Dictionary] = []\n"
                "var active_banquet_buff: Dictionary = {}\n"
                "var boss_rematch_records: Dictionary = {}\n"
                "var moral_alignment: int = 0\n"
                'var boss_cfg := {"morph_frames": "res://a.tres", "phase2_portrait": "res://b.png", "icon": "res://assets/icons/icon_food_01.png"}\n'
                "func buy_shop_item(_id: String) -> bool: return true\n"
                "func get_chapter_cg_path(idx: int) -> String: return 'res://assets/textures/cg/cg_ch%02d_demo.png' % idx\n"
                "func get_chapter_epilogue_cg_path(idx: int) -> String: return 'res://assets/textures/cg/cg_epilogue_ch%02d_demo.png' % idx\n"
                "func order_banquet_dish(_id: String) -> Dictionary: return {'ok': true}\n"
                "func compute_bond_rank(_pts: int) -> int: return 1\n"
                "func record_story_choice(_ch: String, _id: String) -> void: pass\n"
                "func get_unlocked_achievement_seals() -> Array[Dictionary]: return []\n"
                "func get_dual_tech_for_pair(_a: String, _b: String) -> Dictionary: return {}\n"
                "func get_bond_cg_for_hero(_id: String) -> Dictionary: return {}\n"
                "func catch_spirit_fish(_r: String = '') -> Dictionary: return {}\n"
                "func brew_alchemy_elixir(_id: String) -> Dictionary: return {'ok': true}\n"
                "func get_boss_phase2_splash(_id: String) -> Dictionary: return {}\n"
                "func record_boss_rematch_victory(_id: String, _turns: int) -> Dictionary: return {}\n",
                encoding="utf-8",
            )
            bad = gate.audit_hd2d_godot_project(root, enforce_strict=False, enforce_commercial=False)
            self.assertTrue(bad["has_boss_awakening_cutin_and_rematch_mirror"])
            self.assertFalse(bad["has_curio_appraisal_and_tea_ceremony_system"])
            self.assertTrue(any("HD2D_CURIO_APPRAISAL_OR_TEA_CEREMONY_MISSING" in w for w in bad["warnings"]))

            for idx in range(1, 5):
                Image.new("RGBA", (64, 64), (160, 140, 80, 255)).save(ico_dir / f"icon_curio_{idx:02d}.png")
                Image.new("RGBA", (64, 64), (90, 160, 110, 255)).save(ico_dir / f"icon_tea_{idx:02d}.png")
            (gp / "scripts" / "curio_and_tea.gd").write_text(
                "extends Node\n"
                "const APPRAISABLE_CURIO_CATALOG: Array[Dictionary] = []\n"
                "const TEA_CEREMONY_CATALOG: Array[Dictionary] = []\n"
                "var appraised_curios: Dictionary = {}\n"
                "var active_tea_resonance: Dictionary = {}\n"
                "func appraise_curio(_id: String) -> Dictionary: return {'ok': true}\n"
                "func steep_tea_ceremony(_id: String) -> Dictionary: return {'ok': true}\n",
                encoding="utf-8",
            )
            good = gate.audit_hd2d_godot_project(root, enforce_strict=False, enforce_commercial=False)
            self.assertTrue(good["has_curio_appraisal_and_tea_ceremony_system"])
            self.assertFalse(any("HD2D_CURIO_APPRAISAL_OR_TEA_CEREMONY_MISSING" in w for w in good["warnings"]))

    def test_v831_celestial_divination_and_expedition_realms(self) -> None:
        """Verifies v8.31 Rule 68: HD2D-STARCHART-EXPEDITION-01 (celestial star-chart divination & secret grotto expeditions)."""
        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            root = tmp_dir / "v831_check"
            gp = _build_minimal_godot_project(root)
            chapters_lit = ", ".join(f'"ch{i}_arc"' for i in range(1, 7))
            cg_dir = gp / "assets" / "textures" / "cg"
            cg_dir.mkdir(parents=True, exist_ok=True)
            for idx in range(1, 5):
                Image.new("RGBA", (64, 36), (60, 90, 120, 255)).save(cg_dir / f"cg_ch{idx:02d}_demo.png")
                Image.new("RGBA", (64, 36), (120, 90, 60, 255)).save(cg_dir / f"cg_epilogue_ch{idx:02d}_demo.png")
                Image.new("RGBA", (64, 36), (110, 80, 140, 255)).save(cg_dir / f"cg_bond_{idx:02d}.png")
                Image.new("RGBA", (64, 36), (170, 40, 40, 255)).save(cg_dir / f"cg_boss_p2_ch{idx:02d}.png")
            ico_dir = gp / "assets" / "icons"
            ico_dir.mkdir(parents=True, exist_ok=True)
            for idx in range(1, 5):
                Image.new("RGBA", (64, 64), (190, 130, 70, 255)).save(ico_dir / f"icon_food_{idx:02d}.png")
                Image.new("RGBA", (64, 64), (220, 180, 60, 255)).save(ico_dir / f"icon_trophy_{idx:02d}.png")
                Image.new("RGBA", (64, 64), (70, 160, 190, 255)).save(ico_dir / f"icon_fish_{idx:02d}.png")
                Image.new("RGBA", (64, 64), (80, 180, 90, 255)).save(ico_dir / f"icon_herb_{idx:02d}.png")
                Image.new("RGBA", (64, 64), (160, 140, 80, 255)).save(ico_dir / f"icon_curio_{idx:02d}.png")
                Image.new("RGBA", (64, 64), (90, 160, 110, 255)).save(ico_dir / f"icon_tea_{idx:02d}.png")
            (gp / "scripts" / "campaign_v830.gd").write_text(
                "extends Node3D\n"
                f"const CHAPTER_ORDER: Array[String] = [{chapters_lit}]\n"
                'const SLOTS := ["weapon", "armor", "accessory"]\n'
                "const CHAPTER_CG_CAPTIONS := {}\n"
                "const BANQUET_DISHES := []\n"
                "const ACHIEVEMENT_SEALS: Array[Dictionary] = []\n"
                "const BOND_DUAL_TECHS: Array[Dictionary] = []\n"
                "const BOND_CG_CATALOG: Array[Dictionary] = []\n"
                "const SPIRIT_FISH_CATALOG: Array[Dictionary] = []\n"
                "const ALCHEMY_ELIXIR_CATALOG: Array[Dictionary] = []\n"
                "const BOSS_PHASE2_SPLASH_CATALOG: Array[Dictionary] = []\n"
                "const BOSS_REMATCH_TRIALS: Array[Dictionary] = []\n"
                "const APPRAISABLE_CURIO_CATALOG: Array[Dictionary] = []\n"
                "const TEA_CEREMONY_CATALOG: Array[Dictionary] = []\n"
                "var active_banquet_buff: Dictionary = {}\n"
                "var boss_rematch_records: Dictionary = {}\n"
                "var appraised_curios: Dictionary = {}\n"
                "var active_tea_resonance: Dictionary = {}\n"
                "var moral_alignment: int = 0\n"
                'var boss_cfg := {"morph_frames": "res://a.tres", "phase2_portrait": "res://b.png", "icon": "res://assets/icons/icon_food_01.png"}\n'
                "func buy_shop_item(_id: String) -> bool: return true\n"
                "func get_chapter_cg_path(idx: int) -> String: return 'res://assets/textures/cg/cg_ch%02d_demo.png' % idx\n"
                "func get_chapter_epilogue_cg_path(idx: int) -> String: return 'res://assets/textures/cg/cg_epilogue_ch%02d_demo.png' % idx\n"
                "func order_banquet_dish(_id: String) -> Dictionary: return {'ok': true}\n"
                "func compute_bond_rank(_pts: int) -> int: return 1\n"
                "func record_story_choice(_ch: String, _id: String) -> void: pass\n"
                "func get_unlocked_achievement_seals() -> Array[Dictionary]: return []\n"
                "func get_dual_tech_for_pair(_a: String, _b: String) -> Dictionary: return {}\n"
                "func get_bond_cg_for_hero(_id: String) -> Dictionary: return {}\n"
                "func catch_spirit_fish(_r: String = '') -> Dictionary: return {}\n"
                "func brew_alchemy_elixir(_id: String) -> Dictionary: return {'ok': true}\n"
                "func get_boss_phase2_splash(_id: String) -> Dictionary: return {}\n"
                "func record_boss_rematch_victory(_id: String, _turns: int) -> Dictionary: return {}\n"
                "func appraise_curio(_id: String) -> Dictionary: return {'ok': true}\n"
                "func steep_tea_ceremony(_id: String) -> Dictionary: return {'ok': true}\n",
                encoding="utf-8",
            )
            bad = gate.audit_hd2d_godot_project(root, enforce_strict=False, enforce_commercial=False)
            self.assertTrue(bad["has_curio_appraisal_and_tea_ceremony_system"])
            self.assertFalse(bad["has_celestial_divination_and_expedition_realms"])
            self.assertTrue(any("HD2D_STARCHART_OR_EXPEDITION_MISSING" in w for w in bad["warnings"]))

            for idx in range(1, 5):
                Image.new("RGBA", (64, 36), (30, 50, 110, 255)).save(cg_dir / f"cg_grotto_{idx:02d}.png")
                Image.new("RGBA", (64, 64), (210, 190, 90, 255)).save(ico_dir / f"icon_star_{idx:02d}.png")
            (gp / "scripts" / "starchart_grotto.gd").write_text(
                "extends Node\n"
                "const STAR_CHART_DIVINATIONS: Array[Dictionary] = []\n"
                "const SECRET_GROTTO_EXPEDITIONS: Array[Dictionary] = []\n"
                "var active_star_omen: Dictionary = {}\n"
                "var completed_grotto_expeditions: Dictionary = {}\n"
                "func divine_star_chart(_id: String) -> Dictionary: return {'ok': true}\n"
                "func dispatch_grotto_expedition(_id: String) -> Dictionary: return {'ok': true}\n",
                encoding="utf-8",
            )
            good = gate.audit_hd2d_godot_project(root, enforce_strict=False, enforce_commercial=False)
            self.assertTrue(good["has_celestial_divination_and_expedition_realms"])
            self.assertFalse(any("HD2D_STARCHART_OR_EXPEDITION_MISSING" in w for w in good["warnings"]))

    def test_v832_woodblock_folio_and_lantern_riddle_system(self) -> None:
        """Verifies v8.32 Rule 69: HD2D-WOODBLOCK-RIDDLE-01 (woodblock book-printing folios & lantern riddle poetry society)."""
        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            root = tmp_dir / "v832_check"
            gp = _build_minimal_godot_project(root)
            chapters_lit = ", ".join(f'"ch{i}_arc"' for i in range(1, 7))
            cg_dir = gp / "assets" / "textures" / "cg"
            cg_dir.mkdir(parents=True, exist_ok=True)
            for idx in range(1, 5):
                Image.new("RGBA", (64, 36), (60, 90, 120, 255)).save(cg_dir / f"cg_ch{idx:02d}_demo.png")
                Image.new("RGBA", (64, 36), (120, 90, 60, 255)).save(cg_dir / f"cg_epilogue_ch{idx:02d}_demo.png")
                Image.new("RGBA", (64, 36), (110, 80, 140, 255)).save(cg_dir / f"cg_bond_{idx:02d}.png")
                Image.new("RGBA", (64, 36), (170, 40, 40, 255)).save(cg_dir / f"cg_boss_p2_ch{idx:02d}.png")
                Image.new("RGBA", (64, 36), (30, 50, 110, 255)).save(cg_dir / f"cg_grotto_{idx:02d}.png")
            ico_dir = gp / "assets" / "icons"
            ico_dir.mkdir(parents=True, exist_ok=True)
            for idx in range(1, 5):
                Image.new("RGBA", (64, 64), (190, 130, 70, 255)).save(ico_dir / f"icon_food_{idx:02d}.png")
                Image.new("RGBA", (64, 64), (220, 180, 60, 255)).save(ico_dir / f"icon_trophy_{idx:02d}.png")
                Image.new("RGBA", (64, 64), (70, 160, 190, 255)).save(ico_dir / f"icon_fish_{idx:02d}.png")
                Image.new("RGBA", (64, 64), (80, 180, 90, 255)).save(ico_dir / f"icon_herb_{idx:02d}.png")
                Image.new("RGBA", (64, 64), (160, 140, 80, 255)).save(ico_dir / f"icon_curio_{idx:02d}.png")
                Image.new("RGBA", (64, 64), (90, 160, 110, 255)).save(ico_dir / f"icon_tea_{idx:02d}.png")
                Image.new("RGBA", (64, 64), (210, 190, 90, 255)).save(ico_dir / f"icon_star_{idx:02d}.png")
            (gp / "scripts" / "campaign_v831.gd").write_text(
                "extends Node3D\n"
                f"const CHAPTER_ORDER: Array[String] = [{chapters_lit}]\n"
                'const SLOTS := ["weapon", "armor", "accessory"]\n'
                "const CHAPTER_CG_CAPTIONS := {}\n"
                "const BANQUET_DISHES := []\n"
                "const ACHIEVEMENT_SEALS: Array[Dictionary] = []\n"
                "const BOND_DUAL_TECHS: Array[Dictionary] = []\n"
                "const BOND_CG_CATALOG: Array[Dictionary] = []\n"
                "const SPIRIT_FISH_CATALOG: Array[Dictionary] = []\n"
                "const ALCHEMY_ELIXIR_CATALOG: Array[Dictionary] = []\n"
                "const BOSS_PHASE2_SPLASH_CATALOG: Array[Dictionary] = []\n"
                "const BOSS_REMATCH_TRIALS: Array[Dictionary] = []\n"
                "const APPRAISABLE_CURIO_CATALOG: Array[Dictionary] = []\n"
                "const TEA_CEREMONY_CATALOG: Array[Dictionary] = []\n"
                "const STAR_CHART_DIVINATIONS: Array[Dictionary] = []\n"
                "const SECRET_GROTTO_EXPEDITIONS: Array[Dictionary] = []\n"
                "var active_banquet_buff: Dictionary = {}\n"
                "var boss_rematch_records: Dictionary = {}\n"
                "var appraised_curios: Dictionary = {}\n"
                "var active_tea_resonance: Dictionary = {}\n"
                "var active_star_omen: Dictionary = {}\n"
                "var completed_grotto_expeditions: Dictionary = {}\n"
                "var moral_alignment: int = 0\n"
                'var boss_cfg := {"morph_frames": "res://a.tres", "phase2_portrait": "res://b.png", "icon": "res://assets/icons/icon_food_01.png"}\n'
                "func buy_shop_item(_id: String) -> bool: return true\n"
                "func get_chapter_cg_path(idx: int) -> String: return 'res://assets/textures/cg/cg_ch%02d_demo.png' % idx\n"
                "func get_chapter_epilogue_cg_path(idx: int) -> String: return 'res://assets/textures/cg/cg_epilogue_ch%02d_demo.png' % idx\n"
                "func order_banquet_dish(_id: String) -> Dictionary: return {'ok': true}\n"
                "func compute_bond_rank(_pts: int) -> int: return 1\n"
                "func record_story_choice(_ch: String, _id: String) -> void: pass\n"
                "func get_unlocked_achievement_seals() -> Array[Dictionary]: return []\n"
                "func get_dual_tech_for_pair(_a: String, _b: String) -> Dictionary: return {}\n"
                "func get_bond_cg_for_hero(_id: String) -> Dictionary: return {}\n"
                "func catch_spirit_fish(_r: String = '') -> Dictionary: return {}\n"
                "func brew_alchemy_elixir(_id: String) -> Dictionary: return {'ok': true}\n"
                "func get_boss_phase2_splash(_id: String) -> Dictionary: return {}\n"
                "func record_boss_rematch_victory(_id: String, _turns: int) -> Dictionary: return {}\n"
                "func appraise_curio(_id: String) -> Dictionary: return {'ok': true}\n"
                "func steep_tea_ceremony(_id: String) -> Dictionary: return {'ok': true}\n"
                "func divine_star_chart(_id: String) -> Dictionary: return {'ok': true}\n"
                "func dispatch_grotto_expedition(_id: String) -> Dictionary: return {'ok': true}\n",
                encoding="utf-8",
            )
            bad = gate.audit_hd2d_godot_project(root, enforce_strict=False, enforce_commercial=False)
            self.assertTrue(bad["has_celestial_divination_and_expedition_realms"])
            self.assertFalse(bad["has_woodblock_folio_and_lantern_riddle_system"])
            self.assertTrue(any("HD2D_WOODBLOCK_OR_RIDDLE_MISSING" in w for w in bad["warnings"]))

            for idx in range(1, 5):
                Image.new("RGBA", (64, 36), (220, 200, 165, 255)).save(cg_dir / f"cg_woodblock_{idx:02d}.png")
                Image.new("RGBA", (64, 64), (160, 70, 50, 255)).save(ico_dir / f"icon_book_{idx:02d}.png")
            (gp / "scripts" / "woodblock_riddle.gd").write_text(
                "extends Node\n"
                "const WOODBLOCK_FOLIO_CATALOG: Array[Dictionary] = []\n"
                "const LANTERN_RIDDLE_CATALOG: Array[Dictionary] = []\n"
                "var printed_woodblock_folios: Dictionary = {}\n"
                "var solved_lantern_riddles: Dictionary = {}\n"
                "var active_literary_inspiration: Dictionary = {}\n"
                "func print_woodblock_folio(_id: String) -> Dictionary: return {'ok': true}\n"
                "func solve_lantern_riddle(_id: String) -> Dictionary: return {'ok': true}\n",
                encoding="utf-8",
            )
            good = gate.audit_hd2d_godot_project(root, enforce_strict=False, enforce_commercial=False)
            self.assertTrue(good["has_woodblock_folio_and_lantern_riddle_system"])
            self.assertFalse(any("HD2D_WOODBLOCK_OR_RIDDLE_MISSING" in w for w in good["warnings"]))

    def test_v833_spirit_homestead_and_companion_keepsakes(self) -> None:
        """Verifies v8.33 Rule 70: HD2D-HOMESTEAD-KEEPSAKE-01 (spirit homestead gardening & companion keepsake gifts)."""
        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            root = tmp_dir / "v833_check"
            gp = _build_minimal_godot_project(root)
            chapters_lit = ", ".join(f'"ch{i}_arc"' for i in range(1, 7))
            cg_dir = gp / "assets" / "textures" / "cg"
            cg_dir.mkdir(parents=True, exist_ok=True)
            for idx in range(1, 5):
                Image.new("RGBA", (64, 36), (60, 90, 120, 255)).save(cg_dir / f"cg_ch{idx:02d}_demo.png")
                Image.new("RGBA", (64, 36), (120, 90, 60, 255)).save(cg_dir / f"cg_epilogue_ch{idx:02d}_demo.png")
                Image.new("RGBA", (64, 36), (110, 80, 140, 255)).save(cg_dir / f"cg_bond_{idx:02d}.png")
                Image.new("RGBA", (64, 36), (170, 40, 40, 255)).save(cg_dir / f"cg_boss_p2_ch{idx:02d}.png")
                Image.new("RGBA", (64, 36), (30, 50, 110, 255)).save(cg_dir / f"cg_grotto_{idx:02d}.png")
                Image.new("RGBA", (64, 36), (220, 200, 165, 255)).save(cg_dir / f"cg_woodblock_{idx:02d}.png")
            ico_dir = gp / "assets" / "icons"
            ico_dir.mkdir(parents=True, exist_ok=True)
            for idx in range(1, 5):
                Image.new("RGBA", (64, 64), (190, 130, 70, 255)).save(ico_dir / f"icon_food_{idx:02d}.png")
                Image.new("RGBA", (64, 64), (220, 180, 60, 255)).save(ico_dir / f"icon_trophy_{idx:02d}.png")
                Image.new("RGBA", (64, 64), (70, 160, 190, 255)).save(ico_dir / f"icon_fish_{idx:02d}.png")
                Image.new("RGBA", (64, 64), (80, 180, 90, 255)).save(ico_dir / f"icon_herb_{idx:02d}.png")
                Image.new("RGBA", (64, 64), (160, 140, 80, 255)).save(ico_dir / f"icon_curio_{idx:02d}.png")
                Image.new("RGBA", (64, 64), (90, 160, 110, 255)).save(ico_dir / f"icon_tea_{idx:02d}.png")
                Image.new("RGBA", (64, 64), (210, 190, 90, 255)).save(ico_dir / f"icon_star_{idx:02d}.png")
                Image.new("RGBA", (64, 64), (160, 70, 50, 255)).save(ico_dir / f"icon_book_{idx:02d}.png")
            (gp / "scripts" / "campaign_v832.gd").write_text(
                "extends Node3D\n"
                f"const CHAPTER_ORDER: Array[String] = [{chapters_lit}]\n"
                'const SLOTS := ["weapon", "armor", "accessory"]\n'
                "const CHAPTER_CG_CAPTIONS := {}\n"
                "const BANQUET_DISHES := []\n"
                "const ACHIEVEMENT_SEALS: Array[Dictionary] = []\n"
                "const BOND_DUAL_TECHS: Array[Dictionary] = []\n"
                "const BOND_CG_CATALOG: Array[Dictionary] = []\n"
                "const SPIRIT_FISH_CATALOG: Array[Dictionary] = []\n"
                "const ALCHEMY_ELIXIR_CATALOG: Array[Dictionary] = []\n"
                "const BOSS_PHASE2_SPLASH_CATALOG: Array[Dictionary] = []\n"
                "const BOSS_REMATCH_TRIALS: Array[Dictionary] = []\n"
                "const APPRAISABLE_CURIO_CATALOG: Array[Dictionary] = []\n"
                "const TEA_CEREMONY_CATALOG: Array[Dictionary] = []\n"
                "const STAR_CHART_DIVINATIONS: Array[Dictionary] = []\n"
                "const SECRET_GROTTO_EXPEDITIONS: Array[Dictionary] = []\n"
                "const WOODBLOCK_FOLIO_CATALOG: Array[Dictionary] = []\n"
                "const LANTERN_RIDDLE_CATALOG: Array[Dictionary] = []\n"
                "var active_banquet_buff: Dictionary = {}\n"
                "var boss_rematch_records: Dictionary = {}\n"
                "var appraised_curios: Dictionary = {}\n"
                "var active_tea_resonance: Dictionary = {}\n"
                "var active_star_omen: Dictionary = {}\n"
                "var completed_grotto_expeditions: Dictionary = {}\n"
                "var printed_woodblock_folios: Dictionary = {}\n"
                "var solved_lantern_riddles: Dictionary = {}\n"
                "var active_literary_inspiration: Dictionary = {}\n"
                "var moral_alignment: int = 0\n"
                'var boss_cfg := {"morph_frames": "res://a.tres", "phase2_portrait": "res://b.png", "icon": "res://assets/icons/icon_food_01.png"}\n'
                "func buy_shop_item(_id: String) -> bool: return true\n"
                "func get_chapter_cg_path(idx: int) -> String: return 'res://assets/textures/cg/cg_ch%02d_demo.png' % idx\n"
                "func get_chapter_epilogue_cg_path(idx: int) -> String: return 'res://assets/textures/cg/cg_epilogue_ch%02d_demo.png' % idx\n"
                "func order_banquet_dish(_id: String) -> Dictionary: return {'ok': true}\n"
                "func compute_bond_rank(_pts: int) -> int: return 1\n"
                "func record_story_choice(_ch: String, _id: String) -> void: pass\n"
                "func get_unlocked_achievement_seals() -> Array[Dictionary]: return []\n"
                "func get_dual_tech_for_pair(_a: String, _b: String) -> Dictionary: return {}\n"
                "func get_bond_cg_for_hero(_id: String) -> Dictionary: return {}\n"
                "func catch_spirit_fish(_r: String = '') -> Dictionary: return {}\n"
                "func brew_alchemy_elixir(_id: String) -> Dictionary: return {'ok': true}\n"
                "func get_boss_phase2_splash(_id: String) -> Dictionary: return {}\n"
                "func record_boss_rematch_victory(_id: String, _turns: int) -> Dictionary: return {}\n"
                "func appraise_curio(_id: String) -> Dictionary: return {'ok': true}\n"
                "func steep_tea_ceremony(_id: String) -> Dictionary: return {'ok': true}\n"
                "func divine_star_chart(_id: String) -> Dictionary: return {'ok': true}\n"
                "func dispatch_grotto_expedition(_id: String) -> Dictionary: return {'ok': true}\n"
                "func print_woodblock_folio(_id: String) -> Dictionary: return {'ok': true}\n"
                "func solve_lantern_riddle(_id: String) -> Dictionary: return {'ok': true}\n",
                encoding="utf-8",
            )
            bad = gate.audit_hd2d_godot_project(root, enforce_strict=False, enforce_commercial=False)
            self.assertTrue(bad["has_woodblock_folio_and_lantern_riddle_system"])
            self.assertFalse(bad["has_spirit_homestead_and_companion_keepsakes"])
            self.assertTrue(any("HD2D_HOMESTEAD_OR_KEEPSAKE_MISSING" in w for w in bad["warnings"]))

            for idx in range(1, 5):
                Image.new("RGBA", (64, 36), (110, 170, 100, 255)).save(cg_dir / f"cg_homestead_{idx:02d}.png")
                Image.new("RGBA", (64, 64), (190, 140, 175, 255)).save(ico_dir / f"icon_keepsake_{idx:02d}.png")
            (gp / "scripts" / "homestead_keepsakes.gd").write_text(
                "extends Node\n"
                "const SPIRIT_HOMESTEAD_CROPS: Array[Dictionary] = []\n"
                "const COMPANION_KEEPSAKE_CATALOG: Array[Dictionary] = []\n"
                "var harvested_homestead_crops: Dictionary = {}\n"
                "var gifted_companion_keepsakes: Dictionary = {}\n"
                "var active_homestead_blessing: Dictionary = {}\n"
                "func harvest_spirit_garden(_id: String) -> Dictionary: return {'ok': true}\n"
                "func gift_companion_keepsake(_id: String) -> Dictionary: return {'ok': true}\n",
                encoding="utf-8",
            )
            good = gate.audit_hd2d_godot_project(root, enforce_strict=False, enforce_commercial=False)
            self.assertTrue(good["has_spirit_homestead_and_companion_keepsakes"])
            self.assertFalse(any("HD2D_HOMESTEAD_OR_KEEPSAKE_MISSING" in w for w in good["warnings"]))

    def test_v834_caravan_trade_and_tactical_formations(self) -> None:
        """Verifies v8.34 Rule 71: HD2D-CARAVAN-MOUNT-FORMATION-01 (caravan trade, sacred mounts & tactical formations)."""
        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            root = tmp_dir / "v834_check"
            gp = _build_minimal_godot_project(root)
            chapters_lit = ", ".join(f'"ch{i}_arc"' for i in range(1, 7))
            cg_dir = gp / "assets" / "textures" / "cg"
            cg_dir.mkdir(parents=True, exist_ok=True)
            for idx in range(1, 5):
                Image.new("RGBA", (64, 36), (60, 90, 120, 255)).save(cg_dir / f"cg_ch{idx:02d}_demo.png")
                Image.new("RGBA", (64, 36), (120, 90, 60, 255)).save(cg_dir / f"cg_epilogue_ch{idx:02d}_demo.png")
                Image.new("RGBA", (64, 36), (110, 80, 140, 255)).save(cg_dir / f"cg_bond_{idx:02d}.png")
                Image.new("RGBA", (64, 36), (170, 40, 40, 255)).save(cg_dir / f"cg_boss_p2_ch{idx:02d}.png")
                Image.new("RGBA", (64, 36), (30, 50, 110, 255)).save(cg_dir / f"cg_grotto_{idx:02d}.png")
                Image.new("RGBA", (64, 36), (220, 200, 165, 255)).save(cg_dir / f"cg_woodblock_{idx:02d}.png")
                Image.new("RGBA", (64, 36), (110, 170, 100, 255)).save(cg_dir / f"cg_homestead_{idx:02d}.png")
            ico_dir = gp / "assets" / "icons"
            ico_dir.mkdir(parents=True, exist_ok=True)
            for idx in range(1, 5):
                Image.new("RGBA", (64, 64), (190, 130, 70, 255)).save(ico_dir / f"icon_food_{idx:02d}.png")
                Image.new("RGBA", (64, 64), (220, 180, 60, 255)).save(ico_dir / f"icon_trophy_{idx:02d}.png")
                Image.new("RGBA", (64, 64), (70, 160, 190, 255)).save(ico_dir / f"icon_fish_{idx:02d}.png")
                Image.new("RGBA", (64, 64), (80, 180, 90, 255)).save(ico_dir / f"icon_herb_{idx:02d}.png")
                Image.new("RGBA", (64, 64), (160, 140, 80, 255)).save(ico_dir / f"icon_curio_{idx:02d}.png")
                Image.new("RGBA", (64, 64), (90, 160, 110, 255)).save(ico_dir / f"icon_tea_{idx:02d}.png")
                Image.new("RGBA", (64, 64), (210, 190, 90, 255)).save(ico_dir / f"icon_star_{idx:02d}.png")
                Image.new("RGBA", (64, 64), (160, 70, 50, 255)).save(ico_dir / f"icon_book_{idx:02d}.png")
                Image.new("RGBA", (64, 64), (190, 140, 175, 255)).save(ico_dir / f"icon_keepsake_{idx:02d}.png")
            (gp / "scripts" / "campaign_v833.gd").write_text(
                "extends Node3D\n"
                f"const CHAPTER_ORDER: Array[String] = [{chapters_lit}]\n"
                'const SLOTS := ["weapon", "armor", "accessory"]\n'
                "const CHAPTER_CG_CAPTIONS := {}\n"
                "const BANQUET_DISHES := []\n"
                "const ACHIEVEMENT_SEALS: Array[Dictionary] = []\n"
                "const BOND_DUAL_TECHS: Array[Dictionary] = []\n"
                "const BOND_CG_CATALOG: Array[Dictionary] = []\n"
                "const SPIRIT_FISH_CATALOG: Array[Dictionary] = []\n"
                "const ALCHEMY_ELIXIR_CATALOG: Array[Dictionary] = []\n"
                "const BOSS_PHASE2_SPLASH_CATALOG: Array[Dictionary] = []\n"
                "const BOSS_REMATCH_TRIALS: Array[Dictionary] = []\n"
                "const APPRAISABLE_CURIO_CATALOG: Array[Dictionary] = []\n"
                "const TEA_CEREMONY_CATALOG: Array[Dictionary] = []\n"
                "const STAR_CHART_DIVINATIONS: Array[Dictionary] = []\n"
                "const SECRET_GROTTO_EXPEDITIONS: Array[Dictionary] = []\n"
                "const WOODBLOCK_FOLIO_CATALOG: Array[Dictionary] = []\n"
                "const LANTERN_RIDDLE_CATALOG: Array[Dictionary] = []\n"
                "const SPIRIT_HOMESTEAD_CROPS: Array[Dictionary] = []\n"
                "const COMPANION_KEEPSAKE_CATALOG: Array[Dictionary] = []\n"
                "var active_banquet_buff: Dictionary = {}\n"
                "var boss_rematch_records: Dictionary = {}\n"
                "var appraised_curios: Dictionary = {}\n"
                "var active_tea_resonance: Dictionary = {}\n"
                "var active_star_omen: Dictionary = {}\n"
                "var completed_grotto_expeditions: Dictionary = {}\n"
                "var printed_woodblock_folios: Dictionary = {}\n"
                "var solved_lantern_riddles: Dictionary = {}\n"
                "var active_literary_inspiration: Dictionary = {}\n"
                "var harvested_homestead_crops: Dictionary = {}\n"
                "var gifted_companion_keepsakes: Dictionary = {}\n"
                "var active_homestead_blessing: Dictionary = {}\n"
                "var moral_alignment: int = 0\n"
                'var boss_cfg := {"morph_frames": "res://a.tres", "phase2_portrait": "res://b.png", "icon": "res://assets/icons/icon_food_01.png"}\n'
                "func buy_shop_item(_id: String) -> bool: return true\n"
                "func get_chapter_cg_path(idx: int) -> String: return 'res://assets/textures/cg/cg_ch%02d_demo.png' % idx\n"
                "func get_chapter_epilogue_cg_path(idx: int) -> String: return 'res://assets/textures/cg/cg_epilogue_ch%02d_demo.png' % idx\n"
                "func order_banquet_dish(_id: String) -> Dictionary: return {'ok': true}\n"
                "func compute_bond_rank(_pts: int) -> int: return 1\n"
                "func record_story_choice(_ch: String, _id: String) -> void: pass\n"
                "func get_unlocked_achievement_seals() -> Array[Dictionary]: return []\n"
                "func get_dual_tech_for_pair(_a: String, _b: String) -> Dictionary: return {}\n"
                "func get_bond_cg_for_hero(_id: String) -> Dictionary: return {}\n"
                "func catch_spirit_fish(_r: String = '') -> Dictionary: return {}\n"
                "func brew_alchemy_elixir(_id: String) -> Dictionary: return {'ok': true}\n"
                "func get_boss_phase2_splash(_id: String) -> Dictionary: return {}\n"
                "func record_boss_rematch_victory(_id: String, _turns: int) -> Dictionary: return {}\n"
                "func appraise_curio(_id: String) -> Dictionary: return {'ok': true}\n"
                "func steep_tea_ceremony(_id: String) -> Dictionary: return {'ok': true}\n"
                "func divine_star_chart(_id: String) -> Dictionary: return {'ok': true}\n"
                "func dispatch_grotto_expedition(_id: String) -> Dictionary: return {'ok': true}\n"
                "func print_woodblock_folio(_id: String) -> Dictionary: return {'ok': true}\n"
                "func solve_lantern_riddle(_id: String) -> Dictionary: return {'ok': true}\n"
                "func harvest_spirit_garden(_id: String) -> Dictionary: return {'ok': true}\n"
                "func gift_companion_keepsake(_id: String) -> Dictionary: return {'ok': true}\n",
                encoding="utf-8",
            )
            bad = gate.audit_hd2d_godot_project(root, enforce_strict=False, enforce_commercial=False)
            self.assertTrue(bad["has_spirit_homestead_and_companion_keepsakes"])
            self.assertFalse(bad["has_caravan_trade_and_tactical_formations"])
            self.assertTrue(any("HD2D_CARAVAN_OR_FORMATION_MISSING" in w for w in bad["warnings"]))

            for idx in range(1, 5):
                Image.new("RGBA", (64, 36), (205, 175, 110, 255)).save(cg_dir / f"cg_caravan_{idx:02d}.png")
                Image.new("RGBA", (64, 64), (210, 165, 75, 255)).save(ico_dir / f"icon_formation_{idx:02d}.png")
            (gp / "scripts" / "caravan_formation.gd").write_text(
                "extends Node\n"
                "const CARAVAN_TRADE_ROUTES: Array[Dictionary] = []\n"
                "const SACRED_MOUNT_CATALOG: Array[Dictionary] = []\n"
                "const TACTICAL_FORMATION_CATALOG: Array[Dictionary] = []\n"
                "var completed_caravan_trades: Dictionary = {}\n"
                "var active_sacred_mount: String = ''\n"
                "var active_tactical_formation: Dictionary = {}\n"
                "func dispatch_caravan_trade(_id: String) -> Dictionary: return {'ok': true}\n"
                "func equip_sacred_mount(_id: String) -> Dictionary: return {'ok': true}\n"
                "func set_tactical_formation(_id: String) -> Dictionary: return {'ok': true}\n",
                encoding="utf-8",
            )
            good = gate.audit_hd2d_godot_project(root, enforce_strict=False, enforce_commercial=False)
            self.assertTrue(good["has_caravan_trade_and_tactical_formations"])
            self.assertFalse(any("HD2D_CARAVAN_OR_FORMATION_MISSING" in w for w in good["warnings"]))

    def test_v835_shadow_puppet_theatre_and_opera_repertoire(self) -> None:
        """Verifies v8.35 Rule 72: HD2D-SHADOW-PUPPET-OPERA-01 (shadow-puppet theatre plays & opera role masteries)."""
        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            root = tmp_dir / "v835_check"
            gp = _build_minimal_godot_project(root)
            chapters_lit = ", ".join(f'"ch{i}_arc"' for i in range(1, 7))
            cg_dir = gp / "assets" / "textures" / "cg"
            cg_dir.mkdir(parents=True, exist_ok=True)
            for idx in range(1, 5):
                Image.new("RGBA", (64, 36), (60, 90, 120, 255)).save(cg_dir / f"cg_ch{idx:02d}_demo.png")
                Image.new("RGBA", (64, 36), (120, 90, 60, 255)).save(cg_dir / f"cg_epilogue_ch{idx:02d}_demo.png")
                Image.new("RGBA", (64, 36), (110, 80, 140, 255)).save(cg_dir / f"cg_bond_{idx:02d}.png")
                Image.new("RGBA", (64, 36), (170, 40, 40, 255)).save(cg_dir / f"cg_boss_p2_ch{idx:02d}.png")
                Image.new("RGBA", (64, 36), (30, 50, 110, 255)).save(cg_dir / f"cg_grotto_{idx:02d}.png")
                Image.new("RGBA", (64, 36), (220, 200, 165, 255)).save(cg_dir / f"cg_woodblock_{idx:02d}.png")
                Image.new("RGBA", (64, 36), (110, 170, 100, 255)).save(cg_dir / f"cg_homestead_{idx:02d}.png")
                Image.new("RGBA", (64, 36), (205, 175, 110, 255)).save(cg_dir / f"cg_caravan_{idx:02d}.png")
            ico_dir = gp / "assets" / "icons"
            ico_dir.mkdir(parents=True, exist_ok=True)
            for idx in range(1, 5):
                Image.new("RGBA", (64, 64), (190, 130, 70, 255)).save(ico_dir / f"icon_food_{idx:02d}.png")
                Image.new("RGBA", (64, 64), (220, 180, 60, 255)).save(ico_dir / f"icon_trophy_{idx:02d}.png")
                Image.new("RGBA", (64, 64), (70, 160, 190, 255)).save(ico_dir / f"icon_fish_{idx:02d}.png")
                Image.new("RGBA", (64, 64), (80, 180, 90, 255)).save(ico_dir / f"icon_herb_{idx:02d}.png")
                Image.new("RGBA", (64, 64), (160, 140, 80, 255)).save(ico_dir / f"icon_curio_{idx:02d}.png")
                Image.new("RGBA", (64, 64), (90, 160, 110, 255)).save(ico_dir / f"icon_tea_{idx:02d}.png")
                Image.new("RGBA", (64, 64), (210, 190, 90, 255)).save(ico_dir / f"icon_star_{idx:02d}.png")
                Image.new("RGBA", (64, 64), (160, 70, 50, 255)).save(ico_dir / f"icon_book_{idx:02d}.png")
                Image.new("RGBA", (64, 64), (190, 140, 175, 255)).save(ico_dir / f"icon_keepsake_{idx:02d}.png")
                Image.new("RGBA", (64, 64), (210, 165, 75, 255)).save(ico_dir / f"icon_formation_{idx:02d}.png")
            (gp / "scripts" / "campaign_v834.gd").write_text(
                "extends Node3D\n"
                f"const CHAPTER_ORDER: Array[String] = [{chapters_lit}]\n"
                'const SLOTS := ["weapon", "armor", "accessory"]\n'
                "const CHAPTER_CG_CAPTIONS := {}\n"
                "const BANQUET_DISHES := []\n"
                "const ACHIEVEMENT_SEALS: Array[Dictionary] = []\n"
                "const BOND_DUAL_TECHS: Array[Dictionary] = []\n"
                "const BOND_CG_CATALOG: Array[Dictionary] = []\n"
                "const SPIRIT_FISH_CATALOG: Array[Dictionary] = []\n"
                "const ALCHEMY_ELIXIR_CATALOG: Array[Dictionary] = []\n"
                "const BOSS_PHASE2_SPLASH_CATALOG: Array[Dictionary] = []\n"
                "const BOSS_REMATCH_TRIALS: Array[Dictionary] = []\n"
                "const APPRAISABLE_CURIO_CATALOG: Array[Dictionary] = []\n"
                "const TEA_CEREMONY_CATALOG: Array[Dictionary] = []\n"
                "const STAR_CHART_DIVINATIONS: Array[Dictionary] = []\n"
                "const SECRET_GROTTO_EXPEDITIONS: Array[Dictionary] = []\n"
                "const WOODBLOCK_FOLIO_CATALOG: Array[Dictionary] = []\n"
                "const LANTERN_RIDDLE_CATALOG: Array[Dictionary] = []\n"
                "const SPIRIT_HOMESTEAD_CROPS: Array[Dictionary] = []\n"
                "const COMPANION_KEEPSAKE_CATALOG: Array[Dictionary] = []\n"
                "const CARAVAN_TRADE_ROUTES: Array[Dictionary] = []\n"
                "const SACRED_MOUNT_CATALOG: Array[Dictionary] = []\n"
                "const TACTICAL_FORMATION_CATALOG: Array[Dictionary] = []\n"
                "var active_banquet_buff: Dictionary = {}\n"
                "var boss_rematch_records: Dictionary = {}\n"
                "var appraised_curios: Dictionary = {}\n"
                "var active_tea_resonance: Dictionary = {}\n"
                "var active_star_omen: Dictionary = {}\n"
                "var completed_grotto_expeditions: Dictionary = {}\n"
                "var printed_woodblock_folios: Dictionary = {}\n"
                "var solved_lantern_riddles: Dictionary = {}\n"
                "var active_literary_inspiration: Dictionary = {}\n"
                "var harvested_homestead_crops: Dictionary = {}\n"
                "var gifted_companion_keepsakes: Dictionary = {}\n"
                "var active_homestead_blessing: Dictionary = {}\n"
                "var completed_caravan_trades: Dictionary = {}\n"
                "var active_sacred_mount: String = ''\n"
                "var active_tactical_formation: Dictionary = {}\n"
                "var moral_alignment: int = 0\n"
                'var boss_cfg := {"morph_frames": "res://a.tres", "phase2_portrait": "res://b.png", "icon": "res://assets/icons/icon_food_01.png"}\n'
                "func buy_shop_item(_id: String) -> bool: return true\n"
                "func get_chapter_cg_path(idx: int) -> String: return 'res://assets/textures/cg/cg_ch%02d_demo.png' % idx\n"
                "func get_chapter_epilogue_cg_path(idx: int) -> String: return 'res://assets/textures/cg/cg_epilogue_ch%02d_demo.png' % idx\n"
                "func order_banquet_dish(_id: String) -> Dictionary: return {'ok': true}\n"
                "func compute_bond_rank(_pts: int) -> int: return 1\n"
                "func record_story_choice(_ch: String, _id: String) -> void: pass\n"
                "func get_unlocked_achievement_seals() -> Array[Dictionary]: return []\n"
                "func get_dual_tech_for_pair(_a: String, _b: String) -> Dictionary: return {}\n"
                "func get_bond_cg_for_hero(_id: String) -> Dictionary: return {}\n"
                "func catch_spirit_fish(_r: String = '') -> Dictionary: return {}\n"
                "func brew_alchemy_elixir(_id: String) -> Dictionary: return {'ok': true}\n"
                "func get_boss_phase2_splash(_id: String) -> Dictionary: return {}\n"
                "func record_boss_rematch_victory(_id: String, _turns: int) -> Dictionary: return {}\n"
                "func appraise_curio(_id: String) -> Dictionary: return {'ok': true}\n"
                "func steep_tea_ceremony(_id: String) -> Dictionary: return {'ok': true}\n"
                "func divine_star_chart(_id: String) -> Dictionary: return {'ok': true}\n"
                "func dispatch_grotto_expedition(_id: String) -> Dictionary: return {'ok': true}\n"
                "func print_woodblock_folio(_id: String) -> Dictionary: return {'ok': true}\n"
                "func solve_lantern_riddle(_id: String) -> Dictionary: return {'ok': true}\n"
                "func harvest_spirit_garden(_id: String) -> Dictionary: return {'ok': true}\n"
                "func gift_companion_keepsake(_id: String) -> Dictionary: return {'ok': true}\n"
                "func dispatch_caravan_trade(_id: String) -> Dictionary: return {'ok': true}\n"
                "func equip_sacred_mount(_id: String) -> Dictionary: return {'ok': true}\n"
                "func set_tactical_formation(_id: String) -> Dictionary: return {'ok': true}\n",
                encoding="utf-8",
            )
            bad = gate.audit_hd2d_godot_project(root, enforce_strict=False, enforce_commercial=False)
            self.assertTrue(bad["has_caravan_trade_and_tactical_formations"])
            self.assertFalse(bad["has_shadow_puppet_theatre_and_opera_repertoire"])
            self.assertTrue(any("HD2D_PUPPET_OR_OPERA_MISSING" in w for w in bad["warnings"]))

            for idx in range(1, 5):
                Image.new("RGBA", (64, 36), (210, 140, 50, 255)).save(cg_dir / f"cg_puppet_{idx:02d}.png")
                Image.new("RGBA", (64, 64), (195, 55, 45, 255)).save(ico_dir / f"icon_opera_{idx:02d}.png")
            (gp / "scripts" / "puppet_opera.gd").write_text(
                "extends Node\n"
                "const SHADOW_PUPPET_REPERTOIRE: Array[Dictionary] = []\n"
                "const OPERA_ROLE_MASTERIES: Array[Dictionary] = []\n"
                "var staged_shadow_plays: Dictionary = {}\n"
                "var mastered_opera_roles: Dictionary = {}\n"
                "var active_opera_stance: Dictionary = {}\n"
                "func stage_shadow_play(_id: String) -> Dictionary: return {'ok': true}\n"
                "func master_opera_role(_id: String) -> Dictionary: return {'ok': true}\n",
                encoding="utf-8",
            )
            good = gate.audit_hd2d_godot_project(root, enforce_strict=False, enforce_commercial=False)
            self.assertTrue(good["has_shadow_puppet_theatre_and_opera_repertoire"])
            self.assertFalse(any("HD2D_PUPPET_OR_OPERA_MISSING" in w for w in good["warnings"]))

    def test_v837_mobile_safe_web_pck_budget(self) -> None:
        """Verifies v8.37 Rule 73: HD2D-WEB-PCK-BUDGET-01 (mobile-safe WebGL2 PCK budget & orphaned .fontdata hygiene)."""
        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            root = tmp_dir / "v837_check"
            gp = _build_minimal_godot_project(root)
            web_dir = root / "dist" / "web"
            web_dir.mkdir(parents=True, exist_ok=True)
            pck_path = web_dir / "index.pck"
            with open(pck_path, "wb") as fh:
                fh.truncate(231_000_000)
            imp_dir = gp / ".godot" / "imported"
            imp_dir.mkdir(parents=True, exist_ok=True)
            orphan_fd = imp_dir / "ui_font.ttc-deadbeef.fontdata"
            orphan_fd.write_bytes(b"ORPHAN_FONT")

            bad = gate.audit_hd2d_godot_project(root, enforce_strict=True, enforce_commercial=True)
            self.assertFalse(bad["has_mobile_safe_web_pck_budget"])
            self.assertTrue(any("HD2D_WEB_PCK_OVERSIZED" in i for i in bad["issues"]))
            self.assertTrue(any("HD2D_ORPHANED_FONTDATA_CACHE" in i for i in bad["issues"]))

            with open(pck_path, "wb") as fh:
                fh.truncate(120_000_000)
            orphan_fd.unlink()

            good = gate.audit_hd2d_godot_project(root, enforce_strict=True, enforce_commercial=True)
            self.assertTrue(good["has_mobile_safe_web_pck_budget"])
            self.assertFalse(any("HD2D_WEB_PCK_OVERSIZED" in i for i in good["issues"]))
            self.assertFalse(any("HD2D_ORPHANED_FONTDATA_CACHE" in i for i in good["issues"]))

    def test_v838_chapter_pack_streaming_and_light_title_boot(self) -> None:
        """Verifies v8.38 Rule 74: HD2D-CHAPTER-PACK-STREAM-01 (modular per-chapter `.pck` streaming & 3D-free Title boot)."""
        import godot_headless_builder as ghb

        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            root = tmp_dir / "v838_check"
            gp = _build_minimal_godot_project(root)
            chapters_lit = ", ".join(f'"ch{i}_arc"' for i in range(1, 7))
            (gp / "scripts" / "main_bad.gd").write_text(
                "extends Node\n"
                f"const CHAPTER_ORDER: Array[String] = [{chapters_lit}]\n"
                "func _show_title_screen() -> void:\n"
                '\t_mount_scene_now("overworld")\n',
                encoding="utf-8",
            )
            cg_dir = gp / "assets" / "textures" / "cg"
            cg_dir.mkdir(parents=True, exist_ok=True)
            for idx in range(1, 6):
                Image.new("RGBA", (64, 36), (50 + idx * 20, 90, 130, 255)).save(cg_dir / f"cg_ch{idx:02d}.png")
            ghb.build_headless_imports(gp)

            web_dir = root / "dist" / "web"
            web_dir.mkdir(parents=True, exist_ok=True)
            with open(web_dir / "index.pck", "wb") as fh:
                fh.truncate(100_000_000)

            bad = gate.audit_hd2d_godot_project(root, enforce_strict=True, enforce_commercial=True)
            self.assertFalse(bad["has_on_demand_chapter_pack_streaming"])
            self.assertTrue(any("HD2D_TITLE_EAGER_3D_MOUNT" in i for i in bad["issues"]))
            self.assertTrue(any("HD2D_CHAPTER_PACK_STREAM_MISSING" in i for i in bad["issues"]))

            # Fix title boot + build real split packs with godot_headless_builder.build_split_web_packs()
            (gp / "scripts" / "main_bad.gd").write_text(
                "extends Node\n"
                f"const CHAPTER_ORDER: Array[String] = [{chapters_lit}]\n"
                "func _show_title_screen() -> void:\n"
                "\tpass\n"
                "func _load_ch() -> void:\n"
                '\tawait HD2DSceneHelpers.ensure_packs_loaded(self, ["ch01"])\n',
                encoding="utf-8",
            )
            plan_path = gp / "pack_plan.json"
            plan_path.write_text(
                json.dumps(
                    {
                        "packs_subdir": "packs",
                        "core_keep": [],
                        "packs": {f"ch{idx:02d}": [f"assets/textures/cg/cg_ch{idx:02d}.png"] for idx in range(1, 6)},
                    }
                ),
                encoding="utf-8",
            )
            split_res = ghb.build_split_web_packs(gp, web_dir, plan_path)
            self.assertEqual(split_res["packs_count"], 5)
            self.assertTrue((web_dir / "packs" / "packs_manifest.json").is_file())

            good = gate.audit_hd2d_godot_project(root, enforce_strict=True, enforce_commercial=True)
            self.assertTrue(good["has_mobile_safe_web_pck_budget"])
            self.assertTrue(good["has_on_demand_chapter_pack_streaming"])
            self.assertFalse(any("HD2D_TITLE_EAGER_3D_MOUNT" in i for i in good["issues"]))
            self.assertFalse(any("HD2D_CHAPTER_PACK_STREAM_MISSING" in i for i in good["issues"]))


if __name__ == "__main__":
    unittest.main()
