shader_type spatial;
render_mode unshaded, cull_disabled, depth_draw_opaque;

uniform sampler2D albedo_tex : source_color, filter_nearest, repeat_disable;
uniform vec4 modulate_color : source_color = vec4(1.0, 1.0, 1.0, 1.0);
uniform vec3 env_tint : source_color = vec3(1.0, 1.0, 1.0);
uniform float alpha_scissor : hint_range(0.0, 1.0) = 0.5;
uniform float billboard_roll_rad = 0.0;
uniform float up_normal_bias : hint_range(0.0, 1.0) = 0.72;

void vertex() {
	// Rotate quad around Z in its billboard plane for subtle walk tilt / recoil kick
	float c = cos(billboard_roll_rad);
	float s = sin(billboard_roll_rad);
	vec2 rotated_xy = vec2(VERTEX.x * c - VERTEX.y * s, VERTEX.x * s + VERTEX.y * c);
	VERTEX.xy = rotated_xy;

	// BILLBOARD_FIXED_Y: lock Y axis upright while facing horizontal camera plane 360 degrees
	vec3 obj_scale = vec3(
		length(MODEL_MATRIX[0].xyz),
		length(MODEL_MATRIX[1].xyz),
		length(MODEL_MATRIX[2].xyz)
	);
	vec3 cam_right_ws = vec3(INV_VIEW_MATRIX[0].x, 0.0, INV_VIEW_MATRIX[0].z);
	if (dot(cam_right_ws, cam_right_ws) < 0.0001) {
		cam_right_ws = vec3(1.0, 0.0, 0.0);
	} else {
		cam_right_ws = normalize(cam_right_ws);
	}
	vec3 cam_up_ws = vec3(0.0, 1.0, 0.0);
	vec3 cam_back_ws = normalize(cross(cam_right_ws, cam_up_ws));

	vec3 world_pos = MODEL_MATRIX[3].xyz
		+ cam_right_ws * (VERTEX.x * obj_scale.x)
		+ cam_up_ws * (VERTEX.y * obj_scale.y)
		+ cam_back_ws * (VERTEX.z * obj_scale.z);

	POSITION = PROJECTION_MATRIX * VIEW_MATRIX * vec4(world_pos, 1.0);
}

void fragment() {
	vec4 tex = texture(albedo_tex, UV);
	float combined_a = tex.a * modulate_color.a;
	if (tex.a < alpha_scissor || combined_a < alpha_scissor) {
		discard;
	}
	// Unshaded flat output tinted strictly by atmosphere mood so baked 3-tone pixels stay crisp (no double lighting)
	ALBEDO = tex.rgb * modulate_color.rgb * env_tint;
	ALPHA = 1.0;
	ALPHA_SCISSOR_THRESHOLD = alpha_scissor;
}
