// CTR Renaissance - the game's own models, rounded.
//
// The models the game draws itself (title screen, trophies, crates, fruit, weapons...) keep their
// shape, colours, textures and animation; in HD mode their coarse surfaces become curved ones.
// While the game decodes an instance, its triangles are collected in model space (culled ones too:
// they shape the surface). Then:
//   - vertices at the same position are welded;
//   - an edge between two faces at a mild angle is smooth, anything else is a crease;
//   - smooth edges bend with the vertex normals (PN triangles), creases bend along the crease itself,
//     and real corners stay straight, so a crate remains a crate;
//   - every edge curve depends only on the edge, so neighbours never open a gap.
// The finer vertices are projected with the same matrix and kept beside the primitive the game wrote
// (found by address when the GPU layer reads it). Game memory is only read. REN_NO_ROUND=1 disables.

#define REN_ROUND_TRIS   2048
#define REN_ROUND_VERTS  4096 // hash size, power of two
#define REN_ROUND_ARENA  (1 << 20) // floats per frame
#define REN_ROUND_NOTES  32768
#define REN_ROUND_SMOOTH 0.42f // cos of the largest angle still seen as one curved surface
#define REN_ROUND_TURN   0.50f // cos of the largest turn a crease line may take and still be a curve
#define REN_ROUND_MAXN   8

struct RenRoundTri
{
	int v[3];
	const void *prim; // address of the first screen position in the packet, NULL = not drawn
	u32 sxy;
};

struct RenRoundEdge
{
	int a, b; // a < b
	int count;
	int tri[2], corner[2]; // corner = index of the edge's first vertex in the triangle's order
	int smooth;
	RenVec3 ca, cb; // control points next to a and to b
};

struct RenRoundNote
{
	const void *prim;
	u32 sxy, gen;
	int n;
	const float *pts;
};

global_variable struct RenRoundTri s_rndTri[REN_ROUND_TRIS];
global_variable int s_rndTris, s_rndVerts, s_rndEdges, s_rndOn;
global_variable u32 s_rndVertKey[REN_ROUND_VERTS][2];
global_variable int s_rndVertSlot[REN_ROUND_VERTS]; // hash -> vertex + 1
global_variable RenVec3 s_rndPos[REN_ROUND_VERTS];
global_variable struct RenRoundEdge s_rndEdge[REN_ROUND_TRIS * 3];
global_variable int s_rndEdgeSlot[REN_ROUND_VERTS * 4];
global_variable int s_rndTriEdge[REN_ROUND_TRIS][3];
global_variable float s_rndArena[2][REN_ROUND_ARENA];
global_variable int s_rndArenaUsed;
global_variable u32 s_rndArenaGen;
global_variable struct RenRoundNote s_rndNote[REN_ROUND_NOTES];

internal RenVec3 Rnd_Add(RenVec3 a, RenVec3 b) { return RenV3(a.x + b.x, a.y + b.y, a.z + b.z); }
internal RenVec3 Rnd_Sub(RenVec3 a, RenVec3 b) { return RenV3(a.x - b.x, a.y - b.y, a.z - b.z); }
internal RenVec3 Rnd_Mul(RenVec3 a, float k) { return RenV3(a.x * k, a.y * k, a.z * k); }
internal float Rnd_Dot(RenVec3 a, RenVec3 b) { return a.x * b.x + a.y * b.y + a.z * b.z; }
internal RenVec3 Rnd_Cross(RenVec3 a, RenVec3 b) { return RenV3(a.y * b.z - a.z * b.y, a.z * b.x - a.x * b.z, a.x * b.y - a.y * b.x); }
internal RenVec3 Rnd_Unit(RenVec3 a)
{
	const float l = sqrtf(Rnd_Dot(a, a));
	return (l > 1e-6f) ? Rnd_Mul(a, 1.0f / l) : RenV3(0.0f, 0.0f, 0.0f);
}

int Ren_Round_Begin(void)
{
	local_persist int off = -1;
	if (off < 0)
	{
		off = getenv("REN_NO_ROUND") != NULL;
	}
	s_rndOn = !off && Ren_HdActive() && g_ren.hdEnvironment;
	s_rndTris = s_rndVerts = s_rndEdges = 0;
	if (s_rndOn)
	{
		memset(s_rndVertSlot, 0, sizeof(s_rndVertSlot));
	}
	return s_rndOn;
}

internal int Rnd_Vertex(u32 xy, u32 z)
{
	u32 h = ((xy * 2654435761u) ^ (z * 40503u) ^ (z >> 7)) & (REN_ROUND_VERTS - 1);
	z &= 0xffff;
	while (s_rndVertSlot[h] != 0)
	{
		const int v = s_rndVertSlot[h] - 1;
		if (s_rndVertKey[v][0] == xy && s_rndVertKey[v][1] == z)
		{
			return v;
		}
		h = (h + 1) & (REN_ROUND_VERTS - 1);
	}
	s_rndVertKey[s_rndVerts][0] = xy;
	s_rndVertKey[s_rndVerts][1] = z;
	s_rndVertSlot[h] = s_rndVerts + 1;
	return s_rndVerts++;
}

// xy/z = the three packed model-space vertices, in the packet's order.
void Ren_Round_Triangle(const unsigned int *xy, const unsigned int *z, int flip, const void *prim, unsigned int sxy)
{
	struct RenRoundTri *t;
	if (!s_rndOn || s_rndTris >= REN_ROUND_TRIS || s_rndVerts > REN_ROUND_VERTS / 2)
	{
		s_rndOn = 0; // too large: the whole model stays as it was
		return;
	}
	t = &s_rndTri[s_rndTris++];
	for (int i = 0; i < 3; i++)
	{
		t->v[i] = Rnd_Vertex(xy[i], z[i]) | (flip ? 0x10000 : 0);
	}
	t->prim = prim;
	t->sxy = sxy;
}

internal int Rnd_Root(int *up, int i)
{
	while (up[i] != i)
	{
		up[i] = up[up[i]];
		i = up[i];
	}
	return i;
}

void Ren_Round_End(float depthScale)
{
	local_persist int up[REN_ROUND_TRIS * 3];
	local_persist RenVec3 cn[REN_ROUND_TRIS * 3], fn[REN_ROUND_TRIS];
	local_persist int flipped[REN_ROUND_TRIS], flat[REN_ROUND_TRIS], flatCount[REN_ROUND_TRIS];
	local_persist int creases[REN_ROUND_VERTS], other[REN_ROUND_VERTS][2];
	float M[3][3], T[3], ofx, ofy, h, maxEdge = 0.0f;
	int n, curved = 0;

	if (!s_rndOn || s_rndTris < 4)
	{
		return;
	}
	{
		const u32 w0 = CFC2(0), w1 = CFC2(1), w2 = CFC2(2), w3 = CFC2(3), w4 = CFC2(4);
		M[0][0] = (s16)w0;
		M[0][1] = (s16)(w0 >> 16);
		M[0][2] = (s16)w1;
		M[1][0] = (s16)(w1 >> 16);
		M[1][1] = (s16)w2;
		M[1][2] = (s16)(w2 >> 16);
		M[2][0] = (s16)w3;
		M[2][1] = (s16)(w3 >> 16);
		M[2][2] = (s16)w4;
		for (int i = 0; i < 3; i++)
		{
			T[i] = (float)(s32)CFC2(5 + i);
		}
		ofx = (float)(s32)CFC2(24) / 65536.0f;
		ofy = (float)(s32)CFC2(25) / 65536.0f;
		h = (float)(u16)CFC2(26);
	}
	// view space: angles are the ones on the screen's scale
	for (int i = 0; i < s_rndVerts; i++)
	{
		const float x = (s16)s_rndVertKey[i][0], y = (s16)(s_rndVertKey[i][0] >> 16), z = (s16)s_rndVertKey[i][1];
		float p[3];
		for (int r = 0; r < 3; r++)
		{
			p[r] = (M[r][0] * x + M[r][1] * y + M[r][2] * z) / 4096.0f + T[r];
		}
		s_rndPos[i] = RenV3(p[0], p[1], p[2]);
		creases[i] = 0;
		if (p[2] < h * 0.5f + 1.0f)
		{
			return; // touches the camera
		}
	}
	memset(s_rndEdgeSlot, 0, sizeof(s_rndEdgeSlot));
	for (int t = 0; t < s_rndTris; t++)
	{
		struct RenRoundTri *tr = &s_rndTri[t];
		flipped[t] = tr->v[0] >> 16;
		for (int i = 0; i < 3; i++)
		{
			tr->v[i] &= 0xffff;
			up[t * 3 + i] = t * 3 + i;
			cn[t * 3 + i] = RenV3(0.0f, 0.0f, 0.0f);
		}
		fn[t] = Rnd_Unit(Rnd_Cross(Rnd_Sub(s_rndPos[tr->v[1]], s_rndPos[tr->v[0]]), Rnd_Sub(s_rndPos[tr->v[2]], s_rndPos[tr->v[0]])));
		if (flipped[t])
		{
			fn[t] = Rnd_Mul(fn[t], -1.0f);
		}
		for (int i = 0; i < 3; i++)
		{
			const int v0 = tr->v[i], v1 = tr->v[(i + 1) % 3], a = (v0 < v1) ? v0 : v1, b = (v0 < v1) ? v1 : v0;
			u32 s = ((u32)a * 73856093u ^ (u32)b * 19349663u) & (REN_ROUND_VERTS * 4 - 1);
			struct RenRoundEdge *e;
			while (s_rndEdgeSlot[s] != 0 && (s_rndEdge[s_rndEdgeSlot[s] - 1].a != a || s_rndEdge[s_rndEdgeSlot[s] - 1].b != b))
			{
				s = (s + 1) & (REN_ROUND_VERTS * 4 - 1);
			}
			if (s_rndEdgeSlot[s] == 0)
			{
				s_rndEdgeSlot[s] = ++s_rndEdges;
				e = &s_rndEdge[s_rndEdges - 1];
				memset(e, 0, sizeof(*e));
				e->a = a;
				e->b = b;
			}
			e = &s_rndEdge[s_rndEdgeSlot[s] - 1];
			if (e->count < 2)
			{
				e->tri[e->count] = t;
				e->corner[e->count] = i;
			}
			e->count++;
			s_rndTriEdge[t][i] = s_rndEdgeSlot[s] - 1;
		}
	}
	// flat regions: three or more coplanar triangles are a flat face on purpose (a letter's front, a
	// board); two are just a quad of a curved surface
	for (int t = 0; t < s_rndTris; t++)
	{
		flat[t] = t;
		flatCount[t] = 0;
	}
	for (int k = 0; k < s_rndEdges; k++)
	{
		const struct RenRoundEdge *e = &s_rndEdge[k];
		if (e->count == 2 && Rnd_Dot(fn[e->tri[0]], fn[e->tri[1]]) > 0.997f)
		{
			flat[Rnd_Root(flat, e->tri[0])] = Rnd_Root(flat, e->tri[1]);
		}
	}
	for (int t = 0; t < s_rndTris; t++)
	{
		flatCount[Rnd_Root(flat, t)]++;
	}
	for (int k = 0; k < s_rndEdges; k++)
	{
		struct RenRoundEdge *e = &s_rndEdge[k];
		float bendCos = REN_ROUND_SMOOTH;
		if (e->count == 2 && (flatCount[Rnd_Root(flat, e->tri[0])] > 2 || flatCount[Rnd_Root(flat, e->tri[1])] > 2))
		{
			bendCos = 0.92f;
		}
		if (e->a == e->b)
		{
			continue;
		}
		if (e->count == 2 && Rnd_Dot(fn[e->tri[0]], fn[e->tri[1]]) > bendCos)
		{
			e->smooth = 1;
			for (int s = 0; s < 2; s++) // the same vertex, seen from both faces
			{
				const int vid = s ? e->b : e->a;
				int c[2];
				for (int f = 0; f < 2; f++)
				{
					const int i0 = e->corner[f], i1 = (i0 + 1) % 3;
					c[f] = e->tri[f] * 3 + ((s_rndTri[e->tri[f]].v[i0] == vid) ? i0 : i1);
				}
				up[Rnd_Root(up, c[0])] = Rnd_Root(up, c[1]);
			}
		}
		else
		{
			if (creases[e->a] < 2)
			{
				other[e->a][creases[e->a]] = e->b;
			}
			if (creases[e->b] < 2)
			{
				other[e->b][creases[e->b]] = e->a;
			}
			creases[e->a]++;
			creases[e->b]++;
		}
	}
	for (int t = 0; t < s_rndTris; t++)
	{
		for (int i = 0; i < 3; i++)
		{
			const RenVec3 p = s_rndPos[s_rndTri[t].v[i]];
			const RenVec3 u = Rnd_Unit(Rnd_Sub(s_rndPos[s_rndTri[t].v[(i + 1) % 3]], p)), v = Rnd_Unit(Rnd_Sub(s_rndPos[s_rndTri[t].v[(i + 2) % 3]], p));
			const float c = Rnd_Dot(u, v), ang = acosf((c > 1.0f) ? 1.0f : ((c < -1.0f) ? -1.0f : c));
			const int r = Rnd_Root(up, t * 3 + i);
			cn[r] = Rnd_Add(cn[r], Rnd_Mul(fn[t], ang));
		}
	}
	for (int k = 0; k < s_rndEdges; k++)
	{
		struct RenRoundEdge *e = &s_rndEdge[k];
		const RenVec3 A = s_rndPos[e->a], B = s_rndPos[e->b], d = Rnd_Sub(B, A);
		const float len = sqrtf(Rnd_Dot(d, d));
		RenVec3 c[2];
		for (int s = 0; s < 2; s++)
		{
			const int vid = s ? e->b : e->a, far = s ? e->a : e->b;
			const RenVec3 P = s ? B : A, dir = s ? Rnd_Mul(d, -1.0f) : d;
			RenVec3 off = Rnd_Mul(dir, 1.0f / 3.0f);
			if (e->smooth)
			{
				const int i0 = e->corner[0], t = e->tri[0];
				const int ci = t * 3 + ((s_rndTri[t].v[i0] == vid) ? i0 : (i0 + 1) % 3);
				const RenVec3 N = Rnd_Unit(cn[Rnd_Root(up, ci)]);
				off = Rnd_Sub(off, Rnd_Mul(N, Rnd_Dot(off, N)));
			}
			else if (creases[vid] == 2 && other[vid][0] != other[vid][1])
			{
				const RenVec3 in = Rnd_Unit(Rnd_Sub(P, s_rndPos[(other[vid][0] == far) ? other[vid][1] : other[vid][0]])), out = Rnd_Unit(dir);
				if (Rnd_Dot(in, out) > REN_ROUND_TURN)
				{
					const RenVec3 tan = Rnd_Unit(Rnd_Add(in, out));
					off = Rnd_Mul(tan, len / 3.0f);
				}
			}
			{
				const RenVec3 bend = Rnd_Sub(off, Rnd_Mul(dir, 1.0f / 3.0f));
				curved |= Rnd_Dot(bend, bend) > len * len * 0.0004f;
			}
			c[s] = Rnd_Add(P, off);
		}
		e->ca = c[0];
		e->cb = c[1];
		{
			const float px = len * h / ((A.z < B.z) ? A.z : B.z);
			maxEdge = (px > maxEdge) ? px : maxEdge;
		}
	}
	n = (int)(sqrtf(maxEdge) + 0.5f);
	n = (n > REN_ROUND_MAXN) ? REN_ROUND_MAXN : n;
	if (!curved || n < 2)
	{
		return;
	}
	if (s_rndArenaGen != s_renPreciseGen)
	{
		s_rndArenaGen = s_renPreciseGen;
		s_rndArenaUsed = 0;
	}
	for (int t = 0; t < s_rndTris; t++)
	{
		const struct RenRoundTri *tr = &s_rndTri[t];
		const int count = (n + 1) * (n + 2) / 2;
		RenVec3 V[3], E[3][2], mid, ec, vc;
		float *o;
		struct RenRoundNote *note;
		if (tr->prim == NULL || s_rndArenaUsed + count * 3 > REN_ROUND_ARENA)
		{
			continue;
		}
		ec = vc = RenV3(0.0f, 0.0f, 0.0f);
		for (int i = 0; i < 3; i++)
		{
			const struct RenRoundEdge *e = &s_rndEdge[s_rndTriEdge[t][i]];
			V[i] = s_rndPos[tr->v[i]];
			E[i][0] = (e->a == tr->v[i]) ? e->ca : e->cb; // near vertex i, on the edge i -> i+1
			E[i][1] = (e->a == tr->v[i]) ? e->cb : e->ca;
			ec = Rnd_Add(ec, Rnd_Mul(Rnd_Add(E[i][0], E[i][1]), 1.0f / 6.0f));
			vc = Rnd_Add(vc, Rnd_Mul(V[i], 1.0f / 3.0f));
		}
		mid = Rnd_Add(ec, Rnd_Mul(Rnd_Sub(ec, vc), 0.5f));
		o = &s_rndArena[s_renPreciseGen & 1][s_rndArenaUsed];
		note = &s_rndNote[((size_t)tr->prim >> 2) & (REN_ROUND_NOTES - 1)];
		note->prim = tr->prim;
		note->sxy = tr->sxy;
		note->gen = s_renPreciseGen;
		note->n = n;
		note->pts = o;
		s_rndArenaUsed += count * 3;
		for (int j = 0; j <= n; j++)
		{
			for (int i = 0; i <= n - j; i++)
			{
				const float v = (float)i / (float)n, w = (float)j / (float)n, u = 1.0f - v - w;
				RenVec3 p = Rnd_Add(Rnd_Add(Rnd_Mul(V[0], u * u * u), Rnd_Mul(V[1], v * v * v)), Rnd_Mul(V[2], w * w * w));
				p = Rnd_Add(p, Rnd_Add(Rnd_Mul(E[0][0], 3.0f * u * u * v), Rnd_Mul(E[0][1], 3.0f * u * v * v)));
				p = Rnd_Add(p, Rnd_Add(Rnd_Mul(E[1][0], 3.0f * v * v * w), Rnd_Mul(E[1][1], 3.0f * v * w * w)));
				p = Rnd_Add(p, Rnd_Add(Rnd_Mul(E[2][0], 3.0f * w * w * u), Rnd_Mul(E[2][1], 3.0f * w * u * u)));
				p = Rnd_Add(p, Rnd_Mul(mid, 6.0f * u * v * w));
				p.z = (p.z < 1.0f) ? 1.0f : p.z;
				*o++ = ofx + p.x * h / p.z;
				*o++ = ofy + p.y * h / p.z;
				*o++ = p.z * depthScale;
			}
		}
	}
}

// Points of the curved version of a primitive: rows j = 0..n of i = 0..n-j, weights (1-v-w, v, w) with
// v = i/n and w = j/n on the packet's vertices 0, 1, 2. Returns n, or 0 when it has none.
int Ren_Round_Lookup(const void *prim, unsigned int sxy, const float **pts)
{
	const struct RenRoundNote *note = &s_rndNote[((size_t)prim >> 2) & (REN_ROUND_NOTES - 1)];
	if (note->prim != prim || note->sxy != sxy || s_renPreciseGen - note->gen > 1u)
	{
		return 0;
	}
	*pts = note->pts;
	return note->n;
}

// ------------------------------------------------------------ the checkered flag behind the menus
// Its cloth is a 35 x 30 grid with straight folds; each quad gets a curved version (Catmull-Rom).
#define REN_FLAG_COLS 35
#define REN_FLAG_ROWS 30
#define REN_FLAG_N    4
global_variable float s_flagXy[REN_FLAG_COLS][REN_FLAG_ROWS][2];
global_variable const void *s_flagQuad[REN_FLAG_COLS][REN_FLAG_ROWS];
global_variable int s_flagOn;

void Ren_Flag_Points(int column, int row, const unsigned int *packedXy)
{
	if (column == 0 && row == 0)
	{
		s_flagOn = Ren_HdActive() && g_ren.hdEnvironment && getenv("REN_NO_ROUND") == NULL;
		memset(s_flagQuad, 0, sizeof(s_flagQuad));
	}
	for (int i = 0; i < 3 && s_flagOn && column < REN_FLAG_COLS && row + i < REN_FLAG_ROWS; i++)
	{
		Ren_Precise_Xy(packedXy[i], &s_flagXy[column][row + i][0], &s_flagXy[column][row + i][1]);
	}
}

void Ren_Flag_Quad(int column, int row, const void *xyAddr)
{
	if (s_flagOn && column < REN_FLAG_COLS - 1 && row < REN_FLAG_ROWS - 1)
	{
		s_flagQuad[column][row] = xyAddr;
	}
}

internal void Rnd_Catmull(float t, float *w)
{
	const float t2 = t * t, t3 = t2 * t;
	w[0] = 0.5f * (-t3 + 2.0f * t2 - t);
	w[1] = 0.5f * (3.0f * t3 - 5.0f * t2 + 2.0f);
	w[2] = 0.5f * (-3.0f * t3 + 4.0f * t2 + t);
	w[3] = 0.5f * (t3 - t2);
}

void Ren_Flag_End(void)
{
	if (!s_flagOn)
	{
		return;
	}
	if (s_rndArenaGen != s_renPreciseGen)
	{
		s_rndArenaGen = s_renPreciseGen;
		s_rndArenaUsed = 0;
	}
	for (int c = 0; c < REN_FLAG_COLS - 1; c++)
	{
		for (int r = 0; r < REN_FLAG_ROWS - 1; r++)
		{
			const u32 *xy = (const u32 *)s_flagQuad[c][r];
			struct RenRoundNote *note;
			float *o;
			if (xy == NULL || s_rndArenaUsed + (REN_FLAG_N + 1) * (REN_FLAG_N + 1) * 2 > REN_ROUND_ARENA)
			{
				continue;
			}
			o = &s_rndArena[s_renPreciseGen & 1][s_rndArenaUsed];
			s_rndArenaUsed += (REN_FLAG_N + 1) * (REN_FLAG_N + 1) * 2;
			note = &s_rndNote[((size_t)xy >> 2) & (REN_ROUND_NOTES - 1)];
			note->prim = xy;
			note->sxy = CTR_ReadU32AlignedLE(xy);
			note->gen = s_renPreciseGen;
			note->n = REN_FLAG_N;
			note->pts = o;
			for (int j = 0; j <= REN_FLAG_N; j++)
			{
				for (int i = 0; i <= REN_FLAG_N; i++)
				{
					float wc[4], wr[4], x = 0.0f, y = 0.0f;
					Rnd_Catmull((float)i / (float)REN_FLAG_N, wc);
					Rnd_Catmull((float)j / (float)REN_FLAG_N, wr);
					for (int a = 0; a < 4; a++)
					{
						for (int b = 0; b < 4; b++)
						{
							int ca = c + a - 1, rb = r + b - 1;
							ca = (ca < 0) ? 0 : ((ca > REN_FLAG_COLS - 1) ? REN_FLAG_COLS - 1 : ca);
							rb = (rb < 0) ? 0 : ((rb > REN_FLAG_ROWS - 1) ? REN_FLAG_ROWS - 1 : rb);
							x += wc[a] * wr[b] * s_flagXy[ca][rb][0];
							y += wc[a] * wr[b] * s_flagXy[ca][rb][1];
						}
					}
					*o++ = x;
					*o++ = y;
				}
			}
		}
	}
}
