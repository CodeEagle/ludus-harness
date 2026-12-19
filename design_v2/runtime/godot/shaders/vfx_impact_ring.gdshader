shader_type spatial;
render_mode blend_add, depth_draw_never, cull_disabled, unshaded;
// HD2D-VFX-SHADER-01: Expanding radial shockwave & ritual seal ring for Break/Skills

uniform vec3 ring_color : source_color = vec3(1.0, 0.78, 0.32);
uniform vec3 inner_color : source_color = vec3(0.45, 0.85, 1.0);
uniform float progress : hint_range(0.0, 1.0) = 0.3;
uniform float notches : hint_range(0.0, 16.0) = 8.0;
uniform float peak_alpha : hint_range(0.05, 1.0) = 0.40;

void fragment() {
	vec2 p = UV * 2.0 - 1.0;
	float r = length(p);
	float ang = atan(p.y, p.x);

	float radius = mix(0.26, 0.94, progress);
	float thickness = mix(0.062, 0.018, progress);
	float ring_d = (r - radius) / max(0.010, thickness);
	float outer_ring = exp(-(ring_d * ring_d));
	float notch_mod = 0.74 + 0.26 * cos(ang * notches + progress * 4.0);
	float wash = smoothstep(radius, radius * 0.55, r) * 0.03 * (1.0 - progress);

	float fade = 1.0 - smoothstep(0.60, 1.0, progress);
	float alpha = clamp((outer_ring * notch_mod + wash) * fade, 0.0, 1.0) * peak_alpha;
	vec3 col = mix(inner_color, ring_color, clamp(outer_ring * 1.15, 0.0, 1.0));

	ALBEDO = col * alpha * 1.12;
	ALPHA = alpha;
}
