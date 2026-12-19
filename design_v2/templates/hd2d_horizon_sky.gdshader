shader_type spatial;
render_mode unshaded, depth_draw_opaque, cull_back, fog_disabled;
// LUDUS-HARNESS v8.10 — Time-of-Day Dynamic Horizon Mountain & Sky Backdrop (`HD2D-DAYNIGHT-CYCLE-01`)
// `fog_disabled` guarantees crisp azure sky & alpine mountain silhouettes free of distance-fog smog!

uniform sampler2D horizon_tex : source_color, filter_linear_mipmap_anisotropic, repeat_disable;
uniform vec3 sky_top_color : source_color = vec3(0.05, 0.08, 0.18);
uniform vec3 sky_horizon_color : source_color = vec3(0.14, 0.22, 0.36);
uniform vec3 ridge_color : source_color = vec3(0.06, 0.10, 0.18);
uniform float daylight_factor : hint_range(0.0, 1.0) = 0.0;
uniform float storm_dim : hint_range(0.0, 1.0) = 0.0;

float h_hash(vec2 p) {
	return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453);
}

float h_noise(vec2 p) {
	vec2 i = floor(p);
	vec2 f = fract(p);
	f = f * f * (3.0 - 2.0 * f);
	return mix(
		mix(h_hash(i), h_hash(i + vec2(1.0, 0.0)), f.x),
		mix(h_hash(i + vec2(0.0, 1.0)), h_hash(i + vec2(1.0, 1.0)), f.x),
		f.y
	);
}

void fragment() {
	vec3 tex = texture(horizon_tex, UV).rgb;
	// Procedural rolling mountain ridge silhouettes (far mist ridge + closer pine ridge)
	float r_far = 0.56 + 0.08 * sin(UV.x * 9.0 + 0.8) + 0.04 * cos(UV.x * 21.0);
	float r_near = 0.67 + 0.06 * sin(UV.x * 13.0 + 2.4) + 0.03 * sin(UV.x * 29.0);
	float is_far_ridge = smoothstep(r_far - 0.02, r_far + 0.02, UV.y);
	float is_near_ridge = smoothstep(r_near - 0.02, r_near + 0.02, UV.y);

	// Soft drifting daytime / sunset clouds in upper sky
	float cl1 = h_noise(vec2(UV.x * 8.0 + TIME * 0.015, UV.y * 5.0));
	float cl2 = h_noise(vec2(UV.x * 16.0 + TIME * 0.024, UV.y * 9.0 + 3.1));
	float cloud = smoothstep(0.52, 0.84, cl1 * 0.65 + cl2 * 0.35) * smoothstep(0.58, 0.14, UV.y);

	vec3 sky = mix(sky_top_color, sky_horizon_color, smoothstep(0.05, 0.66, UV.y));
	vec3 cloud_col = mix(sky_horizon_color * 1.15, vec3(0.98, 0.98, 1.0), 0.55 * daylight_factor);
	sky = mix(sky, cloud_col, cloud * (0.45 * daylight_factor + 0.18));

	vec3 far_r_col = mix(ridge_color, sky_horizon_color, 0.34);
	vec3 col = mix(sky, far_r_col, is_far_ridge);
	col = mix(col, ridge_color, is_near_ridge);
	// Blend subtle hand-painted night horizon texture detail at night while keeping vivid daytime/sunset sky!
	col = mix(mix(tex, col, 0.42), col, clamp(daylight_factor * 1.15 + 0.25, 0.0, 1.0));
	col *= mix(1.0, 0.58, storm_dim);
	ALBEDO = col;
}
