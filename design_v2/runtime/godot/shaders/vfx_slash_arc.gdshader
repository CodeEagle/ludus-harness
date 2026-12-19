shader_type spatial;
render_mode unshaded, blend_add, depth_draw_never, cull_disabled;

// LUDUS-HARNESS v7.1: Octopath-Style Calligraphic Sweeping Blade Slash Crescent
// Hot white-gold core + colored elemental trail + animated head-to-tail wipe + crisp pixel sparks!

uniform vec4 core_color : source_color = vec4(1.0, 0.98, 0.88, 1.0);
uniform vec4 edge_color : source_color = vec4(1.0, 0.56, 0.18, 1.0);
uniform float progress : hint_range(0.0, 1.0) = 0.35;
uniform float alpha_mult : hint_range(0.0, 1.5) = 1.0;

float hash21(vec2 p) {
	p = fract(p * vec2(127.1, 311.7));
	p += dot(p, p + 34.5);
	return fract(p.x * p.y);
}

void fragment() {
	// UV.x runs 0..1 along blade arc length; UV.y runs 0..1 across crescent width (0.5 = razor spine)
	float head = clamp(progress * 1.45, 0.0, 1.15);
	float tail = clamp((progress - 0.18) * 1.38, 0.0, 1.05);

	float head_mask = smoothstep(head + 0.06, head - 0.05, UV.x);
	float tail_mask = smoothstep(tail - 0.04, tail + 0.22, UV.x);
	float arc_window = head_mask * tail_mask;

	// Tapered calligraphic thickness along arc length
	float arch_taper = sin(clamp(UV.x, 0.0, 1.0) * 3.14159265);
	float dist_spine = abs(UV.y - 0.5) * 2.0; // 0 at sharp spine, 1 at outer border
	float blade_width = mix(0.18, 0.96, pow(arch_taper, 0.7));
	float shape = smoothstep(blade_width, blade_width * 0.18, dist_spine);

	// Razor-hot inner core + outer colored energy aura + subtle pixel-dithered trailing sparks
	float core_band = smoothstep(blade_width * 0.42, 0.0, dist_spine);
	vec2 pcell = floor(UV * vec2(44.0, 18.0));
	float n = hash21(pcell + floor(progress * 12.0));
	float spark_dust = step(0.84, n) * smoothstep(blade_width * 1.15, blade_width * 0.45, dist_spine) * (1.0 - UV.x * 0.5);

	float intensity = (shape * 0.92 + spark_dust * 0.55) * arc_window;
	if (intensity < 0.02) {
		discard;
	}

	vec3 col = mix(edge_color.rgb * 1.75, core_color.rgb * 2.45, core_band);
	col += core_color.rgb * spark_dust * 1.4;
	ALBEDO = col;
	ALPHA = clamp(intensity * alpha_mult, 0.0, 1.0);
}
