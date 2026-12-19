# LUDUS-HARNESS v8.11 — Architectural Roof Cutaway Shader, Zero-Editor Headless Builder & Clean-Room Track-D HD-2D Playbook (`HD2D-ROOF-CUTAWAY-01`)

> Distilled from Christopher Totten (*An Architectural Approach to Level Design* — Prospect–Refuge & seamless interior reveals), James Gurney (*Color and Light* — outdoor chiaroscuro & wet/snow surface optics), and real WebGL2 HD-2D engineering. Strictly zero game-specific identifiers (`AGENTS.md` Law 1).

---

## 1. Architectural Roof Cutaway Without Cartoon Scale-Pop (`HD2D-ROOF-CUTAWAY-01`)
1. **Why Scaling & Naïve Alpha-Blending Both Fail**:
   - Tweening a roof node's `scale` to `0.01` deforms the building like a deflating cartoon balloon (`HD2D_ROOF_SCALE_SHRINK_BANNED`).
   - Switching multi-part roofs (main tiled canopy + rafters + fascia + ridge + finials) to `StandardMaterial3D.TRANSPARENCY_ALPHA` causes chaotic back-to-front internal mesh sorting in WebGL2 (`gl_compatibility` does not support Forward+ `GeometryInstance3D.transparency`).
2. **Universal Opaque-Pass Radial IGN Cutaway Solution**:
   - Mount **`design_v2/runtime/godot/hd2d_roof_cutaway_controller.gd`** (`HD2DRoofCutawayController`) + **`design_v2/runtime/godot/shaders/hd2d_roof_cutaway.gdshader`**.
   - Keeps every roof mesh 100% stationary (`scale = Vector3.ONE`) in the **opaque depth pass** (`depth_draw_opaque` + `discard;`), dissolving smoothly via a **radial actor-centered + front-eave-to-ridge sweep** using fine screen-space **Interleaved Gradient Noise (`IGN`) stipple** and a delicate **warm timber cross-section wavefront rim** (`edge_rim_color`).
   - Uses a **hysteresis AABB** (`trigger_aabb` to open over `0.38s`, `trigger_aabb.grow(exit_margin)` to close over `0.42s`) so standing on a porch step never flickers.
   - Integrates **PBR normal/roughness + `weather_wet` + `weather_snow` + `lightning_flash`** directly inside the shader so exterior roofs match every weather state identically at `cutaway_amount = 0.0`.
   - **Cozy Interior Mandate**: Whenever a landmark building has an open doorway + cutaway roof, add a smooth sloped entry stair ramp (`<= 26° < 42° floor_max_angle`), flush interior floor slab (`add_walkable_floor_slab`), and lived-in interior props (table + vessels, rug, counter/shelves, warm interior `OmniLight3D`) so revealing the roof rewards exploration.

---

## 2. Universal Zero-Editor Headless Importer & WebGL2 PCK v4 Builder
Use **`design_v2/foundry/godot_headless_builder.py`** on any Track-D Godot 4.x project to import assets and export standalone WebGL2 builds in `< 3s` without launching Godot Editor:
```bash
python3 design_v2/foundry/godot_headless_builder.py \
  --godot-dir ./my_hd2d_game/godot_project \
  --export-web ./my_hd2d_game/dist/web \
  --title "My HD-2D JRPG"
```
- Compiles `.png` → `GST2` v1 `.ctex` (full mipmaps on 3D `assets/textures/` & `assets/models/`; single crisp mip on 2D `sprites/`/`portraits/`/`ui/`), generates compliant `.png.import` files (`mipmaps/generate=true`, `compress/normal_map=1`, `roughness/mode=2`).
- Compiles `.glb` → `.scn` via Godot Runtime `GLTFDocument` (auto-generating `-col` & `-colonly` `StaticBody3D` colliders) and `.ttf`/`.ttc`/`.otf` → `FontFile` `.res`.
- Generates `.godot/global_script_class_cache.cfg` and packs WebGL2 `dist/web/index.pck` + mobile-patched `index.html`.

---

## 3. Complete Clean-Room Track-D HD-2D Build Blueprint (One-Stop Checklist)
Every brand-new Track-D HD-2D JRPG built from scratch using `ludus-harness` MUST assemble these exact unified building blocks:

1. **Copy Universal Godot Runtime Kits (`design_v2/runtime/godot/`) & All 17 Shaders (`design_v2/runtime/godot/shaders/`)**:
   - `hd2d_animated_actor.gd` (8-dir crisp NEAREST sprite, 2-pass WebGL2 occluded rim `render_priority=1/2`, actor rain wetness/puddle splash/roof shelter drying steam/snow caps/cold breath vapor)
   - `hd2d_camera_rig.gd` (fixed telephoto pitch `-24°..-21.5°`, FOV `24°..27°`, portrait auto-framing, battle focus rack + `HD2DTiltShiftLens`)
   - `hd2d_weather_controller.gd` (orthogonal 4 Times of Day `dawn/day/dusk/night` × 5 Weather states `rain/wind/storm/snow/clear`, anti-smog crisp daytime grading, `PlanarReflectionViewport` Layer-1 mirror camera, puddles, roof shelter AABBs, snow footprints, diegetic lantern/window ON-OFF switching)
   - `hd2d_roof_cutaway_controller.gd` (stationary opaque-pass radial IGN roof dissolve + hysteresis AABB)
   - `hd2d_physics_boundary_kit.gd` (`CharacterBody3D` `move_and_slide()`, `add_diegetic_barrier`, `add_walkable_floor_slab`, `add_zone_exit_trigger` — ZERO coordinate-clamp air walls!)
   - `hd2d_combat_vfx.gd` & `hd2d_particle_vfx_kit.gd` (SDF particle shader, 4-layer directional hurt VFX, calligraphic slash arcs, shockwave rings, 3D shield crystal shatter)
   - `hd2d_mobile_touch_overlay.gd` (auto-activating virtual thumbstick + clean 2-button Interact & Menu/Save cluster, zero dev cheat buttons, auto-hide in dialogue/battle)
2. **Strict Visual Layer Isolation for WebGL2 Zero-Feedback Planar Reflections**:
   - **`layers = 1`**: Above-water buildings, bridges, trees, lanterns, horizon sky (`hd2d_horizon_sky.gdshader` with `fog_disabled`), and lit 2D character sprites (`ActorSprite3D`).
   - **`layers = 2`**: Planar reflection consumers (rain puddles `hd2d_rain_puddle.gdshader`, crystal-clear translucent river water `hd2d_water.gdshader`), occluded silhouette rim pass (`OccludedSilhouetteSprite3D`), night amber ground light pools, and weather precipitation/particles.
   - **`layers = 4`**: Flat ground terrain/road slabs (`WestBankTerrain`, `EastBankTerrain`, road ribbons, curbs) and underwater riverbed (`hd2d_riverbed_caustics.gdshader`, submerged cobbles, swaying aquatic weeds, animated swimming fish) so mirrored Layer-1 `PlanarReflectionCamera3D` (`cull_mask = 1`) sees an unobstructed sky/architecture/character reflection!
3. **Cohesive Single-Medium Asset Pipeline (`design_v2/foundry/`)**:
   - Generate PBR tileable textures (`hd2d_pbr_pixel_foundry.py --preset all`) with low-contrast cobblestone mortar (`<= 25%`) and zero-moire roof tiles.
   - Generate curved-eave `-col`/`-colonly` modular 3D `.glb` landmarks (`blender_hd2d_asset_foundry.py` + `blender_hd2d_cavern_foundry.py`).
   - Generate ALL characters (Hero, Companion, NPCs, Enemies, Boss) in ONE cohesive 2D pixel-art medium (NEVER Blender primitive dolls!) and slice/repair into `<= 4096px` WebGL2-safe 8-dir `SpriteFrames` via `hd2d_spriteframes_foundry.py` (with `enhance_frozen_side_walk_stride` + `enhance_frozen_front_back_walk_stride`).
   - Bundle a real `.ttf`/`.ttc` CJK font wired to `[gui] theme/custom_font` in `project.godot` (zero emoji glyphs in UI strings).
4. **Complete Playable Multi-Act Story, Combat, Audio & Commercial Polish**:
   - Title Screen (fresh-save `Continue` disabled) → Opening Prologue → Multi-Zone Exploration (`Town Overworld` → `Wilds/Trail` → `Sanctum/Boss`) with bidirectional `entry_spawn` parity & visible perimeter closure behind every `Area3D` trigger → Octopath Break & Boost 2-Phase Boss Battle (`1/2/3/4` + `Q` Boost + pointer/touch, `Label3D` floating damage, dual-rail turn bar, hidden `?` weaknesses, Shield Break stun + 3D crystal shatter) → Ending Epilogue → Post-Game Free-Roam → Save/Load (`user://`) + Pause/Settings (`[ESC]`, `[T]` Day/Night, `[V]` Weather, zero `[F1]/[F2]` dev cheat HUD!).
   - Pre-baked WebGL2 `AudioStreamWAV` adaptive BGM with combat/break ducking + surface footsteps (`stone`/`wood`/`grass`/`water`/`wet_stone`/`snow`).
5. **Mandatory Pre-Ship Verification Gates**:
   - `python3 design_v2/verifiers/hd2d_godot_gate.py --project-root <root> --strict --commercial` → **`0 issues, 0 warnings`**.
   - Headless real-player E2E playthrough (`Title → Prologue → Quests → Zone Return → Combat → Boss → Epilogue → Save/Load`).
   - Headless 8-direction `5.5 m/s` perimeter stress probe across every exploration scene (`min_y >= -0.10`, `ALL_PERIMETERS_SEALED=true`).
   - Live Playwright WebGL2 visual audit (`0 console/page/WebGL errors`) inspecting Day Clear, Roof Cutaway, Night Rain Puddle Reflections, Snow/Storm, Boss Battle, and `390×844` Mobile Portrait via `read_file`.
