class_name HD2DTiltShiftLens
extends CanvasLayer
## LUDUS-HARNESS v7.4 — Universal Cross-Renderer Tilt-Shift Miniature Bokeh Lens (`HD2D-TILTSHIFT-WEB-01`)
## Renders at CanvasLayer layer=1 (strictly ABOVE 3D world, strictly BELOW all HUD/UI layers >= 10)
## so WebGL2 Desktop, WebGL2 Mobile Safari/Chrome, AND Metal/Vulkan all share lush Octopath tilt-shift DoF!

const SHADER_PATH := "res://shaders/tilt_shift_dof.gdshader"

var _rect := ColorRect.new()
var _mat: ShaderMaterial = null
var _mode: String = "overworld"


func _ready() -> void:
	layer = 0
	_rect.name = "TiltShiftBokehOverlay"
	_rect.set_anchors_preset(Control.PRESET_FULL_RECT)
	_rect.mouse_filter = Control.MOUSE_FILTER_IGNORE

	var sh := ResourceLoader.load(SHADER_PATH) as Shader
	if sh != null:
		_mat = ShaderMaterial.new()
		_mat.shader = sh
		_rect.material = _mat
		add_child(_rect)
		set_lens_mode("title")


func set_lens_mode(mode: String, is_mobile: bool = false, is_web: bool = false) -> void:
	_mode = mode
	if _mat == null:
		return
	# WebGL2 lacks native hardware CameraAttributesPractical DoF, so boost screen-space tilt-shift there!
	var web_boost := 1.45 if is_web else 1.0
	var mob_scale := 0.78 if is_mobile else 1.0
	_mat.set_shader_parameter("sample_rings", 1 if is_mobile else 2)

	match mode:
		"overworld":
			# Classic Octopath miniature town diorama: crisp center plaza, dreamy blurred skyline & foreground!
			_mat.set_shader_parameter("focus_center_y", 0.55)
			_mat.set_shader_parameter("focus_half_band", 0.16)
			_mat.set_shader_parameter("top_blur_strength", 4.6 * web_boost * mob_scale)
			_mat.set_shader_parameter("bottom_blur_strength", 5.8 * web_boost * mob_scale)
			_mat.set_shader_parameter("bokeh_highlight_boost", 0.55)
			_mat.set_shader_parameter("vignette_strength", 0.18)
			_rect.visible = true
		"battle":
			# Theatrical side-stage battle: sharp Boss + Heroes center, blurred rocky bottom sill & subtle upper cavern!
			_mat.set_shader_parameter("focus_center_y", 0.52)
			_mat.set_shader_parameter("focus_half_band", 0.24)
			_mat.set_shader_parameter("top_blur_strength", 2.0 * web_boost * mob_scale)
			_mat.set_shader_parameter("bottom_blur_strength", 5.2 * web_boost * mob_scale)
			_mat.set_shader_parameter("bokeh_highlight_boost", 0.30)
			_mat.set_shader_parameter("vignette_strength", 0.22)
			_rect.visible = true
		"title":
			_mat.set_shader_parameter("focus_center_y", 0.56)
			_mat.set_shader_parameter("focus_half_band", 0.17)
			_mat.set_shader_parameter("top_blur_strength", 4.4 * web_boost * mob_scale)
			_mat.set_shader_parameter("bottom_blur_strength", 5.0 * web_boost * mob_scale)
			_mat.set_shader_parameter("bokeh_highlight_boost", 0.52)
			_mat.set_shader_parameter("vignette_strength", 0.20)
			_rect.visible = true
		_:
			_rect.visible = false
