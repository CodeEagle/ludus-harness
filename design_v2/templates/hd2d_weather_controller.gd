class_name HD2DWeatherController
extends Node3D
## LUDUS-HARNESS v8.6 — Studio-Grade Dynamic HD-2D Weather System (`HD2D-WEATHER-SYS-01`)
## Supports 5 deeply coupled atmospheric presets: `rain` (暮雨), `wind` (狂风), `storm` (雷暴), `snow` (飞雪), `clear` (晴霁).
## Features:
##   1. Shared World-Surface Accumulation & Wetness Next-Pass (`hd2d_weather_surface.gdshader`):
##      organic noise-masked snow piles on roofs/bridge/lanterns + rain-wet puddles & lightning specular glaze.
##   2. 3-Depth Parallax Rain (far mist curtain, mid wind-slanted streaks, near bright lens streaks) + flat splash rings.
##   3. Calligraphic Curved Flowing Wind-Gust Ribbons (`hd2d_wind_ribbon.gdshader`) + gust-wave surging leaf spirals.
##   4. Dual-Layer Plasma Forked Sky Lightning Bolt + Sheet-Lit Rolling Storm Cloud Bank (`hd2d_storm_cloud.gdshader`)
##      + double-strobe directional lighting + lantern contrast dip + delayed rolling thunder WAV.
##   5. 3-Depth Parallax Snowfall (far spindrift, mid flakes, near soft bokeh snow orbs) + edge-weighted Weather Lens
##      (`hd2d_weather_lens.gdshader` — winter frost crystals, rain mist, dawn warmth, storm sky-pulse).

signal weather_changed(weather_id: String, display_label: String)

const PARTICLE_SHADER := "res://shaders/hd2d_vfx_particle.gdshader"
const WIND_RIBBON_SHADER := "res://shaders/hd2d_wind_ribbon.gdshader"
const WEATHER_LENS_SHADER := "res://shaders/hd2d_weather_lens.gdshader"
const STORM_CLOUD_SHADER := "res://shaders/hd2d_storm_cloud.gdshader"
const SURFACE_OVERLAY_SHADER := "res://shaders/hd2d_weather_surface.gdshader"

const WEATHER_ORDER: Array[String] = ["rain", "wind", "storm", "snow", "clear"]
const WEATHER_LABELS := {
	"rain": "Rain",
	"wind": "Gale Wind",
	"storm": "Thunderstorm",
	"snow": "Snowfall",
	"clear": "Clear",
}

var current_weather: String = "rain"
var wind_strength: float = 0.48
var lightning_flash_strength: float = 0.0
var weather_wet: float = 0.0
var weather_snow: float = 0.0
var surface_overlay_mat: ShaderMaterial = null

var _target_wet: float = 0.0
var _target_snow: float = 0.0
var _target_cloud_opacity: float = 0.0
var _cur_cloud_opacity: float = 0.0
var _target_frost_lens: float = 0.0
var _cur_frost_lens: float = 0.0
var _target_rain_lens: float = 0.0
var _cur_rain_lens: float = 0.0
var _target_sun_lens: float = 0.0
var _cur_sun_lens: float = 0.0

var _world_env: WorldEnvironment = null
var _key_light: DirectionalLight3D = null
var _water_mat: ShaderMaterial = null
var _camera_rig: Node3D = null
var _lantern_lights: Array[Dictionary] = []

var _base_env_bg := Color(0.055, 0.085, 0.165)
var _base_ambient := Color(0.20, 0.32, 0.56)
var _base_fog_col := Color(0.15, 0.23, 0.38)
var _base_fog_density: float = 0.012
var _base_key_col := Color(1.0, 0.78, 0.52)
var _base_key_energy: float = 1.08

# 3-Depth Rain + Ground Splashes + Eave Drips
var _rain_far: CPUParticles3D = null
var _rain_mid: CPUParticles3D = null
var _rain_near: CPUParticles3D = null
var _splash_particles: CPUParticles3D = null
var _eave_drip_nodes: Array[CPUParticles3D] = []

# Calligraphic Wind Ribbons + Tumbling Swirling Foliage
var _wind_ribbons: CPUParticles3D = null
var _leaf_particles: CPUParticles3D = null

# 3-Depth Parallax Snowfall
var _snow_far: CPUParticles3D = null
var _snow_mid: CPUParticles3D = null
var _snow_near: CPUParticles3D = null

# Clear Dawn Golden Motes
var _clear_motes: CPUParticles3D = null

# Storm Cloud Bank + Dual-Layer Plasma Forked Lightning + Weather Lens Overlay
var _cloud_mesh := MeshInstance3D.new()
var _cloud_mat: ShaderMaterial = null
var _lightning_light := DirectionalLight3D.new()
var _bolt_core_mesh := MeshInstance3D.new()
var _bolt_halo_mesh := MeshInstance3D.new()
var _bolt_core_mat := StandardMaterial3D.new()
var _bolt_halo_mat := StandardMaterial3D.new()
var _lens_layer := CanvasLayer.new()
var _lens_rect := ColorRect.new()
var _lens_mat: ShaderMaterial = null

var _storm_timer: float = 2.0
var _bolt_fade_timer: float = 0.0
var _clock: float = 0.0
var _is_mobile: bool = false
var _foliage_color_a := Color(0.92, 0.36, 0.20, 0.94)
var _foliage_color_b := Color(0.98, 0.68, 0.24, 0.0)


func _init() -> void:
	var surf_sh := ResourceLoader.load(SURFACE_OVERLAY_SHADER) as Shader
	if surf_sh != null:
		surface_overlay_mat = ShaderMaterial.new()
		surface_overlay_mat.shader = surf_sh
		surface_overlay_mat.set_shader_parameter("weather_wet", 0.0)
		surface_overlay_mat.set_shader_parameter("weather_snow", 0.0)
		surface_overlay_mat.set_shader_parameter("lightning_flash", 0.0)


func attach_surface_overlay(mat: Material) -> void:
	if surface_overlay_mat == null or mat == null:
		return
	if mat is StandardMaterial3D:
		(mat as StandardMaterial3D).next_pass = surface_overlay_mat


func register_lantern_lights(lights: Array[OmniLight3D]) -> void:
	_lantern_lights.clear()
	for lt in lights:
		if is_instance_valid(lt):
			_lantern_lights.append({"light": lt, "base_energy": lt.light_energy, "phase": randf() * TAU})


func add_eave_drip_line(pos: Vector3, width_x: float = 2.2) -> void:
	var dp := CPUParticles3D.new()
	dp.name = "WeatherEaveDrips"
	var dq := QuadMesh.new()
	dq.size = Vector2(0.036, 0.22)
	var psh := ResourceLoader.load(PARTICLE_SHADER) as Shader
	if psh != null:
		var dm := ShaderMaterial.new()
		dm.shader = psh
		dm.set_shader_parameter("shape_mode", 4)
		dm.set_shader_parameter("tint_color", Color(1.0, 0.90, 0.68, 0.72))
		dm.set_shader_parameter("core_color", Color(1.0, 0.98, 0.88, 0.98))
		dm.set_shader_parameter("emission_boost", 1.75)
		dm.set_shader_parameter("billboard_mode_flag", 2.0)
		dq.material = dm
	dp.mesh = dq
	dp.amount = 10 if _is_mobile else 18
	dp.lifetime = 0.55
	dp.emission_shape = CPUParticles3D.EMISSION_SHAPE_BOX
	dp.emission_box_extents = Vector3(width_x * 0.5, 0.02, 0.05)
	dp.position = pos
	dp.direction = Vector3(0.0, -1.0, 0.0)
	dp.spread = 3.0
	dp.initial_velocity_min = 2.6
	dp.initial_velocity_max = 3.8
	dp.gravity = Vector3(0.0, -9.8, 0.0)
	dp.emitting = (current_weather == "rain" or current_weather == "storm")
	add_child(dp)
	_eave_drip_nodes.append(dp)


func setup(
	world_env: WorldEnvironment,
	key_light: DirectionalLight3D,
	water_mat: ShaderMaterial = null,
	camera_rig: Node3D = null,
	default_weather: String = "rain",
	foliage_a: Color = Color(0.92, 0.36, 0.20, 0.94),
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
	_build_storm_clouds_and_lightning()
	_build_weather_lens()
	set_weather(default_weather, false)
	# Snap initial surface accumulation immediately so initial scene boot matches weather cleanly!
	weather_wet = _target_wet
	weather_snow = _target_snow
	_cur_cloud_opacity = _target_cloud_opacity
	_cur_frost_lens = _target_frost_lens
	_cur_rain_lens = _target_rain_lens
	_cur_sun_lens = _target_sun_lens
	_sync_all_shaders()


func get_weather_label(wid: String = "") -> String:
	var k := current_weather if wid.is_empty() else wid
	return String(WEATHER_LABELS.get(k, "Rain"))


func cycle_weather() -> String:
	var idx := WEATHER_ORDER.find(current_weather)
	var next_w := WEATHER_ORDER[(idx + 1) % WEATHER_ORDER.size()]
	set_weather(next_w, true)
	return next_w


func get_wind_sway(t: float, freq: float = 2.0, phase: float = 0.0) -> float:
	# Organic gust-front surge wave sweeping across the map!
	var gust := 0.58 + 0.42 * pow(0.5 + 0.5 * sin(t * 0.72 + phase * 0.4), 1.6)
	return (sin(t * freq + phase) + 0.40 * sin(t * freq * 1.9 + phase * 1.3)) * wind_strength * gust


func set_weather(weather_id: String, immediate_showcase: bool = true) -> void:
	if not WEATHER_LABELS.has(weather_id):
		weather_id = "rain"
	current_weather = weather_id

	var is_rain := weather_id == "rain" or weather_id == "storm"
	var is_storm := weather_id == "storm"
	var is_wind := weather_id == "wind" or weather_id == "storm"
	var is_snow := weather_id == "snow"
	var is_clear := weather_id == "clear"

	match weather_id:
		"rain":
			wind_strength = 0.52
			_target_wet = 0.82
			_target_snow = 0.0
			_target_cloud_opacity = 0.42
			_target_frost_lens = 0.0
			_target_rain_lens = 0.62
			_target_sun_lens = 0.0
		"wind":
			wind_strength = 1.05
			_target_wet = 0.18
			_target_snow = 0.0
			_target_cloud_opacity = 0.28
			_target_frost_lens = 0.0
			_target_rain_lens = 0.18
			_target_sun_lens = 0.0
		"storm":
			wind_strength = 1.18
			_target_wet = 1.0
			_target_snow = 0.0
			_target_cloud_opacity = 0.88
			_target_frost_lens = 0.0
			_target_rain_lens = 0.95
			_target_sun_lens = 0.0
		"snow":
			wind_strength = 0.42
			_target_wet = 0.0
			_target_snow = 1.0
			_target_cloud_opacity = 0.52
			_target_frost_lens = 0.88
			_target_rain_lens = 0.0
			_target_sun_lens = 0.0
		"clear":
			wind_strength = 0.16
			_target_wet = 0.0
			_target_snow = 0.0
			_target_cloud_opacity = 0.0
			_target_frost_lens = 0.0
			_target_rain_lens = 0.0
			_target_sun_lens = 0.85

	# 3-Depth Parallax Rain
	var rain_angle := Vector3(-0.46 if is_storm else -0.18, -1.0, 0.08).normalized()
	if _rain_far != null:
		_rain_far.emitting = is_rain
		_rain_far.amount = (115 if _is_mobile else 190) if is_storm else (85 if _is_mobile else 140)
		_rain_far.direction = rain_angle
	if _rain_mid != null:
		_rain_mid.emitting = is_rain
		_rain_mid.amount = (110 if _is_mobile else 185) if is_storm else (75 if _is_mobile else 125)
		_rain_mid.direction = rain_angle
		_rain_mid.initial_velocity_min = 14.8 if is_storm else 11.8
		_rain_mid.initial_velocity_max = 18.2 if is_storm else 14.4
	if _rain_near != null:
		_rain_near.emitting = is_rain
		_rain_near.amount = (38 if _is_mobile else 64) if is_storm else (24 if _is_mobile else 42)
		_rain_near.direction = rain_angle
	if _splash_particles != null:
		_splash_particles.emitting = is_rain
		_splash_particles.amount = (48 if _is_mobile else 86) if is_storm else (34 if _is_mobile else 62)
	for dp in _eave_drip_nodes:
		if is_instance_valid(dp):
			dp.emitting = is_rain

	# Calligraphic Wind Ribbons + Tumbling Leaves
	if _wind_ribbons != null:
		_wind_ribbons.emitting = is_wind
		_wind_ribbons.amount = (14 if _is_mobile else 24) if weather_id == "wind" else (10 if _is_mobile else 16)
	if _leaf_particles != null:
		_leaf_particles.emitting = (weather_id == "rain" or weather_id == "wind" or weather_id == "storm")
		_leaf_particles.amount = (46 if _is_mobile else 84) if weather_id == "wind" else (20 if _is_mobile else 34)
		_leaf_particles.direction = Vector3(-1.0, -0.18 if is_wind else -0.52, 0.14).normalized()
		_leaf_particles.initial_velocity_min = 3.8 if weather_id == "wind" else (2.8 if is_storm else 0.85)
		_leaf_particles.initial_velocity_max = 7.4 if weather_id == "wind" else (5.2 if is_storm else 1.65)

	# 3-Depth Parallax Snowfall
	if _snow_far != null:
		_snow_far.emitting = is_snow
	if _snow_mid != null:
		_snow_mid.emitting = is_snow
	if _snow_near != null:
		_snow_near.emitting = is_snow
	if _clear_motes != null:
		_clear_motes.emitting = is_clear or weather_id == "rain"

	_apply_atmosphere_grade(weather_id)

	if is_storm:
		_storm_timer = 0.45 if immediate_showcase else 2.0
	else:
		_bolt_core_mesh.visible = false
		_bolt_halo_mesh.visible = false
		_lightning_light.light_energy = 0.0
		lightning_flash_strength = 0.0

	if has_node("/root/AudioManager") and get_node("/root/AudioManager").has_method("set_weather_ambience"):
		get_node("/root/AudioManager").set_weather_ambience(weather_id)

	weather_changed.emit(current_weather, get_weather_label(current_weather))


func trigger_lightning_strike(play_sound: bool = true) -> void:
	# Frame forked plasma lightning bolt cleanly inside the visible upper river valley (x in [-4.0..4.0], y in [1.4..8.4])!
	var bolt_x := randf_range(-3.6, 3.6)
	var bolt_z := randf_range(-12.2, -10.4)
	var meshes := _build_dual_plasma_bolt(bolt_x, bolt_z)
	_bolt_core_mesh.mesh = meshes[0]
	_bolt_halo_mesh.mesh = meshes[1]
	_bolt_core_mesh.visible = true
	_bolt_halo_mesh.visible = true
	_bolt_fade_timer = 0.46
	lightning_flash_strength = 1.0
	_lightning_light.light_energy = 4.2

	if _camera_rig != null and _camera_rig.has_method("add_shake"):
		_camera_rig.call("add_shake", 0.16)

	if is_inside_tree():
		var tw := create_tween()
		# Authentic double-strobe storm flash envelope (flash -> brief dip -> brighter restrike -> smooth decay)
		tw.tween_property(_lightning_light, "light_energy", 0.55, 0.07)
		tw.tween_property(_lightning_light, "light_energy", 4.60, 0.06)
		tw.tween_property(_lightning_light, "light_energy", 0.0, 0.34).set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_OUT)
		if play_sound and has_node("/root/AudioManager") and get_node("/root/AudioManager").has_method("play_thunder_rumble"):
			get_tree().create_timer(0.24).timeout.connect(func():
				if is_inside_tree() and has_node("/root/AudioManager"):
					get_node("/root/AudioManager").play_thunder_rumble()
			)


func _process(delta: float) -> void:
	_clock += delta
	# Smooth accumulation/melt ramps (fast enough to feel rewarding when toggling, gradual enough to feel organic!)
	var rate := minf(1.0, delta * 1.65)
	weather_wet = lerpf(weather_wet, _target_wet, rate)
	weather_snow = lerpf(weather_snow, _target_snow, rate)
	_cur_cloud_opacity = lerpf(_cur_cloud_opacity, _target_cloud_opacity, rate)
	_cur_frost_lens = lerpf(_cur_frost_lens, _target_frost_lens, rate)
	_cur_rain_lens = lerpf(_cur_rain_lens, _target_rain_lens, rate)
	_cur_sun_lens = lerpf(_cur_sun_lens, _target_sun_lens, rate)

	if _bolt_fade_timer > 0.0:
		_bolt_fade_timer -= delta
		lightning_flash_strength = clampf(_bolt_fade_timer / 0.46, 0.0, 1.0)
		var flick := 1.0 if (_bolt_fade_timer > 0.32 or (_bolt_fade_timer < 0.28 and _bolt_fade_timer > 0.16)) else 0.38
		_bolt_core_mat.albedo_color.a = clampf(lightning_flash_strength * 1.45 * flick, 0.0, 1.0)
		_bolt_halo_mat.albedo_color.a = clampf(lightning_flash_strength * 0.72 * flick, 0.0, 0.78)
		if _bolt_fade_timer <= 0.0:
			_bolt_core_mesh.visible = false
			_bolt_halo_mesh.visible = false
			lightning_flash_strength = 0.0

	# Organic lantern wind flicker + temporary contrast dip during white lightning flash!
	for entry in _lantern_lights:
		var lt: OmniLight3D = entry["light"]
		if is_instance_valid(lt):
			var base_e: float = float(entry["base_energy"])
			var ph: float = float(entry["phase"])
			var wind_flicker := 1.0 + sin(_clock * (5.2 + wind_strength * 6.0) + ph) * (0.04 + wind_strength * 0.09)
			var lightning_dip := 1.0 - lightning_flash_strength * 0.38
			lt.light_energy = base_e * wind_flicker * lightning_dip

	_sync_all_shaders()

	if current_weather == "storm":
		_storm_timer -= delta
		if _storm_timer <= 0.0:
			trigger_lightning_strike(true)
			_storm_timer = randf_range(4.8, 8.2)


func _sync_all_shaders() -> void:
	if surface_overlay_mat != null:
		surface_overlay_mat.set_shader_parameter("weather_wet", weather_wet)
		surface_overlay_mat.set_shader_parameter("weather_snow", weather_snow)
		surface_overlay_mat.set_shader_parameter("lightning_flash", lightning_flash_strength)
	if _cloud_mat != null:
		_cloud_mat.set_shader_parameter("cloud_opacity", _cur_cloud_opacity)
		_cloud_mat.set_shader_parameter("cloud_flash", lightning_flash_strength)
		_cloud_mat.set_shader_parameter("drift_speed", 0.025 + wind_strength * 0.065)
	if _lens_mat != null:
		_lens_mat.set_shader_parameter("frost_amount", _cur_frost_lens)
		_lens_mat.set_shader_parameter("rain_mist_amount", _cur_rain_lens)
		_lens_mat.set_shader_parameter("sun_warmth_amount", _cur_sun_lens)
		_lens_mat.set_shader_parameter("lightning_flash", lightning_flash_strength)
	if _water_mat != null:
		var is_rain := current_weather == "rain" or current_weather == "storm"
		var spd := 1.65 if current_weather == "storm" else (1.35 if current_weather == "wind" else (0.48 if current_weather == "snow" else (0.62 if current_weather == "clear" else 0.96)))
		_water_mat.set_shader_parameter("speed", spd)
		_water_mat.set_shader_parameter("rain_rings", 1.0 if current_weather == "storm" else (0.88 if is_rain else 0.0))
		_water_mat.set_shader_parameter("lightning_flash", lightning_flash_strength)
		_water_mat.set_shader_parameter("snow_tint", weather_snow)


func _apply_atmosphere_grade(weather_id: String) -> void:
	if _world_env == null or _world_env.environment == null:
		return
	var env := _world_env.environment
	var target_bg := _base_env_bg
	var target_amb := _base_ambient
	var target_fog := _base_fog_col
	var target_dens := _base_fog_density
	var target_kcol := _base_key_col
	var target_keng := _base_key_energy

	match weather_id:
		"storm":
			target_bg = Color(0.026, 0.044, 0.095)
			target_amb = Color(0.14, 0.22, 0.42)
			target_fog = Color(0.08, 0.14, 0.26)
			target_dens = 0.0185
			target_kcol = Color(0.72, 0.84, 1.0)
			target_keng = 0.68
		"wind":
			target_bg = Color(0.068, 0.088, 0.155)
			target_amb = Color(0.24, 0.34, 0.54)
			target_fog = Color(0.18, 0.25, 0.38)
			target_dens = 0.0115
			target_kcol = Color(1.0, 0.82, 0.54)
			target_keng = 1.18
		"snow":
			target_bg = Color(0.085, 0.135, 0.24)
			target_amb = Color(0.30, 0.42, 0.64)
			target_fog = Color(0.24, 0.35, 0.54)
			target_dens = 0.0155
			target_kcol = Color(0.78, 0.88, 1.0)
			target_keng = 0.86
		"clear":
			target_bg = Color(0.32, 0.44, 0.64)
			target_amb = Color(0.72, 0.70, 0.72)
			target_fog = Color(0.62, 0.62, 0.68)
			target_dens = 0.0052
			target_kcol = Color(1.0, 0.88, 0.66)
			target_keng = 1.78

	if is_inside_tree():
		var tw := create_tween().set_parallel(true)
		tw.tween_property(env, "background_color", target_bg, 0.72)
		tw.tween_property(env, "ambient_light_color", target_amb, 0.72)
		tw.tween_property(env, "fog_light_color", target_fog, 0.72)
		tw.tween_property(env, "fog_density", target_dens, 0.72)
		if _key_light != null:
			tw.tween_property(_key_light, "light_color", target_kcol, 0.72)
			tw.tween_property(_key_light, "light_energy", target_keng, 0.72)
	else:
		env.background_color = target_bg
		env.ambient_light_color = target_amb
		env.fog_light_color = target_fog
		env.fog_density = target_dens
		if _key_light != null:
			_key_light.light_color = target_kcol
			_key_light.light_energy = target_keng


func _build_particle_layers() -> void:
	var psh := ResourceLoader.load(PARTICLE_SHADER) as Shader

	# 1. 3-Depth Parallax Rain (Far cool mist streaks + Mid crisp world streaks + Near bright lens-close streaks!)
	_rain_far = HD2DParticleVFXKit.make_weather_precipitation(
		PARTICLE_SHADER, Vector3(14.5, 4.2, 4.0), Color(0.68, 0.82, 0.98, 0.42),
		85 if _is_mobile else 140, 10.2, Vector2(0.036, 0.62)
	)
	_rain_far.name = "WeatherRainFar"
	_rain_far.position = Vector3(1.4, 7.6, -5.8)
	add_child(_rain_far)

	_rain_mid = HD2DParticleVFXKit.make_weather_precipitation(
		PARTICLE_SHADER, Vector3(12.2, 4.2, 5.2), Color(0.84, 0.92, 1.0, 0.64),
		75 if _is_mobile else 125, 12.6, Vector2(0.052, 0.76)
	)
	_rain_mid.name = "WeatherRainMid"
	_rain_mid.position = Vector3(1.2, 7.8, 0.0)
	add_child(_rain_mid)

	_rain_near = HD2DParticleVFXKit.make_weather_precipitation(
		PARTICLE_SHADER, Vector3(10.5, 3.6, 2.8), Color(0.94, 0.97, 1.0, 0.76),
		24 if _is_mobile else 42, 16.5, Vector2(0.068, 1.05)
	)
	_rain_near.name = "WeatherRainNear"
	_rain_near.position = Vector3(1.0, 7.2, 5.2)
	add_child(_rain_near)

	# 2. Ground Rain Splash Crowns (bright mist pops on wet flagstones & bridge!)
	_splash_particles = CPUParticles3D.new()
	_splash_particles.name = "WeatherRainSplashes"
	var sq := QuadMesh.new()
	sq.size = Vector2(0.18, 0.09)
	if psh != null:
		var sm := ShaderMaterial.new()
		sm.shader = psh
		sm.set_shader_parameter("shape_mode", 0)
		sm.set_shader_parameter("tint_color", Color(0.86, 0.94, 1.0, 0.68))
		sm.set_shader_parameter("core_color", Color(1.0, 1.0, 1.0, 1.0))
		sm.set_shader_parameter("emission_boost", 1.55)
		sm.set_shader_parameter("billboard_mode_flag", 1.0)
		sq.material = sm
	_splash_particles.mesh = sq
	_splash_particles.amount = 34 if _is_mobile else 62
	_splash_particles.lifetime = 0.26
	_splash_particles.emission_shape = CPUParticles3D.EMISSION_SHAPE_BOX
	_splash_particles.emission_box_extents = Vector3(10.8, 0.02, 4.8)
	_splash_particles.position = Vector3(0.0, 0.08, 0.0)
	_splash_particles.direction = Vector3(0.0, 1.0, 0.0)
	_splash_particles.spread = 52.0
	_splash_particles.initial_velocity_min = 0.62
	_splash_particles.initial_velocity_max = 1.25
	_splash_particles.gravity = Vector3(0.0, -7.8, 0.0)
	add_child(_splash_particles)

	# 3. Calligraphic Flowing S-Curved Wind-Gust Ribbons (`hd2d_wind_ribbon.gdshader`)!
	_wind_ribbons = CPUParticles3D.new()
	_wind_ribbons.name = "WeatherWindGustRibbons"
	var wq := QuadMesh.new()
	wq.size = Vector2(5.2, 0.56)
	var wsh := ResourceLoader.load(WIND_RIBBON_SHADER) as Shader
	if wsh != null:
		var wm := ShaderMaterial.new()
		wm.shader = wsh
		wm.set_shader_parameter("ribbon_color", Color(0.84, 0.94, 1.0, 0.62))
		wm.set_shader_parameter("core_color", Color(1.0, 0.98, 0.92, 0.92))
		wm.set_shader_parameter("wave_speed", 9.5)
		wm.set_shader_parameter("wave_amp", 0.28)
		wq.material = wm
	_wind_ribbons.mesh = wq
	_wind_ribbons.amount = 14 if _is_mobile else 24
	_wind_ribbons.lifetime = 1.35
	_wind_ribbons.preprocess = 0.8
	_wind_ribbons.emission_shape = CPUParticles3D.EMISSION_SHAPE_BOX
	_wind_ribbons.emission_box_extents = Vector3(2.8, 2.5, 5.2)
	_wind_ribbons.position = Vector3(11.8, 2.3, 0.0)
	_wind_ribbons.direction = Vector3(-1.0, -0.06, 0.05).normalized()
	_wind_ribbons.spread = 7.0
	_wind_ribbons.initial_velocity_min = 12.2
	_wind_ribbons.initial_velocity_max = 17.5
	_wind_ribbons.gravity = Vector3.ZERO
	var wramp := Gradient.new()
	wramp.offsets = PackedFloat32Array([0.0, 0.22, 0.78, 1.0])
	wramp.colors = PackedColorArray([Color(1, 1, 1, 0), Color(1, 1, 1, 0.88), Color(1, 1, 1, 0.78), Color(1, 1, 1, 0)])
	_wind_ribbons.color_ramp = wramp
	_wind_ribbons.emitting = false
	add_child(_wind_ribbons)

	# 4. Spiraling Tumbling Autumn / Bamboo Leaves
	_leaf_particles = HD2DParticleVFXKit.make_drifting_foliage_motes(
		PARTICLE_SHADER, Vector3(11.8, 3.2, 6.2),
		_foliage_color_a, _foliage_color_b,
		22 if _is_mobile else 36, Vector2(0.22, 0.26)
	)
	_leaf_particles.name = "WeatherSwirlingFoliage"
	_leaf_particles.position = Vector3(2.4, 3.4, 0.0)
	_leaf_particles.tangential_accel_min = -1.2
	_leaf_particles.tangential_accel_max = 1.2
	add_child(_leaf_particles)

	# 5. 3-Depth Parallax Snowfall (Far fine spindrift + Mid flakes + Near defocused bokeh snow orbs!)
	_snow_far = _make_snow_layer("WeatherSnowFar", 70 if _is_mobile else 125, 0.09, 1.15, 1.85, Vector3(14.0, 3.8, 4.5), Vector3(1.8, 7.2, -5.2), 0.58)
	_snow_mid = _make_snow_layer("WeatherSnowMid", 55 if _is_mobile else 98, 0.16, 1.55, 2.45, Vector3(12.0, 3.2, 5.2), Vector3(1.5, 6.8, 0.2), 0.84)
	_snow_near = _make_snow_layer("WeatherSnowNear", 22 if _is_mobile else 42, 0.30, 2.05, 3.15, Vector3(10.0, 2.4, 2.8), Vector3(1.2, 6.0, 4.8), 0.94)
	add_child(_snow_far)
	add_child(_snow_mid)
	add_child(_snow_near)

	# 6. Clear Dawn Warm Golden Pollen / Lantern Motes
	_clear_motes = HD2DParticleVFXKit.make_ambient_bokeh_motes(
		PARTICLE_SHADER, Vector3(10.5, 2.5, 5.5),
		Color(1.0, 0.90, 0.52, 0.85), Color(1.0, 0.62, 0.22, 0.0),
		22 if _is_mobile else 34
	)
	_clear_motes.name = "WeatherLanternBokehMotes"
	_clear_motes.position = Vector3(0.0, 1.9, -0.5)
	add_child(_clear_motes)


func _make_snow_layer(lname: String, amt: int, flake_sz: float, vmin: float, vmax: float, extents: Vector3, pos: Vector3, alpha_peak: float) -> CPUParticles3D:
	var sp := CPUParticles3D.new()
	sp.name = lname
	var q := QuadMesh.new()
	q.size = Vector2(flake_sz, flake_sz)
	var psh := ResourceLoader.load(PARTICLE_SHADER) as Shader
	if psh != null:
		var sm := ShaderMaterial.new()
		sm.shader = psh
		sm.set_shader_parameter("shape_mode", 0)
		sm.set_shader_parameter("tint_color", Color(0.84, 0.94, 1.0, alpha_peak))
		sm.set_shader_parameter("core_color", Color(1.0, 1.0, 1.0, 1.0))
		sm.set_shader_parameter("emission_boost", 1.45)
		sm.set_shader_parameter("billboard_mode_flag", 1.0)
		q.material = sm
	sp.mesh = q
	sp.amount = amt
	sp.lifetime = 4.8
	sp.preprocess = 2.2
	sp.emission_shape = CPUParticles3D.EMISSION_SHAPE_BOX
	sp.emission_box_extents = extents
	sp.position = pos
	sp.direction = Vector3(-0.36, -1.0, 0.08).normalized()
	sp.spread = 26.0
	sp.initial_velocity_min = vmin
	sp.initial_velocity_max = vmax
	sp.gravity = Vector3(-0.28, -0.32, 0.0)
	sp.tangential_accel_min = -0.45
	sp.tangential_accel_max = 0.45
	sp.scale_amount_min = 0.62
	sp.scale_amount_max = 1.32
	var ramp := Gradient.new()
	ramp.offsets = PackedFloat32Array([0.0, 0.16, 0.80, 1.0])
	ramp.colors = PackedColorArray([Color(1, 1, 1, 0), Color(1, 1, 1, 1), Color(1, 1, 1, 0.90), Color(1, 1, 1, 0)])
	sp.color_ramp = ramp
	sp.emitting = false
	return sp


func _build_storm_clouds_and_lightning() -> void:
	# Rolling storm cloud bank positioned cleanly inside upper telephoto sky horizon!
	var csh := ResourceLoader.load(STORM_CLOUD_SHADER) as Shader
	if csh != null:
		_cloud_mat = ShaderMaterial.new()
		_cloud_mat.shader = csh
		_cloud_mat.set_shader_parameter("cloud_opacity", 0.0)
		_cloud_mat.set_shader_parameter("cloud_flash", 0.0)
		var cq := QuadMesh.new()
		cq.size = Vector2(44.0, 10.5)
		_cloud_mesh.name = "StormCloudBank"
		_cloud_mesh.mesh = cq
		_cloud_mesh.material_override = _cloud_mat
		_cloud_mesh.position = Vector3(0.0, 5.8, -14.2)
		add_child(_cloud_mesh)

	_lightning_light.name = "StormLightningFlashLight"
	_lightning_light.rotation_degrees = Vector3(-42.0, -26.0, 0.0)
	_lightning_light.light_color = Color(0.76, 0.90, 1.0)
	_lightning_light.light_energy = 0.0
	_lightning_light.shadow_enabled = false
	add_child(_lightning_light)

	# Dual-layer plasma lightning materials (blinding white-cyan core + soft additive electric-blue outer halo!)
	_bolt_core_mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	_bolt_core_mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	_bolt_core_mat.blend_mode = BaseMaterial3D.BLEND_MODE_ADD
	_bolt_core_mat.cull_mode = BaseMaterial3D.CULL_DISABLED
	_bolt_core_mat.albedo_color = Color(0.96, 0.99, 1.0, 1.0)
	_bolt_core_mat.emission_enabled = true
	_bolt_core_mat.emission = Color(0.88, 0.96, 1.0)
	_bolt_core_mat.emission_energy_multiplier = 5.5

	_bolt_halo_mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	_bolt_halo_mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	_bolt_halo_mat.blend_mode = BaseMaterial3D.BLEND_MODE_ADD
	_bolt_halo_mat.cull_mode = BaseMaterial3D.CULL_DISABLED
	_bolt_halo_mat.albedo_color = Color(0.46, 0.74, 1.0, 0.65)
	_bolt_halo_mat.emission_enabled = true
	_bolt_halo_mat.emission = Color(0.42, 0.72, 1.0)
	_bolt_halo_mat.emission_energy_multiplier = 2.8

	_bolt_core_mesh.name = "PlasmaLightningBoltCore"
	_bolt_core_mesh.material_override = _bolt_core_mat
	_bolt_core_mesh.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	_bolt_core_mesh.visible = false
	add_child(_bolt_core_mesh)

	_bolt_halo_mesh.name = "PlasmaLightningBoltHalo"
	_bolt_halo_mesh.material_override = _bolt_halo_mat
	_bolt_halo_mesh.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	_bolt_halo_mesh.visible = false
	add_child(_bolt_halo_mesh)


func _build_weather_lens() -> void:
	_lens_layer.name = "WeatherAtmosphereLensLayer"
	_lens_layer.layer = 5
	add_child(_lens_layer)
	_lens_rect.set_anchors_preset(Control.PRESET_FULL_RECT)
	_lens_rect.mouse_filter = Control.MOUSE_FILTER_IGNORE
	var lsh := ResourceLoader.load(WEATHER_LENS_SHADER) as Shader
	if lsh != null:
		_lens_mat = ShaderMaterial.new()
		_lens_mat.shader = lsh
		_lens_rect.material = _lens_mat
	else:
		_lens_rect.color = Color(0, 0, 0, 0)
	_lens_layer.add_child(_lens_rect)


func _build_dual_plasma_bolt(start_x: float, z_pos: float) -> Array[ArrayMesh]:
	var st_core := SurfaceTool.new()
	var st_halo := SurfaceTool.new()
	st_core.begin(Mesh.PRIMITIVE_TRIANGLES)
	st_halo.begin(Mesh.PRIMITIVE_TRIANGLES)

	# Framed right across upper sky & river valley (y = 8.4 down to 0.9) so full branched strike is dramatically visible!
	var pts: Array[Vector3] = []
	var cur := Vector3(start_x, 8.4, z_pos)
	pts.append(cur)
	for _i in range(10):
		cur = Vector3(cur.x + randf_range(-0.72, 0.72), cur.y - randf_range(0.62, 0.85), z_pos)
		pts.append(cur)

	_append_ribbon_segment(st_core, pts, 0.12, 0.035)
	_append_ribbon_segment(st_halo, pts, 0.56, 0.18)

	# 3 realistic forked sub-branches!
	var branch_specs := [[2, -1.0], [4, 1.0], [6, -1.0]]
	for bs in branch_specs:
		var bi: int = bs[0]
		var side: float = bs[1]
		var bpts: Array[Vector3] = [pts[bi]]
		var bcur := pts[bi]
		for _k in range(4):
			bcur = Vector3(bcur.x + side * randf_range(0.38, 0.82), bcur.y - randf_range(0.42, 0.68), z_pos)
			bpts.append(bcur)
		_append_ribbon_segment(st_core, bpts, 0.075, 0.018)
		_append_ribbon_segment(st_halo, bpts, 0.34, 0.10)

	return [st_core.commit(), st_halo.commit()]


static func _append_ribbon_segment(st: SurfaceTool, pts: Array[Vector3], w_start: float, w_end: float) -> void:
	var n := pts.size()
	for i in range(n - 1):
		var a := pts[i]
		var b := pts[i + 1]
		var w0 := lerpf(w_start, w_end, float(i) / maxf(1.0, float(n - 1)))
		var w1 := lerpf(w_start, w_end, float(i + 1) / maxf(1.0, float(n - 1)))
		var seg := (b - a).normalized()
		var perp := Vector3(-seg.y, seg.x, 0.0).normalized()
		var v0 := a - perp * w0
		var v1 := a + perp * w0
		var v2 := b + perp * w1
		var v3 := b - perp * w1
		st.add_vertex(v0)
		st.add_vertex(v1)
		st.add_vertex(v2)
		st.add_vertex(v0)
		st.add_vertex(v2)
		st.add_vertex(v3)
