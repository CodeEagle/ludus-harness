---
name: ludus-harness
description: End-to-end commercial game engineering, single-medium art direction, and automated verification harness for building polished 2D, 2.5D, pixel-art, fighting, tower-defense, shmup, Cinematic 2.5D Pixel-Noir (real-time 3D GLB + 360-degree 3D-to-pixel foundry), zero-CDN HTML5 + Three.js WebGL2 HD-2D, and Godot 4 + Blender HD-2D JRPG games. Use when the user asks to create, polish, refactor, visually audit, or consolidate a playable game, add game feel / hitstop / AAA 3D VFX / deterministic test hooks / audio / weather / day-night / roof-cutaway systems, or run deterministic verification, evidence scorecards, and live visual parity gates.
---

# LUDUS-HARNESS (`v8.43.1`) — Universal Game Engineering & Art Direction Skill

This skill packages the **LUDUS-HARNESS** 23-book game development methodology, 19 zero-CDN Web runtime kits, 12 Godot 4 `.gd` kits + 19 `.gdshader` shaders, 20+ Blender/360-degree 3D-to-pixel foundries, and 43 non-bypassable verification gates into an actionable agent workflow.

> **Constitution**: Always read and obey [`AGENTS.md`](../../AGENTS.md) before modifying harness code:
> 1. **Zero Game-Specific Hacks** — never hardcode game titles, demo identifiers, or magic genre branches into universal kits/gates.
> 2. **Mandatory 3-Way Alignment (`Books <-> Harness <-> Code`)** — every iteration must reconcile book principles, harness gates/kits, and live rendered output.

---

## 1. Choose an Honest Single-Medium Visual Track First

Never mix mismatched visual mediums (e.g., painted backdrops with crude geometric puppets or dark CSS overlay boxes). Lock ONE track and generate a **North-Star Style Frame** before coding:

| Track | Best For | Key Modules |
|---|---|---|
| **Track A (`layout_guided_painted`)** | Hand-painted 2D / TD / Adventure | [`design_v2/foundry/layout_guided_map_foundry.py`](../../design_v2/foundry/layout_guided_map_foundry.py) |
| **Track B (`pure_stylized_25d_procedural`)** | Sunlit faceted 2.5D dioramas (*Bad North / Thronefall*) | [`design_v2/runtime/ludus_diorama_lighting_kit.js`](../../design_v2/runtime/ludus_diorama_lighting_kit.js) |
| **Track C (`integer_grid_pixel`)** | Native integer-scaled retro pixel art (`320x180`, 0 mixels) | [`design_v2/verifiers/north_star_fidelity_gate.py`](../../design_v2/verifiers/north_star_fidelity_gate.py) |
| **Track D (`hd2d_3d_pixel_diorama`)** | Commercial *Octopath*-style Godot 4 + Blender 3D pixel diorama JRPGs | [`design_v2/runtime/godot/`](../../design_v2/runtime/godot/), [`design_v2/foundry/godot_headless_builder.py`](../../design_v2/foundry/godot_headless_builder.py) |
| **Track D-Web (`hd2d_html_threejs_diorama`)** | Zero-CDN HTML5 + Three.js WebGL2 HD-2D 3D pixel diorama JRPGs | [`design_v2/runtime/ludus_hd2d_three_kit.js`](../../design_v2/runtime/ludus_hd2d_three_kit.js), [`design_v2/verifiers/hd2d_web_gate.py`](../../design_v2/verifiers/hd2d_web_gate.py) |
| **Track E (`cinematic_25d_pixel_pbr`)** | *The Last Night / Replaced*-style Three.js Cinematic 2.5D Pixel-Noir (real-time 3D `.glb` cast or 360° 3D-baked `actor_atlas.v2`) | [`design_v2/runtime/ludus_cinematic_25d_three_kit.js`](../../design_v2/runtime/ludus_cinematic_25d_three_kit.js), [`design_v2/foundry/character_360_pipeline.py`](../../design_v2/foundry/character_360_pipeline.py), [`design_v2/verifiers/cinematic_25d_gate.py`](../../design_v2/verifiers/cinematic_25d_gate.py) |

Reference specs: [`design_v2/00_INDEX_AND_TRACK_ROUTING.md`](../../design_v2/00_INDEX_AND_TRACK_ROUTING.md), [`design_v2/11_LUDUS_HARNESS_V50_ART_DIRECTION_AND_TASTE_KERNEL.md`](../../design_v2/11_LUDUS_HARNESS_V50_ART_DIRECTION_AND_TASTE_KERNEL.md), [`design_v2/16_LUDUS_HARNESS_V62_HD2D_GODOT_BLENDER_AND_JRPG_LOOP.md`](../../design_v2/16_LUDUS_HARNESS_V62_HD2D_GODOT_BLENDER_AND_JRPG_LOOP.md), [`design_v2/21_LUDUS_HARNESS_V815_CINEMATIC_25D_RUNTIME_AND_CLEANROOM_LOOP.md`](../../design_v2/21_LUDUS_HARNESS_V815_CINEMATIC_25D_RUNTIME_AND_CLEANROOM_LOOP.md), [`design_v2/35_LUDUS_HARNESS_V840_WORLD_BUILDER_CLEARANCE_AND_LAYERED_ROUTING.md`](../../design_v2/35_LUDUS_HARNESS_V840_WORLD_BUILDER_CLEARANCE_AND_LAYERED_ROUTING.md), [`design_v2/36_LUDUS_HARNESS_V841_HTML_THREEJS_HD2D_RUNTIME_AND_GATE.md`](../../design_v2/36_LUDUS_HARNESS_V841_HTML_THREEJS_HD2D_RUNTIME_AND_GATE.md), [`design_v2/37_LUDUS_HARNESS_V842_DEPTH_DOF_SSAO_AND_CRAFT_ART_GATE.md`](../../design_v2/37_LUDUS_HARNESS_V842_DEPTH_DOF_SSAO_AND_CRAFT_ART_GATE.md), [`design_v2/38_LUDUS_HARNESS_V843_UNIFIED_BOOKS_HARNESS_GAMES_INTROSPECTION.md`](../../design_v2/38_LUDUS_HARNESS_V843_UNIFIED_BOOKS_HARNESS_GAMES_INTROSPECTION.md), [`design_v2/39_LUDUS_HARNESS_V843_THREEJS_SKILLS_ABSORPTION_AND_REMEDIATION.md`](../../design_v2/39_LUDUS_HARNESS_V843_THREEJS_SKILLS_ABSORPTION_AND_REMEDIATION.md), and [`design/combat_attack_choreography_playbook.md`](../../design/combat_attack_choreography_playbook.md).

---

## 2. Track A–C Web / Canvas2D Production Workflow

1. **Runtime Kits (`design_v2/runtime/`)**:
   - **Core Loop & Determinism**: `ludus_engine_core_kit.js` (fixed timestep, `dt <= 0.1s` clamp, object pools, spatial grid, command buffer).
   - **Game Feel & 9-Layer Post-Hit VFX**: `ludus_game_feel_kit.js` (decoupled `simDt` vs `vfxDt` hitstop — never freeze VFX!) + `ludus_vfx_kit.js` (hit cross, cut line, directional sparks, rings, dust, decals, impact frames).
   - **Audio & Adaptive BGM**: `ludus_audio_feel_kit.js` (3-layer procedural impact + ±9% pitch jitter + voice cap) + `ludus_adaptive_bgm_kit.js`.
   - **Living 2D Characters**: `ludus_living_character_kit.js` + `ludus_skeletal_2d_kit.js` + `design_v2/foundry/opensprite_autorig_foundry.py`.
   - **Fair AI, Economy & Onboarding**: `ludus_ai_steering_kit.js`, `ludus_economy_balance_kit.js` (Machinations graph + `simulateLanchesterAttrition` + runaway singularity telemetry), `ludus_onboarding_kit.js`, `ludus_one_hand_input.js`.
2. **Non-Bypassable Gates (`design_v2/verifiers/`)**:
   - `art_taste_and_bible_verifier.py` (thin facade backed by modular [`design_v2/verifiers/art_taste_rules/`](../../design_v2/verifiers/art_taste_rules/) — constants/color, Art Bible OKLCH contract, screenshot forensics, multi-frame animation forensics, and hardened `agy` VLM critic).
   - `art_direction_v5_gate.py`, `north_star_fidelity_gate.py`, `craft_and_alignment_gate.py`, `vfx_and_style_gate.py`, `ux_audio_a11y_gate.py` (including Aaron Marks `.wav` DSP mastering gate & Celia Hodent 8 predatory dark patterns gate), `composition_and_silhouette_gate.py` (including Bruce Block 26-D visual structure lock), `balance_and_level_gate.py` (cost curve, Nash RPS, Lanchester attrition, Kramarzewski 5-tier MBT formula stat pyramid, verb-object elegance, Morrowind singularity/Flow-Cup, cascading certainty DAG & Lemarchand temp-file hygiene), `ai_and_arch_gate.py`, `game_feel_live_probe.py`, `fighting_2d_feel_probe.py`, `deterministic_replay_fuzzer.py`, `ludus_v6_triangulation_audit.py` (dynamic empirical 23-Book Fidelity Scorecard + anti-vacuous-pass empty-dir guard).

---

## 3. Track D Godot 4 + Blender HD-2D JRPG Production Workflow (`v8.40.0`)

### A. Asset & Sprite Foundries (`design_v2/foundry/`)
- **3D Landmarks & Organic Terrace Trims**: `blender_hd2d_asset_foundry.py` — curved-eave architectural `.glb` models with matte roughness (`>= 0.90`), curved pixel-leaf tree canopies (zero clay spheres), native `-col` / `-colonly` physics colliders, and non-periodic multi-cluster organic terrace/wall-lip overhangs (`build_organic_terrace_edge_trim` / `--export-terrace-trim`, `HD2D-TERRACE-TRIM-WHEEL-01`; never end static mesh/node names with `_Wheel`/`-wheel`, `HD2D-GLB-WHEEL-TRAP-01`).
- **Routes-First Staged Layout & 5-Point Capsule Clearance (`HD2D-ROUTES-STAGE-01`, `HD2D-CLEARANCE-5RAY-01`)**: Author declarative `world.json` (`floors`, `spots`) + `routes.json` before hero architecture, freeze layout across Blockout -> Clay Greybox -> Textured `.glb` via `python3 -m ludus world-check` ([`design_v2/verifiers/hd2d_world_clearance_and_stage_gate.py`](../../design_v2/verifiers/hd2d_world_clearance_and_stage_gate.py)), and run the headless Blender downward ground + 5-ray capsule headroom probe ([`design_v2/foundry/blender_hd2d_clearance_probe.py`](../../design_v2/foundry/blender_hd2d_clearance_probe.py)) before exporting.
- **Pixel PBR Maps**: `hd2d_pbr_pixel_foundry.py` — height/normal/AO/roughness maps for matte stone/dirt/sanctum textures (`anisotropic_filtering_level >= 3`, mipmaps enabled; never bare `TEXTURE_FILTER_NEAREST` on 3D ground).
- **8-Direction SpriteFrames**: `hd2d_spriteframes_foundry.py` — builds WebGL2-safe (`<= 4096px`) atlases with 4-phase alternating side-walk strides (`HD2D-LOCO-STRIDE-01`), 1px transparent frame borders, `0` OOB/empty frames, and unified height ratio (`<= 1.85x` across all 8-dir party actors per `HD2D-TEXEL-UNIFY-01`).

### B. Universal Godot Runtime Kits & Shaders (`design_v2/runtime/godot/`)
Sync and verify all 12 `hd2d_*.gd` kits (including `hd2d_jrpg_campaign_kit.gd` and `hd2d_weapon_visual_kit.gd`) and 19 `shaders/*.gdshader` files (including `vfx_magic_circle.gdshader` and `vfx_energy_beam.gdshader`) into `godot_project/scripts/` and `godot_project/shaders/` using the unified CLI (preferred over manual copying; `hd2d_godot_gate.py` enforces Godot runtime kit drift detection against canonical templates):
```bash
python3 -m ludus sync-godot-kits --godot-dir <project>/godot_project
```
- **Strict Visual Layer Isolation**: `layers = 1` (architecture/horizon/actors), `layers = 2` (water/puddles/occlusion rim/weather/beams), `layers = 4` (ground/roads/riverbed caustics/cobbles/weeds/fish) so planar `SubViewport` reflection cameras (`cull_mask = 1`) reflect sky & architecture cleanly without ground self-reflection.
- **Anti-Smog Day/Night & Coupled Weather**: `hd2d_weather_controller.gd` + `hd2d_horizon_sky.gdshader` (`fog_disabled`), `hd2d_rain_puddle.gdshader` (planar mirror reflections + raindrop ripples), `hd2d_actor_weather.gdshader` (wet darken/sheen + snow frost + roof-shelter drying), `hd2d_water.gdshader` + `hd2d_riverbed_caustics.gdshader` (crystal-clear translucent water + `register_water_material()`).
- **Stationary Architectural Roof + Front-Wall Cutaway (`HD2D-ROOM-FRONT-CUTAWAY-01`)**: `hd2d_roof_cutaway_controller.gd` + `hd2d_roof_cutaway.gdshader` — use `register_building_cutaway(...)` to dissolve BOTH roofs AND camera-facing front walls/windows/lintels/plaques above the floor plinth via opaque-pass radial IGN stipple while preserving rear/side walls and doorway `StaticBody3D` colliders; **NEVER** scale-shrink roof nodes (`HD2D-ROOF-CUTAWAY-01`).
- **Zero Invisible Walls, Over/Under-Bridge Routing & Clear-Interior Occlusion (`HD2D-ENV-BOUNDARY-01`, `HD2D-LAYERED-BRIDGE-TRAIL-01`, `HD2D-OCCLUSION-CLEAR-RIM-01`)**: `hd2d_physics_boundary_kit.gd` — `CharacterBody3D.move_and_slide()` + visible diegetic `StaticBody3D` barriers & backing walls behind every `Area3D` zone exit, continuous multi-elevation floor resolution (`sample_layered_floor_height`), true 3D arc-length follower trail sampling (`sample_polyline_3d_trail`), and 1-call over/under-walkable arch bridges (`add_over_under_arch_bridge`). Pair with `hd2d_occluded_silhouette.gdshader` (clear interior `fill_color.a = 0.0` + `discard` + `strength` uniform so occluded characters show a hollow warm-golden contour without smudging roof tiles) and pass post-`move_and_slide()` real speed into `HD2DAnimatedActor.update_locomotion(..., actual_speed_mps)` to prevent phantom footsteps when pushing into walls.
- **Framing, Party-Span DoF, Narrative Cut-Ins, Combat & Mobile Thermal Governance (`HD2D-MOBILE-THERMAL-GOV-01`, `HD2D-PARTY-DOF-AB-01`)**:
  - Overworld telephoto framing `configure_mode("overworld", -21.5, 26.5, >= 19.5)` (`HD2D-OVERWORLD-CAM-FRAMING-01`), crisp non-intrusive tilt-shift bands (`top_blur_end <= 0.16`, `bottom_blur_start >= 0.86`, `HD2D-TILTSHIFT-CRISP-01` + `set_dialogue_focus` mode), party-span DoF focusing (`update_party_depth_focus`) + deterministic A/B capture lock (`snap_for_ab_capture`), oblique actor height compensation (`oblique_height_compensation = 1.12`, humanoid `pixel_size >= 0.0138`, `HD2D-ACTOR-HEIGHT-01`), and frustum-safe actor containment (`set_follow_actor` / `_clamp_focus_to_keep_actor_on_screen`) so heroes never walk off-screen on narrow/portrait phones.
  - HD illustrated bust-up dialogue theatre (`>= 420px` tall `assets/portraits/bust_*.png` with mipmap-generated linear filtering `TEXTURE_FILTER_LINEAR_WITH_MIPMAPS` — never `TEXTURE_FILTER_NEAREST` on HD busts, `HD2D-DIALOGUE-BUST-HD-01` — rising above the dialogue box with active speaker spotlight/hop, inactive dim, multi-speaker script & skip button).
  - Crisp HiDPI & mobile thermal governor: cap `Engine.max_fps = 45` & `scaling_3d_scale = 0.82` on mobile, pre-boot DPR cap `<= 1.75x` mobile / `<= 2.0x` exact integer Retina desktop (`godot_web_and_import_prep.py`), auto-generate mipmaps for `portraits/` `>= 192px` while keeping 2D pixel `sprites/` crisp (`godot_headless_builder.py`), disable `PlanarReflectionViewport` (`UPDATE_DISABLED`) on mobile & dry scenes (30Hz `UPDATE_ONCE` on desktop), cull daytime `OmniLight3D` (`lt.visible = e > 0.04`) and cap night mobile focal lights to `<= 3`, skip dry `next_pass` ground overdraw, and enable 4-tap `mobile_fast_mode` in `tilt_shift_dof.gdshader`.
  - Keep logical portrait UI width `>= 375px` (`content_scale_factor = 1.0` when `min_dim <= 640`) with responsive `GridContainer` + `ScrollContainer` + `AUTOWRAP_WORD_SMART` across Title, World Map Codex, Party, Dialogue, and Battle HUD (`0px` horizontal overflow).
  - Battle arena supports **5-Phase Combat Attack Choreography (`HD2D-COMBAT-CHOREO-01` & `HD2D-WEAPON-PROJ-VFX-01`)** (windup crouch + glint, forward dash + AtlasTexture-safe `Sprite3D` afterimages via `play_combat_dash_to` / `spawn_dash_afterimage`, 3D weapon swings + `vfx_energy_beam.gdshader` ribbons via `HD2DWeaponVisualKit`, traveling elemental projectiles via `spawn_traveling_projectile_vfx`, zero-drift `play_hurt_shudder`, `clear_combat_transients`, staggered combo damage popups & backhop return), **Seamless In-World Staging & Signal Hygiene (`HD2D-SEAMLESS-BATTLE-01`, `HD2D-SEAMLESS-SIGNAL-GUARD-01`, `HD2D-FOLLOWER-FACING-01`)** (`suspend_for_seamless_battle` / `resume_from_seamless_battle` / `configure_seamless_host` keeping exploration world alive with zero black-screen teardown, deferring `_pending_party_refresh` while `_battle_suspended == true`, and aligning exploration followers strictly behind the hero via `get_facing_dir8` + `dir8_to_vec3`), **Zero-Hitch Resource/Actor/Audio Pre-Warming (`HD2D-TRANSITION-CACHE-01`)** (`HD2DSceneHelpers.load_cached_resource` / `prewarm_resources`, lazy actor weather particles, incremental BGM prewarm), **Commercial Tactical Battle HUD & 8-Stat/JP Depth (`HD2D-BATTLE-HUD-RICH-01`, `HD2D-RPG-STAT-CMD-DEPTH-01`)** (portrait turn-order ribbon, styled HP/SP/BP/Limit gauges, elemental weakness pills, compact tactical command deck with Defend/Assess/Synergy/Limit Break, 8-stat combat math `edef`/`crit`/`eva` + weapon `+1..+5` forging + stat nuts + JP skill learning), **HD Cast Parity (`HD2D-CAST-PARITY-01`)** (100% `>= 180px` HD portraits & bust-aligned sprites), calm `px_sanctum_floor.png` (`HD2D-BATTLE-FLOOR-01`), 4-layer hurt VFX + rotating procedural magic circles (`vfx_magic_circle.gdshader`, `HD2D-VFX-MAGIC-CIRCLE-01`), MAX-Boost / Ultimate illustrated cut-in banners & shield-shatter / dual-bond assist VFX (`spawn_ultimate_cutin_vfx`, `spawn_shield_shatter_vfx`, `spawn_dual_bond_assist_vfx`, `HD2D-COMBAT-ULTIMATE-CUTIN-01`), and true `SpriteFrames` Phase-2 Boss morphing.
  - Pre-baked looping `AudioStreamWAV` BGM & SFX treasury (`assets/audio/*.wav`) with in-world jukebox API (`get_jukebox_tracks` / `play_jukebox_track`, `HD2D-AUDIO-TREASURY-01`) — never per-frame `AudioStreamGenerator` on WebAssembly — pixel-art equipment/item icons (`assets/icons/*.png`) & Boss Phase-2 visual morph (`morph_frames` + `phase2_portrait`, `HD2D-ICONS-BOSS-P2-01`), bundled CJK font (`theme/custom_font`), `HD2DMobileTouchOverlay` (2 clean buttons, zero dev cheats), and responsive `size_changed` HUD.
- **Multi-Chapter Consolidation & Connected Continent Atlas (`HD2D-MULTI-SCENE-DEDUP-01`, `HD2D-WORLD-MAP-ATLAS-01`, `HD2D-MINIMAP-RADAR-01`)**:
  - Use ONE parameterized scene script per zone archetype driven by a declarative `ChapterRegistry` + namespaced `chapters_state[chapter_id]` save state — never clone `overworld_1.gd` / `overworld_2.gd`.
  - Pair multi-chapter campaigns with a connected 3D continent (`GrandWorldContinentScene`), declarative `WorldAtlasRegistry` (`WORLD_NODES` / `WORLD_ROUTES` / `discover_world_node` / `activate_world_shrine`), interactive painted World Map overlay (`world_map_overlay.gd`), and live exploration corner Mini-Map & Compass Radar (`HD2DMiniMapRadar` + `get_minimap_markers` + `get_world_bounds`).
  - Ship per-chapter illustrated story CG panels + codex lore gallery (`assets/**/cg_*.png` + `get_chapter_cg_path` + `CHAPTER_CG_CAPTIONS`, `HD2D-STORY-CG-LORE-GALLERY-01`), per-macro-region BGM moods & endgame sovereign overlord floors (`HD2D-REGIONAL-BGM-OVERLORDS-01`), and a bespoke 3D weapon `.glb` arsenal (`assets/models/wpn_*.glb`) with a hero/equipment lookup manifest (`resolve_weapon_path`, `HD2D-WEAPON-ARSENAL-MANIFEST-01`), plus chapter epilogue CG panels (`cg_epilogue_*.png` + `get_chapter_epilogue_cg_path`) and regional inn banquet meal buffs (`BANQUET_DISHES` / `order_banquet_dish` + `active_banquet_buff`, `HD2D-EPILOGUE-CG-BANQUET-01`), chronicle achievement seals + named bond dual-strike combo techs (`ACHIEVEMENT_SEALS` / `get_unlocked_achievement_seals` + `icon_trophy_*.png` + `BOND_DUAL_TECHS` / `get_dual_tech_for_pair`, `HD2D-ACHIEVEMENT-SEALS-DUAL-TECHS-01`), companion bond memory CGs + waterside fishing & herb-alchemy crafting loop (`cg_bond_*.png` + `BOND_CG_CATALOG` + `catch_spirit_fish` + `brew_alchemy_elixir` + `icon_fish_*`/`icon_herb_*`, `HD2D-BOND-CGS-CRAFTING-01`), boss Phase-2 awakening splash cut-ins + chronicle rematch mirror trials (`cg_boss_p2_*.png` + `BOSS_PHASE2_SPLASH_CATALOG` + `BOSS_REMATCH_TRIALS` + `boss_rematch_records`, `HD2D-BOSS-AWAKENING-REMATCH-01`), antique curio appraisal + tea-ceremony spirit resonance (`APPRAISABLE_CURIO_CATALOG` / `appraise_curio` + `TEA_CEREMONY_CATALOG` / `steep_tea_ceremony` + `active_tea_resonance`, `HD2D-CURIO-APPRAISAL-TEA-CEREMONY-01`), celestial star-chart divination + secret grotto expedition realms (`STAR_CHART_DIVINATIONS` / `divine_star_chart` + `active_star_omen` + `SECRET_GROTTO_EXPEDITIONS` / `dispatch_grotto_expedition` + `cg_grotto_*.png`, `HD2D-STARCHART-EXPEDITION-01`), woodblock book-printing folios + lantern riddle poetry society (`WOODBLOCK_FOLIO_CATALOG` / `print_woodblock_folio` + `active_literary_inspiration` + `LANTERN_RIDDLE_CATALOG` / `solve_lantern_riddle` + `cg_woodblock_*.png`, `HD2D-WOODBLOCK-RIDDLE-01`), spirit homestead gardening, silk weaving & companion keepsake gifts (`SPIRIT_HOMESTEAD_CROPS` / `harvest_spirit_garden` + `active_homestead_blessing` + `COMPANION_KEEPSAKE_CATALOG` / `gift_companion_keepsake` + `cg_homestead_*.png`, `HD2D-HOMESTEAD-KEEPSAKE-01`), caravan trade routes, sacred mounts & tactical battle formations (`CARAVAN_TRADE_ROUTES` / `dispatch_caravan_trade` + `SACRED_MOUNT_CATALOG` / `equip_sacred_mount` + `TACTICAL_FORMATION_CATALOG` / `set_tactical_formation` + `cg_caravan_*.png`, `HD2D-CARAVAN-MOUNT-FORMATION-01`), and shadow-puppet theatre plays & classical opera role masteries (`SHADOW_PUPPET_REPERTOIRE` / `stage_shadow_play` + `OPERA_ROLE_MASTERIES` / `master_opera_role` + `active_opera_stance` + `cg_puppet_*.png`, `HD2D-SHADOW-PUPPET-OPERA-01`).
- **Long-Form JRPG Campaign, Bond Ranks & Moral Choices (`HD2D-LONGFORM-PROGRESSION-01`, `HD2D-LONGFORM-EXPLORATION-01`, `HD2D-CHAR-BONDS-CHOICES-01`)**:
  - Wire `hd2d_jrpg_campaign_kit.gd` (`HD2DJRPGCampaignKit`) for Lv.1–75 quadratic EXP curves, 8-stat RPG math (`max_hp`, `max_sp`, `atk`, `matk`, `def`, `edef`, `spd`, `crit`, `eva`), weapon `+1..+5` forging & permanent stat nuts (`weapon_plus`, `nut_bonuses`), JP battle awards & JP skill learning (`compute_battle_jp_gain`, `get_unlocked_skills(..., learned_skill_ids)`), companion bond rank scaling (`compute_bond_rank`, `compute_bond_stat_bonus` Ranks 1–5 + dual-strike assist chance), 3-slot equipment (`weapon`, `armor`, `accessory`) + shop economy, active+bench (75%) EXP sharing, HH:MM:SS playtime formatting, and deterministic campaign-hour estimation; pair with branching chapter moral choices (`record_story_choice` / `moral_alignment`) and character bond/banter episodes.
  - Enable `--long-form` on `hd2d_godot_gate.py` for full commercial campaigns (`>= 10` chapters, roaming packs + persistent treasure chests, side quests + bestiary + endgame tower/gauntlet, multi-slot playtime saves, local `battle_speed_mult` + `battle_auto_mode` without mutating global `Engine.time_scale`, and `>= 12.0h` estimated campaign length).
- **Godot 4 GDScript Safety (`HD2D-GDSCRIPT-TYPED-ARR-01`)**:
  - Never write `var x: Array[T] = [...] if cond else [...]` (runtime crash in Godot 4); use an `if/else` block.

### C. Zero-Editor WebGL2 Build & Strict Verification Loop
```bash
# 1. Zero-editor headless asset import (WebP GST2 textures + Ogg Vorbis audio + orphan pruning) + modular per-chapter `.pck` WebGL2 export (`Core <= 90 MiB`, `HD2D-WEB-PCK-BUDGET-01`, `HD2D-CHAPTER-PACK-STREAM-01`)
python3 design_v2/foundry/godot_headless_builder.py \
  --godot-dir <project>/godot_project \
  --export-web <project>/dist/web \
  --title "<Game Title>"

# 2. Strict Commercial Gate (must pass with hd2d_godot_ok: true, 0 issues, 0 warnings; add --long-form for 12h+ campaigns)
python3 design_v2/verifiers/hd2d_godot_gate.py \
  --project-root <project> --strict --commercial [--long-form]

# 3. Headless Godot E2E + 8-Direction Perimeter Seal Probe
godot --headless --path <project>/godot_project --script res://../scripts/test_e2e.gd
```

---

## 4. Track D-Web Zero-CDN HTML5 + Three.js WebGL2 HD-2D Production Workflow (`v8.41.0`)

When building browser-native HTML5 + Three.js WebGL2 HD-2D dioramas without Godot WASM exports, follow [`design_v2/36_LUDUS_HARNESS_V841_HTML_THREEJS_HD2D_RUNTIME_AND_GATE.md`](../../design_v2/36_LUDUS_HARNESS_V841_HTML_THREEJS_HD2D_RUNTIME_AND_GATE.md):

```bash
# 1. Sync canonical zero-CDN Web kits into <project>/vendor/ludus/ + .ludus_web_kits_manifest.json
python3 -m ludus sync-web-kits --web-dir <project>

# 2. Run 14-family HTML/Three.js HD-2D static & asset gate (must pass with hd2d_web_ok: true, 0 issues)
python3 -m ludus hd2d-web-gate --project-root <project> --strict --commercial
```

- **Zero External CDNs & Vendored Manifest (`HD2D-WEB-ZERO-CDN-01`, `HD2D-WEB-KIT-SYNC-01`)**: Bundle local Three.js and [`design_v2/runtime/ludus_hd2d_three_kit.js`](../../design_v2/runtime/ludus_hd2d_three_kit.js) under `vendor/`; never reference remote `http(s)://` CDNs.
- **Deterministic Layered Physics, 3D Trails & Footstep Guard**: Use `sampleLayeredFloorHeight`, `moveAndSlide3D` (capsule tangential sliding over `world.json` floors/barriers — zero coordinate-clamp air walls), `samplePolyline3DTrail` (3D arc-length followers preserving bridge/ramp `Y`), `vectorToDir8`, and `createFootstepTracker` (suppressing footsteps when `realSpeed < 0.18`).
- **LookDev, Stationary IGN Cutaway & Mobile Thermal Governance**: Wire `createHD2DCameraRig` (pitch `[-35, -15]`, FOV `[18, 34]`, portrait frustum actor guard), `createHD2DPostPipeline` (Troy Sobotka AgX `shoulderCap <= 0.94` + crisp Tilt-Shift `topBlurEnd <= 0.16`, `bottomBlurStart >= 0.86`), `createSpriteActor` (`NearestFilter`, `alphaTest: 0.35`, `obliqueHeightCompensation: 1.12`, `GreaterDepth` + `discard` hollow golden silhouette, `spawnAfterimage`), `createRoofCutawayController` (stationary IGN roof + front-wall dissolve; **never** mutate roof `.scale`), `createRainPuddleMesh` + `createTranslucentWaterMesh`, `createCombatVFXHelpers`, and `createMobileThermalGovernor` (mobile DPR `<= 1.75`, desktop `<= 2.0`, mobile `45 FPS` cap & reflection RT disable).

---

## 5. Track E Cinematic 2.5D Pixel-Noir, 360° 3D-to-Pixel Foundry & Three.js AAA VFX (`v8.43.1`)

For Three.js Cinematic 2.5D Pixel-Noir (`cinematic_25d_pixel_pbr`) and any Three.js WebGL2 action/diorama build:
- **Cinematic 2.5D Runtime & Combat Fairness**: Wire [`design_v2/runtime/ludus_cinematic_25d_three_kit.js`](../../design_v2/runtime/ludus_cinematic_25d_three_kit.js) (real-time `ludus.actor_glb.v1` 3D pixel-cel actors, skinned 3D dodge/attack ghost trails, planar wet-puddle reflections, coupled weather/shelter wetness, always-landscape mobile D-pad), [`design_v2/runtime/ludus_action_timeline_kit.js`](../../design_v2/runtime/ludus_action_timeline_kit.js) (phase-driven Startup/Active/Recovery combat clips), and [`design_v2/runtime/ludus_combat_fairness_kit.js`](../../design_v2/runtime/ludus_combat_fairness_kit.js) (attacker tokens, reaction latency floor, telegraph windows).
- **360° Continuous 3D-to-Pixel & GLB Character Foundry**: Build continuous humanoid meshes (`trunk_zone_islands <= 18`), contact-IK locomotion, and OKLab cluster-quantized sprites/GLBs via [`design_v2/foundry/character_360_pipeline.py`](../../design_v2/foundry/character_360_pipeline.py), [`design_v2/foundry/gltf_character_foundry.py`](../../design_v2/foundry/gltf_character_foundry.py), and [`design_v2/foundry/scene_prop_360_pipeline.py`](../../design_v2/foundry/scene_prop_360_pipeline.py). Verify `.glb` craft and 3-bone limb chains (`>= 3` bones per arm/leg, zero destructive scale tracks).
- **Three.js AAA VFX, Deterministic Test Hooks & Diagnostics (`THREE-VFX-DIAG-V843-01`)**: Wire [`design_v2/runtime/ludus_three_vfx_and_test_hooks_kit.js`](../../design_v2/runtime/ludus_three_vfx_and_test_hooks_kit.js) for:
  - 5-beat VFX timing grammar (`50–110ms` stillness hold dip before `1–3f` climax punch, zero-alloc scrubbable `evaluateAt(t)` without `Math.random()`, `setReducedMotion`), 11 3D topology archetypes (no flat spinning-circle spam), 2-pass `opaqueGroup` vs `vfxRootGroup` `DepthTexture` soft intersections, NaN-safe GLSL (`pow(max(0.0001, x), p)`), and Peak Combat Budget (`drawCalls <= 45` desktop / `<= 20` mobile, 4 shared procedural textures `<= 384px` / `<= 256px`, pooled `PointLight`s `<= 3` / `<= 1`, fullscreen overdraw `<= 3` / `<= 2`).
  - `window.__THREE_GAME_TEST_HOOKS__` (`setSeed`, `setState`, `setPausedForScreenshot`, `stepFixedFrames`) and `window.__THREE_GAME_DIAGNOSTICS__` (`frame`, `drawCalls`, `triangles`, `frameTimeMs`), plus all 7 UI states (`gameplay`, `pause`, `settings`, `fail/retry`, `win/milestone`, `loading`, `touch controls`).
```bash
python3 -m ludus cinematic-25d-gate --project-root <project> --strict
python3 -m ludus three-vfx-gate --project-root <project> --strict --require-hooks-and-ui
python3 -m ludus evidence-gate --manifest <project>/artifacts/evidence.json --target-tier Premium
```

---

## 6. Mandatory Live Visual Inspection, Fresh Run-ID Evidence & Closure Checklist

Never declare victory from static checks alone:
1. Serve the WebGL2 build over HTTP/1.1 (`0.0.0.0`), launch headless Chromium/Playwright with WebGL enabled, verify **0 console errors, 0 page errors, 0 WebGL errors**.
2. Capture screenshots with a fresh `run_id` and pre-declared `(viewport, state)` slots in `artifacts/evidence.json` covering Title Screen, Active Gameplay (real input), Pause/Settings/Win/Fail, Day/Clear, Night/Rain (puddles & reflections), and Mobile (`390x844`), verify via `python3 -m ludus evidence-gate` (10-category `0–3` AAA Visual Scorecard + pixel falsification), and **visually inspect every screenshot** before delivering.
3. Run the full harness regression suite whenever updating `ludus-harness`:
   - `python3 -m ludus doctor`
   - `python3 -m unittest discover -s design_v2/verifiers -p "test_*.py"`
   - `python3 -m unittest discover -s design/verifiers -p "test_*.py"`
   - `python3 -m py_compile` on modified Python scripts and `node --check` on modified JS kits.
