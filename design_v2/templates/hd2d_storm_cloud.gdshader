shader_type spatial;
render_mode unshaded, depth_draw_never, blend_mix, cull_disabled;
// LUDUS-HARNESS v8.6 — Drifting Storm Cloud Bank with Internal Sheet-Lightning Illumination (`HD2D-WEATHER-SYS-01`)

uniform vec3 base_cloud_color : source_color = vec3(0.06, 0.10, 0.19);
uniform vec3 flash_cloud_color : source_color = vec3(0.72, 0.86, 1.0);
uniform float cloud_opacity : hint_range(0.0, 1.0) = 0.0;
uniform float cloud_flash : hint_range(0.0, 1.0) = 0.0;
uniform float drift_speed : hint_range(0.0, 0.3) = 0.035;

float c_hash(vec2 p) {
	return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453);
}

float c_noise(vec2 p) {
	vec2 i = floor(p);
	vec2 f = fract(p);
	f = f * f * (3.0 - 2.0 * f);
	return mix(
		mix(c_hash(i), c_hash(i + vec2(1.0, 0.0)), f.x),
		mix(c_hash(i + vec2(0.0, 1.0)), c_hash(i + vec2(1.0, 1.0)), f.x),
		f.y
	);
}

void fragment() {
	if (cloud_opacity < 0.01) {
		discard;
	}
	vec2 uv = UV * vec2(5.5, 2.2) + vec2(TIME * drift_speed, 0.0);
	float n = c_noise(uv) * 0.58 + c_noise(uv * 2.15 + 3.7) * 0.30 + c_noise(uv * 4.4 - 1.9) * 0.12;
	float edge_x = sin(UV.x * 3.14159265);
	float edge_y = smoothstep(0.0, 0.35, UV.y) * smoothstep(1.0, 0.42, UV.y);
	float density = smoothstep(0.32, 0.78, n) * edge_x * edge_y;

	// Internal belly glow during lightning flash!
	float belly = smoothstep(0.45, 0.82, n) * smoothstep(0.85, 0.15, UV.y);
	vec3 col = mix(base_cloud_color, flash_cloud_color * 1.45, cloud_flash * (0.35 + 0.65 * belly));
	float a = density * cloud_opacity * (1.0 + cloud_flash * 0.25);
	if (a < 0.015) {
		discard;
	}
	ALBEDO = col;
	ALPHA = clamp(a, 0.0, 0.92);
}
