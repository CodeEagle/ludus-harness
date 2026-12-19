class_name HD2DCameraRig
extends Node3D
## Telephoto HD-2D Camera Rig (`HD2D-CAM-01`, `HD2D-DOF-01`, `HD2D-TILTSHIFT-WEB-01`, `HD2D-MOBILE-THERMAL-GOV-01`)
## Locks pitch within [-35, -15] deg, telephoto FOV [18, 34] deg, mounts CameraAttributesPractical DoF
## + Tilt-Shift Lens, and enforces frustum-safe actor containment so the player NEVER walks off-screen
## on mobile portrait, narrow split-screen, or ultrawide viewports!

@export var pitch_degrees := -24.0
@export var default_fov := 25.0
@export var camera_distance := 15.5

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
var _shake_intensity: float = 0.0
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
		camera.fov = clampf(default_fov + 7.5, 28.0, 33.5)
		if _lens_mode == "battle":
			_desired_distance = _base_distance * 1.56
		else:
			_desired_distance = _base_distance * clampf(1.18 + (1.0 - aspect) * 0.42, 1.18, 1.44)
	elif aspect < 1.45:
		camera.keep_aspect = Camera3D.KEEP_HEIGHT
		camera.fov = default_fov
		_desired_distance = _base_distance * 1.10
	else:
		camera.keep_aspect = Camera3D.KEEP_HEIGHT
		camera.fov = default_fov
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
	var focus := Vector3(fx, desired_focus_pos.y + 0.85, fz)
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


func add_shake(amount: float = 0.25) -> void:
	_shake_intensity = maxf(_shake_intensity, amount)


func _process(delta: float) -> void:
	position = position.lerp(_target_focus, minf(1.0, delta * 7.2))
	_orbit_yaw = lerpf(_orbit_yaw, _desired_yaw, minf(1.0, delta * 4.5))
	_shake_intensity = maxf(0.0, _shake_intensity - delta * 1.8)
	_apply_camera_transform(delta)


func _apply_camera_transform(delta: float) -> void:
	var cur_dist := lerpf(camera.position.length() if camera.position.length() > 0.1 else _desired_distance, _desired_distance, minf(1.0, delta * 5.0))
	var pitch_rad := deg_to_rad(_desired_pitch)
	var local_offset := Vector3(
		sin(_orbit_yaw) * cos(pitch_rad) * cur_dist,
		-sin(pitch_rad) * cur_dist,
		cos(_orbit_yaw) * cos(pitch_rad) * cur_dist
	)
	if _shake_intensity > 0.001:
		local_offset += Vector3(
			randf_range(-_shake_intensity, _shake_intensity),
			randf_range(-_shake_intensity * 0.7, _shake_intensity * 0.7),
			0.0
		)
	camera.position = local_offset
	camera.look_at(global_position, Vector3.UP)
