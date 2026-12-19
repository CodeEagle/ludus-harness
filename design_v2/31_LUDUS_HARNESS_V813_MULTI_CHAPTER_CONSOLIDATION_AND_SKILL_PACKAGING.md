# LUDUS-HARNESS `v8.13` — Multi-Chapter Anthology Consolidation & Official Agent Skill Packaging

## 1. Engineering Problem & First Principles

When a studio or AI agent has validated multiple standalone vertical-slice prototypes (e.g., different biomes, weather presets, cast rosters, or chapter story arcs), consolidating them into a single commercial multi-chapter anthology introduces three recurring structural failure modes:

1. **Copy-Pasted Scene Script Proliferation (`HD2D-MULTI-SCENE-DEDUP-01`)**:
   - Naively duplicating `overworld_1.gd`, `overworld_2.gd`, `overworld_3.gd` or `battle_ch1.gd`, `battle_ch2.gd` fractures physics fixes, roof-cutaway shaders, reflection viewports, and camera framing across divergent copies.
   - **Rule**: Consolidate shared gameplay zones into **ONE parameterized scene engine per architectural archetype** (e.g., `overworld_scene.gd`, `trail_scene.gd`, `sanctum_scene.gd`, `battle_scene.gd`) driven by a **declarative `ChapterRegistry` (`chapter_registry.gd`)** and **namespaced per-chapter state** (`chapters_state[chapter_id]`) inside `GameState`.
2. **Cross-Prototype Sprite Texel & Scale Drift (`HD2D-TEXEL-UNIFY-01`)**:
   - Merging 8-direction character sheets generated in separate batches or resolutions (e.g., `320px` tall sprites alongside `150px` tall sprites) creates severe mixel mismatch and giant-vs-miniature characters when characters from different chapters stand side-by-side in a unified tavern or 4-hero battle line.
   - **Rule**: Normalize all merged 8-direction locomotion actor sheets into a unified pixel-height envelope (`max_cell_h / min_cell_h <= 1.85×`) using nearest-neighbor integer/clean downsampling and re-bake through `hd2d_spriteframes_foundry.py` with `out_of_bounds_uvs == 0`, `empty_frames == 0`, `border_clipped_frames == 0`, and `within_webgl2_4096 == true`.
3. **Multi-Hero Battle Formation & Backdrop Pillar Clearance + Dual-Form Boss Morph**:
   - Expanding from 2-hero to 1–4 hero staggered diagonal formations widens the right-flank combat footprint. Backdrop temple/sanctum `.glb` props must sit at `z <= -12.4` so front-corner columns never occlude front- or rear-rank party sprites.
   - Multi-phase narrative bosses with an explicit second-form asset (`morph_frames` / `morph_portrait`) should execute a true runtime `SpriteFrames` hot-swap + impact shockwave + title/BGM transition at the Phase-2 HP threshold (`<= 55% HP`) rather than tint-only color shifts.

---

## 2. New Universal Verification Gates (`hd2d_godot_gate.py`)

| Gate ID | Condition | Severity | What It Prevents |
|---|---|---|---|
| **`HD2D-MULTI-SCENE-DEDUP-01`** | `>= 2` `.gd` scene scripts share the same base stem with numeric/chapter suffixes (e.g., `overworld_1.gd` + `overworld_2.gd`, `battle_ch1.gd` + `battle_ch2.gd`) | Warning (`HD2D_DUPLICATE_SCENE_CLONE_RISK`) | Copy-paste scene drift across multi-chapter anthology consolidation |
| **`HD2D-TEXEL-UNIFY-01`** | Across all 8-direction locomotion actor sheets (`walk_s/n/e/w/ne/nw/se/sw` in `*_anim_meta.json`), `max(cell_h) / min(cell_h) > 1.85` | Strict Issue / Warning (`HD2D_PARTY_SCALE_MISMATCH`) | Cross-batch mixel & sprite-height mismatch when merging multi-chapter party rosters |

Both checks are 100% naming-agnostic and vacuous-pass safe on single-chapter or minimal projects.

---

## 3. Official Agent Skill Packaging (`skills/ludus-harness/SKILL.md`)

To make the entire 23-book harness discoverable and reusable by AI coding agents across future projects, `ludus-harness` is packaged as a standard Agent Skill:

- Canonical skill bundle: `skills/ludus-harness/SKILL.md` (mirrored at repository root `SKILL.md` for direct GitHub/CLI skill installers).
- Local user-level discovery links:
  - `~/.agents/skills/ludus-harness` -> `<repo>/skills/ludus-harness`
  - `~/.gemini/config/skills/ludus-harness` -> `<repo>/skills/ludus-harness`
- The skill encodes the complete zero-to-one workflow: North-Star Style Frame lock → Single-Medium Track A–D selection → Asset & Animation Foundry → Runtime Kits → Non-Bypassable Automated Gates → Mandatory Live Visual Audit → 3-Way Alignment (`Books <-> Harness <-> Code`).
