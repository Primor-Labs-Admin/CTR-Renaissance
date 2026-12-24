// Ambientação R03 (tropicais): geradores por código. Unidade: metros.
// Referências (só para medir forma e cor), em assets_hd/ambiente/ref/:
//   ENV_Ponte_Madeira_Corda_R03.glb, ENV_Ruina_Pedra_Musgo_R03.glb, ENV_Tronco_Caido_R03.glb
// Ainda sem gerador (não começados): env_bananeira, env_arvore_raizes, env_corais.
//
// lod: 0 = perto, 1 = médio, 2 = longe. Helpers deste arquivo: prefixo RenProcTrop_.

#define REN_PROC_TROP_PI 3.14159265f

// Acaso por chave: não depende de quantos vértices já foram emitidos, então os 3 LODs
// de uma mesma seed têm a mesma forma (RenProc_Rand avança a cada vértice por causa do colVar).
internal float RenProcTrop_R(unsigned seed, unsigned key, float lo, float hi)
{
	const unsigned h = RenProc_Hash(RenProc_Hash(seed * 2654435761u + 0x51ed27u) ^ (key * 0x9e3779b9u + 0x7f4a7c15u));
	return lo + (hi - lo) * ((float)(h & 0xffffffu) / 16777215.0f);
}

// ---- cor ---------------------------------------------------------------------
internal void RenProcTrop_Mix(float *col, unsigned rgb, float t)
{
	const float c[3] = {(float)((rgb >> 16) & 255u) / 255.0f, (float)((rgb >> 8) & 255u) / 255.0f, (float)(rgb & 255u) / 255.0f};
	t = RenClamp(t, 0.0f, 1.0f);
	for (int k = 0; k < 3; k++)
	{
		col[k] = col[k] + (c[k] - col[k]) * t;
	}
}
internal void RenProcTrop_Gain(float *col, float k)
{
	for (int i = 0; i < 3; i++)
	{
		col[i] = RenClamp(col[i] * k, 0.0f, 1.0f);
	}
}

// Veios de madeira: ruído esticado ao longo de `grain` (espaço do objeto).
typedef struct
{
	unsigned seed;
	RenVec3 grain;
	float freq;   // across the grain
	float amount; // brightness swing
} RenProcTropWood;

internal void RenProcTrop_WoodShade(RenProc *b, RenProcVert *v, void *user)
{
	const RenProcTropWood *w = (const RenProcTropWood *)user;
	const RenVec3 p = RenV3(v->pos[0], v->pos[1], v->pos[2]);
	const float along = RenV3Dot(p, w->grain);
	const RenVec3 q = RenV3Scale(RenV3Sub(p, RenV3Scale(w->grain, along * 0.88f)), w->freq);
	const float n = RenProc_Fbm(q.x, q.y, q.z, 2, w->seed);
	(void)b;
	RenProcTrop_Gain(v->col, 1.0f + w->amount * n);
}

// Corda torcida: listras helicoidais pelas uv do tubo (u em volta, v ao longo).
typedef struct
{
	float turns;
} RenProcTropRope;

internal void RenProcTrop_RopeShade(RenProc *b, RenProcVert *v, void *user)
{
	const RenProcTropRope *r = (const RenProcTropRope *)user;
	const float k = sinf(6.2831853f * (v->uv[0] * 2.0f + v->uv[1] * r->turns));
	(void)b;
	RenProcTrop_Gain(v->col, 1.0f + 0.16f * k);
}

// Musgo depois de emitir: pinta os vértices [v0, vc) virados para cima onde o ruído deixa.
// (As funções `shade` rodam antes das normais suaves existirem; por isso é um passe à parte.)
internal void RenProcTrop_MossPass(RenProc *b, int v0, unsigned moss, unsigned mossHi, float minUp, float freq, float cover, float yFrom, float yTo, unsigned seed)
{
	for (int i = v0; i < b->vc; i++)
	{
		RenProcVert *v = &b->v[i];
		const float n = RenProc_Fbm(v->pos[0] * freq, v->pos[1] * freq, v->pos[2] * freq, 3, seed) * 0.5f + 0.5f; // ~0..1
		const float up = RenClamp((v->nrm[1] - minUp) / (1.0f - minUp + 1e-4f) * 2.5f, 0.0f, 1.0f);
		const float hgt = (yTo > yFrom) ? RenClamp((v->pos[1] - yFrom) / (yTo - yFrom), 0.0f, 1.0f) : 1.0f;
		const float t = RenClamp((n - (1.0f - cover)) * 5.0f, 0.0f, 1.0f) * up * hgt;
		if (t > 0.0f)
		{
			const float hi = RenClamp(RenProc_Noise3(v->pos[0] * freq * 3.1f, v->pos[1] * freq * 3.1f, v->pos[2] * freq * 3.1f, seed + 77u) * 0.5f + 0.5f, 0.0f, 1.0f);
			float c[3] = {0, 0, 0};
			RenProcTrop_Mix(c, moss, 1.0f);
			RenProcTrop_Mix(c, mossHi, hi);
			for (int k = 0; k < 3; k++)
			{
				v->col[k] = v->col[k] + (c[k] - v->col[k]) * t;
			}
		}
	}
}

// ---- formas ------------------------------------------------------------------

// Viga/tábua de cantos arredondados de `a` até `c` (seção superelíptica, pontas chanfradas).
// halfW = meia largura (lateral), halfH = meia espessura (ao longo de upHint).
internal void RenProcTrop_Beam(RenProc *b, RenVec3 a, RenVec3 c, RenVec3 upHint, float halfW, float halfH, float power, int segs, int sides, float wobble, unsigned seed)
{
	RenProcRing r[24];
	const RenVec3 t = RenV3Norm(RenV3Sub(c, a));
	const RenVec3 up = RenV3Norm(RenV3Sub(upHint, RenV3Scale(t, RenV3Dot(upHint, t))));
	const RenVec3 right = RenV3Cross(up, t);
	const float len = RenV3Len(RenV3Sub(c, a));
	const float bev = fminf(halfW, halfH) * 0.35f;
	int n = 0;
	if (segs > 20)
	{
		segs = 20;
	}
	for (int i = -1; i <= segs + 1; i++)
	{
		const int end = (i < 0 || i > segs);
		const float f = RenClamp((float)i / (float)segs, 0.0f, 1.0f);
		const float d = end ? f * len : RenClamp(f * len, bev, len - bev);
		const float k = 1.0f + wobble * RenProc_Noise3(f * 3.0f + 1.7f, 4.2f, 9.1f, seed);
		r[n].c = RenV3Add(a, RenV3Scale(t, d));
		r[n].right = right;
		r[n].up = up;
		r[n].rx = (halfW - (end ? bev : 0.0f)) * k;
		r[n].rz = (halfH - (end ? bev : 0.0f)) * (1.0f + wobble * RenProc_Noise3(f * 3.0f + 5.3f, 1.2f, 2.1f, seed));
		r[n].power = power;
		n++;
	}
	RenProc_Loft(b, r, n, sides, 3);
}

// Laço fechado de corda (volta em torno de um poste), eixo +Y.
internal void RenProcTrop_Coil(RenProc *b, RenVec3 c, float radius, float tube, int segs, int sides)
{
	RenVec3 p[40];
	float rr[40];
	if (segs > 38)
	{
		segs = 38;
	}
	for (int i = 0; i <= segs; i++)
	{
		const float a = (float)i / (float)segs * 6.2831853f;
		p[i] = RenV3(c.x + cosf(a) * radius, c.y, c.z + sinf(a) * radius);
		rr[i] = tube;
	}
	RenProc_Tube(b, p, rr, segs + 1, sides, 0);
}


// Tubo de pele livre: raio e deslocamento axial dados por função de (t ao longo, ângulo).
// Serve para casca com sulcos, pontas lascadas, raízes. inward = faces para dentro (oco).
// caps: bit0 fecha o começo, bit1 fecha o fim (leque até um centro afundado capDepth).
typedef void (*RenProcTropSkinFn)(void *user, float t, float ang, float *radius, float *shift);

internal int RenProcTrop_Skin(RenProc *b, const RenVec3 *pts, int n, int sides, RenProcTropSkinFn fn, void *user, int inward, int caps, float capDepth)
{
	const int v0 = b->vc, i0 = b->ic;
	RenVec3 right, endPos[2][65], endT[2];
	if (n < 2 || sides < 3)
	{
		return v0;
	}
	if (sides > 64)
	{
		sides = 64;
	}
	{
		const RenVec3 t0 = RenV3Norm(RenV3Sub(pts[1], pts[0]));
		const RenVec3 ref = (fabsf(t0.y) < 0.9f) ? RenV3(0, 1, 0) : RenV3(1, 0, 0);
		right = RenV3Norm(RenV3Cross(ref, t0));
	}
	for (int i = 0; i < n; i++)
	{
		const RenVec3 t = RenV3Norm(RenV3Sub(pts[i + 1 < n ? i + 1 : i], pts[i > 0 ? i - 1 : i]));
		RenVec3 up;
		right = RenV3Norm(RenV3Sub(right, RenV3Scale(t, RenV3Dot(right, t))));
		up = RenV3Cross(t, right); // right x up = t
		for (int s = 0; s <= sides; s++)
		{
			const float ang = (float)(s % sides) / (float)sides * 6.2831853f;
			const RenVec3 rad = RenV3Add(RenV3Scale(right, cosf(ang)), RenV3Scale(up, sinf(ang)));
			float r = 0.1f, sh = 0.0f;
			RenVec3 p;
			fn(user, (float)i / (float)(n - 1), ang, &r, &sh);
			p = RenV3Add(pts[i], RenV3Add(RenV3Scale(rad, r), RenV3Scale(t, sh)));
			RenProc_Vert(b, p, rad, (float)s / (float)sides, (float)i / (float)(n - 1));
			if (i == 0)
				endPos[0][s] = p, endT[0] = t;
			if (i == n - 1)
				endPos[1][s] = p, endT[1] = t;
		}
	}
	for (int i = 0; i + 1 < n; i++)
	{
		for (int s = 0; s < sides; s++)
		{
			const int a = v0 + i * (sides + 1) + s, c = a + 1, d = a + sides + 1, e = d + 1;
			if (inward)
				RenProc_Quad(b, a, d, e, c);
			else
				RenProc_Quad(b, a, c, e, d);
		}
	}
	RenProc_SmoothNormals(b, v0, i0);
	for (int i = 0; i < n; i++) // costura
	{
		RenProcVert *a = &b->v[v0 + i * (sides + 1)], *c = &b->v[v0 + i * (sides + 1) + sides];
		const RenVec3 m = RenV3Norm(RenV3(a->nrm[0] + c->nrm[0], a->nrm[1] + c->nrm[1], a->nrm[2] + c->nrm[2]));
		a->nrm[0] = c->nrm[0] = m.x, a->nrm[1] = c->nrm[1] = m.y, a->nrm[2] = c->nrm[2] = m.z;
	}
	for (int end = 0; end < 2; end++)
	{
		if (caps & (1 << end))
		{
			const float sg = (end ? 1.0f : -1.0f) * (inward ? -1.0f : 1.0f); // para onde a tampa olha
			const RenVec3 nrm = RenV3Scale(endT[end], sg);
			const RenVec3 cpos = RenV3Sub(pts[end ? n - 1 : 0], RenV3Scale(nrm, capDepth));
			const int ci = b->vc, c0 = b->ic;
			RenProc_Vert(b, cpos, nrm, 0.5f, end ? 1.0f : 0.0f);
			for (int s = 0; s <= sides; s++)
			{
				RenProc_Vert(b, endPos[end][s], nrm, (float)s / (float)sides, end ? 1.0f : 0.0f);
			}
			for (int s = 0; s < sides; s++)
			{
				if (sg * (end ? 1.0f : -1.0f) > 0.0f ? end : !end)
					RenProc_Tri(b, ci, ci + 1 + s, ci + 2 + s);
				else
					RenProc_Tri(b, ci, ci + 2 + s, ci + 1 + s);
			}
			RenProc_SmoothNormals(b, ci, c0);
		}
	}
	return v0;
}

// Folha simples (lâmina de duas faces) saindo de `root` na direção `dir`, que cai `droop` na ponta.
internal void RenProcTrop_Leaf(RenProc *b, RenVec3 root, RenVec3 dir, float len, float width, float droop, int segs, float fold)
{
	RenVec3 sp[12];
	float w[12];
	const RenVec3 d = RenV3Norm(dir);
	RenVec3 side = RenV3Cross(d, RenV3(0, 1, 0));
	if (RenV3Len(side) < 0.05f)
	{
		side = RenV3(1, 0, 0);
	}
	side = RenV3Norm(side);
	if (segs > 11)
	{
		segs = 11;
	}
	for (int i = 0; i <= segs; i++)
	{
		const float u = (float)i / (float)segs;
		sp[i] = RenV3Add(root, RenV3Add(RenV3Scale(d, len * u), RenV3(0, -droop * len * u * u, 0)));
		w[i] = width * powf(fmaxf(0.0f, sinf(REN_PROC_TROP_PI * (0.04f + 0.96f * u))), 0.75f) * (1.0f - 0.35f * u) + 0.002f;
	}
	RenProc_Blade(b, sp, w, segs + 1, side, fold);
}

// Tufo de folhas: `count` folhas em roseta em volta de `root`.
internal void RenProcTrop_Sprout(RenProc *b, unsigned seed, unsigned key, RenVec3 root, int count, float len, float width, float lift, int segs)
{
	for (int i = 0; i < count; i++)
	{
		const float az = ((float)i + RenProcTrop_R(seed, key + (unsigned)i, -0.3f, 0.3f)) / (float)count * 6.2831853f + (float)(key % 7u);
		const float l = len * RenProcTrop_R(seed, key + 40u + (unsigned)i, 0.7f, 1.15f);
		const float up = lift * RenProcTrop_R(seed, key + 80u + (unsigned)i, 0.6f, 1.3f);
		const float g = RenProcTrop_R(seed, key + 120u + (unsigned)i, 0.85f, 1.15f);
		RenProc_Color(b, 0.24f * g, 0.62f * g, 0.16f * g);
		RenProcTrop_Leaf(b, root, RenV3(cosf(az), up, sinf(az)), l, width * l / len, 0.45f, segs, 0.25f);
	}
}

// ---- ponte de madeira e corda --------------------------------------------------
// 4 postes roliços com amarras, 2 travessas de cabeceira, 7 tábuas, 2 longarinas,
// corrimão de corda em catenária com 2 pendurais por lado.
REN_PROC_GEN(env_ponte_corda, "ENV_Ponte_Madeira_Corda_R03.glb", 2.0)
{
	const int postSides = (lod == 0) ? 14 : (lod == 1 ? 10 : 6);
	const int postRings = (lod == 0) ? 10 : (lod == 1 ? 6 : 3);
	const int plankSides = (lod == 0) ? 20 : (lod == 1 ? 8 : 4);
	const int plankSegs = (lod == 0) ? 6 : (lod == 1 ? 3 : 1);
	const int ropeSides = (lod == 0) ? 8 : (lod == 1 ? 6 : 3);
	const int ropeSegs = (lod == 0) ? 36 : (lod == 1 ? 16 : 6);
	const float deckY = 0.71f, postX = 0.90f, postZ = 1.98f;
	const float sag = RenProcTrop_R(seed, 1, 0.24f, 0.32f);
	RenProcTropWood wood = {seed, RenV3(0, 1, 0), 9.0f, 0.30f};
	RenProcTropRope rope = {22.0f};
	RenVec3 postTop[4];

	b->colVar = 0.03f;

	// postes
	for (int i = 0; i < 4; i++)
	{
		const float sx = (i & 1) ? 1.0f : -1.0f, sz = (i & 2) ? 1.0f : -1.0f;
		const float h = RenProcTrop_R(seed, 10 + (unsigned)i, 1.88f, 2.0f);
		const float leanX = RenProcTrop_R(seed, 20 + (unsigned)i, -0.02f, 0.02f), leanZ = RenProcTrop_R(seed, 30 + (unsigned)i, -0.02f, 0.02f);
		const float r0 = RenProcTrop_R(seed, 40 + (unsigned)i, 0.195f, 0.215f);
		const int v0 = b->vc;
		RenProcRing r[16];
		int n = 0;
		for (int k = -1; k <= postRings + 1; k++)
		{
			const int end = (k < 0 || k > postRings);
			const float f = RenClamp((float)k / (float)postRings, 0.0f, 1.0f);
			const float y = end ? f * h : RenClamp(f * h, 0.03f, h - 0.035f);
			const float wob = 1.0f + 0.05f * RenProc_Noise3(f * 4.0f, (float)i * 3.7f, 0.5f, seed);
			r[n].c = RenV3(sx * postX + leanX * y, y, sz * postZ + leanZ * y);
			r[n].right = RenV3(1, 0, 0);
			r[n].up = RenV3(0, 0, -1);
			r[n].rx = (r0 - (end ? 0.035f : 0.0f)) * wob * (1.0f - 0.04f * f);
			r[n].rz = (r0 - (end ? 0.035f : 0.0f)) * (2.0f - wob) * (1.0f - 0.04f * f);
			r[n].power = 2.5f;
			n++;
		}
		wood.grain = RenV3(0, 1, 0);
		wood.freq = 11.0f;
		b->shade = RenProcTrop_WoodShade;
		b->shadeUser = &wood;
		RenProc_Hex(b, 0x937350);
		RenProc_Loft(b, r, n, postSides, 3);
		b->shade = NULL;
		// topo mais claro (madeira cortada) e pé esverdeado
		for (int v = v0; v < b->vc; v++)
		{
			if (b->v[v].pos[1] > h - 0.02f)
			{
				RenProcTrop_Mix(b->v[v].col, 0xb89468, 0.8f);
			}
		}
		if (lod < 2)
		{
			RenProcTrop_MossPass(b, v0, 0x7f8a3a, 0x93a03c, -0.3f, 2.6f, 0.42f, 0.75f, 0.0f, seed + (unsigned)i);
		}
		postTop[i] = RenV3(sx * postX + leanX * 1.45f, 1.45f, sz * postZ + leanZ * 1.45f);

		// amarras: 3 voltas de corda
		b->shade = RenProcTrop_RopeShade;
		b->shadeUser = &rope;
		rope.turns = 9.0f;
		RenProc_Hex(b, 0xa8854f);
		for (int k = 0; k < ((lod == 2) ? 1 : 3); k++)
		{
			const float y = (lod == 2) ? 1.45f : 1.36f + 0.085f * (float)k;
			RenProcTrop_Coil(b, RenV3(sx * postX + leanX * y, y, sz * postZ + leanZ * y), r0 + ((lod == 2) ? 0.05f : 0.035f), (lod == 2) ? 0.11f : 0.05f, (lod == 0) ? 18 : (lod == 1 ? 10 : 6),
			                 (lod == 0) ? 6 : (lod == 1 ? 4 : 3));
		}
		b->shade = NULL;
	}

	// madeira deitada
	b->shade = RenProcTrop_WoodShade;
	b->shadeUser = &wood;
	// travessas de cabeceira (abraçam os postes, pontas para fora)
	wood.grain = RenV3(1, 0, 0);
	wood.freq = 8.0f;
	for (int e = 0; e < 2; e++)
	{
		const float z = e ? 1.96f : -1.96f;
		RenProc_Hex(b, 0x80603f);
		RenProcTrop_Beam(b, RenV3(-1.22f, deckY - 0.16f, z), RenV3(1.22f, deckY - 0.16f, z), RenV3(0, 1, 0), 0.25f, 0.16f, 7.0f, plankSegs, plankSides, 0.03f, seed + 40u + (unsigned)e);
	}
	// tábuas
	for (int k = 0; k < 7; k++)
	{
		const float z = -1.458f + 0.486f * (float)k + RenProcTrop_R(seed, 50 + (unsigned)k, -0.012f, 0.012f);
		const float tone = RenProcTrop_R(seed, 60 + (unsigned)k, 0.90f, 1.08f);
		const float yaw = RenProcTrop_R(seed, 70 + (unsigned)k, -0.012f, 0.012f);
		const float hw = RenProcTrop_R(seed, 80 + (unsigned)k, 0.205f, 0.228f);
		const int pv0 = b->vc;
		RenProc_Color(b, 0.66f * tone, 0.49f * tone, 0.37f * tone);
		RenProcTrop_Beam(b, RenV3(-0.94f, deckY - 0.065f, z - yaw), RenV3(0.94f, deckY - 0.065f + RenProcTrop_R(seed, 90 + (unsigned)k, -0.01f, 0.01f), z + yaw), RenV3(0, 1, 0), hw, 0.065f, 7.0f, plankSegs,
		                 plankSides, 0.035f, seed + 50u + (unsigned)k);
		for (int v = pv0; v < b->vc; v++) // laterais e fundo escuros: as frestas leem como sombra
		{
			RenProcTrop_Gain(b->v[v].col, 0.62f + 0.38f * RenClamp((b->v[v].pos[1] - (deckY - 0.10f)) / 0.07f, 0.0f, 1.0f));
		}
	}
	// longarinas
	wood.grain = RenV3(0, 0, 1);
	RenProc_Hex(b, 0x66492f);
	for (int s = 0; s < 2; s++)
	{
		const float x = s ? 0.56f : -0.56f;
		RenProcTrop_Beam(b, RenV3(x, deckY - 0.25f, -1.75f), RenV3(x, deckY - 0.25f, 1.75f), RenV3(0, 1, 0), 0.10f, 0.12f, 7.0f, plankSegs, plankSides, 0.02f, seed + 60u + (unsigned)s);
	}
	b->shade = NULL;

	// parafusos das cabeceiras
	if (lod == 0)
	{
		RenProc_Material(b, REN_PM_METAL);
		RenProc_Hex(b, 0x8a8478);
		for (int i = 0; i < 4; i++)
		{
			const float sx = (i & 1) ? 1.0f : -1.0f, sz = (i & 2) ? 1.0f : -1.0f;
			RenProc_Blob(b, RenV3(sx * 1.225f, deckY - 0.16f, sz * 1.96f), RenV3(0.03f, 0.05f, 0.05f), 4, 8, 0.0f, 1.0f, seed);
			RenProc_Blob(b, RenV3(sx * 1.08f, deckY - 0.16f, sz * 2.215f), RenV3(0.05f, 0.05f, 0.03f), 4, 8, 0.0f, 1.0f, seed);
		}
		RenProc_Material(b, REN_PM_MATTE);
	}

	// corrimão de corda: catenária de poste a poste + 2 pendurais por lado
	b->shade = RenProcTrop_RopeShade;
	b->shadeUser = &rope;
	RenProc_Hex(b, 0xa8854f);
	for (int s = 0; s < 2; s++)
	{
		const RenVec3 a = postTop[s], c = postTop[s + 2];
		RenVec3 p[40];
		float rr[40];
		const float hang[2] = {0.37f, 0.88f};
		for (int i = 0; i <= ropeSegs; i++)
		{
			const float f = (float)i / (float)ropeSegs;
			const float u = 2.0f * f - 1.0f;
			p[i] = RenV3Lerp(a, c, f);
			p[i].y -= sag * (1.0f - u * u) * (1.0f + 0.25f * u); // o ponto mais baixo cai um pouco para a frente
			p[i].x += ((s ? 1.0f : -1.0f) * -0.03f) * (1.0f - u * u);
			rr[i] = 0.062f;
		}
		rope.turns = 24.0f;
		b->wind = 0.0f;
		RenProc_Tube(b, p, rr, ropeSegs + 1, ropeSides, 0);
		for (int k = 0; k < 2; k++)
		{
			const float ft = hang[k] * (float)ropeSegs;
			const int i0 = (int)ft < ropeSegs ? (int)ft : ropeSegs - 1;
			const RenVec3 top = RenV3Lerp(p[i0], p[i0 + 1], ft - (float)i0);
			const RenVec3 bot = RenV3(top.x + (s ? 0.06f : -0.06f), deckY - 0.10f, top.z);
			rope.turns = 5.0f;
			RenProc_Cyl(b, RenV3(top.x, top.y + 0.05f, top.z), bot, 0.045f, 0.045f, ropeSides, 2);
			if (lod < 2)
			{
				// nó no corrimão e laço na tábua
				RenProc_Blob(b, top, RenV3(0.085f, 0.095f, 0.10f), 5, 8, 0.0f, 1.0f, seed);
				RenProc_Blob(b, RenV3(bot.x, deckY - 0.04f, bot.z), RenV3(0.07f, 0.09f, 0.08f), 5, 8, 0.0f, 1.0f, seed);
			}
		}
	}
	b->shade = NULL;
}

// ---- tronco caído -------------------------------------------------------------
// Tronco oco deitado, casca em placas, pontas lascadas, toco de galho, musgo, brotos e orelhas-de-pau.
typedef struct
{
	unsigned seed;
	float r0, r1;   // raio no começo / fim
	float ridge;    // altura das placas de casca
	float jag0, jag1; // lascas nas pontas (metros)
	float scale;    // multiplicador (parede interna do oco)
	float plates;   // quantas placas em volta
} RenProcTropBark;

internal float RenProcTrop_BarkRidge(const RenProcTropBark *k, float t, float ang)
{
	// placas compridas: faixas em volta, onduladas ao longo, com sulco estreito entre elas
	const float wob = RenProc_Noise3(t * 3.0f, cosf(ang) * 1.3f, sinf(ang) * 1.3f, k->seed + 11u) * 1.6f;
	const float f = fabsf(sinf(ang * k->plates * 0.5f + wob));
	return powf(f, 0.6f); // 0 no sulco, 1 no meio da placa
}

internal void RenProcTrop_BarkFn(void *user, float t, float ang, float *radius, float *shift)
{
	const RenProcTropBark *k = (const RenProcTropBark *)user;
	const float base = RenLerp(k->r0, k->r1, t);
	const float lump = RenProc_Fbm(t * 2.2f + 3.1f, cosf(ang) * 0.9f, sinf(ang) * 0.9f, 2, k->seed + 3u);
	const float jn = RenClamp(RenProc_Noise3(cosf(ang) * 4.6f, sinf(ang) * 4.6f, 7.7f, k->seed + 5u) * 0.9f + 0.5f, 0.0f, 1.0f);
	*radius = (base * (1.0f + 0.10f * lump) + k->ridge * (RenProcTrop_BarkRidge(k, t, ang) - 0.6f)) * k->scale;
	*shift = 0.0f;
	if (t < 0.001f)
		*shift = -k->jag0 * jn * jn;
	if (t > 0.999f)
		*shift = k->jag1 * jn * jn;
}

// Pinta casca já emitida por RenProcTrop_Skin: placas claras, sulcos escuros, pontas de madeira clara.
internal void RenProcTrop_BarkPaint(RenProc *b, int v0, int v1, const RenProcTropBark *k, unsigned groove, unsigned wood, float endLen)
{
	for (int i = v0; i < v1; i++)
	{
		RenProcVert *v = &b->v[i];
		const float t = v->uv[1], ang = v->uv[0] * 6.2831853f;
		const float rd = RenProcTrop_BarkRidge(k, t, ang);
		const float e = fminf(t, 1.0f - t);
		RenProcTrop_Mix(v->col, groove, (1.0f - rd) * 0.85f);
		RenProcTrop_Gain(v->col, 1.0f + 0.16f * RenProc_Noise3(v->pos[0] * 5.0f, v->pos[1] * 5.0f, v->pos[2] * 5.0f, k->seed + 21u));
		if (endLen > 0.0f)
		{
			RenProcTrop_Mix(v->col, wood, RenClamp(1.0f - e / endLen, 0.0f, 1.0f) * 0.8f);
		}
	}
}

REN_PROC_GEN(env_tronco_caido, "ENV_Tronco_Caido_R03.glb", 1.4)
{
	const int rings = (lod == 0) ? 22 : (lod == 1 ? 12 : 6);
	const int sides = (lod == 0) ? 28 : (lod == 1 ? 14 : 8);
	const RenVec3 A = RenV3(-1.29f, 0.32f, 0.26f), B = RenV3(1.30f, 0.53f + RenProcTrop_R(seed, 1, -0.04f, 0.04f), -0.37f);
	const RenVec3 axis = RenV3Norm(RenV3Sub(B, A));
	const float bend = RenProcTrop_R(seed, 2, -0.05f, 0.05f);
	RenProcTropBark bark = {seed, 0.285f, 0.325f, 0.06f, 0.26f, 0.22f, 1.0f, 7.0f};
	RenVec3 pts[24];
	int v0, v1, vin;
	const int hollowFrom = rings * 5 / 8;

	b->colVar = 0.04f;
	for (int i = 0; i < rings; i++)
	{
		const float t = (float)i / (float)(rings - 1);
		pts[i] = RenV3Lerp(A, B, t);
		pts[i].y += 0.03f * sinf(t * REN_PROC_TROP_PI);
		pts[i].z += bend * sinf(t * REN_PROC_TROP_PI);
	}
	if (lod == 2)
	{
		bark.ridge = 0.02f;
	}
	// casca
	RenProc_Hex(b, 0x9c7150);
	v0 = RenProcTrop_Skin(b, pts, rings, sides, RenProcTrop_BarkFn, &bark, 0, 1, 0.10f);
	v1 = b->vc;
	RenProcTrop_BarkPaint(b, v0, v1, &bark, 0x4a3522, 0xc09672, 0.11f);
	RenProcTrop_MossPass(b, v0, 0x7f9414, 0xa2b41c, 0.30f, 1.5f, 0.47f, 0.0f, 0.0f, seed + 9u);
	// miolo quebrado da ponta fechada
	for (int i = v0; i < v1; i++)
	{
		if (b->v[i].uv[1] <= 0.0f && b->v[i].uv[0] == 0.5f)
		{
			RenProcTrop_Mix(b->v[i].col, 0x8a5c3a, 1.0f);
		}
	}
	// oco na ponta +X: parede interna escura + boca
	{
		RenProcTropBark in = bark;
		const int n = rings - hollowFrom;
		in.scale = 0.74f;
		in.ridge = 0.0f;
		RenProc_Hex(b, 0x2e1e12);
		vin = RenProcTrop_Skin(b, &pts[hollowFrom], n, sides, RenProcTrop_BarkFn, &in, 1, 1, -0.02f);
		for (int i = vin; i < b->vc; i++) // escurece para o fundo
		{
			RenProcTrop_Gain(b->v[i].col, 0.35f + 1.4f * b->v[i].uv[1] * b->v[i].uv[1]);
		}
		// boca: anel entre a última volta de fora e a de dentro
		{
			const int ro = v0 + (rings - 1) * (sides + 1), ri = vin + (n - 1) * (sides + 1);
			const int m0 = b->vc;
			for (int s = 0; s <= sides; s++)
			{
				RenProc_Vert(b, RenV3(b->v[ro + s].pos[0], b->v[ro + s].pos[1], b->v[ro + s].pos[2]), axis, 0, 0);
				RenProc_Vert(b, RenV3(b->v[ri + s].pos[0], b->v[ri + s].pos[1], b->v[ri + s].pos[2]), axis, 0, 0);
				RenProcTrop_Mix(b->v[b->vc - 2].col, 0xc09672, 1.0f);
				RenProcTrop_Mix(b->v[b->vc - 1].col, 0x6a4428, 1.0f);
			}
			for (int s = 0; s < sides; s++)
			{
				const int a = m0 + s * 2;
				RenProc_Quad(b, a, a + 2, a + 3, a + 1);
			}
		}
	}
	// toco de galho quebrado
	{
		const int bn = (lod == 0) ? 7 : (lod == 1 ? 5 : 3);
		const int bs = (lod == 0) ? 14 : (lod == 1 ? 9 : 6);
		RenProcTropBark br = {seed + 50u, 0.20f, 0.085f, 0.03f, 0.0f, 0.16f, 1.0f, 6.0f};
		RenVec3 bp[8];
		const float lean = RenProcTrop_R(seed, 3, 0.85f, 1.15f);
		int bv0;
		for (int i = 0; i < bn; i++)
		{
			const float t = (float)i / (float)(bn - 1);
			bp[i] = RenV3(0.58f + 0.42f * lean * t * (0.5f + 0.5f * t), 0.62f + 0.64f * t, -0.20f + 0.10f * t);
		}
		RenProc_Hex(b, 0x9c7150);
		bv0 = RenProcTrop_Skin(b, bp, bn, bs, RenProcTrop_BarkFn, &br, 0, 2, 0.06f);
		RenProcTrop_BarkPaint(b, bv0, b->vc, &br, 0x4a3522, 0xc9a07a, 0.0f);
		for (int i = bv0; i < b->vc; i++)
		{
			RenProcTrop_Mix(b->v[i].col, 0xc9a07a, RenClamp((b->v[i].uv[1] - 0.72f) * 4.0f, 0.0f, 1.0f));
		}
		RenProcTrop_MossPass(b, bv0, 0x7f9414, 0xa2b41c, -0.2f, 1.5f, 0.45f, 0.95f, 0.6f, seed + 10u);
	}
	// almofadas de musgo
	{
		const float mt[4] = {0.22f, 0.40f, 0.66f, 0.86f};
		const int n = (lod == 2) ? 2 : 4;
		for (int i = 0; i < n; i++)
		{
			const RenVec3 c = RenV3Lerp(A, B, mt[i] + RenProcTrop_R(seed, 10u + (unsigned)i, -0.03f, 0.03f));
			const float side = (i & 1) ? -0.10f : 0.12f;
			RenProc_Hex(b, 0x8ea416);
			b->colVar = 0.10f;
			RenProc_Blob(b, RenV3(c.x, c.y + 0.26f, c.z + side), RenV3(0.30f, 0.085f, 0.20f), (lod == 0) ? 6 : 4, (lod == 0) ? 12 : 7, 0.25f, 2.0f, seed + (unsigned)i);
		}
		b->colVar = 0.04f;
	}
	// orelhas-de-pau
	if (lod < 2)
	{
		const float ft[4] = {0.20f, 0.25f, 0.29f, 0.52f};
		for (int i = 0; i < 4; i++)
		{
			const RenVec3 c = RenV3Lerp(A, B, ft[i]);
			const float r = RenProcTrop_R(seed, 20u + (unsigned)i, 0.07f, 0.11f);
			RenProc_Hex(b, (i & 1) ? 0xd9a070 : 0xc98850);
			RenProc_Blob(b, RenV3(c.x, c.y - 0.10f + 0.07f * (float)(i % 3), c.z + 0.29f), RenV3(r, r * 0.38f, r * 0.9f), (lod == 0) ? 5 : 3, (lod == 0) ? 10 : 6, 0.0f, 1.0f, seed);
		}
	}
	// brotos
	{
		const int segs = (lod == 0) ? 4 : (lod == 1 ? 3 : 2);
		RenProc_Material(b, REN_PM_FOLIAGE);
		b->wind = 0.6f;
		b->colVar = 0.06f;
		RenProcTrop_Sprout(b, seed, 300, RenV3(-0.88f, 0.66f, 0.12f), (lod == 2) ? 3 : 5, 0.36f, 0.085f, 1.3f, segs);
		RenProcTrop_Sprout(b, seed, 330, RenV3(0.98f, 0.80f, -0.30f), (lod == 2) ? 3 : 4, 0.24f, 0.06f, 0.9f, segs);
		if (lod < 2)
		{
			RenProcTrop_Sprout(b, seed, 360, RenV3(-1.12f, 0.12f, 0.60f), 5, 0.26f, 0.07f, 0.5f, segs);
			RenProcTrop_Sprout(b, seed, 390, RenV3(0.02f, 0.20f, 0.42f), 4, 0.22f, 0.06f, 0.6f, segs);
			RenProcTrop_Sprout(b, seed, 420, RenV3(0.52f, 0.74f, -0.02f), 3, 0.17f, 0.05f, 0.7f, segs);
		}
		b->wind = 0.0f;
		RenProc_Material(b, REN_PM_MATTE);
	}
}
// ---- ruína de pedra com musgo ---------------------------------------------------
// Pilar de cantaria, pilastra com capitel, arco quebrado, muro baixo, entulho e cipó.

// Mosqueado da pedra (espaço do objeto).
internal void RenProcTrop_StoneShade(RenProc *b, RenProcVert *v, void *user)
{
	const unsigned seed = *(const unsigned *)user;
	const float n = RenProc_Fbm(v->pos[0] * 3.1f, v->pos[1] * 3.1f, v->pos[2] * 3.1f, 3, seed + 5u);
	(void)b;
	RenProcTrop_Gain(v->col, 1.0f + 0.14f * n);
}

// Bloco de cantos chanfrados num referencial qualquer: base em `base`, cresce `h` ao longo de `axis`.
// lod 2 = só 4 lados (caixa simples).
internal void RenProcTrop_Block(RenProc *b, RenVec3 base, RenVec3 right, RenVec3 axis, float hx, float h, float hz, float bevel, float power, int lod)
{
	RenProcRing r[4];
	const RenVec3 up = RenV3Cross(axis, right); // right x up = axis
	const float bv = fminf(bevel, fminf(h * 0.3f, fminf(hx, hz) * 0.4f));
	const float ds[4] = {0.0f, bv, h - bv, h};
	const int sides = (lod == 0) ? 12 : (lod == 1 ? 8 : 4);
	if (lod >= 2)
	{
		// caixa de faces planas, sem fundo (10 triângulos)
		const RenVec3 ax[3] = {right, up, axis}; // right x up = axis
		const float he[3] = {hx, hz, h * 0.5f};
		const RenVec3 c = RenV3Add(base, RenV3Scale(axis, h * 0.5f));
		for (int f = 0; f < 5; f++)
		{
			// faces: +right, -right, +up, -up, +axis
			const int an = f / 2;
			const float sg = (f == 1 || f == 3) ? -1.0f : 1.0f;
			const int au = (an + 1) % 3, aw = (an + 2) % 3; // ax[au] x ax[aw] = ax[an]
			const RenVec3 n = RenV3Scale(ax[an], sg), u = RenV3Scale(ax[au], sg), w = ax[aw];
			const int v0 = b->vc;
			const float su[4] = {-1, 1, 1, -1}, sw[4] = {-1, -1, 1, 1};
			for (int k = 0; k < 4; k++)
			{
				RenProc_Vert(b, RenV3Add(c, RenV3Add(RenV3Scale(n, he[an]), RenV3Add(RenV3Scale(u, su[k] * he[au]), RenV3Scale(w, sw[k] * he[aw])))), n, su[k] * 0.5f + 0.5f, sw[k] * 0.5f + 0.5f);
			}
			RenProc_Quad(b, v0, v0 + 1, v0 + 2, v0 + 3);
		}
		return;
	}
	for (int i = 0; i < 4; i++)
	{
		const float inset = (i == 0 || i == 3) ? bv * 0.9f : 0.0f;
		r[i].c = RenV3Add(base, RenV3Scale(axis, ds[i]));
		r[i].right = right;
		r[i].up = up;
		r[i].rx = hx - inset;
		r[i].rz = hz - inset;
		r[i].power = power;
	}
	if (lod == 1)
	{
		r[1] = r[2], r[2] = r[3]; // sem o chanfro de baixo
		RenProc_Loft(b, r, 3, sides, 3);
		return;
	}
	RenProc_Loft(b, r, 4, sides, 3);
}

internal void RenProcTrop_StoneTone(RenProc *b, unsigned seed, unsigned key)
{
	const float tone = RenProcTrop_R(seed, key, 0.82f, 1.10f);
	const float warm = RenProcTrop_R(seed, key + 7777u, -0.025f, 0.03f);
	RenProc_Color(b, (0.635f + warm) * tone, 0.58f * tone, (0.51f - warm) * tone);
}

// Parede/pilar de cantaria: fiadas de 2x2 blocos com as juntas desencontradas.
internal void RenProcTrop_Masonry(RenProc *b, unsigned seed, unsigned key, float x0, float x1, float z0, float z1, float y0, float y1, int courses, int lod)
{
	const float ch = (y1 - y0) / (float)courses;
	const float gap = 0.012f;
	if (lod >= 2)
	{
		const int n = (courses + 1) / 2;
		for (int c = 0; c < n; c++)
		{
			const float ya = y0 + (y1 - y0) * (float)c / (float)n, yb = y0 + (y1 - y0) * (float)(c + 1) / (float)n;
			const float push = RenProcTrop_R(seed, key + (unsigned)c * 16u + 4u, -0.02f, 0.02f);
			RenProcTrop_StoneTone(b, seed, key + (unsigned)c * 16u + 8u);
			RenProcTrop_Block(b, RenV3((x0 + x1) * 0.5f, ya, (z0 + z1) * 0.5f), RenV3(1, 0, 0), RenV3(0, 1, 0), (x1 - x0) * 0.5f + push, yb - ya, (z1 - z0) * 0.5f - push, 0.0f, 5.0f, 2);
		}
		return;
	}
	// miolo escuro: o que aparece nas juntas
	RenProc_Hex(b, 0x57503f);
	RenProc_Box(b, RenV3((x0 + x1) * 0.5f, (y0 + y1) * 0.5f, (z0 + z1) * 0.5f), RenV3((x1 - x0) * 0.5f - 0.05f, (y1 - y0) * 0.5f - 0.02f, (z1 - z0) * 0.5f - 0.05f), 0.0f);
	for (int c = 0; c < courses; c++)
	{
		const unsigned ck = key + (unsigned)c * 16u;
		const float jx = RenLerp(x0, x1, ((c & 1) ? 0.36f : 0.60f) + RenProcTrop_R(seed, ck + 1, -0.06f, 0.06f));
		const float jz = RenLerp(z0, z1, ((c & 1) ? 0.62f : 0.40f) + RenProcTrop_R(seed, ck + 2, -0.06f, 0.06f));
		for (int k = 0; k < 4; k++)
		{
			// lod 1: só 2 blocos por fiada, alternando o eixo da junta
			const int splitX = (lod == 0) || !(c & 1), splitZ = (lod == 0) || (c & 1);
			const float xa = !splitX ? x0 : ((k & 1) ? jx : x0), xb = !splitX ? x1 : ((k & 1) ? x1 : jx);
			const float za = !splitZ ? z0 : ((k & 2) ? jz : z0), zb = !splitZ ? z1 : ((k & 2) ? z1 : jz);
			if ((!splitX && (k & 1)) || (!splitZ && (k & 2)))
			{
				continue;
			}
			const float push = RenProcTrop_R(seed, ck + 4 + (unsigned)k, -0.015f, 0.02f); // blocos saltam ou afundam um pouco
			const float cx = (xa + xb) * 0.5f + ((k & 1) ? push : -push), cz = (za + zb) * 0.5f + ((k & 2) ? push : -push);
			RenProcTrop_StoneTone(b, seed, ck + 8 + (unsigned)k);
			RenProcTrop_Block(b, RenV3(cx, y0 + (float)c * ch + gap * 0.5f, cz), RenV3(1, 0, 0), RenV3(0, 1, 0), (xb - xa) * 0.5f - gap, ch - gap, (zb - za) * 0.5f - gap, 0.035f, 12.0f, lod);
		}
	}
}

// Tapete de musgo: laje baixa e ondulada que transborda um pouco da pedra.
internal void RenProcTrop_MossCap(RenProc *b, unsigned seed, RenVec3 base, float hx, float hz, float thick, int lod)
{
	const int sides = (lod == 0) ? 20 : (lod == 1 ? 10 : 6);
	const int v0 = b->vc;
	RenProcRing r[4];
	const float ys[4] = {-thick * 0.9f, 0.0f, thick * 0.75f, thick};
	const float in[4] = {0.02f, -0.025f, 0.03f, 0.16f};
	for (int i = 0; i < 4; i++)
	{
		r[i].c = RenV3(base.x, base.y + ys[i], base.z);
		r[i].right = RenV3(1, 0, 0);
		r[i].up = RenV3(0, 0, -1);
		r[i].rx = hx - in[i];
		r[i].rz = hz - in[i];
		r[i].power = 4.0f;
	}
	RenProc_Hex(b, 0x8fa12a);
	RenProc_Loft(b, r, 4, sides, 2);
	for (int i = v0; i < b->vc; i++)
	{
		RenProcVert *v = &b->v[i];
		const float n = RenProc_Fbm(v->pos[0] * 2.7f, v->pos[1] * 2.7f, v->pos[2] * 2.7f, 2, seed + 31u);
		if (v->pos[1] < base.y - thick * 0.5f) // franja: desce em gotas irregulares
		{
			v->pos[1] -= fmaxf(0.0f, n + 0.25f) * 0.22f;
			RenProcTrop_Mix(v->col, 0x6f8a22, 0.7f);
		}
		else
		{
			v->pos[1] += n * thick * 0.35f;
			RenProcTrop_Mix(v->col, 0xa9b832, RenClamp(n * 1.5f + 0.4f, 0.0f, 1.0f) * 0.6f);
		}
	}
}

REN_PROC_GEN(env_ruina_musgo, "ENV_Ruina_Pedra_Musgo_R03.glb", 3.5)
{
	const RenVec3 X = RenV3(1, 0, 0), Y = RenV3(0, 1, 0);
	unsigned shadeSeed = seed;
	const int stone0 = b->vc;
	int stone1;
	const float archCx = 1.37f, archCy = 2.02f, archRi = 0.82f, archRo = 1.17f, archZ = -0.85f, archHz = 0.37f;
	const int vouss = 7;

	b->colVar = 0.025f;
	b->shade = RenProcTrop_StoneShade;
	b->shadeUser = &shadeSeed;

	// soco: pedras largas ao pé
	if (lod < 2)
	{
		const float px[5] = {-1.50f, -0.62f, 0.26f, -1.56f, 0.30f}, pz[5] = {-0.96f, -0.90f, -0.96f, -0.98f, -0.90f};
		const float hx[5] = {0.43f, 0.50f, 0.36f, 0.0f, 0.0f}, hz[5] = {0.50f, 0.55f, 0.50f, 0.0f, 0.0f};
		for (int i = 0; i < 3; i++)
		{
			RenProcTrop_StoneTone(b, seed, 900u + (unsigned)i);
			RenProcTrop_Block(b, RenV3(px[i], 0.0f, pz[i]), X, Y, hx[i], 0.26f, hz[i], 0.06f, 4.5f, lod);
		}
	}
	// muro baixo (esquerda) e degrau encostado no pilar
	RenProcTrop_Masonry(b, seed, 100, -1.90f, -1.04f, -1.43f, -0.52f, 0.0f, 1.68f, 4, lod);
	RenProcTrop_StoneTone(b, seed, 180);
	RenProcTrop_Block(b, RenV3(-1.24f, 1.68f, -0.82f), X, Y, 0.22f, 0.58f, 0.30f, 0.05f, 5.0f, lod);
	// pilar
	RenProcTrop_Masonry(b, seed, 200, -1.05f, 0.10f, -1.40f, -0.42f, 0.0f, 3.24f, 9, lod);
	RenProcTrop_StoneTone(b, seed, 380);
	RenProcTrop_Block(b, RenV3(-0.48f, 3.24f, -0.91f), X, Y, 0.66f, 0.20f, 0.56f, 0.06f, 4.5f, lod);
	// pilastra do arco + capitel
	{
		const int n = (lod >= 2) ? 1 : 5;
		for (int i = 0; i < n; i++)
		{
			const float h = 1.84f / (float)n;
			RenProcTrop_StoneTone(b, seed, 400u + (unsigned)i);
			RenProcTrop_Block(b, RenV3(0.33f + RenProcTrop_R(seed, 410u + (unsigned)i, -0.012f, 0.012f), (float)i * h + 0.006f, archZ), X, Y, 0.235f, h - 0.012f, 0.36f, 0.045f, 4.5f, lod);
		}
		RenProcTrop_StoneTone(b, seed, 420);
		RenProcTrop_Block(b, RenV3(0.36f, 1.84f, archZ), X, Y, 0.31f, 0.17f, 0.43f, 0.06f, 3.0f, lod);
	}
	// aduelas do arco: de 180 graus (nascença) até 45 graus depois do fecho, onde quebrou
	for (int i = 0; i < vouss; i++)
	{
		const float a0 = REN_PROC_TROP_PI - (float)i * (REN_PROC_TROP_PI * 0.70f / (float)vouss);
		const float a1 = REN_PROC_TROP_PI - (float)(i + 1) * (REN_PROC_TROP_PI * 0.70f / (float)vouss);
		const float am = (a0 + a1) * 0.5f;
		const float drop = (i == vouss - 1) ? 0.20f : (i == vouss - 2 ? 0.07f : 0.0f); // as duas últimas escorregaram
		const RenVec3 rad = RenV3(cosf(am), sinf(am), 0.0f), tan = RenV3(-sinf(am), cosf(am), 0.0f);
		const RenVec3 base = RenV3(archCx + rad.x * archRi, archCy + rad.y * archRi - drop, archZ);
		const float hw = (archRi + archRo) * 0.5f * (a0 - a1) * 0.5f - 0.008f;
		RenProcTrop_StoneTone(b, seed, 500u + (unsigned)i);
		// right = tangente, axis = radial; o bloco cresce para fora
		RenProcTrop_Block(b, base, tan, rad, hw, archRo - archRi, archHz + 0.04f + RenProcTrop_R(seed, 520u + (unsigned)i, -0.015f, 0.02f), 0.035f, 10.0f, lod);
	}
	// tímpano: enchimento entre o pilar e o extradorso, e fiada de cima
	{
		const float ya[3] = {2.30f, 2.62f, 2.94f}, yb[3] = {2.62f, 2.94f, 3.20f};
		for (int i = 0; i < 3; i++)
		{
			const float ym = (ya[i] + yb[i]) * 0.5f;
			const float dy = ym - archCy;
			const float xr = archCx - sqrtf(fmaxf(0.0f, archRo * archRo - dy * dy)) + 0.06f;
			const int parts = (i == 2 && lod < 2) ? 2 : 1;
			for (int k = 0; k < parts; k++)
			{
				const float xa = RenLerp(0.10f, xr, (float)k / (float)parts), xb = RenLerp(0.10f, xr, (float)(k + 1) / (float)parts);
				RenProcTrop_StoneTone(b, seed, 600u + (unsigned)(i * 4 + k));
				RenProcTrop_Block(b, RenV3((xa + xb) * 0.5f, ya[i] + 0.006f, archZ), X, Y, (xb - xa) * 0.5f - 0.008f, yb[i] - ya[i] - 0.012f, archHz - 0.02f, 0.035f, 10.0f, lod);
			}
		}
	}
	// entulho na frente: blocos caídos, tortos, descendo para +Z
	{
		// x, y0, z, hx, h, hz, yaw, tombo
		const float rub[10][8] = {
		    {-1.12f, 0.00f, -0.12f, 0.40f, 0.62f, 0.34f, 0.10f, 0.00f},  {-0.62f, 0.00f, 0.02f, 0.26f, 0.52f, 0.40f, -0.12f, 0.03f},
		    {-1.02f, 0.60f, -0.10f, 0.42f, 0.60f, 0.33f, -0.08f, -0.05f}, {-0.98f, 0.00f, 0.50f, 0.42f, 0.55f, 0.26f, 0.20f, 0.06f},
		    {-0.86f, 0.52f, 0.36f, 0.33f, 0.42f, 0.30f, 0.30f, 0.10f},   {-0.74f, 0.00f, 0.98f, 0.30f, 0.50f, 0.20f, -0.25f, 0.16f},
		    {-0.80f, 0.00f, 1.30f, 0.27f, 0.30f, 0.15f, 0.12f, -0.10f},  {-1.36f, 0.00f, 0.42f, 0.16f, 0.36f, 0.20f, 0.5f, 0.12f},
		    {-0.52f, 0.00f, 0.56f, 0.14f, 0.26f, 0.17f, -0.5f, -0.1f},   {-0.60f, 0.50f, -0.16f, 0.22f, 0.36f, 0.24f, 0.2f, 0.0f},
		};
		const int n = (lod >= 2) ? 7 : 10;
		for (int i = 0; i < n; i++)
		{
			const float yaw = rub[i][6] + RenProcTrop_R(seed, 700u + (unsigned)i, -0.10f, 0.10f);
			const float tip = rub[i][7] + RenProcTrop_R(seed, 720u + (unsigned)i, -0.03f, 0.03f);
			const RenVec3 right = RenV3(cosf(yaw), 0, -sinf(yaw));
			const RenVec3 axis = RenV3Norm(RenV3(sinf(yaw) * tip, 1.0f, cosf(yaw) * tip));
			const RenVec3 rr = RenV3Norm(RenV3Sub(right, RenV3Scale(axis, RenV3Dot(right, axis))));
			RenProcTrop_StoneTone(b, seed, 740u + (unsigned)i);
			RenProcTrop_Block(b, RenV3(rub[i][0], rub[i][1], rub[i][2]), rr, axis, rub[i][3], rub[i][4], rub[i][5], 0.06f, 4.0f, lod);
		}
	}
	b->shade = NULL;
	stone1 = b->vc;
	// pé mais escuro e úmido; musgo nas faces de cima e escorrido perto dos topos
	for (int i = stone0; i < stone1; i++)
	{
		RenProcTrop_Gain(b->v[i].col, 0.86f + 0.14f * RenClamp(b->v[i].pos[1] / 0.9f, 0.0f, 1.0f));
	}
	RenProcTrop_MossPass(b, stone0, 0x7f9426, 0xa2b02e, 0.45f, 1.6f, 0.50f, 0.0f, 0.0f, seed + 3u);
	RenProcTrop_MossPass(b, stone0, 0x6f8424, 0x8c9c2a, -0.35f, 1.3f, 0.24f, 0.0f, 0.0f, seed + 4u);

	// tapetes de musgo
	RenProc_Material(b, REN_PM_MATTE);
	b->colVar = 0.05f;
	RenProcTrop_MossCap(b, seed, RenV3(-0.48f, 3.44f, -0.91f), 0.68f, 0.58f, 0.09f, lod);
	RenProcTrop_MossCap(b, seed + 1u, RenV3(0.90f, 3.17f, archZ), 0.80f, 0.40f, 0.06f, lod);
	if (lod < 2)
	{
		RenProcTrop_MossCap(b, seed + 2u, RenV3(-1.52f, 1.68f, -1.02f), 0.34f, 0.36f, 0.06f, lod);
		RenProcTrop_MossCap(b, seed + 3u, RenV3(-1.02f, 1.21f, -0.10f), 0.36f, 0.27f, 0.05f, lod);
		RenProcTrop_MossCap(b, seed + 4u, RenV3(-0.84f, 0.95f, 0.40f), 0.26f, 0.22f, 0.05f, lod);
	}

	// cipó de folhas em coração subindo pelo canto da frente do pilar
	{
		const int leaves = (lod == 0) ? 26 : (lod == 1 ? 14 : 7);
		const int segs = (lod == 0) ? 14 : (lod == 1 ? 8 : 4);
		RenVec3 sp[16];
		float rr[16];
		for (int i = 0; i <= segs; i++)
		{
			const float t = (float)i / (float)segs;
			sp[i] = RenV3(-1.10f + 0.16f * sinf(t * 7.0f + (float)(seed % 7u)) + 0.10f * t, 0.9f + 2.1f * t, -0.40f + 0.03f * cosf(t * 9.0f));
			rr[i] = 0.022f;
		}
		RenProc_Hex(b, 0x4e6a24);
		RenProc_Tube(b, sp, rr, segs + 1, (lod == 0) ? 5 : 3, 0);
		RenProc_Material(b, REN_PM_FOLIAGE);
		b->wind = 0.5f;
		for (int i = 0; i < leaves; i++)
		{
			const float t = RenProcTrop_R(seed, 800u + (unsigned)i, 0.0f, 1.0f);
			const float ft = t * (float)segs;
			const int i0 = (int)ft < segs ? (int)ft : segs - 1;
			const RenVec3 root = RenV3Lerp(sp[i0], sp[i0 + 1], ft - (float)i0);
			const float az = RenProcTrop_R(seed, 830u + (unsigned)i, -1.5f, 1.5f);
			const float len = RenProcTrop_R(seed, 860u + (unsigned)i, 0.30f, 0.44f) * ((lod == 2) ? 1.5f : 1.0f);
			const RenVec3 out = RenV3(sinf(az) * 0.5f, 0.0f, 0.75f);
			const RenVec3 side = RenV3Norm(RenV3(cosf(az), 0.15f, -sinf(az) * 0.3f));
			RenVec3 lp[5];
			float lw[5];
			const float hw[5] = {0.12f, 0.50f, 0.44f, 0.24f, 0.0f}; // coração: largo junto ao pecíolo, ponta fina
			const float g = RenProcTrop_R(seed, 890u + (unsigned)i, 0.85f, 1.15f);
			for (int j = 0; j < 5; j++)
			{
				const float u = (float)j / 4.0f;
				lp[j] = RenV3Add(root, RenV3Add(RenV3Scale(out, 0.05f + len * 0.55f * u * (1.3f - 0.5f * u)), RenV3(sinf(az) * 0.22f, -len * u * (0.45f + 0.5f * u), 0)));
				lw[j] = hw[j] * len;
			}
			RenProc_Color(b, 0.28f * g, 0.60f * g, 0.17f * g);
			RenProc_Blade(b, lp, lw, 5, side, 0.18f);
		}
		b->wind = 0.0f;
		RenProc_Material(b, REN_PM_MATTE);
	}
}
