shader_type canvas_item;
// LUDUS-HARNESS v8.6 — Edge-Weighted Atmospheric Weather Lens Overlay (`HD2D-WEATHER-SYS-01`)
// Zero center playfield obstruction: renders crystalline winter frost corners, storm upper-sky sheet-lightning
// glow, subtle rain-mist veil, and warm clear-dawn sunlight bloom cleanly in WebGL2 Compatibility.

uniform float frost_amount : hint_range(0.0, 1.0) = 0.0;
uniform float rain_mist_amount : hint_range(0.0, 1.0) = 0.0;
uniform float sun_warmth_amount : hint_range(0.0, 1.0) = 0.0;
uniform float lightning_flash : hint_range(0.0, 1.0) = 0.0;

float w_hash(vec2 p) {
	return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453123);
}

float w_noise(vec2 p) {
	vec2 i = floor(p);
	vec2 f = fract(p);
	f = f * f * (3.0 - 2.0 * f);
	float a = w_hash(i);
	float b = w_hash(i + vec2(1.0, 0.0));
	float c = w_hash(i + vec2(0.0, 1.0));
	float d = w_hash(i + vec2(1.0, 1.0));
	return mix(mix(a, b, f.x), mix(c, d, f.x), f.y);
}

void fragment() {
	vec2 centered = (UV - vec2(0.5, 0.5)) * vec2(1.18, 1.05);
	float edge_r = length(centered);

	vec3 col = vec3(0.0);
	float alpha = 0.0;

	// 1. Crystalline winter frost hugging outer viewport corners during Snowfall
	if (frost_amount > 0.01) {
		float fn = w_noise(UV * 18.0) * 0.65 + w_noise(UV * 42.0) * 0.35;
		float frost_ring = smoothstep(0.54, 0.92, edge_r + (fn - 0.5) * 0.16);
		float crystal = smoothstep(0.56, 0.85, fn) * frost_ring;
		vec3 frost_c = mix(vec3(0.68, 0.84, 0.98), vec3(0.95, 0.98, 1.0), crystal);
		float fa = (frost_ring * 0.24 + crystal * 0.22) * frost_amount;
		col += frost_c * fa;
		alpha += fa;
	}

	// 2. Subtle misty rain-damp atmosphere along upper/lower screen edges
	if (rain_mist_amount > 0.01) {
		float mist_n = w_noise(UV * vec2(7.0, 4.0) + vec2(TIME * 0.18, 0.0));
		float top_mist = smoothstep(0.36, 0.0, UV.y) * (0.10 + 0.08 * mist_n);
		float corner_mist = smoothstep(0.64, 0.98, edge_r) * 0.10;
		float ma = (top_mist + corner_mist) * rain_mist_amount;
		col += vec3(0.34, 0.48, 0.68) * ma;
		alpha += ma;
	}

	// 3. Warm golden dawn sunlight bloom entering from upper-right during Clear Dawn
	if (sun_warmth_amount > 0.01) {
		float sun_d = length((UV - vec2(0.84, 0.08)) * vec2(1.1, 1.5));
		float sun_glow = smoothstep(0.75, 0.0, sun_d) * 0.26 * sun_warmth_amount;
		col += vec3(1.0, 0.86, 0.54) * sun_glow;
		alpha += sun_glow;
	}

	// 4. Dramatic upper-sky sheet-lightning illumination pulse during Thunderstorm
	if (lightning_flash > 0.005) {
		float sky_grad = mix(0.28, 1.0, smoothstep(0.85, 0.0, UV.y));
		float la = lightning_flash * 0.34 * sky_grad;
		col += vec3(0.76, 0.90, 1.0) * la;
		alpha += la;
	}

	if (alpha < 0.004) {
		discard;
	}
	COLOR = vec4(col / max(alpha, 0.001), clamp(alpha, 0.0, 0.55));
}
