// CTR Renaissance - rebuilt world of a track (assets_hd/cenarios/lvlNN/mundo.bin).
//
// Sculpted meshes made offline by tools/cenario/mundo_*.py over the very same layout. Visual only.
// Light: one sun with a shadow map of the whole (static) world rendered once at load, plus indirect
// light baked per vertex (Blender Cycles). Own sky, sea and foliage.
//
// mundo.bin (little endian): "RWD1", u32 meshCount, float luz[32], then per mesh:
//   u32 kind, u32 vc, u32 ic, float bmin[3], float bmax[3], vertices (36 bytes), u32 indices
//   vertex: f32 pos[3], int_2_10_10_10 normal, f32 uv[2], u8 colour[4], u8 gi[4], u8 mat[4]
//   kind 0 surface: mat = layer A, layer B, blend, mode (0 triplanar, 1 mesh uv, 2 track tile A by mesh uv, 3 turbo pad,
//                   4 triplanar drivable ground: uv = signed distance to the route, distance along it)
//   kind 1 foliage: mat = atlas layer, -, translucency, sway      (cut-out, two-sided)
//   kind 2 sea: uv = depth of the bottom, distance to the shore    kind 3 waterfall: uv = across, along
//   luz: 0 sun dir, 3 sun colour, 6 fog colour, 9 fog density, 10 shallow water, 13 deep water, 16 exposure

#define REN_WORLD_MAX_MESH 1024
#define REN_WORLD_MAT_SIZE 1024
#define REN_WORLD_SHADOW   8192
#ifndef GL_INT_2_10_10_10_REV
#define GL_INT_2_10_10_10_REV 0x8D9F
#endif

struct RenWorldVertex
{
	float pos[3];
	u32 nrm;
	float uv[2];
	u8 col[4];
	u8 gi[4];
	u8 mat[4];
};

struct RenWorldMesh
{
	GLuint vao, vbo, ibo;
	int kind, count;
	float mn[3], mx[3];
};

global_variable struct
{
	int state; // 0 none, 1 ready
	int count;
	struct RenWorldMesh mesh[REN_WORLD_MAX_MESH];
	float luz[32];
	GLuint matTex[2]; // arrays: colour+height, normal xy + rough + ao
	GLuint leafTex;
	GLuint skyTex;
	GLuint shadowTex, shadowFbo;
	GLuint emptyVao;
	float sunMat[16];
	int shadowReady;
	int triangles;
	size_t bytes;
} s_world;

global_variable GLuint s_worldProg, s_worldSkyProg, s_worldShadowProg;

global_variable const char s_worldVs[] =
    "#version 330 core\n"
    "layout(location=0) in vec3 aPos; layout(location=1) in vec4 aNrm; layout(location=2) in vec2 aUv;\n"
    "layout(location=3) in vec4 aCol; layout(location=4) in vec4 aGi; layout(location=5) in uvec4 aMat;\n"
    "uniform mat3 uView; uniform vec3 uCamPos; uniform mat4 uProj; uniform mat4 uSunMat; uniform float uTime; uniform int uKind;\n"
    "out vec3 vPos; out vec3 vN; out vec2 vUv; out vec4 vCol; out vec4 vGi; out vec4 vSun; flat out ivec4 vMat; out float vMix;\n"
    "void main(){\n"
    "  vec3 p = aPos;\n"
    "  if (uKind == 1) {\n"
    "    float s = float(aMat.w) / 255.0; float gust = 0.6 + 0.4 * sin(uTime * 0.7 + p.x * 0.0011 + p.z * 0.0016);\n"
    "    float ph = p.x * 0.013 + p.z * 0.017;\n"
    "    p += s * gust * vec3(9.0 * sin(uTime * 1.9 + ph) + 3.0 * sin(uTime * 4.3 + ph * 2.7), 3.0 * sin(uTime * 2.3 + ph * 1.7), 7.0 * cos(uTime * 1.6 + ph * 1.3));\n"
    "  }\n"
    "  vPos = p; vN = aNrm.xyz; vUv = aUv; vCol = aCol; vGi = aGi; vMat = ivec4(aMat); vMix = float(aMat.z) / 255.0;\n"
    "  vSun = uSunMat * vec4(p + normalize(aNrm.xyz + vec3(0.0, 1e-4, 0.0)) * 5.0, 1.0);\n"
    "  vec4 c = uProj * vec4(uView * (p - uCamPos), 1.0);\n"
    // a hair behind, so the game's own ground marks (shadows, skids) stay on top
    "  if (uKind == 0) c.z += min(48.0 / max(c.w, 1.0), c.w * 0.05);\n"
    "  gl_Position = c;\n"
    "}\n";

global_variable const char s_worldFs[] =
    "#version 330 core\n"
    "in vec3 vPos; in vec3 vN; in vec2 vUv; in vec4 vCol; in vec4 vGi; in vec4 vSun; flat in ivec4 vMat; in float vMix;\n"
    "uniform sampler2DArray uBase, uNr, uLeaf, uTile, uTileN; uniform sampler2D uSky; uniform sampler2DShadow uShadow;\n"
    "uniform vec3 uCamPos; uniform float uTime; uniform int uKind; uniform float uLuz[32]; uniform float uScale[16];\n"
    "out vec4 oColor;\n"
    "const float PI = 3.14159265; const vec3 LW = vec3(0.2126, 0.7152, 0.0722);\n"
    "vec3 L3(int i){ return vec3(uLuz[i], uLuz[i + 1], uLuz[i + 2]); }\n"
    "vec3 sky(vec3 d, float lod){ float e = asin(clamp(d.y, 0.0, 1.0)) / (0.5 * PI); vec3 c = textureLod(uSky, vec2(atan(d.x, d.z) / (2.0 * PI) + 0.5, 1.0 - sqrt(e)), lod).rgb; return c * c * 1.6; }\n"
    "float sunVis(float nl){\n"
    "  vec3 s = vSun.xyz * 0.5 + 0.5; if (any(lessThan(s, vec3(0.0))) || any(greaterThan(s, vec3(1.0)))) return 1.0;\n"
    "  float px = 1.0 / 8192.0; s.z -= 0.00012 + 0.0004 * (1.0 - nl); float a = fract(sin(dot(gl_FragCoord.xy, vec2(12.9898, 78.233))) * 43758.5) * 6.283, r = 0.0;\n"
    "  mat2 m = mat2(cos(a), sin(a), -sin(a), cos(a));\n"
    "  const vec2 o[8] = vec2[8](vec2(0.0, 0.3), vec2(0.9, 0.2), vec2(-0.7, 0.8), vec2(-1.3, -0.4), vec2(0.4, -1.1), vec2(1.6, -0.8), vec2(0.7, 1.7), vec2(-1.0, -1.7));\n"
    "  for (int i = 0; i < 8; i++) r += texture(uShadow, vec3(s.xy + m * o[i] * px * 1.7, s.z));\n"
    "  return r / 8.0;\n"
    "}\n"
    "void tap(vec2 uv, vec2 dx, vec2 dy, int l, out vec4 b, out vec4 n){ b = textureGrad(uBase, vec3(uv, float(l)), dx, dy); n = textureGrad(uNr, vec3(uv, float(l)), dx, dy); }\n"
    // triplanar sample: colour+height, world normal, rough, ao
    "void tri(int l, vec3 gn, vec3 dpx, vec3 dpy, out vec4 b, out vec3 n, out vec2 ra){\n"
    "  vec3 w = pow(abs(gn), vec3(5.0)); w /= w.x + w.y + w.z; float k = uScale[l]; vec3 q = vPos * k, dx = dpx * k, dy = dpy * k;\n"
    "  b = vec4(0.0); n = vec3(0.0); ra = vec2(0.0); vec4 tb, tn; vec2 t;\n"
    "  if (w.x > 0.03) { tap(vec2(q.z, -q.y), vec2(dx.z, -dx.y), vec2(dy.z, -dy.y), l, tb, tn); t = tn.xy * 2.0 - 1.0; b += tb * w.x; n += vec3(gn.x, gn.y - t.y, gn.z + t.x) * w.x; ra += tn.zw * w.x; }\n"
    "  if (w.y > 0.03) { tap(q.xz, dx.xz, dy.xz, l, tb, tn); t = tn.xy * 2.0 - 1.0; b += tb * w.y; n += vec3(gn.x + t.x, gn.y, gn.z + t.y) * w.y; ra += tn.zw * w.y; }\n"
    "  if (w.z > 0.03) { tap(vec2(q.x, -q.y), vec2(dx.x, -dx.y), vec2(dy.x, -dy.y), l, tb, tn); t = tn.xy * 2.0 - 1.0; b += tb * w.z; n += vec3(gn.x + t.x, gn.y - t.y, gn.z) * w.z; ra += tn.zw * w.z; }\n"
    "  float s = 1.0 / max(w.x * step(0.03, w.x) + w.y * step(0.03, w.y) + w.z * step(0.03, w.z), 0.1); b *= s; ra *= s; n = normalize(n);\n"
    "}\n"
    "vec3 bump(vec3 gn, vec2 t, vec3 dpx, vec3 dpy, vec2 dux, vec2 duy){\n"
    "  float det = dux.x * duy.y - dux.y * duy.x; if (abs(det) < 1e-14) return gn;\n"
    "  vec3 a = (dpx * duy.y - dpy * dux.y) / det, b = (dpy * dux.x - dpx * duy.x) / det;\n"
    "  a = normalize(a - gn * dot(gn, a)); b = normalize(b - gn * dot(gn, b)); return normalize(gn + a * t.x + b * t.y);\n"
    "}\n"
    "vec3 finish(vec3 c, vec3 v){\n"
    "  float d = length(uCamPos - vPos); float f = 1.0 - exp(-pow(d * uLuz[9], 1.35)); vec3 sd = normalize(L3(0));\n"
    "  vec3 fog = sky(normalize(vec3(-v.x, max(-v.y, 0.02), -v.z)), 4.0) * 0.92; c = mix(c, fog, clamp(f, 0.0, 0.92)); c *= uLuz[16];\n"
    "  c = mix(vec3(dot(c, LW)), c, 1.10); c = max(c, 0.0); c = c * (1.0 + c * 0.16) / (1.0 + c * 0.42);\n" // soft shoulder
    "  return pow(clamp(c, 0.0, 1.0), vec3(1.0 / 2.2));\n"
    "}\n"
    "vec3 lit(vec3 alb, vec3 n, vec3 gn, vec3 v, float rough, float ao, float vis, float spec){\n"
    "  vec3 l = L3(0); float nl = max(dot(n, l), 0.0) * smoothstep(-0.05, 0.12, dot(gn, l)); vec3 gi = vGi.rgb * vGi.rgb * 2.0 * uLuz[20];\n"
    "  gi *= mix(0.72, 1.28, clamp(dot(n, vec3(0.0, 1.0, 0.0)) - dot(gn, vec3(0.0, 1.0, 0.0)) + 0.5, 0.0, 1.0));\n"
    "  vec3 c = alb * (L3(3) * nl * vis + gi * ao);\n"
    "  vec3 h = normalize(v + l); float a = max(rough * rough, 0.02), nh = max(dot(n, h), 0.0), nv = max(dot(n, v), 1e-3), d = nh * nh * (a * a - 1.0) + 1.0;\n"
    "  float k = a * 0.5 + 1e-4, g = 0.25 / ((nv * (1.0 - k) + k) * (nl * (1.0 - k) + k)); float fr = 0.04 + 0.96 * pow(1.0 - max(dot(v, h), 0.0), 5.0);\n"
    "  c += L3(3) * vis * nl * spec * fr * g * min(a * a / (PI * d * d + 1e-6), 40.0);\n"
    "  float fe = 0.04 + (max(1.0 - rough, 0.04) - 0.04) * pow(1.0 - nv, 5.0); c += sky(reflect(-v, n), 2.0 + rough * 6.0) * fe * ao * dot(gi, LW) * 1.2 * spec * (1.0 - rough * 0.7);\n"
    "  return c;\n"
    "}\n"
    "void main(){\n"
    "  vec3 v = normalize(uCamPos - vPos), gn = normalize(vN); vec3 dpx = dFdx(vPos), dpy = dFdy(vPos); vec2 dux = dFdx(vUv), duy = dFdy(vUv);\n"
    "  vec3 tint = vCol.rgb * vCol.rgb * 4.0;\n" // 0.5 = neutral
    "  float dist = length(uCamPos - vPos);\n"
    "  if (uKind == 0) {\n"
    "    vec4 b; vec3 n; vec2 ra; vec3 alb;\n"
    "    if (!gl_FrontFacing) gn = -gn;\n"
    "    if (vMat.w == 2) {\n"
    "      b = textureGrad(uTile, vec3(vUv, float(vMat.x)), dux, duy); if (b.a < 0.5) discard; vec4 tn = textureGrad(uTileN, vec3(vUv, float(vMat.x)), dux, duy);\n"
    "      n = bump(gn, (tn.xy * 2.0 - 1.0) * 1.1, dpx, dpy, dux, duy); ra = vec2(tn.b, 1.0); alb = b.rgb;\n"
    "      if (vMat.y < 16) { vec2 du = vUv * vMix * 8.0; vec4 db, dn; tap(du, dux * vMix * 8.0, duy * vMix * 8.0, vMat.y, db, dn); vec3 mean = textureLod(uBase, vec3(0.5, 0.5, float(vMat.y)), 10.0).rgb;\n"
    "        alb *= clamp(dot(db.rgb, LW) / max(dot(mean, LW), 0.02), 0.5, 1.6); n = bump(n, (dn.xy * 2.0 - 1.0) * 0.8, dpx, dpy, dux, duy); }\n"
    "    } else if (vMat.w == 3) {\n" // turbo pad: arrows of light running along a dark plate
    "      vec2 q = vUv; float w = abs(q.x - 0.5) * 2.0; float ph = q.y * 5.0 - w * 0.9 - uTime * 1.6; float s = fract(ph), aa = fwidth(ph) + 0.02;\n"
    "      float ch = smoothstep(0.0, aa, s) * (1.0 - smoothstep(0.46, 0.46 + aa, s)); float rim = smoothstep(0.90, 0.92, w) + smoothstep(0.965, 0.970, abs(q.y - 0.5) * 2.0); rim = clamp(rim, 0.0, 1.0); ch *= 1.0 - rim;\n"
    "      b = vec4(mix(vec3(0.030, 0.045, 0.035), vec3(0.16, 0.17, 0.16), rim), 1.0); n = normalize(gn + vec3(0.0, 0.0, 0.25) * (smoothstep(0.0, aa * 2.0, s) - smoothstep(0.46, 0.46 + aa * 2.0, s) - ch)); ra = vec2(0.35, 1.0); alb = b.rgb;\n"
    "      vec3 pc = lit(alb, n, gn, v, 0.35, vGi.a, sunVis(max(dot(gn, L3(0)), 0.0)), 1.0) + vec3(0.05, 1.35, 0.16) * ch * (0.55 + 0.9 * s) + vec3(0.02, 0.35, 0.05) * exp(-abs(w - 0.91) * 26.0);\n"
    "      oColor = vec4(finish(pc, v), 1.0); return;\n"
    "    } else if (vMat.w == 1) {\n"
    "      vec4 tn; tap(vUv, dux, duy, vMat.x, b, tn); n = bump(gn, tn.xy * 2.0 - 1.0, dpx, dpy, dux, duy); ra = tn.zw; alb = b.rgb;\n"
    "    } else {\n"
    "      vec4 b2; vec3 n2; vec2 r2; float m = vMix;\n"
    "      if (m < 0.98) tri(vMat.x, gn, dpx, dpy, b, n, ra);\n"
    "      if (m > 0.02) { tri(vMat.y, gn, dpx, dpy, b2, n2, r2); if (m >= 0.98) { b = b2; n = n2; ra = r2; } else { float t = smoothstep(-0.12, 0.12, (m - 0.5) * 1.6 + (b2.a - b.a) * 0.55); b = mix(b, b2, t); n = normalize(mix(n, n2, t)); ra = mix(ra, r2, t); } }\n"
    // the same surface seen large: breaks the repetition
    "      int la = m > 0.5 ? vMat.y : vMat.x; vec3 q = vPos * uScale[la] * 0.137; vec3 mac = abs(gn.y) > 0.6 ? texture(uBase, vec3(q.xz, float(la))).rgb : texture(uBase, vec3(abs(gn.x) > abs(gn.z) ? q.zy : q.xy, float(la))).rgb;\n"
    "      vec3 mean = textureLod(uBase, vec3(0.5, 0.5, float(la)), 10.0).rgb; alb = b.rgb * mix(vec3(1.0), clamp(mac / max(mean, vec3(0.02)), 0.6, 1.5), 0.55);\n"
    "    }\n"
    "    if (vMat.w == 4) {\n" // packed bed and wheel tracks along the route
    "      float lat = vUv.x, al = vUv.y, st = max(length(dux), length(duy)) / max(max(length(dpx), length(dpy)), 1e-4); float okr = 1.0 - smoothstep(1.6, 3.0, st);\n"
    "      float sand = 1.0 - smoothstep(0.35, 0.65, vMat.y == 1 ? vMix : 0.0); okr *= mix(0.30, 1.0, sand);\n"
    "      float nz1 = texture(uBase, vec3(vPos.xz / 2900.0, 2.0)).a, nz2 = texture(uBase, vec3(vPos.zx / 1100.0, 3.0)).a;\n"
    "      float bed = exp(-pow(abs(lat + 70.0 * sin(al * 0.0011)) / 230.0, 2.4)) * okr * smoothstep(0.15, 0.75, nz1 + 0.25);\n"
    "      float lane = 0.0, tread = 0.0, slope = 0.0, px = max(fwidth(lat), 0.01), pa = fwidth(al);\n"
    "      for (int i = 0; i < 4; i++) {\n"
    "        float fi = float(i); float c = (fi - 1.5) * 92.0 + 58.0 * sin(al * (0.00093 + fi * 0.00021) + fi * 2.1) + 16.0 * sin(al * 0.0041 + fi * 4.0);\n"
    "        float on = smoothstep(0.35, 0.70, 0.5 + 0.5 * sin(al * (0.00061 + fi * 0.00017) + fi * 1.7) + (nz2 - 0.5) * 0.7);\n"
    "        float e = abs(abs(lat - c) - 36.0), b1 = (1.0 - smoothstep(9.0 - px, 13.0 + px, e)) * on;\n"
    "        if (b1 > lane) { lane = b1; tread = abs(fract((al + e * 0.9) / 13.0) - 0.5) * 2.0; slope = sign(abs(lat - c) - 36.0) * sign(lat - c) * smoothstep(5.0, 12.0, e); }\n"
    "      }\n"
    "      lane *= okr * (1.0 - smoothstep(10.0, 30.0, px)); float tr = (1.0 - smoothstep(2.0, 6.0, pa)) * lane;\n"
    "      alb *= 1.0 - bed * vec3(0.09, 0.10, 0.08); n = normalize(mix(n, gn, clamp(bed * 0.45 + lane * 0.55, 0.0, 0.85)));\n"
    "      alb *= 1.0 - lane * vec3(0.20, 0.22, 0.20); alb *= 1.0 - tr * 0.20 * smoothstep(0.35, 0.65, tread);\n"
    "      n = bump(n, vec2(slope * lane * 0.42, (tread - 0.5) * tr * 0.35), dpx, dpy, dux, duy);\n"
    "    }\n"
    "    alb *= tint; float wet = vCol.a; ra.x = mix(ra.x, 0.16, wet * 0.85); alb *= mix(1.0, 0.55, wet); n = normalize(mix(n, gn, wet * 0.5));\n"
    "    float nl0 = max(dot(gn, L3(0)), 0.0); float vis = sunVis(nl0);\n"
    "    oColor = vec4(finish(lit(alb, n, gn, v, clamp(ra.x, 0.12, 1.0), ra.y * vGi.a, vis, 1.0), v), 1.0); return;\n"
    "  }\n"
    "  if (uKind == 1) {\n"
    "    vec4 b = textureGrad(uLeaf, vec3(vUv, float(vMat.x)), dux, duy); float lod = max(0.0, log2(max(length(dux), length(duy)) * 512.0)); b.a *= 1.0 + lod * 0.28;\n"
    "    if (b.a < 0.5) discard; vec3 n = gn; if (dot(n, v) < 0.0) n = mix(-n, n, 0.35); n = normalize(n);\n"
    "    vec3 l = L3(0); float nl = dot(gn, l); float vis = sunVis(max(nl, 0.0)); vec3 alb = b.rgb * tint; vec3 gi = vGi.rgb * vGi.rgb * 2.0 * uLuz[20];\n"
    "    float wrap = clamp(dot(n, l) * 0.7 + 0.3, 0.0, 1.0); float back = pow(max(dot(-v, l), 0.0), 3.0) * 0.9 + 0.22; float tr = float(vMat.z) / 255.0;\n"
    "    vec3 c = alb * (L3(3) * vis * (wrap * 0.85 + tr * back * vec3(0.95, 1.05, 0.45)) + gi * vGi.a);\n"
    "    vec3 h = normalize(v + l); c += L3(3) * vis * 0.05 * pow(max(dot(n, h), 0.0), 24.0) * tr;\n"
    "    oColor = vec4(finish(c, v), 1.0); return;\n"
    "  }\n"
    "  if (uKind == 2) {\n"
    "    float dep = max(vUv.x, 0.0), sh = vUv.y; vec2 p = vPos.xz; float near = exp(-dist / 9000.0);\n"
    "    vec2 w1 = textureGrad(uNr, vec3(p / 900.0 + uTime * vec2(0.016, 0.011), 12.0), dpx.xz / 900.0, dpy.xz / 900.0).xy * 2.0 - 1.0;\n"
    "    vec2 w2 = textureGrad(uNr, vec3(p.yx / 2300.0 - uTime * vec2(0.007, -0.010), 12.0), dpx.zx / 2300.0, dpy.zx / 2300.0).xy * 2.0 - 1.0;\n"
    "    vec2 w3 = textureGrad(uNr, vec3(p / 7000.0 + uTime * vec2(-0.003, 0.004), 12.0), dpx.xz / 7000.0, dpy.xz / 7000.0).xy * 2.0 - 1.0;\n"
    "    float mid = exp(-dist / 26000.0); vec2 w = w1 * 0.24 * near + w2 * 0.26 * mid + w3 * 0.16 * (0.35 + 0.65 * mid); w *= mix(0.30, 1.0, clamp(v.y * 3.2, 0.0, 1.0)); vec3 n = normalize(vec3(w.x, 1.9, w.y)); float nv = max(dot(n, v), 0.02);\n"
    "    vec3 r = reflect(-v, n); r.y = abs(r.y); float fr = 0.02 + 0.98 * pow(1.0 - nv, 5.0); fr *= 0.86; float vis = sunVis(1.0);\n"
    "    float path = dep / max(v.y, 0.25); float t = 1.0 - exp(-path / 420.0); vec3 body = mix(L3(10), L3(13), t) * (0.45 + 0.55 * vis);\n"
    "    float cau = pow(clamp(1.0 - abs(w1.x + w2.y) * 1.7, 0.0, 1.0), 6.0) * exp(-dep / 160.0) * near; body += L3(10) * cau * 0.35 * vis;\n"
    "    vec3 c = mix(body, sky(r, 1.5), fr); vec3 l = L3(0), h = normalize(v + l); c += L3(3) * vis * pow(max(dot(n, h), 0.0), 420.0) * 3.0 * fr / 0.1 * 0.25;\n"
    "    float fn = textureGrad(uBase, vec3(p / 620.0 + w2 * 0.05 + uTime * 0.01, 12.0), dpx.xz / 620.0, dpy.xz / 620.0).a;\n"
    "    float wave = fract(sh / 260.0 + uTime * 0.11 + fn * 0.35); float crest = smoothstep(0.72, 0.97, wave) * (1.0 - smoothstep(0.97, 1.0, wave)) * exp(-sh / 330.0);\n"
    "    float reach = 34.0 + 20.0 * sin(uTime * 0.69 + p.x * 0.0021 + p.y * 0.0017) + 26.0 * (fn - 0.5); float edge = (1.0 - smoothstep(0.35, 1.0, sh / max(reach, 8.0)));\n"
    "    float lace = smoothstep(0.40, 0.66, fn + edge * 0.16); float foam = clamp((crest * 0.95 + edge * 0.95) * lace, 0.0, 1.0) * smoothstep(0.3, 2.2, vUv.x) * vCol.a;\n"
    "    c = mix(c, vec3(0.92, 0.95, 0.97) * (L3(3) * 0.36 * vis + vec3(0.30, 0.32, 0.42)), foam * 0.92);\n"
    "    float a = clamp(max(1.0 - exp(-path / 75.0), fr * 1.2), 0.0, 1.0); a = max(a * (vCol.a > 0.5 ? smoothstep(0.0, 3.0, vUv.x) : smoothstep(0.0, 14.0, vUv.x + 6.0)), foam); oColor = vec4(finish(c, v), a); return;\n"
    "  }\n"
    // waterfall
    "  float y = vUv.y, x = vUv.x; float s1 = textureGrad(uBase, vec3(x * 1.3, y * 0.22 - uTime * 0.55, 12.0), dux * vec2(1.3, 0.22), duy * vec2(1.3, 0.22)).a, s2 = textureGrad(uBase, vec3(x * 2.9 + 0.37, y * 0.42 - uTime * 0.86, 12.0), dux * vec2(2.9, 0.42), duy * vec2(2.9, 0.42)).a;\n"
    "  float s = s1 * 0.6 + s2 * 0.4; float edge = smoothstep(0.0, 0.07, vCol.r) * smoothstep(0.0, 0.07, 1.0 - vCol.r); float vis = 0.35 + 0.65 * sunVis(1.0);\n"
    "  vec3 c = mix(vec3(0.05, 0.22, 0.34), vec3(0.72, 0.84, 0.92), smoothstep(0.38, 0.72, s)) * (0.55 + 0.55 * vis); c = mix(c, vec3(0.9, 0.95, 1.0), vCol.g * 0.8);\n"
    "  oColor = vec4(finish(c, v), clamp(edge * (0.62 + 0.5 * s) , 0.0, 0.96));\n"
    "}\n";

global_variable const char s_worldSkyVs[] =
    "#version 330 core\n"
    "out vec2 vQ; void main(){ vQ = vec2(float((gl_VertexID << 1) & 2), float(gl_VertexID & 2)) * 2.0 - 1.0; gl_Position = vec4(vQ, 0.99999, 1.0); }\n";
global_variable const char s_worldSkyFs[] =
    "#version 330 core\n"
    "in vec2 vQ; uniform sampler2D uSky; uniform mat3 uView; uniform vec2 uTan; uniform float uLuz[32]; uniform float uTime; out vec4 oColor;\n"
    "void main(){\n"
    // rows of the view matrix carry the widescreen squeeze: undo it through the inverse
    "  vec3 d = normalize(inverse(uView) * vec3(vQ.x * uTan.x, -vQ.y * uTan.y, 1.0)); vec3 l = vec3(uLuz[0], uLuz[1], uLuz[2]);\n"
    "  float e = asin(clamp(d.y, 0.0, 1.0)) / 1.5707963; float u = atan(d.x, d.z) / 6.2831853 + 0.5;\n"
    "  vec3 c = textureLod(uSky, vec2(u, 1.0 - sqrt(e)), 0.0).rgb; c = c * c * 1.6;\n"
    "  vec3 sd = normalize(vec3(uLuz[17], uLuz[18], uLuz[19])); float a = acos(clamp(dot(d, sd), -1.0, 1.0)); float cl = dot(c, vec3(0.33));\n"
    "  c += vec3(1.0, 0.62, 0.25) * exp(-a * 9.0) * 0.55 + vec3(1.0, 0.75, 0.40) * exp(-a * 30.0) * 0.6; c = mix(c, mix(vec3(2.6, 2.2, 1.3), vec3(1.9, 1.35, 0.50), smoothstep(0.0, 0.055, a)), 1.0 - smoothstep(0.052, 0.058, a));\n"
    "  c = c * (1.0 + c * 0.16) / (1.0 + c * 0.42); c = mix(vec3(dot(c, vec3(0.2126, 0.7152, 0.0722))), c, 1.08);\n"
    "  oColor = vec4(pow(clamp(c, 0.0, 1.0), vec3(1.0 / 2.2)), 1.0);\n"
    "}\n";

global_variable const char s_worldShadowVs[] =
    "#version 330 core\n"
    "layout(location=0) in vec3 aPos; layout(location=2) in vec2 aUv; layout(location=5) in uvec4 aMat; uniform mat4 uSunMat; out vec2 vUv; flat out ivec4 vMat;\n"
    "void main(){ vUv = aUv; vMat = ivec4(aMat); gl_Position = uSunMat * vec4(aPos, 1.0); }\n";
global_variable const char s_worldShadowFs[] =
    "#version 330 core\n"
    "in vec2 vUv; flat in ivec4 vMat; uniform sampler2DArray uLeaf, uTile; uniform int uKind;\n"
    "void main(){ if (uKind == 1 && texture(uLeaf, vec3(vUv, float(vMat.x))).a < 0.4) discard; if (uKind == 0 && vMat.w == 2 && texture(uTile, vec3(vUv, float(vMat.x))).a < 0.5) discard; }\n";

#define REN_WU(p, n) glGetUniformLocation((p), (n))

internal void Ren_World_Unload(void)
{
	for (int i = 0; i < s_world.count; i++)
	{
		glDeleteVertexArrays(1, &s_world.mesh[i].vao);
		glDeleteBuffers(1, &s_world.mesh[i].vbo);
		glDeleteBuffers(1, &s_world.mesh[i].ibo);
	}
	if (s_world.state != 0)
	{
		glDeleteTextures(2, s_world.matTex);
		glDeleteTextures(1, &s_world.leafTex);
		glDeleteTextures(1, &s_world.skyTex);
		glDeleteTextures(1, &s_world.shadowTex);
		glDeleteFramebuffers(1, &s_world.shadowFbo);
		glDeleteVertexArrays(1, &s_world.emptyVao);
		s_renGpuBytes -= s_world.bytes;
	}
	memset(&s_world, 0, sizeof(s_world));
}

// <dir>/<NN>_<suffix>.{png,jpg}, NN = 00.. : one texture array
internal GLuint Ren_World_LoadArray(int level, const char *dir, const char *suffix, int size, int srgb, int unit)
{
	GLuint tex = 0;
	GLfloat aniso = 1.0f;
	int layers = 0;
	char rel[200], path[700];
	for (int l = 0; l < 64; l++)
	{
		snprintf(rel, sizeof(rel), "cenarios/lvl%02d/%s/%02d_%s.png", level, dir, l, suffix);
		Ren_Hd_AssetPath(path, sizeof(path), rel);
		if (Ren_Hd_FileExists(path))
		{
			layers = l + 1;
		}
	}
	if (layers == 0)
	{
		return 0;
	}
	glGetFloatv(GL_MAX_TEXTURE_MAX_ANISOTROPY_EXT, &aniso);
	glGenTextures(1, &tex);
	glActiveTexture(GL_TEXTURE0 + unit);
	glBindTexture(GL_TEXTURE_2D_ARRAY, tex);
	glTexImage3D(GL_TEXTURE_2D_ARRAY, 0, srgb ? GL_SRGB8_ALPHA8 : GL_RGBA8, size, size, layers, 0, GL_RGBA, GL_UNSIGNED_BYTE, NULL);
	glPixelStorei(GL_UNPACK_ALIGNMENT, 1);
	for (int l = 0; l < layers; l++)
	{
		int w = 0, h = 0, comp = 0;
		unsigned char *px;
		snprintf(rel, sizeof(rel), "cenarios/lvl%02d/%s/%02d_%s.png", level, dir, l, suffix);
		Ren_Hd_AssetPath(path, sizeof(path), rel);
		px = Ren_Hd_FileExists(path) ? stbi_load(path, &w, &h, &comp, 4) : NULL;
		if (px != NULL && w == size && h == size)
		{
			glTexSubImage3D(GL_TEXTURE_2D_ARRAY, 0, 0, 0, l, size, size, 1, GL_RGBA, GL_UNSIGNED_BYTE, px);
		}
		else if (px != NULL)
		{
			REN_LOG("world: %s is %dx%d, expected %d\n", path, w, h, size);
		}
		if (px != NULL)
		{
			stbi_image_free(px);
		}
	}
	glPixelStorei(GL_UNPACK_ALIGNMENT, 4);
	glGenerateMipmap(GL_TEXTURE_2D_ARRAY);
	glTexParameteri(GL_TEXTURE_2D_ARRAY, GL_TEXTURE_MIN_FILTER, GL_LINEAR_MIPMAP_LINEAR);
	glTexParameteri(GL_TEXTURE_2D_ARRAY, GL_TEXTURE_MAG_FILTER, GL_LINEAR);
	glTexParameteri(GL_TEXTURE_2D_ARRAY, GL_TEXTURE_WRAP_S, GL_REPEAT);
	glTexParameteri(GL_TEXTURE_2D_ARRAY, GL_TEXTURE_WRAP_T, GL_REPEAT);
	glTexParameterf(GL_TEXTURE_2D_ARRAY, GL_TEXTURE_MAX_ANISOTROPY_EXT, aniso < 8.0f ? aniso : 8.0f);
	glBindTexture(GL_TEXTURE_2D_ARRAY, 0);
	glActiveTexture(GL_TEXTURE0);
	s_world.bytes += (size_t)size * size * 4u * (size_t)layers * 4u / 3u;
	return tex;
}

internal GLuint Ren_World_LoadSky(int level, int unit)
{
	char rel[200], path[700];
	int w = 0, h = 0, comp = 0;
	unsigned char *px;
	GLuint tex = 0;
	snprintf(rel, sizeof(rel), "cenarios/lvl%02d/ceu.png", level);
	Ren_Hd_AssetPath(path, sizeof(path), rel);
	px = Ren_Hd_FileExists(path) ? stbi_load(path, &w, &h, &comp, 3) : NULL;
	if (px == NULL)
	{
		return 0;
	}
	glGenTextures(1, &tex);
	glActiveTexture(GL_TEXTURE0 + unit);
	glBindTexture(GL_TEXTURE_2D, tex);
	glPixelStorei(GL_UNPACK_ALIGNMENT, 1);
	glTexImage2D(GL_TEXTURE_2D, 0, GL_RGB8, w, h, 0, GL_RGB, GL_UNSIGNED_BYTE, px);
	glPixelStorei(GL_UNPACK_ALIGNMENT, 4);
	glGenerateMipmap(GL_TEXTURE_2D);
	glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MIN_FILTER, GL_LINEAR_MIPMAP_LINEAR);
	glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MAG_FILTER, GL_LINEAR);
	glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_S, GL_REPEAT);
	glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_T, GL_CLAMP_TO_EDGE);
	glBindTexture(GL_TEXTURE_2D, 0);
	glActiveTexture(GL_TEXTURE0);
	stbi_image_free(px);
	s_world.bytes += (size_t)w * h * 4u;
	return tex;
}

internal int Ren_World_Load(int level)
{
	char rel[128], path[700], magic[4];
	u32 count = 0;
	FILE *f;
	GLint vao0 = 0, vbo0 = 0;

	Ren_World_Unload();
	snprintf(rel, sizeof(rel), "cenarios/lvl%02d/mundo.bin", level);
	Ren_Hd_AssetPath(path, sizeof(path), rel);
	f = (getenv("REN_NO_WORLD") == NULL) ? fopen(path, "rb") : NULL;
	if (f == NULL)
	{
		return 0;
	}
	if (fread(magic, 1, 4, f) != 4 || memcmp(magic, "RWD1", 4) != 0 || fread(&count, 4, 1, f) != 1 || count > REN_WORLD_MAX_MESH ||
	    fread(s_world.luz, 4, 32, f) != 32)
	{
		REN_LOG("world: bad file %s\n", path);
		fclose(f);
		return 0;
	}
	if (s_worldProg == 0)
	{
		s_worldProg = Ren_Hd_Compile(s_worldVs, s_worldFs);
		s_worldSkyProg = Ren_Hd_Compile(s_worldSkyVs, s_worldSkyFs);
		s_worldShadowProg = Ren_Hd_Compile(s_worldShadowVs, s_worldShadowFs);
	}
	if (s_worldProg == 0 || s_worldSkyProg == 0 || s_worldShadowProg == 0)
	{
		fclose(f);
		return 0;
	}
	glGetIntegerv(GL_VERTEX_ARRAY_BINDING, &vao0);
	glGetIntegerv(GL_ARRAY_BUFFER_BINDING, &vbo0);
	for (u32 i = 0; i < count; i++)
	{
		u32 h[3];
		struct RenWorldMesh *m = &s_world.mesh[s_world.count];
		void *v, *x;
		if (fread(h, 4, 3, f) != 3 || fread(m->mn, 4, 3, f) != 3 || fread(m->mx, 4, 3, f) != 3 || h[1] > 8000000u || h[2] > 24000000u)
		{
			break;
		}
		v = malloc((size_t)h[1] * sizeof(struct RenWorldVertex) + 1);
		x = malloc((size_t)h[2] * 4u + 1);
		if (fread(v, sizeof(struct RenWorldVertex), h[1], f) == h[1] && fread(x, 4, h[2], f) == h[2])
		{
			m->kind = (int)h[0];
			m->count = (int)h[2];
			glGenVertexArrays(1, &m->vao);
			glGenBuffers(1, &m->vbo);
			glGenBuffers(1, &m->ibo);
			glBindVertexArray(m->vao);
			glBindBuffer(GL_ARRAY_BUFFER, m->vbo);
			glBufferData(GL_ARRAY_BUFFER, (GLsizeiptr)((size_t)h[1] * sizeof(struct RenWorldVertex)), v, GL_STATIC_DRAW);
			glBindBuffer(GL_ELEMENT_ARRAY_BUFFER, m->ibo);
			glBufferData(GL_ELEMENT_ARRAY_BUFFER, (GLsizeiptr)((size_t)h[2] * 4u), x, GL_STATIC_DRAW);
			for (GLuint a = 0; a < 6; a++)
			{
				glEnableVertexAttribArray(a);
			}
			glVertexAttribPointer(0, 3, GL_FLOAT, GL_FALSE, 36, (void *)0);
			glVertexAttribPointer(1, 4, GL_INT_2_10_10_10_REV, GL_TRUE, 36, (void *)12);
			glVertexAttribPointer(2, 2, GL_FLOAT, GL_FALSE, 36, (void *)16);
			glVertexAttribPointer(3, 4, GL_UNSIGNED_BYTE, GL_TRUE, 36, (void *)24);
			glVertexAttribPointer(4, 4, GL_UNSIGNED_BYTE, GL_TRUE, 36, (void *)28);
			glVertexAttribIPointer(5, 4, GL_UNSIGNED_BYTE, 36, (void *)32);
			s_world.bytes += (size_t)h[1] * 36u + (size_t)h[2] * 4u;
			s_world.triangles += (int)h[2] / 3;
			s_world.count++;
		}
		free(v);
		free(x);
	}
	fclose(f);
	glBindVertexArray((GLuint)vao0);
	glBindBuffer(GL_ARRAY_BUFFER, (GLuint)vbo0);
	glGenVertexArrays(1, &s_world.emptyVao);
	s_world.matTex[0] = Ren_World_LoadArray(level, "mundo", "b", REN_WORLD_MAT_SIZE, 1, REN_TEX_UNIT0);
	s_world.matTex[1] = Ren_World_LoadArray(level, "mundo", "n", REN_WORLD_MAT_SIZE, 0, REN_TEX_UNIT0);
	s_world.leafTex = Ren_World_LoadArray(level, "mundo", "f", 512, 1, REN_TEX_UNIT0);
	s_world.skyTex = Ren_World_LoadSky(level, REN_TEX_UNIT0);
	s_world.state = 1;
	s_renGpuBytes += s_world.bytes;
	REN_LOG("world: level %d, %d mesh(es), %d triangles, %.1f MiB\n", level, s_world.count, s_world.triangles, (double)s_world.bytes / (1024.0 * 1024.0));
	return 1;
}

int Ren_World_Active(void)
{
	return s_world.state == 1;
}

internal void Ren_World_Bind(GLuint prog)
{
	local_persist const char *const name[8] = {"uBase", "uNr", "uLeaf", "uTile", "uTileN", "uSky", "uShadow", NULL};
	const GLuint tex[7] = {s_world.matTex[0], s_world.matTex[1], s_world.leafTex, s_sceneTileTex[0], s_sceneTileTex[1], s_world.skyTex, s_world.shadowTex};
	for (int i = 0; name[i] != NULL; i++)
	{
		glActiveTexture(GL_TEXTURE0 + REN_TEX_UNIT0 + 4 + i);
		glBindTexture(i < 5 ? GL_TEXTURE_2D_ARRAY : GL_TEXTURE_2D, tex[i]);
		glUniform1i(REN_WU(prog, name[i]), REN_TEX_UNIT0 + 4 + i);
	}
	glActiveTexture(GL_TEXTURE0);
}

// The world does not move: its sun shadow is drawn once.
internal void Ren_World_Shadow(void)
{
	GLint fbo = 0, vp[4], drawFbo = 0;
	RenVec3 f = RenV3Norm(RenV3(-s_world.luz[0], -s_world.luz[1], -s_world.luz[2]));
	RenVec3 r = RenV3Norm(RenV3Cross(f, RenV3(0, 1, 0))), u = RenV3Cross(r, f);
	float lo[3] = {1e30f, 1e30f, 1e30f}, hi[3] = {-1e30f, -1e30f, -1e30f};
	const RenVec3 ax[3] = {r, u, f};
	float *m = s_world.sunMat;

	s_world.shadowReady = 1;
	for (int i = 0; i < s_world.count; i++)
	{
		const struct RenWorldMesh *w = &s_world.mesh[i];
		if (w->kind > 1)
		{
			continue;
		}
		for (int c = 0; c < 8; c++)
		{
			const RenVec3 p = RenV3((c & 1) ? w->mx[0] : w->mn[0], (c & 2) ? w->mx[1] : w->mn[1], (c & 4) ? w->mx[2] : w->mn[2]);
			for (int k = 0; k < 3; k++)
			{
				const float d = RenV3Dot(p, ax[k]);
				lo[k] = fminf(lo[k], d);
				hi[k] = fmaxf(hi[k], d);
			}
		}
	}
	memset(m, 0, sizeof(s_world.sunMat));
	for (int k = 0; k < 3; k++)
	{
		const float s = 2.0f / fmaxf(hi[k] - lo[k], 1.0f);
		m[0 + k] = ax[k].x * s;
		m[4 + k] = ax[k].y * s;
		m[8 + k] = ax[k].z * s;
		m[12 + k] = -(hi[k] + lo[k]) * 0.5f * s;
	}
	m[15] = 1.0f;

	glGetIntegerv(GL_READ_FRAMEBUFFER_BINDING, &fbo);
	glGetIntegerv(GL_DRAW_FRAMEBUFFER_BINDING, &drawFbo);
	glGetIntegerv(GL_VIEWPORT, vp);
	glGenTextures(1, &s_world.shadowTex);
	glActiveTexture(GL_TEXTURE0 + REN_TEX_UNIT0);
	glBindTexture(GL_TEXTURE_2D, s_world.shadowTex);
	glTexImage2D(GL_TEXTURE_2D, 0, GL_DEPTH_COMPONENT24, REN_WORLD_SHADOW, REN_WORLD_SHADOW, 0, GL_DEPTH_COMPONENT, GL_UNSIGNED_INT, NULL);
	glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MIN_FILTER, GL_LINEAR);
	glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MAG_FILTER, GL_LINEAR);
	glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_S, GL_CLAMP_TO_EDGE);
	glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_T, GL_CLAMP_TO_EDGE);
	glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_COMPARE_MODE, GL_COMPARE_REF_TO_TEXTURE);
	glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_COMPARE_FUNC, GL_LEQUAL);
	glBindTexture(GL_TEXTURE_2D, 0);
	glActiveTexture(GL_TEXTURE0);
	glGenFramebuffers(1, &s_world.shadowFbo);
	glBindFramebuffer(GL_FRAMEBUFFER, s_world.shadowFbo);
	glFramebufferTexture2D(GL_FRAMEBUFFER, GL_DEPTH_ATTACHMENT, GL_TEXTURE_2D, s_world.shadowTex, 0);
	glDrawBuffer(GL_NONE);
	glReadBuffer(GL_NONE);
	glViewport(0, 0, REN_WORLD_SHADOW, REN_WORLD_SHADOW);
	glDisable(GL_SCISSOR_TEST);
	glEnable(GL_DEPTH_TEST);
	glDepthFunc(GL_LEQUAL);
	glDepthMask(GL_TRUE);
	glClearDepth(1.0);
	glClear(GL_DEPTH_BUFFER_BIT);
	glDisable(GL_CULL_FACE);
	glEnable(GL_POLYGON_OFFSET_FILL);
	glPolygonOffset(1.5f, 2.0f);
	glUseProgram(s_worldShadowProg);
	Ren_World_Bind(s_worldShadowProg);
	glUniformMatrix4fv(REN_WU(s_worldShadowProg, "uSunMat"), 1, GL_FALSE, m);
	for (int i = 0; i < s_world.count; i++)
	{
		if (s_world.mesh[i].kind <= 1)
		{
			glUniform1i(REN_WU(s_worldShadowProg, "uKind"), s_world.mesh[i].kind);
			glBindVertexArray(s_world.mesh[i].vao);
			glDrawElements(GL_TRIANGLES, s_world.mesh[i].count, GL_UNSIGNED_INT, NULL);
		}
	}
	glDisable(GL_POLYGON_OFFSET_FILL);
	glBindVertexArray(0);
	glBindFramebuffer(GL_READ_FRAMEBUFFER, (GLuint)fbo);
	glBindFramebuffer(GL_DRAW_FRAMEBUFFER, (GLuint)drawFbo);
	glViewport(vp[0], vp[1], vp[2], vp[3]);
	s_world.bytes += (size_t)REN_WORLD_SHADOW * REN_WORLD_SHADOW * 4u;
	s_renGpuBytes += (size_t)REN_WORLD_SHADOW * REN_WORLD_SHADOW * 4u;
}

internal int Ren_World_Visible(const struct RenWorldMesh *w, const float *view9, const float *cam, float tx, float ty)
{
	int out[5] = {0, 0, 0, 0, 0};
	for (int c = 0; c < 8; c++)
	{
		const float p[3] = {((c & 1) ? w->mx[0] : w->mn[0]) - cam[0], ((c & 2) ? w->mx[1] : w->mn[1]) - cam[1], ((c & 4) ? w->mx[2] : w->mn[2]) - cam[2]};
		const float x = view9[0] * p[0] + view9[3] * p[1] + view9[6] * p[2];
		const float y = view9[1] * p[0] + view9[4] * p[1] + view9[7] * p[2];
		const float z = view9[2] * p[0] + view9[5] * p[1] + view9[8] * p[2];
		out[0] += z < 0.0f;
		out[1] += x > z * tx;
		out[2] += -x > z * tx;
		out[3] += y > z * ty;
		out[4] += -y > z * ty;
	}
	return out[0] < 8 && out[1] < 8 && out[2] < 8 && out[3] < 8 && out[4] < 8;
}

internal void Ren_Torcida_Draw(const float *view9, const float *cam, RenMat4 proj); // renaissance/ren_torcida.c

// Same contract as Ren_Scene_Draw: leaves its depth for the rest of the frame.
internal void Ren_World_Draw(const struct RenItem *item)
{
	// texture repeats per level unit, per layer (tools/cenario/mundo_materiais.py)
	local_persist const GLfloat scale[16] = {1.0f / 620.0f, 1.0f / 420.0f, 1.0f / 520.0f, 1.0f / 520.0f, 1.0f / 300.0f, 1.0f / 300.0f, 1.0f / 260.0f, 1.0f / 420.0f,
	                                         1.0f / 420.0f, 1.0f / 300.0f, 1.0f / 300.0f, 1.0f / 300.0f, 1.0f / 900.0f, 1.0f / 300.0f, 1.0f / 300.0f, 1.0f / 300.0f};
	const float tx = (float)item->rectW * 0.5f / item->projH, ty = (float)item->rectH * 0.5f / item->projH;
	float view9[9], cam[3];
	RenMat4 proj;
	GLuint p = s_worldProg;

	Ren_Scene_LoadTiles(s_scene.level);
	Ren_Hd_ViewOf(item, view9, cam);
	proj = Ren_Hd_Projection(item, REN_SCENE_NEAR, REN_SCENE_FAR);
	if (!s_world.shadowReady)
	{
		const GLboolean sc = glIsEnabled(GL_SCISSOR_TEST);
		Ren_World_Shadow();
		if (sc)
		{
			glEnable(GL_SCISSOR_TEST);
		}
	}
	glEnable(GL_DEPTH_TEST);
	glDepthFunc(GL_LEQUAL);
	glDepthMask(GL_TRUE);
	glClearDepth(1.0);
	glClear(GL_DEPTH_BUFFER_BIT);
	glDisable(GL_BLEND);
	glDisable(GL_CULL_FACE);

	// far to near by kind: surfaces, foliage, sky (only where nothing was drawn), sea, waterfalls
	glUseProgram(p);
	Ren_World_Bind(p);
	glUniformMatrix3fv(REN_WU(p, "uView"), 1, GL_FALSE, view9);
	glUniform3fv(REN_WU(p, "uCamPos"), 1, cam);
	glUniformMatrix4fv(REN_WU(p, "uProj"), 1, GL_FALSE, proj.m);
	glUniformMatrix4fv(REN_WU(p, "uSunMat"), 1, GL_FALSE, s_world.sunMat);
	glUniform1f(REN_WU(p, "uTime"), g_renEnvTime);
	glUniform1fv(REN_WU(p, "uLuz"), 32, s_world.luz);
	glUniform1fv(REN_WU(p, "uScale"), 16, scale);
	for (int kind = 0; kind < 4; kind++)
	{
		if (kind == 2)
		{
			glUseProgram(s_worldSkyProg);
			Ren_World_Bind(s_worldSkyProg);
			glUniformMatrix3fv(REN_WU(s_worldSkyProg, "uView"), 1, GL_FALSE, view9);
			glUniform2f(REN_WU(s_worldSkyProg, "uTan"), tx, ty);
			glUniform1fv(REN_WU(s_worldSkyProg, "uLuz"), 32, s_world.luz);
			glDepthMask(GL_FALSE);
			glBindVertexArray(s_world.emptyVao);
			glDrawArrays(GL_TRIANGLES, 0, 3);
			glDepthMask(GL_TRUE);
			glUseProgram(p);
			glEnable(GL_BLEND);
			glBlendEquation(GL_FUNC_ADD);
			glBlendFuncSeparate(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA, GL_ZERO, GL_ONE);
		}
		glUniform1i(REN_WU(p, "uKind"), kind);
		for (int i = 0; i < s_world.count; i++)
		{
			const struct RenWorldMesh *w = &s_world.mesh[i];
			if (w->kind == kind && Ren_World_Visible(w, view9, cam, tx * 1.02f, ty * 1.02f))
			{
				glBindVertexArray(w->vao);
				glDrawElements(GL_TRIANGLES, w->count, GL_UNSIGNED_INT, NULL);
			}
		}
	}
	glDisable(GL_BLEND);
	Ren_Torcida_Draw(view9, cam, proj);
	glBindVertexArray(0);
	glUseProgram(0);
	if (g_renDebugCam[6] != 0.0f)
	{
		glClearDepth(0.0); // inspection camera: nothing of the game's own frame on top
		glClear(GL_DEPTH_BUFFER_BIT);
		glClearDepth(1.0);
	}
	glDepthMask(GL_FALSE);
	NativeRenderer_SetSceneDepth((float)REN_SCENE_NEAR, (float)REN_SCENE_FAR, 1);
}
