shader_type spatial;
render_mode unshaded, blend_add, cull_disabled, depth_draw_never;
// LUDUS-HARNESS v8.19 — Procedural Rotating Concentric Octal Magic Circle / Geometric Sigil Shader
// WebGL2 / GL Compatibility safe; hard-clamped peak_alpha <= 0.50 so HD-2D ground tiles never wash out.

uniform vec3 tint_color : source_color = vec3(1.0, 0.78, 0.30);
uniform vec3 core_color : source_color = vec3(1.0, 0.96, 0.84);
uniform float rot_speed : hint_range(-4.0, 4.0) = 0.65;
uniform float pulse : hint_range(0.0, 2.0) = 1.0;
uniform float hdr_boost : hint_range(0.4, 2.5) = 1.35;
uniform float peak_alpha : hint_range(0.05, 0.50) = 0.42;
uniform float fade_alpha : hint_range(0.0, 1.0) = 1.0;
uniform float reveal : hint_range(0.0, 1.0) = 1.0;

vec2 rot2d(vec2 v, float a) {
	float c = cos(a);
	float s = sin(a);
	return vec2(v.x * c - v.y * s, v.x * s + v.y * c);
}

float gauss_ring(float dist_val, float width) {
	float d = dist_val / max(0.004, width);
	return exp(-(d * d));
}

void fragment() {
	vec2 p = UV * 2.0 - 1.0;
	float r = length(p);
	if (r > 0.995) {
		discard;
	}

	float ang = atan(p.y, p.x);
	float a_outer = ang + TIME * rot_speed;
	float a_inner = ang - TIME * rot_speed * 1.35;

	// Concentric structural rings (outer rim, guard rim, rune track rim, inner hub rim)
	float r_outer = gauss_ring(r - 0.86, 0.016);
	float r_guard = gauss_ring(r - 0.76, 0.010) * 0.78;
	float r_mid = gauss_ring(r - 0.59, 0.014) * 0.90;
	float r_hub = gauss_ring(r - 0.28, 0.012) * 0.82;
	float rings = max(max(r_outer, r_guard), max(r_mid, r_hub));

	// Outer octal cardinal ticks (8 primary spokes) + 24 minor graduation ticks
	float oct_wave = abs(sin(a_outer * 4.0));
	float outer_ticks = smoothstep(0.12, 0.02, oct_wave)
		* smoothstep(0.74, 0.77, r) * smoothstep(0.93, 0.87, r);
	float minor_ticks = smoothstep(0.16, 0.03, abs(sin(a_outer * 12.0)))
		* smoothstep(0.76, 0.78, r) * smoothstep(0.85, 0.83, r) * 0.58;

	// Inner counter-rotating octal compass ticks (r in [0.19, 0.35])
	float inner_ticks = smoothstep(0.14, 0.025, abs(sin(a_inner * 4.0)))
		* smoothstep(0.18, 0.21, r) * smoothstep(0.36, 0.31, r) * 0.85;

	// Procedural octal geometric rune band in r in [0.60, 0.75]
	float sector_pos = (a_outer + 3.14159265) / 6.2831853 * 8.0;
	float sector_id = floor(sector_pos);
	float sec_u = fract(sector_pos) - 0.5;
	float sec_v = (r - 0.675) / 0.068;
	float band_mask = smoothstep(0.59, 0.61, r) * smoothstep(0.76, 0.74, r);
	float stem = smoothstep(0.065, 0.015, abs(sec_u)) * smoothstep(0.82, 0.58, abs(sec_v));
	float parity = mod(sector_id, 2.0);
	float bar_y = mix(-0.22, 0.28, parity);
	float crossbar = smoothstep(0.16, 0.03, abs(sec_v - bar_y)) * smoothstep(0.28, 0.18, abs(sec_u));
	float diag_sign = mix(1.0, -1.0, parity);
	float diag = smoothstep(0.11, 0.025, abs(sec_u * 2.1 * diag_sign - sec_v * 0.52))
		* smoothstep(0.26, 0.17, abs(sec_u)) * smoothstep(0.76, 0.52, abs(sec_v));
	float runes = clamp(max(stem, max(crossbar, diag)), 0.0, 1.0) * band_mask * 0.92;

	// Counter-rotating octagram (two interleaved rotated squares inside r <= 0.59)
	vec2 q1 = rot2d(p, -TIME * rot_speed * 0.85);
	vec2 q2 = rot2d(p, -TIME * rot_speed * 0.85 + 0.78539816);
	float sq1 = gauss_ring(max(abs(q1.x), abs(q1.y)) - 0.415, 0.013);
	float sq2 = gauss_ring(max(abs(q2.x), abs(q2.y)) - 0.415, 0.013);
	float octagram = max(sq1, sq2) * smoothstep(0.61, 0.56, r) * 0.88;

	// Central rotating diamond seal + ultra-subtle inner geometric glow
	vec2 qc = rot2d(p, TIME * rot_speed * 1.15);
	float diamond_d = abs(qc.x) + abs(qc.y);
	float center_seal = gauss_ring(diamond_d - 0.13, 0.014) * 0.80;
	float soft_wash = smoothstep(0.86, 0.12, r) * 0.075;

	float pattern = clamp(
		max(max(rings, octagram), max(max(outer_ticks, minor_ticks), max(inner_ticks, max(runes, center_seal))))
		+ soft_wash,
		0.0, 1.0
	);

	// Radial falloff & reveal expansion mask
	float radial_falloff = smoothstep(0.98, 0.88, r);
	float rev_r = max(0.02, reveal * 1.04);
	float reveal_mask = smoothstep(rev_r, max(0.0, rev_r - 0.14), r);

	// Harmonic pulse modulation
	float harmonic = 0.86 + 0.14 * sin(TIME * 3.2 - r * 5.5);
	float eff_pulse = clamp(pulse, 0.0, 2.0) * harmonic;

	// Hard alpha clamp (peak_alpha <= 0.50) to protect HD-2D ground tile contrast
	float clamped_peak = min(peak_alpha, 0.50);
	float final_alpha = clamp(pattern * radial_falloff * reveal_mask * clamp(fade_alpha, 0.0, 1.0) * clamped_peak, 0.0, 0.50);
	if (final_alpha < 0.004) {
		discard;
	}

	float hot_core = clamp(max(rings, max(octagram, center_seal)), 0.0, 1.0);
	vec3 col = mix(tint_color, core_color, hot_core * 0.65);

	ALBEDO = col * hdr_boost * eff_pulse;
	ALPHA = final_alpha;
}
