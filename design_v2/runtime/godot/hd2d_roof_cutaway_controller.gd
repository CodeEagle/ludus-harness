class_name HD2DRoofCutawayController
extends Node3D
## LUDUS-HARNESS v8.14 — Universal Architectural Roof & Front-Wall Dollhouse Cutaway Controller
## (`HD2D-ROOF-CUTAWAY-01` / `HD2D-ROOM-FRONT-CUTAWAY-01`)
## Dissolves BOTH roofs AND camera-facing front walls/windows/porch facades via stationary opaque-pass
## IGN stipple shader when the player enters a building — revealing a clear 3-walled dollhouse interior
## while keeping foundation plinths, rear/side walls, and doorway `StaticBody3D` colliders 100% intact!

const ROOF_CUTAWAY_SHADER := "res://shaders/hd2d_roof_cutaway.gdshader"

@export var open_duration_sec: float = 0.36
@export var close_duration_sec: float = 0.42
@export var edge_rim_color: Color = Color(1.0, 0.82, 0.46)

var _zones: Array[Dictionary] = []


func _is_mobile_runtime() -> bool:
	var gs := get_node_or_null("/root/GameState") if is_inside_tree() else null
	if gs != null and "is_mobile_web" in gs:
		return bool(gs.get("is_mobile_web"))
	return OS.has_feature("web_android") or OS.has_feature("web_ios") or OS.has_feature("mobile") or OS.has_feature("android") or OS.has_feature("ios")


func register_roof(
	roof_root: Node3D,
	trigger_aabb: AABB,
	eave_world_z: float,
	cutaway_radius: float = 5.4,
	exit_margin: float = 0.55
) -> void:
	if roof_root == null:
		return
	var sh := ResourceLoader.load(ROOF_CUTAWAY_SHADER) as Shader
	if sh == null:
		push_warning("HD2DRoofCutawayController: shader missing at " + ROOF_CUTAWAY_SHADER)
		return

	var is_mob := _is_mobile_runtime()
	var mat_cache: Dictionary = {}
	var zone_mats: Array[ShaderMaterial] = []
	var zone_meshes: Array[MeshInstance3D] = []
	_convert_subtree(roof_root, sh, eave_world_z, cutaway_radius, is_mob, mat_cache, zone_mats, zone_meshes)

	_zones.append({
		"root": roof_root,
		"is_whole_building": false,
		"aabb": trigger_aabb,
		"exit_aabb": trigger_aabb.grow(exit_margin),
		"mats": zone_mats,
		"meshes": zone_meshes,
		"extra_nodes": [],
		"open_dur": open_duration_sec,
		"active": false,
		"progress": 0.0,
		"focus": trigger_aabb.get_center(),
	})


func register_building_cutaway(
	building_root: Node3D,
	trigger_aabb: AABB,
	front_local_z_min: float = 1.15,
	plinth_local_y_max: float = 0.68,
	eave_world_z: float = 0.0,
	cutaway_radius: float = 6.4,
	dissolve_duration: float = 0.44,
	extra_fade_nodes: Array[Node3D] = [],
	exit_margin: float = 0.55
) -> void:
	## Registers BOTH the roof subtree AND camera-facing front facade meshes (`local z > front_local_z_min`
	## above the floor plinth `local y > plinth_local_y_max`, plus upper eave beams `local y > 2.95`),
	## preserving rear/side walls, stone foundation steps, and front doorway `StaticBody3D` colliders!
	if building_root == null:
		return
	var sh := ResourceLoader.load(ROOF_CUTAWAY_SHADER) as Shader
	if sh == null:
		push_warning("HD2DRoofCutawayController: shader missing at " + ROOF_CUTAWAY_SHADER)
		return

	var is_mob := _is_mobile_runtime()
	var mat_cache: Dictionary = {}
	var zone_mats: Array[ShaderMaterial] = []
	var zone_meshes: Array[MeshInstance3D] = []
	var inv_root := building_root.global_transform.affine_inverse()
	_collect_building_cutaway_meshes(
		building_root,
		inv_root,
		false,
		front_local_z_min,
		plinth_local_y_max,
		sh,
		eave_world_z,
		cutaway_radius,
		is_mob,
		mat_cache,
		zone_mats,
		zone_meshes
	)

	var extras_copy: Array[Node3D] = []
	for nd in extra_fade_nodes:
		if is_instance_valid(nd):
			extras_copy.append(nd)

	_zones.append({
		"root": building_root,
		"is_whole_building": true,
		"aabb": trigger_aabb,
		"exit_aabb": trigger_aabb.grow(exit_margin),
		"mats": zone_mats,
		"meshes": zone_meshes,
		"extra_nodes": extras_copy,
		"open_dur": maxf(0.14, dissolve_duration),
		"active": false,
		"progress": 0.0,
		"focus": trigger_aabb.get_center(),
	})


func _collect_building_cutaway_meshes(
	node: Node,
	inv_root: Transform3D,
	under_roof: bool,
	front_local_z_min: float,
	plinth_local_y_max: float,
	sh: Shader,
	eave_world_z: float,
	cutaway_radius: float,
	is_mob: bool,
	mat_cache: Dictionary,
	out_mats: Array[ShaderMaterial],
	out_meshes: Array[MeshInstance3D]
) -> void:
	var now_roof := under_roof or String(node.name).begins_with("Roof")
	if node is MeshInstance3D:
		var mi := node as MeshInstance3D
		if mi.mesh != null:
			var include_mesh := now_roof
			if not include_mesh:
				var local_xform := inv_root * mi.global_transform
				var local_center := local_xform * mi.mesh.get_aabb().get_center()
				if local_center.y > plinth_local_y_max and (local_center.z > front_local_z_min or local_center.y > 2.95):
					include_mesh = true
			if include_mesh:
				_apply_cutaway_shader_to_mesh(mi, sh, eave_world_z, cutaway_radius, is_mob, mat_cache, out_mats)
				out_meshes.append(mi)
	for ch in node.get_children():
		_collect_building_cutaway_meshes(
			ch, inv_root, now_roof, front_local_z_min, plinth_local_y_max,
			sh, eave_world_z, cutaway_radius, is_mob, mat_cache, out_mats, out_meshes
		)


func _convert_subtree(
	node: Node,
	sh: Shader,
	eave_world_z: float,
	cutaway_radius: float,
	is_mob: bool,
	mat_cache: Dictionary,
	out_mats: Array[ShaderMaterial],
	out_meshes: Array[MeshInstance3D]
) -> void:
	if node is MeshInstance3D:
		var mi := node as MeshInstance3D
		if mi.mesh != null:
			_apply_cutaway_shader_to_mesh(mi, sh, eave_world_z, cutaway_radius, is_mob, mat_cache, out_mats)
			out_meshes.append(mi)
	for ch in node.get_children():
		_convert_subtree(ch, sh, eave_world_z, cutaway_radius, is_mob, mat_cache, out_mats, out_meshes)


func _apply_cutaway_shader_to_mesh(
	mi: MeshInstance3D,
	sh: Shader,
	eave_world_z: float,
	cutaway_radius: float,
	is_mob: bool,
	mat_cache: Dictionary,
	out_mats: Array[ShaderMaterial]
) -> void:
	for surf_idx in range(mi.mesh.get_surface_count()):
		var src_mat := mi.get_active_material(surf_idx)
		if src_mat is StandardMaterial3D:
			var std := src_mat as StandardMaterial3D
			var rid := std.get_rid()
			if not mat_cache.has(rid):
				var smat := ShaderMaterial.new()
				smat.shader = sh
				smat.set_shader_parameter("albedo_tint", std.albedo_color)
				if std.albedo_texture != null:
					smat.set_shader_parameter("albedo_tex", std.albedo_texture)
					smat.set_shader_parameter("has_albedo_tex", true)
				else:
					smat.set_shader_parameter("has_albedo_tex", false)
				if (not is_mob) and std.normal_enabled and std.normal_texture != null:
					smat.set_shader_parameter("normal_tex", std.normal_texture)
					smat.set_shader_parameter("has_normal_tex", true)
					smat.set_shader_parameter("normal_scale", minf(std.normal_scale, 0.42))
				else:
					smat.set_shader_parameter("has_normal_tex", false)
				if (not is_mob) and std.roughness_texture != null:
					smat.set_shader_parameter("roughness_tex", std.roughness_texture)
					smat.set_shader_parameter("has_roughness_tex", true)
				else:
					smat.set_shader_parameter("has_roughness_tex", false)
				smat.set_shader_parameter("base_roughness", maxf(0.92, std.roughness))
				smat.set_shader_parameter("base_specular", minf(std.metallic_specular, 0.14))
				smat.set_shader_parameter("cutaway_amount", 0.0)
				smat.set_shader_parameter("eave_world_z", eave_world_z)
				smat.set_shader_parameter("cutaway_radius", cutaway_radius)
				smat.set_shader_parameter("edge_rim_color", Vector3(edge_rim_color.r, edge_rim_color.g, edge_rim_color.b))
				if std.emission_enabled:
					var ec := std.emission
					smat.set_shader_parameter("base_emission", Vector3(ec.r, ec.g, ec.b))
					smat.set_shader_parameter("base_emission_energy", clampf(std.emission_energy_multiplier, 0.4, 3.2))
				else:
					smat.set_shader_parameter("base_emission", Vector3.ZERO)
					smat.set_shader_parameter("base_emission_energy", 0.0)
				smat.set_shader_parameter("night_lamp_factor", 1.0)
				mat_cache[rid] = smat
				out_mats.append(smat)
			mi.set_surface_override_material(surf_idx, mat_cache[rid])


func _has_physics_child(node: Node) -> bool:
	for ch in node.get_children():
		if ch is CollisionObject3D:
			return true
	return false


func get_zone_cutaway_amount(index: int) -> float:
	if index < 0 or index >= _zones.size():
		return 0.0
	var p := float(_zones[index]["progress"])
	return p * p * (3.0 - 2.0 * p)


func get_zone_mesh_count(index: int = 0) -> int:
	if index < 0 or index >= _zones.size():
		return 0
	return (_zones[index]["meshes"] as Array).size()


func update_actor(actor_world_pos: Vector3, delta: float, weather_ctrl: Node = null) -> void:
	var w_wet := 0.0
	var w_snow := 0.0
	var w_flash := 0.0
	var w_night := 1.0
	if weather_ctrl != null:
		w_wet = float(weather_ctrl.get("weather_wet"))
		w_snow = float(weather_ctrl.get("weather_snow"))
		w_flash = float(weather_ctrl.get("lightning_flash_strength"))
		var nl = weather_ctrl.get("night_lamp_factor")
		if nl != null:
			w_night = float(nl)

	var probe := Vector3(actor_world_pos.x, actor_world_pos.y + 0.65, actor_world_pos.z)
	for z in _zones:
		var root: Node3D = z["root"]
		if not is_instance_valid(root):
			continue
		var is_active: bool = bool(z["active"])
		if not is_active:
			if (z["aabb"] as AABB).has_point(probe):
				is_active = true
		else:
			if not (z["exit_aabb"] as AABB).has_point(probe):
				is_active = false
		z["active"] = is_active

		var cur_p: float = float(z["progress"])
		var target_p := 1.0 if is_active else 0.0
		var dur := maxf(0.12, float(z.get("open_dur", open_duration_sec)) if is_active else close_duration_sec)
		cur_p = move_toward(cur_p, target_p, delta / dur)
		z["progress"] = cur_p

		# Smoothstep ease-in-out curve for silky organic roof + front-wall reveal/close
		var smooth_t := cur_p * cur_p * (3.0 - 2.0 * cur_p)
		if is_active or cur_p > 0.01:
			var prev_focus: Vector3 = z["focus"]
			z["focus"] = prev_focus.lerp(actor_world_pos, minf(1.0, delta * 9.0))

		if bool(z.get("is_whole_building", false)):
			# Never hide building_root (rear/side walls & plinth stay solid!).
			# Toggle draw calls per cutaway mesh while keeping physics-parent meshes active for doorways.
			for mi_v in z["meshes"]:
				var mi := mi_v as MeshInstance3D
				if is_instance_valid(mi):
					mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF if smooth_t > 0.45 else GeometryInstance3D.SHADOW_CASTING_SETTING_ON
					if not _has_physics_child(mi):
						mi.visible = smooth_t < 0.998
					else:
						mi.visible = true
		else:
			root.visible = smooth_t < 0.998

		for extra_v in z.get("extra_nodes", []):
			if not is_instance_valid(extra_v):
				continue
			if extra_v is Label3D:
				var lb := extra_v as Label3D
				lb.modulate.a = clampf(1.0 - smooth_t * 1.15, 0.0, 1.0)
				lb.outline_modulate.a = clampf(1.0 - smooth_t * 1.15, 0.0, 1.0)
				lb.visible = smooth_t < 0.92
			elif extra_v is Node3D:
				(extra_v as Node3D).visible = smooth_t < 0.55

		var focus_v: Vector3 = z["focus"]
		for smat in z["mats"]:
			(smat as ShaderMaterial).set_shader_parameter("cutaway_amount", smooth_t)
			(smat as ShaderMaterial).set_shader_parameter("focus_world_pos", focus_v)
			(smat as ShaderMaterial).set_shader_parameter("weather_wet", w_wet)
			(smat as ShaderMaterial).set_shader_parameter("weather_snow", w_snow)
			(smat as ShaderMaterial).set_shader_parameter("lightning_flash", w_flash)
			(smat as ShaderMaterial).set_shader_parameter("night_lamp_factor", w_night)
