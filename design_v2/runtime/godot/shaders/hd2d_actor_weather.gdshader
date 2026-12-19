shader_type spatial;
render_mode blend_mix, depth_draw_never, depth_test_default, cull_disabled, specular_schlick_ggx;
// LUDUS-HARNESS v8.8 — Weather-Reactive 2D Pixel Actor Shader (`HD2D-WEATHER-INTERACTION-01`)
// WebGL2 Compatibility-safe shaded BILLBOARD_FIXED_Y sprite material locked 100% pixel-for-pixel with
// `hd2d_occluded_silhouette.gdshader` (`render_priority = 2` over Pass 1 `render_priority = 1`):
//   - Wet clothing optical darkening (`wetness` top-down rain + `puddle_splash_wet` bottom-up hem/boots)
//     while preserving facial skin warmth & readability
//   - Glistening wet water-film rim highlight along upward-facing hat/hair/shoulder ledges + storm lightning rim flash
//   - Crisp pixel-stepped snow accumulation caps (`snow_frost`) on head, hat brim & shoulders
//   - In-plane stride & wind-gust posture lean (`lean_rad`) synchronized with the occlusion silhouette pass

uniform sampler2D sprite_tex : source_color, filter_nearest, repeat_disable;
uniform vec4 uv_bounds = vec4(0.0, 0.0, 1.0, 1.0);
uniform vec4 modulate_tint : source_color = vec4(1.0, 1.0, 1.0, 1.0);
uniform float wetness : hint_range(0.0, 1.0) = 0.0;
uniform float puddle_splash_wet : hint_range(0.0, 1.0) = 0.0;
uniform float snow_frost : hint_range(0.0, 1.0) = 0.0;
uniform float lightning_flash : hint_range(0.0, 1.0) = 0.0;
uniform float lean_rad : hint_range(-0.35, 0.35) = 0.0;

void vertex() {
	// Match Godot SpriteBase3D BILLBOARD_FIXED_Y + synchronized lean_rad with hd2d_occluded_silhouette.gdshader!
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
	// Local normal tilted slightly upward toward sky/lanterns so 3D DirectionalLight + OmniLights illuminate evenly
	NORMAL = normalize(vec3(0.0, 0.42, 0.91));
}

float sample_region_alpha(vec2 uv) {
	if (uv.x < uv_bounds.x || uv.x > uv_bounds.z || uv.y < uv_bounds.y || uv.y > uv_bounds.w) {
		return 0.0;
	}
	return texture(sprite_tex, uv).a;
}

float px_hash(vec2 p) {
	return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453);
}

void fragment() {
	if (UV.x < uv_bounds.x || UV.x > uv_bounds.z || UV.y < uv_bounds.y || UV.y > uv_bounds.w) {
		discard;
	}
	vec4 tex = texture(sprite_tex, UV);
	if (tex.a < 0.35) {
		discard;
	}

	vec2 tex_sz = max(vec2(textureSize(sprite_tex, 0)), vec2(1.0));
	vec2 texel = 1.0 / tex_sz;

	// Normalized height within frame: 0.0 = top of hat/head, 1.0 = boots/hem
	float h_frac = clamp((UV.y - uv_bounds.y) / max(0.0001, uv_bounds.w - uv_bounds.y), 0.0, 1.0);

	// Upward-facing silhouette ledge detection (hair crown, straw-hat brim, shoulders, cloaks)
	float up_a1 = sample_region_alpha(UV - vec2(0.0, texel.y));
	float up_a2 = sample_region_alpha(UV - vec2(0.0, texel.y * 2.0));
	float up_a3 = sample_region_alpha(UV - vec2(0.0, texel.y * 3.0));
	float up_a4 = sample_region_alpha(UV - vec2(0.0, texel.y * 4.0));
	float top_rim_tight = 1.0 - smoothstep(0.20, 0.48, min(up_a1, up_a2));
	float top_rim_ledge = 1.0 - smoothstep(0.20, 0.48, min(min(up_a1, up_a2), min(up_a3, up_a4)));

	// Preserve warm facial skin clarity while cloth darkens realistically when rain-soaked
	float is_skin = smoothstep(0.08, 0.22, tex.r - tex.b) * smoothstep(0.46, 0.24, h_frac) * step(tex.g, tex.r + 0.02);

	vec3 rgb = tex.rgb;
	vec3 out_emit = vec3(0.0);

	// 1. Wet Clothing Optics: top-down rain soaking + bottom-up puddle splash on hem/boots
	float rain_profile = mix(1.0, 0.80, smoothstep(0.18, 0.72, h_frac));
	float hem_profile = smoothstep(0.56, 0.94, h_frac) * puddle_splash_wet;
	float total_wet = clamp(max(wetness * rain_profile, hem_profile), 0.0, 1.0);

	if (total_wet > 0.01) {
		// Real wet fabric absorbs scattered light -> noticeably darker value + richer chroma saturation
		float cloth_mask = 1.0 - is_skin * 0.78;
		float darken = mix(1.0, 0.46, total_wet * cloth_mask);
		float luma = dot(rgb, vec3(0.299, 0.587, 0.114));
		rgb = mix(vec3(luma), rgb, 1.0 + 0.26 * total_wet * cloth_mask) * darken;
		// Cool wet indigo-slate absorption tint on deeply soaked garments
		rgb = mix(rgb, rgb * vec3(0.80, 0.90, 1.16), total_wet * 0.36 * cloth_mask);

		// Crisp glistening wet water-film rim along top shoulders/hat/hair catching rainlight & 2700K lanterns
		float shimmer = 0.82 + 0.18 * sin(TIME * 4.5 + UV.x * 48.0);
		float wet_rim = max(top_rim_tight, top_rim_ledge * 0.56) * total_wet * smoothstep(0.84, 0.14, h_frac);
		out_emit += vec3(0.62, 0.78, 0.98) * wet_rim * 0.62 * shimmer;
		// Electric cyan-white storm rim flash off wet shoulders/hair during lightning!
		out_emit += vec3(0.78, 0.94, 1.0) * max(top_rim_ledge, 0.16) * total_wet * lightning_flash * 1.25;
	}

	// 2. Crisp Pixel-Stepped Snow Accumulation on Head, Straw Hat Brim & Shoulders
	if (snow_frost > 0.02) {
		vec2 px_coord = floor(UV * tex_sz);
		float jitter = px_hash(px_coord * 0.5);
		float upper_mask = smoothstep(0.68, 0.40, h_frac);
		float snow_strength = top_rim_ledge * upper_mask * snow_frost * (0.84 + 0.32 * jitter);
		float snow_cap = smoothstep(0.26, 0.46, snow_strength);
		vec3 snow_col = mix(vec3(0.80, 0.89, 0.98), vec3(0.97, 0.99, 1.0), top_rim_tight);
		rgb = mix(rgb, snow_col, clamp(snow_cap * (0.76 + 0.24 * snow_frost), 0.0, 0.96));
		out_emit += vec3(0.32, 0.42, 0.56) * snow_cap * snow_frost * 0.36;
	}

	rgb *= modulate_tint.rgb;
	ALBEDO = rgb;
	// Keep wet roughness silky-damp (0.62) rather than mirror-plastic (0.20) so nearby 2700K lanterns never blow out faces!
	ROUGHNESS = mix(0.92, 0.62, total_wet);
	SPECULAR = mix(0.14, 0.42, total_wet);
	EMISSION = out_emit;
	ALPHA = 1.0;
}
