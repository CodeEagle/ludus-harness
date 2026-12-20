class_name HD2DSceneHelpers
extends RefCounted
## LUDUS-HARNESS v8.20 Shared Octopath HD-2D PBR Pixel Loader, Persistent Resource Cache, Matte Materials & Volumetric Environment
static var _matte_mat_cache: Dictionary = {}
static var _resource_cache: Dictionary = {}
static var _exists_cache: Dictionary = {}
static var _ground_mat_cache: Dictionary = {}
static var _packs_manifest: Dictionary = {}
static var _packs_manifest_loaded: bool = false
static var _mounted_packs: Dictionary = {}
static var _inflight_packs: Dictionary = {}
static var _prefetch_queue: Array[String] = []
static var _prefetch_running: bool = false


static func _cached_exists(res_path: String) -> bool:
	if res_path.is_empty():
		return false
	if _exists_cache.has(res_path):
		return bool(_exists_cache[res_path])
	var ex := ResourceLoader.exists(res_path)
	_exists_cache[res_path] = ex
	return ex


static func load_cached_resource(res_path: String) -> Resource:
	## Loads a Resource once and pins a strong reference so scene queue_free() never drops
	## and re-uploads WebGL2 GLBs, textures, shaders, or SpriteFrames across transitions.
	if res_path.is_empty():
		return null
	if _resource_cache.has(res_path):
		return _resource_cache[res_path] as Resource
	if not _cached_exists(res_path):
		return null
	var res := ResourceLoader.load(res_path)
	if res != null:
		_resource_cache[res_path] = res
	return res


static func prewarm_resources(res_paths: Array) -> int:
	## Loads and pins a batch of resource paths into the persistent cache, returning newly cached count.
	var added := 0
	for raw_p in res_paths:
		var p := String(raw_p).strip_edges()
		if p.is_empty() or _resource_cache.has(p):
			continue
		if load_cached_resource(p) != null:
			added += 1
	return added


static func is_mobile_runtime(ctx: Node = null) -> bool:
	var gs: Node = null
	if ctx != null and ctx.is_inside_tree():
		gs = ctx.get_node_or_null("/root/GameState")
	else:
		var loop := Engine.get_main_loop()
		if loop is SceneTree:
			gs = (loop as SceneTree).root.get_node_or_null("GameState")
	if gs != null and "is_mobile_web" in gs:
		return bool(gs.get("is_mobile_web"))
	return (
		OS.has_feature("web_android")
		or OS.has_feature("web_ios")
		or OS.has_feature("mobile")
		or OS.has_feature("android")
		or OS.has_feature("ios")
	)


static func is_mobile_web() -> bool:
	return is_mobile_runtime()


static func notify_audio_method(ctx: Node, method_name: String, args: Array = []) -> bool:
	var am: Node = null
	if ctx != null and ctx.is_inside_tree():
		am = ctx.get_node_or_null("/root/AudioManager")
	else:
		var loop := Engine.get_main_loop()
		if loop is SceneTree:
			am = (loop as SceneTree).root.get_node_or_null("AudioManager")
	if am != null and am.has_method(method_name):
		am.callv(method_name, args)
		return true
	return false

static func load_glb_matte(res_path: String, scale_vec: Vector3 = Vector3.ONE) -> Node3D:
	# HD2D-EXPORT-IO-01: Always load via ResourceLoader cache so exported .pck / WebAssembly / Steam builds stay hitch-free!
	var packed := load_cached_resource(res_path) as PackedScene
	if packed == null:
		push_warning("HD2DSceneHelpers: failed to load GLB %s" % res_path)
		return Node3D.new()
	var root := packed.instantiate() as Node3D
	if root == null:
		return Node3D.new()
	root.scale = scale_vec
	enforce_matte_nearest_recursive(root)
	return root


static func enforce_matte_nearest_recursive(node: Node) -> void:
	if node is MeshInstance3D:
		var mi := node as MeshInstance3D
		if mi.mesh != null:
			for s in range(mi.mesh.get_surface_count()):
				var mat := mi.get_active_material(s)
				if mat is StandardMaterial3D:
					var src_rid := mat.get_rid()
					var sm: StandardMaterial3D
					if _matte_mat_cache.has(src_rid):
						sm = _matte_mat_cache[src_rid]
					else:
						sm = (mat as StandardMaterial3D).duplicate() as StandardMaterial3D
						# HD2D-MAT-01b (v7.7): 3D environment meshes MUST use mipmapped anisotropic filtering
						# (NEVER bare TEXTURE_FILTER_NEAREST) to eliminate oblique camera aliasing & shimmering!
						sm.texture_filter = BaseMaterial3D.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS_ANISOTROPIC
						sm.metallic = 0.0
						if sm.roughness_texture == null:
							sm.roughness = maxf(0.92, sm.roughness)
							sm.metallic_specular = 0.04
						else:
							sm.roughness = 1.0
							sm.metallic_specular = 0.14
						if sm.normal_enabled:
							if OS.has_feature("web"):
								sm.normal_enabled = false
							else:
								sm.normal_scale = minf(sm.normal_scale, 0.45)
						var is_cutout := (
							sm.transparency == BaseMaterial3D.TRANSPARENCY_ALPHA
							or sm.transparency == BaseMaterial3D.TRANSPARENCY_ALPHA_SCISSOR
						)
						if is_cutout:
							sm.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA_SCISSOR
							sm.alpha_scissor_threshold = 0.45
							sm.cull_mode = BaseMaterial3D.CULL_DISABLED
						_matte_mat_cache[src_rid] = sm
					mi.set_surface_override_material(s, sm)
	for child in node.get_children():
		enforce_matte_nearest_recursive(child)


static func load_pixel_texture(res_path: String) -> Texture2D:
	var tex := load_cached_resource(res_path) as Texture2D
	if tex == null:
		push_warning("HD2DSceneHelpers: failed to load texture %s" % res_path)
	return tex


static func calc_world_uv_repeat(
	plane_size_m: Vector2,
	tex: Texture2D,
	target_px_per_m: float = 64.0
) -> Vector3:
	## Aligns 3D ground/wall texel density to character sprite texel density (~64 px/m)
	## so oblique diorama stone never exceeds Nyquist frequency!
	var tex_w := float(tex.get_width()) if tex != null and tex.get_width() > 0 else 256.0
	var tex_h := float(tex.get_height()) if tex != null and tex.get_height() > 0 else 256.0
	var rep_x := maxf(0.25, (plane_size_m.x * target_px_per_m) / tex_w)
	var rep_y := maxf(0.25, (plane_size_m.y * target_px_per_m) / tex_h)
	return Vector3(rep_x, rep_y, 1.0)


static func make_matte_ground_material(
	tex_res_path: String,
	uv_repeat: Vector3 = Vector3(12, 12, 1),
	normal_scale: float = 0.35,
	enable_wet_sheen: bool = true
) -> StandardMaterial3D:
	## v8.20 Cached Octopath Anti-Aliased Pixel PBR Material Builder: mipmaps + anisotropy + low-specular caps!
	var is_web := OS.has_feature("web")
	var cache_key := "%s|%.3f|%.3f|%.3f|%d|%d" % [tex_res_path, uv_repeat.x, uv_repeat.y, normal_scale, 1 if enable_wet_sheen else 0, 1 if is_web else 0]
	if _ground_mat_cache.has(cache_key):
		var cached_tpl := _ground_mat_cache[cache_key] as StandardMaterial3D
		if cached_tpl != null:
			return cached_tpl.duplicate() as StandardMaterial3D

	var mat := StandardMaterial3D.new()
	var tex := load_pixel_texture(tex_res_path)
	if tex != null:
		mat.albedo_texture = tex

	var stem := tex_res_path.get_basename()
	var norm_path := stem + "_normal.png"
	if (not is_web) and _cached_exists(norm_path):
		var ntex := load_pixel_texture(norm_path)
		if ntex != null:
			mat.normal_enabled = true
			mat.normal_texture = ntex
			mat.normal_scale = minf(normal_scale, 0.45)

	var rough_path := stem + "_roughness.png"
	if enable_wet_sheen and _cached_exists(rough_path):
		var rtex := load_pixel_texture(rough_path)
		if rtex != null:
			mat.roughness_texture = rtex
			mat.roughness_texture_channel = BaseMaterial3D.TEXTURE_CHANNEL_RED
			mat.roughness = 1.0
			mat.metallic = 0.0
			mat.metallic_specular = 0.14
		else:
			mat.roughness = 0.96
			mat.metallic = 0.0
			mat.metallic_specular = 0.04
	else:
		mat.roughness = 0.96
		mat.metallic = 0.0
		mat.metallic_specular = 0.04

	var ao_path := stem + "_ao.png"
	if _cached_exists(ao_path):
		var aotex := load_pixel_texture(ao_path)
		if aotex != null:
			mat.ao_enabled = true
			mat.ao_texture = aotex
			mat.ao_texture_channel = BaseMaterial3D.TEXTURE_CHANNEL_RED
			mat.ao_light_affect = 0.45

	mat.texture_filter = BaseMaterial3D.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS_ANISOTROPIC
	mat.uv1_scale = uv_repeat
	_ground_mat_cache[cache_key] = mat
	return mat.duplicate() as StandardMaterial3D


static func make_morning_dawn_sky() -> Sky:
	## Moody cinematic blue-hour-to-golden-dawn Sky + ProceduralSkyMaterial.
	## Mirrors the nighttime scene's deep atmospheric contrast so daylight never looks flat or washed out.
	var sky := Sky.new()
	var mat := ProceduralSkyMaterial.new()
	mat.sky_top_color = Color(0.09, 0.16, 0.30)
	mat.sky_horizon_color = Color(0.32, 0.40, 0.54)
	mat.sky_curve = 0.38
	mat.sky_energy_multiplier = 0.72
	mat.ground_horizon_color = Color(0.24, 0.31, 0.42)
	mat.ground_bottom_color = Color(0.10, 0.14, 0.22)
	mat.ground_curve = 0.28
	mat.sun_angle_max = 20.0
	mat.sun_curve = 0.22
	sky.sky_material = mat
	return sky


static func build_hd2d_environment(is_boss_sanctum: bool = false, is_morning_dawn: bool = false) -> WorldEnvironment:
	var we := WorldEnvironment.new()
	var env := Environment.new()
	if is_morning_dawn and not is_boss_sanctum:
		env.background_mode = Environment.BG_SKY
		env.sky = make_morning_dawn_sky()
		env.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
		env.ambient_light_sky_contribution = 0.16
		env.ambient_light_color = Color(0.28, 0.36, 0.50)
		env.ambient_light_energy = 0.40
		env.tonemap_mode = Environment.TONE_MAPPER_ACES
		env.tonemap_exposure = 0.90

		env.adjustment_enabled = true
		env.adjustment_brightness = 1.00
		env.adjustment_contrast = 1.04
		env.adjustment_saturation = 1.06

		if not OS.has_feature("web"):
			env.ssao_enabled = true
			env.ssao_radius = 0.72
			env.ssao_intensity = 0.85
			env.ssao_power = 1.30
			env.volumetric_fog_enabled = true
			env.volumetric_fog_density = 0.012
			env.volumetric_fog_albedo = Color(0.30, 0.38, 0.50)
			env.volumetric_fog_emission = Color(0.03, 0.035, 0.045)
			env.volumetric_fog_anisotropy = 0.58

		env.fog_enabled = true
		env.fog_light_color = Color(0.24, 0.31, 0.43)
		env.fog_density = 0.010
		env.fog_aerial_perspective = 0.22
		env.glow_enabled = true
		env.glow_intensity = 0.48
		env.glow_bloom = 0.16
		env.glow_hdr_threshold = 1.06
		we.environment = env
		return we

	env.background_mode = Environment.BG_COLOR
	env.background_color = Color(0.08, 0.10, 0.14) if not is_boss_sanctum else Color(0.04, 0.065, 0.085)
	env.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	env.ambient_light_color = Color(0.28, 0.32, 0.39) if not is_boss_sanctum else Color(0.19, 0.26, 0.30)
	env.ambient_light_energy = 0.52 if not is_boss_sanctum else 0.46
	env.tonemap_mode = Environment.TONE_MAPPER_ACES
	env.tonemap_exposure = 1.04 if not is_boss_sanctum else 1.00

	# HD2D-LIGHT-HIER-01 (v7.7): Preserve rich sprite crimsons/golds & calm anti-aliased contrast (<=1.00)
	env.adjustment_enabled = true
	env.adjustment_brightness = 1.03
	env.adjustment_contrast = 1.00
	env.adjustment_saturation = 0.92 if not is_boss_sanctum else 0.92

	# Octopath Screen-Space Ambient Occlusion (crisp diorama crevices, zero harsh seam outlining!)
	if not OS.has_feature("web"):
		env.ssao_enabled = true
		env.ssao_radius = 0.72
		env.ssao_intensity = 0.80
		env.ssao_power = 1.25
		env.volumetric_fog_enabled = true
		env.volumetric_fog_density = 0.020 if not is_boss_sanctum else 0.026
		env.volumetric_fog_albedo = Color(0.28, 0.34, 0.42) if not is_boss_sanctum else Color(0.18, 0.34, 0.30)
		env.volumetric_fog_emission = Color(0.05, 0.06, 0.08)
		env.volumetric_fog_anisotropy = 0.55

	# Soft atmospheric depth haze + golden lantern bloom with pale-sprite headroom
	env.fog_enabled = true
	env.fog_light_color = Color(0.16, 0.20, 0.26) if not is_boss_sanctum else Color(0.09, 0.18, 0.20)
	env.fog_density = 0.013 if not is_boss_sanctum else 0.017
	env.glow_enabled = true
	env.glow_intensity = 0.52
	env.glow_bloom = 0.16
	env.glow_hdr_threshold = 1.08
	we.environment = env
	return we


static func spawn_morning_sky_backdrop(
	pos: Vector3 = Vector3(1.5, 0.6, -24.5),
	size_m: Vector2 = Vector2(72.0, 22.0)
) -> MeshInstance3D:
	## Painterly Octopath morning-dawn cumulus sky backdrop behind the pine treeline.
	## Melts into dreamy tilt-shift far-DoF clouds matching rich cerulean sky + bright dawn mist.
	var w := 256
	var h := 128
	var img := Image.create(w, h, false, Image.FORMAT_RGBA8)
	var zenith_col := Color(0.09, 0.15, 0.29)
	var mid_sky_col := Color(0.22, 0.32, 0.49)
	var horizon_col := Color(0.42, 0.47, 0.57)
	var cloud_lit := Color(0.72, 0.68, 0.64)
	var cloud_warm := Color(0.78, 0.62, 0.46)
	var cloud_shad := Color(0.26, 0.34, 0.48)

	# Multi-layered sunlit cumulus cloud puffs across upper-center & horizon band
	var cloud_puffs: Array[Vector4] = [
		Vector4(0.18, 0.54, 0.16, 0.14),
		Vector4(0.32, 0.44, 0.18, 0.16),
		Vector4(0.46, 0.36, 0.20, 0.18),
		Vector4(0.56, 0.48, 0.22, 0.17),
		Vector4(0.70, 0.42, 0.17, 0.15),
		Vector4(0.84, 0.52, 0.18, 0.15),
		Vector4(0.40, 0.26, 0.14, 0.12),
		Vector4(0.64, 0.28, 0.12, 0.10),
		Vector4(0.10, 0.40, 0.13, 0.12),
		Vector4(0.92, 0.38, 0.14, 0.12),
		Vector4(0.26, 0.64, 0.26, 0.16),
		Vector4(0.52, 0.64, 0.28, 0.16),
		Vector4(0.78, 0.64, 0.26, 0.16),
	]

	for y in range(h):
		var v := float(y) / float(h - 1) # 0 = top, 1 = bottom
		var base_sky := zenith_col.lerp(mid_sky_col, smoothstep(0.0, 0.48, v))
		base_sky = base_sky.lerp(horizon_col, smoothstep(0.42, 0.92, v))
		for x in range(w):
			var u := float(x) / float(w - 1)
			var wisp := (
				sin(u * 13.5 + v * 4.2) * 0.35
				+ cos(u * 23.0 - v * 9.5) * 0.25
				+ sin(u * 39.0 + v * 17.0) * 0.15
			)
			var density := 0.0
			for puff: Vector4 in cloud_puffs:
				var dx: float = (u - puff.x) / puff.z
				var dy: float = (v - puff.y) / puff.w
				var d2: float = dx * dx + dy * dy
				if d2 < 2.2:
					density += exp(-d2 * 1.95) * (0.86 + 0.18 * wisp)
			var cloud_mask := clampf(smoothstep(0.32, 1.08, density), 0.0, 1.0)
			var top_lit := clampf(1.0 - smoothstep(0.20, 0.78, v) * 0.45 + wisp * 0.12, 0.0, 1.0)
			var c_col := cloud_shad.lerp(cloud_lit, top_lit)
			c_col = c_col.lerp(cloud_warm, smoothstep(0.50, 0.90, v) * 0.35)
			var final_col := base_sky.lerp(c_col, cloud_mask * 0.88)
			# Gentle dawn mist lift along lower horizon band behind treeline
			final_col = final_col.lerp(horizon_col, smoothstep(0.68, 0.98, v) * 0.42)
			img.set_pixel(x, y, Color(final_col.r, final_col.g, final_col.b, 1.0))

	var tex := ImageTexture.create_from_image(img)
	var mi := MeshInstance3D.new()
	mi.name = "OctopathMorningSkyBackdrop"
	var qm := QuadMesh.new()
	qm.size = size_m
	mi.mesh = qm
	mi.position = pos
	mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	var mat := StandardMaterial3D.new()
	mat.albedo_texture = tex
	mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	mat.texture_filter = BaseMaterial3D.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS_ANISOTROPIC
	mat.roughness = 0.98
	mat.metallic = 0.0
	mat.disable_fog = true
	mi.material_override = mat
	return mi


static func spawn_volumetric_beam(
	pos: Vector3,
	beam_color: Color = Color(1.0, 0.72, 0.36, 0.14),
	top_radius: float = 0.35,
	bottom_radius: float = 2.6,
	height_m: float = 6.2,
	tilt_deg: Vector3 = Vector3(12.0, 0.0, -18.0)
) -> MeshInstance3D:
	## Spawns an Octopath-style additive volumetric light shaft (works on both Metal 4.0 and WebGL2!).
	var mi := MeshInstance3D.new()
	var cm := CylinderMesh.new()
	cm.top_radius = top_radius
	cm.bottom_radius = bottom_radius
	cm.height = height_m
	cm.radial_segments = 12
	cm.cap_top = false
	cm.cap_bottom = false
	mi.mesh = cm
	mi.position = pos
	mi.rotation_degrees = tilt_deg
	mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	var sh := load_cached_resource("res://shaders/volumetric_light_beam.gdshader") as Shader
	if sh != null:
		var sm := ShaderMaterial.new()
		sm.shader = sh
		sm.set_shader_parameter("beam_color", beam_color)
		mi.material_override = sm
	return mi


static func spawn_horizon_backdrop(
	tex_res_path: String = "res://assets/textures/hd2d/bg_night_horizon.png",
	pos: Vector3 = Vector3(0.0, 7.6, -24.5),
	size_m: Vector2 = Vector2(46.0, 26.0)
) -> MeshInstance3D:
	## Distant misty mountain & moonlit pagoda panorama anchoring the upper diorama horizon.
	var mi := MeshInstance3D.new()
	mi.name = "OctopathHorizonPanorama"
	var qm := QuadMesh.new()
	qm.size = size_m
	mi.mesh = qm
	mi.position = pos
	mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	var mat := StandardMaterial3D.new()
	var tex := load_pixel_texture(tex_res_path)
	if tex != null:
		mat.albedo_texture = tex
	mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	mat.texture_filter = BaseMaterial3D.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS_ANISOTROPIC
	mat.disable_fog = true
	mi.material_override = mat
	return mi


static func make_pixel_sprite3d(tex_res_path: String, pixel_size: float = 0.0155) -> Sprite3D:
	var sp := Sprite3D.new()
	var tex := load_pixel_texture(tex_res_path)
	if tex != null:
		sp.texture = tex
	sp.pixel_size = pixel_size
	sp.centered = false
	sp.offset = Vector2(-64, 0)
	if tex != null:
		sp.offset = Vector2(-tex.get_width() * 0.5, 0)
	sp.texture_filter = BaseMaterial3D.TEXTURE_FILTER_NEAREST
	sp.alpha_cut = SpriteBase3D.ALPHA_CUT_DISCARD
	sp.shaded = true
	sp.double_sided = true
	sp.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_ON
	return sp


static func sample_bridge_surface_y(dist_along: float, bridge_scale: float = 1.16) -> float:
	## Exact mathematical match to Blender `hd2d_stone_bridge.glb` top deck surface (0.00m foot-sink error!):
	## Local half-span = 3.60m, top_y(x) = scale * (0.02 + 0.60 * cos((|x| / (3.60 * scale)) * PI/2)^2).
	var half_span := 3.60 * bridge_scale
	var d := absf(dist_along)
	if d >= half_span:
		return 0.0
	var t := clampf(d / half_span, 0.0, 1.0)
	var c := cos(t * PI * 0.5)
	return bridge_scale * (0.02 + 0.60 * c * c)


static func make_warm_lantern_light(
	pos: Vector3,
	color: Color = Color(1.0, 0.72, 0.34),
	energy: float = 3.0,
	range_m: float = 8.4,
	cast_shadows: bool = false
) -> OmniLight3D:
	var l := OmniLight3D.new()
	l.position = pos
	l.light_color = color
	l.light_energy = energy
	l.omni_range = range_m
	l.omni_attenuation = 1.45
	l.shadow_enabled = cast_shadows and (not OS.has_feature("web")) and (not is_mobile_web())
	if l.shadow_enabled:
		l.shadow_blur = 2.0
	l.light_volumetric_fog_energy = 1.65
	return l


static func ensure_stevens_audio_buses() -> Dictionary:
	## Stevens & Marks Universal Audio Bus Topology:
	## Idempotently ensures "BGM" bus (with AudioEffectEQ6 for 1-3.2kHz midrange carve) and
	## "SFX" bus (with AudioEffectLimiter at -0.3 dB ceiling to prevent digital clipping).
	var bgm_idx := AudioServer.get_bus_index("BGM")
	if bgm_idx == -1:
		bgm_idx = AudioServer.bus_count
		AudioServer.add_bus(bgm_idx)
		AudioServer.set_bus_name(bgm_idx, "BGM")
		AudioServer.set_bus_send(bgm_idx, "Master")

	var bgm_eq_idx := -1
	for i in range(AudioServer.get_bus_effect_count(bgm_idx)):
		var eff := AudioServer.get_bus_effect(bgm_idx, i)
		if eff is AudioEffectEQ6 or eff is AudioEffectFilter:
			bgm_eq_idx = i
			break
	if bgm_eq_idx == -1:
		var eq := AudioEffectEQ6.new()
		AudioServer.add_bus_effect(bgm_idx, eq)
		bgm_eq_idx = AudioServer.get_bus_effect_count(bgm_idx) - 1

	var sfx_idx := AudioServer.get_bus_index("SFX")
	if sfx_idx == -1:
		sfx_idx = AudioServer.bus_count
		AudioServer.add_bus(sfx_idx)
		AudioServer.set_bus_name(sfx_idx, "SFX")
		AudioServer.set_bus_send(sfx_idx, "Master")

	var sfx_lim_idx := -1
	for j in range(AudioServer.get_bus_effect_count(sfx_idx)):
		var seff := AudioServer.get_bus_effect(sfx_idx, j)
		if seff is AudioEffectLimiter:
			sfx_lim_idx = j
			break
	if sfx_lim_idx == -1:
		var lim := AudioEffectLimiter.new()
		lim.ceiling_db = -0.3
		AudioServer.add_bus_effect(sfx_idx, lim)
		sfx_lim_idx = AudioServer.get_bus_effect_count(sfx_idx) - 1
	else:
		var existing_lim := AudioServer.get_bus_effect(sfx_idx, sfx_lim_idx) as AudioEffectLimiter
		if existing_lim != null:
			existing_lim.ceiling_db = -0.3

	return {
		"bgm_bus_idx": bgm_idx,
		"sfx_bus_idx": sfx_idx,
		"bgm_eq_effect_idx": bgm_eq_idx,
		"sfx_limiter_effect_idx": sfx_lim_idx,
		"limiter_ceiling_db": -0.3,
	}


static func set_bgm_midrange_carve(active: bool, carve_db: float = -8.0) -> void:
	## Adjusts BGM bus AudioEffectEQ6 midrange bands (band 3 = 1000 Hz, band 4 = 3200 Hz)
	## so combat SFX & dialogue cut cleanly through music without volume-pumping mud.
	var info := ensure_stevens_audio_buses()
	var bgm_idx := int(info.get("bgm_bus_idx", -1))
	var eq_idx := int(info.get("bgm_eq_effect_idx", -1))
	if bgm_idx < 0 or eq_idx < 0:
		return
	var eff := AudioServer.get_bus_effect(bgm_idx, eq_idx)
	if eff is AudioEffectEQ6:
		var eq := eff as AudioEffectEQ6
		var target_db := clampf(carve_db, -14.0, 0.0) if active else 0.0
		eq.set_band_gain_db(3, target_db)        # 1000 Hz core vocal/impact band
		eq.set_band_gain_db(4, target_db * 0.75) # 3200 Hz presence band


static func pick_combinatorial_footstep(prev_combo: int, heel_count: int = 4, toe_count: int = 4) -> Dictionary:
	## Stevens Anti-FRM Combinatorial Footstep Picker (default 4 Heel x 4 Toe = 16 >= 12 combos):
	## Guarantees zero consecutive identical heel*toe combinations and returns realistic 18-26ms toe offset.
	var h_cnt := maxi(1, heel_count)
	var t_cnt := maxi(1, toe_count)
	var cardinality := h_cnt * t_cnt
	var combo_id := randi() % cardinality
	if cardinality > 1 and combo_id == prev_combo:
		combo_id = (combo_id + 1 + (randi() % (cardinality - 1))) % cardinality
	var heel_idx := floori(float(combo_id) / float(t_cnt))
	var toe_idx := combo_id % t_cnt
	return {
		"combo_id": combo_id,
		"heel_idx": heel_idx,
		"toe_idx": toe_idx,
		"toe_delay_sec": randf_range(0.018, 0.026),
		"cardinality": cardinality,
	}


static func get_packs_manifest() -> Dictionary:
	## Loads `res://packs_manifest.json` once for on-demand modular `.pck` streaming (WebGL2).
	if _packs_manifest_loaded:
		return _packs_manifest
	_packs_manifest_loaded = true
	var mpath := "res://packs_manifest.json"
	if FileAccess.file_exists(mpath):
		var raw := FileAccess.get_file_as_string(mpath)
		var parsed: Variant = JSON.parse_string(raw)
		if parsed is Dictionary:
			_packs_manifest = parsed as Dictionary
	return _packs_manifest


static func get_packs_for_resources(res_paths: Array) -> Array[String]:
	## Maps a list of `res://...` paths to their owning modular `.pck` pack IDs via `packs_manifest.json`.
	var out: Array[String] = []
	var manifest := get_packs_manifest()
	var a2p_raw: Variant = manifest.get("asset_to_pack", {})
	if not (a2p_raw is Dictionary):
		return out
	var a2p: Dictionary = a2p_raw as Dictionary
	for raw_p in res_paths:
		var rp := String(raw_p).strip_edges()
		if rp.is_empty():
			continue
		if a2p.has(rp):
			var pid := String(a2p[rp])
			if not pid.is_empty() and not out.has(pid):
				out.append(pid)
	return out


static func is_pack_ready(pack_id: String) -> bool:
	## Returns true immediately on desktop/headless, or when the pack is already mounted/unsplit.
	if pack_id.is_empty():
		return true
	if not OS.has_feature("web"):
		return true
	if bool(_mounted_packs.get(pack_id, false)):
		return true
	var manifest := get_packs_manifest()
	var packs_raw: Variant = manifest.get("packs", {})
	if not (packs_raw is Dictionary):
		return true
	var packs: Dictionary = packs_raw as Dictionary
	if not packs.has(pack_id):
		return true
	var pinfo: Dictionary = packs[pack_id] as Dictionary
	var sentinel := String(pinfo.get("sentinel", ""))
	if not sentinel.is_empty() and ResourceLoader.exists(sentinel):
		_mounted_packs[pack_id] = true
		return true
	return false


static func are_packs_ready(pack_ids: Array) -> bool:
	for raw_pid in pack_ids:
		if not is_pack_ready(String(raw_pid)):
			return false
	return true


static func _get_web_base_url() -> String:
	if OS.has_feature("web") and ClassDB.class_exists("JavaScriptBridge"):
		var raw: Variant = JavaScriptBridge.eval("new URL('.', window.location.href).href", true)
		if raw != null:
			var s := String(raw)
			if not s.is_empty():
				return s if s.ends_with("/") else (s + "/")
	return ""


static func _prune_stale_pack_caches(pack_id: String, keep_filename: String) -> void:
	var d := DirAccess.open("user://ludus_packs")
	if d == null:
		return
	var prefix := pack_id + "_"
	d.list_dir_begin()
	var fname := d.get_next()
	while not fname.is_empty():
		if not d.current_is_dir() and fname.begins_with(prefix) and fname.ends_with(".pck") and fname != keep_filename:
			d.remove(fname)
		fname = d.get_next()
	d.list_dir_end()


static func _download_and_mount_single_pack(
	host: Node,
	pid: String,
	on_progress: Callable,
	pack_idx: int,
	total_packs: int
) -> bool:
	if is_pack_ready(pid):
		return true
	if host == null or not is_instance_valid(host) or not host.is_inside_tree():
		return false

	var manifest := get_packs_manifest()
	var packs: Dictionary = manifest.get("packs", {}) as Dictionary
	var pinfo: Dictionary = packs.get(pid, {}) as Dictionary
	var rel_url := String(pinfo.get("url", "packs/" + pid + ".pck"))
	var expected_bytes := int(pinfo.get("bytes", 0))
	var sha16 := String(pinfo.get("sha16", "v1"))

	# Join an existing in-flight download (e.g. background prefetch) seamlessly at its live progress!
	if _inflight_packs.has(pid):
		var existing: Dictionary = _inflight_packs[pid] as Dictionary
		while not bool(existing.get("done", false)) and is_instance_valid(host) and host.is_inside_tree():
			if on_progress.is_valid():
				on_progress.call(pid, int(existing.get("cur_bytes", 0)), int(existing.get("tot_bytes", expected_bytes)), pack_idx, total_packs)
			await host.get_tree().process_frame
		if is_pack_ready(pid) or bool(existing.get("ok", false)):
			if on_progress.is_valid():
				on_progress.call(pid, expected_bytes, expected_bytes, pack_idx, total_packs)
			return true
		return false

	DirAccess.make_dir_recursive_absolute("user://ludus_packs")
	var cache_name := "%s_%s.pck" % [pid, sha16]
	var cache_path := "user://ludus_packs/" + cache_name
	_prune_stale_pack_caches(pid, cache_name)

	var inflight := {"done": false, "ok": false, "cur_bytes": 0, "tot_bytes": expected_bytes}
	_inflight_packs[pid] = inflight

	var cached_ok := false
	if FileAccess.file_exists(cache_path):
		var fa := FileAccess.open(cache_path, FileAccess.READ)
		if fa != null:
			var flen := int(fa.get_length())
			fa.close()
			if flen > 0 and (expected_bytes <= 0 or flen == expected_bytes):
				cached_ok = true

	if not cached_ok:
		var base_url := _get_web_base_url()
		var versioned_rel := rel_url
		if not sha16.is_empty() and not versioned_rel.contains("?"):
			versioned_rel = "%s?v=%s" % [versioned_rel, sha16]
		var full_url := versioned_rel if versioned_rel.begins_with("http") else (base_url + versioned_rel)
		var dl_ok := false
		for _attempt in range(2):
			if not is_instance_valid(host) or not host.is_inside_tree():
				break
			var req := HTTPRequest.new()
			req.use_threads = false
			req.download_file = cache_path
			# Disable total-duration timeout (which kills active multi-MB downloads on slow links);
			# rely on the progress-aware idle stall watchdog below instead!
			req.timeout = 0.0
			host.add_child(req)
			var state := {"done": false, "result": -1, "code": 0}
			req.request_completed.connect(func(res_i: int, code_i: int, _hdrs: PackedStringArray, _body: PackedByteArray) -> void:
				state["done"] = true
				state["result"] = res_i
				state["code"] = code_i
			)
			var err := req.request(full_url)
			if err == OK:
				var last_bytes: int = -1
				var stall_sec: float = 0.0
				while not bool(state["done"]) and is_instance_valid(host) and host.is_inside_tree():
					var cur_b := int(req.get_downloaded_bytes())
					var tot_b := maxi(expected_bytes, int(req.get_body_size()))
					inflight["cur_bytes"] = cur_b
					inflight["tot_bytes"] = tot_b
					if cur_b != last_bytes:
						last_bytes = cur_b
						stall_sec = 0.0
					else:
						stall_sec += maxf(0.001, host.get_process_delta_time())
						if stall_sec >= 25.0:
							req.cancel_request()
							state["done"] = true
							state["result"] = HTTPRequest.RESULT_TIMEOUT
							break
					if on_progress.is_valid():
						on_progress.call(pid, cur_b, tot_b, pack_idx, total_packs)
					await host.get_tree().process_frame
			req.queue_free()
			if int(state["result"]) == HTTPRequest.RESULT_SUCCESS and int(state["code"]) >= 200 and int(state["code"]) < 300 and FileAccess.file_exists(cache_path):
				dl_ok = true
				break
			if FileAccess.file_exists(cache_path):
				DirAccess.remove_absolute(ProjectSettings.globalize_path(cache_path))
		if not dl_ok:
			push_warning("HD2DSceneHelpers: failed to download resource pack '%s' from %s" % [pid, full_url])
			inflight["ok"] = false
			inflight["done"] = true
			_inflight_packs.erase(pid)
			return false

	if on_progress.is_valid():
		on_progress.call(pid, expected_bytes, expected_bytes, pack_idx, total_packs)
	var mount_ok := ProjectSettings.load_resource_pack(cache_path, false)
	_exists_cache.clear()
	if not mount_ok:
		push_warning("HD2DSceneHelpers: failed to mount resource pack '%s'" % cache_path)
		if FileAccess.file_exists(cache_path):
			DirAccess.remove_absolute(ProjectSettings.globalize_path(cache_path))
		inflight["ok"] = false
		inflight["done"] = true
		_inflight_packs.erase(pid)
		return false

	_mounted_packs[pid] = true
	inflight["cur_bytes"] = expected_bytes
	inflight["tot_bytes"] = expected_bytes
	inflight["ok"] = true
	inflight["done"] = true
	_inflight_packs.erase(pid)
	return true


static func ensure_packs_loaded(host: Node, pack_ids: Array, on_progress: Callable = Callable()) -> bool:
	## Downloads (with `user://ludus_packs/` hash caching, idle-stall watchdog & in-flight dedupe)
	## and mounts any unmounted Web `.pck` packs. No-op instant true on desktop/headless or when mounted.
	var pending: Array[String] = []
	for raw_pid in pack_ids:
		var pid := String(raw_pid).strip_edges()
		if not pid.is_empty() and not pending.has(pid) and not is_pack_ready(pid):
			pending.append(pid)
	if pending.is_empty():
		return true
	if host == null or not host.is_inside_tree():
		return false

	var total_packs := pending.size()
	for idx in range(total_packs):
		var ok := await _download_and_mount_single_pack(host, pending[idx], on_progress, idx + 1, total_packs)
		if not ok:
			return false
	return true


static func prefetch_packs_in_background(host: Node, pack_ids: Array) -> void:
	## Silently streams upcoming Web `.pck` packs in the background (1 pack at a time, zero modal UI).
	## Foreground `ensure_packs_loaded()` calls seamlessly join any in-flight prefetch at live progress.
	if not OS.has_feature("web"):
		return
	if host == null or not is_instance_valid(host) or not host.is_inside_tree():
		return
	var manifest := get_packs_manifest()
	var packs_raw: Variant = manifest.get("packs", {})
	if not (packs_raw is Dictionary):
		return
	var packs: Dictionary = packs_raw as Dictionary
	for raw_pid in pack_ids:
		var pid := String(raw_pid).strip_edges()
		if pid.is_empty() or not packs.has(pid):
			continue
		if is_pack_ready(pid) or _inflight_packs.has(pid) or _prefetch_queue.has(pid):
			continue
		_prefetch_queue.append(pid)
	if _prefetch_running or _prefetch_queue.is_empty():
		return
	_drain_prefetch_queue(host)


static func _drain_prefetch_queue(host: Node) -> void:
	_prefetch_running = true
	while not _prefetch_queue.is_empty() and is_instance_valid(host) and host.is_inside_tree():
		var next_pid: String = String(_prefetch_queue.pop_front())
		if not is_pack_ready(next_pid):
			await _download_and_mount_single_pack(host, next_pid, Callable(), 1, 1)
		if is_instance_valid(host) and host.is_inside_tree():
			await host.get_tree().process_frame
			await host.get_tree().process_frame
	_prefetch_running = false


static func notify_web_first_frame_ready() -> void:
	## Dismisses the HTML loading overlay once Godot has drawn its first UI frame (prevents black flash).
	if OS.has_feature("web") and ClassDB.class_exists("JavaScriptBridge"):
		JavaScriptBridge.eval("if(window.__ludusNotifyFirstFrame){window.__ludusNotifyFirstFrame();}", true)
