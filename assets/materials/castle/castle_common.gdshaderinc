// Shared helpers for the gothic castle materials. Seedless and deterministic:
// the same world point always gives the same value. Kept separate from the
// cave include so cave edits cannot change castle surfaces.

float castle_hash(vec2 p) {
	vec3 p3 = fract(vec3(p.xyx) * 0.1031);
	p3 += dot(p3, p3.yzx + 33.33);
	return fract((p3.x + p3.y) * p3.z);
}

// Value noise in [0, 1] with a smoothstep fade.
float castle_vnoise(vec2 p) {
	vec2 i = floor(p);
	vec2 f = fract(p);
	f = f * f * (3.0 - 2.0 * f);
	float a = castle_hash(i);
	float b = castle_hash(i + vec2(1.0, 0.0));
	float c = castle_hash(i + vec2(0.0, 1.0));
	float d = castle_hash(i + vec2(1.0, 1.0));
	return mix(mix(a, b, f.x), mix(c, d, f.x), f.y);
}

// Two octaves of value noise: macro breakup of a surface.
float castle_fbm(vec2 p) {
	return 0.65 * castle_vnoise(p) + 0.35 * castle_vnoise(p * 2.07 + vec2(17.3, 5.1));
}

// Value noise with its analytic gradient, one sample. x = value in [0, 1],
// yz = d(value)/dp in cell units. Same value as castle_vnoise.
vec3 castle_vnoise_d(vec2 p) {
	vec2 i = floor(p);
	vec2 f = fract(p);
	vec2 u = f * f * (3.0 - 2.0 * f);
	vec2 du = 6.0 * f * (1.0 - f);
	float a = castle_hash(i);
	float b = castle_hash(i + vec2(1.0, 0.0));
	float c = castle_hash(i + vec2(0.0, 1.0));
	float d = castle_hash(i + vec2(1.0, 1.0));
	float k1 = b - a;
	float k2 = c - a;
	float k4 = a - b - c + d;
	float v = a + k1 * u.x + k2 * u.y + k4 * u.x * u.y;
	vec2 g = du * vec2(k1 + k4 * u.y, k2 + k4 * u.x);
	return vec3(v, g);
}

// Smoothstep with its slope: x = smoothstep(lo, hi, v), y = d(x)/dv. lo < hi required.
vec2 castle_smooth_d(float v, float lo, float hi) {
	float t = clamp((v - lo) / (hi - lo), 0.0, 1.0);
	return vec2(t * t * (3.0 - 2.0 * t), 6.0 * t * (1.0 - t) / (hi - lo));
}

// Triplanar weights from a world normal, sharpened so projections switch cleanly.
vec3 castle_tri_weights(vec3 n, float sharpness) {
	vec3 w = pow(abs(n), vec3(sharpness));
	return w / (w.x + w.y + w.z);
}
