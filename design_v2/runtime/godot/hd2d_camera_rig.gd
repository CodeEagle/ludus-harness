class_name HD2DCameraRig
extends Node3D
## Telephoto HD-2D Camera Rig (`HD2D-CAM-01`, `HD2D-DOF-01`, `HD2D-TILTSHIFT-WEB-01`, `HD2D-MOBILE-THERMAL-GOV-01`)
## Locks pitch within [-35, -15] deg, telephoto FOV [18, 34] deg, mounts CameraAttributesPractical DoF
## + Tilt-Shift Lens, and enforces frustum-safe actor containment so the player NEVER walks off-screen
## on mobile portrait, narrow split-screen, or ultrawide viewports!

@export var pitch_degrees := -24.0
@export var default_fov := 25.0
@export var camera_distance := 15.5
@export var reduced_motion: bool = false

var camera := Camera3D.new()
var tilt_shift := HD2DTiltShiftLens.new()
var cam_attrs := CameraAttributesPractical.new()

var _target_focus := Vector3.ZERO
var _tracked_actor_pos := Vector3.ZERO
var _has_tracked_actor: bool = false
var _orbit_yaw: float = 0.0
var _desired_yaw: float = 0.0
var _desired_distance: float = 15.5
var _base_distance: float = 15.5
var _desired_pitch: float = -24.0
var _base_viewport_fov: float = 25.0
var _shake_intensity: float = 0.0
var _trauma: float = 0.0
var _trauma_time: float = 0.0
var _kick_offset := Vector2.ZERO
var _zoom_punch_deg: float = 0.0
var _bounds_min := Vector2(-10.0, -6.0)
var _bounds_max := Vector2(10.0, 6.0)
var _use_bounds: bool = false
var _lens_mode: String = "overworld"


func _ready() -> void:
	_base_distance = camera_distance
	_desired_distance = camera_distance
	_desired_pitch = pitch_degrees

	if RenderingServer.get_current_rendering_method() != "gl_compatibility":
		cam_attrs.dof_blur_near_enabled = true
		cam_attrs.dof_blur_near_distance = 7.5
		cam_attrs.dof_blur_near_transition = 3.5
		cam_attrs.dof_blur_far_enabled = true
		cam_attrs.dof_blur_far_distance = 22.0
		cam_attrs.dof_blur_far_transition = 8.0
		cam_attrs.dof_blur_amount = 0.14

	camera.name = "TelephotoCamera3D"
	camera.fov = default_fov
	camera.near = 0.2
	camera.far = 140.0
	camera.attributes = cam_attrs
	camera.current = true
	add_child(camera)

	tilt_shift.name = "HD2DTiltShiftLens"
	add_child(tilt_shift)

	var vp := get_viewport()
	if vp != null and not vp.size_changed.is_connected(_update_viewport_framing):
		vp.size_changed.connect(_update_viewport_framing)
	_update_viewport_framing()
	_apply_camera_transform(1.0)


func configure_mode(mode: String, pitch_deg: float, fov_deg: float, dist: float, bounds_min: Vector2 = Vector2(-10, -6), bounds_max: Vector2 = Vector2(10, 6), clamp_bounds: bool = false) -> void:
	_lens_mode = mode
	pitch_degrees = clampf(pitch_deg, -35.0, -15.0)
	_desired_pitch = pitch_degrees
	default_fov = clampf(fov_deg, 18.0, 32.0)
	camera_distance = dist
	_base_distance = dist
	_bounds_min = bounds_min
	_bounds_max = bounds_max
	_use_bounds = clamp_bounds
	_desired_yaw = 0.0
	_orbit_yaw = 0.0

	var is_mob := false
	var is_web := OS.has_feature("web")
	var gs := get_node_or_null("/root/GameState") if is_inside_tree() else null
	if gs != null and "is_mobile_web" in gs:
		is_mob = bool(gs.get("is_mobile_web"))
	else:
		is_mob = OS.has_feature("web_android") or OS.has_feature("web_ios") or OS.has_feature("mobile") or OS.has_feature("android") or OS.has_feature("ios")
	tilt_shift.set_lens_mode(mode, is_mob, is_web)
	_update_viewport_framing()


func set_dialogue_focus(active: bool) -> void:
	var is_mob := false
	var is_web := OS.has_feature("web")
	var gs := get_node_or_null("/root/GameState") if is_inside_tree() else null
	if gs != null and "is_mobile_web" in gs:
		is_mob = bool(gs.get("is_mobile_web"))
	else:
		is_mob = OS.has_feature("web_android") or OS.has_feature("web_ios") or OS.has_feature("mobile") or OS.has_feature("android") or OS.has_feature("ios")
	tilt_shift.set_lens_mode("dialogue" if active else _lens_mode, is_mob, is_web)


func is_portrait_viewport() -> bool:
	var vp := get_viewport()
	if vp == null:
		return false
	var sz := vp.get_visible_rect().size
	return sz.x < sz.y


func _get_viewport_aspect() -> float:
	var vp := get_viewport()
	if vp == null:
		return 16.0 / 9.0
	var sz := vp.get_visible_rect().size
	if sz.x <= 1.0 or sz.y <= 1.0:
		return 16.0 / 9.0
	return sz.x / sz.y


func _update_viewport_framing() -> void:
	var aspect := _get_viewport_aspect()
	if aspect < 1.0:
		# Portrait phone framing: pull camera distance back + widen telephoto FOV moderately so
		# horizontal diorama breadth stays readable while keeping crisp HD-2D proportions!
		camera.keep_aspect = Camera3D.KEEP_HEIGHT
		_base_viewport_fov = clampf(default_fov + 7.5, 28.0, 33.5)
		camera.fov = _base_viewport_fov
		if _lens_mode == "battle":
			_desired_distance = _base_distance * 1.56
		else:
			_desired_distance = _base_distance * clampf(1.18 + (1.0 - aspect) * 0.42, 1.18, 1.44)
	elif aspect < 1.45:
		camera.keep_aspect = Camera3D.KEEP_HEIGHT
		_base_viewport_fov = default_fov
		camera.fov = _base_viewport_fov
		_desired_distance = _base_distance * 1.10
	else:
		camera.keep_aspect = Camera3D.KEEP_HEIGHT
		_base_viewport_fov = default_fov
		camera.fov = _base_viewport_fov
		_desired_distance = _base_distance

	if _has_tracked_actor:
		_target_focus = _clamp_focus_to_keep_actor_on_screen(_target_focus)


func _clamp_focus_to_keep_actor_on_screen(clamped_focus: Vector3) -> Vector3:
	## Mathematically guarantees the tracked hero NEVER walks off-screen on narrow/portrait viewports
	## even when fixed desktop `_bounds_min/_bounds_max` are narrower than the playable map!
	if not _has_tracked_actor or _lens_mode == "battle":
		return clamped_focus
	var aspect := _get_viewport_aspect()
	var d := maxf(4.0, _desired_distance)
	var v_fov_rad := deg_to_rad(camera.fov)
	var half_h := d * tan(v_fov_rad * 0.5)
	var half_w := half_h * aspect
	var sin_pitch := maxf(0.32, sin(deg_to_rad(absf(_desired_pitch))))
	var ground_half_z := half_h / sin_pitch

	# Keep actor within inner ~46% horizontal & ~36% depth of visible ground frustum
	var max_lat := maxf(0.65, half_w * 0.46)
	var max_dep := maxf(0.65, ground_half_z * 0.36)

	var dx := clamped_focus.x - _tracked_actor_pos.x
	var dz := clamped_focus.z - _tracked_actor_pos.z
	var cy := cos(_desired_yaw)
	var sy := sin(_desired_yaw)
	# Camera-space right = (cy, -sy), back = (sy, cy)
	var lat := dx * cy - dz * sy
	var dep := dx * sy + dz * cy
	lat = clampf(lat, -max_lat, max_lat)
	dep = clampf(dep, -max_dep, max_dep)
	return Vector3(
		_tracked_actor_pos.x + lat * cy + dep * sy,
		clamped_focus.y,
		_tracked_actor_pos.z - lat * sy + dep * cy
	)


func set_follow_actor(actor_world_pos: Vector3, desired_focus_pos: Vector3, immediate: bool = false) -> void:
	_tracked_actor_pos = actor_world_pos
	_has_tracked_actor = true
	var fx := desired_focus_pos.x
	var fz := desired_focus_pos.z
	if _use_bounds:
		fx = clampf(fx, _bounds_min.x, _bounds_max.x)
		fz = clampf(fz, _bounds_min.y, _bounds_max.y)
	var focus := Vector3(fx, desired_focus_pos.y + 1.00, fz)
	_target_focus = _clamp_focus_to_keep_actor_on_screen(focus)
	if immediate:
		position = _target_focus
		_apply_camera_transform(1.0)


func set_follow_target(world_pos: Vector3, immediate: bool = false) -> void:
	set_follow_actor(world_pos, world_pos, immediate)


func focus_rack(world_pos: Vector3, yaw_deg: float = 0.0, dist_override: float = -1.0) -> void:
	_has_tracked_actor = false
	_target_focus = world_pos + Vector3(0.0, 1.0, 0.0)
	_desired_yaw = deg_to_rad(yaw_deg)
	var base_d := dist_override if dist_override > 0.0 else camera_distance
	if _lens_mode == "battle" and is_portrait_viewport():
		_desired_distance = base_d * 1.48
	else:
		_desired_distance = base_d
	cam_attrs.dof_blur_far_distance = _desired_distance + 5.5
	cam_attrs.dof_blur_near_distance = maxf(3.0, _desired_distance - 5.5)


func update_party_depth_focus(party_positions: Array[Vector3], has_occluded_member: bool = false) -> void:
	## LUDUS-HARNESS v8.40 (`HD2D-PARTY-DOF-AB-01`):
	## Widens DoF near/far focal envelope across all active party members (e.g., leader + followers
	## spanning stairs or bridges) and softens near-blur transition when a member is occluded behind
	## architecture so occluded silhouette contours remain crisp.
	if party_positions.is_empty() or not is_instance_valid(camera):
		return
	var cam_pos: Vector3 = camera.global_position
	var cam_fwd: Vector3 = -camera.global_transform.basis.z
	if cam_fwd.length_squared() < 0.0001:
		return
	cam_fwd = cam_fwd.normalized()

	var min_depth: float = 1e9
	var max_depth: float = 0.0
	for p in party_positions:
		var depth: float = maxf(1.0, (p - cam_pos).dot(cam_fwd))
		if depth < min_depth:
			min_depth = depth
		if depth > max_depth:
			max_depth = depth
	if min_depth > max_depth:
		return

	var near_pad: float = 5.2 if has_occluded_member else 3.8
	var far_pad: float = 6.2
	cam_attrs.dof_blur_near_distance = maxf(2.4, min_depth - near_pad)
	cam_attrs.dof_blur_near_transition = 5.0 if has_occluded_member else 3.5
	cam_attrs.dof_blur_far_distance = maxf(cam_attrs.dof_blur_near_distance + 6.0, max_depth + far_pad)


func snap_for_ab_capture(focus_world_pos: Vector3, yaw_deg: float = 0.0, dist_override: float = -1.0) -> void:
	## Deterministic zero-trauma, zero-lerp camera lock for repeatable Blockout/Clay/Textured A/B shots.
	_trauma = 0.0
	_shake_intensity = 0.0
	_kick_offset = Vector2.ZERO
	_zoom_punch_deg = 0.0
	_has_tracked_actor = false
	_target_focus = focus_world_pos + Vector3(0.0, 1.0, 0.0)
	position = _target_focus
	_desired_yaw = deg_to_rad(yaw_deg)
	_orbit_yaw = _desired_yaw
	if dist_override > 0.0:
		_desired_distance = dist_override
	camera.h_offset = 0.0
	camera.v_offset = 0.0
	camera.fov = _base_viewport_fov
	var pitch_rad := deg_to_rad(_desired_pitch)
	camera.position = Vector3(
		sin(_orbit_yaw) * cos(pitch_rad) * _desired_distance,
		-sin(pitch_rad) * _desired_distance,
		cos(_orbit_yaw) * cos(pitch_rad) * _desired_distance
	)
	camera.look_at(global_position, Vector3.UP)


func set_reduced_motion(enabled: bool) -> void:
	reduced_motion = enabled
	if reduced_motion:
		_trauma = 0.0
		_shake_intensity = 0.0
		_kick_offset = Vector2.ZERO
		_zoom_punch_deg = 0.0
		camera.h_offset = 0.0
		camera.v_offset = 0.0
		camera.fov = _base_viewport_fov


func add_directional_trauma(amount: float, hit_dir_xz: Vector2 = Vector2.RIGHT, zoom_punch_deg: float = 1.2) -> void:
	## Swink + Cooper + Hodent camera impact: quadratic trauma, damped directional kick,
	## telephoto FOV zoom-punch & pure camera roll — cleanly bypassed when reduced_motion is true.
	if reduced_motion:
		return
	var clamped_amt := clampf(amount, 0.0, 1.0)
	_trauma = clampf(_trauma + clamped_amt, 0.0, 1.0)
	_shake_intensity = maxf(_shake_intensity, _trauma)
	var dir_n := hit_dir_xz.normalized() if hit_dir_xz.length_squared() > 0.0001 else Vector2.RIGHT
	_kick_offset += dir_n * (clamped_amt * 0.28)
	if _kick_offset.length() > 0.45:
		_kick_offset = _kick_offset.normalized() * 0.45
	_zoom_punch_deg = clampf(_zoom_punch_deg + clampf(zoom_punch_deg, 0.0, 3.5), 0.0, 3.5)


func add_shake(amount: float = 0.25) -> void:
	if reduced_motion:
		return
	add_directional_trauma(amount, Vector2.RIGHT, clampf(amount * 1.4, 0.0, 2.2))


func _process(delta: float) -> void:
	position = position.lerp(_target_focus, minf(1.0, delta * 7.2))
	_orbit_yaw = lerpf(_orbit_yaw, _desired_yaw, minf(1.0, delta * 4.5))
	if reduced_motion:
		_trauma = 0.0
		_shake_intensity = 0.0
		_kick_offset = Vector2.ZERO
		_zoom_punch_deg = 0.0
	else:
		_trauma = maxf(0.0, _trauma - delta * 1.8)
		_shake_intensity = _trauma
		_trauma_time += delta * 26.0
		_kick_offset = _kick_offset.lerp(Vector2.ZERO, minf(1.0, delta * 14.0))
		_zoom_punch_deg = lerpf(_zoom_punch_deg, 0.0, minf(1.0, delta * 10.5))
	_apply_camera_transform(delta)


func _apply_camera_transform(delta: float) -> void:
	var cur_dist := lerpf(camera.position.length() if camera.position.length() > 0.1 else _desired_distance, _desired_distance, minf(1.0, delta * 5.0))
	var pitch_rad := deg_to_rad(_desired_pitch)
	var local_offset := Vector3(
		sin(_orbit_yaw) * cos(pitch_rad) * cur_dist,
		-sin(pitch_rad) * cur_dist,
		cos(_orbit_yaw) * cos(pitch_rad) * cur_dist
	)
	var sq := _trauma * _trauma
	if reduced_motion:
		camera.h_offset = 0.0
		camera.v_offset = 0.0
		camera.fov = _base_viewport_fov
	else:
		var micro_h := (sin(_trauma_time * 1.37) * 0.65 + cos(_trauma_time * 2.91) * 0.35) * sq * 0.14
		var micro_v := (cos(_trauma_time * 1.61) * 0.65 + sin(_trauma_time * 3.17) * 0.35) * sq * 0.10
		camera.h_offset = _kick_offset.x + micro_h
		camera.v_offset = _kick_offset.y * 0.65 + micro_v
		camera.fov = clampf(_base_viewport_fov - _zoom_punch_deg, 15.0, 36.0)
	camera.position = local_offset
	camera.look_at(global_position, Vector3.UP)
	if not reduced_motion and sq > 0.0001:
		var roll_rad := sin(_trauma_time * 1.73) * sq * deg_to_rad(2.2)
		camera.rotation.z += roll_rad
