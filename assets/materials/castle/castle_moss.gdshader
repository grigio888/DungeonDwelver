shader_type spatial;
render_mode cull_back, depth_draw_opaque, diffuse_burley, specular_schlick_ggx;

#include "res://assets/materials/castle/castle_common.gdshaderinc"

// Dark moss for patch meshes and wall-foot cushions. Opaque and matte: the
// variation is colour only. No alpha, no emission, no rim, no subsurface.
// Patch coverage comes from the mesh, not from this shader.

uniform vec4 moss_color : source_color = vec4(0.13, 0.17, 0.08, 1.0);
uniform vec4 moss_dark_color : source_color = vec4(0.05, 0.07, 0.04, 1.0);
// Patch noise frequency in cycles per metre.
uniform float patch_scale = 1.2;
// Fine speckle frequency multiplier over patch_scale.
uniform float speckle_scale = 9.0;
uniform float tri_sharpness = 4.0;
uniform float roughness_moss : hint_range(0.9, 1.0) = 1.0;

void fragment() {
	vec3 wp = (INV_VIEW_MATRIX * vec4(VERTEX, 1.0)).xyz;
	vec3 wn = normalize((INV_VIEW_MATRIX * vec4(NORMAL, 0.0)).xyz);
	vec3 w = castle_tri_weights(wn, tri_sharpness);

	float patch = dot(vec3(
			castle_fbm(wp.zy * patch_scale),
			castle_fbm(wp.xz * patch_scale),
			castle_fbm(wp.xy * patch_scale)), w);
	float speck = dot(vec3(
			castle_vnoise(wp.zy * patch_scale * speckle_scale),
			castle_vnoise(wp.xz * patch_scale * speckle_scale),
			castle_vnoise(wp.xy * patch_scale * speckle_scale)), w);

	vec3 alb = mix(moss_dark_color.rgb, moss_color.rgb, smoothstep(0.35, 0.7, patch));
	alb *= mix(0.9, 1.1, speck);

	ALBEDO = alb;
	ROUGHNESS = roughness_moss;
	SPECULAR = 0.2;
	NORMAL = normalize(mat3(VIEW_MATRIX) * wn);
}
