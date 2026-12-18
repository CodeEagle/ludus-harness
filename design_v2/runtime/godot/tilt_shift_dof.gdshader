shader_type canvas_item;
// LUDUS-HARNESS v7.4 — Cross-Renderer Screen-Space Tilt-Shift Miniature Bokeh Lens (`HD2D-TILTSHIFT-WEB-01`)
// Delivers authentic Octopath Traveler tilt-shift Depth of Field on WebGL2 Compatibility (Desktop & Mobile)
// where Godot's Forward+ CameraAttributesPractical DoF is unsupported, and enhances Metal/Vulkan bokeh!
// Early-outs in the center focal band (1 texture tap) for 60 FPS mobile performance.

uniform sampler2D SCREEN_TEXTURE : hint_screen_texture, filter_linear_mipmap;
uniform float focus_center_y : hint_range(0.25, 0.75) = 0.54;
uniform float focus_half_band : hint_range(0.08, 0.35) = 0.17;
uniform float top_blur_strength : hint_range(0.0, 12.0) = 5.2;
uniform float bottom_blur_strength : hint_range(0.0, 12.0) = 6.2;
uniform float bokeh_highlight_boost : hint_range(0.0, 1.5) = 0.45;
uniform float vignette_strength : hint_range(0.0, 0.65) = 0.22;
uniform int sample_rings : hint_range(1, 2) = 2;

void fragment() {
	vec2 uv = SCREEN_UV;
	vec2 px = SCREEN_PIXEL_SIZE;

	float dy = uv.y - focus_center_y;
	float dist_from_band = max(0.0, abs(dy) - focus_half_band);
	float max_span = (dy < 0.0) ? max(0.08, focus_center_y - focus_half_band) : max(0.08, (1.0 - focus_center_y) - focus_half_band);
	float blur_t = clamp(dist_from_band / max_span, 0.0, 1.0);
	// Smooth cubic lens falloff for authentic tilt-shift miniature optics
	float blur_curve = blur_t * blur_t * (3.0 - 2.0 * blur_t);
	float radius_px = blur_curve * ((dy < 0.0) ? top_blur_strength : bottom_blur_strength);

	vec3 col;
	if (radius_px < 0.25) {
		col = texture(SCREEN_TEXTURE, uv).rgb;
	} else {
		// Weighted circular bokeh kernel (golden-angle disk taps + bright-highlight bokeh bloom)
		vec3 acc = texture(SCREEN_TEXTURE, uv).rgb;
		float w_sum = 1.0;

		// Inner ring (6 taps)
		const vec2 DIRS6[6] = vec2[6](
			vec2(1.0, 0.0),
			vec2(0.5, 0.866025),
			vec2(-0.5, 0.866025),
			vec2(-1.0, 0.0),
			vec2(-0.5, -0.866025),
			vec2(0.5, -0.866025)
		);
		float r1 = radius_px * (sample_rings == 2 ? 0.55 : 0.92);
		for (int i = 0; i < 6; i++) {
			vec2 s_uv = clamp(uv + DIRS6[i] * px * r1, vec2(0.001), vec2(0.999));
			vec3 s = texture(SCREEN_TEXTURE, s_uv).rgb;
			float luma = dot(s, vec3(0.299, 0.587, 0.114));
			float w = 1.0 + smoothstep(0.62, 1.0, luma) * bokeh_highlight_boost * blur_curve;
			acc += s * w;
			w_sum += w;
		}

		// Outer ring (6 rotated taps on desktop/high quality for lush creamy circular bokeh!)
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
				float w2 = 0.85 + smoothstep(0.58, 1.0, luma2) * bokeh_highlight_boost * 1.35 * blur_curve;
				acc += s2 * w2;
				w_sum += w2;
			}
		}
		col = acc / w_sum;
	}

	// Subtle telephoto miniature optical vignette (keeps focal center bright & crisp!)
	vec2 centered = (uv - vec2(0.5, 0.52)) * vec2(1.12, 1.0);
	float vig = 1.0 - smoothstep(0.46, 0.96, length(centered)) * vignette_strength;
	COLOR = vec4(col * vig, 1.0);
}
