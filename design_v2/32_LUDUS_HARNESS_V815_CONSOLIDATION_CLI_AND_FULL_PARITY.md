# LUDUS-HARNESS `v8.15` — Dollhouse Cutaway, Mobile Thermal Governance, Runtime Consolidation, Unified CLI & Full CI Parity

> Strictly zero game-specific coupling (`AGENTS.md` Law 1) and full `Books <-> Harness <-> Code` alignment (`AGENTS.md` Law 2).

---

## 1. `v8.14` Visual & Thermal Craft Upgrades

### A. Whole-Building Dollhouse Roof & Front-Wall Cutaway (`HD2D-ROOM-FRONT-CUTAWAY-01`)
- Traditional roof-only cutaways leave camera-facing front walls, porches, window frames, and plaques obstructing interior visibility at shallow telephoto angles (`-20°` to `-28°`).
- `HD2DRoofCutawayController.register_building_cutaway(...)` extends stationary opaque-pass radial IGN stipple (`hd2d_roof_cutaway.gdshader`) to dissolve **both** roofs and camera-facing front facades above the floor plinth (`local_center.y > plinth_local_y_max`) while preserving rear/side walls, foundation steps, and doorway `StaticBody3D` colliders intact.
- Never scale-shrink roof/wall nodes (`HD2D-ROOF-CUTAWAY-01`); keep physics-bearing doorway meshes active while dissolving draw surfaces cleanly.

### B. Mobile Thermal & Fill-Rate Governor (`HD2D-MOBILE-THERMAL-GOV-01`)
- Enforces sustained cool mobile WebGL2 frame pacing without destroying center focal sharpness:
  - Cap `Engine.max_fps = 45`, `scaling_3d_scale = 0.82`, and pre-boot JS DPR cap `<= 1.25x` (`godot_web_and_import_prep.py`).
  - Disable `PlanarReflectionViewport` (`UPDATE_DISABLED`) on mobile and dry scenes; throttle desktop reflections to 30Hz (`UPDATE_ONCE` on alternating frames).
  - Cull daytime `OmniLight3D` nodes (`lt.visible = e > 0.04`) and cap mobile night focal lights to `<= 3` (`omni_range <= 5.8m`).
  - Detach dry ground `next_pass` weather overlays when `weather_wet <= 0.015` and `weather_snow <= 0.015`.
  - Enable 4-tap `mobile_fast_mode` in `shaders/tilt_shift_dof.gdshader` and keep logical portrait UI width `>= 375px` (`0px` horizontal overflow).

---

## 2. `v8.15` Consolidation, Decoupling & Hygiene Upgrades

### A. Autoload-Decoupled Godot 4 Runtime Kits (`design_v2/runtime/godot/`)
Every universal Godot kit now works drop-in across any project structure without assuming specific autoload globals or properties:
- **`hd2d_scene_helpers.gd`**: Adds `is_mobile_runtime(ctx: Node = null) -> bool` (safe `get_node_or_null("/root/GameState")` + `"is_mobile_web" in gs` check with native `OS.has_feature("web_android" | "web_ios" | "mobile" | "android" | "ios")` fallback; `is_mobile_web()` delegates to `is_mobile_runtime()`) and `notify_audio_method(ctx: Node, method_name: String, args: Array = []) -> bool`.
- **`hd2d_camera_rig.gd`, `hd2d_roof_cutaway_controller.gd`, `hd2d_weather_controller.gd`, `hd2d_mobile_touch_overlay.gd`**: Standardized to safe `"is_mobile_web" in gs` inspection + native `OS.has_feature(...)` fallback (zero bare `.is_mobile_web` dot accesses).
- **`hd2d_animated_actor.gd`**: Emits `signal footstep_triggered(surface: String, world_pos: Vector3)` so projects can subscribe without coupling to `/root/AudioManager`, and guards optional `/root/AudioManager` calls with `get_node_or_null` + `has_method("play_footstep")`.

### B. Single Source of Truth for Godot Kits & Shaders
- Removed all 19 stale duplicated `.gd` / `.gdshader` files in `design_v2/templates/` and the top-level duplicate `design_v2/runtime/godot/tilt_shift_dof.gdshader`.
- Canonical library is strictly **10 `.gd` scripts** in `design_v2/runtime/godot/` and **17 `.gdshader` files** in `design_v2/runtime/godot/shaders/`.
- Sync/verify into any Godot 4 project via the unified CLI:
  ```bash
  python3 -m ludus sync-godot-kits --godot-dir <project>/godot_project
  ```

### C. Modular Verifiers, 7-Genre Dispatcher & Unified CLI (`ludus/`)
- **`design_v2/verifiers/hd2d_rules/`**: Modularized `hd2d_godot_gate.py` rule packs for maintainable, composable Track-D checks.
- **7-Genre Dispatcher**: Full genre parity across all 7 genres (`platformer_action`, `shmup_survivors`, `tower_defense`, `rhythm`, `ccg_strategy_avg`, `fighting_2d`, `jrpg_hd2d`) in `ludus_multi_agent_dispatcher.py`.
- **Unified `python3 -m ludus` CLI**: Entry point for `doctor`, `sync-godot-kits`, gate verification, and project scaffolding.

### D. Full CI Test Discovery, Valid Skill Links & Public Repo Hygiene
- **CI (`.github/workflows/ci.yml`)**: Upgraded from hardcoded `py_compile` globs and a 3-file unittest list to recursive `python -m compileall -q` across `design`, `design_v2`, and `ludus` plus `python -m unittest discover -s . -p "test_*.py" -v`.
- **Skill Link Parity**: Root `SKILL.md` (`./...`) and packaged `skills/ludus-harness/SKILL.md` (`../../...`) maintain strict 1:1 parity (`SKILL.md.replace("](./", "](../../") == skills/ludus-harness/SKILL.md`) with every link verified to resolve on disk.
- **Public Repo Hygiene**: Scrubbed all personal machine absolute paths from `design_v2/` review docs and enforced via `design_v2/verifiers/test_ludus_v815_godot_hygiene.py`.
