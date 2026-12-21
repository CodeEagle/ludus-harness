#!/usr/bin/env python3
"""
LUDUS-HARNESS v7.0 — Cinematic 2.5D Pixel-PBR Action Regression Suite (Positive & Negative Pairs).

Covers:
1. M-FREEZE behavioral reflection across `ludus_skeletal_2d_kit.js`, `ludus_living_character_kit.js`,
   and `ludus_action_timeline_kit.js` (verifying `step(0)` / `step(-dt)` strictly freezes state, plus
   `ActionEnvelope` default `anticipationF === 2`).
2. `sprite_normal_baker.py` OpenGL Y-up vs DirectX Y-down sign inversion proof.
3. `cinematic_25d_pixel_noir.json` style archetype contract & dual-band `roughness_bands` validation,
   plus `platformer_action.json` `combat_fairness` contract check.
4. `ludus_action_timeline_kit.js` input buffering, cancel-window/hit-confirm routing & exact integer
   error-amortized `warpedRootDelta`.
5. `ludus_combat_fairness_kit.js` concurrent token budget, 1.4x back-attack telegraph dilation, active
   separation audit, and `C-BOT` bidirectional causality (15f zero-damage PASS / 24f damaged PASS,
   plus unfair 10f & zero-ceiling negative rejections).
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
FOUNDRY_DIR = DESIGN_V2_DIR / "foundry"
STYLE_DIR = DESIGN_V2_DIR / "style_archetypes"
GENRES_DIR = DESIGN_V2_DIR / "genres"

for p in (str(VERIFIERS_DIR), str(FOUNDRY_DIR), str(STYLE_DIR)):
    if p not in sys.path:
        sys.path.insert(0, p)

from sprite_normal_baker import bake_sprite_normal_map
from style_archetype_loader import load_style_archetype


def _audit_roughness_samples(samples: np.ndarray, bands: list[dict]) -> dict:
    """Generic roughness-band compliance check against style archetype `roughness_bands`."""
    total = max(1, samples.size)
    issues = []
    band_shares = []
    for idx, band in enumerate(bands):
        lo, hi = float(band["range"][0]), float(band["range"][1])
        share = float(np.sum((samples >= lo) & (samples <= hi))) / float(total)
        band_shares.append({"band": idx, "range": [lo, hi], "share": round(share, 4)})
        if "min_share" in band and share < float(band["min_share"]):
            issues.append(f"ROUGHNESS_BAND_{idx}_UNDER_MIN: {share:.3f} < {band['min_share']}")
        if "max_share" in band and share > float(band["max_share"]):
            issues.append(f"ROUGHNESS_BAND_{idx}_OVER_MAX: {share:.3f} > {band['max_share']}")
    return {"ok": len(issues) == 0, "band_shares": band_shares, "issues": issues}


class TestLudusV70Cinematic25D(unittest.TestCase):
    def test_m_freeze_hitstop_zero_dt_behavioral_reflection(self) -> None:
        script = f"""
        const assert = require('assert');
        const skel = require({json.dumps(str(RUNTIME_DIR / "ludus_skeletal_2d_kit.js"))});
        const living = require({json.dumps(str(RUNTIME_DIR / "ludus_living_character_kit.js"))});
        const timeline = require({json.dumps(str(RUNTIME_DIR / "ludus_action_timeline_kit.js"))});

        // 1. Skeletal 2D Puppet freeze test
        const mockBundle = {{
          width: 100, height: 200,
          bounds: {{ l: 10, r: 90, t: 10, b: 195, w: 80, h: 185, cx: 50 }},
          joints: Array.from({{ length: 19 }}, (_, i) => ({{ name: i === 10 ? 'RightHand' : 'J' + i, x: 50 + (i % 3) * 8, y: 40 + i * 7, parent: 0 }})),
          parts: {{ torso: {{ pivot_joint_index: 0, width: 40, height: 60, pivot_local_x: 20, pivot_local_y: 30 }} }},
        }};
        const pup = skel.createSkeletalPuppet(mockBundle, {{ stanceMode: 'side_3_4' }});
        pup.setState('attack', 0.4);
        for (let i = 0; i < 10; i++) pup.step(1 / 60);
        const pupBefore = JSON.stringify(pup.getState());
        for (let i = 0; i < 5; i++) {{
          const retZero = pup.step(0);
          assert.strictEqual(JSON.stringify(retZero), pupBefore, 'SkeletalPuppet must freeze on dt=0');
          const retNeg = pup.step(-0.016);
          assert.strictEqual(JSON.stringify(retNeg), pupBefore, 'SkeletalPuppet must freeze on dt<0');
        }}
        assert.strictEqual(JSON.stringify(pup.getState()), pupBefore, 'SkeletalPuppet mutated during hitstop');
        // Positive counter-check: dt > 0 advances state
        pup.step(1 / 60);
        assert.notStrictEqual(JSON.stringify(pup.getState()), pupBefore, 'SkeletalPuppet must advance when dt > 0');

        // 2. Living Character Kit freeze tests across ALL stateful steppers
        const actor = living.createLivingActor({{ initialPose: 'idle' }});
        actor.setPose('attack', {{ leanVel: 140, squash: -0.22, whip: 0.85 }});
        for (let i = 0; i < 10; i++) actor.step(1 / 60, {{ targetLean: 12 }}, 100 + i * 2, 200, 1);
        const actorBefore = JSON.stringify(actor.getState());
        const ribbonBefore = JSON.stringify(actor.ribbon.nodes);
        for (let i = 0; i < 5; i++) {{
          const snap = actor.step(0, {{ targetLean: -40 }}, 999, 999, -1);
          assert.strictEqual(JSON.stringify(snap), actorBefore, 'LivingActor must freeze on dt=0');
          actor.step(-1 / 60, {{ targetLean: -40 }}, 999, 999, -1);
        }}
        assert.strictEqual(JSON.stringify(actor.getState()), actorBefore, 'LivingActor mutated on dt<=0');
        assert.strictEqual(JSON.stringify(actor.ribbon.nodes), ribbonBefore, 'Verlet ribbon mutated on dt<=0');
        actor.step(1 / 60, {{ targetLean: 12 }}, 122, 200, 1);
        assert.notStrictEqual(JSON.stringify(actor.getState()), actorBefore, 'LivingActor must advance on dt>0');

        const sq = living.createVolumeSquashSpring();
        sq.impulse(0.28);
        let sqLast = null;
        for (let i = 0; i < 10; i++) sqLast = sq.step(1 / 60);
        const sqBefore = JSON.stringify(sqLast);
        assert.strictEqual(JSON.stringify(sq.step(0)), sqBefore, 'VolumeSquashSpring must freeze on dt=0');
        assert.notStrictEqual(JSON.stringify(sq.step(1 / 60)), sqBefore, 'VolumeSquashSpring must advance on dt>0');

        const sov = living.createSecondOrderValue(3.0, 0.5, 0.0, 0);
        for (let i = 0; i < 10; i++) sov.step(1 / 60, 100);
        const sovBefore = sov.get();
        assert.strictEqual(sov.step(0, 999), sovBefore, 'SecondOrderValue must freeze on dt=0');
        assert.notStrictEqual(sov.step(1 / 60, 100), sovBefore, 'SecondOrderValue must advance on dt>0');

        const foot = living.createFootContactLock({{ confirmMs: 50 }});
        let footSnap = null;
        for (let i = 0; i < 10; i++) footSnap = foot.step(10, 100, 100, 100, 1 / 60, i * 16.67, true);
        const footBefore = JSON.stringify(footSnap);
        assert.strictEqual(JSON.stringify(foot.step(500, 0, 100, 100, 0, 9999, false)), footBefore, 'FootContactLock must freeze on dt=0');

        // Default ActionEnvelope anticipationF MUST be 2 (<= 4f light attack startup contract)
        const env = living.createActionEnvelope();
        env.trigger();
        const envF1 = env.step(1 / 60);
        assert.strictEqual(envF1.phase, 'anticipation', 'Frame 1 should be anticipation');
        const envFrozen = env.step(0);
        assert.strictEqual(JSON.stringify(envFrozen), JSON.stringify(envF1), 'ActionEnvelope must freeze on dt=0');
        const envF2 = env.step(1 / 60);
        assert.strictEqual(envF2.phase, 'action', 'Default anticipationF=2 must enter action on tick 2');

        // 3. Action Timeline freeze test
        const tl = timeline.createActionTimeline({{
          idle: {{ role: 'idle', loop: true, totalTicks: 24 }},
          attack: {{ role: 'attack', startupTicks: 2, activeTicks: 4, recoveryTicks: 10, nextClip: 'idle' }},
        }});
        tl.play('attack');
        for (let i = 0; i < 10; i++) tl.step(1 / 60);
        const tlBefore = JSON.stringify(tl.getState());
        for (let i = 0; i < 5; i++) {{
          const frozenSnap = tl.step(0);
          assert.strictEqual(frozenSnap.frozen, true);
          assert.strictEqual(frozenSnap.tick, JSON.parse(tlBefore).tick, 'Timeline tick must freeze on dt=0');
          assert.strictEqual(frozenSnap.elapsedTicks, JSON.parse(tlBefore).elapsedTicks, 'Timeline elapsedTicks must freeze on dt=0');
        }}
        const tlAfterResume = tl.step(1 / 60);
        assert.strictEqual(tlAfterResume.frozen, false);
        assert.strictEqual(tlAfterResume.tick, JSON.parse(tlBefore).tick + 1, 'Timeline must advance cleanly after hitstop');

        console.log('M_FREEZE_REFLECTION_OK');
        """
        res = subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True)
        self.assertIn("M_FREEZE_REFLECTION_OK", res.stdout)

    def test_sprite_normal_baker_opengl_vs_directx_sign_inversion(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            tdp = Path(td)
            sprite_path = tdp / "pill.png"
            im = Image.new("RGBA", (96, 96), (0, 0, 0, 0))
            ImageDraw.Draw(im).ellipse((16, 16, 80, 80), fill=(110, 140, 175, 255))
            im.save(sprite_path)

            gl_path = tdp / "pill_gl_n.png"
            dx_path = tdp / "pill_dx_n.png"
            gl_meta = bake_sprite_normal_map(sprite_path, gl_path, convention="opengl")
            dx_meta = bake_sprite_normal_map(sprite_path, dx_path, convention="directx")

            self.assertEqual(gl_meta["normal_convention"], "opengl")
            self.assertEqual(dx_meta["normal_convention"], "directx")

            gl_arr = np.array(Image.open(gl_path).convert("RGBA"), dtype=np.float32)
            dx_arr = np.array(Image.open(dx_path).convert("RGBA"), dtype=np.float32)

            fg = gl_arr[:, :, 3] > 200
            ys, _ = np.where(fg)
            y_min, y_max = int(ys.min()), int(ys.max())
            top_band = fg & (np.arange(96)[:, None] < y_min + 12)
            bot_band = fg & (np.arange(96)[:, None] > y_max - 12)

            gl_top_g = float(np.mean(gl_arr[top_band, 1]))
            gl_bot_g = float(np.mean(gl_arr[bot_band, 1]))
            dx_top_g = float(np.mean(dx_arr[top_band, 1]))
            dx_bot_g = float(np.mean(dx_arr[bot_band, 1]))

            # OpenGL Y-up: top edges point +Y (G > 128), bottom edges point -Y (G < 128)
            self.assertGreater(gl_top_g, 140.0, f"OpenGL top G expected > 140, got {gl_top_g}")
            self.assertLess(gl_bot_g, 115.0, f"OpenGL bottom G expected < 115, got {gl_bot_g}")

            # DirectX Y-down: exact opposite sign!
            self.assertLess(dx_top_g, 115.0, f"DirectX top G expected < 115, got {dx_top_g}")
            self.assertGreater(dx_bot_g, 140.0, f"DirectX bottom G expected > 140, got {dx_bot_g}")

            # Exact mutual inversion: G_opengl + G_directx == 255 across entire foreground
            inv_err = float(np.mean(np.abs((gl_arr[fg, 1] + dx_arr[fg, 1]) - 255.0)))
            self.assertLess(inv_err, 1.5, f"Expected exact G-channel inversion around 255, mean error={inv_err}")

            # R (X) and B (Z) channels remain identical
            self.assertLess(float(np.max(np.abs(gl_arr[fg, 0] - dx_arr[fg, 0]))), 1.0)
            self.assertLess(float(np.max(np.abs(gl_arr[fg, 2] - dx_arr[fg, 2]))), 1.0)

            # Negative case: invalid convention rejected
            with self.assertRaises(ValueError):
                bake_sprite_normal_map(sprite_path, tdp / "bad_n.png", convention="vulkan_unknown")

    def test_cinematic_25d_pixel_noir_contract_and_roughness_bands(self) -> None:
        arch = load_style_archetype("cinematic_25d_pixel_noir")
        self.assertEqual(arch["archetype_id"], "cinematic_25d_pixel_noir")
        self.assertEqual(arch["visual_medium_track"], "cinematic_25d_pixel_pbr")
        self.assertEqual(arch["camera"]["texel_density_tpm"], 48)
        self.assertEqual(arch["camera"]["pitch_deg"], -4)
        self.assertEqual(arch["camera"]["fov_deg"], 38.0)

        tech = arch["cinematic_25d_technical_contract"]
        self.assertEqual(tech["normal_convention"], "opengl")
        self.assertEqual(tech["default_texture_filter"], "nearest")
        bands = arch["roughness_bands"]
        self.assertEqual(len(bands), 2)
        self.assertEqual(bands[0]["range"], [0.82, 0.96])
        self.assertEqual(bands[1]["range"], [0.05, 0.22])

        # Positive fixture: 60% matte concrete (0.88) + 18% wet asphalt puddles (0.12) + 22% mid metal (0.45)
        good_r = np.concatenate([
            np.full(600, 0.88, dtype=np.float32),
            np.full(180, 0.12, dtype=np.float32),
            np.full(220, 0.45, dtype=np.float32),
        ])
        good_audit = _audit_roughness_samples(good_r, bands)
        self.assertTrue(good_audit["ok"], good_audit)

        # Negative fixture 1: uniform glossy plastic scene (roughness = 0.40 everywhere -> fails both bands!)
        plastic_r = np.full(1000, 0.40, dtype=np.float32)
        plastic_audit = _audit_roughness_samples(plastic_r, bands)
        self.assertFalse(plastic_audit["ok"])
        self.assertEqual(len(plastic_audit["issues"]), 2)

        # Negative fixture 2: over-wet mirror world (50% puddles > 0.28 max_share -> fails max_share!)
        mirror_r = np.concatenate([
            np.full(500, 0.90, dtype=np.float32),
            np.full(500, 0.10, dtype=np.float32),
        ])
        mirror_audit = _audit_roughness_samples(mirror_r, bands)
        self.assertFalse(mirror_audit["ok"])
        self.assertTrue(any("OVER_MAX" in i for i in mirror_audit["issues"]))

        # Verify platformer_action.json declarative combat_fairness block
        plat = json.loads((GENRES_DIR / "platformer_action.json").read_text(encoding="utf-8"))
        cf = plat["combat_fairness"]
        self.assertEqual(cf["token_budget"], 2)
        self.assertEqual(cf["min_active_separation_frames"], 14)
        self.assertAlmostEqual(cf["back_attack_telegraph_mult"], 1.4, places=3)
        self.assertEqual(cf["reaction_bot_pass_latency_frames"], 15)
        self.assertEqual(cf["reaction_bot_fail_latency_frames"], 24)
        self.assertEqual(cf["max_core_verbs"], 4)

    def test_action_timeline_buffer_cancel_and_integer_warp(self) -> None:
        script = f"""
        const assert = require('assert');
        const {{ createActionTimeline, warpedRootDelta }} = require({json.dumps(str(RUNTIME_DIR / "ludus_action_timeline_kit.js"))});

        const clips = {{
          idle: {{ id: 'idle', role: 'idle', loop: true, totalTicks: 24 }},
          attack: {{
            id: 'attack',
            role: 'attack',
            startupTicks: 2,
            activeTicks: 4,
            recoveryTicks: 10,
            cancelWindows: [
              {{ role: 'dodge', from: 5, to: 15 }},
              {{ role: 'attack', from: 6, to: 15, onHitOnly: true }},
            ],
            nextClip: 'idle',
          }},
          attack2: {{ id: 'attack2', role: 'attack', startupTicks: 2, activeTicks: 3, recoveryTicks: 8, nextClip: 'idle' }},
          dodge: {{
            id: 'dodge',
            role: 'dodge',
            totalTicks: 12,
            invulnWindow: [0, 8],
            rootMotion: {{ dx: 48, dy: 0 }},
            nextClip: 'idle',
          }},
        }};

        // 1. Input buffer fires on exact first legal cancel tick (tick 5)
        const tl = createActionTimeline(clips, {{ bufferTicks: 6, defaultClip: 'idle' }});
        tl.play('attack');
        tl.step(1 / 60); // tick 1 (startup)
        assert.strictEqual(tl.canCancelInto('dodge'), false, 'Cannot cancel into dodge during startup');
        const req = tl.request('dodge', 'dodge');
        assert.strictEqual(req.buffered, true);
        assert.strictEqual(req.immediate, false);

        // Advance through ticks 2, 3, 4 (active, not yet at tick 5)
        tl.step(1 / 60); // tick 2 (hitActive)
        assert.strictEqual(tl.getState().hitActive, true);
        assert.strictEqual(tl.getState().clipId, 'attack');
        tl.step(1 / 60); // tick 3
        tl.step(1 / 60); // tick 4
        assert.strictEqual(tl.getState().clipId, 'attack');
        // Tick 5 hits cancel window -> buffered dodge executes!
        tl.step(1 / 60);
        assert.strictEqual(tl.getState().clipId, 'dodge', 'Buffered dodge must trigger on first legal cancel tick');
        assert.strictEqual(tl.getState().invuln, true, 'Dodge i-frames must be active immediately');

        // 2. Negative case: buffer expires if TTL elapses before cancel window opens
        tl.play('attack');
        tl.request('dodge', 'dodge', {{ bufferTicks: 2 }});
        for (let i = 0; i < 6; i++) tl.step(1 / 60);
        assert.strictEqual(tl.getState().clipId, 'attack', 'Expired buffer must NOT cancel attack');

        // 3. Hit-confirm cancel gating (`onHitOnly: true`)
        tl.play('attack');
        for (let i = 0; i < 6; i++) tl.step(1 / 60); // tick 6
        assert.strictEqual(tl.canCancelInto('attack'), false, 'Hit-only cancel must be blocked before confirmHit()');
        tl.confirmHit();
        assert.strictEqual(tl.canCancelInto('attack'), true, 'Hit-only cancel must unlock after confirmHit()');
        tl.request('attack', 'attack2');
        assert.strictEqual(tl.getState().clipId, 'attack2');

        // 4. Exact integer error-amortized warpedRootDelta (0.0px cumulative drift!)
        const climbClip = {{ totalTicks: 6, rootMotion: {{ dx: 12, dy: -24 }} }};
        const warp = {{ errX: 17, errY: -11, overTicks: 6 }};
        let sumX = 0, sumY = 0, sumWarpX = 0, sumWarpY = 0;
        for (let t = 0; t < 6; t++) {{
          const d = warpedRootDelta(climbClip, t, warp);
          assert(Number.isInteger(d.dx) && Number.isInteger(d.dy), 'Warped root delta must be exact integer');
          assert(Number.isInteger(d.warpDx) && Number.isInteger(d.warpDy), 'Warp component must be exact integer');
          sumX += d.dx;
          sumY += d.dy;
          sumWarpX += d.warpDx;
          sumWarpY += d.warpDy;
        }}
        assert.strictEqual(sumWarpX, 17, 'Warp X sum must equal exact errX (zero drift)');
        assert.strictEqual(sumWarpY, -11, 'Warp Y sum must equal exact errY (zero drift)');
        assert.strictEqual(sumX, 12 + 17, 'Total X root motion must equal base + errX');
        assert.strictEqual(sumY, -24 - 11, 'Total Y root motion must equal base + errY');
        // Outside overTicks window -> warp is strictly 0
        const outside = warpedRootDelta(climbClip, 6, warp);
        assert.strictEqual(outside.warpDx, 0);
        assert.strictEqual(outside.warpDy, 0);

        console.log('ACTION_TIMELINE_OK');
        """
        res = subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True)
        self.assertIn("ACTION_TIMELINE_OK", res.stdout)

    def test_combat_fairness_tokens_back_attack_and_cbot_causality(self) -> None:
        script = f"""
        const assert = require('assert');
        const {{
          createAttackTokenCoordinator,
          runReactionBotAudit,
        }} = require({json.dumps(str(RUNTIME_DIR / "ludus_combat_fairness_kit.js"))});

        // 1. Token budget, separation enforcement & 1.4x back-attack telegraph dilation
        const coord = createAttackTokenCoordinator({{
          tokenBudget: 2,
          minActiveSeparationTicks: 14,
          backAttackTelegraphMult: 1.4,
        }});

        const g1 = coord.requestToken('enforcer_1', {{ cost: 1, tick: 0, baseTelegraphTicks: 20, activeDurationTicks: 6 }});
        assert.strictEqual(g1.granted, true);
        assert.strictEqual(g1.telegraphTicks, 20);
        assert.strictEqual(g1.activeStartTick, 20);
        assert.strictEqual(coord.getActiveCount(), 1);

        // Negative: 2nd enemy tries to hit at tick 24 (only 4f separation < 14f) -> DENIED!
        const badSep = coord.requestToken('enforcer_2', {{ cost: 1, tick: 4, baseTelegraphTicks: 20 }});
        assert.strictEqual(badSep.granted, false);
        assert.strictEqual(badSep.reason, 'active_separation_violation');

        // Positive: Back-attack enemy at tick 10 gets automatic 1.4x dilation (20 * 1.4 = 28 -> active at 38, sep=18 >= 14!)
        const g2 = coord.requestToken('marksman_back', {{
          cost: 1, tick: 10, isBackAttack: true, baseTelegraphTicks: 20, activeDurationTicks: 6,
        }});
        assert.strictEqual(g2.granted, true);
        assert.strictEqual(g2.telegraphTicks, 28, 'Back attack must be dilated >= 1.4x (20 -> 28f)');
        assert.strictEqual(g2.activeStartTick, 38);
        assert.strictEqual(coord.getActiveCount(), 2);

        // Negative: 3rd enemy exceeds tokenBudget=2 -> DENIED!
        const overCap = coord.requestToken('enforcer_3', {{ cost: 1, tick: 35, baseTelegraphTicks: 20 }});
        assert.strictEqual(overCap.granted, false);
        assert.strictEqual(overCap.reason, 'token_budget_exhausted');

        // Release token 1 -> now 3rd enemy succeeds with clean separation!
        assert.strictEqual(coord.releaseToken('enforcer_1'), true);
        assert.strictEqual(coord.getActiveCount(), 1);
        const g3 = coord.requestToken('enforcer_3', {{ cost: 1, tick: 35, baseTelegraphTicks: 20 }});
        assert.strictEqual(g3.granted, true);

        // AuditTrace positive & negative verification
        const goodTrace = coord.auditTrace([
          {{ enemyId: 'e1', telegraphTick: 0, activeStartTick: 20, releaseTick: 32, cost: 1, baseTelegraphTicks: 20 }},
          {{ enemyId: 'e2', telegraphTick: 10, activeStartTick: 38, releaseTick: 50, cost: 1, isBackAttack: true, baseTelegraphTicks: 20 }},
        ]);
        assert.strictEqual(goodTrace.fair, true, JSON.stringify(goodTrace));

        const badTrace = coord.auditTrace([
          {{ enemyId: 'e1', telegraphTick: 0, activeStartTick: 20, releaseTick: 35, cost: 1, baseTelegraphTicks: 20 }},
          {{ enemyId: 'e2', telegraphTick: 2, activeStartTick: 22, releaseTick: 35, cost: 1, isBackAttack: true, baseTelegraphTicks: 20 }},
          {{ enemyId: 'e3', telegraphTick: 4, activeStartTick: 24, releaseTick: 35, cost: 1, baseTelegraphTicks: 20 }},
        ]);
        assert.strictEqual(badTrace.fair, false);
        assert(badTrace.issues.some((x) => x.includes('TOKEN_BUDGET_EXCEEDED')), 'Must catch token cap violation');
        assert(badTrace.issues.some((x) => x.includes('BACK_ATTACK_TELEGRAPH_TOO_SHORT')), 'Must catch short back attack');
        assert(badTrace.issues.some((x) => x.includes('ACTIVE_SEPARATION_VIOLATION')), 'Must catch dogpile separation');

        // 2. C-BOT Bidirectional Causality Audit (Declarative + Interactive Runners)
        // Positive fair encounter: 20f telegraphs spaced cleanly by 30f -> 15f bot takes 0 dmg, 24f bot takes dmg!
        const fairDeclarative = runReactionBotAudit({{
          attacks: [
            {{ id: 'a1', telegraphTick: 10, activeStartTick: 30, activeEndTick: 34, parryable: true, damage: 15 }},
            {{ id: 'a2', telegraphTick: 40, activeStartTick: 60, activeEndTick: 64, parryable: true, damage: 15 }},
            {{ id: 'a3', telegraphTick: 75, activeStartTick: 96, activeEndTick: 100, parryable: false, dodgeable: true, damage: 20 }},
          ],
        }}, {{ passLatencyTicks: 15, failLatencyTicks: 24 }});
        assert.strictEqual(fairDeclarative.ok, true, JSON.stringify(fairDeclarative));
        assert.strictEqual(fairDeclarative.passRun.damageTaken, 0, '15f C-BOT must pass with 0 damage');
        assert(fairDeclarative.failRun.damageTaken > 0, '24f C-BOT must take damage (proves real skill ceiling)');

        // Positive interactive step-based encounter runner
        const fairInteractive = runReactionBotAudit(() => {{
          let defenseUntil = -1;
          let defenseType = null;
          const schedule = [
            {{ id: 'i1', telegraphTick: 5, activeTick: 25, parryable: true, damage: 12 }},
            {{ id: 'i2', telegraphTick: 40, activeTick: 61, parryable: true, damage: 12 }},
          ];
          return {{
            step(tick, botAction) {{
              if (botAction) {{
                defenseType = botAction.type;
                defenseUntil = tick + botAction.windowTicks;
              }}
              const telegraphs = schedule
                .filter((s) => s.telegraphTick === tick)
                .map((s) => ({{ id: s.id, telegraphTick: s.telegraphTick, parryable: s.parryable }}));
              let damageTaken = 0;
              let parried = false;
              for (const s of schedule) {{
                if (s.activeTick === tick) {{
                  if (tick < defenseUntil && defenseType === 'parry') parried = true;
                  else damageTaken += s.damage;
                }}
              }}
              return {{ telegraphs, damageTaken, parried, done: tick >= 70 }};
            }},
          }};
        }}, {{ passLatencyTicks: 15, failLatencyTicks: 24 }});
        assert.strictEqual(fairInteractive.ok, true, JSON.stringify(fairInteractive));
        assert.strictEqual(fairInteractive.passRun.damageTaken, 0);
        assert.strictEqual(fairInteractive.passRun.parries, 2);
        assert(fairInteractive.failRun.damageTaken > 0);

        // Negative 1: Unfair 10f instant-hit encounter -> 15f C-BOT takes damage -> FAILS audit!
        const unfairFast = runReactionBotAudit({{
          attacks: [
            {{ id: 'u1', telegraphTick: 10, activeStartTick: 20, activeEndTick: 24, parryable: true, damage: 25 }},
          ],
        }}, {{ passLatencyTicks: 15, failLatencyTicks: 24 }});
        assert.strictEqual(unfairFast.ok, false, 'Unfair 10f windup MUST fail C-BOT audit');
        assert.strictEqual(unfairFast.fairAtPassLatency, false);
        assert(unfairFast.passRun.damageTaken > 0);

        // Negative 2: Zero-skill-ceiling encounter (damage=0 even if bot is slow) -> FAILS audit!
        const trivialZeroDmg = runReactionBotAudit({{
          attacks: [
            {{ id: 'z1', telegraphTick: 10, activeStartTick: 30, activeEndTick: 34, parryable: true, damage: 0 }},
          ],
        }}, {{ passLatencyTicks: 15, failLatencyTicks: 24 }});
        assert.strictEqual(trivialZeroDmg.ok, false, 'Zero-damage trivial encounter MUST fail skill ceiling check');
        assert.strictEqual(trivialZeroDmg.punishesFailLatency, false);

        console.log('COMBAT_FAIRNESS_AND_CBOT_OK');
        """
        res = subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True)
        self.assertIn("COMBAT_FAIRNESS_AND_CBOT_OK", res.stdout)


if __name__ == "__main__":
    unittest.main()
