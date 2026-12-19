shader_type spatial;
render_mode blend_mix, depth_draw_opaque, cull_back;
// LUDUS-HARNESS v8.9 — Submerged Stone Riverbed & Animated Light Caustics (`HD2D-WATER-CLARITY-01`)
// Placed on visual Layer 4 beneath translucent `hd2d_water.gdshader` (Layer 2) so shallow-to-deep riverbeds,
// submerged stones, and dancing dual-octave refractive caustics gleam unmistakably through crystal-clear water!

uniform sampler2D albedo_tex : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform vec2 uv_scale = vec2(3.5, 14.0);
uniform vec3 shallow_tint : source_color = vec3(0.36, 0.56, 0.54);
uniform vec3 deep_tint : source_color = vec3(0.10, 0.26, 0.36);
uniform vec3 caustic_color : source_color = vec3(0.68, 0.94, 0.98);
uniform float caustic_strength : hint_range(0.0, 2.0) = 0.82;
uniform float flow_speed : hint_range(0.1, 3.0) = 0.85;

varying vec3 v_world_pos;

float c_wave(vec2 p, float t) {
	float a = sin(p.x * 3.1 + t * 1.65 + sin(p.y * 2.3 - t * 1.15) * 1.1);
	float b = cos(p.y * 2.9 - t * 1.40 + cos(p.x * 2.7 + t * 0.95) * 1.1);
	return 0.5 + 0.5 * (a * b);
}

void vertex() {
	v_world_pos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
}

void fragment() {
	float t = TIME * flow_speed;
	vec3 stone = texture(albedo_tex, UV * uv_scale).rgb;

	// Smooth seamless depth curve across single riverbed plane (zero straight crease lines!)
	float lat = abs(v_world_pos.x) / 2.6;
	float shallow_f = smoothstep(0.18, 0.95, clamp(lat, 0.0, 1.0));
	vec3 bed_col = stone * mix(deep_tint, shallow_tint, shallow_f);

	// Soft bridge arch contact shadow right underneath the stone bridge span (z around 0.0)
	float bridge_shadow = 1.0 - 0.52 * smoothstep(2.35, 1.15, abs(v_world_pos.z));

	// Dual-octave intersecting underwater light caustics network (`水底焦散`)
	vec2 wp = v_world_pos.xz;
	float w1 = c_wave(wp * 1.35, t);
	float w2 = c_wave(wp * 2.15 + vec2(3.7, -5.2), t * 1.25);
	float net = pow(clamp(w1 * w2 * 1.55, 0.0, 1.0), 2.5);
	float fine_net = pow(clamp(abs(sin(wp.x * 6.5 + t * 2.2 + sin(wp.y * 4.0)) * cos(wp.y * 5.2 - t * 1.9)), 0.0, 1.0), 3.2) * 0.42;
	float caustics = clamp(net + fine_net, 0.0, 1.15) * bridge_shadow * (0.68 + 0.32 * shallow_f);

	ALBEDO = bed_col * bridge_shadow;
	ROUGHNESS = 0.92;
	SPECULAR = 0.14;
	EMISSION = caustic_color * caustics * caustic_strength * 0.40;
}
