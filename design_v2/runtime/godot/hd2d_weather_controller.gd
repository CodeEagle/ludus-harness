class_name HD2DWeatherController
extends Node3D
## LUDUS-HARNESS v8.15 — Dynamic HD-2D Day/Night Cycle, Real-Time Planar Reflections & Weather Interaction System
## (`HD2D-WEATHER-SYS-01` / `HD2D-WEATHER-PARTICLES-01` / `HD2D-WEATHER-INTERACTION-01` / `HD2D-DAYNIGHT-CYCLE-01`)
## Supports orthogonal 4 Times of Day (`dawn`, `day`, `dusk`, `night`) × 5 Weather Presets (`rain`, `wind`, `storm`, `snow`, `clear`):
##   1. Continuous & Interactive Day/Night Cycle (`set_time_of_day` / `cycle_time_of_day` / `[T]`):
##      rotates solar/lunar shadow arc, grades sky/fog/horizon/river caustics, and automatically switches 2700K lanterns,
##      glowing building windows, ground light pools, and moon/shore bokeh OFF by day and ON at dusk/night.
##   2. WebGL2-Safe Real-Time Planar Mirror Reflection Rig (`PlanarReflectionViewport` + mirrored `Camera3D` on Layer 1):
##      projects pixel-aligned upside-down reflections of architecture, sky, lanterns & characters into Layer-2 puddles & clear river.
##   3. Mirror-Reflective Ground Rain Puddles, Architectural Roof Shelters, and Pooled Snow Footprint Decals.

signal weather_changed(weather_id: String, display_label: String)
signal time_of_day_changed(tod_id: String, display_label: String)

const PARTICLE_SHADER := "res://shaders/hd2d_vfx_particle.gdshader"
const WIND_RIBBON_SHADER := "res://shaders/hd2d_wind_ribbon.gdshader"
const WEATHER_LENS_SHADER := "res://shaders/hd2d_weather_lens.gdshader"
const STORM_CLOUD_SHADER := "res://shaders/hd2d_storm_cloud.gdshader"
const SURFACE_OVERLAY_SHADER := "res://shaders/hd2d_weather_surface.gdshader"
const RAIN_PUDDLE_SHADER := "res://shaders/hd2d_rain_puddle.gdshader"
const LIGHTNING_BOLT_SHADER := "res://shaders/hd2d_lightning_bolt.gdshader"

const WEATHER_ORDER: Array[String] = ["rain", "wind", "storm", "snow", "clear"]
const WEATHER_LABELS := {
	"rain": "细雨微风",
	"wind": "长风卷叶",
	"storm": "疾风雷暴",
	"snow": "微雪初霁",
	"clear": "天朗气清",
}

const TIME_ORDER: Array[String] = ["dawn", "day", "dusk", "night"]
const TIME_LABELS := {
	"dawn": "晨曦微露",
	"day": "晴昼天光",
	"dusk": "落日熔金",
	"night": "星月夜色",
}

var current_weather: String = "rain"
var current_time_of_day: String = "night"
var auto_day_night_cycle: bool = true
var day_night_phase_duration: float = 48.0
var wind_strength: float = 0.48
var lightning_flash_strength: float = 0.0
var weather_wet: float = 0.0
var weather_snow: float = 0.0
var puddle_level: float = 0.0
var daylight_factor: float = 0.0
var night_lamp_factor: float = 1.0
var surface_overlay_mat: ShaderMaterial = null

var _target_wet: float = 0.0
var _target_snow: float = 0.0
var _target_puddle: float = 0.0
var _target_daylight: float = 0.0
var _target_night_lamps: float = 1.0
var _target_cloud_opacity: float = 0.0
var _cur_cloud_opacity: float = 0.0
var _target_frost_lens: float = 0.0
var _cur_frost_lens: float = 0.0
var _target_rain_lens: float = 0.0
var _cur_rain_lens: float = 0.0
var _target_sun_lens: float = 0.0
var _cur_sun_lens: float = 0.0
var _tod_timer: float = 0.0

var _world_env: WorldEnvironment = null
var _key_light: DirectionalLight3D = null
var _water_mat: ShaderMaterial = null
var _riverbed_mat: ShaderMaterial = null
var _horizon_mat: Material = null
var _beam_nodes: Array[MeshInstance3D] = []
var _camera_rig: Node3D = null
var _lantern_lights: Array[Dictionary] = []
var _night_emissive_mats: Array[Dictionary] = []
var _night_only_nodes: Array[Node3D] = []
var _ground_base_mats: Array[StandardMaterial3D] = []
var _surface_overlay_attached: bool = false
var _puddles: Array[Dictionary] = []
var _shelter_boxes: Array[AABB] = []
var _snow_footprints: Array[Dictionary] = []
var _footprint_side: float = 1.0
var _puddle_seed_counter: int = 0

# Real-Time Planar Reflection SubViewport Rig (Layer 1 world reflected onto Layer 2 puddles & river)
var _refl_vp: SubViewport = null
var _refl_cam: Camera3D = null
var _refl_plane_y: float = 0.035
var _refl_frame_parity: int = 0
var _shader_sync_parity: int = 0

# 3-Depth Wind-Slanted Slender Rain + Subtle Road Micro-Splashes + Eave Drips
var _rain_far: CPUParticles3D = null
var _rain_mid: CPUParticles3D = null
var _rain_near: CPUParticles3D = null
var _splash_crowns: CPUParticles3D = null
var _eave_drip_nodes: Array[CPUParticles3D] = []

# Gossamer Wind Wisps + Dual-Tone Tumbling Foliage Flocks + Low Spindrift/Dust Eddies
var _wind_ribbons: CPUParticles3D = null
var _leaf_particles: CPUParticles3D = null
var _leaf_gold_particles: CPUParticles3D = null
var _spindrift_mist: CPUParticles3D = null

# 3-Depth Natural Miniature HD-2D Snowfall
var _snow_far: CPUParticles3D = null
var _snow_mid: CPUParticles3D = null
var _snow_near: CPUParticles3D = null

# Storm Sky Electric Ion Sparks + Clear Dawn Pollen & Blossom Petals
var _storm_sparks: CPUParticles3D = null
var _clear_motes: CPUParticles3D = null
var _clear_petals: CPUParticles3D = null

# Storm Cloud Bank + Procedural SDF Fractal Plasma Lightning + Weather Lens Overlay
var _cloud_mesh := MeshInstance3D.new()
var _cloud_mat: ShaderMaterial = null
var _lightning_light := DirectionalLight3D.new()
var _bolt_quad_mesh := MeshInstance3D.new()
var _bolt_shader_mat: ShaderMaterial = null
var _lens_layer := CanvasLayer.new()
var _lens_rect := ColorRect.new()
var _lens_mat: ShaderMaterial = null

var _storm_timer: float = 2.0
var _bolt_fade_timer: float = 0.0
var _bolt_prog_timer: float = 0.0
var _clock: float = 0.0
var _is_mobile: bool = false
var _foliage_color_a := Color(0.90, 0.34, 0.18, 0.92)
var _foliage_color_b := Color(0.98, 0.68, 0.24, 0.0)


func _init() -> void:
	var surf_sh := ResourceLoader.load(SURFACE_OVERLAY_SHADER) as Shader
	if surf_sh != null:
		surface_overlay_mat = ShaderMaterial.new()
		surface_overlay_mat.shader = surf_sh
		surface_overlay_mat.set_shader_parameter("weather_wet", 0.0)
		surface_overlay_mat.set_shader_parameter("weather_snow", 0.0)
		surface_overlay_mat.set_shader_parameter("lightning_flash", 0.0)


func _ready() -> void:
	if not is_in_group("hd2d_weather_controllers"):
		add_to_group("hd2d_weather_controllers")


func attach_surface_overlay(mat: Material) -> void:
	if surface_overlay_mat == null or mat == null:
		return
	if mat is StandardMaterial3D:
		var sm := mat as StandardMaterial3D
		if not _ground_base_mats.has(sm):
			_ground_base_mats.append(sm)
		sm.next_pass = surface_overlay_mat if _surface_overlay_attached else null


func register_lantern_lights(lights: Array[OmniLight3D]) -> void:
	_lantern_lights.clear()
	for lt in lights:
		if is_instance_valid(lt):
			_lantern_lights.append({"light": lt, "base_energy": lt.light_energy, "phase": randf() * TAU})


func register_night_emissive_materials(mats: Array[StandardMaterial3D]) -> void:
	## Registers glowing window/lantern StandardMaterial3Ds so they switch OFF cleanly during Day and ignite at Dusk/Night!
	_night_emissive_mats.clear()
	for m in mats:
		if m != null:
			_night_emissive_mats.append({
				"mat": m,
				"base_energy": m.emission_energy_multiplier,
				"base_emission": m.emission,
				"base_albedo": m.albedo_color,
			})
	_sync_night_elements()


func register_night_only_nodes(nodes: Array[Node3D]) -> void:
	## Registers night-only diegetic decals/halos (ground amber light pools, moon halo, distant night bokeh lanterns).
	_night_only_nodes.clear()
	for nd in nodes:
		if is_instance_valid(nd):
			_night_only_nodes.append(nd)
	_sync_night_elements()


func register_water_material(water_mat: ShaderMaterial, riverbed_mat: ShaderMaterial = null) -> void:
	## Allows scenes that construct canal water after `weather.setup()` to bind water & riverbed shaders cleanly.
	_water_mat = water_mat
	if riverbed_mat != null:
		_riverbed_mat = riverbed_mat
	_sync_all_shaders()


func register_horizon_and_beams(horizon_mat: Material, beams: Array[MeshInstance3D], riverbed_mat: ShaderMaterial = null) -> void:
	_horizon_mat = horizon_mat
	_beam_nodes = beams
	_riverbed_mat = riverbed_mat
	_apply_atmosphere_grade(true)
	_sync_all_shaders()


func add_puddle_zone(world_pos: Vector3, size_xz: Vector2, nearest_lantern_pos: Vector3 = Vector3.ZERO) -> MeshInstance3D:
	## Places a Layer-2 mirror-reflective cobblestone rain puddle with real-time upside-down planar reflection,
	## concentric raindrop ripples, interactive footstep waves, gradual evaporation, and winter ice freeze.
	_puddle_seed_counter += 1
	var pm := PlaneMesh.new()
	pm.size = size_xz
	var mi := MeshInstance3D.new()
	mi.name = "WeatherRainPuddle_%d" % _puddle_seed_counter
	mi.mesh = pm
	mi.position = world_pos
	mi.layers = 2
	mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	var psh := ResourceLoader.load(RAIN_PUDDLE_SHADER) as Shader
	var pmat: ShaderMaterial = null
	if psh != null:
		pmat = ShaderMaterial.new()
		pmat.shader = psh
		pmat.set_shader_parameter("puddle_amount", puddle_level)
		pmat.set_shader_parameter("rain_intensity", 1.0 if current_weather == "storm" else (0.85 if current_weather == "rain" else 0.0))
		pmat.set_shader_parameter("freeze_amount", weather_snow)
		pmat.set_shader_parameter("lightning_flash", lightning_flash_strength)
		pmat.set_shader_parameter("daylight_factor", daylight_factor)
		var lpos := nearest_lantern_pos if nearest_lantern_pos != Vector3.ZERO else (world_pos + Vector3(0.0, 2.2, -1.6))
		pmat.set_shader_parameter("lantern_world_pos", lpos)
		pmat.set_shader_parameter("actor_ripple", Vector4(0.0, 0.0, -99.0, 0.0))
		pmat.set_shader_parameter("controller_time", _clock)
		pmat.set_shader_parameter("puddle_seed", float(_puddle_seed_counter) * 1.37)
		if _refl_vp != null:
			pmat.set_shader_parameter("planar_refl_tex", _refl_vp.get_texture())
			pmat.set_shader_parameter("has_planar_refl", true)
		mi.material_override = pmat
	add_child(mi)
	_puddles.append({
		"mesh": mi,
		"mat": pmat,
		"pos": world_pos,
		"half_x": size_xz.x * 0.44,
		"half_z": size_xz.y * 0.44,
	})
	return mi


func add_roof_shelter_box(box: AABB) -> void:
	_shelter_boxes.append(box)


func is_position_sheltered(world_pos: Vector3) -> bool:
	var probe := Vector3(world_pos.x, world_pos.y + 0.65, world_pos.z)
	for box in _shelter_boxes:
		if box.has_point(probe):
			return true
	return false


func is_position_in_puddle(world_pos: Vector3) -> float:
	if puddle_level < 0.16 or weather_snow > 0.52:
		return 0.0
	var best := 0.0
	for pd in _puddles:
		var ppos: Vector3 = pd["pos"]
		var hx: float = float(pd["half_x"])
		var hz: float = float(pd["half_z"])
		var dx := (world_pos.x - ppos.x) / maxf(0.25, hx)
		var dz := (world_pos.z - ppos.z) / maxf(0.25, hz)
		var d2 := dx * dx + dz * dz
		if d2 <= 1.0:
			best = maxf(best, clampf((1.0 - sqrt(d2) * 0.65) * puddle_level, 0.0, 1.0))
	return best


func notify_actor_footstep(world_pos: Vector3, move_dir_xz: Vector2 = Vector2.RIGHT) -> String:
	if weather_snow > 0.38 and not is_position_sheltered(world_pos):
		spawn_snow_footprint(world_pos, move_dir_xz)
		return "snow"

	if puddle_level > 0.16 and weather_snow < 0.52:
		var hit_puddle := false
		for pd in _puddles:
			var ppos: Vector3 = pd["pos"]
			var hx: float = float(pd["half_x"]) * 1.15
			var hz: float = float(pd["half_z"]) * 1.15
			if absf(world_pos.x - ppos.x) <= hx and absf(world_pos.z - ppos.z) <= hz:
				var pmat: ShaderMaterial = pd["mat"]
				if pmat != null:
					pmat.set_shader_parameter("actor_ripple", Vector4(world_pos.x, world_pos.z, _clock, 1.0))
					pmat.set_shader_parameter("controller_time", _clock)
				hit_puddle = true
		if hit_puddle:
			return "water"

	if weather_wet > 0.45 and not is_position_sheltered(world_pos):
		return "wet_stone"
	return ""


func spawn_snow_footprint(world_pos: Vector3, move_dir_xz: Vector2 = Vector2.RIGHT) -> void:
	var psh := ResourceLoader.load(PARTICLE_SHADER) as Shader
	if psh == null:
		return
	while _snow_footprints.size() >= 36:
		var oldest: Dictionary = _snow_footprints[0]
		_snow_footprints.remove_at(0)
		var ond: Node = oldest.get("node", null)
		if is_instance_valid(ond):
			ond.queue_free()

	var fwd := move_dir_xz.normalized() if move_dir_xz.length_squared() > 0.001 else Vector2(1.0, 0.0)
	var right := Vector2(-fwd.y, fwd.x)
	_footprint_side = -_footprint_side
	var foot_offset := right * (0.10 * _footprint_side)

	var pm := PlaneMesh.new()
	pm.size = Vector2(0.24, 0.34)
	var fmat := ShaderMaterial.new()
	fmat.shader = psh
	fmat.set_shader_parameter("shape_mode", 0)
	fmat.set_shader_parameter("tint_color", Color(0.14, 0.22, 0.38, 0.84))
	fmat.set_shader_parameter("core_color", Color(0.08, 0.14, 0.26, 0.94))
	fmat.set_shader_parameter("emission_boost", 0.45)
	fmat.set_shader_parameter("billboard_mode_flag", 0.0)
	fmat.render_priority = 1
	var mi := MeshInstance3D.new()
	mi.name = "SnowFootprintDecal"
	mi.mesh = pm
	mi.material_override = fmat
	mi.layers = 2
	mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	mi.position = Vector3(world_pos.x + foot_offset.x, maxf(world_pos.y + 0.068, 0.048), world_pos.z + foot_offset.y)
	mi.rotation.y = atan2(-fwd.x, -fwd.y)
	add_child(mi)
	_snow_footprints.append({
		"node": mi,
		"mat": fmat,
		"age": 0.0,
		"life": 5.2,
	})


func add_eave_drip_line(pos: Vector3, width_x: float = 2.2) -> void:
	var dp := CPUParticles3D.new()
	dp.name = "WeatherEaveDrips"
	dp.layers = 2
	var dq := QuadMesh.new()
	dq.size = Vector2(0.022, 0.18)
	var psh := ResourceLoader.load(PARTICLE_SHADER) as Shader
	if psh != null:
		var dm := ShaderMaterial.new()
		dm.shader = psh
		dm.set_shader_parameter("shape_mode", 4)
		dm.set_shader_parameter("tint_color", Color(1.0, 0.90, 0.68, 0.62))
		dm.set_shader_parameter("core_color", Color(1.0, 0.98, 0.90, 0.92))
		dm.set_shader_parameter("emission_boost", 1.55)
		dm.set_shader_parameter("billboard_mode_flag", 2.0)
		dq.material = dm
	dp.mesh = dq
	dp.amount = 10 if _is_mobile else 18
	dp.lifetime = 0.54
	dp.emission_shape = CPUParticles3D.EMISSION_SHAPE_BOX
	dp.emission_box_extents = Vector3(width_x * 0.5, 0.02, 0.05)
	dp.position = pos
	dp.direction = Vector3(0.0, -1.0, 0.0)
	dp.spread = 3.0
	dp.initial_velocity_min = 2.8
	dp.initial_velocity_max = 4.2
	dp.gravity = Vector3(0.0, -10.5, 0.0)
	dp.emitting = (current_weather == "rain" or current_weather == "storm")
	add_child(dp)
	_eave_drip_nodes.append(dp)


func setup(
	world_env: WorldEnvironment,
	key_light: DirectionalLight3D,
	water_mat: ShaderMaterial = null,
	camera_rig: Node3D = null,
	default_weather: String = "rain",
	foliage_a: Color = Color(0.90, 0.34, 0.18, 0.92),
	foliage_b: Color = Color(0.98, 0.68, 0.24, 0.0),
	default_tod: String = "night"
) -> void:
	if not is_in_group("hd2d_weather_controllers"):
		add_to_group("hd2d_weather_controllers")
	_world_env = world_env
	_key_light = key_light
	_water_mat = water_mat
	_camera_rig = camera_rig
	_foliage_color_a = foliage_a
	_foliage_color_b = foliage_b
	var gs := get_node_or_null("/root/GameState") if is_inside_tree() else null
	if gs != null and "is_mobile_web" in gs:
		_is_mobile = bool(gs.get("is_mobile_web"))
	else:
		_is_mobile = OS.has_feature("web_android") or OS.has_feature("web_ios") or OS.has_feature("mobile") or OS.has_feature("android") or OS.has_feature("ios")

	_build_planar_reflection_rig()
	_build_particle_layers()
	_build_storm_clouds_and_lightning()
	_build_weather_lens()

	set_time_of_day(default_tod, true)
	set_weather(default_weather, false)

	weather_wet = _target_wet
	weather_snow = _target_snow
	puddle_level = _target_puddle
	daylight_factor = _target_daylight
	night_lamp_factor = _target_night_lamps
	_cur_cloud_opacity = _target_cloud_opacity
	_cur_frost_lens = _target_frost_lens
	_cur_rain_lens = _target_rain_lens
	_cur_sun_lens = _target_sun_lens
	_apply_atmosphere_grade(true)
	_sync_night_elements()
	_sync_all_shaders()


func _build_planar_reflection_rig() -> void:
	if _refl_vp != null:
		return
	_refl_vp = SubViewport.new()
	_refl_vp.name = "PlanarReflectionViewport"
	_refl_vp.own_world_3d = false
	_refl_vp.transparent_bg = false
	_refl_vp.msaa_3d = Viewport.MSAA_DISABLED
	_refl_vp.positional_shadow_atlas_size = 0
	_refl_vp.render_target_update_mode = SubViewport.UPDATE_DISABLED if _is_mobile else SubViewport.UPDATE_ONCE
	_refl_vp.size = Vector2i(256, 144) if _is_mobile else Vector2i(448, 252)
	add_child(_refl_vp)

	_refl_cam = Camera3D.new()
	_refl_cam.name = "PlanarReflectionCamera3D"
	# Render ONLY Layer 1 (above-water architecture, sky, lanterns & lit characters) -> ZERO WebGL2 feedback loop!
	_refl_cam.cull_mask = 1
	_refl_cam.current = true
	_refl_vp.add_child(_refl_cam)


func _is_planar_reflection_active() -> bool:
	if _is_mobile:
		return false
	return puddle_level >= 0.04 or _water_mat != null


func _update_planar_reflection_camera() -> void:
	if _refl_vp == null or _refl_cam == null or not is_inside_tree():
		return
	if not _is_planar_reflection_active():
		if _refl_vp.render_target_update_mode != SubViewport.UPDATE_DISABLED:
			_refl_vp.render_target_update_mode = SubViewport.UPDATE_DISABLED
		return
	# Desktop thermal/GPU governor: refresh planar reflection at 30Hz (every 2nd frame) -> 50% draw-call savings!
	_refl_frame_parity = (_refl_frame_parity + 1) & 1
	if _refl_frame_parity == 1:
		return
	_refl_vp.render_target_update_mode = SubViewport.UPDATE_ONCE
	var main_vp := get_viewport()
	if main_vp == null:
		return
	if main_vp.world_3d != null and _refl_vp.world_3d != main_vp.world_3d:
		_refl_vp.world_3d = main_vp.world_3d

	var vp_sz := main_vp.get_visible_rect().size
	if vp_sz.x > 16.0 and vp_sz.y > 16.0:
		var target_h := 162 if _is_mobile else 270
		var target_w := maxi(144, int(round(float(target_h) * (vp_sz.x / vp_sz.y))))
		if _refl_vp.size.x != target_w or _refl_vp.size.y != target_h:
			_refl_vp.size = Vector2i(target_w, target_h)

	var main_cam: Camera3D = null
	if _camera_rig != null and is_instance_valid(_camera_rig):
		var c_prop = _camera_rig.get("camera")
		if c_prop is Camera3D:
			main_cam = c_prop as Camera3D
	if main_cam == null:
		main_cam = main_vp.get_camera_3d()
	if main_cam == null or main_cam == _refl_cam:
		return

	# Exact planar reflection across horizontal ground plane y = _refl_plane_y (0.035m):
	# Guarantees pixel-aligned upside-down reflections at vec2(SCREEN_UV.x, 1.0 - SCREEN_UV.y)!
	var c_pos := main_cam.global_position
	var c_fwd := -main_cam.global_transform.basis.z
	var t_pos := c_pos + c_fwd * 12.0
	var mirrored_c := Vector3(c_pos.x, 2.0 * _refl_plane_y - c_pos.y, c_pos.z)
	var mirrored_t := Vector3(t_pos.x, 2.0 * _refl_plane_y - t_pos.y, t_pos.z)
	_refl_cam.global_position = mirrored_c
	if mirrored_c.distance_to(mirrored_t) > 0.05:
		_refl_cam.look_at(mirrored_t, Vector3.UP)
	_refl_cam.fov = main_cam.fov
	_refl_cam.near = main_cam.near
	_refl_cam.far = main_cam.far


func get_weather_label(wid: String = "") -> String:
	var k := current_weather if wid.is_empty() else wid
	return String(WEATHER_LABELS.get(k, "细雨微风"))


func get_time_of_day_label(tid: String = "") -> String:
	var k := current_time_of_day if tid.is_empty() else tid
	return String(TIME_LABELS.get(k, "星月夜色"))


func cycle_weather() -> String:
	var idx := WEATHER_ORDER.find(current_weather)
	var next_w := WEATHER_ORDER[(idx + 1) % WEATHER_ORDER.size()]
	set_weather(next_w, true)
	return next_w


func cycle_time_of_day() -> String:
	var idx := TIME_ORDER.find(current_time_of_day)
	var next_t := TIME_ORDER[(idx + 1) % TIME_ORDER.size()]
	_tod_timer = 0.0
	set_time_of_day(next_t, false)
	return next_t


func set_time_of_day(tod_id: String, immediate: bool = false) -> void:
	if not TIME_LABELS.has(tod_id):
		tod_id = "night"
	current_time_of_day = tod_id
	match tod_id:
		"dawn":
			_target_daylight = 0.62
			_target_night_lamps = 0.28
		"day":
			_target_daylight = 1.0
			_target_night_lamps = 0.0
		"dusk":
			_target_daylight = 0.48
			_target_night_lamps = 0.82
		_: # night
			_target_daylight = 0.0
			_target_night_lamps = 1.0
	if immediate:
		daylight_factor = _target_daylight
		night_lamp_factor = _target_night_lamps
	_apply_atmosphere_grade(immediate)
	_sync_night_elements()
	_sync_all_shaders()
	time_of_day_changed.emit(current_time_of_day, get_time_of_day_label(current_time_of_day))


func get_wind_sway(t: float, freq: float = 2.0, phase: float = 0.0) -> float:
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
			_target_wet = 0.88
			_target_puddle = 0.92
			_target_snow = 0.0
			_target_cloud_opacity = 0.42
			_target_frost_lens = 0.0
			_target_rain_lens = 0.52
			_target_sun_lens = 0.0
		"wind":
			wind_strength = 1.12
			_target_wet = 0.26
			_target_puddle = 0.36
			_target_snow = 0.0
			_target_cloud_opacity = 0.28
			_target_frost_lens = 0.0
			_target_rain_lens = 0.14
			_target_sun_lens = 0.0
		"storm":
			wind_strength = 1.24
			_target_wet = 1.0
			_target_puddle = 1.0
			_target_snow = 0.0
			_target_cloud_opacity = 0.88
			_target_frost_lens = 0.0
			_target_rain_lens = 0.86
			_target_sun_lens = 0.0
		"snow":
			wind_strength = 0.42
			_target_wet = 0.0
			_target_puddle = 0.65
			_target_snow = 1.0
			_target_cloud_opacity = 0.48
			_target_frost_lens = 0.72
			_target_rain_lens = 0.0
			_target_sun_lens = 0.0
		"clear":
			wind_strength = 0.16
			_target_wet = 0.0
			_target_puddle = 0.0
			_target_snow = 0.0
			_target_cloud_opacity = 0.0
			_target_frost_lens = 0.0
			_target_rain_lens = 0.0
			_target_sun_lens = 0.0

	var slant := -0.36 if is_storm else -0.15
	var rain_angle := Vector3(sin(slant), -cos(slant), 0.04).normalized()
	for r_spec in [
		[_rain_far, (150 if _is_mobile else 250) if is_storm else (105 if _is_mobile else 185), 16.0 if is_storm else 14.5],
		[_rain_mid, (155 if _is_mobile else 260) if is_storm else (105 if _is_mobile else 185), 20.5 if is_storm else 17.5],
		[_rain_near, (34 if _is_mobile else 58) if is_storm else (26 if _is_mobile else 44), 24.5 if is_storm else 21.0],
	]:
		var rp: CPUParticles3D = r_spec[0]
		if rp != null:
			rp.emitting = is_rain
			rp.visible = is_rain
			rp.amount = int(r_spec[1])
			rp.direction = rain_angle
			rp.initial_velocity_min = float(r_spec[2]) * 0.90
			rp.initial_velocity_max = float(r_spec[2]) * 1.14
			if rp.mesh != null and rp.mesh.material is ShaderMaterial:
				(rp.mesh.material as ShaderMaterial).set_shader_parameter("slant_rad", slant)

	if _splash_crowns != null:
		_splash_crowns.emitting = is_rain
		_splash_crowns.visible = is_rain
		_splash_crowns.amount = (28 if _is_mobile else 64) if is_storm else (16 if _is_mobile else 36)
	for dp in _eave_drip_nodes:
		if is_instance_valid(dp):
			dp.emitting = is_rain
			dp.visible = is_rain

	if _wind_ribbons != null:
		_wind_ribbons.emitting = is_wind
		_wind_ribbons.visible = is_wind
		_wind_ribbons.amount = (6 if _is_mobile else 12) if weather_id == "wind" else (4 if _is_mobile else 8)
	if _leaf_particles != null:
		var leaf_on := (weather_id == "rain" or weather_id == "wind" or weather_id == "storm")
		_leaf_particles.emitting = leaf_on
		_leaf_particles.visible = leaf_on
		_leaf_particles.amount = (42 if _is_mobile else 110) if weather_id == "wind" else ((24 if _is_mobile else 58) if is_storm else (14 if _is_mobile else 32))
		_leaf_particles.direction = Vector3(-0.96, -0.20 if is_wind else -0.52, 0.12).normalized()
		_leaf_particles.initial_velocity_min = 3.4 if weather_id == "wind" else (2.4 if is_storm else 0.85)
		_leaf_particles.initial_velocity_max = 6.4 if weather_id == "wind" else (4.6 if is_storm else 1.75)
	if _leaf_gold_particles != null:
		var gold_on := (weather_id == "wind" or weather_id == "storm")
		_leaf_gold_particles.emitting = gold_on
		_leaf_gold_particles.visible = gold_on
		_leaf_gold_particles.amount = (28 if _is_mobile else 76) if weather_id == "wind" else (16 if _is_mobile else 38)
		_leaf_gold_particles.direction = Vector3(-0.97, -0.16, 0.10).normalized()
		_leaf_gold_particles.initial_velocity_min = 3.8 if weather_id == "wind" else 2.6
		_leaf_gold_particles.initial_velocity_max = 7.2 if weather_id == "wind" else 4.8
	if _spindrift_mist != null:
		var mist_on := (weather_id == "wind" or weather_id == "storm" or weather_id == "snow")
		_spindrift_mist.emitting = mist_on
		_spindrift_mist.visible = mist_on
		if _spindrift_mist.mesh != null and _spindrift_mist.mesh.material is ShaderMaterial:
			var mc := Color(0.84, 0.92, 1.0, 0.24) if is_snow else (Color(0.68, 0.80, 0.96, 0.20) if is_storm else Color(0.86, 0.80, 0.72, 0.18))
			(_spindrift_mist.mesh.material as ShaderMaterial).set_shader_parameter("tint_color", mc)

	if _snow_far != null:
		_snow_far.emitting = is_snow
		_snow_far.visible = is_snow
	if _snow_mid != null:
		_snow_mid.emitting = is_snow
		_snow_mid.visible = is_snow
	if _snow_near != null:
		_snow_near.emitting = is_snow
		_snow_near.visible = is_snow

	if _clear_motes != null:
		var cm_on := is_clear or weather_id == "rain"
		_clear_motes.emitting = cm_on
		_clear_motes.visible = cm_on
	if _clear_petals != null:
		_clear_petals.emitting = is_clear
		_clear_petals.visible = is_clear

	_apply_atmosphere_grade(false)

	if is_storm:
		_storm_timer = 0.40 if immediate_showcase else 1.8
	else:
		_bolt_quad_mesh.visible = false
		_lightning_light.light_energy = 0.0
		lightning_flash_strength = 0.0

	if has_node("/root/AudioManager") and get_node("/root/AudioManager").has_method("set_weather_ambience"):
		get_node("/root/AudioManager").set_weather_ambience(weather_id)

	weather_changed.emit(current_weather, get_weather_label(current_weather))


func trigger_lightning_strike(play_sound: bool = true) -> void:
	var bolt_x := randf_range(-3.2, 3.2)
	var bolt_z := randf_range(-12.0, -10.2)
	_bolt_quad_mesh.position = Vector3(bolt_x, 4.7, bolt_z)
	if _bolt_shader_mat != null:
		_bolt_shader_mat.set_shader_parameter("strike_seed", randf_range(1.0, 999.0))
		_bolt_shader_mat.set_shader_parameter("strike_progress", 0.05)
		_bolt_shader_mat.set_shader_parameter("flash_alpha", 1.0)
	_bolt_quad_mesh.visible = true
	_bolt_fade_timer = 0.46
	_bolt_prog_timer = 0.0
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
		tw.tween_property(_lightning_light, "light_energy", 0.55, 0.07)
		tw.tween_property(_lightning_light, "light_energy", 4.60, 0.06)
		tw.tween_property(_lightning_light, "light_energy", 0.0, 0.34).set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_OUT)
		if play_sound and has_node("/root/AudioManager") and get_node("/root/AudioManager").has_method("play_thunder_rumble"):
			get_tree().create_timer(0.24).timeout.connect(func():
				if is_inside_tree():
					var am := get_node_or_null("/root/AudioManager")
					if am != null and am.has_method("play_thunder_rumble"):
						am.play_thunder_rumble()
			)


func _process(delta: float) -> void:
	_clock += delta
	if auto_day_night_cycle and day_night_phase_duration > 4.0:
		_tod_timer += delta
		if _tod_timer >= day_night_phase_duration:
			_tod_timer = 0.0
			cycle_time_of_day()

	var rate := minf(1.0, delta * 1.65)
	weather_wet = lerpf(weather_wet, _target_wet, rate)
	weather_snow = lerpf(weather_snow, _target_snow, rate)
	daylight_factor = lerpf(daylight_factor, _target_daylight, rate)
	night_lamp_factor = lerpf(night_lamp_factor, _target_night_lamps, rate)
	var pud_rate := minf(1.0, delta * (1.25 if _target_puddle >= puddle_level else 0.32))
	puddle_level = lerpf(puddle_level, _target_puddle, pud_rate)
	_cur_cloud_opacity = lerpf(_cur_cloud_opacity, _target_cloud_opacity, rate)
	_cur_frost_lens = lerpf(_cur_frost_lens, _target_frost_lens, rate)
	_cur_rain_lens = lerpf(_cur_rain_lens, _target_rain_lens, rate)
	_cur_sun_lens = lerpf(_cur_sun_lens, _target_sun_lens, rate)

	if _bolt_fade_timer > 0.0:
		_bolt_fade_timer -= delta
		_bolt_prog_timer += delta
		lightning_flash_strength = clampf(_bolt_fade_timer / 0.46, 0.0, 1.0)
		var flick := 1.0 if (_bolt_fade_timer > 0.32 or (_bolt_fade_timer < 0.28 and _bolt_fade_timer > 0.16)) else 0.38
		if _bolt_shader_mat != null:
			_bolt_shader_mat.set_shader_parameter("strike_progress", clampf(_bolt_prog_timer / 0.06, 0.08, 1.0))
			_bolt_shader_mat.set_shader_parameter("flash_alpha", clampf(lightning_flash_strength * 1.35 * flick, 0.0, 1.0))
		if _bolt_fade_timer <= 0.0:
			_bolt_quad_mesh.visible = false
			lightning_flash_strength = 0.0

	var fp_speed := 1.0 if current_weather == "snow" else 3.2
	for i in range(_snow_footprints.size() - 1, -1, -1):
		var fp: Dictionary = _snow_footprints[i]
		var nd: Node = fp["node"]
		if not is_instance_valid(nd):
			_snow_footprints.remove_at(i)
			continue
		fp["age"] = float(fp["age"]) + delta * fp_speed
		var t := clampf(float(fp["age"]) / maxf(0.1, float(fp["life"])), 0.0, 1.0)
		if t >= 1.0:
			nd.queue_free()
			_snow_footprints.remove_at(i)
		else:
			var fmat: ShaderMaterial = fp["mat"]
			if fmat != null:
				var a := (1.0 - t * t) * 0.84
				fmat.set_shader_parameter("tint_color", Color(0.14, 0.22, 0.38, a))
				fmat.set_shader_parameter("core_color", Color(0.08, 0.14, 0.26, minf(1.0, a * 1.15)))

	_sync_night_elements()
	_update_planar_reflection_camera()
	if not _is_mobile or ((_shader_sync_parity & 1) == 0) or lightning_flash_strength > 0.01:
		_sync_all_shaders()
	_shader_sync_parity = (_shader_sync_parity + 1) & 1

	if current_weather == "storm":
		_storm_timer -= delta
		if _storm_timer <= 0.0:
			trigger_lightning_strike(true)
			_storm_timer = randf_range(4.8, 8.2)


func _sync_night_elements() -> void:
	# Thermal/GPU OmniLight3D governor:
	#   1. Daytime sets `lt.visible = false` when energy <= 0.04 so gl_compatibility skips forward multi-light loop!
	#   2. On mobile, caps simultaneously active night OmniLight3Ds to 3 evenly spaced focal lights (range <= 5.8m),
	#      while keeping ALL lantern emissive glow & ground light-pool discs 100% visible!
	var n_lights := _lantern_lights.size()
	var mid_idx := n_lights / 2
	for i in range(n_lights):
		var entry: Dictionary = _lantern_lights[i]
		var lt: OmniLight3D = entry["light"]
		if is_instance_valid(lt):
			var base_e: float = float(entry["base_energy"])
			var ph: float = float(entry["phase"])
			var wind_flicker := 1.0 + sin(_clock * (5.2 + wind_strength * 6.0) + ph) * (0.04 + wind_strength * 0.09)
			var lightning_dip := 1.0 - lightning_flash_strength * 0.38
			var e := base_e * wind_flicker * lightning_dip * night_lamp_factor
			var mobile_focal := (not _is_mobile) or (n_lights <= 3) or (i == 0) or (i == mid_idx) or (i == n_lights - 1)
			lt.visible = mobile_focal and (e > 0.04)
			lt.light_energy = e if lt.visible else 0.0
			if _is_mobile and lt.visible:
				lt.omni_range = minf(lt.omni_range, 5.8)

	# Building window & lantern emissives switch OFF to natural shaded daytime shoji panes during Day!
	for me in _night_emissive_mats:
		var m: StandardMaterial3D = me["mat"]
		if m != null:
			var base_e: float = float(me["base_energy"])
			var base_alb: Color = me["base_albedo"]
			m.emission_energy_multiplier = base_e * night_lamp_factor
			m.albedo_color = base_alb.lerp(Color(0.50, 0.54, 0.60), (1.0 - night_lamp_factor) * 0.85)

	# Hide night-only moon halo, distant shore bokeh & warm amber ground pools during daytime
	var show_night_nodes := night_lamp_factor > 0.14
	for nd in _night_only_nodes:
		if is_instance_valid(nd):
			nd.visible = show_night_nodes


func _sync_all_shaders() -> void:
	var refl_active := _is_planar_reflection_active()
	var refl_tex: Texture2D = _refl_vp.get_texture() if (_refl_vp != null and refl_active) else null
	var has_refl := refl_tex != null

	# Skip 2x multi-pass ground `next_pass` completely in dry clear weather (massive mobile fill-rate savings!)
	var need_overlay := (weather_wet > 0.015) or (weather_snow > 0.015) or (lightning_flash_strength > 0.01)
	if need_overlay != _surface_overlay_attached:
		_surface_overlay_attached = need_overlay
		for gm in _ground_base_mats:
			if gm != null:
				gm.next_pass = surface_overlay_mat if need_overlay else null

	if surface_overlay_mat != null and need_overlay:
		surface_overlay_mat.set_shader_parameter("weather_wet", weather_wet)
		surface_overlay_mat.set_shader_parameter("weather_snow", weather_snow)
		surface_overlay_mat.set_shader_parameter("lightning_flash", lightning_flash_strength)

	var sky_refl := Color(0.12, 0.22, 0.40)
	match current_time_of_day:
		"day": sky_refl = Color(0.42, 0.64, 0.88)
		"dawn": sky_refl = Color(0.68, 0.56, 0.64)
		"dusk": sky_refl = Color(0.64, 0.38, 0.34)
		_: sky_refl = Color(0.12, 0.22, 0.40)

	var rain_inten := 1.0 if current_weather == "storm" else (0.85 if current_weather == "rain" else 0.0)
	var puddles_vis := puddle_level > 0.025
	for pd in _puddles:
		var pmesh: MeshInstance3D = pd["mesh"]
		if is_instance_valid(pmesh):
			pmesh.visible = puddles_vis
		if not puddles_vis:
			continue
		var pmat: ShaderMaterial = pd["mat"]
		if pmat != null:
			pmat.set_shader_parameter("puddle_amount", puddle_level)
			pmat.set_shader_parameter("rain_intensity", rain_inten)
			pmat.set_shader_parameter("freeze_amount", weather_snow)
			pmat.set_shader_parameter("lightning_flash", lightning_flash_strength)
			pmat.set_shader_parameter("daylight_factor", daylight_factor)
			pmat.set_shader_parameter("sky_reflect_color", sky_refl)
			pmat.set_shader_parameter("controller_time", _clock)
			pmat.set_shader_parameter("has_planar_refl", has_refl)
			if has_refl:
				pmat.set_shader_parameter("planar_refl_tex", refl_tex)

	if _cloud_mat != null:
		_cloud_mesh.visible = (_cur_cloud_opacity > 0.02)
		if _cloud_mesh.visible:
			_cloud_mat.set_shader_parameter("cloud_opacity", _cur_cloud_opacity)
			_cloud_mat.set_shader_parameter("cloud_flash", lightning_flash_strength)
			_cloud_mat.set_shader_parameter("drift_speed", 0.025 + wind_strength * 0.065)
	if _lens_mat != null:
		var lens_sun := 0.10 if current_time_of_day == "dusk" else (0.06 if current_time_of_day == "dawn" else 0.0)
		var lens_needed := (_cur_frost_lens > 0.012) or (_cur_rain_lens > 0.012) or (lens_sun > 0.012) or (lightning_flash_strength > 0.012)
		_lens_rect.visible = lens_needed
		if lens_needed:
			_lens_mat.set_shader_parameter("frost_amount", _cur_frost_lens)
			_lens_mat.set_shader_parameter("rain_mist_amount", _cur_rain_lens)
			_lens_mat.set_shader_parameter("sun_warmth_amount", lens_sun)
			_lens_mat.set_shader_parameter("lightning_flash", lightning_flash_strength)
	if _water_mat != null:
		var is_rain := current_weather == "rain" or current_weather == "storm"
		var spd := 1.65 if current_weather == "storm" else (1.35 if current_weather == "wind" else (0.48 if current_weather == "snow" else (0.72 if current_weather == "clear" else 0.96)))
		_water_mat.set_shader_parameter("speed", spd)
		_water_mat.set_shader_parameter("rain_rings", 1.0 if current_weather == "storm" else (0.88 if is_rain else 0.0))
		_water_mat.set_shader_parameter("lightning_flash", lightning_flash_strength)
		_water_mat.set_shader_parameter("snow_tint", weather_snow)
		_water_mat.set_shader_parameter("daylight_factor", daylight_factor)
		_water_mat.set_shader_parameter("sky_reflect_color", sky_refl)
		_water_mat.set_shader_parameter("has_planar_refl", has_refl)
		if has_refl:
			_water_mat.set_shader_parameter("planar_refl_tex", refl_tex)
	if _riverbed_mat != null:
		var c_str := lerpf(0.54, 0.92, daylight_factor) * (0.72 if current_weather == "storm" else 1.0)
		var c_col := Color(0.76, 0.96, 1.0) if current_time_of_day == "day" else (Color(1.0, 0.76, 0.54) if current_time_of_day == "dusk" else (Color(0.95, 0.84, 0.88) if current_time_of_day == "dawn" else Color(0.54, 0.80, 0.96)))
		_riverbed_mat.set_shader_parameter("caustic_strength", c_str)
		_riverbed_mat.set_shader_parameter("caustic_color", c_col)
	if _horizon_mat is ShaderMaterial:
		var hm := _horizon_mat as ShaderMaterial
		var top_c := Color(0.05, 0.08, 0.18)
		var hor_c := Color(0.14, 0.22, 0.36)
		var rdg_c := Color(0.06, 0.10, 0.18)
		match current_time_of_day:
			"day":
				top_c = Color(0.12, 0.38, 0.80)
				hor_c = Color(0.42, 0.70, 0.95)
				rdg_c = Color(0.13, 0.26, 0.40)
			"dawn":
				top_c = Color(0.36, 0.38, 0.62)
				hor_c = Color(0.96, 0.70, 0.62)
				rdg_c = Color(0.30, 0.28, 0.42)
			"dusk":
				top_c = Color(0.22, 0.14, 0.34)
				hor_c = Color(0.94, 0.46, 0.26)
				rdg_c = Color(0.20, 0.14, 0.24)
		hm.set_shader_parameter("sky_top_color", top_c)
		hm.set_shader_parameter("sky_horizon_color", hor_c)
		hm.set_shader_parameter("ridge_color", rdg_c)
		hm.set_shader_parameter("daylight_factor", daylight_factor)
		hm.set_shader_parameter("storm_dim", 1.0 if current_weather == "storm" else (0.35 if current_weather == "rain" else 0.0))

	# Fade volumetric smog-like additive shafts out during crisp midday while preserving night/dusk/dawn mood!
	var beam_inten := lerpf(0.14, 0.015, daylight_factor)
	for bm in _beam_nodes:
		if is_instance_valid(bm):
			bm.visible = daylight_factor < 0.85
			if bm.material_override is ShaderMaterial:
				(bm.material_override as ShaderMaterial).set_shader_parameter("intensity", beam_inten)


func _apply_atmosphere_grade(immediate: bool = false) -> void:
	if _world_env == null or _world_env.environment == null:
		return
	var env := _world_env.environment

	# 1. Base Time-of-Day Solar/Lunar Arc, Sky, Ambient, Fog & Per-Phase HDR/Bloom Grade
	var tod_bg := Color(0.055, 0.085, 0.165)
	var tod_amb := Color(0.20, 0.32, 0.56)
	var tod_amb_e := 0.44
	var tod_fog := Color(0.15, 0.23, 0.38)
	var tod_dens := 0.0115
	var tod_kcol := Color(0.84, 0.88, 1.0)
	var tod_keng := 0.98
	var tod_exp := 1.10
	var tod_con := 1.03
	var tod_sat := 1.05
	var tod_glow_i := 0.66
	var tod_glow_b := 0.22
	var tod_glow_thr := 1.02
	var sun_elev_deg := -32.0
	var sun_azimuth_deg := 38.0
	var hor_tint := Color(0.90, 0.94, 1.08)
	var beam_col := Color(1.0, 0.80, 0.46)
	var beam_rot := -15.0

	match current_time_of_day:
		"dawn":
			tod_bg = Color(0.36, 0.38, 0.62)
			tod_amb = Color(0.42, 0.40, 0.58)
			tod_amb_e = 0.50
			tod_fog = Color(0.56, 0.48, 0.58)
			tod_dens = 0.0014
			tod_kcol = Color(1.0, 0.78, 0.54)
			tod_keng = 1.42
			tod_exp = 1.05
			tod_con = 1.07
			tod_sat = 1.10
			tod_glow_i = 0.40
			tod_glow_b = 0.09
			tod_glow_thr = 1.20
			sun_elev_deg = -21.0
			sun_azimuth_deg = 56.0
			hor_tint = Color(1.10, 0.92, 0.90)
			beam_col = Color(1.0, 0.84, 0.64)
			beam_rot = -22.0
		"day":
			tod_bg = Color(0.20, 0.48, 0.84)
			tod_amb = Color(0.38, 0.52, 0.74)
			tod_amb_e = 0.56
			tod_fog = Color(0.46, 0.66, 0.88)
			tod_dens = 0.0004
			tod_kcol = Color(1.0, 0.95, 0.85)
			tod_keng = 1.56
			tod_exp = 1.04
			tod_con = 1.09
			tod_sat = 1.13
			tod_glow_i = 0.28
			tod_glow_b = 0.04
			tod_glow_thr = 1.30
			sun_elev_deg = -48.0
			sun_azimuth_deg = 32.0
			hor_tint = Color(1.12, 1.14, 1.18)
			beam_col = Color(1.0, 0.96, 0.82)
			beam_rot = -10.0
		"dusk":
			tod_bg = Color(0.22, 0.14, 0.22)
			tod_amb = Color(0.36, 0.24, 0.34)
			tod_amb_e = 0.44
			tod_fog = Color(0.44, 0.26, 0.28)
			tod_dens = 0.0018
			tod_kcol = Color(1.0, 0.56, 0.24)
			tod_keng = 1.46
			tod_exp = 1.04
			tod_con = 1.08
			tod_sat = 1.10
			tod_glow_i = 0.42
			tod_glow_b = 0.10
			tod_glow_thr = 1.18
			sun_elev_deg = -18.0
			sun_azimuth_deg = -54.0
			hor_tint = Color(1.18, 0.76, 0.62)
			beam_col = Color(1.0, 0.62, 0.28)
			beam_rot = 20.0
		_: # night
			tod_bg = Color(0.055, 0.085, 0.165)
			tod_amb = Color(0.20, 0.32, 0.56)
			tod_amb_e = 0.44
			tod_fog = Color(0.15, 0.23, 0.38)
			tod_dens = 0.0120
			tod_kcol = Color(0.86, 0.84, 0.96)
			tod_keng = 0.96
			tod_exp = 1.10
			tod_con = 1.03
			tod_sat = 1.05
			tod_glow_i = 0.66
			tod_glow_b = 0.22
			tod_glow_thr = 1.02
			sun_elev_deg = -32.0
			sun_azimuth_deg = 38.0
			hor_tint = Color(0.90, 0.94, 1.08)
			beam_col = Color(1.0, 0.80, 0.46)
			beam_rot = -15.0

	# 2. Orthogonal Weather Modulation on Top of Current Time of Day
	match current_weather:
		"rain":
			tod_bg = tod_bg.lerp(Color(0.14, 0.20, 0.30), 0.30)
			tod_keng *= 0.82
			tod_dens += 0.0016
		"storm":
			tod_bg = tod_bg.lerp(Color(0.04, 0.06, 0.12), 0.62)
			tod_amb = tod_amb.lerp(Color(0.16, 0.24, 0.44), 0.55)
			tod_kcol = tod_kcol.lerp(Color(0.72, 0.84, 1.0), 0.55)
			tod_keng *= 0.58
			tod_dens += 0.0062
			hor_tint = hor_tint * Color(0.72, 0.78, 0.90)
		"wind":
			tod_keng *= 0.94
		"snow":
			tod_bg = tod_bg.lerp(Color(0.18, 0.26, 0.40), 0.38)
			tod_amb = tod_amb.lerp(Color(0.42, 0.54, 0.74), 0.42)
			tod_fog = tod_fog.lerp(Color(0.36, 0.48, 0.66), 0.42)
			tod_kcol = tod_kcol.lerp(Color(0.84, 0.92, 1.0), 0.55)
			tod_keng *= 0.84
			tod_dens += 0.0038
		"clear":
			tod_keng *= 1.02
			tod_dens = maxf(0.0002, tod_dens * 0.45)

	var target_rot := Vector3(sun_elev_deg, sun_azimuth_deg, 0.0)
	if not immediate and is_inside_tree():
		var tw := create_tween().set_parallel(true)
		tw.tween_property(env, "background_color", tod_bg, 0.82)
		tw.tween_property(env, "ambient_light_color", tod_amb, 0.82)
		tw.tween_property(env, "ambient_light_energy", tod_amb_e, 0.82)
		tw.tween_property(env, "fog_light_color", tod_fog, 0.82)
		tw.tween_property(env, "fog_density", tod_dens, 0.82)
		tw.tween_property(env, "tonemap_exposure", tod_exp, 0.82)
		tw.tween_property(env, "adjustment_contrast", tod_con, 0.82)
		tw.tween_property(env, "adjustment_saturation", tod_sat, 0.82)
		tw.tween_property(env, "glow_intensity", tod_glow_i, 0.82)
		tw.tween_property(env, "glow_bloom", tod_glow_b, 0.82)
		tw.tween_property(env, "glow_hdr_threshold", tod_glow_thr, 0.82)
		if _key_light != null:
			tw.tween_property(_key_light, "light_color", tod_kcol, 0.82)
			tw.tween_property(_key_light, "light_energy", tod_keng, 0.82)
			tw.tween_property(_key_light, "rotation_degrees", target_rot, 0.85)
		if _horizon_mat is StandardMaterial3D:
			tw.tween_property(_horizon_mat, "albedo_color", hor_tint, 0.82)
	else:
		env.background_color = tod_bg
		env.ambient_light_color = tod_amb
		env.ambient_light_energy = tod_amb_e
		env.fog_light_color = tod_fog
		env.fog_density = tod_dens
		env.tonemap_exposure = tod_exp
		env.adjustment_contrast = tod_con
		env.adjustment_saturation = tod_sat
		env.glow_intensity = tod_glow_i
		env.glow_bloom = tod_glow_b
		env.glow_hdr_threshold = tod_glow_thr
		if _key_light != null:
			_key_light.light_color = tod_kcol
			_key_light.light_energy = tod_keng
			_key_light.rotation_degrees = target_rot
		if _horizon_mat is StandardMaterial3D:
			(_horizon_mat as StandardMaterial3D).albedo_color = hor_tint

	for bm in _beam_nodes:
		if is_instance_valid(bm):
			bm.rotation_degrees.z = beam_rot
			if bm.material_override is ShaderMaterial:
				(bm.material_override as ShaderMaterial).set_shader_parameter("beam_color", beam_col)


func _build_particle_layers() -> void:
	var psh := ResourceLoader.load(PARTICLE_SHADER) as Shader

	_rain_far = HD2DParticleVFXKit.make_weather_precipitation(
		PARTICLE_SHADER, Vector3(12.5, 3.8, 3.6), Color(0.72, 0.86, 1.0, 0.42),
		105 if _is_mobile else 185, 14.5, Vector2(0.026, 0.62), -0.15
	)
	_rain_far.name = "WeatherRainFar"
	_rain_far.layers = 2
	_rain_far.position = Vector3(1.2, 6.8, -5.2)
	add_child(_rain_far)

	_rain_mid = HD2DParticleVFXKit.make_weather_precipitation(
		PARTICLE_SHADER, Vector3(10.8, 3.6, 4.8), Color(0.90, 0.95, 1.0, 0.64),
		105 if _is_mobile else 185, 17.5, Vector2(0.036, 0.86), -0.15
	)
	_rain_mid.name = "WeatherRainMid"
	_rain_mid.layers = 2
	_rain_mid.position = Vector3(1.0, 6.8, 0.0)
	add_child(_rain_mid)

	_rain_near = HD2DParticleVFXKit.make_weather_precipitation(
		PARTICLE_SHADER, Vector3(9.5, 3.2, 2.4), Color(0.96, 0.98, 1.0, 0.54),
		26 if _is_mobile else 44, 21.0, Vector2(0.044, 1.08), -0.15
	)
	_rain_near.name = "WeatherRainNear"
	_rain_near.layers = 2
	_rain_near.position = Vector3(0.8, 6.4, 4.8)
	add_child(_rain_near)

	_splash_crowns = CPUParticles3D.new()
	_splash_crowns.name = "WeatherRainSplashCrowns"
	_splash_crowns.layers = 2
	var sq := QuadMesh.new()
	sq.size = Vector2(0.032, 0.056)
	if psh != null:
		var sm := ShaderMaterial.new()
		sm.shader = psh
		sm.set_shader_parameter("shape_mode", 4)
		sm.set_shader_parameter("tint_color", Color(0.86, 0.94, 1.0, 0.42))
		sm.set_shader_parameter("core_color", Color(1.0, 1.0, 1.0, 0.78))
		sm.set_shader_parameter("emission_boost", 1.15)
		sm.set_shader_parameter("billboard_mode_flag", 1.0)
		sq.material = sm
	_splash_crowns.mesh = sq
	_splash_crowns.amount = 20 if _is_mobile else 36
	_splash_crowns.lifetime = 0.20
	_splash_crowns.emission_shape = CPUParticles3D.EMISSION_SHAPE_BOX
	_splash_crowns.emission_box_extents = Vector3(8.5, 0.02, 1.25)
	_splash_crowns.position = Vector3(0.2, 0.05, 0.1)
	_splash_crowns.direction = Vector3(0.0, 1.0, 0.0)
	_splash_crowns.spread = 46.0
	_splash_crowns.initial_velocity_min = 0.65
	_splash_crowns.initial_velocity_max = 1.25
	_splash_crowns.gravity = Vector3(0.0, -9.8, 0.0)
	var cramp := Gradient.new()
	cramp.offsets = PackedFloat32Array([0.0, 0.25, 1.0])
	cramp.colors = PackedColorArray([Color(1, 1, 1, 0.72), Color(1, 1, 1, 0.42), Color(1, 1, 1, 0.0)])
	_splash_crowns.color_ramp = cramp
	add_child(_splash_crowns)

	_wind_ribbons = CPUParticles3D.new()
	_wind_ribbons.name = "WeatherWindGustRibbons"
	_wind_ribbons.layers = 2
	var wq := QuadMesh.new()
	wq.size = Vector2(3.8, 0.22)
	var wsh := ResourceLoader.load(WIND_RIBBON_SHADER) as Shader
	if wsh != null:
		var wm := ShaderMaterial.new()
		wm.shader = wsh
		wm.set_shader_parameter("ribbon_color", Color(0.84, 0.93, 1.0, 0.28))
		wm.set_shader_parameter("core_color", Color(1.0, 0.98, 0.94, 0.48))
		wm.set_shader_parameter("wave_speed", 9.6)
		wm.set_shader_parameter("wave_amp", 0.24)
		wm.set_shader_parameter("emission_boost", 1.15)
		wq.material = wm
	_wind_ribbons.mesh = wq
	_wind_ribbons.amount = 7 if _is_mobile else 12
	_wind_ribbons.lifetime = 1.25
	_wind_ribbons.preprocess = 0.9
	_wind_ribbons.emission_shape = CPUParticles3D.EMISSION_SHAPE_BOX
	_wind_ribbons.emission_box_extents = Vector3(4.5, 2.2, 4.6)
	_wind_ribbons.position = Vector3(7.5, 2.2, -0.2)
	_wind_ribbons.direction = Vector3(-1.0, -0.10, 0.05).normalized()
	_wind_ribbons.spread = 8.0
	_wind_ribbons.initial_velocity_min = 12.5
	_wind_ribbons.initial_velocity_max = 17.5
	_wind_ribbons.gravity = Vector3.ZERO
	_wind_ribbons.scale_amount_min = 0.70
	_wind_ribbons.scale_amount_max = 1.25
	var wramp := Gradient.new()
	wramp.offsets = PackedFloat32Array([0.0, 0.24, 0.76, 1.0])
	wramp.colors = PackedColorArray([Color(1, 1, 1, 0), Color(1, 1, 1, 0.62), Color(1, 1, 1, 0.50), Color(1, 1, 1, 0)])
	_wind_ribbons.color_ramp = wramp
	_wind_ribbons.emitting = false
	add_child(_wind_ribbons)

	_leaf_particles = HD2DParticleVFXKit.make_drifting_foliage_motes(
		PARTICLE_SHADER, Vector3(10.2, 2.6, 5.2),
		_foliage_color_a, _foliage_color_b,
		18 if _is_mobile else 32, Vector2(0.18, 0.21)
	)
	_leaf_particles.name = "WeatherSwirlingFoliage"
	_leaf_particles.layers = 2
	_leaf_particles.position = Vector3(1.4, 2.4, 0.2)
	add_child(_leaf_particles)

	_leaf_gold_particles = HD2DParticleVFXKit.make_drifting_foliage_motes(
		PARTICLE_SHADER, Vector3(10.4, 2.4, 5.0),
		Color(0.98, 0.74, 0.24, 0.94), Color(0.94, 0.50, 0.14, 0.0),
		42 if _is_mobile else 82, Vector2(0.14, 0.17)
	)
	_leaf_gold_particles.name = "WeatherSwirlingGoldFoliage"
	_leaf_gold_particles.layers = 2
	_leaf_gold_particles.position = Vector3(1.8, 2.2, 0.3)
	_leaf_gold_particles.emitting = false
	add_child(_leaf_gold_particles)

	_spindrift_mist = HD2DParticleVFXKit.make_ground_spindrift_mist(
		PARTICLE_SHADER, Vector3(8.5, 0.55, 3.8), Color(0.84, 0.92, 1.0, 0.20),
		14 if _is_mobile else 24, 1.35
	)
	_spindrift_mist.layers = 2
	_spindrift_mist.position = Vector3(4.5, 0.55, 0.2)
	_spindrift_mist.emitting = false
	add_child(_spindrift_mist)

	_snow_far = HD2DParticleVFXKit.make_crystalline_snow(
		PARTICLE_SHADER, Vector3(11.5, 3.2, 3.8), 0.045,
		120 if _is_mobile else 195, 1.15, true, 0.62
	)
	_snow_far.name = "WeatherSnowFar"
	_snow_far.layers = 2
	_snow_far.position = Vector3(1.4, 5.8, -4.6)
	_snow_far.emitting = false
	add_child(_snow_far)

	_snow_mid = HD2DParticleVFXKit.make_crystalline_snow(
		PARTICLE_SHADER, Vector3(9.8, 2.8, 4.4), 0.072,
		105 if _is_mobile else 170, 1.65, true, 0.88
	)
	_snow_mid.name = "WeatherSnowMid"
	_snow_mid.layers = 2
	_snow_mid.position = Vector3(1.2, 5.4, 0.0)
	_snow_mid.emitting = false
	add_child(_snow_mid)

	_snow_near = HD2DParticleVFXKit.make_crystalline_snow(
		PARTICLE_SHADER, Vector3(8.6, 2.2, 2.4), 0.115,
		22 if _is_mobile else 36, 2.10, false, 0.34
	)
	_snow_near.name = "WeatherSnowNear"
	_snow_near.layers = 2
	_snow_near.position = Vector3(1.0, 4.8, 4.2)
	_snow_near.emitting = false
	add_child(_snow_near)

	for sn in [_snow_far, _snow_mid, _snow_near]:
		if sn != null and sn.mesh != null and sn.mesh.material is ShaderMaterial:
			(sn.mesh.material as ShaderMaterial).set_shader_parameter("emission_boost", 1.12)

	_storm_sparks = CPUParticles3D.new()
	_storm_sparks.name = "WeatherStormIonSparks"
	_storm_sparks.layers = 2
	var stq := QuadMesh.new()
	stq.size = Vector2(0.32, 0.32)
	if psh != null:
		var stm := ShaderMaterial.new()
		stm.shader = psh
		stm.set_shader_parameter("shape_mode", 1)
		stm.set_shader_parameter("tint_color", Color(0.68, 0.92, 1.0, 0.88))
		stm.set_shader_parameter("core_color", Color(1.0, 1.0, 1.0, 1.0))
		stm.set_shader_parameter("emission_boost", 2.1)
		stm.set_shader_parameter("billboard_mode_flag", 1.0)
		stq.material = stm
	_storm_sparks.mesh = stq
	_storm_sparks.one_shot = true
	_storm_sparks.explosiveness = 0.88
	_storm_sparks.amount = 14
	_storm_sparks.lifetime = 0.38
	_storm_sparks.emission_shape = CPUParticles3D.EMISSION_SHAPE_BOX
	_storm_sparks.emission_box_extents = Vector3(2.0, 2.2, 0.5)
	_storm_sparks.direction = Vector3(0.0, -0.4, 0.0)
	_storm_sparks.spread = 180.0
	_storm_sparks.initial_velocity_min = 1.5
	_storm_sparks.initial_velocity_max = 4.0
	_storm_sparks.gravity = Vector3(0.0, -2.0, 0.0)
	_storm_sparks.emitting = false
	add_child(_storm_sparks)

	_clear_motes = HD2DParticleVFXKit.make_ambient_bokeh_motes(
		PARTICLE_SHADER, Vector3(9.5, 2.4, 4.8),
		Color(1.0, 0.90, 0.52, 0.86), Color(1.0, 0.62, 0.22, 0.0),
		28 if _is_mobile else 44
	)
	_clear_motes.name = "WeatherLanternBokehMotes"
	_clear_motes.layers = 2
	_clear_motes.position = Vector3(0.0, 1.9, -0.3)
	add_child(_clear_motes)

	_clear_petals = HD2DParticleVFXKit.make_drifting_foliage_motes(
		PARTICLE_SHADER, Vector3(9.2, 2.6, 4.6),
		Color(1.0, 0.86, 0.78, 0.86), Color(1.0, 0.94, 0.86, 0.0),
		18 if _is_mobile else 30, Vector2(0.14, 0.17)
	)
	_clear_petals.name = "WeatherClearDawnPetals"
	_clear_petals.layers = 2
	_clear_petals.position = Vector3(1.5, 3.0, 0.0)
	_clear_petals.initial_velocity_min = 0.45
	_clear_petals.initial_velocity_max = 0.95
	_clear_petals.emitting = false
	add_child(_clear_petals)


func _build_storm_clouds_and_lightning() -> void:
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
		_cloud_mesh.layers = 2
		_cloud_mesh.material_override = _cloud_mat
		_cloud_mesh.position = Vector3(0.0, 5.8, -14.2)
		add_child(_cloud_mesh)

	_lightning_light.name = "StormLightningFlashLight"
	_lightning_light.rotation_degrees = Vector3(-42.0, -26.0, 0.0)
	_lightning_light.light_color = Color(0.76, 0.90, 1.0)
	_lightning_light.light_energy = 0.0
	_lightning_light.shadow_enabled = false
	add_child(_lightning_light)

	var bq := QuadMesh.new()
	bq.size = Vector2(8.5, 9.2)
	_bolt_quad_mesh.name = "PlasmaLightningBoltSDF"
	_bolt_quad_mesh.mesh = bq
	_bolt_quad_mesh.layers = 2
	_bolt_quad_mesh.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	var bsh := ResourceLoader.load(LIGHTNING_BOLT_SHADER) as Shader
	if bsh != null:
		_bolt_shader_mat = ShaderMaterial.new()
		_bolt_shader_mat.shader = bsh
		_bolt_shader_mat.set_shader_parameter("flash_alpha", 0.0)
		_bolt_shader_mat.set_shader_parameter("strike_seed", 1.0)
		_bolt_shader_mat.set_shader_parameter("strike_progress", 1.0)
		_bolt_quad_mesh.material_override = _bolt_shader_mat
	_bolt_quad_mesh.position = Vector3(0.0, 4.7, -11.2)
	_bolt_quad_mesh.visible = false
	add_child(_bolt_quad_mesh)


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
