class_name HD2DTiltShiftLens
extends CanvasLayer
## LUDUS-HARNESS v7.6 — Resolution-Independent 12-Tap Golden-Angle Vogel Disk Tilt-Shift Lens (`HD2D-TILTSHIFT-WEB-01`)
## Mounts a single full-rect shader at layer=0 that `discard`s the entire center focal band:
##   1. Center playfield stays 100% untouched razor-sharp native pixels (ZERO center blur!)
##   2. Resolution-independent blur fractions (% of viewport height) look identical on 720p, 1440p & mobile!
##   3. True 12-tap golden-angle Vogel disk + elliptical radial vignette match Octopath miniature optics.

const SHADER_PATH := "res://shaders/tilt_shift_dof.gdshader"

var _rect := ColorRect.new()
var _mat: ShaderMaterial = null
var _mode: String = "overworld"


func _ready() -> void:
	layer = 0
	var sh := ResourceLoader.load(SHADER_PATH) as Shader
	if sh == null:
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

	_mat.set_shader_parameter("mobile_fast_mode", is_mobile)
	match mode:
		"overworld":
			_mat.set_shader_parameter("top_blur_end", 0.16 if is_mobile else 0.24)
			_mat.set_shader_parameter("bottom_blur_start", 0.85 if is_mobile else 0.81)
			_mat.set_shader_parameter("top_blur_frac", 0.0072 if is_mobile else 0.0105)
			_mat.set_shader_parameter("bottom_blur_frac", 0.0076 if is_mobile else 0.0110)
			_mat.set_shader_parameter("bokeh_highlight_boost", 0.28 if is_mobile else 0.36)
			_mat.set_shader_parameter("edge_vignette", 0.08 if is_mobile else 0.09)
			_mat.set_shader_parameter("radial_vignette", 0.18 if is_mobile else 0.22)
			_rect.visible = true
		"battle":
			_mat.set_shader_parameter("top_blur_end", 0.16 if is_mobile else 0.24)
			_mat.set_shader_parameter("bottom_blur_start", 0.86 if is_mobile else 0.84)
			_mat.set_shader_parameter("top_blur_frac", 0.005 if is_mobile else 0.006)
			_mat.set_shader_parameter("bottom_blur_frac", 0.011 if is_mobile else 0.016)
			_mat.set_shader_parameter("bokeh_highlight_boost", 0.18)
			_mat.set_shader_parameter("edge_vignette", 0.18 if is_mobile else 0.22)
			_mat.set_shader_parameter("radial_vignette", 0.48 if is_mobile else 0.68)
			_rect.visible = true
		"title":
			_mat.set_shader_parameter("top_blur_end", 0.20 if is_mobile else 0.28)
			_mat.set_shader_parameter("bottom_blur_start", 0.84 if is_mobile else 0.78)
			_mat.set_shader_parameter("top_blur_frac", 0.008 if is_mobile else 0.010)
			_mat.set_shader_parameter("bottom_blur_frac", 0.009 if is_mobile else 0.012)
			_mat.set_shader_parameter("bokeh_highlight_boost", 0.20)
			_mat.set_shader_parameter("edge_vignette", 0.10 if is_mobile else 0.12)
			_mat.set_shader_parameter("radial_vignette", 0.18 if is_mobile else 0.22)
			_rect.visible = true
		_:
			_rect.visible = false
