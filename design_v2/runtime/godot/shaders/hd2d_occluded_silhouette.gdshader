shader_type spatial;
render_mode unshaded, depth_test_disabled, depth_draw_never, blend_mix, cull_disabled;
// LUDUS-HARNESS v8.40 — WebGL2-Safe 2-Pass Clear-Interior Occluded Character Silhouette Rim Highlight (`HD2D-OCCLUSION-RIM-01`)
// Draws at render_priority = 1 strictly along the sprite's opaque outer-edge contour (`a >= 0.35`, interior discarded by default).
// The main lit AnimatedSprite3D draws immediately after at render_priority = 2 with normal depth testing:
//   - Unoccluded pixels pass depth test and overwrite Pass 1 100% pixel-for-pixel (zero halo artifact).
//   - Occluded pixels behind stalls, roofs, lanterns, trees, or pillars fail depth test in Pass 2,
//     allowing a crisp hollow warm-golden contour to shine cleanly through the obstacle without smudging roof tiles!

uniform sampler2D sprite_tex : source_color, filter_nearest, repeat_disable;
uniform vec4 uv_bounds = vec4(0.0, 0.0, 1.0, 1.0);
uniform vec4 rim_color : source_color = vec4(1.0, 0.86, 0.44, 0.96);
uniform vec4 fill_color : source_color = vec4(0.18, 0.34, 0.56, 0.0);
uniform float outline_px : hint_range(1.0, 4.0) = 2.0;
uniform float pulse_speed : hint_range(0.0, 8.0) = 3.2;
uniform float lean_rad : hint_range(-0.35, 0.35) = 0.0;
uniform float strength : hint_range(0.0, 1.0) = 1.0;

void vertex() {
	// Match Godot SpriteBase3D BILLBOARD_FIXED_Y + synchronized lean_rad so Pass 1 & Pass 2 align pixel-for-pixel!
	vec3 cam_forward = INV_VIEW_MATRIX[2].xyz;
	vec3 fwd_xz = normalize(vec3(cam_forward.x, 0.0, cam_forward.z));
	vec3 right_xz = normalize(cross(vec3(0.0, 1.0, 0.0), fwd_xz));
	vec3 up_axis = vec3(0.0, 1.0, 0.0);
	float cl = cos(lean_rad);
	float sl = sin(lean_rad);
	vec3 leaned_right = right_xz * cl + up_axis * sl;
	vec3 leaned_up = -right_xz * sl + up_axis * cl;
	mat4 bb_model = mat4(
		vec4(leaned_right * length(MODEL_MATRIX[0].xyz), 0.0),
		vec4(leaned_up * length(MODEL_MATRIX[1].xyz), 0.0),
		vec4(fwd_xz * length(MODEL_MATRIX[2].xyz), 0.0),
		MODEL_MATRIX[3]
	);
	MODELVIEW_MATRIX = VIEW_MATRIX * bb_model;
}

float sample_region_alpha(vec2 uv) {
	if (uv.x < uv_bounds.x || uv.x > uv_bounds.z || uv.y < uv_bounds.y || uv.y > uv_bounds.w) {
		return 0.0;
	}
	return texture(sprite_tex, uv).a;
}

void fragment() {
	if (strength < 0.01) {
		discard;
	}
	float a = sample_region_alpha(UV);
	if (a < 0.35) {
		discard;
	}

	vec2 texel = outline_px / max(vec2(textureSize(sprite_tex, 0)), vec2(1.0));
	float nb_min = 1.0;
	nb_min = min(nb_min, sample_region_alpha(UV + vec2( texel.x,  0.0)));
	nb_min = min(nb_min, sample_region_alpha(UV + vec2(-texel.x,  0.0)));
	nb_min = min(nb_min, sample_region_alpha(UV + vec2( 0.0,  texel.y)));
	nb_min = min(nb_min, sample_region_alpha(UV + vec2( 0.0, -texel.y)));
	nb_min = min(nb_min, sample_region_alpha(UV + vec2( texel.x,  texel.y)));
	nb_min = min(nb_min, sample_region_alpha(UV + vec2(-texel.x,  texel.y)));
	nb_min = min(nb_min, sample_region_alpha(UV + vec2( texel.x, -texel.y)));
	nb_min = min(nb_min, sample_region_alpha(UV + vec2(-texel.x, -texel.y)));

	float is_rim = 1.0 - smoothstep(0.20, 0.45, nb_min);
	float pulse = 0.88 + 0.12 * sin(TIME * pulse_speed);
	vec3 col = mix(fill_color.rgb, rim_color.rgb * (1.35 * pulse), is_rim);
	float out_a = mix(fill_color.a, rim_color.a, is_rim) * strength;
	if (out_a < 0.02) {
		discard;
	}

	ALBEDO = col;
	ALPHA = out_a;
}
