#!/usr/bin/env python3
"""
LUDUS-HARNESS v8.16 — Deep Book Fidelity Verification Suite (Worker W2: Audio, Hodent UX & Godot Books).

Verifies:
  1. `ludus_audio_feel_kit.js`:
     - Stevens & Raybould Anti-FRM 4x4=16 combinatorial footstep synthesizer (`playFootstep`) across
       all 5 surface profiles (`stone`, `wood`, `grass`, `water`, `snow`), non-repeating combos,
       18-26ms toe delay, and live WebAudio scheduling.
     - Stevens `>= 600 RPM` rapid-fire loop (`createRapidFireLoop`) strictly capping `activeLoopVoices <= 1`
       even at 1200 RPM with explicit `triggerStart -> looping -> end_tail -> idle` lifecycle.
     - Stevens 4-Layer LIFO Mix Snapshot Stack (`createMixSnapshotStack`): `exploration -> combat ->
       pause_muffled -> pop('pause_muffled') -> combat` deterministic restoration.
  2. `ludus_adaptive_bgm_kit.js`:
     - Stevens & Marks Subtractive 500-4,000 Hz peaking EQ midrange carve (`setMidrangeCarveDb`,
       `setDialogueCarve`, `getMidrangeCarveDb`, clamped `[-14, 0]`, wired between `masterFilter` & `busGain`).
     - Stevens `CM-02` Bidirectional Music-as-Input (`scheduleOnNextBeat`, `getPendingBeatCallbacksCount`,
       `flushBeatQueue` automatic on quarter-note beats and deterministic in tests).
  3. `ludus_onboarding_kit.js`:
     - Celia Hodent fMRI Dual-Task Subadditivity Guard (`setNarrativeActive`, pauses nudge countdowns,
       suppresses `render()`, `getVisibleSteps({ respectNarrative: true }) === []`).
     - Combat Working-Memory Tightening (`<= 2` chunks during combat vs `<= 3` in exploration).
     - Cross-Session Returning-Player Context Recovery (`triggerReturnerRecap`, `getReturnerRecap`).
  4. Godot 4 HD-2D runtime kits & shader (structural + live Godot headless `--check-only` & SceneTree):
     - `hd2d_vfx_particle.gdshader` (Gilland `erosion_progress`, 2/3 lit : 1/3 shadow implied-sphere volume,
       center-out C-wisp cavity erosion).
     - `hd2d_particle_vfx_kit.gd` (smoke `erosion_progress`, Ken Harris 1-frame `0.017s` contact extreme,
       exact `1.0 / sx` billboard volume conservation, 2-stage flash, `set_ignore_time_scale(true)` tremor).
     - `hd2d_camera_rig.gd` (`reduced_motion`, `set_reduced_motion`, `add_directional_trauma`, quadratic
       trauma, directional kick `h_offset`/`v_offset`, telephoto FOV zoom-punch, post-`look_at` `rotation.z` roll).
     - `hd2d_scene_helpers.gd` (`ensure_stevens_audio_buses`, `set_bgm_midrange_carve`,
       `pick_combinatorial_footstep`) while preserving exact `10 .gd` + `17 .gdshader` counts!
"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

VERIFIERS_DIR = Path(__file__).resolve().parent
DESIGN_V2_DIR = VERIFIERS_DIR.parent
RUNTIME_DIR = DESIGN_V2_DIR / "runtime"
GODOT_DIR = RUNTIME_DIR / "godot"
SHADERS_DIR = GODOT_DIR / "shaders"


class TestLudusV816AudioAndUxJsKits(unittest.TestCase):
    def test_stevens_audio_combinatorics_rapid_fire_and_lifo_mix_stack(self) -> None:
        audio_js = str(RUNTIME_DIR / "ludus_audio_feel_kit.js")
        script = f"""
        const assert = require('assert');
        const kit = require({json.dumps(audio_js)});

        // 1. Anti-FRM 4 Heel x 4 Toe = 16 Combinatorial Footsteps across all 5 surfaces
        const eng = kit.createAudioFeelEngine({{ seed: 424242 }});
        const surfaces = ['stone', 'wood', 'grass', 'water', 'snow'];
        let prevCombo = -1;
        const seenCombos = new Set();
        for (let i = 0; i < 64; i++) {{
          const surf = surfaces[i % surfaces.length];
          const res = eng.playFootstep(surf);
          assert.strictEqual(res.surface, surf);
          assert.strictEqual(res.cardinality, 16);
          assert(res.heelIdx >= 0 && res.heelIdx <= 3, 'heelIdx out of range');
          assert(res.toeIdx >= 0 && res.toeIdx <= 3, 'toeIdx out of range');
          assert.strictEqual(res.comboId, res.heelIdx * 4 + res.toeIdx);
          assert.notStrictEqual(res.comboId, prevCombo, 'Consecutive identical footstep combo detected!');
          assert(res.toeDelayMs >= 18 && res.toeDelayMs <= 26, 'toeDelayMs must be in [18, 26]');
          assert(res.pitchJitter >= 0.90 && res.pitchJitter <= 1.10, 'pitchJitter out of range');
          prevCombo = res.comboId;
          seenCombos.add(res.comboId);
        }}
        assert(seenCombos.size >= 12, 'Expected >= 12 distinct footstep combos observed, got ' + seenCombos.size);

        // Verify live WebAudio mock schedules toe 18-26ms after heel
        const starts = [];
        global.AudioContext = class MockAC {{
          constructor() {{
            this.sampleRate = 44100;
            this.currentTime = 1.0;
            this.state = 'running';
            this.destination = {{}};
          }}
          createDynamicsCompressor() {{
            return {{ threshold: {{}}, knee: {{}}, ratio: {{}}, attack: {{}}, release: {{}}, connect() {{}} }};
          }}
          createGain() {{
            return {{
              gain: {{ value: 1, setValueAtTime() {{}}, exponentialRampToValueAtTime() {{}}, linearRampToValueAtTime() {{}}, cancelScheduledValues() {{}} }},
              connect() {{}},
            }};
          }}
          createBuffer(ch, len) {{
            const arr = new Float32Array(len);
            return {{ getChannelData() {{ return arr; }} }};
          }}
          createBufferSource() {{
            return {{ buffer: null, connect() {{}}, start(t) {{ starts.push(t); }}, stop() {{}} }};
          }}
          createBiquadFilter() {{
            return {{ type: '', frequency: {{ setValueAtTime() {{}} }}, Q: {{ value: 1 }}, connect() {{}} }};
          }}
          createOscillator() {{
            return {{ type: '', frequency: {{ setValueAtTime() {{}}, exponentialRampToValueAtTime() {{}} }}, connect() {{}}, start(t) {{ starts.push(t); }}, stop() {{}} }};
          }}
          resume() {{}}
        }};
        const liveEng = kit.createAudioFeelEngine({{ seed: 77 }});
        const liveRes = liveEng.playFootstep('wood');
        assert.strictEqual(liveRes.played, true);
        const uniqueStarts = Array.from(new Set(starts.map(v => Number(v.toFixed(6))))).sort((a, b) => a - b);
        assert.strictEqual(uniqueStarts.length, 2, 'Expected heel and toe start timestamps');
        const deltaMs = (uniqueStarts[1] - uniqueStarts[0]) * 1000;
        assert(Math.abs(deltaMs - liveRes.toeDelayMs) < 0.05, 'Toe must schedule toeDelayMs after heel');
        delete global.AudioContext;

        // 2. Stevens >= 600 RPM Anti-Voice-Explosion Rapid-Fire Loop
        const rf = kit.createRapidFireLoop({{ rpm: 1200 }});
        assert.strictEqual(rf.getStats().state, 'idle');
        assert.strictEqual(rf.getStats().activeLoopVoices, 0);
        const st0 = rf.start();
        assert.strictEqual(st0.state, 'looping');
        assert.strictEqual(st0.event, 'triggerStart');
        assert.strictEqual(st0.activeLoopVoices, 1);
        for (let i = 0; i < 200; i++) {{
          const tick = rf.fireTick();
          assert.strictEqual(tick.state, 'looping');
          assert(tick.activeLoopVoices <= 1 && tick.activeLoopVoices === 1, 'Voice explosion at 1200 RPM!');
        }}
        assert.strictEqual(rf.getStats().activeLoopVoices, 1);
        assert.strictEqual(rf.getStats().triggerCount, 200);
        const stEnd = rf.stop();
        assert.strictEqual(stEnd.state, 'idle');
        assert.strictEqual(stEnd.event, 'end_tail');
        assert.strictEqual(stEnd.activeLoopVoices, 0);
        assert.strictEqual(rf.getStats().state, 'idle');

        // 3. Stevens 4-Layer LIFO Mix Snapshot Stack
        const mix = kit.createMixSnapshotStack();
        assert.strictEqual(mix.depth(), 1);
        assert.strictEqual(mix.current().name, 'exploration');
        assert.strictEqual(mix.current().lowpassHz, 18000);
        assert.strictEqual(mix.current().midrangeCarveDb, 0);

        mix.push('combat');
        assert.strictEqual(mix.depth(), 2);
        assert.strictEqual(mix.current().name, 'combat');
        assert.strictEqual(mix.current().bgmGain, 0.92);
        assert.strictEqual(mix.current().sfxGain, 1.08);
        assert.strictEqual(mix.current().midrangeCarveDb, -6);

        mix.push('pause_muffled');
        assert.strictEqual(mix.depth(), 3);
        assert.deepStrictEqual(mix.stackNames(), ['exploration', 'combat', 'pause_muffled']);
        assert.strictEqual(mix.current().lowpassHz, 900);
        assert.strictEqual(mix.current().bgmGain, 0.35);

        mix.pop('pause_muffled');
        assert.strictEqual(mix.depth(), 2);
        assert.strictEqual(mix.current().name, 'combat', 'Popping pause_muffled MUST restore combat!');
        assert.strictEqual(mix.current().bgmGain, 0.92);
        assert.strictEqual(mix.current().midrangeCarveDb, -6);

        // Verify dialogue & low_hp_critical presets + base exploration protection
        mix.push('dialogue');
        assert.strictEqual(mix.current().midrangeCarveDb, -10);
        mix.push('low_hp_critical');
        assert.strictEqual(mix.current().lowpassHz, 1400);
        mix.pop(); mix.pop(); mix.pop();
        assert.strictEqual(mix.depth(), 1);
        assert.strictEqual(mix.current().name, 'exploration');
        assert.strictEqual(mix.pop(), null, 'Base exploration snapshot cannot be popped');

        console.log('V816_AUDIO_OK');
        """
        proc = subprocess.run(["node", "-e", script], capture_output=True, text=True, check=False)
        self.assertEqual(proc.returncode, 0, f"Audio kit test failed:\n{proc.stderr}\n{proc.stdout}")
        self.assertIn("V816_AUDIO_OK", proc.stdout)

    def test_adaptive_bgm_midrange_carve_and_cm02_quantized_queue(self) -> None:
        bgm_js = str(RUNTIME_DIR / "ludus_adaptive_bgm_kit.js")
        script = f"""
        const assert = require('assert');
        const bgmKit = require({json.dumps(bgm_js)});

        const createdFilters = [];
        const connections = [];
        const mockCtx = {{
          currentTime: 0.5,
          state: 'running',
          destination: {{ tag: 'dest' }},
          resume() {{}},
          createBiquadFilter() {{
            const f = {{
              tag: 'filter_' + createdFilters.length,
              type: '',
              frequency: {{ value: 0, setTargetAtTime(v) {{ this.value = v; }} }},
              Q: {{ value: 0 }},
              gain: {{ value: 0, setTargetAtTime(v) {{ this.value = v; }} }},
              connect(dst) {{ connections.push([this.tag, dst.tag || 'node']); }},
            }};
            createdFilters.push(f);
            return f;
          }},
          createGain() {{
            return {{
              tag: 'busGain',
              gain: {{ value: 0, setTargetAtTime(v) {{ this.value = v; }}, setValueAtTime(v) {{ this.value = v; }}, linearRampToValueAtTime() {{}}, exponentialRampToValueAtTime() {{}} }},
              connect(dst) {{ connections.push([this.tag, dst.tag || 'node']); }},
            }};
          }},
          createOscillator() {{
            return {{
              type: '',
              frequency: {{ setValueAtTime() {{}}, exponentialRampToValueAtTime() {{}} }},
              detune: {{ setValueAtTime() {{}} }},
              connect() {{}},
              start() {{}},
              stop() {{}},
            }};
          }},
        }};

        const bgm = bgmKit.createAdaptiveBgmEngine({{
          mood: 'dorian_heroic',
          audioContext: mockCtx,
        }});

        // 1. Midrange spectral carve clamping [-14, 0] and dialogue shortcut (-9 dB / 0 dB)
        assert.strictEqual(bgm.getMidrangeCarveDb(), 0);
        assert.strictEqual(bgm.setMidrangeCarveDb(-25), -14);
        assert.strictEqual(bgm.getMidrangeCarveDb(), -14);
        assert.strictEqual(bgm.setMidrangeCarveDb(6), 0);
        assert.strictEqual(bgm.getMidrangeCarveDb(), 0);
        assert.strictEqual(bgm.setDialogueCarve(true), -9);
        assert.strictEqual(bgm.getMidrangeCarveDb(), -9);
        assert.strictEqual(bgm.setDialogueCarve(false), 0);

        // Trigger audio graph build via playStinger and verify peaking EQ filter between masterFilter -> busGain
        bgm.playStinger('phase');
        assert.strictEqual(createdFilters.length, 2, 'Expected masterFilter + midCarveFilter');
        const midEq = createdFilters[1];
        assert.strictEqual(midEq.type, 'peaking');
        assert.strictEqual(midEq.frequency.value, 1650);
        assert(Math.abs(midEq.Q.value - 0.85) < 1e-6);
        assert.deepStrictEqual(connections[0], ['filter_0', 'filter_1']);
        assert.deepStrictEqual(connections[1], ['filter_1', 'busGain']);
        bgm.setDialogueCarve(true);
        assert.strictEqual(midEq.gain.value, -9);

        // 2. CM-02 Bidirectional Music-as-Input Quantized Action Queue
        const fired = [];
        bgm.scheduleOnNextBeat((ev) => fired.push({{ id: 'a', beat: ev.beatIndex, q: ev.quantized }}));
        bgm.scheduleOnNextBeat((ev) => fired.push({{ id: 'b', beat: ev.beatIndex, q: ev.quantized }}), {{ maxWaitMs: 400 }});
        assert.strictEqual(bgm.getPendingBeatCallbacksCount(), 2);
        const flushedCount = bgm.flushBeatQueue(4);
        assert.strictEqual(flushedCount, 2);
        assert.strictEqual(bgm.getPendingBeatCallbacksCount(), 0);
        assert.deepStrictEqual(fired, [
          {{ id: 'a', beat: 4, q: true }},
          {{ id: 'b', beat: 4, q: true }},
        ]);

        // Verify start() ticks beat 0 immediately and flushes queued CM-02 callbacks on quarter-note beat
        let autoFired = false;
        bgm.scheduleOnNextBeat((ev) => {{ autoFired = ev.quantized && ev.beatIndex >= 1; }});
        bgm.start();
        bgm.stop();
        assert.strictEqual(autoFired, true, 'tickStep() must flush beat queue on quarter-note beats');
        assert.strictEqual(bgm.getPendingBeatCallbacksCount(), 0);

        console.log('V816_BGM_OK');
        """
        proc = subprocess.run(["node", "-e", script], capture_output=True, text=True, check=False)
        self.assertEqual(proc.returncode, 0, f"Adaptive BGM test failed:\n{proc.stderr}\n{proc.stdout}")
        self.assertIn("V816_BGM_OK", proc.stdout)

    def test_hodent_dual_task_narrative_guard_combat_chunk_cap_and_returner_recap(self) -> None:
        onb_js = str(RUNTIME_DIR / "ludus_onboarding_kit.js")
        script = f"""
        const assert = require('assert');
        const obKit = require({json.dumps(onb_js)});

        const ob = obKit.createContextualOnboarding([
          {{ id: 'move', key: 'WASD', label: 'Move' }},
          {{ id: 'atk', key: 'J', label: 'Strike' }},
          {{ id: 'guard', key: 'K', label: 'Guard' }},
          {{ id: 'dodge', key: 'Space', label: 'Dodge' }},
        ], {{ maxVisibleChunks: 3 }});

        // 1. Default exploration: <= 3 chunks visible
        assert.strictEqual(ob.isCombatActive(), false);
        assert.strictEqual(ob.getVisibleSteps().length, 3);

        // 2. Combat working-memory tightening: <= 2 chunks during active combat
        ob.setCombatActive(true);
        assert.strictEqual(ob.isCombatActive(), true);
        assert.strictEqual(ob.getVisibleSteps().length, 2, 'Combat must tighten visible chunks to <= 2');
        ob.setCombatActive(false);
        assert.strictEqual(ob.getVisibleSteps().length, 3);

        // 3. Hodent fMRI Dual-Task Subadditivity Guard
        ob.nudge('Press [K] to parry glowing swings', 2.0);
        const beforeSec = ob.getActiveNudge().remainingSec;
        ob.setNarrativeActive(true);
        assert.strictEqual(ob.isNarrativeActive(), true);
        assert.strictEqual(ob.isSuppressedByNarrative(), true);

        // Nudge countdown MUST pause during narrative/cutscene
        for (let i = 0; i < 60; i++) ob.step(0.05);
        assert.strictEqual(ob.getActiveNudge().remainingSec, beforeSec, 'Nudge must not expire during narrative');

        // getVisibleSteps({{ respectNarrative: true }}) returns [] while default remains backward-compatible
        assert.deepStrictEqual(ob.getVisibleSteps({{ respectNarrative: true }}), []);
        assert.strictEqual(ob.getVisibleSteps().length, 3);

        // render() MUST suppress all drawing while narrativeActive === true
        let drawCalls = 0;
        const mockCtx = {{
          save() {{}},
          restore() {{}},
          strokeText() {{ drawCalls += 1; }},
          fillText() {{ drawCalls += 1; }},
        }};
        ob.render(mockCtx, 1280, 720);
        assert.strictEqual(drawCalls, 0, 'render() must draw nothing when narrativeActive is true');

        // Leaving narrative resumes drawing and countdown
        ob.setNarrativeActive(false);
        ob.step(0.05);
        assert(ob.getActiveNudge().remainingSec < beforeSec, 'Nudge countdown must resume after narrative');
        ob.render(mockCtx, 1280, 720);
        assert(drawCalls > 0, 'render() must resume drawing after narrative ends');

        // 4. Cross-Session Returning-Player Context Recovery
        const recap = ob.triggerReturnerRecap({{
          goal: 'Return to Lantern Bridge',
          controls: ['[WASD] Move', '[J] Strike'],
          durationSec: 4.0,
        }});
        assert.strictEqual(recap.goal, 'Return to Lantern Bridge');
        assert.deepStrictEqual(recap.controls, ['[WASD] Move', '[J] Strike']);
        assert.strictEqual(recap.remainingSec, 4.0);
        const fetched = ob.getReturnerRecap();
        assert.strictEqual(fetched.goal, 'Return to Lantern Bridge');
        ob.step(0.05);
        assert(ob.getReturnerRecap().remainingSec < 4.0);

        console.log('V816_ONBOARDING_OK');
        """
        proc = subprocess.run(["node", "-e", script], capture_output=True, text=True, check=False)
        self.assertEqual(proc.returncode, 0, f"Onboarding kit test failed:\n{proc.stderr}\n{proc.stdout}")
        self.assertIn("V816_ONBOARDING_OK", proc.stdout)


class TestLudusV816GodotBookFidelityKits(unittest.TestCase):
    def test_exact_godot_file_counts_and_structural_book_fidelity_contracts(self) -> None:
        gd_files = sorted(p.name for p in GODOT_DIR.glob("*.gd"))
        shader_files = sorted(p.name for p in SHADERS_DIR.glob("*.gdshader"))
        self.assertEqual(len(gd_files), 12, f"Exact 12 .gd files required, got {len(gd_files)}: {gd_files}")
        self.assertEqual(len(shader_files), 19, f"Exact 19 .gdshader files required, got {len(shader_files)}: {shader_files}")

        # 1. hd2d_vfx_particle.gdshader: Gilland implied-sphere 2/3 lit : 1/3 shadow & center-out erosion
        shader_src = (SHADERS_DIR / "hd2d_vfx_particle.gdshader").read_text(encoding="utf-8")
        self.assertRegex(shader_src, r"uniform\s+float\s+erosion_progress\s*:\s*hint_range\s*\(\s*0\.0\s*,\s*1\.0\s*\)\s*=\s*0\.0")
        self.assertIn("smoothstep(-0.65, 0.45, -p.y)", shader_src)
        self.assertIn("erosion_progress > 0.30", shader_src)
        self.assertIn("hole_r", shader_src)

        # 2. hd2d_particle_vfx_kit.gd: smoke erosion_progress, Ken Harris 0.017s contact, 1.0/sx, ignore time scale
        vfx_src = (GODOT_DIR / "hd2d_particle_vfx_kit.gd").read_text(encoding="utf-8")
        self.assertIn('set_shader_parameter("erosion_progress", t)', vfx_src)
        self.assertIn("0.017", vfx_src)
        self.assertIn("1.0 / sx", vfx_src)
        self.assertIn("set_ignore_time_scale(true)", vfx_src)
        self.assertIn("pow(0.76", vfx_src)

        # 3. hd2d_camera_rig.gd: reduced_motion, add_directional_trauma, quadratic trauma, post-look_at rotation.z
        cam_src = (GODOT_DIR / "hd2d_camera_rig.gd").read_text(encoding="utf-8")
        self.assertIn("@export var reduced_motion: bool = false", cam_src)
        self.assertIn("func set_reduced_motion(enabled: bool) -> void:", cam_src)
        self.assertIn("func add_directional_trauma(", cam_src)
        self.assertIn("func add_shake(", cam_src)
        self.assertIn("_trauma * _trauma", cam_src)
        self.assertIn("camera.h_offset", cam_src)
        self.assertIn("camera.v_offset", cam_src)
        self.assertIn("_zoom_punch_deg", cam_src)
        self.assertNotIn("randf_range(-_shake_intensity", cam_src)
        # Verify camera.rotation.z roll is applied AFTER camera.look_at(...)
        look_at_idx = cam_src.index("camera.look_at(global_position, Vector3.UP)")
        roll_idx = cam_src.index("camera.rotation.z +=")
        self.assertGreater(roll_idx, look_at_idx, "camera.rotation.z roll MUST be applied AFTER camera.look_at()")

        # 4. hd2d_scene_helpers.gd: Stevens audio buses, midrange carve, combinatorial footstep
        helpers_src = (GODOT_DIR / "hd2d_scene_helpers.gd").read_text(encoding="utf-8")
        self.assertIn("static func ensure_stevens_audio_buses() -> Dictionary:", helpers_src)
        self.assertIn("static func set_bgm_midrange_carve(", helpers_src)
        self.assertIn("static func pick_combinatorial_footstep(", helpers_src)
        self.assertIn("AudioEffectLimiter", helpers_src)
        self.assertIn("-0.3", helpers_src)

    def test_godot_headless_check_only_and_runtime_smoke(self) -> None:
        godot_bin = shutil.which("godot")
        if godot_bin is None:
            self.skipTest("godot binary not found on PATH")

        with tempfile.TemporaryDirectory() as tmp:
            proj = Path(tmp) / "v816_godot_check"
            (proj / "shaders").mkdir(parents=True)
            (proj / ".godot").mkdir(parents=True)
            (proj / "project.godot").write_text(
                'config_version=5\n[application]\nconfig/name="V816Check"\n',
                encoding="utf-8",
            )
            for gd_path in GODOT_DIR.glob("*.gd"):
                shutil.copy2(gd_path, proj / gd_path.name)
            for sh_path in SHADERS_DIR.glob("*.gdshader"):
                shutil.copy2(sh_path, proj / "shaders" / sh_path.name)

            # Seed global class_name cache so cross-kit class references (e.g., HD2DTiltShiftLens)
            # resolve instantaneously in headless `--check-only` and SceneTree runs without full import.
            (proj / ".godot" / "global_script_class_cache.cfg").write_text(
                'list=[{\n'
                '"base": &"CanvasLayer",\n'
                '"class": &"HD2DTiltShiftLens",\n'
                '"icon": "",\n'
                '"is_abstract": false,\n'
                '"is_tool": false,\n'
                '"language": &"GDScript",\n'
                '"path": "res://hd2d_tilt_shift_lens.gd"\n'
                '}, {\n'
                '"base": &"Node3D",\n'
                '"class": &"HD2DCameraRig",\n'
                '"icon": "",\n'
                '"is_abstract": false,\n'
                '"is_tool": false,\n'
                '"language": &"GDScript",\n'
                '"path": "res://hd2d_camera_rig.gd"\n'
                '}, {\n'
                '"base": &"Node3D",\n'
                '"class": &"HD2DParticleVFXKit",\n'
                '"icon": "",\n'
                '"is_abstract": false,\n'
                '"is_tool": false,\n'
                '"language": &"GDScript",\n'
                '"path": "res://hd2d_particle_vfx_kit.gd"\n'
                '}, {\n'
                '"base": &"RefCounted",\n'
                '"class": &"HD2DSceneHelpers",\n'
                '"icon": "",\n'
                '"is_abstract": false,\n'
                '"is_tool": false,\n'
                '"language": &"GDScript",\n'
                '"path": "res://hd2d_scene_helpers.gd"\n'
                '}]\n',
                encoding="utf-8",
            )

            # 1) `--check-only` on all 3 edited GDScript kits
            for script_name in (
                "hd2d_particle_vfx_kit.gd",
                "hd2d_camera_rig.gd",
                "hd2d_scene_helpers.gd",
            ):
                chk = subprocess.run(
                    [godot_bin, "--headless", "--path", str(proj), "--check-only", "--script", f"res://{script_name}"],
                    capture_output=True,
                    text=True,
                    timeout=25,
                )
                self.assertEqual(
                    chk.returncode,
                    0,
                    f"Godot --check-only failed for {script_name}:\n{chk.stdout}\n{chk.stderr}",
                )
                self.assertNotIn(
                    "SCRIPT ERROR",
                    chk.stderr,
                    f"Godot --check-only reported SCRIPT ERROR for {script_name}:\n{chk.stderr}",
                )

            # 2) Live headless SceneTree smoke check of all v8.16 Godot upgrades
            smoke_gd = proj / "smoke_v816.gd"
            smoke_gd.write_text(
                "extends SceneTree\n"
                "const VFXKit = preload(\"res://hd2d_particle_vfx_kit.gd\")\n"
                "const CamRig = preload(\"res://hd2d_camera_rig.gd\")\n"
                "const Helpers = preload(\"res://hd2d_scene_helpers.gd\")\n"
                "var _done := false\n"
                "func _process(_delta: float) -> bool:\n"
                "\tif _done:\n"
                "\t\treturn true\n"
                "\t_done = true\n"
                "\t# 1. Stevens audio buses + midrange carve + 4x4 combinatorial footstep\n"
                "\tvar bus_info := Helpers.ensure_stevens_audio_buses()\n"
                "\tassert(int(bus_info[\"bgm_bus_idx\"]) >= 0)\n"
                "\tassert(int(bus_info[\"sfx_bus_idx\"]) >= 0)\n"
                "\tassert(is_equal_approx(float(bus_info[\"limiter_ceiling_db\"]), -0.3))\n"
                "\tvar bus_info2 := Helpers.ensure_stevens_audio_buses()\n"
                "\tassert(bus_info[\"bgm_bus_idx\"] == bus_info2[\"bgm_bus_idx\"])\n"
                "\tassert(bus_info[\"sfx_bus_idx\"] == bus_info2[\"sfx_bus_idx\"])\n"
                "\tHelpers.set_bgm_midrange_carve(true, -8.5)\n"
                "\tvar eq := AudioServer.get_bus_effect(int(bus_info[\"bgm_bus_idx\"]), int(bus_info[\"bgm_eq_effect_idx\"])) as AudioEffectEQ6\n"
                "\tassert(eq != null and eq.get_band_gain_db(3) < -8.0)\n"
                "\tHelpers.set_bgm_midrange_carve(false)\n"
                "\tassert(is_equal_approx(eq.get_band_gain_db(3), 0.0))\n"
                "\tvar prev_c := -1\n"
                "\tfor i in range(48):\n"
                "\t\tvar fs := Helpers.pick_combinatorial_footstep(prev_c)\n"
                "\t\tassert(int(fs[\"cardinality\"]) == 16)\n"
                "\t\tassert(int(fs[\"combo_id\"]) != prev_c)\n"
                "\t\tassert(float(fs[\"toe_delay_sec\"]) >= 0.018 and float(fs[\"toe_delay_sec\"]) <= 0.026)\n"
                "\t\tprev_c = int(fs[\"combo_id\"])\n"
                "\t# 2. Camera rig directional trauma, zoom-punch, roll & reduced_motion bypass\n"
                "\tvar rig := CamRig.new()\n"
                "\troot.add_child(rig)\n"
                "\trig.add_directional_trauma(0.8, Vector2(1.0, 0.0), 1.8)\n"
                "\trig._process(0.016)\n"
                "\tassert(rig.camera.fov < rig.default_fov)\n"
                "\trig.set_reduced_motion(true)\n"
                "\trig.add_directional_trauma(0.9, Vector2(1.0, 0.0), 2.0)\n"
                "\trig._process(0.016)\n"
                "\tassert(is_equal_approx(rig.camera.h_offset, 0.0))\n"
                "\tassert(is_equal_approx(rig.camera.v_offset, 0.0))\n"
                "\tassert(is_equal_approx(rig.camera.fov, rig.default_fov))\n"
                "\t# 3. VFX smoke erosion_progress + Ken Harris hurt recoil\n"
                "\tvar vfx := VFXKit.new()\n"
                "\troot.add_child(vfx)\n"
                "\tvfx.spawn_hurt_impact(Vector3.ZERO, Vector3.LEFT, \"blade\", 1.0)\n"
                "\tvfx._process(0.04)\n"
                "\tvar saw_smoke_erosion := false\n"
                "\tfor p in vfx._particles:\n"
                "\t\tif String(p[\"kind\"]) == \"smoke\" and p[\"mat\"] is ShaderMaterial:\n"
                "\t\t\tvar ep := float((p[\"mat\"] as ShaderMaterial).get_shader_parameter(\"erosion_progress\"))\n"
                "\t\t\tassert(ep > 0.0)\n"
                "\t\t\tsaw_smoke_erosion = true\n"
                "\tassert(saw_smoke_erosion)\n"
                "\tvar actor := Node3D.new()\n"
                "\tvar sp := Sprite3D.new()\n"
                "\tactor.add_child(sp)\n"
                "\troot.add_child(actor)\n"
                "\tVFXKit.apply_hurt_recoil(actor, Vector3.LEFT, 0.4)\n"
                "\tassert(sp.modulate.r > 2.5 and sp.modulate.g > 2.5 and sp.modulate.b > 2.5)\n"
                "\tactor.free()\n"
                "\tvfx.free()\n"
                "\trig.free()\n"
                "\tprint(\"V816_GODOT_SMOKE_OK\")\n"
                "\tquit(0)\n"
                "\treturn true\n",
                encoding="utf-8",
            )
            run = subprocess.run(
                [godot_bin, "--headless", "--path", str(proj), "--script", "res://smoke_v816.gd"],
                capture_output=True,
                text=True,
                timeout=30,
            )
            self.assertEqual(run.returncode, 0, f"Godot smoke failed:\n{run.stdout}\n{run.stderr}")
            self.assertIn("V816_GODOT_SMOKE_OK", run.stdout)


if __name__ == "__main__":
    unittest.main()
