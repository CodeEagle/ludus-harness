shader_type spatial;
render_mode cull_disabled;

// LUDUS-HARNESS v7.0: Octopath-Style Sparkling Reflective Pixel Canal Water
// Dual-layer pixel ripples + shimmering warm amber lantern reflections + shoreline foam!

uniform vec4 deep_color : source_color = vec4(0.04, 0.07, 0.12, 0.94);
uniform vec4 shallow_color : source_color = vec4(0.09, 0.15, 0.22, 0.94);
uniform vec4 foam_color : source_color = vec4(0.32, 0.56, 0.62, 0.90);
uniform vec4 lantern_reflect_color : source_color = vec4(1.0, 0.68, 0.32, 1.0);
uniform float pixel_steps = 64.0;
uniform float wave_speed = 0.75;

float hash21(vec2 p) {
	p = fract(p * vec2(123.34, 456.21));
	p += dot(p, p + 45.32);
	return fract(p.x * p.y);
}

void fragment() {
	vec2 puv = floor(UV * pixel_steps) / pixel_steps;
	float t = TIME * wave_speed;

	float w1 = sin(puv.x * 26.0 + t * 1.6 + sin(puv.y * 14.0 - t * 0.8) * 1.4);
	float w2 = cos(puv.y * 32.0 - t * 1.9 + cos(puv.x * 18.0 + t * 0.6) * 1.1);
	float ripple = (w1 + w2) * 0.25 + 0.5;

	// Edge shoreline foam along canal banks
	float bank_dist = min(puv.x, 1.0 - puv.x);
	float shore_foam = smoothstep(0.09, 0.015, bank_dist + sin(puv.y * 28.0 + t) * 0.015);

	// Sparkling pixel glints catching warm lanterns & moonlight (signature Octopath water!)
	vec2 glint_cell = floor(UV * vec2(pixel_steps * 0.8, pixel_steps * 1.6) + vec2(0.0, floor(t * 3.0) * 0.15));
	float n = hash21(glint_cell);
	float sparkle = step(0.955, n) * step(0.55, ripple);
	float warm_band = smoothstep(0.62, 0.94, sin(puv.y * 10.0 + puv.x * 4.0 - t * 0.5) * 0.5 + 0.5);

	vec3 base_col = mix(deep_color.rgb, shallow_color.rgb, smoothstep(0.30, 0.80, ripple));
	base_col = mix(base_col, foam_color.rgb, shore_foam * 0.55);
	base_col = mix(base_col, lantern_reflect_color.rgb * 0.68, warm_band * smoothstep(0.68, 0.95, ripple) * 0.42);
	base_col += mix(vec3(0.75, 0.86, 1.0), lantern_reflect_color.rgb, warm_band) * sparkle * 0.85;

	ALBEDO = base_col;
	ROUGHNESS = 0.28;
	METALLIC = 0.05;
	SPECULAR = 0.48;
	EMISSION = lantern_reflect_color.rgb * (sparkle * 0.22 + warm_band * smoothstep(0.80, 0.96, ripple) * 0.10);
	ALPHA = deep_color.a;
}
