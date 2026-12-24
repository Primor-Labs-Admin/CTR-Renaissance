// Genesis - natureza: rochas, coníferas e plantas rasteiras geradas por código. Unidade: metros.
// Referências (só para medir forma e cor): assets_hd/ambiente/ref/00..15_*.glb e PF-ENV-NAT-002/003.
// As medidas das referências estão em "unidades da referência" (o GLB vem normalizado a ~1);
// cada gerador multiplica pela escala real do objeto.
//
// lod: 0 = perto, 1 = médio, 2 = longe.

// ---- utilitários -------------------------------------------------------------
internal float RenProcGenN_Step(float a, float c, float x)
{
	const float t = RenClamp((x - a) / (c - a), 0.0f, 1.0f);
	return t * t * (3.0f - 2.0f * t);
}
internal float RenProcGenN_Hash01(unsigned h) { return (float)(RenProc_Hash(h) & 0xffffu) / 65535.0f; }
internal void RenProcGenN_Rgb(unsigned rgb, float *o)
{
	o[0] = (float)((rgb >> 16) & 255u) / 255.0f;
	o[1] = (float)((rgb >> 8) & 255u) / 255.0f;
	o[2] = (float)(rgb & 255u) / 255.0f;
}
internal RenVec3 RenProcGenN_Dir(float az, float el) { return RenV3(cosf(el) * cosf(az), sinf(el), cosf(el) * sinf(az)); }
internal RenVec3 RenProcGenN_RandUnit(RenProc *b)
{
	const float y = RenProc_RandRange(b, -1.0f, 1.0f), a = RenProc_RandRange(b, 0.0f, 6.2831853f);
	const float r = sqrtf(fmaxf(0.0f, 1.0f - y * y));
	return RenV3(r * cosf(a), y, r * sinf(a));
}
internal void RenProcGenN_PushScale(RenProc *b, RenMat4 *saved, float s)
{
	*saved = b->xf;
	b->xf = RenM4Mul(b->xf, RenM4Scale(RenV3(s, s, s)));
}

// Cor ao longo de v (uv[1]): a em 0, m em `mid`, c em 1. Vale para Blade, Tube, Loft e Blob.
typedef struct
{
	float a[3], m[3], c[3];
	float mid, tone;
} RenProcGenN_Grad;
internal void RenProcGenN_GradShade(RenProc *b, RenProcVert *v, void *user)
{
	const RenProcGenN_Grad *g = (const RenProcGenN_Grad *)user;
	const float t = RenClamp(v->uv[1], 0.0f, 1.0f);
	(void)b;
	for (int k = 0; k < 3; k++)
	{
		const float c = (t < g->mid) ? RenLerp(g->a[k], g->m[k], t / g->mid) : RenLerp(g->m[k], g->c[k], (t - g->mid) / (1.0f - g->mid));
		v->col[k] = RenClamp(c * g->tone, 0.0f, 1.0f);
	}
}
internal void RenProcGenN_GradSet(RenProc *b, RenProcGenN_Grad *g, unsigned a, unsigned m, unsigned c, float mid)
{
	RenProcGenN_Rgb(a, g->a);
	RenProcGenN_Rgb(m, g->m);
	RenProcGenN_Rgb(c, g->c);
	g->mid = mid;
	g->tone = 1.0f;
	b->shade = RenProcGenN_GradShade;
	b->shadeUser = g;
}

// Ruído celular (Worley): distância às duas células mais próximas e identidade da célula.
// Dá blocos de pedra (cada célula = um bloco) e fendas (onde f2 - f1 é pequeno).
typedef struct
{
	float f1, f2;
	unsigned id;
	float dx, dy, dz; // do centro da célula até o ponto
} RenProcGenN_Cell;
internal RenProcGenN_Cell RenProcGenN_Worley(float x, float y, float z, unsigned seed)
{
	const int ix = (int)floorf(x), iy = (int)floorf(y), iz = (int)floorf(z);
	RenProcGenN_Cell c = {1e9f, 1e9f, 0u, 0.0f, 0.0f, 0.0f};
	for (int a = -1; a <= 1; a++)
		for (int d = -1; d <= 1; d++)
			for (int e = -1; e <= 1; e++)
			{
				const unsigned h = RenProc_Hash((unsigned)(ix + a) * 73856093u ^ (unsigned)(iy + d) * 19349663u ^ (unsigned)(iz + e) * 83492791u ^ seed * 2654435761u);
				const float px = (float)(ix + a) + RenProcGenN_Hash01(h + 1u), py = (float)(iy + d) + RenProcGenN_Hash01(h + 2u), pz = (float)(iz + e) + RenProcGenN_Hash01(h + 3u);
				const float dd = sqrtf((px - x) * (px - x) + (py - y) * (py - y) + (pz - z) * (pz - z));
				if (dd < c.f1)
				{
					c.f2 = c.f1;
					c.f1 = dd;
					c.id = h;
					c.dx = x - px, c.dy = y - py, c.dz = z - pz;
				}
				else if (dd < c.f2)
				{
					c.f2 = dd;
				}
			}
	return c;
}

// ---- rochas ------------------------------------------------------------------
// Maciço de rocha: pilha de anéis superelípticos (medidos da referência em poucas alturas)
// revestida de BLOCOS explícitos: cada bloco é um remendo com face clara, chanfro e fenda
// escura na borda, recuado e tombado por sorteio. Blocos altos = colunas; baixos = estratos.
// Cobertura (musgo, neve, grama) nas faces viradas para cima.
typedef struct
{
	float y, cx, cz, rx, rz, power;
} RenProcGenN_Ring;
typedef struct
{
	const RenProcGenN_Ring *rings;
	int n;
	float scale;
	float seg;          // tamanho alvo de um segmento de malha dentro do bloco (controla o LOD)
	float cellH, cellV; // tamanho do bloco (horizontal, vertical)
	float bump;         // recuo máximo de cada bloco
	float crack;        // profundidade das fendas
	float crackW;       // largura do chanfro/fenda
	float warp;         // ondulação larga do contorno
	float shear;        // inclina as juntas verticais: lajes tombadas (rad por fiada)
	float dome;         // abaulamento do topo
	float tiltX, tiltZ; // inclinação do topo: y *= 1 + tiltX x + tiltZ z
	float flatX, flatZ, flatAmt; // direção de uma face lisa (corte) e quanto alisar
	unsigned base, dark, top;
	float topFrom, topAmount, topFreq;
	int topSolid;       // 1 = a cobertura também tapa as fendas (grama, neve)
	float capBump;      // 0..1: quanto do relevo de blocos vale no tampo
	float wave;         // ondulação das juntas horizontais (0..0.5 da fiada)
	unsigned seed;
} RenProcGenN_RockDef;

internal RenProcGenN_Ring RenProcGenN_RingAt(const RenProcGenN_RockDef *d, float y)
{
	int i = 0;
	RenProcGenN_Ring r;
	float t;
	while (i + 2 < d->n && y > d->rings[i + 1].y)
	{
		i++;
	}
	t = RenClamp((y - d->rings[i].y) / (d->rings[i + 1].y - d->rings[i].y), 0.0f, 1.0f);
	r.y = y;
	r.cx = RenLerp(d->rings[i].cx, d->rings[i + 1].cx, t);
	r.cz = RenLerp(d->rings[i].cz, d->rings[i + 1].cz, t);
	r.rx = RenLerp(d->rings[i].rx, d->rings[i + 1].rx, t);
	r.rz = RenLerp(d->rings[i].rz, d->rings[i + 1].rz, t);
	r.power = RenLerp(d->rings[i].power, d->rings[i + 1].power, t);
	return r;
}

// Ponto da superfície: a = ângulo, t em [0,1] = lateral (base ao topo), (1,2] = tampo (borda ao centro).
// push = recuo (para dentro na lateral, para baixo no tampo).
internal RenVec3 RenProcGenN_RockPoint(const RenProcGenN_RockDef *d, float a, float t, float push)
{
	const float y0 = d->rings[0].y, y1 = d->rings[d->n - 1].y;
	const int cap = t > 1.0f;
	const float k = cap ? RenClamp(t - 1.0f, 0.0f, 1.0f) : 0.0f, shrink = 1.0f - k;
	const RenProcGenN_Ring r = RenProcGenN_RingAt(d, cap ? y1 : y0 + (y1 - y0) * t);
	const float ca = cosf(a), sa = sinf(a);
	const float rho = powf(powf(fabsf(ca) / r.rx, r.power) + powf(fabsf(sa) / r.rz, r.power), -1.0f / r.power) * shrink;
	const float flat = 1.0f - d->flatAmt * RenProcGenN_Step(0.45f, 0.85f, ca * d->flatX + sa * d->flatZ);
	RenVec3 p = RenV3(r.cx + ca * rho, r.y + (cap ? d->dome * (1.0f - shrink * shrink) : 0.0f), r.cz + sa * rho);
	float total;
	p.y *= 1.0f + d->tiltX * p.x + d->tiltZ * p.z;
	total = push + d->warp * (0.5f + 0.5f * RenProc_Fbm(p.x * 2.3f, p.y * 2.3f, p.z * 2.3f, 3, d->seed + 5u)) * flat;
	if (cap)
	{
		p.y -= total * 0.40f;
	}
	else
	{
		const float fade = RenProcGenN_Step(0.0f, 0.05f, rho); // a ponta (ilha) não vira do avesso
		p.x -= ca * total * fade;
		p.z -= sa * total * fade;
	}
	return p;
}

// Um bloco: grade (nu+3) x (nv+3); a moldura de fora fica no fundo da fenda (escura).
internal void RenProcGenN_RockTile(RenProc *b, const RenProcGenN_RockDef *d, float a0, float a1, float t0, float t1, float w0, float w1, unsigned k0, unsigned k1, float shearA, float arc, float height, unsigned id)
{
	const int nu = (int)RenClamp(ceilf(arc / d->seg), 1.0f, 7.0f), nv = (int)RenClamp(ceilf(height / d->seg), 1.0f, 7.0f);
	const int cu = nu + 3, cv = nv + 3;
	const float eu = RenClamp(d->crackW / arc, 0.02f, 0.30f), ev = RenClamp(d->crackW / height, 0.02f, 0.30f);
	const float am = (a0 + a1) * 0.5f;
	const float flat = 1.0f - d->flatAmt * RenProcGenN_Step(0.45f, 0.85f, cosf(am) * d->flatX + sinf(am) * d->flatZ);
	const float h = RenProcGenN_Hash01(id + 11u), tu = RenProcGenN_Hash01(id + 31u) - 0.5f, tv = RenProcGenN_Hash01(id + 32u) - 0.5f;
	const float tone = 0.74f + 0.46f * RenProcGenN_Hash01(id + 7u), warm = (RenProcGenN_Hash01(id + 8u) - 0.5f) * 0.10f;
	const float capK = (t0 >= 1.0f) ? d->capBump : 1.0f;
	const float edgePush = (d->bump * flat + d->crack * (0.30f + 0.70f * flat)) * capK;
	const int v0 = b->vc;
	float base[3], dark[3];
	RenProcGenN_Rgb(d->base, base);
	RenProcGenN_Rgb(d->dark, dark);
	for (int iv = 0; iv < cv; iv++)
	{
		const float v = (iv == 0) ? 0.0f : (iv == cv - 1 ? 1.0f : ev + (1.0f - 2.0f * ev) * (float)(iv - 1) / (float)nv);
		for (int iu = 0; iu < cu; iu++)
		{
			const float u = (iu == 0) ? 0.0f : (iu == cu - 1 ? 1.0f : eu + (1.0f - 2.0f * eu) * (float)(iu - 1) / (float)nu);
			const int edge = (iu == 0 || iv == 0 || iu == cu - 1 || iv == cv - 1);
			const float push = edge ? edgePush : d->bump * flat * capK * RenClamp(h + 0.9f * (tu * (u - 0.5f) + tv * (v - 0.5f)), 0.0f, 1.0f);
			const float a = RenLerp(a0, a1, u) + shearA * (v - 0.5f);
			const float ta = t0 + w0 * RenProc_Noise3(cosf(a) * 1.9f, sinf(a) * 1.9f, 0.37f, k0), tb = t1 + w1 * RenProc_Noise3(cosf(a) * 1.9f, sinf(a) * 1.9f, 0.37f, k1);
			const RenVec3 p = RenProcGenN_RockPoint(d, a, RenLerp(ta, tb, v), push);
			const float grain = 1.0f + 0.08f * RenProc_Fbm(p.x * 16.0f, p.y * 16.0f, p.z * 16.0f, 2, d->seed + 3u);
			const int vi = RenProc_Vert(b, p, RenV3(0, 1, 0), (float)edge, 0.0f);
			for (int c = 0; c < 3; c++)
			{
				b->v[vi].col[c] = RenClamp(edge ? dark[c] : base[c] * tone * grain * (1.0f + warm * (float)(1 - c)), 0.0f, 1.0f);
			}
		}
	}
	for (int iv = 0; iv + 1 < cv; iv++)
	{
		for (int iu = 0; iu + 1 < cu; iu++)
		{
			const int a = v0 + iv * cu + iu, c = a + 1, e = a + cu, f = e + 1;
			RenProc_Quad(b, a, e, f, c);
		}
	}
}

internal void RenProcGenN_RockStack(RenProc *b, const RenProcGenN_RockDef *d)
{
	const int v0 = b->vc, i0 = b->ic;
	const float y0 = d->rings[0].y, y1 = d->rings[d->n - 1].y;
	const RenProcGenN_Ring topRing = d->rings[d->n - 1];
	const float topR = sqrtf((topRing.rx * topRing.rx + topRing.rz * topRing.rz) * 0.5f);
	const int sideRows = (int)fmaxf(1.0f, floorf((y1 - y0) / d->cellV + 0.5f)), capRows = (int)fmaxf(1.0f, floorf(topR / d->cellH + 0.5f));
	float topc[3];
	RenMat4 saved;
	RenProcGenN_Rgb(d->top, topc);
	RenProcGenN_PushScale(b, &saved, d->scale);

	// miolo escuro: fecha as frestas entre blocos de fiadas diferentes
	{
		const int cs = (d->seg < 0.03f) ? 28 : (d->seg < 0.05f ? 18 : 10), cl = (d->seg < 0.03f) ? 14 : (d->seg < 0.05f ? 9 : 5);
		const float deep = d->bump + d->crack + d->warp + 0.004f;
		float dark[3];
		RenProcGenN_Rgb(d->dark, dark);
		for (int j = 0; j <= cl + 2; j++)
		{
			const float t = (j <= cl) ? (float)j / (float)cl : 1.0f + (float)(j - cl) * 0.5f;
			for (int s = 0; s <= cs; s++)
			{
				const RenVec3 p = RenProcGenN_RockPoint(d, (float)(s % cs) / (float)cs * 6.2831853f, t, deep);
				const int vi = RenProc_Vert(b, p, RenV3(0, 1, 0), 1.0f, 0.0f);
				b->v[vi].col[0] = dark[0], b->v[vi].col[1] = dark[1], b->v[vi].col[2] = dark[2];
			}
		}
		for (int j = 0; j < cl + 2; j++)
		{
			for (int s = 0; s < cs; s++)
			{
				const int a = v0 + j * (cs + 1) + s, c = a + 1, e = a + cs + 1, f = e + 1;
				RenProc_Quad(b, a, e, f, c);
			}
		}
	}
	// fiadas de blocos: lateral (t 0..1) e tampo (t 1..2)
	for (int row = 0; row < sideRows + capRows; row++)
	{
		const int cap = row >= sideRows;
		const int ri = cap ? row - sideRows : row, rn = cap ? capRows : sideRows;
		const unsigned rh = d->seed * 7919u + (unsigned)row * 104729u;
		float t0 = (float)ri / (float)rn, t1 = (float)(ri + 1) / (float)rn, tm, perim, height;
		const float w0 = (ri > 0) ? d->wave / (float)rn : 0.0f, w1 = (ri + 1 < rn) ? d->wave / (float)rn : 0.0f;
		int count;
		if (ri > 0)
			t0 += (RenProcGenN_Hash01(rh + 1u) - 0.5f) * 0.4f / (float)rn;
		if (ri + 1 < rn)
			t1 += (RenProcGenN_Hash01(rh + 104729u + 1u) - 0.5f) * 0.4f / (float)rn;
		tm = (t0 + t1) * 0.5f;
		if (cap)
		{
			perim = 6.2831853f * topR * (1.0f - tm);
			height = (t1 - t0) * topR;
			t0 += 1.0f, t1 += 1.0f;
		}
		else
		{
			const RenProcGenN_Ring r = RenProcGenN_RingAt(d, y0 + (y1 - y0) * tm);
			perim = 6.2831853f * sqrtf((r.rx * r.rx + r.rz * r.rz) * 0.5f) * 1.06f;
			height = (t1 - t0) * (y1 - y0);
		}
		count = (int)fmaxf(cap ? 3.0f : 4.0f, floorf(perim / d->cellH + 0.5f));
		{
			const float phase = RenProcGenN_Hash01(rh + 5u) * 6.2831853f, step = 6.2831853f / (float)count;
			for (int k = 0; k < count; k++)
			{
				const float a0 = phase + ((float)k + (RenProcGenN_Hash01(rh + 100u + (unsigned)k) - 0.5f) * 0.55f) * step;
				const float a1 = phase + ((float)(k + 1) + (RenProcGenN_Hash01(rh + 100u + (unsigned)((k + 1) % count)) - 0.5f) * 0.55f) * step;
				RenProcGenN_RockTile(b, d, a0, a1, t0, t1, w0, w1, rh, rh + 104729u, cap ? 0.0f : d->shear * step, perim / (float)count, height, rh + 1000u + (unsigned)k * 31u);
			}
		}
	}
	RenProc_SmoothNormals(b, v0, i0);
	// cobertura nas faces viradas para cima
	for (int i = v0; i < b->vc; i++)
	{
		RenProcVert *v = &b->v[i];
		const float lx = v->pos[0] / d->scale, ly = v->pos[1] / d->scale, lz = v->pos[2] / d->scale;
		if (d->topAmount > 0.0f && v->nrm[1] > 0.45f && ly > d->topFrom)
		{
			const float n = 0.5f + 0.5f * RenProc_Fbm(lx * d->topFreq, ly * d->topFreq, lz * d->topFreq, 3, d->seed + 21u);
			const float thr = 1.0f - d->topAmount;
			const float t = RenProcGenN_Step(0.45f, 0.75f, v->nrm[1]) * RenProcGenN_Step(thr - 0.12f, thr + 0.12f, n) * (1.0f - (d->topSolid ? 0.0f : 0.45f) * v->uv[0]);
			const float tn = 0.90f + 0.20f * n;
			for (int c = 0; c < 3; c++)
			{
				v->col[c] = RenClamp(RenLerp(v->col[c], topc[c] * tn, t), 0.0f, 1.0f);
			}
		}
	}
	b->xf = saved;
}

// Malha e tamanho dos blocos por LOD (longe = blocos maiores e sem subdivisão).
internal void RenProcGenN_RockLod(RenProcGenN_RockDef *d, int lod)
{
	d->seg = (lod == 0) ? 0.028f : (lod == 1 ? 0.060f : 1.0f);
	if (lod == 1)
	{
		d->cellH *= 1.25f, d->cellV *= 1.25f;
	}
	if (lod >= 2)
	{
		d->cellH *= 2.1f, d->cellV *= 2.1f, d->crackW *= 1.6f;
	}
}

// Pedregulho cartoon: poliedro convexo aleatório (planos de corte) com arestas arredondadas,
// arestas mais claras, musgo em cima. `rad` = meias-medidas, `q` = orientação.
internal void RenProcGenN_Boulder(RenProc *b, RenVec3 c, RenVec3 rad, RenQuat q, int rings, int sides, unsigned base, unsigned edgeHex, unsigned mossHex, float moss, unsigned seed)
{
	enum { PLANES = 20 };
	const int v0 = b->vc, i0 = b->ic;
	RenVec3 pn[PLANES];
	float ph[PLANES], cb[3], ce[3], cm[3];
	RenProcGenN_Rgb(base, cb);
	RenProcGenN_Rgb(edgeHex, ce);
	RenProcGenN_Rgb(mossHex, cm);
	for (int k = 0; k < PLANES; k++)
	{
		const float y = 1.0f - 2.0f * ((float)k + 0.5f) / (float)PLANES, r = sqrtf(1.0f - y * y), a = (float)k * 2.399963f;
		const unsigned h = seed * 977u + (unsigned)k * 131u;
		pn[k] = RenV3Norm(RenV3(r * cosf(a) + 0.5f * (RenProcGenN_Hash01(h) - 0.5f), y + 0.5f * (RenProcGenN_Hash01(h + 1u) - 0.5f), r * sinf(a) + 0.5f * (RenProcGenN_Hash01(h + 2u) - 0.5f)));
		ph[k] = 0.80f + 0.20f * RenProcGenN_Hash01(h + 3u);
	}
	for (int r = 0; r <= rings; r++)
	{
		const float phi = (float)r / (float)rings * 3.14159265f;
		for (int s = 0; s <= sides; s++)
		{
			const float th = (float)(s % sides) / (float)sides * 6.2831853f;
			const RenVec3 d = RenV3(sinf(phi) * cosf(th), cosf(phi), sinf(phi) * sinf(th));
			float r1 = 1e9f, r2 = 1e9f, sum = 0.0f, rr, edge, tone;
			int face = 0, vi;
			RenVec3 p;
			for (int k = 0; k < PLANES; k++)
			{
				const float dn = RenV3Dot(d, pn[k]);
				if (dn > 0.08f)
				{
					const float rk = ph[k] / dn;
					sum += powf(rk, -18.0f);
					if (rk < r1)
					{
						r2 = r1, r1 = rk, face = k;
					}
					else if (rk < r2)
					{
						r2 = rk;
					}
				}
			}
			rr = powf(sum, -1.0f / 18.0f);
			edge = 1.0f - RenProcGenN_Step(0.0f, 0.09f, (r2 - r1) / r1);
			p = RenV3Add(c, RenQRotate(q, RenV3(d.x * rr * rad.x, d.y * rr * rad.y, d.z * rr * rad.z)));
			tone = 0.86f + 0.24f * RenProcGenN_Hash01(seed * 31u + (unsigned)face * 17u);
			vi = RenProc_Vert(b, p, d, (float)s / (float)sides, (float)r / (float)rings);
			for (int k = 0; k < 3; k++)
			{
				b->v[vi].col[k] = RenClamp(RenLerp(cb[k] * tone, ce[k], edge * 0.55f), 0.0f, 1.0f);
			}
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
	RenProc_SmoothNormals(b, v0, i0);
	for (int r = 0; r <= rings; r++)
	{
		RenProcVert *a = &b->v[v0 + r * (sides + 1)], *cc = &b->v[v0 + r * (sides + 1) + sides];
		const RenVec3 m = RenV3Norm(RenV3(a->nrm[0] + cc->nrm[0], a->nrm[1] + cc->nrm[1], a->nrm[2] + cc->nrm[2]));
		a->nrm[0] = cc->nrm[0] = m.x, a->nrm[1] = cc->nrm[1] = m.y, a->nrm[2] = cc->nrm[2] = m.z;
	}
	for (int i = v0; i < b->vc; i++)
	{
		RenProcVert *v = &b->v[i];
		const float n = 0.5f + 0.5f * RenProc_Fbm(v->pos[0] * 3.1f, v->pos[1] * 3.1f, v->pos[2] * 3.1f, 3, seed + 77u);
		const float t = moss * RenProcGenN_Step(0.35f, 0.8f, v->nrm[1]) * RenProcGenN_Step(0.35f, 0.6f, n);
		const float under = 1.0f - 0.22f * RenProcGenN_Step(0.1f, -0.7f, v->nrm[1]);
		for (int k = 0; k < 3; k++)
		{
			v->col[k] = RenClamp(RenLerp(v->col[k], cm[k], t) * under, 0.0f, 1.0f);
		}
	}
}

// ---- rocha inclinada: cunha de lajes, face de corte atrás (-Z), musgo no alto -------------
REN_PROC_GEN(gen_rocha_inclinada, "00_rocha_inclinada.glb", 2.4)
{
	static const RenProcGenN_Ring rings[] = {
	    {0.000f, 0.000f, 0.000f, 0.455f, 0.430f, 7.0f},  {0.140f, 0.000f, -0.018f, 0.445f, 0.405f, 6.0f}, {0.230f, -0.015f, -0.030f, 0.425f, 0.388f, 6.0f},
	    {0.320f, 0.003f, -0.031f, 0.435f, 0.382f, 6.0f}, {0.420f, 0.008f, -0.087f, 0.428f, 0.324f, 6.0f}, {0.510f, 0.020f, -0.137f, 0.408f, 0.275f, 5.0f},
	    {0.600f, 0.063f, -0.179f, 0.363f, 0.232f, 4.0f}, {0.690f, 0.034f, -0.205f, 0.246f, 0.205f, 3.0f}, {0.730f, 0.030f, -0.240f, 0.120f, 0.150f, 2.5f},
	};
	RenProcGenN_RockDef d = {0};
	d.capBump = 1.0f, d.wave = 0.38f;
	d.rings = rings, d.n = 9, d.scale = 2.4f / 0.741f;
	d.cellH = 0.19f, d.cellV = 0.15f;
	d.bump = 0.050f, d.crack = 0.030f, d.crackW = 0.013f, d.warp = 0.020f, d.dome = 0.012f, d.shear = 0.55f;
	d.flatX = 0.0f, d.flatZ = -1.0f, d.flatAmt = 0.75f;
	d.base = 0x8b8173, d.dark = 0x3a342b, d.top = 0x6d7038;
	d.topFrom = 0.30f, d.topAmount = 0.42f, d.topFreq = 5.0f;
	d.seed = seed;
	RenProcGenN_RockLod(&d, lod);
	RenProcGenN_RockStack(b, &d);
}

// ---- paredão nevado: coluna de rocha com colunas verticais e capa de neve ------------------
REN_PROC_GEN(gen_paredao_nevado, "01_paredao_nevado.glb", 8.0)
{
	static const RenProcGenN_Ring rings[] = {
	    {0.000f, -0.015f, 0.000f, 0.302f, 0.290f, 3.6f},  {0.170f, -0.002f, -0.026f, 0.310f, 0.262f, 3.6f}, {0.400f, -0.014f, -0.040f, 0.300f, 0.246f, 3.6f},
	    {0.640f, -0.005f, -0.047f, 0.292f, 0.242f, 3.6f}, {0.860f, -0.004f, -0.053f, 0.294f, 0.236f, 3.3f}, {0.895f, -0.004f, -0.053f, 0.280f, 0.225f, 3.3f},
	};
	static const RenProcGenN_Ring snow[] = {
	    {0.878f, -0.004f, -0.053f, 0.262f, 0.208f, 3.0f},
	    {0.898f, -0.004f, -0.053f, 0.286f, 0.230f, 3.0f},
	    {0.914f, -0.004f, -0.053f, 0.272f, 0.216f, 2.8f},
	};
	RenProcGenN_RockDef d = {0};
	d.capBump = 1.0f, d.wave = 0.38f;
	d.rings = rings, d.n = 6, d.scale = 8.0f / 0.927f;
	d.cellH = 0.105f, d.cellV = 0.30f; // blocos altos e estreitos = colunas
	d.bump = 0.060f, d.crack = 0.026f, d.crackW = 0.013f, d.warp = 0.018f, d.dome = 0.0f;
	d.flatX = 0.0f, d.flatZ = -1.0f, d.flatAmt = 0.85f;
	d.base = 0x6a645d, d.dark = 0x2b2826, d.top = 0xeef3fb;
	d.topFrom = 0.10f, d.topAmount = 0.55f, d.topFreq = 9.0f;
	d.seed = seed;
	RenProcGenN_RockLod(&d, lod);
	RenProcGenN_RockStack(b, &d);
	// capa de neve: laje macia, um pouco saliente
	d.rings = snow, d.n = 3;
	d.cellH = 0.30f, d.cellV = 0.30f, d.bump = 0.014f, d.crack = 0.0f, d.crackW = 0.012f, d.warp = 0.030f, d.dome = 0.012f;
	d.flatAmt = 0.0f;
	d.base = 0xf4f7fc, d.dark = 0xe3eaf6, d.top = 0xffffff;
	d.topFrom = 0.0f, d.topAmount = 1.0f, d.topFreq = 3.0f, d.topSolid = 1, d.wave = 0.0f;
	d.seed = seed + 400u;
	RenProcGenN_RockLod(&d, lod);
	RenProcGenN_RockStack(b, &d);
}

// ---- paredão de granito: coluna de corte liso com contraforte quebrado na frente (+Z) -----
REN_PROC_GEN(gen_paredao_granito, "02_paredao_granito.glb", 8.0)
{
	static const RenProcGenN_Ring rings[] = {
	    {0.000f, 0.000f, 0.000f, 0.264f, 0.315f, 6.0f},  {0.180f, 0.000f, -0.054f, 0.262f, 0.262f, 6.0f}, {0.300f, 0.004f, -0.073f, 0.262f, 0.240f, 6.0f},
	    {0.410f, 0.002f, -0.095f, 0.260f, 0.218f, 6.0f}, {0.530f, 0.001f, -0.153f, 0.258f, 0.160f, 6.0f}, {0.770f, 0.004f, -0.154f, 0.260f, 0.157f, 6.0f},
	    {0.880f, 0.003f, -0.182f, 0.258f, 0.127f, 6.0f}, {0.935f, 0.003f, -0.200f, 0.250f, 0.105f, 5.0f},
	};
	RenProcGenN_RockDef d = {0};
	d.capBump = 1.0f, d.wave = 0.38f;
	d.rings = rings, d.n = 8, d.scale = 8.0f / 0.943f;
	d.cellH = 0.105f, d.cellV = 0.24f;
	d.bump = 0.050f, d.crack = 0.022f, d.crackW = 0.013f, d.warp = 0.014f, d.dome = 0.006f;
	d.flatX = 0.0f, d.flatZ = -1.0f, d.flatAmt = 0.88f;
	d.base = 0x827c73, d.dark = 0x322f29, d.top = 0x5f6a36;
	d.topFrom = 0.25f, d.topAmount = 0.40f, d.topFreq = 7.0f;
	d.seed = seed;
	RenProcGenN_RockLod(&d, lod);
	RenProcGenN_RockStack(b, &d);
}

// ---- rocha plataforma: mesa de estratos horizontais com topo claro e plano -----------------
REN_PROC_GEN(gen_rocha_plataforma, "03_rocha_plataforma.glb", 1.6)
{
	static const RenProcGenN_Ring rings[] = {
	    {0.000f, 0.010f, -0.006f, 0.452f, 0.422f, 3.0f},  {0.082f, -0.018f, -0.021f, 0.415f, 0.403f, 3.0f}, {0.190f, -0.023f, -0.033f, 0.415f, 0.393f, 2.8f},
	    {0.245f, 0.002f, -0.040f, 0.388f, 0.387f, 2.4f},  {0.353f, 0.023f, -0.075f, 0.390f, 0.350f, 2.5f},  {0.395f, 0.000f, -0.120f, 0.360f, 0.300f, 2.5f},
	    {0.425f, -0.015f, -0.170f, 0.320f, 0.245f, 2.5f},
	};
	RenProcGenN_RockDef d = {0};
	d.capBump = 1.0f, d.wave = 0.38f;
	d.rings = rings, d.n = 7, d.scale = 1.6f / 0.434f;
	d.cellH = 0.16f, d.cellV = 0.075f; // blocos baixos e largos = estratos
	d.bump = 0.042f, d.crack = 0.020f, d.crackW = 0.013f, d.warp = 0.020f, d.dome = 0.004f;
	d.base = 0x857b6f, d.dark = 0x38332b, d.top = 0xa89a84;
	d.topFrom = 0.30f, d.topAmount = 0.85f, d.topFreq = 4.0f;
	d.seed = seed;
	RenProcGenN_RockLod(&d, lod);
	RenProcGenN_RockStack(b, &d);
}

// ---- ilha flutuante: cone invertido de blocos com tampo gramado inclinado -------------------
REN_PROC_GEN(gen_ilha_flutuante, "04_ilha_flutuante.glb", 6.0)
{
	static const RenProcGenN_Ring rings[] = {
	    {0.000f, 0.000f, -0.085f, 0.012f, 0.012f, 2.0f},  {0.058f, -0.004f, -0.083f, 0.090f, 0.090f, 2.0f}, {0.173f, -0.013f, -0.054f, 0.146f, 0.163f, 2.2f},
	    {0.288f, -0.002f, -0.005f, 0.204f, 0.275f, 2.4f}, {0.402f, 0.002f, -0.015f, 0.310f, 0.334f, 2.5f},  {0.517f, -0.005f, -0.001f, 0.350f, 0.392f, 2.5f},
	    {0.632f, -0.008f, -0.007f, 0.384f, 0.404f, 2.5f}, {0.760f, 0.000f, -0.006f, 0.394f, 0.416f, 2.5f},  {0.915f, 0.003f, -0.003f, 0.394f, 0.420f, 2.5f},
	};
	RenProcGenN_RockDef d = {0};
	d.capBump = 1.0f, d.wave = 0.38f;
	d.rings = rings, d.n = 9, d.scale = 6.0f / 0.919f;
	d.cellH = 0.125f, d.cellV = 0.175f;
	d.bump = 0.055f, d.crack = 0.026f, d.crackW = 0.013f, d.warp = 0.020f, d.dome = 0.010f;
	d.tiltZ = -0.155f, d.tiltX = 0.0f; // tampo mais alto atrás (-Z)
	d.base = 0x77716a, d.dark = 0x26231e, d.top = 0x3f4623;
	d.topFrom = 0.70f, d.topAmount = 1.0f, d.topFreq = 6.0f, d.topSolid = 1, d.capBump = 0.25f;
	d.seed = seed;
	RenProcGenN_RockLod(&d, lod);
	RenProcGenN_RockStack(b, &d);
}
