class_name HD2DCombatVFX
extends Node3D
## HD2D-VFX-SHADER-01, HD2D-JUICE-01 & HD2D-PARTICLE-CRAFT-01 (v8.3):
## Shader-driven calligraphic slash arcs (`vfx_slash_arc.gdshader`), thin peripheral shockwave rings (`vfx_impact_ring.gdshader`),
## overexposure-capped 4-layer hurt/hit & multi-stage elemental skill VFX (`HD2DParticleVFXKit` + `hd2d_vfx_particle.gdshader`),
## Boss Phase-2 shift burst, spirit-lantern ignition, and high-contrast (>7:1) world-space `Label3D` damage/heal popups.

const SLASH_SHADER := "res://shaders/vfx_slash_arc.gdshader"
const RING_SHADER := "res://shaders/vfx_impact_ring.gdshader"

var _particle_kit: HD2DParticleVFXKit = null


func _ready() -> void:
	_ensure_particle_kit()


func _exit_tree() -> void:
	Engine.time_scale = 1.0
	if _particle_kit != null and is_instance_valid(_particle_kit):
		_particle_kit.clear_all()


func _ensure_particle_kit() -> void:
	if _particle_kit == null or not is_instance_valid(_particle_kit):
		_particle_kit = HD2DParticleVFXKit.new()
		_particle_kit.name = "HD2DParticleVFXKit"
		add_child(_particle_kit)


func _spawn_shader_slash_quad(
	world_pos: Vector3,
	core_col: Color,
	trail_col: Color,
	scale_mul: float,
	duration_sec: float = 0.30,
	roll_deg: float = -999.0,
	peak_alpha: float = 0.48
) -> void:
	var sh := ResourceLoader.load(SLASH_SHADER) as Shader
	if sh == null:
		return
	var quad := QuadMesh.new()
	quad.size = Vector2(2.0, 2.0) * clampf(scale_mul, 0.55, 1.50)
	var mat := ShaderMaterial.new()
	mat.shader = sh
	mat.set_shader_parameter("core_color", core_col)
	mat.set_shader_parameter("trail_color", trail_col)
	mat.set_shader_parameter("arc_width", 0.13)
	mat.set_shader_parameter("peak_alpha", clampf(peak_alpha, 0.12, 0.54))
	mat.set_shader_parameter("progress", 0.0)
	mat.render_priority = 3

	var mi := MeshInstance3D.new()
	mi.mesh = quad
	mi.material_override = mat
	mi.position = world_pos + Vector3(0.0, 1.25, 0.28)
	var rz := randf_range(-28.0, 28.0) if roll_deg < -360.0 else roll_deg
	mi.rotation_degrees = Vector3(-12.0, 0.0, rz)
	add_child(mi)

	var tw := create_tween()
	tw.tween_method(func(v: float): mat.set_shader_parameter("progress", v), 0.0, 1.0, duration_sec)
	tw.tween_callback(mi.queue_free)


func _spawn_shader_ring_quad(
	world_pos: Vector3,
	ring_col: Color,
	inner_col: Color,
	radius_scale: float,
	duration_sec: float = 0.42,
	notches: float = 8.0,
	y_offset: float = 0.55,
	peak_alpha: float = 0.38,
	z_offset: float = -0.14
) -> void:
	var sh := ResourceLoader.load(RING_SHADER) as Shader
	if sh == null:
		return
	var quad := QuadMesh.new()
	quad.size = Vector2(2.35, 2.35) * clampf(radius_scale, 0.55, 1.55)
	var mat := ShaderMaterial.new()
	mat.shader = sh
	mat.set_shader_parameter("ring_color", ring_col)
	mat.set_shader_parameter("inner_color", inner_col)
	mat.set_shader_parameter("progress", 0.0)
	mat.set_shader_parameter("notches", notches)
	mat.set_shader_parameter("peak_alpha", clampf(peak_alpha, 0.12, 0.42))
	mat.render_priority = 1

	var mi := MeshInstance3D.new()
	mi.mesh = quad
	mi.material_override = mat
	# Peripheral behind/underfoot halo so actor sprites stay 100% legible during skill casts
	mi.position = world_pos + Vector3(0.0, y_offset, z_offset)
	mi.rotation_degrees = Vector3(-54.0, 0.0, 0.0)
	add_child(mi)

	var tw := create_tween()
	tw.tween_method(func(v: float): mat.set_shader_parameter("progress", v), 0.0, 1.0, duration_sec)
	tw.tween_callback(mi.queue_free)


func spawn_hurt_impact(
	world_pos: Vector3,
	hit_dir: Vector3 = Vector3(-1.0, 0.25, 0.15),
	style: String = "blade",
	intensity: float = 1.0
) -> void:
	_ensure_particle_kit()
	_particle_kit.spawn_hurt_impact(world_pos, hit_dir, style, clampf(intensity, 0.65, 1.40))


func spawn_slash_arc(
	world_pos: Vector3,
	trail_col: Color = Color(0.32, 0.86, 1.0),
	scale_mul: float = 1.0,
	roll_deg: float = -999.0,
	peak_alpha: float = 0.48
) -> void:
	_spawn_shader_slash_quad(world_pos, Color(1.0, 0.96, 0.84), trail_col, scale_mul, 0.30, roll_deg, peak_alpha)


func spawn_slash_vfx(
	world_pos: Vector3,
	trail_col: Color = Color(0.32, 0.86, 1.0),
	scale_mul: float = 1.0,
	hit_dir: Vector3 = Vector3(-1.0, 0.25, 0.14),
	hurt_style: String = "blade"
) -> void:
	_spawn_shader_slash_quad(world_pos, Color(1.0, 0.96, 0.84), trail_col, scale_mul * 0.92, 0.28, -999.0, 0.48)
	spawn_hurt_impact(world_pos, hit_dir, hurt_style, clampf(scale_mul * 0.90, 0.70, 1.30))


func spawn_impact_ring(
	world_pos: Vector3,
	ring_col: Color = Color(1.0, 0.82, 0.32),
	inner_col: Color = Color(0.38, 0.88, 1.0),
	radius_scale: float = 1.2,
	hurt_style: String = "break"
) -> void:
	_spawn_shader_ring_quad(world_pos, ring_col, inner_col, radius_scale * 0.92, 0.42, 8.0, 0.45, 0.40, -0.16)
	spawn_hurt_impact(world_pos, Vector3(-0.6, 0.55, 0.2), hurt_style, clampf(radius_scale * 0.88, 0.70, 1.30))


func spawn_skill_vfx(
	world_pos: Vector3,
	style: String,
	intensity: float = 1.0,
	target_pos: Vector3 = Vector3.ZERO
) -> void:
	_ensure_particle_kit()
	var key := style.strip_edges().to_lower()
	var kit_style := key
	match key:
		"sword", "blade":
			kit_style = "slash"
		"fire":
			kit_style = "flame"
		"lightning":
			kit_style = "thunder"
		"ice", "water":
			kit_style = "frost"
		"ward", "mend":
			kit_style = "heal"
		"abyss", "dark", "serpent":
			kit_style = "void"

	var scale_i := clampf(intensity, 0.65, 1.40)
	_particle_kit.spawn_elemental_skill_burst(world_pos, kit_style, scale_i, target_pos)

	match kit_style:
		"thunder":
			_spawn_shader_slash_quad(world_pos, Color(0.95, 0.99, 1.0), Color(0.28, 0.84, 1.0), 0.90 * scale_i, 0.26, 82.0, 0.48)
			_spawn_shader_ring_quad(world_pos, Color(0.36, 0.88, 1.0), Color(0.70, 0.92, 1.0), 0.92 * scale_i, 0.36, 12.0, 0.38, 0.38, -0.16)
		"flame":
			_spawn_shader_slash_quad(world_pos, Color(1.0, 0.92, 0.72), Color(1.0, 0.38, 0.14), 0.88 * scale_i, 0.30, -999.0, 0.48)
			_spawn_shader_ring_quad(world_pos, Color(1.0, 0.46, 0.16), Color(0.96, 0.72, 0.30), 0.88 * scale_i, 0.38, 8.0, 0.38, 0.36, -0.16)
		"frost":
			_spawn_shader_ring_quad(world_pos, Color(0.46, 0.90, 1.0), Color(0.78, 0.96, 1.0), 0.95 * scale_i, 0.42, 6.0, 0.42, 0.40, -0.16)
		"heal":
			_spawn_shader_ring_quad(world_pos, Color(0.36, 0.96, 0.68), Color(0.76, 0.98, 0.82), 0.90 * scale_i, 0.46, 10.0, 0.28, 0.36, -0.18)
		"void":
			_spawn_shader_slash_quad(world_pos, Color(0.92, 0.80, 1.0), Color(0.58, 0.22, 0.90), 0.96 * scale_i, 0.32, -999.0, 0.48)
			_spawn_shader_ring_quad(world_pos, Color(0.64, 0.26, 0.92), Color(0.22, 0.78, 0.84), 0.98 * scale_i, 0.44, 8.0, 0.42, 0.40, -0.16)
		_: # "slash"
			_spawn_shader_slash_quad(world_pos, Color(1.0, 0.96, 0.80), Color(1.0, 0.74, 0.26), 0.90 * scale_i, 0.28, -999.0, 0.48)
			_spawn_shader_ring_quad(world_pos, Color(1.0, 0.78, 0.30), Color(0.86, 0.92, 1.0), 0.82 * scale_i, 0.34, 4.0, 0.38, 0.34, -0.16)

	if kit_style != "heal" and scale_i >= 1.15 and is_inside_tree():
		HD2DParticleVFXKit.trigger_hitstop(get_tree(), 0.055, 0.10)


func spawn_phase_shift_vfx(world_pos: Vector3) -> void:
	_ensure_particle_kit()
	_particle_kit.spawn_elemental_skill_burst(world_pos, "void", 1.35, world_pos + Vector3(1.0, 0.6, 0.0))
	_particle_kit.spawn_elemental_skill_burst(world_pos + Vector3(0.0, 0.35, 0.0), "thunder", 1.05, world_pos)
	_spawn_shader_ring_quad(world_pos, Color(0.92, 0.28, 0.68), Color(0.32, 0.86, 1.0), 1.30, 0.56, 12.0, 0.50, 0.42, -0.18)
	_spawn_shader_ring_quad(world_pos, Color(1.0, 0.82, 0.34), Color(0.56, 0.24, 0.88), 0.95, 0.40, 8.0, 0.36, 0.38, -0.14)
	if is_inside_tree():
		HD2DParticleVFXKit.trigger_hitstop(get_tree(), 0.08, 0.12)


func spawn_lantern_ignite_vfx(world_pos: Vector3) -> void:
	_ensure_particle_kit()
	_particle_kit.spawn_elemental_skill_burst(world_pos, "flame", 0.88, world_pos + Vector3(0.0, 1.6, 0.0))
	_spawn_shader_ring_quad(world_pos, Color(1.0, 0.78, 0.30), Color(1.0, 0.94, 0.68), 0.82, 0.44, 6.0, 0.36, 0.38, -0.16)


func spawn_spark_burst(world_pos: Vector3, col: Color, count: int = 18) -> void:
	var style := "blade"
	if col.b > col.r * 1.3:
		style = "thunder"
	elif col.r > 0.85 and col.g < 0.55:
		style = "fire"
	spawn_hurt_impact(world_pos, Vector3(-0.85, 0.3, 0.15), style, clampf(float(count) / 18.0, 0.75, 1.35))


func spawn_damage_number(
	world_pos: Vector3,
	amount: int,
	is_weakness: bool = false,
	is_break: bool = false,
	is_heal: bool = false
) -> void:
	var lbl := Label3D.new()
	if is_heal:
		lbl.text = "+" + str(abs(amount))
		lbl.font_size = 46
		lbl.modulate = Color(0.52, 1.0, 0.74)
	else:
		lbl.text = ("破防! " if is_break else ("弱点 " if is_weakness else "")) + str(amount)
		lbl.font_size = 52 if is_break else (48 if is_weakness else 46)
		# High-contrast (>7:1) luminous ivory / pale cyan-white over golden boss armor & dark cavern shadows
		lbl.modulate = Color(1.0, 0.96, 0.74) if is_break else (Color(0.84, 0.98, 1.0) if is_weakness else Color(1.0, 0.98, 0.88))

	lbl.outline_size = 14
	lbl.outline_modulate = Color(0.04, 0.03, 0.08, 1.0)
	lbl.billboard = BaseMaterial3D.BILLBOARD_ENABLED
	lbl.no_depth_test = true
	lbl.render_priority = 12
	lbl.pixel_size = 0.0088
	lbl.position = world_pos + Vector3(randf_range(-0.18, 0.18), 2.05, 0.42)
	lbl.scale = Vector3.ONE * 0.68
	add_child(lbl)

	var tw := create_tween().set_parallel(true)
	tw.tween_property(lbl, "position:y", lbl.position.y + (1.12 if not is_heal else 0.98), 0.85).set_ease(Tween.EASE_OUT).set_trans(Tween.TRANS_CUBIC)
	var peak_sc := 1.24 if (is_break or is_weakness) else 1.14
	tw.tween_property(lbl, "scale", Vector3.ONE * peak_sc, 0.09).set_ease(Tween.EASE_OUT).set_trans(Tween.TRANS_BACK)
	tw.tween_property(lbl, "scale", Vector3.ONE, 0.15).set_delay(0.09).set_ease(Tween.EASE_OUT).set_trans(Tween.TRANS_QUAD)
	tw.tween_property(lbl, "modulate:a", 0.0, 0.32).set_delay(0.58)
	tw.chain().tween_callback(lbl.queue_free)
