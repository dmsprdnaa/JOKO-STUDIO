shader_type spatial;
render_mode unshaded, cull_disabled;

uniform sampler2D albedo_tex : source_color, filter_nearest, repeat_disable;
uniform vec4 modulate_color : source_color = vec4(1.0, 1.0, 1.0, 0.4);
uniform vec3 env_tint : source_color = vec3(1.0, 1.0, 1.0);
uniform float alpha_scissor : hint_range(0.0, 1.0) = 0.5;
uniform float billboard_roll_rad = 0.0;
uniform float up_normal_bias : hint_range(0.0, 1.0) = 0.72;

void vertex() {
	float c = cos(billboard_roll_rad);
	float s = sin(billboard_roll_rad);
	vec2 rotated_xy = vec2(VERTEX.x * c - VERTEX.y * s, VERTEX.x * s + VERTEX.y * c);
	VERTEX.xy = rotated_xy;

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
	if (tex.a < alpha_scissor) {
		discard;
	}
	ALBEDO = tex.rgb * modulate_color.rgb * env_tint;
	ALPHA = clamp(modulate_color.a, 0.0, 1.0);
}
