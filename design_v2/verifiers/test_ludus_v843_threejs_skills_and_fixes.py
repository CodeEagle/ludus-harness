#!/usr/bin/env python3
"""
Regression & Anti-Goodhart test suite for LUDUS-HARNESS v8.43.0:
  1. `ludus_three_vfx_and_test_hooks_kit.js`:
     - Seeded PRNG determinism, 5-beat timing grammar (50-110ms stillness hold dip + 1-3f punch +
       zero-drift scrubbable `evaluateAt(t)` + `setReducedMotion`), all 11 3D VFX topology archetypes,
       4-pack procedural VFX textures (`<=384px` desktop / `<=256px` mobile), 2-pass `opaqueGroup` vs
       `vfxRootGroup` + Peak Combat VFX Budget checks, `__THREE_GAME_TEST_HOOKS__`, and
       `__THREE_GAME_DIAGNOSTICS__`.
  2. `evidence_manifest_and_scorecard_gate.py`:
     - Fresh `run_id` enforcement + stale `run_id` rejection (`EVIDENCE_STALE_RUN_ID_REUSED`)
     - Pre-declared `(viewport, state)` slot completeness + duplicate screenshot fraud detection
     - 10-Category `0-3` AAA Visual Scorecard + 6 Hard Auto-Fails + Pixel Falsification (including
       Anti-Goodhart random noise edge spoofing interception)
     - 3 Gameplay Design Contracts (`design_brief`, `core_loop_contract`, `encounter_plan`)
     - Boolean-only `probe_asset_credentials` secret non-leakage guarantee
  3. `threejs_vfx_and_diagnostics_gate.py`:
     - NaN-safe GLSL `pow(...)` check, `Math.random()` inside `evaluateAt` ban, bloom washout check,
       Peak Combat VFX Budget enforcement, and `.glb` 3-bone limb chain & destructive scale checks.
  4. Introspection Remediation Fixes (`design_v2/38_...` -> `v8.43.0`):
     - `ai_and_arch_gate.py` linear-time completion on nested `Math.min(...)` expressions (0 ReDoS)
     - `art_direction_v5_gate.py` native `hd2d_html_threejs_diorama`, `palette_oklch`, and `camera_and_scale.pitch_deg`
     - `ux_audio_a11y_gate.py` state-driven onboarding recognition (`onboarding_step` / `advanceOnboarding`)
     - `cinematic_25d_gate.py` recursive `public/assets/cast/*.glb` discovery
     - `anim_motion_gate.py` biomechanics-verified `*_pipeline_manifest.json` subtle idle & micro-clip support
       while still blocking duplicate-frame fraud (`ANIM_STATIC_DUPLICATE_FRAMES`)
     - `hd2d_rules/combat_and_commercial.py` theme-agnostic generic secondary gameplay loops (`SECONDARY_GAMEPLAY_LOOPS`)
     - `ludus_v6_triangulation_audit.py` skipping `_orm.png` & `_360_turnaround_8view.png` and running native Pillar 7
"""
from __future__ import annotations

import json
import os
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

VERIFIERS_DIR = Path(__file__).resolve().parent
REPO_ROOT = VERIFIERS_DIR.parents[1]
RUNTIME_DIR = REPO_ROOT / "design_v2" / "runtime"
NEW_KIT_JS = RUNTIME_DIR / "ludus_three_vfx_and_test_hooks_kit.js"

for _p in (str(REPO_ROOT), str(VERIFIERS_DIR)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import ai_and_arch_gate  # noqa: E402
import anim_motion_gate  # noqa: E402
import art_direction_v5_gate  # noqa: E402
import cinematic_25d_gate  # noqa: E402
import evidence_manifest_and_scorecard_gate as ev_gate  # noqa: E402
import hd2d_godot_gate  # noqa: E402
import ludus  # noqa: E402
import ludus_v6_triangulation_audit as tri_audit  # noqa: E402
import threejs_vfx_and_diagnostics_gate as vfx_gate  # noqa: E402
import ux_audio_a11y_gate  # noqa: E402


def _resolve_node_bin() -> str:
    candidates = ["node", "/opt/homebrew/bin/node", "/usr/local/bin/node"]
    try:
        nvm_root = Path.home() / ".nvm" / "versions" / "node"
        if nvm_root.is_dir():
            for p in sorted(nvm_root.glob("*/bin/node"), reverse=True):
                candidates.append(str(p))
    except OSError:
        pass
    for cand in candidates:
        if "/" in cand:
            try:
                if Path(cand).is_file():
                    return cand
            except OSError:
                continue
        else:
            found = shutil.which(cand)
            if found:
                return found
    raise RuntimeError("Node.js binary not found")


def _make_rich_authored_scene_png(path: Path, width: int = 320, height: int = 180, variant: int = 0) -> None:
    """Synthesize a multi-plane, high-contrast authored scene with coherent geometric silhouettes."""
    im = Image.new("RGB", (width, height), (14, 20, 34))
    dr = ImageDraw.Draw(im)
    # Multi-band dusk sky gradient
    for y in range(height // 2):
        r = min(255, 22 + y + variant * 7)
        g = min(255, 28 + int(y * 0.8))
        b = min(255, 58 + int(y * 1.3))
        dr.line([(0, y), (width - 1, y)], fill=(r, g, b))
    # Stone plaza + wet reflection bands
    for y in range(height // 2, height):
        t = y - height // 2
        dr.line([(0, y), (width - 1, y)], fill=(34 + (t % 29) * 2, 42 + (t % 23) * 2, 54 + (t % 19) * 2))
    # Architectural silhouettes, arches, and lit windows (strong coherent edges + contrast > 140)
    for bx in range(16, width - 24, 52):
        bh = 50 + ((bx + variant * 13) % 45)
        dr.rectangle([bx, height // 2 - bh, bx + 36, height // 2 + 18], fill=(58, 46, 40), outline=(212, 178, 118), width=2)
        dr.rectangle([bx + 8, height // 2 - bh + 12, bx + 16, height // 2 - bh + 26], fill=(248, 214, 132))
        dr.rectangle([bx + 22, height // 2 - bh + 12, bx + 30, height // 2 - bh + 26], fill=(110, 218, 238))
    # Foreground hero & combat arc
    hx = 110 + variant * 28
    dr.polygon([(hx, 136), (hx + 18, 92), (hx + 36, 136)], fill=(224, 92, 68), outline=(252, 240, 210))
    dr.arc([hx - 24, 78, hx + 62, 148], start=200, end=345, fill=(255, 245, 196), width=3)
    path.parent.mkdir(parents=True, exist_ok=True)
    im.save(path)


def _build_skinned_limb_glb(
    *,
    leg_bones: int = 3,
    arm_bones: int = 3,
    scale_factor: float = 1.0,
    child_translation_stretch: float = 0.0,
) -> bytes:
    """Synthesize a minimal valid glTF 2.0 binary `.glb` with configurable limb bone chains & animation tracks."""
    nodes = [{"name": "Hips", "children": []}]
    joints = [0]

    prev = 0
    leg_names = ["Thigh_L", "Shin_L", "Foot_L"]
    for i in range(leg_bones):
        idx = len(nodes)
        nodes[prev].setdefault("children", []).append(idx)
        nodes.append({"name": leg_names[min(i, len(leg_names) - 1)], "translation": [0.0, -0.42, 0.0]})
        joints.append(idx)
        prev = idx

    prev_a = 0
    arm_names = ["UpperArm_L", "ForeArm_L", "Hand_L"]
    for i in range(arm_bones):
        idx = len(nodes)
        nodes[prev_a].setdefault("children", []).append(idx)
        nodes.append({"name": arm_names[min(i, len(arm_names) - 1)], "translation": [0.30, 0.0, 0.0]})
        joints.append(idx)
        prev_a = idx

    target_child = 1 if len(nodes) > 1 else 0
    times = struct.pack("<2f", 0.0, 0.5)
    scales = struct.pack("<6f", 1.0, 1.0, 1.0, scale_factor, scale_factor, scale_factor)
    trans_y = -0.42 * (1.0 + child_translation_stretch)
    translations = struct.pack("<6f", 0.0, -0.42, 0.0, 0.0, trans_y, 0.0)
    bin_blob = times + scales + translations

    gltf = {
        "asset": {"version": "2.0"},
        "nodes": nodes,
        "skins": [{"joints": joints}],
        "buffers": [{"byteLength": len(bin_blob)}],
        "bufferViews": [
            {"buffer": 0, "byteOffset": 0, "byteLength": 8},
            {"buffer": 0, "byteOffset": 8, "byteLength": 24},
            {"buffer": 0, "byteOffset": 32, "byteLength": 24},
        ],
        "accessors": [
            {"bufferView": 0, "componentType": 5126, "count": 2, "type": "SCALAR"},
            {"bufferView": 1, "componentType": 5126, "count": 2, "type": "VEC3"},
            {"bufferView": 2, "componentType": 5126, "count": 2, "type": "VEC3"},
        ],
        "animations": [
            {
                "name": "walk",
                "samplers": [
                    {"input": 0, "output": 1, "interpolation": "LINEAR"},
                    {"input": 0, "output": 2, "interpolation": "LINEAR"},
                ],
                "channels": [
                    {"sampler": 0, "target": {"node": target_child, "path": "scale"}},
                    {"sampler": 1, "target": {"node": target_child, "path": "translation"}},
                ],
            }
        ],
    }
    jb = json.dumps(gltf, separators=(",", ":")).encode("utf-8")
    while len(jb) % 4 != 0:
        jb += b" "
    while len(bin_blob) % 4 != 0:
        bin_blob += b"\x00"
    total = 12 + 8 + len(jb) + 8 + len(bin_blob)
    return (
        struct.pack("<III", 0x46546C67, 2, total)
        + struct.pack("<II", len(jb), 0x4E4F534A)
        + jb
        + struct.pack("<II", len(bin_blob), 0x004E4942)
        + bin_blob
    )


class TestLudusV843ThreeJsSkillsAndFixes(unittest.TestCase):
    def test_01_version_cli_and_doctor(self) -> None:
        self.assertEqual(ludus.__version__, "8.43.0")
        doc_proc = subprocess.run(
            [sys.executable, "-m", "ludus", "doctor", "--json"],
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(doc_proc.returncode, 0, f"ludus doctor failed:\n{doc_proc.stderr}\n{doc_proc.stdout}")
        payload = json.loads(doc_proc.stdout)
        self.assertTrue(payload["ok"])
        self.assertEqual(payload["harness_version"], "8.43.0")
        self.assertGreaterEqual(payload["web_kits"]["kits_count"], 19)

        for subcmd in ("cinematic-25d-gate", "evidence-gate", "three-vfx-gate"):
            hp = subprocess.run(
                [sys.executable, "-m", "ludus", subcmd, "--help"],
                cwd=str(REPO_ROOT),
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(hp.returncode, 0, f"{subcmd} --help failed: {hp.stderr}")

    def test_02_node_three_vfx_and_test_hooks_kit(self) -> None:
        node_bin = _resolve_node_bin()
        chk = subprocess.run([node_bin, "--check", str(NEW_KIT_JS)], capture_output=True, text=True, check=False)
        self.assertEqual(chk.returncode, 0, chk.stderr)

        script = f"""
        const assert = require('node:assert');
        const Kit = require({json.dumps(str(NEW_KIT_JS))});
        assert.strictEqual(Kit.KIT_VERSION, '8.43.0');

        // 1. Seeded PRNG determinism
        const r1 = Kit.createSeededRng(2026);
        const r2 = Kit.createSeededRng(2026);
        for (let i = 0; i < 12; i += 1) {{
          assert.strictEqual(r1.nextFloat(), r2.nextFloat());
        }}

        // 2. 5-Beat Timing Grammar + 50-110ms stillness hold dip + deterministic scrubbable evaluateAt(t)
        const tl = Kit.createFiveBeatVfxTimeline({{
          anticipationSec: 0.10,
          telegraphSec: 0.15,
          holdDipMs: 80,
          punchFrames: 2,
          sustainedPayloadSec: 0.20,
          coolingAftermathSec: 0.30,
        }});
        assert.strictEqual(tl.holdDipMs, 80);
        const sAnt = Object.assign({{}}, tl.evaluateAt(0.05));
        assert.strictEqual(sAnt.beat, 'anticipation');
        const sHold = Object.assign({{}}, tl.evaluateAt(0.28));
        assert.strictEqual(sHold.beat, 'hold_impact_climax');
        assert.strictEqual(sHold.inStillnessHoldDip, true);
        assert.ok(sHold.energy < 0.20, 'Stillness dip must drop energy before impact punch');
        const sPunch = Object.assign({{}}, tl.evaluateAt(0.34));
        assert.strictEqual(sPunch.inImpactPunch, true);
        assert.strictEqual(sPunch.energy, 1.0);
        // Scrubbing backward to 0.28 must reproduce exact identical values
        const sHoldAgain = Object.assign({{}}, tl.evaluateAt(0.28));
        assert.strictEqual(sHoldAgain.energy, sHold.energy);

        tl.setReducedMotion(true);
        const sPunchRm = Object.assign({{}}, tl.evaluateAt(0.34));
        assert.ok(sPunchRm.impactPostIntensity < sPunch.impactPostIntensity * 0.5);

        // 3. All 11 Anti-"Spinning-Circle" 3D topology archetypes build valid BufferGeometry
        class MockGeom {{ constructor() {{ this.userData = {{}}; }} }}
        const MockTHREE = {{
          BufferGeometry: MockGeom,
          Group: class {{ constructor() {{ this.children = []; }} add(c) {{ this.children.push(c); }} }},
          PointLight: class {{ constructor() {{ this.visible = false; this.intensity = 0; this.position = {{ set() {{}} }}; this.color = {{ setHex() {{}} }}; }} }},
        }};
        assert.strictEqual(Kit.TOPOLOGY_ARCHETYPES.length, 11);
        for (const arch of Kit.TOPOLOGY_ARCHETYPES) {{
          const g = Kit.createVfxTopologyGeometry(MockTHREE, arch, {{ radius: 1.5, height: 1.0 }});
          assert.strictEqual(g.userData.vfxTopologyArchetype, arch);
          assert.ok(g.attributes.position.count >= 4);
        }}

        // 4. Shared 4-texture procedural pack enforces <=384 desktop and <=256 mobile caps
        const deskPack = Kit.createProceduralVfxTexturePack(MockTHREE, {{ isMobile: false, size: 999 }});
        assert.strictEqual(deskPack.size, 384);
        assert.strictEqual(deskPack.textureCount, 4);
        const mobPack = Kit.createProceduralVfxTexturePack(MockTHREE, {{ isMobile: true, size: 999 }});
        assert.strictEqual(mobPack.size, 256);

        // 5. 2-Pass Opaque vs VFX Stage + Peak Combat Budget
        const stage = Kit.createTwoPassVfxStage(MockTHREE, {{ isMobile: false }});
        assert.notStrictEqual(stage.opaqueGroup, stage.vfxRootGroup);
        assert.strictEqual(stage.checkBudget({{ drawCalls: 32, maxProceduralTexturePx: 256, activePointLights: 2, fullscreenOverdrawPasses: 2 }}).ok, true);
        assert.strictEqual(stage.checkBudget({{ drawCalls: 58, maxProceduralTexturePx: 512, activePointLights: 5, fullscreenOverdrawPasses: 4 }}).ok, false);

        // 6. Browser test hooks & diagnostics
        const fakeWin = {{}};
        let simSteps = 0;
        const hooks = Kit.installThreeGameTestHooks(fakeWin, {{
          onStepFixedFrame: () => {{ simSteps += 1; }},
        }});
        assert.strictEqual(hooks.setSeed(4242).seed, 4242);
        assert.strictEqual(hooks.setState('gameplay').state, 'gameplay');
        assert.strictEqual(hooks.setPausedForScreenshot(true).pausedForScreenshot, true);
        hooks.stepFixedFrames(5, 1 / 60);
        assert.strictEqual(simSteps, 5);

        const diagCtrl = Kit.createThreeGameDiagnostics(fakeWin, {{ initialState: 'gameplay' }});
        diagCtrl.update({{ info: {{ render: {{ calls: 18, triangles: 9400 }}, memory: {{ textures: 12, geometries: 14 }} }} }}, {{
          score: 250,
          frameTimeMs: 8.4,
          playerPosition: {{ x: 1.5, y: 0, z: -2.25 }},
        }});
        assert.strictEqual(fakeWin.__THREE_GAME_DIAGNOSTICS__.drawCalls, 18);
        assert.strictEqual(fakeWin.__THREE_GAME_DIAGNOSTICS__.score, 250);
        console.log('V843_KIT_OK');
        """
        proc = subprocess.run([node_bin, "-e", script], capture_output=True, text=True, check=False)
        self.assertEqual(proc.returncode, 0, f"Node check failed:\n{proc.stderr}\n{proc.stdout}")
        self.assertIn("V843_KIT_OK", proc.stdout)

    def test_03_evidence_manifest_scorecard_and_anti_goodhart_falsification(self) -> None:
        # Boolean-only credential probe must NEVER expose secret values
        fake_secret = "SUPER_SECRET_VALUE_DO_NOT_LEAK_998877"
        probe = ev_gate.probe_asset_credentials({"GEMINI_API_KEY": fake_secret, "TRIPO_API_KEY": ""})
        serialized = json.dumps(probe)
        self.assertNotIn(fake_secret, serialized)
        self.assertEqual(probe["credentials"]["GEMINI_API_KEY"], "SET")
        self.assertEqual(probe["credentials"]["TRIPO_API_KEY"], "MISSING")

        with tempfile.TemporaryDirectory(prefix="ludus_v843_ev_") as td:
            root = Path(td)
            art_dir = root / "artifacts"
            _make_rich_authored_scene_png(art_dir / "desktop_gameplay.png", 320, 180, variant=0)
            _make_rich_authored_scene_png(art_dir / "desktop_pause.png", 320, 180, variant=2)

            premium_scores = {cat: 2.5 for cat in ev_gate.SCORECARD_10_CATEGORIES}
            manifest = {
                "run_id": "run_20261221_pass_01",
                "historical_run_ids": ["run_20261220_old"],
                "target_tier": "Premium",
                "declared_slots": [
                    {"viewport": "desktop", "state": "gameplay"},
                    {"viewport": "desktop", "state": "pause"},
                ],
                "captures": [
                    {
                        "viewport": "desktop",
                        "state": "gameplay",
                        "path": "artifacts/desktop_gameplay.png",
                        "run_id": "run_20261221_pass_01",
                        "real_input": True,
                        "expected_width": 320,
                        "expected_height": 180,
                    },
                    {
                        "viewport": "desktop",
                        "state": "pause",
                        "path": "artifacts/desktop_pause.png",
                        "run_id": "run_20261221_pass_01",
                        "expected_width": 320,
                        "expected_height": 180,
                    },
                ],
                "renderer_diagnostics": {
                    "frame": 240,
                    "drawCalls": 24,
                    "triangles": 14200,
                    "frameTimeMs": 7.8,
                },
                "visual_scorecard": premium_scores,
                "gameplay_contracts": {
                    "design_brief": {
                        "aesthetic_anchor": "Tactile dusk diorama",
                        "repeat_loop_sec": 14,
                        "session_escalation_min": 3,
                    },
                    "core_loop_contract": {
                        "verb": "parry_and_counter",
                        "objective": "shatter_wardens",
                        "pressure": "stamina_and_flankers",
                        "reward": "focus_surge",
                        "failure_cost": "shield_crack",
                        "code_bindings": {
                            "verb": "src/combat.js:tryParry",
                            "objective": "src/stage.js:checkWardensCleared",
                            "pressure": "src/ai.js:stepFlankPressure",
                            "reward": "src/combat.js:grantFocusSurge",
                            "failure_cost": "src/combat.js:applyShieldCrack",
                        },
                    },
                    "encounter_plan": {
                        "escalation_beat_sec": 35,
                        "recovery_beats": ["courtyard_fountain_breather"],
                    },
                },
            }
            mpath = art_dir / "evidence.json"
            mpath.write_text(json.dumps(manifest, indent=2), encoding="utf-8")

            ok_res = ev_gate.audit_evidence_manifest(mpath, project_root=root)
            self.assertTrue(ok_res["passed"], f"Expected clean evidence pass, got: {ok_res}")

            # Cheat 1: Reusing stale historical run_id
            stale_res = ev_gate.audit_evidence_manifest(
                mpath, project_root=root, previous_run_ids=["run_20261221_pass_01"]
            )
            self.assertFalse(stale_res["passed"])
            self.assertTrue(any("EVIDENCE_STALE_RUN_ID_REUSED" in v for v in stale_res["violations"]))

            # Cheat 2: Deleting a failing capture while declared_slots still requires it
            cheat_missing = json.loads(json.dumps(manifest))
            cheat_missing["captures"] = [cheat_missing["captures"][0]]
            mpath.write_text(json.dumps(cheat_missing), encoding="utf-8")
            miss_res = ev_gate.audit_evidence_manifest(mpath, project_root=root)
            self.assertFalse(miss_res["passed"])
            self.assertTrue(any("EVIDENCE_MISSING_DECLARED_SLOT" in v for v in miss_res["violations"]))

            # Cheat 3: Copying exact same screenshot across `gameplay` and `pause`
            shutil.copy2(art_dir / "desktop_gameplay.png", art_dir / "desktop_pause.png")
            mpath.write_text(json.dumps(manifest), encoding="utf-8")
            dup_res = ev_gate.audit_evidence_manifest(mpath, project_root=root)
            self.assertFalse(dup_res["passed"])
            self.assertTrue(any("EVIDENCE_DUPLICATE_SCREENSHOT_ACROSS_STATES" in v for v in dup_res["violations"]))

            # Cheat 4: Inflated self-score (`world_and_environment: 3`) on flat monotone fog canvas
            _make_rich_authored_scene_png(art_dir / "desktop_pause.png", 320, 180, variant=3)
            Image.new("RGB", (320, 180), (24, 26, 30)).save(art_dir / "desktop_gameplay.png")
            flat_res = ev_gate.audit_evidence_manifest(mpath, project_root=root)
            self.assertFalse(flat_res["passed"])
            self.assertTrue(any("SCORECARD_FALSIFIED_BY_PIXELS" in v for v in flat_res["violations"]))

            # Cheat 5: Random salt-and-pepper noise trying to spoof `edge_density >= 0.04` & `entropy >= 3.0`
            rng = np.random.default_rng(99)
            noise_img = np.full((180, 320, 3), 30, dtype=np.uint8)
            pepper_mask = rng.random((180, 320)) < 0.08
            noise_img[pepper_mask] = rng.integers(80, 255, size=(int(np.sum(pepper_mask)), 3), dtype=np.uint8)
            Image.fromarray(noise_img, "RGB").save(art_dir / "desktop_gameplay.png")
            noise_res = ev_gate.audit_evidence_manifest(mpath, project_root=root)
            self.assertFalse(noise_res["passed"])
            self.assertTrue(
                any(
                    "SCORECARD_FALSIFIED_NOISE_SPOOFED_EDGES" in v or "SCORECARD_FALSIFIED_BY_PIXELS" in v
                    for v in noise_res["violations"]
                ),
                f"Expected random noise spoofing to be caught, got: {noise_res}",
            )

    def test_04_threejs_vfx_diagnostics_and_glb_limb_chain_gate(self) -> None:
        with tempfile.TemporaryDirectory(prefix="ludus_v843_vfx_") as td:
            root = Path(td)
            (root / "assets").mkdir()
            (root / "src").mkdir()

            # Valid 3-bone arm & leg GLB passes
            good_glb = root / "assets" / "hero.glb"
            good_glb.write_bytes(_build_skinned_limb_glb(leg_bones=3, arm_bones=3))
            self.assertTrue(vfx_gate.audit_glb_limb_chain_and_clip_scale(good_glb)["passed"])

            # Bad 1-bone warped leg GLB fails
            bad_leg_glb = root / "assets" / "warped.glb"
            bad_leg_glb.write_bytes(_build_skinned_limb_glb(leg_bones=1, arm_bones=3))
            bad_leg_rep = vfx_gate.audit_glb_limb_chain_and_clip_scale(bad_leg_glb)
            self.assertFalse(bad_leg_rep["passed"])
            self.assertTrue(any("GLB_SHALLOW_LIMB_CHAIN" in v for v in bad_leg_rep["violations"]))
            bad_leg_glb.unlink()

            # Destructive bone scale track fails
            bad_scale_glb = root / "assets" / "crushed.glb"
            bad_scale_glb.write_bytes(_build_skinned_limb_glb(leg_bones=3, arm_bones=3, scale_factor=0.05))
            bad_scale_rep = vfx_gate.audit_glb_limb_chain_and_clip_scale(bad_scale_glb)
            self.assertFalse(bad_scale_rep["passed"])
            self.assertTrue(any("GLB_DESTRUCTIVE_BONE_SCALE_TRACK" in v for v in bad_scale_rep["violations"]))
            bad_scale_glb.unlink()

            # Compliant Three.js app source passes strict + require_hooks_and_ui
            (root / "src" / "app.js").write_text(
                """
                const VfxKit = window.LudusThreeVfxAndTestHooksKit;
                VfxKit.installThreeGameTestHooks(window, {});
                VfxKit.createThreeGameDiagnostics(window, {});
                const UI_STATES = ['gameplay', 'pause', 'settings', 'fail_retry', 'win_milestone', 'loading', 'touch_controls'];
                const stage = VfxKit.createTwoPassVfxStage(THREE, {});
                const tl = VfxKit.createFiveBeatVfxTimeline({});
                tl.setReducedMotion(false);
                const frag = 'varying vec2 vUv; void main() { float rim = pow(max(0.0001, 1.0 - vUv.x), 2.2); gl_FragColor = vec4(vec3(rim), 1.0); }';
                function cleanup(mesh) { mesh.geometry.dispose(); }
                """,
                encoding="utf-8",
            )
            tel_ok = root / "tel_ok.json"
            tel_ok.write_text(
                json.dumps({
                    "drawCalls": 28,
                    "maxProceduralTexturePx": 256,
                    "activePointLights": 2,
                    "fullscreenOverdrawPasses": 2,
                    "impactPostDormantWhenIdle": True,
                }),
                encoding="utf-8",
            )
            res_ok = vfx_gate.evaluate_threejs_vfx_and_diagnostics(
                root, telemetry_path=tel_ok, platform="desktop", enforce_strict=True, enforce_hooks_and_ui=True
            )
            self.assertTrue(res_ok["passed"], f"Expected clean pass, got: {res_ok}")

            # Inject unsafe GLSL pow, Math.random in evaluateAt, and over-budget mobile drawCalls
            (root / "src" / "bad_vfx.js").write_text(
                """
                const badEffect = {
                  evaluateAt(t) { return t * Math.random(); }
                };
                const badFrag = 'varying float vNdotV; void main() { float f = pow(1.0 - vNdotV, 3.0); gl_FragColor = vec4(f); }';
                """,
                encoding="utf-8",
            )
            res_bad = vfx_gate.evaluate_threejs_vfx_and_diagnostics(
                root, telemetry_path=tel_ok, platform="mobile", enforce_strict=True, enforce_hooks_and_ui=True
            )
            self.assertFalse(res_bad["passed"])
            joined = "\n".join(res_bad["issues"])
            self.assertIn("VFX_NON_DETERMINISTIC_MATH_RANDOM_IN_EVALUATE_AT", joined)
            self.assertIn("VFX_GLSL_UNSAFE_POW_NAN_RISK", joined)
            self.assertIn("VFX_PEAK_DRAW_CALLS_EXCEEDED:mobile", joined)

    def test_05_introspection_remediation_fixes(self) -> None:
        # Fix A: ai_and_arch_gate ReDoS linear-time guarantee (< 0.25s on pathological Math.min)
        with tempfile.TemporaryDirectory(prefix="ludus_v843_redos_") as td:
            bad_js = Path(td) / "pathological.js"
            nested = "Math.min(" + ("a + b * c + " * 40) + "nestedCall(1, 2), otherDynamicBound);\n"
            bad_js.write_text("requestAnimationFrame(tick);\n" + nested * 8, encoding="utf-8")
            t0 = time.perf_counter()
            res = ai_and_arch_gate.audit_ai_and_arch_static([bad_js], enforce_strict=False)
            elapsed = time.perf_counter() - t0
            self.assertLess(elapsed, 0.35, f"ReDoS regression: took {elapsed:.3f}s")
            self.assertFalse(res["has_dt_clamp"])

            good_js = Path(td) / "clamped.js"
            good_js.write_text("requestAnimationFrame(tick); const dt = Math.min((now - last) / 1000, 0.05);\n", encoding="utf-8")
            self.assertTrue(ai_and_arch_gate.audit_ai_and_arch_static([good_js])["has_dt_clamp"])

        # Fix B: art_direction_v5_gate supports hd2d_html_threejs_diorama, palette_oklch & camera_and_scale.pitch_deg
        with tempfile.TemporaryDirectory(prefix="ludus_v843_art_") as td:
            root = Path(td)
            (root / "audit").mkdir()
            Image.new("RGB", (64, 64), (40, 50, 70)).save(root / "audit" / "north_star_style_frame.png")
            (root / "ART_BIBLE.json").write_text(
                json.dumps({
                    "visual_medium_track": "hd2d_html_threejs_diorama",
                    "palette_oklch": {
                        "dominant_ground": [0.35, 0.04, 240],
                        "secondary_timber": [0.48, 0.07, 65],
                        "shadow_indigo": [0.22, 0.05, 260],
                        "accent_lantern": [0.78, 0.15, 75],
                    },
                    "camera_and_scale": {"pitch_deg": 55.0},
                }),
                encoding="utf-8",
            )
            art_res = art_direction_v5_gate.audit_art_direction_v5(
                [], project_root=root, genre="tower_defense", enforce_v5_strict=True
            )
            self.assertTrue(art_res["taste_v5_ok"], f"Expected strict art_direction_v5 pass: {art_res}")
            self.assertEqual(art_res["visual_medium_track"], "hd2d_html_threejs_diorama")

        # Fix C: ux_audio_a11y_gate recognizes custom state-driven onboarding
        with tempfile.TemporaryDirectory(prefix="ludus_v843_ux_") as td:
            js_p = Path(td) / "main.js"
            js_p.write_text(
                "function advanceOnboarding(state) { state.onboarding_step += 1; }\n",
                encoding="utf-8",
            )
            ux_res = ux_audio_a11y_gate.audit_ux_audio_a11y_v58([js_p], enforce_strict=False)
            self.assertTrue(ux_res["has_contextual_onboarding"])

        # Fix D: cinematic_25d_gate discovers nested public/assets/cast/*.glb alongside top-level public/assets/*.glb
        with tempfile.TemporaryDirectory(prefix="ludus_v843_cin_") as td:
            root = Path(td)
            (root / "public" / "assets" / "cast").mkdir(parents=True)
            (root / "public" / "assets" / "prop.glb").write_bytes(b"glTF" + b"\x00" * 16)
            (root / "public" / "assets" / "cast" / "hero.glb").write_bytes(b"glTF" + b"\x00" * 16)
            found_glbs = {p.name for p in cinematic_25d_gate._find_project_glbs(root)}
            self.assertEqual(found_glbs, {"prop.glb", "hero.glb"})

        # Fix E: anim_motion_gate honors passed 3D character_360_pipeline_manifest.json subtle idle while still blocking duplicate-frame fraud
        with tempfile.TemporaryDirectory(prefix="ludus_v843_anim_") as td:
            root = Path(td)
            # Build 4-frame subtle breathing idle (36x20 torso shifting 1px vertically -> exact d_bar = 72/108 = 0.6667 texel, in [0.45, 0.75))
            alb = np.zeros((64, 256, 4), dtype=np.uint8)
            shifts = [0, 1, 2, 1]
            for idx, dy in enumerate(shifts):
                ox = idx * 64
                alb[20 + dy : 40 + dy, ox + 14 : ox + 50] = (180, 190, 210, 255)
            Image.fromarray(alb, "RGBA").save(root / "hero_albedo.png")
            atlas_doc = {
                "schema": "ludus.actor_atlas.v2",
                "cell_w": 64,
                "cell_h": 64,
                "files": {"albedo": "hero_albedo.png"},
                "animations": {
                    "idle": {
                        "row": 0,
                        "fps": 6,
                        "loop": True,
                        "role": "idle",
                        "frames": [
                            {"rect": [i * 64, 0, 64, 64], "duration_frames": 8} for i in range(4)
                        ],
                    }
                },
            }
            atlas_p = root / "hero_atlas.json"
            atlas_p.write_text(json.dumps(atlas_doc), encoding="utf-8")

            # Without passed 3D pipeline manifest, subtle 0.5-texel idle is flagged as subpixel frozen
            no_pipe = anim_motion_gate.audit_actor_atlas_motion(atlas_p)
            self.assertFalse(no_pipe["anim_motion_ok"])

            # With passed `ludus.character_360_pipeline_manifest.v1`, subtle breathing passes
            (root / "hero_pipeline_manifest.json").write_text(
                json.dumps({"schema": "ludus.character_360_pipeline_manifest.v1", "passed": True}),
                encoding="utf-8",
            )
            with_pipe = anim_motion_gate.audit_actor_atlas_motion(atlas_p)
            self.assertTrue(with_pipe["anim_motion_ok"], f"Expected 3D-biomechanics idle pass: {with_pipe}")

            # Anti-Goodhart: identical static duplicated frames MUST STILL FAIL even with pipeline manifest!
            static_alb = np.zeros((64, 256, 4), dtype=np.uint8)
            for idx in range(4):
                ox = idx * 64
                static_alb[14:54, ox + 20 : ox + 44] = (180, 190, 210, 255)
            Image.fromarray(static_alb, "RGBA").save(root / "hero_albedo.png")
            fraud_res = anim_motion_gate.audit_actor_atlas_motion(atlas_p)
            self.assertFalse(fraud_res["anim_motion_ok"])
            self.assertTrue(any("ANIM_STATIC_DUPLICATE_FRAMES" in x for x in fraud_res["issues"]))

        # Fix F: Theme-agnostic SECONDARY_GAMEPLAY_LOOPS satisfies Godot Rules 67-72 without folklore lock-in
        with tempfile.TemporaryDirectory(prefix="ludus_v843_gd_") as td:
            groot = Path(td)
            (groot / "project.godot").write_text('config_version=5\n[application]\nconfig/name="SciFiHD2D"\n', encoding="utf-8")
            (groot / "scripts").mkdir()
            (groot / "assets" / "icons").mkdir(parents=True)
            (groot / "assets" / "cg").mkdir(parents=True)
            for i in range(12):
                Image.new("RGBA", (32, 32), (100 + i * 8, 140, 200, 255)).save(groot / "assets" / "icons" / f"icon_mod_{i}.png")
            for i in range(8):
                Image.new("RGBA", (320, 180), (40 + i * 10, 60, 90, 255)).save(groot / "assets" / "cg" / f"cg_activity_{i}.png")
            (groot / "scripts" / "campaign_loops.gd").write_text(
                """extends Node
const CHAPTER_ORDER := ["ch1_dock", "ch2_orbit", "ch3_reef", "ch4_vault", "ch5_core", "ch6_zenith"]
const SECONDARY_GAMEPLAY_LOOPS := {
    "relic_decoding": {"catalog": "RELIC_DECODE_CATALOG", "action": "decode_relic", "state": "decoded_relics"},
    "synth_brewing": {"catalog": "SYNTH_TONIC_CATALOG", "action": "brew_synth_tonic", "state": "active_tonic_buff"},
    "astro_navigation": {"catalog": "ASTRO_NAV_CHARTS", "action": "plot_astro_chart", "state": "active_nav_vector"},
    "drone_salvage": {"catalog": "DRONE_SALVAGE_ROUTES", "action": "dispatch_salvage_drone", "state": "completed_drone_runs"},
    "blueprint_etching": {"catalog": "BLUEPRINT_ETCH_CATALOG", "action": "etch_blueprint", "state": "etched_blueprints"},
    "cipher_puzzles": {"catalog": "CIPHER_PUZZLE_TRIALS", "action": "solve_cipher_trial", "state": "solved_ciphers"},
    "hydroponic_bay": {"catalog": "HYDROPONIC_BAY_CROPS", "action": "harvest_hydro_bay", "state": "active_hydro_blessing"},
    "crew_mementos": {"catalog": "CREW_MEMENTO_CATALOG", "action": "gift_crew_memento", "state": "gifted_mementos"},
    "convoy_contracts": {"catalog": "CONVOY_FREIGHT_ROUTES", "action": "dispatch_freight_convoy", "state": "completed_convoys"},
    "squad_doctrines": {"catalog": "SQUAD_DOCTRINE_CATALOG", "action": "set_squad_doctrine", "state": "active_squad_doctrine"},
    "holo_dramas": {"catalog": "HOLO_DRAMA_REPERTOIRE", "action": "stage_holo_drama", "state": "staged_holo_dramas"},
    "combat_stances": {"catalog": "COMBAT_STANCE_MASTERIES", "action": "master_combat_stance", "state": "active_stance_mastery"},
}
func register_secondary_loop(loop_id: String) -> bool:
    return SECONDARY_GAMEPLAY_LOOPS.has(loop_id)
""",
                encoding="utf-8",
            )
            gd_res = hd2d_godot_gate.audit_hd2d_godot_project(groot)
            self.assertTrue(gd_res["has_curio_appraisal_and_tea_ceremony_system"])
            self.assertTrue(gd_res["has_celestial_divination_and_expedition_realms"])
            self.assertTrue(gd_res["has_woodblock_folio_and_lantern_riddle_system"])
            self.assertTrue(gd_res["has_spirit_homestead_and_companion_keepsakes"])
            self.assertTrue(gd_res["has_caravan_trade_and_tactical_formations"])
            self.assertTrue(gd_res["has_shadow_puppet_theatre_and_opera_repertoire"])

        # Fix G: ludus_v6_triangulation_audit skips _orm.png & _360_turnaround_8view.png and mounts native Pillar 7
        with tempfile.TemporaryDirectory(prefix="ludus_v843_tri_") as td:
            troot = Path(td)
            (troot / "public" / "assets").mkdir(parents=True)
            (troot / "src").mkdir()
            (troot / "ART_BIBLE.json").write_text(
                json.dumps({"visual_medium_track": "cinematic_25d_pixel_pbr"}),
                encoding="utf-8",
            )
            (troot / "src" / "main.js").write_text(
                "function tick() { createPixelNoir3DActor({}); requestAnimationFrame(tick); }\n",
                encoding="utf-8",
            )
            # Multi-panel turnaround sheet and ORM texture map that would fail single-sprite silhouette audit if not skipped
            orm_sheet = Image.new("RGBA", (256, 64), (0, 0, 0, 0))
            for k in range(8):
                ImageDraw.Draw(orm_sheet).ellipse([k * 32 + 4, 8, k * 32 + 24, 56], fill=(120, 180, 90, 255))
            orm_sheet.save(troot / "public" / "assets" / "hero_orm.png")
            orm_sheet.save(troot / "public" / "assets" / "hero_360_turnaround_8view.png")
            tri_rep = tri_audit.run_v6_triangulation_audit(troot, genre="platformer_action", enforce_strict=False)
            self.assertEqual(tri_rep["pillars_total"], 7)
            self.assertTrue(any(p["pillar"].startswith("7. Cinematic 2.5D") for p in tri_rep["pillars"]))
            p2 = next(p for p in tri_rep["pillars"] if p["pillar"].startswith("2."))
            self.assertEqual(p2["metrics"]["sprites_audited"], 0)
            self.assertTrue(p2["metrics"]["uses_living_or_skeletal"])

    def test_06_public_repo_hygiene_on_v843_artifacts(self) -> None:
        user_home_frag = "/" + "Users/" + "lincoln"
        lan_ip_frag = "192." + "168."
        tok_a = "gh" + "o_"
        tok_b = "gh" + "p_"
        tok_c = "sk" + "-"
        forbidden_re = re.compile(
            rf"(?:{re.escape(user_home_frag)}|{re.escape(lan_ip_frag)}|{re.escape(tok_a)}|{re.escape(tok_b)}|{re.escape(tok_c)}[A-Za-z0-9]{{12,}})"
        )
        targets = [
            REPO_ROOT / "design_v2" / "00_INDEX_AND_TRACK_ROUTING.md",
            REPO_ROOT / "design_v2" / "38_LUDUS_HARNESS_V843_UNIFIED_BOOKS_HARNESS_GAMES_INTROSPECTION.md",
            REPO_ROOT / "design_v2" / "39_LUDUS_HARNESS_V843_THREEJS_SKILLS_ABSORPTION_AND_REMEDIATION.md",
            REPO_ROOT / "ludus" / "cli.py",
            NEW_KIT_JS,
            VERIFIERS_DIR / "evidence_manifest_and_scorecard_gate.py",
            VERIFIERS_DIR / "threejs_vfx_and_diagnostics_gate.py",
        ]
        for tp in targets:
            self.assertTrue(tp.is_file(), f"Missing expected v8.43 artifact: {tp.name}")
            txt = tp.read_text(encoding="utf-8")
            m = forbidden_re.search(txt)
            self.assertIsNone(m, f"Hygiene violation in {tp.name}: {m.group(0) if m else ''}")

    def test_07_v8431_strict_audio_structural_glb_and_cli_parity(self) -> None:
        import struct
        import wave
        import ludus.cli as ludus_cli
        import cinematic_25d_gate as cin_gate
        import hd2d_godot_gate

        # 1. CLI passthrough registration parity
        for cmd in ("char-360", "prop-360", "char-glb", "lookdev-gate", "cinematic-25d-gate", "three-vfx-gate", "evidence-gate"):
            self.assertIn(cmd, ludus_cli.PASSTHROUGH_SCRIPTS)
            self.assertTrue(ludus_cli.PASSTHROUGH_SCRIPTS[cmd].is_file(), f"Missing target script for {cmd}")

        # 2. Strict WAV DC-offset veto propagates into hd2d_godot_gate when enforce_strict=True
        with tempfile.TemporaryDirectory(prefix="ludus_v8431_dc_") as td:
            groot = Path(td)
            (groot / "godot_project" / "assets" / "audio").mkdir(parents=True)
            (groot / "godot_project" / "project.godot").write_text('[application]\nconfig/name="DCTest"\n', encoding="utf-8")
            bad_wav = groot / "godot_project" / "assets" / "audio" / "bad_dc.wav"
            with wave.open(str(bad_wav), "wb") as wf:
                wf.setnchannels(1)
                wf.setsampwidth(2)
                wf.setframerate(22050)
                # Constant +400 DC offset (~0.0122 > 0.0010 threshold) with gentle sine so it is not silent
                samples = [int(400 + 8000 * math.sin(2.0 * math.pi * 220.0 * i / 22050.0)) for i in range(4410)]
                wf.writeframes(struct.pack(f"<{len(samples)}h", *samples))
            strict_res = hd2d_godot_gate.audit_hd2d_godot_project(groot, enforce_strict=True)
            self.assertTrue(
                any("WAV_DC_OFFSET_EXCEEDED" in iss for iss in strict_res["issues"]),
                f"Expected strict WAV_DC_OFFSET_EXCEEDED in hd2d_godot_gate issues, got: {strict_res['issues']}",
            )
            lenient_res = hd2d_godot_gate.audit_hd2d_godot_project(groot, enforce_strict=False)
            self.assertFalse(any("WAV_DC_OFFSET_EXCEEDED" in iss for iss in lenient_res["issues"]))
            self.assertTrue(any("WAV_DC_OFFSET_EXCEEDED" in w for w in lenient_res["warnings"]))

        # 3. Scale-invariant structural trunk-island math:
        #    - Continuous body loft (1200 verts) + 22 tiny 12-vert decorative buckles -> PASSES (1 structural island <= 18)
        #    - Segmented 28-chunk mannequin (80 verts each) + 10 tiny 12-vert buckles -> FAILS (28 structural islands > 18)
        positions_good = []
        indices_good = []
        # One large continuous trunk loft (1200 verts)
        base = 0
        positions_good.append((0.0, 0.9, 0.0))
        for k in range(1199):
            ang = 2.0 * math.pi * k / 1199.0
            positions_good.append((0.15 * math.cos(ang), 0.5 + 0.6 * (k / 1199.0), 0.1 * math.sin(ang)))
        for k in range(1198):
            indices_good.extend([base, base + 1 + k, base + 2 + k])
        # Plus 22 decorative 12-vert micro-buckles inside trunk zone (< 2.5% of trunk verts each)
        for b in range(22):
            bx = -0.25 + 0.5 * ((b % 6) / 5.0)
            by = 0.4 + 0.8 * ((b // 6) / 4.0)
            b0 = len(positions_good)
            positions_good.append((bx, by, 0.2 + 0.01 * b))
            for r in range(11):
                ang = 2.0 * math.pi * r / 11.0
                positions_good.append((bx + 0.005 * math.cos(ang), by + 0.005 * math.sin(ang), 0.2 + 0.01 * b))
            for r in range(10):
                indices_good.extend([b0, b0 + 1 + r, b0 + 2 + r])
        _tot_g, struct_g = cin_gate._count_trunk_zone_islands(
            positions_good, indices_good, y_min=0.25, y_max=1.50, abs_x_max=0.36
        )
        self.assertEqual(struct_g, 1, f"Expected 1 structural trunk island for continuous loft + micro-buckles, got {struct_g}")

        # Segmented 28-piece mannequin (80 verts each => 3.5% each >= 2.5%) + 10 micro-buckles
        positions_bad = []
        indices_bad = []
        for s in range(28):
            sx = -0.30 + 0.60 * ((s % 7) / 6.0)
            sy = 0.30 + 1.05 * ((s // 7) / 4.0)
            s0 = len(positions_bad)
            positions_bad.append((sx, sy, 0.02 * (s % 5)))
            for r in range(79):
                ang = 2.0 * math.pi * r / 79.0
                positions_bad.append((sx + 0.008 * math.cos(ang), sy + 0.008 * math.sin(ang), 0.02 * (s % 5)))
            for r in range(78):
                indices_bad.extend([s0, s0 + 1 + r, s0 + 2 + r])
        _tot_b, struct_b = cin_gate._count_trunk_zone_islands(
            positions_bad, indices_bad, y_min=0.25, y_max=1.50, abs_x_max=0.36
        )
        self.assertEqual(struct_b, 28, f"Expected 28 structural trunk islands for segmented mannequin, got {struct_b}")

        # 4. sync-web-kits auto-detects vendor/ludus-runtime and copies companion .d.ts files
        with tempfile.TemporaryDirectory(prefix="ludus_v8431_sync_") as td:
            wroot = Path(td)
            (wroot / "vendor" / "ludus-runtime").mkdir(parents=True)
            rc = ludus_cli.cmd_sync_web_kits(["--web-dir", str(wroot)])
            self.assertEqual(rc, 0)
            self.assertTrue((wroot / "vendor" / "ludus-runtime" / "ludus_three_vfx_and_test_hooks_kit.js").is_file())
            self.assertTrue((wroot / "vendor" / "ludus-runtime" / "ludus_three_vfx_and_test_hooks_kit.d.ts").is_file())
            rc_chk = ludus_cli.cmd_sync_web_kits(["--web-dir", str(wroot), "--check"])
            self.assertEqual(rc_chk, 0)


if __name__ == "__main__":
    unittest.main()
