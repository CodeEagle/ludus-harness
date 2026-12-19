class_name HD2DWeatherController
extends Node3D
## LUDUS-HARNESS v8.5 — Universal Dynamic HD-2D Weather System (`HD2D-WEATHER-SYS-01`)
## Supports 5 live weather presets: `rain`, `wind`, `storm`, `snow`, `clear`.
## Features slanted wind-driven precipitation, sweeping wind-gust air ribbons, dual-depth snowflakes,
## procedural 3D forked sky lightning bolts + double-strobe directional flash + rolling thunder SFX hook,
## live water/environment/wind-sway coupling, and WebGL2-safe mobile particle scaling.

signal weather_changed(weather_id: String, display_label: String)

const PARTICLE_SHADER := "res://shaders/hd2d_vfx_particle.gdshader"
const WEATHER_ORDER: Array[String] = ["rain", "wind", "storm", "snow", "clear"]

var weather_labels: Dictionary = {
	"rain": "Rain",
	"wind": "Gale Wind",
	"storm": "Thunderstorm",
	"snow": "Snowfall",
	"clear": "Clear",
}

var current_weather: String = "rain"
var wind_strength: float = 0.45
var lightning_flash_strength: float = 0.0

var _world_env: WorldEnvironment = null
var _key_light: DirectionalLight3D = null
var _water_mat: ShaderMaterial = null
var _camera_rig: Node3D = null

var _base_env_bg := Color(0.055, 0.085, 0.165)
var _base_ambient := Color(0.20, 0.32, 0.56)
var _base_fog_col := Color(0.15, 0.23, 0.38)
var _base_fog_density: float = 0.012
var _base_key_col := Color(1.0, 0.78, 0.52)
var _base_key_energy: float = 1.08

var _rain_particles: CPUParticles3D = null
var _splash_particles: CPUParticles3D = null
var _wind_ribbons: CPUParticles3D = null
var _leaf_particles: CPUParticles3D = null
var _snow_far: CPUParticles3D = null
var _snow_near: CPUParticles3D = null
var _clear_motes: CPUParticles3D = null

var _lightning_light := DirectionalLight3D.new()
var _lightning_mesh := MeshInstance3D.new()
var _lightning_mat := StandardMaterial3D.new()
var _flash_layer := CanvasLayer.new()
var _flash_rect := ColorRect.new()

var _storm_timer: float = 2.0
var _bolt_fade_timer: float = 0.0
var _is_mobile: bool = false
var _foliage_color_a := Color(0.92, 0.36, 0.20, 0.90)
var _foliage_color_b := Color(0.98, 0.68, 0.24, 0.0)


func setup(
	world_env: WorldEnvironment,
	key_light: DirectionalLight3D,
	water_mat: ShaderMaterial = null,
	camera_rig: Node3D = null,
	default_weather: String = "rain",
	foliage_a: Color = Color(0.92, 0.36, 0.20, 0.90),
	foliage_b: Color = Color(0.98, 0.68, 0.24, 0.0)
) -> void:
	_world_env = world_env
	_key_light = key_light
	_water_mat = water_mat
	_camera_rig = camera_rig
	_foliage_color_a = foliage_a
	_foliage_color_b = foliage_b
	_is_mobile = has_node("/root/GameState") and bool(get_node("/root/GameState").get("is_mobile_web"))
	if _world_env != null and _world_env.environment != null:
		_base_env_bg = _world_env.environment.background_color
		_base_ambient = _world_env.environment.ambient_light_color
		_base_fog_col = _world_env.environment.fog_light_color
		_base_fog_density = _world_env.environment.fog_density
	if _key_light != null:
		_base_key_col = _key_light.light_color
		_base_key_energy = _key_light.light_energy
	_build_particle_layers()
	_build_lightning_rig()
	set_weather(default_weather, false)


func get_weather_label(wid: String = "") -> String:
	var k := current_weather if wid.is_empty() else wid
	return String(weather_labels.get(k, k))


func cycle_weather() -> String:
	var idx := WEATHER_ORDER.find(current_weather)
	var next_w := WEATHER_ORDER[(idx + 1) % WEATHER_ORDER.size()]
	set_weather(next_w, true)
	return next_w


func get_wind_sway(t: float, freq: float = 2.0, phase: float = 0.0) -> float:
	var gust := 0.72 + 0.28 * sin(t * 0.9 + phase)
	return (sin(t * freq + phase) + 0.38 * sin(t * freq * 1.9 + phase * 1.3)) * wind_strength * gust


func set_weather(weather_id: String, immediate_showcase: bool = true) -> void:
	if not weather_labels.has(weather_id):
		weather_id = "rain"
	current_weather = weather_id
	var is_rain := weather_id == "rain" or weather_id == "storm"
	var is_storm := weather_id == "storm"
	var is_wind := weather_id == "wind" or weather_id == "storm"
	var is_snow := weather_id == "snow"
	var is_clear := weather_id == "clear"

	match weather_id:
		"rain": wind_strength = 0.48
		"wind": wind_strength = 0.96
		"storm": wind_strength = 1.08
		"snow": wind_strength = 0.36
		"clear": wind_strength = 0.14

	if _rain_particles != null:
		_rain_particles.emitting = is_rain
		_rain_particles.amount = (145 if _is_mobile else 255) if is_storm else (105 if _is_mobile else 165)
		_rain_particles.direction = Vector3(-0.42 if is_storm else -0.16, -1.0, 0.08).normalized()
	if _splash_particles != null:
		_splash_particles.emitting = is_rain
	if _wind_ribbons != null:
		_wind_ribbons.emitting = is_wind
	if _leaf_particles != null:
		_leaf_particles.emitting = (weather_id == "rain" or weather_id == "wind" or weather_id == "storm")
	if _snow_far != null:
		_snow_far.emitting = is_snow
	if _snow_near != null:
		_snow_near.emitting = is_snow
	if _clear_motes != null:
		_clear_motes.emitting = is_clear or weather_id == "rain"

	_apply_atmosphere_grade(weather_id)
	_sync_water_uniforms()
	if is_storm:
		_storm_timer = 0.45 if immediate_showcase else 2.2
	else:
		_lightning_mesh.visible = false
		_lightning_light.light_energy = 0.0
		_flash_rect.color.a = 0.0
		lightning_flash_strength = 0.0
	if has_node("/root/AudioManager") and get_node("/root/AudioManager").has_method("set_weather_ambience"):
		get_node("/root/AudioManager").set_weather_ambience(weather_id)
	weather_changed.emit(current_weather, get_weather_label(current_weather))


func trigger_lightning_strike(play_sound: bool = true) -> void:
	_lightning_mesh.mesh = _build_forked_bolt_mesh(randf_range(-5.8, 5.8), randf_range(-13.6, -11.2))
	_lightning_mesh.visible = true
	_bolt_fade_timer = 0.42
	lightning_flash_strength = 1.0
	_lightning_light.light_energy = 3.2
	_flash_rect.color = Color(0.76, 0.88, 1.0, 0.24)
	if _camera_rig != null and _camera_rig.has_method("add_shake"):
		_camera_rig.call("add_shake", 0.14)
	if is_inside_tree():
		var tw := create_tween()
		tw.tween_property(_lightning_light, "light_energy", 0.35, 0.08)
		tw.parallel().tween_property(_flash_rect, "color:a", 0.04, 0.08)
		tw.tween_property(_lightning_light, "light_energy", 2.85, 0.05)
		tw.parallel().tween_property(_flash_rect, "color:a", 0.20, 0.05)
		tw.tween_property(_lightning_light, "light_energy", 0.0, 0.28)
		tw.parallel().tween_property(_flash_rect, "color:a", 0.0, 0.28)
		if play_sound and has_node("/root/AudioManager") and get_node("/root/AudioManager").has_method("play_thunder_rumble"):
			get_tree().create_timer(0.20).timeout.connect(func():
				if is_inside_tree() and has_node("/root/AudioManager"):
					get_node("/root/AudioManager").play_thunder_rumble()
			)


func _process(delta: float) -> void:
	if _bolt_fade_timer > 0.0:
		_bolt_fade_timer -= delta
		lightning_flash_strength = clampf(_bolt_fade_timer / 0.42, 0.0, 1.0)
		_lightning_mat.albedo_color.a = clampf(lightning_flash_strength * 1.4, 0.0, 1.0)
		if _bolt_fade_timer <= 0.0:
			_lightning_mesh.visible = false
			lightning_flash_strength = 0.0
	_sync_water_uniforms()
	if current_weather == "storm":
		_storm_timer -= delta
		if _storm_timer <= 0.0:
			trigger_lightning_strike(true)
			_storm_timer = randf_range(5.2, 8.8)


func _apply_atmosphere_grade(weather_id: String) -> void:
	if _world_env == null or _world_env.environment == null:
		return
	var env := _world_env.environment
	var bg := _base_env_bg
	var amb := _base_ambient
	var fog := _base_fog_col
	var dens := _base_fog_density
	var kcol := _base_key_col
	var keng := _base_key_energy
	match weather_id:
		"storm":
			bg = Color(0.032, 0.052, 0.105); amb = Color(0.16, 0.24, 0.44); fog = Color(0.09, 0.15, 0.28); dens = 0.017; kcol = Color(0.76, 0.86, 1.0); keng = 0.72
		"wind":
			bg = Color(0.07, 0.09, 0.16); amb = Color(0.25, 0.34, 0.54); fog = Color(0.18, 0.24, 0.36); dens = 0.011; kcol = Color(1.0, 0.82, 0.56); keng = 1.15
		"snow":
			bg = Color(0.11, 0.17, 0.28); amb = Color(0.42, 0.56, 0.78); fog = Color(0.32, 0.44, 0.62); dens = 0.0165; kcol = Color(0.84, 0.92, 1.0); keng = 1.18
		"clear":
			bg = Color(0.28, 0.38, 0.56); amb = Color(0.64, 0.66, 0.72); fog = Color(0.56, 0.58, 0.66); dens = 0.0055; kcol = Color(1.0, 0.88, 0.68); keng = 1.72
	env.background_color = bg
	env.ambient_light_color = amb
	env.fog_light_color = fog
	env.fog_density = dens
	if _key_light != null:
		_key_light.light_color = kcol
		_key_light.light_energy = keng


func _sync_water_uniforms() -> void:
	if _water_mat == null:
		return
	var is_rain := current_weather == "rain" or current_weather == "storm"
	_water_mat.set_shader_parameter("speed", 1.55 if current_weather == "storm" else (1.28 if current_weather == "wind" else (0.52 if current_weather == "snow" else 0.92)))
	_water_mat.set_shader_parameter("rain_rings", 1.0 if current_weather == "storm" else (0.82 if is_rain else 0.0))
	_water_mat.set_shader_parameter("lightning_flash", lightning_flash_strength)
	_water_mat.set_shader_parameter("snow_tint", 1.0 if current_weather == "snow" else 0.0)


func _build_particle_layers() -> void:
	var psh := ResourceLoader.load(PARTICLE_SHADER) as Shader
	_rain_particles = HD2DParticleVFXKit.make_weather_precipitation(PARTICLE_SHADER, Vector3(12.8, 4.5, 8.2), Color(0.76, 0.88, 1.0, 0.48), 110 if _is_mobile else 175, 12.0, Vector2(0.044, 0.58))
	_rain_particles.position = Vector3(1.2, 7.6, 0.0)
	add_child(_rain_particles)
	_splash_particles = CPUParticles3D.new()
	var sq := QuadMesh.new(); sq.size = Vector2(0.12, 0.065)
	if psh != null:
		var sm := ShaderMaterial.new(); sm.shader = psh; sm.set_shader_parameter("shape_mode", 0); sm.set_shader_parameter("billboard_mode_flag", 1.0); sq.material = sm
	_splash_particles.mesh = sq; _splash_particles.amount = 28 if _is_mobile else 50; _splash_particles.lifetime = 0.28; _splash_particles.emission_shape = CPUParticles3D.EMISSION_SHAPE_BOX; _splash_particles.emission_box_extents = Vector3(11.0, 0.02, 5.2); _splash_particles.position = Vector3(0.0, 0.07, 0.0); add_child(_splash_particles)
	_wind_ribbons = CPUParticles3D.new()
	var wq := QuadMesh.new(); wq.size = Vector2(2.6, 0.09)
	if psh != null:
		var wm := ShaderMaterial.new(); wm.shader = psh; wm.set_shader_parameter("shape_mode", 2); wm.set_shader_parameter("tint_color", Color(0.78, 0.90, 1.0, 0.34)); wm.set_shader_parameter("billboard_mode_flag", 0.0); wq.material = wm
	_wind_ribbons.mesh = wq; _wind_ribbons.amount = 22 if _is_mobile else 36; _wind_ribbons.lifetime = 1.25; _wind_ribbons.emission_shape = CPUParticles3D.EMISSION_SHAPE_BOX; _wind_ribbons.emission_box_extents = Vector3(2.5, 2.8, 5.8); _wind_ribbons.position = Vector3(11.5, 2.2, 0.0); _wind_ribbons.direction = Vector3(-1.0, -0.08, 0.06).normalized(); _wind_ribbons.initial_velocity_min = 11.5; _wind_ribbons.initial_velocity_max = 16.5; _wind_ribbons.gravity = Vector3.ZERO; _wind_ribbons.emitting = false; add_child(_wind_ribbons)
	_leaf_particles = HD2DParticleVFXKit.make_drifting_foliage_motes(PARTICLE_SHADER, Vector3(11.5, 3.2, 6.5), _foliage_color_a, _foliage_color_b, 20 if _is_mobile else 30, Vector2(0.18, 0.22))
	_leaf_particles.position = Vector3(1.5, 3.4, 0.0); add_child(_leaf_particles)
	_snow_far = _make_snow_layer("WeatherSnowFar", 75 if _is_mobile else 140, 0.11, 1.35, 2.25, Vector3(13.0, 3.5, 8.5), 0.72); add_child(_snow_far)
	_snow_near = _make_snow_layer("WeatherSnowNear", 28 if _is_mobile else 54, 0.22, 1.85, 2.95, Vector3(11.0, 2.8, 6.0), 0.92); add_child(_snow_near)
	_clear_motes = HD2DParticleVFXKit.make_ambient_bokeh_motes(PARTICLE_SHADER, Vector3(10.5, 2.4, 5.5), Color(1.0, 0.88, 0.48, 0.80), Color(1.0, 0.58, 0.20, 0.0), 20 if _is_mobile else 30); _clear_motes.position = Vector3(0.0, 1.8, -0.5); add_child(_clear_motes)


func _make_snow_layer(lname: String, amt: int, flake_sz: float, vmin: float, vmax: float, extents: Vector3, alpha_peak: float) -> CPUParticles3D:
	var sp := CPUParticles3D.new(); sp.name = lname
	var q := QuadMesh.new(); q.size = Vector2(flake_sz, flake_sz)
	var psh := ResourceLoader.load(PARTICLE_SHADER) as Shader
	if psh != null:
		var sm := ShaderMaterial.new(); sm.shader = psh; sm.set_shader_parameter("shape_mode", 0); sm.set_shader_parameter("tint_color", Color(0.84, 0.93, 1.0, alpha_peak)); sm.set_shader_parameter("core_color", Color(1, 1, 1, 1)); sm.set_shader_parameter("emission_boost", 1.35); sm.set_shader_parameter("billboard_mode_flag", 1.0); q.material = sm
	sp.mesh = q; sp.amount = amt; sp.lifetime = 4.6; sp.preprocess = 1.8; sp.emission_shape = CPUParticles3D.EMISSION_SHAPE_BOX; sp.emission_box_extents = extents; sp.position = Vector3(1.5, 6.8, 0.0); sp.direction = Vector3(-0.34, -1.0, 0.08).normalized(); sp.spread = 24.0; sp.initial_velocity_min = vmin; sp.initial_velocity_max = vmax; sp.gravity = Vector3(-0.25, -0.35, 0.0); sp.emitting = false
	return sp


func _build_lightning_rig() -> void:
	_lightning_light.rotation_degrees = Vector3(-42.0, -28.0, 0.0); _lightning_light.light_color = Color(0.74, 0.88, 1.0); _lightning_light.light_energy = 0.0; add_child(_lightning_light)
	_lightning_mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED; _lightning_mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA; _lightning_mat.cull_mode = BaseMaterial3D.CULL_DISABLED; _lightning_mat.albedo_color = Color(0.92, 0.97, 1.0, 1.0); _lightning_mat.emission_enabled = true; _lightning_mat.emission = Color(0.72, 0.90, 1.0); _lightning_mat.emission_energy_multiplier = 4.2
	_lightning_mesh.material_override = _lightning_mat; _lightning_mesh.visible = false; add_child(_lightning_mesh)
	_flash_layer.layer = 6; add_child(_flash_layer)
	_flash_rect.set_anchors_preset(Control.PRESET_FULL_RECT); _flash_rect.mouse_filter = Control.MOUSE_FILTER_IGNORE; _flash_rect.color = Color(0.76, 0.88, 1.0, 0.0); _flash_layer.add_child(_flash_rect)


func _build_forked_bolt_mesh(start_x: float, z_pos: float) -> ArrayMesh:
	var st := SurfaceTool.new(); st.begin(Mesh.PRIMITIVE_TRIANGLES)
	var pts: Array[Vector3] = [Vector3(start_x, 12.2, z_pos)]
	var cur := pts[0]
	for _i in range(9):
		cur = Vector3(cur.x + randf_range(-0.95, 0.95), cur.y - randf_range(0.95, 1.25), z_pos)
		pts.append(cur)
	_append_ribbon(st, pts, 0.16, 0.05)
	for bi in [2, 5]:
		var bpts: Array[Vector3] = [pts[bi]]; var bcur := pts[bi]; var side := -1.0 if bi == 2 else 1.0
		for _k in range(4):
			bcur = Vector3(bcur.x + side * randf_range(0.45, 0.95), bcur.y - randf_range(0.55, 0.85), z_pos)
			bpts.append(bcur)
		_append_ribbon(st, bpts, 0.09, 0.025)
	return st.commit()


static func _append_ribbon(st: SurfaceTool, pts: Array[Vector3], w_start: float, w_end: float) -> void:
	var n := pts.size()
	for i in range(n - 1):
		var a := pts[i]; var b := pts[i + 1]
		var w0 := lerpf(w_start, w_end, float(i) / maxf(1.0, float(n - 1)))
		var w1 := lerpf(w_start, w_end, float(i + 1) / maxf(1.0, float(n - 1)))
		var seg := (b - a).normalized(); var perp := Vector3(-seg.y, seg.x, 0.0).normalized()
		st.add_vertex(a - perp * w0); st.add_vertex(a + perp * w0); st.add_vertex(b + perp * w1)
		st.add_vertex(a - perp * w0); st.add_vertex(b + perp * w1); st.add_vertex(b - perp * w1)
