#!/usr/bin/env python3
"""
LUDUS-HARNESS v8.16 — Deep Book-Fidelity Regression Suite for Feel, Gilland VFX & Input Books
(`verifiers/test_ludus_v816_feel_vfx_input_books.py`)

Covers:
  1. Williams (pp. 99-105) Ken Harris 1-Frame Pure Contact Extreme (`getActorHitPose`, `pureContactSteps: 1`,
     exact Disney volume conservation `scaleX * scaleY === 1.0`, and v5.3/v6.0 default compatibility).
  2. Cooper (Ch. 8, 14) Asymmetric Hitbox/Hurtbox Forgiveness (`computeForgivingBoxes`: player
     `hurtbox < visual <= hitbox`, enemy `hitbox < visual < hurtbox`, center preservation) and
     `reticleLock: true` pure-roll camera shake (`x === 0, y === 0, rollRad !== 0`).
  3. Gilland Elemental Magic (Ch. 4-8, Axiom A14):
     - `spawnVolumetricSmoke` (`lightAngleRad`, `litColor`, `shadowColor`, `erosionStart = 0.36`,
       2/3 lit : 1/3 shadow implied-sphere + center-out negative-space erosion rendering).
     - `spawnGillandStardust` (10% coherent drifting motes + 90% stochastic twinkle motes).
     - `triggerImpactFrame` default `<= 3` frame cap + explicit `maxFlashFrames` override.
     - `estimateActorOcclusion` (`<= 6` consecutive frames pass vs `7` frames fail, Axiom A14).
  4. `audit_gilland_vfx_stagecraft` Python gate:
     - `GILLAND_EXCESSIVE_WHITE_FLASH` (`flashFrames: 9` and `triggerImpactFrame({ life: 8 })`),
     - craft presence signals (`has_negative_space_erosion`, `has_implied_sphere_smoke`, `has_actor_occlusion_budget`),
     - `vfx_trace` `<= 6f` pass vs `7f` `GILLAND_STAGECRAFT_SILHOUETTE_OCCLUSION` fail.
  5. Swink (Ch. 6) `mapAnalogStickWeberFechner` (inner radial deadzone, outer cap, strictly monotonic
     logarithmic response, unit direction preservation, `magnitude <= 1.0`), Cooper (Ch. 11)
     `quantizeDir8WithHysteresis` (boundary stability within `±(22.5 + hysteresisDeg)`), and
     Hodent (A18) runtime `setKeyBindings` / `getKeyBindings` while keeping default bindings intact.
"""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

VERIFIERS_DIR = Path(__file__).resolve().parent
DESIGN_V2_DIR = VERIFIERS_DIR.parent
RUNTIME_DIR = DESIGN_V2_DIR / "runtime"

if str(VERIFIERS_DIR) not in sys.path:
    sys.path.insert(0, str(VERIFIERS_DIR))

from vfx_and_style_gate import (
    audit_gilland_vfx_stagecraft,
    audit_post_hit_feel_v53,
    audit_vfx_and_style_craft,
)


def _run_node(script: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["node", "-e", script],
        capture_output=True,
        text=True,
        check=False,
    )


class TestWilliamsAndCooperFeelBookFidelity(unittest.TestCase):
    def test_ken_harris_pure_contact_frame0_and_step_before_render(self) -> None:
        script = f"""
        const assert = require('assert');
        const feel = require({json.dumps(str(RUNTIME_DIR / "ludus_game_feel_kit.js"))});

        // 1. Default mode (`pureContactSteps: 0`):
        //    Frame 0 `getActorHitPose` is rigid Pure Contact (1, 1); Step 1 snaps immediately to peak squash.
        const actor = {{}};
        feel.triggerActorHitReaction(actor, 0, 'heavy');
        assert.strictEqual(actor._hitReact.contactPendingSnap, true);
        assert.strictEqual(actor._hitReact.pureContactStepsRemaining, 0);
        assert.ok(actor._hitReact.pendingDeform < 0, 'Horizontal hit pendingDeform must squash X');

        const pose0 = feel.getActorHitPose(actor);
        assert.strictEqual(pose0.isPureContact, true);
        assert.strictEqual(pose0.scaleX, 1);
        assert.strictEqual(pose0.scaleY, 1);
        assert.strictEqual(pose0.offsetX, 0);
        assert.strictEqual(pose0.offsetY, 0);
        assert.strictEqual(pose0.tremorX, 0);
        assert.strictEqual(pose0.tremorY, 0);
        assert.strictEqual(pose0.flashPhase, 'white');
        assert.strictEqual(pose0.flashAlpha, 1.0);

        const r1 = feel.stepActorHitReaction(actor, 1 / 60);
        const r2 = feel.stepActorHitReaction(actor, 1 / 60);
        assert.strictEqual(r1.isPureContact, false);
        assert.strictEqual(r1.flashPhase, 'white');
        assert.ok(r1.scaleX < 1.0 && r1.scaleY > 1.0, 'Step 1 must snap to horizontal squash');
        assert.ok(Math.abs(r1.scaleX * r1.scaleY - 1.0) < 1e-6, 'Volume conservation on snap');
        assert.ok(r1.tremorX * r2.tremorX <= 0, 'Williams alternating tremor sign');
        const poseAfter = feel.getActorHitPose(actor);
        assert.strictEqual(poseAfter.isPureContact, false);
        assert.ok(Math.abs(poseAfter.scaleX - r2.scaleX) < 1e-6);

        // 2. Step-before-render mode (`pureContactSteps: 1`):
        //    Step 1 holds rigid Pure Contact (1, 1); Step 2 snaps to peak squash + recoil + tremor.
        const actor2 = {{}};
        feel.triggerActorHitReaction(actor2, 0, {{ tier: 'crit', pureContactSteps: 1 }});
        const s1 = feel.stepActorHitReaction(actor2, 1 / 60);
        assert.strictEqual(s1.isPureContact, true);
        assert.strictEqual(s1.scaleX, 1);
        assert.strictEqual(s1.scaleY, 1);
        assert.strictEqual(s1.offsetX, 0);
        assert.strictEqual(s1.offsetY, 0);
        assert.strictEqual(s1.flashPhase, 'white');
        assert.strictEqual(s1.flashAlpha, 1.0);
        assert.strictEqual(feel.getActorHitPose(actor2).isPureContact, true);

        const s2 = feel.stepActorHitReaction(actor2, 1 / 60);
        assert.strictEqual(s2.isPureContact, false);
        assert.ok(s2.scaleX < 1.0 && s2.scaleY > 1.0, 'Step 2 must snap into peak squash');
        assert.ok(Math.abs(s2.scaleX * s2.scaleY - 1.0) < 1e-6);

        for (let i = 0; i < 20; i++) {{
          const sf = feel.stepActorHitReaction(actor2, 1 / 60);
          assert.ok(Math.abs(sf.scaleX * sf.scaleY - 1.0) < 1e-6, 'Volume conservation every frame');
        }}
        console.log('KEN_HARRIS_OK');
        """
        proc = _run_node(script)
        self.assertEqual(proc.returncode, 0, f"STDOUT:{proc.stdout}\nSTDERR:{proc.stderr}")
        self.assertIn("KEN_HARRIS_OK", proc.stdout)

    def test_cooper_forgiving_boxes_and_reticle_lock_roll_shake(self) -> None:
        script = f"""
        const assert = require('assert');
        const feel = require({json.dumps(str(RUNTIME_DIR / "ludus_game_feel_kit.js"))});

        // 1. Cooper Asymmetric Hitbox/Hurtbox Forgiveness (top-left box)
        const vis = {{ x: 100, y: 200, w: 50, h: 80 }};
        const pBoxes = feel.computeForgivingBoxes(vis, 'player');
        assert.ok(pBoxes.hurtbox.w < vis.w && pBoxes.hurtbox.h < vis.h, 'Player hurtbox shrinks inward');
        assert.ok(pBoxes.hitbox.w >= vis.w && pBoxes.hitbox.h >= vis.h, 'Player hitbox expands outward');
        assert.ok(Math.abs(pBoxes.hurtboxToVisualRatio - 0.78) < 1e-6);
        assert.ok(Math.abs(pBoxes.hitboxToVisualRatio - 1.12) < 1e-6);
        // Center preserved accurately
        const visCx = vis.x + vis.w * 0.5;
        const visCy = vis.y + vis.h * 0.5;
        assert.ok(Math.abs((pBoxes.hurtbox.x + pBoxes.hurtbox.w * 0.5) - visCx) < 1e-6);
        assert.ok(Math.abs((pBoxes.hurtbox.y + pBoxes.hurtbox.h * 0.5) - visCy) < 1e-6);
        assert.ok(Math.abs((pBoxes.hitbox.x + pBoxes.hitbox.w * 0.5) - visCx) < 1e-6);
        assert.ok(Math.abs((pBoxes.hitbox.y + pBoxes.hitbox.h * 0.5) - visCy) < 1e-6);

        // Enemy role: hitbox shrinks (0.90), hurtbox expands (1.08)
        const eBoxes = feel.computeForgivingBoxes(vis, 'enemy');
        assert.ok(Math.abs(eBoxes.hitboxToVisualRatio - 0.90) < 1e-6);
        assert.ok(Math.abs(eBoxes.hurtboxToVisualRatio - 1.08) < 1e-6);
        assert.ok(eBoxes.hitbox.w < vis.w && eBoxes.hurtbox.w > vis.w);

        // Centered box mode preserves (x, y) center directly
        const cBoxes = feel.computeForgivingBoxes({{ x: 300, y: 400, w: 40, h: 60 }}, 'player', {{ centered: true }});
        assert.strictEqual(cBoxes.hurtbox.x, 300);
        assert.strictEqual(cBoxes.hurtbox.y, 400);
        assert.ok(Math.abs(cBoxes.hurtbox.w - 31.2) < 1e-6);

        // 2. Cooper Ch. 8 `reticleLock: true` pure-roll shake
        const unlocked = feel.createFeedbackController({{ reticleLock: false }});
        unlocked.trigger('heavy', {{ angle: 0.3 }});
        const shUnlocked = unlocked.getWorldShake();
        assert.ok(Math.abs(shUnlocked.x) > 0 || Math.abs(shUnlocked.y) > 0, 'Default shake translates X/Y');
        assert.ok(Math.abs(shUnlocked.rollRad) > 0);

        const locked = feel.createFeedbackController({{ reticleLock: true }});
        locked.trigger('heavy', {{ angle: 0.3 }});
        const shLocked = locked.getWorldShake();
        assert.strictEqual(shLocked.x, 0, 'reticleLock must zero X translation');
        assert.strictEqual(shLocked.y, 0, 'reticleLock must zero Y translation');
        assert.ok(Math.abs(shLocked.rollRad) > 0, 'reticleLock must preserve damped rollRad');
        assert.ok(shLocked.zoom > 1.01, 'reticleLock must preserve zoom punch');
        assert.ok(shLocked.trauma > 0.5, 'reticleLock must preserve trauma');
        console.log('COOPER_FEEL_OK');
        """
        proc = _run_node(script)
        self.assertEqual(proc.returncode, 0, f"STDOUT:{proc.stdout}\nSTDERR:{proc.stderr}")
        self.assertIn("COOPER_FEEL_OK", proc.stdout)


class TestGillandVfxRuntimeAndGate(unittest.TestCase):
    def test_gilland_volumetric_smoke_stardust_flash_cap_and_occlusion_budget(self) -> None:
        script = f"""
        const assert = require('assert');
        const vfxKit = require({json.dumps(str(RUNTIME_DIR / "ludus_vfx_kit.js"))});

        // 1. Volumetric smoke properties + implied-sphere & negative-space erosion rendering
        const vfx = vfxKit.createVfxDirector({{ seed: 101 }});
        const puffs = vfx.spawnVolumetricSmoke(200, 200, {{
          count: 3,
          lightAngleRad: -Math.PI * 0.4,
          litColor: '#f5efe6',
          shadowColor: '#4c464a',
          life: 20,
          r0: 18,
          r1: 36,
        }});
        assert.strictEqual(puffs.length, 3);
        assert.strictEqual(puffs[0].erosionStart, 0.36);
        assert.strictEqual(puffs[0].litColor, '#f5efe6');
        assert.strictEqual(puffs[0].shadowColor, '#4c464a');

        const drawLog = {{ fillCalls: 0, strokeCalls: 0, arcCalls: 0 }};
        const mockCtx = {{
          save() {{}}, restore() {{}}, translate() {{}}, rotate() {{}}, scale() {{}},
          beginPath() {{}}, closePath() {{}}, moveTo() {{}}, lineTo() {{}}, quadraticCurveTo() {{}},
          arc() {{ drawLog.arcCalls += 1; }},
          fill() {{ drawLog.fillCalls += 1; }},
          stroke() {{ drawLog.strokeCalls += 1; }},
          drawImage() {{}},
          fillRect() {{}},
          createRadialGradient() {{ return {{ addColorStop() {{}} }}; }},
        }};

        // Early age (t < erosionStart): cohesive 2/3 lit + 1/3 shadow fill spheres
        vfx.render(mockCtx);
        assert.ok(drawLog.fillCalls >= 6, 'Cohesive volumetric smoke must render shadow + lit hemispheres');
        const strokesBefore = drawLog.strokeCalls;

        // Advance past erosionStart (t > 0.36): negative-space center-out eroded lobes rendered
        for (let i = 0; i < 12; i++) vfx.step(1 / 60);
        vfx.render(mockCtx);
        assert.ok(drawLog.strokeCalls > strokesBefore, 'Eroded volumetric smoke must render negative-space crescent rim lobes');

        // 2. Gilland Stardust: 10% coherent drifting + 90% stochastic twinkle
        const vfxStar = vfxKit.createVfxDirector({{ seed: 7 }});
        const sd = vfxStar.spawnGillandStardust(120, 140, {{ count: 20 }});
        assert.strictEqual(sd.total, 20);
        assert.strictEqual(sd.coherentCount, 2);
        assert.strictEqual(sd.stochasticCount, 18);
        assert.ok(Math.abs(sd.coherentRatio - 0.10) < 1e-6);
        vfxStar.render(mockCtx);

        // 3. Default triggerImpactFrame caps white-flash duration at <= 3 frames unless maxFlashFrames overridden
        const vfxCap = vfxKit.createVfxDirector();
        vfxCap.triggerImpactFrame({{ x: 100, y: 100, frames: 12 }});
        assert.strictEqual(vfxCap.getImpactFrame().frames, 3, 'Default impact frame must cap at <= 3 frames');
        vfxCap.triggerImpactFrame({{ x: 100, y: 100, frames: 5, maxFlashFrames: 5 }});
        assert.strictEqual(vfxCap.getImpactFrame().frames, 5, 'Explicit maxFlashFrames override honored');

        // 4. Axiom A14 estimateActorOcclusion: <= 6f passes, 7 consecutive frames fails!
        const vfxOcc = vfxKit.createVfxDirector({{ seed: 9 }});
        const hero = [{{ id: 'hero', x: 180, y: 180, w: 40, h: 40 }}];
        // Spawn dense opaque smoke centered right over hero with long erosionStart so alpha stays > 0.75
        vfxOcc.spawnVolumetricSmoke(200, 200, {{
          count: 1,
          vx: 0,
          vy: 0,
          jitterPx: 0,
          r0: 42,
          r1: 44,
          alpha: 0.92,
          erosionStart: 0.85,
          life: 30,
        }});
        let rep = null;
        for (let f = 1; f <= 6; f++) {{
          rep = vfxOcc.estimateActorOcclusion(hero);
          assert.ok(rep.maxOcclusionRatio > 0.35, 'Hero must be occluded by dense smoke');
          assert.strictEqual(rep.maxConsecutiveOccludedFrames, f);
          assert.strictEqual(rep.stagecraftOk, true, 'Up to 6 consecutive occluded frames is within A14 budget');
          vfxOcc.step(1 / 60);
        }}
        // Frame 7 breaches 100ms @60fps Axiom A14 cap!
        rep = vfxOcc.estimateActorOcclusion(hero);
        assert.strictEqual(rep.maxConsecutiveOccludedFrames, 7);
        assert.strictEqual(rep.stagecraftOk, false, '7 consecutive occluded frames must fail stagecraftOk');
        console.log('GILLAND_VFX_NODE_OK');
        """
        proc = _run_node(script)
        self.assertEqual(proc.returncode, 0, f"STDOUT:{proc.stdout}\nSTDERR:{proc.stderr}")
        self.assertIn("GILLAND_VFX_NODE_OK", proc.stdout)

    def test_audit_gilland_vfx_stagecraft_gate_and_backward_compat(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)

            # 1. Excessive white flash via `flashFrames: 9` and `triggerImpactFrame({ life: 8 })`
            bad_flash_1 = root / "bad_flash_1.js"
            bad_flash_1.write_text("const cfg = { flashFrames: 9 };\n", encoding="utf-8")
            res1 = audit_gilland_vfx_stagecraft([bad_flash_1])
            self.assertFalse(res1["gilland_stagecraft_ok"])
            self.assertTrue(res1["excessive_white_flash_detected"])
            self.assertIn("GILLAND_EXCESSIVE_WHITE_FLASH", " ".join(res1["issues"]))

            bad_flash_2 = root / "bad_flash_2.js"
            bad_flash_2.write_text("vfx.triggerImpactFrame({ x: 10, y: 20, life: 8 });\n", encoding="utf-8")
            res2 = audit_gilland_vfx_stagecraft([bad_flash_2])
            self.assertFalse(res2["gilland_stagecraft_ok"])
            self.assertIn("GILLAND_EXCESSIVE_WHITE_FLASH", " ".join(res2["issues"]))

            # 2. Clean Gilland runtime passes strict check with all 3 presence signals
            vfx_kit_path = RUNTIME_DIR / "ludus_vfx_kit.js"
            res_kit = audit_gilland_vfx_stagecraft([vfx_kit_path], enforce_strict=True)
            self.assertTrue(res_kit["gilland_stagecraft_ok"], res_kit)
            self.assertTrue(res_kit["has_negative_space_erosion"])
            self.assertTrue(res_kit["has_implied_sphere_smoke"])
            self.assertTrue(res_kit["has_actor_occlusion_budget"])

            # 3. vfx_trace: 6 consecutive occluded frames PASSES, 7 consecutive frames FAILS!
            trace_6f = [{"actor_occlusion_iou": 0.55, "vfx_alpha": 0.90} for _ in range(6)] + [
                {"actor_occlusion_iou": 0.10, "vfx_alpha": 0.40},
                {"actor_occlusion_iou": 0.60, "vfx_alpha": 0.85},
            ]
            res_t6 = audit_gilland_vfx_stagecraft([], vfx_trace=trace_6f)
            self.assertTrue(res_t6["gilland_stagecraft_ok"], res_t6)
            self.assertEqual(res_t6["max_consecutive_occluded_frames"], 6)

            trace_7f = [{"actor_occlusion_iou": 0.45, "vfx_alpha": 0.82} for _ in range(7)]
            res_t7 = audit_gilland_vfx_stagecraft([], vfx_trace=trace_7f)
            self.assertFalse(res_t7["gilland_stagecraft_ok"])
            self.assertEqual(res_t7["max_consecutive_occluded_frames"], 7)
            self.assertIn("GILLAND_STAGECRAFT_SILHOUETTE_OCCLUSION", " ".join(res_t7["issues"]))

            # Low-alpha overlap (<= 0.75) does NOT count as silhouette burial
            trace_low_alpha = [{"actor_occlusion_iou": 0.80, "vfx_alpha": 0.50} for _ in range(12)]
            res_low = audit_gilland_vfx_stagecraft([], vfx_trace=trace_low_alpha)
            self.assertTrue(res_low["gilland_stagecraft_ok"])
            self.assertEqual(res_low["max_consecutive_occluded_frames"], 0)

            # 4. Existing gates remain backward compatible
            res_v44 = audit_vfx_and_style_craft([vfx_kit_path], genre="shmup_survivors")
            self.assertTrue(res_v44["vfx_style_ok"], res_v44)
            res_v53 = audit_post_hit_feel_v53([vfx_kit_path], genre="platformer_action")
            self.assertTrue(res_v53["feel_v53_ok"], res_v53)


class TestSwinkCooperHodentInputBookFidelity(unittest.TestCase):
    def test_weber_fechner_analog_curve_hysteresis_and_runtime_rebind(self) -> None:
        script = f"""
        const assert = require('assert');
        const inpKit = require({json.dumps(str(RUNTIME_DIR / "ludus_one_hand_input.js"))});

        // 1. Swink Ch. 6 Weber-Fechner Analog Stick Response
        const dz = inpKit.mapAnalogStickWeberFechner(0.08, 0.06); // hypot = 0.10 <= 0.12
        assert.strictEqual(dz.inDeadzone, true);
        assert.strictEqual(dz.magnitude, 0);
        assert.strictEqual(dz.x, 0);
        assert.strictEqual(dz.y, 0);

        // Strictly monotonic & logarithmic (concave: mid deflection > linear mid)
        let prevMag = 0;
        const samples = [0.15, 0.30, 0.50, 0.70, 0.90, 0.95, 1.20];
        for (const r of samples) {{
          const m = inpKit.mapAnalogStickWeberFechner(r * 0.6, r * 0.8); // unit dir (0.6, 0.8)
          assert.strictEqual(m.inDeadzone, false);
          assert.ok(m.magnitude >= prevMag && m.magnitude <= 1.0 + 1e-9);
          assert.ok(Math.abs(m.x / m.magnitude - 0.6) < 1e-6, 'Unit X direction preserved');
          assert.ok(Math.abs(m.y / m.magnitude - 0.8) < 1e-6, 'Unit Y direction preserved');
          prevMag = m.magnitude;
        }}
        const capOut = inpKit.mapAnalogStickWeberFechner(0.96, 0);
        assert.ok(Math.abs(capOut.magnitude - 1.0) < 1e-6, 'Outer deadzone reaches 1.0 cleanly');
        const midOut = inpKit.mapAnalogStickWeberFechner(0.535, 0); // norm = 0.5
        assert.ok(midOut.magnitude > 0.5, 'Weber-Fechner log curve must boost low-to-mid sensitivity above linear');

        // 2. Cooper Ch. 11 8-Way Quantizer with Boundary Hysteresis
        const deg = (d) => d * Math.PI / 180;
        assert.strictEqual(inpKit.quantizeDir8WithHysteresis(deg(0), null), 'e');
        assert.strictEqual(inpKit.quantizeDir8WithHysteresis(deg(45), null), 'se');
        assert.strictEqual(inpKit.quantizeDir8WithHysteresis(deg(90), null), 's');
        assert.strictEqual(inpKit.quantizeDir8WithHysteresis(deg(-90), null), 'n');
        assert.strictEqual(inpKit.quantizeDir8WithHysteresis(deg(180), null), 'w');

        // Chatter right across the 22.5° boundary between 'e' (0°) and 'se' (45°):
        // With hysteresisDeg = 12, 'e' holds all the way up to 34.5° (22.5 + 12)!
        assert.strictEqual(inpKit.quantizeDir8WithHysteresis(deg(24), 'e', 12), 'e');
        assert.strictEqual(inpKit.quantizeDir8WithHysteresis(deg(33), 'e', 12), 'e');
        assert.strictEqual(inpKit.quantizeDir8WithHysteresis(deg(36), 'e', 12), 'se');
        // Wrap-around across 0°/360° boundary ('e' vs 'ne' at -45°)
        assert.strictEqual(inpKit.quantizeDir8WithHysteresis(deg(-30), 'e', 12), 'e');
        assert.strictEqual(inpKit.quantizeDir8WithHysteresis(deg(-37), 'e', 12), 'ne');

        // 3. Hodent A18 Runtime Key Rebinding + Default Preservation
        let skillsTriggered = 0;
        const pad = inpKit.createOneHandInput({{
          onAction(name) {{ if (name === 'skill') skillsTriggered += 1; }},
        }});
        const defaults = pad.getKeyBindings();
        assert.deepStrictEqual(defaults.left, ['ArrowLeft', 'KeyA']);
        assert.deepStrictEqual(defaults.fire, ['KeyJ', 'KeyZ']);
        assert.deepStrictEqual(defaults.skill, ['Space']);

        // Default keys work out of the box
        pad._simulateKeyDown({{ code: 'KeyA' }});
        assert.strictEqual(pad.getAxis().moveX, -1);
        pad._simulateKeyDown({{ code: 'KeyD' }});
        assert.strictEqual(pad.getAxis().moveX, 1, 'Opposing key cancellation preserved');
        pad._simulateKeyUp({{ code: 'KeyD' }});
        pad._simulateKeyDown({{ code: 'Space' }});
        assert.strictEqual(skillsTriggered, 1);

        // Rebind all 7 actions at runtime
        pad.setKeyBindings({{
          left: 'KeyH',
          right: ['KeyL'],
          up: 'KeyK',
          down: 'KeyJ',
          shift: 'ControlLeft',
          fire: 'KeyF',
          skill: 'KeyE',
        }});
        const updated = pad.getKeyBindings();
        assert.deepStrictEqual(updated.left, ['KeyH']);
        assert.deepStrictEqual(updated.skill, ['KeyE']);

        // Old KeyA no longer moves; new KeyH moves left; KeyE triggers skill; KeyF fires; ControlLeft slows
        pad._simulateKeyDown({{ code: 'KeyA' }});
        assert.strictEqual(pad.getAxis().moveX, 0);
        pad._simulateKeyDown({{ code: 'KeyH' }});
        pad._simulateKeyDown({{ code: 'ControlLeft' }});
        pad._simulateKeyDown({{ code: 'KeyF' }});
        assert.strictEqual(pad.getAxis().moveX, -1);
        assert.strictEqual(pad.getAxis().slow, true);
        assert.strictEqual(pad.getAxis().fire, true);
        pad._simulateKeyDown({{ code: 'KeyE' }});
        assert.strictEqual(skillsTriggered, 2);
        pad._simulateKeyUp({{ code: 'KeyH' }});
        pad._simulateKeyUp({{ code: 'ControlLeft' }});
        pad._simulateKeyUp({{ code: 'KeyF' }});
        assert.strictEqual(pad.getAxis().moveX, 0);
        assert.strictEqual(pad.getAxis().slow, false);
        assert.strictEqual(pad.getAxis().fire, false);
        console.log('INPUT_BOOK_OK');
        """
        proc = _run_node(script)
        self.assertEqual(proc.returncode, 0, f"STDOUT:{proc.stdout}\nSTDERR:{proc.stderr}")
        self.assertIn("INPUT_BOOK_OK", proc.stdout)


if __name__ == "__main__":
    unittest.main(verbosity=2)
