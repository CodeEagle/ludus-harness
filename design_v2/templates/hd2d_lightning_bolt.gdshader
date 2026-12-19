shader_type spatial;
render_mode unshaded, depth_draw_never, blend_add, cull_disabled;
// LUDUS-HARNESS v8.8 — Procedural Fractal SDF Sky Plasma Lightning Shader (`HD2D-WEATHER-PARTICLES-01`)
// Eliminates chunky mitered polygon lightning strips: renders razor-sharp fractal main plasma channel,
// exponential atmospheric corona, and 3 diagonal forked sub-branches with top-to-bottom strike propagation.

uniform float flash_alpha : hint_range(0.0, 1.0) = 0.0;
uniform float strike_seed = 1.0;
uniform float strike_progress : hint_range(0.0, 1.0) = 1.0;

float l_hash(float n) {
	return fract(sin(n * 127.1 + strike_seed * 311.7) * 43758.5453123);
}

float l_noise(float x) {
	float i = floor(x);
	float f = fract(x);
	f = f * f * (3.0 - 2.0 * f);
	return mix(l_hash(i), l_hash(i + 1.0), f);
}

float l_fbm(float y) {
	float v = 0.0;
	v += (l_noise(y * 5.5) - 0.5) * 0.22;
	v += (l_noise(y * 13.0 + 7.1) - 0.5) * 0.095;
	v += (l_noise(y * 29.0 + 19.3) - 0.5) * 0.036;
	v += (l_noise(y * 62.0 + 41.7) - 0.5) * 0.014;
	return v;
}

float branch_dist(vec2 uv, float y_start, float y_end, float dir_x, float seed_off) {
	if (uv.y < y_start || uv.y > y_end) {
		return 1.0;
	}
	float t = (uv.y - y_start) / max(0.001, y_end - y_start);
	float trunk_x = 0.5 + l_fbm(y_start);
	float bx = trunk_x + dir_x * t * 0.26 + (l_noise(uv.y * 24.0 + seed_off) - 0.5) * 0.055 * t;
	return abs(uv.x - bx) / max(0.25, 1.0 - t * 0.65);
}

void fragment() {
	if (flash_alpha < 0.01) {
		discard;
	}
	// Top-to-bottom propagation clip + soft vertical horizon fade
	float prog_mask = smoothstep(strike_progress + 0.04, strike_progress - 0.04, UV.y);
	float v_env = smoothstep(0.0, 0.08, UV.y) * smoothstep(1.0, 0.80, UV.y) * prog_mask;
	if (v_env < 0.005) {
		discard;
	}

	float trunk_x = 0.5 + l_fbm(UV.y);
	float d_main = abs(UV.x - trunk_x);
	float taper = mix(1.15, 0.48, UV.y);

	float core_main = exp(-d_main * (128.0 / taper));
	float corona_main = exp(-d_main * (19.0 / taper)) * 0.62;
	float sky_bloom = exp(-d_main * 6.5) * 0.16;

	// 3 crisp forked diagonal sub-branches
	float d_b1 = branch_dist(UV, 0.18, 0.48, -0.82, 11.3);
	float d_b2 = branch_dist(UV, 0.34, 0.66, 0.88, 27.9);
	float d_b3 = branch_dist(UV, 0.52, 0.80, -0.68, 43.1);
	float b_core = (exp(-d_b1 * 175.0) + exp(-d_b2 * 175.0) + exp(-d_b3 * 195.0)) * 0.72;
	float b_halo = (exp(-d_b1 * 32.0) + exp(-d_b2 * 32.0) + exp(-d_b3 * 36.0)) * 0.28;

	float core = clamp(core_main + b_core, 0.0, 1.6);
	float halo = clamp(corona_main + b_halo + sky_bloom, 0.0, 1.0);
	float total = (core + halo) * v_env * flash_alpha;
	if (total < 0.012) {
		discard;
	}

	vec3 halo_col = vec3(0.42, 0.72, 1.0);
	vec3 core_col = vec3(0.96, 0.99, 1.0);
	vec3 rgb = halo_col * halo * 2.1 + core_col * core * 3.8;
	ALBEDO = rgb * v_env * flash_alpha;
	ALPHA = clamp(total, 0.0, 1.0);
}
