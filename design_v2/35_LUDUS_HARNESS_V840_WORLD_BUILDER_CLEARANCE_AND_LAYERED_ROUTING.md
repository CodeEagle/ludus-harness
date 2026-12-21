# LUDUS-HARNESS v8.40 — Routes-First Staged World Building, 5-Point Capsule Clearance & Layered Routing

> **Scope**: Universal Track D (`hd2d_3d_pixel_diorama`) world-building pipeline, Blender pre-export clearance probes, multi-elevation over/under-bridge routing, clear-interior occluded silhouettes, organic terrace edge trims, and party-span DoF framing. Zero game-specific identifiers.

---

## 1. Routes-First Staged World Contract (`HD2D-ROUTES-STAGE-01`)

Before placing hero buildings, foliage, or props, define walkable connectivity declaratively so architecture serves traversal rather than blocking it:

- **`world.json`**:
  - `floors`: array of axis-aligned slabs and sloped ramps `{x, z, X, Z, y, end?, axis?}` (`axis` in `"" | "x" | "z"`). Overlapping `(x, z)` footprints at different elevations cleanly model over/under bridges and multi-tier terraces.
  - `spots`: named arrival/landmark coordinates `[[name, x, z, y], ...]`.
  - `barriers` (optional): explicit physical blocker volumes `{x, z, X, Z, y_min?, y_max?}` for negative-route testing.
- **`routes.json`**:
  - Array of polylines containing positive walkable waypoints `[x, z, y]` and negative blocked-segment checks `[x, z, y, false]` (for verifying parapets, walls, and cliff guardrails).
- **Layout Freeze across Stages (`Blockout -> Clay Greybox -> Textured GLB`)**:
  - Once routes pass blockout, freeze `floors` and `spots` coordinates across clay greybox (`materials > 0, textures == 0, images == 0`) and final textured `.glb` (`TEXCOORD_0` count == `POSITION` count, valid embedded PNG/WebP/JPEG headers).
  - Run via CLI:
    ```bash
    python3 -m ludus world-check \
      --world world.json --routes routes.json \
      --freeze-against blockout_world.json \
      --glb map_textured.glb --stage textured
    ```

---

## 2. Headless Blender 5-Point Capsule Clearance Probe (`HD2D-CLEARANCE-5RAY-01`)

Run [`design_v2/foundry/blender_hd2d_clearance_probe.py`](./foundry/blender_hd2d_clearance_probe.py) against the visible Blender view layer before exporting any walkable scene `.glb`:

```bash
blender -b scene.blend --python-exit-code 1 \
  -P design_v2/foundry/blender_hd2d_clearance_probe.py -- \
  --world world.json --routes routes.json \
  --height 1.86 --radius 0.25 --spacing 0.10 --step 0.22
```

- Casts a downward ground-support ray every `0.10m` along every positive route and named spot to catch missing bridge decks or elevation seams.
- Casts **5 upward capsule headroom rays** (`center` + 4 cardinal `±radius` offsets from `foot + step` to `foot + height`) to catch low archways, overhanging eaves, shop signs, branches, and terrace lip intrusions before entering Godot.

---

## 3. Layered Over/Under-Bridge Routing & 3D Arc-Length Follower Trails (`HD2D-LAYERED-BRIDGE-TRAIL-01`)

Implemented in [`design_v2/runtime/godot/hd2d_physics_boundary_kit.gd`](./runtime/godot/hd2d_physics_boundary_kit.gd):

- `HD2DPhysicsBoundaryKit.sample_layered_floor_height(floors, x, z, prev_y, step_limit=0.36)`: resolves continuous floor elevation when a bridge deck overlaps a street underpass at the same `(x, z)`, prioritizing sloped ramps within `step_limit` at slab junctions.
- `HD2DPhysicsBoundaryKit.sample_polyline_3d_trail(breadcrumbs, target_arc_dist)`: samples follower position and XZ tangent by cumulative **3D arc-length**, preserving true per-point `Y` height across stairs, ramps, and bridges instead of flattening followers to the leader's current `Y`.
- `HD2DPhysicsBoundaryKit.add_over_under_arch_bridge(...)`: 1-call coupled collider builder creating an elevated deck slab (`>= 2.4m` clear headroom), sloped left/right approach ramps, waist-high deck parapets, and split abutment piers leaving a walkable central underpass.

---

## 4. Clear-Interior Hollow Golden Occluded Contour & Wall-Push Footstep Guard (`HD2D-OCCLUSION-CLEAR-RIM-01`)

Implemented in [`design_v2/runtime/godot/shaders/hd2d_occluded_silhouette.gdshader`](./runtime/godot/shaders/hd2d_occluded_silhouette.gdshader) and [`design_v2/runtime/godot/hd2d_animated_actor.gd`](./runtime/godot/hd2d_animated_actor.gd):

- Defaults `fill_color.a = 0.0` and `discard`s interior non-rim pixels (`if (out_a < 0.02) discard;`) so occluded characters behind roofs, bridges, and trees read as a crisp hollow warm-golden pixel contour without smudging foreground roof tiles.
- Adds `uniform float strength` + `HD2DAnimatedActor.set_occlusion_strength(val)` so bird's-eye overview shots can cleanly disable silhouette contours (`0.0`).
- Adds optional 4th parameter `actual_speed_mps: float = -1.0` to `HD2DAnimatedActor.update_locomotion(...)`: callers pass real post-`move_and_slide()` speed (`Vector2(body.get_real_velocity().x, body.get_real_velocity().z).length()`) so pushing against a solid wall never triggers phantom footstep SFX or dust bursts.

---

## 5. Organic Terrace Overhang Trims & Godot `_Wheel` Suffix Guard (`HD2D-TERRACE-TRIM-WHEEL-01`, `HD2D-GLB-WHEEL-TRAP-01`)

- [`design_v2/foundry/blender_hd2d_asset_foundry.py`](./foundry/blender_hd2d_asset_foundry.py) exposes `compute_terrace_overhang_profile(...)` and `build_organic_terrace_edge_trim(...)` (plus `--export-terrace-trim`) to soften harsh 90-degree terrace/retaining-wall edges using non-periodic multi-cluster harmonics (protruding outward, folding down the wall lip, tapering to `0.01m` inward on the road, and clustering icicle/fern/coping accents at thick overhang lobes).
- Rule 76 (`HD2D-GLB-WHEEL-TRAP-01`) in `hd2d_godot_gate.py` and `hd2d_world_clearance_and_stage_gate.py` flags any `.glb` node/mesh name ending in `_Wheel` / `-wheel`, which Godot 4's glTF importer otherwise converts into physics-drifting `VehicleWheel3D` nodes.

---

## 6. Party-Span DoF Envelope & Deterministic A/B Camera Lock (`HD2D-PARTY-DOF-AB-01`)

Implemented in [`design_v2/runtime/godot/hd2d_camera_rig.gd`](./runtime/godot/hd2d_camera_rig.gd):

- `HD2DCameraRig.update_party_depth_focus(party_positions, has_occluded_member=false)`: widens DoF focal depth across leading and trailing party members on slopes/bridges and softens near-DoF transition when a member is occluded.
- `HD2DCameraRig.snap_for_ab_capture(focus_world_pos, yaw_deg=0.0, dist_override=-1.0)`: zero-trauma, zero-lerp deterministic camera lock for repeatable Blockout / Clay / Textured A/B visual comparisons.
