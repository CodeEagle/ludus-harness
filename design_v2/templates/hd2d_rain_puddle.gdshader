shader_type spatial;
render_mode blend_mix, depth_draw_never, depth_test_default, cull_back, specular_schlick_ggx;
// LUDUS-HARNESS v8.8 — Mirror-Reflective Ground Rain Puddle, Footstep Ripples & Winter Ice (`HD2D-WEATHER-INTERACTION-01`)
// WebGL2 Compatibility-safe spatial shader for cobblestone/roadway depressions:
//   - Organic multi-octave noise puddle shoreline + dark wet damp stone fringe around water edge
//   - Dark mirror-reflective water depth catching warm 2700K lantern/window reflection lobes + Fresnel sky sheen
//   - Concentric raindrop impact ripples strictly inside liquid water (`rain_intensity`)
//   - Interactive expanding character footstep wave (`actor_ripple.xy` = world XZ, `z` = impact time, `w` = strength)
//   - Smooth winter freeze transition (`freeze_amount`) into frosted crystalline ice in snow weather

uniform float puddle_amount : hint_range(0.0, 1.0) = 0.86;
uniform float rain_intensity : hint_range(0.0, 1.0) = 0.85;
uniform float freeze_amount : hint_range(0.0, 1.0) = 0.0;
uniform float lightning_flash : hint_range(0.0, 1.0) = 0.0;
uniform vec3 warm_reflect_color : source_color = vec3(1.0, 0.74, 0.34);
uniform vec3 sky_reflect_color : source_color = vec3(0.12, 0.22, 0.40);
uniform vec3 lantern_world_pos = vec3(-3.8, 2.2, 1.8);
uniform vec4 actor_ripple = vec4(0.0, 0.0, -99.0, 0.0);
uniform float controller_time = 0.0;
uniform float puddle_seed = 1.0;

varying vec3 v_world_pos;

float p_hash(vec2 p) {
	p = fract(p * vec2(123.34, 456.21));
	p += dot(p, p + 45.32);
	return fract(p.x * p.y);
}

float p_noise(vec2 p) {
	vec2 i = floor(p);
	vec2 f = fract(p);
	f = f * f * (3.0 - 2.0 * f);
	return mix(
		mix(p_hash(i), p_hash(i + vec2(1.0, 0.0)), f.x),
		mix(p_hash(i + vec2(0.0, 1.0)), p_hash(i + vec2(1.0, 1.0)), f.x),
		f.y
	);
}

float p_fbm(vec2 p) {
	float v = 0.0;
	float a = 0.52;
	for (int i = 0; i < 3; i++) {
		v += a * p_noise(p);
		p = p * 2.07 + vec2(5.3, 2.9);
		a *= 0.48;
	}
	return v;
}

float puddle_rain_ring(vec2 w_uv, float t) {
	vec2 cid = floor(w_uv);
	vec2 f = fract(w_uv) - 0.5;
	float h = p_hash(cid);
	float ph = fract(t * (0.72 + h * 0.42) + h);
	vec2 ctr = (vec2(p_hash(cid + 13.7), p_hash(cid + 29.1)) - 0.5) * 0.44;
	float d = length(f - ctr);
	float rr = ph * 0.46;
	float ring1 = smoothstep(0.042, 0.0, abs(d - rr)) * (1.0 - ph) * (1.0 - ph);
	float ring2 = smoothstep(0.032, 0.0, abs(d - rr * 0.62)) * (1.0 - ph) * 0.45;
	return ring1 + ring2;
}

void vertex() {
	v_world_pos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
}

void fragment() {
	float eff_fill = max(puddle_amount, freeze_amount * 0.72);
	if (eff_fill < 0.02) {
		discard;
	}

	vec2 q = UV * 2.0 - 1.0;
	float rad = length(q * vec2(1.0, 1.06));
	float n_shape = p_fbm(v_world_pos.xz * 1.15 + vec2(puddle_seed * 3.7, puddle_seed * 1.9));
	float n_fine = p_noise(v_world_pos.xz * 4.8 + vec2(1.4, 6.2));
	// Organic cobblestone-depression silhouette that expands smoothly as puddle_amount rises
	float radius_limit = mix(0.28, 0.88, eff_fill);
	float field = rad - (n_shape - 0.46) * 0.48;

	float liquid_mask = smoothstep(radius_limit, radius_limit - 0.10, field);
	float damp_fringe = smoothstep(radius_limit + 0.18, radius_limit - 0.04, field) * (1.0 - liquid_mask * 0.85);
	float combined_mask = clamp(max(liquid_mask, damp_fringe), 0.0, 1.0);
	if (combined_mask < 0.015) {
		discard;
	}

	float liquid_state = clamp(1.0 - freeze_amount, 0.0, 1.0);
	float t = TIME;

	// Dual-layer concentric raindrop impact rings strictly inside the liquid puddle
	float rain_rings = (
		puddle_rain_ring(v_world_pos.xz * 1.85, t * 1.05) +
		puddle_rain_ring(v_world_pos.xz * 2.65 + vec2(4.2, 7.9), t * 1.28 + 0.35)
	) * rain_intensity * liquid_state;

	// Interactive character footstep ripple ring wave expanding from actor_ripple.xy
	float step_wave = 0.0;
	float step_age = controller_time - actor_ripple.z;
	if (actor_ripple.w > 0.01 && step_age >= 0.0 && step_age < 1.25 && liquid_state > 0.15) {
		float d_step = length(v_world_pos.xz - actor_ripple.xy);
		float wave_r = step_age * 2.15 + 0.08;
		float decay = (1.0 - step_age / 1.25);
		float w1 = smoothstep(0.11, 0.0, abs(d_step - wave_r)) * decay;
		float w2 = smoothstep(0.08, 0.0, abs(d_step - max(0.0, wave_r - 0.24))) * decay * 0.65;
		step_wave = (w1 + w2) * actor_ripple.w * liquid_state;
	}

	float micro_wave = (sin(v_world_pos.x * 8.5 + t * 2.6) * cos(v_world_pos.z * 7.8 - t * 2.1)) * 0.04 * liquid_state;
	float ripple_total = clamp(rain_rings * 0.95 + step_wave * 1.45, 0.0, 1.8);

	// Perturb normal for crisp mirror specular glints
	vec3 n_pert = normalize(vec3(
		(micro_wave + ripple_total * 0.22) * sin(v_world_pos.x * 12.0 + t * 5.0),
		1.0,
		(micro_wave + ripple_total * 0.22) * cos(v_world_pos.z * 12.0 - t * 4.5)
	));
	NORMAL = normalize(mix(NORMAL, n_pert, liquid_mask * (0.55 * liquid_state + 0.15)));

	float fresnel = pow(1.0 - clamp(dot(normalize(NORMAL), normalize(VIEW)), 0.0, 1.0), 2.4);

	// Directional warm lantern / glowing window reflection lobe warped by puddle ripples (localized bands inside dark mirror water!)
	vec2 to_lantern = v_world_pos.xz - lantern_world_pos.xz;
	float warp = (micro_wave * 4.5 + ripple_total * 0.20);
	float refl_dist = length(vec2(to_lantern.x * 0.95 + warp, to_lantern.y * 0.55));
	float wave_bands = 0.55 + 0.45 * sin(v_world_pos.z * 11.5 + t * 3.8 + n_fine * 5.0 + ripple_total * 3.0);
	float lantern_lobe = exp(-refl_dist * refl_dist * 0.68) * wave_bands;
	float center_shimmer = exp(-rad * rad * 2.6) * (0.24 + 0.18 * n_fine) * wave_bands;
	float warm_refl = clamp(lantern_lobe * 0.88 + center_shimmer * 0.45, 0.0, 1.0) * liquid_state;

	// Deep mirror-dark liquid puddle base contrasting unmistakably with matte cobblestone around it
	vec3 water_col = mix(vec3(0.010, 0.024, 0.056), sky_reflect_color * 0.72, clamp(fresnel * 0.78 + 0.12, 0.0, 1.0));
	water_col = mix(water_col, warm_reflect_color * 0.78, clamp(warm_refl * 0.42, 0.0, 0.58));

	// Frosted winter ice blend when snow weather freezes standing water
	vec3 ice_col = mix(vec3(0.36, 0.52, 0.72), vec3(0.70, 0.82, 0.94), clamp(n_fine * 0.72 + fresnel * 0.48, 0.0, 1.0));
	float ice_crack = smoothstep(0.46, 0.50, abs(n_shape - 0.50)) * 0.34 * freeze_amount;
	ice_col += vec3(0.24, 0.32, 0.42) * ice_crack;

	vec3 mirror_col = mix(water_col, ice_col, freeze_amount);
	// Dark porous soaked-stone rim around the water edge
	vec3 damp_col = vec3(0.018, 0.025, 0.042);

	vec3 final_albedo = mix(damp_col, mirror_col, liquid_mask);
	float water_alpha = liquid_mask * clamp(0.86 * eff_fill + fresnel * 0.10, 0.0, 0.93);
	float fringe_alpha = damp_fringe * 0.54 * eff_fill;
	float out_alpha = clamp(max(water_alpha, fringe_alpha), 0.0, 0.94);

	vec3 ring_glow = vec3(0.84, 0.94, 1.0) * (rain_rings * 0.52 + step_wave * 1.10) * liquid_mask;
	vec3 warm_emit = warm_reflect_color * warm_refl * (0.28 + 0.18 * fresnel) * liquid_mask;
	vec3 storm_emit = vec3(0.56, 0.78, 1.0) * lightning_flash * (0.20 + 0.36 * fresnel) * (0.65 + 0.35 * wave_bands) * liquid_mask;
	vec3 ice_sparkle = vec3(0.76, 0.88, 1.0) * pow(n_fine, 5.5) * freeze_amount * 0.32 * liquid_mask;

	ALBEDO = final_albedo;
	ROUGHNESS = mix(0.42, mix(0.06, 0.22, freeze_amount), liquid_mask);
	METALLIC = mix(0.0, mix(0.14, 0.06, freeze_amount), liquid_mask);
	SPECULAR = mix(0.32, 0.92, liquid_mask);
	EMISSION = warm_emit + ring_glow + storm_emit + ice_sparkle;
	ALPHA = out_alpha;
}
