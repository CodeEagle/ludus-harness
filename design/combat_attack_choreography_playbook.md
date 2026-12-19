# LUDUS-HARNESS v8.21 — Multi-Phase HD-2D Combat Attack Choreography Playbook

> **Canonical Reference (`HD2D-COMBAT-CHOREO-01` & `HD2D-WEAPON-PROJ-VFX-01`)**  
> Synthesizes **Steve Swink** (*Game Feel*), **Richard Williams** (*The Animator's Survival Kit*), **Joseph Gilland** (*Elemental Magic*), and **Octopath Traveler II / Sea of Stars** turn-based 2D-in-3D staging into deterministic, WebGL2-safe Godot 4 runtime kits and verification gates.

---

## 1. The 5-Phase Turn-Based Combat Loop (Steve Swink *Game Feel*)

Standing in place while a floating slash appears on an enemy reads as a prototype. Every offensive action (hero or enemy) must execute a crisp 5-phase kinetic beat sequence scaled cleanly by local `battle_speed_mult` (never mutating global `Engine.time_scale` outside hitstop):

| Phase | Target Timing (`1x`) | Melee (`sword` / `staff`) | Elemental / Ranged (`fire` / `ice` / `lightning` / `wind` / `light`) | Enemy Turn (`single` vs `AoE`) |
|---|---|---|---|---|
| **1. Anticipation** | `0.11s–0.18s` | Top-center Technique Callout Pill + `play_combat_windup` squash (`1.08, 0.90`) + `spawn_weapon_windup_glint` | Forward cast step (`0.92m`) + `cast` anim + `spawn_cast_charge_vfx` (converging motes + underfoot rune seal) + orbiting talisman slips | Crimson `play_combat_windup` telegraph + void charge seal |
| **2. Approach / Launch** | `0.18s–0.20s` | `spawn_dash_takeoff_vfx` + `play_combat_dash_to` right in front of target with 3–5 tinted `Sprite3D` afterimages | `play_combo_strike_pose` + `spawn_traveling_projectile_vfx` (`vfx_energy_beam.gdshader`) flying visibly caster → target | Single-target crimson dash lunge (`enemy_lunges`) or Phase-2 AoE void volley |
| **3. Multi-Hit Contact** | `0.11s–0.13s` / hit | Alternating `play_combo_strike_pose` + 3D `spawn_melee_weapon_swing` (`145°` arc + beam ribbon) + cycling `spawn_combo_hit_vfx` (`-32°, +36°, -4°, +50°`) + final-hit `spawn_finisher_cross_cleave` | Detonation cascade (`spawn_skill_vfx` + `spawn_combo_hit_vfx`) + staggered combo `Label3D` damage staircase | Claw rake `spawn_melee_weapon_swing("claw")` + directional `spawn_hurt_impact("player_hurt")` |
| **4. Hitstop & Recoil** | `0.04s–0.07s` | Brief decoupled hitstop + `play_hurt_shudder` on `sprite.position` (zero `global_position` drift!) + crystalline `spawn_shield_shatter_vfx` on break | Elemental hit-flash + `play_hurt_shudder` + Bond Dual-Strike partner dash (`dual_dashes`) | Hero `play_hurt_shudder` + camera micro-shake |
| **5. Recovery Return** | `0.16s–0.19s` | Parabolic backhop `play_combat_return(base_pos)` with departure afterimage, snapping exact `base_pos` & `idle` | Smooth return step to `base_pos` + HUD refresh | Clean return to enemy `base_pos` |

---

## 2. Visual Craft & Overexposure Safety (Williams & Gilland)

1. **Zero-Drift Recoil (`play_hurt_shudder`)**: Rapid multi-hit combos must oscillate `sprite.position` relative to the actor root and always recover to `Vector3.ZERO`, guaranteeing `global_position == base_pos` never drifts across 4+ hits.
2. **Volume-Conserving Squash & Stretch (`hd2d_spriteframes_foundry.py`)**: `apply_combat_lunge_and_squash` enforces `sy = 1.0 / sx` with nearest-neighbor resampling, foot-pinning to `ground_y`, and strict 1px transparent cell border (`_enforce_1px_border`).
3. **AtlasTexture-Safe Afterimages (`HD2DAnimatedActor.spawn_dash_afterimage`)**: Godot 4 `StandardMaterial3D.albedo_texture` ignores `AtlasTexture.region`. Always render sprite afterimages via `Sprite3D` (`texture = ftex`, `modulate = tint_col`, `shaded = false`, `texture_filter = TEXTURE_FILTER_NEAREST`), which natively honors `AtlasTexture` sub-regions.
4. **Overexposure & Light-Budget Discipline**:
   - `vfx_energy_beam.gdshader` clamps `ALPHA <= peak_alpha` (`peak_alpha <= 0.52`) across all 4 procedural modes (`0=blade ribbon`, `1=jagged lightning`, `2=sacred talisman/sonic stream`, `3=blazing flame/void wake`).
   - `HD2DWeaponVisualKit` spawns **zero `OmniLight3D` nodes** so battle arenas never exceed WebGL2's 8-light-per-surface budget.
   - Multi-hit damage popups fan in a staircase (`x += (idx % 3 - 1) * 0.34`, `y += idx * 0.24`) for effortless legibility.

---

## 3. Canonical Runtime Kits & Gate Contracts (`v8.21.0`)

- **Runtime Kits (`design_v2/runtime/godot/`)**:
  - `hd2d_animated_actor.gd`: `afterimages_spawned`, `spawn_dash_afterimage`, `play_combat_windup`, `play_combat_dash_to`, `play_combo_strike_pose`, `play_combat_return`, `play_hurt_shudder`.
  - `hd2d_weapon_visual_kit.gd` (`HD2DWeaponVisualKit`): `spawn_weapon_windup_glint`, `spawn_melee_weapon_swing`, `spawn_finisher_cross_cleave`.
  - `hd2d_combat_vfx.gd`: `spawn_cast_charge_vfx`, `spawn_dash_takeoff_vfx`, `spawn_combo_hit_vfx`, `spawn_traveling_projectile_vfx`, staggered `spawn_damage_number`.
  - `shaders/vfx_energy_beam.gdshader`: 4-mode WebGL2-safe additive beam/ribbon shader.
- **Commercial Gate Checks (`hd2d_godot_gate.py`)**:
  - `has_forward_dash_attack_choreo` (`HD2D-COMBAT-CHOREO-01`)
  - `has_weapon_and_projectile_vfx` (`HD2D-WEAPON-PROJ-VFX-01`)
