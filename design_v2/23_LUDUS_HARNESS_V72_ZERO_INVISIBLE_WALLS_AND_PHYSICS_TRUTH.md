# LUDUS-HARNESS v7.2 — Universal Zero-Invisible-Walls (`HD2D-ENV-BOUNDARY-01`), Physics-First Traversal & Lighting Discipline

> Distilled from Christopher Totten (*An Architectural Approach to Level Design*), Celia Hodent (*The Gamer's Brain*), Jason Gregory (*Game Engine Architecture*), Bruce Block (*The Visual Story*), and James Gurney (*Color and Light*), informed by Claude Opus architectural review.
> **Strict `AGENTS.md` Law 1 Compliance**: Zero game-specific identifiers, asset names, or coordinates.

---

## 1. `HD2D-ENV-BOUNDARY-01` — Zero Invisible Walls (严禁空气墙)

### Core Constitutional Laws
1. **Physics Is the Single Source of Truth**:
   - Every movable actor (player leader, party followers, escorts, roaming NPCs) is a `CharacterBody3D` (with `CapsuleShape3D`, `floor_snap_length >= 0.30`, `floor_max_angle >= 38°`) moving via `move_and_slide()`.
   - Actor elevation (`y`) comes from physical floor/bridge/stair contact — never hand-coded coordinate tables or hardcoded arch constants.
2. **Every Stop Has a Visible Diegetic Cause**:
   - Wherever movement stops, a visible 3D architectural or natural barrier (`height >= 0.25m`: courtyard wall, stone curb, riverside balustrade, bridge parapet, market stall, crate cluster, hedge/boulder row, closed gate leaf, or visible cliff/water drop with railing) sits within `actor_radius + 0.05m`.
3. **Every Solid-Looking Prop Blocks**:
   - No walk-through crates, barrels, columns, stalls, or walls. Visual mesh and `StaticBody3D` collider MUST be created from one single source of truth:
     - **Procedural/kit props**: coupled via `HD2DPhysicsBoundaryKit.add_diegetic_barrier(parent, visual, size, xform)` (one transform & one size drive BOTH visual and `CollisionShape3D`).
     - **DCC `.glb` assets**: exported from Blender with native Godot `-col` / `-colonly` collision meshes (`blender_hd2d_asset_foundry.py`) so Godot's importer builds exact trimesh/convex `StaticBody3D` colliders automatically.
4. **Map Exits Are Visible Open Thresholds + `Area3D` Triggers**:
   - Never stop a player with an invisible clamp short of a gate or road exit. Open exits use an `Area3D` zone trigger flush with the visible archway or road border; closed paths show a visible locked gate, cart, or collapsed wall.
5. **Coordinate-Projection Air Walls Are Permanently Banned**:
   - Hand-written `_clamp_walkable_position()` functions using `clampf(pos.x / pos.z, ...)` or conditional axis snaps (`if p.x < A and p.z < B: p.z = B`) are **banned** on actor movement (`HD2D_BOUNDARY_COORD_WALL`). Camera framing clamps inside `Camera3D` rigs remain explicitly permitted.

---

## 2. Universal Godot Runtime Kit (`design_v2/runtime/godot/hd2d_physics_boundary_kit.gd`)
- `make_actor_body(radius, height)` — builds a standardized `CharacterBody3D` + `CapsuleShape3D` with smooth ramp/bridge floor snapping (`floor_snap_length = 0.38`, `floor_max_angle = 42°`).
- `add_diegetic_barrier(parent, visual, collider_size, xform, shape_inset, layer)` — spawns ONE `StaticBody3D` owning BOTH the visible mesh and its exact `BoxShape3D` collider (minimum `1.2m` collider height so low curbs/railings reliably block without air-gap drift).
- `add_walkable_floor_collider(parent, center, size)` — adds a flush `StaticBody3D` ground slab under walkable terrain plazas/roads so `CharacterBody3D` smoothly transitions between ground slabs and `-col` Blender bridges/ramps.
- `add_zone_exit_trigger(parent, trigger_name, center, size)` — creates an `Area3D` doorway/road-exit trigger cleanly aligned to the visible portal opening.

---

## 3. Lighting Hierarchy & Sprite Grounding Discipline (`HD2D-LIGHT-HIER-01` & `HD2D-GROUND-02`)
- **Lighting Hierarchy**: 1 dominant shadowed key `DirectionalLight3D`, `<= 3` shadowed hero practical point lights per view, crisp crevice SSAO (`radius <= 0.85`, `intensity <= 1.25` instead of muddy over-wide halos), and global saturation `>= 0.85` (grade mood via sky/light temperature rather than crushing sprite reds/accents).
- **Material Caching**: Cache nearest-neighbor matte material overrides by source `RID` instead of duplicating materials per instance endlessly, and check alpha textures directly rather than string-matching `"Leaf"` in resource names.
- **Anti-Silent-Pass Gate Integrity**: Every `has_*` telemetry key emitted by `hd2d_godot_gate.py` MUST map to an explicit `issues` or `warnings` rule — never silently computed and ignored.

---

## 4. `HD2D-MOBILE-TOUCH-01` — Universal Mobile / Touch Control Compatibility
- **Auto-Activating Virtual Analog Stick + Tactile Action Cluster** (`design_v2/runtime/godot/hd2d_mobile_touch_overlay.gd`):
  - Auto-activates on touch devices (`DisplayServer.is_touchscreen_available()`, Web `ontouchstart`/`maxTouchPoints`, narrow mobile viewports `<= 960px`, or first `InputEventScreenTouch`) and provides a subtle toggle chip for desktop previewing (auto-hidden in capture mode).
  - Feeds real `Input.action_press` / `Input.parse_input_event` so `CharacterBody3D` 8-direction movement and interaction work identically across keyboard, gamepad, and mobile touchscreens.
  - **Context-Aware Auto-Hide**: Automatically hides overworld touch controls whenever Title Screen, Cutscene, Dialogue/Shop modals, Pause Menu, or Turn-Based Battle UI are open so controls never occlude buttons or text; releases all virtual directions on focus loss (`anti-stuck`).
  - **Touch-Ready Modals & HTML Shell**: Set `pointing/emulate_mouse_from_touch=true` in `project.godot`, enable tap-to-advance dialogue & clickable shop/battle buttons (`>= 48px` hit targets), and harden exported Web HTML with `touch-action: none; overscroll-behavior: none; user-scalable=no; viewport-fit=cover`.
