class_name HD2DRoofCutawayController
extends Node3D
## LUDUS-HARNESS v8.11 — Universal Architectural Roof Cutaway Controller (`HD2D-ROOF-CUTAWAY-01`)
## Replaces jarring cartoon `scale -> 0.01` roof shrinking with a stationary opaque-pass shader dissolve:
##   - Zero vertex movement / zero scale pop / zero multi-mesh alpha-sorting glitches in WebGL2
##   - Hysteresis AABB trigger prevents threshold flickering
##   - Radial + front-eave-to-ridge IGN pixel-stipple wipe with warm cross-section wavefront rim
##   - Synchronizes live rain wetness, winter snow accumulation, and lightning flash with HD2DWeatherController

const ROOF_CUTAWAY_SHADER := "res://shaders/hd2d_roof_cutaway.gdshader"

@export var open_duration_sec: float = 0.38
@export var close_duration_sec: float = 0.42
@export var edge_rim_color: Color = Color(1.0, 0.82, 0.46)

var _zones: Array[Dictionary] = []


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

	var is_mob := has_node("/root/GameState") and bool(get_node("/root/GameState").get("is_mobile_web"))
	var mat_cache: Dictionary = {}
	var zone_mats: Array[ShaderMaterial] = []
	_convert_subtree(roof_root, sh, eave_world_z, cutaway_radius, is_mob, mat_cache, zone_mats)

	_zones.append({
		"root": roof_root,
		"aabb": trigger_aabb,
		"exit_aabb": trigger_aabb.grow(exit_margin),
		"mats": zone_mats,
		"active": false,
		"progress": 0.0,
		"focus": trigger_aabb.get_center(),
	})


func _convert_subtree(
	node: Node,
	sh: Shader,
	eave_world_z: float,
	cutaway_radius: float,
	is_mob: bool,
	mat_cache: Dictionary,
	out_mats: Array[ShaderMaterial]
) -> void:
	if node is MeshInstance3D:
		var mi := node as MeshInstance3D
		if mi.mesh != null:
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
						mat_cache[rid] = smat
						out_mats.append(smat)
					mi.set_surface_override_material(surf_idx, mat_cache[rid])
	for ch in node.get_children():
		_convert_subtree(ch, sh, eave_world_z, cutaway_radius, is_mob, mat_cache, out_mats)


func get_zone_cutaway_amount(index: int) -> float:
	if index < 0 or index >= _zones.size():
		return 0.0
	var p := float(_zones[index]["progress"])
	return p * p * (3.0 - 2.0 * p)


func update_actor(actor_world_pos: Vector3, delta: float, weather_ctrl: Node = null) -> void:
	var w_wet := 0.0
	var w_snow := 0.0
	var w_flash := 0.0
	if weather_ctrl != null:
		w_wet = float(weather_ctrl.get("weather_wet"))
		w_snow = float(weather_ctrl.get("weather_snow"))
		w_flash = float(weather_ctrl.get("lightning_flash_strength"))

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
		var dur := maxf(0.12, open_duration_sec if is_active else close_duration_sec)
		cur_p = move_toward(cur_p, target_p, delta / dur)
		z["progress"] = cur_p

		# Smoothstep ease-in-out curve for silky organic roof reveal/close
		var smooth_t := cur_p * cur_p * (3.0 - 2.0 * cur_p)
		if is_active or cur_p > 0.01:
			var prev_focus: Vector3 = z["focus"]
			z["focus"] = prev_focus.lerp(actor_world_pos, minf(1.0, delta * 9.0))

		# Save draw calls when completely hidden; immediately re-enable the instant closing starts
		root.visible = smooth_t < 0.998
		var focus_v: Vector3 = z["focus"]
		for smat in z["mats"]:
			(smat as ShaderMaterial).set_shader_parameter("cutaway_amount", smooth_t)
			(smat as ShaderMaterial).set_shader_parameter("focus_world_pos", focus_v)
			(smat as ShaderMaterial).set_shader_parameter("weather_wet", w_wet)
			(smat as ShaderMaterial).set_shader_parameter("weather_snow", w_snow)
			(smat as ShaderMaterial).set_shader_parameter("lightning_flash", w_flash)
