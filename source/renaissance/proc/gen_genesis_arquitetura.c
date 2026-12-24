// Genesis - arquitetura (muros, pontes, casas, torres, arcos): geradores por código.
// Referências (só para medir forma e cor): assets_hd/ambiente/ref/16_mureta.glb ... 35_entrada_tunel.glb
//
// Convenção deste arquivo: cada gerador modela nas unidades da referência (a
// maior dimensão do GLB vale ~0,94) e aplica uma escala única em b->xf para
// chegar em metros. lod: 0 = perto, 1 = médio, 2 = longe.
//
// Cor é por vértice: pedra, telha e madeira são peças separadas (um bloco = um
// ladrilho com chanfro), então cada peça tem o seu tom e a junta aparece.

#define GA(x) RenProcGenA_##x
#define GA_PI 3.14159265f

// ---------------------------------------------------------------- básicos
internal void GA(HexK)(RenProc *b, unsigned rgb, float k)
{
	RenProc_Color(b, RenClamp((float)((rgb >> 16) & 255u) / 255.0f * k, 0.0f, 1.0f), RenClamp((float)((rgb >> 8) & 255u) / 255.0f * k, 0.0f, 1.0f),
	              RenClamp((float)(rgb & 255u) / 255.0f * k, 0.0f, 1.0f));
}
internal void GA(HexMix)(RenProc *b, unsigned c0, unsigned c1, float t, float k)
{
	float c[3];
	for (int i = 0; i < 3; i++)
	{
		const float a = (float)((c0 >> (16 - 8 * i)) & 255u) / 255.0f, d = (float)((c1 >> (16 - 8 * i)) & 255u) / 255.0f;
		c[i] = RenClamp((a + (d - a) * t) * k, 0.0f, 1.0f);
	}
	RenProc_Color(b, c[0], c[1], c[2]);
}

// flat quad, counter-clockwise seen from outside
internal void GA(Quad)(RenProc *b, RenVec3 p0, RenVec3 p1, RenVec3 p2, RenVec3 p3)
{
	RenVec3 n = RenV3Cross(RenV3Sub(p1, p0), RenV3Sub(p3, p0));
	int a;
	if (RenV3Dot(n, n) < 1e-14f)
	{
		n = RenV3Cross(RenV3Sub(p2, p1), RenV3Sub(p3, p1));
	}
	n = RenV3Norm(n);
	a = RenProc_Vert(b, p0, n, 0, 0);
	RenProc_Vert(b, p1, n, 1, 0);
	RenProc_Vert(b, p2, n, 1, 1);
	RenProc_Vert(b, p3, n, 0, 1);
	RenProc_Quad(b, a, a + 1, a + 2, a + 3);
}
// same, but the winding is chosen so that the face looks towards `hint`
internal void GA(QuadH)(RenProc *b, RenVec3 p0, RenVec3 p1, RenVec3 p2, RenVec3 p3, RenVec3 hint)
{
	RenVec3 n = RenV3Cross(RenV3Sub(p1, p0), RenV3Sub(p3, p0));
	if (RenV3Dot(n, n) < 1e-14f)
	{
		n = RenV3Cross(RenV3Sub(p2, p1), RenV3Sub(p3, p1));
	}
	if (RenV3Dot(n, hint) < 0.0f)
		GA(Quad)(b, p0, p3, p2, p1);
	else
		GA(Quad)(b, p0, p1, p2, p3);
}
internal void GA(TriH)(RenProc *b, RenVec3 p0, RenVec3 p1, RenVec3 p2, RenVec3 hint)
{
	RenVec3 n = RenV3Cross(RenV3Sub(p1, p0), RenV3Sub(p2, p0));
	int a;
	if (RenV3Dot(n, hint) < 0.0f)
	{
		const RenVec3 t = p1;
		p1 = p2, p2 = t;
		n = RenV3Scale(n, -1.0f);
	}
	n = RenV3Norm(n);
	a = RenProc_Vert(b, p0, n, 0, 0);
	RenProc_Vert(b, p1, n, 1, 0);
	RenProc_Vert(b, p2, n, 0, 1);
	RenProc_Tri(b, a, a + 1, a + 2);
}

// Oriented box from its centre and three half-axis vectors.
// skip: bit0 -X, bit1 +X, bit2 -Y, bit3 +Y, bit4 -Z, bit5 +Z faces are not emitted.
internal void GA(OBox)(RenProc *b, RenVec3 c, RenVec3 X, RenVec3 Y, RenVec3 Z, int skip)
{
	const RenVec3 H[3] = {X, Y, Z};
	for (int axis = 0; axis < 3; axis++)
	{
		for (int s = 0; s < 2; s++)
		{
			const RenVec3 n = RenV3Scale(H[axis], s ? 1.0f : -1.0f), u = H[(axis + 1) % 3], w = H[(axis + 2) % 3];
			const RenVec3 f = RenV3Add(c, n);
			if (skip & (1 << (axis * 2 + s)))
			{
				continue;
			}
			GA(QuadH)(b, RenV3Sub(RenV3Sub(f, u), w), RenV3Sub(RenV3Add(f, u), w), RenV3Add(RenV3Add(f, u), w), RenV3Add(RenV3Sub(f, u), w), n);
		}
	}
}
internal void GA(Box)(RenProc *b, float x0, float y0, float z0, float x1, float y1, float z1, int skip)
{
	GA(OBox)(b, RenV3((x0 + x1) * 0.5f, (y0 + y1) * 0.5f, (z0 + z1) * 0.5f), RenV3((x1 - x0) * 0.5f, 0, 0), RenV3(0, (y1 - y0) * 0.5f, 0), RenV3(0, 0, (z1 - z0) * 0.5f), skip);
}

// Chamfered block (cut stone, beam with eased edges): 6 inset faces, 12 edge
// strips, 8 corner triangles. bev is an absolute distance.
internal void GA(Stone)(RenProc *b, RenVec3 c, RenVec3 X, RenVec3 Y, RenVec3 Z, float bev, int skip)
{
	const RenVec3 H[3] = {X, Y, Z};
	RenVec3 U[3], I[3]; // unit axes, inset half axes
	float len[3], bv = bev;
	for (int i = 0; i < 3; i++)
	{
		len[i] = RenV3Len(H[i]);
		if (bv > len[i] * 0.45f)
			bv = len[i] * 0.45f;
	}
	if (bv <= 0.0f)
	{
		GA(OBox)(b, c, X, Y, Z, skip);
		return;
	}
	for (int i = 0; i < 3; i++)
	{
		U[i] = RenV3Scale(H[i], 1.0f / len[i]);
		I[i] = RenV3Scale(U[i], len[i] - bv);
	}
	for (int axis = 0; axis < 3; axis++)
	{
		const int ua = (axis + 1) % 3, wa = (axis + 2) % 3;
		for (int s = 0; s < 2; s++)
		{
			const RenVec3 n = RenV3Scale(H[axis], s ? 1.0f : -1.0f);
			const RenVec3 f = RenV3Add(c, n);
			if (skip & (1 << (axis * 2 + s)))
			{
				continue;
			}
			GA(QuadH)(b, RenV3Sub(RenV3Sub(f, I[ua]), I[wa]), RenV3Sub(RenV3Add(f, I[ua]), I[wa]), RenV3Add(RenV3Add(f, I[ua]), I[wa]), RenV3Add(RenV3Sub(f, I[ua]), I[wa]), n);
		}
		// 4 edges parallel to `axis`: between the faces of ua and wa
		for (int su = -1; su <= 1; su += 2)
		{
			for (int sw = -1; sw <= 1; sw += 2)
			{
				const RenVec3 onU = RenV3Add(RenV3Add(c, RenV3Scale(H[ua], (float)su)), RenV3Scale(I[wa], (float)sw)); // on the ua face
				const RenVec3 onW = RenV3Add(RenV3Add(c, RenV3Scale(I[ua], (float)su)), RenV3Scale(H[wa], (float)sw)); // on the wa face
				const RenVec3 hint = RenV3Add(RenV3Scale(U[ua], (float)su), RenV3Scale(U[wa], (float)sw));
				if ((skip & (1 << (ua * 2 + (su > 0)))) || (skip & (1 << (wa * 2 + (sw > 0)))))
				{
					continue;
				}
				GA(QuadH)(b, RenV3Sub(onU, I[axis]), RenV3Add(onU, I[axis]), RenV3Add(onW, I[axis]), RenV3Sub(onW, I[axis]), hint);
			}
		}
	}
	for (int k = 0; k < 8; k++)
	{
		const float sx = (k & 1) ? 1.0f : -1.0f, sy = (k & 2) ? 1.0f : -1.0f, sz = (k & 4) ? 1.0f : -1.0f;
		const RenVec3 px = RenV3Add(c, RenV3Add(RenV3Scale(H[0], sx), RenV3Add(RenV3Scale(I[1], sy), RenV3Scale(I[2], sz))));
		const RenVec3 py = RenV3Add(c, RenV3Add(RenV3Scale(I[0], sx), RenV3Add(RenV3Scale(H[1], sy), RenV3Scale(I[2], sz))));
		const RenVec3 pz = RenV3Add(c, RenV3Add(RenV3Scale(I[0], sx), RenV3Add(RenV3Scale(I[1], sy), RenV3Scale(H[2], sz))));
		if ((skip & (1 << (0 + (sx > 0)))) || (skip & (1 << (2 + (sy > 0)))) || (skip & (1 << (4 + (sz > 0)))))
		{
			continue;
		}
		GA(TriH)(b, px, py, pz, RenV3Add(RenV3Scale(U[0], sx), RenV3Add(RenV3Scale(U[1], sy), RenV3Scale(U[2], sz))));
	}
}
// axis-aligned chamfered block; at lod >= 2 it is a plain box
internal void GA(StoneBox)(RenProc *b, float x0, float y0, float z0, float x1, float y1, float z1, float bev, int skip, int lod)
{
	GA(Stone)(b, RenV3((x0 + x1) * 0.5f, (y0 + y1) * 0.5f, (z0 + z1) * 0.5f), RenV3((x1 - x0) * 0.5f, 0, 0), RenV3(0, (y1 - y0) * 0.5f, 0), RenV3(0, 0, (z1 - z0) * 0.5f),
	          lod >= 2 ? 0.0f : bev, skip);
}

// Beam between two points. w = half width (sideways), d = half depth (along `up`).
internal void GA(Beam)(RenProc *b, RenVec3 p0, RenVec3 p1, float w, float d, RenVec3 up, float bev)
{
	const RenVec3 ax = RenV3Sub(p1, p0);
	const RenVec3 t = RenV3Norm(ax);
	RenVec3 side = RenV3Cross(up, t), u2;
	if (RenV3Dot(side, side) < 1e-8f)
	{
		side = RenV3Cross(RenV3(1, 0, 0), t);
	}
	side = RenV3Norm(side);
	u2 = RenV3Cross(t, side);
	GA(Stone)(b, RenV3Lerp(p0, p1, 0.5f), RenV3Scale(side, w), RenV3Scale(u2, d), RenV3Scale(ax, 0.5f), bev, 0);
}

// local transform stack (one level is enough everywhere here)
internal RenMat4 GA(Push)(RenProc *b, RenMat4 m)
{
	const RenMat4 saved = b->xf;
	b->xf = RenM4Mul(b->xf, m);
	return saved;
}
internal RenMat4 GA(RotY)(float a) { return RenM4FromTRS(RenV3(0, 0, 0), RenQAxisAngle(RenV3(0, 1, 0), a), RenV3(1, 1, 1)); }
internal RenMat4 GA(At)(float x, float y, float z, float yaw) { return RenM4FromTRS(RenV3(x, y, z), RenQAxisAngle(RenV3(0, 1, 0), yaw), RenV3(1, 1, 1)); }

// ------------------------------------------------------- weathering shade
// Tonal noise on everything, moss on upward faces, dirt near the ground.
typedef struct
{
	unsigned seed;
	float inv;      // 1 / scale: brings the vertex back to reference units
	float amp;      // tonal noise amplitude
	float moss[3];  // moss colour
	float mossAmt;  // 0 = none, 1 = everything that looks up
	float mossMinY; // only above this height (reference units)
	float dirtH;    // height of the dirt gradient at the foot (0 = none)
	float gain[3];  // overall colour calibration against the reference
} GA(Weather);

internal void GA(WeatherShade)(RenProc *b, RenProcVert *v, void *user)
{
	const GA(Weather) *w = (const GA(Weather) *)user;
	const float x = v->pos[0] * w->inv, y = v->pos[1] * w->inv, z = v->pos[2] * w->inv;
	float k = 1.0f + w->amp * RenProc_Fbm(x * 9.0f, y * 9.0f, z * 9.0f, 2, w->seed);
	(void)b;
	if (w->dirtH > 0.0f && y < w->dirtH)
	{
		k *= 0.80f + 0.20f * (y / w->dirtH);
	}
	for (int i = 0; i < 3; i++)
	{
		v->col[i] = RenClamp(v->col[i] * k * w->gain[i], 0.0f, 1.0f);
	}
	if (w->mossAmt > 0.0f && y >= w->mossMinY)
	{
		const float n = RenProc_Fbm(x * 6.0f + 3.1f, y * 6.0f, z * 6.0f + 1.7f, 3, w->seed + 77u);
		const float up = RenClamp((v->nrm[1] - 0.35f) * 2.5f, 0.0f, 1.0f);
		const float side = (w->dirtH > 0.0f && y < w->dirtH * 1.5f) ? 0.35f * (1.0f - y / (w->dirtH * 1.5f)) : 0.0f;
		const float t = RenClamp((n + w->mossAmt * 1.4f - 0.7f) * 3.0f, 0.0f, 1.0f) * RenClamp(up + side, 0.0f, 1.0f);
		for (int i = 0; i < 3; i++)
		{
			v->col[i] += (w->moss[i] - v->col[i]) * t;
		}
	}
}
internal void GA(Gain)(GA(Weather) *w, float r, float g, float bl) { w->gain[0] *= r, w->gain[1] *= g, w->gain[2] *= bl; }
internal void GA(WeatherOn)(RenProc *b, GA(Weather) *w, unsigned seed, float scale, float amp, unsigned mossHex, float mossAmt, float mossMinY, float dirtH)
{
	w->seed = seed;
	w->inv = 1.0f / scale;
	w->amp = amp;
	w->moss[0] = (float)((mossHex >> 16) & 255u) / 255.0f, w->moss[1] = (float)((mossHex >> 8) & 255u) / 255.0f, w->moss[2] = (float)(mossHex & 255u) / 255.0f;
	w->mossAmt = mossAmt;
	w->mossMinY = mossMinY;
	w->dirtH = dirtH;
	w->gain[0] = w->gain[1] = w->gain[2] = 1.0f;
	b->shade = GA(WeatherShade);
	b->shadeUser = w;
}

// --------------------------------------------------------- planes (frames)
// A wall face: point = o + u*s + v*t + n*d, n = u x v looks outwards.
typedef struct
{
	RenVec3 o, u, v, n;
} GA(Frame);

internal GA(Frame) GA(MkFrame)(RenVec3 o, RenVec3 u, RenVec3 v)
{
	GA(Frame) f;
	f.o = o;
	f.u = RenV3Norm(u);
	f.v = RenV3Norm(v);
	f.n = RenV3Norm(RenV3Cross(f.u, f.v));
	return f;
}
internal RenVec3 GA(FP)(const GA(Frame) *f, float s, float t, float d)
{
	return RenV3Add(f->o, RenV3Add(RenV3Scale(f->u, s), RenV3Add(RenV3Scale(f->v, t), RenV3Scale(f->n, d))));
}
// Frame of one side of an axis-aligned box. face: 0 front(+Z) 1 back(-Z) 2 right(+X) 3 left(-X) 4 top(+Y).
// w/h receive the size of the face along s and t.
internal GA(Frame) GA(BoxFace)(int face, float x0, float y0, float z0, float x1, float y1, float z1, float *w, float *h)
{
	float ww = x1 - x0, hh = y1 - y0;
	GA(Frame) f;
	switch (face)
	{
	case 0: f = GA(MkFrame)(RenV3(x0, y0, z1), RenV3(1, 0, 0), RenV3(0, 1, 0)); break;
	case 1: f = GA(MkFrame)(RenV3(x1, y0, z0), RenV3(-1, 0, 0), RenV3(0, 1, 0)); break;
	case 2: f = GA(MkFrame)(RenV3(x1, y0, z1), RenV3(0, 0, -1), RenV3(0, 1, 0)), ww = z1 - z0; break;
	case 3: f = GA(MkFrame)(RenV3(x0, y0, z0), RenV3(0, 0, 1), RenV3(0, 1, 0)), ww = z1 - z0; break;
	default: f = GA(MkFrame)(RenV3(x0, y1, z1), RenV3(1, 0, 0), RenV3(0, 0, -1)), hh = z1 - z0; break;
	}
	if (w)
		*w = ww;
	if (h)
		*h = hh;
	return f;
}

typedef RenVec3 (*GA(MapFn))(float s, float t, float d, void *user);
internal RenVec3 GA(MapFrame)(float s, float t, float d, void *user) { return GA(FP)((const GA(Frame) *)user, s, t, d); }

// cylinder / cone: s = angle (rad), t = height above y0, d = outwards
typedef struct
{
	float cx, cz, y0, r0, r1, h; // radius r0 at t = 0, r1 at t = h
} GA(Cyl);
internal RenVec3 GA(MapCyl)(float s, float t, float d, void *user)
{
	const GA(Cyl) *c = (const GA(Cyl) *)user;
	const float r = c->r0 + (c->r1 - c->r0) * (c->h > 0.0f ? t / c->h : 0.0f) + d;
	return RenV3(c->cx + r * sinf(s), c->y0 + t, c->cz + r * cosf(s));
}

// ------------------------------------------------------------------ arches
// Arch curve: half width r, optional pointed (gothic) shape with e > 0 (the two
// arcs have radius r + e), ky squashes/stretches the rise. u = 0 right spring,
// 0.5 apex, 1 left spring.
typedef struct
{
	float cs, ct, r, e, ky;
} GA(Arch);

internal void GA(ArchPt)(const GA(Arch) *a, float grow, float u, float *s, float *t)
{
	const float R = a->r + a->e + grow;
	const float amax = acosf(RenClamp(a->e / R, 0.0f, 1.0f));
	const float ang = (u < 0.5f ? u * 2.0f : (1.0f - u) * 2.0f) * amax;
	const float x = -a->e + R * cosf(ang);
	*s = a->cs + (u < 0.5f ? x : -x);
	*t = a->ct + R * sinf(ang) * a->ky;
}
// height of the opening at s (grown by `grow`), or -1 when s is outside it
internal float GA(ArchTop)(const GA(Arch) *a, float grow, float s)
{
	const float R = a->r + a->e + grow, X = fabsf(s - a->cs) + a->e;
	if (X >= R)
	{
		return -1.0f;
	}
	return a->ct + sqrtf(R * R - X * X) * a->ky;
}

// Voussoir ring in a frame, from depth d0 (back) to d1 (front).
// faces: bit0 front, bit1 back, bit2 intrados (inside), bit3 extrados (outside).
// Each voussoir gets its own tone.
internal void GA(ArchRing)(RenProc *b, const GA(Frame) *f, const GA(Arch) *a, float thick, float d0, float d1, int segs, int faces, float toneVar, float u0, float u1)
{
	float base[3] = {b->col[0], b->col[1], b->col[2]};
	for (int i = 0; i < segs; i++)
	{
		const float ua = u0 + (u1 - u0) * (float)i / (float)segs, ub = u0 + (u1 - u0) * (float)(i + 1) / (float)segs;
		float sa, ta, sb, tb, sao, tao, sbo, tbo;
		const float k = 1.0f + (RenProc_Rand(b) - 0.5f) * 2.0f * toneVar;
		RenVec3 in;
		GA(ArchPt)(a, 0.0f, ua, &sa, &ta);
		GA(ArchPt)(a, 0.0f, ub, &sb, &tb);
		GA(ArchPt)(a, thick, ua, &sao, &tao);
		GA(ArchPt)(a, thick, ub, &sbo, &tbo);
		RenProc_Color(b, RenClamp(base[0] * k, 0, 1), RenClamp(base[1] * k, 0, 1), RenClamp(base[2] * k, 0, 1));
		in = RenV3Sub(GA(FP)(f, a->cs, a->ct, 0), GA(FP)(f, (sa + sb) * 0.5f, (ta + tb) * 0.5f, 0));
		if (faces & 1)
			GA(QuadH)(b, GA(FP)(f, sa, ta, d1), GA(FP)(f, sao, tao, d1), GA(FP)(f, sbo, tbo, d1), GA(FP)(f, sb, tb, d1), f->n);
		if (faces & 2)
			GA(QuadH)(b, GA(FP)(f, sa, ta, d0), GA(FP)(f, sao, tao, d0), GA(FP)(f, sbo, tbo, d0), GA(FP)(f, sb, tb, d0), RenV3Scale(f->n, -1.0f));
		if (faces & 4)
			GA(QuadH)(b, GA(FP)(f, sa, ta, d0), GA(FP)(f, sa, ta, d1), GA(FP)(f, sb, tb, d1), GA(FP)(f, sb, tb, d0), in);
		if (faces & 8)
			GA(QuadH)(b, GA(FP)(f, sao, tao, d0), GA(FP)(f, sao, tao, d1), GA(FP)(f, sbo, tbo, d1), GA(FP)(f, sbo, tbo, d0), RenV3Scale(in, -1.0f));
	}
	RenProc_Color(b, base[0], base[1], base[2]);
}

// Solid wall with an arched opening that goes down to t0. The front face is the
// frame plane, the body goes back to d = -depth. The opening may stick out of
// [s0, s1] (it is clipped): that makes the half arches of an arcade.
// faces: bit0 front, bit1 back, bit2 intrados, bit3 top, bit4 side s0, bit5 side s1.
internal void GA(ArchWall)(RenProc *b, const GA(Frame) *f, float s0, float t0, float s1, float t1, const GA(Arch) *a, float depth, int segs, int faces, unsigned inHex)
{
	const float base[3] = {b->col[0], b->col[1], b->col[2]};
	const float jl = a->cs - a->r, jr = a->cs + a->r;
	const RenVec3 back = RenV3Scale(f->n, -1.0f);
	for (int side = 0; side < 2; side++) // piers left / right of the opening
	{
		const float a0 = side ? RenClamp(jr, s0, s1) : s0, a1 = side ? s1 : RenClamp(jl, s0, s1);
		if (a1 - a0 < 1e-5f)
		{
			continue;
		}
		if (faces & 1)
			GA(QuadH)(b, GA(FP)(f, a0, t0, 0), GA(FP)(f, a1, t0, 0), GA(FP)(f, a1, t1, 0), GA(FP)(f, a0, t1, 0), f->n);
		if (faces & 2)
			GA(QuadH)(b, GA(FP)(f, a0, t0, -depth), GA(FP)(f, a1, t0, -depth), GA(FP)(f, a1, t1, -depth), GA(FP)(f, a0, t1, -depth), back);
	}
	for (int i = 0; i < segs; i++)
	{
		float sa, ta, sb, tb;
		GA(ArchPt)(a, 0.0f, (float)i / (float)segs, &sa, &ta);
		GA(ArchPt)(a, 0.0f, (float)(i + 1) / (float)segs, &sb, &tb);
		if ((sa > s1 && sb > s1) || (sa < s0 && sb < s0))
		{
			continue;
		}
		// clip to the wall: move the point along the segment
		if (sa > s1)
			ta = tb + (ta - tb) * (s1 - sb) / (sa - sb), sa = s1;
		if (sb < s0)
			tb = ta + (tb - ta) * (s0 - sa) / (sb - sa), sb = s0;
		RenProc_Color(b, base[0], base[1], base[2]);
		if (faces & 1)
			GA(QuadH)(b, GA(FP)(f, sa, ta, 0), GA(FP)(f, sb, tb, 0), GA(FP)(f, sb, t1, 0), GA(FP)(f, sa, t1, 0), f->n);
		if (faces & 2)
			GA(QuadH)(b, GA(FP)(f, sa, ta, -depth), GA(FP)(f, sb, tb, -depth), GA(FP)(f, sb, t1, -depth), GA(FP)(f, sa, t1, -depth), back);
		if (faces & 4)
		{
			GA(HexK)(b, inHex, 0.92f + 0.16f * (float)((i * 7) % 5) / 4.0f);
			GA(QuadH)(b, GA(FP)(f, sa, ta, -depth), GA(FP)(f, sa, ta, 0), GA(FP)(f, sb, tb, 0), GA(FP)(f, sb, tb, -depth),
			          RenV3Sub(GA(FP)(f, a->cs, a->ct - a->r, 0), GA(FP)(f, (sa + sb) * 0.5f, (ta + tb) * 0.5f, 0)));
		}
	}
	if (faces & 4) // jambs
	{
		GA(HexK)(b, inHex, 1.0f);
		if (jl > s0 && jl < s1 && a->ct > t0)
			GA(QuadH)(b, GA(FP)(f, jl, t0, -depth), GA(FP)(f, jl, t0, 0), GA(FP)(f, jl, a->ct, 0), GA(FP)(f, jl, a->ct, -depth), f->u);
		if (jr > s0 && jr < s1 && a->ct > t0)
			GA(QuadH)(b, GA(FP)(f, jr, t0, -depth), GA(FP)(f, jr, t0, 0), GA(FP)(f, jr, a->ct, 0), GA(FP)(f, jr, a->ct, -depth), RenV3Scale(f->u, -1.0f));
	}
	RenProc_Color(b, base[0], base[1], base[2]);
	if (faces & 8)
		GA(QuadH)(b, GA(FP)(f, s0, t1, 0), GA(FP)(f, s1, t1, 0), GA(FP)(f, s1, t1, -depth), GA(FP)(f, s0, t1, -depth), f->v);
	if (faces & 16)
		GA(QuadH)(b, GA(FP)(f, s0, t0, 0), GA(FP)(f, s0, t1, 0), GA(FP)(f, s0, t1, -depth), GA(FP)(f, s0, t0, -depth), RenV3Scale(f->u, -1.0f));
	if (faces & 32)
		GA(QuadH)(b, GA(FP)(f, s1, t0, 0), GA(FP)(f, s1, t1, 0), GA(FP)(f, s1, t1, -depth), GA(FP)(f, s1, t0, -depth), f->u);
}

// ------------------------------------------------------------ stone tiling
typedef struct
{
	unsigned a, b, c; // stone tones: main (~65%), second (~25%), accent (~10%)
	unsigned mortar;
} GA(Pal);

typedef struct
{
	const GA(Arch) *arch[4]; // openings where no block is laid
	int n;
	float margin;
} GA(Holes);

internal int GA(InHole)(const GA(Holes) *h, float s, float t)
{
	for (int i = 0; h != NULL && i < h->n; i++)
	{
		const GA(Arch) *a = h->arch[i];
		if (fabsf(s - a->cs) < a->r + h->margin && (t < a->ct || t < GA(ArchTop)(a, h->margin, s)))
		{
			return 1;
		}
	}
	return 0;
}

internal void GA(PickStone)(RenProc *b, const GA(Pal) *pal, float toneVar)
{
	const float r = RenProc_Rand(b), k = 1.0f + (RenProc_Rand(b) - 0.5f) * 2.0f * toneVar;
	GA(HexK)(b, r < 0.65f ? pal->a : (r < 0.90f ? pal->b : pal->c), k);
}

// Lays blocks on a surface given by `map`, in running bond, each one a raised
// tile with a chamfer (lod 0) or a flat tile (lod 1). Nothing at lod 2: the
// caller paints the body with the stone colour instead of the mortar colour.
// jitter: 0 = regular ashlar, 0.5 = rubble (joints wander, course heights vary).
internal void GA(Tiles)(RenProc *b, GA(MapFn) map, void *user, float s0, float t0, float s1, float t1, int rows, int cols, const GA(Pal) *pal, float relief, float gap, float jitter,
                        const GA(Holes) *holes, int lod)
{
	float rowT[66];
	if (lod >= 2 || rows < 1 || cols < 1)
	{
		return;
	}
	if (rows > 64)
		rows = 64;
	if (cols > 64)
		cols = 64;
	for (int r = 0; r <= rows; r++)
	{
		rowT[r] = t0 + (t1 - t0) * ((float)r + ((r > 0 && r < rows) ? (RenProc_Rand(b) - 0.5f) * jitter * 0.6f : 0.0f)) / (float)rows;
	}
	for (int r = 0; r < rows; r++)
	{
		const float ta = rowT[r] + gap * 0.5f, tb = rowT[r + 1] - gap * 0.5f;
		const float off = (r & 1) ? 0.5f : 0.0f;
		float prev = s0;
		for (int k = 1; k <= cols + 1; k++)
		{
			float edge = s0 + (s1 - s0) * ((float)k - off + (RenProc_Rand(b) - 0.5f) * jitter) / (float)cols;
			float sa, sb;
			if (jitter >= 0.3f && k <= cols && RenProc_Rand(b) < 0.22f)
			{
				continue; // rubble: this joint is missing, the stone is a long one
			}
			RenVec3 p[4], q[4], hint;
			float fa[3], dark[3];
			if (k == cols + 1 || edge > s1 - (s1 - s0) * 0.25f / (float)cols)
			{
				edge = s1;
			}
			sa = prev + gap * 0.5f, sb = edge - gap * 0.5f;
			prev = edge;
			if (sb - sa < gap)
			{
				if (edge >= s1)
					break;
				continue;
			}
			if (holes != NULL && (GA(InHole)(holes, sa, ta) || GA(InHole)(holes, sb, ta) || GA(InHole)(holes, sa, tb) || GA(InHole)(holes, sb, tb) || GA(InHole)(holes, (sa + sb) * 0.5f, ta)))
			{
				if (edge >= s1)
					break;
				continue;
			}
			GA(PickStone)(b, pal, 0.09f + jitter * 0.12f);
			fa[0] = b->col[0], fa[1] = b->col[1], fa[2] = b->col[2];
			hint = RenV3Sub(map((sa + sb) * 0.5f, (ta + tb) * 0.5f, 1.0f, user), map((sa + sb) * 0.5f, (ta + tb) * 0.5f, 0.0f, user));
			if (lod == 0)
			{
				const float in = fminf(relief * (jitter >= 0.3f ? 1.5f : 1.0f), fminf(sb - sa, tb - ta) * 0.3f);
				const float ss[4] = {sa, sb, sb, sa}, tt[4] = {ta, ta, tb, tb};
				const float si[4] = {sa + in, sb - in, sb - in, sa + in}, ti[4] = {ta + in, ta + in, tb - in, tb - in};
				const float cj = (jitter >= 0.3f) ? in * 0.9f : 0.0f;
				for (int i = 0; i < 4; i++)
				{
					p[i] = map(ss[i], tt[i], 0.0f, user);
					q[i] = map(si[i] + (RenProc_Rand(b) - 0.5f) * cj, ti[i] + (RenProc_Rand(b) - 0.5f) * cj, relief, user);
				}
				GA(QuadH)(b, q[0], q[1], q[2], q[3], hint);
				// chamfer: darker towards the joint, a little lighter on the top edge
				for (int i = 0; i < 4; i++)
				{
					const int j = (i + 1) % 4;
					const float kk = (i == 2) ? 1.07f : (i == 0 ? 0.80f : 0.91f);
					const int base = b->vc;
					RenVec3 n = RenV3Cross(RenV3Sub(p[j], p[i]), RenV3Sub(q[i], p[i]));
					const int flip = RenV3Dot(n, hint) < 0.0f;
					n = RenV3Norm(flip ? RenV3Scale(n, -1.0f) : n);
					dark[0] = fa[0] * kk * 0.90f, dark[1] = fa[1] * kk * 0.90f, dark[2] = fa[2] * kk * 0.90f;
					RenProc_Color(b, dark[0], dark[1], dark[2]);
					RenProc_Vert(b, p[i], n, 0, 0);
					RenProc_Vert(b, p[j], n, 1, 0);
					RenProc_Color(b, RenClamp(fa[0] * kk, 0, 1), RenClamp(fa[1] * kk, 0, 1), RenClamp(fa[2] * kk, 0, 1));
					RenProc_Vert(b, q[j], n, 1, 1);
					RenProc_Vert(b, q[i], n, 0, 1);
					if (flip)
						RenProc_Quad(b, base, base + 3, base + 2, base + 1);
					else
						RenProc_Quad(b, base, base + 1, base + 2, base + 3);
				}
				RenProc_Color(b, fa[0], fa[1], fa[2]);
			}
			else
			{
				GA(QuadH)(b, map(sa, ta, relief * 0.6f, user), map(sb, ta, relief * 0.6f, user), map(sb, tb, relief * 0.6f, user), map(sa, tb, relief * 0.6f, user), hint);
			}
			if (edge >= s1)
			{
				break;
			}
		}
	}
}

// colour of a masonry body: mortar when blocks will be laid over it, stone when not
internal void GA(BodyCol)(RenProc *b, const GA(Pal) *pal, int lod)
{
	if (lod >= 2)
		GA(HexMix)(b, pal->a, pal->mortar, 0.18f, 1.0f);
	else
		GA(HexK)(b, pal->mortar, 1.0f);
}

// Masonry box: body plus blocks on the chosen faces.
// faces: bit0 front(+Z) bit1 back bit2 right(+X) bit3 left bit4 top. rowH / brickW in reference units.
// The body always has its 4 sides and top (no bottom).
internal void GA(BrickBox)(RenProc *b, float x0, float y0, float z0, float x1, float y1, float z1, float rowH, float brickW, const GA(Pal) *pal, float relief, float jitter, int faces, int lod)
{
	const float lodK = (lod == 1) ? 1.6f : 1.0f; // fewer, larger blocks at lod 1
	GA(BodyCol)(b, pal, lod);
	GA(Box)(b, x0, y0, z0, x1, y1, z1, 4);
	for (int fc = 0; fc < 5; fc++)
	{
		float w, h;
		GA(Frame) f;
		int rows, cols;
		if (!(faces & (1 << fc)))
		{
			continue;
		}
		f = GA(BoxFace)(fc, x0, y0, z0, x1, y1, z1, &w, &h);
		rows = (int)(h / (rowH * lodK) + 0.5f);
		cols = (int)(w / (brickW * lodK) + 0.5f);
		GA(Tiles)(b, GA(MapFrame), &f, 0, 0, w, h, rows < 1 ? 1 : rows, cols < 1 ? 1 : cols, pal, relief, relief * 0.5f, jitter, NULL, lod >= 2 ? 2 : 0);
	}
}

// --------------------------------------------------------------- roofing
typedef struct
{
	unsigned a, b;  // shingle tones
	unsigned under; // underside / edge colour
	float lift;     // how much the lower edge of each shingle stands up
	float thick;    // thickness of the roof slab
	float var;      // tone variation between shingles
} GA(Roof);

// One roof plane with shingles. e0-e1 is the eave edge, r0-r1 the ridge edge
// (r0 == r1 makes a triangle: hips, pyramids). rows/cols at lod 0.
internal void GA(RoofSlope)(RenProc *b, RenVec3 e0, RenVec3 e1, RenVec3 r0, RenVec3 r1, int rows, int cols, const GA(Roof) *ro, int lod)
{
	RenVec3 n = RenV3Cross(RenV3Sub(e1, e0), RenV3Sub(RenV3Lerp(r0, r1, 0.5f), e0));
	const float eaveLen = RenV3Len(RenV3Sub(e1, e0));
	RenVec3 dn;
	if (n.y < 0.0f)
	{
		n = RenV3Scale(n, -1.0f);
	}
	n = RenV3Norm(n);
	dn = RenV3Scale(n, -ro->thick);
	if (lod == 1)
		rows = (rows * 2 + 2) / 3, cols = (cols * 2 + 2) / 3;
	if (lod >= 2)
		rows = (rows + 3) / 4, cols = (cols + 3) / 4;
	if (rows < 1)
		rows = 1;
	if (cols < 1)
		cols = 1;
	// slab: underside and edges
	GA(HexK)(b, ro->under, 1.0f);
	GA(QuadH)(b, RenV3Add(e0, dn), RenV3Add(e1, dn), RenV3Add(r1, dn), RenV3Add(r0, dn), RenV3Scale(n, -1.0f));
	if (lod < 2)
	{
		const RenVec3 mid = RenV3Scale(RenV3Add(RenV3Add(e0, e1), RenV3Add(r0, r1)), 0.25f);
		const RenVec3 c[4] = {e0, e1, r1, r0};
		for (int i = 0; i < 4; i++)
		{
			const RenVec3 p = c[i], q = c[(i + 1) % 4];
			if (RenV3Len(RenV3Sub(q, p)) < 1e-5f || i == 2)
			{
				continue; // the ridge edge is covered by the other slope
			}
			GA(HexK)(b, ro->under, i == 0 ? 0.8f : 1.1f);
			GA(QuadH)(b, RenV3Add(p, RenV3Scale(n, ro->lift)), RenV3Add(q, RenV3Scale(n, ro->lift)), RenV3Add(q, dn), RenV3Add(p, dn), RenV3Sub(RenV3Lerp(p, q, 0.5f), mid));
		}
	}
	// underlay seen through the joints
	GA(HexK)(b, ro->a, 0.55f);
	GA(QuadH)(b, e0, e1, r1, r0, n);
	for (int r = 0; r < rows; r++)
	{
		const float fa = (float)r / (float)rows, fb = fminf(1.0f, ((float)r + 1.12f) / (float)rows);
		const RenVec3 la = RenV3Lerp(e0, r0, fa), ra = RenV3Lerp(e1, r1, fa), lb = RenV3Lerp(e0, r0, fb), rb = RenV3Lerp(e1, r1, fb);
		const float wr = RenV3Len(RenV3Sub(ra, la)) / (eaveLen > 1e-6f ? eaveLen : 1.0f);
		int nc = (int)((float)cols * wr + 0.5f);
		float prev = 0.0f;
		const RenVec3 up = RenV3Scale(n, ro->lift);
		if (nc < 1)
			nc = 1;
		for (int k = 1; k <= nc + 1; k++)
		{
			float u1 = ((float)k - ((r & 1) ? 0.5f : 0.0f) + (RenProc_Rand(b) - 0.5f) * 0.25f) / (float)nc;
			const float kk = 1.0f + (RenProc_Rand(b) - 0.5f) * 2.0f * ro->var;
			const unsigned hex = (RenProc_Rand(b) < 0.72f) ? ro->a : ro->b;
			int base;
			if (k == nc + 1 || u1 > 1.0f - 0.2f / (float)nc)
				u1 = 1.0f;
			if (u1 - prev > 1e-4f)
			{
				const float g = (lod == 0) ? 0.035f * (u1 - prev) : 0.0f;
				const RenVec3 p0 = RenV3Add(RenV3Lerp(la, ra, prev + g), up), p1 = RenV3Add(RenV3Lerp(la, ra, u1 - g), up);
				const RenVec3 p2 = RenV3Lerp(lb, rb, u1 - g), p3 = RenV3Lerp(lb, rb, prev + g);
				RenVec3 tn = RenV3Cross(RenV3Sub(p1, p0), RenV3Sub(p3, p0));
				const int flip = RenV3Dot(tn, n) < 0.0f;
				tn = RenV3Norm(flip ? RenV3Scale(tn, -1.0f) : tn);
				base = b->vc;
				GA(HexK)(b, hex, kk * 1.06f);
				RenProc_Vert(b, p0, tn, 0, 0);
				RenProc_Vert(b, p1, tn, 1, 0);
				GA(HexK)(b, hex, kk * 0.70f);
				RenProc_Vert(b, p2, tn, 1, 1);
				RenProc_Vert(b, p3, tn, 0, 1);
				if (flip)
					RenProc_Quad(b, base, base + 3, base + 2, base + 1);
				else
					RenProc_Quad(b, base, base + 1, base + 2, base + 3);
			}
			prev = u1;
			if (u1 >= 1.0f)
			{
				break;
			}
		}
	}
}

// Pyramid / hipped spire on a rectangle: 4 triangular slopes meeting at the apex.
internal void GA(PyramidRoof)(RenProc *b, float x0, float z0, float x1, float z1, float y0, float ax, float ay, float az, int rows, int cols, const GA(Roof) *ro, int lod)
{
	const RenVec3 c[4] = {RenV3(x0, y0, z1), RenV3(x1, y0, z1), RenV3(x1, y0, z0), RenV3(x0, y0, z0)};
	const RenVec3 apex = RenV3(ax, ay, az);
	for (int i = 0; i < 4; i++)
	{
		GA(RoofSlope)(b, c[i], c[(i + 1) % 4], apex, apex, rows, cols, ro, lod);
	}
}

// Gable roof with the ridge along X (alongX = 1) or along Z, centred on (cx, cz).
// halfSpan = eave to ridge distance in plan, halfLen = half ridge length (with overhang).
internal void GA(GableRoof)(RenProc *b, float cx, float cz, float yEave, float yRidge, float halfSpan, float halfLen, int alongX, int rows, int cols, const GA(Roof) *ro, int lod)
{
	for (int s = -1; s <= 1; s += 2)
	{
		RenVec3 e0, e1, r0, r1;
		if (alongX)
		{
			e0 = RenV3(cx - halfLen, yEave, cz + (float)s * halfSpan), e1 = RenV3(cx + halfLen, yEave, cz + (float)s * halfSpan);
			r0 = RenV3(cx - halfLen, yRidge, cz), r1 = RenV3(cx + halfLen, yRidge, cz);
		}
		else
		{
			e0 = RenV3(cx + (float)s * halfSpan, yEave, cz - halfLen), e1 = RenV3(cx + (float)s * halfSpan, yEave, cz + halfLen);
			r0 = RenV3(cx, yRidge, cz - halfLen), r1 = RenV3(cx, yRidge, cz + halfLen);
		}
		GA(RoofSlope)(b, e0, e1, r0, r1, rows, cols, ro, lod);
	}
}

// ------------------------------------------------------- joinery on a wall
// Timber lying on a wall face, from (s0,t0) to (s1,t1), half width w, standing `proud` off the wall.
internal void GA(FBeam)(RenProc *b, const GA(Frame) *f, float s0, float t0, float s1, float t1, float w, float proud)
{
	const RenVec3 p0 = GA(FP)(f, s0, t0, proud * 0.5f), p1 = GA(FP)(f, s1, t1, proud * 0.5f);
	const RenVec3 ax = RenV3Sub(p1, p0);
	const RenVec3 side = RenV3Norm(RenV3Cross(f->n, ax));
	GA(OBox)(b, RenV3Lerp(p0, p1, 0.5f), RenV3Scale(side, w), RenV3Scale(f->n, proud * 0.5f), RenV3Scale(ax, 0.5f), 4);
}
internal void GA(FRect)(RenProc *b, const GA(Frame) *f, float s0, float t0, float s1, float t1, float d)
{
	GA(QuadH)(b, GA(FP)(f, s0, t0, d), GA(FP)(f, s1, t0, d), GA(FP)(f, s1, t1, d), GA(FP)(f, s0, t1, d), f->n);
}
// box standing on a wall face: s/t rectangle, from depth d0 to d1
internal void GA(FBox)(RenProc *b, const GA(Frame) *f, float s0, float t0, float s1, float t1, float d0, float d1)
{
	GA(OBox)(b, GA(FP)(f, (s0 + s1) * 0.5f, (t0 + t1) * 0.5f, (d0 + d1) * 0.5f), RenV3Scale(f->u, (s1 - s0) * 0.5f), RenV3Scale(f->v, (t1 - t0) * 0.5f), RenV3Scale(f->n, (d1 - d0) * 0.5f), 16);
}

typedef struct
{
	unsigned frame, glass, shutter; // shutter = 0: none
	int nx, ny;                     // panes
	float proud;
	int sill;   // 1 = sill board, 2 = flower box
	int arched; // 1 = round top (stone surround)
} GA(Win);

internal void GA(Window)(RenProc *b, const GA(Frame) *f, float cs, float ct, float w, float h, const GA(Win) *o, int lod)
{
	const float fw = fminf(w, h) * 0.10f + 0.002f, pr = o->proud;
	const float s0 = cs - w * 0.5f, s1 = cs + w * 0.5f, t0 = ct - h * 0.5f, t1 = ct + h * 0.5f;
	GA(HexK)(b, o->glass, 1.0f);
	GA(FRect)(b, f, s0, t0, s1, t1, pr * 0.25f);
	if (o->arched)
	{
		const GA(Arch) a = {cs, t1, w * 0.5f, 0.0f, 1.0f};
		const GA(Arch) fill = {cs, t1, 0.0001f, 0.0f, 1.0f};
		const int segs = lod == 0 ? 8 : 4;
		GA(ArchRing)(b, f, &fill, w * 0.5f, 0, pr * 0.25f, segs, 1, 0.0f, 0.0f, 1.0f);
		GA(HexK)(b, o->frame, 1.0f);
		GA(ArchRing)(b, f, &a, fw * 1.3f, 0, pr, segs, 1 | 4 | 8, 0.05f, 0.0f, 1.0f);
	}
	if (lod >= 2)
	{
		return;
	}
	GA(HexK)(b, o->frame, 1.0f);
	GA(FBeam)(b, f, s0 - fw, t0, s0 - fw, t1, fw, pr);
	GA(FBeam)(b, f, s1 + fw, t0, s1 + fw, t1, fw, pr);
	if (!o->arched)
		GA(FBeam)(b, f, s0 - fw * 2, t1 + fw, s1 + fw * 2, t1 + fw, fw, pr);
	GA(FBeam)(b, f, s0 - fw * 2, t0 - fw, s1 + fw * 2, t0 - fw, fw, pr * (o->sill ? 1.6f : 1.0f));
	if (lod == 0)
	{
		GA(HexK)(b, o->frame, 0.9f);
		for (int i = 1; i < o->nx; i++)
		{
			const float s = s0 + w * (float)i / (float)o->nx;
			GA(FBeam)(b, f, s, t0, s, t1, fw * 0.45f, pr * 0.6f);
		}
		for (int i = 1; i < o->ny; i++)
		{
			const float t = t0 + h * (float)i / (float)o->ny;
			GA(FBeam)(b, f, s0, t, s1, t, fw * 0.45f, pr * 0.6f);
		}
	}
	if (o->shutter)
	{
		for (int sd = -1; sd <= 1; sd += 2)
		{
			const float a0 = sd < 0 ? s0 - fw * 2 - w * 0.5f : s1 + fw * 2, a1 = a0 + w * 0.5f;
			GA(HexK)(b, o->shutter, 1.0f);
			GA(FBox)(b, f, a0, t0, a1, t1, 0, pr * 0.8f);
			if (lod == 0)
			{
				GA(HexK)(b, o->shutter, 0.78f);
				for (int i = 0; i < 4; i++)
				{
					const float t = t0 + h * ((float)i + 0.5f) / 4.0f;
					GA(FBox)(b, f, a0 + fw * 0.5f, t - h * 0.03f, a1 - fw * 0.5f, t + h * 0.03f, 0, pr);
				}
			}
		}
	}
	if (o->sill == 2)
	{
		const float bh = h * 0.22f;
		GA(HexK)(b, 0x6b4a32, 1.0f);
		GA(FBox)(b, f, s0 - fw, t0 - fw * 2 - bh, s1 + fw, t0 - fw * 2, 0, pr * 3.5f);
		if (lod == 0)
		{
			for (int i = 0; i < 5; i++)
			{
				const float s = s0 + w * ((float)i + 0.5f) / 5.0f;
				const RenVec3 p = GA(FP)(f, s, t0 - fw * 1.2f, pr * 2.0f);
				GA(HexK)(b, (i & 1) ? 0xc83c3c : 0x4f8a3a, 1.0f);
				RenProc_Blob(b, p, RenV3(w * 0.13f, h * 0.10f, w * 0.13f), 3, 5, 0.0f, 1.0f, 0u);
			}
		}
	}
}

// Planked door with a frame; arched = round top.
internal void GA(Door)(RenProc *b, const GA(Frame) *f, float cs, float t0, float w, float h, unsigned wood, unsigned frame, float proud, int arched, int lod)
{
	const float s0 = cs - w * 0.5f, s1 = cs + w * 0.5f, t1 = t0 + h;
	const int planks = (lod == 0) ? 5 : (lod == 1 ? 3 : 1);
	const float fw = w * 0.09f;
	for (int i = 0; i < planks; i++)
	{
		const float a0 = s0 + w * (float)i / (float)planks, a1 = s0 + w * (float)(i + 1) / (float)planks;
		GA(HexK)(b, wood, 0.9f + 0.2f * (float)((i * 3) % 4) / 3.0f);
		GA(FRect)(b, f, a0 + w * 0.006f, t0, a1 - w * 0.006f, t1, proud * 0.3f);
	}
	if (arched)
	{
		const GA(Arch) fill = {cs, t1, 0.0001f, 0.0f, 1.0f}, a = {cs, t1, w * 0.5f, 0.0f, 1.0f};
		GA(HexK)(b, wood, 0.95f);
		GA(ArchRing)(b, f, &fill, w * 0.5f, 0, proud * 0.3f, lod == 0 ? 8 : 4, 1, 0.0f, 0.0f, 1.0f);
		GA(HexK)(b, frame, 1.0f);
		GA(ArchRing)(b, f, &a, fw * 1.6f, 0, proud, lod == 0 ? 8 : 4, 1 | 4 | 8, 0.06f, 0.0f, 1.0f);
	}
	GA(HexK)(b, wood, 0.6f);
	GA(FRect)(b, f, s0, t0, s1, t1, proud * 0.15f);
	GA(HexK)(b, frame, 1.0f);
	GA(FBeam)(b, f, s0 - fw, t0, s0 - fw, t1, fw, proud);
	GA(FBeam)(b, f, s1 + fw, t0, s1 + fw, t1, fw, proud);
	if (!arched)
		GA(FBeam)(b, f, s0 - fw * 2, t1 + fw, s1 + fw * 2, t1 + fw, fw, proud);
	if (lod == 0)
	{
		GA(HexK)(b, 0x33302c, 1.0f);
		GA(FBox)(b, f, s0, t0 + h * 0.25f, s1, t0 + h * 0.29f, 0, proud * 0.6f);
		GA(FBox)(b, f, s0, t0 + h * 0.72f, s1, t0 + h * 0.76f, 0, proud * 0.6f);
	}
}

// Row of merlons along X or Z. first/last merlon centres at a0/a1.
internal void GA(Merlons)(RenProc *b, float a0, float a1, int count, float fixed, float halfAlong, float halfAcross, float y0, float y1, int alongX, const GA(Pal) *pal, int lod)
{
	for (int i = 0; i < count; i++)
	{
		const float a = count > 1 ? a0 + (a1 - a0) * (float)i / (float)(count - 1) : (a0 + a1) * 0.5f;
		GA(PickStone)(b, pal, 0.06f);
		if (alongX)
			GA(StoneBox)(b, a - halfAlong, y0, fixed - halfAcross, a + halfAlong, y1, fixed + halfAcross, halfAcross * 0.3f, 4, lod);
		else
			GA(StoneBox)(b, fixed - halfAcross, y0, a - halfAlong, fixed + halfAcross, y1, a + halfAlong, halfAcross * 0.3f, 4, lod);
	}
}

// Small turned baluster / post (lathe), base at (x, y, z).
internal void GA(Baluster)(RenProc *b, float x, float y, float z, float h, float r, int sides)
{
	const float prof[] = {r * 0.9f, 0.0f, r * 0.9f, h * 0.10f, r * 0.55f, h * 0.16f, r * 1.0f, h * 0.38f, r * 0.5f, h * 0.78f, r * 0.9f, h * 0.88f, r * 0.9f, h};
	const RenMat4 saved = GA(Push)(b, RenM4Translate(RenV3(x, y, z)));
	RenProc_Lathe(b, prof, 7, sides);
	b->xf = saved;
}

// Convex stone in plan (flagstone): top fan, chamfer, sides. xz = n pairs.
internal void GA(PolyStone)(RenProc *b, const float *xz, int n, float y0, float y1, float bev, int lod)
{
	float cx = 0, cz = 0;
	const float col[3] = {b->col[0], b->col[1], b->col[2]};
	for (int i = 0; i < n; i++)
		cx += xz[i * 2] / (float)n, cz += xz[i * 2 + 1] / (float)n;
	for (int i = 0; i < n; i++)
	{
		const int j = (i + 1) % n;
		const float ax = xz[i * 2], az = xz[i * 2 + 1], bx = xz[j * 2], bz = xz[j * 2 + 1];
		const float k = (lod == 0) ? 0.86f : 1.0f; // inset of the top face
		const RenVec3 ta = RenV3(cx + (ax - cx) * k, y1, cz + (az - cz) * k), tb = RenV3(cx + (bx - cx) * k, y1, cz + (bz - cz) * k);
		const RenVec3 out = RenV3((ax + bx) * 0.5f - cx, 0, (az + bz) * 0.5f - cz);
		const float yb = (lod == 0) ? y1 - bev : y1;
		RenProc_Color(b, col[0], col[1], col[2]);
		GA(TriH)(b, RenV3(cx, y1, cz), ta, tb, RenV3(0, 1, 0));
		if (lod == 0)
		{
			RenProc_Color(b, col[0] * 0.86f, col[1] * 0.86f, col[2] * 0.86f);
			GA(QuadH)(b, ta, tb, RenV3(bx, yb, bz), RenV3(ax, yb, az), RenV3(out.x, 0.5f, out.z));
		}
		RenProc_Color(b, col[0] * 0.66f, col[1] * 0.66f, col[2] * 0.66f);
		GA(QuadH)(b, RenV3(ax, yb, az), RenV3(bx, yb, bz), RenV3(bx, y0, bz), RenV3(ax, y0, az), out);
	}
	RenProc_Color(b, col[0], col[1], col[2]);
}

// ============================================================== geradores

// ---- mureta: muro baixo de pedra bruta com capa de lajes musgosas ----------
REN_PROC_GEN(gen_mureta, "16_mureta.glb", 1.2)
{
	const float S = 2.4f;
	const GA(Pal) pal = {0x756a5c, 0x596069, 0x988b78, 0x3a3027};
	const float capX[6] = {-0.462f, -0.252f, -0.104f, 0.098f, 0.238f, 0.464f};
	const float capTop[5] = {0.446f, 0.452f, 0.468f, 0.474f, 0.500f};
	GA(Weather) w;
	b->xf = RenM4Scale(RenV3(S, S, S));
	GA(WeatherOn)(b, &w, seed, S, 0.16f, 0x47501c, 0.80f, 0.36f, 0.09f);
	GA(Gain)(&w, 0.93f, 0.90f, 0.93f);
	GA(BrickBox)(b, -0.450f, 0.0f, -0.110f, 0.450f, 0.425f, 0.110f, 0.071f, 0.085f, &pal, 0.014f, 0.5f, 15, lod);
	// footing: a course of larger stones that sticks out a little
	GA(BrickBox)(b, -0.458f, 0.0f, -0.120f, 0.458f, 0.038f, 0.120f, 0.038f, 0.13f, &pal, 0.008f, 0.4f, 15, lod);
	for (int i = 0; i < 5; i++)
	{
		const float tilt = RenProc_RandRange(b, -0.006f, 0.006f);
		GA(PickStone)(b, &pal, 0.08f);
		GA(Stone)(b, RenV3((capX[i] + capX[i + 1]) * 0.5f, (0.405f + capTop[i]) * 0.5f, RenProc_RandRange(b, -0.004f, 0.004f)), RenV3((capX[i + 1] - capX[i]) * 0.5f - 0.004f, tilt, 0),
		          RenV3(0, (capTop[i] - 0.405f) * 0.5f, 0), RenV3(0, 0, 0.126f), lod >= 2 ? 0.0f : 0.016f, 0);
	}
	b->shade = NULL;
}

// ---- pavimento: placa de calçamento irregular com moldura de paralelepípedos
REN_PROC_GEN(gen_pavimento, "17_pavimento.glb", 0.32)
{
	const float S = 3.3f;
	const GA(Pal) pal = {0xa29480, 0x8e8d89, 0xb7a68f, 0x45402c};
	const int N = (lod == 0) ? 5 : (lod == 1 ? 4 : 3);
	const int edge = (lod == 0) ? 6 : (lod == 1 ? 5 : 3);
	const float X = 0.449f, Z = 0.469f, bw = 0.092f; // half sizes, border width
	float gx[8][8], gz[8][8];
	GA(Weather) w;
	b->xf = RenM4Scale(RenV3(S, S, S));
	GA(WeatherOn)(b, &w, seed, S, 0.13f, 0x4a5220, 0.16f, 0.0f, 0.0f);
	GA(Gain)(&w, 0.92f, 0.92f, 0.94f);
	GA(HexK)(b, pal.mortar, 1.0f);
	GA(Box)(b, -X, 0.0f, -Z, X, 0.058f, Z, 4);
	// irregular flagstones: jittered grid, every cell becomes a polygon with cut corners
	for (int i = 0; i <= N; i++)
	{
		for (int j = 0; j <= N; j++)
		{
			const float jx = (i > 0 && i < N) ? RenProc_RandRange(b, -0.3f, 0.3f) : 0.0f, jz = (j > 0 && j < N) ? RenProc_RandRange(b, -0.3f, 0.3f) : 0.0f;
			gx[i][j] = -(X - bw) + 2.0f * (X - bw) * ((float)i + jx) / (float)N;
			gz[i][j] = -(Z - bw) + 2.0f * (Z - bw) * ((float)j + jz) / (float)N;
		}
	}
	for (int i = 0; i < N; i++)
	{
		for (int j = 0; j < N; j++)
		{
			const float qx[4] = {gx[i][j], gx[i + 1][j], gx[i + 1][j + 1], gx[i][j + 1]}, qz[4] = {gz[i][j], gz[i + 1][j], gz[i + 1][j + 1], gz[i][j + 1]};
			float poly[16], cx = 0, cz = 0;
			const float top = 0.084f + RenProc_RandRange(b, 0.0f, 0.012f);
			for (int k = 0; k < 4; k++)
			{
				const int p = (k + 3) % 4, n = (k + 1) % 4;
				const float f0 = RenProc_RandRange(b, 0.10f, 0.34f), f1 = RenProc_RandRange(b, 0.10f, 0.34f);
				poly[k * 4 + 0] = qx[k] + (qx[p] - qx[k]) * f0, poly[k * 4 + 1] = qz[k] + (qz[p] - qz[k]) * f0;
				poly[k * 4 + 2] = qx[k] + (qx[n] - qx[k]) * f1, poly[k * 4 + 3] = qz[k] + (qz[n] - qz[k]) * f1;
			}
			for (int k = 0; k < 8; k++)
				cx += poly[k * 2] / 8.0f, cz += poly[k * 2 + 1] / 8.0f;
			for (int k = 0; k < 8; k++) // joint
			{
				const float dx = poly[k * 2] - cx, dz = poly[k * 2 + 1] - cz, l = sqrtf(dx * dx + dz * dz);
				poly[k * 2] -= dx / l * 0.006f, poly[k * 2 + 1] -= dz / l * 0.006f;
			}
			GA(PickStone)(b, &pal, 0.10f);
			GA(PolyStone)(b, poly, 8, 0.045f, top, 0.010f, lod);
		}
	}
	// border of squared setts
	for (int side = 0; side < 4; side++)
	{
		const int alongX = side < 2;
		const float len = alongX ? X : Z - bw; // X sides own the corners
		for (int k = 0; k < edge; k++)
		{
			const float a0 = -len + 2.0f * len * ((float)k + (k > 0 ? RenProc_RandRange(b, -0.15f, 0.15f) : 0.0f)) / (float)edge;
			const float a1 = (k == edge - 1) ? len : -len + 2.0f * len * ((float)k + 1.0f) / (float)edge;
			const float c = ((side & 1) ? 1.0f : -1.0f) * ((alongX ? Z : X) - bw * 0.5f);
			const float top = 0.090f + RenProc_RandRange(b, 0.0f, 0.008f);
			(void)a1;
			GA(PickStone)(b, &pal, 0.08f);
			if (alongX)
				GA(StoneBox)(b, a0 + 0.004f, 0.022f, c - bw * 0.5f + 0.003f, -len + 2.0f * len * ((float)k + 1.0f) / (float)edge - 0.004f, top, c + bw * 0.5f, 0.012f, 4, lod);
			else
				GA(StoneBox)(b, c - bw * 0.5f, 0.02f, a0 + 0.004f, c + bw * 0.5f, top, -len + 2.0f * len * ((float)k + 1.0f) / (float)edge - 0.004f, 0.012f, 4, lod);
		}
	}
	b->shade = NULL;
}

// ---- muralha: trecho de muralha com ameias, cunhais e cachorros -------------
REN_PROC_GEN(gen_muralha, "18_muralha.glb", 6.0)
{
	const float S = 8.9f;
	const GA(Pal) pal = {0xbdb5a8, 0xaaa295, 0xcbc4b9, 0x8a8375};
	const GA(Pal) floorPal = {0x9a958e, 0x878279, 0xaaa59e, 0x4c4840};
	const float z0 = -0.158f, z1 = 0.188f;
	GA(Weather) w;
	b->xf = RenM4Scale(RenV3(S, S, S));
	GA(WeatherOn)(b, &w, seed, S, 0.07f, 0x6a6a3a, 0.12f, 0.0f, 0.06f);
	GA(Gain)(&w, 0.90f, 0.89f, 0.90f);
	GA(BrickBox)(b, -0.440f, 0.0f, z0, 0.440f, 0.520f, z1, 0.030f, 0.064f, &pal, 0.005f, 0.12f, 15, lod);
	GA(BrickBox)(b, -0.448f, 0.0f, z0 - 0.008f, 0.448f, 0.036f, z1 + 0.008f, 0.036f, 0.09f, &pal, 0.005f, 0.1f, 15, lod);
	for (int k = 0; k < 4; k++) // corner piers (quoins) with a plinth
	{
		const float sx = (k & 1) ? 1.0f : -1.0f, sz = (k & 2) ? 1.0f : -1.0f;
		const float xa = sx > 0 ? 0.384f : -0.456f, za = sz > 0 ? z1 - 0.062f : z0 - 0.014f;
		GA(BrickBox)(b, xa, 0.0f, za, xa + 0.072f, 0.520f, za + 0.076f, 0.046f, 0.074f, &pal, 0.006f, 0.05f, 15, lod);
		GA(PickStone)(b, &pal, 0.04f);
		GA(StoneBox)(b, xa - 0.012f, 0.0f, za - 0.012f, xa + 0.084f, 0.072f, za + 0.088f, 0.012f, 4, lod);
	}
	// corbel table and cornice
	if (lod < 2)
	{
		const int n = (lod == 0) ? 10 : 6;
		for (int i = 0; i < n; i++)
		{
			const float x = -0.36f + 0.72f * (float)i / (float)(n - 1);
			GA(PickStone)(b, &pal, 0.05f);
			GA(Box)(b, x - 0.012f, 0.470f, z1, x + 0.012f, 0.520f, z1 + 0.022f, 4 | 16);
			GA(Box)(b, x - 0.012f, 0.470f, z0 - 0.022f, x + 0.012f, 0.520f, z0, 4 | 32);
		}
	}
	GA(BrickBox)(b, -0.464f, 0.518f, z0 - 0.028f, 0.464f, 0.556f, z1 + 0.028f, 0.038f, 0.13f, &pal, 0.005f, 0.2f, 15, lod);
	// wall walk
	GA(BrickBox)(b, -0.452f, 0.556f, z0 - 0.020f, 0.452f, 0.600f, z1 + 0.020f, 0.044f, 0.07f, &floorPal, 0.004f, 0.1f, 16, lod);
	// parapets and merlons
	GA(BrickBox)(b, -0.458f, 0.556f, z1 - 0.012f, 0.458f, 0.636f, z1 + 0.024f, 0.040f, 0.07f, &pal, 0.004f, 0.1f, 1 | 2 | 16, lod);
	GA(BrickBox)(b, -0.458f, 0.556f, z0 - 0.024f, 0.458f, 0.636f, z0 + 0.012f, 0.040f, 0.07f, &pal, 0.004f, 0.1f, 1 | 2 | 16, lod);
	GA(BrickBox)(b, -0.458f, 0.556f, z0 + 0.012f, -0.422f, 0.626f, z1 - 0.012f, 0.035f, 0.07f, &pal, 0.004f, 0.1f, 4 | 8 | 16, lod);
	GA(BrickBox)(b, 0.422f, 0.556f, z0 + 0.012f, 0.458f, 0.626f, z1 - 0.012f, 0.035f, 0.07f, &pal, 0.004f, 0.1f, 4 | 8 | 16, lod);
	GA(Merlons)(b, -0.422f, 0.422f, 7, z1 + 0.006f, 0.036f, 0.020f, 0.630f, 0.692f, 1, &pal, lod);
	GA(Merlons)(b, -0.422f, 0.422f, 7, z0 - 0.006f, 0.036f, 0.020f, 0.630f, 0.692f, 1, &pal, lod);
	b->shade = NULL;
}

// ---- ponte: ponte de pedra de um arco, com talha-mares nos cantos -----------
REN_PROC_GEN(gen_ponte, "19_ponte.glb", 3.5)
{
	const float S = 8.6f;
	const GA(Pal) pal = {0x8f8c86, 0x7a7670, 0xa29f98, 0x5a5751};
	const GA(Pal) vous = {0xa5a29c, 0x9a9791, 0xb0ada7, 0x77746e};
	const float zf = 0.205f, deck = 0.362f;
	const GA(Arch) arch = {0.445f, 0.0f, 0.295f, 0.0f, 0.985f};
	const GA(Holes) holes = {{&arch}, 1, 0.012f};
	const int segs = (lod == 0) ? 18 : (lod == 1 ? 12 : 8);
	GA(Weather) w;
	b->xf = RenM4Scale(RenV3(S, S, S));
	GA(WeatherOn)(b, &w, seed, S, 0.08f, 0x4a4d2a, 0.10f, 0.0f, 0.10f);
	GA(Gain)(&w, 0.84f, 0.84f, 0.83f);
	for (int side = 0; side < 2; side++)
	{
		const GA(Frame) f = side ? GA(MkFrame)(RenV3(0.46f, 0, -zf), RenV3(-1, 0, 0), RenV3(0, 1, 0)) : GA(MkFrame)(RenV3(-0.46f, 0, zf), RenV3(1, 0, 0), RenV3(0, 1, 0));
		// the arch is a little off centre in the reference; mirror it on the back face
		GA(Arch) a = arch;
		GA(Holes) h = holes;
		GA(Frame) ff = f;
		if (side)
			a.cs = 0.92f - arch.cs;
		h.arch[0] = &a;
		GA(BodyCol)(b, &pal, lod);
		if (side == 0)
			GA(ArchWall)(b, &f, 0.0f, 0.0f, 0.92f, deck, &arch, zf * 2.0f, segs, 1 | 2 | 4 | 8 | 16 | 32, 0x6f6c66);
		GA(Tiles)(b, GA(MapFrame), &ff, 0.0f, 0.0f, 0.92f, 0.33f, lod == 0 ? 13 : 8, lod == 0 ? 17 : 10, &pal, 0.005f, 0.006f, 0.3f, &h, lod >= 2 ? 2 : 0);
		GA(HexK)(b, vous.a, 1.0f);
		GA(ArchRing)(b, &ff, &a, 0.036f, 0.0f, 0.008f, segs, 1 | 8 | (side == 0 ? 0 : 0), 0.07f, 0.0f, 1.0f);
		// string course and curb
		GA(BrickBox)(b, -0.463f, 0.326f, side ? -zf - 0.012f : zf - 0.02f, 0.463f, 0.352f, side ? -zf + 0.02f : zf + 0.012f, 0.026f, 0.10f, &vous, 0.004f, 0.15f, side ? 2 : 1, lod);
		GA(BrickBox)(b, -0.463f, 0.350f, side ? -zf - 0.030f : zf - 0.022f, 0.463f, 0.404f, side ? -zf + 0.022f : zf + 0.030f, 0.054f, 0.16f, &vous, 0.003f, 0.15f, 1 | 2 | 4 | 8 | 16, lod);
	}
	{
		// barrel: one tone per course of the vault
		const GA(Frame) f = GA(MkFrame)(RenV3(-0.46f, 0, zf), RenV3(1, 0, 0), RenV3(0, 1, 0));
		GA(HexK)(b, pal.b, 0.92f);
		GA(ArchRing)(b, &f, &arch, 0.01f, -zf * 2.0f + 0.001f, -0.001f, segs, 4, 0.08f, 0.0f, 1.0f);
	}
	// end walls
	for (int fc = 2; fc <= 3; fc++)
	{
		float ww, hh;
		GA(Frame) f = GA(BoxFace)(fc, -0.46f, 0.0f, -zf, 0.46f, 0.33f, zf, &ww, &hh);
		GA(Tiles)(b, GA(MapFrame), &f, 0, 0, ww, hh, lod == 0 ? 13 : 8, lod == 0 ? 8 : 5, &pal, 0.005f, 0.006f, 0.3f, NULL, lod >= 2 ? 2 : 0);
	}
	// road
	GA(HexK)(b, 0xa9a6a1, 1.0f);
	GA(Box)(b, -0.462f, deck - 0.01f, -zf + 0.02f, 0.462f, deck + 0.006f, zf - 0.02f, 4);
	// cutwaters at the four corners
	for (int k = 0; k < 4; k++)
	{
		const float sx = (k & 1) ? 1.0f : -1.0f, sz = (k & 2) ? 1.0f : -1.0f;
		const RenVec3 a0 = RenV3(sx * 0.372f, 0, sz * zf), a1 = RenV3(sx * 0.466f, 0, sz * zf), tip = RenV3(sx * 0.424f, 0, sz * 0.286f);
		const RenVec3 up = RenV3(0, 0.185f, 0), top = RenV3(sx * 0.420f, 0.262f, sz * zf);
		GA(HexK)(b, pal.b, 1.0f);
		GA(QuadH)(b, a0, tip, RenV3Add(tip, up), RenV3Add(a0, up), RenV3(-sx, 0, sz));
		GA(HexK)(b, pal.b, 1.06f);
		GA(QuadH)(b, tip, a1, RenV3Add(a1, up), RenV3Add(tip, up), RenV3(sx, 0, sz));
		GA(HexK)(b, pal.a, 1.0f);
		GA(TriH)(b, RenV3Add(a0, up), RenV3Add(tip, up), top, RenV3(-sx, 1, sz));
		GA(TriH)(b, RenV3Add(tip, up), RenV3Add(a1, up), top, RenV3(sx, 1, sz));
	}
	b->shade = NULL;
}

#undef GA
#undef GA_PI
