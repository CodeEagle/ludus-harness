# LUDUS-HARNESS (`v8.16`)

**An AI-Agent Game Development Harness & Installable Agent Skill ([`skills/ludus-harness/SKILL.md`](skills/ludus-harness/SKILL.md)) distilled from 23 foundational game design, art, animation, balance, AI, and engine-architecture books — delivering Single-Medium Art Direction (Tracks A–D incl. Godot 4 + Blender HD-2D Multi-Chapter Anthology Diorama with Dynamic Day/Night Cycle, Real-Time Planar Reflections, Clear Translucent Water, Stationary Roof & Front-Wall Dollhouse Cutaway, Mobile Thermal Governance, Cross-Source Texel Unification & Zero-Editor WebGL2 Builder), Unified `python3 -m ludus` CLI, Modular `hd2d_rules/` Verifiers, 7-Genre Dispatcher, 23-Book Deep Fidelity Scorecard (Lanchester Attrition, Verb-Object Elegance, Morrowind Singularity & Flow-Cup, Cascading Certainty DAG & Concentric Hygiene), Gurney Color & Light, Framed Ink Composition, Living 2D Character Deformation, 9-Layer Post-Hit Feel, Machinations Economies, Fair Steering AI, and Non-Bypassable Verification.**

> 面向 AI 代理游戏研发的通用底层工程与美学品味脚手架：以「定调先行 + 单一媒介纯度 + 实机物理手感探针 + 确定性回放 + 反缝合视觉保真门禁」取代盲目生成与假阳性自嗨。

---

## Visual Taste Leap (`v4.6` Franken-Collage → `v5.2` Single-Medium Art Direction)

![v4.6 vs v5.0 Taste Comparison](showcase/v46_vs_v50_taste_comparison.jpg)

### 4 Playable Games Split-Diff Proof (Left 50%: North-Star Concept Art | Right 50%: Live Browser Build)

![Four-Track Visual Split Proof](showcase/v52_four_track_split_proof.jpg)

### Fighting 2D Master vs. Clean-Room Zero-to-One Replica Proof (`v5.5`)
> Top: Master Lab (*Neo-Kyoto Duel*, North-Star vs Live `v0.4`) | Bottom: Clean-Room Blind Replica (*Shinjuku Rain Duel*, built from zero using ONLY the Harness)

![Fighting Master vs Clean-Room Replica](showcase/v55_fighting_master_vs_replica.jpg)

### Track D HD-2D JRPG Live Godot 4.8 + Blender 5.1 Proof (`v6.3`–`v6.7`)
> **Warm Eastern Dusk (*Emberbell Chronicles*)**: Left: *Mistbell Town* | Center: *Firefly Trail* | Right: *Shattered Bell Sanctum* (`7/7` Strict Triangulation PASS)

![Track D HD-2D Godot 4.8 + Blender 5.1 3-Zone Proof](showcase/v63_hd2d_emberbell_3zone_proof.jpg)

> **Octopath-Grade Visual Leap (`v7.0` Pixel PBR Normal/Wetness Maps + Curved-Eave Architecture + Volumetric Fog/Beams + Sparkling Water + Octopath Battle UI)**: Left: *Rainy Taiyuan PBR Cobblestone & Curved-Eave Diorama* | Center: *Desolate Temple Road (Sparkling Reflective Water + Moonbeam + Behind-Wall Golden Outline)* | Right: *Octopath Ruined Courtyard Boss Battle (Mini-Portrait Turn Bar + Floating Shield/Weakness Crest + Phase-2 Yaksha BREAK!)*

![Track D HD-2D v7.0 Octopath PBR & Volumetric Proof](showcase/v70_hd2d_octopath_leap_proof.jpg)

> **Reference-Driven Visual Parity Closed Loop (`v7.3`, `HD2D-PARITY-LOOP-01` + `HD2D-ENV-BOUNDARY-01` Zero Invisible Walls + `HD2D-MOBILE-TOUCH-01`)**: Automated Loop 0 → Loop 3 convergence (`Overworld 23.1 → 90.0/100 PASS`, `Boss Battle 26.1 → 88.0/100 PASS`) — Left: Target Reference | Right: Live Godot 4.8 Metal 4.0 Render with 4-tier morning-sky diorama, real `CharacterBody3D` `-colonly` bridge physics, and frameless diamond Octopath Battle UI.

![Track D HD-2D v7.3 Octopath Reference Parity Loop Proof](showcase/v73_octopath_parity_loop_proof.jpg)

---

## Core Architecture (`design_v2/`)

### 1. Single-Medium Art Direction Kernel (`v5.0`–`v5.2`)
- **North-Star Style Frame First** ([`style_archetypes/style_archetype_loader.py`](design_v2/style_archetypes/style_archetype_loader.py)): Curated commercial style recipes (`kingdom_diorama_painted`, `bad_north_sunlit_diorama`, `graphic_cel_editorial`, `modern_integer_pixel`) locking 60-30-10 palette restraint, `>=35%` quiet negative space, camera pitch (`>=50°` top-down zero-sky), unified sun shadow angle, and frameless minimal HUD (`<=5%` viewport footprint).
- **4 Honest Single-Medium Tracks** ([`11_LUDUS_HARNESS_V50_ART_DIRECTION_AND_TASTE_KERNEL.md`](design_v2/11_LUDUS_HARNESS_V50_ART_DIRECTION_AND_TASTE_KERNEL.md), [`16_LUDUS_HARNESS_V62_HD2D_GODOT_BLENDER_AND_JRPG_LOOP.md`](design_v2/16_LUDUS_HARNESS_V62_HD2D_GODOT_BLENDER_AND_JRPG_LOOP.md)):
  - **Track A (`layout_guided_painted`)**: [`foundry/layout_guided_map_foundry.py`](design_v2/foundry/layout_guided_map_foundry.py) turns `SPACE_TIME_LOCK.json` waypoints/pads into a 1:1 structural blueprint so the entire playable map (roads, bridges, clearings, gates) is painted seamlessly as ONE artwork (`0px` Canvas2D road/pad drawing), and sprite sheets are generated using BOTH the North-Star and unified map as direct visual references.
  - **Track B (`pure_stylized_25d_procedural`)**: *Bad North / Thronefall / Monument Valley* lineless 2.5D faceted sunlit dioramas with per-object directional cast shadows and crevice AO.
  - **Track C (`integer_grid_pixel`)**: Strict native integer-scaled pixel art (`320×180` 4× nearest-neighbor, `0` mixels, curated indexed palette).
  - **Track D (`hd2d_3d_pixel_diorama`)**: *Octopath Traveler* true-3D matte pixel-textured modular diorama (`roughness >= 0.90`, `default_texture_filter=0`, curved bowl-leaf pixel card canopies via [`foundry/blender_hd2d_asset_foundry.py`](design_v2/foundry/blender_hd2d_asset_foundry.py)) + Godot 4 `Forward+` telephoto Tilt-Shift Bokeh DoF + crisp 2D pixel `Sprite3D` characters.

### 2. Automated Verification Gates (`design_v2/verifiers/`)
| Gate ID | Module | What It Enforces |
|---|---|---|
| **`LOOP-V816-01`** | [`ludus_v6_triangulation_audit.py`](design_v2/verifiers/ludus_v6_triangulation_audit.py) | Single-command 23-Book Closed-Loop Triangulation Auditor & 23-Book Fidelity Scorecard (`books_total: 23`, `coverage_ratio: 1.0`) across all 6/7 pillars (Color/Light, Composition/Silhouettes/Skeletal Rigs, Feel/VFX/Audio, UX/BGM/A11y, Engine/Fair-AI, Balance/Lanchester/Verb-Elegance/Flow-Cup/Cascading-DAG/Level Arch, and Track-D HD-2D/Steam Readiness) emitting `V6_TRIANGULATION_REPORT.md` |
| **`HD2D-PARITY-LOOP-01`** | [`hd2d_visual_parity_loop.py`](design_v2/verifiers/hd2d_visual_parity_loop.py) | Reference-driven visual parity closed loop comparing live renders against target art-direction frames across 3-band luminance architecture, focal-vs-border vignette hierarchy, dynamic range, tilt-shift DoF sharpness gradient, and shadow crush — emitting side-by-side diagnostic sheets (`PASS >= 78/100`) |
| **`HD2D-GODOT-V815-01`** | [`hd2d_godot_gate.py`](design_v2/verifiers/hd2d_godot_gate.py) + modular `hd2d_rules/` | Enforces Godot 4 Track-D HD-2D material matte purity (`HD2D-MAT-01`), anisotropic/mipmap anti-aliasing (`HD2D-TEX-AA-01`), curved pixel-leaf canopy cards (`HD2D-FOLIAGE-01`), telephoto DoF & behind-wall rim (`HD2D-CAM-01`/`HD2D-DOF-01`), JRPG Break & Boost (`HD2D-JRPG-01`), Steam checklist (`STEAM-REL-01`), texel coherence (`HD2D-TEXEL-01`), commercial polish (`HD2D-AUDIO-01`/`HD2D-JUICE-01`), Web/Steam `.pck` + CJK font safety, pixel PBR/volumetrics (`HD2D-PBR-01`), shader-driven combat VFX (`HD2D-VFX-SHADER-01`), Zero Invisible Walls physics boundaries (`HD2D-ENV-BOUNDARY-01`), Mobile Touch & 60fps Web DPR/WAV perf (`HD2D-MOBILE-TOUCH-01`/`HD2D-WEB-AUDIO-PERF-01`), Walkable Path Affordance & 4-Phase Side-Walk Stride (`HD2D-WAYFIND-01`/`HD2D-LOCO-STRIDE-01`), SDF Particle & 4-Layer Hurt VFX (`HD2D-PARTICLE-CRAFT-01`), Coupled Weather/Day-Night/Planar Reflections/Clear Water (`HD2D-WEATHER-INTERACTION-01`/`HD2D-DAYNIGHT-WATER-REFLECTION-01`), Stationary Opaque Roof & Front-Wall Dollhouse Cutaway (`HD2D-ROOF-CUTAWAY-01`/`HD2D-ROOM-FRONT-CUTAWAY-01`), Mobile Thermal Governance (`HD2D-MOBILE-THERMAL-GOV-01`), GDScript Typed-Array Safety & Arena Framing (`HD2D-GDSCRIPT-TYPED-ARR-01`/`HD2D-BATTLE-FLOOR-01`/`HD2D-OVERWORLD-CAM-FRAMING-01`), and Multi-Chapter Scene Dedup & Cross-Source 8-Dir Texel Unification (`HD2D-MULTI-SCENE-DEDUP-01`/`HD2D-TEXEL-UNIFY-01`) |
| **`TASTE-V50-01`** | [`art_direction_v5_gate.py`](design_v2/verifiers/art_direction_v5_gate.py) | Blocks Franken-Vector stage overlays, AI dark-box HUD slop, Track-C pixel blur/smoothing leaks, and runs optional Gurney Gamut Mask + Chromatic Shadow + Framed Ink CV audits |
| **`COMP-V60-01` / `SILH-V60-01`** | [`composition_and_silhouette_gate.py`](design_v2/verifiers/composition_and_silhouette_gate.py) | Enforces *Framed Ink* 3-mass Notan coherence, Focal Contrast Concentration (`FCCR`), Gurney edge hierarchy, Disney silhouette solidity & Anti-"Twins" / Mattesi *Force* Line-of-Action checks |
| **`BAL-MATH-V816-01` / `ARCH-LVL-V60-01`** | [`balance_and_level_gate.py`](design_v2/verifiers/balance_and_level_gate.py) | Transitive cost-curve OLS outlier & God/Dump stat checks, intransitive payoff-matrix dominance pruning + mixed Nash equilibrium + Yomi 3-cycle, Lanchester Square/Linear/Hybrid encounter attrition (`audit_lanchester_encounter_balance`), Verb-Object elegance & scale matching (`audit_verb_object_elegance_and_scale`), Morrowind singularity & Flow-Cup stun/drought checks (`audit_feedback_loops_and_flow_cup`), Cascading Certainty DAG & Lemarchand temp-file hygiene (`audit_cascading_certainty_and_concentric_hygiene`), and Totten level topology |
| **`ARCH-AI-V60-01`** | [`ai_and_arch_gate.py`](design_v2/verifiers/ai_and_arch_gate.py) | Nystrom fixed-timestep / `dt` clamp & anti-boolean-spaghetti static checks + Millington dynamic trace fairness (anti-clumping overlap, telegraph windup, anti-psychic reaction latency) |
| **`FIDELITY-V52-01`** | [`north_star_fidelity_gate.py`](design_v2/verifiers/north_star_fidelity_gate.py) | Cross-track fidelity vs. `north_star_style_frame.png`: palette/exposure harmony, self-calibrated Track A map correlation, Track B 2.5D facet shadow contrast, and Track C *Pixel Logic* native-buffer craft (zero mixels, orphan 1px noise, harsh 2×2 dither, pure-black mud, banding) |
| **`CRAFT-V46-01`** | [`craft_and_alignment_gate.py`](design_v2/verifiers/craft_and_alignment_gate.py) | Blocks renderer-only `visOffY` visual-physics desync, write-only orphaned beam emitters, player-coupled camera shake, shallow shake-only hit-feel (`>=3/5` non-shake layers), and unfulfilled copy promises |
| **`UX-A11Y-V58-01`** | [`ux_audio_a11y_gate.py`](design_v2/verifiers/ux_audio_a11y_gate.py) | Universal cross-genre audit for conflict-intensity adaptive BGM, action-verified contextual onboarding (`<=3` chunks, blocks tutorial text walls), Mute/Pause/Reduced-Motion defaults, and robust negative feedback |
| **`FG-V54-01`** | [`fighting_2d_feel_probe.py`](design_v2/verifiers/fighting_2d_feel_probe.py) | 6 live deterministic Street Fighter / KOF causal proofs (`FG1` Light startup `<=4f` & `0` whiff hitstop, `FG2` 4-way RPS triangularity, `FG3` Special-cancel true combo, `FG4` Corner pushback transfer, `FG5` Just-Guard Parry / Throw Tech / `236` motion / Frame-1 Backdash, `FG6` Idle loses `<2500f`) |
| **`FEEL-V53-01`** | [`vfx_and_style_gate.py`](design_v2/verifiers/vfx_and_style_gate.py) | Catches frozen-VFX hitstop anti-pattern (`HITSTOP_FREEZES_VFX`), shallow 360° dot sparks (`SHALLOW_POST_HIT_VFX`), and monotone WebAudio hits without pitch/detune variation (`MONOTONE_COMBAT_AUDIO`) across action/shmup/TD/`fighting_2d` |
| **`FEEL-V42-01`** | [`game_feel_live_probe.py`](design_v2/verifiers/game_feel_live_probe.py) | Genre-routed live causal probes (`platformer_action`, `shmup_survivors`, `tower_defense`, `rhythm`, `ccg_strategy_avg`) |
| **`REPLAY-FUZZ`** | [`deterministic_replay_fuzzer.py`](design_v2/verifiers/deterministic_replay_fuzzer.py) | Bit-exact SHA-256 deterministic replay verification + adversarial fuzzer + Delta-Debug minimal reproducer |
| **`SELFTEST-HASH`** | [`source_bound_selftest_gate.py`](design_v2/verifiers/source_bound_selftest_gate.py) | SHA-256 playable-source-bound 3-tier solvability sweep (`Idle` loses `<2500f`, `Skilled > Weak`) |
| **`MASTER-GATE`** | [`ludus_v4_gate.py`](design_v2/verifiers/ludus_v4_gate.py) | Unified CLI entrypoint combining black-box Playwright probing, OKLCH palette/art bible, VFX craft, multi-agent checks, and strict offline CSP |

### 3. Zero-CDN Reusable Runtime Kits (`design_v2/runtime/`)
- [`ludus_skeletal_2d_kit.js`](design_v2/runtime/ludus_skeletal_2d_kit.js) + [`foundry/opensprite_autorig_foundry.py`](design_v2/foundry/opensprite_autorig_foundry.py): Zero-ML single-image 19-joint auto-rigging & 6-part anatomical segmentation (MIT OpenSprite algorithms) exporting both zero-CDN `*_rig_bundle.json` and `.obone` (OpenBone Lite v0.4.20), rendered with `stanceMode: 'side_3_4'`, exact rotated FK weapon sockets (`getPartSocketWorld`), and live `showBones` overlay.
- [`ludus_living_character_kit.js`](design_v2/runtime/ludus_living_character_kit.js): Pinned-feet 18-strip Mattesi-Force mesh deformer (`0.0px` foot slip, contrapposto, straight-vs-curve, optional `pixelSnap`), volume-preserving flour-sack squash & stretch (`scaleX * scaleY === 1.0`), 2nd-order dynamics, Monotone Hermite interpolation, Verlet cloth chains, Arc trajectories, 4-phase action envelopes, and hysteresis-gated 2-Bone foot-planting IK.
- [`ludus_engine_core_kit.js`](design_v2/runtime/ludus_engine_core_kit.js): Nystrom fixed-timestep loop (`dt <= 0.1s` clamp + anti-spiral guard), zero-GC dense swap-pop Object Pool, flat `Int32Array` Uniform Spatial Grid (4-of-8 half-neighbor dedup), Pushdown State Stack, coalescing ring Event Queue, reified Command Buffer (input buffer + coyote + replay trace), and copy-down Type Registry.
- [`ludus_ai_steering_kit.js`](design_v2/runtime/ludus_ai_steering_kit.js): Millington dynamic Steering (`seek`, `flee`, `arrive`, `pursue`, `evade`, `separation`, `obstacleAvoidance`, `orbitRing`, `blendPriority`), fair non-cheating Perception Sensor (`reactionDelaySec`), committed-aim `createFairAttackCycle`, Tactical Attack-Token & Flanking Coordinator, deterministic `BT`, and hysteresis `scoreUtility`.
- [`ludus_economy_balance_kit.js`](design_v2/runtime/ludus_economy_balance_kit.js): Machinations `Pool / Source / Drain / Converter / Trader` graph with anti-snowball `dynamicFriction`, diminishing-return `stoppingDecay`, progress-decaying hybrid `rubberBand`, Lanchester attrition simulator (`simulateLanchesterAttrition`), and upgraded `getTelemetry()` (`inflationGrowthRatioByPool`, `starvationRatio`, `runawaySingularityDetected`).
- [`ludus_game_feel_kit.js`](design_v2/runtime/ludus_game_feel_kit.js): 6-tier proportional feedback (`small..kill`), decoupled dual-clock hitstop & kill slow-mo (`createTimeScaleController`), directional camera shake + zoom-punch, Williams tremor + volume-preserving squash-stretch (`scaleX * scaleY === 1.0`) + 2-stage hit-flash, overshoot damage popups, and `createCombatFeedbackBus().emitHitConfirm()`.
- [`ludus_vfx_kit.js`](design_v2/runtime/ludus_vfx_kit.js): 9-layer post-hit VFX (`spawnHitCross`, `spawnCutLine`, material-differentiated `spawnDirectionalSparks` with drag/gravity/bounce, 2.5D `spawnEllipticalRing` + chromatic split, `spawnKnockbackDust`, pooled ground `spawnDecal`, localized `triggerImpactFrame` speed-lines), `createAfterimagePool`, and `drawCalligraphicSlash()`.
- [`ludus_audio_feel_kit.js`](design_v2/runtime/ludus_audio_feel_kit.js): Vertical 3-layer procedural WebAudio impact synthesis (`transient × body × chime/sub`), ±9% anti-repetition pitch jitter & variant shuffle, Stevens `0.3s` voice-avalanche cap, compressor + ambient pre-ducking, and `playRejectTing()` negative feedback.
- [`ludus_adaptive_bgm_kit.js`](design_v2/runtime/ludus_adaptive_bgm_kit.js): 4-layer vertical procedural BGM engine driven by a universal conflict-intensity scalar `setIntensity(0..1)` with shared pre-ducking bus, beat-quantization hook (`getNextBeatMs`), and musical stingers.
- [`ludus_onboarding_kit.js`](design_v2/runtime/ludus_onboarding_kit.js): Action-verified `<=3`-chunk contextual onboarding (`createContextualOnboarding`), conflict-intensity `createPacingDirector`, and Totten 4-beat `createKishotenketsuDirector` (`safe_intro → escalate → twist → mastery_exam`).
- [`ludus_diorama_lighting_kit.js`](design_v2/runtime/ludus_diorama_lighting_kit.js): Gurney Contact Occlusion + distance-widening penumbra cast shadows (`bakePenumbraShadowPair`, `drawGroundedShadowWithPenumbra`), 3-system non-black shadow palette derivation, Aerial / Reverse-Aerial / Underwater depth veils, and Dual-Gradient Sky.
- [`ludus_one_hand_input.js`](design_v2/runtime/ludus_one_hand_input.js): Unified Pointer/Touch controls, opposing-key cancel, `blur`/`visibilitychange` anti-stuck hygiene.

---

## Quick Start & Testing

```bash
# 1. Run full design_v2 regression suite via unittest discovery
python3 -m unittest discover -s design_v2/verifiers -p "test_*.py" -v

# 2. Run design v1 baseline verifier suite
python3 -m unittest discover -s design/verifiers -p "test_*.py" -v

# 3. Unified Ludus CLI (doctor, sync canonical 10 .gd + 17 .gdshader Godot kits, gates, scaffold)
python3 -m ludus doctor
python3 -m ludus sync-godot-kits --godot-dir ./my_game/godot_project

# 4. Scaffold a new multi-wave project across any of the 7 genres (dry-run)
python3 design_v2/orchestrator/ludus_multi_agent_dispatcher.py \
  --project-root ./my_game \
  --project-tag MyGame \
  --genre tower_defense \
  --game-prompt "Stylized Japanese watercolor mountain shrine tower defense" \
  --backend agy-cli --dry-run

# 5. Run cross-track North-Star fidelity audit
python3 design_v2/verifiers/north_star_fidelity_gate.py \
  --live ./my_game/audit/live_combat.png \
  --north-star ./my_game/audit/north_star_style_frame.png \
  --track integer_grid_pixel --pixel-scale 4
```

---

## Repository Layout

- `SKILL.md` & `skills/ludus-harness/SKILL.md` — Installable Agent Skill package (`~/.agents/skills/ludus-harness` / `~/.gemini/config/skills/ludus-harness`)
- `AGENTS.md` — Mandatory engineering constitution: **Zero Game-Specific Hacks** & **Post-Iteration Books ↔ Harness ↔ Code 3-Way Alignment**
- `ludus/` — Unified `python3 -m ludus` CLI package (`doctor`, `sync-godot-kits`, gate runners, and scaffolding)
- `design_v2/` — Active `LUDUS-HARNESS v8.16` engine (23-book deep fidelity canon & scorecard, 7-genre dispatcher incl. `fighting_2d` & `jrpg_hd2d`, 5 style archetypes incl. Track D `hd2d_octopath_diorama`, Pixel PBR normal/wetness/AO map foundry `hd2d_pbr_pixel_foundry.py`, curved-eave `-col`/`-colonly` physics-ready PBR Blender 5.1 `blender_hd2d_asset_foundry.py`, true 8-direction WebGL2-safe `hd2d_spriteframes_foundry.py`, zero-editor `godot_headless_builder.py`, 10 decoupled Godot 4 runtime kits & 17 shaders in `runtime/godot/`, 14 zero-CDN web runtime kits, modular `verifiers/hd2d_rules/` + 24+ universal verifiers, orchestrator, specs `05`–`33`)
- `design/` — Frozen v1 theoretical foundations & 45-gate deterministic verifier contract baseline
- `reference_audit/` — Regression fixture used by automated anti-false-positive tests
- `showcase/` — Empirical Before/After and 4-track split-diff visual proof sheets

## License

MIT
