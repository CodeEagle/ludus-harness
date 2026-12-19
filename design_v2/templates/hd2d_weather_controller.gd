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

# 3-Depth Wind-Slanted Rain + Flat Ground Ripple Rings + Crown Mist + Eave Drips
var _rain_far: CPUParticles3D = null
var _rain_mid: CPUParticles3D = null
var _rain_near: CPUParticles3D = null
var _rain_ripples: CPUParticles3D = null
var _splash_crowns: CPUParticles3D = null
var _eave_drip_nodes: Array[CPUParticles3D] = []

# Calligraphic Wind Ribbons + Tumbling Swirling Foliage + Low Spindrift/Dust Eddies
var _wind_ribbons: CPUParticles3D = null
var _leaf_particles: CPUParticles3D = null
var _spindrift_mist: CPUParticles3D = null

# 3-Depth Parallax Crystalline + Bokeh Snowfall
var _snow_far: CPUParticles3D = null
var _snow_mid: CPUParticles3D = null
var _snow_near: CPUParticles3D = null

# Storm Sky Electric Ion Sparks + Clear Dawn Pollen & Blossom Petals
var _storm_sparks: CPUParticles3D = null
var _clear_motes: CPUParticles3D = null
var _clear_petals: CPUParticles3D = null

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

	# 3-Depth Wind-Slanted Parallax Rain (`slant_rad` physically tilts every rain streak with live wind!)
	var slant := -0.40 if is_storm else -0.17
	var rain_angle := Vector3(sin(slant), -cos(slant), 0.05).normalized()
	for r_spec in [
		[_rain_far, (140 if _is_mobile else 230) if is_storm else (95 if _is_mobile else 160), 11.2 if is_storm else 9.6],
		[_rain_mid, (145 if _is_mobile else 240) if is_storm else (90 if _is_mobile else 155), 15.2 if is_storm else 12.2],
		[_rain_near, (48 if _is_mobile else 82) if is_storm else (30 if _is_mobile else 52), 18.5 if is_storm else 15.2],
	]:
		var rp: CPUParticles3D = r_spec[0]
		if rp != null:
			rp.emitting = is_rain
			rp.amount = int(r_spec[1])
			rp.direction = rain_angle
			rp.initial_velocity_min = float(r_spec[2]) * 0.88
			rp.initial_velocity_max = float(r_spec[2]) * 1.15
			if rp.mesh != null and rp.mesh.material is ShaderMaterial:
				(rp.mesh.material as ShaderMaterial).set_shader_parameter("slant_rad", slant)

	if _rain_ripples != null:
		_rain_ripples.emitting = is_rain
		_rain_ripples.amount = (52 if _is_mobile else 92) if is_storm else (34 if _is_mobile else 62)
	if _splash_crowns != null:
		_splash_crowns.emitting = is_rain
		_splash_crowns.amount = (38 if _is_mobile else 68) if is_storm else (22 if _is_mobile else 42)
	for dp in _eave_drip_nodes:
		if is_instance_valid(dp):
			dp.emitting = is_rain

	# Calligraphic Wind Ribbons + Dense Tumbling Leaves + Ground Spindrift/Dust Eddies
	if _wind_ribbons != null:
		_wind_ribbons.emitting = is_wind
		_wind_ribbons.amount = (16 if _is_mobile else 26) if weather_id == "wind" else (11 if _is_mobile else 18)
	if _leaf_particles != null:
		_leaf_particles.emitting = (weather_id == "rain" or weather_id == "wind" or weather_id == "storm")
		_leaf_particles.amount = (64 if _is_mobile else 115) if weather_id == "wind" else ((34 if _is_mobile else 58) if is_storm else (24 if _is_mobile else 42))
		_leaf_particles.direction = Vector3(-0.96, -0.22 if is_wind else -0.52, 0.12).normalized()
		_leaf_particles.initial_velocity_min = 3.2 if weather_id == "wind" else (2.4 if is_storm else 0.90)
		_leaf_particles.initial_velocity_max = 6.2 if weather_id == "wind" else (4.6 if is_storm else 1.85)
	if _spindrift_mist != null:
		_spindrift_mist.emitting = (weather_id == "wind" or weather_id == "storm" or weather_id == "snow")
		if _spindrift_mist.mesh != null and _spindrift_mist.mesh.material is ShaderMaterial:
			var mc := Color(0.84, 0.92, 1.0, 0.28) if is_snow else (Color(0.68, 0.80, 0.96, 0.24) if is_storm else Color(0.86, 0.80, 0.72, 0.20))
			(_spindrift_mist.mesh.material as ShaderMaterial).set_shader_parameter("tint_color", mc)

	# 3-Depth Parallax Crystalline + Bokeh Snowfall
	if _snow_far != null:
		_snow_far.emitting = is_snow
	if _snow_mid != null:
		_snow_mid.emitting = is_snow
	if _snow_near != null:
		_snow_near.emitting = is_snow

	# Clear Dawn Pollen + Blossom Petals
	if _clear_motes != null:
		_clear_motes.emitting = is_clear or weather_id == "rain"
	if _clear_petals != null:
		_clear_petals.emitting = is_clear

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
	if _storm_sparks != null:
		_storm_sparks.position = Vector3(bolt_x, 5.2, bolt_z + 0.8)
		_storm_sparks.restart()
		_storm_sparks.emitting = true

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

	# 1. 3-Depth Wind-Slanted Parallax Rain (Far cool mist + Mid crisp world streaks + Near bright close-lens streaks)
	_rain_far = HD2DParticleVFXKit.make_weather_precipitation(
		PARTICLE_SHADER, Vector3(12.5, 3.8, 3.6), Color(0.68, 0.84, 1.0, 0.48),
		95 if _is_mobile else 160, 9.6, Vector2(0.038, 0.64), -0.17
	)
	_rain_far.name = "WeatherRainFar"
	_rain_far.position = Vector3(1.2, 6.8, -5.2)
	add_child(_rain_far)

	_rain_mid = HD2DParticleVFXKit.make_weather_precipitation(
		PARTICLE_SHADER, Vector3(10.8, 3.6, 4.8), Color(0.86, 0.94, 1.0, 0.70),
		90 if _is_mobile else 155, 12.2, Vector2(0.056, 0.82), -0.17
	)
	_rain_mid.name = "WeatherRainMid"
	_rain_mid.position = Vector3(1.0, 6.8, 0.0)
	add_child(_rain_mid)

	_rain_near = HD2DParticleVFXKit.make_weather_precipitation(
		PARTICLE_SHADER, Vector3(9.5, 3.2, 2.6), Color(0.95, 0.98, 1.0, 0.80),
		30 if _is_mobile else 52, 15.2, Vector2(0.074, 1.12), -0.17
	)
	_rain_near.name = "WeatherRainNear"
	_rain_near.position = Vector3(0.8, 6.4, 4.8)
	add_child(_rain_near)

	# 2a. Flat Expanding Ground Rain-Ripple Rings (zero floating white dots!)
	_rain_ripples = HD2DParticleVFXKit.make_ground_rain_ripples(
		PARTICLE_SHADER, Vector3(9.8, 0.02, 4.2), Color(0.84, 0.94, 1.0, 0.72),
		34 if _is_mobile else 62
	)
	_rain_ripples.position = Vector3(0.0, 0.055, 0.2)
	add_child(_rain_ripples)

	# 2b. Micro Upward Rain Splash Crowns (tiny translucent bounce droplets)
	_splash_crowns = CPUParticles3D.new()
	_splash_crowns.name = "WeatherRainSplashCrowns"
	var sq := QuadMesh.new()
	sq.size = Vector2(0.055, 0.095)
	if psh != null:
		var sm := ShaderMaterial.new()
		sm.shader = psh
		sm.set_shader_parameter("shape_mode", 4)
		sm.set_shader_parameter("tint_color", Color(0.88, 0.96, 1.0, 0.62))
		sm.set_shader_parameter("core_color", Color(1.0, 1.0, 1.0, 0.95))
		sm.set_shader_parameter("emission_boost", 1.35)
		sm.set_shader_parameter("billboard_mode_flag", 1.0)
		sq.material = sm
	_splash_crowns.mesh = sq
	_splash_crowns.amount = 22 if _is_mobile else 42
	_splash_crowns.lifetime = 0.22
	_splash_crowns.emission_shape = CPUParticles3D.EMISSION_SHAPE_BOX
	_splash_crowns.emission_box_extents = Vector3(9.6, 0.02, 4.2)
	_splash_crowns.position = Vector3(0.0, 0.06, 0.2)
	_splash_crowns.direction = Vector3(0.0, 1.0, 0.0)
	_splash_crowns.spread = 48.0
	_splash_crowns.initial_velocity_min = 0.75
	_splash_crowns.initial_velocity_max = 1.45
	_splash_crowns.gravity = Vector3(0.0, -9.8, 0.0)
	var cramp := Gradient.new()
	cramp.offsets = PackedFloat32Array([0.0, 0.25, 1.0])
	cramp.colors = PackedColorArray([Color(1, 1, 1, 0.85), Color(1, 1, 1, 0.55), Color(1, 1, 1, 0.0)])
	_splash_crowns.color_ramp = cramp
	add_child(_splash_crowns)

	# 3. Calligraphic Flowing S-Curved Wind-Gust Ribbons (`hd2d_wind_ribbon.gdshader`)
	_wind_ribbons = CPUParticles3D.new()
	_wind_ribbons.name = "WeatherWindGustRibbons"
	var wq := QuadMesh.new()
	wq.size = Vector2(5.4, 0.62)
	var wsh := ResourceLoader.load(WIND_RIBBON_SHADER) as Shader
	if wsh != null:
		var wm := ShaderMaterial.new()
		wm.shader = wsh
		wm.set_shader_parameter("ribbon_color", Color(0.84, 0.94, 1.0, 0.54))
		wm.set_shader_parameter("core_color", Color(1.0, 0.98, 0.92, 0.88))
		wm.set_shader_parameter("wave_speed", 9.8)
		wm.set_shader_parameter("wave_amp", 0.34)
		wq.material = wm
	_wind_ribbons.mesh = wq
	_wind_ribbons.amount = 16 if _is_mobile else 26
	_wind_ribbons.lifetime = 1.35
	_wind_ribbons.preprocess = 0.9
	_wind_ribbons.emission_shape = CPUParticles3D.EMISSION_SHAPE_BOX
	_wind_ribbons.emission_box_extents = Vector3(3.2, 2.4, 4.8)
	_wind_ribbons.position = Vector3(11.2, 2.2, 0.0)
	_wind_ribbons.direction = Vector3(-1.0, -0.05, 0.05).normalized()
	_wind_ribbons.spread = 9.0
	_wind_ribbons.initial_velocity_min = 11.5
	_wind_ribbons.initial_velocity_max = 16.8
	_wind_ribbons.gravity = Vector3.ZERO
	_wind_ribbons.scale_amount_min = 0.65
	_wind_ribbons.scale_amount_max = 1.35
	var wramp := Gradient.new()
	wramp.offsets = PackedFloat32Array([0.0, 0.22, 0.78, 1.0])
	wramp.colors = PackedColorArray([Color(1, 1, 1, 0), Color(1, 1, 1, 0.85), Color(1, 1, 1, 0.75), Color(1, 1, 1, 0)])
	_wind_ribbons.color_ramp = wramp
	_wind_ribbons.emitting = false
	add_child(_wind_ribbons)

	# 4a. Dense Tumbling & Spiraling Foliage Flock (emitted across visible right-to-center canopy volume!)
	_leaf_particles = HD2DParticleVFXKit.make_drifting_foliage_motes(
		PARTICLE_SHADER, Vector3(9.5, 2.8, 5.2),
		_foliage_color_a, _foliage_color_b,
		24 if _is_mobile else 42, Vector2(0.24, 0.28)
	)
	_leaf_particles.name = "WeatherSwirlingFoliage"
	_leaf_particles.position = Vector3(3.6, 2.9, 0.0)
	add_child(_leaf_particles)

	# 4b. Low Ground-Skimming Wind Dust / Snow Spindrift Mist (`shape_mode=3`)
	_spindrift_mist = HD2DParticleVFXKit.make_ground_spindrift_mist(
		PARTICLE_SHADER, Vector3(8.5, 0.55, 3.8), Color(0.84, 0.92, 1.0, 0.24),
		16 if _is_mobile else 28, 1.45
	)
	_spindrift_mist.position = Vector3(4.5, 0.55, 0.2)
	_spindrift_mist.emitting = false
	add_child(_spindrift_mist)

	# 5. 3-Depth Parallax Crystalline + Bokeh Snowfall (tightened right onto diorama frustum for lush density!)
	_snow_far = HD2DParticleVFXKit.make_crystalline_snow(
		PARTICLE_SHADER, Vector3(11.5, 3.2, 3.8), 0.13,
		110 if _is_mobile else 185, 1.25, true, 0.68
	)
	_snow_far.name = "WeatherSnowFar"
	_snow_far.position = Vector3(1.4, 5.8, -4.6)
	_snow_far.emitting = false
	add_child(_snow_far)

	_snow_mid = HD2DParticleVFXKit.make_crystalline_snow(
		PARTICLE_SHADER, Vector3(9.8, 2.8, 4.4), 0.24,
		95 if _is_mobile else 160, 1.75, true, 0.94
	)
	_snow_mid.name = "WeatherSnowMid"
	_snow_mid.position = Vector3(1.2, 5.4, 0.0)
	_snow_mid.emitting = false
	add_child(_snow_mid)

	_snow_near = HD2DParticleVFXKit.make_crystalline_snow(
		PARTICLE_SHADER, Vector3(8.6, 2.2, 2.4), 0.36,
		34 if _is_mobile else 58, 2.25, false, 0.86
	)
	_snow_near.name = "WeatherSnowNear"
	_snow_near.position = Vector3(1.0, 4.8, 4.2)
	_snow_near.emitting = false
	add_child(_snow_near)

	# 6a. Storm Sky Electric Ion Starbursts (bursts on every lightning strike!)
	_storm_sparks = CPUParticles3D.new()
	_storm_sparks.name = "WeatherStormIonSparks"
	var stq := QuadMesh.new()
	stq.size = Vector2(0.42, 0.42)
	if psh != null:
		var stm := ShaderMaterial.new()
		stm.shader = psh
		stm.set_shader_parameter("shape_mode", 1)
		stm.set_shader_parameter("tint_color", Color(0.68, 0.92, 1.0, 0.92))
		stm.set_shader_parameter("core_color", Color(1.0, 1.0, 1.0, 1.0))
		stm.set_shader_parameter("emission_boost", 2.4)
		stm.set_shader_parameter("billboard_mode_flag", 1.0)
		stq.material = stm
	_storm_sparks.mesh = stq
	_storm_sparks.one_shot = true
	_storm_sparks.explosiveness = 0.88
	_storm_sparks.amount = 14
	_storm_sparks.lifetime = 0.42
	_storm_sparks.emission_shape = CPUParticles3D.EMISSION_SHAPE_BOX
	_storm_sparks.emission_box_extents = Vector3(2.2, 2.4, 0.5)
	_storm_sparks.direction = Vector3(0.0, -0.4, 0.0)
	_storm_sparks.spread = 180.0
	_storm_sparks.initial_velocity_min = 1.5
	_storm_sparks.initial_velocity_max = 4.2
	_storm_sparks.gravity = Vector3(0.0, -2.0, 0.0)
	_storm_sparks.emitting = false
	add_child(_storm_sparks)

	# 6b. Clear Dawn Warm Golden Pollen Bokeh + Gentle Drifting Blossom Petals
	_clear_motes = HD2DParticleVFXKit.make_ambient_bokeh_motes(
		PARTICLE_SHADER, Vector3(9.5, 2.4, 4.8),
		Color(1.0, 0.90, 0.52, 0.86), Color(1.0, 0.62, 0.22, 0.0),
		28 if _is_mobile else 44
	)
	_clear_motes.name = "WeatherLanternBokehMotes"
	_clear_motes.position = Vector3(0.0, 1.9, -0.3)
	add_child(_clear_motes)

	_clear_petals = HD2DParticleVFXKit.make_drifting_foliage_motes(
		PARTICLE_SHADER, Vector3(9.2, 2.6, 4.6),
		Color(1.0, 0.86, 0.78, 0.86), Color(1.0, 0.94, 0.86, 0.0),
		18 if _is_mobile else 30, Vector2(0.16, 0.19)
	)
	_clear_petals.name = "WeatherClearDawnPetals"
	_clear_petals.position = Vector3(1.5, 3.0, 0.0)
	_clear_petals.initial_velocity_min = 0.45
	_clear_petals.initial_velocity_max = 0.95
	_clear_petals.emitting = false
	add_child(_clear_petals)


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
