class_name HD2DMobileTouchOverlay
extends CanvasLayer
## LUDUS-HARNESS v8.4 — Universal Responsive HD-2D Mobile / Touch Control Overlay (`HD2D-MOBILE-TOUCH-01`)
## Floating 8-direction analog thumbstick + clean commercial 2-button thumb cluster (Interact + Menu/Save).
## Zero dev quick-jump clutter, auto-hides during dialogues/title/cutscenes/battles, safe-area aware across
## iOS/Android portrait & landscape viewports.

signal interact_pressed
signal party_pressed
signal pause_pressed

const STICK_OUTER_RADIUS: float = 68.0
const STICK_INNER_RADIUS: float = 26.0
const STICK_DEADZONE: float = 0.16

var _overworld_enabled: bool = false
var _dialogue_open: bool = false
var _capture_hidden: bool = false
var _touch_active_mode: bool = false
var _manual_toggle_override: int = 0  # 0 = auto, 1 = force on, -1 = force off

var _root := Control.new()
var _overworld_group := Control.new()
var _action_anchor: Control = null
var _stick_pad: _VirtualThumbstickPad = null
var _toggle_btn := Button.new()

var _btn_interact := Button.new()
var _btn_pause := Button.new()

var _active_dirs := {"move_left": false, "move_right": false, "move_up": false, "move_down": false}
var _is_zh: bool = true


func _ready() -> void:
	layer = 42
	process_mode = Node.PROCESS_MODE_ALWAYS

	_root.name = "MobileTouchRoot"
	_root.set_anchors_preset(Control.PRESET_FULL_RECT)
	_root.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(_root)

	_overworld_group.name = "OverworldTouchGroup"
	_overworld_group.set_anchors_preset(Control.PRESET_FULL_RECT)
	_overworld_group.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_root.add_child(_overworld_group)

	# Bottom-Left Floating 8-Direction Analog Thumbstick Zone
	_stick_pad = _VirtualThumbstickPad.new()
	_stick_pad.name = "VirtualThumbstickPad"
	_stick_pad.anchor_left = 0.0
	_stick_pad.anchor_right = 0.45
	_stick_pad.anchor_top = 0.46
	_stick_pad.anchor_bottom = 1.0
	_stick_pad.mouse_filter = Control.MOUSE_FILTER_PASS
	_stick_pad.stick_vector_changed.connect(_on_stick_vector_changed)
	_overworld_group.add_child(_stick_pad)

	# Bottom-Right Clean 2-Button Commercial Thumb Cluster (Interact + Menu/Save)
	_action_anchor = Control.new()
	_action_anchor.name = "RightActionCluster"
	_action_anchor.anchor_left = 1.0
	_action_anchor.anchor_right = 1.0
	_action_anchor.anchor_top = 1.0
	_action_anchor.anchor_bottom = 1.0
	_action_anchor.offset_left = -210
	_action_anchor.offset_right = -20
	_action_anchor.offset_top = -206
	_action_anchor.offset_bottom = -28
	_action_anchor.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_overworld_group.add_child(_action_anchor)

	# Primary circular gold-rimmed Interact / E button
	_style_touch_button(_btn_interact, Color(0.98, 0.80, 0.38, 0.96), Color(0.18, 0.12, 0.06, 0.86), 48, 22)
	_btn_interact.size = Vector2(92, 92)
	_btn_interact.position = Vector2(94, 82)
	_btn_interact.pressed.connect(_trigger_interact)
	_action_anchor.add_child(_btn_interact)

	# Secondary clean Menu/Save button cleanly above-left of Interact
	_style_touch_button(_btn_pause, Color(0.76, 0.84, 0.94, 0.88), Color(0.07, 0.10, 0.16, 0.82), 34, 16)
	_btn_pause.size = Vector2(66, 66)
	_btn_pause.position = Vector2(18, 24)
	_btn_pause.pressed.connect(func(): pause_pressed.emit())
	_action_anchor.add_child(_btn_pause)

	# Subtle top-center toggle chip ONLY shown on wide desktop screens for optional touch preview
	_style_touch_button(_toggle_btn, Color(0.84, 0.70, 0.42, 0.78), Color(0.06, 0.08, 0.13, 0.68), 14, 13)
	_toggle_btn.anchor_left = 0.5
	_toggle_btn.anchor_right = 0.5
	_toggle_btn.anchor_top = 0.0
	_toggle_btn.anchor_bottom = 0.0
	_toggle_btn.offset_left = -52
	_toggle_btn.offset_right = 52
	_toggle_btn.offset_top = 14
	_toggle_btn.offset_bottom = 42
	_toggle_btn.pressed.connect(_on_toggle_pressed)
	_root.add_child(_toggle_btn)

	_detect_touch_environment()
	var vp := get_viewport()
	if vp != null and not vp.size_changed.is_connected(_update_responsive_layout):
		vp.size_changed.connect(_update_responsive_layout)
	_update_responsive_layout()
	_refresh_labels()
	_update_visibility()


func is_touch_active() -> bool:
	return _touch_active_mode


func is_compact_mobile_viewport() -> bool:
	var vp := get_viewport()
	if vp != null:
		var sz := vp.get_visible_rect().size
		if sz.x < 980.0 or sz.y < 640.0 or sz.x < sz.y:
			return true
	var gs := get_node_or_null("/root/GameState") if is_inside_tree() else null
	if gs != null and "is_mobile_web" in gs:
		if bool(gs.get("is_mobile_web")):
			return true
	elif OS.has_feature("web_android") or OS.has_feature("web_ios") or OS.has_feature("mobile") or OS.has_feature("android") or OS.has_feature("ios"):
		return true
	return _touch_active_mode


func _is_small_mobile_screen() -> bool:
	return is_compact_mobile_viewport()


func _update_responsive_layout() -> void:
	var vp := get_viewport()
	if vp == null or _stick_pad == null or _action_anchor == null:
		return
	var sz := vp.get_visible_rect().size
	var vp_w: float = sz.x
	var vp_h: float = sz.y
	var is_portrait := vp_w < vp_h

	if is_portrait:
		# Portrait phone (~584x1264 logical): generous safe-area margin above iOS home bar,
		# clean separation between bottom-left thumbstick and bottom-right 2-button cluster.
		_stick_pad.anchor_left = 0.0
		_stick_pad.anchor_right = 0.48
		_stick_pad.anchor_top = 0.58
		_stick_pad.anchor_bottom = 1.0
		_stick_pad.set_pad_metrics(66.0, 26.0, 96.0, 118.0)

		_action_anchor.offset_left = -196.0
		_action_anchor.offset_right = -18.0
		_action_anchor.offset_top = -224.0
		_action_anchor.offset_bottom = -44.0

		_btn_interact.size = Vector2(92, 92)
		_btn_interact.position = Vector2(82, 82)
		_btn_pause.size = Vector2(64, 64)
		_btn_pause.position = Vector2(10, 22)
	else:
		# Landscape phone / Desktop touch mode
		_stick_pad.anchor_left = 0.0
		_stick_pad.anchor_right = 0.42
		_stick_pad.anchor_top = 0.46
		_stick_pad.anchor_bottom = 1.0
		var bot_in := 98.0 if vp_h < 760.0 else 118.0
		var l_in := 110.0 if vp_h < 760.0 else 124.0
		_stick_pad.set_pad_metrics(64.0 if vp_h < 760.0 else STICK_OUTER_RADIUS, STICK_INNER_RADIUS, l_in, bot_in)

		var bot_margin := -24.0 if vp_h < 760.0 else -28.0
		_action_anchor.offset_left = -204.0
		_action_anchor.offset_right = -24.0
		_action_anchor.offset_top = bot_margin - 180.0
		_action_anchor.offset_bottom = bot_margin

		_btn_interact.size = Vector2(88, 88)
		_btn_interact.position = Vector2(88, 84)
		_btn_pause.size = Vector2(62, 62)
		_btn_pause.position = Vector2(16, 28)

	_update_visibility()


func _detect_touch_environment() -> void:
	if DisplayServer.is_touchscreen_available():
		_touch_active_mode = true
		return
	if OS.has_feature("web_android") or OS.has_feature("web_ios") or OS.has_feature("mobile") or OS.has_feature("android") or OS.has_feature("ios"):
		_touch_active_mode = true
		return
	if OS.has_feature("web") and Engine.has_singleton("JavaScriptBridge"):
		var js_touch := bool(JavaScriptBridge.eval("('ontouchstart' in window) || (navigator.maxTouchPoints > 0) || (window.innerWidth <= 960)", true))
		if js_touch:
			_touch_active_mode = true
			return
	var vp := get_viewport()
	if vp != null and vp.get_visible_rect().size.x <= 960.0:
		_touch_active_mode = true


func set_capture_hidden(hidden: bool) -> void:
	_capture_hidden = hidden
	if hidden:
		_release_all_directions()
	_update_visibility()


func set_overworld_active(active: bool) -> void:
	_overworld_enabled = active
	if not active:
		_release_all_directions()
		if is_instance_valid(_stick_pad):
			_stick_pad.reset_stick()
	_update_visibility()


func set_dialogue_open(is_open: bool) -> void:
	_dialogue_open = is_open
	if is_open:
		_release_all_directions()
		if is_instance_valid(_stick_pad):
			_stick_pad.reset_stick()
	_update_visibility()


func set_locale_zh(is_zh: bool) -> void:
	_is_zh = is_zh
	_refresh_labels()


func is_touch_controls_visible() -> bool:
	return _overworld_group.visible


func _refresh_labels() -> void:
	_btn_interact.text = "交互" if _is_zh else "ACT"
	_btn_pause.text = "行囊" if _is_zh else "MENU"
	if _touch_active_mode:
		_toggle_btn.text = "触控: 开" if _is_zh else "Touch: ON"
	else:
		_toggle_btn.text = "触控模式" if _is_zh else "Touch UI"


func _on_toggle_pressed() -> void:
	if _touch_active_mode:
		_manual_toggle_override = -1
		_touch_active_mode = false
		_release_all_directions()
	else:
		_manual_toggle_override = 1
		_touch_active_mode = true
	_refresh_labels()
	_update_visibility()


func _update_visibility() -> void:
	if _capture_hidden:
		_root.visible = false
		return
	_root.visible = true
	var show_controls := _overworld_enabled and _touch_active_mode and not _dialogue_open
	_overworld_group.visible = show_controls
	var vp := get_viewport()
	var is_wide_desktop := vp != null and vp.get_visible_rect().size.x >= 1120.0 and not _is_small_mobile_screen()
	_toggle_btn.visible = _overworld_enabled and not _dialogue_open and is_wide_desktop


func _input(event: InputEvent) -> void:
	if event is InputEventScreenTouch and _manual_toggle_override == 0 and not _touch_active_mode:
		_touch_active_mode = true
		_refresh_labels()
		_update_visibility()


func _notification(what: int) -> void:
	if what == NOTIFICATION_APPLICATION_FOCUS_OUT or what == NOTIFICATION_WM_WINDOW_FOCUS_OUT:
		_release_all_directions()
		if is_instance_valid(_stick_pad):
			_stick_pad.reset_stick()


func _on_stick_vector_changed(vec: Vector2) -> void:
	if not _overworld_enabled or not _touch_active_mode or _dialogue_open:
		_release_all_directions()
		return
	_set_dir_action("move_left", maxf(0.0, -vec.x))
	_set_dir_action("move_right", maxf(0.0, vec.x))
	_set_dir_action("move_up", maxf(0.0, -vec.y))
	_set_dir_action("move_down", maxf(0.0, vec.y))


func _set_dir_action(action_name: String, strength: float) -> void:
	if strength >= STICK_DEADZONE:
		Input.action_press(action_name, clampf(strength, 0.0, 1.0))
		_active_dirs[action_name] = true
	elif _active_dirs.get(action_name, false):
		Input.action_release(action_name)
		_active_dirs[action_name] = false


func _release_all_directions() -> void:
	for k in _active_dirs.keys():
		if _active_dirs[k]:
			Input.action_release(str(k))
			_active_dirs[k] = false


func _trigger_interact() -> void:
	interact_pressed.emit()
	var ev_down := InputEventAction.new()
	ev_down.action = "interact"
	ev_down.pressed = true
	Input.parse_input_event(ev_down)
	var ev_up := InputEventAction.new()
	ev_up.action = "interact"
	ev_up.pressed = false
	Input.parse_input_event(ev_up)


static func _style_touch_button(btn: Button, border_col: Color, bg_col: Color, radius: int, font_sz: int) -> void:
	btn.focus_mode = Control.FOCUS_NONE
	btn.add_theme_font_size_override("font_size", font_sz)
	btn.add_theme_color_override("font_color", Color(0.98, 0.94, 0.84))
	btn.add_theme_color_override("font_pressed_color", Color(1.0, 0.96, 0.72))

	var sb := StyleBoxFlat.new()
	sb.bg_color = bg_col
	sb.border_color = border_col
	sb.set_border_width_all(2)
	sb.set_corner_radius_all(radius)
	sb.shadow_color = Color(0.0, 0.0, 0.0, 0.45)
	sb.shadow_size = 6

	var sb_pressed := sb.duplicate() as StyleBoxFlat
	sb_pressed.bg_color = bg_col.lightened(0.22)
	sb_pressed.border_color = Color(1.0, 0.90, 0.52, 1.0)

	btn.add_theme_stylebox_override("normal", sb)
	btn.add_theme_stylebox_override("hover", sb)
	btn.add_theme_stylebox_override("pressed", sb_pressed)


class _VirtualThumbstickPad extends Control:
	signal stick_vector_changed(vec: Vector2)

	var outer_radius: float = STICK_OUTER_RADIUS
	var inner_radius: float = STICK_INNER_RADIUS
	var left_inset: float = 112.0
	var bottom_inset: float = 112.0

	var _touch_index: int = -1
	var _mouse_dragging: bool = false
	var _base_center: Vector2 = Vector2(112.0, 112.0)
	var _knob_offset: Vector2 = Vector2.ZERO
	var _is_pressed: bool = false

	func _ready() -> void:
		resized.connect(_update_rest_center)
		call_deferred("_update_rest_center")

	func set_pad_metrics(out_r: float, in_r: float, l_in: float, b_in: float) -> void:
		outer_radius = out_r
		inner_radius = in_r
		left_inset = l_in
		bottom_inset = b_in
		_update_rest_center()

	func _update_rest_center() -> void:
		if not _is_pressed:
			var min_r := outer_radius + 16.0
			_base_center = Vector2(maxf(min_r, left_inset), maxf(min_r, size.y - bottom_inset))
			queue_redraw()

	func reset_stick() -> void:
		_touch_index = -1
		_mouse_dragging = false
		_is_pressed = false
		_knob_offset = Vector2.ZERO
		_update_rest_center()
		stick_vector_changed.emit(Vector2.ZERO)
		queue_redraw()

	func _gui_input(event: InputEvent) -> void:
		if event is InputEventScreenTouch:
			var te := event as InputEventScreenTouch
			if te.pressed and _touch_index == -1:
				_touch_index = te.index
				_is_pressed = true
				_base_center = _clamp_base(te.position)
				_knob_offset = Vector2.ZERO
				stick_vector_changed.emit(Vector2.ZERO)
				queue_redraw()
				accept_event()
			elif not te.pressed and te.index == _touch_index:
				reset_stick()
				accept_event()
		elif event is InputEventScreenDrag:
			var de := event as InputEventScreenDrag
			if de.index == _touch_index:
				_apply_drag(de.position)
				accept_event()
		elif event is InputEventMouseButton:
			var me := event as InputEventMouseButton
			if me.button_index == MOUSE_BUTTON_LEFT:
				if me.pressed:
					_mouse_dragging = true
					_is_pressed = true
					_base_center = _clamp_base(me.position)
					_knob_offset = Vector2.ZERO
					stick_vector_changed.emit(Vector2.ZERO)
					queue_redraw()
					accept_event()
				elif _mouse_dragging:
					reset_stick()
					accept_event()
		elif event is InputEventMouseMotion:
			if _mouse_dragging:
				_apply_drag((event as InputEventMouseMotion).position)
				accept_event()

	func _clamp_base(pos: Vector2) -> Vector2:
		var m := outer_radius + 14.0
		var px: float = pos.x
		var py: float = pos.y
		return Vector2(
			clampf(px, m, maxf(m, size.x - m)),
			clampf(py, m, maxf(m, size.y - m))
		)

	func _apply_drag(pos: Vector2) -> void:
		var delta := pos - _base_center
		if delta.length() > outer_radius:
			delta = delta.normalized() * outer_radius
		_knob_offset = delta
		stick_vector_changed.emit(delta / outer_radius)
		queue_redraw()

	func _draw() -> void:
		var ring_alpha := 0.88 if _is_pressed else 0.54
		var bg_col := Color(0.05, 0.08, 0.14, 0.50 if _is_pressed else 0.30)
		var gold_col := Color(0.94, 0.76, 0.38, ring_alpha)
		var nub_col := Color(0.98, 0.86, 0.52, 0.92 if _is_pressed else 0.68)

		draw_circle(_base_center, outer_radius, bg_col)
		draw_arc(_base_center, outer_radius, 0.0, TAU, 48, gold_col, 2.5, true)
		draw_arc(_base_center, outer_radius * 0.56, 0.0, TAU, 36, Color(0.86, 0.72, 0.42, ring_alpha * 0.35), 1.2, true)

		for i in range(8):
			var ang := float(i) * (TAU / 8.0)
			var dir := Vector2(cos(ang), sin(ang))
			var inner_r := outer_radius - (9.0 if i % 2 == 0 else 5.0)
			draw_line(_base_center + dir * inner_r, _base_center + dir * (outer_radius - 2.0), gold_col, 2.0, true)

		var knob_pos := _base_center + _knob_offset
		draw_circle(knob_pos, inner_radius, Color(0.14, 0.16, 0.22, 0.90))
		draw_arc(knob_pos, inner_radius, 0.0, TAU, 32, nub_col, 3.0, true)
		draw_circle(knob_pos, 7.0, nub_col)
