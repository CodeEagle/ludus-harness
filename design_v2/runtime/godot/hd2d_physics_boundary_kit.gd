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
