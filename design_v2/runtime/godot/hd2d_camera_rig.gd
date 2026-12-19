class_name HD2DCameraRig
extends Node3D
## Telephoto HD-2D Camera Rig (`HD2D-CAM-01`, `HD2D-DOF-01`, `HD2D-TILTSHIFT-WEB-01`)
## Locks pitch within [-35, -15] deg, telephoto FOV [20, 30] deg, mounts CameraAttributesPractical DoF
## + single-pass Vogel-disk HD2DTiltShiftLens for WebGL2 parity, and supports battle focus rack / orbit.

@export var pitch_degrees := -24.0
@export var default_fov := 25.0
@export var camera_distance := 15.5

var camera := Camera3D.new()
var tilt_shift := HD2DTiltShiftLens.new()
var cam_attrs := CameraAttributesPractical.new()

var _target_focus := Vector3.ZERO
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
	if has_node("/root/GameState"):
		is_mob = bool(get_node("/root/GameState").is_mobile_web)
	tilt_shift.set_lens_mode(mode, is_mob, is_web)
	_update_viewport_framing()


func is_portrait_viewport() -> bool:
	var vp := get_viewport()
	if vp == null:
		return false
	var sz := vp.get_visible_rect().size
	return sz.x < sz.y


func _update_viewport_framing() -> void:
	var vp := get_viewport()
	if vp == null:
		return
	var sz := vp.get_visible_rect().size
	if sz.x < sz.y:
		# Portrait phone framing: pull camera distance back + widen telephoto FOV moderately so
		# horizontal diorama breadth stays readable without clipping north/south edges!
		camera.fov = minf(34.0, default_fov + 8.0)
		_desired_distance = _base_distance * (1.58 if _lens_mode == "battle" else 1.32)
	else:
		camera.fov = default_fov
		_desired_distance = _base_distance


func set_follow_target(world_pos: Vector3, immediate: bool = false) -> void:
	var fx := world_pos.x
	var fz := world_pos.z
	if _use_bounds:
		fx = clampf(fx, _bounds_min.x, _bounds_max.x)
		fz = clampf(fz, _bounds_min.y, _bounds_max.y)
	_target_focus = Vector3(fx, world_pos.y + 0.85, fz)
	if immediate:
		position = _target_focus
		_apply_camera_transform(1.0)


func focus_rack(world_pos: Vector3, yaw_deg: float = 0.0, dist_override: float = -1.0) -> void:
	_target_focus = world_pos + Vector3(0.0, 1.0, 0.0)
	_desired_yaw = deg_to_rad(yaw_deg)
	_desired_distance = dist_override if dist_override > 0.0 else camera_distance
	cam_attrs.dof_blur_far_distance = _desired_distance + 5.5
	cam_attrs.dof_blur_near_distance = maxf(3.0, _desired_distance - 5.5)


func add_shake(amount: float = 0.25) -> void:
	_shake_intensity = maxf(_shake_intensity, amount)


func _process(delta: float) -> void:
	position = position.lerp(_target_focus, minf(1.0, delta * 6.5))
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
