shader_type spatial;
render_mode blend_mix, depth_draw_never, depth_test_default, cull_back, specular_schlick_ggx;
// LUDUS-HARNESS v8.6 — Universal World-Surface Weather Accumulation & Wetness Next-Pass (`HD2D-WEATHER-SYS-01`)
// Attach as `next_pass` on terrain, bridge, building, roof, stall & lantern materials (WebGL2 Compatibility safe):
//   - `weather_snow`: piles organic noise-masked blue-white snow onto upward-facing surfaces (`world_normal.y > 0.56`)
//     with a subtle cool-indigo underside thickness rim & warm-walkway melt variation.
//   - `weather_wet`: adds rain-damp darkening + shimmering puddle specular sheen picking up lantern & lightning glow.
//   - `lightning_flash`: illuminates wet roofs & flagstones with an instant cold cyan-white storm sheen.

uniform float weather_wet : hint_range(0.0, 1.0) = 0.0;
uniform float weather_snow : hint_range(0.0, 1.0) = 0.0;
uniform float lightning_flash : hint_range(0.0, 1.0) = 0.0;

varying vec3 v_world_pos;
varying vec3 v_world_normal;

float s_hash(vec2 p) {
	return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453123);
}

float s_noise(vec2 p) {
	vec2 i = floor(p);
	vec2 f = fract(p);
	f = f * f * (3.0 - 2.0 * f);
	return mix(
		mix(s_hash(i), s_hash(i + vec2(1.0, 0.0)), f.x),
		mix(s_hash(i + vec2(0.0, 1.0)), s_hash(i + vec2(1.0, 1.0)), f.x),
		f.y
	);
}

void vertex() {
	v_world_pos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	v_world_normal = normalize((MODEL_MATRIX * vec4(NORMAL, 0.0)).xyz);
}

void fragment() {
	if (weather_snow < 0.01 && weather_wet < 0.01 && lightning_flash < 0.01) {
		discard;
	}

	float ny = clamp(v_world_normal.y, 0.0, 1.0);
	float n_macro = s_noise(v_world_pos.xz * 0.65);
	float n_micro = s_noise(v_world_pos.xz * 2.8 + vec2(3.1, 7.4));
	float n = n_macro * 0.62 + n_micro * 0.38;

	vec3 out_albedo = vec3(0.0);
	vec3 out_emission = vec3(0.0);
	float out_alpha = 0.0;
	float out_rough = 0.85;
	float out_spec = 0.25;

	// 1. Dynamic Snow Accumulation on upward-facing roofs, bridge steps, lantern caps & ground verges!
	if (weather_snow > 0.01) {
		// Elevate coverage slightly on elevated roofs/caps (y > 0.6) vs warm foot-trodden street center (z near 0)
		float roof_bias = smoothstep(0.35, 1.6, v_world_pos.y) * 0.24;
		float road_melt = (1.0 - smoothstep(0.6, 2.2, abs(v_world_pos.z))) * (1.0 - smoothstep(0.1, 0.45, v_world_pos.y)) * 0.22;
		float threshold = mix(1.05, 0.46, weather_snow) - roof_bias + road_melt;
		float snow_val = ny + (n - 0.5) * 0.34;
		float snow_mask = smoothstep(threshold, threshold + 0.16, snow_val) * smoothstep(0.42, 0.64, ny);
		// Subtle cool-indigo thickness rim right along the melted edge of the snow blanket
		float rim_mask = smoothstep(threshold - 0.07, threshold, snow_val) * (1.0 - snow_mask) * smoothstep(0.42, 0.64, ny);

		vec3 snow_col = mix(vec3(0.52, 0.62, 0.78), vec3(0.76, 0.84, 0.94), 0.35 + 0.65 * n_micro);
		vec3 rim_col = vec3(0.22, 0.32, 0.48);
		float s_alpha = clamp(snow_mask * 0.62 * weather_snow + rim_mask * 0.28 * weather_snow, 0.0, 0.66);
		out_albedo = mix(rim_col, snow_col, snow_mask / max(snow_mask + rim_mask, 0.001));
		// Subtle moonlit frost glint without blowing out roof tile & cobblestone micro-relief!
		float sparkle = pow(n_micro, 7.0) * snow_mask * weather_snow * 0.26;
		out_emission += vec3(0.56, 0.70, 0.88) * (snow_mask * 0.03 * weather_snow + sparkle);
		out_alpha = max(out_alpha, s_alpha);
		out_rough = 0.84;
	}

	// 2. Rain Wetness: damp surface darkening + reflective rain puddle patches + Fresnel glare!
	if (weather_wet > 0.01 && weather_snow < 0.35) {
		float flat_mask = smoothstep(0.72, 0.92, ny);
		float puddle = smoothstep(0.56, 0.76, n_macro + 0.18 * sin(v_world_pos.x * 1.3 + v_world_pos.z * 0.9)) * flat_mask;
		float ripple_glint = 0.5 + 0.5 * sin(v_world_pos.x * 9.0 + TIME * 4.2 + n_micro * 6.0);
		float fresnel = pow(1.0 - clamp(dot(normalize(NORMAL), normalize(VIEW)), 0.0, 1.0), 3.0);

		float wet_darken = flat_mask * 0.22 * weather_wet;
		float sheen = (puddle * (0.28 + 0.22 * ripple_glint) + flat_mask * fresnel * 0.22) * weather_wet;

		vec3 wet_col = mix(vec3(0.03, 0.05, 0.09), vec3(0.30, 0.40, 0.54), clamp(sheen * 1.6, 0.0, 1.0));
		float w_alpha = clamp(wet_darken + sheen * 0.55, 0.0, 0.44);
		if (w_alpha > out_alpha) {
			out_albedo = wet_col;
			out_alpha = w_alpha;
			out_rough = 0.26;
			out_spec = 0.82;
		}
		// Warm ambient puddle bounce + cool sky sheen
		out_emission += vec3(0.42, 0.54, 0.72) * puddle * fresnel * weather_wet * 0.18;
	}

	// 3. Storm Lightning Specular Glaze across all wet upward roofs & stones!
	if (lightning_flash > 0.01) {
		float fl = lightning_flash * smoothstep(0.35, 0.95, ny) * (0.22 + 0.45 * n_micro);
		out_emission += vec3(0.68, 0.86, 1.0) * fl * 1.15;
		out_alpha = max(out_alpha, clamp(fl * 0.45, 0.0, 0.42));
	}

	if (out_alpha < 0.012 && length(out_emission) < 0.01) {
		discard;
	}

	ALBEDO = out_albedo;
	EMISSION = out_emission;
	ROUGHNESS = out_rough;
	SPECULAR = out_spec;
	ALPHA = clamp(out_alpha, 0.0, 0.90);
}
