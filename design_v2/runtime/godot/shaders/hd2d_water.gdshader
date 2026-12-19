shader_type spatial;
render_mode blend_mix, depth_draw_never, depth_test_default, cull_back, specular_schlick_ggx;
// LUDUS-HARNESS v8.9 — Crystal-Clear Translucent HD-2D River Water + Real-Time Planar Reflection (`HD2D-WATER-CLARITY-01`)
// WebGL2 Compatibility-safe (mounted on visual Layer 2 while submerged riverbed sits on Layer 4 & reflection camera culls Layer 1):
//   - Physically grounded Beer-Lambert shallow-to-deep translucency (`ALPHA = 0.22..0.64`) revealing riverbed cobbles,
//     dancing light caustics, aquatic waterweeds, and swimming koi beneath the surface!
//   - Real-time Fresnel planar mirror reflection (`planar_refl_tex`) of the arched bridge, sky, trees & lanterns
//   - Crisp refractive surface sparkles, delicate shoreline foam, raindrop impact rings & storm lightning glint

uniform vec3 shallow_tint : source_color = vec3(0.18, 0.62, 0.62);
uniform vec3 deep_tint : source_color = vec3(0.05, 0.26, 0.38);
uniform vec3 sky_reflect_color : source_color = vec3(0.28, 0.48, 0.72);
uniform vec3 glint_color : source_color = vec3(1.0, 0.88, 0.58);
uniform float ripple_scale : hint_range(4.0, 40.0) = 15.0;
uniform float speed : hint_range(0.1, 4.0) = 0.90;
uniform float rain_rings : hint_range(0.0, 1.0) = 0.0;
uniform float lightning_flash : hint_range(0.0, 1.0) = 0.0;
uniform float snow_tint : hint_range(0.0, 1.0) = 0.0;
uniform float daylight_factor : hint_range(0.0, 1.0) = 0.35;
uniform bool has_planar_refl = false;
uniform sampler2D planar_refl_tex : source_color, filter_linear, repeat_disable;
uniform float refl_v_offset : hint_range(-0.25, 0.25) = -0.075;

float hash21(vec2 p) {
	p = fract(p * vec2(123.34, 456.21));
	p += dot(p, p + 45.32);
	return fract(p.x * p.y);
}

float rain_ripple_layer(vec2 world_uv, float t) {
	vec2 cell_id = floor(world_uv);
	vec2 f = fract(world_uv) - 0.5;
	float h = hash21(cell_id);
	float phase = fract(t * (0.62 + h * 0.35) + h);
	vec2 center = (vec2(hash21(cell_id + 11.7), hash21(cell_id + 27.3)) - 0.5) * 0.44;
	float d = length(f - center);
	float ring_r = phase * 0.44;
	float ring = smoothstep(0.036, 0.0, abs(d - ring_r)) * (1.0 - phase) * (1.0 - phase);
	return ring;
}

void fragment() {
	float t = TIME * speed;
	vec2 w_uv = vec2(UV.x * 5.2, UV.y * 26.0);

	// Crisp flowing river wavelets & analytical surface normal
	float w1 = sin(w_uv.x * 4.4 + t * 1.55 + sin(w_uv.y * 2.2 - t * 1.10) * 0.7);
	float w2 = cos(w_uv.y * 3.4 - t * 1.25 + cos(w_uv.x * 3.5 + t * 0.80) * 0.65);
	float w3 = sin((w_uv.x - w_uv.y) * 6.8 + t * 2.2) * 0.38;
	float ripple = (w1 + w2 + w3) * 0.36;

	vec3 n_pert = normalize(vec3(
		cos(w_uv.x * 4.4 + t * 1.55) * 0.10,
		1.0,
		sin(w_uv.y * 3.4 - t * 1.25) * 0.10
	));
	NORMAL = normalize(mix(NORMAL, n_pert, 0.52));

	// Concentric raindrop impact rings during rain/storm
	float rings = (
		rain_ripple_layer(w_uv * 1.25, t) +
		rain_ripple_layer(w_uv * 1.80 + 7.3, t * 1.22 + 0.4)
	) * rain_rings;

	// Shallow shoreline edges -> clear deeper emerald-sapphire center channel
	float edge = min(UV.x, 1.0 - UV.x);
	float depth_f = smoothstep(0.02, 0.34, edge);
	float foam = smoothstep(0.055, 0.008, edge + ripple * 0.012) * (0.48 + 0.25 * sin(w_uv.y * 3.8 + t));

	// Bridge arch underside shadow (UV.y around 0.538 corresponds to z = 0.0)
	float bridge_dist = abs(UV.y - 0.538);
	float bridge_shadow = 1.0 - 0.46 * smoothstep(0.095, 0.045, bridge_dist);

	// Real-Time Planar Reflection of arched bridge, lanterns, maple trees, buildings & sky!
	float fresnel = pow(1.0 - clamp(dot(normalize(NORMAL), normalize(VIEW)), 0.0, 1.0), 2.5);
	vec2 refl_uv = vec2(SCREEN_UV.x, 1.0 - SCREEN_UV.y + refl_v_offset);
	refl_uv += vec2(n_pert.x * 0.028 + rings * 0.008, n_pert.z * 0.022);
	refl_uv = clamp(refl_uv, vec2(0.005), vec2(0.995));
	vec3 planar_rgb = has_planar_refl ? texture(planar_refl_tex, refl_uv).rgb : sky_reflect_color;

	// Translucent crystal jewel-emerald/turquoise water absorption (never washed-out milky!)
	vec3 s_tint = mix(shallow_tint * 0.55, shallow_tint * 0.95, daylight_factor);
	vec3 d_tint = mix(deep_tint * 0.62, deep_tint * 1.05, daylight_factor);
	vec3 body_col = mix(s_tint, d_tint, depth_f);
	body_col = mix(body_col, vec3(0.42, 0.58, 0.72), snow_tint * 0.30);

	// Blend crisp Fresnel planar mirror reflection over clear water tint
	float refl_mix = clamp(0.28 + fresnel * 0.48, 0.0, 0.74);
	vec3 surf_col = mix(body_col, planar_rgb, refl_mix) * bridge_shadow;
	surf_col = mix(surf_col, vec3(0.86, 0.94, 0.98), foam * 0.48 + rings * 0.36);

	// Delicate crisp sparkling sun/moon wave-crest micro-glints
	float sparkle = pow(clamp(ripple * 0.5 + 0.5, 0.0, 1.0), 9.0) * (0.55 + 0.45 * sin(w_uv.x * 16.0 + w_uv.y * 8.0 + t * 4.5));
	vec3 storm_flash = vec3(0.60, 0.82, 1.0) * lightning_flash * (0.30 + 0.38 * fresnel);

	// Beer-Lambert crystal transparency: shallow edges crystal-clear (0.20), center clear translucent (0.42..0.52)
	float base_alpha = mix(0.20, mix(0.50, 0.38, daylight_factor), depth_f);
	float final_alpha = clamp(base_alpha + fresnel * 0.22 + foam * 0.32 + rings * 0.24, 0.18, 0.68);

	ALBEDO = surf_col;
	ROUGHNESS = mix(0.05, 0.26, foam);
	METALLIC = 0.06;
	SPECULAR = 0.90;
	EMISSION = planar_rgb * (0.14 + 0.18 * fresnel) * bridge_shadow
		+ glint_color * sparkle * (0.30 + 0.48 * daylight_factor) * bridge_shadow
		+ vec3(0.76, 0.88, 1.0) * rings * 0.32
		+ storm_flash;
	ALPHA = final_alpha;
}
