# Claude Opus Review — LUDUS-HARNESS v7.2 Direction & `painted-skin-chronicles` Round-6

> Scope read: `AGENTS.md`, `22_…V71_BRIDGE_SURFACE_PARITY_AND_SHADER_VFX.md`, `verifiers/hd2d_godot_gate.py`,
> game `scripts/core/hd2d_scene_helpers.gd`, `scripts/world/taiyuan_market.gd` (L680–950, L1520–1660).
> Verdict: the harness checks whether a feature **is mentioned** in the code. Octopath-level craft depends on whether the
> feature is **measurably right on screen and in physics**. v7.2 has to move from presence checks to correctness checks.

---

## 1. Root-Cause Diagnosis — why it still looks like a framework next to Octopath Traveler II

| Axis | What the code does today | What OT2 does | Root cause |
|---|---|---|---|
| **Geometry silhouette** | Perimeter walls, curbs, crates, bollards and the peek beacon are all `BoxMesh` stacks (`plinth/body/cap`, L771–803). Every edge is a perfect right angle with no bevel, no overhang, no broken roofline. | Chunky low-poly kits: beveled edges, eaves overhanging by 0.4–0.6 m that cast hard shadow bands, an irregular top edge, and a silhouette break about every 1.5–2 m (pilaster, plant, prop cluster). | The world is built in GDScript with primitives, not in the Blender foundry. Nothing measures silhouette quality. |
| **Grounding sprites in 3D** | `make_pixel_sprite3d` sets `cast_shadow=ON` and pivots at the feet. There is no contact shadow, no billboard mode, and no foreshortening compensation. | Every actor has a soft contact blob plus a real shadow. Sprites are Y-locked and kept upright against a telephoto pitch. Footfall dust and idle breathing are always on. | A thin sprite card casts an almost invisible shadow when the key light is near the card plane, so actors float. Nobody checks texel density: env tiles (`uv_repeat 12`) and sprites (`pixel_size 0.0155` ≈ 64.5 px/m) are never compared. |
| **Lighting hierarchy** | `build_hd2d_environment`: flat `BG_COLOR`, `AMBIENT_SOURCE_COLOR` at 0.44, global saturation 0.72, SSAO intensity 1.85 / radius 1.35, and many unshadowed omni lights (`cast_shadows=false` by default). Web builds lose SSAO and volumetrics completely. | One dominant key light (sun or moon) with crisp shadows, 1–3 shadowed hero practicals, unshadowed fills, and a clear three-zone value plan (lit focal plaza → mid → dark vignette). | Lights are added as decoration with no budget or role. The global desaturation also mutes the sprites. A radius-1.35 SSAO at diorama scale makes muddy halos rather than crisp crevices. |
| **Combat readability** | v7.1 shader VFX exist, but they are checked by file name only (`vfx\|slash\|…` + `ShaderMaterial`). | Strict value hierarchy: VFX are the brightest thing only during impact frames. Weakness and shield icons sit in world space on the enemy. The camera has beats such as rack focus and punch-in on Break. | There is no rule tying VFX luminance or timing to the background value, and no world-space read of the enemy state. |
| **Micro-detail density** | Ground is one tiled material per zone. No decals, no foliage at wall bases, no ambient particles in the perimeter code. | Moss and grime at wall bases, puddles, leaf litter, hanging banners, dust motes, and material blending at every seam. | No density metric exists. A 12× tile repeat with no breakup passes every gate. |

**Meta-cause:** most signals in `hd2d_godot_gate.py` are `re.search` over **all files concatenated** (L70–73), so mentioning a name scores the point. Worse, **L231–295 compute 11 v6.6–v7.1 signals (story arc, portraits, 8-dir, PBR normals, volumetrics, horizon, bridge parity, shader VFX) and never add them to `issues` or `warnings`**. Those laws pass silently, which breaks AGENTS.md Law 2. The module docstring and CLI still say v6.4.

---

## 2. Universal Zero-Invisible-Walls Contract — `HD2D-ENV-BOUNDARY-01` (不要有空气墙)

### 2.1 Law
1. **Physics is the single source of truth.** Every movable actor (leader, followers, escorts, NPC walkers) is a `CharacterBody3D`
   with a `CapsuleShape3D` and moves with `move_and_slide()` (`floor_snap_length ≥ 0.3`, `floor_max_angle ≈ 40°`).
   Height comes from floor contact, not `p.y = sample_*()`.
2. **Every stop has a visible cause.** Wherever an actor can be stopped, a visible mesh must be within `actor_radius + 0.05 m`
   whose top is at least `0.25 m` above the floor (wall, rail, curb, crate, foliage mass, closed gate leaf). A visible drop with a lip collider also counts.
3. **Every solid-looking mesh blocks.** Any visible mesh with footprint ≥ 0.25 m² and height ≥ 0.25 m that is inside the walkable region
   must have a collider within ±0.05 m of it. Walking through crates is the other half of the same bug.
4. **Visuals and colliders are built together**, through one call (`add_diegetic_barrier`) or from DCC-authored colliders
   (`*-colonly` / `*-col` meshes exported by the Blender foundry). Hand-maintained parallel coordinate tables are **banned**.
5. **Map edges are closed by geometry.** Scene exits are `Area3D` transition triggers placed at a visible threshold
   (an open gate, a road leaving the frame). Clamping position at an exit is not allowed.
6. **No coordinate projection walls:** no `clamp(pos.x|z, …)`, no `if p.x < A and p.z < B: p.z = B` snaps, and no
   distance-push "separation" against NPC positions. Order-dependent projections like these do not converge.

### 2.2 Coupled helper (vendored from harness `runtime/godot/`, never hand-copied)
```gdscript
static func add_diegetic_barrier(parent: Node3D, visual: Node3D, size: Vector3, xform: Transform3D,
		shape_inset: float = 0.0, layer: int = 1) -> StaticBody3D:
	## HD2D-ENV-BOUNDARY-01: one transform and one size feed BOTH the visual and the collider (1:1, no drift possible).
	var body := StaticBody3D.new()
	body.transform = xform
	body.collision_layer = layer
	body.add_to_group(&"ludus_diegetic_barrier")
	body.add_child(visual)                       # visual local transform must be identity or authored in the same space
	var cs := CollisionShape3D.new()
	var box := BoxShape3D.new()
	box.size = Vector3(size.x - shape_inset, maxf(size.y, 1.2), size.z - shape_inset)  # min 1.2 m tall so low curbs still block
	cs.shape = box
	cs.position.y = box.size.y * 0.5
	body.add_child(cs)
	parent.add_child(body)
	return body

static func make_actor_body(radius: float = 0.24, height: float = 1.4) -> CharacterBody3D:
	var cb := CharacterBody3D.new()
	var cs := CollisionShape3D.new(); var cap := CapsuleShape3D.new()
	cap.radius = radius; cap.height = height; cs.shape = cap; cs.position.y = height * 0.5
	cb.add_child(cs); cb.floor_snap_length = 0.35; cb.floor_max_angle = deg_to_rad(40.0)
	return cb
```
For `.glb` props, the foundry exports a `*-colonly` box or convex hull next to each solid part. Godot's importer then builds the
`StaticBody3D` automatically, so the DCC file stays the single source of truth for visual and collision.

### 2.3 Mechanical static checks for `hd2d_godot_gate.py` (naming-agnostic, per-function, not concatenated)
```python
FUNC_SPLIT   = re.compile(r"^func\s+\w+\s*\(", re.M)
AXIS_CLAMP   = re.compile(r"clamp[fi]?\(\s*[\w\.\[\]\"]+\.(?:x|z)\s*,")             # clamp(p.x, …) / clampf(c.z, …)
VEC_CLAMP    = re.compile(r"Vector3\(\s*clamp[fi]?\(")                              # Vector3(clampf(...), …)
AXIS_SNAP    = re.compile(r"^\s*\w+\.(?:x|z)\s*=\s*-?(?:\d+\.\d+|[A-Z_]{2,}[\w\s\+\-\*\.]*)\s*$", re.M)
IF_AXIS_CMP  = re.compile(r"\bif\b[^\n]*\b\w+\.(?:x|z)\s*[<>]=?\s*-?[\d\.A-Z_]")
CAM_VARS     = re.compile(r"var\s+(\w+)\s*(?::\s*Camera3D|:?=\s*Camera3D\.new|.*as\s+Camera3D)")
MOVE_INPUT   = re.compile(r"Input\.(?:get_vector|get_axis|get_action_strength|is_action_pressed)")
for path, src in gd_files:
    cams = set(CAM_VARS.findall(src))                         # type-based camera exemption, not name-based
    for body in FUNC_SPLIT.split(src)[1:]:
        if cams and re.search(rf"\b(?:{'|'.join(cams)})\b", body):
            continue                                          # camera-bounds clamping is legitimate
        clamps = len(AXIS_CLAMP.findall(body)) + len(VEC_CLAMP.findall(body))
        snaps  = len(AXIS_SNAP.findall(body)) if IF_AXIS_CMP.search(body) else 0
        if clamps + snaps >= 2:
            issues.append(f"HD2D_BOUNDARY_COORD_WALL: {path} projects actor position with {clamps} axis clamps "
                          f"+ {snaps} conditional axis snaps; replace with CharacterBody3D + StaticBody3D colliders.")
has_input   = any(MOVE_INPUT.search(s) for _, s in gd_files)
has_physics = re.search(r"\bCharacterBody3D\b", all_gd) and re.search(r"move_and_slide\s*\(", all_gd)
has_static  = re.search(r"\bStaticBody3D\b|-colonly|-col\b|create_(?:trimesh|convex)_collision", all_code)
if has_input and not (has_physics and has_static):
    issues.append("HD2D_BOUNDARY_NO_PHYSICS_ACTOR: player movement exists without CharacterBody3D.move_and_slide + StaticBody3D world.")
```
Add a coupling warning: a function that creates ≥ 3 solid meshes (`BoxMesh|CylinderMesh|PrismMesh|load_glb*`) but no
`CollisionShape3D` / `add_diegetic_barrier` gets `HD2D_BOUNDARY_UNCOUPLED_SOLIDS` (warn, promoted to an issue under `--commercial`).

### 2.4 Mandatory runtime probe (`verifiers/godot/boundary_probe.gd`, run headless)
- Pick walkable seeds from the navmesh or a floor-ray grid at 0.5 m. Cast the actor capsule (`PhysicsDirectSpaceState3D.cast_motion`) in 16 directions out to 3 m.
- At each blocking contact: the collider's owner must have a visible `GeometryInstance3D` whose AABB contains the contact ± `r+0.05`
  and whose height is ≥ 0.25 m. If not, report `invisible_stop`.
- For each visible solid mesh inside the walkable hull with no overlapping collider, report `walkthrough_mesh`.
- Output JSON `{invisible_stops, walkthrough_meshes, exits_without_trigger}`. Any count above 0 fails the build.
  The probe is mandatory because static regex cannot prove Law 2/3. Only the probe can, and it needs no scene names.

---

## 3. Top 6 Universal `LUDUS-HARNESS v7.2` Upgrades (zero game-specific hacks)

1. **`HD2D-ENV-BOUNDARY-01` + boundary probe** (§2). *Books:* Totten, *An Architectural Approach to Level Design* (boundaries
   people can read and edges that afford movement); Hodent, *The Gamer's Brain* (signifiers: an unexplained stop breaks the player's mental model);
   Swink (collision response is part of game feel). Ship it with a positive fixture (walls with colliders) and negative fixtures
   (clamp wall, walk-through crate, gate-threshold clamp) in `test_ludus_v43_regression.py`.
2. **Move traversal surfaces from formulas to DCC-authored data (fixes a Law-1 breach in doc 22).** Doc 22 writes
   `H=3.60, B=0.02, R=0.60, W_in=3.10` into a *universal* contract, and the helper defaults `bridge_scale=1.16`. Those are
   one asset's numbers. In v7.2 the foundry exports `-col` deck and parapet colliders plus an optional `*_surface.json` heightfield sidecar.
   Runtime uses floor snap on the real collider, and a gate test compares deck-top vertices against the collider (< 5 mm).
   The "parapet containment clamp" in doc 22 §1.3 is itself a coordinate wall and is retired. *Books:* Gregory, *Game Engine Architecture* (single source of truth for asset data).
3. **Fix gate integrity first** (meta-cause in §1). (a) Route every computed signal into `issues`/`warnings`, so the L231–295 silent pass is gone. (b) Scan per file and
   per function instead of over `all_code`, which stops matches across file boundaries such as `tree…SphereMesh`. (c) Replace name-presence checks
   (`sample_bridge_surface_y`, `vfx_slash_arc`, `Roof`) with behaviour evidence: the probe output, screenshot metrics, the shader actually
   bound to a material. (d) Pin the vendored runtime: the game's `hd2d_scene_helpers.gd` header claims "LUDUS-HARNESS v7.0 Shared"
   but is a hand fork, so the gate should compare a `## ludus-runtime-sha:` stamp against `design_v2/runtime/godot/`. (e) Keep the docstring and CLI version in sync.
4. **`HD2D-LIGHT-HIER-01` — lighting budget plus a luminance gate.** Contract: exactly one shadowed key `DirectionalLight3D`, ≤ 3 shadowed
   practicals per view, all other lights unshadowed fills with a budgeted energy sum. Screenshot gate: focal-zone mean luminance ≥ 1.5×
   the outer 15% border (vignette value plan), sprite-vs-local-background value contrast ≥ 0.18 (Lab ΔL/100), and grading
   must not desaturate below 0.85 globally (grade locally with a LUT instead). Web fallback must keep the hierarchy with baked AO
   (foundry vertex colour) instead of losing SSAO and getting flat light. *Books:* Block, *The Visual Story* (contrast/affinity of tone);
   Gurney, *Color and Light* (gamut and key-light dominance).
5. **`HD2D-GROUND-02` + `HD2D-TEXEL-02` — sprite grounding and texel parity.** Contract: every actor has a contact-shadow `Decal`
   (or a shadow-only proxy), `BILLBOARD_FIXED_Y`, and `scale.y = 1/cos(|camera_pitch|)` foreshortening compensation. Static texel
   check: `1/pixel_size` vs env `tex_px * uv_repeat / mesh_extent` must agree within ±20% (computed, never whitelisted).
   *Books:* Williams, *The Animator's Survival Kit* (weight and contact); the Octopath "diorama" art-direction principle.
6. **`HD2D-DETAIL-01` + `HD2D-COMBAT-READ-01` — screenshot craft metrics.** (a) Tile-repetition autocorrelation peak on ground
   regions < 0.55, which means decal breakup is needed. (b) Silhouette breaks: top-edge direction changes ≥ 1 per 2 m of barrier run.
   (c) Prop-cluster grammar: hero / secondary / tertiary sizes 3:2:1 in each 4 m cell. (d) Combat: on impact frames the
   VFX must hold the frame's top-2% luminance, and outside impact windows it must not exceed the scene's 90th percentile. Shield and weakness glyphs must
   be world-anchored within 1.2 m of the enemy pivot. Thresholds self-calibrate from the North-Star vs empty-map delta (Law 1).
   *Books:* Gilland, *Elemental Magic* (VFX timing and value); Schell (lens of clarity).

---

## 4. Top 6 Round-6 Polish Actions — `painted-skin-chronicles`

1. **Delete `_clamp_walkable_position()` in `godot_project/scripts/world/taiyuan_market.gd` (L1526–L1586).**
   Three hand-kept literal tables (barrier builder, clamp, `_sample_surface_y`) only agree by luck. Live defects:
   - **Walk-through crates:** crate at x=-7.95 (half 0.34, rot 8° → AABB to x≈-7.57), but the clamp allows x=-7.8, so actors stand
     about 0.23 m inside it. East crate at 7.78 (rot −10° → AABB from x≈7.36), but the clamp allows 7.6, so the same thing happens.
   - **Air wall at the North gate:** the north walls leave the gap x∈[-5.05, 2.30], yet `z ≥ -7.25` stops the player
     0.4 m before the threshold with nothing visible there. Fix: put closed gate leaves with colliders there, or an `Area3D` transition at the arch.
   - **Pavilion shoulder:** `x>1.9, z<-4.6` blocks the strip x∈[1.9, 2.3], where no wall stands (the wall starts at 2.30).
   - **Non-convergent projection:** a teleported or lagging follower at (-4.9, -3.5) gets canal-snapped to x=-5.18, and then the watchtower rule
     moves it to x=-4.2, **back into the trench**.
   - **Coincidental coupling:** the rail gap z∈[-1.05, 2.65] only matches the `±1.85` parapet rule if `BRIDGE_Z≈0.80`.
   Replace all of this with `make_actor_body()` for leader and followers (followers replay the leader's breadcrumb trail through `move_and_slide`)
   and NPC capsules on `StaticBody3D`.
2. **Rebuild `_build_diegetic_perimeter_barriers` (`taiyuan_market.gd` L737–L860) and
   `_build_foreground_curb_flanks` (`taiyuan_market.gd` L689–L734)** on
   `add_diegetic_barrier()`. Wall segments, rail runs (one box collider per run, not per post), the balustrade, crates and curbs each get
   exactly one coupled body. The canal lip becomes a rail collider. Then run `boundary_probe.gd` on the market scene and on the temple road.
3. **Move geometry from `BoxMesh` into the Blender 5.1 foundry kit:** `courtyard_wall_kit.glb` (0.02 m bevels, overlapping clay-tile coping
   with a 0.12 m drip overhang, plinth chamfer, weathering vertex-colour AO, `-colonly` collider), `market_crate_cluster.glb`,
   `river_bollard_rail.glb`. Replace the peek beacon `BoxMesh` (L927–941) and the `CylinderMesh` ring with a shader sigil `Decal` plus a flame card.
4. **Lighting pass in `godot_project/scripts/core/hd2d_scene_helpers.gd` `build_hd2d_environment` (L108–L146):**
   add one moon `DirectionalLight3D` (shadows on, 2 PSSM splits, blur 1.5, about 35° elevation for long shadows). Change SSAO from radius 1.35 / intensity 1.85 to
   0.7 / 1.1. Raise saturation from 0.72 to about 0.88 and grade the cold palette through a LUT, so the sprites keep their reds (the Crimson Maiden must pop).
   Use a gradient sky in place of flat `BG_COLOR`. Pick 2–3 lanterns as shadowed hero practicals and drop the rest to fill energy. For the web build, bake AO into vertex colours.
5. **Sprite grounding in `make_pixel_sprite3d` (`hd2d_scene_helpers.gd` L203–L218):**
   add `billboard = BILLBOARD_FIXED_Y`, a contact `Decal` (radius 0.32, soft falloff, alpha 0.55), `scale.y` foreshortening
   compensation, and a footstep dust puff synced to the surface type. Check texel parity of 64.5 px/m vs `px_stone_flag` at `uv_repeat 12` and set
   ground repeats so they land within ±20%. In `enforce_matte_nearest_recursive` (L19–45), **cache duplicated materials by source RID**
   to stop per-instance material growth, and replace the `"Leaf" in resource_name` name hack with an alpha-texture check.
6. **Micro-detail and combat read:** add moss/grime `Decal`s along every wall base and canal lip, puddle decals that use the existing roughness maps,
   reed and weed cards at bollard feet, ambient dust and ember particles inside lantern pools, and a 2-octave flow on the canal water. In battle
   (the script that owns `trigger_break`): world-anchored shield-count and weakness glyphs on enemies, a 3-frame impact white-out tied
   to `vfx_impact_ring`, a rack-focus punch-in on Break, and background dimming of about 15% while a skill resolves.

---

## 5. Permanent Anti-Patterns to Block in Harness CI Gates

| ID | Anti-pattern | Detection | Severity |
|---|---|---|---|
| AP-01 | Coordinate projection walls (`clamp(p.x/z…)`, conditional axis snaps) on actors | §2.3 per-function scan | issue |
| AP-02 | Player movement without `CharacterBody3D.move_and_slide` + static world | §2.3 | issue |
| AP-03 | Stop with no visible cause / solid mesh you can walk through / exit clamp without `Area3D` | `boundary_probe.gd` JSON | issue |
| AP-04 | Visual and collider coordinates kept in parallel literal tables | uncoupled-solids warning + probe | warn→issue (`--commercial`) |
| AP-05 | One asset's constants inside a universal contract or helper default (`H=3.60`, `bridge_scale=1.16`) | doc and runtime lint: numeric defaults in `runtime/` need a `# calibrated-from:` source | issue |
| AP-06 | Gate signal computed but never reported (silent pass) | unit test: every `has_*` key must map to an issue or warning code | issue |
| AP-07 | Presence regex over concatenated files used as proof | meta-test: injecting the keyword into a comment must not flip the result | issue |
| AP-08 | Primitive `BoxMesh`/`CylinderMesh` used as final environment or VFX geometry in shipped scenes | count primitives vs `.glb` instances per scene above a calibrated ratio | warn→issue |
| AP-09 | Lighting with no key light, unbudgeted shadowed lights, global saturation < 0.85 | static plus luminance-histogram gate | issue |
| AP-10 | Floating sprites (no contact shadow, no Y-billboard), texel density mismatch > ±20% | static plus screenshot foot-contact probe | issue |
| AP-11 | Name-hack material logic (`"Leaf" in resource_name`) and unbounded `duplicate()` per instance | static scan in vendored runtime | warn |
| AP-12 | Vendored runtime drifting from harness (`ludus-runtime-sha` mismatch) | hash compare | issue |
| AP-13 | Tiled ground with no breakup (autocorrelation ≥ 0.55) / barrier runs with no silhouette breaks | screenshot metrics | warn→issue |
| AP-14 | VFX brighter than the scene outside impact windows / enemy state only shown in the 2D HUD | combat screenshot sequence | warn→issue |

**Generality check (AGENTS.md Law 1):** every rule above runs off types (`CharacterBody3D`, `StaticBody3D`, `Camera3D`),
structure (axis clamps or snaps inside a function body), physics queries, or self-calibrated screenshot statistics. None of them names a
`painted-skin` function, coordinate, or asset, so a new game with different naming is covered without changing a line.
