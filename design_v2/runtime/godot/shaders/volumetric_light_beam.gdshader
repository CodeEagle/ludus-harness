shader_type spatial;
render_mode unshaded, blend_add, depth_draw_never, cull_disabled;

// LUDUS-HARNESS v7.0: Octopath-Style Soft Volumetric Moonlight / Lantern Light Shaft
// Works identically on Metal 4.0 Forward+ AND WebAssembly WebGL2!

uniform vec4 beam_color : source_color = vec4(1.0, 0.72, 0.36, 0.14);
uniform float shimmer_speed = 0.65;
uniform float pixel_bands = 24.0;

void fragment() {
	// Soft vertical fade at top & bottom of shaft + Fresnel side softness
	float v_fade = smoothstep(0.0, 0.24, UV.y) * smoothstep(1.0, 0.12, UV.y);
	float h_edge = sin(UV.x * 3.14159265);
	float fresnel = pow(abs(dot(normalize(NORMAL), normalize(VIEW))), 1.45);
	// Subtle quantized diagonal dust striations
	float stripe_u = floor((UV.x * pixel_bands) + sin(UV.y * 5.0 + TIME * shimmer_speed) * 0.4) / pixel_bands;
	float shimmer = 0.78 + 0.22 * sin(stripe_u * 18.0 + TIME * shimmer_speed * 1.4);
	float alpha = beam_color.a * v_fade * pow(h_edge, 1.3) * (0.35 + 0.65 * fresnel) * shimmer;
	ALBEDO = beam_color.rgb;
	ALPHA = clamp(alpha, 0.0, 0.45);
}
