shader_type spatial;
render_mode unshaded, depth_draw_never, cull_disabled;

// LUDUS-HARNESS v8.7 — Universal Book-Grounded HD-2D SDF Particle Shader (`HD2D-PARTICLE-CRAFT-01` / `HD2D-WEATHER-PARTICLES-01`)
// Eliminates raw square BoxMesh/QuadMesh programmer particles across WebGL2 & Forward+:
//   shape_mode 0 = Soft Glowing Bokeh Orb (ambient fireflies, pollen, near bokeh snow, spirit motes)
//   shape_mode 1 = 4-Point Pixel Hit-Spark Starburst (Swink Contact/Hitstop peak cross + storm sky sparks)
//   shape_mode 2 = Velocity-Stretched Tapered Needle Spark (ballistic directional hit spray)
//   shape_mode 3 = Silky Multi-Lobe Smoke / Mist / Spindrift Wisp (Gurney contrast backing & wind dust)
//   shape_mode 4 = Wind-Slanted Tapered Precipitation Streak SDF (rain / sleet with tilted Y-cylindrical billboarding!)
//   shape_mode 5 = Organic Drifting Leaf / Petal SDF (curved tapered foliage with per-particle tumble)
//   shape_mode 6 = Expanding Flat Ground Rain-Ripple Ring SDF (concentric stone/puddle impact rings!)
//   shape_mode 7 = Delicate 6-Pointed Crystalline Snowflake SDF (hexagonal rotational crystal + soft frost core!)
// Respects COLOR (for CPUParticles3D color_ramp) AND tint_color uniform.

uniform int shape_mode : hint_range(0, 7) = 0;
uniform vec4 tint_color : source_color = vec4(1.0, 0.88, 0.56, 1.0);
uniform vec4 core_color : source_color = vec4(1.0, 0.99, 0.92, 1.0);
uniform float emission_boost : hint_range(0.2, 4.0) = 1.65;
uniform float pixel_steps : hint_range(8.0, 64.0) = 24.0;
uniform float billboard_mode_flag : hint_range(0.0, 2.0) = 1.0;
uniform float roll_rad : hint_range(-6.28318, 6.28318) = 0.0;
uniform float slant_rad : hint_range(-1.1, 1.1) = 0.0;
uniform float erosion_progress : hint_range(0.0, 1.0) = 0.0;

void vertex() {
	if (billboard_mode_flag > 1.5) {
		// Wind-tilted Y-cylindrical billboarding: streaks lean dynamically with live wind (`slant_rad`)
		// while facing the pitched telephoto camera crisply!
		vec3 scale_xyz = vec3(
			length(MODEL_MATRIX[0].xyz),
			length(MODEL_MATRIX[1].xyz),
			length(MODEL_MATRIX[2].xyz)
		);
		vec3 cam_fwd = INV_VIEW_MATRIX[2].xyz;
		vec3 horiz_fwd = vec3(cam_fwd.x, 0.0, cam_fwd.z);
		if (dot(horiz_fwd, horiz_fwd) < 0.0001) {
			horiz_fwd = vec3(0.0, 0.0, 1.0);
		} else {
			horiz_fwd = normalize(horiz_fwd);
		}
		vec3 base_right = normalize(cross(vec3(0.0, 1.0, 0.0), horiz_fwd));
		vec3 tilted_up = normalize(vec3(0.0, 1.0, 0.0) * cos(slant_rad) + base_right * sin(slant_rad));
		vec3 tilted_right = normalize(cross(tilted_up, horiz_fwd));
		mat4 mv = mat4(
			vec4(tilted_right * scale_xyz.x, 0.0),
			vec4(tilted_up * scale_xyz.y, 0.0),
			vec4(horiz_fwd * scale_xyz.z, 0.0),
			MODEL_MATRIX[3]
		);
		MODELVIEW_MATRIX = VIEW_MATRIX * mv;
	} else if (billboard_mode_flag > 0.5) {
		// Full camera-facing billboard preserving per-particle 2D Z-angle spin from CPUParticles3D!
		vec3 sx = vec3(length(MODEL_MATRIX[0].xyz));
		vec3 sy = vec3(length(MODEL_MATRIX[1].xyz));
		vec3 sz = vec3(length(MODEL_MATRIX[2].xyz));
		// Extract particle local Z-roll angle encoded in MODEL_MATRIX[0].xy when particle angle/angular_velocity is active
		float spin = atan(MODEL_MATRIX[0].y, MODEL_MATRIX[0].x);
		float cs = cos(spin);
		float sn = sin(spin);
		vec3 cam_r = normalize(INV_VIEW_MATRIX[0].xyz);
		vec3 cam_u = normalize(INV_VIEW_MATRIX[1].xyz);
		vec3 cam_f = normalize(INV_VIEW_MATRIX[2].xyz);
		vec3 rot_r = cam_r * cs + cam_u * sn;
		vec3 rot_u = -cam_r * sn + cam_u * cs;
		mat4 mv = mat4(
			vec4(rot_r * sx.x, 0.0),
			vec4(rot_u * sy.y, 0.0),
			vec4(cam_f * sz.z, 0.0),
			MODEL_MATRIX[3]
		);
		MODELVIEW_MATRIX = VIEW_MATRIX * mv;
	}
}

void fragment() {
	vec2 p0 = UV * 2.0 - 1.0;
	float cr = cos(roll_rad);
	float sr = sin(roll_rad);
	vec2 p = vec2(p0.x * cr - p0.y * sr, p0.x * sr + p0.y * cr);
	float r = length(p);

	float mask = 0.0;
	float core = 0.0;
	float volume_shade = 1.0;

	if (shape_mode == 0) {
		// Soft Glowing Bokeh Orb: luminous pinpoint core + silky radial falloff
		float falloff = smoothstep(1.0, 0.08, r);
		mask = falloff * falloff * falloff;
		core = smoothstep(0.42, 0.0, r);
	} else if (shape_mode == 1) {
		// Razor-Sharp 4-Point Octopath Hit-Spark Starburst Cross
		vec2 ap = abs(p);
		float ray_h = smoothstep(0.095, 0.0, ap.y) * pow(smoothstep(1.0, 0.0, ap.x), 1.35);
		float ray_v = smoothstep(0.095, 0.0, ap.x) * pow(smoothstep(1.0, 0.0, ap.y), 1.35);
		float halo = smoothstep(0.52, 0.0, r) * 0.42;
		float diamond = smoothstep(0.32, 0.0, ap.x + ap.y);
		mask = clamp(max(max(ray_h, ray_v), max(diamond, halo)), 0.0, 1.0);
		core = smoothstep(0.24, 0.0, ap.x + ap.y);
	} else if (shape_mode == 2) {
		// Tapered Directional Spark Needle
		float head_w = mix(0.06, 0.44, smoothstep(-1.0, 0.62, p.y)) * smoothstep(1.0, 0.62, p.y);
		mask = smoothstep(head_w + 0.06, max(0.008, head_w * 0.14), abs(p.x)) * smoothstep(1.0, 0.80, abs(p.y));
		core = smoothstep(head_w * 0.48, 0.0, abs(p.x)) * smoothstep(-0.35, 0.72, p.y);
	} else if (shape_mode == 3) {
		// Silky Multi-Lobe Smoke / Mist / Spindrift Wisp (Gilland 2/3 Lit : 1/3 Shadow + Center-Out C-Wisp Erosion)
		float ang = atan(p.y, p.x);
		float wobble = 0.76 + 0.15 * sin(ang * 3.0 + 0.6) + 0.07 * cos(ang * 5.0);
		float puff = smoothstep(wobble, wobble * 0.12, r);
		mask = puff * puff;
		// Gilland 2/3 Lit : 1/3 Shadow Implied-Sphere Volume Shading (upper 2/3 softly lit, lower 1/3 deepened)
		float lit_hemi = smoothstep(-0.65, 0.45, -p.y);
		volume_shade = mix(0.62, 1.18, lit_hemi);
		core = smoothstep(wobble * 0.40, 0.0, r) * (0.18 + 0.22 * lit_hemi);
		// Gilland Negative-Space Center-Out Erosion into organic C-wisps once erosion_progress > 0.30
		if (erosion_progress > 0.30) {
			float erode_t = clamp((erosion_progress - 0.30) / 0.70, 0.0, 1.0);
			vec2 hole_p = p - vec2(0.09, -0.05);
			float hole_ang = atan(hole_p.y, hole_p.x);
			float hole_wobble = 1.0 + 0.14 * sin(hole_ang * 3.0 - 0.8);
			float hole_r = mix(0.04, 0.76, erode_t * erode_t) * hole_wobble;
			float cavity_keep = smoothstep(hole_r - 0.14, hole_r + 0.12, length(hole_p));
			mask *= cavity_keep;
		}
	} else if (shape_mode == 4) {
		// Wind-Slanted Tapered Precipitation Streak SDF (rain / sleet droplet streak)
		float y_taper = smoothstep(-1.0, 0.18, p.y) * smoothstep(1.0, 0.58, p.y);
		float half_w = mix(0.07, 0.26, smoothstep(-0.85, 0.48, p.y)) * smoothstep(1.0, 0.62, p.y);
		mask = smoothstep(half_w + 0.09, max(0.01, half_w * 0.18), abs(p.x)) * y_taper;
		core = smoothstep(half_w * 0.55, 0.0, abs(p.x)) * smoothstep(-0.2, 0.68, p.y) * 0.90;
	} else if (shape_mode == 5) {
		// Organic Drifting Leaf / Petal SDF (curved silhouette + central vein)
		float curve_x = p.x - 0.16 * (p.y * p.y - 0.35);
		float len_mask = smoothstep(0.94, 0.52, abs(p.y));
		float width_env = 0.52 * sqrt(max(0.0, 1.0 - p.y * p.y * 1.04));
		float tip_pinch = smoothstep(0.96, 0.32, abs(p.y));
		float edge_d = abs(curve_x) / max(0.04, width_env * tip_pinch + 0.02);
		mask = smoothstep(1.06, 0.48, edge_d) * len_mask;
		core = smoothstep(0.24, 0.0, abs(curve_x)) * smoothstep(0.75, 0.0, abs(p.y)) * 0.45;
	} else if (shape_mode == 6) {
		// Expanding Flat Ground Rain-Ripple Ring SDF (crisp thin outer ring + faint inner echo ring)
		float outer_ring = smoothstep(0.14, 0.0, abs(r - 0.78)) * smoothstep(1.0, 0.85, r);
		float inner_ring = smoothstep(0.10, 0.0, abs(r - 0.44)) * 0.42;
		mask = clamp(outer_ring + inner_ring, 0.0, 1.0);
		core = smoothstep(0.06, 0.0, abs(r - 0.78));
	} else {
		// Natural Soft-Faceted HD-2D Snow Grain SDF (organic frost crystal core without oversized asterisk spikes!)
		float ang = atan(p.y, p.x);
		float facet = 0.78 + 0.12 * cos(ang * 6.0);
		float soft_grain = smoothstep(facet, facet * 0.16, r);
		float frost_halo = smoothstep(1.0, 0.18, r) * 0.24;
		mask = clamp(soft_grain * soft_grain + frost_halo, 0.0, 1.0);
		core = smoothstep(0.46, 0.0, r) * 0.75;
	}

	vec4 base_c = tint_color * COLOR;
	float final_a = mask * base_c.a;
	if (final_a < 0.015) {
		discard;
	}
	vec3 rgb = mix(base_c.rgb, core_color.rgb, clamp(core * 0.82, 0.0, 1.0)) * emission_boost * volume_shade;
	ALBEDO = rgb;
	ALPHA = clamp(final_a, 0.0, 1.0);
}
