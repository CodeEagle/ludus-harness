class_name HD2DParticleVFXKit
extends Node3D
## LUDUS-HARNESS v8.0 — Book-Grounded HD-2D Particle & Hurt-Impact VFX Kit (`HD2D-PARTICLE-CRAFT-01`)
## Grounded in:
##   - Steve Swink (*Game Feel*): 4-beat impact arc (Contact Starburst -> Directional Cone -> Debris -> Afterglow)
##   - Richard Williams & Thomas/Johnston: Non-linear exponential drag (`fast-out, slow-decay`),
##     punch-and-taper scale curves (`0.25 -> 1.35 -> 0.0`), 3:1 Hero/Mid/Micro size hierarchy, floor bounce
##   - James Gurney (*Color and Light*) & Bruce Block: Dual-layer dark ink/smoke contrast backing behind
##     additive sparks + 3-stop blackbody temperature ramp (white-hot -> elemental hue -> dark ember)
## 100% WebGL2 Compatibility-safe, zero external textures required (uses `hd2d_vfx_particle.gdshader`).

@export var particle_shader_path: String = "res://shaders/hd2d_vfx_particle.gdshader"

const _HURT_PALETTES: Dictionary = {
	"blade": {
		"hot": Color(1.0, 0.99, 0.90, 1.0),
		"mid": Color(1.0, 0.78, 0.28, 1.0),
		"cool": Color(0.86, 0.28, 0.14, 1.0),
		"smoke": Color(0.10, 0.09, 0.13, 0.44),
		"light": Color(1.0, 0.86, 0.48),
	},
	"fire": {
		"hot": Color(1.0, 0.98, 0.84, 1.0),
		"mid": Color(1.0, 0.48, 0.14, 1.0),
		"cool": Color(0.55, 0.10, 0.08, 1.0),
		"smoke": Color(0.14, 0.07, 0.06, 0.48),
		"light": Color(1.0, 0.56, 0.20),
	},
	"thunder": {
		"hot": Color(0.95, 0.99, 1.0, 1.0),
		"mid": Color(0.32, 0.88, 1.0, 1.0),
		"cool": Color(0.14, 0.34, 0.78, 1.0),
		"smoke": Color(0.08, 0.12, 0.20, 0.44),
		"light": Color(0.45, 0.90, 1.0),
	},
	"player_hurt": {
		"hot": Color(1.0, 0.92, 0.88, 1.0),
		"mid": Color(1.0, 0.26, 0.24, 1.0),
		"cool": Color(0.46, 0.05, 0.09, 1.0),
		"smoke": Color(0.22, 0.04, 0.08, 0.48),
		"light": Color(1.0, 0.32, 0.28),
	},
	"break": {
		"hot": Color(1.0, 0.99, 0.92, 1.0),
		"mid": Color(1.0, 0.84, 0.28, 1.0),
		"cool": Color(0.30, 0.96, 0.78, 1.0),
		"smoke": Color(0.10, 0.13, 0.18, 0.46),
		"light": Color(1.0, 0.88, 0.42),
	},
	"heal": {
		"hot": Color(0.94, 1.0, 0.96, 1.0),
		"mid": Color(0.34, 0.96, 0.72, 1.0),
		"cool": Color(0.16, 0.62, 0.74, 1.0),
		"smoke": Color(0.08, 0.22, 0.20, 0.45),
		"light": Color(0.38, 0.98, 0.74),
	},
}

const _SKILL_PALETTES: Dictionary = {
	"slash": {
		"hot": Color(1.0, 0.99, 0.90, 1.0),
		"mid": Color(1.0, 0.78, 0.28, 1.0),
		"cool": Color(0.86, 0.28, 0.14, 1.0),
		"smoke": Color(0.10, 0.09, 0.13, 0.42),
		"light": Color(1.0, 0.86, 0.48),
	},
	"flame": {
		"hot": Color(1.0, 0.98, 0.82, 1.0),
		"mid": Color(1.0, 0.44, 0.12, 1.0),
		"cool": Color(0.58, 0.10, 0.06, 1.0),
		"smoke": Color(0.14, 0.07, 0.06, 0.48),
		"light": Color(1.0, 0.52, 0.18),
	},
	"thunder": {
		"hot": Color(0.95, 0.99, 1.0, 1.0),
		"mid": Color(0.32, 0.88, 1.0, 1.0),
		"cool": Color(0.14, 0.34, 0.78, 1.0),
		"smoke": Color(0.08, 0.12, 0.20, 0.44),
		"light": Color(0.45, 0.90, 1.0),
	},
	"frost": {
		"hot": Color(0.96, 1.0, 1.0, 1.0),
		"mid": Color(0.44, 0.88, 1.0, 1.0),
		"cool": Color(0.18, 0.46, 0.86, 1.0),
		"smoke": Color(0.08, 0.16, 0.26, 0.38),
		"light": Color(0.52, 0.92, 1.0),
	},
	"heal": {
		"hot": Color(0.94, 1.0, 0.96, 1.0),
		"mid": Color(0.34, 0.96, 0.72, 1.0),
		"cool": Color(0.16, 0.62, 0.74, 1.0),
		"smoke": Color(0.08, 0.22, 0.20, 0.36),
		"light": Color(0.38, 0.98, 0.74),
	},
	"void": {
		"hot": Color(0.96, 0.88, 1.0, 1.0),
		"mid": Color(0.64, 0.26, 0.92, 1.0),
		"cool": Color(0.20, 0.08, 0.42, 1.0),
		"smoke": Color(0.06, 0.04, 0.10, 0.54),
		"light": Color(0.72, 0.36, 0.96),
	},
}

static var _hitstop_token: int = 0

var _shader: Shader = null
var _quad_mesh: QuadMesh = null
var _rng := RandomNumberGenerator.new()
var _particles: Array[Dictionary] = []
var _lights: Array[Dictionary] = []
var _last_ticks_usec: int = 0


func _ready() -> void:
	process_mode = Node.PROCESS_MODE_ALWAYS
	_last_ticks_usec = Time.get_ticks_usec()
	_rng.randomize()
	_ensure_assets()


func _exit_tree() -> void:
	Engine.time_scale = 1.0


static func trigger_hitstop(tree: SceneTree, duration_sec: float = 0.06, time_scale: float = 0.08) -> void:
	## Monotonic-token hitstop guard: overlapping hits extend cleanly without premature time_scale restore.
	if tree == null:
		return
	_hitstop_token += 1
	var my_token := _hitstop_token
	Engine.time_scale = clampf(time_scale, 0.02, 1.0)
	var timer := tree.create_timer(maxf(0.01, duration_sec), true, false, true)
	timer.timeout.connect(func() -> void:
		if _hitstop_token == my_token:
			Engine.time_scale = 1.0
	)


func _ensure_assets() -> void:
	if _shader == null and ResourceLoader.exists(particle_shader_path):
		_shader = ResourceLoader.load(particle_shader_path) as Shader
	if _quad_mesh == null:
		_quad_mesh = QuadMesh.new()
		_quad_mesh.size = Vector2(1.0, 1.0)


func _make_particle_mat(shape_mode: int, tint: Color, core: Color, boost: float, additive: bool, billboard: bool = true, roll_rad: float = 0.0, billboard_flag_override: float = -1.0) -> Material:
	var bf := billboard_flag_override if billboard_flag_override >= 0.0 else (1.0 if billboard else 0.0)
	if _shader != null:
		var sm := ShaderMaterial.new()
		sm.shader = _shader
		sm.set_shader_parameter("shape_mode", shape_mode)
		sm.set_shader_parameter("tint_color", tint)
		sm.set_shader_parameter("core_color", core)
		sm.set_shader_parameter("emission_boost", boost)
		sm.set_shader_parameter("pixel_steps", 22.0 if shape_mode != 3 else 18.0)
		sm.set_shader_parameter("billboard_mode_flag", bf)
		sm.set_shader_parameter("roll_rad", roll_rad)
		# Note: additive blend is controlled cleanly via bright emission + alpha for WebGL2 compatibility
		if not additive:
			sm.render_priority = 2
		else:
			sm.render_priority = 4
		return sm
	var m := StandardMaterial3D.new()
	m.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	m.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	m.albedo_color = tint
	if additive:
		m.blend_mode = BaseMaterial3D.BLEND_MODE_ADD
	if bf > 1.5:
		m.billboard_mode = BaseMaterial3D.BILLBOARD_FIXED_Y
	elif bf > 0.5:
		m.billboard_mode = BaseMaterial3D.BILLBOARD_ENABLED
	m.depth_draw_mode = BaseMaterial3D.DEPTH_DRAW_DISABLED
	return m


func _spawn_transient_light(pos: Vector3, color: Color, energy: float, range_m: float, life_sec: float) -> void:
	## Caps active transient VFX OmniLight3Ds to <= 2 for WebGL2 GL Compatibility 8-light-per-mesh safety.
	while _lights.size() >= 2:
		var oldest: Dictionary = _lights[0]
		_lights.remove_at(0)
		var old_lt: Node = oldest.get("node", null)
		if is_instance_valid(old_lt):
			if old_lt is Node3D:
				(old_lt as Node3D).visible = false
			if old_lt.get_parent() == self:
				remove_child(old_lt)
			old_lt.queue_free()
	var fl := OmniLight3D.new()
	fl.position = pos
	fl.light_color = color
	fl.light_energy = energy
	fl.omni_range = range_m
	fl.omni_attenuation = 1.6
	add_child(fl)
	_lights.append({"node": fl, "age": 0.0, "life": life_sec, "peak": energy})


func clear_all() -> void:
	for p in _particles:
		var nd: Node = p.get("node", null)
		if is_instance_valid(nd):
			nd.queue_free()
	_particles.clear()
	for le in _lights:
		var lt: Node = le.get("node", null)
		if is_instance_valid(lt):
			lt.queue_free()
	_lights.clear()


func spawn_hurt_impact(
	world_pos: Vector3,
	hit_dir: Vector3 = Vector3(-1.0, 0.25, 0.15),
	style: String = "blade",
	intensity: float = 1.0
) -> void:
	## Spawns the full 4-Layer Book-Grounded Hurt/Hit VFX Stack at `world_pos`:
	##   Layer 1: Contact 4-Point Hit-Spark Starburst + transient point flash (Swink Contact Beat)
	##   Layer 2: Dark Ink/Smoke Contrast Backing Puffs (Gurney Figure-Ground Separation)
	##   Layer 3: Directional Velocity-Stretched Needle Sparks w/ Exponential Drag & Blackbody Ramp
	##   Layer 4: Log-Normal Floor-Bouncing Hurt Shards / Embers / Crimson Droplets
	_ensure_assets()
	var pal: Dictionary = _HURT_PALETTES.get(style.to_lower(), _HURT_PALETTES["blade"])
	var dir_n := hit_dir.normalized() if hit_dir.length_squared() > 0.001 else Vector3(-1.0, 0.2, 0.1).normalized()
	var scale_i := clampf(intensity, 0.65, 1.85)
	var center := Vector3(world_pos.x, maxf(1.25, world_pos.y), world_pos.z + 0.32)

	# LAYER 1: Contact Starburst Cross (2 counter-rotated overlapping crosses -> razor-sharp 8-point Octopath flash!)
	for c_idx in range(2):
		var star := MeshInstance3D.new()
		star.mesh = _quad_mesh
		star.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		var star_col: Color = pal["mid"] if c_idx == 0 else pal["hot"]
		var star_roll := _rng.randf_range(-0.18, 0.18) + (0.785398 if c_idx == 1 else 0.0)
		var mat := _make_particle_mat(1, star_col, pal["hot"], 1.85 if c_idx == 0 else 2.05, true, true, star_roll)
		star.material_override = mat
		star.position = center + Vector3(0.0, 0.0, 0.08 * float(c_idx))
		var base_sz := (1.72 if c_idx == 0 else 1.12) * scale_i
		star.scale = Vector3(base_sz * 0.25, base_sz * 0.25, 1.0)
		add_child(star)
		_particles.append({
			"kind": "starburst",
			"node": star,
			"mat": mat,
			"age": 0.0,
			"life": (0.19 if c_idx == 0 else 0.14) * lerpf(1.0, 1.25, scale_i - 1.0),
			"peak_scale": base_sz,
			"hot": pal["hot"],
			"mid": pal["mid"],
			"cool": pal["cool"],
			"vel": Vector3.ZERO,
			"drag": 0.0,
			"gravity": 0.0,
			"floor_bounce": false,
		})

	# LAYER 2: Dark Ink / Smoke Contrast Backing (feathered puffs offset along recoil vector behind sparks so face stays crisp!)
	var smoke_count := int(round(5.0 * scale_i))
	for si in range(smoke_count):
		var sm := MeshInstance3D.new()
		sm.mesh = _quad_mesh
		sm.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		var s_col: Color = pal["smoke"]
		var smat := _make_particle_mat(3, s_col, s_col, 0.85, false, true, _rng.randf_range(0.0, TAU))
		sm.material_override = smat
		sm.position = center + dir_n * 0.28 + Vector3(_rng.randf_range(-0.26, 0.26), _rng.randf_range(-0.22, 0.24), -0.22)
		var s_vel := (dir_n * _rng.randf_range(1.2, 2.8)) + Vector3(_rng.randf_range(-0.9, 0.9), _rng.randf_range(0.35, 1.35), _rng.randf_range(-0.25, 0.25))
		var peak := _rng.randf_range(0.45, 0.88) * scale_i
		sm.scale = Vector3(peak * 0.3, peak * 0.3, 1.0)
		add_child(sm)
		_particles.append({
			"kind": "smoke",
			"node": sm,
			"mat": smat,
			"age": 0.0,
			"life": _rng.randf_range(0.32, 0.56),
			"peak_scale": peak,
			"hot": s_col,
			"mid": s_col,
			"cool": Color(s_col.r, s_col.g, s_col.b, 0.0),
			"vel": s_vel,
			"drag": 3.8,
			"gravity": -0.65, # gentle upward smoke buoyancy
			"floor_bounce": false,
		})

	# LAYER 3: Directional Ballistic Velocity-Stretched Sparks (tight ±34 deg cone, exponential fast-out drag!)
	var spark_count := int(round(16.0 * scale_i))
	for ki in range(spark_count):
		var sp := MeshInstance3D.new()
		sp.mesh = _quad_mesh
		sp.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		var smat := _make_particle_mat(2, pal["hot"], pal["hot"], 2.35, true, false)
		sp.material_override = smat
		sp.position = center + Vector3(_rng.randf_range(-0.14, 0.14), _rng.randf_range(-0.14, 0.14), _rng.randf_range(-0.08, 0.12))
		# Directional recoil cone around hit_dir (swirling micro-sparks + 2-3 Hero long needles!)
		var cone_spread := 0.58 if ki < spark_count - 3 else 1.25
		var spread_v := Vector3(
			_rng.randf_range(-cone_spread, cone_spread),
			_rng.randf_range(-cone_spread * 0.7, cone_spread * 1.1),
			_rng.randf_range(-0.35, 0.45)
		)
		var flight_dir := (dir_n + spread_v).normalized()
		# Log-normal 3:1 Hero / Mid / Micro size & speed hierarchy (Williams/Thomas-Johnston!)
		var is_hero := (ki % 5 == 0)
		var spd := _rng.randf_range(9.5, 14.5) if is_hero else _rng.randf_range(5.2, 9.8)
		var w_sz := (_rng.randf_range(0.18, 0.28) if is_hero else _rng.randf_range(0.08, 0.15)) * scale_i
		var l_sz := (_rng.randf_range(0.72, 1.18) if is_hero else _rng.randf_range(0.32, 0.62)) * scale_i
		sp.scale = Vector3(w_sz, l_sz, 1.0)
		_align_quad_y_to_vel(sp, flight_dir)
		add_child(sp)
		_particles.append({
			"kind": "needle",
			"node": sp,
			"mat": smat,
			"age": 0.0,
			"life": _rng.randf_range(0.24, 0.44),
			"peak_scale": w_sz,
			"len_scale": l_sz,
			"hot": pal["hot"],
			"mid": pal["mid"],
			"cool": pal["cool"],
			"vel": flight_dir * spd,
			"drag": 6.4, # Explosive fast-out, snappy deceleration!
			"gravity": 10.5,
			"floor_bounce": false,
		})

	# LAYER 4: Ground-Bouncing Hurt Shards / Glowing Embers / Ink Droplets (secondary motion arcs!)
	var debris_count := int(round(9.0 * scale_i))
	for di in range(debris_count):
		var db := MeshInstance3D.new()
		db.mesh = _quad_mesh
		db.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		var shape_id := 3 if (style == "break" or di % 3 == 0) else 0
		var d_col: Color = pal["mid"] if (di % 2 == 0) else pal["cool"]
		var dmat := _make_particle_mat(shape_id, d_col, pal["hot"], 1.85, true, true, _rng.randf_range(0.0, TAU))
		db.material_override = dmat
		db.position = center + Vector3(_rng.randf_range(-0.22, 0.22), _rng.randf_range(-0.18, 0.22), _rng.randf_range(-0.15, 0.20))
		var d_vel := (dir_n * _rng.randf_range(2.2, 5.4)) + Vector3(_rng.randf_range(-1.8, 1.8), _rng.randf_range(2.4, 5.2), _rng.randf_range(-1.2, 1.2))
		var d_sz := _rng.randf_range(0.11, 0.26) * scale_i
		db.scale = Vector3(d_sz, d_sz, 1.0)
		add_child(db)
		_particles.append({
			"kind": "debris",
			"node": db,
			"mat": dmat,
			"age": 0.0,
			"life": _rng.randf_range(0.48, 0.82),
			"peak_scale": d_sz,
			"hot": pal["hot"],
			"mid": d_col,
			"cool": pal["cool"],
			"vel": d_vel,
			"drag": 1.6,
			"gravity": 13.5,
			"floor_bounce": true,
		})

	# Transient impact point light flash (capped <= 2 active transient lights for WebGL2!)
	_spawn_transient_light(
		center + Vector3(0.0, 0.15, 0.45),
		pal["light"],
		4.6 * scale_i,
		6.5 * scale_i,
		0.22
	)


func spawn_elemental_skill_burst(
	world_pos: Vector3,
	style: String = "slash",
	intensity: float = 1.0,
	target_pos: Vector3 = Vector3.ZERO
) -> void:
	## Spawns multi-stage elemental skill VFX ("slash", "flame", "thunder", "frost", "heal", "void")
	## using the dual-clock unscaled particle pipeline and WebGL2-capped transient lighting.
	_ensure_assets()
	var key := style.to_lower()
	var pal: Dictionary = _SKILL_PALETTES.get(key, _SKILL_PALETTES["slash"])
	var scale_i := clampf(intensity, 0.65, 2.0)
	var center := Vector3(world_pos.x, maxf(1.0, world_pos.y), world_pos.z + 0.25)
	var aim_dir := (target_pos - world_pos) if target_pos != Vector3.ZERO else Vector3(-1.0, 0.25, 0.0)
	if aim_dir.length_squared() < 0.001:
		aim_dir = Vector3(-1.0, 0.25, 0.0)
	aim_dir = aim_dir.normalized()

	# Core starburst flash(es) — crisp small white-hot core + moderated outer halo (prevents overexposure)
	var burst_cnt := 3 if key in ["thunder", "void", "flame"] else 2
	for bi in range(burst_cnt):
		var st := MeshInstance3D.new()
		st.mesh = _quad_mesh
		st.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		var roll := _rng.randf_range(-0.35, 0.35) + float(bi) * 0.62
		var is_core := (bi == 0)
		var st_tint: Color = pal["hot"] if is_core else (pal["mid"] if bi == 1 else pal["cool"])
		var st_boost := 1.65 if is_core else 1.32
		var mat := _make_particle_mat(1, st_tint, pal["hot"], st_boost, true, true, roll)
		st.material_override = mat
		st.position = center + Vector3(_rng.randf_range(-0.18, 0.18), _rng.randf_range(-0.08, 0.28), 0.05 * float(bi))
		var b_sz := (0.64 if is_core else (1.16 - 0.16 * float(bi))) * scale_i
		st.scale = Vector3(b_sz * 0.25, b_sz * 0.25, 1.0)
		add_child(st)
		_particles.append({
			"kind": "starburst",
			"node": st,
			"mat": mat,
			"age": 0.0,
			"life": (0.20 + 0.04 * float(bi)) * lerpf(1.0, 1.15, scale_i - 1.0),
			"peak_scale": b_sz,
			"max_alpha": 0.78 if is_core else 0.68,
			"hot": pal["hot"] if is_core else pal["mid"],
			"mid": pal["mid"],
			"cool": pal["cool"],
			"vel": Vector3.ZERO,
			"drag": 0.0,
			"gravity": 0.0,
			"floor_bounce": false,
		})

	# Contrast ink/smoke ring (Gurney figure-ground separation)
	var smoke_n := int(round(5.0 * scale_i))
	for si in range(smoke_n):
		var sm := MeshInstance3D.new()
		sm.mesh = _quad_mesh
		sm.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		var s_col: Color = pal["smoke"]
		var smat := _make_particle_mat(3, s_col, s_col, 0.9, false, true, _rng.randf_range(0.0, TAU))
		sm.material_override = smat
		var ang := (TAU * float(si)) / float(max(1, smoke_n)) + _rng.randf_range(-0.2, 0.2)
		var radial := Vector3(cos(ang), _rng.randf_range(0.15, 0.75), sin(ang) * 0.45)
		sm.position = center + Vector3(cos(ang) * 0.28, _rng.randf_range(-0.15, 0.28), -0.18)
		var peak := _rng.randf_range(0.52, 0.95) * scale_i
		sm.scale = Vector3(peak * 0.3, peak * 0.3, 1.0)
		add_child(sm)
		_particles.append({
			"kind": "smoke",
			"node": sm,
			"mat": smat,
			"age": 0.0,
			"life": _rng.randf_range(0.36, 0.62),
			"peak_scale": peak,
			"hot": s_col,
			"mid": s_col,
			"cool": Color(s_col.r, s_col.g, s_col.b, 0.0),
			"vel": radial * _rng.randf_range(1.4, 3.0),
			"drag": 3.4,
			"gravity": -0.8,
			"floor_bounce": false,
		})

	# Elemental directional needles / vortex pillars / blossom motes (saturated mid-hue sparks, capped alpha <= 0.76)
	var needle_n := int(round(12.0 * scale_i))
	for ki in range(needle_n):
		var use_orb := (key == "heal" and ki % 2 == 0) or (key == "frost" and ki % 3 == 0)
		var sp := MeshInstance3D.new()
		sp.mesh = _quad_mesh
		sp.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		var shape_i := 0 if use_orb else 2
		var smat := _make_particle_mat(shape_i, pal["mid"], pal["hot"], 1.55, true, use_orb)
		sp.material_override = smat
		var ang2 := (TAU * float(ki)) / float(max(1, needle_n))
		var flight_dir: Vector3
		var spd: float
		var grav := 6.5
		if key == "thunder":
			# Vertical lightning pillar streaks + radial shock
			var is_pillar := (ki < 6)
			sp.position = center + Vector3(_rng.randf_range(-0.45, 0.45), 2.4 if is_pillar else 0.0, _rng.randf_range(-0.25, 0.25))
			flight_dir = Vector3(_rng.randf_range(-0.15, 0.15), -1.0, 0.0).normalized() if is_pillar else Vector3(cos(ang2), _rng.randf_range(0.2, 0.9), sin(ang2) * 0.4).normalized()
			spd = _rng.randf_range(13.0, 18.0) if is_pillar else _rng.randf_range(7.0, 11.5)
			grav = 2.0
		elif key == "heal":
			# Rising bokeh blossoms & emerald light strands
			sp.position = center + Vector3(cos(ang2) * _rng.randf_range(0.25, 0.95), _rng.randf_range(-0.55, 0.15), sin(ang2) * 0.45)
			flight_dir = Vector3(cos(ang2) * 0.25, _rng.randf_range(0.85, 1.3), sin(ang2) * 0.15).normalized()
			spd = _rng.randf_range(2.6, 5.2)
			grav = -1.6
		elif key == "flame":
			# Spiraling upward ember vortex
			sp.position = center + Vector3(cos(ang2) * 0.32, _rng.randf_range(-0.35, 0.2), sin(ang2) * 0.25)
			flight_dir = Vector3(cos(ang2 + 0.8) * 0.7, _rng.randf_range(0.7, 1.4), sin(ang2 + 0.8) * 0.4).normalized()
			spd = _rng.randf_range(4.8, 9.5)
			grav = -2.2
		elif key == "frost":
			# Crystalline outward burst + slow hovering chill motes
			sp.position = center + Vector3(_rng.randf_range(-0.35, 0.35), _rng.randf_range(-0.2, 0.45), _rng.randf_range(-0.2, 0.2))
			flight_dir = Vector3(cos(ang2), _rng.randf_range(-0.2, 0.7), sin(ang2) * 0.5).normalized()
			spd = _rng.randf_range(3.8, 8.2)
			grav = 1.8
		elif key == "void":
			# Swirling dark-violet abyssal arcs
			sp.position = center + Vector3(cos(ang2) * 0.55, _rng.randf_range(-0.25, 0.45), sin(ang2) * 0.35)
			flight_dir = Vector3(cos(ang2 - 1.1) * 0.9, _rng.randf_range(0.1, 0.85), sin(ang2 - 1.1) * 0.5).normalized()
			spd = _rng.randf_range(5.5, 10.5)
			grav = 2.5
		else: # "slash"
			sp.position = center + Vector3(_rng.randf_range(-0.2, 0.2), _rng.randf_range(-0.2, 0.3), _rng.randf_range(-0.1, 0.15))
			flight_dir = (aim_dir + Vector3(cos(ang2) * 0.55, sin(ang2) * 0.45, _rng.randf_range(-0.2, 0.2))).normalized()
			spd = _rng.randf_range(8.0, 13.5)
			grav = 7.5

		var w_sz := _rng.randf_range(0.08, 0.18) * scale_i
		var l_sz := (_rng.randf_range(0.30, 0.72) if not use_orb else w_sz) * scale_i
		sp.scale = Vector3(w_sz, l_sz, 1.0)
		if not use_orb:
			_align_quad_y_to_vel(sp, flight_dir)
		add_child(sp)
		_particles.append({
			"kind": "debris" if use_orb else "needle",
			"node": sp,
			"mat": smat,
			"age": 0.0,
			"life": _rng.randf_range(0.30, 0.62),
			"peak_scale": w_sz,
			"len_scale": l_sz,
			"max_alpha": 0.76,
			"hot": pal["mid"],
			"mid": pal["mid"],
			"cool": pal["cool"],
			"vel": flight_dir * spd,
			"drag": 4.2 if key != "heal" else 1.8,
			"gravity": grav,
			"floor_bounce": false,
		})

	_spawn_transient_light(
		center + Vector3(0.0, 0.25, 0.5),
		pal["light"],
		2.8 * scale_i,
		6.2 * scale_i,
		0.24
	)


func spawn_shield_shatter_burst(world_pos: Vector3, intensity: float = 1.15) -> void:
	## Crystalline amber/gold shield-break burst: starburst flash, radial shard needles,
	## floor-bouncing crystalline facets, dark contrast puffs, and a crisp golden flash light.
	_ensure_assets()
	var scale_i := clampf(intensity, 0.75, 1.65)
	var center := Vector3(world_pos.x, maxf(1.15, world_pos.y), world_pos.z + 0.30)
	var hot_gold := Color(1.0, 0.99, 0.90, 1.0)
	var mid_amber := Color(1.0, 0.78, 0.22, 1.0)
	var deep_amber := Color(0.88, 0.42, 0.08, 1.0)
	var smoke_col := Color(0.14, 0.10, 0.06, 0.46)

	# 1. Crisp white-gold contact starburst cross
	for bi in range(2):
		var st := MeshInstance3D.new()
		st.mesh = _quad_mesh
		st.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		var roll := _rng.randf_range(-0.15, 0.15) + float(bi) * 0.785398
		var mat := _make_particle_mat(1, hot_gold if bi == 0 else mid_amber, hot_gold, 2.05 if bi == 0 else 1.72, true, true, roll)
		st.material_override = mat
		st.position = center + Vector3(0.0, 0.0, 0.06 * float(bi))
		var b_sz := (1.58 if bi == 0 else 1.12) * scale_i
		st.scale = Vector3(b_sz * 0.25, b_sz * 0.25, 1.0)
		add_child(st)
		_particles.append({
			"kind": "starburst",
			"node": st,
			"mat": mat,
			"age": 0.0,
			"life": 0.18 if bi == 0 else 0.24,
			"peak_scale": b_sz,
			"max_alpha": 0.84,
			"hot": hot_gold,
			"mid": mid_amber,
			"cool": deep_amber,
			"vel": Vector3.ZERO,
			"drag": 0.0,
			"gravity": 0.0,
			"floor_bounce": false,
		})

	# 2. Dark warm smoke backing puffs for crisp amber shard readability
	for si in range(4):
		var sm := MeshInstance3D.new()
		sm.mesh = _quad_mesh
		sm.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		var smat := _make_particle_mat(3, smoke_col, smoke_col, 0.85, false, true, _rng.randf_range(0.0, TAU))
		sm.material_override = smat
		var sang := (TAU * float(si)) / 4.0 + _rng.randf_range(-0.25, 0.25)
		sm.position = center + Vector3(cos(sang) * 0.25, _rng.randf_range(-0.12, 0.24), -0.18)
		var peak := _rng.randf_range(0.50, 0.84) * scale_i
		sm.scale = Vector3(peak * 0.3, peak * 0.3, 1.0)
		add_child(sm)
		_particles.append({
			"kind": "smoke",
			"node": sm,
			"mat": smat,
			"age": 0.0,
			"life": _rng.randf_range(0.32, 0.52),
			"peak_scale": peak,
			"hot": smoke_col,
			"mid": smoke_col,
			"cool": Color(smoke_col.r, smoke_col.g, smoke_col.b, 0.0),
			"vel": Vector3(cos(sang) * 2.1, _rng.randf_range(0.4, 1.3), sin(sang) * 0.9),
			"drag": 3.6,
			"gravity": -0.6,
			"floor_bounce": false,
		})

	# 3. Radial crystalline amber/gold needles
	var needle_n := int(round(12.0 * scale_i))
	for ki in range(needle_n):
		var sp := MeshInstance3D.new()
		sp.mesh = _quad_mesh
		sp.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		var nmat := _make_particle_mat(2, mid_amber, hot_gold, 2.0, true, false)
		sp.material_override = nmat
		var ang := (TAU * float(ki)) / float(maxi(1, needle_n)) + _rng.randf_range(-0.14, 0.14)
		var flight_dir := Vector3(cos(ang), sin(ang) * 0.85 + 0.28, _rng.randf_range(-0.35, 0.45)).normalized()
		var spd := _rng.randf_range(6.8, 12.2)
		var w_sz := _rng.randf_range(0.09, 0.17) * scale_i
		var l_sz := _rng.randf_range(0.38, 0.78) * scale_i
		sp.position = center + flight_dir * 0.18
		sp.scale = Vector3(w_sz, l_sz, 1.0)
		_align_quad_y_to_vel(sp, flight_dir)
		add_child(sp)
		_particles.append({
			"kind": "needle",
			"node": sp,
			"mat": nmat,
			"age": 0.0,
			"life": _rng.randf_range(0.26, 0.46),
			"peak_scale": w_sz,
			"len_scale": l_sz,
			"max_alpha": 0.85,
			"hot": hot_gold,
			"mid": mid_amber,
			"cool": deep_amber,
			"vel": flight_dir * spd,
			"drag": 5.2,
			"gravity": 9.8,
			"floor_bounce": false,
		})

	# 4. Faceted crystalline shards with lively floor bounce
	var shard_n := int(round(14.0 * scale_i))
	for di in range(shard_n):
		var sh := MeshInstance3D.new()
		sh.mesh = _quad_mesh
		sh.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		var shape_id := 7 if (di % 2 == 0) else 1
		var c_base := mid_amber if (di % 3 != 0) else hot_gold
		var shmat := _make_particle_mat(shape_id, c_base, hot_gold, 1.90, true, true, _rng.randf_range(0.0, TAU))
		sh.material_override = shmat
		var ang2 := (TAU * float(di)) / float(maxi(1, shard_n)) + _rng.randf_range(-0.22, 0.22)
		sh.position = center + Vector3(cos(ang2) * 0.26, _rng.randf_range(-0.18, 0.34), sin(ang2) * 0.22)
		var d_vel := Vector3(cos(ang2) * _rng.randf_range(2.8, 6.2), _rng.randf_range(2.8, 6.4), sin(ang2) * _rng.randf_range(1.6, 3.8))
		var d_sz := _rng.randf_range(0.14, 0.30) * scale_i
		sh.scale = Vector3(d_sz, d_sz, 1.0)
		add_child(sh)
		_particles.append({
			"kind": "debris",
			"node": sh,
			"mat": shmat,
			"age": 0.0,
			"life": _rng.randf_range(0.52, 0.88),
			"peak_scale": d_sz,
			"max_alpha": 0.88,
			"hot": hot_gold,
			"mid": mid_amber,
			"cool": deep_amber,
			"vel": d_vel,
			"drag": 1.35,
			"gravity": 14.2,
			"floor_bounce": true,
		})

	_spawn_transient_light(center + Vector3(0.0, 0.2, 0.45), Color(1.0, 0.86, 0.38), 4.8 * scale_i, 7.2 * scale_i, 0.26)


func spawn_energy_link_arc(
	from_pos: Vector3,
	to_pos: Vector3,
	color_a: Color = Color(1.0, 0.84, 0.34, 1.0),
	color_b: Color = Color(0.32, 0.96, 0.72, 1.0),
	count: int = 16
) -> void:
	## Resonant parabolic energy arc connecting an assisting ally to a target.
	_ensure_assets()
	var n := clampi(count, 6, 28)
	var p0 := Vector3(from_pos.x, maxf(1.05, from_pos.y + 1.05), from_pos.z + 0.22)
	var p2 := Vector3(to_pos.x, maxf(1.05, to_pos.y + 1.05), to_pos.z + 0.22)
	var span := p0.distance_to(p2)
	var apex_h := clampf(span * 0.28, 0.75, 2.35)
	var p1 := (p0 + p2) * 0.5 + Vector3(0.0, apex_h, 0.25)
	var hot_core := Color(1.0, 0.99, 0.92, 1.0)

	for i in range(n):
		var u := float(i) / float(maxi(1, n - 1))
		var inv := 1.0 - u
		var pt := inv * inv * p0 + 2.0 * inv * u * p1 + u * u * p2
		var tangent := (2.0 * inv * (p1 - p0) + 2.0 * u * (p2 - p1))
		if tangent.length_squared() < 0.0001:
			tangent = Vector3(1.0, 0.0, 0.0)
		tangent = tangent.normalized()
		var tint := color_a.lerp(color_b, u)
		var is_orb := (i % 2 == 0)
		var nd := MeshInstance3D.new()
		nd.mesh = _quad_mesh
		nd.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		var smat := _make_particle_mat(0 if is_orb else 2, tint, hot_core, 1.85, true, is_orb)
		nd.material_override = smat
		nd.position = pt + Vector3(_rng.randf_range(-0.08, 0.08), _rng.randf_range(-0.08, 0.08), 0.0)
		var w_sz := _rng.randf_range(0.18, 0.30) if is_orb else _rng.randf_range(0.10, 0.16)
		var l_sz := w_sz if is_orb else _rng.randf_range(0.45, 0.78)
		nd.scale = Vector3(w_sz, l_sz, 1.0)
		if not is_orb:
			_align_quad_y_to_vel(nd, tangent)
		add_child(nd)
		_particles.append({
			"kind": "debris" if is_orb else "needle",
			"node": nd,
			"mat": smat,
			"age": 0.0,
			"life": 0.34 + u * 0.22,
			"peak_scale": w_sz,
			"len_scale": l_sz,
			"max_alpha": 0.84,
			"hot": hot_core,
			"mid": tint,
			"cool": color_b if (i % 2 == 0) else color_a,
			"vel": tangent * _rng.randf_range(2.2, 4.4) + Vector3(0.0, _rng.randf_range(0.25, 0.85), 0.0),
			"drag": 2.6,
			"gravity": -0.45,
			"floor_bounce": false,
		})

	_spawn_transient_light(p1, color_a.lerp(color_b, 0.5), 3.2, 6.8, 0.28)


func spawn_ultimate_convergence(caster_pos: Vector3, target_pos: Vector3, style: String = "slash") -> void:
	## Ascending energy pillar motes at caster_pos + directional convergence burst rushing toward target_pos.
	_ensure_assets()
	var key := style.strip_edges().to_lower()
	var pal: Dictionary = _SKILL_PALETTES.get(key, _SKILL_PALETTES["slash"])
	var c_base := Vector3(caster_pos.x, maxf(0.12, caster_pos.y), caster_pos.z + 0.18)
	var t_mid := Vector3(target_pos.x, maxf(1.15, target_pos.y + 1.15), target_pos.z + 0.26)
	var dir_to_target := t_mid - (c_base + Vector3(0.0, 1.15, 0.0))
	if dir_to_target.length_squared() < 0.001:
		dir_to_target = Vector3(-1.0, 0.12, 0.0)
	var dist := maxf(1.2, dir_to_target.length())
	var dir_n := dir_to_target.normalized()

	# 1. Ascending pillar spiral motes & rising light shafts around caster
	for pi in range(16):
		var ang := (TAU * float(pi)) / 16.0
		var is_shaft := (pi % 3 == 0)
		var nd := MeshInstance3D.new()
		nd.mesh = _quad_mesh
		nd.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		var smat := _make_particle_mat(2 if is_shaft else 0, pal["mid"], pal["hot"], 1.90, true, not is_shaft)
		nd.material_override = smat
		var rad := _rng.randf_range(0.32, 1.15)
		nd.position = c_base + Vector3(cos(ang) * rad, _rng.randf_range(0.05, 0.65), sin(ang) * rad * 0.55)
		var rise_vel := Vector3(-sin(ang) * 1.1, _rng.randf_range(5.4, 9.8), cos(ang) * 0.45)
		var w_sz := _rng.randf_range(0.10, 0.20)
		var l_sz := _rng.randf_range(0.55, 1.10) if is_shaft else w_sz
		nd.scale = Vector3(w_sz, l_sz, 1.0)
		if is_shaft:
			_align_quad_y_to_vel(nd, rise_vel.normalized())
		add_child(nd)
		_particles.append({
			"kind": "needle" if is_shaft else "debris",
			"node": nd,
			"mat": smat,
			"age": 0.0,
			"life": _rng.randf_range(0.45, 0.78),
			"peak_scale": w_sz,
			"len_scale": l_sz,
			"max_alpha": 0.82,
			"hot": pal["hot"],
			"mid": pal["mid"],
			"cool": pal["cool"],
			"vel": rise_vel,
			"drag": 1.6,
			"gravity": -1.4,
			"floor_bounce": false,
		})

	# 2. Directional convergence needles racing from caster to target
	for ci in range(12):
		var sp := MeshInstance3D.new()
		sp.mesh = _quad_mesh
		sp.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		var smat := _make_particle_mat(2, pal["hot"], pal["hot"], 2.1, true, false)
		sp.material_override = smat
		var jitter := Vector3(_rng.randf_range(-0.55, 0.55), _rng.randf_range(0.45, 1.85), _rng.randf_range(-0.35, 0.35))
		var start_p := c_base + jitter
		var to_t := (t_mid - start_p).normalized()
		sp.position = start_p
		var w_sz := _rng.randf_range(0.11, 0.20)
		var l_sz := _rng.randf_range(0.52, 0.98)
		sp.scale = Vector3(w_sz, l_sz, 1.0)
		_align_quad_y_to_vel(sp, to_t)
		add_child(sp)
		var travel_spd := clampf(dist * _rng.randf_range(2.6, 3.8), 9.5, 22.0)
		_particles.append({
			"kind": "needle",
			"node": sp,
			"mat": smat,
			"age": 0.0,
			"life": _rng.randf_range(0.28, 0.44),
			"peak_scale": w_sz,
			"len_scale": l_sz,
			"max_alpha": 0.84,
			"hot": pal["hot"],
			"mid": pal["mid"],
			"cool": pal["cool"],
			"vel": to_t * travel_spd,
			"drag": 1.8,
			"gravity": 0.0,
			"floor_bounce": false,
		})

	_spawn_transient_light(c_base + Vector3(0.0, 1.2, 0.45), pal["light"], 3.8, 7.6, 0.38)


func spawn_cast_charge_motes(caster_pos: Vector3, style: String = "slash", boost_level: int = 0) -> void:
	## Fast converging elemental motes rushing inward toward caster during anticipation/charge beat.
	_ensure_assets()
	var key := style.strip_edges().to_lower()
	var pal: Dictionary = _SKILL_PALETTES.get(key, _SKILL_PALETTES["slash"])
	var blv := clampi(boost_level, 0, 4)
	var center := Vector3(caster_pos.x, maxf(1.02, caster_pos.y + 1.02), caster_pos.z + 0.20)
	var count := 10 + blv * 3
	var start_r := 1.25 + 0.18 * float(blv)

	for i in range(count):
		var ang := (TAU * float(i)) / float(maxi(1, count)) + _rng.randf_range(-0.18, 0.18)
		var is_needle := (i % 2 == 0)
		var nd := MeshInstance3D.new()
		nd.mesh = _quad_mesh
		nd.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		var smat := _make_particle_mat(2 if is_needle else 0, pal["mid"], pal["hot"], 1.80, true, not is_needle)
		nd.material_override = smat
		var offset := Vector3(cos(ang) * start_r, _rng.randf_range(-0.55, 0.72), sin(ang) * start_r * 0.42)
		nd.position = center + offset
		var inward := (-offset).normalized()
		var w_sz := _rng.randf_range(0.08, 0.15)
		var l_sz := _rng.randf_range(0.32, 0.56) if is_needle else w_sz * 1.45
		nd.scale = Vector3(w_sz, l_sz, 1.0)
		if is_needle:
			_align_quad_y_to_vel(nd, inward)
		add_child(nd)
		var life := _rng.randf_range(0.22, 0.34)
		_particles.append({
			"kind": "needle" if is_needle else "debris",
			"node": nd,
			"mat": smat,
			"age": 0.0,
			"life": life,
			"peak_scale": w_sz,
			"len_scale": l_sz,
			"max_alpha": 0.78,
			"hot": pal["hot"],
			"mid": pal["mid"],
			"cool": pal["cool"],
			"vel": inward * (offset.length() / maxf(0.16, life)) * 1.15,
			"drag": 1.4,
			"gravity": 0.0,
			"floor_bounce": false,
		})

	if blv >= 1:
		_spawn_transient_light(center + Vector3(0.0, 0.1, 0.35), pal["light"], 2.2 + 0.4 * float(blv), 5.2, 0.24)


func spawn_dash_takeoff_burst(from_pos: Vector3, to_pos: Vector3, style: String = "slash") -> void:
	## Ground takeoff dust/shock puff + 5 velocity-stretched speed-streak needles along dash vector.
	_ensure_assets()
	var key := style.strip_edges().to_lower()
	var pal: Dictionary = _SKILL_PALETTES.get(key, _SKILL_PALETTES["slash"])
	var base := Vector3(from_pos.x, maxf(0.15, from_pos.y + 0.15), from_pos.z + 0.12)
	var dash_v := to_pos - from_pos
	dash_v.y = 0.0
	var dash_dir := dash_v.normalized() if dash_v.length_squared() > 0.001 else Vector3(-1.0, 0.0, 0.0)

	# 1. Ground shock-puff kicking back behind takeoff foot
	for si in range(4):
		var sm := MeshInstance3D.new()
		sm.mesh = _quad_mesh
		sm.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		var s_col: Color = pal["smoke"]
		var smat := _make_particle_mat(3, s_col, s_col, 0.92, false, true, _rng.randf_range(0.0, TAU))
		sm.material_override = smat
		sm.position = base + Vector3(_rng.randf_range(-0.22, 0.22), _rng.randf_range(0.0, 0.18), _rng.randf_range(-0.18, 0.18))
		var peak := _rng.randf_range(0.38, 0.68)
		sm.scale = Vector3(peak * 0.35, peak * 0.35, 1.0)
		add_child(sm)
		_particles.append({
			"kind": "smoke",
			"node": sm,
			"mat": smat,
			"age": 0.0,
			"life": _rng.randf_range(0.24, 0.40),
			"peak_scale": peak,
			"hot": s_col,
			"mid": s_col,
			"cool": Color(s_col.r, s_col.g, s_col.b, 0.0),
			"vel": (-dash_dir * _rng.randf_range(1.6, 3.4)) + Vector3(0.0, _rng.randf_range(0.45, 1.25), _rng.randf_range(-0.5, 0.5)),
			"drag": 4.2,
			"gravity": -0.5,
			"floor_bounce": false,
		})

	# 2. 5 low velocity-stretched speed-streak needles along dash trajectory
	for ki in range(5):
		var sp := MeshInstance3D.new()
		sp.mesh = _quad_mesh
		sp.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		var nmat := _make_particle_mat(2, pal["mid"], pal["hot"], 1.90, true, false)
		sp.material_override = nmat
		var y_h := 0.22 + float(ki) * 0.18
		sp.position = Vector3(from_pos.x, maxf(0.18, from_pos.y + y_h), from_pos.z + 0.18 + _rng.randf_range(-0.12, 0.12))
		var w_sz := _rng.randf_range(0.08, 0.14)
		var l_sz := _rng.randf_range(0.55, 0.96)
		sp.scale = Vector3(w_sz, l_sz, 1.0)
		_align_quad_y_to_vel(sp, dash_dir)
		add_child(sp)
		_particles.append({
			"kind": "needle",
			"node": sp,
			"mat": nmat,
			"age": 0.0,
			"life": _rng.randf_range(0.18, 0.30),
			"peak_scale": w_sz,
			"len_scale": l_sz,
			"max_alpha": 0.80,
			"hot": pal["hot"],
			"mid": pal["mid"],
			"cool": pal["cool"],
			"vel": dash_dir * _rng.randf_range(9.5, 15.0) + Vector3(0.0, _rng.randf_range(-0.2, 0.4), 0.0),
			"drag": 5.4,
			"gravity": 0.0,
			"floor_bounce": false,
		})


func spawn_projectile_wake(world_pos: Vector3, flight_dir: Vector3, style: String = "flame", count: int = 6) -> void:
	## Emits crisp elemental wake embers/shards/petals/smoke behind a traveling projectile.
	_ensure_assets()
	var key := style.strip_edges().to_lower()
	var pal: Dictionary = _SKILL_PALETTES.get(key, _SKILL_PALETTES["flame"])
	var dir_n := flight_dir.normalized() if flight_dir.length_squared() > 0.001 else Vector3(-1.0, 0.0, 0.0)
	var n := clampi(count, 2, 12)
	for i in range(n):
		var is_smoke := (key == "void" and i % 2 == 0)
		var is_leaf := (key == "heal" or key == "wind") and (i % 2 == 0)
		var shape_i := 3 if is_smoke else (5 if is_leaf else (7 if key == "frost" else 0))
		var col: Color = pal["smoke"] if is_smoke else pal["mid"]
		var nd := MeshInstance3D.new()
		nd.mesh = _quad_mesh
		nd.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		var smat := _make_particle_mat(shape_i, col, pal["hot"], 0.90 if is_smoke else 1.75, not is_smoke, true, _rng.randf_range(0.0, TAU))
		nd.material_override = smat
		nd.position = world_pos + Vector3(_rng.randf_range(-0.18, 0.18), _rng.randf_range(-0.18, 0.18), _rng.randf_range(-0.12, 0.12))
		var sz := _rng.randf_range(0.24, 0.44) if is_smoke else _rng.randf_range(0.11, 0.22)
		nd.scale = Vector3(sz, sz, 1.0)
		add_child(nd)
		_particles.append({
			"kind": "smoke" if is_smoke else "debris",
			"node": nd,
			"mat": smat,
			"age": 0.0,
			"life": _rng.randf_range(0.22, 0.42),
			"peak_scale": sz,
			"max_alpha": 0.78,
			"hot": col if is_smoke else pal["hot"],
			"mid": col,
			"cool": Color(col.r, col.g, col.b, 0.0) if is_smoke else pal["cool"],
			"vel": (-dir_n * _rng.randf_range(1.2, 3.2)) + Vector3(_rng.randf_range(-0.9, 0.9), _rng.randf_range(-0.4, 1.1), _rng.randf_range(-0.5, 0.5)),
			"drag": 2.8,
			"gravity": -0.6 if (key == "flame" or is_smoke) else 1.2,
			"floor_bounce": false,
		})


static func make_ground_magic_circle(
	radius: float = 1.45,
	tint_color: Color = Color(1.0, 0.80, 0.32),
	core_color: Color = Color(1.0, 0.96, 0.84),
	rot_speed: float = 0.65,
	pulse: float = 1.0,
	peak_alpha: float = 0.38,
	hdr_boost: float = 1.35,
	shader_path: String = "res://shaders/vfx_magic_circle.gdshader"
) -> MeshInstance3D:
	## Builds a flat horizontal rotating octal magic circle quad for shrines, altars, and combat casts.
	var mi := MeshInstance3D.new()
	mi.name = "HD2DMagicCircle"
	mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	var pm := PlaneMesh.new()
	var dia := clampf(radius * 2.0, 0.8, 8.0)
	pm.size = Vector2(dia, dia)
	mi.mesh = pm
	var resolved := shader_path if (not shader_path.is_empty() and ResourceLoader.exists(shader_path)) else "res://shaders/vfx_magic_circle.gdshader"
	var sh := ResourceLoader.load(resolved) as Shader if ResourceLoader.exists(resolved) else null
	if sh != null:
		var sm := ShaderMaterial.new()
		sm.shader = sh
		sm.set_shader_parameter("tint_color", tint_color)
		sm.set_shader_parameter("core_color", core_color)
		sm.set_shader_parameter("rot_speed", rot_speed)
		sm.set_shader_parameter("pulse", clampf(pulse, 0.0, 2.0))
		sm.set_shader_parameter("hdr_boost", clampf(hdr_boost, 0.4, 2.4))
		sm.set_shader_parameter("peak_alpha", clampf(peak_alpha, 0.05, 0.50))
		sm.set_shader_parameter("fade_alpha", 1.0)
		sm.set_shader_parameter("reveal", 1.0)
		sm.render_priority = 2
		mi.material_override = sm
	return mi


static func make_ambient_bokeh_motes(
	shader_path: String = "res://shaders/hd2d_vfx_particle.gdshader",
	bounds_extents: Vector3 = Vector3(6.5, 2.8, 3.2),
	color_core: Color = Color(0.72, 0.92, 1.0, 0.72),
	color_fade: Color = Color(0.32, 0.74, 0.96, 0.0),
	count: int = 24
) -> CPUParticles3D:
	## Replaces raw square ambient QuadMesh/BoxMesh cubes with soft SDF bokeh motes (`shape_mode=0`) + fade-in/out curve!
	var motes := CPUParticles3D.new()
	motes.name = "HD2DBokehAmbientMotes"
	var mq := QuadMesh.new()
	mq.size = Vector2(0.16, 0.16)
	var resolved_path := shader_path if (not shader_path.is_empty() and ResourceLoader.exists(shader_path)) else "res://shaders/hd2d_vfx_particle.gdshader"
	var sh := ResourceLoader.load(resolved_path) as Shader if ResourceLoader.exists(resolved_path) else null
	if sh != null:
		var sm := ShaderMaterial.new()
		sm.shader = sh
		sm.set_shader_parameter("shape_mode", 0)
		sm.set_shader_parameter("tint_color", color_core)
		sm.set_shader_parameter("core_color", Color(1.0, 0.99, 0.95, 1.0))
		sm.set_shader_parameter("emission_boost", 1.55)
		sm.set_shader_parameter("pixel_steps", 18.0)
		sm.set_shader_parameter("billboard_mode_flag", 1.0)
		mq.material = sm
	motes.mesh = mq
	motes.amount = count
	motes.lifetime = 4.5
	motes.preprocess = 2.0
	motes.emission_shape = CPUParticles3D.EMISSION_SHAPE_BOX
	motes.emission_box_extents = bounds_extents
	motes.direction = Vector3(0.18, 0.85, 0.0)
	motes.spread = 42.0
	motes.initial_velocity_min = 0.14
	motes.initial_velocity_max = 0.42
	motes.gravity = Vector3(0.0, 0.06, 0.0)
	motes.scale_amount_min = 0.45
	motes.scale_amount_max = 1.45 # 3:1 log-normal organic bokeh size ratio!
	var ramp := Gradient.new()
	ramp.offsets = PackedFloat32Array([0.0, 0.18, 0.72, 1.0])
	ramp.colors = PackedColorArray([
		Color(color_core.r, color_core.g, color_core.b, 0.0),
		color_core,
		Color(color_core.r, color_core.g, color_core.b, color_core.a * 0.85),
		color_fade,
	])
	motes.color_ramp = ramp
	return motes


static func make_dust_motes(
	shader_path: String = "res://shaders/hd2d_vfx_particle.gdshader",
	dust_color: Color = Color(0.84, 0.78, 0.68, 0.45),
	count: int = 8
) -> CPUParticles3D:
	## Soft radial SDF footstep/landing dust emitter (`shape_mode=0`) — zero raw unshaded square quads!
	var dust := CPUParticles3D.new()
	dust.name = "HD2DStrideDust"
	var dq := QuadMesh.new()
	dq.size = Vector2(0.16, 0.16)
	var resolved_path := shader_path if (not shader_path.is_empty() and ResourceLoader.exists(shader_path)) else "res://shaders/hd2d_vfx_particle.gdshader"
	var sh := ResourceLoader.load(resolved_path) as Shader if ResourceLoader.exists(resolved_path) else null
	if sh != null:
		var sm := ShaderMaterial.new()
		sm.shader = sh
		sm.set_shader_parameter("shape_mode", 0)
		sm.set_shader_parameter("tint_color", dust_color)
		sm.set_shader_parameter("core_color", Color(0.95, 0.90, 0.82, 0.85))
		sm.set_shader_parameter("emission_boost", 0.95)
		sm.set_shader_parameter("pixel_steps", 18.0)
		sm.set_shader_parameter("billboard_mode_flag", 1.0)
		dq.material = sm
	dust.mesh = dq
	dust.emitting = false
	dust.amount = count
	dust.lifetime = 0.36
	dust.direction = Vector3(0.0, 0.65, 0.0)
	dust.spread = 55.0
	dust.initial_velocity_min = 0.35
	dust.initial_velocity_max = 0.85
	dust.gravity = Vector3(0.0, -0.35, 0.0)
	dust.scale_amount_min = 0.55
	dust.scale_amount_max = 1.25
	var ramp := Gradient.new()
	ramp.offsets = PackedFloat32Array([0.0, 0.20, 1.0])
	ramp.colors = PackedColorArray([
		Color(dust_color.r, dust_color.g, dust_color.b, 0.0),
		dust_color,
		Color(dust_color.r, dust_color.g, dust_color.b, 0.0),
	])
	dust.color_ramp = ramp
	return dust


static func make_weather_precipitation(
	shader_path: String,
	bounds_extents: Vector3 = Vector3(11.0, 4.5, 8.0),
	streak_color: Color = Color(0.74, 0.86, 1.0, 0.68),
	count: int = 160,
	fall_speed: float = 11.5,
	streak_size: Vector2 = Vector2(0.068, 0.72),
	slant_rad: float = -0.18
) -> CPUParticles3D:
	## Wind-slanted tapered precipitation streak emitter (`shape_mode=4`, tilted Y-cylindrical `billboard_mode_flag=2.0`)
	## so rain/sleet streaks physically lean with live wind under -24 deg telephoto camera pitch.
	var rain := CPUParticles3D.new()
	rain.name = "HD2DWeatherPrecipitation"
	var rq := QuadMesh.new()
	rq.size = streak_size
	var sh := ResourceLoader.load(shader_path) as Shader if ResourceLoader.exists(shader_path) else null
	if sh != null:
		var sm := ShaderMaterial.new()
		sm.shader = sh
		sm.set_shader_parameter("shape_mode", 4)
		sm.set_shader_parameter("tint_color", streak_color)
		sm.set_shader_parameter("core_color", Color(0.95, 0.99, 1.0, 1.0))
		sm.set_shader_parameter("emission_boost", 1.55)
		sm.set_shader_parameter("pixel_steps", 24.0)
		sm.set_shader_parameter("billboard_mode_flag", 2.0)
		sm.set_shader_parameter("slant_rad", slant_rad)
		rq.material = sm
	rain.mesh = rq
	rain.amount = count
	rain.lifetime = 0.92
	rain.preprocess = 0.9
	rain.emission_shape = CPUParticles3D.EMISSION_SHAPE_BOX
	rain.emission_box_extents = bounds_extents
	rain.direction = Vector3(sin(slant_rad), -cos(slant_rad), 0.04).normalized()
	rain.spread = 3.5
	rain.initial_velocity_min = fall_speed * 0.88
	rain.initial_velocity_max = fall_speed * 1.15
	rain.gravity = Vector3(sin(slant_rad) * 2.5, -4.5, 0.0)
	rain.scale_amount_min = 0.82
	rain.scale_amount_max = 1.38
	var ramp := Gradient.new()
	ramp.offsets = PackedFloat32Array([0.0, 0.14, 0.84, 1.0])
	ramp.colors = PackedColorArray([
		Color(streak_color.r, streak_color.g, streak_color.b, 0.0),
		streak_color,
		Color(streak_color.r, streak_color.g, streak_color.b, streak_color.a * 0.92),
		Color(streak_color.r, streak_color.g, streak_color.b, 0.0),
	])
	rain.color_ramp = ramp
	return rain


static func make_ground_rain_ripples(
	shader_path: String = "res://shaders/hd2d_vfx_particle.gdshader",
	bounds_extents: Vector3 = Vector3(10.0, 0.02, 4.4),
	ring_color: Color = Color(0.84, 0.94, 1.0, 0.72),
	count: int = 56
) -> CPUParticles3D:
	## Flat horizontal expanding stone/puddle rain-ripple rings (`shape_mode=6`, `PlaneMesh`, `scale_amount_curve`).
	var rip := CPUParticles3D.new()
	rip.name = "HD2DGroundRainRipples"
	var pm := PlaneMesh.new()
	pm.size = Vector2(0.38, 0.38)
	var sh := ResourceLoader.load(shader_path) as Shader if ResourceLoader.exists(shader_path) else null
	if sh != null:
		var sm := ShaderMaterial.new()
		sm.shader = sh
		sm.set_shader_parameter("shape_mode", 6)
		sm.set_shader_parameter("tint_color", ring_color)
		sm.set_shader_parameter("core_color", Color(1.0, 1.0, 1.0, 0.96))
		sm.set_shader_parameter("emission_boost", 1.45)
		sm.set_shader_parameter("billboard_mode_flag", 0.0)
		pm.material = sm
	rip.mesh = pm
	rip.amount = count
	rip.lifetime = 0.44
	rip.preprocess = 0.5
	rip.emission_shape = CPUParticles3D.EMISSION_SHAPE_BOX
	rip.emission_box_extents = bounds_extents
	rip.direction = Vector3(0.0, 1.0, 0.0)
	rip.spread = 0.0
	rip.initial_velocity_min = 0.0
	rip.initial_velocity_max = 0.0
	rip.gravity = Vector3.ZERO
	rip.scale_amount_min = 0.75
	rip.scale_amount_max = 1.35
	var sc := Curve.new()
	sc.add_point(Vector2(0.0, 0.18))
	sc.add_point(Vector2(0.55, 0.92))
	sc.add_point(Vector2(1.0, 1.42))
	rip.scale_amount_curve = sc
	var ramp := Gradient.new()
	ramp.offsets = PackedFloat32Array([0.0, 0.16, 0.70, 1.0])
	ramp.colors = PackedColorArray([
		Color(ring_color.r, ring_color.g, ring_color.b, 0.0),
		ring_color,
		Color(ring_color.r, ring_color.g, ring_color.b, ring_color.a * 0.45),
		Color(ring_color.r, ring_color.g, ring_color.b, 0.0),
	])
	rip.color_ramp = ramp
	return rip


static func make_crystalline_snow(
	shader_path: String = "res://shaders/hd2d_vfx_particle.gdshader",
	bounds_extents: Vector3 = Vector3(10.5, 3.2, 4.8),
	flake_size: float = 0.22,
	count: int = 140,
	fall_speed: float = 1.85,
	crystalline_shape: bool = true,
	alpha_peak: float = 0.90
) -> CPUParticles3D:
	## Rotating 6-point crystalline snowflake (`shape_mode=7`) or near soft bokeh snow orb (`shape_mode=0`)
	## with organic scale breathing curve, per-particle spin, and lateral turbulent air flutter.
	var sp := CPUParticles3D.new()
	sp.name = "HD2DCrystallineSnow" if crystalline_shape else "HD2DBokehSnow"
	var q := QuadMesh.new()
	q.size = Vector2(flake_size, flake_size)
	var sh := ResourceLoader.load(shader_path) as Shader if ResourceLoader.exists(shader_path) else null
	if sh != null:
		var sm := ShaderMaterial.new()
		sm.shader = sh
		sm.set_shader_parameter("shape_mode", 7 if crystalline_shape else 0)
		sm.set_shader_parameter("tint_color", Color(0.84, 0.94, 1.0, alpha_peak))
		sm.set_shader_parameter("core_color", Color(1.0, 1.0, 1.0, 1.0))
		sm.set_shader_parameter("emission_boost", 1.55 if crystalline_shape else 1.35)
		sm.set_shader_parameter("billboard_mode_flag", 1.0)
		q.material = sm
	sp.mesh = q
	sp.amount = count
	sp.lifetime = 3.8
	sp.preprocess = 2.6
	sp.emission_shape = CPUParticles3D.EMISSION_SHAPE_BOX
	sp.emission_box_extents = bounds_extents
	sp.direction = Vector3(-0.32, -1.0, 0.06).normalized()
	sp.spread = 24.0
	sp.initial_velocity_min = fall_speed * 0.72
	sp.initial_velocity_max = fall_speed * 1.28
	sp.gravity = Vector3(-0.30, -0.25, 0.0)
	sp.tangential_accel_min = -0.65
	sp.tangential_accel_max = 0.65
	sp.angle_min = -180.0
	sp.angle_max = 180.0
	sp.angular_velocity_min = -110.0 if crystalline_shape else -35.0
	sp.angular_velocity_max = 110.0 if crystalline_shape else 35.0
	sp.scale_amount_min = 0.58
	sp.scale_amount_max = 1.42
	var sc := Curve.new()
	sc.add_point(Vector2(0.0, 0.25))
	sc.add_point(Vector2(0.18, 1.0))
	sc.add_point(Vector2(0.82, 0.95))
	sc.add_point(Vector2(1.0, 0.15))
	sp.scale_amount_curve = sc
	var ramp := Gradient.new()
	ramp.offsets = PackedFloat32Array([0.0, 0.14, 0.80, 1.0])
	ramp.colors = PackedColorArray([Color(1, 1, 1, 0), Color(1, 1, 1, 1), Color(1, 1, 1, 0.92), Color(1, 1, 1, 0)])
	sp.color_ramp = ramp
	return sp


static func make_ground_spindrift_mist(
	shader_path: String = "res://shaders/hd2d_vfx_particle.gdshader",
	bounds_extents: Vector3 = Vector3(8.5, 0.55, 3.8),
	mist_color: Color = Color(0.76, 0.88, 1.0, 0.24),
	count: int = 24,
	puff_size: float = 1.35
) -> CPUParticles3D:
	## Low ground-skimming wispy spindrift / wind dust / storm spray (`shape_mode=3`, expanding scale curve).
	var m := CPUParticles3D.new()
	m.name = "HD2DWeatherSpindrift"
	var q := QuadMesh.new()
	q.size = Vector2(puff_size, puff_size * 0.62)
	var sh := ResourceLoader.load(shader_path) as Shader if ResourceLoader.exists(shader_path) else null
	if sh != null:
		var sm := ShaderMaterial.new()
		sm.shader = sh
		sm.set_shader_parameter("shape_mode", 3)
		sm.set_shader_parameter("tint_color", mist_color)
		sm.set_shader_parameter("core_color", Color(0.95, 0.98, 1.0, mist_color.a * 1.25))
		sm.set_shader_parameter("emission_boost", 1.15)
		sm.set_shader_parameter("billboard_mode_flag", 1.0)
		q.material = sm
	m.mesh = q
	m.amount = count
	m.lifetime = 2.4
	m.preprocess = 1.6
	m.emission_shape = CPUParticles3D.EMISSION_SHAPE_BOX
	m.emission_box_extents = bounds_extents
	m.direction = Vector3(-1.0, 0.08, 0.06).normalized()
	m.spread = 14.0
	m.initial_velocity_min = 2.8
	m.initial_velocity_max = 5.2
	m.gravity = Vector3(0.0, 0.12, 0.0)
	m.damping_min = 0.35
	m.damping_max = 0.75
	m.angle_min = -180.0
	m.angle_max = 180.0
	m.angular_velocity_min = -35.0
	m.angular_velocity_max = 35.0
	var sc := Curve.new()
	sc.add_point(Vector2(0.0, 0.45))
	sc.add_point(Vector2(0.50, 1.05))
	sc.add_point(Vector2(1.0, 1.55))
	m.scale_amount_curve = sc
	var ramp := Gradient.new()
	ramp.offsets = PackedFloat32Array([0.0, 0.25, 0.72, 1.0])
	ramp.colors = PackedColorArray([Color(1, 1, 1, 0), Color(1, 1, 1, 1), Color(1, 1, 1, 0.7), Color(1, 1, 1, 0)])
	m.color_ramp = ramp
	return m


static func make_drifting_foliage_motes(
	shader_path: String,
	bounds_extents: Vector3 = Vector3(9.5, 3.0, 6.5),
	color_primary: Color = Color(0.88, 0.36, 0.20, 0.90),
	color_secondary: Color = Color(0.96, 0.68, 0.24, 0.0),
	count: int = 44,
	mote_size: Vector2 = Vector2(0.22, 0.26)
) -> CPUParticles3D:
	## Organic tumbling leaf/petal SDF emitter (`shape_mode=5`) with per-particle 3D spin, scale curve & rich ramp.
	var leaves := CPUParticles3D.new()
	leaves.name = "HD2DDriftingFoliageMotes"
	var lq := QuadMesh.new()
	lq.size = mote_size
	var sh := ResourceLoader.load(shader_path) as Shader if ResourceLoader.exists(shader_path) else null
	if sh != null:
		var sm := ShaderMaterial.new()
		sm.shader = sh
		sm.set_shader_parameter("shape_mode", 5)
		sm.set_shader_parameter("tint_color", color_primary)
		sm.set_shader_parameter("core_color", Color(1.0, 0.86, 0.56, 1.0))
		sm.set_shader_parameter("emission_boost", 1.25)
		sm.set_shader_parameter("pixel_steps", 20.0)
		sm.set_shader_parameter("billboard_mode_flag", 1.0)
		sm.set_shader_parameter("roll_rad", 0.35)
		lq.material = sm
	leaves.mesh = lq
	leaves.amount = count
	leaves.lifetime = 3.2
	leaves.preprocess = 2.2
	leaves.emission_shape = CPUParticles3D.EMISSION_SHAPE_BOX
	leaves.emission_box_extents = bounds_extents
	leaves.direction = Vector3(-0.92, -0.35, 0.14).normalized()
	leaves.spread = 34.0
	leaves.initial_velocity_min = 0.95
	leaves.initial_velocity_max = 2.15
	leaves.gravity = Vector3(-0.35, -0.22, 0.04)
	leaves.tangential_accel_min = -1.1
	leaves.tangential_accel_max = 1.1
	leaves.angle_min = -180.0
	leaves.angle_max = 180.0
	leaves.angular_velocity_min = -220.0
	leaves.angular_velocity_max = 220.0
	leaves.scale_amount_min = 0.65
	leaves.scale_amount_max = 1.48
	var sc := Curve.new()
	sc.add_point(Vector2(0.0, 0.30))
	sc.add_point(Vector2(0.16, 1.0))
	sc.add_point(Vector2(0.84, 0.95))
	sc.add_point(Vector2(1.0, 0.20))
	leaves.scale_amount_curve = sc
	var ramp := Gradient.new()
	ramp.offsets = PackedFloat32Array([0.0, 0.14, 0.55, 0.82, 1.0])
	ramp.colors = PackedColorArray([
		Color(color_primary.r, color_primary.g, color_primary.b, 0.0),
		color_primary,
		Color(minf(1.0, color_primary.r + 0.12), minf(1.0, color_primary.g + 0.24), color_primary.b, color_primary.a),
		Color(color_primary.r, color_primary.g, color_primary.b, color_primary.a * 0.78),
		color_secondary,
	])
	leaves.color_ramp = ramp
	return leaves


static func _find_sprite_base_3d(node: Node) -> SpriteBase3D:
	if node == null or not is_instance_valid(node):
		return null
	if node is SpriteBase3D:
		return node as SpriteBase3D
	for child in node.get_children():
		var found := _find_sprite_base_3d(child)
		if found != null:
			return found
	return null


static func apply_hurt_recoil(
	actor: Node3D,
	hit_dir: Vector3,
	recoil_dist: float = 0.42,
	flash_color: Color = Color(2.6, 1.35, 1.35, 1.0)
) -> void:
	## Crisp hurt feedback on the struck actor (SpriteBase3D OR Node3D wrapper with child SpriteBase3D):
	## Tracks canonical rest pose/scale in metadata & kills active recoil tweens to prevent multi-hit drift!
	if actor == null or not is_instance_valid(actor) or not actor.is_inside_tree():
		return

	var prev_tw: Tween = null
	if actor.has_meta("_ludus_hurt_tween"):
		prev_tw = actor.get_meta("_ludus_hurt_tween") as Tween
	if prev_tw != null and is_instance_valid(prev_tw) and prev_tw.is_running():
		prev_tw.kill()
		if not actor.has_meta("_ludus_hurt_base_pos"):
			actor.set_meta("_ludus_hurt_base_pos", actor.position)
		if not actor.has_meta("_ludus_hurt_base_scale"):
			actor.set_meta("_ludus_hurt_base_scale", actor.scale)
	else:
		actor.set_meta("_ludus_hurt_base_pos", actor.position)
		actor.set_meta("_ludus_hurt_base_scale", actor.scale)
	var base_pos: Vector3 = actor.get_meta("_ludus_hurt_base_pos")
	var base_scale: Vector3 = actor.get_meta("_ludus_hurt_base_scale")

	var push := Vector3(hit_dir.x, 0.0, hit_dir.z)
	if push.length_squared() < 0.001:
		push = Vector3(-1.0, 0.0, 0.0)
	push = push.normalized() * recoil_dist

	var sp := _find_sprite_base_3d(actor)
	if sp != null:
		var prev_ftw: Tween = null
		if actor.has_meta("_ludus_hurt_flash_tween"):
			prev_ftw = actor.get_meta("_ludus_hurt_flash_tween") as Tween
		if prev_ftw != null and is_instance_valid(prev_ftw) and prev_ftw.is_running():
			prev_ftw.kill()
		elif not actor.has_meta("_ludus_hurt_base_modulate"):
			actor.set_meta("_ludus_hurt_base_modulate", sp.modulate)
		var base_mod: Color = actor.get_meta("_ludus_hurt_base_modulate") if actor.has_meta("_ludus_hurt_base_modulate") else Color.WHITE
		# 2-Stage Flash (Williams/Gilland): stark hot-white 0.045s -> tinted elemental afterglow 0.075s -> base_mod 0.10s
		sp.modulate = Color(2.8, 2.8, 2.8, 1.0)
		var ftw := actor.create_tween()
		ftw.set_ignore_time_scale(true)
		ftw.tween_interval(0.045)
		ftw.tween_property(sp, "modulate", flash_color, 0.012)
		ftw.tween_interval(0.063)
		ftw.tween_property(sp, "modulate", base_mod, 0.10).set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_OUT)
		actor.set_meta("_ludus_hurt_flash_tween", ftw)

	# Ken Harris 1-Frame Pure Contact Extreme (0.017s @60fps rigid rest pose + stark white flash)
	# followed by exact billboard volume conservation (sx * sy == 1.0) & hitstop-immune perpendicular tremor!
	actor.position = base_pos
	actor.scale = base_scale
	var sx := 1.18
	var sy := 1.0 / sx
	var push_dir := push.normalized()
	var perp := Vector3(-push_dir.z, 0.0, push_dir.x)
	if perp.length_squared() < 0.001:
		perp = Vector3(0.0, 0.0, 1.0)
	else:
		perp = perp.normalized()

	var tw := actor.create_tween()
	tw.set_ignore_time_scale(true)
	tw.tween_interval(0.017)
	tw.chain().set_parallel(true)
	tw.tween_property(actor, "position", base_pos + push, 0.045).set_trans(Tween.TRANS_EXPO).set_ease(Tween.EASE_OUT)
	tw.tween_property(actor, "scale", Vector3(base_scale.x * sx, base_scale.y * sy, base_scale.z), 0.045)
	# Williams Hitstop-Immune Perpendicular Micro-Tremor: (-1)^k * amp * 0.76^k
	var tremor_amp := maxf(0.04, recoil_dist * 0.16)
	for k in range(4):
		var sign_k := 1.0 if (k % 2 == 0) else -1.0
		var decay_k := pow(0.76, float(k))
		var recoil_frac := lerpf(0.85, 0.35, float(k) / 3.0)
		var jitter_pos := base_pos + push * recoil_frac + perp * (sign_k * tremor_amp * decay_k)
		tw.chain().tween_property(actor, "position", jitter_pos, 0.018)
	tw.chain().set_parallel(true)
	tw.tween_property(actor, "position", base_pos, 0.16).set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT)
	tw.tween_property(actor, "scale", base_scale, 0.16).set_trans(Tween.TRANS_ELASTIC).set_ease(Tween.EASE_OUT)
	actor.set_meta("_ludus_hurt_tween", tw)


func _align_quad_y_to_vel(node: Node3D, vel: Vector3) -> void:
	if vel.length_squared() < 0.0001:
		return
	var ang_z := atan2(-vel.x, vel.y)
	node.rotation = Vector3(-0.22, 0.0, ang_z)


func _process(delta: float) -> void:
	var now_usec := Time.get_ticks_usec()
	var real_dt := float(now_usec - _last_ticks_usec) / 1000000.0 if _last_ticks_usec > 0 else delta
	_last_ticks_usec = now_usec
	var dt := minf(real_dt if Engine.time_scale < 0.99 else delta, 0.05)
	if dt <= 0.0:
		dt = 0.016
	for i in range(_particles.size() - 1, -1, -1):
		var p: Dictionary = _particles[i]
		var nd: Node3D = p["node"]
		if not is_instance_valid(nd):
			_particles.remove_at(i)
			continue
		p["age"] = float(p["age"]) + dt
		var t := clampf(float(p["age"]) / maxf(0.01, float(p["life"])), 0.0, 1.0)
		if t >= 1.0:
			nd.queue_free()
			_particles.remove_at(i)
			continue

		var kind: String = String(p["kind"])
		var vel: Vector3 = p["vel"]
		var drag: float = float(p["drag"])
		if drag > 0.0:
			vel *= exp(-drag * dt)
		vel.y -= float(p["gravity"]) * dt
		nd.position += vel * dt

		if bool(p["floor_bounce"]) and nd.position.y < 0.05 and vel.y < 0.0:
			nd.position.y = 0.05
			vel.y = absf(vel.y) * 0.46
			vel.x *= 0.68
			vel.z *= 0.68
		p["vel"] = vel

		# 3-Stop Blackbody Temperature Color Ramp (Hot White -> Elemental Mid -> Cool Ember)
		var hot_c: Color = p["hot"]
		var mid_c: Color = p["mid"]
		var cool_c: Color = p["cool"]
		var col: Color = hot_c.lerp(mid_c, clampf(t * 2.2, 0.0, 1.0)) if t < 0.45 else mid_c.lerp(cool_c, clampf((t - 0.45) / 0.55, 0.0, 1.0))

		var alpha := 1.0
		if kind == "starburst":
			var sc_f := lerpf(0.25, 1.25, minf(1.0, t / 0.16)) if t < 0.16 else lerpf(1.25, 0.0, (t - 0.16) / 0.84)
			var ps: float = float(p["peak_scale"]) * sc_f
			nd.scale = Vector3(ps, ps, 1.0)
			alpha = 1.0 - pow(t, 1.6)
		elif kind == "smoke":
			var ps2: float = float(p["peak_scale"]) * lerpf(0.32, 1.38, sqrt(t))
			nd.scale = Vector3(ps2, ps2, 1.0)
			alpha = hot_c.a * (smoothstep(0.0, 0.12, t) * (1.0 - smoothstep(0.32, 1.0, t)))
		elif kind == "needle":
			_align_quad_y_to_vel(nd, vel)
			var spd_stretch := clampf(vel.length() / 7.5, 0.35, 1.45)
			var fade := 1.0 - t * t
			nd.scale = Vector3(float(p["peak_scale"]) * fade, float(p["len_scale"]) * spd_stretch * fade, 1.0)
			alpha = 1.0 - pow(t, 1.8)
		else: # debris
			var sc_d: float = float(p["peak_scale"]) * (1.0 - 0.55 * t)
			nd.scale = Vector3(sc_d, sc_d, 1.0)
			alpha = 1.0 - smoothstep(0.55, 1.0, t)

		var max_a: float = float(p.get("max_alpha", 1.0))
		col.a = clampf(alpha * max_a, 0.0, 1.0)
		var mat = p["mat"]
		if mat is ShaderMaterial:
			var sm := mat as ShaderMaterial
			sm.set_shader_parameter("tint_color", col)
			if kind == "smoke":
				sm.set_shader_parameter("erosion_progress", t)
		elif mat is StandardMaterial3D:
			(mat as StandardMaterial3D).albedo_color = col

	for j in range(_lights.size() - 1, -1, -1):
		var le: Dictionary = _lights[j]
		var lt: OmniLight3D = le["node"]
		if not is_instance_valid(lt):
			_lights.remove_at(j)
			continue
		le["age"] = float(le["age"]) + dt
		var lt_t := clampf(float(le["age"]) / maxf(0.01, float(le["life"])), 0.0, 1.0)
		if lt_t >= 1.0:
			lt.queue_free()
			_lights.remove_at(j)
		else:
			lt.light_energy = float(le["peak"]) * pow(1.0 - lt_t, 2.0)
