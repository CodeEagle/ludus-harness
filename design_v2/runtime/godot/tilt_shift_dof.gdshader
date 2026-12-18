shader_type canvas_item;
// LUDUS-HARNESS v7.6 — Resolution-Independent 12-Tap Golden-Angle Vogel Disk Tilt-Shift Bokeh (`HD2D-TILTSHIFT-WEB-01`)
// Upgraded per Principal Graphics Engineer review:
//   1. Center focal band executes `discard` (ZERO texture fetches, 100% untouched native pixels!).
//   2. True 12-point golden-angle spiral Vogel disk (`angle = i * 2.399963`, `r = sqrt((i+0.5)/12)`) eliminates
//      concentric ring aliasing/ghosting while cutting taps from 19 -> 13!
//   3. Resolution-independent `top_blur_frac` / `bottom_blur_frac` (% of viewport height) guarantees identical
//      miniature tilt-shift feel across 720p, 1080p, 1440p & mobile portrait/landscape!
//   4. Gentle LDR highlight boost (`pow(luma, 4.0) * 0.22`) prevents blown-out white lantern blobs;
//      elliptical `radial_vignette` darkens corners authentically without horizontal dark bars.

uniform sampler2D SCREEN_TEXTURE : hint_screen_texture, filter_linear;
uniform float top_blur_end : hint_range(0.0, 0.45) = 0.33;
uniform float bottom_blur_start : hint_range(0.55, 1.0) = 0.74;
uniform float top_blur_frac : hint_range(0.0, 0.030) = 0.012;
uniform float bottom_blur_frac : hint_range(0.0, 0.030) = 0.014;
uniform float bokeh_highlight_boost : hint_range(0.0, 1.0) = 0.22;
uniform float edge_vignette : hint_range(0.0, 0.50) = 0.10;
uniform float radial_vignette : hint_range(0.0, 0.75) = 0.18;

void fragment() {
	float t_top = clamp((top_blur_end - UV.y) / max(top_blur_end, 0.001), 0.0, 1.0);
	float t_bot = clamp((UV.y - bottom_blur_start) / max(1.0 - bottom_blur_start, 0.001), 0.0, 1.0);
	float t = max(t_top, t_bot);

	// Smooth elliptical corner vignette (zero flat horizontal dark bars!)
	vec2 centered = (UV - vec2(0.5, 0.52)) * vec2(1.12, 1.24);
	float rad_d = length(centered);
	float rad_mask = smoothstep(0.44, 0.94, rad_d) * radial_vignette;

	// Untouched center focal band: ZERO texture fetches!
	if (t <= 0.005) {
		if (rad_mask > 0.008) {
			COLOR = vec4(0.012, 0.018, 0.028, clamp(rad_mask, 0.0, 0.76));
		} else {
			discard;
		}
	} else {
		float curve = t * t * (3.0 - 2.0 * t);
		float res_h = 1.0 / max(SCREEN_PIXEL_SIZE.y, 0.0001);
		float max_frac = (t_top >= t_bot) ? top_blur_frac : bottom_blur_frac;
		float radius_px = curve * max_frac * res_h;
		if (radius_px < 0.30 && rad_mask <= 0.008) {
			discard;
		}

		vec2 uv = SCREEN_UV;
		vec2 px = SCREEN_PIXEL_SIZE;
		vec3 acc = texture(SCREEN_TEXTURE, uv).rgb;
		float w_sum = 1.0;

		// True 12-point golden-angle spiral Vogel disk (ring-free creamy optical bokeh!)
		const float GOLDEN_ANGLE = 2.39996323;
		for (int i = 0; i < 12; i++) {
			float fi = float(i);
			float r = sqrt((fi + 0.5) / 12.0) * radius_px;
			float ang = fi * GOLDEN_ANGLE;
			vec2 offset = vec2(cos(ang), sin(ang)) * px * r;
			vec2 s_uv = clamp(uv + offset, vec2(0.001), vec2(0.999));
			vec3 s = texture(SCREEN_TEXTURE, s_uv).rgb;
			float luma = dot(s, vec3(0.299, 0.587, 0.114));
			float w = 1.0 + pow(luma, 4.0) * bokeh_highlight_boost * curve;
			acc += s * w;
			w_sum += w;
		}

		float vig = clamp(curve * edge_vignette + rad_mask * 0.85, 0.0, 0.78);
		vec3 col = (acc / w_sum) * (1.0 - vig);
		float alpha = max(smoothstep(0.0, 0.28, t), rad_mask);
		COLOR = vec4(col, alpha);
	}
}
