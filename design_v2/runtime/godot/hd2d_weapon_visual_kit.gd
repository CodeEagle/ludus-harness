class_name HD2DWeaponVisualKit
extends Node3D
## Generic HD-2D 3D combat weapon choreography kit:
## - 8-point hilt/tip charge glints + orbiting elemental talisman slip fans (`spawn_weapon_windup_glint`)
## - Stylized 3D pixel-crisp melee weapon constructs whipping through a 145-degree arc with a curved
##   `vfx_energy_beam.gdshader` ribbon trail (`spawn_melee_weapon_swing`)
## - Intersecting X-crescent finisher energy ribbons (`spawn_finisher_cross_cleave`)
## Headless-safe, spawns zero dynamic 3D lights (WebGL2 8-light safe), and strictly caps additive alpha.

const ENERGY_BEAM_SHADER_PATH := "res://shaders/vfx_energy_beam.gdshader"
const WEAPON_MANIFEST_SCRIPT_PATH := "res://scripts/hd2d_weapon_arsenal_manifest.gd"
const MAX_PEAK_ALPHA := 0.50

@export var use_glb_weapon_meshes: bool = true

static var _glb_scene_cache: Dictionary = {}
static var _manifest_script: Script = null
static var _manifest_checked: bool = false

var last_mounted_glb_path: String = ""


static func _get_manifest_script() -> Script:
	if not _manifest_checked:
		_manifest_checked = true
		if ResourceLoader.exists(WEAPON_MANIFEST_SCRIPT_PATH):
			_manifest_script = ResourceLoader.load(WEAPON_MANIFEST_SCRIPT_PATH) as Script
	return _manifest_script


static func resolve_glb_weapon_path(weapon_kind: String, explicit_model_path: String = "") -> String:
	if not explicit_model_path.is_empty() and ResourceLoader.exists(explicit_model_path):
		return explicit_model_path
	var manifest := _get_manifest_script()
	if manifest == null:
		return ""
	var p := ""
	if manifest.has_method("resolve_weapon_path"):
		p = String(manifest.call("resolve_weapon_path", weapon_kind, weapon_kind, weapon_kind))
	elif manifest.has_method("get_model_path_by_type"):
		p = String(manifest.call("get_model_path_by_type", weapon_kind))
	if not p.is_empty() and ResourceLoader.exists(p):
		return p
	return ""


static func _load_cached_glb_scene(glb_path: String) -> PackedScene:
	if glb_path.is_empty():
		return null
	if _glb_scene_cache.has(glb_path):
		return _glb_scene_cache[glb_path] as PackedScene
	if not ResourceLoader.exists(glb_path):
		return null
	var scene := ResourceLoader.load(glb_path) as PackedScene
	if scene != null:
		_glb_scene_cache[glb_path] = scene
	return scene


static func _disable_shadows_recursive(node: Node) -> void:
	if node is GeometryInstance3D:
		(node as GeometryInstance3D).cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	for ch in node.get_children():
		_disable_shadows_recursive(ch)


func _try_mount_glb_weapon(
	arm_pivot: Node3D,
	kind: String,
	dir_x: float,
	sc: float,
	aura_col: Color,
	out_mats: Array[StandardMaterial3D],
	explicit_model_path: String = ""
) -> bool:
	last_mounted_glb_path = ""
	if not use_glb_weapon_meshes:
		return false
	if kind == "claw" or kind == "void" or kind == "dark":
		if explicit_model_path.is_empty():
			return false
	var glb_path := resolve_glb_weapon_path(kind, explicit_model_path)
	if glb_path.is_empty():
		return false
	var scene := _load_cached_glb_scene(glb_path)
	if scene == null:
		return false
	var inst := scene.instantiate() as Node3D
	if inst == null:
		return false
	inst.name = "MountedWeaponGLB"
	_disable_shadows_recursive(inst)
	# Weapons are authored upright along +Y in glTF; tilt horizontally along swing arm direction dir_x
	inst.rotation_degrees = Vector3(0.0, 0.0, 90.0 if dir_x < 0.0 else -90.0)
	inst.position = Vector3(dir_x * 0.34 * sc, 0.0, 0.0)
	inst.scale = Vector3.ONE * (1.08 * sc)
	arm_pivot.add_child(inst)
	var edge_glow := _make_additive_mat(aura_col, 0.42, 5)
	out_mats.append(edge_glow)
	var aura_quad := _make_quad_mesh_instance(Vector2(1.12 * sc, 0.22 * sc), edge_glow, 5)
	aura_quad.position = Vector3(dir_x * 0.86 * sc, 0.0, 0.03)
	arm_pivot.add_child(aura_quad)
	last_mounted_glb_path = glb_path
	return true


func spawn_weapon_windup_glint(
	actor_pos: Vector3,
	weapon_kind: String = "sword",
	facing_x: float = -1.0,
	dur: float = 0.14
) -> void:
	if not is_inside_tree():
		return
	var safe_dur := clampf(dur, 0.05, 1.20)
	var dir_x := -1.0 if facing_x < 0.0 else 1.0
	var kind := weapon_kind.strip_edges().to_lower()
	var pal := _weapon_palette(kind)
	var core_col: Color = pal["core"]
	var aura_col: Color = pal["aura"]
	var accent_col: Color = pal["accent"]

	# 8-point crisp hilt/tip charge glint
	var glint_root := Node3D.new()
	glint_root.name = "WeaponWindupGlint"
	glint_root.position = actor_pos + Vector3(dir_x * 0.35, 1.15, 0.24)
	glint_root.scale = Vector3.ONE * 0.18
	add_child(glint_root)

	var core_mat := _make_additive_mat(core_col, 0.48, 5)
	var aura_mat := _make_additive_mat(aura_col, 0.42, 4)

	# 4 intersecting slender star spikes (0, 90, 45, -45 deg) = crisp 8-point glint
	var primary_angles: Array[float] = [0.0, 90.0]
	for ang_deg in primary_angles:
		var spike := _make_quad_mesh_instance(Vector2(0.96, 0.078), core_mat, 5)
		spike.rotation_degrees = Vector3(0.0, 0.0, ang_deg)
		glint_root.add_child(spike)
		var glow := _make_quad_mesh_instance(Vector2(1.12, 0.14), aura_mat, 4)
		glow.rotation_degrees = Vector3(0.0, 0.0, ang_deg)
		glint_root.add_child(glow)

	var diag_angles: Array[float] = [45.0, -45.0]
	for ang_deg in diag_angles:
		var spike := _make_quad_mesh_instance(Vector2(0.62, 0.052), aura_mat, 5)
		spike.rotation_degrees = Vector3(0.0, 0.0, ang_deg)
		glint_root.add_child(spike)

	var core_diamond := _make_quad_mesh_instance(Vector2(0.18, 0.18), core_mat, 5)
	core_diamond.rotation_degrees = Vector3(0.0, 0.0, 45.0)
	glint_root.add_child(core_diamond)

	var tw := create_tween().set_parallel(true)
	var rise_t := safe_dur * 0.32
	var fall_t := maxf(0.04, safe_dur - rise_t)
	tw.tween_property(glint_root, "scale", Vector3.ONE * 1.18, rise_t).set_ease(Tween.EASE_OUT).set_trans(Tween.TRANS_BACK)
	tw.tween_property(glint_root, "rotation_degrees:z", dir_x * 42.0, safe_dur).set_ease(Tween.EASE_OUT).set_trans(Tween.TRANS_CUBIC)
	tw.tween_property(glint_root, "scale", Vector3.ONE * 0.06, fall_t).set_delay(rise_t).set_ease(Tween.EASE_IN).set_trans(Tween.TRANS_QUAD)
	tw.tween_property(core_mat, "albedo_color:a", 0.0, fall_t).set_delay(rise_t).set_ease(Tween.EASE_IN)
	tw.tween_property(aura_mat, "albedo_color:a", 0.0, fall_t).set_delay(rise_t).set_ease(Tween.EASE_IN)
	tw.chain().tween_callback(func() -> void:
		if is_instance_valid(glint_root):
			glint_root.queue_free()
	)

	# Fan out 4 orbiting glowing golden/elemental talisman slips for caster/elemental skills
	if _is_talisman_fan_kind(kind):
		_spawn_orbiting_talisman_fan(actor_pos, dir_x, core_col, aura_col, accent_col, safe_dur * 1.18)


func spawn_melee_weapon_swing(
	pivot_pos: Vector3,
	weapon_kind: String = "sword",
	facing_x: float = -1.0,
	slash_angle_deg: float = -32.0,
	scale_mul: float = 1.0,
	dur: float = 0.18,
	model_path: String = ""
) -> void:
	if not is_inside_tree():
		return
	var safe_dur := clampf(dur, 0.06, 1.00)
	var sc := clampf(scale_mul, 0.55, 1.65)
	var dir_x := -1.0 if facing_x < 0.0 else 1.0
	var kind := weapon_kind.strip_edges().to_lower()
	var pal := _weapon_palette(kind)
	var core_col: Color = pal["core"]
	var aura_col: Color = pal["aura"]
	var accent_col: Color = pal["accent"]
	var beam_mode: float = float(pal["beam_mode"])

	var swing_root := Node3D.new()
	swing_root.name = "MeleeWeaponSwing"
	swing_root.position = pivot_pos + Vector3(dir_x * 0.36, 1.08, 0.22)
	# Subtle 3D perspective pitch/yaw so the 145-degree arc reads crisply in HD-2D depth
	swing_root.rotation_degrees = Vector3(-14.0, dir_x * 12.0, 0.0)
	add_child(swing_root)

	# Sweep 145 degrees from raised windup through strike centerline to low follow-through
	var start_deg := slash_angle_deg - 72.5 if dir_x < 0.0 else slash_angle_deg + 72.5
	var end_deg := slash_angle_deg + 72.5 if dir_x < 0.0 else slash_angle_deg - 72.5

	var arm_pivot := Node3D.new()
	arm_pivot.name = "WeaponArmPivot"
	arm_pivot.rotation_degrees = Vector3(0.0, 0.0, start_deg)
	swing_root.add_child(arm_pivot)

	var weapon_mats: Array[StandardMaterial3D] = []
	var mounted_glb := _try_mount_glb_weapon(arm_pivot, kind, dir_x, sc, aura_col, weapon_mats, model_path)
	if not mounted_glb:
		_build_weapon_construct(arm_pivot, kind, dir_x, sc, core_col, aura_col, accent_col, weapon_mats)

	# Curved 145-degree ribbon trail using vfx_energy_beam.gdshader
	var r_inner := 0.56 * sc
	var r_outer := 1.54 * sc
	if kind == "claw" or kind == "void" or kind == "dark":
		r_inner = 0.42 * sc
		r_outer = 1.44 * sc
	elif kind == "staff" or kind == "brush":
		r_inner = 0.70 * sc
		r_outer = 1.64 * sc

	var ribbon_mesh := _build_curved_arc_ribbon_mesh(start_deg, end_deg, dir_x, r_inner, r_outer, 16)
	var ribbon_mat := _make_beam_material(core_col, aura_col, beam_mode, 0.48, 8.5, 4)
	var ribbon_mi := MeshInstance3D.new()
	ribbon_mi.name = "WeaponEnergyRibbon"
	ribbon_mi.mesh = ribbon_mesh
	ribbon_mi.material_override = ribbon_mat
	ribbon_mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	ribbon_mi.position = Vector3(0.0, 0.0, 0.03)
	swing_root.add_child(ribbon_mi)

	var tw := create_tween().set_parallel(true)
	tw.tween_property(arm_pivot, "rotation_degrees:z", end_deg, safe_dur).set_ease(Tween.EASE_OUT).set_trans(Tween.TRANS_EXPO)
	tw.tween_property(arm_pivot, "scale", Vector3.ONE * 1.08, safe_dur * 0.35).set_ease(Tween.EASE_OUT)
	tw.tween_property(arm_pivot, "scale", Vector3.ONE * 0.86, safe_dur * 0.45).set_delay(safe_dur * 0.65).set_ease(Tween.EASE_IN)

	var fade_delay := safe_dur * 0.62
	var fade_dur := safe_dur * 0.52
	for wm in weapon_mats:
		tw.tween_property(wm, "albedo_color:a", 0.0, fade_dur).set_delay(fade_delay).set_ease(Tween.EASE_IN)

	var ribbon_dur := safe_dur * 1.38
	if ribbon_mat is ShaderMaterial:
		var sm := ribbon_mat as ShaderMaterial
		tw.tween_method(func(v: float) -> void:
			if is_instance_valid(sm):
				sm.set_shader_parameter("progress", v)
		, 0.02, 1.0, ribbon_dur).set_ease(Tween.EASE_OUT).set_trans(Tween.TRANS_CUBIC)
	elif ribbon_mat is StandardMaterial3D:
		var std_m := ribbon_mat as StandardMaterial3D
		tw.tween_property(std_m, "albedo_color:a", 0.0, ribbon_dur).set_ease(Tween.EASE_IN)

	tw.chain().tween_callback(func() -> void:
		if is_instance_valid(swing_root):
			swing_root.queue_free()
	)


func spawn_finisher_cross_cleave(
	target_pos: Vector3,
	weapon_kind: String = "sword",
	scale_mul: float = 1.20
) -> void:
	if not is_inside_tree():
		return
	var sc := clampf(scale_mul, 0.65, 1.75)
	var kind := weapon_kind.strip_edges().to_lower()
	var pal := _weapon_palette(kind)
	var core_col: Color = pal["core"]
	var aura_col: Color = pal["aura"]
	var beam_mode: float = float(pal["beam_mode"])

	var cleave_root := Node3D.new()
	cleave_root.name = "FinisherCrossCleave"
	cleave_root.position = target_pos + Vector3(0.0, 1.18, 0.26)
	cleave_root.rotation_degrees = Vector3(-10.0, 0.0, 0.0)
	add_child(cleave_root)

	var ribbon_dur := 0.27
	var angles: Array[float] = [-36.0, 36.0]
	var tw := create_tween().set_parallel(true)

	for idx in range(angles.size()):
		var ang_deg := angles[idx]
		var delay_s := float(idx) * 0.042
		var crescent_mesh := _build_crescent_slash_ribbon_mesh(2.55 * sc, 0.58 * sc, 0.22 * sc, 12)
		var mat := _make_beam_material(core_col, aura_col, beam_mode, 0.48, 9.5, 5)
		var mi := MeshInstance3D.new()
		mi.name = "CrossCleaveArm_%d" % idx
		mi.mesh = crescent_mesh
		mi.material_override = mat
		mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		mi.rotation_degrees = Vector3(0.0, 0.0, ang_deg)
		mi.position = Vector3(0.0, 0.0, float(idx) * 0.025)
		mi.scale = Vector3(0.76, 0.84, 1.0)
		cleave_root.add_child(mi)

		tw.tween_property(mi, "scale", Vector3(1.16, 1.04, 1.0), ribbon_dur).set_delay(delay_s).set_ease(Tween.EASE_OUT).set_trans(Tween.TRANS_EXPO)
		if mat is ShaderMaterial:
			var sm := mat as ShaderMaterial
			tw.tween_method(func(v: float) -> void:
				if is_instance_valid(sm):
					sm.set_shader_parameter("progress", v)
			, 0.02, 1.0, ribbon_dur).set_delay(delay_s).set_ease(Tween.EASE_OUT).set_trans(Tween.TRANS_CUBIC)
		elif mat is StandardMaterial3D:
			var std_m := mat as StandardMaterial3D
			tw.tween_property(std_m, "albedo_color:a", 0.0, ribbon_dur).set_delay(delay_s).set_ease(Tween.EASE_IN)

	# Tight 4-point intersection glint at X vertex (brief <= 0.14s, alpha <= 0.46)
	var x_mat := _make_additive_mat(core_col, 0.46, 6)
	var x_star := Node3D.new()
	x_star.name = "CrossVertexStar"
	x_star.scale = Vector3.ONE * 0.25
	cleave_root.add_child(x_star)

	var star_angles: Array[float] = [-36.0, 36.0]
	for s_ang in star_angles:
		var bar := _make_quad_mesh_instance(Vector2(1.25 * sc, 0.08 * sc), x_mat, 6)
		bar.rotation_degrees = Vector3(0.0, 0.0, s_ang)
		x_star.add_child(bar)

	tw.tween_property(x_star, "scale", Vector3.ONE * 1.18, 0.06).set_ease(Tween.EASE_OUT).set_trans(Tween.TRANS_BACK)
	tw.tween_property(x_star, "scale", Vector3.ONE * 0.08, 0.12).set_delay(0.06).set_ease(Tween.EASE_IN)
	tw.tween_property(x_mat, "albedo_color:a", 0.0, 0.12).set_delay(0.06).set_ease(Tween.EASE_IN)

	tw.chain().tween_callback(func() -> void:
		if is_instance_valid(cleave_root):
			cleave_root.queue_free()
	)


func spawn_spell_weapon_cast(
	actor_pos: Vector3,
	weapon_kind: String = "staff",
	facing_x: float = -1.0,
	dur: float = 0.24,
	model_path: String = ""
) -> void:
	if not is_inside_tree():
		return
	var safe_dur := clampf(dur, 0.08, 1.20)
	var dir_x := -1.0 if facing_x < 0.0 else 1.0
	var kind := weapon_kind.strip_edges().to_lower()
	var pal := _weapon_palette(kind)
	var aura_col: Color = pal["aura"]

	var cast_root := Node3D.new()
	cast_root.name = "SpellWeaponCast"
	cast_root.position = actor_pos + Vector3(dir_x * 0.42, 1.24, 0.24)
	cast_root.scale = Vector3.ONE * 0.32
	add_child(cast_root)

	var weapon_mats: Array[StandardMaterial3D] = []
	var mounted_glb := _try_mount_glb_weapon(cast_root, kind, dir_x, 0.92, aura_col, weapon_mats, model_path)
	if not mounted_glb:
		_build_weapon_construct(cast_root, kind, dir_x, 0.88, pal["core"], aura_col, pal["accent"], weapon_mats)

	var tw := create_tween().set_parallel(true)
	tw.tween_property(cast_root, "scale", Vector3.ONE * 1.02, safe_dur * 0.35).set_ease(Tween.EASE_OUT).set_trans(Tween.TRANS_BACK)
	tw.tween_property(cast_root, "position:y", actor_pos.y + 1.48, safe_dur).set_ease(Tween.EASE_OUT).set_trans(Tween.TRANS_CUBIC)
	tw.tween_property(cast_root, "rotation_degrees:z", dir_x * -24.0, safe_dur).set_ease(Tween.EASE_OUT)
	tw.tween_property(cast_root, "scale", Vector3.ONE * 0.12, safe_dur * 0.35).set_delay(safe_dur * 0.65).set_ease(Tween.EASE_IN)
	for wm in weapon_mats:
		tw.tween_property(wm, "albedo_color:a", 0.0, safe_dur * 0.38).set_delay(safe_dur * 0.62).set_ease(Tween.EASE_IN)
	tw.chain().tween_callback(func() -> void:
		if is_instance_valid(cast_root):
			cast_root.queue_free()
	)


func _spawn_orbiting_talisman_fan(
	actor_pos: Vector3,
	dir_x: float,
	core_col: Color,
	aura_col: Color,
	accent_col: Color,
	dur: float
) -> void:
	var fan_root := Node3D.new()
	fan_root.name = "OrbitingTalismanFan"
	fan_root.position = actor_pos + Vector3(dir_x * 0.08, 1.18, 0.16)
	add_child(fan_root)

	var card_count := 4
	var paper_mat := _make_unshaded_alpha_mat(Color(1.0, 0.90, 0.56).lerp(core_col, 0.28), 0.92, 4)
	var border_mat := _make_additive_mat(aura_col, 0.44, 3)
	var glyph_mat := _make_unshaded_alpha_mat(accent_col, 0.92, 5)

	var tw := create_tween().set_parallel(true)
	for i in range(card_count):
		var frac := float(i) / float(card_count - 1)
		var fan_angle_deg := lerpf(-58.0, 58.0, frac)
		var rad := deg_to_rad(fan_angle_deg)
		var start_pos := Vector3(dir_x * 0.14, 0.0, 0.04)
		var orbit_r := 0.68
		var end_pos := Vector3(
			dir_x * (0.28 + cos(rad) * orbit_r * 0.58),
			sin(rad) * orbit_r * 0.72 + 0.06,
			0.14 + (1.0 - absf(frac - 0.5) * 2.0) * 0.14
		)

		var card := Node3D.new()
		card.name = "TalismanSlip_%d" % i
		card.position = start_pos
		card.rotation_degrees = Vector3(0.0, dir_x * -18.0, -dir_x * fan_angle_deg * 0.42)
		card.scale = Vector3.ONE * 0.25
		fan_root.add_child(card)

		# Glowing backing halo + crisp paper talisman body + central rune stroke
		var halo := _make_quad_mesh_instance(Vector2(0.24, 0.46), border_mat, 3)
		halo.position = Vector3(0.0, 0.0, -0.008)
		card.add_child(halo)

		var slip := _make_quad_mesh_instance(Vector2(0.155, 0.36), paper_mat, 4)
		card.add_child(slip)

		var glyph_v := _make_quad_mesh_instance(Vector2(0.036, 0.24), glyph_mat, 5)
		glyph_v.position = Vector3(0.0, 0.0, 0.006)
		card.add_child(glyph_v)

		var glyph_h := _make_quad_mesh_instance(Vector2(0.095, 0.032), glyph_mat, 5)
		glyph_h.position = Vector3(0.0, 0.05, 0.007)
		card.add_child(glyph_h)

		tw.tween_property(card, "position", end_pos, dur * 0.52).set_ease(Tween.EASE_OUT).set_trans(Tween.TRANS_BACK)
		tw.tween_property(card, "scale", Vector3.ONE, dur * 0.36).set_ease(Tween.EASE_OUT).set_trans(Tween.TRANS_BACK)
		tw.tween_property(card, "scale", Vector3.ONE * 0.12, dur * 0.34).set_delay(dur * 0.66).set_ease(Tween.EASE_IN)

	tw.tween_property(fan_root, "rotation_degrees:y", dir_x * 48.0, dur).set_ease(Tween.EASE_OUT).set_trans(Tween.TRANS_CUBIC)
	tw.tween_property(paper_mat, "albedo_color:a", 0.0, dur * 0.36).set_delay(dur * 0.64).set_ease(Tween.EASE_IN)
	tw.tween_property(border_mat, "albedo_color:a", 0.0, dur * 0.36).set_delay(dur * 0.64).set_ease(Tween.EASE_IN)
	tw.tween_property(glyph_mat, "albedo_color:a", 0.0, dur * 0.36).set_delay(dur * 0.64).set_ease(Tween.EASE_IN)
	tw.chain().tween_callback(func() -> void:
		if is_instance_valid(fan_root):
			fan_root.queue_free()
	)


func _build_weapon_construct(
	arm_pivot: Node3D,
	kind: String,
	dir_x: float,
	sc: float,
	core_col: Color,
	aura_col: Color,
	accent_col: Color,
	out_mats: Array[StandardMaterial3D]
) -> void:
	if kind == "staff" or kind == "brush":
		# Vermilion-gold spirit-brush / staff with glowing ink-jade tip
		var shaft_mat := _make_unshaded_alpha_mat(Color(0.76, 0.18, 0.14), 0.98, 4)
		var gold_mat := _make_unshaded_alpha_mat(Color(1.0, 0.80, 0.28), 0.98, 4)
		var tip_mat := _make_unshaded_alpha_mat(accent_col.lerp(core_col, 0.45), 0.96, 5)
		var glow_mat := _make_additive_mat(accent_col, 0.44, 5)
		out_mats.append(shaft_mat)
		out_mats.append(gold_mat)
		out_mats.append(tip_mat)
		out_mats.append(glow_mat)

		var shaft := _make_box_mesh_instance(Vector3(1.26 * sc, 0.062 * sc, 0.062 * sc), shaft_mat, 4)
		shaft.position = Vector3(dir_x * 0.66 * sc, 0.0, 0.0)
		arm_pivot.add_child(shaft)

		var band_a := _make_box_mesh_instance(Vector3(0.08 * sc, 0.086 * sc, 0.086 * sc), gold_mat, 4)
		band_a.position = Vector3(dir_x * 0.24 * sc, 0.0, 0.0)
		arm_pivot.add_child(band_a)

		var band_b := _make_box_mesh_instance(Vector3(0.11 * sc, 0.095 * sc, 0.095 * sc), gold_mat, 4)
		band_b.position = Vector3(dir_x * 1.24 * sc, 0.0, 0.0)
		arm_pivot.add_child(band_b)

		var brush_head := _make_box_mesh_instance(Vector3(0.28 * sc, 0.11 * sc, 0.075 * sc), tip_mat, 5)
		brush_head.position = Vector3(dir_x * 1.41 * sc, 0.0, 0.0)
		arm_pivot.add_child(brush_head)

		var tip_nib := _make_box_mesh_instance(Vector3(0.14 * sc, 0.055 * sc, 0.055 * sc), tip_mat, 5)
		tip_nib.position = Vector3(dir_x * 1.58 * sc, 0.0, 0.0)
		arm_pivot.add_child(tip_nib)

		var tip_halo := _make_quad_mesh_instance(Vector2(0.36 * sc, 0.28 * sc), glow_mat, 5)
		tip_halo.position = Vector3(dir_x * 1.48 * sc, 0.0, 0.04)
		arm_pivot.add_child(tip_halo)
		return

	if kind == "wind" or kind == "fan":
		# Twin jade-blossom crescent daggers / folding fan arc
		var jade_mat := _make_unshaded_alpha_mat(aura_col.lerp(core_col, 0.30), 0.94, 4)
		var rose_mat := _make_unshaded_alpha_mat(accent_col, 0.96, 5)
		var rib_mat := _make_unshaded_alpha_mat(Color(1.0, 0.84, 0.36), 0.96, 4)
		var edge_glow := _make_additive_mat(core_col, 0.42, 5)
		out_mats.append(jade_mat)
		out_mats.append(rose_mat)
		out_mats.append(rib_mat)
		out_mats.append(edge_glow)

		var fan_angles: Array[float] = [-26.0, -13.0, 0.0, 13.0, 26.0]
		for f_ang in fan_angles:
			var blade_holder := Node3D.new()
			blade_holder.rotation_degrees = Vector3(0.0, 0.0, f_ang)
			arm_pivot.add_child(blade_holder)

			var rib := _make_box_mesh_instance(Vector3(0.84 * sc, 0.032 * sc, 0.028 * sc), rib_mat, 4)
			rib.position = Vector3(dir_x * 0.48 * sc, 0.0, 0.0)
			blade_holder.add_child(rib)

			var leaf := _make_box_mesh_instance(Vector3(0.56 * sc, 0.145 * sc, 0.022 * sc), jade_mat, 4)
			leaf.position = Vector3(dir_x * 0.92 * sc, 0.0, 0.0)
			blade_holder.add_child(leaf)

			var trim := _make_box_mesh_instance(Vector3(0.11 * sc, 0.165 * sc, 0.026 * sc), rose_mat, 5)
			trim.position = Vector3(dir_x * 1.22 * sc, 0.0, 0.005)
			blade_holder.add_child(trim)

		# Twin outer crescent dagger tips framing the fan
		var dagger_offsets: Array[float] = [-0.28, 0.28]
		for d_y in dagger_offsets:
			var dagger := _make_box_mesh_instance(Vector3(0.52 * sc, 0.052 * sc, 0.03 * sc), edge_glow, 5)
			dagger.position = Vector3(dir_x * 1.18 * sc, d_y * sc, 0.02)
			dagger.rotation_degrees = Vector3(0.0, 0.0, -dir_x * signf(d_y) * 18.0)
			arm_pivot.add_child(dagger)
		return

	if kind == "claw" or kind == "void" or kind == "dark":
		# 3 parallel jagged crimson-violet spectral claws raking downward
		var claw_body_mat := _make_unshaded_alpha_mat(aura_col, 0.92, 4)
		var claw_tip_mat := _make_additive_mat(core_col, 0.48, 5)
		var claw_aura_mat := _make_additive_mat(accent_col, 0.42, 4)
		out_mats.append(claw_body_mat)
		out_mats.append(claw_tip_mat)
		out_mats.append(claw_aura_mat)

		var claw_rows: Array[float] = [-0.26, 0.0, 0.26]
		for r_idx in range(claw_rows.size()):
			var row_y := claw_rows[r_idx] * sc
			var len_mul := 1.12 if r_idx == 1 else 0.94
			var talon_base := _make_box_mesh_instance(Vector3(0.74 * sc * len_mul, 0.068 * sc, 0.036 * sc), claw_body_mat, 4)
			talon_base.position = Vector3(dir_x * 0.56 * sc, row_y, 0.0)
			talon_base.rotation_degrees = Vector3(0.0, 0.0, dir_x * 8.0)
			arm_pivot.add_child(talon_base)

			var talon_hook := _make_box_mesh_instance(Vector3(0.56 * sc * len_mul, 0.052 * sc, 0.032 * sc), claw_tip_mat, 5)
			talon_hook.position = Vector3(dir_x * 1.08 * sc * len_mul, row_y - 0.06 * sc, 0.015)
			talon_hook.rotation_degrees = Vector3(0.0, 0.0, -dir_x * 16.0)
			arm_pivot.add_child(talon_hook)

			var talon_sheath := _make_quad_mesh_instance(Vector2(1.18 * sc * len_mul, 0.14 * sc), claw_aura_mat, 4)
			talon_sheath.position = Vector3(dir_x * 0.84 * sc * len_mul, row_y, 0.025)
			arm_pivot.add_child(talon_sheath)
		return

	# Default "sword": gleaming cyan-gold blade + ornate crossguard + pommel tassel
	var blade_core_mat := _make_unshaded_alpha_mat(core_col, 0.98, 5)
	var blade_edge_mat := _make_additive_mat(aura_col, 0.46, 5)
	var guard_mat := _make_unshaded_alpha_mat(accent_col, 0.98, 4)
	var hilt_mat := _make_unshaded_alpha_mat(Color(0.18, 0.14, 0.22), 0.96, 4)
	var tassel_mat := _make_unshaded_alpha_mat(Color(0.96, 0.30, 0.22), 0.94, 4)
	out_mats.append(blade_core_mat)
	out_mats.append(blade_edge_mat)
	out_mats.append(guard_mat)
	out_mats.append(hilt_mat)
	out_mats.append(tassel_mat)

	# Hilt & pommel behind pivot
	var hilt := _make_box_mesh_instance(Vector3(0.24 * sc, 0.052 * sc, 0.052 * sc), hilt_mat, 4)
	hilt.position = Vector3(dir_x * 0.14 * sc, 0.0, 0.0)
	arm_pivot.add_child(hilt)

	var pommel := _make_box_mesh_instance(Vector3(0.075 * sc, 0.082 * sc, 0.082 * sc), guard_mat, 4)
	pommel.position = Vector3(dir_x * 0.01 * sc, 0.0, 0.0)
	arm_pivot.add_child(pommel)

	# Fluttering vermilion-gold pommel tassel trailing behind hilt
	var tassel := _make_box_mesh_instance(Vector3(0.24 * sc, 0.044 * sc, 0.028 * sc), tassel_mat, 4)
	tassel.position = Vector3(-dir_x * 0.13 * sc, -0.05 * sc, 0.01)
	tassel.rotation_degrees = Vector3(0.0, 0.0, dir_x * 22.0)
	arm_pivot.add_child(tassel)

	# Ornate crossguard
	var guard := _make_box_mesh_instance(Vector3(0.085 * sc, 0.30 * sc, 0.072 * sc), guard_mat, 4)
	guard.position = Vector3(dir_x * 0.30 * sc, 0.0, 0.0)
	arm_pivot.add_child(guard)

	# Gleaming tapered blade spine + point tip + cyan energy aura sheath
	var blade := _make_box_mesh_instance(Vector3(0.96 * sc, 0.092 * sc, 0.036 * sc), blade_core_mat, 5)
	blade.position = Vector3(dir_x * 0.82 * sc, 0.0, 0.0)
	arm_pivot.add_child(blade)

	var blade_tip := _make_box_mesh_instance(Vector3(0.24 * sc, 0.052 * sc, 0.028 * sc), blade_core_mat, 5)
	blade_tip.position = Vector3(dir_x * 1.38 * sc, 0.0, 0.0)
	arm_pivot.add_child(blade_tip)

	var blade_glow := _make_quad_mesh_instance(Vector2(1.18 * sc, 0.21 * sc), blade_edge_mat, 5)
	blade_glow.position = Vector3(dir_x * 0.90 * sc, 0.0, 0.025)
	arm_pivot.add_child(blade_glow)


func _build_curved_arc_ribbon_mesh(
	start_deg: float,
	end_deg: float,
	dir_x: float,
	r_inner: float,
	r_outer: float,
	segments: int = 16
) -> ArrayMesh:
	var seg_n := maxi(4, segments)
	var verts := PackedVector3Array()
	var uvs := PackedVector2Array()
	var indices := PackedInt32Array()

	for i in range(seg_n + 1):
		var u := float(i) / float(seg_n)
		var ang_rad := deg_to_rad(lerpf(start_deg, end_deg, u))
		# Match weapon radial direction: dir_x < 0 points along (-cos, -sin); dir_x > 0 along (cos, sin)
		var rx := cos(ang_rad) * dir_x
		var ry := sin(ang_rad) * dir_x
		# Slight radial taper near ends for sharp calligraphic crescent silhouette
		var taper := sin(u * PI)
		var cur_in := lerpf(r_outer * 0.86, r_inner, clampf(taper * 1.25, 0.0, 1.0))
		verts.append(Vector3(rx * cur_in, ry * cur_in, 0.0))
		uvs.append(Vector2(u, 0.0))
		verts.append(Vector3(rx * r_outer, ry * r_outer, 0.0))
		uvs.append(Vector2(u, 1.0))

	for i in range(seg_n):
		var b := i * 2
		indices.append(b)
		indices.append(b + 1)
		indices.append(b + 2)
		indices.append(b + 1)
		indices.append(b + 3)
		indices.append(b + 2)

	var arrays: Array = []
	arrays.resize(Mesh.ARRAY_MAX)
	arrays[Mesh.ARRAY_VERTEX] = verts
	arrays[Mesh.ARRAY_TEX_UV] = uvs
	arrays[Mesh.ARRAY_INDEX] = indices

	var mesh := ArrayMesh.new()
	mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arrays)
	return mesh


func _build_crescent_slash_ribbon_mesh(
	length: float,
	width: float,
	bow_height: float,
	segments: int = 12
) -> ArrayMesh:
	var seg_n := maxi(4, segments)
	var verts := PackedVector3Array()
	var uvs := PackedVector2Array()
	var indices := PackedInt32Array()

	for i in range(seg_n + 1):
		var u := float(i) / float(seg_n)
		var px := (u - 0.5) * length
		var arch := sin(u * PI)
		var py_center := (arch - 0.5) * bow_height
		var half_w := width * 0.5 * (0.28 + 0.72 * arch)
		verts.append(Vector3(px, py_center - half_w, 0.0))
		uvs.append(Vector2(u, 0.0))
		verts.append(Vector3(px, py_center + half_w, 0.0))
		uvs.append(Vector2(u, 1.0))

	for i in range(seg_n):
		var b := i * 2
		indices.append(b)
		indices.append(b + 1)
		indices.append(b + 2)
		indices.append(b + 1)
		indices.append(b + 3)
		indices.append(b + 2)

	var arrays: Array = []
	arrays.resize(Mesh.ARRAY_MAX)
	arrays[Mesh.ARRAY_VERTEX] = verts
	arrays[Mesh.ARRAY_TEX_UV] = uvs
	arrays[Mesh.ARRAY_INDEX] = indices

	var mesh := ArrayMesh.new()
	mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arrays)
	return mesh


func _make_beam_material(
	core_col: Color,
	aura_col: Color,
	beam_mode: float,
	peak_alpha: float,
	scroll_speed: float,
	render_prio: int
) -> Material:
	var safe_alpha := clampf(peak_alpha, 0.08, MAX_PEAK_ALPHA)
	if ResourceLoader.exists(ENERGY_BEAM_SHADER_PATH):
		var sh := ResourceLoader.load(ENERGY_BEAM_SHADER_PATH) as Shader
		if sh != null:
			var sm := ShaderMaterial.new()
			sm.shader = sh
			sm.set_shader_parameter("core_color", core_col)
			sm.set_shader_parameter("aura_color", aura_col)
			sm.set_shader_parameter("progress", 0.02)
			sm.set_shader_parameter("beam_mode", clampf(beam_mode, 0.0, 3.0))
			sm.set_shader_parameter("peak_alpha", safe_alpha)
			sm.set_shader_parameter("scroll_speed", clampf(scroll_speed, 0.5, 16.0))
			sm.render_priority = render_prio
			return sm
	return _make_additive_mat(aura_col.lerp(core_col, 0.35), safe_alpha, render_prio)


func _make_additive_mat(col: Color, alpha: float, render_prio: int) -> StandardMaterial3D:
	var mat := StandardMaterial3D.new()
	mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	mat.blend_mode = BaseMaterial3D.BLEND_MODE_ADD
	mat.cull_mode = BaseMaterial3D.CULL_DISABLED
	mat.depth_draw_mode = BaseMaterial3D.DEPTH_DRAW_DISABLED
	mat.albedo_color = Color(col.r, col.g, col.b, clampf(alpha, 0.02, MAX_PEAK_ALPHA))
	mat.render_priority = render_prio
	return mat


func _make_unshaded_alpha_mat(col: Color, alpha: float, render_prio: int) -> StandardMaterial3D:
	var mat := StandardMaterial3D.new()
	mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	mat.cull_mode = BaseMaterial3D.CULL_DISABLED
	mat.depth_draw_mode = BaseMaterial3D.DEPTH_DRAW_DISABLED
	mat.albedo_color = Color(col.r, col.g, col.b, clampf(alpha, 0.05, 1.0))
	mat.render_priority = render_prio
	return mat


func _make_quad_mesh_instance(size: Vector2, mat: Material, render_prio: int) -> MeshInstance3D:
	var q := QuadMesh.new()
	q.size = size
	var mi := MeshInstance3D.new()
	mi.mesh = q
	mi.material_override = mat
	mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	if mat != null:
		mat.render_priority = render_prio
	return mi


func _make_box_mesh_instance(size: Vector3, mat: Material, render_prio: int) -> MeshInstance3D:
	var b := BoxMesh.new()
	b.size = size
	var mi := MeshInstance3D.new()
	mi.mesh = b
	mi.material_override = mat
	mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	if mat != null:
		mat.render_priority = render_prio
	return mi


func _is_talisman_fan_kind(kind: String) -> bool:
	match kind:
		"talisman", "light", "thunder", "lightning", "fire", "flame", "ice", "frost":
			return true
		_:
			return false


func _weapon_palette(kind: String) -> Dictionary:
	match kind:
		"staff", "brush":
			return {
				"core": Color(0.96, 1.0, 0.88),
				"aura": Color(1.0, 0.44, 0.22),
				"accent": Color(0.28, 0.94, 0.68),
				"beam_mode": 0.0,
			}
		"wind", "fan":
			return {
				"core": Color(0.92, 1.0, 0.95),
				"aura": Color(0.28, 0.92, 0.72),
				"accent": Color(1.0, 0.56, 0.72),
				"beam_mode": 0.0,
			}
		"claw", "void", "dark":
			return {
				"core": Color(1.0, 0.86, 0.98),
				"aura": Color(0.88, 0.18, 0.48),
				"accent": Color(0.56, 0.20, 0.94),
				"beam_mode": 3.0,
			}
		"talisman", "light":
			return {
				"core": Color(1.0, 0.98, 0.86),
				"aura": Color(1.0, 0.78, 0.24),
				"accent": Color(0.96, 0.34, 0.20),
				"beam_mode": 2.0,
			}
		"thunder", "lightning":
			return {
				"core": Color(0.94, 0.99, 1.0),
				"aura": Color(0.28, 0.86, 1.0),
				"accent": Color(0.46, 0.60, 1.0),
				"beam_mode": 1.0,
			}
		"fire", "flame":
			return {
				"core": Color(1.0, 0.95, 0.76),
				"aura": Color(1.0, 0.38, 0.12),
				"accent": Color(1.0, 0.74, 0.22),
				"beam_mode": 3.0,
			}
		"ice", "frost":
			return {
				"core": Color(0.92, 0.99, 1.0),
				"aura": Color(0.42, 0.90, 1.0),
				"accent": Color(0.28, 0.64, 0.98),
				"beam_mode": 2.0,
			}
		_:
			return {
				"core": Color(1.0, 0.97, 0.86),
				"aura": Color(0.32, 0.88, 1.0),
				"accent": Color(1.0, 0.80, 0.28),
				"beam_mode": 0.0,
			}
