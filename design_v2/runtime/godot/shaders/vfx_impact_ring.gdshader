shader_type spatial;
render_mode unshaded, blend_add, depth_draw_never, cull_disabled;

// LUDUS-HARNESS v7.1: Octopath Radial Impact Shockwave & Daoist Exorcism Seal Ring

uniform vec4 ring_color : source_color = vec4(1.0, 0.76, 0.30, 1.0);
uniform vec4 core_color : source_color = vec4(1.0, 0.98, 0.88, 1.0);
uniform float progress : hint_range(0.0, 1.0) = 0.25;
uniform float ring_thickness : hint_range(0.02, 0.28) = 0.10;
uniform float rune_segments = 8.0;

void fragment() {
	vec2 p = UV * 2.0 - 1.0;
	float r = length(p);
	float ang = atan(p.y, p.x);

	float outer_r = mix(0.14, 0.94, pow(progress, 0.65));
	float ring_dist = abs(r - outer_r);
	float main_ring = smoothstep(ring_thickness, 0.0, ring_dist);
	float inner_echo = smoothstep(ring_thickness * 0.7, 0.0, abs(r - outer_r * 0.68)) * 0.55;

	// Crisp octagonal Bagua / Daoist notched radial ticks along the shockwave
	float notch = 0.72 + 0.28 * step(0.0, sin(ang * rune_segments + progress * 4.2));
	float fade = smoothstep(1.0, 0.38, progress) * smoothstep(0.0, 0.08, progress);

	float intensity = (main_ring * notch + inner_echo) * fade;
	if (intensity < 0.02 || r > 0.99) {
		discard;
	}

	vec3 col = mix(ring_color.rgb * 1.65, core_color.rgb * 2.35, smoothstep(ring_thickness * 0.45, 0.0, ring_dist));
	ALBEDO = col;
	ALPHA = clamp(intensity, 0.0, 1.0);
}
