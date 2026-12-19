class_name HD2DAnimatedActor
extends AnimatedSprite3D
## Universal Godot 4.8 HD-2D 8-Direction AnimatedSprite3D Actor Component (LUDUS-HARNESS v6.8)
## Features:
## - Crisp nearest-neighbor shading, Fixed-Y billboarding, bottom-center ground anchoring (y = 0)
## - True 8-directional locomotion (`s/sw/w/nw/n/ne/e/se`) via `update_locomotion(move_xz, is_moving)`
## - Uniform world-height normalization (`target_world_height`) across WebGL2-packed atlases
## - Automatic GPU Depth-Tested Behind-Wall Glowing Outline (`enable_occluded_silhouette()`),
##   synced every frame to the live 8-direction animation frame behind ANY 3D wall/bridge/tree!

const DIR8_NAMES: Array[String] = ["e", "se", "s", "sw", "w", "nw", "n", "ne"]
const OCCLUDE_SHADER_PATH := "res://shaders/occluded_silhouette.gdshader"

var _base_modulate: Color = Color.WHITE
var _pending_oneshot_anim: StringName = &""
var _hit_flash_tween: Tween = null
var current_dir8: String = "s"
var is_8way_capable: bool = false

# Automatic GPU behind-wall silhouette glow overlay (synced to live AtlasTexture frame)
var _silhouette_mesh: MeshInstance3D = null
var _silhouette_mat: ShaderMaterial = null
var _silhouette_enabled: bool = false
var _last_sil_tex_id: int = -1
var _last_walk_frame: int = -1
var _stride_tilt_deg: float = 0.0


func _init() -> void:
	_apply_hd2d_defaults()


func _ready() -> void:
	_apply_hd2d_defaults()
	_detect_8way_capability()
	_sync_bottom_anchor_offset()
	if not animation_finished.is_connected(_on_animation_finished):
		animation_finished.connect(_on_animation_finished)


func _process(delta: float) -> void:
	if _silhouette_enabled:
		_sync_silhouette_frame()
	# HD2D-LOCO-STRIDE-01 (v7.8): Subtle stride-synced contact dust & kinetic lean during horizontal walks
	var anim_s := String(animation)
	var is_walking := anim_s.begins_with("walk") and is_playing()
	var target_tilt := 0.0
	if is_walking:
		var fidx := frame
		if current_dir8 in ["e", "se", "ne"]:
			target_tilt = -2.2 if (fidx % 2 == 0) else -0.6
		elif current_dir8 in ["w", "sw", "nw"]:
			target_tilt = 2.2 if (fidx % 2 == 0) else 0.6
		if fidx != _last_walk_frame:
			_last_walk_frame = fidx
			if fidx == 0 or fidx == 2:
				_spawn_stride_dust(fidx == 0)
	else:
		_last_walk_frame = -1
	_stride_tilt_deg = lerpf(_stride_tilt_deg, target_tilt, clampf(delta * 16.0, 0.0, 1.0))
	rotation_degrees.z = _stride_tilt_deg


func _spawn_stride_dust(is_first_step: bool) -> void:
	if not is_inside_tree() or get_parent() == null:
		return
	var puff := MeshInstance3D.new()
	var sm := CylinderMesh.new()
	sm.top_radius = 0.08
	sm.bottom_radius = 0.09
	sm.height = 0.035
	sm.radial_segments = 6
	puff.mesh = sm
	puff.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	var mat := StandardMaterial3D.new()
	mat.albedo_color = Color(0.84, 0.78, 0.68, 0.42)
	mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	puff.material_override = mat
	var side_off := 0.14 if is_first_step else -0.14
	var trail_x := -0.12 if current_dir8 in ["e", "se", "ne"] else (0.12 if current_dir8 in ["w", "sw", "nw"] else 0.0)
	puff.position = Vector3(trail_x + side_off * 0.35, 0.05, 0.06 if is_first_step else -0.06)
	add_child(puff)
	var tw := create_tween()
	tw.set_parallel(true)
	tw.tween_property(puff, "position", puff.position + Vector3(trail_x * 1.4, 0.14, 0.0), 0.24)
	tw.tween_property(puff, "scale", Vector3(1.85, 1.35, 1.85), 0.24)
	tw.tween_property(mat, "albedo_color:a", 0.0, 0.24)
	tw.chain().tween_callback(puff.queue_free)


func _apply_hd2d_defaults() -> void:
	texture_filter = BaseMaterial3D.TEXTURE_FILTER_NEAREST
	shaded = true
	alpha_cut = SpriteBase3D.ALPHA_CUT_DISCARD
	billboard = BaseMaterial3D.BILLBOARD_FIXED_Y
	double_sided = true
	cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_ON
	centered = true


func _detect_8way_capability() -> void:
	is_8way_capable = (
		sprite_frames != null
		and sprite_frames.has_animation(&"walk_s")
		and sprite_frames.has_animation(&"walk_n")
		and sprite_frames.has_animation(&"walk_w")
		and sprite_frames.has_animation(&"walk_e")
	)


func _sync_bottom_anchor_offset() -> void:
	if sprite_frames == null:
		return
	var frame_h: float = _detect_frame_height()
	if frame_h > 0.0:
		offset = Vector2(0.0, frame_h * 0.5)


func _attach_contact_shadow() -> void:
	## Octopath grounded dark contact occlusion ellipse directly under every actor's boots!
	if get_node_or_null("GroundedContactShadow") != null:
		return
	var sh := MeshInstance3D.new()
	sh.name = "GroundedContactShadow"
	var cm := CylinderMesh.new()
	cm.top_radius = 0.52
	cm.bottom_radius = 0.52
	cm.height = 0.015
	cm.radial_segments = 14
	sh.mesh = cm
	sh.position = Vector3(0.0, 0.015, 0.0)
	sh.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	var mat := StandardMaterial3D.new()
	mat.albedo_color = Color(0.02, 0.03, 0.06, 0.56)
	mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	mat.roughness = 0.98
	mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	sh.material_override = mat
	add_child(sh)


func _detect_frame_height() -> float:
	if sprite_frames == null:
		return 0.0
	var probe_anim: StringName = &"idle_s" if sprite_frames.has_animation(&"idle_s") else &"idle"
	if not sprite_frames.has_animation(probe_anim):
		var names := sprite_frames.get_animation_names()
		if names.is_empty():
			return 0.0
		probe_anim = names[0]
	if sprite_frames.get_frame_count(probe_anim) <= 0:
		return 0.0
	var tex: Texture2D = sprite_frames.get_frame_texture(probe_anim, 0)
	if tex == null:
		return 0.0
	return float(tex.get_height())


static func vector_to_dir8(move_xz: Vector2) -> String:
	## Maps XZ screen-aligned movement vector (x: +East/-West, y: +South/-North) to 8 compass sectors.
	if move_xz.length_squared() < 0.0004:
		return "s"
	var ang := atan2(move_xz.y, move_xz.x)
	var sector := int(round(ang / (PI * 0.25)))
	return DIR8_NAMES[posmod(sector, 8)]


static func create_from_frames(tres_path: String, px_size: float = 0.0096, target_world_height: float = 0.0) -> HD2DAnimatedActor:
	var actor := HD2DAnimatedActor.new()
	actor.pixel_size = px_size
	var loaded := ResourceLoader.load(tres_path)
	var frames := loaded as SpriteFrames
	if frames == null:
		push_warning("HD2DAnimatedActor: failed to load SpriteFrames at %s" % tres_path)
		return actor
	actor.sprite_frames = frames
	actor._apply_hd2d_defaults()
	actor._detect_8way_capability()
	if target_world_height > 0.0:
		var fh := actor._detect_frame_height()
		if fh > 8.0:
			actor.pixel_size = target_world_height / fh
	actor._sync_bottom_anchor_offset()
	actor._attach_contact_shadow()
	if not actor.animation_finished.is_connected(actor._on_animation_finished):
		actor.animation_finished.connect(actor._on_animation_finished)
	if actor.is_8way_capable:
		actor.play_directional("idle", "s", true)
	elif frames.has_animation(&"idle"):
		actor.play_state("idle", true)
	else:
		var names := frames.get_animation_names()
		if not names.is_empty():
			actor.play_state(String(names[0]), true)
	return actor


func enable_occluded_silhouette(rim_color: Color = Color(1.0, 0.82, 0.34, 0.92), outline_px: float = 2.0) -> void:
	## Enables true GPU depth-tested behind-wall glowing outline synced to every live animation frame!
	## On mobile WebGL2 tile GPUs, skip expensive mid-frame hint_depth_texture copy to hold smooth 60 FPS.
	var gs := get_node_or_null("/root/GameState") if is_inside_tree() else null
	if gs != null and bool(gs.get("is_mobile_web")):
		return
	var sh := ResourceLoader.load(OCCLUDE_SHADER_PATH) as Shader
	if sh == null:
		return
	if _silhouette_mesh == null:
		_silhouette_mesh = MeshInstance3D.new()
		_silhouette_mesh.name = "GPUOccludedSilhouette"
		_silhouette_mesh.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		var qm := QuadMesh.new()
		qm.size = Vector2(2.0, 2.2)
		_silhouette_mesh.mesh = qm
		_silhouette_mat = ShaderMaterial.new()
		_silhouette_mat.shader = sh
		_silhouette_mat.render_priority = 6
		_silhouette_mesh.material_override = _silhouette_mat
		add_child(_silhouette_mesh)
	_silhouette_mat.set_shader_parameter("rim_color", rim_color)
	_silhouette_mat.set_shader_parameter("outline_px", outline_px)
	_silhouette_enabled = true
	_last_sil_tex_id = -1
	_sync_silhouette_frame()


func _sync_silhouette_frame() -> void:
	if _silhouette_mesh == null or _silhouette_mat == null or sprite_frames == null:
		return
	if not sprite_frames.has_animation(animation):
		return
	var fc := sprite_frames.get_frame_count(animation)
	if fc <= 0:
		return
	var fidx := clampi(frame, 0, fc - 1)
	var ftex := sprite_frames.get_frame_texture(animation, fidx)
	if ftex == null:
		return
	var tid := ftex.get_instance_id()
	if tid == _last_sil_tex_id:
		_silhouette_mat.set_shader_parameter("flip_x", 1.0 if flip_h else 0.0)
		return
	_last_sil_tex_id = tid

	var world_w := float(ftex.get_width()) * pixel_size
	var world_h := float(ftex.get_height()) * pixel_size
	var qm := _silhouette_mesh.mesh as QuadMesh
	if qm != null:
		qm.size = Vector2(world_w, world_h)
	_silhouette_mesh.position = Vector3(0.0, world_h * 0.5, 0.0)

	if ftex is AtlasTexture:
		var at := ftex as AtlasTexture
		if at.atlas != null:
			var aw := maxf(1.0, float(at.atlas.get_width()))
			var ah := maxf(1.0, float(at.atlas.get_height()))
			var reg := at.region
			_silhouette_mat.set_shader_parameter("sprite_tex", at.atlas)
			_silhouette_mat.set_shader_parameter(
				"atlas_rect",
				Vector4(reg.position.x / aw, reg.position.y / ah, reg.size.x / aw, reg.size.y / ah)
			)
	else:
		_silhouette_mat.set_shader_parameter("sprite_tex", ftex)
		_silhouette_mat.set_shader_parameter("atlas_rect", Vector4(0.0, 0.0, 1.0, 1.0))
	_silhouette_mat.set_shader_parameter("flip_x", 1.0 if flip_h else 0.0)


func set_facing_dir8(dir_name: String, state_base: String = "idle", force_restart: bool = false) -> void:
	var d := dir_name.to_lower()
	if d in DIR8_NAMES:
		current_dir8 = d
	play_directional(state_base, current_dir8, force_restart)


func update_locomotion(move_xz: Vector2, is_moving: bool) -> void:
	## Unified 8-direction locomotion driver: updates facing direction from XZ velocity
	## and seamlessly switches between `walk_<dir8>` and `idle_<dir8>` (with graceful 2-way fallback).
	if move_xz.length_squared() >= 0.0025:
		current_dir8 = vector_to_dir8(move_xz)
	if is_8way_capable:
		flip_h = false
		play_directional("walk" if is_moving else "idle", current_dir8, false)
	else:
		if absf(move_xz.x) > 0.04:
			flip_h = move_xz.x < 0.0
		play_state("walk" if is_moving else "idle", false)


func play_directional(state_base: String, dir_name: String = "", force_restart: bool = false) -> void:
	if sprite_frames == null:
		return
	var d := dir_name.to_lower() if not dir_name.is_empty() else current_dir8
	if d in DIR8_NAMES:
		current_dir8 = d
	var candidate := "%s_%s" % [state_base, current_dir8]
	if sprite_frames.has_animation(StringName(candidate)):
		flip_h = false
		play_state(candidate, force_restart)
		return
	play_state(state_base, force_restart)


func play_state(anim_name: String, force_restart: bool = false) -> void:
	if sprite_frames == null:
		return
	var target := StringName(anim_name)
	if not sprite_frames.has_animation(target):
		if is_8way_capable and (anim_name == "idle" or anim_name == "walk"):
			var dir_target := StringName("%s_%s" % [anim_name, current_dir8])
			if sprite_frames.has_animation(dir_target):
				target = dir_target
		if not sprite_frames.has_animation(target):
			if sprite_frames.has_animation(&"idle_s"):
				target = &"idle_s"
			elif sprite_frames.has_animation(&"idle"):
				target = &"idle"
			else:
				push_warning("HD2DAnimatedActor: animation '%s' not found." % anim_name)
				return
	_pending_oneshot_anim = &""
	if not force_restart and is_playing() and animation == target:
		return
	if force_restart:
		stop()
		animation = target
		frame = 0
		frame_progress = 0.0
	play(target)


func play_oneshot_then_idle(anim_name: String) -> void:
	if sprite_frames == null:
		return
	var target := StringName(anim_name)
	if not sprite_frames.has_animation(target):
		push_warning("HD2DAnimatedActor: oneshot animation '%s' not found." % anim_name)
		return
	if not animation_finished.is_connected(_on_animation_finished):
		animation_finished.connect(_on_animation_finished)
	_pending_oneshot_anim = target
	stop()
	animation = target
	frame = 0
	frame_progress = 0.0
	play(target)


func flash_hit(color: Color = Color(2.5, 2.5, 2.5, 1.0), duration: float = 0.12) -> void:
	if _hit_flash_tween != null and is_instance_valid(_hit_flash_tween):
		_hit_flash_tween.kill()
		_hit_flash_tween = null
	modulate = color
	if not is_inside_tree():
		modulate = _base_modulate
		return
	var safe_dur := maxf(0.02, duration)
	_hit_flash_tween = create_tween()
	_hit_flash_tween.tween_property(self, "modulate", _base_modulate, safe_dur).set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_OUT)


func _on_animation_finished() -> void:
	if _pending_oneshot_anim != &"" and animation == _pending_oneshot_anim:
		_pending_oneshot_anim = &""
		if is_8way_capable:
			play_directional("idle", current_dir8, true)
		elif sprite_frames != null and sprite_frames.has_animation(&"idle"):
			play_state("idle", true)
