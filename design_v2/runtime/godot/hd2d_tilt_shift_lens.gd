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
			_mat.set_shader_parameter("top_blur_end", 0.09 if is_mobile else 0.11)
			_mat.set_shader_parameter("bottom_blur_start", 0.91 if is_mobile else 0.89)
			_mat.set_shader_parameter("top_blur_frac", 0.0038 if is_mobile else 0.0046)
			_mat.set_shader_parameter("bottom_blur_frac", 0.0042 if is_mobile else 0.0050)
			_mat.set_shader_parameter("bokeh_highlight_boost", 0.22 if is_mobile else 0.30)
			_mat.set_shader_parameter("edge_vignette", 0.06)
			_mat.set_shader_parameter("radial_vignette", 0.14)
			_rect.visible = true
		"battle":
			_mat.set_shader_parameter("top_blur_end", 0.08 if is_mobile else 0.10)
			_mat.set_shader_parameter("bottom_blur_start", 0.92 if is_mobile else 0.90)
			_mat.set_shader_parameter("top_blur_frac", 0.0035)
			_mat.set_shader_parameter("bottom_blur_frac", 0.0052)
			_mat.set_shader_parameter("bokeh_highlight_boost", 0.16)
			_mat.set_shader_parameter("edge_vignette", 0.14)
			_mat.set_shader_parameter("radial_vignette", 0.34)
			_rect.visible = true
		"title":
			_mat.set_shader_parameter("top_blur_end", 0.10 if is_mobile else 0.13)
			_mat.set_shader_parameter("bottom_blur_start", 0.90 if is_mobile else 0.88)
			_mat.set_shader_parameter("top_blur_frac", 0.0044)
			_mat.set_shader_parameter("bottom_blur_frac", 0.0052)
			_mat.set_shader_parameter("bokeh_highlight_boost", 0.18)
			_mat.set_shader_parameter("edge_vignette", 0.08)
			_mat.set_shader_parameter("radial_vignette", 0.16)
			_rect.visible = true
		"dialogue":
			_mat.set_shader_parameter("top_blur_end", 0.05)
			_mat.set_shader_parameter("bottom_blur_start", 0.95)
			_mat.set_shader_parameter("top_blur_frac", 0.0025)
			_mat.set_shader_parameter("bottom_blur_frac", 0.0025)
			_mat.set_shader_parameter("bokeh_highlight_boost", 0.10)
			_mat.set_shader_parameter("edge_vignette", 0.05)
			_mat.set_shader_parameter("radial_vignette", 0.12)
			_rect.visible = true
		_:
			_rect.visible = false
