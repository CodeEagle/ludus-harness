# LUDUS-HARNESS `v6.2` — Track D HD-2D (`Godot 4.8` + `Blender 5.1`), `jrpg_hd2d` Cartridge & Closed-Loop Validation

> **Design Principle (AGENTS.md Constitution)**: Every upgrade in `v6.2` is a universal, game-agnostic engine/art/verification capability distilled from real HD-2D production pipelines (*Octopath Traveler* diorama optics, headless Blender matte pixel-UV `.glb` assembly, Godot 4 `Forward+` Tilt-Shift DoF, and Steam shipping checklists) — **zero game-specific hacks**.

---

## 1. What `v6.2` Adds to `LUDUS-HARNESS`

### A. Track D Style Archetype — `hd2d_octopath_diorama` (`hd2d_3d_pixel_diorama`)
- **File**: [`style_archetypes/hd2d_octopath_diorama.json`](style_archetypes/hd2d_octopath_diorama.json) (wired into [`style_archetypes/style_archetype_loader.py`](style_archetypes/style_archetype_loader.py) and [`verifiers/art_direction_v5_gate.py`](verifiers/art_direction_v5_gate.py)).
- **Core Optical & Material Laws**:
  1. **True-3D Matte Pixel-Textured Architecture**: Architectural surfaces use nearest-neighbor (`default_texture_filter=0`) pixel textures on modular 3D geometry with matte dielectric PBR (`roughness >= 0.90`, `specular <= 0.10`) — blocking glossy plastic 3D surfaces that clash with 2D sprites.
  2. **Curved Bowl-Shaped Pixel-Leaf Card Foliage**: Trees use layered alpha-scissor pixel-leaf clusters (`>=64` cards per canopy) rather than smooth clay spheres or cones.
  3. **Telephoto Tilt-Shift Diorama Camera**: Locked pitch (`-26°..-35°`), narrow telephoto FOV (`20°..30°`), and `CameraAttributesPractical` near + far Bokeh Depth-of-Field (`dof_blur_far_enabled = true`, `dof_blur_near_enabled = true`).
  4. **Crisp 2D Pixel Billboards in 3D Light**: `Sprite3D` characters with `texture_filter = TEXTURE_FILTER_NEAREST`, `shaded = true`, `alpha_cut = ALPHA_CUT_DISCARD`, casting real 3D shadows onto matte stone/wood terrain, plus a behind-wall golden occlusion silhouette shader (`DEPTH_TEST_DISABLED`).

### B. Headless Blender 5.1 Modular HD-2D Asset Foundry
- **File**: [`foundry/blender_hd2d_asset_foundry.py`](foundry/blender_hd2d_asset_foundry.py)
- Generates matte, pixel-textured, nearest-neighbor glTF/GLB assets directly via headless Blender CLI (`blender --background --python ...`), including:
  - Modular buildings with **detachable `Roof` child nodes** (supporting smooth `0.45s` roof dissolve upon entering interiors),
  - Arched stone bridges and timber towers with crisp stone/plaster/slate pixel textures,
  - Multi-layer curved bowl-leaf pixel canopy trees (`128` alpha-scissor cards),
  - Circular rune-engraved boss sanctum arenas (`256×256` crisp concentric pixel masonry).

### C. Universal `cel_spritesheet_slicer.py` Interior Magenta Hole-Punch Upgrade
- **File**: [`foundry/cel_spritesheet_slicer.py`](foundry/cel_spritesheet_slicer.py)
- **Root Cause Found in Live Loop**: Exterior flood-fill chroma keying cleanly removes outer `#FF00FF` backdrops, but misses **enclosed interior pockets** (armpits, between legs, weapon loops) on multi-limb sprites and towering bosses.
- **Universal Fix**: Added interior pure-magenta punching (`r > 195, b > 195, g < 75, |r - b| < 42`, plus 1px perimeter anti-halo cleanup) that cleanly removes enclosed chroma pockets across all characters while preserving crimson/burgundy garments.

### D. `jrpg_hd2d` Genre Cartridge & Steam-Readiness Gate (`HD2D-GODOT-V62-01`)
- **Cartridge**: [`genres/jrpg_hd2d.json`](genres/jrpg_hd2d.json) — codifies 4-hero turn-based **Break & Boost** (Shield breaking, hidden weakness discovery, 0–3 BP boost with tiered visual/audio escalation, 36-shard crystal shatter + hitstop), multi-surface footsteps (`stone/wood/grass/water`), `0.45s` roof dissolve, and Steam commercial checklists.
- **Verifier**: [`verifiers/hd2d_godot_gate.py`](verifiers/hd2d_godot_gate.py) (`HD2D-GODOT-V62-01`) enforces 6 universal sub-checks on Godot 4 HD-2D projects:
  - `HD2D-MAT-01` (nearest-neighbor global filter + matte PBR roughness),
  - `HD2D-FOLIAGE-01` (no smooth clay sphere canopies; uses pixel-leaf `.glb` cards),
  - `HD2D-CAM-01` (telephoto FOV + tilted camera rig + behind-wall silhouette shader),
  - `HD2D-DOF-01` (real `CameraAttributesPractical` Bokeh DoF + `Environment`),
  - `HD2D-JRPG-01` (Break & Boost combat loop, weakness reveal, multi-surface footsteps, roof dissolve),
  - `STEAM-REL-01` (persistent 4-pack `docs/`, bilingual localization / i18n toggle, JSON save/load, gamepad/keyboard bindings).
- **7-Pillar Triangulation Upgrade**: Wired `HD2D-GODOT-V62-01` as Pillar 7 in [`verifiers/ludus_v6_triangulation_audit.py`](verifiers/ludus_v6_triangulation_audit.py), plus Godot-aware `Sprite3D`/`Skeleton2D` living-character recognition so Godot 4 projects are audited without false JS-only warnings.

### E. External Open-Source Pipeline References Absorbed
- **2-Bone IK Pixel Character Rigging Workflow**: Evaluated `nb3-pixel-character-craft` (CC0 8-dir/4-dir Blender 2-Bone IK mannequins + lossless sprite-strip extractors) as the recommended Milestone 2 path for upgrading static HD-2D sprites into full 8-direction walk/run and 8-action battle `SpriteFrames`.

---

## 2. Empirical Closed-Loop Validation: *Emberbell Chronicles* (`Godot 4.8 Forward+` + `Blender 5.1.2`)

Using **only** `LUDUS-HARNESS v6.2`, we built an original HD-2D JRPG vertical slice (*Emberbell Chronicles* — Mistbell Town plaza + Teahouse Inn with `0.45s` roof dissolve + Shattered Bell Mountain Spirit Boss Sanctum) and executed two full **Build → Live Metal 4.0 Capture → 23-Book Triangulation Audit → Visual Inspection → Universal Harness Fix** rounds:

| Metric / Defect | Round 1 (Live Godot 4.8) | Universal Root-Cause Fix | Round 2 (Live Godot 4.8) |
|---|---|---|---|
| **Strict 7-Pillar Audit (`LOOP-V62-01`)** | `5/7` PASS (`2` issues, `1` warning) | Upgraded `cel_spritesheet_slicer.py`, `blender_hd2d_asset_foundry.py`, `ludus_v6_triangulation_audit.py` + dusk lighting & anchor HUD | **`7/7` PASS · `0` issues · `0` warnings** |
| **North-Star Exposure Harmony (`FIDELITY-V52-01`)** | `NORTH_STAR_EXPOSURE_DRIFT` (`live=110.24` vs `ref=79.96`) | Calibrated dusk directional sun (`0.74`) + ambient (`0.40`) + ACES exposure (`0.88`) | **PASS** (matched warm dusk lantern ambiance) |
| **Enclosed Magenta Pockets (Boss & Armored Hero)** | Pink `#FF00FF` triangles left in enclosed armpit/crotch gaps | Universal interior pure-magenta hole punch in `cel_spritesheet_slicer.py` | **0 pink pixels** across all 5 sprites |
| **Sanctum Floor Texel Crispness** | Chunky `64×64` floor texture | Upgraded `px_sanctum_floor` in `blender_hd2d_asset_foundry.py` to `256×256` concentric rune masonry | Crisp pixel masonry + glowing rune rings |
| **Steam 1920×1080 HUD & Party Staging** | Unanchored labels drifting near center; oversized `4m` heroes clustered on plaza | Anchor-locked `Control.PRESET_*` RPG panels + `0.0096` miniature diorama scale (`~2.25m`) + `1.55m` follow-train spacing | Clean 4-corner RPG HUD & readable 4-hero diorama line |

---

## 3. Regression & CI Coverage
- Added `test_v62_hd2d_godot_gate_pass_and_defect_blocks` in [`verifiers/test_ludus_v60_regression.py`](verifiers/test_ludus_v60_regression.py) verifying that `hd2d_godot_gate.py` passes compliant Godot 4 HD-2D projects and deterministically blocks glossy non-nearest / clay-sphere / missing-DoF / missing-Steam-checklist defects.
