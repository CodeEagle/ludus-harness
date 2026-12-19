class_name HD2DTiltShiftLens
extends CanvasLayer
## LUDUS-HARNESS v7.6 — Resolution-Independent 12-Tap Golden-Angle Vogel Disk Tilt-Shift Lens (`HD2D-TILTSHIFT-WEB-01`)
## Mounts a single full-rect shader at layer=0 that `discard`s the entire center focal band:
##   1. Center playfield stays 100% untouched razor-sharp native pixels (ZERO center blur!)
##   2. Resolution-independent blur fractions (% of viewport height) look identical on 720p, 1440p & mobile!
##   3. True 12-tap golden-angle Vogel disk + elliptical radial vignette match Octopath miniature optics.

@export var shader_path: String = "res://shaders/tilt_shift_dof.gdshader"

var _rect := ColorRect.new()
var _mat: ShaderMaterial = null
var _mode: String = "overworld"


func _ready() -> void:
	layer = 0
	var sh := ResourceLoader.load(shader_path) as Shader
	if sh == null:
		push_warning("HD2DTiltShiftLens: shader not found at %s; copy tilt_shift_dof.gdshader or set shader_path." % shader_path)
		return

	_rect.name = "TiltShiftBokehPass"
	_rect.set_anchors_preset(Control.PRESET_FULL_RECT)
	_rect.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_mat = ShaderMaterial.new()
	_mat.shader = sh
	_rect.material = _mat
	add_child(_rect)

	set_lens_mode("title")


func set_lens_mode(mode: String, is_mobile: bool = false, _is_web: bool = false) -> void:
	_mode = mode
	if _mat == null:
		return

	match mode:
		"overworld":
			_mat.set_shader_parameter("top_blur_end", 0.33 if is_mobile else 0.35)
			_mat.set_shader_parameter("bottom_blur_start", 0.73 if is_mobile else 0.71)
			_mat.set_shader_parameter("top_blur_frac", 0.025 if is_mobile else 0.028)
			_mat.set_shader_parameter("bottom_blur_frac", 0.027 if is_mobile else 0.030)
			_mat.set_shader_parameter("bokeh_highlight_boost", 0.24)
			_mat.set_shader_parameter("edge_vignette", 0.22)
			_mat.set_shader_parameter("radial_vignette", 0.36)
			_rect.visible = true
		"battle":
			_mat.set_shader_parameter("top_blur_end", 0.24)
			_mat.set_shader_parameter("bottom_blur_start", 0.84)
			_mat.set_shader_parameter("top_blur_frac", 0.006)
			_mat.set_shader_parameter("bottom_blur_frac", 0.016)
			_mat.set_shader_parameter("bokeh_highlight_boost", 0.20)
			_mat.set_shader_parameter("edge_vignette", 0.22)
			_mat.set_shader_parameter("radial_vignette", 0.68)
			_rect.visible = true
		"title":
			_mat.set_shader_parameter("top_blur_end", 0.28)
			_mat.set_shader_parameter("bottom_blur_start", 0.78)
			_mat.set_shader_parameter("top_blur_frac", 0.010)
			_mat.set_shader_parameter("bottom_blur_frac", 0.012)
			_mat.set_shader_parameter("bokeh_highlight_boost", 0.22)
			_mat.set_shader_parameter("edge_vignette", 0.12)
			_mat.set_shader_parameter("radial_vignette", 0.22)
			_rect.visible = true
		_:
			_rect.visible = false
