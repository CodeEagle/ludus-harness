#!/usr/bin/env python3
"""
LUDUS-HARNESS v7.1 — Regression Suite for 2.5D Playable-Plane Readability Gate,
Visual Medium Track Resolution, Vite/TypeScript Source Scanning & `ludus.actor_atlas.v2` Recognition.

Strictly paired positive + negative fixtures covering:
  1. `READABILITY-25D-V71-01` positive fixture (crisp high-contrast hero, soft low-contrast distant
     background, disciplined bottom foreground curb, 2.35:1 black letterbox bars with nested HUD text) -> PASS.
  2. `READABILITY-25D-V71-01` negative fixtures:
     - Dead-black hero (`L < 0.15`) crushed into dark background -> deterministic BLOCK.
     - Excessive foreground occlusion intruding into upper-middle viewport & hero bbox -> deterministic BLOCK.
     - Competing high-contrast background (`R-NOTAN < 1.10`) -> flagged & blocked in strict mode.
  3. `art_direction_v5_gate.py`:
     - Accurately resolves `cinematic_25d_pixel_pbr` from `visual_medium_track`, `track`,
       `render_pipeline`, `style_archetype: "cinematic_25d_pixel_noir"`, and `style_profile: "cinematic_25d_pixel_noir"`.
     - Explicitly blocks unregistered tracks with `UNKNOWN_VISUAL_MEDIUM_TRACK` while keeping legacy
       projects without a declared track cleanly backward-compatible.
  4. `ludus_v6_triangulation_audit.py`:
     - Scans modern Vite/TS `src/**/*.{ts,tsx,js,mjs}` (excluding `node_modules`, `dist`, `.d.ts`) so
       Pillars 3/4/5 audit actual TypeScript code rather than passing vacuously on an empty shell HTML.
     - Recognizes multi-action `ludus.actor_atlas.v2` (`>= 12` frames) as a Living Character Rig with
       zero `NO_LIVING_OR_SKELETAL_CHARACTER_KIT` false positives (and rejects `< 12` frames).
     - Auto-wires `READABILITY-25D-V71-01` when `audit/*layer_mask*.png` + live screenshot coexist.
"""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

VERIFIERS_DIR = Path(__file__).resolve().parent
if str(VERIFIERS_DIR) not in sys.path:
    sys.path.insert(0, str(VERIFIERS_DIR))

from art_direction_v5_gate import audit_art_direction_v5, detect_visual_medium_track
from ludus_v6_triangulation_audit import _collect_sources, run_v6_triangulation_audit
from readability_25d_gate import DEFAULT_LAYER_MASK_PALETTE, audit_readability_25d


def _hex_to_rgb(h: str) -> tuple[int, int, int]:
    s = h.lstrip("#")
    return (int(s[0:2], 16), int(s[2:4], 16), int(s[4:6], 16))


def _make_synthetic_25d_scene(
    out_live: Path,
    out_mask: Path,
    *,
    hero_rgb: tuple[int, int, int] = (232, 240, 248),
    enemy_rgb: tuple[int, int, int] = (232, 92, 74),
    playable_base_rgb: tuple[int, int, int] = (34, 48, 62),
    playable_texture_amp: int = 34,
    bg_rgb: tuple[int, int, int] = (24, 34, 48),
    bg_noise_amp: int = 14,
    fg_upper_mid_pillar: bool = False,
    add_letterbox: bool = True,
) -> None:
    """Create a deterministic 640x360 synthetic 2.5D scene + exact 5-class layer mask."""
    W, H = 640, 360
    bar_h = 32 if add_letterbox else 0

    live = np.zeros((H, W, 3), dtype=np.uint8)
    mask = np.zeros((H, W, 3), dtype=np.uint8)

    c_hero = _hex_to_rgb(DEFAULT_LAYER_MASK_PALETTE["hero"])
    c_enemy = _hex_to_rgb(DEFAULT_LAYER_MASK_PALETTE["enemy"])
    c_play = _hex_to_rgb(DEFAULT_LAYER_MASK_PALETTE["playable"])
    c_fg = _hex_to_rgb(DEFAULT_LAYER_MASK_PALETTE["foreground"])
    c_bg = _hex_to_rgb(DEFAULT_LAYER_MASK_PALETTE["background"])

    # Fill whole mask with background initially
    mask[:, :] = c_bg

    # Soft low-contrast distant background (top region)
    y_bg_end = bar_h + 100
    yy, xx = np.mgrid[0:H, 0:W]
    bg_pat = (((xx // 8 + yy // 8) % 2) * 2 - 1) * bg_noise_amp
    for ch in range(3):
        live[:, :, ch] = np.clip(bg_rgb[ch] + bg_pat, 0, 255).astype(np.uint8)

    # Playable street & mid-ground architecture with crisp local texture contrast
    y_play_start = y_bg_end
    y_play_end = H - bar_h - 32
    mask[y_play_start:y_play_end, :] = c_play
    # High-contrast brickwork / neon curb stripes in playable band
    stripe = (((xx // 6) % 2) * 2 - 1) * playable_texture_amp + (((yy // 10) % 2) * 2 - 1) * (playable_texture_amp // 2)
    for ch in range(3):
        band = np.clip(playable_base_rgb[ch] + stripe[y_play_start:y_play_end, :], 0, 255).astype(np.uint8)
        live[y_play_start:y_play_end, :, ch] = band

    # Disciplined foreground bottom curb strip (below active upper-middle 80%)
    y_fg_start = y_play_end
    y_fg_end = H - bar_h
    mask[y_fg_start:y_fg_end, :] = c_fg
    live[y_fg_start:y_fg_end, :] = (16, 20, 28)

    # Hero silhouette (standing clearly on playable plane)
    hx0, hy0, hx1, hy1 = 190, y_play_start + 54, 246, y_play_end - 8
    mask[hy0:hy1, hx0:hx1] = c_hero
    live[hy0:hy1, hx0:hx1] = hero_rgb

    # Enemy silhouette on right side
    ex0, ey0, ex1, ey1 = 420, y_play_start + 58, 474, y_play_end - 8
    mask[ey0:ey1, ex0:ex1] = c_enemy
    live[ey0:ey1, ex0:ex1] = enemy_rgb

    # Optional negative defect: massive foreground pillar blocking upper-mid viewport & hero
    if fg_upper_mid_pillar:
        mask[bar_h:y_fg_end, 140:340] = c_fg
        live[bar_h:y_fg_end, 140:340] = (12, 14, 18)
        # Leave a sliver of hero visible next to the pillar so hero_count > 0 & bbox heavily overlapped
        mask[hy0:hy1, 128:144] = c_hero
        mask[hy0:hy1, 340:356] = c_hero
        live[hy0:hy1, 128:144] = hero_rgb
        live[hy0:hy1, 340:356] = hero_rgb

    # Optional 2.35:1 dark cinema letterbox bars with minimal nested HUD ticks
    if add_letterbox:
        live[:bar_h, :] = (4, 6, 9)
        live[H - bar_h :, :] = (4, 6, 9)
        # Add sparse HUD bar inside top letterbox (rows 12..18)
        live[12:18, 40:130] = (230, 88, 72)
        live[H - 18 : H - 14, 220:420] = (150, 175, 195)

    Image.fromarray(live, mode="RGB").save(out_live)
    Image.fromarray(mask, mode="RGB").save(out_mask)


def _make_actor_atlas_v2(
    name: str,
    anim_frame_counts: dict[str, int],
    out_dir: Path | None = None,
    static_duplicate: bool = False,
) -> dict:
    cell_w, cell_h = 64, 64
    cols = max(anim_frame_counts.values()) if anim_frame_counts else 1
    rows = max(1, len(anim_frame_counts))
    animations = {}
    sheet = Image.new("RGBA", (cols * cell_w, rows * cell_h), (0, 0, 0, 0)) if out_dir is not None else None
    draw = ImageDraw.Draw(sheet) if sheet is not None else None

    for row, (anim_name, count) in enumerate(anim_frame_counts.items()):
        is_loop = anim_name in {"idle", "run", "walk", "fall"}
        # Non-uniform Williams timing for non-loop clips (CV >= 0.22 + hold >= 1.35 * mu)
        if is_loop:
            durs = [5 if i % 2 == 0 else 4 for i in range(count)]
        else:
            durs = [2 if i < count // 2 else (6 if i == count // 2 else 3) for i in range(count)]
        frames = []
        for i in range(count):
            ox, oy = i * cell_w, row * cell_h
            frames.append({
                "index": i,
                "rect": [ox, oy, cell_w, cell_h],
                "duration_frames": durs[i],
                "phase": f"{anim_name}_{i}",
            })
            if draw is not None:
                # Real visible silhouette shift across frames (unless static_duplicate=True)
                shift = 0 if static_duplicate else int(round(5 * np.sin((i / max(1, count)) * 2.0 * np.pi)))
                arm_dx = 0 if static_duplicate else (i % 4) * 4 - 6
                # Torso + interior detail bands + moving limb so ANIM-MOTION & DETAIL-DENSITY pass
                draw.rectangle((ox + 18 + shift, oy + 12, ox + 44 + shift, oy + 56), fill=(48, 72, 102, 255))
                draw.rectangle((ox + 22 + shift, oy + 16, ox + 40 + shift, oy + 26), fill=(190, 68, 62, 255))
                draw.rectangle((ox + 20 + shift, oy + 32, ox + 42 + shift, oy + 38), fill=(120, 148, 178, 255))
                draw.rectangle((ox + 24 + shift, oy + 42, ox + 38 + shift, oy + 52), fill=(26, 38, 54, 255))
                # Swinging limb extending beyond torso for crisp silhouette displacement
                draw.rectangle((ox + 42 + shift + arm_dx, oy + 18, ox + 56 + shift + arm_dx, oy + 34), fill=(92, 198, 224, 255))
                # Interior crease lines
                draw.line((ox + 30 + shift, oy + 14, ox + 30 + shift, oy + 54), fill=(16, 24, 36, 255), width=1)
                draw.line((ox + 19 + shift, oy + 30, ox + 43 + shift, oy + 30), fill=(16, 24, 36, 255), width=1)
        animations[anim_name] = {
            "row": row,
            "fps": 8 if anim_name == "idle" else 12,
            "loop": is_loop,
            "frame_count": count,
            "frames": frames,
        }

    manifest = {
        "schema": "ludus.actor_atlas.v2",
        "name": name,
        "normal_convention": "opengl",
        "texel_density_tpm": 48,
        "cell_w": cell_w,
        "cell_h": cell_h,
        "cols": cols,
        "rows": rows,
        "files": {"albedo": f"{name}_albedo.png"},
        "animations": animations,
    }
    if out_dir is not None and sheet is not None:
        sheet.save(out_dir / f"{name}_albedo.png")
    return manifest


class TestLudusV71ReadabilityAndAudit(unittest.TestCase):
    def test_readability_25d_positive_clean_scene_passes(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            tdp = Path(td)
            live_p = tdp / "live_clean.png"
            mask_p = tdp / "layer_mask.png"
            _make_synthetic_25d_scene(
                live_p,
                mask_p,
                hero_rgb=(226, 240, 246),      # High luminance + cyan tint -> strong R-FG1, R-LUM, R-SQUINT
                playable_base_rgb=(42, 56, 70),
                playable_texture_amp=34,       # Crisp playable local RMS contrast
                bg_rgb=(26, 36, 52),
                bg_noise_amp=14,               # Atmospheric textured background (ratio ~ 2.0x in [1.1, 3.5], bg_rms >= 0.012)
                fg_upper_mid_pillar=False,
                add_letterbox=True,
            )

            res = audit_readability_25d(live_p, mask_p, enforce_strict=True)
            self.assertTrue(res["readability_25d_ok"], f"Clean scene must PASS strict: {res}")
            self.assertEqual(res["issues"], [])
            self.assertEqual(res["warnings"], [])
            self.assertTrue(res["viewport"]["letterbox_detected"])
            self.assertGreaterEqual(res["viewport"]["active_y_top"], 28)
            self.assertLessEqual(res["viewport"]["active_y_bottom"], 332)
            self.assertGreaterEqual(res["metrics"]["R-FG1"]["delta_E_oklab"], 0.12)
            self.assertGreaterEqual(res["metrics"]["R-LUM"]["hero_mean_L"], 0.24)
            self.assertGreaterEqual(res["metrics"]["R-NOTAN"]["playable_to_bg_ratio"], 1.10)
            self.assertLessEqual(res["metrics"]["R-OCC"]["fg_upper_mid_ratio"], 0.12)
            self.assertGreaterEqual(res["metrics"]["R-SQUINT"]["squint_delta_E_oklab"], 0.08)

            # Verify CLI exits 0 on positive fixture
            cli = subprocess.run(
                [sys.executable, str(VERIFIERS_DIR / "readability_25d_gate.py"), "--live", str(live_p), "--mask", str(mask_p), "--strict"],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(cli.returncode, 0, cli.stderr + cli.stdout)
            parsed = json.loads(cli.stdout)
            self.assertTrue(parsed["readability_25d_ok"])

    def test_readability_25d_negative_dead_black_hero_blocks(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            tdp = Path(td)
            live_p = tdp / "live_dead_black.png"
            mask_p = tdp / "layer_mask.png"
            # Dead-black hero (RGB 6, 8, 12 -> L_OKLab < 0.15) blended into near-black playable street
            _make_synthetic_25d_scene(
                live_p,
                mask_p,
                hero_rgb=(6, 8, 12),
                playable_base_rgb=(8, 10, 14),
                playable_texture_amp=2,
                bg_rgb=(20, 26, 36),
                bg_noise_amp=18,
                add_letterbox=True,
            )

            res = audit_readability_25d(live_p, mask_p, enforce_strict=False)
            self.assertFalse(res["readability_25d_ok"], f"Dead-black hero MUST deterministically BLOCK: {res}")
            joined = " ".join(res["issues"])
            self.assertIn("R_LUM_DEAD_BLACK_HERO", joined)
            self.assertIn("R_FG1_HERO_FIGURE_GROUND_COLLAPSE", joined)
            self.assertLess(res["metrics"]["R-LUM"]["hero_mean_L"], 0.15)

            # Verify CLI exits 1 on negative fixture
            cli = subprocess.run(
                [sys.executable, str(VERIFIERS_DIR / "readability_25d_gate.py"), "--live", str(live_p), "--mask", str(mask_p)],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(cli.returncode, 1, cli.stdout)

    def test_readability_25d_negative_foreground_occlusion_and_competing_bg_block(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            tdp = Path(td)
            live_occ = tdp / "live_occ.png"
            mask_occ = tdp / "mask_occ.png"
            _make_synthetic_25d_scene(
                live_occ,
                mask_occ,
                fg_upper_mid_pillar=True,
                playable_texture_amp=8,
                bg_noise_amp=45,  # High-contrast background competing against playable lane
            )
            res = audit_readability_25d(live_occ, mask_occ, enforce_strict=True)
            self.assertFalse(res["readability_25d_ok"])
            joined = " ".join(res["issues"])
            self.assertIn("R_OCC_FOREGROUND_OCCLUSION_OVERBUDGET", joined)
            self.assertIn("R_OCC_HERO_OCCLUDED_BY_FOREGROUND", joined)
            self.assertIn("R_NOTAN_BG_COMPETES_WITH_PLAYABLE", joined)

    def test_art_direction_track_resolution_and_unknown_track_rejection(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            dummy_html = root / "index.html"
            dummy_html.write_text("<!doctype html><html><body><script>const x = 1;</script></body></html>", encoding="utf-8")

            # 1. All canonical declaration keys must resolve cleanly to `cinematic_25d_pixel_pbr`
            variants = [
                {"visual_medium_track": "cinematic_25d_pixel_pbr"},
                {"visual_medium_track": "cinematic_25d_pixel_noir"},
                {"track": "cinematic_25d_pixel_pbr"},
                {"style_archetype": "cinematic_25d_pixel_noir"},
                {"style_profile": "cinematic_25d_pixel_noir", "render_pipeline": "cinematic_25d_pixel_pbr"},
            ]
            for idx, payload in enumerate(variants):
                proj = root / f"valid_{idx}"
                proj.mkdir()
                (proj / "ART_BIBLE.json").write_text(json.dumps(payload), encoding="utf-8")
                self.assertEqual(
                    detect_visual_medium_track(proj),
                    "cinematic_25d_pixel_pbr",
                    f"Failed to resolve {payload}",
                )
                art_res = audit_art_direction_v5([dummy_html], project_root=proj, enforce_v5_strict=False)
                self.assertTrue(art_res["taste_v5_ok"], f"Valid track must not fail: {art_res}")
                self.assertEqual(art_res["visual_medium_track"], "cinematic_25d_pixel_pbr")
                self.assertIsNone(art_res["unknown_visual_medium_track"])

            # 2. Negative: explicit unregistered `visual_medium_track` must NOT silently degrade and MUST block
            bad_proj = root / "unknown_track"
            bad_proj.mkdir()
            (bad_proj / "ART_BIBLE.json").write_text(
                json.dumps({"visual_medium_track": "hyper_hologram_9000"}),
                encoding="utf-8",
            )
            self.assertEqual(detect_visual_medium_track(bad_proj), "hyper_hologram_9000")
            bad_res = audit_art_direction_v5([dummy_html], project_root=bad_proj, enforce_v5_strict=False)
            self.assertFalse(bad_res["taste_v5_ok"], "Unknown track must fail taste_v5_ok")
            self.assertTrue(
                any("UNKNOWN_VISUAL_MEDIUM_TRACK" in iss for iss in bad_res["issues"]),
                f"Expected UNKNOWN_VISUAL_MEDIUM_TRACK in {bad_res['issues']}",
            )

            # 3. Backward-compatibility: legacy ART_BIBLE without any track field defaults safely without error
            legacy_proj = root / "legacy_no_track"
            legacy_proj.mkdir()
            (legacy_proj / "ART_BIBLE.json").write_text(json.dumps({"project": "Legacy Demo"}), encoding="utf-8")
            self.assertEqual(detect_visual_medium_track(legacy_proj), "layout_guided_painted")
            leg_res = audit_art_direction_v5([dummy_html], project_root=legacy_proj, enforce_v5_strict=False)
            self.assertTrue(leg_res["taste_v5_ok"], f"Legacy ART_BIBLE without track must remain valid: {leg_res}")

    def test_triangulation_audit_scans_vite_ts_and_recognizes_actor_atlas_v2_and_readability(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            proj = Path(td)
            (proj / "src" / "render").mkdir(parents=True)
            (proj / "src" / "audio").mkdir(parents=True)
            (proj / "node_modules" / "fake_pkg").mkdir(parents=True)
            (proj / "public" / "assets").mkdir(parents=True)
            (proj / "audit").mkdir(parents=True)

            # Minimal Vite shell HTML (contains NO inline game logic!)
            (proj / "index.html").write_text(
                '<!doctype html><html><body><div id="app"></div><script type="module" src="/src/main.ts"></script></body></html>',
                encoding="utf-8",
            )
            # Declaration file and node_modules file that MUST be excluded
            (proj / "src" / "vite-env.d.ts").write_text("/// <reference types='vite/client' />\n", encoding="utf-8")
            (proj / "node_modules" / "fake_pkg" / "index.js").write_text("function drawHero() { ctx.arc(0,0,5,0,6); }", encoding="utf-8")

            (proj / "ART_BIBLE.json").write_text(
                json.dumps({"style_profile": "cinematic_25d_pixel_noir", "render_pipeline": "cinematic_25d_pixel_pbr"}),
                encoding="utf-8",
            )

            # Real Vite TypeScript game code wired across src/
            (proj / "src" / "main.ts").write_text(
                """
                const FIXED_DT = 1 / 60;
                let accum = 0;
                let paused = false;
                const prefersReducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
                const enemies = [{ state: 'idle', windup: 0.3 }];
                function updateEnemy(e: any) {
                  if (e.state === 'telegraph') { e.windup -= FIXED_DT; }
                }
                function loop(dtRaw: number) {
                  const dt = Math.min(0.05, dtRaw);
                  accum += dt;
                  requestAnimationFrame(() => loop(0.016));
                }
                export function togglePause() { paused = !paused; }
                export function createContextualOnboarding() { return { markDone() {} }; }
                export function emitNegativeFeedback() { return 'blocked_clank'; }
                """,
                encoding="utf-8",
            )
            (proj / "src" / "render" / "vfx.ts").write_text(
                """
                export function stepVfx(vfxDt: number) {
                  const ctx: any = {};
                  ctx.globalCompositeOperation = 'lighter';
                  ctx.globalCompositeOperation = 'lighter';
                  return { spawnHitCross: true, spawnCutLine: true, spawnDirectionalSparks: true, spawnDecal: true, makeGlowStamp: true };
                }
                """,
                encoding="utf-8",
            )
            (proj / "src" / "audio" / "bgm.ts").write_text(
                """
                export function createAdaptiveBgmEngine() {
                  const ctx = new AudioContext();
                  let isMuted = false;
                  const detune = (Math.random() * 0.2 - 0.1) * 100;
                  return { ctx, detune, setIntensity(v: number) { return v; }, toggleMute() { isMuted = !isMuted; } };
                }
                """,
                encoding="utf-8",
            )

            # Multi-action `ludus.actor_atlas.v2` with real animated RGBA silhouettes (passes ANIM-MOTION-V72-01!)
            assets_dir = proj / "public" / "assets"
            (assets_dir / "hero_atlas.json").write_text(
                json.dumps(_make_actor_atlas_v2("hero", {"idle": 6, "run": 8, "attack": 6, "parry": 4}, out_dir=assets_dir)),
                encoding="utf-8",
            )

            # Matching clean live screenshot + layer mask in audit/
            _make_synthetic_25d_scene(
                proj / "audit" / "iter1_01_live.png",
                proj / "audit" / "iter1_02_layer_masks.png",
            )

            # Verify _collect_sources finds src/**/*.ts and excludes .d.ts / node_modules
            collected = _collect_sources(proj, None)
            rel_names = [str(p.relative_to(proj)) for p in collected]
            self.assertIn("src/main.ts", rel_names)
            self.assertIn("src/render/vfx.ts", rel_names)
            self.assertIn("src/audio/bgm.ts", rel_names)
            self.assertFalse(any(r.endswith(".d.ts") for r in rel_names))
            self.assertFalse(any("node_modules" in r for r in rel_names))

            # Full triangulation audit
            rep = run_v6_triangulation_audit(proj, genre="platformer_action", round_num=1, enforce_strict=False)
            self.assertEqual(rep["visual_medium_track"], "cinematic_25d_pixel_pbr")
            self.assertGreaterEqual(rep["sources_audited_count"], 4)
            self.assertIsNotNone(rep["readability_25d"])
            self.assertTrue(rep["readability_25d"]["readability_25d_ok"], rep["readability_25d"])

            p2 = next(p for p in rep["pillars"] if p["pillar"].startswith("2."))
            self.assertTrue(p2["metrics"]["uses_living_or_skeletal"])
            self.assertEqual(p2["metrics"]["actor_atlases_v2_audited"], 1)
            self.assertEqual(p2["metrics"]["actor_atlas_v2_total_frames"], 24)
            self.assertFalse(
                any("NO_LIVING_OR_SKELETAL_CHARACTER_KIT" in w for w in p2["warnings"]),
                f"ludus.actor_atlas.v2 must satisfy living rig check: {p2['warnings']}",
            )

            # Verify Pillars 3, 4, 5 actually audited the TS files (not vacuous None/False!)
            p3 = next(p for p in rep["pillars"] if p["pillar"].startswith("3."))
            p4 = next(p for p in rep["pillars"] if p["pillar"].startswith("4."))
            p5 = next(p for p in rep["pillars"] if p["pillar"].startswith("5."))
            self.assertGreaterEqual(p3["metrics"]["feel_layers"], 3)
            self.assertTrue(p3["metrics"]["dual_clock"])
            self.assertTrue(p3["metrics"]["audio_pitch_var"])
            self.assertTrue(p4["metrics"]["has_adaptive_bgm"])
            self.assertTrue(p4["metrics"]["has_contextual_onboarding"])
            self.assertTrue(p5["metrics"]["fixed_step"])
            self.assertTrue(p5["metrics"]["dt_clamp"])
            self.assertTrue(p5["metrics"]["telegraph"])

            # Negative counter-check 1: static duplicate-frame atlas (24 frames of identical silhouette)
            # MUST NOT satisfy living rig check (v7.2 Anti-Goodhart rollback of `>= 12 frames == living`)!
            (assets_dir / "hero_atlas.json").write_text(
                json.dumps(_make_actor_atlas_v2("hero", {"idle": 12, "run": 12}, out_dir=assets_dir, static_duplicate=True)),
                encoding="utf-8",
            )
            # Negative counter-check 2: dead-black hero screenshot MUST surface READABILITY-25D-V71-01 block in Pillar 2!
            _make_synthetic_25d_scene(
                proj / "audit" / "iter1_01_live.png",
                proj / "audit" / "iter1_02_layer_masks.png",
                hero_rgb=(5, 7, 10),
                playable_base_rgb=(7, 9, 12),
                playable_texture_amp=2,
            )
            rep_bad = run_v6_triangulation_audit(proj, genre="platformer_action", round_num=1, enforce_strict=False)
            self.assertFalse(rep_bad["overall_ok"])
            p2_bad = next(p for p in rep_bad["pillars"] if p["pillar"].startswith("2."))
            self.assertFalse(p2_bad["metrics"]["uses_living_or_skeletal"])
            self.assertTrue(any("NO_LIVING_OR_SKELETAL_CHARACTER_KIT" in w for w in p2_bad["warnings"]))
            self.assertTrue(any("R_LUM_DEAD_BLACK_HERO" in iss for iss in p2_bad["issues"]))


if __name__ == "__main__":
    unittest.main()
