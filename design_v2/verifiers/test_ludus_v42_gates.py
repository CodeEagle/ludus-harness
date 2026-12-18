#!/usr/bin/env python3
"""
LUDUS-HARNESS v4.2 — Comprehensive Automated Regression Suite (`verifiers/test_ludus_v42_gates.py`)

Zero external network dependencies. Covers:
1. Real historical sample regression (`reference_audit/ludus_platformer_v4/`):
   verifies v4.2 blocks blown-out radial glow, top washout haze, SaaS pill HUD/title chrome,
   monochrome beige foreground mud, missing ART_BIBLE.json, single-frame hero_run.png puppet,
   zero camera Roll shake across 15 bot runs, and missing live feel verification.
2. Live 8-probe Game Feel deterministic Node sandbox:
   verifies a full-featured `sim_core.js` passes all 8 probes (100% PASS) and each individual
   defect injection triggers the exact corresponding Probe ID (`F1`..`F8`).
3. Synthetic Art Taste, Art Bible, Palette Separation, Multi-Frame & Pluggable VLM Critic tests.
4. Black-box runner anti-cheat check & Dispatcher `--backend agy-cli --dry-run` + zero hardcoded
   machine paths verification across `design_v2/`.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Dict

import numpy as np
from PIL import Image, ImageDraw

VERIFIERS_DIR = Path(__file__).resolve().parent
DESIGN_V2_DIR = VERIFIERS_DIR.parent
REPO_ROOT = DESIGN_V2_DIR.parent
REFERENCE_AUDIT_DIR = REPO_ROOT / "reference_audit" / "ludus_platformer_v4"
DISPATCHER_PY = DESIGN_V2_DIR / "orchestrator" / "ludus_multi_agent_dispatcher.py"
BLACKBOX_MJS = VERIFIERS_DIR / "blackbox_playtest_runner.mjs"

if str(VERIFIERS_DIR) not in sys.path:
    sys.path.insert(0, str(VERIFIERS_DIR))

from art_taste_and_bible_verifier import audit_art_taste_and_bible, run_vlm_taste_critic
from commercial_art_and_depth_gate import evaluate_ludus_gates
from game_feel_live_probe import run_game_feel_live_probe
from game_feel_telemetry_verifier import audit_game_feel_and_impact_readiness
from visual_cognitive_pacing_verifier import audit_block_visual_separation


def _build_sandbox_sim_core_js(defects: Dict[str, bool] | None = None) -> str:
    """Generate a deterministic 60fps platformer sim_core.js with toggleable feel defects."""
    d = defects or {}
    return f"""
const DEFECTS = {json.dumps(d)};

const FRAME_DATA = {{
  combo1: {{ startupFrames: DEFECTS.slow_startup ? 8 : 3, activeFrames: 4, recoveryFrames: 10, cancelStartFrame: 4, hitStopFrames: 5 }},
  combo2: {{ startupFrames: 3, activeFrames: 4, recoveryFrames: 10, cancelStartFrame: 4, hitStopFrames: 6 }},
}};

const ROOM_CONFIGS = [
  {{
    name: 'SanctuaryHall',
    width: 44,
    height: 24,
    spawn: {{ x: 6.0, y: 16.35 }},
    platforms: [{{ x: 0, y: 18.0, w: 44, h: 4, kind: 'stone', oneWay: false }}],
    walls: [],
    hazards: [],
    enemies: [],
    spawns: [],
  }},
  {{
    name: 'CombatTrial',
    width: 44,
    height: 24,
    spawn: {{ x: 6.0, y: 16.35 }},
    platforms: [{{ x: 0, y: 18.0, w: 44, h: 4, kind: 'stone', oneWay: false }}],
    walls: [],
    hazards: [],
    enemies: [{{ archetype: 'halberdier', type: 'halberdier', x: 10.2, y: 16.35, hp: 120 }}],
    spawns: [{{ archetype: 'halberdier', type: 'halberdier', x: 10.2, y: 16.35, hp: 120 }}],
  }},
];

function createSimulation(opts = {{}}) {{
  const rooms = opts.rooms && opts.rooms.length ? JSON.parse(JSON.stringify(opts.rooms)) : JSON.parse(JSON.stringify(ROOM_CONFIGS));
  const room = rooms[0];
  const dt = 1 / 60;
  const maxSpeed = 10.5;
  const jumpVel = -16.5;
  const riseGravity = 34.0;
  const fallGravity = DEFECTS.newtonian_gravity ? 34.0 : 88.0;
  const cutGravity = DEFECTS.no_short_hop_cut ? 34.0 : 105.0;
  const coyoteMax = DEFECTS.no_coyote ? 0 : (DEFECTS.infinite_coyote ? 30 : 6);
  const jumpBufferMax = DEFECTS.no_jump_buffer ? 0 : 6;
  const telegraphMax = DEFECTS.short_enemy_telegraph ? 10 : 24;

  const player = {{
    x: room.spawn ? room.spawn.x : 6.0,
    y: room.spawn ? room.spawn.y : 16.35,
    w: 0.85,
    h: 1.65,
    vx: 0,
    vy: 0,
    facing: 1,
    grounded: false,
    coyoteFramesLeft: 0,
    jumpBufferFramesLeft: 0,
    dashing: false,
    dashFramesLeft: 0,
    hp: 100,
    hitsLanded: 0,
    parries: 0,
    attack: {{ active: false, kind: 'combo1', frame: 0, phase: 'idle', hitDealt: false }},
  }};

  const enemies = (room.enemies || room.spawns || []).map((e, idx) => ({{
    id: idx + 1,
    archetype: e.archetype || e.type || 'halberdier',
    x: e.x,
    y: e.y,
    w: 1.0,
    h: 1.65,
    vx: 0,
    vy: 0,
    hp: e.hp || 120,
    alive: true,
    state: 'idle',
    stateFrame: 0,
    telegraphFrames: telegraphMax,
    staggerFrames: 0,
    hitFlashFrames: 0,
  }}));

  let hitStopFrames = 0;
  let cameraShakeRollDeg = 0;
  let reticleWorldRayDeltaDeg = 0;
  let frameIndex = 0;

  function resolvePlatforms(prevFeetY) {{
    player.grounded = false;
    const feetY = player.y + player.h;
    for (const plat of room.platforms || []) {{
      const overlapX = (player.x + player.w > plat.x) && (player.x < plat.x + plat.w);
      if (overlapX && player.vy >= 0 && prevFeetY <= plat.y + 0.25 && feetY >= plat.y) {{
        player.y = plat.y - player.h;
        player.vy = 0;
        player.grounded = true;
        break;
      }}
    }}
  }}

  function step(rawInput = {{}}) {{
    frameIndex += 1;
    const mx = rawInput.moveX != null ? rawInput.moveX : (rawInput.mx || 0);
    const jumpPressed = Boolean(rawInput.jumpPressed);
    const jumpHeld = Boolean(rawInput.jumpHeld != null ? rawInput.jumpHeld : jumpPressed);
    const attackPressed = Boolean(rawInput.attackPressed);
    const dashPressed = Boolean(rawInput.dashPressed);

    if (hitStopFrames > 0) {{
      hitStopFrames -= 1;
      cameraShakeRollDeg *= 0.72;
      return getSnapshot();
    }}
    cameraShakeRollDeg *= 0.65;
    if (Math.abs(cameraShakeRollDeg) < 0.01) cameraShakeRollDeg = 0;

    // 1. Horizontal ADSR + Frame-1 impulse + turnaround snap
    if (player.dashFramesLeft > 0) {{
      player.dashFramesLeft -= 1;
      player.dashing = player.dashFramesLeft > 0;
      player.vx = player.facing * 16.0;
    }} else if (mx !== 0) {{
      player.facing = mx > 0 ? 1 : -1;
      const reversing = player.vx !== 0 && Math.sign(player.vx) !== Math.sign(mx);
      if (Math.abs(player.vx) < 0.01) {{
        player.vx = DEFECTS.no_frame1_impulse ? 0.0 : mx * 4.2;
      }} else if (reversing) {{
        const decel = DEFECTS.sluggish_turnaround ? 0.45 : 3.6;
        player.vx += mx * decel;
      }} else {{
        player.vx += mx * 1.45;
      }}
      if (Math.abs(player.vx) > maxSpeed) player.vx = Math.sign(player.vx) * maxSpeed;
    }} else {{
      const coastDecel = 1.05;
      if (Math.abs(player.vx) <= coastDecel) player.vx = 0;
      else player.vx -= Math.sign(player.vx) * coastDecel;
    }}

    // 2. Coyote time & jump buffer
    if (player.grounded) {{
      player.coyoteFramesLeft = coyoteMax;
    }} else if (player.coyoteFramesLeft > 0) {{
      player.coyoteFramesLeft -= 1;
    }}
    if (jumpPressed) {{
      player.jumpBufferFramesLeft = jumpBufferMax;
    }} else if (player.jumpBufferFramesLeft > 0) {{
      player.jumpBufferFramesLeft -= 1;
    }}

    const canJump = player.grounded || player.coyoteFramesLeft > 0;
    const wantJump = jumpPressed || player.jumpBufferFramesLeft > 0;
    if (canJump && wantJump) {{
      player.vy = jumpVel;
      player.grounded = false;
      player.coyoteFramesLeft = 0;
      player.jumpBufferFramesLeft = 0;
    }}

    // 3. Variable jump cut + non-Newtonian fast-fall gravity
    let g = riseGravity;
    if (player.vy > 0) {{
      g = fallGravity;
    }} else if (player.vy < 0 && !jumpHeld) {{
      g = cutGravity;
      if (!DEFECTS.no_short_hop_cut && player.vy < -9.0) player.vy = -9.0;
    }}
    player.vy += g * dt;

    const prevFeetY = player.y + player.h;
    player.x += player.vx * dt;
    player.y += player.vy * dt;
    resolvePlatforms(prevFeetY);

    // 4. Combat startup, early cancel, confirmed hit-stop, roll shake & enemy reaction
    if (attackPressed && !player.attack.active) {{
      player.attack = {{ active: true, kind: 'combo1', frame: 0, phase: 'startup', hitDealt: false }};
    }}

    if (player.attack.active) {{
      player.attack.frame += 1;
      const fd = FRAME_DATA[player.attack.kind] || FRAME_DATA.combo1;
      if (!DEFECTS.no_early_cancel && player.attack.frame >= fd.cancelStartFrame) {{
        if (dashPressed) {{
          player.attack.active = false;
          player.attack.phase = 'idle';
          player.dashing = true;
          player.dashFramesLeft = 6;
          player.vx = (mx || player.facing) * 16.0;
        }} else if (attackPressed && player.attack.kind === 'combo1') {{
          player.attack = {{ active: true, kind: 'combo2', frame: 1, phase: 'startup', hitDealt: false }};
        }}
      }}
      if (player.attack.active) {{
        if (player.attack.frame < fd.startupFrames) {{
          player.attack.phase = 'startup';
        }} else if (player.attack.frame < fd.startupFrames + fd.activeFrames) {{
          player.attack.phase = 'active';
          if (!player.attack.hitDealt) {{
            let hitAny = false;
            for (const en of enemies) {{
              if (!en.alive) continue;
              const dist = Math.abs((en.x + en.w * 0.5) - (player.x + player.w * 0.5));
              if (dist <= 2.2) {{
                hitAny = true;
                en.hp -= 25;
                if (!DEFECTS.no_enemy_reaction) {{
                  en.vx = player.facing * 5.2;
                  en.staggerFrames = 10;
                  en.hitFlashFrames = 3;
                  en.state = 'stagger';
                }}
                player.hitsLanded += 1;
                player.attack.hitDealt = true;
                hitStopFrames = fd.hitStopFrames;
                cameraShakeRollDeg = DEFECTS.zero_roll_shake ? 0.0 : 0.85;
              }}
            }}
            if (!hitAny && DEFECTS.whiff_hitstop) {{
              hitStopFrames = 4;
            }}
          }}
        }} else if (player.attack.frame < fd.startupFrames + fd.activeFrames + fd.recoveryFrames) {{
          player.attack.phase = 'recovery';
        }} else {{
          player.attack.active = false;
          player.attack.phase = 'idle';
        }}
      }}
    }}

    // 5. Enemy telegraph & knockback integration
    for (const en of enemies) {{
      if (!en.alive) continue;
      if (en.staggerFrames > 0) {{
        en.staggerFrames -= 1;
        en.hitFlashFrames = Math.max(0, en.hitFlashFrames - 1);
        en.x += en.vx * dt;
        en.vx *= 0.78;
        if (en.staggerFrames === 0) en.state = 'idle';
        continue;
      }}
      const dist = Math.abs((en.x + en.w * 0.5) - (player.x + player.w * 0.5));
      if (en.state === 'idle' && dist <= 3.0) {{
        en.state = 'telegraph';
        en.stateFrame = 0;
      }} else if (en.state === 'telegraph') {{
        en.stateFrame += 1;
        if (en.stateFrame >= en.telegraphFrames) {{
          en.state = 'active';
          en.stateFrame = 0;
        }}
      }} else if (en.state === 'active') {{
        en.stateFrame += 1;
        if (en.stateFrame >= 6) {{
          en.state = 'recovery';
          en.stateFrame = 0;
        }}
      }} else if (en.state === 'recovery') {{
        en.stateFrame += 1;
        if (en.stateFrame >= 12) {{
          en.state = 'idle';
          en.stateFrame = 0;
        }}
      }}
    }}

    return getSnapshot();
  }}

  function getSnapshot() {{
    return {{
      frame: frameIndex,
      status: 'playing',
      roomIndex: 0,
      room,
      player,
      enemies,
      projectiles: [],
      hitStopFrames,
      cameraShakeRollDeg,
      reticleWorldRayDeltaDeg,
      telemetry: {{
        cameraShakeRollDeg,
        reticleWorldRayDeltaDeg,
      }},
    }};
  }}

  return {{ step, getSnapshot }};
}}

module.exports = {{ ROOM_CONFIGS, FRAME_DATA, createSimulation }};
"""


def _make_valid_art_bible() -> Dict:
    return {
        "benchmark_titles": ["Hollow Knight", "Blasphemous", "Dead Cells"],
        "palette_roles": {
            "backdrop_base": "#18212E",
            "terrain_mid": "#4E463F",
            "hero_focal_accent": "#E63946",
            "enemy_threat": "#7B2CBF",
            "interactive_glow": "#2EC4B6",
        },
        "key_light_direction_deg": 42,
        "block_visual_constants": {
            "space": "deep_atmospheric_parallax",
            "tone": "recessed_low_key_midground",
            "dynamic_axes": ["color_contrast", "silhouette_scale", "rhythm_tension"],
        },
        "diegetic_ui_spec": {
            "forbid_css_pill_chrome": True,
            "frame_motif": "engraved_wrought_iron_gothic_filigree",
            "typography": "Cinzel / Songti serif display",
        },
        "animation_frame_plan": {
            "hero_run": {"frames": 6, "fps": 12},
            "hero_idle": {"frames": 4, "fps": 6},
            "hero_slash1": {"frames": 4, "fps": 15},
        },
    }


def _create_clean_commercial_screenshot(path: Path, add_radial_glow_orb: bool = False) -> None:
    """Create a synthetic high-contrast game frame with clear focal hue separation and no SaaS pills."""
    rng = np.random.default_rng(7)
    w, h = 640, 360
    # Textured deep cool midnight-blue architectural backdrop (low value, rich stone texture)
    y_grid, x_grid = np.mgrid[0:h, 0:w].astype(np.float32)
    arch_wave = (np.sin(x_grid * 0.08) * 10.0 + np.cos(y_grid * 0.12) * 8.0)
    noise = rng.normal(0, 7.0, (h, w)).astype(np.float32)
    base_r = np.clip(22.0 + arch_wave * 0.5 + noise, 8, 60)
    base_g = np.clip(30.0 + arch_wave * 0.7 + noise, 12, 72)
    base_b = np.clip(46.0 + arch_wave * 1.1 + noise, 20, 96)
    img_arr = np.stack([base_r, base_g, base_b], axis=2).astype(np.uint8)
    im = Image.fromarray(img_arr, mode="RGB")
    draw = ImageDraw.Draw(im)

    # Ornate dark stone arches in background for texture & framing (no top white haze!)
    for ax in range(20, w, 120):
        draw.rectangle([ax, 0, ax + 18, h - 70], fill=(38, 44, 58), outline=(14, 18, 28))
        draw.arc([ax, 12, ax + 120, 140], 180, 360, fill=(52, 62, 80), width=3)

    # Ground stone floor (warm slate grey-brown with varied staggered masonry & moss/crack variants — no 1D wallpaper!)
    floor_y = 285
    draw.rectangle([0, floor_y, w, h], fill=(74, 68, 62))
    brick_variants = [(84, 76, 68), (70, 64, 58), (92, 82, 72), (62, 68, 56)]
    for row_i, by in enumerate(range(floor_y, h, 18)):
        bx = -((row_i % 2) * 17)
        col_i = 0
        while bx < w:
            bw = int(rng.integers(26, 48))
            col = brick_variants[(col_i * 3 + row_i * 5 + int(rng.integers(0, 4))) % len(brick_variants)]
            draw.rectangle([bx + 1, by + 1, bx + bw - 2, by + 16], fill=col, outline=(36, 32, 28))
            if (col_i + row_i) % 3 == 0:
                draw.line([(bx + 5, by + 4), (bx + bw // 2, by + 13)], fill=(46, 42, 38), width=1)
            bx += bw
            col_i += 1

    # Hero with unmistakable vivid crimson focal cloak + ivory mask (high hue separation!)
    draw.ellipse([118, floor_y - 4, 168, floor_y + 6], fill=(12, 14, 18))  # Contact AO shadow
    draw.polygon([(126, floor_y - 54), (160, floor_y - 50), (166, floor_y - 2), (120, floor_y - 2)], fill=(224, 42, 58), outline=(255, 190, 196))
    draw.ellipse([134, floor_y - 72, 154, floor_y - 52], fill=(242, 240, 235), outline=(40, 20, 24))

    # Enemy with vivid violet-magenta threat armor (separated from both hero crimson and terrain)
    draw.ellipse([392, floor_y - 4, 452, floor_y + 6], fill=(12, 14, 18))
    draw.polygon([(400, floor_y - 68), (446, floor_y - 68), (452, floor_y - 2), (394, floor_y - 2)], fill=(128, 48, 214), outline=(218, 175, 255))

    # Interactive cyan-teal lantern crystal (crisp small specular accent, NOT giant blown-out orb!)
    draw.polygon([(290, 210), (300, 195), (310, 210), (300, 225)], fill=(46, 214, 204), outline=(210, 255, 252))

    # Optional defect injection: giant cheap radialGradient bright yellow-white orb washing out hero
    if add_radial_glow_orb:
        arr = np.array(im).astype(np.float32)
        dist = np.hypot(x_grid - 145.0, y_grid - 245.0)
        glow = np.clip(1.0 - dist / 95.0, 0.0, 1.0) ** 1.4
        arr[:, :, 0] = np.clip(arr[:, :, 0] + glow * 255.0, 0, 255)
        arr[:, :, 1] = np.clip(arr[:, :, 1] + glow * 245.0, 0, 255)
        arr[:, :, 2] = np.clip(arr[:, :, 2] + glow * 195.0, 0, 255)
        im = Image.fromarray(arr.astype(np.uint8), mode="RGB")

    im.save(path, format="PNG")


def _create_textured_rgba_sprite(path: Path, base_rgb: tuple[int, int, int], seed: int = 1) -> None:
    rng = np.random.default_rng(seed)
    arr = np.zeros((96, 96, 4), dtype=np.uint8)
    for y in range(14, 86):
        for x in range(22, 74):
            jitter = rng.integers(-22, 23, size=3)
            c = np.clip(np.array(base_rgb, dtype=np.int32) + jitter, 0, 255)
            arr[y, x, :3] = c.astype(np.uint8)
            arr[y, x, 3] = 255
    Image.fromarray(arr, mode="RGBA").save(path, format="PNG")


class TestLudusV42Gates(unittest.TestCase):
    def test_historical_ludus_platformer_v4_is_strictly_blocked_by_v42_gates(self) -> None:
        """Real regression on reference_audit/ludus_platformer_v4/: v4.1 passed it, v4.2 MUST HARD_BLOCK."""
        self.assertTrue(REFERENCE_AUDIT_DIR.is_dir(), f"Missing reference audit dir: {REFERENCE_AUDIT_DIR}")
        shots = sorted(REFERENCE_AUDIT_DIR.glob("blackbox_0*.png"))
        self.assertGreaterEqual(len(shots), 4)
        hist_report_path = REFERENCE_AUDIT_DIR / "v4_gate_final_report.json"
        hist_report = json.loads(hist_report_path.read_text(encoding="utf-8"))

        # 1. Art Taste & Bible audit on historical screenshots + report
        art_res = audit_art_taste_and_bible(
            screenshots=shots,
            source_files=[],
            project_root=REFERENCE_AUDIT_DIR,
            genre="platformer_action",
            historical_report=hist_report,
        )
        self.assertFalse(art_res["art_bible_ok"], "Must detect missing ART_BIBLE.json")
        self.assertFalse(art_res["cv_art_taste_ok"], "Must detect washout glow, top haze, monochrome mud & pill UI")
        self.assertFalse(art_res["multi_frame_ok"], "Must detect single-frame static hero_run.png puppet")
        self.assertFalse(art_res["vlm_taste_gate_ok"], "Local CV taste rubric must reject ludus_platformer_v4")

        # Verify exact granular detections
        self.assertTrue(art_res["lighting_washout_metrics"]["blackbox_02_stage_open.png"]["has_cheap_radial_glow_washout"])
        self.assertTrue(art_res["lighting_washout_metrics"]["blackbox_02_stage_open.png"]["has_top_washout_band"])
        self.assertTrue(art_res["palette_foreground_metrics"]["blackbox_03_mid_progression.png"]["monochrome_mud_detected"])
        self.assertTrue(art_res["pill_chrome_screenshot_metrics"]["blackbox_01_title_entry.png"]["has_title_saas_pill"])
        self.assertTrue(art_res["pill_chrome_screenshot_metrics"]["blackbox_02_stage_open.png"]["has_top_saas_hud_pills"])

        # 2. Visual Separation v4.2 enhancement also blocks stage_open/mid shots
        vis_res = audit_block_visual_separation(shots, project_root=REFERENCE_AUDIT_DIR)
        self.assertFalse(vis_res["visual_separation_ok"])
        joined_vis = " | ".join(vis_res["issues"])
        self.assertIn("cheap_radial_glow_silhouette_washout", joined_vis)
        self.assertIn("top_viewport_white_haze_band", joined_vis)

        # 3. Game Feel telemetry audit catches 15 runs with max_shake_roll_deg == 0 + missing live verification
        feel_res = audit_game_feel_and_impact_readiness(
            source_files=[],
            telemetry_path=hist_report_path,
            require_feel=True,
            project_root=REFERENCE_AUDIT_DIR,
            genre="platformer_action",
            run_live_probe=False,
        )
        self.assertFalse(feel_res["feel_ok"])
        probe_ids = {v["probe_id"] for v in feel_res["telemetry_violations"]}
        self.assertIn("PROBE_7_ZERO_CAMERA_ROLL_SHAKE_ON_IMPACT", probe_ids)
        self.assertIn("PROBE_0_MISSING_LIVE_FEEL_VERIFICATION", probe_ids)

        # 4. Unified master gate reports HARD_BLOCK with all v4.2 gate IDs
        with tempfile.TemporaryDirectory() as tmp:
            master = evaluate_ludus_gates(
                screenshots=shots,
                source_files=[],
                iteration_round=2,
                work_dir=Path(tmp),
                project_root=REFERENCE_AUDIT_DIR,
                genre="platformer_action",
                require_visual_separation=True,
                require_art_taste=True,
                require_feel=True,
                feel_telemetry=hist_report_path,
                historical_report=hist_report,
            )
            self.assertEqual(master["harness_version"], "4.4")
            self.assertEqual(master["verdict"], "HARD_BLOCK")
            gate_ids = {b["gate"] for b in master["blocks"]}
            self.assertTrue(
                {"ART-V42-01", "ART-V42-02", "ART-V42-03", "VLM-TASTE-GATE", "FEEL-V42-01", "VIS-V4-01"}.issubset(gate_ids),
                f"Expected all v4.2 gate IDs in blocks, got: {gate_ids}",
            )

    def test_live_feel_probe_passing_sandbox_and_individual_defect_injections(self) -> None:
        """Clean sandbox sim_core.js must 100% PASS all 8 probes; each injected defect must fail its exact probe."""
        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            clean_sim = tmp_dir / "sim_clean.js"
            clean_sim.write_text(_build_sandbox_sim_core_js({}), encoding="utf-8")

            clean_res = run_game_feel_live_probe(sim_js=clean_sim, genre="platformer_action")
            self.assertTrue(clean_res["probed"], f"Probe did not run: {clean_res}")
            self.assertTrue(clean_res["passed"], f"Clean sandbox unexpectedly failed: {clean_res}")
            self.assertEqual(clean_res["probes_run"], 8)
            self.assertEqual(clean_res["failed_probes"], [])

            # Also verify game_feel_telemetry_verifier accepts live-verified clean sim and blocks keyword-only fake
            feel_pass = audit_game_feel_and_impact_readiness(
                source_files=[clean_sim],
                require_feel=True,
                genre="platformer_action",
                run_live_probe=True,
            )
            self.assertTrue(feel_pass["feel_ok"], f"Live-verified clean sim should pass: {feel_pass}")

            fake_keyword_only = tmp_dir / "fake_keywords.js"
            fake_keyword_only.write_text(
                "// requestAnimationFrame coyote jumpBuffer hitStop cameraShake telegraph cancelWindow\n",
                encoding="utf-8",
            )
            feel_fake = audit_game_feel_and_impact_readiness(
                source_files=[fake_keyword_only],
                require_feel=True,
                genre="platformer_action",
                run_live_probe=False,
            )
            self.assertFalse(feel_fake["feel_ok"])
            self.assertIn(
                "PROBE_0_MISSING_LIVE_FEEL_VERIFICATION",
                {v["probe_id"] for v in feel_fake["telemetry_violations"]},
            )

            defect_expectations = [
                ({"no_frame1_impulse": True}, "F1_ADSR_AND_IMPULSE"),
                ({"sluggish_turnaround": True}, "F2_TURNAROUND_SNAP"),
                ({"no_short_hop_cut": True}, "F3_VARIABLE_JUMP_CUT"),
                ({"newtonian_gravity": True}, "F4_NON_NEWTONIAN_FALL"),
                ({"no_coyote": True}, "F5_COYOTE_TIME_LIVE"),
                ({"infinite_coyote": True}, "F5_COYOTE_TIME_LIVE"),
                ({"no_jump_buffer": True}, "F6_JUMP_BUFFER_LIVE"),
                ({"no_early_cancel": True}, "F7_COMBAT_ASYMMETRY_AND_CANCEL"),
                ({"short_enemy_telegraph": True}, "F7_COMBAT_ASYMMETRY_AND_CANCEL"),
                ({"whiff_hitstop": True}, "F8_IMPACT_ENVELOPE_LIVE"),
                ({"zero_roll_shake": True}, "F8_IMPACT_ENVELOPE_LIVE"),
                ({"no_enemy_reaction": True}, "F8_IMPACT_ENVELOPE_LIVE"),
            ]
            for defect_map, expected_probe in defect_expectations:
                sim_p = tmp_dir / f"sim_{expected_probe}_{next(iter(defect_map))}.js"
                sim_p.write_text(_build_sandbox_sim_core_js(defect_map), encoding="utf-8")
                res = run_game_feel_live_probe(sim_js=sim_p, genre="platformer_action")
                self.assertTrue(res["probed"])
                self.assertFalse(res["passed"], f"Defect {defect_map} should have failed {expected_probe}")
                self.assertIn(
                    expected_probe,
                    res["failed_probes"],
                    f"Defect {defect_map} failed {res['failed_probes']} instead of {expected_probe}",
                )

    def test_synthetic_art_taste_pass_and_defect_blocks_and_vlm_critic(self) -> None:
        """High-contrast clean synthetic project PASSes; each art taste defect triggers HARD_BLOCK."""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            baked = root / "baked_assets"
            w2 = root / "tracks" / "wave2_art_foundry"
            shots_dir = root / "shots"
            baked.mkdir(parents=True)
            w2.mkdir(parents=True)
            shots_dir.mkdir(parents=True)

            # Valid Art Bible
            (w2 / "ART_BIBLE.json").write_text(json.dumps(_make_valid_art_bible(), indent=2), encoding="utf-8")

            # Clean multi-frame hero (vivid crimson) with REAL pose/silhouette motion across 4 frames, distinct enemy (violet), distinct terrain (slate)
            for idx in range(4):
                arr = np.zeros((96, 96, 4), dtype=np.uint8)
                rng = np.random.default_rng(10 + idx)
                shift_x = idx * 6
                for y in range(14, 86):
                    for x in range(16 + shift_x, 62 + shift_x):
                        jitter = rng.integers(-22, 23, size=3)
                        arr[y, x, :3] = np.clip(np.array([218, 42, 58], dtype=np.int32) + jitter, 0, 255).astype(np.uint8)
                        arr[y, x, 3] = 255
                Image.fromarray(arr, mode="RGBA").save(baked / f"hero_run_{idx}.png", format="PNG")
            _create_textured_rgba_sprite(baked / "enemy_warden_idle.png", (126, 46, 206), seed=21)
            _create_textured_rgba_sprite(baked / "tile_stone.png", (76, 80, 74), seed=31)

            shot_clean = shots_dir / "blackbox_02_stage_open.png"
            _create_clean_commercial_screenshot(shot_clean, add_radial_glow_orb=False)

            pass_res = audit_art_taste_and_bible(
                screenshots=[shot_clean],
                source_files=[],
                project_root=root,
                genre="platformer_action",
            )
            self.assertTrue(pass_res["art_bible_ok"], f"Art Bible failed: {pass_res['art_bible_audit']}")
            self.assertTrue(pass_res["cv_art_taste_ok"], f"Clean synthetic failed CV taste: {pass_res['cv_taste_issues']}")
            self.assertTrue(pass_res["multi_frame_ok"], f"4-frame hero_run failed: {pass_res['multi_frame_animation_audit']}")
            self.assertTrue(pass_res["vlm_taste_gate_ok"], f"Local CV rubric failed: {pass_res['local_cv_taste_rubric']}")

            # Defect 1: Oversized radialGradient glow orb
            shot_glow = shots_dir / "blackbox_02_glow_defect.png"
            _create_clean_commercial_screenshot(shot_glow, add_radial_glow_orb=True)
            glow_res = audit_art_taste_and_bible(
                screenshots=[shot_glow],
                source_files=[],
                project_root=root,
                genre="platformer_action",
            )
            self.assertFalse(glow_res["cv_art_taste_ok"])
            self.assertTrue(any("ANTI_CHEAP_RADIAL_GLOW_WASHOUT" in x for x in glow_res["cv_taste_issues"]))

            # Defect 2: Same-hue monochrome hero/enemy/terrain + single-frame puppet + missing Art Bible
            root_bad = root / "bad_project"
            (root_bad / "baked_assets").mkdir(parents=True)
            _create_textured_rgba_sprite(root_bad / "baked_assets" / "hero_run.png", (184, 166, 122), seed=41)
            _create_textured_rgba_sprite(root_bad / "baked_assets" / "enemy_halberdier.png", (180, 162, 118), seed=42)
            _create_textured_rgba_sprite(root_bad / "baked_assets" / "tile_stone.png", (176, 158, 116), seed=43)
            bad_res = audit_art_taste_and_bible(
                screenshots=[shot_clean],
                source_files=[],
                project_root=root_bad,
                genre="platformer_action",
            )
            self.assertFalse(bad_res["art_bible_ok"])
            self.assertFalse(bad_res["multi_frame_ok"])
            self.assertFalse(bad_res["cv_art_taste_ok"])
            self.assertTrue(any("PALETTE_COLLISION_HERO_VS_ENEMY" in x for x in bad_res["cv_taste_issues"]))

            # Defect 3: Pluggable VLM Critic pass vs block via mock command
            pass_payload = json.dumps({
                "composition_hierarchy": 8.8,
                "palette_harmony_and_focal_separation": 8.6,
                "lighting_material_integration": 8.5,
                "diegetic_ui_craft": 8.7,
                "character_silhouette_and_motion": 8.4,
                "commercial_polish": 8.6,
                "overall_score": 8.6,
                "fatal_taste_defects": [],
            })
            fail_payload = json.dumps({
                "composition_hierarchy": 6.0,
                "palette_harmony_and_focal_separation": 5.5,
                "lighting_material_integration": 5.0,
                "diegetic_ui_craft": 4.8,
                "character_silhouette_and_motion": 6.2,
                "commercial_polish": 5.4,
                "overall_score": 5.48,
                "fatal_taste_defects": ["cheap_saas_pill_hud", "washed_out_glow_blob"],
            })
            mock_pass_py = root / "mock_vlm_pass.py"
            mock_fail_py = root / "mock_vlm_fail.py"
            mock_pass_py.write_text(f"print({pass_payload!r})\n", encoding="utf-8")
            mock_fail_py.write_text(f"print({fail_payload!r})\n", encoding="utf-8")
            vlm_ok = run_vlm_taste_critic(
                screenshots=[shot_clean],
                art_bible=_make_valid_art_bible(),
                critic_cmd=f"{sys.executable} {mock_pass_py}",
            )
            self.assertTrue(vlm_ok["passed"], f"Mock VLM pass failed: {vlm_ok}")
            vlm_fail = run_vlm_taste_critic(
                screenshots=[shot_clean],
                art_bible=_make_valid_art_bible(),
                critic_cmd=f"{sys.executable} {mock_fail_py}",
            )
            self.assertFalse(vlm_fail["passed"])

    def test_blackbox_anti_cheat_and_dispatcher_agy_cli_dry_run_and_portability(self) -> None:
        """Verify blackbox latency probe has zero arcade.step cheat, dispatcher dry-run works, and zero hardcoded paths remain."""
        bb_text = BLACKBOX_MJS.read_text(encoding="utf-8")
        # Extract probeInputToPixelLatency function body, strip comments, and ensure it NEVER calls arcade.step
        m = re.search(r"async function probeInputToPixelLatency\(page\)\s*\{([\s\S]*?)^\}", bb_text, re.MULTILINE)
        self.assertIsNotNone(m, "probeInputToPixelLatency not found in blackbox_playtest_runner.mjs")
        body_no_comments = re.sub(r"//.*", "", m.group(1))
        self.assertNotIn("arcade.step(", body_no_comments, "probeInputToPixelLatency must NOT call window.arcade.step()")
        self.assertIn("auditUiChromeTaste", bb_text)
        self.assertIn("usedArcadeStepCheat: false", bb_text)

        # Dispatcher --backend agy-cli --dry-run
        with tempfile.TemporaryDirectory() as tmp:
            proj = Path(tmp) / "test_game_v42"
            proc = subprocess.run(
                [
                    sys.executable,
                    str(DISPATCHER_PY),
                    "--project-root",
                    str(proj),
                    "--project-tag",
                    "TestV42",
                    "--genre",
                    "platformer_action",
                    "--backend",
                    "agy-cli",
                    "--wave",
                    "all",
                    "--game-prompt",
                    "横版动作恶魔城测试项目",
                    "--dry-run",
                ],
                capture_output=True,
                text=True,
                check=True,
            )
            out_obj = json.loads(proc.stdout.strip().splitlines()[-1])
            self.assertEqual(out_obj["status"], "LUDUS_V43_DISPATCHED")
            self.assertEqual(out_obj["backend"], "agy-cli")
            self.assertEqual(out_obj["executor_model"], "gemini-4-neon-high")
            self.assertEqual(out_obj["reviewer_model"], "gemini-4-carbon-high")

            manifest = json.loads((proj / "orchestration_manifest.json").read_text(encoding="utf-8"))
            self.assertIn(manifest["schema"], ("ludus.multi_agent_orchestration.v4.3", "ludus.multi_agent_orchestration.v4.5"))
            self.assertEqual(manifest["dispatch_backend"], "agy-cli")
            tracks = {a["track"]: a for a in manifest["agents"]}
            self.assertIn("wave1_toy_mechanics", tracks)
            self.assertIn("wave2_art_foundry", tracks)
            self.assertIn("wave2_stage_integrator", tracks)
            self.assertIn("wave2_carbon_audit", tracks)
            self.assertEqual(tracks["wave1_toy_mechanics"]["model"], "gemini-4-neon-high")
            self.assertEqual(tracks["wave2_carbon_audit"]["model"], "gemini-4-carbon-high")
            self.assertEqual(tracks["wave2_carbon_audit"]["wave"], 3)

            w1_prompt = (proj / "tracks" / "wave1_toy_mechanics" / "PROMPT.md").read_text(encoding="utf-8")
            w2_art_prompt = (proj / "tracks" / "wave2_art_foundry" / "PROMPT.md").read_text(encoding="utf-8")
            carbon_prompt = (proj / "tracks" / "wave2_carbon_audit" / "PROMPT.md").read_text(encoding="utf-8")
            self.assertIn("game_feel_live_probe.py", w1_prompt)
            self.assertIn("ART_BIBLE.json", w2_art_prompt)
            self.assertIn("carbon_blind_review.json", carbon_prompt)
            self.assertNotIn("/Users/lincoln.law", json.dumps(manifest))

        # Verify ZERO hardcoded /Users/lincoln.law or /Volumes/ORICO across all code/config/docs in design_v2/
        leaks = []
        for p in sorted(DESIGN_V2_DIR.rglob("*")):
            if not p.is_file() or "__pycache__" in p.parts:
                continue
            if p.suffix.lower() not in {".py", ".mjs", ".js", ".json", ".md"}:
                continue
            # Exempt audit reports & historical migration notes mentioning removed legacy paths
            if p.name in {
                "test_ludus_v42_gates.py",
                "08_LUDUS_HARNESS_V42_ART_TASTE_AND_LIVE_FEEL.md",
            } or "AUDIT_REPORT" in p.name.upper():
                continue
            txt = p.read_text(encoding="utf-8", errors="ignore")
            if "/Users/lincoln.law" in txt or "/Volumes/ORICO" in txt:
                leaks.append(str(p.relative_to(REPO_ROOT)))
        self.assertEqual(leaks, [], f"Found residual hardcoded machine paths in design_v2/: {leaks}")


if __name__ == "__main__":
    unittest.main(verbosity=2)
