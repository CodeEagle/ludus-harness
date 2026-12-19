shader_type spatial;
render_mode blend_mix, depth_draw_opaque, cull_back, diffuse_burley, specular_schlick_ggx;
// LUDUS-HARNESS v8.11 — WebGL2-Safe Opaque Architectural Roof Cutaway Shader (`HD2D-ROOF-CUTAWAY-01`)
// Zero geometry scale-shrink deformation, zero multi-mesh alpha-sorting pops, smooth radial eave-to-ridge
// Interleaved Gradient Noise (IGN) stipple dissolve with warm diorama timber cross-section wavefront rim,
// and integrated PBR wetness darkening + winter roof snow accumulation.

uniform sampler2D albedo_tex : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform bool has_albedo_tex = false;
uniform vec4 albedo_tint : source_color = vec4(1.0);

uniform sampler2D normal_tex : hint_normal, filter_linear_mipmap_anisotropic, repeat_enable;
uniform bool has_normal_tex = false;
uniform float normal_scale : hint_range(0.0, 1.0) = 0.40;

uniform sampler2D roughness_tex : hint_roughness_r, filter_linear_mipmap_anisotropic, repeat_enable;
uniform bool has_roughness_tex = false;
uniform float base_roughness : hint_range(0.70, 1.0) = 0.93;
uniform float base_specular : hint_range(0.0, 0.35) = 0.12;

uniform float cutaway_amount : hint_range(0.0, 1.0) = 0.0;
uniform vec3 focus_world_pos = vec3(0.0);
uniform float eave_world_z = -2.0;
uniform float cutaway_radius : hint_range(1.0, 16.0) = 5.4;
uniform vec3 edge_rim_color : source_color = vec3(1.0, 0.82, 0.46);

uniform float weather_wet : hint_range(0.0, 1.0) = 0.0;
uniform float weather_snow : hint_range(0.0, 1.0) = 0.0;
uniform float lightning_flash : hint_range(0.0, 1.0) = 0.0;
uniform vec3 base_emission : source_color = vec3(0.0);
uniform float base_emission_energy : hint_range(0.0, 6.0) = 0.0;
uniform float night_lamp_factor : hint_range(0.0, 1.0) = 1.0;

float rc_hash(vec2 p) {
	return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453123);
}

float rc_noise(vec2 p) {
	vec2 i = floor(p);
	vec2 f = fract(p);
	f = f * f * (3.0 - 2.0 * f);
	return mix(
		mix(rc_hash(i), rc_hash(i + vec2(1.0, 0.0)), f.x),
		mix(rc_hash(i + vec2(0.0, 1.0)), rc_hash(i + vec2(1.0, 1.0)), f.x),
		f.y
	);
}

void fragment() {
	vec3 wpos = (INV_VIEW_MATRIX * vec4(VERTEX, 1.0)).xyz;
	vec3 wnrm = normalize((INV_VIEW_MATRIX * vec4(NORMAL, 0.0)).xyz);

	float wave_edge = 0.0;
	if (cutaway_amount > 0.001) {
		// Smooth architectural wipe: opens radially from actor XZ AND sweeps naturally from front eave inward to ridge
		float rad = length(wpos.xz - focus_world_pos.xz) / max(0.5, cutaway_radius);
		float eave_sweep = clamp((eave_world_z - wpos.z) / max(1.0, cutaway_radius * 1.15), 0.0, 1.0);
		float spatial_delay = clamp(rad * 0.28 + eave_sweep * 0.22, 0.0, 0.48);
		float local_t = clamp((cutaway_amount * 1.52) - spatial_delay, 0.0, 1.0);

		// Sub-pixel crisp Interleaved Gradient Noise (IGN) stipple — stays 100% in opaque depth pass!
		float dither_val = fract(52.9829189 * fract(0.06711056 * FRAGCOORD.x + 0.00583715 * FRAGCOORD.y));
		if (local_t >= 0.995 || local_t > dither_val) {
			discard;
		}
		// Delicate warm miniature-diorama timber cross-section glow along the retreating dissolve wavefront
		wave_edge = smoothstep(0.16, 0.0, abs(local_t - dither_val))
			* smoothstep(0.0, 0.12, local_t)
			* smoothstep(1.0, 0.86, local_t);
	}

	vec3 alb = albedo_tint.rgb;
	if (has_albedo_tex) {
		alb *= texture(albedo_tex, UV).rgb;
	}

	float rough = base_roughness;
	if (has_roughness_tex) {
		rough = max(base_roughness * 0.90, texture(roughness_tex, UV).r);
	}

	// Integrated rain wetness darkening + subtle wet slate sheen (matches hd2d_weather_surface.gdshader)
	float up_n = clamp(wnrm.y, 0.0, 1.0);
	float wet_mask = weather_wet * clamp(0.45 + 0.55 * up_n, 0.0, 1.0);
	alb *= mix(1.0, 0.64, wet_mask);
	rough = mix(rough, 0.72, wet_mask * 0.65);
	float spec = mix(base_specular, 0.36, wet_mask);

	// Integrated organic upward-facing winter roof snow accumulation
	float sn_n = rc_noise(wpos.xz * 1.15) * 0.65 + rc_noise(wpos.xz * 3.1 + 4.2) * 0.35;
	float snow_cov = smoothstep(0.28, 0.74, up_n + (sn_n - 0.48) * 0.35) * weather_snow;
	vec3 snow_alb = mix(vec3(0.84, 0.90, 0.98), vec3(0.95, 0.97, 1.0), sn_n);
	alb = mix(alb, snow_alb, snow_cov * 0.90);
	rough = mix(rough, 0.86, snow_cov);

	// Brief sky-flash specular graze during thunderstorm lightning strikes + preserved window/lantern night emission
	vec3 emit = edge_rim_color * wave_edge * 0.85;
	if (base_emission_energy > 0.01) {
		vec3 em_src = has_albedo_tex ? (texture(albedo_tex, UV).rgb * max(base_emission, vec3(0.35))) : base_emission;
		emit += em_src * base_emission_energy * night_lamp_factor;
		alb = mix(alb * vec3(0.56, 0.60, 0.66), alb, night_lamp_factor);
	}
	emit += vec3(0.48, 0.66, 0.96) * lightning_flash * up_n * (0.22 + wet_mask * 0.28);

	ALBEDO = alb;
	ROUGHNESS = rough;
	SPECULAR = spec;
	METALLIC = 0.0;
	EMISSION = emit;

	if (has_normal_tex) {
		NORMAL_MAP = texture(normal_tex, UV).rgb;
		NORMAL_MAP_DEPTH = normal_scale;
	}
}
