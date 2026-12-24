// Ambientação R01 (natureza): geradores por código. Unidade: metros.
// Referências (só para medir forma e cor): ENV_PALMEIRA_R01.glb, ENV_ROCHA_COSTEIRA_R01.glb,
// ENV_TORRE_OBSERVACAO_R01.glb
//
// lod: 0 = perto, 1 = médio, 2 = longe (menos lados, menos folíolos, menos lajes).
//
// Estado: env_rocha_costeira e env_torre_observacao refeitos/criados a partir de medidas da
// referência; env_palmeira ainda é a primeira versão (não refinada); npc_lontra_torcedor não
// existe (ver reports/PROC_natureza_r01.md).
//
// Rocha e torre são descritas nas coordenadas medidas na referência (o GLB cabe num cubo de
// ~1 unidade) e levadas a metros por RenProcNat_RefSpace: base em y = 0, centro em x/z.
// Lofts: os anéis têm de avançar no sentido de right x up, senão as faces ficam para dentro.

// ---- helpers deste arquivo (prefixo RenProcNat_) ----------------------------

// Depois disto, tudo é emitido em unidades da referência. (cx, y0, cz) = centro da base da
// caixa da referência; scale = metros por unidade da referência.
internal void RenProcNat_RefSpace(RenProc *b, float scale, float cx, float y0, float cz)
{
	b->xf = RenM4Mul(RenM4Scale(RenV3(scale, scale, scale)), RenM4Translate(RenV3(-cx, -y0, -cz)));
}

internal void RenProcNat_Mix(float *c, const float *to, float t)
{
	for (int k = 0; k < 3; k++)
	{
		c[k] = RenClamp(c[k] + (to[k] - c[k]) * t, 0.0f, 1.0f);
	}
}

// ---- rocha costeira ---------------------------------------------------------
// Bloco quase vertical de lajes de arenito: quatro colunas separadas por juntas em cruz,
// cada coluna com camadas de altura diferente (as juntas horizontais não se alinham),
// topo inclinado (sobe para -Z), laje oval de capa, placa de base larga, musgo no topo.
typedef struct
{
	unsigned seed;
	int sides;
	int lod;
	float stone[3], crease[3], moss[3], mossDark[3];
} RenProcNatRock;

enum
{
	REN_NAT_SLAB_TOP = 1, // top face is exposed: build a gridded top (moss needs vertices)
	REN_NAT_SLAB_MOSS = 2, // moss may grow on it
	REN_NAT_SLAB_PLATE = 4 // bottom follows the tilt too (a plate lying on a tilted face)
};

// One slab between x0..x1 / z0..z1 (reference units), flat bottom at y0, top at y1 in the
// middle and tilted: tilt = rise per unit towards -Z. Boxy superellipse, bevelled edges.
internal void RenProcNat_Slab(RenProc *b, const RenProcNatRock *st, float x0, float x1, float z0, float z1, float y0, float y1, float tilt, float bevel, float power,
                              int flags, float tone)
{
	RenProcRing r[12];
	const int v0 = b->vc, i0 = b->ic, sides = st->sides;
	const float cx = (x0 + x1) * 0.5f, cz = (z0 + z1) * 0.5f, hx = (x1 - x0) * 0.5f, hz = (z1 - z0) * 0.5f;
	const int mid = (st->lod == 0 && (y1 - y0) > 0.07f) ? 1 : 0;
	const float tilt0 = (flags & REN_NAT_SLAB_PLATE) ? tilt : 0.0f;
	const int topRings = (flags & REN_NAT_SLAB_TOP) ? ((st->lod == 0) ? 3 : (st->lod == 1 ? 2 : 0)) : 0;
	int n = 0, sideRings;
	float ringDark[12], ringTop[12];
	const float wScale = RenV3Len(RenM4Dir(b->xf, RenV3(1, 0, 0)));

#define NAT_RING(yy, inset, tl, dark, top) \
	r[n].c = RenV3(cx, (yy), cz), r[n].right = RenV3(1, 0, 0), r[n].up = RenV3(0, (tl), -1), r[n].rx = hx - (inset), r[n].rz = hz - (inset), r[n].power = power, \
	ringDark[n] = (dark), ringTop[n] = (top), n++
	NAT_RING(y0, bevel * 0.85f, tilt0, 1.0f, 0.0f);
	NAT_RING(y0 + bevel, 0.0f, tilt0, 0.32f, 0.0f);
	if (mid)
	{
		// bedding plane: a shallow groove at a random height, darker below it
		// (hashed, not drawn from b->rng: the LODs must consume the same random sequence)
		const float f = 0.35f + 0.30f * (float)(RenProc_Hash((unsigned)b->vc * 2654435761u + st->seed) & 1023u) / 1023.0f;
		const float ym = y0 + (y1 - y0) * f, tm = tilt0 + (tilt - tilt0) * f;
		NAT_RING(ym - bevel * 0.35f, 0.0f, tm, 0.12f, 0.0f);
		NAT_RING(ym, bevel * 0.30f, tm, 0.62f, 0.0f);
		NAT_RING(ym + bevel * 0.35f, 0.0f, tm, 0.30f, 0.0f);
	}
	NAT_RING(y1 - bevel, 0.0f, tilt, -0.35f, 0.0f);
	NAT_RING(y1, bevel * 0.85f, tilt, (flags & REN_NAT_SLAB_TOP) ? 0.0f : 0.9f, 1.0f);
	sideRings = n;
	for (int k = 0; k < topRings; k++)
	{
		const float f = 1.0f - (float)(k + 1) / (float)(topRings + 1);
		r[n].c = RenV3(cx, y1 + bevel * 0.12f * (1.0f - f), cz), r[n].right = RenV3(1, 0, 0), r[n].up = RenV3(0, tilt, -1);
		r[n].rx = (hx - bevel) * f, r[n].rz = (hz - bevel) * f, r[n].power = power * f + 2.0f * (1.0f - f);
		ringDark[n] = 0.0f, ringTop[n] = 1.0f, n++;
	}
#undef NAT_RING
	RenProc_Color(b, st->stone[0] * tone, st->stone[1] * tone, st->stone[2] * tone);
	RenProc_Loft(b, r, n, sides, 3);
	(void)sideRings;

	// warp (coherent in world space, so neighbours move together), then colour by ring
	for (int i = v0; i < b->vc; i++)
	{
		RenProcVert *v = &b->v[i];
		const float px = v->pos[0] / wScale, py = v->pos[1] / wScale, pz = v->pos[2] / wScale;
		const float wx = RenProc_Fbm(px * 5.0f + 3.0f, py * 7.0f, pz * 5.0f, 2, st->seed + 11u);
		const float wz = RenProc_Fbm(px * 5.0f - 9.0f, py * 7.0f + 4.0f, pz * 5.0f, 2, st->seed + 23u);
		const float wy = RenProc_Fbm(px * 3.5f, 0.0f, pz * 3.5f, 2, st->seed + 37u);
		// low frequency: whole blocks lean and bulge together; high frequency: chipped faces
		const float lx = RenProc_Fbm(px * 2.3f + 1.0f, py * 3.1f, pz * 2.3f, 2, st->seed + 41u), lz = RenProc_Fbm(px * 2.3f - 4.0f, py * 3.1f + 2.0f, pz * 2.3f, 2, st->seed + 43u);
		v->pos[0] += (wx * 0.006f + lx * 0.014f) * wScale;
		v->pos[2] += (wz * 0.006f + lz * 0.014f) * wScale;
		v->pos[1] += wy * 0.006f * wScale * RenClamp(py * 6.0f, 0.0f, 1.0f);
	}
	RenProc_SmoothNormals(b, v0, i0);
	for (int k = 0; k < n; k++) // loft seam
	{
		RenProcVert *a = &b->v[v0 + k * (sides + 1)], *c = &b->v[v0 + k * (sides + 1) + sides];
		const RenVec3 m = RenV3Norm(RenV3(a->nrm[0] + c->nrm[0], a->nrm[1] + c->nrm[1], a->nrm[2] + c->nrm[2]));
		a->nrm[0] = c->nrm[0] = m.x, a->nrm[1] = c->nrm[1] = m.y, a->nrm[2] = c->nrm[2] = m.z;
	}
	for (int i = v0; i < b->vc; i++)
	{
		RenProcVert *v = &b->v[i];
		const int ring = (i - v0) / (sides + 1);
		const float px = v->pos[0] / wScale, py = v->pos[1] / wScale, pz = v->pos[2] / wScale;
		const float dark = (ring < n) ? ringDark[ring] : ((v->nrm[1] > 0.0f) ? 0.0f : 1.0f);
		const float top = (ring < n) ? ringTop[ring] : ((v->nrm[1] > 0.0f) ? 1.0f : 0.0f);
		// strata: thin darker bands along the bedding, a little blotchy
		const float grain = 1.0f + 0.07f * RenProc_Fbm(px * 6.0f, py * 26.0f, pz * 6.0f, 2, st->seed + 5u) + 0.05f * RenProc_Fbm(px * 2.2f, py * 2.2f, pz * 2.2f, 2, st->seed + 6u);
		for (int k = 0; k < 3; k++)
		{
			v->col[k] = RenClamp(v->col[k] * grain, 0.0f, 1.0f);
		}
		if (dark >= 0.0f)
		{
			RenProcNat_Mix(v->col, st->crease, dark * 0.85f);
		}
		else // sunlit top edge: a lighter rim, as painted on the reference
		{
			const float hi[3] = {1.0f, 0.86f, 0.66f};
			RenProcNat_Mix(v->col, hi, -dark);
		}
		if (top > 0.0f) // faces that look at the sky are paler
		{
			const float pale[3] = {0.92f, 0.72f, 0.50f};
			RenProcNat_Mix(v->col, pale, 0.45f * top);
		}
		if ((flags & REN_NAT_SLAB_MOSS) && top > 0.0f)
		{
			const float m = RenProc_Fbm(px * 4.6f + 1.7f, py * 1.5f, pz * 4.6f - 2.3f, 3, st->seed + 77u) + 0.10f;
			const float d = RenProc_Fbm(px * 17.0f, 0.0f, pz * 17.0f, 2, st->seed + 78u);
			const float t = RenClamp((m + d * 0.25f) * 7.0f, 0.0f, 1.0f) * top * 0.40f;
			float mc[3];
			for (int k = 0; k < 3; k++)
			{
				mc[k] = st->mossDark[k] + (st->moss[k] - st->mossDark[k]) * RenClamp(0.5f + d * 1.6f, 0.0f, 1.0f);
			}
			RenProcNat_Mix(v->col, mc, t);
		}
	}
}

// Moss clump: a flat irregular cushion lying on a (tilted) top face.
internal void RenProcNat_MossPatch(RenProc *b, const RenProcNatRock *st, float x, float y, float z, float tilt, float radius)
{
	const RenMat4 saved = b->xf;
	RenMat4 sh = RenM4Translate(RenV3(x, y, z));
	const float k = RenProc_Rand(b);
	const int rings = (st->lod == 0) ? 4 : (st->lod == 1 ? 3 : 2), sides = (st->lod == 0) ? 11 : (st->lod == 1 ? 7 : 5);
	const int v0 = b->vc;
	sh.m[9] = -tilt; // y follows the face: rises towards -Z
	b->xf = RenM4Mul(saved, sh);
	RenProc_Color(b, st->mossDark[0] + (st->moss[0] - st->mossDark[0]) * k, st->mossDark[1] + (st->moss[1] - st->mossDark[1]) * k,
	              st->mossDark[2] + (st->moss[2] - st->mossDark[2]) * k);
	RenProc_Blob(b, RenV3(0, 0, 0), RenV3(radius * RenProc_RandRange(b, 0.8f, 1.35f), radius * 0.06f + 0.0025f, radius * RenProc_RandRange(b, 0.8f, 1.35f)), rings, sides,
	             (st->lod < 2) ? 0.50f : 0.0f, 1.9f, st->seed + (unsigned)v0);
	for (int i = v0; i < b->vc; i++) // lighter, yellower crown
	{
		const float up = RenClamp(b->v[i].nrm[1], 0.0f, 1.0f);
		b->v[i].col[0] = RenClamp(b->v[i].col[0] * (0.92f + 0.16f * up), 0.0f, 1.0f);
		b->v[i].col[1] = RenClamp(b->v[i].col[1] * (0.92f + 0.13f * up), 0.0f, 1.0f);
	}
	b->xf = saved;
}

REN_PROC_GEN(env_rocha_costeira, "ENV_ROCHA_COSTEIRA_R01.glb", 1.9)
{
	RenProcNatRock st = {seed, (lod == 0) ? 20 : (lod == 1 ? 12 : 8), lod, {0.85f, 0.615f, 0.395f}, {0.34f, 0.18f, 0.08f}, {0.66f, 0.61f, 0.12f}, {0.46f, 0.46f, 0.08f}};
	// column footprints (reference units) and their top planes
	const float jx = 0.025f + RenProc_RandRange(b, -0.02f, 0.02f), jxb = 0.105f + RenProc_RandRange(b, -0.02f, 0.02f), jz = RenProc_RandRange(b, -0.025f, 0.025f);
	const float gap = 0.006f;
	const struct
	{
		float x0, x1, z0, z1; // inner faces at the joints, outer faces at the block limits
		float topMid, tilt;   // top height at z = 0 and rise towards -Z
		int outL, outR, outF, outB;
	} col[4] = {
	    {-0.355f, jx - gap, jz + gap, 0.350f, 0.212f, 0.19f, 1, 0, 1, 0},   // left front
	    {jx + gap, 0.384f, jz + gap, 0.340f, 0.224f, 0.10f, 0, 1, 1, 0},    // right front
	    {-0.357f, jxb - gap, -0.432f, jz - gap, 0.212f, 0.19f, 1, 0, 0, 1}, // left back
	    {jxb + gap, 0.382f, -0.432f, jz - gap, 0.224f, 0.09f, 0, 1, 0, 1},  // right back
	};
	RenProcNat_RefSpace(b, 1.9f / 0.6612f, -0.002f, -0.3501f, -0.028f);

	// base plate
	RenProcNat_Slab(b, &st, -0.455f, 0.453f, -0.472f, 0.414f, -0.350f, -0.262f, 0.0f, 0.011f, 12.0f, REN_NAT_SLAB_TOP, 0.90f);

	for (int c = 0; c < 4; c++)
	{
		float y = -0.268f;
		const float czc = (col[c].z0 + col[c].z1) * 0.5f;
		const float topC = col[c].topMid - col[c].tilt * czc; // top at the column centre
		for (;;)
		{
			float h = RenProc_RandRange(b, 0.066f, 0.125f);
			float x0 = col[c].x0, x1 = col[c].x1, z0 = col[c].z0, z1 = col[c].z1;
			const float tone = RenProc_RandRange(b, 0.92f, 1.06f);
			const float jl = RenProc_RandRange(b, -0.014f, 0.008f), jr = RenProc_RandRange(b, -0.014f, 0.008f), jf = RenProc_RandRange(b, -0.016f, 0.008f),
			            jb = RenProc_RandRange(b, -0.010f, 0.006f);
			const float split = RenProc_Rand(b), splitAt = RenProc_RandRange(b, 0.35f, 0.65f);
			int last = 0;
			float y1, tilt = 0.0f, bevel;
			if (lod >= 2)
			{
				h *= 2.0f;
			}
			y1 = y + h;
			if (topC - y1 < 0.075f) // close to the top: this is the wedge that closes the column
			{
				y1 = topC, last = 1, tilt = col[c].tilt;
			}
			{
				const float ym = (y + y1) * 0.5f;
				const float wide = (ym < -0.13f) ? 1.0f : 0.0f; // lower tier is a step wider
				if (col[c].outL)
					x0 += jl - 0.038f * wide;
				if (col[c].outR)
					x1 += jr + 0.022f * wide;
				if (col[c].outF)
					z1 += jf + 0.020f * wide - 0.20f * RenClamp(ym + 0.10f, 0.0f, 1.0f); // front face leans back
				if (col[c].outB)
					z0 += jb;
			}
			bevel = (y1 - y) * 0.16f < 0.012f ? (y1 - y) * 0.16f : 0.012f;
			if (!last && lod < 2 && split < 0.55f)
			{
				// vertical joint inside the course: two blocks side by side along the outer face
				if ((c + (int)(split * 40.0f)) & 1)
				{
					const float xm = x0 + (x1 - x0) * splitAt;
					RenProcNat_Slab(b, &st, x0, xm - 0.004f, z0, z1, y + 0.003f, y1, 0.0f, bevel, 9.0f, 0, tone);
					RenProcNat_Slab(b, &st, xm + 0.004f, x1, z0 + 0.006f, z1 - (col[c].outF ? 0.010f : 0.0f), y + 0.003f, y1, 0.0f, bevel, 9.0f, 0, tone * 0.96f);
				}
				else
				{
					const float zm = z0 + (z1 - z0) * splitAt;
					RenProcNat_Slab(b, &st, x0, x1, z0, zm - 0.004f, y + 0.003f, y1, 0.0f, bevel, 9.0f, 0, tone);
					RenProcNat_Slab(b, &st, x0 + (col[c].outL ? 0.010f : 0.0f), x1 - (col[c].outR ? 0.010f : 0.0f), zm + 0.004f, z1, y + 0.003f, y1, 0.0f, bevel, 9.0f, 0,
					                tone * 0.96f);
				}
			}
			else
			{
				RenProcNat_Slab(b, &st, x0, x1, z0, z1, y + 0.003f, y1, tilt, bevel, 9.0f, last ? (REN_NAT_SLAB_TOP | REN_NAT_SLAB_MOSS) : 0, tone);
			}
			y = y1;
			if (last)
			{
				break;
			}
		}
	}
	// cap stones: a large oval one over the left half, a small one on the right
	RenProcNat_Slab(b, &st, -0.325f, 0.105f, -0.385f, 0.255f, 0.205f + 0.19f * 0.065f, 0.250f + 0.19f * 0.065f, 0.19f, 0.012f, 2.9f, REN_NAT_SLAB_TOP | REN_NAT_SLAB_MOSS | REN_NAT_SLAB_PLATE,
	                1.04f);
	if (lod < 2)
	{
		RenProcNat_Slab(b, &st, 0.13f, 0.365f, -0.40f, -0.06f, 0.228f + 0.09f * 0.23f, 0.248f + 0.09f * 0.23f, 0.09f, 0.008f, 4.5f, REN_NAT_SLAB_TOP | REN_NAT_SLAB_MOSS | REN_NAT_SLAB_PLATE, 1.0f);
	}
	// moss clumps: mostly round the rim of the big cap stone, a few on the right columns
	{
		const int onCap = (lod == 0) ? 20 : (lod == 1 ? 12 : 5), onRight = (lod == 0) ? 10 : (lod == 1 ? 6 : 2);
		for (int i = 0; i < onCap; i++)
		{
			const float u = ((float)i + RenProc_RandRange(b, -0.3f, 0.3f)) / (float)onCap;
			const float a = 2.2f + 5.0f * u * u; // crowded on the back-left rim, thinning round the stone
			const float rr = (i % 3 == 2) ? RenProc_RandRange(b, 0.15f, 0.5f) : RenProc_RandRange(b, 0.62f, 0.86f);
			const float x = -0.110f + cosf(a) * 0.200f * rr, z = -0.065f + sinf(a) * 0.300f * rr;
			RenProcNat_MossPatch(b, &st, x, 0.2635f - 0.19f * z, z, 0.19f, RenProc_RandRange(b, 0.022f, 0.062f) * (lod == 2 ? 1.5f : 1.0f));
		}
		for (int i = 0; i < onRight; i++)
		{
			const float x = RenProc_RandRange(b, 0.09f, 0.34f), z = RenProc_RandRange(b, -0.36f, 0.26f);
			const int front = z > jz;
			const float tilt = front ? 0.10f : 0.09f;
			float y = 0.224f - tilt * z;
			if (!front && lod < 2 && x > 0.14f && x < 0.355f && z > -0.39f && z < -0.07f)
			{
				y += 0.020f; // on the small cap stone
			}
			if (front && x < jx + 0.03f)
			{
				continue; // would straddle the joint
			}
			RenProcNat_MossPatch(b, &st, x, y, z, tilt, RenProc_RandRange(b, 0.022f, 0.045f) * (lod == 2 ? 1.5f : 1.0f));
		}
	}
	b->xf = RenM4Identity();
}

// ---- palmeira ---------------------------------------------------------------
// Tronco curvo com anéis, base bojuda, copa com folhas arqueadas de folíolos pendentes.
internal RenVec3 RenProcEnv_PalmTrunk(float t) // t 0..1, object space (metres)
{
	// leans one way at the foot and recovers towards the crown (gentle S)
	const float h = 4.55f * t;
	const float x = 0.62f * sinf(t * 2.2f) - 0.18f * t * t;
	const float z = 0.20f * t * t;
	return RenV3(x, h, z);
}

REN_PROC_GEN(env_palmeira, "ENV_PALMEIRA_R01.glb", 6.0)
{
	const int sides = (lod == 0) ? 14 : (lod == 1 ? 9 : 6);
	const int segs = (lod == 0) ? 34 : (lod == 1 ? 16 : 8);
	const int fronds = (lod == 0) ? 17 : (lod == 1 ? 13 : 9);
	const int rachis = (lod == 0) ? 12 : (lod == 1 ? 8 : 5);
	const int leaflets = (lod == 0) ? 22 : (lod == 1 ? 12 : 0); // per side; lod 2 = one wide blade per frond
	RenVec3 pts[40];
	float rad[40];
	RenVec3 crown;

	// trunk: bulb at the foot, ring ripples (old leaf scars)
	for (int i = 0; i <= segs; i++)
	{
		const float t = (float)i / (float)segs;
		const float bulb = 0.16f * expf(-t * 11.0f);
		const float ripple = (lod == 0) ? 0.012f * sinf(t * 150.0f) : 0.0f;
		pts[i] = RenProcEnv_PalmTrunk(t);
		rad[i] = 0.17f - 0.055f * t + bulb + ripple;
	}
	RenProc_Hex(b, 0x8d8477);
	b->colVar = 0.06f;
	RenProc_Tube(b, pts, rad, segs + 1, sides, 1);
	crown = pts[segs];

	// crown heart
	RenProc_Hex(b, 0x6b6a55);
	RenProc_Blob(b, RenV3(crown.x, crown.y + 0.05f, crown.z), RenV3(0.20f, 0.26f, 0.20f), 6, sides, 0.0f, 1.0f, seed);

	// fronds
	RenProc_Material(b, REN_PM_FOLIAGE);
	b->wind = 1.0f;
	b->colVar = 0.10f;
	for (int f = 0; f < fronds; f++)
	{
		const float az = ((float)f + RenProc_RandRange(b, -0.25f, 0.25f)) / (float)fronds * 6.2831853f;
		const int tier = f % 3;                                         // 0 = upright young, 2 = old hanging
		const float lift = (tier == 0) ? 0.95f : (tier == 1 ? 0.45f : 0.05f);
		const float len = RenProc_RandRange(b, 1.55f, 1.95f) * (tier == 0 ? 0.85f : 1.0f);
		const float droop = (tier == 0) ? 1.3f : (tier == 1 ? 1.9f : 2.5f);
		const RenVec3 out = RenV3(cosf(az), 0.0f, sinf(az));
		const RenVec3 side = RenV3(-sinf(az), 0.0f, cosf(az));
		RenVec3 sp[16];
		float rr[16];
		const float tone = RenProc_RandRange(b, 0.85f, 1.1f);

		for (int i = 0; i <= rachis; i++)
		{
			const float t = (float)i / (float)rachis;
			// arc: goes up and out, then bends down under its own weight
			const float along = len * (t - 0.18f * t * t * t);
			const float up = len * (lift * t - droop * 0.5f * t * t * (0.6f + 0.4f * t));
			sp[i] = RenV3Add(RenV3(crown.x, crown.y + 0.12f, crown.z), RenV3Add(RenV3Scale(out, along * 0.98f), RenV3(0, up * 0.55f, 0)));
			rr[i] = 0.028f * (1.0f - 0.8f * t);
		}
		RenProc_Color(b, 0.36f * tone, 0.42f * tone, 0.30f * tone);
		b->wind = 0.4f;
		RenProc_Tube(b, sp, rr, rachis + 1, 5, 0);
		b->wind = 1.0f;

		if (leaflets == 0)
		{
			float w[16];
			for (int i = 0; i <= rachis; i++)
			{
				const float t = (float)i / (float)rachis;
				w[i] = 0.42f * sinf(3.14159f * (0.08f + 0.92f * t)) + 0.02f;
			}
			RenProc_Color(b, 0.33f * tone, 0.41f * tone, 0.28f * tone);
			RenProc_Blade(b, sp, w, rachis + 1, side, -0.35f);
			continue;
		}
		for (int s = 0; s < 2; s++)
		{
			const float sgn = s ? -1.0f : 1.0f;
			for (int k = 0; k < leaflets; k++)
			{
				const float t = 0.10f + 0.90f * ((float)k + 0.5f) / (float)leaflets;
				const float ft = t * (float)rachis;
				const int i0 = (int)ft < rachis ? (int)ft : rachis - 1;
				const RenVec3 root = RenV3Lerp(sp[i0], sp[i0 + 1], ft - (float)i0);
				const RenVec3 tang = RenV3Norm(RenV3Sub(sp[i0 + 1], sp[i0]));
				const float ll = (0.50f * sinf(3.14159f * (0.12f + 0.80f * t)) + 0.10f) * RenProc_RandRange(b, 0.85f, 1.1f);
				// leaflets sweep forward along the rachis and hang down
				const RenVec3 dir = RenV3Norm(RenV3Add(RenV3Scale(side, sgn * 0.85f), RenV3Add(RenV3Scale(tang, 0.45f), RenV3(0, -0.15f, 0))));
				RenVec3 lp[4];
				float lw[4];
				const float g = RenProc_RandRange(b, 0.9f, 1.08f) * tone;
				for (int j = 0; j < 4; j++)
				{
					const float u = (float)j / 3.0f;
					lp[j] = RenV3Add(root, RenV3Add(RenV3Scale(dir, ll * u), RenV3(0, -ll * 0.55f * u * u, 0)));
					lw[j] = 0.030f * sinf(3.14159f * (0.15f + 0.80f * u)) + 0.004f;
				}
				RenProc_Color(b, 0.31f * g, 0.40f * g, 0.27f * g);
				RenProc_Blade(b, lp, lw, 4, tang, 0.25f);
			}
		}
	}
	b->wind = 0.0f;
	RenProc_Material(b, REN_PM_MATTE);
}

// ---- torre de observação ----------------------------------------------------
// Torre de salva-vidas de madeira: 4 postes sobre sapatas, travessas baixas, 4 escoras que
// sobem dos postes até o meio do deque, deque de pranchas com guarda-corpo (aberto na frente
// para a escada), telhado de uma água de chapa ondulada turquesa (alto em -X), escada
// encostada na frente (+Z) e bandeirola laranja. Os vãos entre as peças ficam abertos.
typedef struct
{
	int lod;
	unsigned seed;
} RenProcNatWood;

internal void RenProcNat_WoodShade(RenProc *b, RenProcVert *v, void *user)
{
	const RenProcNatWood *w = (const RenProcNatWood *)user;
	// weathered ends, long soft streaks along the piece
	const float e = fabsf(v->uv[1] * 2.0f - 1.0f);
	const float k = (1.0f - 0.16f * e * e * e * e) * (1.0f + 0.10f * RenProc_Fbm(v->pos[0] * 1.3f, v->pos[1] * 1.3f, v->pos[2] * 1.3f, 2, w->seed + 3u));
	(void)b;
	for (int c = 0; c < 3; c++)
	{
		v->col[c] = RenClamp(v->col[c] * k, 0.0f, 1.0f);
	}
}

// Squared timber from a to c. hw = half width (horizontal for a horizontal piece), hh = half
// height. Rounded arrises up close, plain 4 faces far away. segs > 1 adds rings (tone varies).
internal void RenProcNat_Beam(RenProc *b, const RenProcNatWood *w, RenVec3 a, RenVec3 c, float hw, float hh, int segs, int small)
{
	RenProcRing r[6];
	const RenVec3 t = RenV3Norm(RenV3Sub(c, a));
	const RenVec3 ref = (fabsf(t.y) < 0.9f) ? RenV3(0, 1, 0) : RenV3(1, 0, 0);
	const RenVec3 right = RenV3Norm(RenV3Cross(ref, t)), up = RenV3Cross(t, right);
	const int plain = (w->lod >= 2) || (w->lod == 1 && small);
	const int n = ((w->lod == 0) ? segs : 1) + 1;
	for (int i = 0; i < n; i++)
	{
		r[i].c = RenV3Lerp(a, c, (float)i / (float)(n - 1));
		if (plain) // 4 sides: the ring axes are the diagonals of the section
		{
			r[i].right = RenV3Add(RenV3Scale(right, hw), RenV3Scale(up, hh));
			r[i].up = RenV3Add(RenV3Scale(right, -hw), RenV3Scale(up, hh));
			r[i].rx = r[i].rz = 1.0f;
			r[i].power = 2.0f;
		}
		else
		{
			r[i].right = right, r[i].up = up, r[i].rx = hw, r[i].rz = hh, r[i].power = 5.0f;
		}
	}
	RenProc_Loft(b, r, n, plain ? 4 : 8, (w->lod >= 2 && small) ? 0 : 3);
}

internal void RenProcNat_WoodTone(RenProc *b, float k)
{
	const float t = k * RenProc_RandRange(b, 0.90f, 1.08f);
	RenProc_Color(b, 0.635f * t, 0.535f * t, 0.410f * t);
}

typedef struct
{
	float z0, z1, waves; // world space
	unsigned seed;
	float scale, cx, y0, cz, amp; // reference space -> world, wave amplitude (0 = no underside tint)
} RenProcNatRoof;

internal void RenProcNat_RoofShade(RenProc *b, RenProcVert *v, void *user)
{
	const RenProcNatRoof *r = (const RenProcNatRoof *)user;
	const float w = (v->pos[2] - r->z0) / (r->z1 - r->z0);
	const float crest = cosf(w * r->waves * 6.2831853f);
	const float dirt = RenProc_Fbm(v->pos[0] * 1.1f, v->pos[1] * 1.1f, v->pos[2] * 0.5f, 3, r->seed + 21u);
	const float k = 0.90f + 0.13f * crest + 0.10f * dirt;
	(void)b;
	for (int c = 0; c < 3; c++)
	{
		v->col[c] = RenClamp(v->col[c] * k, 0.0f, 1.0f);
	}
	// underside of the sheet (below the middle surface, measured in reference units): unpainted
	if (r->amp > 0.0f && (v->pos[1] / r->scale + r->y0 - (0.287f - 0.547f * (v->pos[0] / r->scale + r->cx) - 0.143f * (v->pos[2] / r->scale + r->cz))) * 0.877f <
	                         r->amp * cosf(w * r->waves * 6.2831853f))
	{
		const float under[3] = {0.17f, 0.27f, 0.27f};
		RenProcNat_Mix(v->col, under, 0.75f);
	}
	else if (dirt < -0.22f) // a few rusty stains
	{
		const float rust[3] = {0.55f, 0.36f, 0.22f};
		RenProcNat_Mix(v->col, rust, RenClamp((-0.22f - dirt) * 3.0f, 0.0f, 0.55f));
	}
}

REN_PROC_GEN(env_torre_observacao, "ENV_TORRE_OBSERVACAO_R01.glb", 6.0)
{
	RenProcNatWood wood = {lod, seed};
	const float S = 6.0f / 0.92f;
	const float zF = 0.057f, zB = -0.2525f;
	const float sway = RenProc_RandRange(b, -0.004f, 0.004f); // seed: the whole frame racks a hair
// measured on the reference (reference units):
#define NAT_ROOF_Y(x, z) (0.287f - 0.547f * (x) - 0.143f * (z)) // middle of the roof sheet
#define NAT_DECK_Y(z) (-0.038f * (z))                           // the deck climbs a little towards the back
#define NAT_POST_X(right, y) ((right) ? 0.169f - 0.0195f * ((y) + 0.45f) : -0.162f + 0.0166f * ((y) + 0.45f)) // legs are splayed
#define NAT_BEAM(x0, y0, z0, x1, y1, z1, hw, hh, segs, small, tone) \
	RenProcNat_WoodTone(b, (tone)), RenProcNat_Beam(b, &wood, RenV3((x0), (y0), (z0)), RenV3((x1), (y1), (z1)), (hw), (hh), (segs), (small))
	RenProcNat_RefSpace(b, S, 0.0148f, -0.4761f, -0.0189f);

	// footings: squat stone blocks
	RenProc_Hex(b, 0xa39684);
	b->colVar = 0.04f;
	for (int i = 0; i < 4; i++)
	{
		const float x = NAT_POST_X(i & 1, -0.46f), z = (i & 2) ? zB : zF;
		RenProcRing r[3];
		const float ys[3] = {-0.4761f, -0.458f, -0.446f}, hs[3] = {0.034f, 0.034f, 0.027f};
		for (int k = 0; k < 3; k++)
		{
			r[k].c = RenV3(x, ys[k], z), r[k].right = RenV3(1, 0, 0), r[k].up = RenV3(0, 0, -1), r[k].rx = r[k].rz = hs[k], r[k].power = 6.0f;
		}
		RenProc_Loft(b, r, 3, (lod == 0) ? 12 : (lod == 1 ? 8 : 4), 2);
	}

	b->shade = RenProcNat_WoodShade;
	b->shadeUser = &wood;
	b->colVar = 0.035f;

	// posts (left pair is taller: the roof is high on -X)
	for (int i = 0; i < 4; i++)
	{
		const int right = i & 1;
		const float z = (i & 2) ? zB : zF;
		const float xt = NAT_POST_X(right, right ? 0.19f : 0.35f) + sway;
		NAT_BEAM(NAT_POST_X(right, -0.45f), -0.450f, z, xt, NAT_ROOF_Y(xt, z) - 0.030f, z, 0.0195f, 0.0195f, 4, 0, 1.0f);
	}
	// low rails: front/back outside the posts, sides between them
	NAT_BEAM(-0.192f, -0.377f, zF + 0.028f, 0.190f, -0.377f, zF + 0.028f, 0.012f, 0.0175f, 2, 0, 0.95f);
	NAT_BEAM(-0.192f, -0.377f, zB - 0.026f, 0.190f, -0.377f, zB - 0.026f, 0.012f, 0.0175f, 2, 0, 0.95f);
	NAT_BEAM(NAT_POST_X(0, -0.377f), -0.377f, zF + 0.012f, NAT_POST_X(0, -0.377f), -0.377f, zB - 0.012f, 0.011f, 0.016f, 2, 0, 0.92f);
	NAT_BEAM(NAT_POST_X(1, -0.377f), -0.377f, zF + 0.012f, NAT_POST_X(1, -0.377f), -0.377f, zB - 0.012f, 0.011f, 0.016f, 2, 0, 0.92f);
	// braces: only two, as in the reference (front-left post and back-right post), both
	// climbing to the underside of the deck near its middle
	NAT_BEAM(-0.152f, -0.350f, zF - 0.008f, -0.042f, -0.108f, -0.090f, 0.014f, 0.012f, 2, 0, 0.88f);
	NAT_BEAM(0.156f, -0.350f, zB + 0.008f, -0.022f, -0.106f, -0.160f, 0.014f, 0.012f, 2, 0, 0.88f);
	// deck frame
	NAT_BEAM(-0.200f, -0.097f + NAT_DECK_Y(0.088f), 0.088f, 0.196f, -0.097f + NAT_DECK_Y(0.088f), 0.088f, 0.012f, 0.017f, 2, 0, 0.97f);
	NAT_BEAM(-0.200f, -0.097f + NAT_DECK_Y(-0.278f), -0.278f, 0.196f, -0.097f + NAT_DECK_Y(-0.278f), -0.278f, 0.012f, 0.017f, 2, 0, 0.97f);
	NAT_BEAM(-0.188f, -0.097f + NAT_DECK_Y(0.098f), 0.098f, -0.188f, -0.097f + NAT_DECK_Y(-0.290f), -0.290f, 0.012f, 0.017f, 2, 0, 0.93f);
	NAT_BEAM(0.184f, -0.097f + NAT_DECK_Y(0.098f), 0.098f, 0.184f, -0.097f + NAT_DECK_Y(-0.290f), -0.290f, 0.012f, 0.017f, 2, 0, 0.93f);
	// deck planks (run along Z)
	{
		const int planks = (lod >= 2) ? 2 : 8;
		const float x0 = -0.196f, x1 = 0.192f, w = (x1 - x0) / (float)planks;
		for (int i = 0; i < planks; i++)
		{
			const float x = x0 + w * ((float)i + 0.5f);
			const float za = 0.096f + RenProc_RandRange(b, -0.004f, 0.004f), zb = -0.288f + RenProc_RandRange(b, -0.004f, 0.004f);
			NAT_BEAM(x, -0.068f + NAT_DECK_Y(za), za, x, -0.068f + NAT_DECK_Y(zb), zb, w * 0.5f - 0.0025f, 0.011f, 2, 0, 0.84f + 0.10f * (float)(i & 1));
		}
	}
	// guard rail: back and sides complete, front only on the right (the ladder lands on the left)
	{
		const float yF = 0.034f, yB = 0.056f; // the side rails climb a little towards the back
		const float bal[9][3] = {{-0.058f, yB, -0.274f}, {0.052f, yB, -0.274f}, {-0.188f, 0.041f, -0.030f}, {-0.188f, 0.049f, -0.155f}, {0.186f, 0.041f, -0.030f},
		                         {0.186f, 0.049f, -0.155f}, {0.050f, 0.024f, 0.088f}, {0.104f, 0.024f, 0.088f}, {0.010f, 0.024f, 0.088f}};
		NAT_BEAM(-0.196f, yB, -0.274f, 0.196f, yB, -0.274f, 0.011f, 0.012f, 2, 0, 1.0f);
		NAT_BEAM(-0.188f, yF, 0.096f, -0.188f, yB, -0.286f, 0.011f, 0.012f, 2, 0, 1.0f);
		NAT_BEAM(0.186f, yF, 0.096f, 0.186f, yB, -0.286f, 0.011f, 0.012f, 2, 0, 1.0f);
		NAT_BEAM(0.002f, 0.024f, 0.088f, 0.196f, 0.024f, 0.088f, 0.011f, 0.011f, 1, 0, 1.0f);
		for (int i = 0; i < 9; i++)
		{
			NAT_BEAM(bal[i][0], -0.060f + NAT_DECK_Y(bal[i][2]), bal[i][2], bal[i][0], bal[i][1] - 0.008f, bal[i][2], 0.0095f, 0.0095f, 1, 1, 0.94f);
		}
	}
	// roof frame: two trusses in the post planes (tie beam + rafter + strut), plates and
	// purlins along Z between them
	for (int i = 0; i < 2; i++)
	{
		const float z = i ? zB - 0.010f : zF - 0.012f;
		const float xr = (NAT_ROOF_Y(0.0f, z) - 0.036f - 0.207f) / 0.547f; // where the tie beam meets the rafter
		NAT_BEAM(-0.182f, 0.207f, z, xr - 0.006f, 0.207f, z, 0.010f, 0.0165f, 2, 0, 0.98f);
		NAT_BEAM(-0.188f, NAT_ROOF_Y(-0.188f, z) - 0.031f, z, 0.190f, NAT_ROOF_Y(0.190f, z) - 0.031f, z, 0.011f, 0.011f, 2, 0, 0.90f);
		NAT_BEAM(-0.050f, 0.222f, z, -0.050f, NAT_ROOF_Y(-0.050f, z) - 0.036f, z, 0.009f, 0.009f, 1, 1, 0.94f);
	}
	{
		const float xs[4] = {-0.156f, -0.010f, 0.066f, 0.157f};
		for (int i = 0; i < ((lod >= 2) ? 0 : 4); i++)
		{
			const float za = zF + 0.020f, zb = zB - 0.022f;
			NAT_BEAM(xs[i], NAT_ROOF_Y(xs[i], za) - 0.031f, za, xs[i], NAT_ROOF_Y(xs[i], zb) - 0.031f, zb, 0.011f, 0.009f, 2, 0, 0.90f);
		}
		NAT_BEAM(-0.158f, 0.205f, zF - 0.012f, -0.158f, 0.205f, zB + 0.012f, 0.010f, 0.014f, 2, 0, 0.95f);
	}
	// ladder leaning on the front edge of the deck
	{
		const RenVec3 foot = RenV3(0, -0.458f, 0.264f), head = RenV3(0, -0.018f, 0.102f);
		const float xa = -0.113f, xb = 0.032f;
		NAT_BEAM(xa, foot.y, foot.z, xa, head.y, head.z, 0.010f, 0.013f, 3, 0, 1.02f);
		NAT_BEAM(xb, foot.y, foot.z, xb, head.y, head.z, 0.010f, 0.013f, 3, 0, 1.02f);
		for (int i = 0; i < 7; i++)
		{
			const float y = -0.410f + 0.0517f * (float)i, t = (y - foot.y) / (head.y - foot.y);
			const float z = foot.z + (head.z - foot.z) * t + 0.012f;
			NAT_BEAM(xa - 0.016f, y, z, xb + 0.016f, y, z, 0.014f, 0.009f, 1, 1, 0.96f);
		}
	}
	// bolt heads where the big pieces cross (near only)
	b->shade = NULL;
	if (lod == 0)
	{
		const float ys[2] = {-0.377f, -0.097f};
		RenProc_Hex(b, 0x4a4a50);
		RenProc_Material(b, REN_PM_METAL);
		for (int k = 0; k < 2; k++)
		{
			for (int i = 0; i < 4; i++)
			{
				const float x = NAT_POST_X(i & 1, ys[k]), zo = (i & 2) ? zB - 0.038f : zF + 0.040f, dz = (i & 2) ? -0.006f : 0.006f;
				RenProc_Cyl(b, RenV3(x, ys[k] + (k ? NAT_DECK_Y(zo) : 0.0f), zo), RenV3(x, ys[k] + (k ? NAT_DECK_Y(zo) : 0.0f), zo + dz), 0.0065f, 0.005f, 6, 2);
			}
		}
		RenProc_Material(b, REN_PM_MATTE);
	}

	// corrugated roof sheet: thin section in the slope plane, swept along Z with a wave
	{
		RenProcNatRoof roof = {0, 0, 13.0f, seed, S, 0.0148f, -0.4761f, -0.0189f, (lod < 2) ? 0.0085f : 0.0f};
		const RenVec3 s = RenV3Norm(RenV3(1.0f, -0.547f, 0)), nrm = RenV3(-s.y, s.x, 0);
		const float z0 = -0.293f, z1 = 0.111f, xm = 0.015f, half = 0.2435f; // swept towards +Z = right x up, so the faces look outwards
		const int cols = (lod == 0) ? 13 * 4 : (lod == 1 ? 13 * 2 : 1);
		RenProcRing r[13 * 4 + 1];
		roof.z0 = (z0 + 0.0189f) * S, roof.z1 = (z1 + 0.0189f) * S; // the shade function sees world space
		for (int i = 0; i <= cols; i++)
		{
			const float w = (float)i / (float)cols, z = z0 + (z1 - z0) * w;
			const float wave = (lod < 2) ? 0.0085f * cosf(w * 13.0f * 6.2831853f) : 0.0f;
			r[i].c = RenV3Add(RenV3(xm, NAT_ROOF_Y(xm, z), z), RenV3Scale(nrm, wave));
			if (lod < 2)
			{
				r[i].right = s, r[i].up = nrm, r[i].rx = half, r[i].rz = 0.0065f, r[i].power = 12.0f;
			}
			else
			{
				r[i].right = RenV3Add(RenV3Scale(s, half), RenV3Scale(nrm, 0.012f));
				r[i].up = RenV3Add(RenV3Scale(s, -half), RenV3Scale(nrm, 0.012f));
				r[i].rx = r[i].rz = 1.0f, r[i].power = 2.0f;
			}
		}
		RenProc_Hex(b, 0x38b9b3);
		RenProc_Material(b, REN_PM_GLOSSY);
		b->colVar = 0.03f;
		b->shade = RenProcNat_RoofShade;
		b->shadeUser = &roof;
		RenProc_Loft(b, r, cols + 1, (lod == 0) ? 16 : (lod == 1 ? 8 : 4), 3);
		b->shade = NULL;
		RenProc_Material(b, REN_PM_MATTE);
	}

	// flag: short pole on the front-left corner, pennant flying towards +Z
	{
		RenVec3 sp[6];
		float wd[6];
		const int n = (lod == 0) ? 6 : (lod == 1 ? 4 : 2);
		b->shade = RenProcNat_WoodShade;
		NAT_BEAM(-0.192f, -0.005f, 0.092f, -0.192f, 0.148f, 0.099f, 0.006f, 0.006f, 1, 1, 1.05f);
		b->shade = NULL;
		for (int i = 0; i < n; i++)
		{
			const float t = (float)i / (float)(n - 1);
			sp[i] = RenV3(-0.192f + 0.008f * sinf(t * 5.0f + (float)(seed % 7u)) * t, 0.108f - 0.010f * t, 0.102f + 0.068f * t);
			wd[i] = 0.030f - 0.006f * t;
		}
		RenProc_Hex(b, 0xe2733a);
		RenProc_Material(b, REN_PM_FOLIAGE);
		b->wind = 0.8f;
		RenProc_Blade(b, sp, wd, n, RenV3(0, 1, 0), 0.0f);
		b->wind = 0.0f;
		RenProc_Material(b, REN_PM_MATTE);
	}
	b->colVar = 0.0f;
	b->xf = RenM4Identity();
#undef NAT_ROOF_Y
#undef NAT_DECK_Y
#undef NAT_POST_X
#undef NAT_BEAM
}
