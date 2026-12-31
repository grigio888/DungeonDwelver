shader_type spatial;
render_mode cull_back, depth_draw_opaque, diffuse_burley, specular_schlick_ggx;

#include "res://assets/materials/castle/castle_common.gdshaderinc"

// Castle stone, in two modes:
//  - Procedural (mortar_enabled = true, no kit inputs): running-bond or flag
//    joints drawn in the shader, for surfaces with no joint geometry.
//  - Kit (mortar_enabled = false): the piece's own geometry carries the joints.
//    The embedded masonry albedo (UV0) is the base colour, the baked AO (UV2)
//    is per piece, and the worn masks (COLOR_0, linear) add breakup when
//    masks_enabled is true. Pieces without masks skip all mask work.
// Per-piece binding: assets/materials/castle/castle_kit_bind.gd.
// Matte: stone roughness stays >= 0.85 and damp darkens colour only.
// No emission, rim, subsurface scattering, or ambient/GI term.
// Stone relief: grain and pits are a triplanar height field used only as a
// normal perturbation (plus a slight pit darkening). Roughness breaks up with
// the grain value, never with the masks. Relief is world-anchored (no crawl)
// and fades with camera distance and with cycle footprint (no shimmer).
// Per-block tone follows the modelled joints (wall courses, floor flags); it
// is set per piece by block_layout, never a drawn grid.

uniform vec4 albedo_color : source_color = vec4(0.46, 0.45, 0.43, 1.0);
uniform vec4 mortar_color : source_color = vec4(0.22, 0.21, 0.20, 1.0);
// Block size in metres (x = course length, y = course height).
uniform vec2 block_size_m = vec2(0.6, 0.3);
// Mortar joint width in metres (soft edge, not a hard line).
uniform float mortar_width_m = 0.03;
// Row offset as a fraction of block length: 0.5 = running bond, 0.0 = square grid.
uniform float bond_offset : hint_range(0.0, 0.5) = 0.5;
// Per-block tone spread (fraction of albedo).
uniform float block_variation : hint_range(0.0, 0.5) = 0.12;
// Low-frequency colour breakup in metres and its strength (procedural mode).
uniform float macro_scale = 0.4;
uniform float breakup_strength : hint_range(0.0, 1.0) = 0.2;
// Soot and grime darkening in joints and cavities (procedural mode).
uniform float grime_strength : hint_range(0.0, 1.0) = 0.3;
// Matte roughness for stone and mortar; clamped high so nothing reads glossy.
uniform float roughness_stone : hint_range(0.85, 1.0) = 0.92;
uniform float roughness_mortar : hint_range(0.85, 1.0) = 1.0;
uniform float specular_amount : hint_range(0.0, 0.5) = 0.3;
uniform float tri_sharpness = 4.0;
// Off on kit pieces: their joints are geometry, not paint.
uniform bool mortar_enabled = true;

// Kit inputs, bound per piece by castle_kit_bind.gd. White = not bound.
// Embedded masonry albedo, UV0 (world box projection, 2.3 m tile).
uniform sampler2D kit_albedo_tex : source_color, hint_default_white, filter_linear_mipmap_anisotropic, repeat_enable;
// Baked AO of this piece, UV2. Each piece has its own image.
uniform sampler2D ao_tex : hint_default_white, filter_linear_mipmap, repeat_disable;
uniform float ao_light_affect : hint_range(0.0, 1.0) = 0.6;

// Worn masks in COLOR_0 (linear): R = edge wear, G = cavity/grime,
// B = damp/moss (1 at the floor, 0 at 1.6 m). Read only when masks_enabled.
uniform bool masks_enabled = false;
uniform float edge_wear_lighten : hint_range(0.0, 1.0) = 0.3;
uniform float grime_darken : hint_range(0.0, 1.0) = 0.4;
uniform float soot_strength : hint_range(0.0, 1.0) = 0.5;
uniform vec4 soot_color : source_color = vec4(0.06, 0.055, 0.05, 1.0);
uniform float damp_darken : hint_range(0.0, 1.0) = 0.3;
uniform vec4 moss_color : source_color = vec4(0.13, 0.17, 0.08, 1.0);
uniform float moss_strength : hint_range(0.0, 1.0) = 0.7;
// One runtime domain warp, shared by grime, soot and moss breakup.
// breakup_scale in cycles per metre; warp_amount in noise cells.
uniform float breakup_scale = 1.2;
uniform float warp_amount = 0.5;

// Block tone layout, set per piece by castle_kit_bind.gd from the mesh name:
// 0 = none (pillars, ledges, stairs, unknown), 1 = wall courses (cs_wall*:
// 0.52 m courses from floor level, 1.15 m blocks, odd courses offset half a
// block), 2 = floor flags (cs_floor*: 1.15 m grid). Matches build_castle_kit.py.
// 3 = pillar shaft drums (cs_pillar* on castle_wall only): one block per drum,
// joints every 2 courses (1.04 m) from the base. Matches build_stone_pillar.py.
// 4 = corridor end panel (cs_vault_corridor_end): courses as walls, 1.2 m blocks,
// even courses joined at x = 0.5 + 1.2n, odd courses at 1.1 + 1.2n (build_stone_walls.py).
uniform int block_layout : hint_range(0, 4) = 0;
uniform float course_height_m = 0.52;
uniform float block_len_m = 1.15;
uniform float drum_height_m = 1.04;
uniform float end_block_m = 1.2;
uniform float end_phase_m = 0.5;
// Per-block tone spread, +/- this fraction of albedo. Subtle by design.
uniform float block_tone_strength : hint_range(0.0, 0.2) = 0.06;

// Stone grain and pits: triplanar height, used as a normal perturbation.
// grain_scale and pit_scale are cycles per metre; amplitudes are metres of relief.
uniform float grain_scale = 40.0;
uniform float grain_amp_m = 0.0012;
uniform float pit_scale = 16.0;
uniform float pit_amp_m = 0.0015;
// Pit threshold band on the pit noise (lo < hi). Higher lo = fewer pits.
uniform float pit_lo = 0.83;
uniform float pit_hi = 0.86;
// Pits darken albedo a little, as cavities catch less light.
uniform float pit_darken : hint_range(0.0, 0.5) = 0.05;
// Grain roughness breakup, +/- this around the slot roughness (clamped >= 0.85).
uniform float rough_breakup : hint_range(0.0, 0.1) = 0.03;
// Fine detail fades with camera distance (metres) and when one grain cycle
// covers under about half a pixel (aliasing guard).
uniform float detail_fade_start_m = 8.0;
uniform float detail_fade_end_m = 18.0;

// Running-bond or grid pattern on one projection.
// x = mortar mask (0 in the joint, 1 on stone), y = per-block random id.
vec2 castle_bond(vec2 uv, vec2 size, float mortar_m, float offset) {
	float row = floor(uv.y / size.y);
	float shifted = uv.x + mod(row, 2.0) * offset * size.x;
	vec2 cell = vec2(shifted / size.x, uv.y / size.y);
	vec2 id = floor(cell);
	vec2 f = fract(cell);
	vec2 edge_m = min(f, 1.0 - f) * size;
	float edge = min(edge_m.x, edge_m.y);
	return vec2(smoothstep(0.0, mortar_m, edge), castle_hash(id));
}

// Value noise projected on three world planes and blended by the triplanar weights.
float tri_noise(vec3 p, vec3 w) {
	return dot(vec3(castle_vnoise(p.zy), castle_vnoise(p.xz), castle_vnoise(p.xy)), w);
}

// Piece-local position and normal (mesh space, before the instance transform).
// Block tone counts from the piece's own origin, so it lands on the piece's joints
// on any level, and MultiMesh instances need no per-instance data.
varying vec3 block_local;
varying vec3 block_normal;

void vertex() {
	block_local = VERTEX;
	block_normal = NORMAL;
}

void fragment() {
	vec3 wp = (INV_VIEW_MATRIX * vec4(VERTEX, 1.0)).xyz;
	vec3 wn = normalize((INV_VIEW_MATRIX * vec4(NORMAL, 0.0)).xyz);
	vec3 w = castle_tri_weights(wn, tri_sharpness);

	// Fine-detail fade: camera distance, and the footprint of one grain cycle in pixels.
	float dist = length(VERTEX);
	vec3 fw = fwidth(wp) * grain_scale;
	float cyc_px = max(fw.x, max(fw.y, fw.z));
	float detail_fade = (1.0 - smoothstep(detail_fade_start_m, detail_fade_end_m, dist))
			* (1.0 - smoothstep(0.2, 0.45, cyc_px));

	// Grain and pit height over the three planes, one analytic-gradient sample per plane.
	vec3 gq = wp * grain_scale;
	vec3 gx = castle_vnoise_d(gq.zy);
	vec3 gy = castle_vnoise_d(gq.xz);
	vec3 gz = castle_vnoise_d(gq.xy);
	vec3 pq = wp * pit_scale;
	vec3 qx = castle_vnoise_d(pq.zy);
	vec3 qy = castle_vnoise_d(pq.xz);
	vec3 qz = castle_vnoise_d(pq.xy);
	vec2 sx = castle_smooth_d(qx.x, pit_lo, pit_hi);
	vec2 sy = castle_smooth_d(qy.x, pit_lo, pit_hi);
	vec2 sz = castle_smooth_d(qz.x, pit_lo, pit_hi);

	float grain_v = dot(vec3(gx.x, gy.x, gz.x), w);
	float pit_v = dot(vec3(sx.x, sy.x, sz.x), w);

	// World gradient (metres per metre) of grain_amp * grain - pit_amp * pit.
	// Plane (zy): d/dy = .z, d/dz = .y. Plane (xz): d/dx = .y, d/dz = .z. Plane (xy): d/dx = .y, d/dy = .z.
	vec3 grad_grain = w.x * vec3(0.0, gx.z, gx.y)
			+ w.y * vec3(gy.y, 0.0, gy.z)
			+ w.z * vec3(gz.y, gz.z, 0.0);
	vec3 grad_pit = w.x * sx.y * vec3(0.0, qx.z, qx.y)
			+ w.y * sy.y * vec3(qy.y, 0.0, qy.z)
			+ w.z * sz.y * vec3(qz.y, qz.z, 0.0);
	vec3 grad = grain_amp_m * grain_scale * grad_grain - pit_amp_m * pit_scale * grad_pit;

	// Surface-gradient bump: tilt the normal against the tangent part of the gradient.
	vec3 grad_t = grad - dot(grad, wn) * wn;
	vec3 wn_bump = normalize(wn - detail_fade * grad_t);

	// Per-block id from the modelled joints. block_on keeps tone off the wrong faces.
	// Joints are counted in piece-local space (origin = the piece's own origin).
	vec3 lp = block_local;
	vec3 ln = normalize(block_normal);
	float block_r = 0.5;
	float block_on = 0.0;
	if (block_layout == 1) {
		float along_t = clamp(abs(ln.z) / max(abs(ln.x) + abs(ln.z), 0.0001), 0.0, 1.0);
		float along = mix(lp.z, lp.x, along_t);
		float course = floor(lp.y / course_height_m);
		float shift = mod(course, 2.0) * 0.5 * block_len_m;
		float bid = floor((along + shift) / block_len_m);
		block_r = castle_hash(vec2(bid, course) + vec2(0.37, 0.11));
		block_on = 1.0 - abs(ln.y);
	} else if (block_layout == 2) {
		vec2 fid = floor(lp.xz / block_len_m);
		block_r = castle_hash(fid + vec2(0.37, 0.11));
		block_on = abs(ln.y);
	} else if (block_layout == 3) {
		// One drum per block: the drum index is the height band. Sides only (no bed faces).
		float drum = floor(lp.y / drum_height_m);
		block_r = castle_hash(vec2(drum, 0.5) + vec2(0.37, 0.11));
		block_on = 1.0 - abs(ln.y);
	} else if (block_layout == 4) {
		float along_t = clamp(abs(ln.z) / max(abs(ln.x) + abs(ln.z), 0.0001), 0.0, 1.0);
		float along = mix(lp.z, lp.x, along_t);
		float course = floor(lp.y / course_height_m);
		float shift = end_phase_m + mod(course, 2.0) * 0.5 * end_block_m;
		float bid = floor((along - shift) / end_block_m);
		block_r = castle_hash(vec2(bid, course) + vec2(0.37, 0.11));
		block_on = 1.0 - abs(ln.y);
	}

	// Base colour: tint times the kit albedo (white when unbound).
	vec3 base = albedo_color.rgb * texture(kit_albedo_tex, UV).rgb;
	vec3 alb = base;
	float mortar = 1.0;

	if (mortar_enabled) {
		vec2 bx = castle_bond(wp.zy, block_size_m, mortar_width_m, bond_offset);
		vec2 by = castle_bond(wp.xz, block_size_m, mortar_width_m, bond_offset);
		vec2 bz = castle_bond(wp.xy, block_size_m, mortar_width_m, bond_offset);
		mortar = dot(vec3(bx.x, by.x, bz.x), w);
		float block_id = dot(vec3(bx.y, by.y, bz.y), w);
		float macro = dot(vec3(
				castle_fbm(wp.zy * macro_scale),
				castle_fbm(wp.xz * macro_scale),
				castle_fbm(wp.xy * macro_scale)), w);

		vec3 stone = base * (1.0 + (block_id - 0.5) * 2.0 * block_variation);
		stone *= mix(1.0 - breakup_strength, 1.0 + 0.5 * breakup_strength, macro);
		vec3 joint = mortar_color.rgb * mix(0.9, 1.1, macro);
		alb = mix(joint, stone, mortar);

		// Grime collects in joints and in low-macro cavities.
		float grime = grime_strength * clamp(0.6 * (1.0 - mortar) + 0.4 * smoothstep(0.45, 0.85, macro), 0.0, 1.0);
		alb *= mix(1.0, 0.6, grime);
	} else {
		// Kit: per-block tone on the modelled blocks only.
		alb *= 1.0 + (block_r - 0.5) * 2.0 * block_tone_strength * block_on;
	}

	// Pits are cavities: a little darker, fading with the detail.
	alb *= 1.0 - pit_darken * pit_v * detail_fade;

	if (masks_enabled) {
		float edge = COLOR.r;
		float cavity = COLOR.g;
		float damp = COLOR.b;

		// The one domain warp: two noise values offset the sample point.
		vec3 bp = wp * breakup_scale;
		float ox = tri_noise(bp + vec3(1.7, 9.2, 4.1), w);
		float oy = tri_noise(bp + vec3(8.3, 2.8, 6.6), w);
		vec3 warped = bp + vec3(ox - 0.5, oy - 0.5, 0.0) * warp_amount;
		float breakup = tri_noise(warped, w);

		// Edge wear: arrises where stone is worn back read lighter.
		alb = mix(alb, alb * 1.3 + vec3(0.02), edge * edge_wear_lighten);

		// Cavity grime, patchy.
		float grime_m = cavity * grime_darken * smoothstep(0.3, 0.7, breakup);
		alb *= mix(1.0, 0.55, grime_m);

		// Soot: deepest in cavities, inverse breakup so it does not repeat the grime.
		float soot = cavity * cavity * smoothstep(0.45, 0.8, 1.0 - breakup) * soot_strength;
		alb = mix(alb, soot_color.rgb, soot);

		// Damp: colour only, darker at the floor. Roughness is not touched by masks.
		alb *= 1.0 - damp_darken * damp;

		// Moss: the floor band in breakup patches.
		float moss = damp * smoothstep(0.45, 0.7, breakup) * moss_strength;
		alb = mix(alb, moss_color.rgb * mix(0.8, 1.2, breakup), moss);
	}

	ALBEDO = alb;
	// Roughness: stone or mortar slot value, plus grain breakup (never masks). Clamped matte.
	float rough = mix(roughness_stone, roughness_mortar, 1.0 - mortar);
	rough += (grain_v - 0.5) * 2.0 * rough_breakup * detail_fade;
	ROUGHNESS = clamp(rough, 0.85, 1.0);
	SPECULAR = specular_amount;
	// Baked AO from this piece's own image. Procedural joint AO is kept when
	// mortar is on. Ambient is off in the castle, so AO_LIGHT_AFFECT carries it.
	float ao_val = texture(ao_tex, UV2).r;
	if (mortar_enabled) {
		ao_val *= mix(0.55, 1.0, mortar);
	}
	AO = ao_val;
	AO_LIGHT_AFFECT = ao_light_affect;
	NORMAL = normalize(mat3(VIEW_MATRIX) * wn_bump);
}
