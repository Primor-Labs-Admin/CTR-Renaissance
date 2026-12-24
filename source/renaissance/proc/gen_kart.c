// Kart procedural (grupo `kart`) - ESTADO: INCOMPLETO.
//
// O que existe neste arquivo:
//   - RenProcKartParams: medidas e cores de cada um dos 8 karts, tiradas do
//     <kart>_rig.json, da malha runtime/<kart>_lod0.glb e da textura basecolor;
//   - RenProcKartRig + RenProcKart_Rig: pontos de encaixe (rodas, volante, pegas,
//     assento, pedais, apoio dos pés, bocas de escapamento) calculados a partir
//     dos parâmetros.
// O que NÃO existe ainda: RenProcKart_Build (a geometria) e os 8 REN_PROC_GEN.
// Nenhum gerador é registrado por este arquivo. Ver reports/PROC_kart.md.
//
// Espaço do kart (igual ao runtime atual): comprimento total 2.0, +Y cima,
// +Z frente, +X esquerda, origem no chão sob o centro do retângulo das rodas.
// A unidade NÃO é metro.
//
// Articulações previstas: 0 carroceria, 1 volante, 2 roda DE, 3 roda DD,
// 4 roda TE, 5 roda TD.

typedef struct
{
	const char *id;
	// rodas: centro em (+-x, raio, z); dianteiras (f) e traseiras (r)
	float fX, fZ, fR, fW;
	float rX, rZ, rR, rW;
	// volante: centro (0, swY, swZ), eixo (0, swAxY, swAxZ) apontando para o piloto
	float swY, swZ, swAxY, swAxZ, swR, swTube;
	// banco: plano do assento, almofada (z), inclinação do encosto (graus a partir da vertical),
	// z do quadril, largura interna entre as abas, topo das abas
	float seatY, cushFrontZ, cushBackZ, backDeg, hipZ, seatInnerW, bolsterY;
	// pedais (+-pedX, pedY, pedZ), normal da placa (0, pedNy, pedNz); altura do apoio dos pés
	float pedX, pedY, pedZ, pedNy, pedNz, footY;
	// boca do escapamento (+-exX, exY, exZ), raio
	float exX, exY, exZ, exR;
	// carroceria: extremos em z, aerofólio (meia envergadura com placas, topo das placas,
	// topo e borda traseira da asa), meia largura do bico/asa dianteira, lateral (x máx., topo),
	// topo do bico em z = 0.5, topo do motor (tomada de ar)
	float zRear, zFront, wingHalf, wingTopY, wingPlaneY, wingRearZ, fwHalf, podX, podTopY, noseTopY, blowerTopY;
	// pintura medida na textura (mediana; a referência é envelhecida/escura, falta avivar):
	// carenagem, faixa da lateral, faixa central do aerofólio, aerofólio, placa do aerofólio,
	// aro, banco, pneu, escapamento
	unsigned body, podBand, wingStripe, wingBase, endplate, rim, seat, tyre, exhaust;
} RenProcKartParams;

static const RenProcKartParams g_renProcKartParams[8] = {
	{"kart_crash",
	 0.513f, 0.572f, 0.206f, 0.219f, 0.496f, -0.572f, 0.224f, 0.252f,
	 0.578f, 0.259f, 0.462f, -0.887f, 0.131f, 0.021f,
	 0.298f, 0.055f, -0.220f, 33.289f, -0.118f, 0.267f, 0.333f,
	 0.131f, 0.282f, 0.392f, 0.484f, -0.875f, 0.117f,
	 0.350f, 0.652f, -0.929f, 0.070f,
	 -0.930f, 1.070f, 0.330f, 0.881f, 0.841f, -0.886f, 0.420f, 0.411f, 0.332f, 0.541f, 0.806f,
	 0x2a4d7e, 0xd9c067, 0xccb15f, 0x254c7e, 0x375b6e, 0x60738a, 0x2a2d30, 0x222424, 0x676763},
	{"kart_cortex",
	 0.541f, 0.569f, 0.207f, 0.239f, 0.530f, -0.569f, 0.224f, 0.264f,
	 0.582f, 0.250f, 0.460f, -0.888f, 0.132f, 0.021f,
	 0.286f, 0.060f, -0.230f, 33.900f, -0.122f, 0.281f, 0.326f,
	 0.146f, 0.261f, 0.392f, 0.568f, -0.823f, 0.155f,
	 0.359f, 0.650f, -0.939f, 0.070f,
	 -0.940f, 1.060f, 0.341f, 0.889f, 0.854f, -0.909f, 0.445f, 0.413f, 0.328f, 0.544f, 0.811f,
	 0xae372c, 0xae372b, 0xe3ca7d, 0xb3372b, 0xa3342a, 0x8e312a, 0x2f3237, 0x232627, 0x6b6b68},
	{"kart_tiny",
	 0.521f, 0.566f, 0.209f, 0.240f, 0.508f, -0.566f, 0.224f, 0.267f,
	 0.576f, 0.256f, 0.456f, -0.890f, 0.130f, 0.019f,
	 0.295f, 0.045f, -0.225f, 37.520f, -0.113f, 0.262f, 0.328f,
	 0.135f, 0.272f, 0.390f, 0.585f, -0.808f, 0.165f,
	 0.345f, 0.648f, -0.938f, 0.066f,
	 -0.939f, 1.061f, 0.348f, 0.881f, 0.843f, -0.893f, 0.437f, 0.413f, 0.338f, 0.548f, 0.807f,
	 0x598549, 0xdbbc5f, 0xd9c161, 0x50773e, 0x545a47, 0x384a2a, 0x23211e, 0x1b1d1d, 0x575654},
	{"kart_coco",
	 0.538f, 0.577f, 0.207f, 0.238f, 0.526f, -0.577f, 0.226f, 0.262f,
	 0.575f, 0.243f, 0.449f, -0.894f, 0.134f, 0.023f,
	 0.292f, 0.045f, -0.220f, 35.198f, -0.126f, 0.268f, 0.339f,
	 0.131f, 0.267f, 0.390f, 0.352f, -0.936f, 0.164f,
	 0.360f, 0.656f, -0.928f, 0.071f,
	 -0.928f, 1.072f, 0.339f, 0.887f, 0.850f, -0.887f, 0.446f, 0.419f, 0.339f, 0.542f, 0.813f,
	 0x743981, 0xc35d8d, 0x7b306a, 0x5a296a, 0x5b296a, 0x724376, 0x2a2a2e, 0x202222, 0x555553},
	{"kart_ngin",
	 0.537f, 0.587f, 0.208f, 0.243f, 0.522f, -0.587f, 0.230f, 0.263f,
	 0.584f, 0.265f, 0.485f, -0.874f, 0.130f, 0.020f,
	 0.296f, 0.045f, -0.230f, 30.771f, -0.124f, 0.288f, 0.338f,
	 0.121f, 0.255f, 0.383f, 0.421f, -0.907f, 0.172f,
	 0.369f, 0.642f, -0.919f, 0.089f,
	 -0.919f, 1.081f, 0.344f, 0.890f, 0.858f, -0.880f, 0.443f, 0.421f, 0.338f, 0.546f, 0.827f,
	 0xcfd2cf, 0x323331, 0x483c23, 0xd1d2cf, 0xb04838, 0x4f504f, 0x333438, 0x222423, 0x747675},
	{"kart_dingo",
	 0.533f, 0.570f, 0.206f, 0.234f, 0.517f, -0.570f, 0.226f, 0.264f,
	 0.579f, 0.255f, 0.469f, -0.883f, 0.131f, 0.020f,
	 0.295f, 0.050f, -0.220f, 35.033f, -0.127f, 0.267f, 0.332f,
	 0.134f, 0.251f, 0.369f, 0.473f, -0.881f, 0.171f,
	 0.364f, 0.663f, -0.940f, 0.069f,
	 -0.939f, 1.061f, 0.346f, 0.891f, 0.852f, -0.899f, 0.431f, 0.420f, 0.337f, 0.551f, 0.816f,
	 0x898841, 0x8a8544, 0x8f8d4d, 0x767139, 0x6c6c3d, 0x65654f, 0x2b1f16, 0x2c3030, 0x696b6b},
	{"kart_polar",
	 0.514f, 0.578f, 0.206f, 0.238f, 0.502f, -0.578f, 0.226f, 0.259f,
	 0.584f, 0.279f, 0.421f, -0.907f, 0.129f, 0.019f,
	 0.297f, 0.050f, -0.200f, 35.931f, -0.098f, 0.258f, 0.338f,
	 0.134f, 0.265f, 0.410f, 0.448f, -0.894f, 0.176f,
	 0.352f, 0.646f, -0.918f, 0.088f,
	 -0.918f, 1.082f, 0.337f, 0.898f, 0.861f, -0.873f, 0.423f, 0.413f, 0.345f, 0.557f, 0.827f,
	 0x468c97, 0x9e7960, 0xb6bbbc, 0x418792, 0x507381, 0x5c7574, 0x1a1a1d, 0x2a2d2f, 0x6a6c6a},
	{"kart_pura",
	 0.519f, 0.571f, 0.203f, 0.233f, 0.501f, -0.571f, 0.222f, 0.257f,
	 0.573f, 0.270f, 0.444f, -0.896f, 0.131f, 0.021f,
	 0.276f, 0.055f, -0.215f, 34.390f, -0.109f, 0.253f, 0.324f,
	 0.127f, 0.248f, 0.385f, 0.340f, -0.940f, 0.167f,
	 0.351f, 0.642f, -0.932f, 0.068f,
	 -0.933f, 1.067f, 0.330f, 0.876f, 0.838f, -0.890f, 0.418f, 0.412f, 0.331f, 0.542f, 0.809f,
	 0x582b71, 0xc79873, 0xdcbc68, 0x4e256d, 0x582a68, 0x53316e, 0x1d1e1e, 0x191b1b, 0x9c9c98},
};

internal const RenProcKartParams *RenProcKart_Params(const char *id)
{
	for (int i = 0; i < 8; i++)
	{
		if (strcmp(g_renProcKartParams[i].id, id) == 0)
		{
			return &g_renProcKartParams[i];
		}
	}
	return NULL;
}

// Pontos de encaixe no espaço do kart. Índices das rodas: 0 = DE, 1 = DD, 2 = TE, 3 = TD.
typedef struct
{
	RenVec3 wheelCenter[4];
	float wheelRadius[4];
	float wheelWidth[4];
	RenVec3 steerCenter;
	RenVec3 steerAxis; // unitário, aponta para o piloto
	float steerRadius; // do centro até a linha de centro do aro
	float steerTube;
	RenVec3 gripL, gripR; // na linha de centro do aro
	RenVec3 hip;          // centro da pelve: 0.09 acima do assento
	RenVec3 backNormal;   // normal do encosto (para a frente e para cima)
	float backrestDeg;
	float seatPlaneY;
	RenVec3 pedalL, pedalR;
	RenVec3 pedalNormal;
	RenVec3 footPoint, footNormal; // plano de apoio dos pés
	float footZMin, footZMax;
	RenVec3 exhaust[2]; // 0 = esquerda, 1 = direita (centro da boca)
	float exhaustRadius[2];
} RenProcKartRig;

// ATENÇÃO: enquanto RenProcKart_Build não existir, estes valores são o ALVO de
// projeto (rig.json com esquerda/direita simetrizadas), não medidas de uma
// geometria gerada.
internal void RenProcKart_Rig(const RenProcKartParams *p, RenProcKartRig *rig)
{
	const float back = p->backDeg * 3.14159265f / 180.0f;
	for (int w = 0; w < 4; w++)
	{
		const float sx = (w & 1) ? -1.0f : 1.0f;
		const int rear = (w >= 2);
		rig->wheelRadius[w] = rear ? p->rR : p->fR;
		rig->wheelWidth[w] = rear ? p->rW : p->fW;
		rig->wheelCenter[w] = RenV3(sx * (rear ? p->rX : p->fX), rig->wheelRadius[w], rear ? p->rZ : p->fZ);
	}
	rig->steerCenter = RenV3(0.0f, p->swY, p->swZ);
	rig->steerAxis = RenV3Norm(RenV3(0.0f, p->swAxY, p->swAxZ));
	rig->steerRadius = p->swR;
	rig->steerTube = p->swTube;
	rig->gripL = RenV3Add(rig->steerCenter, RenV3(p->swR, 0.0f, 0.0f));
	rig->gripR = RenV3Add(rig->steerCenter, RenV3(-p->swR, 0.0f, 0.0f));
	rig->seatPlaneY = p->seatY;
	rig->hip = RenV3(0.0f, p->seatY + 0.09f, p->hipZ);
	rig->backrestDeg = p->backDeg;
	rig->backNormal = RenV3(0.0f, sinf(back), cosf(back));
	rig->pedalL = RenV3(p->pedX, p->pedY, p->pedZ);
	rig->pedalR = RenV3(-p->pedX, p->pedY, p->pedZ);
	rig->pedalNormal = RenV3Norm(RenV3(0.0f, p->pedNy, p->pedNz));
	rig->footZMin = p->cushFrontZ;
	rig->footZMax = p->pedZ;
	rig->footPoint = RenV3(0.0f, p->footY, (rig->footZMin + rig->footZMax) * 0.5f);
	rig->footNormal = RenV3(0.0f, 1.0f, 0.0f);
	rig->exhaust[0] = RenV3(p->exX, p->exY, p->exZ);
	rig->exhaust[1] = RenV3(-p->exX, p->exY, p->exZ);
	rig->exhaustRadius[0] = rig->exhaustRadius[1] = p->exR;
}
