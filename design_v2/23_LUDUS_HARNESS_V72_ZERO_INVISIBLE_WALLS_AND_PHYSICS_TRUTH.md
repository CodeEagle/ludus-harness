# LUDUS-HARNESS v7.2 — Universal Zero-Invisible-Walls (`HD2D-ENV-BOUNDARY-01`), Physics-First Traversal & Lighting Discipline

> Distilled from Christopher Totten (*An Architectural Approach to Level Design*), Celia Hodent (*The Gamer's Brain*), Jason Gregory (*Game Engine Architecture*), Bruce Block (*The Visual Story*), and James Gurney (*Color and Light*), informed by Claude Opus architectural review.
> **Strict `AGENTS.md` Law 1 Compliance**: Zero game-specific identifiers, asset names, or coordinates.

---

## 1. `HD2D-ENV-BOUNDARY-01` — Zero Invisible Walls (严禁空气墙)

### Core Constitutional Laws
1. **Physics Is the Single Source of Truth**:
   - Every movable actor (player leader, party followers, escorts, roaming NPCs) is a `CharacterBody3D` (with `CapsuleShape3D`, `floor_snap_length >= 0.30`, `floor_max_angle >= 38°`) moving via `move_and_slide()`.
   - Actor elevation (`y`) comes from physical floor/bridge/stair contact — never hand-coded coordinate tables or hardcoded arch constants.
2. **Every Stop Has a Visible Diegetic Cause**:
   - Wherever movement stops, a visible 3D architectural or natural barrier (`height >= 0.25m`: courtyard wall, stone curb, riverside balustrade, bridge parapet, market stall, crate cluster, hedge/boulder row, closed gate leaf, or visible cliff/water drop with railing) sits within `actor_radius + 0.05m`.
3. **Every Solid-Looking Prop Blocks**:
   - No walk-through crates, barrels, columns, stalls, or walls. Visual mesh and `StaticBody3D` collider MUST be created from one single source of truth:
     - **Procedural/kit props**: coupled via `HD2DPhysicsBoundaryKit.add_diegetic_barrier(parent, visual, size, xform)` (one transform & one size drive BOTH visual and `CollisionShape3D`).
     - **DCC `.glb` assets**: exported from Blender with native Godot `-col` / `-colonly` collision meshes (`blender_hd2d_asset_foundry.py`) so Godot's importer builds exact trimesh/convex `StaticBody3D` colliders automatically.
4. **Map Exits Are Visible Open Thresholds + `Area3D` Triggers**:
   - Never stop a player with an invisible clamp short of a gate or road exit. Open exits use an `Area3D` zone trigger flush with the visible archway or road border; closed paths show a visible locked gate, cart, or collapsed wall.
5. **Coordinate-Projection Air Walls Are Permanently Banned**:
   - Hand-written `_clamp_walkable_position()` functions using `clampf(pos.x / pos.z, ...)` or conditional axis snaps (`if p.x < A and p.z < B: p.z = B`) are **banned** on actor movement (`HD2D_BOUNDARY_COORD_WALL`). Camera framing clamps inside `Camera3D` rigs remain explicitly permitted.

---

## 2. Universal Godot Runtime Kit (`design_v2/runtime/godot/hd2d_physics_boundary_kit.gd`)
- `make_actor_body(radius, height)` — builds a standardized `CharacterBody3D` + `CapsuleShape3D` with smooth ramp/bridge floor snapping (`floor_snap_length = 0.38`, `floor_max_angle = 42°`).
- `add_diegetic_barrier(parent, visual, collider_size, xform, shape_inset, layer)` — spawns ONE `StaticBody3D` owning BOTH the visible mesh and its exact `BoxShape3D` collider (minimum `1.2m` collider height so low curbs/railings reliably block without air-gap drift).
- `add_walkable_floor_slab(parent, slab_name, center, width_x, depth_z, ...)` — adds a flush `StaticBody3D` ground slab under walkable terrain plazas/roads so `CharacterBody3D` smoothly transitions between ground slabs and `-col` Blender bridges/ramps.
- `add_zone_exit_trigger(parent, trigger_name, center, size)` — creates an `Area3D` doorway/road-exit trigger cleanly aligned to the visible portal opening.

---

## 3. Lighting Hierarchy & Sprite Grounding Discipline (`HD2D-LIGHT-HIER-01` & `HD2D-GROUND-02`)
- **Lighting Hierarchy**: 1 dominant shadowed key `DirectionalLight3D`, `<= 3` shadowed hero practical point lights per view, crisp crevice SSAO (`radius <= 0.85`, `intensity <= 1.25` instead of muddy over-wide halos), and global saturation `>= 0.85` (grade mood via sky/light temperature rather than crushing sprite reds/accents).
- **Daylight Chiaroscuro & Atmosphere Parity (`HD2D-DAYLIGHT-MOOD-01`, v7.7)**: Never turn a daytime HD-2D scene into flat, washed-out noon by pairing high directional sun (`> 1.5`) with warm ambient fill and zero depth fog. Transfer nighttime rendering discipline into daytime: pair **cool blue shadow ambient** (`energy 0.36..0.46`) with **restrained low-angle golden-hour raking key light** (`energy 0.95..1.25`), preserve **real depth fog** (`fog_density >= 0.008`), **warm practical doorway/lantern accents with velvety HDR bloom** (`glow_hdr_threshold <= 1.08`), **volumetric light shafts**, and **frame vignette** so daytime feels every bit as atmospheric and cohesive as nighttime.
- **Material Caching**: Cache nearest-neighbor matte material overrides by source `RID` instead of duplicating materials per instance endlessly, and check alpha textures directly rather than string-matching `"Leaf"` in resource names.
- **Anti-Silent-Pass Gate Integrity**: Every `has_*` telemetry key emitted by `hd2d_godot_gate.py` MUST map to an explicit `issues` or `warnings` rule — never silently computed and ignored.

---

## 4. `HD2D-MOBILE-TOUCH-01` — Universal Mobile / Touch Control Compatibility
- **Auto-Activating Virtual Analog Stick + Tactile Action Cluster** (`design_v2/runtime/godot/hd2d_mobile_touch_overlay.gd`):
  - Auto-activates on touch devices (`DisplayServer.is_touchscreen_available()`, Web `ontouchstart`/`maxTouchPoints`, narrow mobile viewports `<= 960px`, or first `InputEventScreenTouch`) and provides a subtle toggle chip for desktop previewing (auto-hidden in capture mode).
  - Feeds real `Input.action_press` / `Input.parse_input_event` so `CharacterBody3D` 8-direction movement and interaction work identically across keyboard, gamepad, and mobile touchscreens.
  - **Context-Aware Auto-Hide**: Automatically hides overworld touch controls whenever Title Screen, Cutscene, Dialogue/Shop modals, Pause Menu, or Turn-Based Battle UI are open so controls never occlude buttons or text; releases all virtual directions on focus loss (`anti-stuck`).
  - **Touch-Ready Modals & HTML Shell**: Set `pointing/emulate_mouse_from_touch=true` in `project.godot`, enable tap-to-advance dialogue & clickable shop/battle buttons (`>= 48px` hit targets), and harden exported Web HTML with `touch-action: none; overscroll-behavior: none; user-scalable=no; viewport-fit=cover`.
- **Mobile Crisp 60fps GPU & Responsive Portrait/Landscape Scaling (`HD2D-MOBILE-PERF-01` / `HD2D-MOBILE-LAYOUT-01`, v7.5)**:
  - **Ban BOTH 3× Retina Meltdown AND Blurry Sub-Native Downscaling**: Keep `display/window/dpi/allow_hidpi.web=true` + `viewport.scaling_3d_scale = 1.0` AND inject a pre-boot JS `window.devicePixelRatio` cap (`<= 1.5` on mobile, `<= 1.75` on desktop). On 3× OLED phones (`1170×2532`), `1.5×` maps cleanly `2:1` to physical OLED pixels (razor-sharp pixel art, zero subpixel shimmer, 4.9× sharper than `allow_hidpi=false` × `0.68`, and 3× lighter than raw 3× DPR!).
  - **Mobile 1-Sample PBR Fast Path**: On mobile WebGL2, strip `normal_texture`/`roughness_texture`/`ao_texture` bindings while preserving `TEXTURE_FILTER_NEAREST` pixel albedo, disable shadows/glow/volumetric overdraw cylinders, cap `OmniLight3D <= 3` (`<= 1` on title screen), and skip updating hidden weather pools in `_process()`.
  - **Ban Single-Threaded WebAssembly Audio Stalls (`HD2D-WEB-AUDIO-PERF-01`)**: Never run per-frame interpreted GDScript `AudioStreamGenerator` synthesis on WebAssembly (burns 25–35ms/frame on the main thread!). On `OS.has_feature("web")`, lazily chunk-bake each mood ONCE using a sine LUT into a seamless `AudioStreamWAV` (`AudioStreamWAV.LOOP_FORWARD`) with wrapped tail decay (`0.00 ms/frame` steady-state GDScript CPU).
  - **Ban Ant-Sized Portrait UI**: Never let `canvas_items` + `expand` shrink a `1920×1080` layout to `0.20×` on a `390×844` portrait phone; dynamically scale `root.content_scale_factor` (`~2.4×` portrait, `~1.5×` mobile landscape) on `size_changed`, clamp modal widths to `min(vp_w - 28, max_w)`, widen camera FOV in portrait, and serve `.wasm`/`.pck` with `gzip` + `ETag` (`3×` faster mobile load).
- **Cross-Renderer Early-Discard WebGL2 Tilt-Shift Miniature Bokeh Lens (`HD2D-TILTSHIFT-WEB-01`, v7.5)**:
  - Godot 4 WebGL2 Compatibility ignores Forward+ `CameraAttributesPractical` hardware DoF. Always mount a SINGLE-PASS `CanvasLayer(layer = 0)` screen-space tilt-shift bokeh pass (`runtime/godot/shaders/tilt_shift_dof.gdshader` + `hd2d_tilt_shift_lens.gd`) strictly below all UI (`layer >= 1`) that immediately executes `discard;` across the entire center 50% focal band — guaranteeing **100% untouched razor-sharp center pixels**, **only 1 framebuffer copy per frame**, and smooth 1-ring (mobile) / 2-ring (desktop) hexagonal bokeh on the top skyline & bottom foreground!

---

## 5. `HD2D-MAT-01b` & `HD2D-TEX-AA-01` — Anti-Aliased Oblique 3D Environment Textures (v7.7)
- **Strict Split Between 2D/Sprite3D Characters vs Oblique 3D Environments**:
  - **`HD2D-MAT-01a` (Sprite3D / CanvasItem UI)**: Characters, portraits, and crisp 2D UI keep `TEXTURE_FILTER_NEAREST` so silhouette pixel edges remain razor-sharp.
  - **`HD2D-MAT-01b` (3D Ground, Walls, Roofs & Diorama Meshes)**: NEVER apply bare `BaseMaterial3D.TEXTURE_FILTER_NEAREST` without mipmaps on oblique 3D planes (at `-16°..-30°` telephoto pitch, 1 screen pixel spans `1.5–3.0` ground texels, causing violent stair-step jaggedness and shimmering!). Always use `BaseMaterial3D.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS_ANISOTROPIC` (or `TEXTURE_FILTER_NEAREST_WITH_MIPMAPS_ANISOTROPIC`) on `StandardMaterial3D` environment surfaces.
- **Mipmaps, 8× Anisotropy & Specular/Normal Aliasing Bounds (`HD2D-TEX-AA-01`)**:
  - **Import Mipmaps Required**: Every 3D environment texture `.png.import` under `assets/textures/` and `assets/models/` (excluding `sprites/`, `portraits/`, `ui/`) MUST set `mipmaps/generate=true`, normal maps `compress/normal_map=1`, and roughness maps `roughness/mode=2` with `roughness/src_normal` linked.
  - **Project Anisotropy & AA**: Set `textures/default_filters/anisotropic_filtering_level=3` (8×), `anti_aliasing/quality/screen_space_aa=1` (FXAA, with `screen_space_aa.web=0`), `anti_aliasing/quality/use_taa=true` (Desktop TAA, with `use_taa.web=false`), and `anti_aliasing/quality/msaa_3d.web=1` in `project.godot` (zero WebGL2 Compatibility startup warnings!).
  - **Zero Specular / Normal Sparkle**: Never clamp `normal_scale` upward (`maxf(>=1.0, normal_scale)` is banned); cap `normal_scale <= 0.45` (disable normal maps on WebGL2 ground), cap `metallic_specular <= 0.14`, keep `adjustment_contrast <= 1.00`, and `ssao_intensity <= 0.85`.
- **Figure-Ground Texture Discipline & Texel-Density Alignment**:
  - **Low-Contrast Ground Mortar**: Cobblestone/flagstone ground textures MUST keep mortar seams at `72–82%` of stone face brightness (`<= 25%` contrast — zero `#000` black lines or 1px white bevel highlights), matching `~64 px/m` character sprite texel density.
  - **Arena Floor Separation**: Combat arenas require dedicated calm organic ground (dusty packed earth / worn sandstone, zero high-contrast brick/maze grids) so sprites and shadows read cleanly; `hd2d_visual_parity_loop.py` enforces `GROUND_ALIASING_NOISE_GAP` whenever lower-mid playfield high-frequency noise exceeds `1.85×` reference.

---

## 6. `HD2D-ARCH-CRAFT-01`, `HD2D-WAYFIND-01` & `HD2D-LOCO-STRIDE-01` — Architectural Craft, Path Affordance & Side-Walk Foot Alternation (v7.8)
- **Multi-Tier Architectural Silhouette Craft (`HD2D-ARCH-CRAFT-01`)**:
  - Upgrade DCC building foundry (`foundry/blender_hd2d_asset_foundry.py`) so every town landmark features 3 distinct vertical tiers: stepped stone foundation plinth + column bases → timber-framed plaster walls with carved porch balustrades, recessed backlit lattice windows, multi-step brackets (`斗拱`), openwork valance (`挂落`), and framed signboards → swept curved-eave roof with exposed wooden rafter tails (`飞椽`), double-tiered ridge cap, and corner finials (`吻兽`), exported with linear mipmapped filtering and capped normal strength (`<= 0.45`).
- **Walkable vs Non-Walkable Visual Affordance (`HD2D-WAYFIND-01`)**:
  - Never paint walkable streets and non-walkable building setbacks/verges with identical uniform stone value. Separate primary walkable thoroughfares by `>= 25%` brighter warm swept stone ribbons bordered with dark runner curbs (`height ~0.045m`), leading-line stepping stones into open portals, bold double-rail riverside balustrades (`height >= 0.72m`) on blocked edges, and diegetic crossroads signposts. `hd2d_godot_gate.py` verifies `has_walkable_path_affordance`.
- **Side-Walk Leg-Alternation Verifier & Seamless 4-Phase Stride Repair (`HD2D-LOCO-STRIDE-01`)**:
  - AI-generated multi-direction walk sheets routinely freeze horizontal walk rows (`walk_e` / `walk_w`) in a single static stride pose (`boot_span_ratio = min_span / max_span > 0.78`).
  - `hd2d_spriteframes_foundry.py` automatically measures `measure_stride_span_ratio()` on every ingested side/diagonal walk row and repairs frozen cycles via `enhance_frozen_side_walk_stride()`: preserving the crisp unwarped upper body/face/weapon, smoothly gathering/flaring the lower robe/hip skirt without rectangular seam cuts, and articulating connected lower boots into a true 4-phase **Contact-A (wide) → Passing-A (narrow, lifted rear boot) → Contact-B (wide, front/back boot depth & shading swapped) → Passing-B (narrow, opposite lift)** cycle (`span_ratio <= 0.65`), paired with subtle contact dust puffs & forward kinetic lean in `HD2DAnimatedActor`.
  - `hd2d_godot_gate.py` audits all 8-dir `*_anim_sheet.png` side-walk rows and emits `HD2D_LOCO_FROZEN_SIDE_WALK` whenever `span_ratio > 0.78`.

---

## 7. Shipped Universal Runtime Kits, Shaders & Automation Tools (v7.9 — Verified via Blind Scratch Replica)
Every Track-D Godot 4 HD-2D project can copy directly from `design_v2/runtime/godot/` and run `design_v2/foundry/` with zero hand-rewriting:
- **Runtime Kits (`design_v2/runtime/godot/`)**:
  - `hd2d_scene_helpers.gd` — mipmapped anisotropic PBR builders, `calc_world_uv_repeat()`, `sample_bridge_surface_y()`, night & misty-dawn `build_hd2d_environment()`, morning sky dome, volumetric shafts, warm lantern lights.
  - `hd2d_animated_actor.gd` — 8-dir `AnimatedSprite3D`, nearest-neighbor sprites, contact shadow, behind-wall silhouette sync, stride dust & kinetic lean.
  - `hd2d_physics_boundary_kit.gd` — `CharacterBody3D` factory + 1:1 `add_diegetic_barrier()` + `add_walkable_floor_slab()` + `add_zone_exit_trigger()`.
  - `hd2d_tilt_shift_lens.gd` + `shaders/tilt_shift_dof.gdshader` — configurable `@export var shader_path` 12-tap Vogel-disk tilt-shift lens.
  - `hd2d_mobile_touch_overlay.gd` — generic touch virtual joystick + configurable quick-slot action cluster (auto-hidden on desktop unless `show_desktop_toggle_chip=true`).
- **WebGL2-Verified Shaders (`design_v2/runtime/godot/shaders/`)**: `tilt_shift_dof.gdshader`, `hd2d_water.gdshader`, `volumetric_light_beam.gdshader`, `vfx_slash_arc.gdshader`, `vfx_impact_ring.gdshader` (plus full 17-shader canonical library).
- **One-Command Build & Web Prep (`design_v2/foundry/godot_web_and_import_prep.py`)**: `--fix-imports`, `--ensure-web-preset`, and `--patch-web-html` (pre-boot DPR cap + touch CSS).
- **Anti-Aliased PBR Presets (`design_v2/foundry/hd2d_pbr_pixel_foundry.py --preset all`)**: generates v7.7 low-contrast `px_stone_flag`, organic dusty `px_sanctum_floor` (zero brick grid), and broad 32px zero-moire `px_roof_slate` sets out of the box!
