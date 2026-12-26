shader_type spatial;
render_mode cull_disabled, depth_draw_opaque, specular_disabled;

uniform sampler2D albedo_tex : source_color, filter_nearest, repeat_disable;
uniform vec4 modulate_color : source_color = vec4(1.0, 1.0, 1.0, 1.0);
uniform float alpha_scissor : hint_range(0.0, 1.0) = 0.5;
uniform bool eye_glow_enabled = false;
uniform float eye_glow_strength : hint_range(0.0, 4.0) = 1.65;

void fragment() {
	vec4 tex = texture(albedo_tex, UV);
	float dither = fract(sin(dot(floor(FRAGCOORD.xy * 0.5), vec2(12.9898, 78.233))) * 43758.5453);
	if (tex.a < alpha_scissor || modulate_color.a <= dither) {
		discard;
	}
	vec3 base_col = tex.rgb * min(modulate_color.rgb, vec3(1.0));
	float eye_mask = eye_glow_enabled ? (smoothstep(0.22, 0.34, tex.r - tex.b) * smoothstep(0.55, 0.70, tex.r) * smoothstep(0.44, 0.56, tex.g)) : 0.0;
	ALBEDO = base_col;
	EMISSION = max(modulate_color.rgb - vec3(1.0), vec3(0.0)) * tex.rgb + tex.rgb * vec3(1.18, 0.96, 0.38) * (eye_mask * eye_glow_strength * modulate_color.a);
	ALPHA = 1.0;
	ALPHA_SCISSOR_THRESHOLD = alpha_scissor;
	ROUGHNESS = 0.92;
}

void light() {
	// Keep directional sunlight balanced across 360-deg camera orbits while reacting crisply to Night Flashlight & Lanterns.
	float ndl = dot(NORMAL, LIGHT);
	float wrap = LIGHT_IS_DIRECTIONAL ? clamp(ndl * 0.25 + 0.85, 0.72, 1.05) : clamp(abs(ndl) * 0.50 + 0.55, 0.45, 1.15);
	float gain = LIGHT_IS_DIRECTIONAL ? 0.55 : 0.85;
	DIFFUSE_LIGHT += ALBEDO * LIGHT_COLOR * ATTENUATION * wrap * gain;
}
