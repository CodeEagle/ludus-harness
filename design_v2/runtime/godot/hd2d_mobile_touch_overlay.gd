class_name HD2DMobileTouchOverlay
extends CanvasLayer
## LUDUS-HARNESS v7.2 — Universal HD-2D Mobile / Touch Control Overlay (`HD2D-MOBILE-TOUCH-01`)
## Floating 8-direction analog thumbstick + gilded tactile action cluster for iOS Safari / Android
## Chrome / Steam Deck touch / narrow mobile viewports. Auto-activates on touch devices, auto-hides
## during title/cutscene/dialogue/battle modals, and uses real Input.action_press / parse_input_event
## so overworld CharacterBody3D locomotion and interaction work identically to keyboard/gamepad.

signal interact_pressed
signal party_pressed
signal pause_pressed
signal quick_slot_1_pressed
signal quick_slot_2_pressed

@export var show_desktop_toggle_chip: bool = false
@export var quick_slot_1_zh: String = "地图"
@export var quick_slot_1_en: String = "MAP"
@export var quick_slot_2_zh: String = "战斗"
@export var quick_slot_2_en: String = "FIGHT"

const STICK_OUTER_RADIUS: float = 72.0
const STICK_INNER_RADIUS: float = 28.0
const STICK_DEADZONE: float = 0.16

var _overworld_enabled: bool = false
var _capture_hidden: bool = false
var _touch_active_mode: bool = false
var _manual_toggle_override: int = 0  # 0 = auto, 1 = force on, -1 = force off

var _root := Control.new()
var _overworld_group := Control.new()
var _action_anchor: Control = null
var _stick_pad: _VirtualThumbstickPad = null
var _toggle_btn := Button.new()

var _btn_interact := Button.new()
var _btn_party := Button.new()
var _btn_pause := Button.new()
var _btn_road := Button.new()
var _btn_battle := Button.new()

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
	_stick_pad.anchor_right = 0.44
	_stick_pad.anchor_top = 0.44
	_stick_pad.anchor_bottom = 1.0
	_stick_pad.mouse_filter = Control.MOUSE_FILTER_PASS
	_stick_pad.stick_vector_changed.connect(_on_stick_vector_changed)
	_overworld_group.add_child(_stick_pad)

	# Bottom-Right Tactile Action Cluster (generous >= 64px hit targets for thumb ergonomics!)
	_action_anchor = Control.new()
	_action_anchor.name = "RightActionCluster"
	_action_anchor.anchor_left = 1.0
	_action_anchor.anchor_right = 1.0
	_action_anchor.anchor_top = 1.0
	_action_anchor.anchor_bottom = 1.0
	_action_anchor.offset_left = -300
	_action_anchor.offset_right = -24
	_action_anchor.offset_top = -258
	_action_anchor.offset_bottom = -28
	_action_anchor.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_overworld_group.add_child(_action_anchor)

	# Primary circular gold-rimmed Interact / E button (88x88 -> 92x92 on portrait)
	_style_touch_button(_btn_interact, Color(0.95, 0.76, 0.34, 0.96), Color(0.18, 0.12, 0.07, 0.84), 46, 24)
	_btn_interact.position = Vector2(182, 128)
	_btn_interact.size = Vector2(88, 88)
	_btn_interact.pressed.connect(_trigger_interact)
	_action_anchor.add_child(_btn_interact)

	# Secondary Party button (68x68 -> 72x72 on portrait)
	_style_touch_button(_btn_party, Color(0.76, 0.84, 0.92, 0.90), Color(0.08, 0.11, 0.16, 0.82), 36, 18)
	_btn_party.position = Vector2(96, 146)
	_btn_party.size = Vector2(68, 68)
	_btn_party.pressed.connect(func(): party_pressed.emit())
	_action_anchor.add_child(_btn_party)

	# Pause / Menu button (64x64 -> 68x68 on portrait)
	_style_touch_button(_btn_pause, Color(0.76, 0.84, 0.92, 0.86), Color(0.08, 0.11, 0.16, 0.80), 34, 17)
	_btn_pause.position = Vector2(196, 46)
	_btn_pause.size = Vector2(64, 64)
	_btn_pause.pressed.connect(func(): pause_pressed.emit())
	_action_anchor.add_child(_btn_pause)

	# Compact Quick-Action pills (configurable labels for mobile playtesting)
	_style_touch_button(_btn_road, Color(0.46, 0.86, 0.74, 0.88), Color(0.06, 0.12, 0.14, 0.78), 16, 15)
	_btn_road.position = Vector2(18, 162)
	_btn_road.size = Vector2(68, 46)
	_btn_road.pressed.connect(func(): quick_slot_1_pressed.emit())
	_action_anchor.add_child(_btn_road)

	_style_touch_button(_btn_battle, Color(0.94, 0.44, 0.36, 0.90), Color(0.16, 0.07, 0.08, 0.80), 16, 15)
	_btn_battle.position = Vector2(106, 72)
	_btn_battle.size = Vector2(74, 46)
	_btn_battle.pressed.connect(func(): quick_slot_2_pressed.emit())
	_action_anchor.add_child(_btn_battle)

	# Subtle top-center toggle chip so desktop users can also test touch UI on demand
	_style_touch_button(_toggle_btn, Color(0.84, 0.70, 0.42, 0.82), Color(0.06, 0.08, 0.13, 0.72), 14, 14)
	_toggle_btn.anchor_left = 0.5
	_toggle_btn.anchor_right = 0.5
	_toggle_btn.anchor_top = 0.0
	_toggle_btn.anchor_bottom = 0.0
	_toggle_btn.offset_left = -56
	_toggle_btn.offset_right = 56
	_toggle_btn.offset_top = 14
	_toggle_btn.offset_bottom = 44
	_toggle_btn.pressed.connect(_on_toggle_pressed)
	_root.add_child(_toggle_btn)

	_detect_touch_environment()
	var vp := get_viewport()
	if vp != null and not vp.size_changed.is_connected(_update_responsive_layout):
		vp.size_changed.connect(_update_responsive_layout)
	_update_responsive_layout()
	_refresh_labels()
	_update_visibility()


func _is_small_mobile_screen() -> bool:
	if OS.has_feature("mobile") or OS.has_feature("android") or OS.has_feature("ios"):
		return true
	var vp := get_viewport()
	if vp != null:
		var sz := vp.get_visible_rect().size
		if sz.x < 1024.0 or sz.y < 760.0 or sz.x < sz.y:
			return true
	return false


func _update_responsive_layout() -> void:
	var vp := get_viewport()
	if vp == null or _stick_pad == null or _action_anchor == null:
		return
	var sz := vp.get_visible_rect().size
	var vp_w: float = sz.x
	var vp_h: float = sz.y
	var is_portrait := vp_w < vp_h or vp_w < 960.0

	if is_portrait:
		# Portrait phone (~760x1650 logical): generous 42px bottom margin above iOS home bar,
		# joystick cleanly in left 45%, action cluster cleanly in right 46% with ZERO overlap!
		_stick_pad.anchor_left = 0.0
		_stick_pad.anchor_right = 0.45
		_stick_pad.anchor_top = 0.56
		_stick_pad.anchor_bottom = 1.0
		_stick_pad.set_pad_metrics(76.0, 30.0, 108.0, 118.0)

		var cluster_w := minf(312.0, vp_w * 0.46)
		_action_anchor.offset_left = -(cluster_w + 16.0)
		_action_anchor.offset_right = -16.0
		_action_anchor.offset_top = -270.0
		_action_anchor.offset_bottom = -42.0

		var dx := cluster_w - 312.0
		_btn_interact.size = Vector2(92, 92)
		_btn_interact.position = Vector2(214.0 + dx, 130.0)
		_btn_party.size = Vector2(72, 72)
		_btn_party.position = Vector2(126.0 + dx, 150.0)
		_btn_pause.size = Vector2(68, 68)
		_btn_pause.position = Vector2(226.0 + dx, 44.0)
		_btn_battle.size = Vector2(74, 48)
		_btn_battle.position = Vector2(128.0 + dx, 76.0)
		_btn_road.size = Vector2(74, 48)
		_btn_road.position = Vector2(maxf(0.0, 36.0 + dx), 166.0)
	else:
		# Landscape phone / Desktop touch mode
		_stick_pad.anchor_left = 0.0
		_stick_pad.anchor_right = 0.44
		_stick_pad.anchor_top = 0.44
		_stick_pad.anchor_bottom = 1.0
		var bot_in := 114.0 if vp_h < 760.0 else 126.0
		_stick_pad.set_pad_metrics(STICK_OUTER_RADIUS, STICK_INNER_RADIUS, 126.0, bot_in)

		var bot_margin := -32.0 if vp_h < 760.0 else -28.0
		_action_anchor.offset_left = -300.0
		_action_anchor.offset_right = -24.0
		_action_anchor.offset_top = bot_margin - 230.0
		_action_anchor.offset_bottom = bot_margin

		_btn_interact.size = Vector2(88, 88)
		_btn_interact.position = Vector2(182, 128)
		_btn_party.size = Vector2(68, 68)
		_btn_party.position = Vector2(96, 146)
		_btn_pause.size = Vector2(64, 64)
		_btn_pause.position = Vector2(196, 46)
		_btn_road.size = Vector2(68, 46)
		_btn_road.position = Vector2(18, 162)
		_btn_battle.size = Vector2(74, 46)
		_btn_battle.position = Vector2(106, 72)

	_update_visibility()


func _detect_touch_environment() -> void:
	if DisplayServer.is_touchscreen_available():
		_touch_active_mode = true
		return
	if OS.has_feature("mobile") or OS.has_feature("android") or OS.has_feature("ios"):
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


func set_locale_zh(is_zh: bool) -> void:
	_is_zh = is_zh
	_refresh_labels()


func is_touch_controls_visible() -> bool:
	return _overworld_group.visible


func set_quick_slot_labels(slot1_zh: String, slot1_en: String, slot2_zh: String, slot2_en: String) -> void:
	quick_slot_1_zh = slot1_zh
	quick_slot_1_en = slot1_en
	quick_slot_2_zh = slot2_zh
	quick_slot_2_en = slot2_en
	_refresh_labels()


func _refresh_labels() -> void:
	_btn_interact.text = "交互" if _is_zh else "ACT"
	_btn_party.text = "队伍" if _is_zh else "PARTY"
	_btn_pause.text = "菜单" if _is_zh else "MENU"
	_btn_road.text = quick_slot_1_zh if _is_zh else quick_slot_1_en
	_btn_battle.text = quick_slot_2_zh if _is_zh else quick_slot_2_en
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
	var show_controls := _overworld_enabled and _touch_active_mode
	_overworld_group.visible = show_controls
	var hide_toggle_mobile := _is_small_mobile_screen() and _touch_active_mode and _manual_toggle_override == 0
	var allow_toggle := show_desktop_toggle_chip or _touch_active_mode
	_toggle_btn.visible = _overworld_enabled and allow_toggle and not hide_toggle_mobile


func _input(event: InputEvent) -> void:
	# Auto-enable touch HUD immediately upon first real screen touch!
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
	if not _overworld_enabled or not _touch_active_mode:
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
	var left_inset: float = 126.0
	var bottom_inset: float = 126.0

	var _touch_index: int = -1
	var _mouse_dragging: bool = false
	var _base_center: Vector2 = Vector2(126.0, 126.0)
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
			var min_r := outer_radius + 18.0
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
		var m := outer_radius + 16.0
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
		var ring_alpha := 0.88 if _is_pressed else 0.56
		var bg_col := Color(0.06, 0.09, 0.14, 0.54 if _is_pressed else 0.34)
		var gold_col := Color(0.92, 0.74, 0.36, ring_alpha)
		var nub_col := Color(0.98, 0.86, 0.52, 0.92 if _is_pressed else 0.68)

		draw_circle(_base_center, outer_radius, bg_col)
		draw_arc(_base_center, outer_radius, 0.0, TAU, 48, gold_col, 2.5, true)
		draw_arc(_base_center, outer_radius * 0.58, 0.0, TAU, 36, Color(0.86, 0.72, 0.42, ring_alpha * 0.35), 1.2, true)

		# 8-direction cardinal + diagonal compass notches
		for i in range(8):
			var ang := float(i) * (TAU / 8.0)
			var dir := Vector2(cos(ang), sin(ang))
			var inner_r := outer_radius - (10.0 if i % 2 == 0 else 6.0)
			draw_line(_base_center + dir * inner_r, _base_center + dir * (outer_radius - 2.0), gold_col, 2.0, true)

		var knob_pos := _base_center + _knob_offset
		draw_circle(knob_pos, inner_radius, Color(0.14, 0.16, 0.22, 0.90))
		draw_arc(knob_pos, inner_radius, 0.0, TAU, 32, nub_col, 3.0, true)
		draw_circle(knob_pos, 8.0, nub_col)
