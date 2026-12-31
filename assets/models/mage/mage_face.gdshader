shader_type spatial;
render_mode blend_mix, depth_draw_never, cull_back, diffuse_burley, specular_schlick_ggx;

// The mage's sprite face, the same recipe as in art-source/mage/mage.blend.
// UV: first picture of each sheet (4 across, 2 down; eyebrows 4 across).
// UV2: where the pupil goes; 10 marks the eyebrows, 20 the mouth.
// The animations change eyes, brows and mouth; look moves the pupils (-1 to 1).

uniform sampler2D eyes_sheet : source_color, filter_linear_mipmap_anisotropic, repeat_disable;
uniform sampler2D eyes_mask : filter_linear_mipmap_anisotropic, repeat_disable; // R: inside the eye, G: shade under the lid
uniform sampler2D iris : source_color, filter_linear_mipmap_anisotropic, repeat_disable;
uniform sampler2D brows_sheet : source_color, filter_linear_mipmap_anisotropic, repeat_disable;
uniform sampler2D mouth_sheet : source_color, filter_linear_mipmap_anisotropic, repeat_disable;

instance uniform float eyes = 0.0;
instance uniform float brows = 0.0;
instance uniform float mouth = 0.0;
instance uniform vec2 look = vec2(0.0);

vec2 cell(vec2 uv, float number) {
	float n = floor(number + 0.5);
	return uv + vec2(mod(n, 4.0) * 0.25, floor(n / 4.0) * 0.5);
}

void fragment() {
	vec2 dx = dFdx(UV);
	vec2 dy = dFdy(UV);
	if (UV2.x > 15.0) {
		vec4 c = textureGrad(mouth_sheet, cell(UV, mouth), dx, dy);
		ALBEDO = c.rgb;
		ALPHA = c.a;
	} else if (UV2.x > 5.0) {
		vec4 c = textureGrad(brows_sheet, cell(UV, brows), dx, dy);
		ALBEDO = c.rgb;
		ALPHA = c.a;
	} else {
		vec2 uv = cell(UV, eyes);
		vec4 line = textureGrad(eyes_sheet, uv, dx, dy);
		vec2 mask = textureGrad(eyes_mask, uv, dx, dy).rg;
		vec2 at = UV2 + vec2(-0.15, 0.1) * look;
		vec4 pupil = texture(iris, at);
		pupil.a *= step(0.0, at.x) * step(at.x, 1.0) * step(0.0, at.y) * step(at.y, 1.0);
		vec3 white = mix(vec3(0.956, 0.9301, 0.9131), vec3(0.4851, 0.402, 0.4564), mask.g * 0.62);
		vec3 ball = mix(white, mix(pupil.rgb, vec3(0.013, 0.0048, 0.0037), mask.g * 0.45), pupil.a);
		float a = (1.0 - line.a) * mask.r + line.a;
		ALBEDO = mix(ball, line.rgb, line.a / max(a, 0.001));
		ALPHA = a;
	}
	ROUGHNESS = 0.62;
}
