#!/usr/bin/env python3
"""
LUDUS-HARNESS v8.1 — Regression & Anti-Goodhart Tests for
`character_craft_and_raster_gate.py` (G-1..G-5), strict `actor_wardrobe_gate.py`,
and `anim_biomechanics_gate.py` COM upper bound.
"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path
from typing import Dict, List, Tuple

import numpy as np

VERIFIERS_DIR = Path(__file__).resolve().parent
if str(VERIFIERS_DIR) not in sys.path:
    sys.path.insert(0, str(VERIFIERS_DIR))

import anim_biomechanics_gate as bio_gate
from actor_wardrobe_gate import evaluate_actor_wardrobe_variants
from character_craft_and_raster_gate import (
    evaluate_focal_dominance,
    evaluate_ground_contact_and_stride,
    evaluate_phase_silhouette_sync,
    evaluate_pixel_cluster_integrity,
    evaluate_runtime_raster_integrity,
)


def _make_clean_humanoid_cell(
    *,
    dark_helmet_head: bool = False,
    white_diaper_pelvis: bool = False,
    orphan_noise: bool = False,
    uniform_black_outline: bool = False,
    torso_rgb: Tuple[int, int, int] = (72, 84, 96),
    wide_shoulders: bool = False,
    coat_tail: bool = False,
    foot_y: int = 123,
) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Synthesize a clean 96x128 RGBA albedo + emission + ORM cell."""
    alb = np.zeros((128, 96, 4), dtype=np.uint8)
    emi = np.zeros((128, 96, 4), dtype=np.uint8)
    orm = np.zeros((128, 96, 4), dtype=np.uint8)

    # Head (14px tall: y=39..53, x=41..55 -> ~196px)
    hy0 = foot_y - 84
    hy1 = foot_y - 70
    if dark_helmet_head:
        alb[hy0:hy1, 41:55] = [30, 32, 38, 255]
        # 2 bright emissive eyes (robot helmet anti-pattern)
        alb[hy0 + 5 : hy0 + 7, 48:52] = [235, 64, 52, 255]
        emi[hy0 + 5 : hy0 + 7, 48:52] = [255, 48, 36, 255]
    else:
        # Swept-back dark hair (left/top) + warm readable face skin (right/front) + non-emissive shades
        alb[hy0:hy1, 41:48] = [38, 36, 48, 255]  # hair shadow/base
        alb[hy0 + 1 : hy0 + 3, 43:48] = [78, 74, 94, 255]  # crown highlight
        alb[hy0 + 2 : hy1 - 1, 47:55] = [212, 162, 130, 255]  # warm face skin (L~0.72)
        alb[hy0 + 3 : hy1 - 2, 47:50] = [174, 126, 98, 255]  # face mid shadow (L~0.58)
        alb[hy0 + 5 : hy0 + 7, 50:54] = [56, 36, 42, 255]  # non-emissive dark aviator shades
        alb[hy0 + 9 : hy0 + 12, 49:54] = [82, 64, 58, 255]  # warm beard/goatee
    orm[hy0:hy1, 41:55] = [225, 145, 92, 255]

    # Torso (midtone)
    tx0, tx1 = (33, 63) if wide_shoulders else (38, 58)
    ty0, ty1 = hy1, foot_y - 42
    alb[ty0:ty1, tx0:tx1] = [torso_rgb[0], torso_rgb[1], torso_rgb[2], 255]
    alb[ty0 : ty0 + 4, tx0:tx1] = [min(255, torso_rgb[0] + 22), min(255, torso_rgb[1] + 22), min(255, torso_rgb[2] + 22), 255]
    orm[ty0:ty1, tx0:tx1] = [220, 175, 200, 255]

    # Gleaming chrome cyber-arm (low porosity)
    alb[ty0 + 2 : ty1 + 6, 56:62] = [184, 198, 214, 255]
    alb[ty0 + 2 : ty0 + 10, 58:62] = [226, 236, 246, 255]
    orm[ty0 + 2 : ty1 + 6, 56:62] = [245, 42, 14, 255]

    # Pelvis / belt band
    py0, py1 = ty1, foot_y - 32
    if white_diaper_pelvis:
        alb[py0:py1, 38:58] = [240, 236, 228, 255]
        orm[py0:py1, 38:58] = [220, 195, 230, 255]
    else:
        alb[py0:py1, 38:58] = [44, 52, 66, 255]
        orm[py0:py1, 38:58] = [210, 165, 190, 255]

    # Legs + boots
    alb[py1 : foot_y - 10, 39:57] = [42, 50, 66, 255]
    alb[py1 : foot_y - 10, 46:50] = [56, 66, 84, 255]
    orm[py1 : foot_y - 10, 39:57] = [210, 178, 198, 255]
    alb[foot_y - 10 : foot_y + 1, 39:57] = [34, 30, 36, 255]
    orm[foot_y - 10 : foot_y + 1, 39:57] = [200, 105, 45, 255]

    # Optional coat tail
    if coat_tail:
        alb[ty0 + 4 : foot_y - 12, 30:39] = [torso_rgb[0], torso_rgb[1], torso_rgb[2], 255]
        alb[ty0 + 4 : ty0 + 18, 30:35] = [min(255, torso_rgb[0] + 34), min(255, torso_rgb[1] + 34), min(255, torso_rgb[2] + 34), 255]
        orm[ty0 + 4 : foot_y - 12, 30:39] = [215, 172, 195, 255]

    if uniform_black_outline:
        fg = alb[:, :, 3] >= 128
        from actor_craft_and_airborne_gate import _erode_binary_mask
        perim = fg & (~_erode_binary_mask(fg, 1))
        alb[perim, :3] = [14, 18, 26]

    if orphan_noise:
        rng = np.random.default_rng(7)
        fg_y, fg_x = np.where(alb[:, :, 3] >= 128)
        for idx in range(0, len(fg_y), 4):
            y, x = int(fg_y[idx]), int(fg_x[idx])
            alb[y, x, :3] = rng.integers(30, 230, size=3, dtype=np.uint8)

    return alb, emi, orm


def _make_texel_id_grid(
    n_cols: int = 16,
    n_rows: int = 24,
    scale_x: int = 4,
    scale_y: int = 4,
    rotate_deg: float = 0.0,
    non_uniform_stretch: bool = False,
) -> np.ndarray:
    """Synthesize a runtime uRenderPassMode==3 texel-ID render."""
    h = n_rows * scale_y + 40
    w = n_cols * scale_x + 40
    img = np.zeros((h, w, 4), dtype=np.uint8)
    rng = np.random.default_rng(42)

    y_cursor = 20
    for r in range(n_rows):
        bh = scale_y + (2 if (non_uniform_stretch and r % 2 == 0) else 0)
        x_cursor = 20
        for c in range(n_cols):
            bw = scale_x + (3 if (non_uniform_stretch and c % 3 == 0) else 0)
            col = rng.integers(40, 245, size=3, dtype=np.uint8)
            if y_cursor + bh <= h and x_cursor + bw <= w:
                img[y_cursor : y_cursor + bh, x_cursor : x_cursor + bw, :3] = col
                img[y_cursor : y_cursor + bh, x_cursor : x_cursor + bw, 3] = 255
            x_cursor += bw
        y_cursor += bh

    if abs(rotate_deg) > 1e-3:
        from PIL import Image
        im = Image.fromarray(img, mode="RGBA").rotate(rotate_deg, resample=Image.Resampling.NEAREST)
        img = np.asarray(im, dtype=np.uint8)
    return img


class TestLudusV81CharacterCraftAndMotion(unittest.TestCase):
    # ---- G-1: FOCAL-DOMINANCE-01 ----
    def test_g1_clean_humanoid_face_passes(self) -> None:
        alb, emi, orm = _make_clean_humanoid_cell()
        res = evaluate_focal_dominance(alb, emission=emi, orm=orm)
        self.assertTrue(res["passed"], f"Expected clean humanoid face to pass G-1: {res}")
        self.assertGreaterEqual(res["metrics"]["focal_contrast_dominance"], 1.15)
        self.assertGreaterEqual(res["metrics"]["focal_readable_px"], 24)
        self.assertEqual(res["metrics"]["focal_emissive_px"], 0)
        self.assertLessEqual(res["metrics"]["pelvis_bright_cloth_ratio"], 0.08)

    def test_g1_blocks_dark_helmet_with_glowing_eyes(self) -> None:
        alb, emi, orm = _make_clean_humanoid_cell(dark_helmet_head=True)
        res = evaluate_focal_dominance(alb, emission=emi, orm=orm)
        self.assertFalse(res["passed"])
        joined = " ".join(res["violations"])
        self.assertIn("FOCAL_UNREADABLE_FEATURE", joined)
        self.assertIn("FOCAL_EXCESSIVE_EMISSIVE_PX", joined)

    def test_g1_blocks_white_diaper_pelvis_cloth(self) -> None:
        alb, emi, orm = _make_clean_humanoid_cell(white_diaper_pelvis=True)
        res = evaluate_focal_dominance(alb, emission=emi, orm=orm)
        self.assertFalse(res["passed"])
        self.assertTrue(any("FOCAL_PELVIS_BRIGHT_CLOTH_DISTRACTION" in v for v in res["violations"]), res)

    # ---- G-2: PIXEL-CLUSTER-INTEGRITY-01 ----
    def test_g2_clean_pixel_clusters_pass(self) -> None:
        alb, _, _ = _make_clean_humanoid_cell()
        meta = {"outline_mode": "inward_selout", "cell_w": 96, "cell_h": 128}
        res = evaluate_pixel_cluster_integrity(alb, atlas_meta=meta)
        self.assertTrue(res["passed"], f"Expected clean clusters to pass G-2: {res}")
        self.assertLessEqual(res["metrics"]["palette_color_count"], 24)
        self.assertLessEqual(res["metrics"]["orphan_pixel_ratio"], 0.08)

    def test_g2_blocks_noisy_bloated_palette_and_black_wrapped_outline(self) -> None:
        alb_noisy, _, _ = _make_clean_humanoid_cell(orphan_noise=True)
        res_noisy = evaluate_pixel_cluster_integrity(alb_noisy)
        self.assertFalse(res_noisy["passed"])
        joined = " ".join(res_noisy["violations"])
        self.assertIn("CLUSTER_PALETTE_BLOAT", joined)
        self.assertIn("CLUSTER_ORPHAN_SPECKLES", joined)

        alb_wrap, _, _ = _make_clean_humanoid_cell(uniform_black_outline=True)
        res_wrap = evaluate_pixel_cluster_integrity(alb_wrap, atlas_meta={"outline_mode": "outer_black"})
        self.assertFalse(res_wrap["passed"])
        joined_w = " ".join(res_wrap["violations"])
        self.assertIn("CLUSTER_MONOCHROME_OUTLINE", joined_w)
        self.assertIn("CLUSTER_DARK_WRAPPED_OUTLINE", joined_w)
        self.assertIn("CLUSTER_INVALID_OUTLINE_MODE", joined_w)

    # ---- G-3: GROUND-CONTACT-STRIDE-01 ----
    def test_g3_locked_stride_passes_and_skating_or_penetration_blocked(self) -> None:
        # 6.2 m/s at 48 tpm -> 4.96 px/tick
        # 2-tick step = -9.92 px, 3-tick step = -14.88 px
        good_meta = {
            "foot_baseline_px": 123.0,
            "texel_density_tpm": 48,
            "animations": {
                "run": {
                    "loop": True,
                    "ref_speed_mps": 6.2,
                    "contacts": {"foot_l": [0, 1, 2], "foot_r": [4, 5, 6]},
                    "frames": [
                        {"duration_frames": 3, "foot_l_px": [60.0, 123.0], "foot_r_px": [34.0, 114.0]},
                        {"duration_frames": 2, "foot_l_px": [45.1, 123.0], "foot_r_px": [44.0, 116.0]},
                        {"duration_frames": 2, "foot_l_px": [35.2, 123.0], "foot_r_px": [56.0, 115.0]},
                        {"duration_frames": 3, "foot_l_px": [28.0, 113.0], "foot_r_px": [62.0, 118.0]},
                        {"duration_frames": 3, "foot_l_px": [34.0, 114.0], "foot_r_px": [60.0, 123.0]},
                        {"duration_frames": 2, "foot_l_px": [44.0, 116.0], "foot_r_px": [45.1, 123.0]},
                        {"duration_frames": 2, "foot_l_px": [56.0, 115.0], "foot_r_px": [35.2, 123.0]},
                        {"duration_frames": 3, "foot_l_px": [62.0, 118.0], "foot_r_px": [28.0, 113.0]},
                    ],
                }
            },
        }
        res_ok = evaluate_ground_contact_and_stride(good_meta)
        self.assertTrue(res_ok["passed"], f"Expected locked stride to pass G-3: {res_ok}")

        # Anti-Goodhart: skating + penetrating + hovering
        bad_meta = {
            "foot_baseline_px": 123.0,
            "texel_density_tpm": 48,
            "animations": {
                "run": {
                    "loop": True,
                    "ref_speed_mps": 6.2,
                    "contacts": {"foot_l": [0, 1, 2], "foot_r": [4, 5, 6]},
                    "frames": [
                        {"duration_frames": 3, "foot_l_px": [52.0, 126.0], "foot_r_px": [34.0, 114.0]},
                        {"duration_frames": 2, "foot_l_px": [48.0, 120.0], "foot_r_px": [44.0, 116.0]},
                        {"duration_frames": 2, "foot_l_px": [45.0, 123.0], "foot_r_px": [56.0, 115.0]},
                        {"duration_frames": 3, "foot_l_px": [40.0, 113.0], "foot_r_px": [52.0, 118.0]},
                        {"duration_frames": 3, "foot_l_px": [34.0, 114.0], "foot_r_px": [52.0, 123.0]},
                        {"duration_frames": 2, "foot_l_px": [44.0, 116.0], "foot_r_px": [49.0, 123.0]},
                        {"duration_frames": 2, "foot_l_px": [56.0, 115.0], "foot_r_px": [46.0, 123.0]},
                        {"duration_frames": 3, "foot_l_px": [52.0, 118.0], "foot_r_px": [40.0, 113.0]},
                    ],
                }
            },
        }
        res_bad = evaluate_ground_contact_and_stride(bad_meta)
        self.assertFalse(res_bad["passed"])
        joined = " ".join(res_bad["violations"])
        self.assertIn("GROUND_PENETRATION", joined)
        self.assertIn("GROUND_CONTACT_HOVER", joined)
        self.assertIn("GROUND_STANCE_SKATE", joined)
        self.assertIn("GROUND_STRIDE_SPEED_MISMATCH", joined)

    # ---- G-4: PHASE-SILHOUETTE-SYNC-01 ----
    def test_g4_distinct_airborne_and_combos_pass_and_clones_blocked(self) -> None:
        # 5 rows x 3 cols of 64x64 cells: run, jump, fall, combo1, combo2
        cw, ch = 64, 64
        atlas = np.zeros((ch * 5, cw * 3, 4), dtype=np.uint8)

        def paint_rect(row: int, col: int, y0: int, y1: int, x0: int, x1: int) -> None:
            atlas[row * ch + y0 : row * ch + y1, col * cw + x0 : col * cw + x1] = [180, 180, 200, 255]

        # Row 0: run (grounded y=16..60, alternating legs)
        paint_rect(0, 0, 16, 60, 24, 40)
        paint_rect(0, 1, 17, 60, 22, 42)
        paint_rect(0, 2, 16, 60, 25, 39)

        # Row 1: jump (tucked high up y=6..40)
        paint_rect(1, 0, 12, 54, 24, 40)
        paint_rect(1, 1, 6, 38, 22, 42)
        paint_rect(1, 2, 4, 34, 20, 44)

        # Row 2: fall (splayed mid-high y=10..48, wide arms)
        paint_rect(2, 0, 10, 46, 12, 52)
        paint_rect(2, 1, 12, 48, 10, 54)
        paint_rect(2, 2, 14, 50, 14, 50)

        # Row 3: combo1 (horizontal forward slash)
        paint_rect(3, 0, 16, 60, 24, 40)
        paint_rect(3, 1, 16, 60, 24, 58)
        paint_rect(3, 2, 16, 60, 24, 44)

        # Row 4: combo2 (overhead rising uppercut)
        paint_rect(4, 0, 16, 60, 24, 40)
        paint_rect(4, 1, 4, 60, 22, 44)
        paint_rect(4, 2, 14, 60, 24, 42)

        def make_frames(row: int, durs: List[int]) -> List[Dict[str, object]]:
            return [{"index": c, "rect": [c * cw, row * ch, cw, ch], "duration_frames": durs[c]} for c in range(len(durs))]

        meta_ok = {
            "foot_baseline_px": 60,
            "animations": {
                "run": {"loop": True, "frames": make_frames(0, [3, 2, 3])},
                "jump": {"loop": False, "frames": make_frames(1, [2, 3, 3])},
                "fall": {"loop": False, "frames": make_frames(2, [3, 3, 3])},
                "combo1": {"loop": False, "contact_frame": 1, "startup_ticks": 2, "frames": make_frames(3, [2, 3, 4])},
                "combo2": {"loop": False, "contact_frame": 1, "startup_ticks": 3, "frames": make_frames(4, [3, 3, 4])},
            },
        }
        res_ok = evaluate_phase_silhouette_sync(atlas, meta_ok)
        self.assertTrue(res_ok["passed"], f"Expected distinct silhouettes to pass G-4: {res_ok}")

        # Anti-Goodhart: walking-in-air (fall copies run, fall.loop=True) + identical combos + hitbox desync
        atlas_bad = atlas.copy()
        atlas_bad[2 * ch : 3 * ch, :] = atlas_bad[0:ch, :]  # fall == run
        atlas_bad[4 * ch : 5 * ch, :] = atlas_bad[3 * ch : 4 * ch, :]  # combo2 == combo1
        meta_bad = {
            "foot_baseline_px": 60,
            "animations": {
                "run": {"loop": True, "frames": make_frames(0, [3, 2, 3])},
                "jump": {"loop": False, "frames": make_frames(1, [2, 3, 3])},
                "fall": {"loop": True, "frames": make_frames(2, [3, 3, 3])},
                "combo1": {"loop": False, "contact_frame": 2, "startup_ticks": 2, "frames": make_frames(3, [2, 3, 4])},
                "combo2": {"loop": False, "contact_frame": 2, "startup_ticks": 5, "frames": make_frames(4, [2, 3, 4])},
            },
        }
        res_bad = evaluate_phase_silhouette_sync(atlas_bad, meta_bad)
        self.assertFalse(res_bad["passed"])
        joined = " ".join(res_bad["violations"])
        self.assertIn("PHASE_FALL_NOT_DISTINCT_FROM_RUN", joined)
        self.assertIn("PHASE_FALL_CLIP_MUST_NOT_LOOP", joined)
        self.assertIn("PHASE_COMBO_COLLAPSE", joined)
        self.assertIn("PHASE_CONTACT_HITBOX_DESYNC", joined)

    # ---- G-5: RUNTIME-RASTER-INTEGRITY-01 ----
    def test_g5_clean_grid_passes_and_rotated_or_stretched_blocked(self) -> None:
        clean_img = _make_texel_id_grid(scale_x=4, scale_y=4)
        res_ok = evaluate_runtime_raster_integrity(
            clean_img,
            telemetry={"rotationZ": 0.0, "scaleX": 1.0, "scaleY": 1.0},
        )
        self.assertTrue(res_ok["passed"], f"Expected crisp pixel grid to pass G-5: {res_ok}")

        rot_img = _make_texel_id_grid(scale_x=5, scale_y=5, rotate_deg=24.0)
        res_rot = evaluate_runtime_raster_integrity(
            rot_img,
            telemetry={"rotationZ": 0.42, "scaleX": 1.24, "scaleY": 0.80},
        )
        self.assertFalse(res_rot["passed"])
        joined = " ".join(res_rot["violations"])
        self.assertIn("RASTER_NON_AXIS_ALIGNED_TEXELS", joined)
        self.assertIn("RASTER_TELEMETRY_ROTATION_Z_NONZERO", joined)
        self.assertIn("RASTER_TELEMETRY_SCALE_X_DISTORTION", joined)

        stretch_img = _make_texel_id_grid(scale_x=4, scale_y=4, non_uniform_stretch=True)
        res_stretch = evaluate_runtime_raster_integrity(stretch_img)
        self.assertFalse(res_stretch["passed"])
        self.assertTrue(any("RASTER_NON_UNIFORM_TEXEL" in v for v in res_stretch["violations"]), res_stretch)

    # ---- Strict Wardrobe XOR + Biomechanics COM Upper Bound ----
    def test_strict_wardrobe_blocks_palette_swap_and_passes_true_geometry_slots(self) -> None:
        a_alb, a_emi, a_orm = _make_clean_humanoid_cell(torso_rgb=(72, 84, 96))
        b_alb_swap, b_emi, b_orm = _make_clean_humanoid_cell(torso_rgb=(150, 74, 52))  # same silhouette!
        b_alb_geo, _, _ = _make_clean_humanoid_cell(torso_rgb=(150, 74, 52), wide_shoulders=True)
        c_alb_geo, c_emi, c_orm = _make_clean_humanoid_cell(torso_rgb=(98, 90, 118), coat_tail=True)

        meta_v2 = {"wardrobe_mode": "geometry_slots_v2", "outline_mode": "inward_selout", "cell_w": 96, "cell_h": 128}
        res_swap = evaluate_actor_wardrobe_variants(
            [
                {"id": "vest", "albedo": a_alb, "emission": a_emi, "orm": a_orm, "atlas_meta": meta_v2},
                {"id": "swap", "albedo": b_alb_swap, "emission": b_emi, "orm": b_orm, "atlas_meta": meta_v2},
                {"id": "coat", "albedo": c_alb_geo, "emission": c_emi, "orm": c_orm, "atlas_meta": meta_v2},
            ]
        )
        self.assertFalse(res_swap["passed"])
        self.assertTrue(any("WARDROBE_STRICT_SILHOUETTE_COLLAPSE" in v for v in res_swap["violations"]), res_swap)

        res_geo = evaluate_actor_wardrobe_variants(
            [
                {"id": "vest", "albedo": a_alb, "emission": a_emi, "orm": a_orm, "atlas_meta": meta_v2},
                {"id": "jacket", "albedo": b_alb_geo, "emission": b_emi, "orm": b_orm, "atlas_meta": meta_v2},
                {"id": "coat", "albedo": c_alb_geo, "emission": c_emi, "orm": c_orm, "atlas_meta": meta_v2},
            ]
        )
        self.assertTrue(res_geo["passed"], f"Expected true geometry-slot wardrobe to pass strict check: {res_geo}")

    def test_biomechanics_blocks_excessive_com_bob(self) -> None:
        from test_ludus_v75_anim_biomechanics import _make_synthetic_rig
        rig = _make_synthetic_rig()
        rig["animations"][0]["frames"][2]["pose"]["root.loc_z"] = -0.22
        rig["animations"][0]["frames"][5]["pose"]["root.loc_z"] = 0.14  # range = 0.36m > 0.22m
        res = bio_gate.audit_character_biomechanics(rig)
        self.assertFalse(res["passed"])
        self.assertTrue(any("BIOMECH_EXCESSIVE_LOCOMOTION_COM" in v for v in res["violations"]), res)


if __name__ == "__main__":
    unittest.main()
