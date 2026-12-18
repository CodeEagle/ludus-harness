shader_type canvas_item;
// LUDUS-HARNESS v7.5 — Single-Pass Early-Discard Tilt-Shift Miniature Bokeh Shader (`HD2D-TILTSHIFT-WEB-01`)
// Executes `discard;` across the entire middle focal band so:
//   1. Center playfield is 100% untouched razor-sharp native pixels (ZERO linear resampling blur!)
//   2. Only ONE framebuffer backbuffer copy per frame (instead of two!) on mobile TBDR GPUs.
//   3. Top skyline & bottom foreground receive smooth feathered hexagonal bokeh + warm miniature vignette.

uniform sampler2D SCREEN_TEXTURE : hint_screen_texture, filter_linear;
uniform float top_blur_end : hint_range(0.0, 0.45) = 0.28;
uniform float bottom_blur_start : hint_range(0.55, 1.0) = 0.78;
uniform float top_blur_px : hint_range(0.0, 14.0) = 5.5;
uniform float bottom_blur_px : hint_range(0.0, 14.0) = 6.5;
uniform float bokeh_highlight_boost : hint_range(0.0, 1.5) = 0.45;
uniform float edge_vignette : hint_range(0.0, 0.50) = 0.16;
uniform int sample_rings : hint_range(1, 2) = 2;

void fragment() {
	float t_top = clamp((top_blur_end - UV.y) / max(top_blur_end, 0.001), 0.0, 1.0);
	float t_bot = clamp((UV.y - bottom_blur_start) / max(1.0 - bottom_blur_start, 0.001), 0.0, 1.0);
	float t = max(t_top, t_bot);

	// Early exit across the entire center focal band: ZERO texture fetches, ZERO pixel writes!
	if (t <= 0.005) {
		discard;
	}

	float curve = t * t * (3.0 - 2.0 * t);
	float max_r = (t_top >= t_bot) ? top_blur_px : bottom_blur_px;
	float radius_px = curve * max_r;
	if (radius_px < 0.30) {
		discard;
	}

	vec2 uv = SCREEN_UV;
	vec2 px = SCREEN_PIXEL_SIZE;
	vec3 acc = texture(SCREEN_TEXTURE, uv).rgb;
	float w_sum = 1.0;

	const vec2 DIRS6[6] = vec2[6](
		vec2(1.0, 0.0),
		vec2(0.5, 0.866025),
		vec2(-0.5, 0.866025),
		vec2(-1.0, 0.0),
		vec2(-0.5, -0.866025),
		vec2(0.5, -0.866025)
	);
	float r1 = radius_px * (sample_rings >= 2 ? 0.56 : 0.92);
	for (int i = 0; i < 6; i++) {
		vec2 s_uv = clamp(uv + DIRS6[i] * px * r1, vec2(0.001), vec2(0.999));
		vec3 s = texture(SCREEN_TEXTURE, s_uv).rgb;
		float luma = dot(s, vec3(0.299, 0.587, 0.114));
		float w = 1.0 + smoothstep(0.60, 1.0, luma) * bokeh_highlight_boost * curve;
		acc += s * w;
		w_sum += w;
	}

	if (sample_rings >= 2) {
		const vec2 DIRS6B[6] = vec2[6](
			vec2(0.866025, 0.5),
			vec2(0.0, 1.0),
			vec2(-0.866025, 0.5),
			vec2(-0.866025, -0.5),
			vec2(0.0, -1.0),
			vec2(0.866025, -0.5)
		);
		float r2 = radius_px * 1.15;
		for (int j = 0; j < 6; j++) {
			vec2 s_uv2 = clamp(uv + DIRS6B[j] * px * r2, vec2(0.001), vec2(0.999));
			vec3 s2 = texture(SCREEN_TEXTURE, s_uv2).rgb;
			float luma2 = dot(s2, vec3(0.299, 0.587, 0.114));
			float w2 = 0.85 + smoothstep(0.58, 1.0, luma2) * bokeh_highlight_boost * 1.25 * curve;
			acc += s2 * w2;
			w_sum += w2;
		}
	}

	vec3 col = (acc / w_sum) * (1.0 - curve * edge_vignette);
	float alpha = smoothstep(0.0, 0.32, t);
	COLOR = vec4(col, alpha);
}
