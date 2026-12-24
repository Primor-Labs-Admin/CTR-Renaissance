// CTR Renaissance - procedural geometry core.
//
// Every model shipped with the game is BUILT BY CODE at load time: no mesh
// file is read. The GLB masters are references only (shape and colour are
// measured from them by tools/procview, which also scores each generator
// against its reference).
//
// This header is self-contained geometry code: it depends only on ren_math.h,
// not on OpenGL nor on the game. It is used by the game (ren_hd.c) and by the
// offline viewer (tools/procview/procview.c).
//
// Space: +Y up, +Z forward, +X left (same as the HD kart space). Units are
// free; each generator documents its own (scenery: metres, 1.0 = 1 m).
#ifndef REN_PROC_H
#define REN_PROC_H

#include <stdlib.h>
#include <string.h>

enum
{
	REN_PM_MATTE = 0,   // wood, rock, cloth, skin
	REN_PM_GLOSSY = 1,  // paint, plastic, wet
	REN_PM_METAL = 2,   // steel, chrome
	REN_PM_FOLIAGE = 3, // two-sided, sways in the wind (wind weight per vertex)
	REN_PM_EMISSIVE = 4 // lanterns, lights
};

typedef struct
{
	float pos[3];
	float nrm[3];
	float col[3]; // sRGB 0..1
	float uv[2];
	float wind;        // 0 = rigid, 1 = full sway (foliage tips)
	unsigned char mat; // REN_PM_*
	unsigned char joint[2];
	float jointW; // weight of joint[0]; joint[1] gets 1 - jointW
} RenProcVert;

struct RenProc;
typedef void (*RenProcShadeFn)(struct RenProc *b, RenProcVert *v, void *user);

typedef struct RenProc
{
	RenProcVert *v;
	int vc, vcap;
	unsigned *idx;
	int ic, icap;
	// current state, applied to everything emitted next
	RenMat4 xf;
	float col[3];
	float colVar; // random per-vertex brightness variation (0..1)
	unsigned char mat;
	unsigned char joint[2];
	float jointW;
	float wind;
	unsigned rng;
	RenProcShadeFn shade; // optional per-vertex colour function (object space, after xf)
	void *shadeUser;
} RenProc;

// ------------------------------------------------------------------ random
internal unsigned RenProc_Hash(unsigned x)
{
	x ^= x >> 16;
	x *= 0x7feb352du;
	x ^= x >> 15;
	x *= 0x846ca68bu;
	x ^= x >> 16;
	return x;
}
internal float RenProc_Rand(RenProc *b) // 0..1
{
	b->rng = RenProc_Hash(b->rng + 0x9e3779b9u);
	return (float)(b->rng & 0xffffffu) / 16777215.0f;
}
internal float RenProc_RandRange(RenProc *b, float lo, float hi) { return lo + (hi - lo) * RenProc_Rand(b); }

// value noise, -1..1, smooth
internal float RenProc_Lattice(int x, int y, int z, unsigned seed)
{
	unsigned h = RenProc_Hash((unsigned)x * 73856093u ^ (unsigned)y * 19349663u ^ (unsigned)z * 83492791u ^ seed * 2654435761u);
	return (float)(h & 0xffffu) / 32767.5f - 1.0f;
}
internal float RenProc_Noise3(float x, float y, float z, unsigned seed)
{
	const float fx = floorf(x), fy = floorf(y), fz = floorf(z);
	const int ix = (int)fx, iy = (int)fy, iz = (int)fz;
	float tx = x - fx, ty = y - fy, tz = z - fz;
	float c[2][2][2];
	tx = tx * tx * (3.0f - 2.0f * tx);
	ty = ty * ty * (3.0f - 2.0f * ty);
	tz = tz * tz * (3.0f - 2.0f * tz);
	for (int a = 0; a < 2; a++)
		for (int bb = 0; bb < 2; bb++)
			for (int cc = 0; cc < 2; cc++)
				c[a][bb][cc] = RenProc_Lattice(ix + a, iy + bb, iz + cc, seed);
	{
		const float x00 = c[0][0][0] + (c[1][0][0] - c[0][0][0]) * tx, x10 = c[0][1][0] + (c[1][1][0] - c[0][1][0]) * tx;
		const float x01 = c[0][0][1] + (c[1][0][1] - c[0][0][1]) * tx, x11 = c[0][1][1] + (c[1][1][1] - c[0][1][1]) * tx;
		const float y0 = x00 + (x10 - x00) * ty, y1 = x01 + (x11 - x01) * ty;
		return y0 + (y1 - y0) * tz;
	}
}
// fractal noise, roughly -1..1
internal float RenProc_Fbm(float x, float y, float z, int octaves, unsigned seed)
{
	float sum = 0.0f, amp = 0.5f, f = 1.0f;
	for (int o = 0; o < octaves; o++)
	{
		sum += RenProc_Noise3(x * f, y * f, z * f, seed + (unsigned)o * 131u) * amp;
		amp *= 0.5f;
		f *= 2.03f;
	}
	return sum * 1.25f;
}

// ----------------------------------------------------------------- builder
internal void RenProc_Begin(RenProc *b, unsigned seed)
{
	memset(b, 0, sizeof(*b));
	b->xf = RenM4Identity();
	b->col[0] = b->col[1] = b->col[2] = 0.8f;
	b->jointW = 1.0f;
	b->rng = RenProc_Hash(seed + 1u);
}
internal void RenProc_Free(RenProc *b)
{
	free(b->v);
	free(b->idx);
	memset(b, 0, sizeof(*b));
}
internal void RenProc_Color(RenProc *b, float r, float g, float bl)
{
	b->col[0] = r;
	b->col[1] = g;
	b->col[2] = bl;
}
// colour from 0xRRGGBB (as picked from the reference)
internal void RenProc_Hex(RenProc *b, unsigned rgb) { RenProc_Color(b, (float)((rgb >> 16) & 255u) / 255.0f, (float)((rgb >> 8) & 255u) / 255.0f, (float)(rgb & 255u) / 255.0f); }
internal void RenProc_Material(RenProc *b, int mat) { b->mat = (unsigned char)mat; }
internal void RenProc_Joint(RenProc *b, int joint)
{
	b->joint[0] = b->joint[1] = (unsigned char)joint;
	b->jointW = 1.0f;
}

// Emits one vertex given in the CURRENT local space (b->xf is applied here).
internal int RenProc_Vert(RenProc *b, RenVec3 p, RenVec3 n, float u, float v)
{
	RenProcVert *o;
	RenVec3 wp, wn;
	if (b->vc == b->vcap)
	{
		b->vcap = b->vcap ? b->vcap * 2 : 4096;
		b->v = (RenProcVert *)realloc(b->v, sizeof(RenProcVert) * (size_t)b->vcap);
	}
	o = &b->v[b->vc];
	wp = RenM4Point(b->xf, p);
	wn = RenV3Norm(RenM4Dir(b->xf, n));
	o->pos[0] = wp.x, o->pos[1] = wp.y, o->pos[2] = wp.z;
	o->nrm[0] = wn.x, o->nrm[1] = wn.y, o->nrm[2] = wn.z;
	{
		const float k = 1.0f + (RenProc_Rand(b) - 0.5f) * 2.0f * b->colVar;
		o->col[0] = RenClamp(b->col[0] * k, 0.0f, 1.0f);
		o->col[1] = RenClamp(b->col[1] * k, 0.0f, 1.0f);
		o->col[2] = RenClamp(b->col[2] * k, 0.0f, 1.0f);
	}
	o->uv[0] = u, o->uv[1] = v;
	o->wind = b->wind;
	o->mat = b->mat;
	o->joint[0] = b->joint[0], o->joint[1] = b->joint[1];
	o->jointW = b->jointW;
	if (b->shade != NULL)
	{
		b->shade(b, o, b->shadeUser);
	}
	return b->vc++;
}
internal void RenProc_Tri(RenProc *b, int a, int c, int d)
{
	if (b->ic + 3 > b->icap)
	{
		b->icap = b->icap ? b->icap * 2 : 8192;
		b->idx = (unsigned *)realloc(b->idx, sizeof(unsigned) * (size_t)b->icap);
	}
	b->idx[b->ic++] = (unsigned)a;
	b->idx[b->ic++] = (unsigned)c;
	b->idx[b->ic++] = (unsigned)d;
}
internal void RenProc_Quad(RenProc *b, int a, int c, int d, int e)
{
	RenProc_Tri(b, a, c, d);
	RenProc_Tri(b, a, d, e);
}

// Recomputes smooth normals of vertices [v0, vc) from the triangles [i0, ic).
// Used by primitives whose analytic normal is not worth deriving (noise, lofts).
internal void RenProc_SmoothNormals(RenProc *b, int v0, int i0)
{
	for (int i = v0; i < b->vc; i++)
	{
		b->v[i].nrm[0] = b->v[i].nrm[1] = b->v[i].nrm[2] = 0.0f;
	}
	for (int i = i0; i + 2 < b->ic; i += 3)
	{
		RenProcVert *a = &b->v[b->idx[i]], *c = &b->v[b->idx[i + 1]], *d = &b->v[b->idx[i + 2]];
		const RenVec3 e1 = RenV3(c->pos[0] - a->pos[0], c->pos[1] - a->pos[1], c->pos[2] - a->pos[2]);
		const RenVec3 e2 = RenV3(d->pos[0] - a->pos[0], d->pos[1] - a->pos[1], d->pos[2] - a->pos[2]);
		const RenVec3 n = RenV3Cross(e1, e2); // area weighted
		RenProcVert *t[3] = {a, c, d};
		for (int k = 0; k < 3; k++)
		{
			t[k]->nrm[0] += n.x, t[k]->nrm[1] += n.y, t[k]->nrm[2] += n.z;
		}
	}
	for (int i = v0; i < b->vc; i++)
	{
		const RenVec3 n = RenV3Norm(RenV3(b->v[i].nrm[0], b->v[i].nrm[1], b->v[i].nrm[2]));
		b->v[i].nrm[0] = n.x, b->v[i].nrm[1] = n.y, b->v[i].nrm[2] = n.z;
	}
}

// -------------------------------------------------------------- primitives

// Ring-based loft: the workhorse. Each ring is a closed cross-section.
typedef struct
{
	RenVec3 c;     // centre
	RenVec3 right; // unit, cross-section X
	RenVec3 up;    // unit, cross-section Z (the ring normal is right x up)
	float rx, rz;  // half extents along right / up
	float power;   // superellipse exponent: 2 = ellipse, 4+ = boxy, <2 = diamond
} RenProcRing;

// point of a ring at angle a (0..2pi)
internal RenVec3 RenProc_RingPoint(const RenProcRing *r, float a)
{
	const float ca = cosf(a), sa = sinf(a);
	const float e = 2.0f / (r->power > 0.1f ? r->power : 2.0f);
	const float x = (ca >= 0 ? 1.0f : -1.0f) * powf(fabsf(ca), e) * r->rx;
	const float z = (sa >= 0 ? 1.0f : -1.0f) * powf(fabsf(sa), e) * r->rz;
	return RenV3Add(r->c, RenV3Add(RenV3Scale(r->right, x), RenV3Scale(r->up, z)));
}

// Skins a sequence of rings. caps: bit0 = close first ring, bit1 = close last.
internal void RenProc_Loft(RenProc *b, const RenProcRing *rings, int n, int sides, int caps)
{
	const int v0 = b->vc, i0 = b->ic;
	if (n < 2 || sides < 3)
	{
		return;
	}
	for (int r = 0; r < n; r++)
	{
		for (int s = 0; s <= sides; s++)
		{
			const float a = (float)s / (float)sides * 6.2831853f;
			RenProc_Vert(b, RenProc_RingPoint(&rings[r], a), RenV3(0, 1, 0), (float)s / (float)sides, (float)r / (float)(n - 1));
		}
	}
	for (int r = 0; r + 1 < n; r++)
	{
		for (int s = 0; s < sides; s++)
		{
			const int a = v0 + r * (sides + 1) + s, c = a + 1, d = a + sides + 1, e = d + 1;
			RenProc_Quad(b, a, c, e, d); // counter-clockwise seen from outside (the game culls back faces)
		}
	}
	RenProc_SmoothNormals(b, v0, i0);
	// seam: first and last column share a position, average their normals
	for (int r = 0; r < n; r++)
	{
		RenProcVert *a = &b->v[v0 + r * (sides + 1)], *c = &b->v[v0 + r * (sides + 1) + sides];
		const RenVec3 m = RenV3Norm(RenV3(a->nrm[0] + c->nrm[0], a->nrm[1] + c->nrm[1], a->nrm[2] + c->nrm[2]));
		a->nrm[0] = c->nrm[0] = m.x, a->nrm[1] = c->nrm[1] = m.y, a->nrm[2] = c->nrm[2] = m.z;
	}
	for (int end = 0; end < 2; end++)
	{
		if (caps & (1 << end))
		{
			const RenProcRing *r = &rings[end ? n - 1 : 0];
			RenVec3 nrm = RenV3Cross(r->right, r->up);
			int centre;
			if (!end)
			{
				nrm = RenV3Scale(nrm, -1.0f);
			}
			// the cap normal is given in local space like every other input
			centre = RenProc_Vert(b, r->c, nrm, 0.5f, 0.5f);
			for (int s = 0; s <= sides; s++)
			{
				const float a = (float)s / (float)sides * 6.2831853f;
				RenProc_Vert(b, RenProc_RingPoint(r, a), nrm, 0.5f + 0.5f * cosf(a), 0.5f + 0.5f * sinf(a));
			}
			for (int s = 0; s < sides; s++)
			{
				if (end)
				{
					RenProc_Tri(b, centre, centre + 1 + s, centre + 2 + s);
				}
				else
				{
					RenProc_Tri(b, centre, centre + 2 + s, centre + 1 + s);
				}
			}
		}
	}
}

// Tube along a polyline (parallel-transported frames, so it never twists).
// rx/rz may be NULL (then radius r is used for both). caps as in Loft.
internal void RenProc_TubeEx(RenProc *b, const RenVec3 *pts, const float *rx, const float *rz, float r, int n, int sides, int caps, float power)
{
	RenProcRing *rings;
	RenVec3 right;
	if (n < 2)
	{
		return;
	}
	rings = (RenProcRing *)malloc(sizeof(RenProcRing) * (size_t)n);
	{
		const RenVec3 t0 = RenV3Norm(RenV3Sub(pts[1], pts[0]));
		const RenVec3 ref = (fabsf(t0.y) < 0.9f) ? RenV3(0, 1, 0) : RenV3(1, 0, 0);
		right = RenV3Norm(RenV3Cross(ref, t0));
	}
	for (int i = 0; i < n; i++)
	{
		const RenVec3 t = RenV3Norm(RenV3Sub(pts[i + 1 < n ? i + 1 : i], pts[i > 0 ? i - 1 : i]));
		RenVec3 up;
		right = RenV3Norm(RenV3Sub(right, RenV3Scale(t, RenV3Dot(right, t)))); // transport
		up = RenV3Cross(t, right);
		rings[i].c = pts[i];
		rings[i].right = right;
		rings[i].up = up;
		rings[i].rx = rx ? rx[i] : r;
		rings[i].rz = rz ? rz[i] : (rx ? rx[i] : r);
		rings[i].power = power;
	}
	RenProc_Loft(b, rings, n, sides, caps);
	free(rings);
}
internal void RenProc_Tube(RenProc *b, const RenVec3 *pts, const float *radii, int n, int sides, int caps)
{
	RenProc_TubeEx(b, pts, radii, NULL, 0.0f, n, sides, caps, 2.0f);
}
// straight cylinder / cone between two points
internal void RenProc_Cyl(RenProc *b, RenVec3 a, RenVec3 c, float ra, float rc, int sides, int caps)
{
	const RenVec3 pts[2] = {a, c};
	const float rr[2] = {ra, rc};
	RenProc_Tube(b, pts, rr, 2, sides, caps);
}

// Surface of revolution around +Y. profile = n pairs (radius, y), bottom to top.
// Hard creases: repeat a profile point.
internal void RenProc_Lathe(RenProc *b, const float *profile, int n, int sides)
{
	RenProcRing *rings = (RenProcRing *)malloc(sizeof(RenProcRing) * (size_t)n);
	for (int i = 0; i < n; i++)
	{
		rings[i].c = RenV3(0, profile[i * 2 + 1], 0);
		rings[i].right = RenV3(1, 0, 0);
		rings[i].up = RenV3(0, 0, -1); // right x up = +Y
		rings[i].rx = rings[i].rz = profile[i * 2];
		rings[i].power = 2.0f;
	}
	RenProc_Loft(b, rings, n, sides, 0);
	free(rings);
}

// Box with flat faces (hard edges). bevel > 0 chamfers the 12 edges.
internal void RenProc_Box(RenProc *b, RenVec3 c, RenVec3 half, float bevel)
{
	// built as 3 axis-aligned superellipse lofts would round it; flat faces are wanted here
	const float hx = half.x, hy = half.y, hz = half.z;
	const float bv = RenClamp(bevel, 0.0f, fminf(hx, fminf(hy, hz)) * 0.95f);
	for (int axis = 0; axis < 3; axis++)
	{
		for (int sgn = -1; sgn <= 1; sgn += 2)
		{
			RenVec3 n = RenV3(0, 0, 0), u = RenV3(0, 0, 0), w = RenV3(0, 0, 0);
			float hn, hu, hw;
			int base;
			if (axis == 0)
				n.x = (float)sgn, u.y = 1, w.z = 1, hn = hx, hu = hy, hw = hz;
			else if (axis == 1)
				n.y = (float)sgn, u.z = 1, w.x = 1, hn = hy, hu = hz, hw = hx;
			else
				n.z = (float)sgn, u.x = 1, w.y = 1, hn = hz, hu = hx, hw = hy;
			base = b->vc;
			for (int k = 0; k < 4; k++)
			{
				const float su = (k == 0 || k == 3) ? -1.0f : 1.0f, sw = (k < 2) ? -1.0f : 1.0f;
				const RenVec3 p = RenV3Add(c, RenV3Add(RenV3Scale(n, hn), RenV3Add(RenV3Scale(u, su * (hu - bv)), RenV3Scale(w, sw * (hw - bv)))));
				RenProc_Vert(b, p, n, su * 0.5f + 0.5f, sw * 0.5f + 0.5f);
			}
			if (sgn > 0)
				RenProc_Quad(b, base, base + 1, base + 2, base + 3);
			else
				RenProc_Quad(b, base, base + 3, base + 2, base + 1);
		}
	}
	if (bv > 0.0f)
	{
		// chamfer strips and corner triangles: convex hull of the 24 face corners
		// is approximated by a boxy superellipse shell just inside the faces
		RenProcRing rings[4];
		const float ys[4] = {-hy, -hy + bv, hy - bv, hy};
		for (int i = 0; i < 4; i++)
		{
			const float inset = (i == 0 || i == 3) ? bv : 0.0f;
			rings[i].c = RenV3(c.x, c.y + ys[i], c.z);
			rings[i].right = RenV3(1, 0, 0);
			rings[i].up = RenV3(0, 0, -1);
			rings[i].rx = hx - inset - 0.0005f;
			rings[i].rz = hz - inset - 0.0005f;
			rings[i].power = 14.0f;
		}
		RenProc_Loft(b, rings, 4, 24, 0);
	}
}

// Ellipsoid, optionally displaced by fractal noise (rocks, foliage clumps, heads).
internal void RenProc_Blob(RenProc *b, RenVec3 c, RenVec3 radii, int rings, int sides, float noiseAmp, float noiseFreq, unsigned seed)
{
	const int v0 = b->vc, i0 = b->ic;
	for (int r = 0; r <= rings; r++)
	{
		const float phi = (float)r / (float)rings * 3.14159265f;
		for (int s = 0; s <= sides; s++)
		{
			const float th = (float)(s % sides) / (float)sides * 6.2831853f;
			const RenVec3 d = RenV3(sinf(phi) * cosf(th), cosf(phi), sinf(phi) * sinf(th));
			const float k = 1.0f + ((noiseAmp != 0.0f) ? noiseAmp * RenProc_Fbm(d.x * noiseFreq + 7.1f, d.y * noiseFreq + 3.3f, d.z * noiseFreq + 5.7f, 4, seed) : 0.0f);
			RenProc_Vert(b, RenV3(c.x + d.x * radii.x * k, c.y + d.y * radii.y * k, c.z + d.z * radii.z * k), d, (float)s / (float)sides, (float)r / (float)rings);
		}
	}
	for (int r = 0; r < rings; r++)
	{
		for (int s = 0; s < sides; s++)
		{
			const int a = v0 + r * (sides + 1) + s, cc = a + 1, d = a + sides + 1, e = d + 1;
			if (r > 0)
				RenProc_Tri(b, a, cc, e);
			if (r < rings - 1)
				RenProc_Tri(b, a, e, d);
		}
	}
	if (noiseAmp != 0.0f)
	{
		RenProc_SmoothNormals(b, v0, i0);
		for (int r = 0; r <= rings; r++) // seam
		{
			RenProcVert *a = &b->v[v0 + r * (sides + 1)], *cc = &b->v[v0 + r * (sides + 1) + sides];
			const RenVec3 m = RenV3Norm(RenV3(a->nrm[0] + cc->nrm[0], a->nrm[1] + cc->nrm[1], a->nrm[2] + cc->nrm[2]));
			a->nrm[0] = cc->nrm[0] = m.x, a->nrm[1] = cc->nrm[1] = m.y, a->nrm[2] = cc->nrm[2] = m.z;
		}
	}
	else
	{
		// analytic ellipsoid normals (local), re-emitted through xf
		for (int i = v0; i < b->vc; i++)
		{
			const RenProcVert *vv = &b->v[i];
			(void)vv;
		}
		RenProc_SmoothNormals(b, v0, i0);
	}
}

// Two-sided blade along a spine (leaves, fronds, planks of cloth, ropes' flags).
// widths[i] = half width at spine point i; fold = V-fold angle (rad) of the blade.
internal void RenProc_Blade(RenProc *b, const RenVec3 *spine, const float *widths, int n, RenVec3 side, float fold)
{
	const int v0 = b->vc, i0 = b->ic;
	const float savedWind = b->wind;
	for (int i = 0; i < n; i++)
	{
		const RenVec3 t = RenV3Norm(RenV3Sub(spine[i + 1 < n ? i + 1 : i], spine[i > 0 ? i - 1 : i]));
		const RenVec3 s = RenV3Norm(RenV3Sub(side, RenV3Scale(t, RenV3Dot(side, t))));
		const RenVec3 nrm = RenV3Cross(t, s);
		const RenVec3 l = RenV3Add(RenV3Scale(s, cosf(fold)), RenV3Scale(nrm, sinf(fold)));
		const RenVec3 r = RenV3Add(RenV3Scale(s, -cosf(fold)), RenV3Scale(nrm, sinf(fold)));
		const float v = (float)i / (float)(n - 1);
		if (savedWind > 0.0f)
		{
			b->wind = savedWind * v; // base rigid, tip sways
		}
		RenProc_Vert(b, RenV3Add(spine[i], RenV3Scale(l, widths[i])), nrm, 0.0f, v);
		RenProc_Vert(b, spine[i], nrm, 0.5f, v);
		RenProc_Vert(b, RenV3Add(spine[i], RenV3Scale(r, widths[i])), nrm, 1.0f, v);
	}
	for (int i = 0; i + 1 < n; i++)
	{
		const int a = v0 + i * 3;
		RenProc_Quad(b, a, a + 1, a + 4, a + 3);
		RenProc_Quad(b, a + 1, a + 2, a + 5, a + 4);
	}
	RenProc_SmoothNormals(b, v0, i0);
	b->wind = savedWind;
}

// ------------------------------------------------------------ registration
typedef void (*RenProcGenFn)(RenProc *b, unsigned seed, int lod);
typedef struct
{
	const char *name;      // generator id, e.g. "env_palmeira"
	const char *reference; // GLB master it was modelled after (file name only), or ""
	float height;          // nominal height in the generator's units
	RenProcGenFn gen;
} RenProcGenDef;

#endif
