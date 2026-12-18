#!/usr/bin/env python3
"""
LUDUS-HARNESS v6.0 — Comprehensive Regression Suite for the 10-Book Distillation & OpenSprite/Force Upgrades.
Tests every new universal runtime kit (via Node.js) and every new/upgraded Python verifier gate
with both positive (clean commercial craft) and negative (defect-catching) fixtures.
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
DESIGN_V2_DIR = VERIFIERS_DIR.parent
RUNTIME_DIR = DESIGN_V2_DIR / "runtime"
STYLE_DIR = DESIGN_V2_DIR / "style_archetypes"

for p in (str(VERIFIERS_DIR), str(STYLE_DIR)):
    if p not in sys.path:
        sys.path.insert(0, p)

from ai_and_arch_gate import audit_ai_and_arch_static, audit_sim_trace_fairness
from art_direction_v5_gate import audit_art_direction_v5
from balance_and_level_gate import (
    audit_intransitive_payoff_matrix,
    audit_level_architecture,
    audit_transitive_cost_curve,
)
from composition_and_silhouette_gate import (
    audit_framed_ink_composition,
    audit_sprite_force_and_silhouette,
)
from north_star_fidelity_gate import audit_integer_pixel_grid
from oklch_palette_engine import (
    audit_lighting_and_shadow_physics,
    audit_screenshot_gamut_mask,
    build_gamut_mask_from_bible,
)
from style_archetype_loader import (
    compile_character_spritesheet_prompt,
    compile_north_star_style_frame_prompt,
    load_style_archetype,
)
from vfx_and_style_gate import audit_vfx_and_style_craft


class TestLudusV60RuntimeKits(unittest.TestCase):
    def test_all_v60_js_runtime_kits_behavior_in_node(self) -> None:
        script = f"""
        const assert = require('assert');
        const living = require({json.dumps(str(RUNTIME_DIR / "ludus_living_character_kit.js"))});
        const feel = require({json.dumps(str(RUNTIME_DIR / "ludus_game_feel_kit.js"))});
        const light = require({json.dumps(str(RUNTIME_DIR / "ludus_diorama_lighting_kit.js"))});
        const core = require({json.dumps(str(RUNTIME_DIR / "ludus_engine_core_kit.js"))});
        const ai = require({json.dumps(str(RUNTIME_DIR / "ludus_ai_steering_kit.js"))});
        const econ = require({json.dumps(str(RUNTIME_DIR / "ludus_economy_balance_kit.js"))});
        const onb = require({json.dumps(str(RUNTIME_DIR / "ludus_onboarding_kit.js"))});

        // 1. Volume-preserving squash & stretch (Disney flour-sack law: scaleX * scaleY === 1.0)
        const sq = living.createVolumeSquashSpring();
        sq.impulse(0.28);
        for (let i = 0; i < 20; i++) {{
          const s = sq.step(1/60);
          assert(Math.abs(s.scaleX * s.scaleY - 1.0) < 1e-6, 'Volume drift in LivingKit');
        }}
        const actor = {{}};
        feel.triggerActorHitReaction(actor, 0, 'heavy');
        for (let i = 0; i < 20; i++) {{
          const hr = feel.stepActorHitReaction(actor, 1/60);
          assert(Math.abs(hr.scaleX * hr.scaleY - 1.0) < 1e-6, 'Volume drift in GameFeelKit');
        }}

        // 2. 2-Bone IK, Hysteresis Foot Lock, Monotone Hermite, Arc & Action Envelope
        const ik = living.solveTwoBoneIK(0, 0, 60, 40, 50, 50, 1);
        assert(Math.abs(Math.hypot(ik.jointX, ik.jointY) - 50) < 1e-3);
        assert(Math.abs(Math.hypot(ik.endX - ik.jointX, ik.endY - ik.jointY) - 50) < 1e-3);
        const foot = living.createFootContactLock({{ confirmMs: 50 }});
        let fRes = foot.step(10, 100, 100, 100, 1/60, 0, true);
        assert(!fRes.locked);
        fRes = foot.step(10, 100, 100, 100, 1/60, 16, true);
        assert(!fRes.locked);
        fRes = foot.step(10, 100, 100, 100, 1/60, 80, true);
        assert(fRes.locked, 'Foot should lock after confirmMs hysteresis');
        const hMid = living.interpolateMonotoneHermite(0, 0, 10, 10, 0.5, false);
        assert(hMid >= 0 && hMid <= 10, 'Monotone Hermite must not overshoot');
        const arc = living.sampleArc({{x:0,y:0}}, {{x:100,y:0}}, 0.5, {{ arcHeight: 30, bendDir: -1 }});
        assert(Math.abs(arc.y) > 5, 'Arc midpoint must curve off straight line');
        const env = living.createActionEnvelope({{ anticipationF: 4, actionF: 4, followThroughF: 4, settleF: 4 }});
        env.trigger();
        assert.strictEqual(env.step(1/60).phase, 'anticipation');

        // 3. Gurney 3-system lighting palette & aerial perspective
        const pal = light.computeShadowPaletteFromKey('#FFF1D6', '#5D7CA6', '#B59B78');
        assert.notStrictEqual(pal.castShadowHex, '#000000');
        const farDark = light.applyAtmosphericDepthColor([20, 22, 26], 0.85, {{ mode: 'aerial' }});
        assert(farDark[2] > 80, 'Aerial perspective must lift darks toward sky blue');
        const uw = light.applyAtmosphericDepthColor([220, 180, 160], 0.8, {{ mode: 'underwater' }});
        assert(uw[0] < uw[2], 'Underwater depth must absorb red faster than blue');

        // 4. Nystrom Engine Core: FixedStep, Pool, SpatialGrid, StateStack, EventQueue, CommandBuffer, TypeRegistry
        let fixedTicks = 0;
        const loop = core.createFixedStepLoop({{ fixedDt: 1/60, maxSubSteps: 4, onFixedStep: () => fixedTicks++ }});
        loop.tick(0);
        loop.tick(500); // huge 500ms tab-switch spike clamped by maxFrameDt & maxSubSteps!
        assert(fixedTicks <= 4 && fixedTicks >= 1, 'Anti-spiral guard failed');

        const pool = core.createObjectPool(3, () => ({{ v: 0 }}), (o) => {{ o.v = 0; }}, {{ overflow: 'evictOldest' }});
        pool.acquire(o => o.v = 1); pool.acquire(o => o.v = 2); pool.acquire(o => o.v = 3);
        pool.acquire(o => o.v = 4); // evicts 1
        assert.strictEqual(pool.activeCount(), 3);

        const grid = core.createSpatialGrid({{ width: 320, height: 320, cellSize: 64 }});
        grid.insert(1, 50, 50); grid.insert(2, 60, 55); grid.insert(3, 280, 280);
        const pairs = [];
        grid.forEachPair(40, (a, b) => pairs.push([a, b]));
        assert.strictEqual(pairs.length, 1, 'Half-neighbor dedup must visit pair exactly once');

        const sm = core.createStateStack({{ play: {{}}, pause: {{}} }}, 'play');
        sm.push('pause');
        assert.strictEqual(sm.current(), 'pause');
        sm.pop();
        assert.strictEqual(sm.current(), 'play');

        const eq = core.createEventQueue({{ capacity: 16 }});
        eq.enqueue('hit', {{ dmg: 10 }}, (a, b) => ({{ dmg: a.dmg + b.dmg }}));
        eq.enqueue('hit', {{ dmg: 15 }}, (a, b) => ({{ dmg: a.dmg + b.dmg }}));
        assert.strictEqual(eq.size(), 1, 'Same-frame coalescing failed');
        let sumDmg = 0;
        eq.drain((ev) => sumDmg += ev.payload.dmg);
        assert.strictEqual(sumDmg, 25);

        const cmd = core.createCommandBuffer({{ bufferFrames: 6, coyoteFrames: 5, bindings: {{ jump: ['Space'] }} }});
        cmd.setGrounded(true);
        cmd.press(cmd.resolveKey('Space'));
        assert(cmd.canCoyoteJump() && cmd.consumeBuffered('jump'));

        const reg = core.createTypeRegistry({{
          base: {{ hp: 100, speed: 50 }},
          elite: {{ extends: 'base', hp: 220 }},
        }});
        assert.strictEqual(reg.get('elite').speed, 50);
        assert.strictEqual(reg.get('elite').hp, 220);

        // 5. Millington AI Steering, Fair Perception, Fair Attack Cycle, Tactical Coordinator & Utility
        const sep = ai.Steering.separation({{ x: 0, y: 0 }}, [{{ x: 10, y: 0 }}], {{ radius: 50 }});
        assert(sep.ax < 0, 'Separation must push away from neighbor');
        const sensor = ai.createPerceptionSensor({{ sightRange: 200, reactionDelaySec: 0.15 }});
        const s0 = sensor.sense(1/60, {{ x: 0, y: 0 }}, {{ x: 80, y: 0 }});
        assert(s0.visible && !s0.aware, 'Must not react on frame 0');
        let sLater = s0;
        for (let i = 0; i < 12; i++) sLater = sensor.sense(1/60, {{ x: 0, y: 0 }}, {{ x: 80, y: 0 }});
        assert(sLater.aware, 'Must become aware after reactionDelaySec');
        const atk = ai.createFairAttackCycle({{ windupSec: 0.3, activeSec: 0.1, recoverySec: 0.2 }});
        atk.trigger(0);
        assert.strictEqual(atk.step(0.05, 0).phase, 'windup');
        const coord = ai.createTacticalCoordinator({{ maxTokens: 1 }});
        assert(coord.requestToken('e1') && !coord.requestToken('e2'));

        // 6. Machinations Economy Graph + Kishotenketsu Director
        const g = econ.createEconomyGraph({{
          pools: {{ gold: {{ init: 100 }}, power: {{ init: 0 }} }},
          nodes: [
            {{ id: 'tax', type: 'drain', source: 'gold', rate: 0, dynamicFriction: {{ refPool: 'gold', coeff: 0.1 }}, auto: true, interval: 1 }},
            {{ id: 'upg', type: 'converter', inPool: 'gold', inRate: 20, outPool: 'power', outRate: 10, stoppingDecay: 0.5 }},
          ],
          rubberBand: {{ enabled: true, maxBoost: 0.3, decayByProgress: true }},
        }});
        g.fire('upg'); const p1 = g.getPool('power');
        g.fire('upg'); const p2 = g.getPool('power') - p1;
        assert(p2 < p1, 'Stopping decay must enforce diminishing returns');
        assert(g.computeRubberBandBoost(0.8, 0.1) > g.computeRubberBandBoost(0.8, 0.9));
        g.step(1);
        assert(g.getTelemetry().ticks === 1);

        const kDir = onb.createKishotenketsuDirector();
        kDir.registerSkillGate('ki', (w) => w.jumped);
        assert.strictEqual(kDir.evaluate({{ jumped: false }}).beat, 'safe_intro');
        assert.strictEqual(kDir.evaluate({{ jumped: true }}).beat, 'escalate');

        // 7. v6.1 Skeletal 2D Puppet Runtime + Chiaroscuro + PersonalSpace Separation
        const skel = require({json.dumps(str(RUNTIME_DIR / "ludus_skeletal_2d_kit.js"))});
        const mockBundle = {{
          width: 100, height: 200,
          bounds: {{ l: 10, r: 90, t: 10, b: 195, w: 80, h: 185, cx: 50 }},
          joints: Array.from({{ length: 19 }}, (_, i) => ({{ name: i === 10 ? 'RightHand' : 'J' + i, x: 50 + (i % 3) * 8, y: 40 + i * 7, parent: 0 }})),
          parts: {{ torso: {{ pivot_joint_index: 0, width: 40, height: 60, pivot_local_x: 20, pivot_local_y: 30 }} }},
        }};
        const pup = skel.createSkeletalPuppet(mockBundle, {{ stanceMode: 'side_3_4' }});
        pup.setState('attack', 0.4);
        pup.step(0.1);
        const sock = pup.getPartSocketWorld('right_arm', 'RightHand', 400, 560, 200, 1);
        assert(Number.isFinite(sock.x) && Number.isFinite(sock.y) && Number.isFinite(sock.rot));
        const ps = ai.Steering.keepPersonalSpace({{ x: 100, y: 0 }}, {{ x: 140, y: 0 }}, 120, 800);
        assert(ps.ax < 0, 'keepPersonalSpace must push enemy away when closer than minDist');
        console.log('ALL_V60_RUNTIME_OK');
        """
        res = subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True)
        self.assertIn("ALL_V60_RUNTIME_OK", res.stdout)


class TestLudusV60ColorCompositionAndPixelGates(unittest.TestCase):
    def test_gurney_gamut_mask_and_shadow_physics(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            tdp = Path(td)
            # 1. Restrained warm-key / cool-shadow image
            good = np.zeros((180, 320, 3), dtype=np.uint8)
            good[:, :160] = [44, 62, 92]     # cool chromatic indigo shadow (NOT #000000!)
            good[:, 160:] = [232, 206, 162]  # warm sunlit cream
            p_good = tdp / "good.png"
            Image.fromarray(good, "RGB").save(p_good)

            bible = load_style_archetype("bad_north_sunlit_diorama")
            gmask = build_gamut_mask_from_bible(bible)
            g_res = audit_screenshot_gamut_mask(p_good, gamut_mask=gmask)
            self.assertFalse(g_res["rainbow_soup_detected"])
            l_res = audit_lighting_and_shadow_physics(p_good)
            self.assertEqual(l_res["temp_polarity"], "warm_key_cool_shadow")
            self.assertTrue(l_res["has_chromatic_shadows"])
            self.assertTrue(l_res["lighting_physics_ok"])

            # 2. Rainbow soup + clipped pure-black shadow image
            bad = np.zeros((180, 320, 3), dtype=np.uint8)
            hues = [
                [255, 20, 20], [255, 160, 0], [240, 240, 0], [20, 240, 40],
                [0, 230, 230], [30, 60, 255], [220, 20, 240], [255, 40, 150],
            ]
            for i, col in enumerate(hues):
                bad[30:130, i * 40 : (i + 1) * 40] = col
            # Bottom strip pure #000000 black shadows
            bad[130:, :] = [0, 0, 0]
            p_bad = tdp / "bad_rainbow.png"
            Image.fromarray(bad, "RGB").save(p_bad)

            g_bad = audit_screenshot_gamut_mask(p_bad, gamut_mask=gmask)
            self.assertTrue(g_bad["rainbow_soup_detected"])
            self.assertFalse(g_bad["gamut_cohesion_ok"])
            l_bad = audit_lighting_and_shadow_physics(p_bad)
            self.assertGreater(l_bad["clipped_black_shadow_ratio"], 0.42)

    def test_framed_ink_composition_and_silhouette_force_gate(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            tdp = Path(td)
            # Good Framed Ink: dark quiet perimeter, bright dramatic focal clash in active center
            good = np.full((180, 320, 3), [38, 44, 58], dtype=np.uint8)
            good[50:130, 100:220] = [230, 208, 174]
            good[70:115, 145:175] = [30, 24, 34]
            p_good = tdp / "comp_good.png"
            Image.fromarray(good, "RGB").save(p_good)
            r_good = audit_framed_ink_composition(p_good, enforce_strict=True)
            self.assertTrue(r_good["composition_ok"], r_good)
            self.assertGreater(r_good["focal_contrast_concentration_ratio"], 1.5)

            # Bad Framed Ink: muddy mid-gray soup everywhere
            mud = np.full((180, 320, 3), [128, 126, 124], dtype=np.uint8)
            p_mud = tdp / "comp_mud.png"
            Image.fromarray(mud, "RGB").save(p_mud)
            r_mud = audit_framed_ink_composition(p_mud, enforce_strict=True)
            self.assertFalse(r_mud["composition_ok"])
            self.assertTrue(r_mud["muddy_midtone_collapse"])

        # Silhouette Force check: blobby symmetrical circle MUST fail; asymmetric lunging figure MUST pass!
        blob = Image.new("RGBA", (128, 128), (0, 0, 0, 0))
        ImageDraw.Draw(blob).ellipse((24, 24, 104, 104), fill=(220, 80, 60, 255))
        r_blob = audit_sprite_force_and_silhouette(blob, pose_kind="attack")
        self.assertFalse(r_blob["silhouette_ok"])
        self.assertGreater(r_blob["solidity"], 0.92)
        self.assertGreater(r_blob["mirror_iou"], 0.90)

        lunge = Image.new("RGBA", (160, 160), (0, 0, 0, 0))
        d = ImageDraw.Draw(lunge)
        d.polygon([(35, 145), (58, 92), (96, 52), (148, 42), (144, 58), (94, 72), (112, 145), (92, 145), (76, 98), (52, 145)], fill=(220, 80, 60, 255))
        r_lunge = audit_sprite_force_and_silhouette(lunge, pose_kind="attack")
        self.assertTrue(r_lunge["silhouette_ok"], r_lunge)
        self.assertLess(r_lunge["mirror_iou"], 0.75)

    def test_pixel_logic_native_buffer_and_track_c_vfx_exemption(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            tdp = Path(td)
            # Clean 4x integer pixel buffer with 2x2 harsh checkerboard dithering
            native = np.full((45, 80, 3), [36, 52, 66], dtype=np.uint8)
            for y in range(10, 35):
                for x in range(10, 50):
                    native[y, x] = [240, 230, 200] if (x + y) % 2 == 0 else [28, 34, 48]
            up = np.repeat(np.repeat(native, 4, axis=0), 4, axis=1)
            p_pix = tdp / "dither_pix.png"
            Image.fromarray(up, "RGB").save(p_pix)
            px_res = audit_integer_pixel_grid(p_pix, scale=4)
            self.assertEqual(px_res["mixel_ratio"], 0.0)
            self.assertGreater(px_res["high_contrast_dither_ratio"], 0.05)

            # Verify Track C (`integer_grid_pixel`) is exempt from blurry `lighter` glow in VFX-V44-01
            (tdp / "ART_BIBLE.json").write_text(json.dumps({"visual_medium_track": "integer_grid_pixel"}), encoding="utf-8")
            src = tdp / "game.js"
            src.write_text("ctx.imageSmoothingEnabled = false; ctx.fillRect(0, 0, 16, 16);", encoding="utf-8")
            vfx_res = audit_vfx_and_style_craft([src], project_root=tdp, genre="platformer_action")
            self.assertTrue(vfx_res["vfx_style_ok"], vfx_res)

            # Verify Track C static hygiene catches shadowBlur / missing imageSmoothingEnabled=false
            bad_src = tdp / "bad_pix.js"
            bad_src.write_text("ctx.shadowBlur = 12; ctx.createRadialGradient(0,0,1,0,0,20);", encoding="utf-8")
            art_res = audit_art_direction_v5([bad_src], project_root=tdp, enforce_v5_strict=True)
            self.assertTrue(art_res["pixel_missing_smoothing_off"])
            self.assertTrue(art_res["pixel_blurry_api_used"])

            # Verify prompt compilers inject Gurney, Framed Ink & Force clauses
            arch = load_style_archetype("modern_integer_pixel")
            ns_prompt = compile_north_star_style_frame_prompt(arch, "Tactical Grid", "Isometric shrine duel")
            self.assertIn("GAMUT MASK", ns_prompt)
            self.assertIn("FRAMED INK", ns_prompt)
            char_prompt = compile_character_spritesheet_prompt(arch, "Samurai")
            self.assertIn("FORCE & SOLID DRAWING", char_prompt)
            self.assertIn("PIXEL LOGIC", char_prompt)


class TestLudusV60BalanceLevelAndAiGates(unittest.TestCase):
    def test_transitive_cost_curve_and_intransitive_rps_matrix(self) -> None:
        # Balanced transitive curve
        balanced_items = [
            {"id": "scout", "cost": 100, "benefits": {"hp": 50, "dps": 10}},
            {"id": "knight", "cost": 200, "benefits": {"hp": 110, "dps": 18}},
            {"id": "titan", "cost": 300, "benefits": {"hp": 160, "dps": 28}},
        ]
        res_ok = audit_transitive_cost_curve(balanced_items, {"hp": 1.0, "dps": 5.0})
        self.assertTrue(res_ok["transitive_ok"], res_ok)

        # OP outlier item must be caught!
        broken_items = balanced_items + [
            {"id": "broken_god_tower", "cost": 100, "benefits": {"hp": 180, "dps": 40}},
        ]
        res_bad = audit_transitive_cost_curve(broken_items, {"hp": 1.0, "dps": 5.0})
        self.assertFalse(res_bad["transitive_ok"])
        self.assertEqual(res_bad["op_outliers"][0]["id"], "broken_god_tower")

        # Classic balanced RPS passes with 3-cycle Yomi & high entropy
        rps_ok = audit_intransitive_payoff_matrix(
            ["Strike", "Throw", "Block"],
            [[0, 1, -1], [-1, 0, 1], [1, -1, 0]],
        )
        self.assertTrue(rps_ok["intransitive_ok"], rps_ok)
        self.assertTrue(rps_ok["has_3_cycle_yomi"])
        self.assertGreater(rps_ok["entropy_norm"], 0.95)

        # Strictly dominated strategy fails!
        rps_bad = audit_intransitive_payoff_matrix(
            ["GodMove", "WeakA", "WeakB"],
            [[0, 1, 1], [-1, 0, 0.2], [-1, -0.2, 0]],
        )
        self.assertFalse(rps_bad["intransitive_ok"])
        self.assertIn("WeakA", rps_bad["dominated_strategies"])

    def test_level_architecture_gate(self) -> None:
        good_topo = {
            "avatar_unit": 32,
            "viewport_w": 1280,
            "max_jump_dist": 180,
            "rooms": [
                {"id": "r0", "width": 160, "kind": "start", "hazard_density": 0.1},
                {"id": "r1", "width": 72, "kind": "threshold", "hazard_density": 0.2},
                {"id": "r2", "width": 480, "kind": "combat", "hazard_density": 0.7, "refuge_ratio": 0.30},
                {"id": "r3", "width": 200, "kind": "vault", "hazard_density": 0.3, "reward_tag": "relic_chest"},
            ],
            "edges": [["r0", "r1"], ["r1", "r2"], ["r2", "r3"], ["r0", "r2"]],
            "visual_sightlines": [["r0", "r2"]],
            "gaps": [110, 145],
        }
        res_ok = audit_level_architecture(good_topo)
        self.assertTrue(res_ok["level_arch_ok"], res_ok)
        self.assertTrue(res_ok["has_arrival_contrast"])
        self.assertGreaterEqual(res_ok["cyclomatic_complexity"], 1)

        bad_topo = {
            "avatar_unit": 32,
            "viewport_w": 1280,
            "max_jump_dist": 150,
            "rooms": [
                {"id": "r0", "width": 400, "kind": "combat", "hazard_density": 0.95, "refuge_ratio": 0.02},
                {"id": "r1", "width": 400, "kind": "combat", "hazard_density": 1.0, "refuge_ratio": 0.05},
            ],
            "edges": [["r0", "r1"]],
            "gaps": [240],
        }
        res_bad = audit_level_architecture(bad_topo)
        self.assertFalse(res_bad["level_arch_ok"])
        self.assertTrue(any("BLIND" in x for x in res_bad["issues"]))
        self.assertTrue(any("NO_SAFE_SANDBOX" in x for x in res_bad["issues"]))
        self.assertTrue(any("PROSPECT_REFUGE" in x for x in res_bad["issues"]))

    def test_ai_and_arch_gate(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            bad = Path(td) / "spaghetti.js"
            bad.write_text(
                """
                function loop(ts) { requestAnimationFrame(loop); updateEnemy(ts - last); }
                function updateEnemy(dt) {
                  if (p.isJumping && !p.isDucking && !p.isAttacking && !p.isGuarding && !p.isDashing) {
                    enemy.hp -= 1;
                  }
                }
                """,
                encoding="utf-8",
            )
            res_bad = audit_ai_and_arch_static([bad], genre="platformer_action", enforce_strict=True)
            self.assertFalse(res_bad["arch_ai_ok"])
            self.assertTrue(any("ARCH_LOOP_UNCLAMPED_DT" in x for x in res_bad["issues"]))
            self.assertTrue(any("AI_FAIR_MISSING_TELEGRAPH" in x for x in res_bad["issues"]))
            self.assertTrue(any("AI_STATE_BOOLEAN_SPAGHETTI" in x for x in res_bad["issues"]))

        # Dynamic trace fairness: clumped enemies + 0-frame windup + frame-0 psychic AI
        bad_frames = [
            {
                "enemies": [{"x": 100, "y": 100, "r": 20}, {"x": 102, "y": 101, "r": 20}, {"x": 104, "y": 99, "r": 20}],
                "attack_windup_frames": [0],
                "ai_reaction_latencies": [0, 1, 0],
            }
        ]
        tr_bad = audit_sim_trace_fairness(bad_frames)
        self.assertFalse(tr_bad["trace_fairness_ok"])
        self.assertEqual(len(tr_bad["issues"]), 3)

    def test_v61_opensprite_autorig_foundry_and_triangulation_auditor(self) -> None:
        foundry_dir = str(DESIGN_V2_DIR / "foundry")
        if foundry_dir not in sys.path:
            sys.path.insert(0, foundry_dir)
        from opensprite_autorig_foundry import autorig_single_character
        from ludus_v6_triangulation_audit import render_markdown_report, run_v6_triangulation_audit

        with tempfile.TemporaryDirectory() as td:
            tdp = Path(td)
            # Draw clean synthetic A-pose humanoid on transparent RGBA
            im = Image.new("RGBA", (180, 260), (0, 0, 0, 0))
            d = ImageDraw.Draw(im)
            d.ellipse((74, 18, 106, 52), fill=(220, 190, 160, 255))          # Head
            d.rectangle((84, 50, 96, 62), fill=(220, 190, 160, 255))         # Neck
            d.rectangle((66, 62, 114, 148), fill=(40, 60, 95, 255))          # Torso
            d.polygon([(66, 68), (58, 84), (24, 134), (36, 142), (68, 92)], fill=(50, 75, 115, 255))   # Left arm
            d.polygon([(114, 68), (122, 84), (156, 134), (144, 142), (112, 92)], fill=(50, 75, 115, 255))  # Right arm
            d.polygon([(68, 146), (84, 146), (76, 248), (58, 248)], fill=(210, 195, 165, 255))         # Left leg
            d.polygon([(96, 146), (112, 146), (122, 248), (104, 248)], fill=(210, 195, 165, 255))      # Right leg
            raw_path = tdp / "hero_apose.png"
            im.save(raw_path)

            res = autorig_single_character(raw_path, prefix="hero", out_dir=tdp / "rigs", chroma_key=False, target_height=240)
            self.assertTrue(res["ok"])
            self.assertEqual(res["joints_count"], 19)
            self.assertEqual(len(res["parts_segmented"]), 6)
            obone = json.loads(Path(res["obone_path"]).read_text(encoding="utf-8"))
            self.assertEqual(obone["format"], "openbone")
            self.assertGreaterEqual(len(obone["skeleton"]["bones"]), 7)

            # Verify single-command triangulation auditor runs end-to-end cleanly
            (tdp / "dist").mkdir()
            (tdp / "dist" / "index.html").write_text(
                "<script>LudusEngineCoreKit.createFixedStepLoop({}); LudusSkeletal2DKit.createSkeletalPuppet({});</script>",
                encoding="utf-8",
            )
            audit = run_v6_triangulation_audit(tdp, genre="platformer_action", round_num=1, enforce_strict=False)
            self.assertEqual(audit["pillars_total"], 6)
            self.assertIn("23-Book Triangulation Audit", render_markdown_report(audit))

    def test_v62_hd2d_godot_gate_pass_and_defect_blocks(self) -> None:
        from hd2d_godot_gate import audit_hd2d_godot_project

        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            gdir = root / "godot_project"
            (gdir / "scripts").mkdir(parents=True)
            (root / "docs").mkdir()
            for fn in ("PROJECT_SPEC.md", "ASSET_MANIFEST.md", "MILESTONES.md", "PROGRESS_LOG.md"):
                (root / "docs" / fn).write_text("# doc\n", encoding="utf-8")

            # Clean HD-2D Godot project passes strict gate
            (gdir / "project.godot").write_text(
                'config_version=5\n[rendering]\ntextures/canvas_textures/default_texture_filter=0\n'
                '[input]\nmove_up={"events":[InputEventJoypadMotion]}\n',
                encoding="utf-8",
            )
            (gdir / "scripts" / "hd2d_rig.gd").write_text(
                """
                var pitch_degrees := -29.0
                var default_fov := 24.5
                func setup():
                  mat.roughness = 0.96
                  lens.dof_blur_near_enabled = true
                  lens.dof_blur_far_enabled = true
                  var focal_override = Vector3.ZERO
                  var roof_dissolve = 0.45
                  var boost_level = 0
                  var shield = 5
                  var revealed_weaknesses = []
                  var footstep_surface = "stone_wood_grass"
                  var f = FileAccess.open("user://save_0.json", FileAccess.WRITE)
                """,
                encoding="utf-8",
            )
            ok_res = audit_hd2d_godot_project(root, enforce_strict=True)
            self.assertTrue(ok_res["hd2d_godot_ok"], ok_res)

            # Bad project: clay SphereMesh tree + steep -56 pitch + missing nearest filter -> MUST FAIL!
            bad_root = Path(td) / "bad"
            (bad_root / "scripts").mkdir(parents=True)
            (bad_root / "project.godot").write_text("config_version=5\n", encoding="utf-8")
            (bad_root / "scripts" / "bad.gd").write_text(
                "var pitch_degrees := -56.0\nvar tree_canopy = SphereMesh.new()\n",
                encoding="utf-8",
            )
            bad_res = audit_hd2d_godot_project(bad_root, enforce_strict=True)
            self.assertFalse(bad_res["hd2d_godot_ok"])
            self.assertTrue(bad_res["clay_sphere_tree_detected"])
            self.assertTrue(any("HD2D_CAM_PITCH_OUT_OF_RANGE" in x for x in bad_res["issues"]))


if __name__ == "__main__":
    unittest.main()
