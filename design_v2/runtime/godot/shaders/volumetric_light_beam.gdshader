shader_type spatial;
render_mode blend_add, depth_draw_never, cull_disabled, unshaded;
// HD2D-ATMO-01: Cross-renderer additive volumetric light shaft (Metal + WebGL2)

uniform vec3 beam_color : source_color = vec3(1.0, 0.82, 0.48);
uniform float intensity : hint_range(0.0, 2.0) = 0.22;
uniform float shimmer_speed : hint_range(0.0, 3.0) = 0.55;

void fragment() {
	float vert_fade = smoothstep(0.0, 0.24, UV.y) * smoothstep(1.0, 0.16, UV.y);
	float edge_fade = max(sin(clamp(UV.x, 0.0, 1.0) * 3.14159265), 0.0001);
	edge_fade = pow(edge_fade, 1.8);
	float dust = 0.82 + 0.18 * sin(UV.y * 18.0 - TIME * shimmer_speed + UV.x * 12.0);
	float alpha = vert_fade * edge_fade * intensity * dust;
	ALBEDO = beam_color * alpha;
	ALPHA = alpha;
}
