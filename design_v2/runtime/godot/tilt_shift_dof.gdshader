shader_type canvas_item;
// LUDUS-HARNESS v8.4 — Refined Film-Grade Tilt-Shift Bokeh & Warm/Cool Split-Tone (`HD2D-TILTSHIFT-WEB-01`)
// Upgrades per visual art direction:
//   - Wider untouched center focal band (25%..80%) so lower bridge & water stay crisp instead of smeared
//   - Capped golden-angle 12-tap Vogel disk bokeh with warm emissive lantern disc bloom
//   - Subtle teal-shadow / amber-highlight filmic split-tone + 2.5% organic film grain & elliptical corner vignette

uniform sampler2D SCREEN_TEXTURE : hint_screen_texture, filter_linear;
uniform float top_blur_end : hint_range(0.0, 0.40) = 0.24;
uniform float bottom_blur_start : hint_range(0.60, 1.0) = 0.81;
uniform float top_blur_frac : hint_range(0.0, 0.025) = 0.0085;
uniform float bottom_blur_frac : hint_range(0.0, 0.025) = 0.0092;
uniform float bokeh_highlight_boost : hint_range(0.0, 1.0) = 0.34;
uniform float edge_vignette : hint_range(0.0, 0.50) = 0.08;
uniform float radial_vignette : hint_range(0.0, 0.75) = 0.20;
uniform float grain_strength : hint_range(0.0, 0.08) = 0.018;
uniform bool mobile_fast_mode = false;

float film_hash(vec2 p) {
	return fract(sin(dot(p, vec2(12.9898, 78.233))) * 43758.5453);
}

void fragment() {
	float t_top = clamp((top_blur_end - UV.y) / max(top_blur_end, 0.001), 0.0, 1.0);
	float t_bot = clamp((UV.y - bottom_blur_start) / max(1.0 - bottom_blur_start, 0.001), 0.0, 1.0);
	float t = max(t_top, t_bot);

	// Smooth elliptical corner vignette (zero flat horizontal dark bars!)
	vec2 centered = (UV - vec2(0.5, 0.52)) * vec2(1.08, 1.18);
	float rad_d = length(centered);
	float rad_mask = smoothstep(0.48, 0.96, rad_d) * radial_vignette;

	// Untouched center focal band: ZERO blur taps, subtle elliptical vignette only!
	if (t <= 0.005) {
		if (rad_mask > 0.008) {
			COLOR = vec4(0.012, 0.020, 0.036, clamp(rad_mask, 0.0, 0.72));
		} else {
			discard;
		}
	} else {
		float curve = t * t * (3.0 - 2.0 * t);
		float res_h = 1.0 / max(SCREEN_PIXEL_SIZE.y, 0.0001);
		float max_frac = (t_top >= t_bot) ? top_blur_frac : bottom_blur_frac;
		float radius_px = min(curve * max_frac * res_h, 11.5);
		if (radius_px < 0.28 && rad_mask <= 0.008) {
			discard;
		}

		vec2 uv = SCREEN_UV;
		vec2 px = SCREEN_PIXEL_SIZE;
		vec3 acc = texture(SCREEN_TEXTURE, uv).rgb;
		float w_sum = 1.0;

		const float GOLDEN_ANGLE = 2.39996323;
		if (mobile_fast_mode) {
			// Thermal-safe 4-tap bokeh for mobile WebGL2 (~67% fewer texture fetches than 12-tap!)
			for (int i = 0; i < 4; i++) {
				float fi = float(i);
				float r = sqrt((fi + 0.5) / 4.0) * radius_px;
				float ang = fi * GOLDEN_ANGLE + 0.45;
				vec2 offset = vec2(cos(ang), sin(ang)) * px * r;
				vec2 s_uv = clamp(uv + offset, vec2(0.001), vec2(0.999));
				vec3 s = texture(SCREEN_TEXTURE, s_uv).rgb;
				float luma = max(dot(s, vec3(0.299, 0.587, 0.114)), 0.0);
				float w = 1.0 + (luma * luma) * bokeh_highlight_boost * curve;
				acc += s * w;
				w_sum += w;
			}
		} else {
			for (int i = 0; i < 12; i++) {
				float fi = float(i);
				float r = sqrt((fi + 0.5) / 12.0) * radius_px;
				float ang = fi * GOLDEN_ANGLE;
				vec2 offset = vec2(cos(ang), sin(ang)) * px * r;
				vec2 s_uv = clamp(uv + offset, vec2(0.001), vec2(0.999));
				vec3 s = texture(SCREEN_TEXTURE, s_uv).rgb;
				float luma = max(dot(s, vec3(0.299, 0.587, 0.114)), 0.0);
				float luma2 = luma * luma;
				float w = 1.0 + (luma2 * luma2) * bokeh_highlight_boost * curve;
				acc += s * w;
				w_sum += w;
			}
		}

		vec3 col = acc / w_sum;
		// Subtle warm-amber highlight / cool-indigo shadow split-tone + desktop organic grain
		float lum = dot(col, vec3(0.299, 0.587, 0.114));
		col = mix(col * vec3(0.94, 0.98, 1.06), col * vec3(1.04, 1.00, 0.94), smoothstep(0.22, 0.72, lum));
		if (!mobile_fast_mode && grain_strength > 0.001) {
			float g = (film_hash(uv * 512.0 + vec2(fract(TIME), 0.0)) - 0.5) * grain_strength;
			col = max(col + vec3(g), vec3(0.0));
		}

		float vig = clamp(curve * edge_vignette + rad_mask * 0.85, 0.0, 0.76);
		col *= (1.0 - vig);
		float alpha = max(smoothstep(0.0, 0.26, t), rad_mask);
		COLOR = vec4(col, alpha);
	}
}
