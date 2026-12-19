shader_type spatial;
render_mode unshaded, depth_draw_never, cull_disabled;

// LUDUS-HARNESS v8.1 — Universal Book-Grounded HD-2D SDF Particle Shader (`HD2D-PARTICLE-CRAFT-01`)
// Eliminates raw square BoxMesh/QuadMesh programmer particles across WebGL2 & Forward+:
//   shape_mode 0 = Soft Glowing Bokeh Orb (ambient fireflies, spirit motes, floating embers)
//   shape_mode 1 = 4-Point Pixel Hit-Spark Starburst (Swink Contact/Hitstop peak cross)
//   shape_mode 2 = Velocity-Stretched Tapered Needle Spark (ballistic directional hit spray)
//   shape_mode 3 = Dark-Edged Smoke / Ink Wisp or Angular Shard (Gurney figure-ground contrast backing)
//   shape_mode 4 = Tapered Precipitation Streak SDF (rain / sleet with Y-cylindrical billboarding)
//   shape_mode 5 = Organic Drifting Leaf / Petal / Spore SDF (foliage motes)
// Respects COLOR (for CPUParticles3D color_ramp) AND tint_color uniform (for standalone lifetime-tracked meshes).

uniform int shape_mode : hint_range(0, 5) = 0;
uniform vec4 tint_color : source_color = vec4(1.0, 0.88, 0.56, 1.0);
uniform vec4 core_color : source_color = vec4(1.0, 0.99, 0.92, 1.0);
uniform float emission_boost : hint_range(0.2, 4.0) = 1.65;
uniform float pixel_steps : hint_range(8.0, 64.0) = 24.0;
uniform float billboard_mode_flag : hint_range(0.0, 2.0) = 1.0;
uniform float roll_rad : hint_range(-6.28318, 6.28318) = 0.0;

void vertex() {
	if (billboard_mode_flag > 1.5) {
		// Y-axis cylindrical billboarding: keeps vertical streaks upright under pitched telephoto cameras
		vec3 scale_xyz = vec3(
			length(MODEL_MATRIX[0].xyz),
			length(MODEL_MATRIX[1].xyz),
			length(MODEL_MATRIX[2].xyz)
		);
		vec3 up = vec3(0.0, 1.0, 0.0);
		vec3 cam_fwd = INV_VIEW_MATRIX[2].xyz;
		vec3 horiz_fwd = vec3(cam_fwd.x, 0.0, cam_fwd.z);
		if (dot(horiz_fwd, horiz_fwd) < 0.0001) {
			horiz_fwd = vec3(0.0, 0.0, 1.0);
		} else {
			horiz_fwd = normalize(horiz_fwd);
		}
		vec3 right = normalize(cross(up, horiz_fwd));
		mat4 mv = mat4(
			vec4(right * scale_xyz.x, 0.0),
			vec4(up * scale_xyz.y, 0.0),
			vec4(horiz_fwd * scale_xyz.z, 0.0),
			MODEL_MATRIX[3]
		);
		MODELVIEW_MATRIX = VIEW_MATRIX * mv;
	} else if (billboard_mode_flag > 0.5) {
		mat4 mv = mat4(
			vec4(normalize(INV_VIEW_MATRIX[0].xyz) * length(MODEL_MATRIX[0].xyz), 0.0),
			vec4(normalize(INV_VIEW_MATRIX[1].xyz) * length(MODEL_MATRIX[1].xyz), 0.0),
			vec4(normalize(INV_VIEW_MATRIX[2].xyz) * length(MODEL_MATRIX[2].xyz), 0.0),
			MODEL_MATRIX[3]
		);
		MODELVIEW_MATRIX = VIEW_MATRIX * mv;
	}
}

void fragment() {
	// Smooth analytical SDF (zero coarse mosaic blocks at large starburst/smoke scales!)
	vec2 p0 = UV * 2.0 - 1.0;
	float cr = cos(roll_rad);
	float sr = sin(roll_rad);
	vec2 p = vec2(p0.x * cr - p0.y * sr, p0.x * sr + p0.y * cr);
	float r = length(p);

	float mask = 0.0;
	float core = 0.0;

	if (shape_mode == 0) {
		// Soft Glowing Bokeh Orb: luminous pinpoint core + silky radial falloff (ZERO square edges!)
		float falloff = smoothstep(1.0, 0.08, r);
		mask = falloff * falloff * falloff;
		core = smoothstep(0.42, 0.0, r);
	} else if (shape_mode == 1) {
		// Razor-Sharp 4-Point Octopath Hit-Spark Starburst Cross (slender tapered rays + bright diamond core)
		vec2 ap = abs(p);
		float ray_h = smoothstep(0.095, 0.0, ap.y) * pow(smoothstep(1.0, 0.0, ap.x), 1.35);
		float ray_v = smoothstep(0.095, 0.0, ap.x) * pow(smoothstep(1.0, 0.0, ap.y), 1.35);
		float halo = smoothstep(0.52, 0.0, r) * 0.42;
		float diamond = smoothstep(0.32, 0.0, ap.x + ap.y);
		mask = clamp(max(max(ray_h, ray_v), max(diamond, halo)), 0.0, 1.0);
		core = smoothstep(0.24, 0.0, ap.x + ap.y);
	} else if (shape_mode == 2) {
		// Tapered Directional Spark Needle (bright leading head, razor-thin trailing tail along Y)
		float head_w = mix(0.06, 0.44, smoothstep(-1.0, 0.62, p.y)) * smoothstep(1.0, 0.62, p.y);
		mask = smoothstep(head_w + 0.06, max(0.008, head_w * 0.14), abs(p.x)) * smoothstep(1.0, 0.80, abs(p.y));
		core = smoothstep(head_w * 0.48, 0.0, abs(p.x)) * smoothstep(-0.35, 0.72, p.y);
	} else if (shape_mode == 3) {
		// Silky Multi-Lobe Ink / Smoke Contrast Wisp (soft feathered organic puff, zero mosaic blocks!)
		float ang = atan(p.y, p.x);
		float wobble = 0.76 + 0.15 * sin(ang * 3.0 + 0.6) + 0.07 * cos(ang * 5.0);
		float puff = smoothstep(wobble, wobble * 0.12, r);
		mask = puff * puff;
		core = smoothstep(wobble * 0.40, 0.0, r) * 0.25;
	} else if (shape_mode == 4) {
		// Tapered Precipitation Streak SDF (rain / sleet droplet streak)
		float y_taper = smoothstep(-1.0, 0.22, p.y) * smoothstep(1.0, 0.56, p.y);
		float half_w = mix(0.06, 0.22, smoothstep(-0.85, 0.45, p.y)) * smoothstep(1.0, 0.65, p.y);
		mask = smoothstep(half_w + 0.08, max(0.01, half_w * 0.20), abs(p.x)) * y_taper;
		core = smoothstep(half_w * 0.55, 0.0, abs(p.x)) * smoothstep(-0.2, 0.65, p.y) * 0.85;
	} else {
		// Organic Drifting Leaf / Petal / Spore SDF (curved tapered silhouette + subtle central vein)
		float curve_x = p.x - 0.16 * (p.y * p.y - 0.35);
		float len_mask = smoothstep(0.94, 0.55, abs(p.y));
		float width_env = 0.48 * sqrt(max(0.0, 1.0 - p.y * p.y * 1.05));
		float tip_pinch = smoothstep(0.96, 0.35, abs(p.y));
		float edge_d = abs(curve_x) / max(0.04, width_env * tip_pinch + 0.02);
		mask = smoothstep(1.06, 0.52, edge_d) * len_mask;
		core = smoothstep(0.24, 0.0, abs(curve_x)) * smoothstep(0.75, 0.0, abs(p.y)) * 0.45;
	}

	vec4 base_c = tint_color * COLOR;
	float final_a = mask * base_c.a;
	if (final_a < 0.015) {
		discard;
	}
	vec3 rgb = mix(base_c.rgb, core_color.rgb, clamp(core * 0.82, 0.0, 1.0)) * emission_boost;
	ALBEDO = rgb;
	ALPHA = clamp(final_a, 0.0, 1.0);
}
