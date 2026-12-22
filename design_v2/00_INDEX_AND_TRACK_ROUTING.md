# 00 · LUDUS-HARNESS `v8.43.1` Architecture Index & 6-Track Routing Guide

> **Start here** whenever starting a new game project or auditing an existing repository with `ludus-harness`.
> Always read [`AGENTS.md`](../AGENTS.md) and [`SKILL.md`](../SKILL.md) first.

---

## 1. Unified 6-Track Routing Matrix

| Track | `ART_BIBLE` Track ID | Target Aesthetic & Engine | Primary Runtime Kit(s) | Primary Foundry Pipeline | Primary CLI Gate(s) |
|---|---|---|---|---|---|
| **Track A** | `layout_guided_painted` | Hand-painted 2D Action / TD / Fighting (Canvas2D/WebGL) | `ludus_living_character_kit.js`, `ludus_skeletal_2d_kit.js`, `ludus_game_feel_kit.js`, `ludus_vfx_kit.js` | `layout_guided_map_foundry.py`, `layered_anatomy_rig_foundry.py`, `cel_spritesheet_slicer.py` | `python3 -m ludus audit` |
| **Track B** | `pure_stylized_25d_procedural` | Faceted sunlit 2.5D dioramas (*Bad North / TUNIC*) | `ludus_diorama_lighting_kit.js`, `agx_tonemap_canvas_webgl.js` | `normal_depth_foundry.py`, `svg_vector_art_foundry.py` | `python3 -m ludus audit` |
| **Track C** | `integer_grid_pixel` | Native integer-grid retro pixel art (`320x180`, 0 mixels) | `ludus_engine_core_kit.js`, `ludus_game_feel_kit.js` | `cel_spritesheet_slicer.py`, `hd2d_pixel_art_purifier.py` | `python3 -m ludus audit` |
| **Track D** | `hd2d_3d_pixel_diorama` | Commercial *Octopath*-style Godot 4 + Blender HD-2D JRPG | `design_v2/runtime/godot/` (`12` `.gd` + `19` `.gdshader`) | `blender_hd2d_craft_primitives.py`, `blender_hd2d_clearance_probe.py`, `godot_headless_builder.py` | `python3 -m ludus godot-gate --strict --commercial` + `world-check` + `audit` |
| **Track D-Web** | `hd2d_html_threejs_diorama` | Zero-CDN HTML5 + Three.js WebGL2 HD-2D 3D pixel diorama | `ludus_hd2d_three_kit.js`, `ludus_three_vfx_and_test_hooks_kit.js` | `hd2d_pixel_art_purifier.py`, `blender_hd2d_craft_primitives.py`, `blender_hd2d_clearance_probe.py` | `python3 -m ludus hd2d-web-gate --strict --commercial` + `world-check` + `three-vfx-gate` + `evidence-gate` |
| **Track E** | `cinematic_25d_pixel_pbr` (alias: `cinematic_25d_pixel_noir`) | *The Last Night / Replaced*-style Three.js 2.5D Pixel-Noir (real-time 3D `.glb` or 360° 3D-baked `actor_atlas.v2`) | `ludus_cinematic_25d_three_kit.js`, `ludus_action_timeline_kit.js`, `ludus_combat_fairness_kit.js`, `ludus_three_vfx_and_test_hooks_kit.js` | `character_360_pipeline.py` (`char-360`), `scene_prop_360_pipeline.py` (`prop-360`), `blender_character_glb_exporter.py` (`char-glb`) | `python3 -m ludus cinematic-25d-gate --strict` + `lookdev-gate` + `three-vfx-gate` + `evidence-gate` + `audit` |

---

## 2. Historical Document Disambiguation (`design_v2/`)

Because Track D (HD-2D Godot/Web) and Track E (Cinematic 2.5D Pixel-Noir + 360° 3D-to-Pixel Foundry) evolved in parallel branches before converging in `v8.43`, three numeric prefixes (`19_`, `20_`, `21_`) intentionally host one document from each lineage so existing links never break:

- **Core Methodology & 23-Book Canon**:
  - `11_LUDUS_HARNESS_V50_ART_DIRECTION_AND_TASTE_KERNEL.md` — Single-medium visual purity & Taste Kernel
  - `14_LUDUS_HARNESS_V60_TEN_BOOKS_DISTILLATION_AND_ALIGNMENT.md` — 23-book canon & living 2D characters
  - `32_LUDUS_HARNESS_V815_CONSOLIDATION_CLI_AND_FULL_PARITY.md` — Modular CLI & Godot kit sync
  - `33_LUDUS_HARNESS_V816_23_BOOK_DEEP_FIDELITY_ALIGNMENT.md` & `34_LUDUS_HARNESS_V819_EMPIRICAL_FIDELITY_AND_DEEP_GATES.md` — Empirical 23-book scorecard & DSP/dark-pattern gates
- **Track D & Track D-Web Lineage (HD-2D Godot & HTML5/Three.js WebGL2)**:
  - `16_...V62` → `19_...V67` → `20_...V68` → `21_...V70` → `22_...V71` → `23_...V72` → `24_...V79` → `25_...V83` → `35_...V840` (routes-first `world-check` + 5-ray clearance) → `36_...V841` (HTML5/Three.js HD-2D runtime & gate) → `37_...V842` (Depth-DoF/SSAO/Bloom, pixel purifier, Blender craft primitives & anti-programmer-art gates)
- **Track E Lineage (Cinematic 2.5D Pixel-Noir & 360° 3D-to-Pixel Foundry)**:
  - `19_LUDUS_HARNESS_V72_CINEMATIC_25D_AND_VISUAL_LOOP.md` — 2.5D visual look-dev loop
  - `20_LUDUS_HARNESS_V83_CHARACTER_360_PIPELINE_AND_25D_DEPTH.md` — Continuous 3D-to-pixel character & prop foundry
  - `21_LUDUS_HARNESS_V815_CINEMATIC_25D_RUNTIME_AND_CLEANROOM_LOOP.md` — Real-time `ludus.actor_glb.v1` runtime & look-dev gates
- **Unified Multi-Track Convergence (`v8.43+`)**:
  - `38_LUDUS_HARNESS_V843_UNIFIED_BOOKS_HARNESS_GAMES_INTROSPECTION.md` — Empirical 3-way introspection (`23 Books ↔ Unified Harness ↔ Live Games`)
  - `39_LUDUS_HARNESS_V843_THREEJS_SKILLS_ABSORPTION_AND_REMEDIATION.md` — AAA 3D VFX, deterministic test hooks, fresh `run_id` evidence scorecards & P0 remediation

---

## 3. Standard Verification Entrypoints

```bash
python3 -m ludus doctor --json
python3 -m ludus sync-web-kits --web-dir <project> [--dest-subdir vendor/ludus] [--check]
python3 -m ludus sync-godot-kits --godot-dir <project>/godot_project [--check]
python3 -m ludus audit --project-root <project> --strict
```
