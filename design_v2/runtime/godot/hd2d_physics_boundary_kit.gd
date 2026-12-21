class_name HD2DPhysicsBoundaryKit
extends RefCounted
## LUDUS-HARNESS v7.2 — Universal Zero-Invisible-Walls Physics Kit (`HD2D-ENV-BOUNDARY-01`)
## Single-source-of-truth helpers coupling visible 3D geometry 1:1 with Godot StaticBody3D /
## CharacterBody3D / Area3D physics so invisible air-walls and walk-through props are impossible.

static func make_actor_body(
	body_name: String = "ActorBody",
	radius: float = 0.26,
	height: float = 1.45,
	collision_layer: int = 2,
	collision_mask: int = 1
) -> CharacterBody3D:
	## Creates a grounded CharacterBody3D + CapsuleShape3D tuned for smooth HD-2D ramps & bridges.
	var cb := CharacterBody3D.new()
	cb.name = body_name
	cb.collision_layer = collision_layer
	cb.collision_mask = collision_mask
	cb.floor_snap_length = 0.38
	cb.floor_max_angle = deg_to_rad(44.0)
	cb.floor_constant_speed = true
	cb.floor_block_on_wall = true
	cb.safe_margin = 0.015
	cb.up_direction = Vector3.UP

	var cs := CollisionShape3D.new()
	cs.name = "ActorCapsule"
	var cap := CapsuleShape3D.new()
	cap.radius = radius
	cap.height = maxf(height, radius * 2.0 + 0.1)
	cs.shape = cap
	cs.position = Vector3(0.0, cap.height * 0.5, 0.0)
	cb.add_child(cs)
	return cb


static func add_diegetic_barrier(
	parent: Node3D,
	visual: Node3D,
	collider_size: Vector3,
	xform: Transform3D,
	shape_inset: float = 0.0,
	layer: int = 1,
	collider_y_offset: float = 0.0
) -> StaticBody3D:
	## HD2D-ENV-BOUNDARY-01: ONE transform & ONE size feed BOTH visible geometry and StaticBody3D collider.
	var body := StaticBody3D.new()
	body.name = visual.name + "_BarrierBody" if not visual.name.is_empty() else "DiegeticBarrierBody"
	body.transform = xform
	body.collision_layer = layer
	body.collision_mask = 0
	body.add_to_group(&"ludus_diegetic_barrier")
	body.add_child(visual)

	var cs := CollisionShape3D.new()
	var box := BoxShape3D.new()
	box.size = Vector3(
		maxf(0.08, collider_size.x - shape_inset),
		maxf(collider_size.y, 1.35),
		maxf(0.08, collider_size.z - shape_inset)
	)
	cs.shape = box
	cs.position = Vector3(0.0, collider_y_offset + box.size.y * 0.5, 0.0)
	body.add_child(cs)
	parent.add_child(body)
	return body


static func add_walkable_floor_slab(
	parent: Node3D,
	slab_name: String,
	center: Vector3,
	width_x: float,
	depth_z: float,
	thickness: float = 0.40,
	layer: int = 1
) -> StaticBody3D:
	## Adds a flush StaticBody3D floor collider whose top face sits EXACTLY at `center.y`.
	var body := StaticBody3D.new()
	body.name = slab_name
	body.position = Vector3(center.x, center.y - thickness * 0.5, center.z)
	body.collision_layer = layer
	body.collision_mask = 0
	body.add_to_group(&"ludus_walkable_floor")

	var cs := CollisionShape3D.new()
	var box := BoxShape3D.new()
	box.size = Vector3(width_x, thickness, depth_z)
	cs.shape = box
	body.add_child(cs)
	parent.add_child(body)
	return body


static func add_npc_blocker(
	parent: Node3D,
	pos: Vector3,
	radius: float = 0.34,
	height: float = 1.60,
	layer: int = 1
) -> StaticBody3D:
	## Couples a solid capsule StaticBody3D to a standing NPC (replaces ad-hoc distance push hacks).
	var body := StaticBody3D.new()
	body.name = "NPCBlockerBody"
	body.position = pos
	body.collision_layer = layer
	body.collision_mask = 0
	body.add_to_group(&"ludus_diegetic_barrier")

	var cs := CollisionShape3D.new()
	var cyl := CylinderShape3D.new()
	cyl.radius = radius
	cyl.height = height
	cs.shape = cyl
	cs.position = Vector3(0.0, height * 0.5, 0.0)
	body.add_child(cs)
	parent.add_child(body)
	return body


static func add_zone_exit_trigger(
	parent: Node3D,
	trigger_name: String,
	center: Vector3,
	size: Vector3,
	detect_mask: int = 2
) -> Area3D:
	## Creates a physical Area3D transition trigger flush with a visible gate or road opening.
	var area := Area3D.new()
	area.name = trigger_name
	area.position = center
	area.collision_layer = 0
	area.collision_mask = detect_mask
	area.monitoring = true
	area.monitorable = false
	area.add_to_group(&"ludus_zone_exit_trigger")

	var cs := CollisionShape3D.new()
	var box := BoxShape3D.new()
	box.size = size
	cs.shape = box
	cs.position = Vector3(0.0, size.y * 0.5, 0.0)
	area.add_child(cs)
	parent.add_child(area)
	return area


static func sample_layered_floor_height(
	floors: Array,
	x: float,
	z: float,
	prev_y: float = NAN,
	step_limit: float = 0.36
) -> float:
	## LUDUS-HARNESS v8.40 (`HD2D-LAYERED-BRIDGE-TRAIL-01`):
	## Resolves continuous floor height across overlapping multi-elevation surfaces (e.g., an elevated
	## bridge deck passing directly over a ground street underpass). Prioritizes sloped ramps within
	## `step_limit` of `prev_y` at slab/ramp junctions; returns NAN if no surface covers `(x, z)`.
	var has_best_ramp: bool = false
	var best_ramp_y: float = NAN
	var best_ramp_diff: float = 1e9
	var has_best_any: bool = false
	var best_any_y: float = NAN
	var best_any_diff: float = 1e9
	var eps: float = 0.001

	for entry_v in floors:
		if typeof(entry_v) != TYPE_DICTIONARY:
			continue
		var fl: Dictionary = entry_v
		var x0: float = float(fl.get("x", 0.0))
		var z0: float = float(fl.get("z", 0.0))
		var x1: float = float(fl.get("X", 0.0))
		var z1: float = float(fl.get("Z", 0.0))
		if x < x0 - eps or x > x1 + eps or z < z0 - eps or z > z1 + eps:
			continue
		var y0: float = float(fl.get("y", 0.0))
		var axis: String = String(fl.get("axis", "")).to_lower()
		var cand_y: float = y0
		var is_ramp: bool = false
		if axis == "x":
			var span_x: float = maxf(0.0001, x1 - x0)
			var tx: float = clampf((x - x0) / span_x, 0.0, 1.0)
			cand_y = lerpf(y0, float(fl.get("end", y0)), tx)
			is_ramp = true
		elif axis == "z":
			var span_z: float = maxf(0.0001, z1 - z0)
			var tz: float = clampf((z - z0) / span_z, 0.0, 1.0)
			cand_y = lerpf(y0, float(fl.get("end", y0)), tz)
			is_ramp = true

		if is_nan(prev_y):
			if not has_best_any or cand_y < best_any_y:
				has_best_any = true
				best_any_y = cand_y
		else:
			var diff: float = absf(cand_y - prev_y)
			if diff <= step_limit + eps:
				if is_ramp and diff < best_ramp_diff:
					has_best_ramp = true
					best_ramp_diff = diff
					best_ramp_y = cand_y
				if diff < best_any_diff:
					has_best_any = true
					best_any_diff = diff
					best_any_y = cand_y

	if has_best_ramp:
		return best_ramp_y
	return best_any_y if has_best_any else NAN


static func sample_polyline_3d_trail(
	breadcrumbs: Array[Vector3],
	target_arc_dist: float
) -> Dictionary:
	## Samples a party follower's position & XZ tangent at exact 3D arc-length `target_arc_dist`
	## behind `breadcrumbs[0]`, preserving true per-point `Y` elevation on stairs, ramps & bridges.
	if breadcrumbs.is_empty():
		return {"position": Vector3.ZERO, "tangent_xz": Vector2(0.0, 1.0)}
	if breadcrumbs.size() == 1 or target_arc_dist <= 0.0:
		return {"position": breadcrumbs[0], "tangent_xz": Vector2(0.0, 1.0)}

	var accum: float = 0.0
	for i in range(breadcrumbs.size() - 1):
		var p0: Vector3 = breadcrumbs[i]
		var p1: Vector3 = breadcrumbs[i + 1]
		var seg: Vector3 = p1 - p0
		var seg_len: float = seg.length()
		if seg_len < 0.0001:
			continue
		if accum + seg_len >= target_arc_dist:
			var frac: float = clampf((target_arc_dist - accum) / seg_len, 0.0, 1.0)
			var pos: Vector3 = p0.lerp(p1, frac)
			var fwd := Vector2(p0.x - p1.x, p0.z - p1.z)
			if fwd.length_squared() < 0.00001:
				fwd = Vector2(0.0, 1.0)
			else:
				fwd = fwd.normalized()
			return {"position": pos, "tangent_xz": fwd}
		accum += seg_len

	var last_i: int = breadcrumbs.size() - 1
	var tail_fwd := Vector2(
		breadcrumbs[last_i - 1].x - breadcrumbs[last_i].x,
		breadcrumbs[last_i - 1].z - breadcrumbs[last_i].z
	)
	if tail_fwd.length_squared() < 0.00001:
		tail_fwd = Vector2(0.0, 1.0)
	else:
		tail_fwd = tail_fwd.normalized()
	return {"position": breadcrumbs[last_i], "tangent_xz": tail_fwd}


static func add_over_under_arch_bridge(
	parent: Node3D,
	bridge_name: String,
	center: Vector3,
	span_length: float,
	deck_width: float,
	deck_height: float = 2.65,
	ramp_length: float = 3.2,
	underpass_clear_width: float = 2.8,
	span_along_x: bool = true,
	layer: int = 1
) -> Node3D:
	## Builds a 1-call universal over/under-walkable arch bridge collider rig:
	##   - Elevated flat deck slab (`deck_height >= 2.4m` recommended for 1.86m capsule headroom)
	##   - Left & right sloped approach ramps (exact hypotenuse + pitch angle)
	##   - Waist-high deck parapet guardrails (`0.85m` tall) preventing accidental falls
	##   - Split left/right abutment piers framing a clear central underpass (`underpass_clear_width`)
	var root := Node3D.new()
	root.name = bridge_name
	root.position = center
	if not span_along_x:
		root.rotation.y = PI * 0.5
	parent.add_child(root)

	var deck_thick: float = 0.28
	var safe_span: float = maxf(underpass_clear_width + 1.2, span_length)
	var half_span: float = safe_span * 0.5
	var eff_height: float = maxf(2.4, deck_height)
	var eff_ramp: float = maxf(1.5, ramp_length)

	# 1. Elevated bridge deck slab (top face exactly at local y = eff_height)
	add_walkable_floor_slab(root, bridge_name + "_Deck", Vector3(0.0, eff_height, 0.0), safe_span, deck_width, deck_thick, layer)

	# 2. Left & right sloped approach ramps meeting ground (y = 0) and deck (y = eff_height)
	var ramp_diag: float = sqrt(eff_ramp * eff_ramp + eff_height * eff_height)
	var ramp_angle: float = atan2(eff_height, eff_ramp)
	for side_sign in [-1.0, 1.0]:
		var ramp_body := StaticBody3D.new()
		ramp_body.name = bridge_name + ("_RampL" if side_sign < 0.0 else "_RampR")
		ramp_body.collision_layer = layer
		ramp_body.collision_mask = 0
		ramp_body.add_to_group(&"ludus_walkable_floor")
		var mid_x: float = side_sign * (half_span + eff_ramp * 0.5)
		var mid_y: float = eff_height * 0.5
		ramp_body.position = Vector3(mid_x, mid_y, 0.0)
		# Positive side slopes down toward +X (rotation.z = -ramp_angle), negative side slopes up toward +X (+ramp_angle).
		ramp_body.rotation.z = -ramp_angle if side_sign > 0.0 else ramp_angle
		var rcs := CollisionShape3D.new()
		var rbox := BoxShape3D.new()
		rbox.size = Vector3(ramp_diag + 0.12, deck_thick, deck_width)
		rcs.shape = rbox
		rcs.position = Vector3(0.0, -deck_thick * 0.5, 0.0)
		ramp_body.add_child(rcs)
		root.add_child(ramp_body)

	# 3. Elevated deck side parapet guardrails (aligned strictly above deck so underpass stays clear!)
	var rail_h: float = 0.90
	var rail_t: float = 0.22
	for z_sign in [-1.0, 1.0]:
		var rail_body := StaticBody3D.new()
		rail_body.name = bridge_name + ("_ParapetN" if z_sign < 0.0 else "_ParapetS")
		rail_body.collision_layer = layer
		rail_body.collision_mask = 0
		rail_body.add_to_group(&"ludus_diegetic_barrier")
		rail_body.position = Vector3(0.0, eff_height + rail_h * 0.5, z_sign * (deck_width * 0.5 + rail_t * 0.5))
		var pcs := CollisionShape3D.new()
		var pbox := BoxShape3D.new()
		pbox.size = Vector3(safe_span, rail_h, rail_t)
		pcs.shape = pbox
		rail_body.add_child(pcs)
		root.add_child(rail_body)

	# 4. Split abutment piers leaving a full `underpass_clear_width` x `(eff_height - deck_thick)` archway
	var pier_w: float = maxf(0.45, (safe_span - underpass_clear_width) * 0.5)
	var pier_h: float = maxf(1.8, eff_height - deck_thick)
	for side_sign in [-1.0, 1.0]:
		var pier_body := StaticBody3D.new()
		pier_body.name = bridge_name + ("_PierL" if side_sign < 0.0 else "_PierR")
		pier_body.collision_layer = layer
		pier_body.collision_mask = 0
		pier_body.add_to_group(&"ludus_diegetic_barrier")
		pier_body.position = Vector3(side_sign * (underpass_clear_width * 0.5 + pier_w * 0.5), pier_h * 0.5, 0.0)
		var acs := CollisionShape3D.new()
		var abox := BoxShape3D.new()
		abox.size = Vector3(pier_w, pier_h, deck_width)
		acs.shape = abox
		pier_body.add_child(acs)
		root.add_child(pier_body)

	return root
