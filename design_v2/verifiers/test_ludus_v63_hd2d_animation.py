#!/usr/bin/env python3
"""
LUDUS-HARNESS v6.3 — Universal Unit Tests for HD-2D Multi-Animation SpriteFrames Foundry
(`verifiers/test_ludus_v63_hd2d_animation.py`)
"""
from __future__ import annotations

import json
import math
import re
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
FOUNDRY_SCRIPT = FOUNDRY_DIR / "hd2d_spriteframes_foundry.py"

if str(FOUNDRY_DIR) not in sys.path:
    sys.path.insert(0, str(FOUNDRY_DIR))

import hd2d_spriteframes_foundry as foundry  # noqa: E402


EXPECTED_ANIMATIONS: Dict[str, Tuple[int, float, bool]] = {
    "idle": (4, 5.0, True),
    "walk": (6, 9.0, True),
    "attack": (5, 12.0, False),
    "cast": (4, 8.0, False),
    "hurt": (3, 10.0, False),
    "victory": (4, 7.0, True),
}


def _make_synthetic_humanoid(w: int = 96, h: int = 128) -> Image.Image:
    """Synthesizes a crisp transparent RGBA pixel-art humanoid sprite for universal testing."""
    arr = np.zeros((h, w, 4), dtype=np.uint8)
    # Head (y: 12..38, x: 36..60)
    arr[12:38, 36:60] = (232, 186, 148, 255)
    # Hair/cap top
    arr[10:22, 34:62] = (54, 48, 72, 255)
    # Neck
    arr[38:44, 43:53] = (210, 162, 126, 255)
    # Torso & cloak
    arr[44:86, 30:66] = (64, 92, 140, 255)
    # Trailing cloak wing on right + weapon protrusion on left
    arr[52:92, 66:80] = (156, 48, 54, 255)
    arr[54:62, 10:30] = (212, 224, 236, 255)
    # Left leg & boot (x: 34..45, y: 86..120)
    arr[86:112, 34:45] = (46, 52, 68, 255)
    arr[112:120, 31:46] = (92, 64, 48, 255)
    # Right leg & boot (x: 51..62, y: 86..120)
    arr[86:112, 51:62] = (46, 52, 68, 255)
    arr[112:120, 50:65] = (92, 64, 48, 255)
    return Image.fromarray(arr, "RGBA")


def _make_synthetic_creature(w: int = 160, h: int = 192) -> Image.Image:
    """Synthesizes an asymmetric towering creature silhouette for boss-scale testing."""
    arr = np.zeros((h, w, 4), dtype=np.uint8)
    # Antlers / horns
    arr[8:52, 28:42] = (120, 92, 64, 255)
    arr[12:52, 112:126] = (120, 92, 64, 255)
    # Head shifted slightly right
    arr[42:82, 64:118] = (72, 118, 108, 255)
    # Massive shoulders & torso
    arr[70:142, 24:136] = (164, 132, 74, 255)
    # Two heavy legs reaching bottom
    arr[142:186, 34:64] = (68, 86, 78, 255)
    arr[142:186, 94:124] = (68, 86, 78, 255)
    return Image.fromarray(arr, "RGBA")


def _measure_sheet_cell_foot(sheet_arr: np.ndarray, rect: Dict[str, int]) -> Tuple[float, int]:
    cell = sheet_arr[rect["y"] : rect["y"] + rect["h"], rect["x"] : rect["x"] + rect["w"]]
    a = cell[..., 3] > 24
    ys, xs = np.where(a)
    if len(ys) == 0:
        return (rect["w"] * 0.5, rect["h"] - 1)
    y0, y1 = int(ys.min()), int(ys.max())
    h = max(1, y1 - y0 + 1)
    band_h = max(3, int(round(h * 0.06)))
    foot_band = a[max(y0, y1 - band_h + 1) : y1 + 1, :]
    _, fxs = np.where(foot_band)
    mid_x = 0.5 * (float(fxs.min()) + float(fxs.max())) if len(fxs) else 0.5 * (float(xs.min()) + float(xs.max()))
    return (mid_x, y1)


class TestHD2DSpriteFramesFoundry(unittest.TestCase):
    def test_cli_generates_valid_sheet_tres_meta_and_stable_feet(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            src_png = tmp_dir / "synthetic_actor.png"
            out_dir = tmp_dir / "out"
            _make_synthetic_humanoid().save(src_png)

            res_prefix = "res://assets/test_actors"
            actor_name = "test_hero"
            proc = subprocess.run(
                [
                    sys.executable,
                    str(FOUNDRY_SCRIPT),
                    "--input",
                    str(src_png),
                    "--name",
                    actor_name,
                    "--out-dir",
                    str(out_dir),
                    "--res-prefix",
                    res_prefix,
                ],
                capture_output=True,
                text=True,
                check=True,
            )
            cli_payload = json.loads(proc.stdout)
            self.assertTrue(cli_payload["ok"])

            sheet_path = out_dir / f"{actor_name}_anim_sheet.png"
            tres_path = out_dir / f"{actor_name}_frames.tres"
            meta_path = out_dir / f"{actor_name}_anim_meta.json"
            self.assertTrue(sheet_path.is_file())
            self.assertTrue(tres_path.is_file())
            self.assertTrue(meta_path.is_file())

            sheet_im = Image.open(sheet_path).convert("RGBA")
            sheet_arr = np.asarray(sheet_im, dtype=np.uint8)
            sheet_w, sheet_h = sheet_im.size
            meta = json.loads(meta_path.read_text(encoding="utf-8"))
            tres_text = tres_path.read_text(encoding="utf-8")

            # 1. Verify Godot 4 .tres header, ext_resource, and load_steps
            total_frames = sum(v[0] for v in EXPECTED_ANIMATIONS.values())
            expected_load_steps = 2 + total_frames
            self.assertIn(
                f'[gd_resource type="SpriteFrames" load_steps={expected_load_steps} format=3]',
                tres_text,
            )
            self.assertIn(
                f'[ext_resource type="Texture2D" path="{res_prefix}/{actor_name}_anim_sheet.png" id="1"]',
                tres_text,
            )

            # 2. Verify all 6 animations exist in metadata AND .tres with matching specs
            self.assertEqual(set(meta["animations"].keys()), set(EXPECTED_ANIMATIONS.keys()))
            for anim_name, (exp_frames, exp_fps, exp_loop) in EXPECTED_ANIMATIONS.items():
                ameta = meta["animations"][anim_name]
                self.assertEqual(ameta["frames"], exp_frames)
                self.assertAlmostEqual(float(ameta["fps"]), exp_fps, places=2)
                self.assertEqual(bool(ameta["loop"]), exp_loop)
                self.assertIn(f'"name": &"{anim_name}"', tres_text)
                self.assertIn(f'"speed": {exp_fps:.1f}', tres_text)

            # 3. Verify all AtlasTexture sub-resources have valid in-bounds non-overlapping Rect2 regions
            region_matches = re.findall(
                r'\[sub_resource type="AtlasTexture" id="([^"]+)"\]\s*'
                r'atlas = ExtResource\("1"\)\s*'
                r'region = Rect2\((\d+),\s*(\d+),\s*(\d+),\s*(\d+)\)',
                tres_text,
            )
            self.assertEqual(len(region_matches), total_frames)
            seen_boxes: List[Tuple[int, int, int, int]] = []
            for sub_id, rx_s, ry_s, rw_s, rh_s in region_matches:
                rx, ry, rw, rh = int(rx_s), int(ry_s), int(rw_s), int(rh_s)
                self.assertGreater(rw, 0, f"{sub_id} width must be > 0")
                self.assertGreater(rh, 0, f"{sub_id} height must be > 0")
                self.assertGreaterEqual(rx, 0)
                self.assertGreaterEqual(ry, 0)
                self.assertLessEqual(rx + rw, sheet_w, f"{sub_id} exceeds sheet width")
                self.assertLessEqual(ry + rh, sheet_h, f"{sub_id} exceeds sheet height")
                self.assertNotIn((rx, ry, rw, rh), seen_boxes, f"Duplicate region for {sub_id}")
                seen_boxes.append((rx, ry, rw, rh))

            # 4. Independently verify foot-pin stability on idle & walk directly from rendered sheet pixels
            ref_rect = meta["animations"]["idle"]["regions"][0]
            ref_fx, ref_fy1 = _measure_sheet_cell_foot(sheet_arr, ref_rect)
            for anim_name in ("idle", "walk"):
                for idx, rect in enumerate(meta["animations"][anim_name]["regions"]):
                    fx, fy1 = _measure_sheet_cell_foot(sheet_arr, rect)
                    drift = math.hypot(fx - ref_fx, float(fy1 - ref_fy1))
                    self.assertLessEqual(
                        drift,
                        1.5,
                        f"{anim_name}[{idx}] foot drift {drift:.2f}px exceeds 1.5px limit",
                    )
            self.assertLessEqual(float(meta["qc"]["grounded_max_foot_drift_px"]), 1.5)

            # 5. Verify non-identical motion frames across walk and attack
            for anim_name in ("walk", "attack"):
                rects = meta["animations"][anim_name]["regions"]
                cells = [
                    sheet_arr[r["y"] : r["y"] + r["h"], r["x"] : r["x"] + r["w"]]
                    for r in rects
                ]
                distinct_pairs = 0
                for i in range(len(cells) - 1):
                    diff_pixels = int(np.any(cells[i] != cells[i + 1], axis=-1).sum())
                    if diff_pixels > 0:
                        distinct_pairs += 1
                    self.assertGreater(
                        diff_pixels,
                        20,
                        f"{anim_name} frames {i}->{i + 1} should exhibit visible motion",
                    )
                self.assertEqual(distinct_pairs, len(cells) - 1)

            # 6. Verify zero cell-border clipping across all 26 frames
            for anim_name, ameta in meta["animations"].items():
                for idx, r in enumerate(ameta["regions"]):
                    cell = sheet_arr[r["y"] : r["y"] + r["h"], r["x"] : r["x"] + r["w"]]
                    a = cell[..., 3] > 24
                    self.assertFalse(bool(a[0, :].any()), f"{anim_name}[{idx}] clips top border")
                    self.assertFalse(bool(a[-1, :].any()), f"{anim_name}[{idx}] clips bottom border")
                    self.assertFalse(bool(a[:, 0].any()), f"{anim_name}[{idx}] clips left border")
                    self.assertFalse(bool(a[:, -1].any()), f"{anim_name}[{idx}] clips right border")

            # 7. Verify hurt frame 0 has high-contrast white hit-flash vs idle frame 0
            idle0_r = meta["animations"]["idle"]["regions"][0]
            hurt0_r = meta["animations"]["hurt"]["regions"][0]
            idle0 = sheet_arr[idle0_r["y"] : idle0_r["y"] + idle0_r["h"], idle0_r["x"] : idle0_r["x"] + idle0_r["w"]]
            hurt0 = sheet_arr[hurt0_r["y"] : hurt0_r["y"] + hurt0_r["h"], hurt0_r["x"] : hurt0_r["x"] + hurt0_r["w"]]
            idle_luma = float(idle0[idle0[..., 3] > 24, :3].mean())
            hurt_luma = float(hurt0[hurt0[..., 3] > 24, :3].mean())
            self.assertGreater(hurt_luma, idle_luma + 60.0, "hurt frame 0 should have bright hit-flash")

    def test_towering_creature_silhouette_stability(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            src_png = tmp_dir / "synthetic_boss.png"
            out_dir = tmp_dir / "out"
            _make_synthetic_creature().save(src_png)

            res = foundry.build_spriteframes_bundle(
                input_path=src_png,
                actor_name="test_creature",
                out_dir=out_dir,
                res_prefix="res://assets/bosses",
                facing_mode="right",
            )
            self.assertTrue(res["ok"])
            self.assertLessEqual(float(res["grounded_max_foot_drift_px"]), 1.0)

    def test_hd2d_texel_clash_procedural_actor_blocks_and_clean_passes(self) -> None:
        verifiers_dir = REPO_DESIGN_V2 / "verifiers"
        if str(verifiers_dir) not in sys.path:
            sys.path.insert(0, str(verifiers_dir))
        import hd2d_godot_gate as gate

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
            base_gd = (
                "var roughness = 0.96\n"
                "var pitch_degrees := -29.0\n"
                "var default_fov := 24.5\n"
                "var roof_dissolve = true\n"
                "var dof_blur_near_enabled = true\n"
                "var dof_blur_far_enabled = true\n"
                "func rack_focus(): pass\n"
                "var boost_level = 0\nvar shield = 4\nvar revealed_weaknesses = {}\n"
                "func play_footstep(): var s = 'stone wood grass'\n"
                "func save_game(): FileAccess.open('user://s.json', FileAccess.WRITE)\n"
                "class_name Actor extends AnimatedSprite3D\n"
            )
            # Defective: mixes low-res 32x32 procedural NPC block builder
            (gd_dir / "scripts" / "world.gd").write_text(
                base_gd + "func _make_villager_tex():\n\tvar img := Image.create(32, 32, false, Image.FORMAT_RGBA8)\n",
                encoding="utf-8",
            )
            bad = gate.audit_hd2d_godot_project(root, enforce_strict=True)
            self.assertFalse(bad["hd2d_godot_ok"])
            self.assertTrue(bad["proc_block_actor_detected"])
            self.assertTrue(any("HD2D_TEXEL_CLASH_PROCEDURAL_ACTOR" in s for s in bad["issues"]))

            # Clean: removes procedural block builder, uses AnimatedSprite3D
            (gd_dir / "scripts" / "world.gd").write_text(base_gd, encoding="utf-8")
            good = gate.audit_hd2d_godot_project(root, enforce_strict=True)
            self.assertTrue(good["hd2d_godot_ok"])
            self.assertTrue(good["has_animated_actors"])
            self.assertFalse(good["proc_block_actor_detected"])


if __name__ == "__main__":
    unittest.main()
