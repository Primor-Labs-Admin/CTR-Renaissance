// Props medievais (vila / mercado): geradores por código. Unidade: metros.
// Referências (só para medir forma e cor): PROP-002, 003, 004 e 008 _*_MEDIEVAL_R01_ORIGINAL.glb
// Feitos: barril, caixote, poste com lanterna, banco. Não começados (trabalho interrompido): carroça,
// barraca de mercado, cesto de maçãs, poço, floreira.
//
// lod: 0 = perto (tábuas chanfradas, aros, rebites, veios), 1 = médio (mesmas peças, menos lados,
// sem rebites), 2 = longe (caixas simples, só a silhueta e as cores).
// seed: tons de cada tábua, pequenas folgas/inclinações, arranjo de frutas e flores.

// ---- contexto e helpers do arquivo ------------------------------------------
typedef struct
{
	RenProc *b;
	int lod;
	unsigned seed;
	RenVec3 grainAxis; // direção do veio da madeira que está sendo emitida
	float grainAmp;
	float stoneFreq;
	float mossFrom; // abaixo desta altura a pedra ganha limo
} RenProcPropCtx;

#define REN_PROP_PI 3.14159265f

internal void RenProcProp_WoodShade(RenProc *b, RenProcVert *v, void *user)
{
	const RenProcPropCtx *P = (const RenProcPropCtx *)user;
	const RenVec3 a = P->grainAxis;
	const RenVec3 ref = (fabsf(a.y) < 0.9f) ? RenV3(0, 1, 0) : RenV3(1, 0, 0);
	const RenVec3 u = RenV3Norm(RenV3Cross(ref, a)), w = RenV3Cross(a, u);
	const RenVec3 p = RenV3(v->pos[0], v->pos[1], v->pos[2]);
	// veio: ruído esticado ao longo da tábua
	const float n = RenProc_Fbm(RenV3Dot(p, a) * 2.6f, RenV3Dot(p, u) * 23.0f, RenV3Dot(p, w) * 23.0f, 2, P->seed + 17u);
	const float k = 1.0f + P->grainAmp * n;
	(void)b;
	v->col[0] = RenClamp(v->col[0] * k, 0.0f, 1.0f);
	v->col[1] = RenClamp(v->col[1] * k * (1.0f - 0.04f * n), 0.0f, 1.0f);
	v->col[2] = RenClamp(v->col[2] * k * (1.0f - 0.08f * n), 0.0f, 1.0f);
}

internal void RenProcProp_StoneShade(RenProc *b, RenProcVert *v, void *user)
{
	const RenProcPropCtx *P = (const RenProcPropCtx *)user;
	const float f = P->stoneFreq;
	const float n = RenProc_Fbm(v->pos[0] * f, v->pos[1] * f, v->pos[2] * f, 3, P->seed + 5u);
	const float k = 1.0f + 0.10f * n;
	(void)b;
	for (int i = 0; i < 3; i++)
	{
		v->col[i] = RenClamp(v->col[i] * k, 0.0f, 1.0f);
	}
	if (v->pos[1] < P->mossFrom)
	{
		// limo esverdeado junto ao chão
		const float t = RenClamp((P->mossFrom - v->pos[1]) / (P->mossFrom + 0.001f), 0.0f, 1.0f) * RenClamp(0.45f + n * 1.6f, 0.0f, 1.0f) * 0.55f;
		v->col[0] += (0.42f - v->col[0]) * t;
		v->col[1] += (0.47f - v->col[1]) * t;
		v->col[2] += (0.30f - v->col[2]) * t;
	}
}

internal void RenProcProp_Begin(RenProcPropCtx *P, RenProc *b, unsigned seed, int lod)
{
	P->b = b;
	P->lod = lod;
	P->seed = seed;
	P->grainAxis = RenV3(0, 1, 0);
	P->grainAmp = 0.24f;
	P->stoneFreq = 5.0f;
	P->mossFrom = 0.0f;
}
internal void RenProcProp_Wood(RenProcPropCtx *P, unsigned hex)
{
	RenProc_Hex(P->b, hex);
	RenProc_Material(P->b, REN_PM_MATTE);
	P->b->shade = RenProcProp_WoodShade;
	P->b->shadeUser = P;
	P->b->colVar = 0.0f;
}
internal void RenProcProp_Iron(RenProcPropCtx *P, unsigned hex)
{
	RenProc_Hex(P->b, hex);
	RenProc_Material(P->b, REN_PM_METAL);
	P->b->shade = NULL;
	P->b->colVar = 0.04f;
}
internal void RenProcProp_Stone(RenProcPropCtx *P, unsigned hex)
{
	RenProc_Hex(P->b, hex);
	RenProc_Material(P->b, REN_PM_MATTE);
	P->b->shade = RenProcProp_StoneShade;
	P->b->shadeUser = P;
	P->b->colVar = 0.0f;
}
internal void RenProcProp_Plain(RenProcPropCtx *P, unsigned hex, int mat)
{
	RenProc_Hex(P->b, hex);
	RenProc_Material(P->b, mat);
	P->b->shade = NULL;
	P->b->colVar = 0.0f;
}

// multiplica a cor dos vértices [v0, vc)
internal void RenProcProp_Tint(RenProc *b, int v0, float k)
{
	for (int i = v0; i < b->vc; i++)
	{
		for (int c = 0; c < 3; c++)
		{
			b->v[i].col[c] = RenClamp(b->v[i].col[c] * k, 0.0f, 1.0f);
		}
	}
}

// Caixa orientada de faces planas. ax x ay = az (base direita). caps: 0 = sem as faces +-az.
internal void RenProcProp_OBox(RenProc *b, RenVec3 c, RenVec3 ax, RenVec3 ay, RenVec3 az, float hx, float hy, float hz, int caps)
{
	const RenVec3 n[3] = {ax, ay, az}, t1[3] = {ay, az, ax}, t2[3] = {az, ax, ay};
	const float hn[3] = {hx, hy, hz}, h1[3] = {hy, hz, hx}, h2[3] = {hz, hx, hy};
	for (int f = 0; f < (caps ? 3 : 2); f++)
	{
		for (int sgn = -1; sgn <= 1; sgn += 2)
		{
			const int base = b->vc;
			const RenVec3 nn = RenV3Scale(n[f], (float)sgn);
			for (int k = 0; k < 4; k++)
			{
				const float s1 = (k == 0 || k == 3) ? -1.0f : 1.0f, s2 = (k < 2) ? -1.0f : 1.0f;
				const RenVec3 p = RenV3Add(c, RenV3Add(RenV3Scale(n[f], (float)sgn * hn[f]), RenV3Add(RenV3Scale(t1[f], s1 * h1[f]), RenV3Scale(t2[f], s2 * h2[f]))));
				RenProc_Vert(b, p, nn, s1 * 0.5f + 0.5f, s2 * 0.5f + 0.5f);
			}
			if (sgn > 0)
				RenProc_Quad(b, base, base + 1, base + 2, base + 3);
			else
				RenProc_Quad(b, base, base + 3, base + 2, base + 1);
		}
	}
}

// Viga / tábua de a até c. hw = meia largura (ao longo de `right`), ht = meia espessura (ao longo de `up`,
// que é upHint ortogonalizado). Cantos chanfrados e escurecidos no LOD0; caixa simples no LOD2.
// tone: variação de tom da peça (0 = nenhuma).
internal void RenProcProp_BeamEx(RenProcPropCtx *P, RenVec3 a, RenVec3 c, RenVec3 upHint, float hw, float ht, float tone, int detail)
{
	RenProc *b = P->b;
	const RenVec3 d = RenV3Sub(c, a);
	const float len = RenV3Len(d);
	const RenVec3 t = RenV3Norm(d);
	RenVec3 right = RenV3Cross(upHint, t), up;
	float saved[3];
	const float k = 1.0f + (RenProc_Rand(b) - 0.5f) * 2.0f * tone;
	if (len < 1e-5f)
	{
		return;
	}
	if (RenV3Len(right) < 1e-4f)
	{
		right = RenV3Cross(RenV3(1, 0, 0), t);
	}
	right = RenV3Norm(right);
	up = RenV3Cross(t, right);
	saved[0] = b->col[0], saved[1] = b->col[1], saved[2] = b->col[2];
	RenProc_Color(b, saved[0] * k, saved[1] * k, saved[2] * k);
	P->grainAxis = t;
	if (detail >= 2)
	{
		RenProcProp_OBox(b, RenV3Lerp(a, c, 0.5f), right, up, t, hw, ht, len * 0.5f, 1);
	}
	else
	{
		// seção octogonal (retângulo chanfrado), faces planas; os chanfros são a "linha" escura da borda
		const float cb = fminf(fminf(hw, ht) * 0.42f, 0.012f);
		const float px[8] = {hw, hw, hw - cb, -hw + cb, -hw, -hw, -hw + cb, hw - cb};
		const float py[8] = {-ht + cb, ht - cb, ht, ht, ht - cb, -ht + cb, -ht, -ht};
		const int segs = (detail == 0) ? (int)RenClamp(len / 0.28f + 0.5f, 1.0f, 8.0f) : 1;
		const float base[3] = {b->col[0], b->col[1], b->col[2]};
		for (int e = 0; e < 8; e++)
		{
			const int f = (e + 1) & 7;
			const float dx = px[f] - px[e], dy = py[f] - py[e];
			const float wdt = sqrtf(dx * dx + dy * dy);
			const RenVec3 n = RenV3Norm(RenV3Add(RenV3Scale(right, dy), RenV3Scale(up, -dx)));
			const int chamfer = (e & 1);
			const int cols = (!chamfer && detail == 0 && wdt > 0.075f) ? 2 : 1;
			const float kk = chamfer ? 0.66f : 1.0f;
			const int base0 = b->vc;
			RenProc_Color(b, base[0] * kk, base[1] * kk * 0.98f, base[2] * kk * 0.96f);
			for (int r = 0; r <= segs; r++)
			{
				const RenVec3 o = RenV3Add(a, RenV3Scale(d, (float)r / (float)segs));
				for (int q = 0; q <= cols; q++)
				{
					const float u = (float)q / (float)cols;
					const float x = px[e] + dx * u, y = py[e] + dy * u;
					RenProc_Vert(b, RenV3Add(o, RenV3Add(RenV3Scale(right, x), RenV3Scale(up, y))), n, u, (float)r / (float)segs);
				}
			}
			for (int r = 0; r < segs; r++)
			{
				for (int q = 0; q < cols; q++)
				{
					const int i = base0 + r * (cols + 1) + q;
					RenProc_Quad(b, i, i + 1, i + cols + 2, i + cols + 1);
				}
			}
		}
		// topos (fim de veio, um pouco mais escuros)
		RenProc_Color(b, base[0] * 0.80f, base[1] * 0.78f, base[2] * 0.76f);
		for (int end = 0; end < 2; end++)
		{
			const RenVec3 o = end ? c : a, n = end ? t : RenV3Scale(t, -1.0f);
			const int base0 = b->vc;
			for (int e = 0; e < 8; e++)
			{
				RenProc_Vert(b, RenV3Add(o, RenV3Add(RenV3Scale(right, px[e]), RenV3Scale(up, py[e]))), n, 0, 0);
			}
			for (int e = 1; e < 7; e++)
			{
				if (end)
					RenProc_Tri(b, base0, base0 + e, base0 + e + 1);
				else
					RenProc_Tri(b, base0, base0 + e + 1, base0 + e);
			}
		}
		RenProc_Color(b, base[0], base[1], base[2]);
	}
	RenProc_Color(b, saved[0], saved[1], saved[2]);
}
internal void RenProcProp_Beam(RenProcPropCtx *P, RenVec3 a, RenVec3 c, RenVec3 upHint, float hw, float ht)
{
	RenProcProp_BeamEx(P, a, c, upHint, hw, ht, 0.09f, P->lod);
}

// Cabeça de prego / rebite: tronco de cone baixo. Só no LOD0.
internal void RenProcProp_Rivet(RenProcPropCtx *P, RenVec3 p, RenVec3 n, float r)
{
	if (P->lod == 0)
	{
		RenProc_Cyl(P->b, RenV3Sub(p, RenV3Scale(n, r * 0.2f)), RenV3Add(p, RenV3Scale(n, r * 0.55f)), r, r * 0.5f, 6, 2);
	}
}

// Anel (toro) de seção superelíptica. axis = eixo do anel; rr = meia seção radial, ra = meia seção axial.
// a0..a1 em radianos (2pi = fechado).
internal void RenProcProp_Ring(RenProc *b, RenVec3 c, RenVec3 axis, float R, float rr, float ra, int segs, int sides, float power, float a0, float a1)
{
	RenProcRing *r = (RenProcRing *)malloc(sizeof(RenProcRing) * (size_t)(segs + 1));
	const RenVec3 ax = RenV3Norm(axis);
	const RenVec3 ref = (fabsf(ax.y) < 0.9f) ? RenV3(0, 1, 0) : RenV3(1, 0, 0);
	const RenVec3 u = RenV3Norm(RenV3Cross(ref, ax)), w = RenV3Cross(ax, u);
	const int closed = (a1 - a0) > 6.28f;
	const int v0 = b->vc;
	for (int i = 0; i <= segs; i++)
	{
		const float a = a0 + (a1 - a0) * (float)i / (float)segs;
		const RenVec3 rad = RenV3Add(RenV3Scale(u, cosf(a)), RenV3Scale(w, sinf(a)));
		r[i].c = RenV3Add(c, RenV3Scale(rad, R));
		r[i].right = rad;
		r[i].up = ax; // rad x ax = -tangente... a ordem dos anéis abaixo compensa
		r[i].rx = rr, r[i].rz = ra;
		r[i].power = power;
	}
	// tangente de avanço = ax x rad; right x up = rad x ax = -(ax x rad): inverter a ordem dos anéis
	for (int i = 0; i < (segs + 1) / 2; i++)
	{
		const RenProcRing tmp = r[i];
		r[i] = r[segs - i];
		r[segs - i] = tmp;
	}
	RenProc_Loft(b, r, segs + 1, sides, closed ? 0 : 3);
	if (closed)
	{
		for (int s = 0; s <= sides; s++)
		{
			RenProcVert *p = &b->v[v0 + s], *q = &b->v[v0 + segs * (sides + 1) + s];
			const RenVec3 m = RenV3Norm(RenV3(p->nrm[0] + q->nrm[0], p->nrm[1] + q->nrm[1], p->nrm[2] + q->nrm[2]));
			p->nrm[0] = q->nrm[0] = m.x, p->nrm[1] = q->nrm[1] = m.y, p->nrm[2] = q->nrm[2] = m.z;
		}
	}
	free(r);
}

// Bloco de pedra de cantos arredondados (base em `base`, girado por yaw).
internal void RenProcProp_Block(RenProcPropCtx *P, RenVec3 base, float hx, float hy, float hz, float yaw, float bevel, float power)
{
	RenProc *b = P->b;
	const RenVec3 right = RenV3(cosf(yaw), 0, -sinf(yaw)), up = RenV3(-sinf(yaw), 0, -cosf(yaw));
	if (P->lod >= 2)
	{
		RenProcProp_OBox(b, RenV3(base.x, base.y + hy * 0.5f, base.z), right, RenV3(0, 1, 0), RenV3Cross(right, RenV3(0, 1, 0)), hx, hy * 0.5f, hz, 1);
	}
	else
	{
		RenProcRing r[4];
		const float ys[4] = {0.0f, bevel, hy - bevel, hy};
		for (int i = 0; i < 4; i++)
		{
			const float inset = (i == 0 || i == 3) ? bevel * 0.8f : 0.0f;
			r[i].c = RenV3(base.x, base.y + ys[i], base.z);
			r[i].right = right, r[i].up = up;
			r[i].rx = hx - inset, r[i].rz = hz - inset;
			r[i].power = power;
		}
		RenProc_Loft(b, r, 4, P->lod == 0 ? 16 : 8, 3);
	}
}

// Corpo de aduelas (barril, balde): perfil = n pares (raio, y). Cada aduela tem vértices próprios,
// com um sulco escuro entre elas. Mesma orientação de RenProc_Lathe.
internal void RenProcProp_Staves(RenProcPropCtx *P, const float *prof, int n, int staves, float groove, float phase)
{
	RenProc *b = P->b;
	const float base[3] = {b->col[0], b->col[1], b->col[2]};
	const float f0[5] = {0.0f, 0.09f, 0.5f, 0.91f, 1.0f}, f1[4] = {0.0f, 0.12f, 0.88f, 1.0f}, f2[2] = {0.0f, 1.0f};
	const float *fs = (P->lod == 0) ? f0 : (P->lod == 1 ? f1 : f2);
	const int sub = (P->lod == 0) ? 4 : (P->lod == 1 ? 3 : 1);
	P->grainAxis = RenV3(0, 1, 0);
	for (int k = 0; k < staves; k++)
	{
		const float tone = RenProc_RandRange(b, 0.86f, 1.10f);
		const int v0 = b->vc, i0 = b->ic;
		for (int i = 0; i < n; i++)
		{
			for (int j = 0; j <= sub; j++)
			{
				const float a = phase + ((float)k + fs[j]) / (float)staves * 6.2831853f;
				const int edge = (sub > 1) && (j == 0 || j == sub);
				const float r = prof[i * 2] - (edge ? groove : 0.0f);
				const float kk = tone * (edge ? 0.45f : 1.0f);
				RenProc_Color(b, base[0] * kk, base[1] * kk, base[2] * kk);
				RenProc_Vert(b, RenV3(cosf(a) * r, prof[i * 2 + 1], -sinf(a) * r), RenV3(cosf(a), 0, -sinf(a)), fs[j], (float)i / (float)(n - 1));
			}
		}
		for (int i = 0; i + 1 < n; i++)
		{
			for (int j = 0; j < sub; j++)
			{
				const int a = v0 + i * (sub + 1) + j, c = a + 1, d = a + sub + 1, e = d + 1;
				RenProc_Quad(b, a, c, e, d);
			}
		}
		RenProc_SmoothNormals(b, v0, i0);
	}
	RenProc_Color(b, base[0], base[1], base[2]);
}

// Tampo redondo de tábuas paralelas (face de cima), no plano y, raio R, tábuas ao longo de `yaw`.
internal void RenProcProp_PlankDisc(RenProcPropCtx *P, float y, float R, int boards, float yaw)
{
	RenProc *b = P->b;
	const float base[3] = {b->col[0], b->col[1], b->col[2]};
	const float cy = cosf(yaw), sy = sinf(yaw);
	const float f0[4] = {0.0f, 0.08f, 0.92f, 1.0f}, f1[2] = {0.0f, 1.0f};
	const float *fs = (P->lod == 0) ? f0 : f1;
	const int sub = (P->lod == 0) ? 3 : 1;
	P->grainAxis = RenV3(sy, 0, cy);
	for (int k = 0; k < boards; k++)
	{
		const float x0 = -R + 2.0f * R * (float)k / (float)boards, x1 = -R + 2.0f * R * (float)(k + 1) / (float)boards;
		const float tone = RenProc_RandRange(b, 0.86f, 1.10f);
		const int v0 = b->vc;
		for (int j = 0; j <= sub; j++)
		{
			const float x = RenLerp(x0, x1, fs[j]);
			const float h = sqrtf(fmaxf(R * R - x * x, 0.0f));
			const float kk = tone * ((sub > 1 && (j == 0 || j == sub)) ? 0.45f : 1.0f);
			for (int m = 0; m < 3; m++)
			{
				const float z = h * ((float)m - 1.0f);
				RenProc_Color(b, base[0] * kk, base[1] * kk, base[2] * kk);
				RenProc_Vert(b, RenV3(x * cy + z * sy, y, -x * sy + z * cy), RenV3(0, 1, 0), 0, 0);
			}
		}
		for (int j = 0; j < sub; j++)
		{
			for (int m = 0; m < 2; m++)
			{
				const int a = v0 + j * 3 + m;
				RenProc_Quad(b, a, a + 1, a + 4, a + 3);
			}
		}
	}
	RenProc_Color(b, base[0], base[1], base[2]);
}

internal void RenProcProp_XfPush(RenProc *b, RenMat4 *saved, RenVec3 t, RenVec3 axis, float angle)
{
	*saved = b->xf;
	b->xf = RenM4Mul(b->xf, RenM4FromTRS(t, RenQAxisAngle(axis, angle), RenV3(1, 1, 1)));
}

// ---- barril: aduelas bojudas, 4 aros de ferro rebitados, tampo de tábuas ----
internal float RenProcProp_BarrelR(float y) // raio externo das aduelas na altura y (0..0.96)
{
	const float t = RenClamp(y / 0.96f, 0.0f, 1.0f);
	return 0.357f + 0.068f * powf(sinf(REN_PROP_PI * (0.04f + 0.94f * t)), 0.85f);
}

REN_PROC_GEN(prop_barril, "PROP-002_BARRIL_MEDIEVAL_R01_ORIGINAL.glb", 0.96)
{
	RenProcPropCtx ctx, *P = &ctx;
	const int staves = (lod == 0) ? 18 : (lod == 1 ? 12 : 10);
	const int rows = (lod == 0) ? 11 : (lod == 1 ? 6 : 4);
	const int hoopSides = (lod == 0) ? 36 : (lod == 1 ? 20 : 10);
	const float hoopY[4] = {0.065f, 0.300f, 0.665f, 0.890f};
	const float hoopH = 0.062f;
	const float phase = RenProc_RandRange(b, 0.0f, 6.28f);
	float prof[2 * 16];
	int n = 0;
	RenProcProp_Begin(P, b, seed, lod);

	for (int i = 0; i <= rows; i++)
	{
		const float y = 0.96f * (float)i / (float)rows;
		prof[n * 2] = RenProcProp_BarrelR(y), prof[n * 2 + 1] = y, n++;
	}
	// borda de cima das aduelas e parede interna até o tampo rebaixado
	prof[n * 2] = prof[(n - 1) * 2], prof[n * 2 + 1] = 0.96f, n++;
	prof[n * 2] = prof[(n - 1) * 2] - 0.036f, prof[n * 2 + 1] = 0.96f, n++;
	prof[n * 2] = prof[(n - 1) * 2], prof[n * 2 + 1] = 0.96f, n++;
	prof[n * 2] = prof[(n - 1) * 2] - 0.004f, prof[n * 2 + 1] = 0.900f, n++;
	RenProcProp_Wood(P, 0x936b52);
	RenProcProp_Staves(P, prof, n, staves, 0.005f, phase);

	// tampo
	RenProcProp_Wood(P, 0x825a44);
	RenProcProp_PlankDisc(P, 0.902f, 0.350f, lod == 2 ? 4 : 7, phase + 0.6f);
	if (lod < 2)
	{
		// fundo (fecha o volume) e batoque
		const float bung = phase + 2.2f;
		RenProc_Hex(b, 0x3a2a20);
		b->shade = NULL;
		RenProc_Cyl(b, RenV3(0, 0.03f, 0), RenV3(0, 0.004f, 0), 0.34f, 0.34f, hoopSides, 2);
		RenProcProp_Wood(P, 0xa9754c);
		RenProc_Cyl(b, RenV3(cosf(bung) * 0.19f, 0.895f, sinf(bung) * 0.19f), RenV3(cosf(bung) * 0.19f, 0.932f, sinf(bung) * 0.19f), 0.034f, 0.028f, lod == 0 ? 10 : 6, 2);
	}

	// aros
	RenProcProp_Iron(P, 0x4c4a47);
	for (int h = 0; h < 4; h++)
	{
		const float y0 = hoopY[h] - hoopH * 0.5f, y1 = hoopY[h] + hoopH * 0.5f;
		const float e = 0.011f;
		if (lod < 2)
		{
			const float hp[8] = {RenProcProp_BarrelR(y0) + 0.001f, y0, RenProcProp_BarrelR(y0) + e, y0 + 0.007f, RenProcProp_BarrelR(y1) + e, y1 - 0.007f, RenProcProp_BarrelR(y1) + 0.001f, y1};
			RenProc_Lathe(b, hp, 4, hoopSides);
		}
		else
		{
			const float hp[4] = {RenProcProp_BarrelR(y0) + e, y0, RenProcProp_BarrelR(y1) + e, y1};
			RenProc_Lathe(b, hp, 2, hoopSides);
		}
		if (lod == 0)
		{
			const int rivets = 9;
			const float r = RenProcProp_BarrelR(hoopY[h]) + e;
			const float a0 = phase + 0.35f * (float)h;
			for (int k = 0; k < rivets; k++)
			{
				const float a = a0 + (float)k / (float)rivets * 6.2831853f;
				RenProcProp_Rivet(P, RenV3(cosf(a) * r, hoopY[h], -sinf(a) * r), RenV3(cosf(a), 0, -sinf(a)), 0.014f);
			}
			// emenda do aro: chapa sobreposta
			{
				const float a = phase + 1.1f + 0.9f * (float)(h % 2);
				const RenVec3 nrm = RenV3(cosf(a), 0, -sinf(a)), tan = RenV3(-sinf(a), 0, -cosf(a));
				RenProcProp_OBox(b, RenV3Scale(RenV3(nrm.x, 0, nrm.z), r + 0.002f), tan, RenV3(0, 1, 0), nrm, 0.05f, hoopH * 0.40f, 0.006f, 1);
				for (int i = b->vc - 24; i < b->vc; i++)
				{
					b->v[i].pos[1] += hoopY[h];
				}
			}
		}
	}
	b->shade = NULL;
}

// ---- caixote: tábuas verticais, moldura, travessas em X, cantoneiras de ferro ----
// Uma face lateral do caixote, construída no espaço local: face no plano z = +half, x horizontal.
internal void RenProcProp_CrateSide(RenProcPropCtx *P, float half, float y0, float y1, int kind)
{
	RenProc *b = P->b;
	const RenVec3 nz = RenV3(0, 0, 1);
	const float post = 0.048f, rail = 0.042f;
	const float in = half - post * 2.0f + 0.004f; // meia largura do painel entre os montantes
	const int planks = (P->lod == 2) ? 1 : 6;
	// tábuas do painel (verticais)
	RenProcProp_Wood(P, 0x7c5b48);
	for (int k = 0; k < planks; k++)
	{
		const float xa = -in + 2.0f * in * (float)k / (float)planks, xb = -in + 2.0f * in * (float)(k + 1) / (float)planks;
		RenProcProp_BeamEx(P, RenV3((xa + xb) * 0.5f, y0 + rail, half - 0.045f), RenV3((xa + xb) * 0.5f, y1 - rail, half - 0.045f), nz, (xb - xa) * 0.5f - 0.003f, 0.013f, 0.11f,
		                   P->lod == 0 ? 1 : 2);
	}
	// moldura: travessas de baixo e de cima
	RenProcProp_Wood(P, 0x946e56);
	RenProcProp_Beam(P, RenV3(-half + post * 2.0f - 0.005f, y0 + rail, half - 0.024f), RenV3(half - post * 2.0f + 0.005f, y0 + rail, half - 0.024f), nz, rail, 0.022f);
	RenProcProp_Beam(P, RenV3(-half + post * 2.0f - 0.005f, y1 - rail, half - 0.024f), RenV3(half - post * 2.0f + 0.005f, y1 - rail, half - 0.024f), nz, rail, 0.022f);
	// X
	if (P->lod < 2)
	{
		const float xa = in - 0.01f, ya = y0 + rail * 2.0f + 0.005f, yb = y1 - rail * 2.0f - 0.005f;
		RenProcProp_Wood(P, 0x9a7258);
		RenProcProp_Beam(P, RenV3(-xa, ya, half - 0.022f), RenV3(xa, yb, half - 0.022f), nz, 0.036f, 0.012f);
		RenProcProp_Beam(P, RenV3(-xa, yb, half - 0.020f), RenV3(xa, ya, half - 0.020f), nz, 0.036f, 0.012f);
		// chapa em losango no cruzamento
		RenProcProp_Iron(P, 0x4d4c4a);
		{
			const float s = 0.7071f;
			RenProcProp_OBox(b, RenV3(0, (ya + yb) * 0.5f, half - 0.006f), RenV3(s, s, 0), RenV3(-s, s, 0), nz, 0.036f, 0.036f, 0.005f, 1);
			RenProcProp_Rivet(P, RenV3(0, (ya + yb) * 0.5f, half - 0.001f), nz, 0.014f);
		}
		// ferragem da face
		if (kind == 1) // fecho (frente)
		{
			RenProcProp_OBox(b, RenV3(0, y1 - 0.03f, half + 0.004f), RenV3(1, 0, 0), RenV3(0, 1, 0), nz, 0.036f, 0.065f, 0.007f, 1);
			RenProcProp_OBox(b, RenV3(0, y1 - 0.135f, half + 0.004f), RenV3(1, 0, 0), RenV3(0, 1, 0), nz, 0.058f, 0.040f, 0.008f, 1);
			RenProcProp_Ring(b, RenV3(0, y1 - 0.170f, half + 0.022f), nz, 0.030f, 0.008f, 0.008f, P->lod == 0 ? 10 : 6, P->lod == 0 ? 6 : 4, 2.0f, 0.0f, 6.2831853f);
			RenProcProp_Rivet(P, RenV3(-0.035f, y1 - 0.115f, half + 0.012f), nz, 0.011f);
			RenProcProp_Rivet(P, RenV3(0.035f, y1 - 0.115f, half + 0.012f), nz, 0.011f);
		}
		else if (kind == 2) // argola (lados)
		{
			const float yh = y1 - 0.20f;
			RenProcProp_OBox(b, RenV3(0, yh + 0.035f, half - 0.004f), RenV3(1, 0, 0), RenV3(0, 1, 0), nz, 0.085f, 0.026f, 0.007f, 1);
			RenProcProp_Rivet(P, RenV3(-0.062f, yh + 0.035f, half + 0.003f), nz, 0.012f);
			RenProcProp_Rivet(P, RenV3(0.062f, yh + 0.035f, half + 0.003f), nz, 0.012f);
			RenProcProp_Ring(b, RenV3(0, yh - 0.02f, half + 0.012f), nz, 0.052f, 0.010f, 0.010f, P->lod == 0 ? 14 : 8, P->lod == 0 ? 6 : 4, 2.0f, 0.0f, 6.2831853f);
		}
		else if (kind == 3) // dobradiças (trás)
		{
			for (int s = -1; s <= 1; s += 2)
			{
				RenProcProp_OBox(b, RenV3((float)s * 0.20f, y1 - 0.035f, half + 0.003f), RenV3(1, 0, 0), RenV3(0, 1, 0), nz, 0.026f, 0.075f, 0.006f, 1);
				RenProcProp_Rivet(P, RenV3((float)s * 0.20f, y1 - 0.075f, half + 0.009f), nz, 0.011f);
			}
		}
	}
}

// Cantoneira: cubo de ferro no canto + três línguas pontudas ao longo das arestas, com rebites.
// (sx, sy, sz) = sinais do canto; o canto fica em (sx*hx, yc, sz*hz).
internal void RenProcProp_CrateCorner(RenProcPropCtx *P, float hx, float yc, float hz, int sx, int sy, int sz, float size)
{
	RenProc *b = P->b;
	const float e = 0.006f, s = size;
	const RenVec3 c = RenV3((float)sx * (hx - s * 0.5f + e), yc - (float)sy * (s * 0.5f - e), (float)sz * (hz - s * 0.5f + e));
	RenProcProp_OBox(b, c, RenV3(1, 0, 0), RenV3(0, 1, 0), RenV3(0, 0, 1), s * 0.5f, s * 0.5f, s * 0.5f, 1);
	if (P->lod == 0)
	{
		// línguas: na face x (ao longo de z e de y) e na face z (ao longo de x e de y)
		const float L = s * 0.95f, w = s * 0.24f;
		const RenVec3 fx = RenV3((float)sx, 0, 0), fz = RenV3(0, 0, (float)sz), fy = RenV3(0, (float)sy, 0);
		const RenVec3 corner = RenV3((float)sx * (hx + e), yc + (float)sy * e, (float)sz * (hz + e));
		// face z: língua horizontal (para -sx) e vertical (para -sy)
		const RenVec3 faces[2] = {fz, fx}, along[2] = {fx, fz};
		for (int f = 0; f < 2; f++)
		{
			const RenVec3 n = faces[f], h = RenV3Scale(along[f], -1.0f), v = RenV3Scale(fy, -1.0f);
			const RenVec3 o = RenV3Sub(corner, RenV3Scale(n, 0.004f));
			const RenVec3 ph = RenV3Add(o, RenV3Add(RenV3Scale(h, s + L * 0.5f), RenV3Scale(v, s * 0.5f)));
			const RenVec3 pv = RenV3Add(o, RenV3Add(RenV3Scale(v, s + L * 0.5f), RenV3Scale(h, s * 0.5f)));
			RenVec3 ax = h, ay = v;
			if (RenV3Dot(RenV3Cross(ax, ay), n) < 0.0f)
			{
				ax = v, ay = h;
			}
			RenProcProp_OBox(b, ph, ax, ay, n, (RenV3Dot(ax, h) != 0.0f) ? L * 0.5f : w, (RenV3Dot(ax, h) != 0.0f) ? w : L * 0.5f, 0.005f, 1);
			RenProcProp_OBox(b, pv, ax, ay, n, (RenV3Dot(ax, h) != 0.0f) ? w : L * 0.5f, (RenV3Dot(ax, h) != 0.0f) ? L * 0.5f : w, 0.005f, 1);
			// pontas em losango
			{
				const RenVec3 d1 = RenV3Norm(RenV3Add(ax, ay)), d2 = RenV3Cross(n, d1);
				RenProcProp_OBox(b, RenV3Add(o, RenV3Add(RenV3Scale(h, s + L), RenV3Scale(v, s * 0.5f))), d1, d2, n, w * 1.25f, w * 1.25f, 0.005f, 1);
				RenProcProp_OBox(b, RenV3Add(o, RenV3Add(RenV3Scale(v, s + L), RenV3Scale(h, s * 0.5f))), d1, d2, n, w * 1.25f, w * 1.25f, 0.005f, 1);
			}
			RenProcProp_Rivet(P, RenV3Add(RenV3Add(o, RenV3Scale(n, 0.006f)), RenV3Add(RenV3Scale(h, s + L), RenV3Scale(v, s * 0.5f))), n, 0.012f);
			RenProcProp_Rivet(P, RenV3Add(RenV3Add(o, RenV3Scale(n, 0.006f)), RenV3Add(RenV3Scale(v, s + L), RenV3Scale(h, s * 0.5f))), n, 0.012f);
			RenProcProp_Rivet(P, RenV3Add(RenV3Add(o, RenV3Scale(n, 0.006f)), RenV3Add(RenV3Scale(v, s * 0.5f), RenV3Scale(h, s * 0.5f))), n, 0.016f);
		}
	}
}

REN_PROC_GEN(prop_caixote, "PROP-003_CAIXOTE_MEDIEVAL_R01_ORIGINAL.glb", 0.90)
{
	RenProcPropCtx ctx, *P = &ctx;
	const float half = 0.445f;
	const float y0 = 0.025f, y1 = 0.745f; // corpo
	const float lidY0 = 0.755f, lidY1 = 0.875f;
	const float post = 0.048f;
	RenMat4 saved;
	RenProcProp_Begin(P, b, seed, lod);

	// montantes dos cantos
	RenProcProp_Wood(P, 0x946e56);
	for (int sx = -1; sx <= 1; sx += 2)
	{
		for (int sz = -1; sz <= 1; sz += 2)
		{
			RenProcProp_Beam(P, RenV3((float)sx * (half - post), y0, (float)sz * (half - post)), RenV3((float)sx * (half - post), y1, (float)sz * (half - post)), RenV3(0, 0, 1), post, post);
		}
	}
	// quatro faces: +z fecho, +x/-x argolas, -z dobradiças
	{
		const float yaw[4] = {0.0f, REN_PROP_PI * 0.5f, REN_PROP_PI, -REN_PROP_PI * 0.5f};
		const int kind[4] = {1, 2, 3, 2};
		for (int f = 0; f < 4; f++)
		{
			RenProcProp_XfPush(b, &saved, RenV3(0, 0, 0), RenV3(0, 1, 0), yaw[f]);
			RenProcProp_CrateSide(P, half, y0, y1, kind[f]);
			b->xf = saved;
		}
	}
	// fundo
	RenProcProp_Wood(P, 0x6e4730);
	RenProcProp_OBox(b, RenV3(0, y0 + 0.02f, 0), RenV3(1, 0, 0), RenV3(0, 1, 0), RenV3(0, 0, 1), half - 0.03f, 0.018f, half - 0.03f, 1);

	// tampa: moldura + tábuas ao longo de x
	{
		const float ym = (lidY0 + lidY1) * 0.5f, hh = (lidY1 - lidY0) * 0.5f, fr = 0.05f, lh = half + 0.006f;
		const int planks = (lod == 2) ? 1 : 5;
		RenProcProp_Wood(P, 0x946e56);
		for (int s = -1; s <= 1; s += 2)
		{
			RenProcProp_Beam(P, RenV3(-lh, ym, (float)s * (lh - fr)), RenV3(lh, ym, (float)s * (lh - fr)), RenV3(0, 1, 0), fr, hh);
			RenProcProp_Beam(P, RenV3((float)s * (lh - fr), ym, -lh + fr * 2.0f), RenV3((float)s * (lh - fr), ym, lh - fr * 2.0f), RenV3(0, 1, 0), fr, hh);
		}
		RenProcProp_Wood(P, 0x7c5b48);
		for (int k = 0; k < planks; k++)
		{
			const float in = lh - fr * 2.0f + 0.004f;
			const float za = -in + 2.0f * in * (float)k / (float)planks, zb = -in + 2.0f * in * (float)(k + 1) / (float)planks;
			RenProcProp_BeamEx(P, RenV3(-in, ym - 0.012f, (za + zb) * 0.5f), RenV3(in, ym - 0.012f, (za + zb) * 0.5f), RenV3(0, 1, 0), (zb - za) * 0.5f - 0.003f, hh - 0.014f, 0.11f,
			                   lod == 0 ? 1 : 2);
		}
		// ferragens da tampa
		RenProcProp_Iron(P, 0x4d4c4a);
		if (lod < 2)
		{
			for (int s = -1; s <= 1; s += 2) // dobradiças: tiras sobre a tampa, atrás
			{
				RenProcProp_OBox(b, RenV3((float)s * 0.20f, lidY1 + 0.002f, -lh + 0.16f), RenV3(1, 0, 0), RenV3(0, 1, 0), RenV3(0, 0, 1), 0.026f, 0.006f, 0.16f, 1);
				RenProcProp_Rivet(P, RenV3((float)s * 0.20f, lidY1 + 0.008f, -lh + 0.27f), RenV3(0, 1, 0), 0.011f);
				RenProcProp_Rivet(P, RenV3((float)s * 0.20f, lidY1 + 0.008f, -lh + 0.12f), RenV3(0, 1, 0), 0.011f);
			}
			// língua do fecho sobre a tampa, na frente
			RenProcProp_OBox(b, RenV3(0, lidY1 + 0.002f, lh - 0.07f), RenV3(1, 0, 0), RenV3(0, 1, 0), RenV3(0, 0, 1), 0.030f, 0.006f, 0.075f, 1);
		}
	}
	// cantoneiras: 4 embaixo, 4 no alto do corpo/tampa
	RenProcProp_Iron(P, 0x4d4c4a);
	for (int sx = -1; sx <= 1; sx += 2)
	{
		for (int sz = -1; sz <= 1; sz += 2)
		{
			RenProcProp_CrateCorner(P, half, y0 - 0.02f, half, sx, -1, sz, 0.105f);
			RenProcProp_CrateCorner(P, half + 0.006f, lidY1, half + 0.006f, sx, 1, sz, 0.105f);
		}
	}
	b->shade = NULL;
}

// ---- poste com lanterna: base de pedra, poste de madeira cintado, braço de ferro com voluta,
// corrente e lanterna sextavada de vidro aceso. O poste fica em x = z = 0; a lanterna pende em +x.
REN_PROC_GEN(prop_poste_lanterna, "PROP-004_POSTE_LANTERNA_MEDIEVAL_R01_ORIGINAL.glb", 3.45)
{
	RenProcPropCtx ctx, *P = &ctx;
	const float lx = 0.735f + RenProc_RandRange(b, -0.01f, 0.01f); // eixo da lanterna
	const int tubeSides = (lod == 0) ? 8 : (lod == 1 ? 5 : 4);
	const RenVec3 Z = RenV3(0, 0, 1), Y = RenV3(0, 1, 0);
	RenProcProp_Begin(P, b, seed, lod);
	P->mossFrom = 0.22f;
	P->stoneFreq = 9.0f;

	// base: quatro pedras embaixo, duas em cima
	RenProcProp_Stone(P, 0x8f8e80);
	if (lod < 2)
	{
		for (int i = 0; i < 4; i++)
		{
			const float sx = (i & 1) ? 1.0f : -1.0f, sz = (i & 2) ? 1.0f : -1.0f;
			const float k = RenProc_RandRange(b, 0.92f, 1.06f);
			RenProc_Color(b, 0.56f * k, 0.555f * k, 0.50f * k);
			RenProcProp_Block(P, RenV3(sx * 0.128f, 0.0f, sz * 0.132f), 0.126f, 0.165f + RenProc_RandRange(b, -0.012f, 0.012f), 0.13f, RenProc_RandRange(b, -0.06f, 0.06f), 0.035f, 3.6f);
		}
		for (int i = 0; i < 2; i++)
		{
			const float sz = i ? 1.0f : -1.0f;
			const float k = RenProc_RandRange(b, 0.95f, 1.08f);
			RenProc_Color(b, 0.56f * k, 0.555f * k, 0.50f * k);
			RenProcProp_Block(P, RenV3(0.0f, 0.15f, sz * 0.10f), 0.20f, 0.17f, 0.10f, RenProc_RandRange(b, -0.04f, 0.04f), 0.035f, 3.8f);
		}
	}
	else
	{
		RenProcProp_Block(P, RenV3(0, 0, 0), 0.25f, 0.16f, 0.26f, 0, 0, 4);
		RenProcProp_Block(P, RenV3(0, 0.16f, 0), 0.20f, 0.16f, 0.20f, 0, 0, 4);
	}

	// poste: trecho grosso embaixo, fuste, topo afilado
	RenProcProp_Wood(P, 0x82583c);
	RenProcProp_Beam(P, RenV3(0, 0.28f, 0), RenV3(0, 0.99f, 0), Z, 0.105f, 0.105f);
	RenProcProp_BeamEx(P, RenV3(0, 0.99f, 0), RenV3(0, 3.13f, 0), Z, 0.086f, 0.086f, 0.0f, lod);
	if (lod < 2)
	{
		RenProcRing r[3];
		const float ys[3] = {3.12f, 3.20f, 3.29f}, hw[3] = {0.096f, 0.092f, 0.058f};
		for (int i = 0; i < 3; i++)
		{
			r[i].c = RenV3(0, ys[i], 0), r[i].right = RenV3(1, 0, 0), r[i].up = RenV3(0, 0, -1);
			r[i].rx = r[i].rz = hw[i], r[i].power = 7.0f;
		}
		P->grainAxis = Y;
		RenProc_Loft(b, r, 3, 8, 2);
	}
	// ferragens do poste
	RenProcProp_Iron(P, 0x4a4946);
	RenProc_Cyl(b, RenV3(0, lod == 2 ? 3.13f : 3.26f, 0), RenV3(0, 3.455f, 0), lod == 2 ? 0.10f : 0.062f, 0.004f, lod == 0 ? 8 : 4, 0); // ponteira
	{
		const float bandY[6] = {0.50f, 0.88f, 1.00f, 2.25f, 2.90f, 3.09f}, bandH[6] = {0.035f, 0.03f, 0.03f, 0.05f, 0.05f, 0.03f};
		const float bandW[6] = {0.115f, 0.118f, 0.118f, 0.098f, 0.098f, 0.098f};
		for (int i = 0; i < 6; i++)
		{
			if (lod == 2 && (i == 0 || i == 2 || i == 5))
			{
				continue;
			}
			RenProcProp_OBox(b, RenV3(0, bandY[i], 0), RenV3(1, 0, 0), Y, Z, bandW[i], bandH[i], bandW[i], 0);
			if (lod == 0)
			{
				for (int f = 0; f < 4; f++)
				{
					const float a = (float)f * REN_PROP_PI * 0.5f;
					const RenVec3 n = RenV3(cosf(a), 0, sinf(a)), tn = RenV3(-sinf(a), 0, cosf(a));
					RenProcProp_Rivet(P, RenV3Add(RenV3(0, bandY[i], 0), RenV3Add(RenV3Scale(n, bandW[i]), RenV3Scale(tn, bandW[i] * 0.5f))), n, 0.013f);
					RenProcProp_Rivet(P, RenV3Add(RenV3(0, bandY[i], 0), RenV3Add(RenV3Scale(n, bandW[i]), RenV3Scale(tn, -bandW[i] * 0.5f))), n, 0.013f);
				}
			}
		}
		if (lod < 2)
		{
			// chapa pontuda na frente e atrás do trecho grosso
			for (int s = -1; s <= 1; s += 2)
			{
				RenProcProp_OBox(b, RenV3(0, 0.62f, (float)s * 0.108f), RenV3(1, 0, 0), Y, Z, 0.032f, 0.13f, 0.006f, 1);
				RenProcProp_OBox(b, RenV3(0, 0.75f, (float)s * 0.108f), RenV3(0.7071f, 0.7071f, 0), RenV3(-0.7071f, 0.7071f, 0), Z, 0.036f, 0.036f, 0.006f, 1);
			}
		}
	}

	// braço e voluta
	{
		RenVec3 pts[40];
		float rad[40];
		int n = 0;
		const int arc = (lod == 0) ? 12 : (lod == 1 ? 7 : 4);
		RenProcProp_OBox(b, RenV3(0.52f, 2.885f, 0), RenV3(1, 0, 0), Y, Z, 0.44f, 0.024f, 0.022f, 1);
		// ponta enrolada para cima
		if (lod < 2)
		{
			const int m = (lod == 0) ? 16 : 9;
			for (int i = 0; i <= m; i++)
			{
				const float t = (float)i / (float)m;
				const float a = -REN_PROP_PI * 0.5f + t * 4.9f;
				const float rr = 0.085f * (1.0f - 0.62f * t);
				pts[n] = RenV3(0.95f + cosf(a) * rr, 2.885f + 0.085f + sinf(a) * rr, 0);
				rad[n] = 0.024f * (1.0f - 0.45f * t);
				n++;
			}
			RenProc_Tube(b, pts, rad, n, tubeSides, 3);
		}
		// mão-francesa em quarto de elipse
		n = 0;
		for (int i = 0; i <= arc; i++)
		{
			const float a = (float)i / (float)arc * REN_PROP_PI * 0.5f;
			pts[n] = RenV3(0.62f - 0.53f * cosf(a), 2.27f + 0.59f * sinf(a), 0);
			rad[n] = 0.026f - 0.006f * sinf(a);
			n++;
		}
		RenProc_Tube(b, pts, rad, n, tubeSides, 3);
		if (lod < 2)
		{
			// caracóis internos
			const float cx[2] = {0.30f, 0.50f}, cy[2] = {2.745f, 2.775f}, cr[2] = {0.075f, 0.055f};
			for (int c = 0; c < 2; c++)
			{
				const int m = (lod == 0) ? 14 : 8;
				n = 0;
				for (int i = 0; i <= m; i++)
				{
					const float t = (float)i / (float)m;
					const float a = REN_PROP_PI * 0.5f - t * 5.2f;
					const float rr = cr[c] * (1.0f - 0.6f * t);
					pts[n] = RenV3(cx[c] + cosf(a) * rr, cy[c] + (cr[c] - 0.075f) + sinf(a) * rr + 0.04f, 0);
					rad[n] = 0.017f * (1.0f - 0.4f * t);
					n++;
				}
				RenProc_Tube(b, pts, rad, n, lod == 0 ? 6 : 4, 3);
			}
			// pé da mão-francesa
			RenProcProp_OBox(b, RenV3(0.10f, 2.25f, 0), RenV3(1, 0, 0), Y, Z, 0.02f, 0.085f, 0.03f, 1);
		}
	}
	// corrente
	if (lod == 0)
	{
		for (int i = 0; i < 4; i++)
		{
			RenProcProp_Ring(b, RenV3(lx, 2.82f - 0.085f * (float)i, 0), (i & 1) ? RenV3(1, 0, 0) : Z, 0.036f, 0.011f, 0.011f, 8, 5, 2.0f, 0.0f, 6.2831853f);
		}
	}
	else
	{
		RenProcProp_OBox(b, RenV3(lx, 2.69f, 0), RenV3(1, 0, 0), Y, Z, 0.014f, 0.17f, 0.014f, 0);
	}

	// lanterna
	{
		const int ls = 6;
		RenMat4 saved;
		const float roof[16] = {0.0f, 2.525f, 0.03f, 2.505f, 0.045f, 2.455f, 0.10f, 2.40f, 0.19f, 2.30f, 0.25f, 2.225f, 0.25f, 2.20f, 0.20f, 2.195f};
		const float foot[14] = {0.0f, 1.615f, 0.03f, 1.65f, 0.055f, 1.675f, 0.04f, 1.70f, 0.10f, 1.745f, 0.172f, 1.80f, 0.166f, 1.845f};
		const float gTop = 0.205f, gBot = 0.152f, gy1 = 2.20f, gy0 = 1.84f;
		RenProcProp_XfPush(b, &saved, RenV3(lx, 0, 0), Y, REN_PROP_PI / 6.0f + RenProc_RandRange(b, -0.08f, 0.08f));
		{
			// perfil dado de cima para baixo nos arrays; RenProc_Lathe quer de baixo para cima
			float up[16];
			for (int i = 0; i < 8; i++)
			{
				up[i * 2] = roof[(7 - i) * 2], up[i * 2 + 1] = roof[(7 - i) * 2 + 1];
			}
			RenProc_Lathe(b, up, 8, ls);
			RenProc_Lathe(b, foot, 7, ls);
			if (lod < 2)
			{
				RenProcProp_Ring(b, RenV3(0, 2.545f, 0), Z, 0.03f, 0.01f, 0.01f, 8, 4, 2.0f, 0.0f, 6.2831853f);
			}
		}
		// vidro aceso: mais claro no meio
		RenProcProp_Plain(P, 0xf2b45c, REN_PM_EMISSIVE);
		{
			const float glass[6] = {gBot, gy0, (gTop + gBot) * 0.5f, (gy0 + gy1) * 0.5f, gTop, gy1};
			const int v0 = b->vc;
			RenProc_Lathe(b, glass, 3, ls);
			for (int s = 0; s <= ls; s++)
			{
				RenProcVert *m = &b->v[v0 + (ls + 1) + s];
				m->col[0] = 1.0f, m->col[1] = 0.90f, m->col[2] = 0.62f;
			}
		}
		// armação
		RenProcProp_Iron(P, 0x3d3c3a);
		for (int k = 0; k < ls; k++)
		{
			const float a0 = (float)k / (float)ls * 6.2831853f, a1 = (float)(k + 1) / (float)ls * 6.2831853f;
			const RenVec3 d0 = RenV3(cosf(a0), 0, -sinf(a0)), d1 = RenV3(cosf(a1), 0, -sinf(a1));
			const RenVec3 bot = RenV3Add(RenV3Scale(d0, gBot + 0.004f), RenV3(0, gy0 - 0.01f, 0)), top = RenV3Add(RenV3Scale(d0, gTop + 0.004f), RenV3(0, gy1 + 0.01f, 0));
			RenProcProp_BeamEx(P, bot, top, d0, 0.017f, 0.012f, 0.0f, 2);
			if (lod == 0)
			{
				// arco ogival em cada vidro
				const RenVec3 mid = RenV3Norm(RenV3Add(d0, d1));
				const float ya = gy1 - 0.13f, rA = RenLerp(gBot, gTop, (ya - gy0) / (gy1 - gy0)) + 0.004f;
				const RenVec3 apex = RenV3Add(RenV3Scale(mid, (gTop + 0.004f) * cosf(REN_PROP_PI / (float)ls)), RenV3(0, gy1 - 0.015f, 0));
				RenProcProp_BeamEx(P, RenV3Add(RenV3Scale(d0, rA), RenV3(0, ya, 0)), apex, mid, 0.010f, 0.008f, 0.0f, 2);
				RenProcProp_BeamEx(P, RenV3Add(RenV3Scale(d1, rA), RenV3(0, ya, 0)), apex, mid, 0.010f, 0.008f, 0.0f, 2);
			}
		}
		b->xf = saved;
	}
	b->shade = NULL;
}

// ---- banco: cabeceiras de pedra, assento e encosto de tábuas, espaldar entalhado, braços de ferro ----
internal float RenProcProp_BenchBackZ(float y) { return -0.215f - 0.125f * (y - 0.45f) / 0.5f; } // inclinação do encosto
internal float RenProcProp_BenchCrest(float x) // altura do topo do espaldar
{
	const float t = RenClamp(1.0f - fabsf(x) / 0.50f, 0.0f, 1.0f);
	return 0.905f + 0.095f * RenSmooth(t);
}

REN_PROC_GEN(prop_banco, "PROP-008_BANCO_MEDIEVAL_R01_ORIGINAL.glb", 1.00)
{
	RenProcPropCtx ctx, *P = &ctx;
	const float ex = 0.755f;   // centro das cabeceiras
	const float inX = 0.695f;  // meia largura das tábuas
	const RenVec3 lean = RenV3Norm(RenV3(0, 0.5f, -0.125f)); // "para cima" ao longo do encosto
	const RenVec3 leanN = RenV3Norm(RenV3(0, 0.125f, 0.5f)); // normal do encosto (frente)
	RenProcProp_Begin(P, b, seed, lod);
	P->stoneFreq = 7.0f;
	P->mossFrom = 0.12f;

	// cabeceiras de pedra
	for (int s = -1; s <= 1; s += 2)
	{
		const float x = (float)s * ex;
		const float k = RenProc_RandRange(b, 0.97f, 1.04f);
		RenProcProp_Stone(P, 0xa29e90);
		RenProc_Color(b, b->col[0] * k, b->col[1] * k, b->col[2] * k);
		for (int f = 0; f < 2; f++) // pés: plinto em dois degraus
		{
			const float z = f ? 0.265f : -0.245f;
			RenProcProp_Block(P, RenV3(x, 0.0f, z), 0.098f, 0.062f, 0.098f, 0, 0.018f, 5.0f);
			if (lod < 2)
			{
				RenProcProp_Block(P, RenV3(x, 0.055f, z), 0.082f, 0.055f, 0.082f, 0, 0.016f, 5.0f);
			}
		}
		// perna da frente e travessa de pedra sob o braço
		RenProcProp_Block(P, RenV3(x, 0.10f, 0.268f), 0.066f, 0.21f, 0.066f, 0, 0.02f, 5.0f);
		RenProcProp_Block(P, RenV3(x, 0.285f, 0.165f), 0.064f, 0.15f, 0.175f, 0, 0.025f, 5.0f);
		RenProcProp_Block(P, RenV3(x, 0.285f, -0.115f), 0.062f, 0.15f, 0.125f, 0, 0.025f, 5.0f);
		// perna de trás: sobe inclinada até o alto do encosto
		{
			RenProcRing r[5];
			const float ys[5] = {0.10f, 0.30f, 0.93f, 0.965f, 0.985f}, hz[5] = {0.066f, 0.066f, 0.048f, 0.046f, 0.030f}, hx[5] = {0.066f, 0.066f, 0.062f, 0.060f, 0.044f};
			for (int i = 0; i < 5; i++)
			{
				r[i].c = RenV3(x, ys[i], RenProcProp_BenchBackZ(ys[i]) - 0.028f);
				r[i].right = RenV3(1, 0, 0), r[i].up = RenV3(0, 0, -1);
				r[i].rx = hx[i], r[i].rz = hz[i], r[i].power = 5.0f;
			}
			r[0].c.z = -0.245f;
			RenProc_Loft(b, r, 5, lod == 0 ? 16 : 8, 3);
		}
	}

	// assento
	RenProcProp_Wood(P, 0x7c533b);
	{
		const int planks = (lod == 2) ? 1 : 4;
		const float z0 = -0.195f, z1 = 0.275f;
		for (int k = 0; k < planks; k++)
		{
			const float za = RenLerp(z0, z1, (float)k / (float)planks), zb = RenLerp(z0, z1, (float)(k + 1) / (float)planks);
			RenProcProp_Beam(P, RenV3(-inX, 0.452f, (za + zb) * 0.5f), RenV3(inX, 0.452f, (za + zb) * 0.5f), RenV3(0, 1, 0), (zb - za) * 0.5f - 0.003f, 0.019f);
		}
		RenProcProp_Wood(P, 0x744d38);
		RenProcProp_Beam(P, RenV3(-inX, 0.375f, 0.275f), RenV3(inX, 0.375f, 0.275f), RenV3(0, 0, 1), 0.045f, 0.018f); // saia da frente
		if (lod < 2)
		{
			RenProcProp_Beam(P, RenV3(-inX, 0.385f, -0.19f), RenV3(inX, 0.385f, -0.19f), RenV3(0, 0, 1), 0.04f, 0.018f);
		}
	}
	// encosto: travessa de baixo, ripas, espaldar com crista
	{
		const int slats = (lod == 0) ? 13 : (lod == 1 ? 13 : 0);
		const float yA = 0.535f, yB = 0.79f;
		RenProcProp_Wood(P, 0x7c533b);
		RenProcProp_Beam(P, RenV3(-inX, 0.51f, RenProcProp_BenchBackZ(0.51f)), RenV3(inX, 0.51f, RenProcProp_BenchBackZ(0.51f)), leanN, 0.032f, 0.02f);
		RenProcProp_Wood(P, 0x8a5e42);
		for (int k = 0; k < slats; k++)
		{
			const float x = -0.60f + 1.20f * (float)k / (float)(slats - 1);
			RenProcProp_BeamEx(P, RenV3(x, yA, RenProcProp_BenchBackZ(yA)), RenV3(x, yB, RenProcProp_BenchBackZ(yB)), leanN, 0.030f, 0.012f, 0.10f, lod == 0 ? 1 : 2);
		}
		if (slats == 0)
		{
			RenProcProp_OBox(b, RenV3(0, (yA + yB) * 0.5f, RenProcProp_BenchBackZ((yA + yB) * 0.5f)), RenV3(1, 0, 0), lean, leanN, 0.63f, (yB - yA) * 0.5f, 0.008f, 1);
		}
		// espaldar: loft ao longo de x com a altura variando (crista)
		{
			RenProcRing r[24];
			const int n = (lod == 0) ? 21 : (lod == 1 ? 11 : 5);
			RenProcProp_Wood(P, 0x875a3e);
			P->grainAxis = RenV3(1, 0, 0);
			for (int i = 0; i < n; i++)
			{
				const float x = -inX + 2.0f * inX * (float)i / (float)(n - 1);
				const float top = RenProcProp_BenchCrest(x), bot = 0.785f, ym = (top + bot) * 0.5f;
				r[i].c = RenV3(x, ym, RenProcProp_BenchBackZ(ym));
				r[i].right = lean, r[i].up = leanN;
				r[i].rx = (top - bot) * 0.5f / lean.y, r[i].rz = 0.024f, r[i].power = 7.0f;
			}
			RenProc_Loft(b, r, n, 8, 3);
		}
		// entalhe: volutas em relevo, madeira mais clara
		if (lod == 0)
		{
			const float sx[6] = {-0.52f, -0.34f, -0.14f, 0.14f, 0.34f, 0.52f};
			RenProcProp_Plain(P, 0xa5744e, REN_PM_MATTE);
			for (int i = 0; i < 6; i++)
			{
				const float y = 0.845f + 0.5f * (RenProcProp_BenchCrest(sx[i]) - 0.905f);
				const float rr = (i == 2 || i == 3) ? 0.048f : 0.034f;
				const float a0 = (i % 2) ? 0.6f : 3.7f;
				const RenVec3 c = RenV3(sx[i], y, RenProcProp_BenchBackZ(y) + 0.025f);
				RenProcProp_Ring(b, c, leanN, rr, 0.009f, 0.007f, 10, 4, 2.0f, a0, a0 + 4.9f);
			}
			// rosácea central
			{
				const float y = 0.89f;
				RenProc_Cyl(b, RenV3(0, y, RenProcProp_BenchBackZ(y) + 0.02f), RenV3Add(RenV3(0, y, RenProcProp_BenchBackZ(y) + 0.02f), RenV3Scale(leanN, 0.012f)), 0.03f, 0.018f, 8, 2);
			}
			// filete ao longo da base do espaldar
			RenProcProp_BeamEx(P, RenV3(-inX + 0.02f, 0.80f, RenProcProp_BenchBackZ(0.80f) + 0.024f), RenV3(inX - 0.02f, 0.80f, RenProcProp_BenchBackZ(0.80f) + 0.024f), leanN, 0.008f, 0.006f, 0.0f, 2);
		}
	}
	// braços de ferro com voluta
	RenProcProp_Iron(P, 0x4e4f4c);
	for (int s = -1; s <= 1; s += 2)
	{
		const float x = (float)s * (ex - 0.015f);
		RenVec3 pts[40];
		float rx[40], rz[40];
		int n = 0;
		const float path[5][2] = {{-0.285f, 0.775f}, {-0.16f, 0.70f}, {-0.02f, 0.645f}, {0.12f, 0.622f}, {0.25f, 0.628f}};
		const int curl = (lod == 0) ? 14 : (lod == 1 ? 8 : 4);
		for (int i = 0; i < 5; i++)
		{
			pts[n] = RenV3(x, path[i][1], path[i][0]), rx[n] = 0.034f, rz[n] = 0.016f, n++;
		}
		for (int i = 1; i <= curl; i++)
		{
			const float t = (float)i / (float)curl;
			const float a = REN_PROP_PI * 0.5f - t * 5.6f; // desce pela frente e enrola
			const float rr = 0.082f * (1.0f - 0.62f * t);
			pts[n] = RenV3(x, 0.546f + sinf(a) * rr, 0.25f + cosf(a) * rr), rx[n] = 0.034f * (1.0f - 0.3f * t), rz[n] = 0.016f, n++;
		}
		RenProc_TubeEx(b, pts, rx, rz, 0.0f, n, lod == 0 ? 8 : 4, 3, lod == 0 ? 4.0f : 2.0f);
		if (lod < 2)
		{
			// tira de ferro na face interna da perna de trás
			RenProcProp_OBox(b, RenV3(x - (float)s * 0.058f, 0.62f, RenProcProp_BenchBackZ(0.62f) + 0.01f), RenV3(1, 0, 0), lean, leanN, 0.008f, 0.13f, 0.02f, 1);
		}
	}
	b->shade = NULL;
}
