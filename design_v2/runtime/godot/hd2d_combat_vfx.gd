class_name HD2DCombatVFX
extends Node3D
## HD2D-VFX-SHADER-01, HD2D-JUICE-01 & HD2D-PARTICLE-CRAFT-01 (v8.19):
## Shader-driven calligraphic slash arcs (`vfx_slash_arc.gdshader`), thin peripheral shockwave rings (`vfx_impact_ring.gdshader`),
## procedural rotating octal magic circle arrays (`vfx_magic_circle.gdshader`),
## overexposure-capped 4-layer hurt/hit & multi-stage elemental skill VFX (`HD2DParticleVFXKit` + `hd2d_vfx_particle.gdshader`),
## Ultimate Cut-In convergence spectacle, crystalline Shield Shatter bursts, Dual-Bond Assist energy links,
## Boss Phase-2 shift burst, spirit-lantern ignition, and high-contrast (>7:1) world-space `Label3D` damage/heal popups.

const SLASH_SHADER := "res://shaders/vfx_slash_arc.gdshader"
const RING_SHADER := "res://shaders/vfx_impact_ring.gdshader"
const MAGIC_CIRCLE_SHADER := "res://shaders/vfx_magic_circle.gdshader"
const ENERGY_BEAM_SHADER := "res://shaders/vfx_energy_beam.gdshader"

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

	if not is_inside_tree():
		mi.queue_free()
		return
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

	if not is_inside_tree():
		mi.queue_free()
		return
	var tw := create_tween()
	tw.tween_method(func(v: float): mat.set_shader_parameter("progress", v), 0.0, 1.0, duration_sec)
	tw.tween_callback(mi.queue_free)


func _make_energy_beam_mat(
	core_col: Color,
	aura_col: Color,
	beam_mode: float = 0.0,
	peak_alpha: float = 0.48,
	scroll_speed: float = 6.0
) -> Material:
	var clamped_a := clampf(peak_alpha, 0.08, 0.50)
	if ResourceLoader.exists(ENERGY_BEAM_SHADER):
		var sh := ResourceLoader.load(ENERGY_BEAM_SHADER) as Shader
		if sh != null:
			var sm := ShaderMaterial.new()
			sm.shader = sh
			sm.set_shader_parameter("core_color", core_col)
			sm.set_shader_parameter("aura_color", aura_col)
			sm.set_shader_parameter("progress", 0.0)
			sm.set_shader_parameter("beam_mode", clampf(beam_mode, 0.0, 3.0))
			sm.set_shader_parameter("peak_alpha", clamped_a)
			sm.set_shader_parameter("scroll_speed", scroll_speed)
			sm.render_priority = 4
			return sm
	var fallback := StandardMaterial3D.new()
	fallback.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	fallback.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	fallback.blend_mode = BaseMaterial3D.BLEND_MODE_ADD
	fallback.cull_mode = BaseMaterial3D.CULL_DISABLED
	fallback.depth_draw_mode = BaseMaterial3D.DEPTH_DRAW_DISABLED
	fallback.albedo_color = Color(aura_col.r, aura_col.g, aura_col.b, clamped_a)
	fallback.emission_enabled = true
	fallback.emission = core_col.lerp(aura_col, 0.45)
	fallback.emission_energy_multiplier = 1.4
	fallback.render_priority = 4
	return fallback


func _spawn_imploding_ring_quad(world_pos: Vector3, ring_col: Color, inner_col: Color, radius_scale: float, duration_sec: float = 0.30) -> void:
	var sh := ResourceLoader.load(RING_SHADER) as Shader
	if sh == null:
		return
	var quad := QuadMesh.new()
	quad.size = Vector2(2.2, 2.2) * clampf(radius_scale, 0.60, 1.50)
	var mat := ShaderMaterial.new()
	mat.shader = sh
	mat.set_shader_parameter("ring_color", ring_col)
	mat.set_shader_parameter("inner_color", inner_col)
	mat.set_shader_parameter("progress", 0.92)
	mat.set_shader_parameter("notches", 8.0)
	mat.set_shader_parameter("peak_alpha", 0.38)
	mat.render_priority = 2
	var mi := MeshInstance3D.new()
	mi.mesh = quad
	mi.material_override = mat
	mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	mi.position = world_pos + Vector3(0.0, 0.65, -0.08)
	mi.rotation_degrees = Vector3(-48.0, 0.0, 0.0)
	add_child(mi)
	if not is_inside_tree():
		mi.queue_free()
		return
	var tw := create_tween()
	tw.tween_method(func(v: float): mat.set_shader_parameter("progress", v), 0.92, 0.06, duration_sec).set_ease(Tween.EASE_IN).set_trans(Tween.TRANS_QUAD)
	tw.tween_callback(mi.queue_free)


func _style_magic_colors(kit_style: String) -> Array[Color]:
	var out: Array[Color] = []
	match kit_style:
		"thunder":
			out.append(Color(0.32, 0.86, 1.0))
			out.append(Color(0.92, 0.99, 1.0))
		"flame":
			out.append(Color(1.0, 0.44, 0.16))
			out.append(Color(1.0, 0.94, 0.72))
		"frost":
			out.append(Color(0.46, 0.90, 1.0))
			out.append(Color(0.90, 0.98, 1.0))
		"heal":
			out.append(Color(0.32, 0.96, 0.68))
			out.append(Color(0.88, 1.0, 0.92))
		"void":
			out.append(Color(0.66, 0.28, 0.96))
			out.append(Color(0.94, 0.82, 1.0))
		_:
			out.append(Color(1.0, 0.78, 0.28))
			out.append(Color(1.0, 0.96, 0.84))
	return out


func _normalize_kit_style(style: String) -> String:
	var key := style.strip_edges().to_lower()
	match key:
		"sword", "blade":
			return "slash"
		"fire":
			return "flame"
		"lightning":
			return "thunder"
		"ice", "water":
			return "frost"
		"ward", "mend", "wind":
			return "heal"
		"light", "staff":
			return "slash"
		"abyss", "dark", "serpent":
			return "void"
		_:
			return key


func _spawn_magic_circle_array(
	world_pos: Vector3,
	tint_col: Color,
	core_col: Color,
	radius: float = 1.45,
	duration_sec: float = 0.78,
	rot_speed: float = 0.95,
	peak_alpha: float = 0.44,
	y_offset: float = 0.045,
	hdr_boost: float = 1.40
) -> void:
	var mi := HD2DParticleVFXKit.make_ground_magic_circle(
		radius,
		tint_col,
		core_col,
		rot_speed,
		1.15,
		clampf(peak_alpha, 0.08, 0.50),
		hdr_boost,
		MAGIC_CIRCLE_SHADER
	)
	var mat := mi.material_override as ShaderMaterial
	if mat == null:
		mi.queue_free()
		return
	mat.set_shader_parameter("reveal", 0.12)
	mat.set_shader_parameter("fade_alpha", 1.0)
	mi.position = Vector3(world_pos.x, maxf(0.035, world_pos.y + y_offset), world_pos.z)
	add_child(mi)

	if not is_inside_tree():
		mi.queue_free()
		return
	var reveal_t := clampf(duration_sec * 0.24, 0.08, 0.26)
	var hold_t := maxf(0.05, duration_sec * 0.42)
	var fade_t := maxf(0.14, duration_sec - reveal_t - hold_t)
	var tw := create_tween()
	tw.tween_method(func(v: float): mat.set_shader_parameter("reveal", v), 0.12, 1.0, reveal_t).set_ease(Tween.EASE_OUT).set_trans(Tween.TRANS_CUBIC)
	tw.tween_interval(hold_t)
	tw.tween_method(func(v: float): mat.set_shader_parameter("fade_alpha", v), 1.0, 0.0, fade_t).set_ease(Tween.EASE_IN)
	tw.tween_callback(mi.queue_free)


func _spawn_ascending_energy_pillar(
	world_pos: Vector3,
	tint_col: Color,
	core_col: Color,
	duration_sec: float = 0.85
) -> void:
	var cyl := CylinderMesh.new()
	cyl.top_radius = 0.62
	cyl.bottom_radius = 1.08
	cyl.height = 5.4
	cyl.radial_segments = 16
	cyl.rings = 1
	cyl.cap_top = false
	cyl.cap_bottom = false

	var mat := StandardMaterial3D.new()
	mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	mat.blend_mode = BaseMaterial3D.BLEND_MODE_ADD
	mat.cull_mode = BaseMaterial3D.CULL_DISABLED
	mat.depth_draw_mode = BaseMaterial3D.DEPTH_DRAW_DISABLED
	mat.albedo_color = Color(tint_col.r, tint_col.g, tint_col.b, 0.0)
	mat.emission_enabled = true
	mat.emission = core_col.lerp(tint_col, 0.45)
	mat.emission_energy_multiplier = 1.45
	mat.render_priority = 2

	var mi := MeshInstance3D.new()
	mi.name = "UltimateEnergyPillar"
	mi.mesh = cyl
	mi.material_override = mat
	mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	mi.position = Vector3(world_pos.x, maxf(0.05, world_pos.y) + 2.65, world_pos.z)
	mi.scale = Vector3(0.35, 0.18, 0.35)
	add_child(mi)

	if not is_inside_tree():
		mi.queue_free()
		return
	var tw := create_tween().set_parallel(true)
	tw.tween_property(mi, "scale", Vector3(1.08, 1.15, 1.08), duration_sec * 0.32).set_ease(Tween.EASE_OUT).set_trans(Tween.TRANS_EXPO)
	tw.tween_property(mat, "albedo_color:a", 0.34, duration_sec * 0.22).set_ease(Tween.EASE_OUT)
	tw.tween_property(mi, "rotation:y", TAU * 0.65, duration_sec)
	tw.tween_property(mat, "albedo_color:a", 0.0, duration_sec * 0.45).set_delay(duration_sec * 0.50).set_ease(Tween.EASE_IN)
	tw.tween_property(mi, "scale:x", 0.22, duration_sec * 0.45).set_delay(duration_sec * 0.50)
	tw.tween_property(mi, "scale:z", 0.22, duration_sec * 0.45).set_delay(duration_sec * 0.50)
	tw.chain().tween_callback(mi.queue_free)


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
	var kit_style := _normalize_kit_style(style)
	var scale_i := clampf(intensity, 0.65, 1.40)
	_particle_kit.spawn_elemental_skill_burst(world_pos, kit_style, scale_i, target_pos)

	# Project short-lived underfoot octal magic circle rune array beneath caster/target
	var mc_cols := _style_magic_colors(kit_style)
	_spawn_magic_circle_array(world_pos, mc_cols[0], mc_cols[1], 1.32 * scale_i, 0.72, 0.95, 0.42, 0.045, 1.38)
	if target_pos != Vector3.ZERO and target_pos.distance_to(world_pos) > 0.65:
		_spawn_magic_circle_array(target_pos, mc_cols[0], mc_cols[1], 1.12 * scale_i, 0.62, -1.15, 0.38, 0.045, 1.32)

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


func spawn_ultimate_cutin_vfx(caster_pos: Vector3, target_pos: Vector3, style: String = "slash") -> void:
	## Dramatic Ultimate / MAX-Boost VFX:
	## multi-layered counter-rotating magic circles + ascending energy pillar +
	## directional convergence burst + staggered impact shockwave (auto-frees cleanly).
	_ensure_particle_kit()
	var kit_style := _normalize_kit_style(style)
	var cols := _style_magic_colors(kit_style)
	var tint_c: Color = cols[0]
	var core_c: Color = cols[1]

	# Layer 1: Multi-layered counter-rotating magic circles beneath caster
	_spawn_magic_circle_array(caster_pos, tint_c, core_c, 2.20, 2.25, 0.92, 0.46, 0.042, 1.50)
	_spawn_magic_circle_array(caster_pos, core_c, tint_c, 1.40, 2.05, -1.55, 0.42, 0.42, 1.42)

	# Layer 2: Ascending luminous energy pillar + spiral convergence stream
	_spawn_ascending_energy_pillar(caster_pos, tint_c, core_c, 1.85)
	_particle_kit.spawn_ultimate_convergence(caster_pos, target_pos, kit_style)

	# Layer 3: Staggered impact shockwave at target_pos
	var run_impact := func() -> void:
		if not is_instance_valid(self) or not is_inside_tree():
			return
		_spawn_magic_circle_array(target_pos, tint_c, core_c, 1.90, 1.85, -1.25, 0.46, 0.045, 1.52)
		_spawn_shader_ring_quad(target_pos, tint_c, core_c, 1.42, 0.50, 12.0, 0.48, 0.42, -0.16)
		_spawn_shader_ring_quad(target_pos, core_c, tint_c, 1.05, 0.36, 8.0, 0.36, 0.38, -0.12)
		_spawn_shader_slash_quad(target_pos, core_c, tint_c, 1.22, 0.32, -24.0, 0.50)
		_spawn_shader_slash_quad(target_pos, core_c, tint_c, 1.08, 0.28, 34.0, 0.46)
		_particle_kit.spawn_elemental_skill_burst(target_pos, kit_style, 1.35, caster_pos)
		HD2DParticleVFXKit.trigger_hitstop(get_tree(), 0.065, 0.10)

	if is_inside_tree():
		var tw := create_tween()
		tw.tween_interval(0.22)
		tw.tween_callback(run_impact)


func spawn_shield_shatter_vfx(world_pos: Vector3) -> void:
	## Crystalline amber/gold shield-break shard burst + radial break rings + crisp flash.
	_ensure_particle_kit()
	var amber := Color(1.0, 0.78, 0.22)
	var white_gold := Color(1.0, 0.98, 0.86)
	_particle_kit.spawn_shield_shatter_burst(world_pos, 1.18)
	_spawn_shader_ring_quad(world_pos, amber, white_gold, 1.32, 0.44, 10.0, 0.62, 0.42, -0.10)
	_spawn_shader_ring_quad(world_pos, white_gold, amber, 0.94, 0.30, 6.0, 0.95, 0.38, 0.12)
	_spawn_magic_circle_array(world_pos, amber, white_gold, 1.52, 0.66, 1.45, 0.44, 0.044, 1.48)
	if is_inside_tree():
		HD2DParticleVFXKit.trigger_hitstop(get_tree(), 0.055, 0.10)


func spawn_dual_bond_assist_vfx(ally_pos: Vector3, target_pos: Vector3, style: String = "slash") -> void:
	## Resonant gold-jade energy link arc from ally to target + synchronized impact burst + mini magic rings.
	_ensure_particle_kit()
	var gold := Color(1.0, 0.84, 0.34)
	var jade := Color(0.32, 0.96, 0.72)
	var kit_style := _normalize_kit_style(style)

	# Mini magic rings under assisting ally and struck target
	_spawn_magic_circle_array(ally_pos, jade, gold, 1.05, 0.68, 1.20, 0.40, 0.044, 1.40)
	_spawn_magic_circle_array(target_pos, gold, jade, 1.24, 0.72, -1.25, 0.42, 0.044, 1.44)

	# Resonant parabolic gold-jade energy link arc
	_particle_kit.spawn_energy_link_arc(ally_pos, target_pos, gold, jade, 18)

	# Synchronized impact burst at target
	_spawn_shader_slash_quad(target_pos, Color(1.0, 0.98, 0.86), gold.lerp(jade, 0.38), 1.06, 0.30, 18.0, 0.48)
	_spawn_shader_ring_quad(target_pos, gold, jade, 1.08, 0.42, 8.0, 0.48, 0.40, -0.14)
	_particle_kit.spawn_elemental_skill_burst(target_pos, kit_style, 1.05, ally_pos)


func spawn_cast_charge_vfx(caster_pos: Vector3, style: String = "slash", boost_level: int = 0) -> void:
	## Fast converging elemental motes + rotating underfoot rune seal + imploding shock-ring around caster.
	_ensure_particle_kit()
	var kit_style := _normalize_kit_style(style)
	var cols := _style_magic_colors(kit_style)
	var blv := clampi(boost_level, 0, 4)
	_particle_kit.spawn_cast_charge_motes(caster_pos, kit_style, blv)
	var seal_r := 1.05 + 0.18 * float(blv)
	_spawn_magic_circle_array(caster_pos, cols[0], cols[1], seal_r, 0.36, 1.35, 0.42, 0.044, 1.44)
	_spawn_imploding_ring_quad(caster_pos, cols[0], cols[1], 0.92 + 0.12 * float(blv), 0.30)


func spawn_dash_takeoff_vfx(from_pos: Vector3, to_pos: Vector3, style: String = "slash") -> void:
	## Ground takeoff shock-puff + 5 velocity-stretched speed-streak needles along dash direction.
	_ensure_particle_kit()
	var kit_style := _normalize_kit_style(style)
	var cols := _style_magic_colors(kit_style)
	_particle_kit.spawn_dash_takeoff_burst(from_pos, to_pos, kit_style)
	_spawn_shader_ring_quad(from_pos, cols[0], cols[1], 0.74, 0.24, 6.0, 0.15, 0.34, -0.06)


func spawn_combo_hit_vfx(
	attacker_pos: Vector3,
	target_pos: Vector3,
	style: String = "slash",
	hit_idx: int = 0,
	total_hits: int = 1,
	intensity: float = 1.0
) -> void:
	## Cycles crisp slash roll angles + directional 4-layer hurt impact; adds intersecting X-cross slash + shockwave on multi-hit finisher.
	_ensure_particle_kit()
	var kit_style := _normalize_kit_style(style)
	var cols := _style_magic_colors(kit_style)
	var scale_i := clampf(intensity, 0.65, 1.45)
	var roll_angles: Array[float] = [-32.0, 36.0, -4.0, 50.0]
	var rz := roll_angles[posmod(hit_idx, 4)]

	_spawn_shader_slash_quad(target_pos, cols[1], cols[0], 0.96 * scale_i, 0.24, rz, 0.48)

	var dir := target_pos - attacker_pos
	if dir.length_squared() < 0.001:
		dir = Vector3(-1.0, 0.2, 0.1)
	var hurt_style := "blade"
	if kit_style == "thunder":
		hurt_style = "thunder"
	elif kit_style == "flame":
		hurt_style = "fire"
	spawn_hurt_impact(target_pos, dir.normalized() + Vector3(0.0, 0.22, 0.12), hurt_style, scale_i)

	if hit_idx == total_hits - 1 and total_hits >= 2:
		_spawn_shader_slash_quad(target_pos, cols[1], cols[0], 1.12 * scale_i, 0.28, -36.0, 0.50)
		_spawn_shader_slash_quad(target_pos, cols[1], cols[0], 1.12 * scale_i, 0.28, 36.0, 0.50)
		_spawn_shader_ring_quad(target_pos, cols[0], cols[1], 1.18 * scale_i, 0.38, 10.0, 0.46, 0.42, -0.14)


func _spawn_beam_strip(
	from_pt: Vector3,
	to_pt: Vector3,
	thickness: float,
	core_col: Color,
	aura_col: Color,
	beam_mode: float,
	dur: float,
	peak_alpha: float = 0.48,
	scroll_speed: float = 8.0
) -> void:
	var span := maxf(0.35, from_pt.distance_to(to_pt))
	var quad := QuadMesh.new()
	quad.size = Vector2(span, clampf(thickness, 0.18, 1.45))
	var mat := _make_energy_beam_mat(core_col, aura_col, beam_mode, peak_alpha, scroll_speed)
	var mi := MeshInstance3D.new()
	mi.mesh = quad
	mi.material_override = mat
	mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	mi.position = (from_pt + to_pt) * 0.5
	var delta_v := to_pt - from_pt
	var ang_z := atan2(delta_v.y, delta_v.x)
	mi.rotation = Vector3(-0.18, 0.0, ang_z)
	add_child(mi)
	if not is_inside_tree():
		mi.queue_free()
		return
	var tw := create_tween()
	if mat is ShaderMaterial:
		tw.tween_method(func(v: float): (mat as ShaderMaterial).set_shader_parameter("progress", v), 0.0, 1.0, dur)
	else:
		tw.tween_property(mat, "albedo_color:a", 0.0, dur)
	tw.tween_callback(mi.queue_free)


func spawn_traveling_projectile_vfx(
	from_pos: Vector3,
	to_pos: Vector3,
	elem_type: String = "fire",
	travel_sec: float = 0.20,
	intensity: float = 1.0
) -> void:
	## Launches a visible 3D traveling elemental construct from caster to target over `travel_sec`
	## using `vfx_energy_beam.gdshader` + wake particles, auto-freeing cleanly on arrival.
	_ensure_particle_kit()
	var dur := maxf(0.08, travel_sec)
	var scale_i := clampf(intensity, 0.70, 1.55)
	var key := elem_type.strip_edges().to_lower()
	var start_p := from_pos + Vector3(0.0, 1.15, 0.20)
	var end_p := to_pos + Vector3(0.0, 1.18, 0.20)
	var dir := end_p - start_p
	var dir_n := dir.normalized() if dir.length_squared() > 0.0001 else Vector3(-1.0, 0.0, 0.0)
	var ang_z := atan2(dir.y, dir.x)

	if key == "lightning" or key == "thunder":
		var core_c := Color(0.95, 0.99, 1.0)
		var aura_c := Color(0.30, 0.88, 1.0)
		_spawn_beam_strip(start_p, end_p, 0.68 * scale_i, core_c, aura_c, 1.0, dur + 0.14, 0.50, 12.0)
		_particle_kit.spawn_projectile_wake((start_p + end_p) * 0.5, dir_n, "thunder", 6)
		# Vertical sky-thunder pillar striking down onto target_pos
		var sky_top := to_pos + Vector3(0.0, 5.8, 0.18)
		var sky_bot := to_pos + Vector3(0.0, 0.15, 0.18)
		var strike_pillar := func() -> void:
			if not is_instance_valid(self) or not is_inside_tree():
				return
			_spawn_beam_strip(sky_top, sky_bot, 0.92 * scale_i, core_c, aura_c, 1.0, 0.26, 0.50, 14.0)
			_spawn_shader_ring_quad(to_pos, aura_c, core_c, 1.05 * scale_i, 0.34, 12.0, 0.38, 0.40, -0.14)
		if is_inside_tree():
			var ptw := create_tween()
			ptw.tween_interval(dur * 0.65)
			ptw.tween_callback(strike_pillar)
		return

	if key == "ice" or key == "frost":
		var core_i := Color(0.94, 1.0, 1.0)
		var aura_i := Color(0.42, 0.90, 1.0)
		var arcs: Array[float] = [0.55, 1.08, 0.72]
		var z_offs: Array[float] = [-0.22, 0.04, 0.24]
		for li in range(3):
			var lance := Node3D.new()
			lance.position = start_p + Vector3(0.0, 0.0, z_offs[li])
			var qm := QuadMesh.new()
			qm.size = Vector2(1.18 * scale_i, 0.34 * scale_i)
			var lmat := _make_energy_beam_mat(core_i, aura_i, 0.0, 0.48, 8.0)
			var lmi := MeshInstance3D.new()
			lmi.mesh = qm
			lmi.material_override = lmat
			lmi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
			lance.add_child(lmi)
			add_child(lance)
			if not is_inside_tree():
				lance.queue_free()
				continue
			var p0 := lance.position
			var p2 := end_p + Vector3(0.0, 0.0, z_offs[li] * 0.4)
			var p1 := (p0 + p2) * 0.5 + Vector3(0.0, arcs[li], z_offs[li] * 0.6)
			var tw := create_tween()
			tw.tween_method(func(u: float) -> void:
				var inv := 1.0 - u
				var pt := inv * inv * p0 + 2.0 * inv * u * p1 + u * u * p2
				var tang := 2.0 * inv * (p1 - p0) + 2.0 * u * (p2 - p1)
				lance.position = pt
				if tang.length_squared() > 0.0001:
					lance.rotation = Vector3(-0.14, 0.0, atan2(tang.y, tang.x))
				if lmat is ShaderMaterial:
					(lmat as ShaderMaterial).set_shader_parameter("progress", u)
			, 0.0, 1.0, dur + float(li) * 0.03)
			tw.tween_callback(lance.queue_free)
		_particle_kit.spawn_projectile_wake(start_p.lerp(end_p, 0.5), dir_n, "frost", 7)
		return

	if key == "light":
		var core_l := Color(1.0, 0.99, 0.88)
		var aura_l := Color(1.0, 0.82, 0.32)
		_spawn_beam_strip(start_p, end_p, 0.62 * scale_i, core_l, aura_l, 2.0, dur + 0.14, 0.48, 9.0)
		for ti in range(3):
			var seal := MeshInstance3D.new()
			var sq := QuadMesh.new()
			sq.size = Vector2(0.54, 0.72) * scale_i
			seal.mesh = sq
			var smat := _make_energy_beam_mat(core_l, aura_l, 2.0, 0.46, 6.0)
			seal.material_override = smat
			seal.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
			seal.position = start_p + Vector3(0.0, float(ti - 1) * 0.24, 0.08 * float(ti))
			add_child(seal)
			if not is_inside_tree():
				seal.queue_free()
				continue
			var tw := create_tween().set_parallel(true)
			tw.tween_property(seal, "position", end_p, dur).set_delay(float(ti) * 0.03).set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_IN)
			tw.tween_property(seal, "rotation:z", TAU * 1.2, dur + 0.06)
			tw.chain().tween_callback(seal.queue_free)
		_particle_kit.spawn_projectile_wake(start_p.lerp(end_p, 0.45), dir_n, "slash", 6)
		return

	# Traveling projectile body for fire/flame, wind, or void/dark
	var core_p := Color(1.0, 0.96, 0.78)
	var aura_p := Color(1.0, 0.42, 0.14)
	var b_mode := 3.0
	var wake_style := "flame"
	var spin_z := 0.0
	if key == "wind":
		core_p = Color(0.92, 1.0, 0.94)
		aura_p = Color(0.32, 0.94, 0.68)
		b_mode = 0.0
		wake_style = "heal"
		spin_z = TAU * 2.2
	elif key == "void" or key == "dark":
		core_p = Color(0.96, 0.84, 1.0)
		aura_p = Color(0.66, 0.22, 0.94)
		b_mode = 3.0
		wake_style = "void"
		spin_z = -TAU * 1.4

	var proj := Node3D.new()
	proj.position = start_p
	proj.rotation = Vector3(-0.14, 0.0, ang_z)

	var orb_m := MeshInstance3D.new()
	var sm := SphereMesh.new()
	sm.radius = 0.22 * scale_i
	sm.height = 0.44 * scale_i
	sm.radial_segments = 10
	sm.rings = 6
	orb_m.mesh = sm
	var omat := StandardMaterial3D.new()
	omat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	omat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	omat.blend_mode = BaseMaterial3D.BLEND_MODE_ADD
	omat.depth_draw_mode = BaseMaterial3D.DEPTH_DRAW_DISABLED
	omat.albedo_color = Color(core_p.r, core_p.g, core_p.b, 0.48)
	omat.emission_enabled = true
	omat.emission = core_p.lerp(aura_p, 0.4)
	omat.emission_energy_multiplier = 1.65
	omat.render_priority = 4
	orb_m.material_override = omat
	orb_m.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	proj.add_child(orb_m)

	var tail_m := MeshInstance3D.new()
	var tq := QuadMesh.new()
	tq.size = Vector2(1.55 * scale_i, 0.56 * scale_i)
	tail_m.mesh = tq
	var tmat := _make_energy_beam_mat(core_p, aura_p, b_mode, 0.48, 10.0)
	tail_m.material_override = tmat
	tail_m.position = Vector3(-0.52 * scale_i, 0.0, 0.0)
	tail_m.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	proj.add_child(tail_m)
	add_child(proj)

	_particle_kit.spawn_projectile_wake(start_p.lerp(end_p, 0.35), dir_n, wake_style, 6)
	if not is_inside_tree():
		proj.queue_free()
		return
	var p1_arc := (start_p + end_p) * 0.5 + Vector3(0.0, 0.48 if key == "wind" else 0.28, 0.10)
	var tw := create_tween()
	tw.tween_method(func(u: float) -> void:
		var inv := 1.0 - u
		var pt := inv * inv * start_p + 2.0 * inv * u * p1_arc + u * u * end_p
		if key == "wind":
			pt.y += sin(u * TAU) * 0.22
		proj.position = pt
		if spin_z != 0.0:
			orb_m.rotation.z = spin_z * u
		if tmat is ShaderMaterial:
			(tmat as ShaderMaterial).set_shader_parameter("progress", u)
	, 0.0, 1.0, dur)
	tw.tween_callback(func() -> void:
		if is_instance_valid(_particle_kit):
			_particle_kit.spawn_projectile_wake(end_p, dir_n, wake_style, 5)
		if is_instance_valid(proj):
			proj.queue_free()
	)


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
	is_heal: bool = false,
	combo_hit_idx: int = 0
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
	var fan_x := float(posmod(combo_hit_idx, 3) - 1) * 0.34 if combo_hit_idx > 0 else randf_range(-0.16, 0.16)
	var fan_y := float(maxi(0, combo_hit_idx)) * 0.24
	lbl.position = world_pos + Vector3(fan_x, 2.05 + fan_y, 0.42 + float(maxi(0, combo_hit_idx)) * 0.03)
	lbl.scale = Vector3.ONE * 0.68
	add_child(lbl)

	if not is_inside_tree():
		lbl.queue_free()
		return
	var tw := create_tween().set_parallel(true)
	tw.tween_property(lbl, "position:y", lbl.position.y + (1.12 if not is_heal else 0.98), 0.85).set_ease(Tween.EASE_OUT).set_trans(Tween.TRANS_CUBIC)
	var peak_sc := 1.24 if (is_break or is_weakness) else 1.14
	tw.tween_property(lbl, "scale", Vector3.ONE * peak_sc, 0.09).set_ease(Tween.EASE_OUT).set_trans(Tween.TRANS_BACK)
	tw.tween_property(lbl, "scale", Vector3.ONE, 0.15).set_delay(0.09).set_ease(Tween.EASE_OUT).set_trans(Tween.TRANS_QUAD)
	tw.tween_property(lbl, "modulate:a", 0.0, 0.32).set_delay(0.58)
	tw.chain().tween_callback(lbl.queue_free)
