# LUDUS-HARNESS v8.42 — WebGL2 Physical Depth-DoF / Crevice SSAO / Selective Bloom, Pixel Art Purifier, Blender Craft Primitives & Anti-Programmer-Art Gates

> **Scope**: Universal Track D-Web (`hd2d_3d_pixel_diorama`) visual fidelity elevation closing the gap between programmer-art blockouts and commercial HD-2D dioramas. Zero game-specific identifiers.

---

## 1. WebGL2 Physical `DepthTexture` DoF, Laplacian Crevice SSAO & Pre-AgX Warm Bloom (`HD2D-WEB-DEPTH-DOF-SSAO-BLOOM-01`)

Implemented in [`design_v2/runtime/ludus_hd2d_three_kit.js`](./runtime/ludus_hd2d_three_kit.js):

- **Physical Camera-Space Depth-of-Field (`THREE.DepthTexture` + `viewZFromDepth`)**:
  - `createHD2DPostPipeline` attaches a `THREE.DepthTexture` (`UnsignedIntType`) to the offscreen HDR `WebGLRenderTarget` and reconstructs exact linear view-space depth in meters.
  - `createHD2DCameraRig.updatePartyDepthFocus(partyPositions, hasOccludedMember)` writes `camera.userData.ludusDof` (`focusNear`, `focusFar`, `nearTransition`, `farTransition`), automatically synced inside `postPipeline.render(scene, camera, timeSec)`.
  - Foreground framing roofs/trees closer than `focusNear` blur into creamy miniature bokeh; distant streets seen *through* sharp stone archways blur and separate via atmospheric depth haze (`u_depthFogStrength`), while foreground anti-bleed depth weighting keeps pixel characters razor-sharp without haloing onto blurred backgrounds.
- **Symmetric-Pair Laplacian Depth-Crevice SSAO (`u_ssaoStrength`)**:
  - Evaluates `centerZ - 0.5 * (zPlus + zMinus)` across opposite radial pairs. Because the linear-depth Laplacian vanishes identically on all flat ground planes and sloped ramps, flat surfaces remain spotless while concave architectural corners (pier bases, stair risers, wall footings, under eaves) gain rich grounding contact occlusion with zero extra geometry pass.
- **Selective Multi-Ring Pre-AgX Warm Bloom (`u_bloomStrength`, `u_bloomThreshold`)**:
  - Extracts HDR bright emitters (`luma > u_bloomThreshold`) via a wide Golden-Angle kernel BEFORE Troy Sobotka AgX tonemapping (`shoulderCap <= 0.94`), giving fire braziers, streetlamps, and mullioned windows warm painterly halos without blowing out window grids.
- **Crisp Pixel Surface & Billboard Prop Helpers**:
  - `configurePixelSurfaceTexture(THREE, tex)`: `magFilter = THREE.NearestFilter` + `minFilter = THREE.LinearMipmapLinearFilter` (`anisotropy = 4`) so close-up pixel texels stay crisp while distant tiles never shimmer.
  - `createPixelBillboardProp(THREE, tex, opts)`: bottom-anchored opaque alpha-cutout (`alphaTest: 0.45`, `transparent: false`, `depthWrite: true`, `castShadow: true`) Y-billboard/crossed foliage & street props that write exact pixel silhouettes into `DepthTexture` and shadow maps.
  - `createVolumetricLightHalo(THREE, opts)`: procedural radial soft-glow additive sprite + optional flickering `PointLight` for localized warm pools under archways and beside lamps.

---

## 2. Universal Pixel Art Purifier (`design_v2/foundry/hd2d_pixel_art_purifier.py`)

Turns raw illustrated/AI-generated orthographic grids, chroma-keyed prop cutout sheets, and directional character turnaround sheets into engine-ready HD-2D assets:
- `slice_tile_grid_to_pbr(...)`: trims cell borders, applies optional cosine toroidal seamless blending (`seamless=True` for repeating surfaces; `seamless=False` for local-UV whole windows, carved doors, and signs), and bakes `_normal.png`, `_roughness.png` (`>=0.90`), and `_ao.png`.
- `extract_cutout_prop_grid(...)`: border flood-fill chroma/background removal + HSV spill neutralization + binary `0/255` alpha snap + bottom-center foot anchoring (`y = H - 1`).
- `build_8dir_spritesheet_from_turnaround(...)`: builds deterministic `8×8` animated pixel spritesheets (`s, sw, w, nw, n, ne, e, se` × `walk0..3, idle4, attack5, cast6, hurt7`) from purified directional views via sub-region pixel skeletal deformation, preserving 100% of illustrated shading.

---

## 3. Universal Blender 5.x Architectural Craft Primitives (`design_v2/foundry/blender_hd2d_craft_primitives.py`)

Eliminates flat box-primitive blockouts while strictly respecting `world.json` walkable clearance:
- `build_voussoir_stone_arch_bridge(...)`: curved radial wedge voussoir arch rings + projecting keystone, spandrel masonry, stepped corbelled piers, under-deck timber beams, open rhythmic post-and-rail balustrades, and optional covered timber truss gallery roof.
- `build_half_timber_gable_building(...)`: stone foundation plinth, proud 3D-extruded timber framing beams, optional jettied upper floor, local-UV (`0..1`) recessed mullioned window bays with 3D sills/shutters & carved doorway, layered pitched roof with eave rafters, chimney & dormer (`enterable=True` splits `<Prefix>_Roof` & `<Prefix>_FrontWall` for IGN cutaway).
- `build_perimeter_cliff_and_rock_enclosure(...)`: faceted stratified mountain/coastal cliff massifs with top caps enclosing the diorama perimeter.
- `build_organic_terrace_lip(...)`, `build_crafted_waterwheel(...)` (`*_Rotor`, zero `_Wheel` suffix), and `build_crafted_fire_brazier(...)`.

---

## 4. Anti-Programmer-Art Commercial Gates (`HD2D-WEB-V842-01`, Rules 16–19)

Enforced in [`design_v2/verifiers/hd2d_web_gate.py`](./verifiers/hd2d_web_gate.py) under `--commercial`:
- **Rule 16 (`HD2D-WEB-DEPTH-DOF-SSAO-BLOOM-01`)**: verifies `DepthTexture` Depth-DoF + `u_ssaoStrength` + `u_bloomStrength` + `updatePartyDepthFocus`.
- **Rule 17 (`HD2D-WEB-ANTI-PROGRAMMER-SPRITE-01`)**: audits `assets/sprites/*.png` (`>= 3` sheets, `uniq5 >= 36` color clusters AND `grad_ratio >= 0.30` interior shading gradient) — hard-blocking flat `draw_rect`/`draw_ellipse` sprites.
- **Rule 18 (`HD2D-WEB-ANTI-PROGRAMMER-TEXTURE-LOCAL-UV-01`)**: audits base textures (`>= 4` textures, median `uniq5 >= 42`, zero `< 24` flat noise tiles), requires `>= 1` dedicated local-UV `*window*`/`*door*` architectural feature texture, and requires `configurePixelSurfaceTexture` / `NearestFilter` magFilter.
- **Rule 19 (`HD2D-WEB-ARCHITECTURAL-CRAFT-ENCLOSURE-01`)**: verifies `total_glb_vertices >= 3000`, hero bridge/building `.glb`s `>= 300` vertices each, perimeter cliff/rock enclosure geometry, and `createPixelBillboardProp` foliage/prop integration.
