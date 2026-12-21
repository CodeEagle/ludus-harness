#!/usr/bin/env python3
"""
Regression suite for LUDUS-HARNESS v8.42.0:
  1. WebGL2 DepthTexture physical Depth-DoF, symmetric-pair Laplacian depth-crevice SSAO,
     selective pre-AgX warm Bloom, `configurePixelSurfaceTexture`, `createPixelBillboardProp`,
     and `createVolumetricLightHalo` in `ludus_hd2d_three_kit.js`.
  2. Universal pixel-art purifier (`design_v2/foundry/hd2d_pixel_art_purifier.py`):
     orthographic tile-grid PBR slicing, seamless toroidal edge blending, chroma-key cutout
     extraction + despill, and 8-direction animated spritesheet synthesis.
  3. Anti-programmer-art commercial quality gates (Rules 16-19) in `hd2d_web_gate.py`:
     intercepts flat draw_rect sprites, low-entropy noise textures / missing local-UV windows,
     low-craft box GLBs / unenclosed flat stages, and missing Depth-DoF/SSAO/Bloom.
"""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np
from PIL import Image

VERIFIERS_DIR = Path(__file__).resolve().parent
REPO_ROOT = VERIFIERS_DIR.parents[1]
FOUNDRY_DIR = REPO_ROOT / "design_v2" / "foundry"
KIT_JS_PATH = REPO_ROOT / "design_v2" / "runtime" / "ludus_hd2d_three_kit.js"

for _p in (str(REPO_ROOT), str(VERIFIERS_DIR), str(FOUNDRY_DIR)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import hd2d_pixel_art_purifier as purifier  # noqa: E402
import hd2d_web_gate  # noqa: E402
from test_ludus_v841_html_hd2d_kit_and_gate import (  # noqa: E402
    _create_compliant_hd2d_web_project,
    _resolve_node_bin,
    _synthesize_textured_glb,
)


class TestLudusV842DepthDofSsaoAndArtCraftGate(unittest.TestCase):
    def test_a_node_v842_depth_dof_ssao_bloom_billboard_and_halo(self) -> None:
        node_bin = _resolve_node_bin()
        script = f"""
        const assert = require('node:assert');
        const Kit = require({json.dumps(str(KIT_JS_PATH))});

        const frag = Kit.SHADERS.POST_TILTSHIFT_AGX_FRAG;
        assert.ok(frag.includes('u_depthTex') && frag.includes('viewZFromDepth'));
        assert.ok(frag.includes('u_ssaoStrength') && frag.includes('u_bloomStrength'));
        assert.ok(frag.includes('u_depthFogStrength') && frag.includes('computeDepthCoc'));
        const silFrag = Kit.SHADERS.OCCLUDED_SILHOUETTE_FRAG;
        assert.ok(silFrag.includes('vec2 atlasUv = vUv;'), 'OCCLUDED_SILHOUETTE_FRAG must not double-remap atlas UVs');
        assert.ok(!silFrag.includes('mix(u_uvBounds.x, u_uvBounds.z, vUv.x)'));

        class Vec2 {{ constructor(x = 0, y = 0) {{ this.x = x; this.y = y; }} set(x, y) {{ this.x = x; this.y = y; return this; }} }}
        class Vec3 {{
          constructor(x = 0, y = 0, z = 0) {{ this.x = x; this.y = y; this.z = z; }}
          set(x, y, z) {{ this.x = x; this.y = y; this.z = z; return this; }}
          copy(v) {{ this.x = v.x; this.y = v.y; this.z = v.z; return this; }}
        }}
        class Vec4 {{ constructor(x = 0, y = 0, z = 0, w = 0) {{ this.x = x; this.y = y; this.z = z; this.w = w; }} }}
        class Col {{ constructor(c = 0xffffff) {{ this.hex = c; }} setHex(h) {{ this.hex = h; }} }}
        class Geom {{
          translate() {{ return this; }}
          rotateX() {{ return this; }}
          clone() {{ return new Geom(); }}
          dispose() {{}}
        }}
        class Mat {{
          constructor(cfg = {{}}) {{ Object.assign(this, cfg); this.color = new Col(); this.emissive = new Col(0); }}
          dispose() {{}}
        }}
        class Obj3D {{
          constructor() {{ this.position = new Vec3(); this.rotation = new Vec3(); this.scale = new Vec3(1,1,1); this.children = []; this.userData = {{}}; }}
          add(c) {{ this.children.push(c); }}
        }}
        class Mesh extends Obj3D {{ constructor(g, m) {{ super(); this.isMesh = true; this.geometry = g; this.material = m; }} }}
        class DepthTexture {{ constructor(w, h) {{ this.width = w; this.height = h; }} }}
        class DataTexture {{ constructor(d, w, h) {{ this.data = d; this.width = w; this.height = h; }} }}
        class PointLight extends Obj3D {{ constructor(c, i, d, dec) {{ super(); this.color = c; this.intensity = i; this.distance = d; this.decay = dec; }} }}

        const MockTHREE = {{
          NearestFilter: 1003, LinearFilter: 1006, LinearMipmapLinearFilter: 1008,
          HalfFloatType: 1016, UnsignedIntType: 1014, DoubleSide: 2, AdditiveBlending: 2,
          Vector2: Vec2, Vector3: Vec3, Vector4: Vec4, Color: Col,
          PlaneGeometry: Geom, CircleGeometry: Geom,
          ShaderMaterial: Mat, MeshStandardMaterial: Mat, MeshBasicMaterial: Mat,
          Group: Obj3D, Scene: Obj3D, Mesh: Mesh, OrthographicCamera: Obj3D,
          DepthTexture: DepthTexture, DataTexture: DataTexture, PointLight: PointLight,
          WebGLRenderTarget: class {{ constructor(w, h) {{ this.width = w; this.height = h; this.texture = {{}}; }} setSize() {{}} dispose() {{}} }},
        }};
        const mockRenderer = {{ getRenderTarget() {{ return null; }}, setRenderTarget() {{}}, clear() {{}}, render() {{}} }};

        const post = Kit.createHD2DPostPipeline(MockTHREE, mockRenderer, {{}});
        assert.ok(post.renderTarget.depthTexture instanceof DepthTexture, 'Must attach WebGL2 DepthTexture');
        assert.strictEqual(post.uniforms.u_hasDepthTex.value, 1.0);
        assert.ok(post.uniforms.u_ssaoStrength.value > 0.2);
        assert.ok(post.uniforms.u_bloomStrength.value > 0.2);

        const cam = new Obj3D();
        cam.near = 0.25;
        cam.far = 160.0;
        cam.fov = 26;
        cam.lookAt = () => {{}};
        cam.updateProjectionMatrix = () => {{}};
        const rig = Kit.createHD2DCameraRig(MockTHREE, cam, {{ pitchDeg: -22, fovDeg: 26, distance: 20 }});
        rig.updatePartyDepthFocus([{{ x: 0, y: 0, z: 0 }}, {{ x: 0, y: 2.5, z: -2 }}], false);
        assert.ok(cam.userData.ludusDof && cam.userData.ludusDof.focusNear > 2.0);
        post.render(new Obj3D(), cam, 1.2);
        assert.strictEqual(post.uniforms.u_focusNear.value, cam.userData.ludusDof.focusNear);
        assert.strictEqual(post.uniforms.u_cameraFar.value, 160.0);

        const surfTex = Kit.configurePixelSurfaceTexture(MockTHREE, {{}}, {{}});
        assert.strictEqual(surfTex.magFilter, MockTHREE.NearestFilter);
        assert.strictEqual(surfTex.minFilter, MockTHREE.LinearMipmapLinearFilter);
        assert.strictEqual(surfTex.generateMipmaps, true);

        const propTex = {{ image: {{ width: 96, height: 144 }} }};
        const prop = Kit.createPixelBillboardProp(MockTHREE, propTex, {{ height: 3.6, mode: 'y-billboard' }});
        assert.strictEqual(prop.material.alphaTest, 0.45);
        assert.strictEqual(prop.material.transparent, false);
        assert.strictEqual(prop.material.depthWrite, true);
        assert.strictEqual(prop.mesh.castShadow, true);
        prop.update(cam, 1.5);

        const halo = Kit.createVolumetricLightHalo(MockTHREE, {{ attachPointLight: true, radius: 2.0, color: 0xffaa44 }});
        assert.ok(halo.light instanceof PointLight);
        assert.strictEqual(halo.material.blending, MockTHREE.AdditiveBlending);
        halo.update(cam, 2.0, 0.8);

        console.log('V842_NODE_OK');
        """
        proc = subprocess.run([node_bin, "-e", script], capture_output=True, text=True, check=False)
        self.assertEqual(proc.returncode, 0, proc.stderr + "\n" + proc.stdout)
        self.assertIn("V842_NODE_OK", proc.stdout)

    def test_b_pixel_art_purifier_tile_pbr_cutout_and_8dir_sprites(self) -> None:
        with tempfile.TemporaryDirectory(prefix="ludus_v842_purifier_") as td:
            root = Path(td)
            # 1. Synthetic 2x2 textured material grid
            yy, xx = np.mgrid[0:256, 0:256]
            grid = np.zeros((256, 256, 3), dtype=np.uint8)
            grid[..., 0] = np.clip(60 + (xx % 128) + (yy % 11) * 7, 0, 255)
            grid[..., 1] = np.clip(70 + (yy % 128) + (xx % 9) * 8, 0, 255)
            grid[..., 2] = np.clip(80 + ((xx + yy) % 29) * 5, 0, 255)
            grid_p = root / "mat_grid.png"
            Image.fromarray(grid, "RGB").save(grid_p)

            tex_out = root / "textures"
            out_map = purifier.slice_tile_grid_to_pbr(
                grid_p, 2, 2, ["px_stone", "px_cobble", "px_wood", "px_window"],
                tex_out, target_px=64, seamless_flags=[True, True, True, False],
            )
            self.assertEqual(len(out_map), 4)
            for stem in ("px_stone", "px_window"):
                self.assertTrue((tex_out / f"{stem}.png").is_file())
                self.assertTrue((tex_out / f"{stem}_normal.png").is_file())
                self.assertTrue((tex_out / f"{stem}_roughness.png").is_file())
                self.assertTrue((tex_out / f"{stem}_ao.png").is_file())

            # 2. Synthetic 2x1 chroma-keyed prop cutout & turnaround sprite sheet
            prop_grid = np.zeros((160, 320, 3), dtype=np.uint8)
            prop_grid[..., 0] = 255
            prop_grid[..., 1] = 0
            prop_grid[..., 2] = 255  # #FF00FF magenta key
            for ci, x_off in enumerate((0, 160)):
                sub_y, sub_x = np.mgrid[24:140, 42:118]
                prop_grid[24:140, x_off + 42 : x_off + 118, 0] = np.clip(40 + sub_x * 2 + ci * 20, 0, 220)
                prop_grid[24:140, x_off + 42 : x_off + 118, 1] = np.clip(60 + sub_y + (sub_x % 7) * 9, 0, 230)
                prop_grid[24:140, x_off + 42 : x_off + 118, 2] = np.clip(50 + ((sub_x + sub_y) % 13) * 11, 0, 220)
            prop_p = root / "prop_grid.png"
            Image.fromarray(prop_grid, "RGB").save(prop_p)

            cut_out = purifier.extract_cutout_prop_grid(prop_p, 1, 2, ["pine_a", "pine_b"], root / "props", target_height_px=96)
            self.assertTrue(cut_out["pine_a"].is_file())
            pine_rgba = np.array(Image.open(cut_out["pine_a"]).convert("RGBA"))
            self.assertEqual(pine_rgba[0, 0, 3], 0, "Magenta background must become transparent")
            self.assertGreater(int((pine_rgba[-2, :, 3] > 128).sum()), 0, "Cutout must be bottom-anchored")

            sheet_p = root / "hero_8dir.png"
            purifier.build_8dir_spritesheet_from_turnaround(
                prop_p, 1, 2, {"s": (0, 0), "se": (0, 1), "n": (0, 0)}, sheet_p, cell_px=64,
            )
            self.assertTrue(sheet_p.is_file())
            with Image.open(sheet_p) as sim:
                self.assertEqual(sim.size, (512, 512))
            u5, gr = hd2d_web_gate._measure_image_pixel_richness(sheet_p, require_alpha_mask=True)
            self.assertGreaterEqual(u5, 36)
            self.assertGreaterEqual(gr, 0.30)

    def test_c_v842_commercial_art_gates_intercept_programmer_art_defects(self) -> None:
        # Defect 8: Flat draw_rect 5-color programmer-art sprite
        with tempfile.TemporaryDirectory(prefix="ludus_v842_flat_spr_") as td:
            proj = _create_compliant_hd2d_web_project(Path(td) / "p_spr")
            flat_spr = np.zeros((64, 64, 4), dtype=np.uint8)
            flat_spr[12:56, 20:44] = (48, 108, 128, 255)
            flat_spr[10:22, 24:40] = (235, 198, 170, 255)
            Image.fromarray(flat_spr, "RGBA").save(proj / "assets" / "sprites" / "hero_a_8dir.png")
            res = hd2d_web_gate.audit_hd2d_web_project(proj, enforce_strict=True, enforce_commercial=True)
            self.assertFalse(res["hd2d_web_ok"])
            self.assertTrue(any("HD2D_WEB_PROGRAMMER_FLAT_SPRITE_DETECTED" in x for x in res["issues"]))

        # Defect 9: Low-entropy flat noise texture & missing local-UV window texture
        with tempfile.TemporaryDirectory(prefix="ludus_v842_flat_tex_") as td:
            proj = _create_compliant_hd2d_web_project(Path(td) / "p_tex")
            (proj / "assets" / "textures" / "px_window_warm.png").unlink()
            Image.new("RGBA", (64, 64), (118, 120, 122, 255)).save(proj / "assets" / "textures" / "px_cobble.png")
            res = hd2d_web_gate.audit_hd2d_web_project(proj, enforce_strict=True, enforce_commercial=True)
            self.assertFalse(res["hd2d_web_ok"])
            self.assertTrue(any("HD2D_WEB_PROGRAMMER_FLAT_TEXTURE_OR_NO_LOCAL_UV" in x for x in res["issues"]))

        # Defect 10: Low-craft 4-vertex box bridge GLB & unenclosed flat stage
        with tempfile.TemporaryDirectory(prefix="ludus_v842_box_glb_") as td:
            proj = _create_compliant_hd2d_web_project(Path(td) / "p_glb")
            (proj / "assets" / "models" / "arch_bridge.glb").write_bytes(
                _synthesize_textured_glb("Arch_StoneBridge", with_texture=True, vert_count=24)
            )
            (proj / "assets" / "models" / "perimeter_cliffs.glb").unlink()
            res = hd2d_web_gate.audit_hd2d_web_project(proj, enforce_strict=True, enforce_commercial=True)
            self.assertFalse(res["hd2d_web_ok"])
            self.assertTrue(any("HD2D_WEB_LOW_CRAFT_GEOMETRY_OR_UNENCLOSED_STAGE" in x for x in res["issues"]))

        # Defect 11: Missing updatePartyDepthFocus depth-DoF wiring
        with tempfile.TemporaryDirectory(prefix="ludus_v842_nodof_") as td:
            proj = _create_compliant_hd2d_web_project(Path(td) / "p_dof")
            main_js = proj / "src" / "main.js"
            main_js.write_text(
                main_js.read_text(encoding="utf-8").replace("camRig.updatePartyDepthFocus([playerPos, follower.position], false);", ""),
                encoding="utf-8",
            )
            res = hd2d_web_gate.audit_hd2d_web_project(proj, enforce_strict=True, enforce_commercial=True)
            self.assertFalse(res["hd2d_web_ok"])
            self.assertTrue(any("HD2D_WEB_DEPTH_DOF_SSAO_BLOOM_MISSING" in x for x in res["issues"]))


if __name__ == "__main__":
    unittest.main()
