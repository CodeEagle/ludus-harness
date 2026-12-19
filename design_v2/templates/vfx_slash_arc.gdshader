shader_type spatial;
render_mode blend_add, depth_draw_never, cull_disabled, unshaded;
// HD2D-VFX-SHADER-01: Calligraphic blade slash arc with animated wipe & blazing core

uniform vec3 core_color : source_color = vec3(1.0, 0.96, 0.82);
uniform vec3 trail_color : source_color = vec3(0.32, 0.84, 1.0);
uniform float progress : hint_range(0.0, 1.0) = 0.35;
uniform float arc_width : hint_range(0.05, 0.5) = 0.13;
uniform float peak_alpha : hint_range(0.05, 1.0) = 0.50;

void fragment() {
	vec2 p = UV * 2.0 - 1.0;
	float r = length(p);
	float ang = (atan(p.y, p.x) + 3.14159265) / 6.2831853; // 0..1

	float head = progress * 1.15;
	float tail = max(0.0, head - 0.52);
	float sweep = smoothstep(tail, head, ang) * (1.0 - smoothstep(head, head + 0.06, ang));
	float taper = smoothstep(tail, head, ang);

	float ring_d = (r - 0.72) / max(0.02, arc_width * taper);
	float core_d = (r - 0.74) / max(0.01, arc_width * 0.28 * taper);
	float ring = exp(-(ring_d * ring_d));
	float hot_core = exp(-(core_d * core_d));

	float fade_out = 1.0 - smoothstep(0.68, 1.0, progress);
	float alpha = clamp(ring * sweep * fade_out * 1.25, 0.0, 1.0) * peak_alpha;
	vec3 col = mix(trail_color, core_color, clamp(hot_core * 0.92, 0.0, 1.0));

	ALBEDO = col * alpha * 1.25;
	ALPHA = alpha;
}
