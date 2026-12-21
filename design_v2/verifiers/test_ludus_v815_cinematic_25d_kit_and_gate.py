#!/usr/bin/env python3
"""
LUDUS-HARNESS v8.15 — Regression Tests for Universal Cinematic 2.5D Three.js Kit
(`runtime/ludus_cinematic_25d_three_kit.js`) and Gate (`verifiers/cinematic_25d_gate.py`).

100% synthetic & game-agnostic positive + anti-Goodhart negative tests adhering strictly
to AGENTS.md Iron Rule 1.
"""
from __future__ import annotations

import json
import struct
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

REPO_ROOT = Path(__file__).resolve().parents[2]
VERIFIERS_DIR = REPO_ROOT / "design_v2" / "verifiers"
RUNTIME_KIT = REPO_ROOT / "design_v2" / "runtime" / "ludus_cinematic_25d_three_kit.js"
EXPORTER_SCRIPT = REPO_ROOT / "design_v2" / "foundry" / "blender_character_glb_exporter.py"

if str(VERIFIERS_DIR) not in sys.path:
    sys.path.insert(0, str(VERIFIERS_DIR))

from cinematic_25d_gate import (  # noqa: E402
    audit_actor_glb_craft,
    evaluate_cinematic_25d_project,
)
from viewport_adaptation_gate import (  # noqa: E402
    evaluate_always_landscape_dpad_adaptation,
    evaluate_native_hd_gpu_efficiency,
)
import numpy as np  # noqa: E402
from PIL import Image  # noqa: E402


def _pack_synthetic_actor_glb(
    out_path: Path,
    *,
    trunk_island_count: int = 5,
    total_triangles: int = 2400,
    corrupt_uv: bool = False,
    schema: str = "ludus.actor_glb.v1",
    idle_pose: str = "low_side_weapon_carry",
    idle_frame_flags: Optional[Any] = None,
    animations_count: int = 8,
    skins_count: int = 1,
    multi_primitive: bool = False,
) -> Path:
    """Build a minimal valid GLB 2.0 with controllable topology, UVs, and metadata."""
    positions: List[Tuple[float, float, float]] = []
    uvs: List[Tuple[float, float]] = []
    indices: List[int] = []

    tris_per_island = max(1, total_triangles // max(1, trunk_island_count))
    for k in range(trunk_island_count):
        # Spread islands inside trunk zone y ∈ [0.25, 1.35], |x| <= 0.45 so they do not weld
        cx = -0.40 + 0.80 * ((k % 7) / 6.0)
        cy = 0.25 + 1.05 * ((k // 7) / max(1.0, (trunk_island_count // 7) + 1.0))
        cz = 0.02 * (k % 5)
        base_idx = len(positions)
        # Connected triangle fan of `tris_per_island` triangles on a single welded island
        positions.append((cx, cy, cz))
        uvs.append((0.25, 0.92 if corrupt_uv else 0.5))
        ring_verts = tris_per_island + 1
        for r in range(ring_verts):
            ang = (r / float(ring_verts)) * 6.2831853
            positions.append((cx + 0.012 * (r % 2 + 1) * (0.5 if r % 3 == 0 else 1.0) * (1 if ang < 3.14 else -1) * 0.3 + 0.004 * (r % 3),
                              cy + 0.010 * (1 if (r % 4) < 2 else -1),
                              cz + 0.005 * (r % 2)))
            uvs.append((0.5, 0.5))
        for r in range(tris_per_island):
            indices.extend([base_idx, base_idx + 1 + r, base_idx + 1 + ((r + 1) % ring_verts)])

    pos_bytes = b"".join(struct.pack("<fff", *p) for p in positions)
    uv_bytes = b"".join(struct.pack("<ff", *uv) for uv in uvs)
    idx_bytes = b"".join(struct.pack("<I", i) for i in indices)

    def pad4(b: bytes) -> bytes:
        rem = len(b) % 4
        return b + (b"\x00" * (4 - rem) if rem else b"")

    pos_bytes = pad4(pos_bytes)
    uv_bytes = pad4(uv_bytes)
    idx_bytes = pad4(idx_bytes)

    off_pos = 0
    off_uv = len(pos_bytes)
    off_idx = off_uv + len(uv_bytes)
    bin_blob = pos_bytes + uv_bytes + idx_bytes

    if idle_frame_flags is None:
        idle_frame_flags = [["weapon_melee"], ["weapon_melee"]]

    prim = {
        "attributes": {"POSITION": 0, "TEXCOORD_0": 1},
        "indices": 2,
    }
    primitives = [prim, dict(prim)] if multi_primitive else [prim]

    doc: Dict[str, Any] = {
        "asset": {
            "version": "2.0",
            "extras": {
                "ludus_actor_glb": {
                    "schema": schema,
                    "idle_pose": idle_pose,
                    "clips": {
                        "idle": {
                            "frame_flags": idle_frame_flags,
                            "standing_idle_choreo_pose": idle_pose,
                        }
                    },
                }
            },
        },
        "buffers": [{"byteLength": len(bin_blob)}],
        "bufferViews": [
            {"buffer": 0, "byteOffset": off_pos, "byteLength": len(pos_bytes)},
            {"buffer": 0, "byteOffset": off_uv, "byteLength": len(uv_bytes)},
            {"buffer": 0, "byteOffset": off_idx, "byteLength": len(idx_bytes)},
        ],
        "accessors": [
            {"bufferView": 0, "componentType": 5126, "count": len(positions), "type": "VEC3"},
            {"bufferView": 1, "componentType": 5126, "count": len(uvs), "type": "VEC2"},
            {"bufferView": 2, "componentType": 5125, "count": len(indices), "type": "SCALAR"},
        ],
        "meshes": [{"name": "actor_core", "primitives": primitives}],
        "skins": [{"joints": [0]} for _ in range(skins_count)],
        "animations": [{"name": f"clip_{i}", "channels": [], "samplers": []} for i in range(animations_count)],
    }

    json_bytes = json.dumps(doc, separators=(",", ":")).encode("utf-8")
    while len(json_bytes) % 4 != 0:
        json_bytes += b" "

    total_len = 12 + 8 + len(json_bytes) + 8 + len(bin_blob)
    header = struct.pack("<III", 0x46546C67, 2, total_len)
    jchunk = struct.pack("<II", len(json_bytes), 0x4E4F534A) + json_bytes
    bchunk = struct.pack("<II", len(bin_blob), 0x004E4942) + bin_blob
    out_path.write_bytes(header + jchunk + bchunk)
    return out_path


class TestLudusV815Cinematic25DKitAndGate(unittest.TestCase):
    def test_runtime_kit_syntax_and_pure_math_exports(self) -> None:
        self.assertTrue(RUNTIME_KIT.is_file(), f"Missing runtime kit: {RUNTIME_KIT}")
        js_probe = f"""
import * as kit from {json.dumps(RUNTIME_KIT.as_uri())};
const required = [
  'LUDUS_CINEMATIC_25D_KIT_VERSION',
  'normalizeFlagSet',
  'parseLudusActorGlb',
  'createPixelNoir3DActor',
  'createSkinned3DGhostTrail',
  'createPlanarWetGround',
  'createCinematic25DPostPipeline',
  'createCoupledWeatherController',
  'createCinematic25DCameraRig',
  'mapScreenDeltaToLandscapeDpad',
  'createAlwaysLandscapeDpadRig',
  'createNativeHdGpuGovernor',
  'collectRuntimeGpuTelemetry',
  'createGpuRainField',
  'createVolumetricLightCone',
  'createPixelPbrTextureFactory',
];
for (const k of required) {{
  if (!(k in kit)) throw new Error('Missing export: ' + k);
}}
const rotRight = kit.mapScreenDeltaToLandscapeDpad(0, 50, true, 58);
if (!rotRight.right || rotRight.moveX <= 0.75 || Math.abs(rotRight.moveY) > 0.01) throw new Error('Bad rotated D-pad right mapping: ' + JSON.stringify(rotRight));
const rig = kit.createAlwaysLandscapeDpadRig({{ dpadSizePx: 124, actionBtnPx: 52 }});
const lay = rig.applyLayout(390, 844);
const gov = kit.createNativeHdGpuGovernor();
const res = gov.resolveSceneResolution(lay.stageW, lay.stageH, true);
const gpuTel = kit.collectRuntimeGpuTelemetry(
  {{ info: {{ render: {{ calls: 48 }} }} }},
  {{ sceneRT: {{ width: res.width, height: res.height }}, lastMainPassDrawCalls: 48 }},
  [{{ totalTriangles: 22000 }}]
);
const mobTel = rig.getViewportTelemetry(390, 844, gpuTel);
const arrFlags = kit.normalizeFlagSet([['weapon_melee'], ['weapon_ranged']]);
if (!arrFlags.has('weapon_melee') || !arrFlags.has('weapon_ranged')) throw new Error('Bad array frame_flags normalization');
const weather = kit.createCoupledWeatherController();
weather.setPreset('night_rain', true);
for (let i = 0; i < 60; i++) weather.update(0.05, {{ underShelter: true }});
const shelteredWet = weather.getState().actorWetness;
for (let i = 0; i < 60; i++) weather.update(0.05, {{ underShelter: false }});
const exposedWet = weather.getState().actorWetness;
if (!(exposedWet > shelteredWet + 0.15)) throw new Error('Weather shelter coupling did not differentiate wetness: ' + shelteredWet + ' vs ' + exposedWet);
console.log(JSON.stringify({{ ok: true, version: kit.LUDUS_CINEMATIC_25D_KIT_VERSION, shelteredWet, exposedWet, mobTel }}));
"""
        proc = subprocess.run(
            ["node", "--input-type=module", "-e", js_probe],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, f"Kit probe failed:\nSTDOUT:{proc.stdout}\nSTDERR:{proc.stderr}")
        payload = json.loads(proc.stdout.strip())
        self.assertTrue(payload["ok"])
        # Direct end-to-end JS-Kit -> Python-Gate contract check (zero schema drift!)
        mob_tel = payload["mobTel"]
        dummy_img = np.full((844, 390, 3), 42, dtype=np.uint8)
        dummy_img[:, ::2, 0] = 68
        dpad_res = evaluate_always_landscape_dpad_adaptation(dummy_img, mob_tel)
        self.assertTrue(dpad_res["passed"], f"Kit telemetry failed ALWAYS-LANDSCAPE-DPAD-01: {dpad_res}")
        self.assertGreaterEqual(dpad_res["metrics"]["area_coverage"], 0.98)
        gpu_res = evaluate_native_hd_gpu_efficiency(mob_tel, require_3d_actors=True)
        self.assertTrue(gpu_res["passed"], f"Kit GPU governor failed NATIVE-HD-GPU-EFFICIENCY-01: {gpu_res}")

    def test_foundry_list_presets_and_builtin_rig(self) -> None:
        proc = subprocess.run(
            [sys.executable, str(EXPORTER_SCRIPT), "--list-presets"],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        data = json.loads(proc.stdout)
        self.assertEqual(data["schema"], "ludus.actor_glb_presets.v1")
        self.assertTrue(data["builtin_rig_available"])
        self.assertIn("low_side_weapon_carry", data["standing_idle_choreo_poses"])
        self.assertGreaterEqual(len(data["builtin_source_actions"]), 30)

    def test_actor_glb_craft_passes_valid_continuous_glb(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            glb = _pack_synthetic_actor_glb(Path(td) / "valid_actor.glb", trunk_island_count=6, total_triangles=4800)
            res = audit_actor_glb_craft(glb)
            self.assertTrue(res["passed"], f"Expected pass, got: {res}")
            self.assertLessEqual(res["metrics"]["trunk_zone_islands"], 18)
            self.assertTrue(res["metrics"]["idle_weapon_flag_present"])

    def test_actor_glb_craft_rejects_segmented_mannequin(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            glb = _pack_synthetic_actor_glb(Path(td) / "mannequin.glb", trunk_island_count=28, total_triangles=4800)
            res = audit_actor_glb_craft(glb)
            self.assertFalse(res["passed"])
            self.assertTrue(any("ACTOR_GLB_SEGMENTED_MANNEQUIN" in v for v in res["violations"]))

    def test_actor_glb_craft_rejects_corrupt_palette_uv(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            glb = _pack_synthetic_actor_glb(Path(td) / "bad_uv.glb", trunk_island_count=5, corrupt_uv=True)
            res = audit_actor_glb_craft(glb)
            self.assertFalse(res["passed"])
            self.assertTrue(any("ACTOR_GLB_PALETTE_UV_CORRUPT" in v for v in res["violations"]))

    def test_actor_glb_craft_rejects_empty_hand_weapon_idle(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            glb = _pack_synthetic_actor_glb(
                Path(td) / "empty_idle.glb",
                idle_pose="low_side_weapon_carry",
                idle_frame_flags=[[], []],
            )
            res = audit_actor_glb_craft(glb)
            self.assertFalse(res["passed"])
            self.assertTrue(any("ACTOR_GLB_EMPTY_HAND_WEAPON_IDLE" in v for v in res["violations"]))

    def test_project_gate_positive_and_negative_anti_goodhart(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "src").mkdir(parents=True)
            (root / "public" / "assets").mkdir(parents=True)
            _pack_synthetic_actor_glb(root / "public" / "assets" / "protagonist.glb", trunk_island_count=5)

            (root / "index.html").write_text("<html><body><div id='app'></div></body></html>", encoding="utf-8")
            (root / "src" / "main.ts").write_text(
                "\n".join(
                    [
                        "import { createPixelNoir3DActor, createSkinned3DGhostTrail, createPlanarWetGround,",
                        "  createCoupledWeatherController, createAlwaysLandscapeDpadRig } from './kit';",
                        "const simDt = 0.016; const vfxDt = 0.016;",
                    ]
                ),
                encoding="utf-8",
            )
            ok = evaluate_cinematic_25d_project(root, strict=True)
            self.assertTrue(ok["passed"], f"Expected synthetic compliant project to pass: {ok}")

            # Negative 1: inject CDN script -> must fail CIN25D-ZERO-CDN-01
            (root / "index.html").write_text(
                '<html><head><script src="https://unpkg.com/three@0.170.0/build/three.min.js"></script></head></html>',
                encoding="utf-8",
            )
            bad_cdn = evaluate_cinematic_25d_project(root, strict=True)
            self.assertFalse(bad_cdn["passed"])
            self.assertTrue(any("CIN25D_CDN_DEPENDENCY_FOUND" in v for v in bad_cdn["violations"]))

            # Negative 2: strip 3D ghost trail -> must fail CIN25D-DUAL-CLOCK-GHOST-01
            (root / "index.html").write_text("<html><body></body></html>", encoding="utf-8")
            (root / "src" / "main.ts").write_text(
                "createPixelNoir3DActor(); createPlanarWetGround(); createCoupledWeatherController(); createAlwaysLandscapeDpadRig(); const simDt = 0.016;",
                encoding="utf-8",
            )
            bad_ghost = evaluate_cinematic_25d_project(root, strict=True)
            self.assertFalse(bad_ghost["passed"])
            self.assertTrue(any("MISSING_3D_MOTION_GHOST_TRAIL" in v for v in bad_ghost["violations"]))

    def test_noir_contrast_gate_rejects_milky_double_gamma_washout(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "src").mkdir(parents=True)
            (root / "public" / "assets").mkdir(parents=True)
            _pack_synthetic_actor_glb(root / "public" / "assets" / "protagonist.glb", trunk_island_count=5)
            (root / "index.html").write_text("<html><body></body></html>", encoding="utf-8")
            (root / "src" / "main.ts").write_text(
                "createPixelNoir3DActor(); createSkinned3DGhostTrail(); createPlanarWetGround(); createCoupledWeatherController(); createAlwaysLandscapeDpadRig(); const simDt=0.016;",
                encoding="utf-8",
            )
            # Construct a milky washed-out night frame (luma_p05 ~ 0.24, simulating double-gamma AgX bug)
            h, w = 180, 320
            yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
            milky = np.zeros((h, w, 3), dtype=np.float32)
            milky[..., 0] = 0.22 + 0.08 * (xx / w)
            milky[..., 1] = 0.25 + 0.10 * (yy / h)
            milky[..., 2] = 0.30 + 0.10 * (yy / h)
            dist = np.hypot(xx - 160.0, yy - 70.0)
            glow = np.exp(-(dist * dist) / (2.0 * 14.0 * 14.0))
            milky[..., 0] = np.clip(milky[..., 0] + glow * 0.92, 0.0, 1.0)
            milky[..., 1] = np.clip(milky[..., 1] + glow * 0.68, 0.0, 1.0)
            milky[..., 2] = np.clip(milky[..., 2] + glow * 0.24, 0.0, 1.0)
            milky_path = root / "milky.png"
            Image.fromarray((milky * 255).astype(np.uint8)).save(milky_path)

            bad = evaluate_cinematic_25d_project(root, strict=True, night_shot=milky_path)
            self.assertFalse(bad["passed"])
            self.assertTrue(any("NOIR_MILKY_SHADOW_WASHOUT" in v for v in bad["violations"]), f"Expected milky washout violation: {bad}")

            # Velvety noir night frame (luma_p05 ~ 0.055, rich amber emitter + halation)
            velvet = np.zeros((h, w, 3), dtype=np.float32)
            velvet[..., 0] = 0.035 + 0.12 * (xx / w)
            velvet[..., 1] = 0.055 + 0.16 * (yy / h)
            velvet[..., 2] = 0.085 + 0.22 * (yy / h)
            # Soft ramp + bright glowing practical lamp
            velvet[..., 0] = np.clip(velvet[..., 0] + glow * 0.96, 0.0, 1.0)
            velvet[..., 1] = np.clip(velvet[..., 1] + glow * 0.72, 0.0, 1.0)
            velvet[..., 2] = np.clip(velvet[..., 2] + glow * 0.22, 0.0, 1.0)
            # Add gentle mid-tone gradient band so p95 - p05 >= 0.30
            velvet[110:, :, 0] = np.clip(velvet[110:, :, 0] + 0.24 * (xx[110:] / w), 0.0, 1.0)
            velvet[110:, :, 1] = np.clip(velvet[110:, :, 1] + 0.30 * (xx[110:] / w), 0.0, 1.0)
            velvet[110:, :, 2] = np.clip(velvet[110:, :, 2] + 0.36 * (xx[110:] / w), 0.0, 1.0)
            velvet_path = root / "velvet.png"
            Image.fromarray((velvet * 255).astype(np.uint8)).save(velvet_path)

            good = evaluate_cinematic_25d_project(root, strict=True, night_shot=velvet_path)
            self.assertTrue(good["subgates"]["CINEMATIC-NOIR-CONTRAST-01"]["passed"], f"Expected velvety noir pass: {good}")


if __name__ == "__main__":
    unittest.main()
