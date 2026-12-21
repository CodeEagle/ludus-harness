# LUDUS-HARNESS v8.15 — Track E: Cinematic 2.5D Pixel-Noir Runtime, Continuous 3D `.GLB` Foundry & Clean-Room Zero-to-One SOP

> **Constitution (`AGENTS.md` Iron Rule 1 & 2)**: Every runtime kit, character foundry, and automated gate in `design_v2/` is 100% game-agnostic and题材-agnostic. Any new 2.5D Cinematic Pixel-Noir game (*REPLACED* / *The Last Night* / *ANNO: Mutationem* aesthetic — dieselpunk, maritime noir, cyberpunk, neo-victorian, etc.) can be built from zero strictly using this Track E contract.

---

## 1. Track E Architecture Overview (`cinematic_25d_pixel_noir`)

| Layer | Canonical Module | What It Solves Automatically |
| :--- | :--- | :--- |
| **Shared CC0 Rig** | `design_v2/foundry/vendor/quaternius_ual_cc0/` | 53-bone humanoid armature + 46 standard actions (`Idle_Loop`, `Walk_Loop`, `Sprint_Loop`, `Jump_Start`, `Jump_Loop`, `Jump_Land`, `Sword_Attack`, `Punch_Jab`, `Punch_Cross`, `Roll`, `Pistol_Shoot`, `Hit_Chest`, `Death01`, `Sitting_Idle_Loop`, `Driving_Loop`). Omitting `gltf_source` automatically resolves here! |
| **3D `.GLB` Foundry** | `design_v2/foundry/blender_character_glb_exporter.py` + `gltf_character_foundry.py` | Automatically upgrades segmented wooden mannequins into **continuous quad-ring humanoid torsos/arms/trousers** with smooth subdivided heads, parted curtain hair, proportional aviators, sculpted 3D noses/lips/beards, tactical vest panels, and `hand_r_z_dir` lowered-weapon blade alignment (`low_side_weapon_carry`). Exports 2–3 draw-call `ludus.actor_glb.v1` `.glb`s (`<= 36,000` tris). |
| **Three.js WebGL2 Runtime Kit** | `design_v2/runtime/ludus_cinematic_25d_three_kit.js` (+ `.d.ts`) | Zero-CDN factory suite (v8.16): `createPixelNoir3DActor` (64-slot O(1) outfit palette, auto-derived `frameIdx`, 4-band `fwidth` stepped shader, `96-TPM` `headSafeMask` cloth weave, rain cloth wetness), `createSkinned3DGhostTrail` (`vfxDt`-decoupled frozen bone-matrix afterimages), `createPlanarWetGround` (Half-HD mirror RT + raindrop ripples + A/B toggle), `createCinematic25DPostPipeline` (HDR HalfFloat + Beer-Lambert fog + close-up-safe DoF + lens raindrops + Depth-Jump CAS + single-gamma AgX Punchy + `lastMainPassDrawCalls`), `createCoupledWeatherController`, `createCinematic25DCameraRig`, `createAlwaysLandscapeDpadRig` (full-bleed widescreen `[16/9, 2.25]` + Cartesian Y-up `moveX/moveY` probe + `stage_css_w/h`), `createNativeHdGpuGovernor` (`>= 720p` & `>= 921k px`), `collectRuntimeGpuTelemetry`, `createGpuRainField` (0 CPU VBO uploads + shelter cutouts), `createVolumetricLightCone`, and `createPixelPbrTextureFactory`. |
| **Core Feel / Fairness / Audio** | `design_v2/runtime/ludus_game_feel_kit.js`, `ludus_combat_fairness_kit.js`, `ludus_audio_feel_kit.js` | Dual-clock `simDt` vs `vfxDt` hitstop (`0f` on whiff, `3–8f` on hit), attack token fairness + `>= 20f` enemy telegraphs, and 3-layer procedural WebAudio impacts with ±9% pitch jitter & voice cap. |
| **Unified Gate** | `design_v2/verifiers/cinematic_25d_gate.py` | One-command `ACTOR-GLB-CRAFT-01` (binary `.glb` schema, `TEXCOORD_0` palette UVs, triangle budget, trunk-zone connected-island continuity, lowered-weapon `idle` flag check) + source/architecture hygiene + `CINEMATIC-NOIR-CONTRAST-01` (rejects double-gamma milky shadow washout `luma_p05 > 0.16`) + live atmosphere/puddle-A/B/mobile-D-pad/3D-GPU gating. |

---

## 2. Discovering Available Foundry Presets (0.1s CLI)

```bash
python3 design_v2/foundry/blender_character_glb_exporter.py --list-presets
```

Returns exact JSON lists for:
- `body_builds`: `slim_female`, `athletic_female`, `lean_male`, `athletic_male`, `broad_bruiser`, `heavy_juggernaut`
- `standing_idle_choreo_poses` (12): includes `low_side_weapon_carry` (natural lowered arms gripping melee blade angled cleanly ~35° downward), `relaxed_street_stand`, `arms_crossed_stoic`, `carbine_low_ready`, `iaijutsu_scabbard_ready`, etc.
- `combat_choreo_poses` (14): `kendo_jodan_cleave`, `iaijutsu_horizontal_flash`, `boxing_sky_uppercut`, `high_roundhouse_kick`, `riot_shield_battering_ram`, `rifle_shoulder_fire`, etc.
- `attachment_types`: `swept_hair`, `bob_cut_hair`, `ponytail_hair`, `mohawk_crest`, `tactical_helmet`, `aviator_shades`, `thigh_holster`, `belt_buckle`, `waist_scabbard`, `cyber_blade`, `arc_smear`, `heavy_pistol`, `tactical_carbine`, `muzzle_flash`, `wrist_holo_deck`, `forearm_buckler`, `hand_tool`.

---

## 3. Compact Declarative `*.character.json` Template (`ludus.character_spec.v1`)

No legacy 2D `pivots` or `gltf_source` path boilerplate required — omit `gltf_source` to use the built-in CC0 humanoid rig automatically:

```json
{
  "schema": "ludus.character_spec.v1",
  "mesh_mode": "gltf_humanoid_v3",
  "name": "protagonist",
  "body_build": "athletic_male",
  "default_outfit": "field_vest",
  "outfits": {
    "field_vest": {
      "label": { "en": "FIELD VEST" },
      "slots": { "torso_outer": "vest_shell" },
      "flags": {},
      "material_remaps": {}
    },
    "storm_coat": {
      "label": { "en": "STORM COAT" },
      "slots": { "torso_outer": "coat_shell" },
      "flags": {},
      "material_remaps": { "trousers": "trousers_alt" }
    }
  },
  "materials": {
    "head_skin": { "ramp": ["#C28864", "#E6B28E"], "roughness": 0.56, "porosity": 0.36 },
    "skin":      { "ramp": ["#C28864", "#E6B28E"], "roughness": 0.56, "porosity": 0.36 },
    "hair":      { "ramp": ["#16141A", "#2A2530"], "roughness": 0.64, "porosity": 0.44 },
    "beard":     { "ramp": ["#3E302A"], "roughness": 0.72, "porosity": 0.42 },
    "shades":    { "ramp": ["#4A1822", "#6E2434"], "roughness": 0.12, "porosity": 0.04 },
    "shades_glint": { "ramp": ["#F0F6FF"], "roughness": 0.10, "porosity": 0.02 },
    "chrome_ring":  { "ramp": ["#8CA0B8", "#DCE8F6"], "roughness": 0.14, "porosity": 0.03, "metallic": 0.94 },
    "shirt_dark":   { "ramp": ["#1D232E", "#323C4C"], "roughness": 0.76, "porosity": 0.84 },
    "vest_cloth":   { "ramp": ["#283330", "#3D4C48"], "roughness": 0.66, "porosity": 0.78 },
    "coat_cloth":   { "ramp": ["#2C231E", "#4A3A30"], "roughness": 0.52, "porosity": 0.72 },
    "trousers":     { "ramp": ["#202836", "#313E52"], "roughness": 0.72, "porosity": 0.82 },
    "trousers_alt": { "ramp": ["#182028", "#283644"], "roughness": 0.72, "porosity": 0.82 },
    "boots":        { "ramp": ["#161720", "#2A2C38"], "roughness": 0.34, "porosity": 0.16 },
    "belt_holster": { "ramp": ["#34241E", "#52382E"], "roughness": 0.42, "porosity": 0.22 },
    "pistol_metal": { "ramp": ["#3C4554", "#707E96"], "roughness": 0.28, "porosity": 0.06, "metallic": 0.86 },
    "blade_edge":   { "ramp": ["#FFB24C", "#FFE8A8"], "roughness": 0.18, "porosity": 0.04, "emission_color": "#FF9A3C", "strength": 1.4 }
  },
  "gltf_foundry": {
    "default_body_material": "shirt_dark",
    "body_regions": [
      { "bones": ["DEF-head", "DEF-neck"], "material": "head_skin" },
      { "bones": ["DEF-upper_arm.R", "DEF-forearm.R", "DEF-hand.R", "DEF-f_*.R", "DEF-thumb*.R"], "material": "skin" },
      { "bones": ["DEF-upper_arm.L", "DEF-forearm.L", "DEF-hand.L", "DEF-f_*.L", "DEF-thumb*.L"], "material": "chrome_ring", "normal_offset_m": 0.0025 },
      { "bones": ["DEF-hips", "DEF-spine.001"], "z_range": [1.005, 1.062], "material": "belt_holster", "normal_offset_m": 0.007 },
      { "bones": ["DEF-shin.L", "DEF-shin.R"], "z_range": [0.0, 0.235], "material": "boots", "normal_offset_m": 0.008 },
      { "bones": ["DEF-foot.L", "DEF-foot.R", "DEF-toe.L", "DEF-toe.R"], "material": "boots", "normal_offset_m": 0.008 },
      { "bones": ["DEF-hips", "DEF-thigh.L", "DEF-thigh.R", "DEF-shin.L", "DEF-shin.R"], "material": "trousers", "normal_offset_m": 0.004 }
    ],
    "garment_shells": [
      {
        "id": "vest_shell", "slot_group": "torso_outer", "material": "vest_cloth", "trim_material": "shirt_dark",
        "bones": ["DEF-spine.001", "DEF-spine.002", "DEF-spine.003", "DEF-shoulder.L", "DEF-shoulder.R"],
        "exclude_bones": ["DEF-neck", "DEF-head", "DEF-upper_arm.L", "DEF-upper_arm.R"],
        "z_range": [1.045, 1.515], "abs_x_max": 0.184, "normal_offset_m": 0.012, "solidify_m": 0.007, "smooth_iterations": 3,
        "neckline_scoop": { "depth_z_m": 0.056, "half_width_x_m": 0.064, "front_y_max": -0.018 },
        "tactical_panels": { "chest_plates": true, "ab_ribs": 3, "relief_m": 0.0045, "seam_material": "shirt_dark" }
      },
      {
        "id": "coat_shell", "slot_group": "torso_outer", "material": "coat_cloth",
        "bones": ["DEF-spine.001", "DEF-spine.002", "DEF-spine.003", "DEF-shoulder.L", "DEF-shoulder.R", "DEF-upper_arm.R", "DEF-forearm.R", "DEF-upper_arm.L"],
        "exclude_bones": ["DEF-neck", "DEF-head", "DEF-hand.R", "DEF-hand.L", "DEF-forearm.L"],
        "z_range": [1.02, 1.53], "normal_offset_m": 0.020, "solidify_m": 0.008, "smooth_iterations": 4,
        "front_opening": { "y_max": -0.04, "abs_x_max": 0.062, "z_min": 1.015, "z_max": 1.54 },
        "collar": { "neck_z_min": 1.448, "front_cut_y": -0.058, "height_m": 0.05, "flare_m": 0.014, "thickness_m": 0.01 },
        "skirt": { "waist_z_max": 1.09, "hem_z": 0.38, "rings": 5, "flare_x_m": 0.032, "flare_y_back_m": 0.12, "flare_y_front_m": 0.03 }
      }
    ],
    "attachments": [
      { "id": "hair", "type": "swept_hair", "bone": "DEF-head", "material": "hair" },
      { "id": "shades", "type": "aviator_shades", "bone": "DEF-head", "material": "shades", "glint_material": "shades_glint" },
      { "id": "belt_buckle", "type": "belt_buckle", "bone": "DEF-hips", "material": "chrome_ring" },
      { "id": "holster", "type": "thigh_holster", "bone": "DEF-thigh.R", "material": "belt_holster", "side": -1.0 },
      { "id": "melee_blade", "type": "cyber_blade", "bone": "DEF-hand.R", "hilt_material": "pistol_metal", "material": "blade_edge", "visible_when": "weapon_melee" },
      { "id": "sidearm", "type": "heavy_pistol", "bone": "DEF-hand.R", "material": "pistol_metal", "accent_material": "chrome_ring", "visible_when": "weapon_ranged" }
    ]
  },
  "animations": [
    { "name": "idle", "fps": 8, "loop": true, "source_action": "Idle_Loop", "choreo_pose": "low_side_weapon_carry", "flags": { "weapon_melee": true }, "frames": [{ "frame_t": 0.0 }, { "frame_t": 0.25 }, { "frame_t": 0.5 }, { "frame_t": 0.75 }] },
    { "name": "walk", "fps": 12, "loop": true, "source_action": "Walk_Loop", "flags": { "weapon_melee": true }, "frames": [{ "frame_t": 0.0 }, { "frame_t": 0.17 }, { "frame_t": 0.33 }, { "frame_t": 0.5 }, { "frame_t": 0.67 }, { "frame_t": 0.83 }] },
    { "name": "run", "fps": 14, "loop": true, "source_action": "Sprint_Loop", "flags": { "weapon_melee": true }, "frames": [{ "frame_t": 0.0 }, { "frame_t": 0.17 }, { "frame_t": 0.33 }, { "frame_t": 0.5 }, { "frame_t": 0.67 }, { "frame_t": 0.83 }] },
    { "name": "jump", "fps": 12, "loop": false, "source_action": "Jump_Start", "ground_lock": false, "frames": [{ "frame_t": 0.1 }, { "frame_t": 0.45 }, { "frame_t": 0.85 }] },
    { "name": "combo1", "fps": 16, "loop": false, "source_action": "Sword_Attack", "choreo_pose": "iaijutsu_horizontal_flash", "flags": { "weapon_melee": true }, "frames": [{ "frame_t": 0.0 }, { "frame_t": 0.35 }, { "frame_t": 0.65 }, { "frame_t": 1.0 }] },
    { "name": "combo2", "fps": 16, "loop": false, "source_action": "Sword_Attack", "choreo_pose": "kendo_jodan_cleave", "flags": { "weapon_melee": true }, "frames": [{ "frame_t": 0.0 }, { "frame_t": 0.35 }, { "frame_t": 0.65 }, { "frame_t": 1.0 }] },
    { "name": "dodge", "fps": 18, "loop": false, "source_action": "Roll", "flags": { "weapon_melee": true }, "frames": [{ "frame_t": 0.0 }, { "frame_t": 0.25 }, { "frame_t": 0.5 }, { "frame_t": 0.75 }, { "frame_t": 1.0 }] },
    { "name": "shoot", "fps": 14, "loop": false, "source_action": "Pistol_Shoot", "flags": { "weapon_ranged": true }, "frames": [{ "frame_t": 0.0 }, { "frame_t": 0.35 }, { "frame_t": 0.75 }] },
    { "name": "parry", "fps": 12, "loop": false, "source_action": "Sword_Idle", "choreo_pose": "iaijutsu_scabbard_ready", "flags": { "weapon_melee": true }, "frames": [{ "frame_t": 0.0 }, { "frame_t": 0.5 }] },
    { "name": "hit", "fps": 12, "loop": false, "source_action": "Hit_Chest", "frames": [{ "frame_t": 0.0 }, { "frame_t": 0.5 }, { "frame_t": 1.0 }] },
    { "name": "dead", "fps": 10, "loop": false, "source_action": "Death01", "frames": [{ "frame_t": 0.0 }, { "frame_t": 0.5 }, { "frame_t": 1.0 }] }
  ]
}
```

Export with one command:
```bash
python3 design_v2/foundry/blender_character_glb_exporter.py \
  --spec characters/protagonist.character.json \
  --out-glb public/assets/protagonist.glb
```

---

## 4. Mandatory One-Command Verification Gate (`cinematic_25d_gate.py`)

```bash
python3 design_v2/verifiers/cinematic_25d_gate.py \
  --project-root games/<my_game> \
  --night-shot audit/night_rain.png \
  --refl-on audit/refl_on.png \
  --refl-off audit/refl_off.png \
  --mobile-shot audit/mobile_portrait_rotated.png \
  --mobile-telemetry audit/mobile_telemetry.json \
  --strict
```

Every Clean-Room build must pass:
1. `ACTOR-GLB-CRAFT-01` across all character `.glb`s (`ludus.actor_glb.v1`, `2000..36000` tris, `TEXCOORD_0` palette UV integrity, trunk-zone connected-island continuity `<= 18`, lowered-weapon `idle` flag consistency),
2. `CIN25D-ZERO-CDN-01`, `CIN25D-DUAL-CLOCK-GHOST-01`, `CIN25D-WEATHER-PUDDLE-COUPLE-01`, `CIN25D-LANDSCAPE-DPAD-01`,
3. Live visual gates (`CINEMATIC-ATMOSPHERE-01` + `PLANAR-PUDDLE-REFLECTION-01` + `ALWAYS-LANDSCAPE-DPAD-01`) + **Eye-on-Pixels screenshot review** (`0` console/page errors).
