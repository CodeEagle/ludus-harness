#!/usr/bin/env python3
"""
LUDUS-HARNESS v7.2 — Regression & Anti-Goodhart Suite for Motion Quality (`ANIM-MOTION-V72-01`),
Micro-Detail Coherence (`DETAIL-DENSITY-V72-01`), Two-Sided Multi-Frame Readability P10,
Evidence Integrity (`UNVERIFIED`), Zero-Genre-Whitelist Parity, Three.js Signal Fixes, and
Declarative Foundry Anti-Hardcoding Audit.

Strictly obeys AGENTS.md Iron Law #3.3: every new gate ships with positive, negative, AND
explicit cheapest-possible Goodhart cheat counterexamples proved to be deterministically blocked.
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

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

VERIFIERS_DIR = Path(__file__).resolve().parent
DESIGN_V2_DIR = VERIFIERS_DIR.parent
FOUNDRY_DIR = DESIGN_V2_DIR / "foundry"

for p in (str(VERIFIERS_DIR), str(FOUNDRY_DIR)):
    if p not in sys.path:
        sys.path.insert(0, p)

from ai_and_arch_gate import audit_ai_and_arch_static
from anim_motion_gate import audit_actor_atlas_motion
from art_direction_v5_gate import detect_visual_medium_track
from craft_and_alignment_gate import audit_craft_and_alignment
from detail_density_gate import audit_actor_detail_density, audit_scene_bandpass_detail
from ludus_v6_triangulation_audit import render_markdown_report, run_v6_triangulation_audit
from north_star_visual_loop_diff import compare_north_star_visual_loop
from readability_25d_gate import (
    DEFAULT_LAYER_MASK_PALETTE,
    audit_readability_25d,
    audit_readability_25d_batch,
)
from vfx_and_style_gate import audit_post_hit_feel_v53, audit_vfx_and_style_craft


def _hex_to_rgb(h: str) -> tuple[int, int, int]:
    s = h.lstrip("#")
    return (int(s[0:2], 16), int(s[2:4], 16), int(s[4:6], 16))


def _build_synthetic_atlas(
    root: Path,
    name: str,
    clips_cfg: dict[str, dict],
    *,
    cell_w: int = 80,
    cell_h: int = 96,
) -> tuple[Path, Path]:
    """
    Build a deterministic RGBA spritesheet + `ludus.actor_atlas.v2` manifest from clip specs.
    Each clip entry supports: `frames`, `durations`, `loop`, `role`, `shift_amp`, `duplicate`.
    """
    cols = max(int(c["frames"]) for c in clips_cfg.values())
    rows = len(clips_cfg)
    sheet = Image.new("RGBA", (cols * cell_w, rows * cell_h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(sheet)

    animations = {}
    for row, (cname, cfg) in enumerate(clips_cfg.items()):
        n = int(cfg["frames"])
        durs = list(cfg["durations"])
        loop = bool(cfg.get("loop", False))
        amp = float(cfg.get("shift_amp", 4.0))
        dup = bool(cfg.get("duplicate", False))
        frames_meta = []
        for i in range(n):
            ox, oy = i * cell_w, row * cell_h
            th = (i / max(1, n)) * math.tau
            dx = 0 if dup else int(round(amp * math.sin(th)))
            dy = 0 if dup else int(round(amp * 0.6 * math.cos(th)))
            limb_dx = 0 if dup else int(round(amp * 1.4 * math.sin(th - 0.8)))

            # Layered actor body with distinct value tiers & crisp 1px interior crease lines
            draw.rectangle((ox + 22 + dx, oy + 16 + dy, ox + 52 + dx, oy + 82 + dy), fill=(44, 68, 98, 255))
            draw.rectangle((ox + 26 + dx, oy + 20 + dy, ox + 48 + dx, oy + 32 + dy), fill=(214, 72, 68, 255))
            draw.rectangle((ox + 24 + dx, oy + 46 + dy, ox + 50 + dx, oy + 54 + dy), fill=(196, 162, 108, 255))
            draw.rectangle((ox + 26 + dx, oy + 62 + dy, ox + 48 + dx, oy + 78 + dy), fill=(26, 38, 56, 255))
            # Moving arm/tail extending outside torso silhouette
            draw.rectangle(
                (ox + 50 + dx + limb_dx, oy + 26 + dy, ox + 66 + dx + limb_dx, oy + 44 + dy),
                fill=(104, 212, 232, 255),
            )
            # Coherent interior structural crease lines
            draw.line((ox + 37 + dx, oy + 18 + dy, ox + 37 + dx, oy + 80 + dy), fill=(16, 24, 36, 255), width=1)
            draw.line((ox + 23 + dx, oy + 45 + dy, ox + 51 + dx, oy + 45 + dy), fill=(16, 24, 36, 255), width=1)

            frames_meta.append({
                "index": i,
                "rect": [ox, oy, cell_w, cell_h],
                "duration_frames": int(durs[i]),
                "phase": f"{cname}_{i}",
                "hold": bool(cfg.get("hold_index") == i),
            })

        anim_obj = {
            "row": row,
            "fps": int(cfg.get("fps", 8 if loop and cfg.get("role") == "ambient" else 12)),
            "loop": loop,
            "frame_count": n,
            "frames": frames_meta,
        }
        if cfg.get("role"):
            anim_obj["role"] = cfg["role"]
        animations[cname] = anim_obj

    alb_p = root / f"{name}_albedo.png"
    atl_p = root / f"{name}_atlas.json"
    sheet.save(alb_p)
    atl_p.write_text(
        json.dumps({
            "schema": "ludus.actor_atlas.v2",
            "name": name,
            "normal_convention": "opengl",
            "texel_density_tpm": 54,
            "cell_w": cell_w,
            "cell_h": cell_h,
            "cols": cols,
            "rows": rows,
            "files": {"albedo": alb_p.name},
            "animations": animations,
        }, indent=2),
        encoding="utf-8",
    )
    return atl_p, alb_p


def _make_layered_scene(
    live_p: Path,
    mask_p: Path,
    *,
    hero_rgb: tuple[int, int, int] = (224, 238, 246),
    play_amp: int = 34,
    bg_amp: int = 15,
    blur_bg_sigma: float = 0.0,
) -> None:
    W, H = 480, 270
    live = np.zeros((H, W, 3), dtype=np.uint8)
    mask = np.zeros((H, W, 3), dtype=np.uint8)

    c_hero = _hex_to_rgb(DEFAULT_LAYER_MASK_PALETTE["hero"])
    c_play = _hex_to_rgb(DEFAULT_LAYER_MASK_PALETTE["playable"])
    c_bg = _hex_to_rgb(DEFAULT_LAYER_MASK_PALETTE["background"])

    mask[:, :] = c_bg
    yy, xx = np.mgrid[0:H, 0:W]
    bg_pat = (((xx // 7 + yy // 7) % 2) * 2 - 1) * bg_amp
    for ch, base in enumerate((26, 36, 52)):
        live[:, :, ch] = np.clip(base + bg_pat, 0, 255).astype(np.uint8)

    if blur_bg_sigma > 0.0:
        blurred = Image.fromarray(live, mode="RGB").filter(ImageFilter.GaussianBlur(radius=blur_bg_sigma))
        live = np.asarray(blurred, dtype=np.uint8).copy()

    # Playable lane
    y_play0, y_play1 = 100, 250
    mask[y_play0:y_play1, :] = c_play
    st = (((xx // 5) % 2) * 2 - 1) * play_amp + (((yy // 9) % 2) * 2 - 1) * (play_amp // 2)
    for ch, base in enumerate((40, 54, 68)):
        live[y_play0:y_play1, :, ch] = np.clip(base + st[y_play0:y_play1, :], 0, 255).astype(np.uint8)

    # Hero silhouette
    mask[145:235, 160:205] = c_hero
    live[145:235, 160:205] = hero_rgb

    Image.fromarray(live, mode="RGB").save(live_p)
    Image.fromarray(mask, mode="RGB").save(mask_p)


class TestLudusV72MotionDetailAndGoodhart(unittest.TestCase):
    # ------------------------------------------------------------------
    # 1. ANIM-MOTION-V72-01 (Positive + Negative + Goodhart Duplicate Block)
    # ------------------------------------------------------------------
    def test_anim_motion_gate_positive_negative_and_goodhart_duplicates(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            tdp = Path(td)

            # Positive: lively ambient idle + active run + Williams-spaced action + faithful trace
            atl_ok, alb_ok = _build_synthetic_atlas(tdp, "fluid_actor", {
                "rest_loop": {"frames": 6, "durations": [6, 5, 4, 5, 6, 5], "loop": True, "role": "ambient", "shift_amp": 3.5},
                "sprint_loop": {"frames": 8, "durations": [3, 2, 3, 2, 3, 2, 3, 2], "loop": True, "role": "active", "shift_amp": 5.0},
                "strike_act": {"frames": 5, "durations": [2, 2, 6, 3, 3], "loop": False, "role": "action", "shift_amp": 6.0, "hold_index": 2},
            })
            # Build faithful runtime playback trace honoring strike_act durations [2,2,6,3,3]
            good_trace = []
            tick = 0
            for fidx, dur in enumerate([2, 2, 6, 3, 3]):
                for _ in range(dur):
                    good_trace.append({"tick": tick, "clip": "strike_act", "frameIndex": fidx, "vx": 2.4, "vy": 0.0})
                    tick += 1
            res_ok = audit_actor_atlas_motion(atl_ok, alb_ok, runtime_trace=good_trace, enforce_strict=True)
            self.assertTrue(res_ok["anim_motion_ok"], f"Fluid actor must PASS: {res_ok}")
            self.assertEqual(res_ok["runtime_trace"]["playback_fidelity"], 1.0)
            self.assertLessEqual(res_ok["runtime_trace"]["max_moving_freeze_ticks"], 12)

            # Negative 1: sub-pixel 0.5-texel frozen idle -> BLOCK
            atl_frozen, alb_frozen = _build_synthetic_atlas(tdp, "subpixel_idle", {
                "idle": {"frames": 6, "durations": [6, 6, 6, 6, 6, 6], "loop": True, "role": "ambient", "shift_amp": 0.4},
            })
            res_frozen = audit_actor_atlas_motion(atl_frozen, alb_frozen)
            self.assertFalse(res_frozen["anim_motion_ok"])
            self.assertTrue(any("ANIM_SUBPIXEL_FROZEN_IDLE" in i or "ANIM_STATIC_DUPLICATE_FRAMES" in i for i in res_frozen["issues"]))

            # Negative 2: mechanical uniform timing on non-loop clip [4, 4, 4, 4] -> BLOCK
            atl_mech, alb_mech = _build_synthetic_atlas(tdp, "mech_timing", {
                "slash": {"frames": 4, "durations": [4, 4, 4, 4], "loop": False, "shift_amp": 5.0},
            })
            res_mech = audit_actor_atlas_motion(atl_mech, alb_mech)
            self.assertFalse(res_mech["anim_motion_ok"])
            self.assertTrue(any("ANIM_MECHANICAL_UNIFORM_TIMING" in i for i in res_mech["issues"]))

            # Negative 3: 20-tick moving-freeze statue trace ("21-frame falling statue"!) -> BLOCK
            statue_trace = [
                {"tick": t, "clip": "sprint_loop", "frameIndex": 0, "vx": 0.0, "vy": -4.2}
                for t in range(20)
            ]
            res_statue = audit_actor_atlas_motion(atl_ok, alb_ok, runtime_trace=statue_trace)
            self.assertFalse(res_statue["anim_motion_ok"])
            joined = " ".join(res_statue["issues"])
            self.assertIn("ANIM_MOVING_FREEZE_STATUE", joined)
            self.assertIn("ANIM_RUNTIME_DURATION_MISMATCH", joined)

            # GOODHART COUNTEREXAMPLE: 24-frame atlas repeating the EXACT SAME PNG -> HARD BLOCK!
            atl_cheat, alb_cheat = _build_synthetic_atlas(tdp, "goodhart_24f_dup", {
                "idle": {"frames": 12, "durations": [4] * 12, "loop": True, "role": "ambient", "duplicate": True},
                "run": {"frames": 12, "durations": [4] * 12, "loop": True, "role": "active", "duplicate": True},
            })
            res_cheat = audit_actor_atlas_motion(atl_cheat, alb_cheat)
            self.assertFalse(res_cheat["anim_motion_ok"], "24-frame duplicate-PNG Goodhart cheat MUST fail!")
            self.assertTrue(any("ANIM_STATIC_DUPLICATE_FRAMES" in i for i in res_cheat["issues"]))

    # ------------------------------------------------------------------
    # 2. DETAIL-DENSITY-V72-01 + Goodhart Random Noise Cheat + Blurred BG
    # ------------------------------------------------------------------
    def test_detail_density_and_goodhart_noise_and_blurred_bg(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            tdp = Path(td)

            # Positive: multi-tier actor with coherent interior structural lines -> PASS
            good_im = Image.new("RGBA", (96, 128), (0, 0, 0, 0))
            gd = ImageDraw.Draw(good_im)
            # Layered costume panels with distinct colors & coherent 1px interior crease lines
            gd.rectangle((24, 14, 72, 114), fill=(46, 68, 96, 255))
            gd.rectangle((28, 18, 68, 34), fill=(210, 168, 138, 255))
            gd.rectangle((26, 36, 70, 50), fill=(198, 56, 62, 255))
            gd.rectangle((28, 52, 68, 70), fill=(88, 118, 152, 255))
            gd.rectangle((26, 72, 70, 82), fill=(208, 168, 98, 255))
            gd.rectangle((28, 84, 68, 108), fill=(32, 46, 66, 255))
            gd.rectangle((32, 92, 64, 104), fill=(116, 144, 174, 255))
            gd.rectangle((54, 46, 68, 88), fill=(134, 162, 192, 255))
            gd.rectangle((32, 22, 64, 28), fill=(104, 236, 248, 255))
            gd.rectangle((30, 56, 46, 66), fill=(62, 86, 114, 255))
            # Coherent vertical & horizontal interior structural crease lines
            for y_line in (35, 51, 71, 83, 91):
                gd.line((26, y_line, 70, y_line), fill=(15, 22, 34, 255), width=1)
            for x_line in (42, 53):
                gd.line((x_line, 36, x_line, 110), fill=(15, 22, 34, 255), width=1)
            p_good = tdp / "actor_good.png"
            good_im.save(p_good)
            r_good = audit_actor_detail_density(p_good)
            self.assertTrue(r_good["actor_detail_ok"], f"Detailed actor must PASS: {r_good}")
            self.assertGreaterEqual(r_good["interior_colors_5bit"], 10)
            self.assertGreaterEqual(r_good["oklab_l_tiers"], 3)
            self.assertGreaterEqual(r_good["rho"], 0.25)

            # Negative 1: pure solid-color rectangle hero -> BLOCK
            solid_im = Image.new("RGBA", (96, 128), (0, 0, 0, 0))
            ImageDraw.Draw(solid_im).rectangle((24, 14, 72, 114), fill=(120, 145, 175, 255))
            p_solid = tdp / "actor_solid.png"
            solid_im.save(p_solid)
            r_solid = audit_actor_detail_density(p_solid)
            self.assertFalse(r_solid["actor_detail_ok"], "Solid-color rectangle hero MUST fail!")
            self.assertIn("DETAIL_LOW_COLOR_RICHNESS", " ".join(r_solid["issues"]))
            self.assertIn("DETAIL_LOW_INTERIOR_STRUCTURE", " ".join(r_solid["issues"]))

            # GOODHART COUNTEREXAMPLE: solid rectangle + +/-20 random i.i.d. pixel noise -> BLOCK!
            rng = np.random.default_rng(2026)
            noisy = np.zeros((128, 96, 4), dtype=np.uint8)
            base_rect = np.full((100, 48, 3), [120, 145, 175], dtype=np.int16)
            noise = rng.integers(-20, 21, size=(100, 48, 3), dtype=np.int16)
            noisy[14:114, 24:72, :3] = np.clip(base_rect + noise, 0, 255).astype(np.uint8)
            noisy[14:114, 24:72, 3] = 255
            p_noisy = tdp / "actor_goodhart_noise.png"
            Image.fromarray(noisy, mode="RGBA").save(p_noisy)
            r_noisy = audit_actor_detail_density(p_noisy)
            self.assertFalse(
                r_noisy["actor_detail_ok"],
                f"+/-20 random noise Goodhart cheat MUST fail coherence check: {r_noisy}",
            )
            self.assertLess(r_noisy["rho"], 0.25, f"Random noise must yield low coherent rho: {r_noisy}")

            # Negative 2: Gaussian-blurred flat background -> BLOCK in BOTH detail_density & readability_25d!
            live_blur = tdp / "live_blur.png"
            mask_blur = tdp / "mask_blur.png"
            _make_layered_scene(live_blur, mask_blur, bg_amp=2, blur_bg_sigma=8.0)

            r_scene_blur = audit_scene_bandpass_detail(live_blur, mask_blur)
            self.assertFalse(r_scene_blur["scene_detail_ok"], f"Blurred flat BG MUST fail DoG gate: {r_scene_blur}")
            self.assertIn("DETAIL_BLURRED_FLAT_BACKGROUND", " ".join(r_scene_blur["issues"]))

            r_read_blur = audit_readability_25d(live_blur, mask_blur, enforce_strict=False)
            self.assertFalse(r_read_blur["readability_25d_ok"], f"Flat BG MUST fail two-sided R-NOTAN: {r_read_blur}")
            self.assertIn("R_NOTAN_BG_TOO_FLAT_OR_BLURRED", " ".join(r_read_blur["issues"]))

            # Multi-frame P10 worst-case check: 1 bright frame + 3 dark unreadable frames MUST FAIL!
            live_bright = tdp / "bright.png"
            mask_bright = tdp / "bright_m.png"
            _make_layered_scene(live_bright, mask_bright, hero_rgb=(232, 244, 250), play_amp=32, bg_amp=15)
            live_dark = tdp / "dark.png"
            mask_dark = tdp / "dark_m.png"
            _make_layered_scene(live_dark, mask_dark, hero_rgb=(18, 24, 32), play_amp=32, bg_amp=15)

            batch = audit_readability_25d_batch([
                {"state": "vfx_peak", "live": str(live_bright), "mask": str(mask_bright)},
                {"state": "idle", "live": str(live_dark), "mask": str(mask_dark)},
                {"state": "combat", "live": str(live_dark), "mask": str(mask_dark)},
                {"state": "boss", "live": str(live_dark), "mask": str(mask_dark)},
            ])
            self.assertFalse(batch["readability_25d_ok"], "Cherry-picked 1 bright + 3 dark frames MUST fail P10 batch!")
            self.assertLess(batch["p10_summary"]["p10_hero_mean_L"], 0.24)

    # ------------------------------------------------------------------
    # 3. Evidence Integrity (UNVERIFIED), Genre-Auto Parity & Three.js Fixes
    # ------------------------------------------------------------------
    def test_evidence_integrity_unverified_and_genre_parity_and_threejs_fixes(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            # 1. Empty project with empty src/ -> UNVERIFIED (NEVER PASS!)
            empty_proj = Path(td) / "empty_proj"
            (empty_proj / "src").mkdir(parents=True)
            rep_empty = run_v6_triangulation_audit(empty_proj, genre="auto", round_num=1, enforce_strict=False)
            self.assertFalse(rep_empty["overall_ok"], "Empty project MUST NOT pass!")
            self.assertIn(rep_empty["overall_status"], ("UNVERIFIED", "FAIL"))
            self.assertGreaterEqual(rep_empty["pillars_unverified"], 5)
            self.assertIn("UNVERIFIED", render_markdown_report(rep_empty))

            # 2. Modern Three.js project: verify `--genre auto` == `--genre platformer_action` AND zero Three.js false positives!
            tproj = Path(td) / "threejs_proj"
            (tproj / "src").mkdir(parents=True)
            (tproj / "ART_BIBLE.json").write_text(
                json.dumps({"style_profile": "cinematic_25d_pixel_noir"}),
                encoding="utf-8",
            )
            (tproj / "src" / "main.ts").write_text(
                """
                import * as THREE from 'three';
                const FIXED_DT = 1 / 60;
                let accum = 0;
                let hitstopFrames = 0;
                const camShake = { x: 0, y: 0 };
                const camera = { position: { x: 0, y: 0, z: 10 } };
                const sparks: any[] = [];
                function emitSlashSparks() { sparks.push(1); }
                function emitParryBurst() { sparks.push(2); }
                const shockwave = new THREE.ShaderMaterial({ blending: THREE.AdditiveBlending });
                const hdrColor = new THREE.Color(3.8, 0.22, 0.44);
                const mat2 = { blending: THREE.AdditiveBlending };
                const enemies = [{ state: 'idle', windup: 0.3, recoil: 0, ghostHp: 100 }];
                let comboCount = 0;
                function spawnFloater(dmg: number) { return dmg; }
                function loop(now: number, lastTs: number) {
                  const dt = Math.min((now - lastTs) / 1000, 0.05);
                  accum += dt;
                  if (hitstopFrames > 0) {
                    hitstopFrames--;
                    updateParticles(dt);
                    return;
                  }
                  camera.position.x = camShake.x;
                  requestAnimationFrame((t) => loop(t, now));
                }
                """,
                encoding="utf-8",
            )

            # Verify dynamic track loading (without deleted _FALLBACK_ARCHETYPE_TO_TRACK)
            self.assertEqual(detect_visual_medium_track(tproj), "cinematic_25d_pixel_pbr")

            # Verify fixed regexes on Three.js code
            src_list = [tproj / "src" / "main.ts"]
            arch_res = audit_ai_and_arch_static(src_list, genre="auto", enforce_strict=True)
            self.assertTrue(arch_res["has_fixed_step"], "Must detect `accum += dt`!")
            self.assertTrue(arch_res["has_dt_clamp"], "Must detect `Math.min((now - lastTs) / 1000, 0.05)`!")
            self.assertTrue(arch_res["arch_ai_ok"], arch_res)

            vfx_auto = audit_vfx_and_style_craft(src_list, project_root=tproj, genre="auto")
            vfx_plat = audit_vfx_and_style_craft(src_list, project_root=tproj, genre="platformer_action")
            self.assertTrue(vfx_auto["vfx_style_ok"], f"Three.js AdditiveBlending + HDR must pass: {vfx_auto}")
            self.assertEqual(vfx_auto["issues"], vfx_plat["issues"])

            craft_auto = audit_craft_and_alignment(src_list, project_root=tproj, genre="auto")
            craft_plat = audit_craft_and_alignment(src_list, project_root=tproj, genre="platformer_action")
            self.assertTrue(craft_auto["craft_ok"], f"Three.js sparks + camShake must pass: {craft_auto}")
            self.assertEqual(craft_auto["camera_shake_mode"], "threejs_camera_position")
            self.assertEqual(craft_auto["issues"], craft_plat["issues"])

            # Verify lowercase `hitstopFrames` freeze bug is caught!
            bad_hs = Path(td) / "bad_hitstop.ts"
            bad_hs.write_text(
                "function step(enemy: any){ if (hitstopFrames > 0) { hitstopFrames--; return; } enemy.hp -= 1; }",
                encoding="utf-8",
            )
            hs_res = audit_post_hit_feel_v53([bad_hs], genre="auto", enforce_strict=True)
            self.assertTrue(hs_res["hitstop_freezes_vfx"], "Must catch lowercase `hitstopFrames > 0` early return!")

            # Full triangulation audit: `--genre auto` vs `--genre platformer_action` identical verdict & pillar statuses!
            rep_auto = run_v6_triangulation_audit(tproj, genre="auto", round_num=1, enforce_strict=False)
            rep_plat = run_v6_triangulation_audit(tproj, genre="platformer_action", round_num=1, enforce_strict=False)
            self.assertEqual(rep_auto["overall_status"], rep_plat["overall_status"])
            self.assertEqual(
                [(p["pillar"], p["status"], p["issues"]) for p in rep_auto["pillars"]],
                [(p["pillar"], p["status"], p["issues"]) for p in rep_plat["pillars"]],
            )

    # ------------------------------------------------------------------
    # 4. Foundry Anti-Special-Case Static Audit & Universal Spring Solver
    # ------------------------------------------------------------------
    def test_foundry_zero_game_hardcoding_and_universal_secondary_solver(self) -> None:
        foundry_src = (FOUNDRY_DIR / "blender_pixel_sprite_renderer.py").read_text(encoding="utf-8")
        forbidden_tokens = (
            "hero",
            "enforcer",
            "marksman",
            "warden",
            "synth",
            "sector",
            "riot_shield",
            "baton",
            "scarf",
        )
        for tok in forbidden_tokens:
            self.assertIsNone(
                re.search(rf"\b{re.escape(tok)}\b", foundry_src, re.IGNORECASE),
                f"Universal foundry MUST NOT hardcode game-specific identifier '{tok}'!",
            )

        # Verify universal second-order lag solver runs cleanly on a completely novel 3-legged alien spec
        import blender_pixel_sprite_renderer as renderer

        alien_pivots = [
            {"id": "carapace", "parent": None, "loc": [0, 0, 1.0]},
            {
                "id": "antenna_tip",
                "parent": "carapace",
                "loc": [0, 0, 0.4],
                "secondary": {
                    "driver": "carapace.rot_y",
                    "pos_gain": 0.6,
                    "vel_gain": -0.4,
                    "bias_deg": -10.0,
                    "freq": 2.4,
                    "damping": 0.4,
                    "response": 0.3,
                    "lag_frames": 2,
                    "wind_amp_deg": 8.0,
                    "axis": "y",
                },
            },
        ]
        alien_frames = [
            {"phase": f"stride_{i}", "duration_frames": 4, "pose": {"carapace.rot_y": 18.0 * math.sin(i * math.tau / 8)}}
            for i in range(8)
        ]
        solved = renderer._solve_secondary_motion_for_clip(alien_pivots, alien_frames, loop_flag=True)
        self.assertEqual(len(solved), 8)
        angles = [s["antenna_tip"]["y"] for s in solved]
        self.assertGreater(max(angles) - min(angles), 5.0, "Secondary solver must generate lively lagged motion")

    # ------------------------------------------------------------------
    # 5. Universal North-Star Visual Loop Comparator (Self >= 95, Goodhart < 45)
    # ------------------------------------------------------------------
    def test_north_star_visual_loop_diff_positive_and_goodhart_degenerate(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            tdp = Path(td)
            # Rich multi-quadrant synthetic scene with warm/cool accents & mid-frequency structure
            W, H = 320, 180
            yy, xx = np.mgrid[0:H, 0:W]
            img = np.zeros((H, W, 3), dtype=np.uint8)
            # Top-left: moody emerald foliage texture
            tl_pat = (((xx // 4 + yy // 3) % 2) * 28)
            img[:90, :160, 0] = np.clip(28 + tl_pat[:90, :160], 0, 255)
            img[:90, :160, 1] = np.clip(62 + tl_pat[:90, :160], 0, 255)
            img[:90, :160, 2] = np.clip(58 + tl_pat[:90, :160], 0, 255)
            # Top-right: warm amber lights & windows
            tr_pat = (((xx // 5) % 2) * ((yy // 5) % 2) * 90)
            img[:90, 160:, 0] = np.clip(110 + tr_pat[:90, 160:], 0, 255)
            img[:90, 160:, 1] = np.clip(82 + tr_pat[:90, 160:] // 2, 0, 255)
            img[:90, 160:, 2] = np.clip(48 + tr_pat[:90, 160:] // 4, 0, 255)
            # Bottom-left: deep teal water ripples
            bl_pat = ((np.sin(yy * 0.45) * 18 + np.cos(xx * 0.25) * 12)).astype(np.int16)
            img[90:, :160, 0] = np.clip(26 + bl_pat[90:, :160], 0, 255)
            img[90:, :160, 1] = np.clip(54 + bl_pat[90:, :160], 0, 255)
            img[90:, :160, 2] = np.clip(64 + bl_pat[90:, :160], 0, 255)
            # Bottom-right: molten gold reflections
            br_pat = ((np.sin(yy * 0.5 + xx * 0.1) * 35)).astype(np.int16)
            img[90:, 160:, 0] = np.clip(165 + br_pat[90:, 160:], 0, 255)
            img[90:, 160:, 1] = np.clip(105 + br_pat[90:, 160:] // 2, 0, 255)
            img[90:, 160:, 2] = np.clip(32 + br_pat[90:, 160:] // 3, 0, 255)

            ref_p = tdp / "ref.png"
            Image.fromarray(img, mode="RGB").save(ref_p)

            # Positive 1: exact self-comparison >= 95
            sheet_p = tdp / "compare_self.png"
            r_self = compare_north_star_visual_loop(ref_p, ref_p, out_sheet=sheet_p, eval_width=320, sheet_width=480)
            self.assertGreaterEqual(r_self["visual_parity_score"], 95.0, f"Self-compare must score >= 95: {r_self}")
            self.assertTrue(sheet_p.exists())

            # Positive 2: letterboxed copy of ref still strips bars cleanly & scores >= 95
            lb = np.zeros((224, W, 3), dtype=np.uint8)
            lb[22:202, :, :] = img
            lb_p = tdp / "live_letterboxed.png"
            Image.fromarray(lb, mode="RGB").save(lb_p)
            r_lb = compare_north_star_visual_loop(ref_p, lb_p, eval_width=320)
            self.assertTrue(r_lb["live_active_viewport"]["letterbox_detected"])
            self.assertGreaterEqual(r_lb["visual_parity_score"], 95.0, f"Letterbox-stripped self must score >= 95: {r_lb}")

            # Negative / Goodhart 1: pure black screen -> MUST score < 45
            black_p = tdp / "black.png"
            Image.fromarray(np.zeros((H, W, 3), dtype=np.uint8), mode="RGB").save(black_p)
            r_black = compare_north_star_visual_loop(ref_p, black_p, eval_width=320)
            self.assertLess(r_black["visual_parity_score"], 45.0, f"Pure black MUST score < 45: {r_black}")

            # Negative / Goodhart 2: flat single-color screen -> MUST score < 45
            solid_p = tdp / "solid.png"
            solid_arr = np.full((H, W, 3), (88, 92, 86), dtype=np.uint8)
            Image.fromarray(solid_arr, mode="RGB").save(solid_p)
            r_solid = compare_north_star_visual_loop(ref_p, solid_p, eval_width=320)
            self.assertLess(r_solid["visual_parity_score"], 45.0, f"Flat solid color MUST score < 45: {r_solid}")

            # Depth-band diagnostics: self-compare has clean bands & empty band_diagnostics
            self.assertEqual(set(r_self["bands"].keys()), {"top", "mid", "bottom"})
            self.assertEqual(r_self["band_diagnostics"], [])

            # Top-band DoG excess (> 1.75) -> background_over_busy
            busy_top = img.copy()
            y_top_end = int(round(H * 0.30))
            high_contrast_grid = (((xx[:y_top_end, :] // 3 + yy[:y_top_end, :] // 3) % 2) * 210).astype(np.uint8)
            busy_top[:y_top_end, :, :] = np.stack([high_contrast_grid] * 3, axis=-1)
            busy_p = tdp / "busy_top.png"
            Image.fromarray(busy_top, mode="RGB").save(busy_p)
            r_busy = compare_north_star_visual_loop(ref_p, busy_p, eval_width=320)
            self.assertGreater(r_busy["bands"]["top"]["dog_ratio"], 1.75)
            self.assertIn("background_over_busy", r_busy["band_diagnostics"])

            # Bottom-band under-exposure (delta_L < -0.10) -> foreground_under_lit
            dark_bot = img.copy()
            y_bot_start = int(round(H * 0.70))
            dark_bot[y_bot_start:, :, :] = (dark_bot[y_bot_start:, :, :].astype(np.float32) * 0.05).astype(np.uint8)
            dark_bot_p = tdp / "dark_bottom.png"
            Image.fromarray(dark_bot, mode="RGB").save(dark_bot_p)
            r_dark_bot = compare_north_star_visual_loop(ref_p, dark_bot_p, eval_width=320)
            self.assertLess(r_dark_bot["bands"]["bottom"]["delta_L"], -0.10)
            self.assertIn("foreground_under_lit", r_dark_bot["band_diagnostics"])

            # Resolution-fair DoG comparison: crisp 1280x720 live vs 320x180 downsampled ref
            # evaluated at eval_width=640 must stay near ~1.0 (not inflated to 1.5x-2.2x!).
            W_hi, H_hi = 1280, 720
            yy_hi, xx_hi = np.mgrid[0:H_hi, 0:W_hi].astype(np.float32)
            hi_pat = (
                120.0
                + 55.0 * np.sin(xx_hi * 0.14) * np.cos(yy_hi * 0.11)
                + 35.0 * np.sin(xx_hi * 0.37 + yy_hi * 0.29)
            )
            live_hi = np.clip(
                np.stack([hi_pat * 0.85, hi_pat * 0.95, hi_pat * 1.05], axis=-1),
                0,
                255,
            ).astype(np.uint8)
            live_hi_p = tdp / "live_hi_1280.png"
            ref_lo_p = tdp / "ref_lo_320.png"
            Image.fromarray(live_hi, mode="RGB").save(live_hi_p)
            Image.fromarray(live_hi, mode="RGB").resize((320, 180), Image.Resampling.LANCZOS).save(ref_lo_p)
            r_res_fair = compare_north_star_visual_loop(ref_lo_p, live_hi_p, eval_width=640)
            self.assertGreater(r_res_fair["metrics"]["mid_freq_dog_ratio"], 0.80)
            self.assertLess(r_res_fair["metrics"]["mid_freq_dog_ratio"], 1.25)

            # 3-Tone Composition Massing Correlation: matching central-chasm massing > 0.65
            # vs inverted/horizontal-band massing < 0.20 (triggering "massing_mismatch")
            mc_w, mc_h = 320, 180
            ym, xm = np.mgrid[0:mc_h, 0:mc_w].astype(np.float32)
            xn = xm / float(mc_w)
            yn = ym / float(mc_h)
            # Central vertical bright chasm flanked by dark left/right structures
            chasm_L = 0.18 + 0.68 * np.exp(-(((xn - 0.50) / 0.22) ** 2)) + 0.08 * (1.0 - yn)
            ref_chasm = np.clip(np.stack([chasm_L * 235, chasm_L * 220, chasm_L * 200], axis=-1), 0, 255).astype(np.uint8)
            live_chasm_match = np.clip(
                np.stack([chasm_L * 205 + 10, chasm_L * 235, chasm_L * 240], axis=-1),
                0,
                255,
            ).astype(np.uint8)
            # Horizontal-band massing (bright top/bottom vs dark middle band) / inverted flanks
            horiz_L = 0.20 + 0.65 * np.where(np.abs(yn - 0.50) > 0.22, 1.0, 0.0) - 0.12 * np.exp(-(((xn - 0.50) / 0.20) ** 2))
            live_horiz_bad = np.clip(np.stack([horiz_L * 220, horiz_L * 220, horiz_L * 220], axis=-1), 0, 255).astype(np.uint8)

            p_rc = tdp / "ref_chasm.png"
            p_lcm = tdp / "live_chasm_match.png"
            p_lhb = tdp / "live_horiz_bad.png"
            Image.fromarray(ref_chasm, mode="RGB").save(p_rc)
            Image.fromarray(live_chasm_match, mode="RGB").save(p_lcm)
            Image.fromarray(live_horiz_bad, mode="RGB").save(p_lhb)

            r_mass_ok = compare_north_star_visual_loop(p_rc, p_lcm, eval_width=320)
            self.assertGreater(r_mass_ok["metrics"]["composition_massing_corr"], 0.65)
            self.assertNotIn("massing_mismatch", r_mass_ok["diagnostics"])

            r_mass_bad = compare_north_star_visual_loop(p_rc, p_lhb, eval_width=320)
            self.assertLess(r_mass_bad["metrics"]["composition_massing_corr"], 0.20)
            self.assertIn("massing_mismatch", r_mass_bad["diagnostics"])


if __name__ == "__main__":
    unittest.main()
