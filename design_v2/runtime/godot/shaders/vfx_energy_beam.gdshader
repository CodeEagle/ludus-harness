shader_type spatial;
render_mode blend_add, depth_draw_never, cull_disabled, unshaded;
// HD2D-VFX-BEAM-01: Multi-mode procedural energy beam, blade ribbon smear,
// jagged lightning arc, sacred talisman/sonic stream, and blazing flame/void wake.
// WebGL2 / GL Compatibility safe; strictly overexposure-capped (ALPHA <= peak_alpha <= 0.52)
// with internal negative-space erosion during fade-out for actor silhouette clarity.

uniform vec3 core_color : source_color = vec3(1.0, 0.97, 0.86);
uniform vec3 aura_color : source_color = vec3(0.32, 0.88, 1.0);
uniform float progress : hint_range(0.0, 1.0) = 0.5;
uniform float beam_mode : hint_range(0.0, 3.0) = 0.0;
uniform float peak_alpha : hint_range(0.05, 0.60) = 0.48;
uniform float scroll_speed : hint_range(0.5, 16.0) = 6.0;

float eb_hash1(float n) {
	return fract(sin(n * 127.1 + 311.7) * 43758.5453123);
}

float eb_hash2(vec2 p) {
	return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453123);
}

float eb_noise1(float x) {
	float i = floor(x);
	float f = fract(x);
	f = f * f * (3.0 - 2.0 * f);
	return mix(eb_hash1(i), eb_hash1(i + 1.0), f);
}

float eb_noise2(vec2 p) {
	vec2 i = floor(p);
	vec2 f = fract(p);
	f = f * f * (3.0 - 2.0 * f);
	float a = eb_hash2(i);
	float b = eb_hash2(i + vec2(1.0, 0.0));
	float c = eb_hash2(i + vec2(0.0, 1.0));
	float d = eb_hash2(i + vec2(1.0, 1.0));
	return mix(mix(a, b, f.x), mix(c, d, f.x), f.y);
}

float eb_fbm1(float x) {
	float v = 0.0;
	v += (eb_noise1(x) - 0.5) * 0.56;
	v += (eb_noise1(x * 2.17 + 7.3) - 0.5) * 0.28;
	v += (eb_noise1(x * 4.53 + 19.1) - 0.5) * 0.14;
	return v;
}

void fragment() {
	float x = clamp(UV.x, 0.0, 1.0);
	float y = UV.y * 2.0 - 1.0;
	float t_scroll = TIME * scroll_speed;

	// Longitudinal sweep envelope:
	// At default progress = 0.5 the beam spans full length cleanly;
	// animating progress 0.0 -> 1.0 sweeps leading edge forward then trails out.
	float head = clamp(progress * 1.65 + 0.18, 0.0, 1.18);
	float tail = max(0.0, (progress - 0.48) * 1.95);
	float lead_mask = 1.0 - smoothstep(head - 0.14, head, x);
	float tail_mask = smoothstep(tail, tail + 0.18, x);
	float end_taper = smoothstep(0.0, 0.08, x) * smoothstep(1.0, 0.91, x);
	float life_env = smoothstep(0.0, 0.06, progress) * (1.0 - smoothstep(0.84, 1.0, progress));
	float sweep_mask = lead_mask * tail_mask * end_taper * life_env;
	if (sweep_mask < 0.004) {
		discard;
	}

	float density = 0.0;
	float core_weight = 0.0;

	if (beam_mode < 0.5) {
		// Mode 0.0: Calligraphic blade ribbon / sword-qi smear
		float arc_belly = sin(x * 3.14159265);
		float curve_y = (arc_belly - 0.5) * 0.18;
		float d = abs(y - curve_y);
		float half_w = mix(0.05, 0.28, arc_belly) * (0.72 + 0.28 * x);

		float core_d = d / max(0.014, half_w * 0.28);
		float aura_d = d / max(0.032, half_w);
		float tip_d = d / 0.11;
		float core = exp(-(core_d * core_d));
		float aura = exp(-(aura_d * aura_d));
		float striation = 0.78 + 0.22 * sin((y - curve_y) * 28.0 + x * 7.5 - t_scroll * 1.2);
		float tip_spark = smoothstep(0.68, 0.96, x) * exp(-(tip_d * tip_d)) * 0.35;

		density = clamp((aura * 0.78 + core * 0.56 + tip_spark) * striation, 0.0, 1.0);
		core_weight = clamp(core * 0.95 + tip_spark * 0.65, 0.0, 1.0);
	} else if (beam_mode < 1.5) {
		// Mode 1.0: Jagged plasma lightning arc with forked sub-channel
		float snap_t = floor(TIME * max(12.0, scroll_speed * 2.4)) * 0.37;
		float bolt_y = eb_fbm1(x * 6.8 - t_scroll * 0.65 + snap_t) * 0.92;
		float fork_y = eb_fbm1(x * 11.4 + 5.7 - t_scroll * 0.95 - snap_t) * 1.18;
		float d_main = abs(y - bolt_y);
		float d_fork = abs(y - fork_y);

		float main_core = exp(-d_main * 24.0);
		float main_corona = exp(-d_main * 6.2) * 0.64;
		float fork_core = exp(-d_fork * 28.0) * 0.52;
		float fork_corona = exp(-d_fork * 8.5) * 0.26;
		float flicker = 0.84 + 0.16 * sin(TIME * 34.0 + x * 11.0);

		density = clamp((main_core + main_corona + fork_core + fork_corona) * flicker, 0.0, 1.0);
		core_weight = clamp(main_core * 1.05 + fork_core * 0.70, 0.0, 1.0);
	} else if (beam_mode < 2.5) {
		// Mode 2.0: Sacred talisman / intertwined sonic wave stream
		float wave_a = sin(x * 14.0 - t_scroll * 1.15) * 0.24;
		float wave_b = -sin(x * 14.0 - t_scroll * 1.15 + 0.55) * 0.24;
		float d_spine = abs(y);
		float d_a = abs(y - wave_a);
		float d_b = abs(y - wave_b);

		float sp_d = d_spine / 0.11;
		float ra_d = d_a / 0.068;
		float rb_d = d_b / 0.068;
		float rn_d = d_spine / 0.30;
		float sc_d = d_spine / 0.055;
		float spine = exp(-(sp_d * sp_d)) * 0.78;
		float ribbon_a = exp(-(ra_d * ra_d)) * 0.76;
		float ribbon_b = exp(-(rb_d * rb_d)) * 0.76;
		float pulse_base = 0.5 + 0.5 * cos(x * 20.0 - t_scroll * 1.45);
		float pulse_sq = pulse_base * pulse_base;
		float glyph_pulse = pulse_sq * pulse_sq;
		float ring_node = glyph_pulse * exp(-(rn_d * rn_d)) * 0.48;

		density = clamp(max(spine, max(ribbon_a, ribbon_b)) + ring_node * 0.55, 0.0, 1.0);
		core_weight = clamp(exp(-(sc_d * sc_d)) * 0.85 + ring_node * 0.72 + max(ribbon_a, ribbon_b) * 0.40, 0.0, 1.0);
	} else {
		// Mode 3.0: Blazing flame / turbulent void wake
		float turb_a = eb_noise2(vec2(x * 5.2 - t_scroll * 0.80, y * 3.8 + 1.4));
		float turb_b = eb_noise2(vec2(x * 10.5 - t_scroll * 1.35, y * 6.4 - 2.1));
		float turb = turb_a * 0.65 + turb_b * 0.35;
		float sway = (turb - 0.5) * 0.42 * (1.0 - x * 0.45);
		float d = abs(y - sway);
		float half_w = mix(0.38, 0.13, x) * (0.78 + 0.44 * turb);

		float fb_d = d / max(0.04, half_w);
		float fc_d = d / max(0.02, half_w * 0.34);
		float flame_body = exp(-(fb_d * fb_d));
		float flame_core = exp(-(fc_d * fc_d)) * (0.65 + 0.35 * x);
		float licks = smoothstep(0.32, 0.78, turb) * flame_body;

		density = clamp(flame_body * 0.58 + licks * 0.42 + flame_core * 0.52, 0.0, 1.0);
		core_weight = clamp(flame_core * 1.05 + smoothstep(0.62, 0.92, x) * flame_body * 0.45, 0.0, 1.0);
	}

	// Internal negative-space erosion during tail fade-out so energy breaks into wisps
	float dissolve_amt = smoothstep(0.56, 0.96, progress);
	if (dissolve_amt > 0.001) {
		float hole_noise = eb_noise2(vec2(x * 7.5 - t_scroll * 0.45, y * 4.5 + 3.1));
		float hole_mask = smoothstep(dissolve_amt * 0.78, dissolve_amt * 0.78 + 0.22, hole_noise);
		density *= mix(1.0, hole_mask, dissolve_amt);
	}

	float clamped_peak = min(peak_alpha, 0.52);
	float alpha = clamp(density * sweep_mask, 0.0, 1.0) * clamped_peak;
	alpha = min(alpha, clamped_peak);
	if (alpha < 0.004) {
		discard;
	}

	vec3 col = mix(aura_color, core_color, clamp(core_weight, 0.0, 1.0));
	ALBEDO = col * (1.12 + clamp(core_weight, 0.0, 1.0) * 0.45);
	ALPHA = alpha;
}
