# LUDUS-HARNESS v8.3 — 5-Stage 360° Character Pipeline, Planar 2.5D Puddle Reflections & Always-Landscape D-Pad Adaptation

> **Architectural Rule**: Every tool and verifier in `design_v2/` is 100% game-agnostic, genre-agnostic, and character-name-agnostic (`AGENTS.md` Iron Rule 1). All character geometry, outfits, palettes, and animations live strictly in declarative `*.character.json` cartridges.

---

## 1. The 5-Stage 360° Character Production SOP (`design_v2/foundry/character_360_pipeline.py`)

`character_360_pipeline.py` codifies an end-to-end, reproducible, zero-manual-glue character production workflow from AI concept reference sheets through headless Blender 3D-to-pixel sprite baking, 360° studio turntable generation, and automated craft/gait/wardrobe gating.

| Stage | Function | Input | Automated Verification |
| :--- | :--- | :--- | :--- |
| **Stage 1** | `audit_reference_sheets` | Optional `spec.reference_sheets` (`turnaround`, `outfits`) | File existence, `>= 512x256`, 4-column content check (`>= 3` columns with `std > 8.0`), SHA-256 digest |
| **Stage 2** | `run_blender_sprite_bake` | `*.character.json` + `--out-dir` | Headless `blender_pixel_sprite_renderer.py`, exit code `0`, generates `<actor>_atlas.json` (+ multi-outfit atlases) |
| **Stage 3** | `run_blender_turntable_360` | `*.character.json` + `--turntable-dir` | Headless `blender_turntable_video_renderer.py`, generates `<actor>_360_turnaround_8view.png` & `<actor>_360_turntable.mp4` |
| **Stage 4** | `audit_turntable_outputs` | `<actor_id>` + `--turntable-dir` | 8-view PNG (`width >= 800`, `std > 8.0`), MP4 (`>= 16384` bytes), SHA-256 digests |
| **Stage 5** | `verify_character_outputs` | Baked atlases & manifests | Runs G-1 (`FOCAL-DOMINANCE-01`), G-2 (`PIXEL-CLUSTER-INTEGRITY-01`), G-3 (`GROUND-CONTACT-STRIDE-01`), G-4 (`PHASE-SILHOUETTE-SYNC-01`), G-6 (`ANATOMICAL-GAIT-SANITY-01`) on every outfit + `ACTOR-WARDROBE-SWITCH-01` (strict silhouette XOR) for multi-outfit specs |

Every run writes a deterministic provenance & gate report to `<out_dir>/<actor_id>_pipeline_manifest.json`.

### Copy-Paste `*.character.json` Template (v8.3)

```json
{
  "schema": "ludus.character_spec.v1",
  "mesh_mode": "gltf_humanoid_v3",
  "name": "protagonist",
  "focal_archetype": "humanoid_face",
  "cell_w": 96,
  "cell_h": 128,
  "ssaa": 4,
  "texel_density_tpm": 48,
  "default_outfit": "street_default",
  "reference_sheets": {
    "turnaround": "reference/protagonist_turnaround_sheet.png",
    "outfits": "reference/protagonist_outfits_sheet.png"
  },
  "outfits": {
    "street_default": {
      "label": { "en": "DEFAULT" },
      "slots": { "torso_outer": "vest_shell" },
      "flags": {},
      "material_remaps": {}
    },
    "armored_coat": {
      "label": { "en": "COAT" },
      "slots": { "torso_outer": "duster_coat_shell" },
      "flags": {},
      "material_remaps": { "trousers_default": "trousers_alt" }
    }
  },
  "materials": {},
  "animations": []
}
```

### Standard CLI Recipes

```bash
# Full 5-stage bake + 360° studio turntable + automated verification
python3 design_v2/foundry/character_360_pipeline.py \
  --spec path/to/actor.character.json \
  --out-dir path/to/public/assets \
  --turntable-dir path/to/public/assets

# CI / fast verify-only audit (no Blender invocation required)
python3 design_v2/foundry/character_360_pipeline.py \
  --spec path/to/actor.character.json \
  --out-dir path/to/public/assets \
  --turntable-dir path/to/public/assets \
  --verify-only
```

---

## 2. Planar Wet-Ground & Puddle Reflection Gate (`PLANAR-PUDDLE-REFLECTION-01`)

**Module**: `design_v2/verifiers/planar_puddle_reflection_gate.py`

In 2.5D rain-slick or wet-floor scenes, fake constant-color glossy planes often masquerade as reflections while contributing near-zero mirrored world signal. `PLANAR-PUDDLE-REFLECTION-01` enforces an objective A/B counterfactual test between two matched frames captured with planar reflections toggled ON (`--refl-on`) vs OFF (`--refl-off`) inside a normalized ground ROI `--ground-band u0,v0,u1,v1` (default `0.15,0.64,0.85,0.90`):

- **`ground_mean_delta >= 0.012`**: Mean per-pixel normalized Euclidean RGB delta (`||RGB_on - RGB_off||_2 / 255.0`) across the ground band.
- **`puddle_p95_delta >= 0.045`**: 95th-percentile normalized RGB delta ensuring bright mirrored signage/actor/light reflections exist inside puddles.
- **`active_mirror_pixel_ratio >= 0.08`**: Fraction of ground-band pixels with delta `>= 0.025`, rejecting single-pixel highlights or placebo toggles.

```bash
python3 design_v2/verifiers/planar_puddle_reflection_gate.py \
  --refl-on tmp/frame_refl_on.png \
  --refl-off tmp/frame_refl_off.png \
  --ground-band 0.15,0.64,0.85,0.90
```

---

## 3. Always-Landscape Viewport & Rotated D-Pad Gate (`ALWAYS-LANDSCAPE-DPAD-01`)

**Module**: `design_v2/verifiers/viewport_adaptation_gate.py` (extends v7.9 `PORTRAIT-VIEWPORT-ADAPTATION-01` with 100% backward compatibility)

Side-scrolling 2.5D action games designed around widescreen sightlines and 8-way virtual D-pad combat can either adapt to native tall portrait (`--mode portrait`, v7.9) **or** lock to an always-landscape cinematic stage that automatically rotates 90° on portrait mobile viewports (`--mode always-landscape`, v8.3).

`evaluate_always_landscape_dpad_adaptation(screenshot, telemetry)` verifies:

1. **Automatic Portrait Rotation**: When `viewport_h > viewport_w`, `auto_rotated_landscape` MUST be `True` (else `LANDSCAPE_PORTRAIT_NOT_ROTATED`).
2. **Widescreen Stage Proportions**: Effective `max(stage_w, stage_h) / min(stage_w, stage_h)` must stay within `[1.55, 2.35]`.
3. **Viewport Area Coverage**: `(stage_w * stage_h) / (viewport_w * viewport_h) >= 0.78`.
4. **Ergonomic Touch Controls**: When present, `dpad_size_css_px >= 108.0` and `action_btn_min_css_px >= 42.0`.
5. **5-Way Rotated D-Pad Coordinate Integrity (`dpad_probe`)**: Prevents the classic 90°-CSS-rotation touch bug where dragging "up" in the rotated UI moves the character left/right. Validates cardinal & diagonal outputs (`up`, `down`, `left`, `right`, `up_right`).
6. **Cinema Letterbox Dead-Void Cap**: Optional screenshot dead-void row ratio `<= 0.42`.

```bash
python3 design_v2/verifiers/viewport_adaptation_gate.py \
  --mode always-landscape \
  --screenshot tmp/mobile_landscape_rotated.png \
  --telemetry-json tmp/mobile_landscape_telemetry.json
```

---

## 4. Book ↔ Harness Alignment Notes

- **Animation & Biomechanics (*Williams / Cooper*)**: Enforcing G-3 (foot-lock stride closure), G-4 (airborne vs run & multi-combo silhouette XOR), and G-6 (knee/elbow/shoulder/aim joint discipline) across *every* outfit variant guarantees cosmetic swaps never break weight or anticipation.
- **Visual Unity & Depth (*Bruce Block / Gilland*)**: Requiring counterfactual planar reflection delta (`PLANAR-PUDDLE-REFLECTION-01`) anchors characters and neon signage to wet 2.5D ground planes instead of floating stickers.
- **Ergonomics & Cognitive UX (*Hodent / Swink*)**: Requiring `>= 108px` D-pad diameter, `>= 42px` action targets, and automated 5-way axis verification guarantees zero directional confusion on rotated mobile viewports.
