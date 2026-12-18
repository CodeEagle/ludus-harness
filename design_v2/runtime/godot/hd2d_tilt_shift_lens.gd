class_name HD2DTiltShiftLens
extends CanvasLayer
## LUDUS-HARNESS v7.5 — Single-Pass Early-Discard Tilt-Shift Miniature Bokeh Lens (`HD2D-TILTSHIFT-WEB-01`)
## Mounts a single full-rect shader at layer=0 that `discard`s the entire center 50% focal band:
##   1. Center playfield stays 100% untouched razor-sharp native pixels (ZERO center blur!)
##   2. Only ONE framebuffer copy per frame on mobile TBDR GPUs (50% less GPU stall than 2 strips).
##   3. WebGL2 Desktop, Mobile Safari/Chrome & Metal/Vulkan all display authentic Octopath tilt-shift depth!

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


func set_lens_mode(mode: String, is_mobile: bool = false, is_web: bool = false) -> void:
	_mode = mode
	if _mat == null:
		return
	var web_boost := 1.38 if is_web else 1.0
	var rings := 1 if is_mobile else 2
	_mat.set_shader_parameter("sample_rings", rings)

	match mode:
		"overworld":
			_mat.set_shader_parameter("top_blur_end", 0.27 if is_mobile else 0.30)
			_mat.set_shader_parameter("bottom_blur_start", 0.79 if is_mobile else 0.78)
			_mat.set_shader_parameter("top_blur_px", 5.0 * web_boost)
			_mat.set_shader_parameter("bottom_blur_px", 6.0 * web_boost)
			_mat.set_shader_parameter("bokeh_highlight_boost", 0.48)
			_mat.set_shader_parameter("edge_vignette", 0.16)
			_rect.visible = true
		"battle":
			_mat.set_shader_parameter("top_blur_end", 0.20)
			_mat.set_shader_parameter("bottom_blur_start", 0.81)
			_mat.set_shader_parameter("top_blur_px", 2.4 * web_boost)
			_mat.set_shader_parameter("bottom_blur_px", 5.4 * web_boost)
			_mat.set_shader_parameter("bokeh_highlight_boost", 0.25)
			_mat.set_shader_parameter("edge_vignette", 0.22)
			_rect.visible = true
		"title":
			_mat.set_shader_parameter("top_blur_end", 0.26)
			_mat.set_shader_parameter("bottom_blur_start", 0.80)
			_mat.set_shader_parameter("top_blur_px", 4.6 * web_boost)
			_mat.set_shader_parameter("bottom_blur_px", 5.0 * web_boost)
			_mat.set_shader_parameter("bokeh_highlight_boost", 0.44)
			_mat.set_shader_parameter("edge_vignette", 0.16)
			_rect.visible = true
		_:
			_rect.visible = false
