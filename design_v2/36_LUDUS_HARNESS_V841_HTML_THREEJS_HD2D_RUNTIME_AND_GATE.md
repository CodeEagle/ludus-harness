# LUDUS-HARNESS v8.41.0 — Universal Zero-CDN HTML5 + Three.js WebGL2 HD-2D Runtime Kit & Gate (`Track D-Web`)

> **Scope**: Universal Track D-Web (`hd2d_html_threejs_diorama`) zero-CDN runtime kit ([`design_v2/runtime/ludus_hd2d_three_kit.js`](./runtime/ludus_hd2d_three_kit.js)), vendored kit drift synchronization (`python3 -m ludus sync-web-kits`), and 14-family static/asset readiness gate ([`design_v2/verifiers/hd2d_web_gate.py`](./verifiers/hd2d_web_gate.py)). Zero external CDN URLs, zero game-specific identifiers.

---

## 1. Track D-Web Architecture & Zero-CDN Kit Sync (`HD2D-WEB-KIT-SYNC-01`)

Browser-native HTML5 + Three.js WebGL2 HD-2D games achieve the same commercial miniature-diorama craft as Track D Godot 4 builds while booting instantaneously without WASM `.pck` downloads or external CDN dependencies:

```bash
# Sync canonical zero-CDN runtime kits into <web-dir>/vendor/ludus/ and write .ludus_web_kits_manifest.json
python3 -m ludus sync-web-kits --web-dir <project>

# Drift-check SHA-256 parity without mutating target files
python3 -m ludus sync-web-kits --web-dir <project> --check
```

- **Zero External CDNs (`HD2D-WEB-ZERO-CDN-01`)**: Bundle Three.js and all LUDUS runtime kits locally under `vendor/`. External `http://` / `https://` script, stylesheet, font, or asset URLs are hard-blocked.
- **Manifest Drift Guard**: `.ludus_web_kits_manifest.json` records SHA-256 digests for `vendor/ludus/ludus_hd2d_three_kit.js` and companion kits (`ludus_game_feel_kit.js`, `ludus_audio_feel_kit.js`, `ludus_adaptive_bgm_kit.js`, `ludus_economy_balance_kit.js`, `ludus_one_hand_input.js`, etc.).

---

## 2. Universal Three.js HD-2D Runtime Kit (`ludus_hd2d_three_kit.js`)

Packaged as a zero-dependency UMD module supporting both Node.js `require(...)` (headless deterministic physics/shader tests without WebGL) and browser `window.LudusHD2DThreeKit`:

### A. Deterministic Pure-JS Traversal & Trail Core
- **`sampleLayeredFloorHeight(floors, x, z, prevY = null, stepLimit = 0.36)`**: Resolves continuous floor height across overlapping multi-elevation slabs (e.g., an elevated bridge deck over a walkable lower street), prioritizing `axis: 'x' | 'z'` sloped ramps within `stepLimit` at slab/ramp junctions.
- **`moveAndSlide3D(pos, velXZ, dt, worldData, opts = { radius: 0.28, stepLimit: 0.36 })`**: Capsule tangential sliding locomotion over `worldData.floors` + `worldData.barriers` (AABB slabs and cylindrical blockers), returning `{ x, y, z, realSpeed, blocked, surface }` with zero coordinate-clamp invisible air walls.
- **`samplePolyline3DTrail(breadcrumbs, targetArcDist)`**: Samples party followers by cumulative **3D arc-length**, returning `{ position: { x, y, z }, tangentXZ: { x, z }, dir8 }` while preserving true bridge/stair `Y` elevation.
- **`vectorToDir8(vx, vz)` & `createFootstepTracker({ stride, minRealSpeed })`**: Maps XZ velocity to canonical 8 directions and suppresses phantom wall-push footsteps whenever `realSpeed < 0.18`.

### B. WebGL2 Shader Table (`SHADERS`)
- **`POST_VERT` / `POST_TILTSHIFT_AGX_FRAG`**: Troy Sobotka AgX filmic tonemapping (`u_shoulderCap <= 0.94`) paired with crisp center-band Vogel-disk Tilt-Shift Bokeh DoF (`u_topBlurEnd = 0.14 <= 0.16`, `u_bottomBlurStart = 0.87 >= 0.86`, 4-tap `u_mobileFast` thermal mode, and `u_dialogueFocus`).
- **`OCCLUDED_SILHOUETTE_VERT` / `OCCLUDED_SILHOUETTE_FRAG`**: 2-pass `THREE.GreaterDepth` hollow warm-golden 2px silhouette contour (`u_fillAlpha = 0.0`, `if (outA < 0.02) discard;`, `u_strength` `0..1`, `u_uvBounds` atlas region clamping).
- **`ROOF_CUTAWAY_IGN_CHUNK`**: Stationary opaque-pass Interleaved Gradient Noise (IGN) radial + front-eave dissolve with warm cross-section rim glow.
- **`RAIN_PUDDLE_VERT` / `RAIN_PUDDLE_FRAG`**: Real-time planar upside-down mirror reflection (`u_reflTex`), concentric raindrop impact rings, interactive footstep ripple waves, and winter freeze transition.
- **`TRANSLUCENT_WATER_VERT` / `TRANSLUCENT_WATER_FRAG`**: Beer-Lambert translucent crystal-clear water (`alpha` `0.18..0.68`) with procedural submerged riverbed caustics and Fresnel reflection.
- **`MAGIC_CIRCLE_VERT` / `MAGIC_CIRCLE_FRAG` & `SLASH_ARC_VERT` / `SLASH_ARC_FRAG`**: Rotating octal rune sigils (`peakAlpha <= 0.50`) and Gilland-eroded crescent blade arcs.

### C. Three.js Scene Factory Helpers
- **`createHD2DPostPipeline(THREE, renderer, opts)`**: Offscreen `WebGLRenderTarget` + full-screen AgX / Tilt-Shift composite pass.
- **`createHD2DCameraRig(THREE, camera, opts)`**: Locks pitch within `[-35, -15]` deg and telephoto FOV within `[18, 34]` deg, enforces portrait/narrow-screen hero frustum containment (`clampFocusToKeepActorOnScreen`), party-span DoF (`updatePartyDepthFocus`), directional trauma (`addDirectionalTrauma`), `focusRack`, and deterministic `snapForABCapture`.
- **`createSpriteActor(THREE, texture, atlasCols, atlasRows, opts)`**: Enforces `THREE.NearestFilter`, `alphaTest: 0.35`, `obliqueHeightCompensation: 1.12`, `THREE.GreaterDepth` hollow golden silhouette sub-mesh, grounded contact shadow disc, rain/snow clothing shading, and combat dash `spawnAfterimage`.
- **`applyRoofCutawayMaterial(THREE, material, uniforms)` & `createRoofCutawayController(THREE)`**: Dissolves both roofs and camera-facing front walls above the floor plinth via stationary IGN stipple (`registerBuilding`, `update`, `isPositionSheltered`) while **never** mutating roof `.scale`.
- **`createRainPuddleMesh` / `createTranslucentWaterMesh` / `createCombatVFXHelpers` / `createMobileThermalGovernor`**: Caps mobile DPR `<= 1.75` (desktop `<= 2.0`), limits mobile frame rate to `45 FPS`, and disables mobile planar reflection RenderTargets.

---

## 3. 14-Rule Static & Asset Gate (`hd2d_web_gate.py`)

Run via the unified CLI before visual inspection:

```bash
python3 -m ludus hd2d-web-gate --project-root <project> --strict --commercial
```

| # | Gate ID | Enforced Contract |
|---|---|---|
| 1 | `HD2D-WEB-ZERO-CDN-01` | Zero external `http(s)://` CDN scripts, fonts, stylesheets, or remote assets |
| 2 | `HD2D-WEB-KIT-SYNC-01` | `.ludus_web_kits_manifest.json` + `vendor/ludus/ludus_hd2d_three_kit.js` SHA-256 parity & app wiring |
| 3 | `HD2D-WEB-ROUTES-CONTINUITY-01` | `world.json` + `routes.json` verified via `audit_route_continuity` (including over/under bridges) |
| 4 | `HD2D-WEB-GLB-STAGE-WHEEL-01` | All textured `.glb` assets pass `inspect_glb_stage(..., stage="textured")` & `find_glb_wheel_suffix_traps` |
| 5 | `HD2D-WEB-CAM-TELEPHOTO-01` | Telephoto pitch `[-35, -15]` deg, FOV `[18, 34]` deg, and portrait frustum actor containment |
| 6 | `HD2D-WEB-TILTSHIFT-AGX-01` | Center-crisp Tilt-Shift (`topBlurEnd <= 0.16`, `bottomBlurStart >= 0.86`) + AgX (`shoulderCap <= 0.94`) |
| 7 | `HD2D-WEB-MATTE-PIXEL-01` | Matte diorama roughness `>= 0.85` on 3D architecture/ground & `NearestFilter` on 2D pixel sprites |
| 8 | `HD2D-WEB-OCCLUSION-RIM-01` | 2-pass `GreaterDepth` + `discard` hollow warm-golden silhouette (`u_fillAlpha = 0.0`) |
| 9 | `HD2D-WEB-ROOF-CUTAWAY-01` | Stationary IGN roof + front-wall dollhouse cutaway; strictly bans roof `.scale` shrinking |
| 10 | `HD2D-WEB-ZERO-AIRWALL-01` | Zero coordinate-clamp air walls on player X/Z; requires `moveAndSlide3D` tangential capsule slide |
| 11 | `HD2D-WEB-LOCO-TRAIL-FOOTSTEP-01` | 8-direction animation + `samplePolyline3DTrail` 3D arc-length followers + `realSpeed < 0.18` footstep guard |
| 12 | `HD2D-WEB-WEATHER-WATER-01` | 4-phase Day/Night + 4-state weather + planar mirror puddles + clear water caustics + shelter wetness coupling |
| 13 | `HD2D-WEB-SEAMLESS-COMBAT-01` | Seamless in-world Break & Boost combat (zero `battle.html` reload) + dash afterimages/shader VFX + audio |
| 14 | `HD2D-WEB-PORTRAIT-MOBILE-THERMAL-01` | HD bust portraits (`>= 420px`, non-nearest), mobile virtual joystick/touch, DPR `<= 1.75`/`<= 2.0` & 45 FPS cap |
| 15 | `HD2D-WEB-LINEAR-AGX-01` / `HD2D-WEB-EMISSIVE-SCOPE-01` | Linear `WebGLRenderTarget` `u_inputIsLinear` AgX guard (bans double-gamma shadow crush) & `collectDiegeticEmissiveMaterials(root)` (bans naive `mat.emissiveIntensity > 0.05` turning stone/wood glTF meshes into glowing lamps) |

## 4. Round-2 Empirical Introspection Hardening (`v8.41.1`)

Live WebGL2 inspection against a fresh-IP HTML5 + Three.js HD-2D vertical slice uncovered three universal Three.js pitfalls now prevented directly in the kit and static gate:
1. **Linear `WebGLRenderTarget` AgX Guard (`HD2D-WEB-LINEAR-AGX-01`)**: Three.js r165 renders offscreen `WebGLRenderTarget` passes in **linear** radiance. Unconditionally applying `pow(tex.rgb, vec3(2.2))` inside a fullscreen AgX pass double-gamma-crushes night ground and under-bridge shadows to pitch black. `POST_TILTSHIFT_AGX_FRAG` now exposes `uniform float u_inputIsLinear = 1.0;` and Rule 15 enforces linear-RT awareness.
2. **Diegetic Emissive Material Scope (`HD2D-WEB-EMISSIVE-SCOPE-01`)**: `GLTFLoader` initializes every `MeshStandardMaterial` with `emissiveIntensity = 1.0` and `emissive = #000000`. Checking `m.emissiveIntensity > 0.05` without verifying `emissive` RGB sum turns stone bridges, roofs, and pine foliage into glowing lamps at dusk/night. `LudusHD2DThreeKit.collectDiegeticEmissiveMaterials(root)` filters strictly to genuine lantern/window/beacon materials, and Rule 15 blocks naive `emissiveIntensity >` checks.
3. **Async Texture Sync & Concurrent Serving**: `createSpriteActor` now syncs `u_texSize` automatically once async `texture.image` decodes and renders the `GreaterDepth` hollow golden contour at `renderOrder = 20`; local static preview servers should use `ThreadingHTTPServer` so concurrent `GLTFLoader` fetches never abort sockets.
