class_name HD2DAnimatedActor
extends Node3D
## Living HD-2D Sprite3D actor with crisp NEAREST pixel filtering (HD2D-MAT-01a),
## 8-direction locomotion (`walk_s..walk_se`), kinetic stride + wind lean, grounded contact shadow,
## WebGL2-safe 2-pass occluded rim silhouette (`HD2D-OCCLUSION-RIM-01`), one-shot action auto-return,
## hit-flash support, AND deep physical weather coupling (`HD2D-WEATHER-INTERACTION-01`):
##   - Wet clothing optical darkening, wet specular rim & dripping hem water in rain/storm
##   - Roof/eave shelter detection (`is_sheltered`) with gradual drying & warm shelter steam wisps
##   - Puddle footstep splash droplets, puddle ripple wave coupling & wet-boot hem soaking
##   - Snow accumulation caps on head/hat/shoulders, rhythmic cold breath vapor (`哈气`) & snow powder kicks

const OCCLUSION_RIM_SHADER := "res://shaders/hd2d_occluded_silhouette.gdshader"
const ACTOR_WEATHER_SHADER := "res://shaders/hd2d_actor_weather.gdshader"
const PARTICLE_SHADER := "res://shaders/hd2d_vfx_particle.gdshader"

signal footstep_triggered(surface: String, world_pos: Vector3)

@export var footsteps_enabled: bool = true
@export var weather_particles_enabled: bool = true
@export var occlusion_rim_enabled: bool = true
@export var oblique_height_compensation: float = 1.12
@export var occlusion_rim_color: Color = Color(1.0, 0.86, 0.44, 0.96)
@export var occlusion_fill_color: Color = Color(0.18, 0.34, 0.56, 0.36)

# Static shared pools across all HD2DAnimatedActor instances (zero redundant GPU/shader allocations!)
static var _shaders_loaded: bool = false
static var _cached_occ_shader: Shader = null
static var _cached_weather_shader: Shader = null
static var _cached_particle_shader: Shader = null
static var _shadow_disc_cache: Dictionary = {}
static var _shared_shadow_mat: StandardMaterial3D = null
static var _shared_fade_grad: Gradient = null
static var _shared_steam_ramp: Gradient = null
static var _shared_breath_curve: Curve = null
static var _shared_splash_mesh: QuadMesh = null
static var _shared_drip_mesh: QuadMesh = null
static var _shared_steam_mesh: QuadMesh = null
static var _shared_breath_mesh: QuadMesh = null

var sprite := AnimatedSprite3D.new()
var occlusion_sprite := AnimatedSprite3D.new()
var shadow_caster_sprite := AnimatedSprite3D.new()
var shadow_mesh := MeshInstance3D.new()
var dust_particles: CPUParticles3D = null
var splash_particles: CPUParticles3D = null
var wet_drip_particles: CPUParticles3D = null
var drying_steam_particles: CPUParticles3D = null
var breath_particles: CPUParticles3D = null
var _weather_particles_ready: bool = false

# Physical Weather State (coupled live to HD2DWeatherController)
var wetness: float = 0.0
var puddle_splash_wet: float = 0.0
var snow_frost: float = 0.0
var is_sheltered: bool = false

var _occlusion_mat: ShaderMaterial = null
var _actor_weather_mat: ShaderMaterial = null
var _dust_mat: ShaderMaterial = null
var _last_synced_anim: StringName = &""
var _last_synced_frame: int = -1

var _dir8: String = "s"
var _is_moving: bool = false
var _stride_phase: float = 0.0
var _step_timer: float = 0.0
var _breath_timer: float = 0.8
var _weather_clock: float = 0.0
var _weather_initialized: bool = false
var _stride_lean_rad: float = 0.0
var _visual_lean_rad: float = 0.0
var _has_dir8_anims: bool = false
var _base_pixel_size: float = 0.0138
var _base_tint: Color = Color.WHITE

var _action_seq: int = 0
var _active_action_anim: StringName = &""
var _action_return_to_idle: bool = false
var _flash_tween: Tween = null


static func _ensure_static_pools() -> void:
	if not _shaders_loaded:
		_shaders_loaded = true
		_cached_occ_shader = HD2DSceneHelpers.load_cached_resource(OCCLUSION_RIM_SHADER) as Shader
		_cached_weather_shader = HD2DSceneHelpers.load_cached_resource(ACTOR_WEATHER_SHADER) as Shader
		_cached_particle_shader = HD2DSceneHelpers.load_cached_resource(PARTICLE_SHADER) as Shader
	if _shared_shadow_mat == null:
		_shared_shadow_mat = StandardMaterial3D.new()
		_shared_shadow_mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
		_shared_shadow_mat.albedo_color = Color(0.01, 0.02, 0.04, 0.52)
		_shared_shadow_mat.roughness = 0.98
		_shared_shadow_mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
		_shared_shadow_mat.no_depth_test = false


static func _get_pooled_shadow_disc(shadow_radius: float) -> CylinderMesh:
	var key := int(round(clampf(shadow_radius, 0.10, 4.0) * 100.0))
	if _shadow_disc_cache.has(key):
		return _shadow_disc_cache[key] as CylinderMesh
	var r := float(key) * 0.01
	var disc := CylinderMesh.new()
	disc.top_radius = r
	disc.bottom_radius = r
	disc.height = 0.01
	disc.radial_segments = 16
	_shadow_disc_cache[key] = disc
	return disc


static func _ensure_particle_templates() -> void:
	_ensure_static_pools()
	var psh := _cached_particle_shader
	if _shared_fade_grad == null:
		_shared_fade_grad = Gradient.new()
		_shared_fade_grad.set_color(0, Color(1.0, 1.0, 1.0, 1.0))
		_shared_fade_grad.set_color(1, Color(1.0, 1.0, 1.0, 0.0))
	if _shared_steam_ramp == null:
		_shared_steam_ramp = Gradient.new()
		_shared_steam_ramp.offsets = PackedFloat32Array([0.0, 0.25, 1.0])
		_shared_steam_ramp.colors = PackedColorArray([Color(1, 1, 1, 0), Color(1, 1, 1, 0.85), Color(1, 1, 1, 0)])
	if _shared_breath_curve == null:
		_shared_breath_curve = Curve.new()
		_shared_breath_curve.add_point(Vector2(0.0, 0.35))
		_shared_breath_curve.add_point(Vector2(0.45, 1.05))
		_shared_breath_curve.add_point(Vector2(1.0, 1.55))
	if _shared_splash_mesh == null:
		_shared_splash_mesh = QuadMesh.new()
		_shared_splash_mesh.size = Vector2(0.052, 0.095)
		if psh != null:
			var spm := ShaderMaterial.new()
			spm.shader = psh
			spm.set_shader_parameter("shape_mode", 4)
			spm.set_shader_parameter("tint_color", Color(0.84, 0.94, 1.0, 0.82))
			spm.set_shader_parameter("core_color", Color(1.0, 1.0, 1.0, 0.98))
			spm.set_shader_parameter("emission_boost", 1.45)
			spm.set_shader_parameter("billboard_mode_flag", 1.0)
			_shared_splash_mesh.material = spm
	if _shared_drip_mesh == null:
		_shared_drip_mesh = QuadMesh.new()
		_shared_drip_mesh.size = Vector2(0.036, 0.13)
		if psh != null:
			var drm := ShaderMaterial.new()
			drm.shader = psh
			drm.set_shader_parameter("shape_mode", 4)
			drm.set_shader_parameter("tint_color", Color(0.84, 0.94, 1.0, 0.84))
			drm.set_shader_parameter("core_color", Color(1.0, 1.0, 1.0, 0.98))
			drm.set_shader_parameter("emission_boost", 1.55)
			drm.set_shader_parameter("billboard_mode_flag", 2.0)
			_shared_drip_mesh.material = drm
	if _shared_steam_mesh == null:
		_shared_steam_mesh = QuadMesh.new()
		_shared_steam_mesh.size = Vector2(0.20, 0.20)
		if psh != null:
			var stm := ShaderMaterial.new()
			stm.shader = psh
			stm.set_shader_parameter("shape_mode", 3)
			stm.set_shader_parameter("tint_color", Color(0.95, 0.94, 0.92, 0.28))
			stm.set_shader_parameter("core_color", Color(1.0, 0.98, 0.94, 0.36))
			stm.set_shader_parameter("emission_boost", 1.05)
			stm.set_shader_parameter("billboard_mode_flag", 1.0)
			_shared_steam_mesh.material = stm
	if _shared_breath_mesh == null:
		_shared_breath_mesh = QuadMesh.new()
		_shared_breath_mesh.size = Vector2(0.24, 0.19)
		if psh != null:
			var brm := ShaderMaterial.new()
			brm.shader = psh
			brm.set_shader_parameter("shape_mode", 3)
			brm.set_shader_parameter("tint_color", Color(0.95, 0.98, 1.0, 0.68))
			brm.set_shader_parameter("core_color", Color(1.0, 1.0, 1.0, 0.85))
			brm.set_shader_parameter("emission_boost", 1.32)
			brm.set_shader_parameter("billboard_mode_flag", 1.0)
			_shared_breath_mesh.material = brm


func setup(frames_res_path: String, pixel_size: float = 0.0138, shadow_radius: float = 0.56, tint: Color = Color.WHITE) -> void:
	_base_pixel_size = pixel_size
	_base_tint = tint
	_ensure_static_pools()
	var frames := HD2DSceneHelpers.load_cached_resource(frames_res_path) as SpriteFrames
	if frames == null:
		push_error("HD2DAnimatedActor: failed to load SpriteFrames: " + frames_res_path)
		return

	var actor_scale := Vector3(1.0, oblique_height_compensation, 1.0)
	sprite.name = "ActorSprite3D"
	sprite.sprite_frames = frames
	sprite.pixel_size = pixel_size
	sprite.scale = actor_scale
	sprite.centered = false
	# HD2D-MAT-01a: crisp nearest-neighbor pixel silhouette on 2D Sprite3D characters!
	sprite.texture_filter = BaseMaterial3D.TEXTURE_FILTER_NEAREST
	sprite.shaded = true
	sprite.billboard = BaseMaterial3D.BILLBOARD_FIXED_Y
	sprite.modulate = tint

	# Bottom-center anchor so feet sit flush on ground y=0.0
	var base_offset := Vector2.ZERO
	var anim_names := frames.get_animation_names()
	if anim_names.size() > 0:
		var tex := frames.get_frame_texture(anim_names[0], 0)
		if tex != null:
			var sz := tex.get_size()
			base_offset = Vector2(-sz.x * 0.5, 0.0)
			sprite.offset = base_offset

	var occ_sh := _cached_occ_shader if occlusion_rim_enabled else null
	var actor_w_sh := _cached_weather_shader
	if actor_w_sh != null:
		_actor_weather_mat = ShaderMaterial.new()
		_actor_weather_mat.shader = actor_w_sh
		_actor_weather_mat.render_priority = 2 if occ_sh != null else 0
		_actor_weather_mat.set_shader_parameter("modulate_tint", tint)
		_actor_weather_mat.set_shader_parameter("wetness", 0.0)
		_actor_weather_mat.set_shader_parameter("puddle_splash_wet", 0.0)
		_actor_weather_mat.set_shader_parameter("snow_frost", 0.0)
		_actor_weather_mat.set_shader_parameter("lightning_flash", 0.0)
		_actor_weather_mat.set_shader_parameter("lean_rad", 0.0)
		sprite.material_override = _actor_weather_mat

	if occ_sh != null:
		# HD2D-OCCLUSION-RIM-01: 2-pass render_priority silhouette locked pixel-for-pixel with ActorSprite3D!
		sprite.alpha_cut = SpriteBase3D.ALPHA_CUT_DISABLED
		sprite.transparent = true
		sprite.render_priority = 2
		sprite.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF

		_occlusion_mat = ShaderMaterial.new()
		_occlusion_mat.shader = occ_sh
		_occlusion_mat.render_priority = 1
		_occlusion_mat.set_shader_parameter("rim_color", occlusion_rim_color)
		_occlusion_mat.set_shader_parameter("fill_color", occlusion_fill_color)
		_occlusion_mat.set_shader_parameter("outline_px", 2.0)
		_occlusion_mat.set_shader_parameter("lean_rad", 0.0)

		occlusion_sprite.name = "OccludedSilhouetteSprite3D"
		occlusion_sprite.sprite_frames = frames
		occlusion_sprite.pixel_size = pixel_size
		occlusion_sprite.scale = actor_scale
		occlusion_sprite.centered = false
		occlusion_sprite.offset = base_offset
		occlusion_sprite.texture_filter = BaseMaterial3D.TEXTURE_FILTER_NEAREST
		occlusion_sprite.billboard = BaseMaterial3D.BILLBOARD_FIXED_Y
		occlusion_sprite.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		occlusion_sprite.layers = 2
		occlusion_sprite.material_override = _occlusion_mat
		if occlusion_sprite.get_parent() != self:
			add_child(occlusion_sprite)

		shadow_caster_sprite.name = "ActorShadowCaster3D"
		shadow_caster_sprite.sprite_frames = frames
		shadow_caster_sprite.pixel_size = pixel_size
		shadow_caster_sprite.scale = actor_scale
		shadow_caster_sprite.centered = false
		shadow_caster_sprite.offset = base_offset
		shadow_caster_sprite.texture_filter = BaseMaterial3D.TEXTURE_FILTER_NEAREST
		shadow_caster_sprite.alpha_cut = SpriteBase3D.ALPHA_CUT_DISCARD
		shadow_caster_sprite.alpha_scissor_threshold = 0.35
		shadow_caster_sprite.billboard = BaseMaterial3D.BILLBOARD_FIXED_Y
		shadow_caster_sprite.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_SHADOWS_ONLY
		if shadow_caster_sprite.get_parent() != self:
			add_child(shadow_caster_sprite)
	else:
		sprite.alpha_cut = SpriteBase3D.ALPHA_CUT_DISCARD
		sprite.alpha_scissor_threshold = 0.35
		sprite.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_ON

	if sprite.get_parent() != self:
		add_child(sprite)

	if not sprite.animation_finished.is_connected(_on_sprite_animation_finished):
		sprite.animation_finished.connect(_on_sprite_animation_finished)
	if not sprite.frame_changed.is_connected(_sync_aux_sprites):
		sprite.frame_changed.connect(_sync_aux_sprites)
	if not sprite.animation_changed.is_connected(_sync_aux_sprites):
		sprite.animation_changed.connect(_sync_aux_sprites)

	_has_dir8_anims = frames.has_animation("walk_nw") and frames.has_animation("walk_se")

	# Grounded dark contact occlusion shadow disc (pooled CylinderMesh + shared StandardMaterial3D)
	shadow_mesh.name = "ContactShadow"
	shadow_mesh.mesh = _get_pooled_shadow_disc(shadow_radius)
	shadow_mesh.material_override = _shared_shadow_mat
	shadow_mesh.position = Vector3(0.0, 0.014, 0.0)
	shadow_mesh.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	if shadow_mesh.get_parent() != self:
		add_child(shadow_mesh)

	if footsteps_enabled and weather_particles_enabled and _get_weather_controller() != null:
		_ensure_weather_particles()
	play_idle("s")
	_sync_aux_sprites()


func _ensure_weather_particles() -> void:
	if _weather_particles_ready or (not footsteps_enabled) or (not weather_particles_enabled):
		return
	if _get_weather_controller() == null:
		return
	_weather_particles_ready = true
	_ensure_particle_templates()
	var psh := _cached_particle_shader

	# 1. Adaptive StrideDust / SnowPowder emitter
	dust_particles = CPUParticles3D.new()
	var dmesh := QuadMesh.new()
	dmesh.size = Vector2(0.18, 0.18)
	if psh != null:
		_dust_mat = ShaderMaterial.new()
		_dust_mat.shader = psh
		_dust_mat.set_shader_parameter("shape_mode", 0)
		_dust_mat.set_shader_parameter("tint_color", Color(0.84, 0.80, 0.72, 0.36))
		_dust_mat.set_shader_parameter("core_color", Color(0.95, 0.92, 0.86, 0.36))
		_dust_mat.set_shader_parameter("emission_boost", 0.85)
		_dust_mat.set_shader_parameter("billboard_mode_flag", 1.0)
		dmesh.material = _dust_mat
	dust_particles.name = "StrideDust"
	dust_particles.mesh = dmesh
	dust_particles.color_ramp = _shared_fade_grad
	dust_particles.emitting = false
	dust_particles.amount = 6
	dust_particles.lifetime = 0.38
	dust_particles.one_shot = false
	dust_particles.direction = Vector3(0.0, 0.6, 0.0)
	dust_particles.spread = 55.0
	dust_particles.initial_velocity_min = 0.35
	dust_particles.initial_velocity_max = 0.80
	dust_particles.scale_amount_min = 0.7
	dust_particles.scale_amount_max = 1.15
	dust_particles.gravity = Vector3(0.0, -0.35, 0.0)
	dust_particles.position = Vector3(0.0, 0.06, 0.0)
	add_child(dust_particles)

	# 2. Puddle Footstep Water-Splash Droplet Crown (bursts on wet/puddle steps!)
	splash_particles = CPUParticles3D.new()
	splash_particles.name = "StrideWaterSplash"
	splash_particles.mesh = _shared_splash_mesh
	splash_particles.color_ramp = _shared_fade_grad
	splash_particles.one_shot = true
	splash_particles.explosiveness = 0.85
	splash_particles.emitting = false
	splash_particles.amount = 10
	splash_particles.lifetime = 0.30
	splash_particles.direction = Vector3(0.0, 1.0, 0.0)
	splash_particles.spread = 58.0
	splash_particles.initial_velocity_min = 1.15
	splash_particles.initial_velocity_max = 2.15
	splash_particles.gravity = Vector3(0.0, -9.8, 0.0)
	splash_particles.position = Vector3(0.0, 0.06, 0.0)
	add_child(splash_particles)

	# 3. Soaked Cloak Hem Dripping Water Droplets (drips downward when wetness > 0.30!)
	wet_drip_particles = CPUParticles3D.new()
	wet_drip_particles.name = "WetCloakDrips"
	wet_drip_particles.mesh = _shared_drip_mesh
	wet_drip_particles.color_ramp = _shared_fade_grad
	wet_drip_particles.emitting = false
	wet_drip_particles.amount = 12
	wet_drip_particles.lifetime = 0.36
	wet_drip_particles.emission_shape = CPUParticles3D.EMISSION_SHAPE_BOX
	wet_drip_particles.emission_box_extents = Vector3(0.20, 0.14, 0.06)
	wet_drip_particles.position = Vector3(0.0, 0.52, 0.04)
	wet_drip_particles.direction = Vector3(0.0, -1.0, 0.0)
	wet_drip_particles.spread = 6.0
	wet_drip_particles.initial_velocity_min = 0.55
	wet_drip_particles.initial_velocity_max = 1.15
	wet_drip_particles.gravity = Vector3(0.0, -8.5, 0.0)
	add_child(wet_drip_particles)

	# 4. Warm Shelter Drying Steam Wisps (rises gently off soaked cloak when stepping under roof shelter!)
	drying_steam_particles = CPUParticles3D.new()
	drying_steam_particles.name = "ShelterDryingSteam"
	drying_steam_particles.mesh = _shared_steam_mesh
	drying_steam_particles.color_ramp = _shared_steam_ramp
	drying_steam_particles.emitting = false
	drying_steam_particles.amount = 5
	drying_steam_particles.lifetime = 0.95
	drying_steam_particles.emission_shape = CPUParticles3D.EMISSION_SHAPE_BOX
	drying_steam_particles.emission_box_extents = Vector3(0.18, 0.12, 0.06)
	drying_steam_particles.position = Vector3(0.0, 0.78, 0.05)
	drying_steam_particles.direction = Vector3(0.0, 1.0, 0.0)
	drying_steam_particles.spread = 22.0
	drying_steam_particles.initial_velocity_min = 0.28
	drying_steam_particles.initial_velocity_max = 0.55
	drying_steam_particles.gravity = Vector3(0.0, 0.15, 0.0)
	add_child(drying_steam_particles)

	# 5. Rhythmic Cold Breath Vapor Puffs (in snow weather!)
	breath_particles = CPUParticles3D.new()
	breath_particles.name = "ColdBreathVapor"
	breath_particles.mesh = _shared_breath_mesh
	breath_particles.color_ramp = _shared_steam_ramp
	breath_particles.one_shot = true
	breath_particles.explosiveness = 0.58
	breath_particles.emitting = false
	breath_particles.amount = 7
	breath_particles.lifetime = 1.25
	breath_particles.position = Vector3(0.14, 1.06, 0.12)
	breath_particles.direction = Vector3(0.45, 0.35, 0.35).normalized()
	breath_particles.spread = 24.0
	breath_particles.initial_velocity_min = 0.26
	breath_particles.initial_velocity_max = 0.54
	breath_particles.gravity = Vector3(0.0, 0.28, 0.0)
	breath_particles.scale_amount_curve = _shared_breath_curve
	add_child(breath_particles)


func set_occlusion_rim_colors(rim_col: Color, fill_col: Color) -> void:
	occlusion_rim_color = rim_col
	occlusion_fill_color = fill_col
	if _occlusion_mat != null:
		_occlusion_mat.set_shader_parameter("rim_color", rim_col)
		_occlusion_mat.set_shader_parameter("fill_color", fill_col)


func _get_weather_controller() -> Node:
	if not is_inside_tree():
		return null
	return get_tree().get_first_node_in_group("hd2d_weather_controllers")


func _dir8_to_vec3(d: String) -> Vector3:
	match d:
		"e": return Vector3(1.0, 0.0, 0.0)
		"w": return Vector3(-1.0, 0.0, 0.0)
		"n": return Vector3(0.0, 0.0, -1.0)
		"ne": return Vector3(0.7, 0.0, -0.7)
		"nw": return Vector3(-0.7, 0.0, -0.7)
		"se": return Vector3(0.7, 0.0, 0.7)
		"sw": return Vector3(-0.7, 0.0, 0.7)
		_: return Vector3(0.25, 0.0, 0.95)


func _process(delta: float) -> void:
	_weather_clock += delta
	_update_weather_interaction(delta)

	if _actor_weather_mat != null:
		_actor_weather_mat.set_shader_parameter("modulate_tint", sprite.modulate)
		_actor_weather_mat.set_shader_parameter("lean_rad", _visual_lean_rad)
	if _occlusion_mat != null:
		_occlusion_mat.set_shader_parameter("lean_rad", _visual_lean_rad)
		occlusion_sprite.position = sprite.position
		occlusion_sprite.rotation = sprite.rotation
		occlusion_sprite.scale = sprite.scale
		occlusion_sprite.flip_h = sprite.flip_h
		shadow_caster_sprite.position = sprite.position
		shadow_caster_sprite.rotation = sprite.rotation
		shadow_caster_sprite.scale = sprite.scale
		shadow_caster_sprite.flip_h = sprite.flip_h
	if sprite.animation != _last_synced_anim or sprite.frame != _last_synced_frame:
		_sync_aux_sprites()


func _update_weather_interaction(delta: float) -> void:
	var wc := _get_weather_controller()
	if wc == null:
		_visual_lean_rad = lerpf(_visual_lean_rad, _stride_lean_rad, minf(1.0, delta * 12.0))
		return

	if footsteps_enabled and weather_particles_enabled and not _weather_particles_ready:
		_ensure_weather_particles()

	var wid := String(wc.get("current_weather"))
	var w_str := float(wc.get("wind_strength"))
	var l_flash := float(wc.get("lightning_flash_strength"))
	is_sheltered = bool(wc.call("is_position_sheltered", global_position)) if wc.has_method("is_position_sheltered") else false

	# Snap initial outdoor state cleanly on first frame after boot so rain/snow scenes start naturally coupled
	if not _weather_initialized:
		_weather_initialized = true
		if not is_sheltered:
			if wid == "rain":
				wetness = 0.88
			elif wid == "storm":
				wetness = 1.0
			elif wid == "snow":
				snow_frost = 0.86
		else:
			wetness = 0.0
			snow_frost = 0.0
		_breath_timer = 0.35 + fposmod(absf(global_position.x * 0.37), 0.75)

	# 1. Wet Clothing & Roof-Shelter Drying Physics
	var is_raining := (wid == "rain" or wid == "storm")
	if is_raining and not is_sheltered:
		var target_w := 1.0 if wid == "storm" else 0.92
		wetness = move_toward(wetness, target_w, delta * (0.48 if wid == "storm" else 0.38))
	else:
		var dry_rate := 0.36 if is_sheltered else (0.45 if wid == "wind" else 0.24)
		wetness = move_toward(wetness, 0.0, delta * dry_rate)
	puddle_splash_wet = move_toward(puddle_splash_wet, 0.0, delta * 0.26)

	if wet_drip_particles != null:
		wet_drip_particles.emitting = (wetness > 0.30 or puddle_splash_wet > 0.35)
	if drying_steam_particles != null:
		drying_steam_particles.emitting = (is_sheltered and wetness > 0.22)

	# 2. Snow Hat/Shoulder Accumulation & Rhythmic Cold Breath Vapor (`哈气`)
	if wid == "snow" and not is_sheltered:
		var target_snow := 0.52 if _is_moving else 0.96
		snow_frost = move_toward(snow_frost, target_snow, delta * 0.36)
	else:
		snow_frost = move_toward(snow_frost, 0.0, delta * (0.50 if is_sheltered else 0.42))

	if wid == "snow" and breath_particles != null:
		_breath_timer -= delta
		if _breath_timer <= 0.0:
			_breath_timer = 1.45 if _is_moving else 1.85
			var fdir := _dir8_to_vec3(_dir8)
			breath_particles.position = Vector3(fdir.x * 0.18, 1.08, maxf(0.12, fdir.z * 0.18))
			breath_particles.direction = Vector3(fdir.x * 0.72 - 0.16, 0.42, maxf(0.24, fdir.z * 0.6)).normalized()
			breath_particles.restart()
			breath_particles.emitting = true

	# 3. Wind-Gust Posture & Cloak Lean (coupled to live gust sway!)
	var wind_lean := 0.0
	if not is_sheltered and w_str > 0.35:
		var sway := float(wc.call("get_wind_sway", _weather_clock, 2.4, global_position.x * 0.35)) if wc.has_method("get_wind_sway") else sin(_weather_clock * 2.2) * w_str
		wind_lean = clampf(-w_str * 0.032 + sway * 0.022, -0.09, 0.05)
	var target_lean := clampf(_stride_lean_rad + wind_lean, -0.11, 0.11)
	_visual_lean_rad = lerpf(_visual_lean_rad, target_lean, minf(1.0, delta * 10.0))

	if _actor_weather_mat != null:
		_actor_weather_mat.set_shader_parameter("wetness", wetness)
		_actor_weather_mat.set_shader_parameter("puddle_splash_wet", puddle_splash_wet)
		_actor_weather_mat.set_shader_parameter("snow_frost", snow_frost)
		_actor_weather_mat.set_shader_parameter("lightning_flash", l_flash)


func _sync_aux_sprites() -> void:
	if sprite.sprite_frames == null:
		return
	var anim := sprite.animation
	var frm := sprite.frame
	_last_synced_anim = anim
	_last_synced_frame = frm
	if _occlusion_mat != null:
		if occlusion_sprite.animation != anim:
			occlusion_sprite.animation = anim
		occlusion_sprite.frame = frm
		if shadow_caster_sprite.animation != anim:
			shadow_caster_sprite.animation = anim
		shadow_caster_sprite.frame = frm

	if sprite.sprite_frames.has_animation(anim) and frm >= 0 and frm < sprite.sprite_frames.get_frame_count(anim):
		var ftex := sprite.sprite_frames.get_frame_texture(anim, frm)
		var tex_to_bind: Texture2D = null
		var bounds := Vector4(0.0, 0.0, 1.0, 1.0)
		if ftex is AtlasTexture:
			var atex := ftex as AtlasTexture
			if atex.atlas != null:
				var asz := atex.atlas.get_size()
				var reg := atex.region
				tex_to_bind = atex.atlas
				bounds = Vector4(
					reg.position.x / maxf(1.0, asz.x),
					reg.position.y / maxf(1.0, asz.y),
					(reg.position.x + reg.size.x) / maxf(1.0, asz.x),
					(reg.position.y + reg.size.y) / maxf(1.0, asz.y)
				)
		elif ftex != null:
			tex_to_bind = ftex

		if tex_to_bind != null:
			if _occlusion_mat != null:
				_occlusion_mat.set_shader_parameter("sprite_tex", tex_to_bind)
				_occlusion_mat.set_shader_parameter("uv_bounds", bounds)
			if _actor_weather_mat != null:
				_actor_weather_mat.set_shader_parameter("sprite_tex", tex_to_bind)
				_actor_weather_mat.set_shader_parameter("uv_bounds", bounds)


static func vector_to_dir8(vec: Vector2) -> String:
	if vec.length_squared() < 0.001:
		return "s"
	var ang := rad_to_deg(atan2(vec.y, vec.x))
	# Screen/world XZ: +X=e, -X=w, +Z=s (toward camera), -Z=n (away)
	if ang >= -22.5 and ang < 22.5:
		return "e"
	elif ang >= 22.5 and ang < 67.5:
		return "se"
	elif ang >= 67.5 and ang < 112.5:
		return "s"
	elif ang >= 112.5 and ang < 157.5:
		return "sw"
	elif ang >= 157.5 or ang < -157.5:
		return "w"
	elif ang >= -157.5 and ang < -112.5:
		return "nw"
	elif ang >= -112.5 and ang < -67.5:
		return "n"
	return "ne"


func update_locomotion(vel_xz: Vector2, delta: float, surface_type: String = "stone") -> void:
	if sprite.sprite_frames == null:
		return
	var wc := _get_weather_controller()
	var w_wet := float(wc.get("weather_wet")) if wc != null else 0.0
	var w_snow := float(wc.get("weather_snow")) if wc != null else 0.0
	var in_puddle := float(wc.call("is_position_in_puddle", global_position)) if (wc != null and wc.has_method("is_position_in_puddle")) else 0.0

	var spd := vel_xz.length()
	if spd > 0.12:
		_is_moving = true
		_active_action_anim = &""
		_action_return_to_idle = false
		_dir8 = vector_to_dir8(vel_xz)
		var anim := ("walk_" + _dir8) if (_has_dir8_anims and sprite.sprite_frames.has_animation("walk_" + _dir8)) else "walk"
		if sprite.animation != StringName(anim) or not sprite.is_playing():
			sprite.play(anim)
		# Kinetic stride lean (applied via synchronized billboard shader lean_rad!) & vertical stride bob
		_stride_phase += delta * 10.5
		_stride_lean_rad = clampf(-vel_xz.x * 0.015, -0.055, 0.055)
		sprite.rotation.z = 0.0
		sprite.position.y = absf(sin(_stride_phase)) * 0.032

		# Adapt stride kick particles to live weather: water splashes in wet/puddles, white powder in snow, tan dust when dry!
		if wc != null and footsteps_enabled and weather_particles_enabled and not _weather_particles_ready:
			_ensure_weather_particles()
		var is_wet_ground := (in_puddle > 0.12) or (w_wet > 0.45 and not is_sheltered)
		var is_snow_ground := (w_snow > 0.38 and not is_sheltered)
		if dust_particles != null:
			if is_wet_ground:
				dust_particles.emitting = false
			else:
				if _dust_mat != null:
					if is_snow_ground:
						_dust_mat.set_shader_parameter("tint_color", Color(0.90, 0.95, 1.0, 0.62))
						_dust_mat.set_shader_parameter("core_color", Color(1.0, 1.0, 1.0, 0.78))
					else:
						_dust_mat.set_shader_parameter("tint_color", Color(0.84, 0.80, 0.72, 0.36))
						_dust_mat.set_shader_parameter("core_color", Color(0.95, 0.92, 0.86, 0.36))
				dust_particles.emitting = true

		_step_timer -= delta
		if _step_timer <= 0.0:
			_step_timer = 0.32
			var eff_surface := surface_type
			if wc != null and wc.has_method("notify_actor_footstep"):
				var w_surf := String(wc.call("notify_actor_footstep", global_position, vel_xz))
				if not w_surf.is_empty():
					eff_surface = w_surf
			if eff_surface == "water" or in_puddle > 0.12 or (w_wet > 0.55 and not is_sheltered):
				puddle_splash_wet = minf(1.0, puddle_splash_wet + (0.36 if in_puddle > 0.12 else 0.14))
				if splash_particles != null:
					splash_particles.restart()
					splash_particles.emitting = true
			if footsteps_enabled:
				footstep_triggered.emit(eff_surface, global_position)
				var am := get_node_or_null("/root/AudioManager") if is_inside_tree() else null
				if am != null and am.has_method("play_footstep"):
					am.play_footstep(eff_surface)
	else:
		if _is_moving:
			_is_moving = false
			play_idle(_dir8)
		_stride_lean_rad = lerpf(_stride_lean_rad, 0.0, minf(1.0, delta * 10.0))
		sprite.rotation.z = 0.0
		sprite.position.y = lerpf(sprite.position.y, 0.0, minf(1.0, delta * 10.0))
		if dust_particles != null:
			dust_particles.emitting = false


func play_idle(dir8: String = "") -> void:
	if not dir8.is_empty():
		_dir8 = dir8
	_action_seq += 1
	_active_action_anim = &""
	_action_return_to_idle = false
	var anim := ("idle_" + _dir8) if (_has_dir8_anims and sprite.sprite_frames != null and sprite.sprite_frames.has_animation("idle_" + _dir8)) else "idle"
	if sprite.sprite_frames != null and sprite.sprite_frames.has_animation(anim):
		if sprite.animation != StringName(anim) or not sprite.is_playing():
			sprite.play(anim)


func play_action(anim_name: String, return_to_idle: bool = true) -> void:
	if sprite.sprite_frames == null or not sprite.sprite_frames.has_animation(anim_name):
		return
	_action_seq += 1
	var target := StringName(anim_name)
	var is_loop := sprite.sprite_frames.get_animation_loop(target)
	if anim_name == "idle" or anim_name.begins_with("idle_") or is_loop:
		_active_action_anim = &""
		_action_return_to_idle = false
	else:
		_active_action_anim = target
		_action_return_to_idle = return_to_idle
	sprite.stop()
	sprite.frame = 0
	sprite.play(target)


func _on_sprite_animation_finished() -> void:
	if _active_action_anim == &"":
		return
	if sprite.animation != _active_action_anim:
		return
	var seq_at_start := _action_seq
	var should_return := _action_return_to_idle
	_active_action_anim = &""
	_action_return_to_idle = false
	if should_return and seq_at_start == _action_seq:
		play_idle(_dir8)


func apply_hit_flash(flash_color: Color = Color(1.0, 0.85, 0.78, 1.0), duration: float = 0.16) -> void:
	if not is_inside_tree():
		sprite.modulate = _base_tint
		return
	if _flash_tween != null and is_instance_valid(_flash_tween):
		_flash_tween.kill()
	sprite.modulate = flash_color
	_flash_tween = create_tween()
	_flash_tween.tween_property(sprite, "modulate", _base_tint, maxf(0.04, duration)).set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_OUT)
