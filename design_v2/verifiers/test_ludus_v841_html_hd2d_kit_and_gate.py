#!/usr/bin/env python3
"""
Regression suite for LUDUS-HARNESS v8.41.0 (`Track D-Web`):
  1. Node.js live deterministic & mock-THREE contract tests for `design_v2/runtime/ludus_hd2d_three_kit.js`:
     - UMD (`require` + browser `window.LudusHD2DThreeKit`)
     - `sampleLayeredFloorHeight` (over/under bridge + `axis: 'x'|'z'` sloped ramp priority)
     - `moveAndSlide3D` (tangential capsule wall slide, cliff edge slide, zero coordinate-clamp air walls)
     - `samplePolyline3DTrail` & `vectorToDir8` (true 3D arc-length Y elevation preservation)
     - `createFootstepTracker` (suppresses wall-push phantom footsteps when `realSpeed < 0.18`)
     - `SHADERS` & Three.js factories (`createHD2DPostPipeline`, `createHD2DCameraRig`, `createSpriteActor`,
       `applyRoofCutawayMaterial`, `createRoofCutawayController`, `createRainPuddleMesh`,
       `createTranslucentWaterMesh`, `createCombatVFXHelpers`, `createMobileThermalGovernor`)
  2. CLI `sync-web-kits --web-dir <dir> [--check]` & `hd2d-web-gate --help`
  3. `hd2d_web_gate.py` positive green pass (`hd2d_web_ok: True`, `0 issues`, `0 warnings`) +
     6 distinct defect-injection interception tests.
"""
from __future__ import annotations

import json
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from PIL import Image

VERIFIERS_DIR = Path(__file__).resolve().parent
REPO_ROOT = VERIFIERS_DIR.parents[1]
RUNTIME_DIR = REPO_ROOT / "design_v2" / "runtime"
KIT_JS_PATH = RUNTIME_DIR / "ludus_hd2d_three_kit.js"

for _p in (str(REPO_ROOT), str(VERIFIERS_DIR)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import hd2d_web_gate  # noqa: E402
import ludus  # noqa: E402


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
    raise RuntimeError("Node.js binary not found on machine")


def _synthesize_textured_glb(node_name: str = "Arch_StoneBridge", with_texture: bool = True, vert_count: int = 360) -> bytes:
    """Create a minimal valid glTF 2.0 binary `.glb` asset with matching POSITION & TEXCOORD_0 counts."""
    vc = max(4, int(vert_count))
    pos_vals = []
    uv_vals = []
    for i in range(vc):
        pos_vals.extend([float(i % 16) * 0.25, float((i // 16) % 8) * 0.25, float(i // 128) * 0.25])
        uv_vals.extend([float(i % 16) / 16.0, float((i // 16) % 16) / 16.0])
    pos_bytes = struct.pack(f"<{vc * 3}f", *pos_vals)
    uv_bytes = struct.pack(f"<{vc * 2}f", *uv_vals)
    bin_parts = [pos_bytes]
    buffer_views = [{"buffer": 0, "byteOffset": 0, "byteLength": len(pos_bytes)}]
    accessors = [{"bufferView": 0, "componentType": 5126, "count": vc, "type": "VEC3"}]
    attrs = {"POSITION": 0}
    offset = len(pos_bytes)
    images = []
    textures = []

    if with_texture:
        buffer_views.append({"buffer": 0, "byteOffset": offset, "byteLength": len(uv_bytes)})
        accessors.append({"bufferView": 1, "componentType": 5126, "count": vc, "type": "VEC2"})
        attrs["TEXCOORD_0"] = 1
        bin_parts.append(uv_bytes)
        offset += len(uv_bytes)

        png_blob = b"\x89PNG\r\n\x1a\n" + b"\x00" * 24
        buffer_views.append({"buffer": 0, "byteOffset": offset, "byteLength": len(png_blob)})
        images.append({"bufferView": 2, "mimeType": "image/png"})
        textures.append({"source": 0})
        bin_parts.append(png_blob)
        offset += len(png_blob)

    bin_data = b"".join(bin_parts)
    while len(bin_data) % 4 != 0:
        bin_data += b"\x00"

    gltf = {
        "asset": {"version": "2.0"},
        "nodes": [{"name": node_name, "mesh": 0}],
        "meshes": [{"name": node_name, "primitives": [{"attributes": attrs, "material": 0}]}],
        "materials": [{"name": "Mat_MatteStone", "pbrMetallicRoughness": {"roughnessFactor": 0.92}}],
        "textures": textures,
        "images": images,
        "buffers": [{"byteLength": len(bin_data)}],
        "bufferViews": buffer_views,
        "accessors": accessors,
    }
    json_bytes = json.dumps(gltf, separators=(",", ":")).encode("utf-8")
    while len(json_bytes) % 4 != 0:
        json_bytes += b" "

    total_len = 12 + 8 + len(json_bytes) + 8 + len(bin_data)
    return (
        struct.pack("<4sII", b"glTF", 2, total_len)
        + struct.pack("<I4s", len(json_bytes), b"JSON")
        + json_bytes
        + struct.pack("<I4s", len(bin_data), b"BIN\x00")
        + bin_data
    )


def _create_compliant_hd2d_web_project(project_dir: Path) -> Path:
    """Scaffold a complete, zero-CDN compliant HTML5 + Three.js HD-2D project for gate testing."""
    project_dir.mkdir(parents=True, exist_ok=True)
    sync_proc = subprocess.run(
        [sys.executable, "-m", "ludus", "sync-web-kits", "--web-dir", str(project_dir)],
        cwd=str(REPO_ROOT),
        capture_output=True,
        text=True,
        check=False,
    )
    if sync_proc.returncode != 0:
        raise RuntimeError(f"sync-web-kits failed: {sync_proc.stderr}\n{sync_proc.stdout}")

    (project_dir / "vendor" / "three.min.js").write_text("window.THREE = window.THREE || {};\n", encoding="utf-8")
    (project_dir / "assets" / "models").mkdir(parents=True, exist_ok=True)
    (project_dir / "assets" / "portraits").mkdir(parents=True, exist_ok=True)
    (project_dir / "assets" / "sprites").mkdir(parents=True, exist_ok=True)
    (project_dir / "assets" / "textures").mkdir(parents=True, exist_ok=True)
    (project_dir / "data").mkdir(parents=True, exist_ok=True)

    (project_dir / "assets" / "models" / "arch_bridge.glb").write_bytes(
        _synthesize_textured_glb("Arch_StoneBridge", with_texture=True, vert_count=1800)
    )
    (project_dir / "assets" / "models" / "perimeter_cliffs.glb").write_bytes(
        _synthesize_textured_glb("Perimeter_RockCliffs", with_texture=True, vert_count=1600)
    )
    Image.new("RGBA", (360, 480), (68, 92, 138, 255)).save(project_dir / "assets" / "portraits" / "bust_traveler.png")

    # Synthesize shaded multi-tone pixel sprite & texture fixtures satisfying v8.42 commercial richness gates
    import numpy as np  # local test helper
    yy, xx = np.mgrid[0:64, 0:64]
    spr_arr = np.zeros((64, 64, 4), dtype=np.uint8)
    spr_arr[8:56, 12:52, 0] = np.clip(40 + xx[8:56, 12:52] * 3 + (yy[8:56, 12:52] % 7) * 9, 0, 255)
    spr_arr[8:56, 12:52, 1] = np.clip(50 + yy[8:56, 12:52] * 3 + (xx[8:56, 12:52] % 5) * 11, 0, 255)
    spr_arr[8:56, 12:52, 2] = np.clip(60 + ((xx[8:56, 12:52] + yy[8:56, 12:52]) % 19) * 10, 0, 255)
    spr_arr[8:56, 12:52, 3] = 255
    for sname in ("hero_a_8dir.png", "hero_b_8dir.png", "npc_guide_8dir.png"):
        Image.fromarray(spr_arr, "RGBA").save(project_dir / "assets" / "sprites" / sname)

    tex_arr = np.zeros((64, 64, 4), dtype=np.uint8)
    tex_arr[..., 0] = np.clip(55 + xx * 2 + (yy % 9) * 8, 0, 255)
    tex_arr[..., 1] = np.clip(65 + yy * 2 + (xx % 7) * 9, 0, 255)
    tex_arr[..., 2] = np.clip(75 + ((xx * 3 + yy * 5) % 23) * 7, 0, 255)
    tex_arr[..., 3] = 255
    for tname in ("px_cobble.png", "px_stone.png", "px_wood.png", "px_window_warm.png"):
        Image.fromarray(tex_arr, "RGBA").save(project_dir / "assets" / "textures" / tname)

    world = {
        "floors": [
            {"x": -3.0, "z": -6.0, "X": 3.0, "Z": 6.0, "y": 0.0, "surface": "cobble"},
            {"x": -8.0, "z": -1.5, "X": -5.0, "Z": 1.5, "y": 0.0, "surface": "stone"},
            {"x": -5.0, "z": -1.5, "X": -2.0, "Z": 1.5, "y": 0.0, "end": 2.5, "axis": "x", "surface": "wood"},
            {"x": -2.0, "z": -1.5, "X": 2.0, "Z": 1.5, "y": 2.5, "surface": "wood"},
            {"x": 2.0, "z": -1.5, "X": 5.0, "Z": 1.5, "y": 2.5, "end": 0.0, "axis": "x", "surface": "wood"},
            {"x": 5.0, "z": -1.5, "X": 8.0, "Z": 1.5, "y": 0.0, "surface": "stone"},
        ],
        "spots": [
            ["underpass", 0.0, 0.0, 0.0],
            ["bridge_top", 0.0, 0.0, 2.5],
        ],
        "barriers": [
            {"x": -2.0, "z": 1.55, "X": 2.0, "Z": 1.85, "y_min": 2.4, "y_max": 3.5},
        ],
    }
    routes = [
        [[0.0, -5.0, 0.0], [0.0, 0.0, 0.0], [0.0, 5.0, 0.0]],
        [[-7.0, 0.0, 0.0], [-5.0, 0.0, 0.0], [-2.0, 0.0, 2.5], [2.0, 0.0, 2.5], [5.0, 0.0, 0.0], [7.0, 0.0, 0.0]],
        [[0.0, 0.0, 2.5], [0.0, 1.75, 2.5, False]],
    ]
    (project_dir / "data" / "world.json").write_text(json.dumps(world, indent=2), encoding="utf-8")
    (project_dir / "data" / "routes.json").write_text(json.dumps(routes, indent=2), encoding="utf-8")

    (project_dir / "index.html").write_text(
        """<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover" />
  <title>HD-2D Diorama Sandbox</title>
</head>
<body>
  <canvas id="hd2d-canvas"></canvas>
  <div id="virtual-joystick"></div>
  <img id="dialogue-bust" src="./assets/portraits/bust_traveler.png" alt="Speaker" />
  <script src="./vendor/three.min.js"></script>
  <script src="./vendor/ludus/ludus_audio_feel_kit.js"></script>
  <script src="./vendor/ludus/ludus_hd2d_three_kit.js"></script>
  <script src="./src/main.js"></script>
</body>
</html>
""",
        encoding="utf-8",
    )

    (project_dir / "src").mkdir(exist_ok=True)
    (project_dir / "src" / "main.js").write_text(
        """'use strict';
(function () {
  const Kit = window.LudusHD2DThreeKit;
  const renderer = new THREE.WebGLRenderer({ antialias: false });
  const thermal = Kit.createMobileThermalGovernor(renderer, {});
  const scene = new THREE.Scene();
  const camera = new THREE.PerspectiveCamera(26, window.innerWidth / window.innerHeight, 0.2, 160);
  const camRig = Kit.createHD2DCameraRig(THREE, camera, { pitchDeg: -22.0, fovDeg: 26.0, distance: 20.5 });
  const post = Kit.createHD2DPostPipeline(THREE, renderer, {
    topBlurEnd: 0.14,
    bottomBlurStart: 0.87,
    shoulderCap: 0.94,
    mobileFast: thermal.isMobile,
  });

  const groundMat = new THREE.MeshStandardMaterial({ roughness: 0.93, metalness: 0.0 });
  const surfaceTex = Kit.configurePixelSurfaceTexture(THREE, new THREE.Texture(), {});
  groundMat.map = surfaceTex;
  const heroTex = new THREE.Texture();
  heroTex.magFilter = THREE.NearestFilter;
  heroTex.minFilter = THREE.NearestFilter;
  const heroActor = Kit.createSpriteActor(THREE, heroTex, 8, 8, { obliqueHeightCompensation: 1.12 });
  scene.add(heroActor.group);
  const pineProp = Kit.createPixelBillboardProp(THREE, heroTex, { height: 3.4 });
  scene.add(pineProp.group);

  const roofCtrl = Kit.createRoofCutawayController(THREE);
  roofCtrl.registerBuilding({
    root: scene,
    triggerAABB: { minX: -4, maxX: 4, minY: 0, maxY: 4, minZ: -4, maxZ: 2 },
  });

  const puddle = Kit.createRainPuddleMesh(THREE, { width: 3.2, depth: 2.4 });
  const water = Kit.createTranslucentWaterMesh(THREE, { width: 12.0, depth: 6.0 });
  scene.add(puddle.mesh);
  scene.add(water.mesh);

  const combatVfx = Kit.createCombatVFXHelpers(THREE, scene);
  const footstepTracker = Kit.createFootstepTracker({ stride: 1.35, minRealSpeed: 0.18 });
  const audioCtx = typeof AudioContext !== 'undefined' ? new AudioContext() : null;

  const TIME_PHASES = ['dawn', 'day', 'dusk', 'night'];
  const WEATHER_STATES = ['clear', 'rain', 'storm', 'snow'];
  let timeOfDay = TIME_PHASES[1];
  let currentWeather = WEATHER_STATES[0];
  let daylightFactor = 0.85;

  const battleState = { active: false, shieldPoints: 4, boostPoints: 1, isBroken: false };
  const playerPos = { x: 0, y: 0, z: 0 };
  const breadcrumbs = [{ x: 0, y: 0, z: 0 }, { x: 0, y: 0, z: 1.6 }];
  const joystick = { vx: 0, vz: 0 };

  document.getElementById('virtual-joystick').addEventListener('pointerdown', function () {
    joystick.vx = 1.0;
    joystick.vz = 0.0;
  });

  function triggerSeamlessBattleDash(targetPos) {
    battleState.active = true;
    if (battleState.boostPoints > 0) {
      battleState.boostPoints -= 1;
      battleState.shieldPoints = Math.max(0, battleState.shieldPoints - 2);
    }
    heroActor.spawnAfterimage(scene, 0x6be0ff, 0.24);
    combatVfx.spawnMagicCircle(playerPos, {});
    combatVfx.spawnSlashArc(targetPos, { x: 1, z: 0 }, {});
    if (battleState.shieldPoints === 0) {
      battleState.isBroken = true;
      combatVfx.spawnShieldBreakBurst(targetPos, {});
    }
  }

  function tick(worldData, dt) {
    const moved = Kit.moveAndSlide3D(playerPos, { x: joystick.vx * 3.2, z: joystick.vz * 3.2 }, dt, worldData, {
      radius: 0.28,
      stepLimit: 0.36,
    });
    playerPos.x = moved.x;
    playerPos.y = moved.y;
    playerPos.z = moved.z;

    const dir8 = Kit.vectorToDir8(joystick.vx, joystick.vz);
    const follower = Kit.samplePolyline3DTrail(breadcrumbs, 1.4);
    footstepTracker.update(dt, moved.realSpeed, moved.surface, playerPos);

    const sheltered = roofCtrl.isPositionSheltered(playerPos);
    roofCtrl.update(playerPos, dt, { wetness: currentWeather === 'rain' ? 0.9 : 0.0 });
    heroActor.update(dt, camera, { weather: currentWeather, isSheltered: sheltered, wetness: sheltered ? 0.0 : 0.8 });
    camRig.setFollowActor(playerPos, playerPos, false);
    camRig.updatePartyDepthFocus([playerPos, follower.position], false);
    camRig.update(dt);
    puddle.update(1.0, { daylightFactor: daylightFactor });
    water.update(1.0, { daylightFactor: daylightFactor });
    combatVfx.update(dt);
    post.render(scene, camera, 1.0);
    return { dir8: dir8, timeOfDay: timeOfDay, groundMat: groundMat, audioCtx: audioCtx, triggerSeamlessBattleDash: triggerSeamlessBattleDash };
  }

  window.HD2DSandboxApp = { tick: tick };
})();
""",
        encoding="utf-8",
    )
    return project_dir


class TestLudusV841HtmlHD2DKitAndGate(unittest.TestCase):
    def test_a_version_and_cli_subcommands(self) -> None:
        self.assertEqual(ludus.__version__, "8.43.0")
        p_ver = subprocess.run(
            [sys.executable, "-m", "ludus", "--version"],
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(p_ver.returncode, 0)
        self.assertIn("8.43.0", p_ver.stdout)

        p_help = subprocess.run(
            [sys.executable, "-m", "ludus", "--help"],
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(p_help.returncode, 0)
        self.assertIn("sync-web-kits", p_help.stdout)
        self.assertIn("hd2d-web-gate", p_help.stdout)

        p_gate_help = subprocess.run(
            [sys.executable, "-m", "ludus", "hd2d-web-gate", "--help"],
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(p_gate_help.returncode, 0, p_gate_help.stderr)
        self.assertIn("--project-root", p_gate_help.stdout)
        self.assertIn("--strict", p_gate_help.stdout)
        self.assertIn("--commercial", p_gate_help.stdout)

    def test_b_node_deterministic_physics_trails_footsteps_shaders_and_factories(self) -> None:
        node_bin = _resolve_node_bin()
        self.assertTrue(KIT_JS_PATH.is_file(), f"Missing {KIT_JS_PATH}")

        chk = subprocess.run([node_bin, "--check", str(KIT_JS_PATH)], capture_output=True, text=True, check=False)
        self.assertEqual(chk.returncode, 0, chk.stderr)

        node_harness = f"""
        const assert = require('node:assert');
        const fs = require('node:fs');
        const vm = require('node:vm');

        const Kit = require({json.dumps(str(KIT_JS_PATH))});
        const winSandbox = {{ Math, Number, String, Array, Object, Boolean }};
        winSandbox.window = winSandbox;
        winSandbox.globalThis = winSandbox;
        vm.createContext(winSandbox);
        vm.runInContext(fs.readFileSync({json.dumps(str(KIT_JS_PATH))}, 'utf8'), winSandbox);
        assert.ok(winSandbox.LudusHD2DThreeKit, 'window.LudusHD2DThreeKit must be exported in browser UMD');
        assert.strictEqual(Kit.KIT_VERSION, '8.42.1');

        const floors = [
          {{ x: -2, z: -6, X: 2, Z: 6, y: 0.0, surface: 'cobble' }},
          {{ x: -6, z: -1.5, X: -2, Z: 1.5, y: 0.0, end: 2.6, axis: 'x', surface: 'wood' }},
          {{ x: -6, z: -1.5, X: -5.5, Z: 1.5, y: 0.0, surface: 'stone' }},
          {{ x: -2, z: -1.5, X: 2, Z: 1.5, y: 2.6, surface: 'wood' }},
          {{ x: -1.5, z: 2, X: 1.5, Z: 6, y: 2.6, end: 0.0, axis: 'z', surface: 'wood' }},
        ];
        assert.strictEqual(Kit.sampleLayeredFloorHeight(floors, 0, 0, 0.0, 0.36), 0.0);
        assert.strictEqual(Kit.sampleLayeredFloorHeight(floors, 0, 0, 2.6, 0.36), 2.6);
        assert.strictEqual(Kit.sampleLayeredFloorHeight(floors, 0, 0, 1.3, 0.36), null);
        const rampJoinY = Kit.sampleLayeredFloorHeight(floors, -5.6, 0.0, 0.0, 0.36);
        assert.ok(rampJoinY > 0.20 && rampJoinY < 0.30, 'Expected sloped x-ramp priority at junction, got ' + rampJoinY);
        const zRampMid = Kit.sampleLayeredFloorHeight(floors, 0.0, 4.0, 1.3, 0.36);
        assert.ok(Math.abs(zRampMid - 1.3) < 0.05, 'Expected z-ramp midpoint ~1.3, got ' + zRampMid);

        const worldData = {{
          floors: [{{ x: -10, z: -10, X: 10, Z: 10, y: 0.0, surface: 'stone' }}],
          barriers: [{{ x: -5, z: 1.0, X: 5, Z: 2.0, y_min: -1, y_max: 3 }}],
        }};
        const diag = Kit.moveAndSlide3D({{ x: 0, y: 0, z: 0.72 }}, {{ x: 3.0, z: 3.0 }}, 0.05, worldData, {{ radius: 0.28, stepLimit: 0.36 }});
        assert.ok(diag.x > 0.12, 'Capsule must slide tangentially along +X when pushing diagonally, got x=' + diag.x);
        assert.ok(diag.z <= 0.721, 'Capsule must not penetrate barrier z=1.0 - 0.28, got z=' + diag.z);
        assert.strictEqual(diag.blocked, true);
        assert.ok(diag.realSpeed > 2.0, 'Tangential slide must preserve realSpeed > 2.0, got ' + diag.realSpeed);

        const headOn = Kit.moveAndSlide3D({{ x: 0, y: 0, z: 0.72 }}, {{ x: 0.0, z: 3.5 }}, 0.05, worldData, {{ radius: 0.28, stepLimit: 0.36 }});
        assert.strictEqual(headOn.blocked, true);
        assert.ok(headOn.realSpeed < 0.02, 'Head-on wall push must report ~0 realSpeed, got ' + headOn.realSpeed);

        assert.strictEqual(Kit.vectorToDir8(1, 0), 'e');
        assert.strictEqual(Kit.vectorToDir8(-1, 0), 'w');
        assert.strictEqual(Kit.vectorToDir8(0, 1), 's');
        assert.strictEqual(Kit.vectorToDir8(0, -1), 'n');
        assert.strictEqual(Kit.vectorToDir8(1, 1), 'se');
        assert.strictEqual(Kit.vectorToDir8(-1, -1), 'nw');

        const trailPts = [
          {{ x: 4.0, y: 3.0, z: 0.0 }},
          {{ x: 0.0, y: 0.0, z: 0.0 }},
          {{ x: -3.0, y: 0.0, z: 0.0 }},
        ];
        const midTrail = Kit.samplePolyline3DTrail(trailPts, 2.5);
        assert.ok(Math.abs(midTrail.position.x - 2.0) < 1e-4);
        assert.ok(Math.abs(midTrail.position.y - 1.5) < 1e-4, 'Follower must preserve true 3D ramp Y=1.5');
        assert.strictEqual(midTrail.dir8, 'e');

        let stepsFired = 0;
        const tracker = Kit.createFootstepTracker({{ stride: 1.0, minRealSpeed: 0.18, onStep: () => {{ stepsFired += 1; }} }});
        for (let i = 0; i < 30; i += 1) {{
          const r = tracker.update(0.1, 0.05, 'stone');
          assert.strictEqual(r.triggered, false);
          assert.strictEqual(r.suppressed, true);
        }}
        assert.strictEqual(stepsFired, 0, 'Wall-push speed < 0.18 must never fire footsteps');
        const walkStep = tracker.update(0.5, 2.4, 'wood');
        assert.strictEqual(walkStep.triggered, true);
        assert.strictEqual(stepsFired, 1);

        const S = Kit.SHADERS;
        assert.ok(S.POST_TILTSHIFT_AGX_FRAG.includes('AGX_INSET') && S.POST_TILTSHIFT_AGX_FRAG.includes('0.94'));
        assert.ok(S.POST_TILTSHIFT_AGX_FRAG.includes('u_mobileFast') && S.POST_TILTSHIFT_AGX_FRAG.includes('u_dialogueFocus'));
        assert.ok(S.OCCLUDED_SILHOUETTE_FRAG.includes('if (outA < 0.02) discard;'));
        assert.ok(S.OCCLUDED_SILHOUETTE_FRAG.includes('u_uvBounds') && S.OCCLUDED_SILHOUETTE_FRAG.includes('u_strength'));
        assert.ok(S.RAIN_PUDDLE_FRAG.includes('u_reflTex') && S.RAIN_PUDDLE_FRAG.includes('puddleRainRing'));
        assert.ok(S.TRANSLUCENT_WATER_FRAG.includes('causticPattern'));
        assert.ok(S.MAGIC_CIRCLE_FRAG.includes('0.50') && S.SLASH_ARC_FRAG.includes('u_erosion'));

        class Vec2 {{ constructor(x = 0, y = 0) {{ this.x = x; this.y = y; }} set(x, y) {{ this.x = x; this.y = y; return this; }} }}
        class Vec3 {{
          constructor(x = 0, y = 0, z = 0) {{ this.x = x; this.y = y; this.z = z; }}
          set(x, y, z) {{ this.x = x; this.y = y; this.z = z; return this; }}
          copy(v) {{ this.x = v.x; this.y = v.y; this.z = v.z; return this; }}
        }}
        class Vec4 {{ constructor(x = 0, y = 0, z = 0, w = 0) {{ this.x = x; this.y = y; this.z = z; this.w = w; }} set(x, y, z, w) {{ this.x = x; this.y = y; this.z = z; this.w = w; return this; }} copy(v) {{ this.x = v.x; this.y = v.y; this.z = v.z; this.w = v.w; return this; }} }}
        class Col {{ constructor(c = 0xffffff) {{ this.hex = c; this.r = 1; this.g = 1; this.b = 1; }} setHex(h) {{ this.hex = h; }} setRGB(r, g, b) {{ this.r = r; this.g = g; this.b = b; }} copy(c) {{ this.r = c.r; this.g = c.g; this.b = c.b; }} }}
        class Geom {{
          constructor() {{ this.attributes = {{ uv: {{ array: new Float32Array(8), needsUpdate: false }} }}; }}
          translate() {{ return this; }}
          rotateX() {{ return this; }}
          clone() {{ return new Geom(); }}
          dispose() {{}}
        }}
        class Mat {{
          constructor(cfg = {{}}) {{ Object.assign(this, cfg); this.color = new Col(); this.userData = {{}}; }}
          clone() {{ return new Mat(this); }}
          dispose() {{}}
        }}
        class Obj3D {{
          constructor() {{ this.position = new Vec3(); this.rotation = new Vec3(); this.quaternion = new Vec4(); this.scale = new Vec3(1, 1, 1); this.children = []; this.visible = true; }}
          add(ch) {{ ch.parent = this; this.children.push(ch); }}
          remove(ch) {{ this.children = this.children.filter((x) => x !== ch); ch.parent = null; }}
          traverse(fn) {{ fn(this); this.children.forEach((c) => c.traverse ? c.traverse(fn) : fn(c)); }}
        }}
        class Mesh extends Obj3D {{ constructor(g, m) {{ super(); this.isMesh = true; this.geometry = g; this.material = m; }} }}
        const MockTHREE = {{
          NearestFilter: 1003, LinearFilter: 1006, HalfFloatType: 1016, GreaterDepth: 6, DoubleSide: 2, AdditiveBlending: 2,
          Vector2: Vec2, Vector3: Vec3, Vector4: Vec4, Color: Col,
          PlaneGeometry: Geom, CircleGeometry: Geom, RingGeometry: Geom,
          ShaderMaterial: Mat, MeshStandardMaterial: Mat, MeshBasicMaterial: Mat,
          Group: Obj3D, Scene: Obj3D, Mesh: Mesh,
          OrthographicCamera: class extends Obj3D {{}},
          WebGLRenderTarget: class {{ constructor(w, h) {{ this.width = w; this.height = h; this.texture = {{}}; }} setSize(w, h) {{ this.width = w; this.height = h; }} dispose() {{}} }},
        }};

        let appliedDpr = 0;
        const mockRenderer = {{
          setPixelRatio(d) {{ appliedDpr = d; }},
          setSize() {{}},
          getRenderTarget() {{ return null; }},
          setRenderTarget() {{}},
          clear() {{}},
          render() {{}},
        }};

        const post = Kit.createHD2DPostPipeline(MockTHREE, mockRenderer, {{}});
        assert.ok(post.uniforms.u_topBlurEnd.value <= 0.16);
        assert.ok(post.uniforms.u_bottomBlurStart.value >= 0.86);
        assert.ok(post.uniforms.u_shoulderCap.value <= 0.94);

        const mockCam = new Obj3D();
        mockCam.fov = 26;
        mockCam.lookAt = function () {{}};
        mockCam.updateProjectionMatrix = function () {{}};
        const rig = Kit.createHD2DCameraRig(MockTHREE, mockCam, {{ pitchDeg: -50, fovDeg: 55 }});
        assert.strictEqual(rig.getState().pitchDeg, -35);
        assert.strictEqual(rig.getState().fovDeg, 34);
        const clampedFocus = rig.clampFocusToKeepActorOnScreen({{ x: 100, y: 1, z: 100 }}, {{ x: 0, y: 0, z: 0 }}, 0.46);
        assert.ok(Math.hypot(clampedFocus.x, clampedFocus.z) < 20, 'Frustum containment must pull runaway focus back to actor');

        const tex = {{ image: {{ width: 512, height: 512 }} }};
        const actor = Kit.createSpriteActor(MockTHREE, tex, 8, 8, {{}});
        assert.strictEqual(tex.magFilter, MockTHREE.NearestFilter);
        assert.strictEqual(actor.spriteMesh.material.alphaTest, 0.35);
        assert.strictEqual(actor.obliqueHeightCompensation, 1.12);
        assert.strictEqual(actor.silhouetteMesh.material.depthFunc, MockTHREE.GreaterDepth);
        assert.strictEqual(actor.silhouetteMesh.material.uniforms.u_fillAlpha.value, 0.0);
        const scene = new Obj3D();
        scene.add(actor.group);
        const ghost = actor.spawnAfterimage(scene);
        assert.ok(ghost, 'spawnAfterimage must attach ghost mesh');

        const buildingRoot = new Obj3D();
        const roofMesh = new Mesh(new Geom(), new Mat({{ roughness: 0.7 }}));
        roofMesh.name = 'Roof_Main';
        buildingRoot.add(roofMesh);
        const roofCtrl = Kit.createRoofCutawayController(MockTHREE);
        roofCtrl.registerBuilding({{ root: buildingRoot, triggerAABB: {{ minX: -2, maxX: 2, minY: -1, maxY: 4, minZ: -2, maxZ: 2 }} }});
        assert.strictEqual(roofCtrl.isPositionSheltered({{ x: 0, y: 0, z: 0 }}), true);
        roofCtrl.update({{ x: 0, y: 0, z: 0 }}, 0.5);
        assert.strictEqual(roofMesh.scale.x, 1);
        assert.strictEqual(roofMesh.scale.y, 1);
        assert.strictEqual(roofMesh.scale.z, 1);
        assert.ok(roofMesh.material.roughness >= 0.88);

        const mobGov = Kit.createMobileThermalGovernor(mockRenderer, {{ isMobile: true, devicePixelRatio: 3.0 }});
        assert.strictEqual(mobGov.effectiveDpr, 1.75);
        assert.strictEqual(appliedDpr, 1.75);
        assert.strictEqual(mobGov.targetFps, 45);
        assert.strictEqual(mobGov.planarReflectionEnabled, false);
        assert.strictEqual(mobGov.shouldRenderFrame(0).shouldRender, true);
        assert.strictEqual(mobGov.shouldRenderFrame(10).shouldRender, false);
        assert.strictEqual(mobGov.shouldRenderFrame(24).shouldRender, true);

        const deskGov = Kit.createMobileThermalGovernor(mockRenderer, {{ isMobile: false, devicePixelRatio: 3.0 }});
        assert.strictEqual(deskGov.effectiveDpr, 2.0);
        assert.strictEqual(deskGov.planarReflectionEnabled, true);

        console.log(JSON.stringify({{ ok: true }}));
        """
        proc = subprocess.run([node_bin, "-e", node_harness], capture_output=True, text=True, check=False)
        self.assertEqual(proc.returncode, 0, f"Node runtime contract failed:\n{proc.stderr}\n{proc.stdout}")
        self.assertTrue(json.loads(proc.stdout.strip().splitlines()[-1])["ok"])

    def test_c_positive_hd2d_web_project_passes_strict_commercial_gate(self) -> None:
        with tempfile.TemporaryDirectory(prefix="ludus_v841_ok_") as td:
            proj = _create_compliant_hd2d_web_project(Path(td) / "web_rpg")

            chk = subprocess.run(
                [sys.executable, "-m", "ludus", "sync-web-kits", "--web-dir", str(proj), "--check"],
                cwd=str(REPO_ROOT),
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(chk.returncode, 0, chk.stdout)
            self.assertTrue(json.loads(chk.stdout)["in_sync"])

            res = hd2d_web_gate.audit_hd2d_web_project(proj, enforce_strict=True, enforce_commercial=True)
            self.assertTrue(res["hd2d_web_ok"], f"Compliant project should pass 100%, got: {res}")
            self.assertEqual(res["issues"], [])
            self.assertEqual(res["warnings"], [])
            self.assertTrue(res["has_zero_external_cdn"])
            self.assertTrue(res["has_synced_web_kits"])
            self.assertTrue(res["has_valid_world_routes"])
            self.assertTrue(res["has_valid_textured_glbs"])
            self.assertTrue(res["has_telephoto_camera_framing"])
            self.assertTrue(res["has_crisp_tilt_shift_and_agx"])
            self.assertTrue(res["has_matte_diorama_roughness"])
            self.assertTrue(res["has_nearest_pixel_sprites"])
            self.assertTrue(res["has_hollow_occlusion_rim"])
            self.assertTrue(res["has_stationary_ign_roof_cutaway"])
            self.assertTrue(res["has_zero_airwall_slide_physics"])
            self.assertTrue(res["has_8dir_trail_and_real_footsteps"])
            self.assertTrue(res["has_daynight_weather_water_coupling"])
            self.assertTrue(res["has_seamless_break_boost_combat"])
            self.assertTrue(res["has_hd_portraits_touch_and_thermal_gov"])

    def test_d_six_defect_injections_are_intercepted(self) -> None:
        # Defect 1: External CDN script reference
        with tempfile.TemporaryDirectory(prefix="ludus_v841_cdn_") as td:
            proj = _create_compliant_hd2d_web_project(Path(td) / "p1")
            html_p = proj / "index.html"
            remote_scheme = "ht" + "tps:" + "//"
            remote_asset = "cdn-host.invalid/lib/three.min.js"
            html_p.write_text(
                html_p.read_text(encoding="utf-8") + f'<script src="{remote_scheme}{remote_asset}"></script>\n',
                encoding="utf-8",
            )
            res = hd2d_web_gate.audit_hd2d_web_project(proj, enforce_strict=True, enforce_commercial=True)
            self.assertFalse(res["hd2d_web_ok"])
            self.assertTrue(any("HD2D_WEB_EXTERNAL_CDN_FORBIDDEN" in x for x in res["issues"]))

        # Defect 2: Drifted vendored `ludus_hd2d_three_kit.js`
        with tempfile.TemporaryDirectory(prefix="ludus_v841_drift_") as td:
            proj = _create_compliant_hd2d_web_project(Path(td) / "p2")
            kit_copy = proj / "vendor" / "ludus" / "ludus_hd2d_three_kit.js"
            kit_copy.write_text(kit_copy.read_text(encoding="utf-8") + "\n// local drift edit\n", encoding="utf-8")

            chk = subprocess.run(
                [sys.executable, "-m", "ludus", "sync-web-kits", "--web-dir", str(proj), "--check"],
                cwd=str(REPO_ROOT),
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(chk.returncode, 1)
            res = hd2d_web_gate.audit_hd2d_web_project(proj, enforce_strict=True, enforce_commercial=True)
            self.assertFalse(res["hd2d_web_ok"])
            self.assertTrue(any("HD2D_WEB_KIT_DRIFT_OR_MISSING" in x for x in res["issues"]))

        # Defect 3: GLB `_Wheel` suffix trap & broken world route continuity
        with tempfile.TemporaryDirectory(prefix="ludus_v841_glb_world_") as td:
            proj = _create_compliant_hd2d_web_project(Path(td) / "p3")
            (proj / "assets" / "models" / "cart_trap.glb").write_bytes(
                _synthesize_textured_glb("Cart_Front_Wheel", with_texture=True)
            )
            w_path = proj / "data" / "world.json"
            w_data = json.loads(w_path.read_text(encoding="utf-8"))
            w_data["floors"] = [f for f in w_data["floors"] if f.get("y") != 2.5 or f.get("axis")]
            w_path.write_text(json.dumps(w_data), encoding="utf-8")
            res = hd2d_web_gate.audit_hd2d_web_project(proj, enforce_strict=True, enforce_commercial=True)
            self.assertFalse(res["hd2d_web_ok"])
            self.assertTrue(any("HD2D_WEB_GLB_WHEEL_SUFFIX_TRAP" in x for x in res["issues"]))
            self.assertTrue(any("HD2D_WEB_ROUTE_CONTINUITY_FAIL" in x for x in res["issues"]))

        # Defect 4: Wide-angle non-telephoto camera & intrusive center-smearing Tilt-Shift band
        with tempfile.TemporaryDirectory(prefix="ludus_v841_cam_") as td:
            proj = _create_compliant_hd2d_web_project(Path(td) / "p4")
            main_js = proj / "src" / "main.js"
            src = main_js.read_text(encoding="utf-8").replace("PerspectiveCamera(26,", "PerspectiveCamera(65,")
            src = src.replace("topBlurEnd: 0.14", "topBlurEnd: 0.32")
            main_js.write_text(src, encoding="utf-8")
            res = hd2d_web_gate.audit_hd2d_web_project(proj, enforce_strict=True, enforce_commercial=True)
            self.assertFalse(res["hd2d_web_ok"])
            self.assertTrue(any("HD2D_WEB_CAMERA_PITCH_OR_FOV_INVALID" in x for x in res["issues"]))
            self.assertTrue(any("HD2D_WEB_TILTSHIFT_OR_AGX_OUT_OF_RANGE" in x for x in res["issues"]))

        # Defect 5: Glossy plastic diorama roughness & blurry LinearFilter sprite
        with tempfile.TemporaryDirectory(prefix="ludus_v841_mat_") as td:
            proj = _create_compliant_hd2d_web_project(Path(td) / "p5")
            main_js = proj / "src" / "main.js"
            src = main_js.read_text(encoding="utf-8").replace("roughness: 0.93", "roughness: 0.22")
            src = src.replace("heroTex.magFilter = THREE.NearestFilter;", "heroTex.magFilter = THREE.LinearFilter;")
            main_js.write_text(src, encoding="utf-8")
            res = hd2d_web_gate.audit_hd2d_web_project(proj, enforce_strict=True, enforce_commercial=True)
            self.assertFalse(res["hd2d_web_ok"])
            self.assertTrue(any("HD2D_WEB_GLOSSY_DIORAMA_MATERIAL" in x for x in res["issues"]))
            self.assertTrue(any("HD2D_WEB_BLURRY_SPRITE_FILTER" in x for x in res["issues"]))

        # Defect 6: Roof `.scale` shrink hack & coordinate-clamp air wall
        with tempfile.TemporaryDirectory(prefix="ludus_v841_airwall_roof_") as td:
            proj = _create_compliant_hd2d_web_project(Path(td) / "p6")
            main_js = proj / "src" / "main.js"
            main_js.write_text(
                main_js.read_text(encoding="utf-8")
                + "\nfunction badHacks(innRoof, player) {\n"
                + "  innRoof.scale.set(0.01, 0.01, 0.01);\n"
                + "  player.x = Math.max(-6.0, Math.min(6.0, player.x));\n"
                + "}\n",
                encoding="utf-8",
            )
            res = hd2d_web_gate.audit_hd2d_web_project(proj, enforce_strict=True, enforce_commercial=True)
            self.assertFalse(res["hd2d_web_ok"])
            self.assertTrue(any("HD2D_WEB_ROOF_SCALE_SHRINK_FORBIDDEN" in x for x in res["issues"]))
            self.assertTrue(any("HD2D_WEB_COORD_CLAMP_AIRWALL" in x for x in res["issues"]))

        # Defect 7 (v8.41.1): Naive `m.emissiveIntensity > 0.05` trap turning glTF stone/wood into glowing lamps
        with tempfile.TemporaryDirectory(prefix="ludus_v841_emissive_") as td:
            proj = _create_compliant_hd2d_web_project(Path(td) / "p7")
            main_js = proj / "src" / "main.js"
            main_js.write_text(
                main_js.read_text(encoding="utf-8")
                + "\nfunction badEmissiveScan(m) { if (m.emissiveIntensity > 0.05) { m.emissive.setHex(0xffbb55); } }\n",
                encoding="utf-8",
            )
            res = hd2d_web_gate.audit_hd2d_web_project(proj, enforce_strict=True, enforce_commercial=True)
            self.assertFalse(res["hd2d_web_ok"])
            self.assertTrue(any("HD2D_WEB_NAIVE_EMISSIVE_INTENSITY_TRAP" in x for x in res["issues"]))

    def test_v8411_linear_agx_and_collect_diegetic_emissive_materials(self) -> None:
        script = f"""
        const assert = require('assert');
        const Kit = require({json.dumps(str(KIT_JS_PATH))});
        assert.ok(Kit.SHADERS.POST_TILTSHIFT_AGX_FRAG.includes('u_inputIsLinear'));
        const stoneMat = {{ name: 'Mat_StoneBridge', emissive: {{ r: 0, g: 0, b: 0 }}, emissiveIntensity: 1.0 }};
        const lanternMat = {{ name: 'Mat_LanternGlow', emissive: {{ r: 0, g: 0, b: 0 }}, emissiveIntensity: 1.0 }};
        const windowMat = {{ name: 'Mat_Plaster', emissive: {{ r: 0.9, g: 0.6, b: 0.2 }}, emissiveIntensity: 1.0 }};
        const root = {{
          traverse(fn) {{
            fn({{ isMesh: true, name: 'BridgeDeck', material: stoneMat }});
            fn({{ isMesh: true, name: 'LampGlass', material: lanternMat }});
            fn({{ isMesh: true, name: 'InnWin', material: windowMat }});
          }}
        }};
        const found = Kit.collectDiegeticEmissiveMaterials(root);
        assert.strictEqual(found.length, 2);
        assert.ok(!found.includes(stoneMat), 'Default-black stone with emissiveIntensity=1.0 must NOT be collected!');
        assert.ok(found.includes(lanternMat) && found.includes(windowMat));
        console.log('V8411_NODE_OK');
        """
        node_bin = _resolve_node_bin()
        proc = subprocess.run([node_bin, "-e", script], capture_output=True, text=True, check=False)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("V8411_NODE_OK", proc.stdout)


if __name__ == "__main__":
    unittest.main()
