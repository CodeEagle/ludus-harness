shader_type spatial;
render_mode unshaded, depth_draw_never, blend_mix, cull_disabled;
// LUDUS-HARNESS v8.6 — Flowing Calligraphic Wind-Gust Ribbon Shader (`HD2D-WEATHER-SYS-01`)
// Renders graceful, undulating, dual-filament wind currents inspired by Ghost of Tsushima & Octopath Traveler II.

uniform vec4 ribbon_color : source_color = vec4(0.84, 0.93, 1.0, 0.56);
uniform vec4 core_color : source_color = vec4(1.0, 0.98, 0.94, 0.85);
uniform float wave_speed : hint_range(1.0, 18.0) = 8.5;
uniform float wave_amp : hint_range(0.05, 0.45) = 0.24;
uniform float emission_boost : hint_range(0.5, 3.0) = 1.45;

void fragment() {
	float x = UV.x;
	float y = UV.y * 2.0 - 1.0;

	// Graceful longitudinal taper (zero hard quad edges!)
	float env_x = pow(sin(clamp(x, 0.0, 1.0) * 3.14159265), 1.35);
	// Traveling calligraphic S-curve wave
	float phase = x * 6.8 - TIME * wave_speed;
	float curve_main = sin(phase) * wave_amp + sin(phase * 1.85 + 1.1) * (wave_amp * 0.35);
	float curve_sub = sin(phase * 1.15 - 0.9) * (wave_amp * 0.85) - 0.24;

	float d_main = abs(y - curve_main);
	float d_sub = abs(y - curve_sub);

	// Taper thickness toward head & tail
	float w_main = mix(0.03, 0.14, env_x);
	float w_sub = mix(0.02, 0.075, env_x);

	float strand_main = smoothstep(w_main, w_main * 0.12, d_main);
	float strand_sub = smoothstep(w_sub, w_sub * 0.15, d_sub) * 0.58;
	float halo = smoothstep(w_main * 3.0, 0.0, d_main) * 0.24;

	float mask = clamp(max(strand_main, strand_sub) + halo, 0.0, 1.0) * env_x;
	float final_a = mask * ribbon_color.a * COLOR.a;
	if (final_a < 0.015) {
		discard;
	}

	float core = smoothstep(w_main * 0.45, 0.0, d_main) * env_x;
	ALBEDO = mix(ribbon_color.rgb, core_color.rgb, core * 0.72) * emission_boost;
	ALPHA = clamp(final_a, 0.0, 0.92);
}
