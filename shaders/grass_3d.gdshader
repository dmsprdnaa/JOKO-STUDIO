shader_type spatial;
render_mode cull_disabled, depth_draw_opaque;

global uniform vec3 player_pos;
global uniform vec3 player_trail_pos;
global uniform float grass_dodge_boost;

uniform sampler2D grass_tex : source_color, filter_nearest;
uniform float alpha_scissor : hint_range(0.0, 1.0) = 0.5;
uniform float wind_speed = 2.1;
uniform float wind_strength = 0.11;
uniform float push_radius = 1.95;
uniform float push_strength = 0.92;

void vertex() {
	vec3 world_origin = (MODEL_MATRIX * vec4(0.0, 0.0, 0.0, 1.0)).xyz;
	float tip = clamp(1.0 - UV.y, 0.0, 1.0);

	// Natural wind sway anchored at ground root
	float phase = world_origin.x * 1.4 + world_origin.z * 0.9;
	float wind_x = sin(TIME * wind_speed + phase) * wind_strength * (tip * tip);
	float wind_z = cos(TIME * (wind_speed * 0.8) + phase * 0.7) * (wind_strength * 0.5) * (tip * tip);

	// Smooth clamped radial parting around player + damped trail spring-back + dodge pulse
	float eff_radius = clamp(push_radius + grass_dodge_boost * 0.35, 1.0, 2.35);
	float eff_strength = clamp(push_strength + grass_dodge_boost * 0.24, 0.2, 1.15);

	vec2 to_grass_now = world_origin.xz - player_pos.xz;
	float dist_now = length(to_grass_now);
	float push_now = smoothstep(eff_radius, 0.0, dist_now);

	vec2 to_grass_trail = world_origin.xz - player_trail_pos.xz;
	float dist_trail = length(to_grass_trail);
	float push_trail = smoothstep(eff_radius * 0.9, 0.0, dist_trail) * 0.78;

	float push_t = clamp(max(push_now, push_trail), 0.0, 1.0);
	vec2 active_vec = (push_now >= push_trail) ? to_grass_now : to_grass_trail;
	float active_dist = length(active_vec);
	vec2 push_dir = active_dist > 0.001 ? (active_vec / active_dist) : vec2(1.0, 0.0);

	vec2 horiz_disp = vec2(
		wind_x + push_dir.x * push_t * eff_strength * tip,
		wind_z + push_dir.y * push_t * eff_strength * tip
	);
	float max_horiz = 1.05 * tip;
	float hlen = length(horiz_disp);
	if (hlen > max_horiz && hlen > 0.0001) {
		horiz_disp = (horiz_disp / hlen) * max_horiz;
	}

	float vert_disp = clamp(-push_t * 0.32 * tip, -0.34 * tip, 0.06 * tip);
	vec3 world_delta = vec3(horiz_disp.x, vert_disp, horiz_disp.y);

	vec3 local_delta = (inverse(MODEL_MATRIX) * vec4(world_delta, 0.0)).xyz;
	VERTEX += local_delta;
}

void fragment() {
	vec4 tex = texture(grass_tex, UV);
	if (tex.a < alpha_scissor) {
		discard;
	}
	ALBEDO = tex.rgb * COLOR.rgb;
	ROUGHNESS = 0.88;
}
