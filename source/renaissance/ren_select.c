// CTR Renaissance - HD character selection (1 player).
//
// Presentation only. The game keeps running its own menu (input, cursor, locked
// characters, transitions); in HD mode it skips its 2D frames and hands a
// read-only snapshot over to this file, which draws the backdrop, the turntable,
// the panels and the texts. The driver on the turntable is the regular HD actor
// with its own camera (Ren_Select_PatchItem). Characters without an HD model keep
// the classic model, in a window placed over the turntable.
//
// Everything is laid out on a 1920x1080 sheet, scaled as a whole and centred
// in the picture; the backdrop fills whatever is left.

#include "ren_font_bangers.inc"

#define REN_SEL_GAME_CELLS 15 // of the game's own table
#define REN_SEL_MAX_CELLS 16  // and the secret driver of this project
#define REN_SEL_RING 4
#define REN_SEL_MAX_VERTS 6144
#define REN_SEL_STAGE_X 500.0f // turntable axis on the sheet
#define REN_SEL_STAGE_Y 640.0f // sheet height of the camera target
#define REN_SEL_FOCAL 1950.0f
#define REN_SEL_DIST 430.0f
#define REN_SEL_PITCH 0.235f
#define REN_SEL_TARGET_Y 44.0f
#define REN_SEL_RADIUS 104.0f
#define REN_SEL_GRID_X 1449.0f
#define REN_SEL_GRID_W 740.0f

struct RenSelState
{
	float t; // 0 = off screen, 1 = in place
	float yaw;
	float pop;
	float time;
	int cursor;
	int chosen;
	int cells;
	int engine;
	struct
	{
		float x, y;
	} cell[REN_SEL_MAX_CELLS]; // centre, sheet units
	int cellIcon[REN_SEL_MAX_CELLS];
	float iconW, iconH;
	char name[40];
};

struct RenSelVertex
{
	float x, y;
	float u, v;
	float r, g, b, a;
	float p0, p1, p2, kind; // 0 text, 1 flat, 2 pad button (p0 = symbol), 3 soft shadow (p0/p1 = half size, p2 = softness)
};

global_variable struct
{
	int init;
	GLuint backProg, prog, vao, vbo, tex;
	GLint bSheet, bTime, bAlpha, bYaw, bCam, bLens, bFlash, bSlide;
	GLint uSheet, uTex;
	struct RenSelState ring[REN_SEL_RING];
	int head;
	unsigned submitFrame;
	int live;
	int lastModel;
	float spin;
	float time;
	struct CharacterSelectMeta meta[REN_SEL_MAX_CELLS];
	SVec2 window[4];
	int columns, rows, count;
	struct RenSelVertex verts[REN_SEL_MAX_VERTS];
	int n;
} s_rsel = {.lastModel = -1};

#include "ren_capivara.c"

int Ren_Select_Active(void)
{
	return Ren_HdActive() && g_ren.hdInterface && GAME_TRACKER != NULL && GAME_TRACKER->numPlyrNextGame == 1;
}

// sheet -> target pixels: px = off + sheet * scale
internal void Ren_Select_Sheet(float *scale, float *offX, float *offY, float *tw, float *th)
{
	int w, h;
	NativeRenderer_GetMainTargetSize(&w, &h);
	if (w <= 0 || h <= 0)
	{
		w = 1920;
		h = 1080;
	}
	*tw = (float)w;
	*th = (float)h;
	*scale = fminf((float)w / 1920.0f, (float)h / 1080.0f);
	*offX = ((float)w - 1920.0f * *scale) * 0.5f;
	*offY = ((float)h - 1080.0f * *scale) * 0.5f;
}

// sheet <-> coordinates of the game's 512x216 menu picture (whose 2D is narrowed around the centre in widescreen)
internal void Ren_Select_ToGame(float x, float y, float *gx, float *gy)
{
	float s, ox, oy, tw, th;
	Ren_Select_Sheet(&s, &ox, &oy, &tw, &th);
	*gx = 256.0f + ((ox + x * s) / tw * 512.0f - 256.0f) / Ren_WideFactor();
	*gy = (oy + y * s) / th * 216.0f;
}

internal void Ren_Select_FromGame(float gx, float gy, float *x, float *y)
{
	float s, ox, oy, tw, th;
	Ren_Select_Sheet(&s, &ox, &oy, &tw, &th);
	*x = ((256.0f + (gx - 256.0f) * Ren_WideFactor()) / 512.0f * tw - ox) / s;
	*y = (gy / 216.0f * th - oy) / s;
}

// size of a portrait (texels of the game's icon) relative to the original menu
int Ren_Select_IconScale(void)
{
	float s, ox, oy, tw, th;
	const float want = (s_rsel.columns > 4) ? 1.0f : 1.30f;
	Ren_Select_Sheet(&s, &ox, &oy, &tw, &th);
	return (int)(4096.0f * want * s * 1080.0f / th + 0.5f);
}

internal int Ren_Select_Unlocked(const struct CharacterSelectMeta *m)
{
	const s16 unlock = (s16)m->unlockFlags; // signed, like in the menu: "always" is -1
	return unlock == MM_CHARACTER_UNLOCK_ALWAYS || CHECK_ADV_BIT(gameSave.progress.unlocks, unlock);
}

// Grid of the unlocked characters. Same slots as the original table, so the menu's own
// navigation code works unchanged; only positions and neighbours are rebuilt.
void Ren_Select_Layout(struct CharacterSelectMeta **meta, SVec2 **window, unsigned short *windowW, short *windowH)
{
	const struct CharacterSelectMeta *src = *meta;
	int order[REN_SEL_MAX_CELLS];
	int n = 0;
	float gx, gy, stepX, stepY, top;

	for (int i = 0; i < REN_SEL_MAX_CELLS; i++)
	{
		if (i < REN_SEL_GAME_CELLS)
		{
			s_rsel.meta[i] = src[i];
		}
		else
		{
			memset(&s_rsel.meta[i], 0, sizeof(s_rsel.meta[i]));
			s_rsel.meta[i].characterID = REN_SET_CAPIVARA_BASE;
			s_rsel.meta[i].unlockFlags = REN_CAPI_UNLOCK_BIT;
		}
		if (Ren_Select_Unlocked(&s_rsel.meta[i]))
		{
			order[n++] = i;
		}
	}
	s_rsel.count = n;
	s_rsel.columns = (n > 8) ? 5 : 4;
	s_rsel.rows = (n + s_rsel.columns - 1) / s_rsel.columns;
	stepX = REN_SEL_GRID_W / (float)s_rsel.columns;
	stepY = (s_rsel.rows > 3) ? 150.0f : (s_rsel.columns > 4) ? 158.0f : 194.0f;
	top = (s_rsel.rows > 3) ? 322.0f : 356.0f;
	for (int k = 0; k < n; k++)
	{
		struct CharacterSelectMeta *m = &s_rsel.meta[order[k]];
		const int c = k % s_rsel.columns, r = k / s_rsel.columns;
		const int up = (r > 0) ? k - s_rsel.columns : k, down = (r + 1 < s_rsel.rows) ? ((k + s_rsel.columns < n) ? k + s_rsel.columns : n - 1) : k;
		const int left = (c > 0) ? k - 1 : k, right = (c < s_rsel.columns - 1 && k + 1 < n) ? k + 1 : k;
		const int wide = (r + 1 == s_rsel.rows && n > 8) ? n - r * s_rsel.columns : s_rsel.columns; // a short last row is centred
		Ren_Select_ToGame(REN_SEL_GRID_X + ((float)c - (float)(wide - 1) * 0.5f) * stepX, top + (float)r * stepY, &gx, &gy);
		m->posX = (s16)lrintf(gx);
		m->posY = (s16)lrintf(gy);
		m->nextIconByDirection[CHARACTER_SELECT_DIR_UP] = (u8)order[up];
		m->nextIconByDirection[CHARACTER_SELECT_DIR_DOWN] = (u8)order[down];
		m->nextIconByDirection[CHARACTER_SELECT_DIR_LEFT] = (u8)order[left];
		m->nextIconByDirection[CHARACTER_SELECT_DIR_RIGHT] = (u8)order[right];
	}
	*meta = s_rsel.meta;

	// window of the classic model, for the characters without an HD one
	Ren_Select_ToGame(REN_SEL_STAGE_X, 682.0f, &gx, &gy);
	*windowW = 190;
	*windowH = 110;
	s_rsel.window[0].x = (s16)lrintf(gx - 95.0f);
	s_rsel.window[0].y = (s16)lrintf(gy - 55.0f);
	*window = s_rsel.window;
}

// top-left corner of a portrait whose cell centre is (x, y), in game coordinates
void Ren_Select_IconPos(const struct Icon *icon, int *x, int *y)
{
	if (icon != NULL)
	{
		const int scale = Ren_Select_IconScale();
		*x -= ((((int)icon->texLayout.u1 - (int)icon->texLayout.u0) * scale) >> 12) / 2;
		*y -= ((((int)icon->texLayout.v2 - (int)icon->texLayout.v0) * scale) >> 12) / 2;
	}
}

internal void Ren_Select_Queue(int kind, int state, u32 *slot)
{
	int index;
	struct RenItem *item = Ren_Hd_AllocItem(&index);
	u32 *packet = Ren_Hd_MarkerPacket(index);
	memset(item, 0, sizeof(*item));
	item->kind = kind;
	item->set = state;
	item->rectW = item->rectH = 1;
	item->projH = 1.0f;
	packet[1] = 0xB3000000u | ((u32)index & 0xFFFFFFu);
	packet[2] = 0;
	setlen(packet, 2);
	addPrim(slot, packet);
}

// Called by the menu once per frame, after its own logic.
void Ren_Select_Submit(int cursorIcon, int chosen, int transitionFrame, int transitionLength, const struct TransitionMeta *offsets, int moveTimer, int moveFrames)
{
	struct GameTracker *gGT = GAME_TRACKER;
	const int index = s_rsel.head = (s_rsel.head + 1) % REN_SEL_RING;
	struct RenSelState *st = &s_rsel.ring[index];
	const struct MetaDataCHAR *md = &MetaDataCharacters[s_rsel.meta[cursorIcon].characterID];
	const float dt = fminf((float)gGT->elapsedTimeMS, 100.0f) / 1000.0f;
	int model;
	float k;

	Ren_Capivara_MenuPick(cursorIcon);
	model = mm_characterSelectCurrentIDs[0] + (s_capi.shown && mm_characterSelectCurrentIDs[0] == REN_SET_CAPIVARA_BASE ? 100 : 0);

	s_rsel.submitFrame = s_renGameFrame;
	s_rsel.live = 1;
	s_rsel.time += dt;
	if (s_rsel.lastModel != model || transitionFrame >= transitionLength)
	{
		s_rsel.lastModel = model;
		s_rsel.spin = 0.0f;
	}
	else
	{
		s_rsel.spin += dt;
	}

	memset(st, 0, sizeof(*st));
	k = 1.0f - fminf(fmaxf((float)transitionFrame / (float)transitionLength, 0.0f), 1.0f);
	st->t = k * k * (3.0f - 2.0f * k);
	st->time = s_rsel.time;
	// starts three quarters to the viewer, then sways slowly, always showing the face
	st->yaw = 0.42f - 0.30f * (1.0f - cosf(s_rsel.spin * 0.50f)) + 0.45f * sinf(s_rsel.spin * 0.50f);
	k = 1.0f;
	if (moveTimer > 0 && moveFrames > 0)
	{
		k = (moveTimer >= moveFrames) ? (float)(moveTimer - moveFrames) / (float)moveFrames : 1.0f - (float)moveTimer / (float)moveFrames;
	}
	st->pop = k;
	st->chosen = chosen;
	st->engine = md->engineID;
	{
		const char *name = (cursorIcon == REN_CAPI_CELL) ? "CAPIVARA EL\xC9" "TRICA" : lngStrings[md->name_LNG_long];
		snprintf(st->name, sizeof(st->name), "%s", name != NULL ? name : "");
	}
	for (int i = 0; i < REN_SEL_MAX_CELLS; i++)
	{
		if (!Ren_Select_Unlocked(&s_rsel.meta[i]))
		{
			continue;
		}
		if (i == cursorIcon)
		{
			st->cursor = st->cells;
		}
		st->cellIcon[st->cells] = i;
		const int o = (i < REN_SEL_GAME_CELLS) ? i : REN_SEL_GAME_CELLS - 1; // he slides in with his neighbour
		Ren_Select_FromGame((float)(s_rsel.meta[i].posX + offsets[o].currX), (float)(s_rsel.meta[i].posY + offsets[o].currY), &st->cell[st->cells].x,
		                    &st->cell[st->cells].y);
		st->cells++;
	}
	st->iconW = (s_rsel.columns > 4) ? 118.0f : 150.0f;
	st->iconH = (s_rsel.columns > 4) ? 128.0f : 164.0f;

	Ren_Select_Queue(REN_SELECT_BACK, index, (u32 *)&gGT->pushBuffer[0].ptrOT[0x3fe]);
	Ren_Select_Queue(REN_SELECT_FRONT, index, (u32 *)&gGT->pushBuffer_UI.ptrOT[3]);
}

// The driver of the selection: own camera, looking slightly down at the turntable.
internal void Ren_Select_PatchItem(struct RenItem *item, const struct Instance *inst)
{
	const struct RenSelState *st = &s_rsel.ring[s_rsel.head];
	const float c = cosf(REN_SEL_PITCH), s = sinf(REN_SEL_PITCH);
	float yc, ys, k;

	if (!s_rsel.live || s_renGameFrame - s_rsel.submitFrame > 1u || !Ren_Select_Active() || item->kind != REN_ACTOR_CRASH_KART || GAME_TRACKER->drivers[0] == NULL ||
	    GAME_TRACKER->drivers[0]->instSelf != inst)
	{
		return;
	}
	k = fmaxf(st->pop, 0.02f);
	yc = cosf(st->yaw) * k;
	ys = sinf(st->yaw) * k;
	item->stage = 1;
	item->stageSlide = (1.0f - st->t) * -1100.0f;
	item->screenSpace = 0;
	item->transparent = 0;
	// y up; the kart is centred on the axis of the turntable
	const float world[3][4] = {{yc, 0.0f, ys, -ys * s_renFitZ}, {0.0f, k, 0.0f, 0.0f}, {-ys, 0.0f, yc, -yc * s_renFitZ}};
	const float view[3][3] = {{1.0f, 0.0f, 0.0f}, {0.0f, -c, s}, {0.0f, -s, -c}};
	memcpy(item->world, world, sizeof(world));
	memcpy(item->view, view, sizeof(view));
	item->camPos[0] = 0.0f;
	item->camPos[1] = REN_SEL_TARGET_Y + REN_SEL_DIST * s;
	item->camPos[2] = REN_SEL_DIST * c;
	item->viewDepth = REN_SEL_DIST;
	item->projH = REN_SEL_FOCAL;
	item->rectW = 1920;
	item->rectH = 1080;
}

internal void Ren_Select_SetViewport(const struct RenItem *item)
{
	float s, ox, oy, tw, th;
	Ren_Select_Sheet(&s, &ox, &oy, &tw, &th);
	const float x = ox + (REN_SEL_STAGE_X - 960.0f + item->stageSlide) * s, y = oy + (REN_SEL_STAGE_Y - 540.0f) * s;
	glViewport((int)lrintf(x), (int)lrintf(th - y - 1080.0f * s), (int)lrintf(1920.0f * s), (int)lrintf(1080.0f * s));
	glScissor(0, 0, (int)tw, (int)th);
}

// -------------------------------------------------------------------- drawing

global_variable const char s_renSelBackVs[] = "#version 330 core\n"
                                              "uniform vec4 uSheet; out vec2 vP;\n" // scale and offset of the sheet, target size in sheet units
                                              "void main(){ vec2 c = vec2((gl_VertexID & 1) * 2, (gl_VertexID >> 1) * 2);\n"
                                              "  gl_Position = vec4(c * 2.0 - 1.0, 0.0, 1.0); vP = vec2(c.x, 1.0 - c.y) * uSheet.zw + uSheet.xy; }\n";

global_variable const char s_renSelBackFs[] =
    "#version 330 core\n"
    "in vec2 vP; out vec4 o;\n"
    "uniform float uTime, uAlpha, uYaw, uFlash, uSlide; uniform vec4 uCam; uniform vec4 uLens;\n" // cam: y, z, sin, cos of the pitch; lens: x, y, focal, radius
    "const float TAU = 6.2831853; const float H = 17.0; const float N = 20.0;\n"
    "float hash(vec2 p){ p = fract(p * vec2(123.34, 456.21)); p += dot(p, p + 45.32); return fract(p.x * p.y); }\n"
    "float box(vec2 p, vec2 b, float r){ vec2 q = abs(p) - b + r; return length(max(q, 0.0)) + min(max(q.x, q.y), 0.0) - r; }\n"
    "float seg(vec2 p, vec2 a, vec2 b){ vec2 d = b - a; return length(p - a - d * clamp(dot(p - a, d) / dot(d, d), 0.0, 1.0)); }\n"
    // a wooden crate, seen from the front: frame and crossed planks
    "float crate(vec2 p){ float f = abs(box(p, vec2(30.0), 6.0)) - 4.5; float x = max(min(seg(p, vec2(-24.0), vec2(24.0)), seg(p, vec2(-24.0, 24.0), vec2(24.0, -24.0))) - 4.0, box(p, vec2(26.0), 3.0)); return min(f, x); }\n"
    "vec3 backdrop(vec2 p){\n"
    "  float g = clamp(p.y / 1080.0, 0.0, 1.0);\n"
    "  vec3 c = mix(vec3(0.030, 0.245, 0.560), vec3(0.120, 0.500, 0.780), smoothstep(0.0, 0.62, g));\n"
    "  c = mix(c, vec3(0.330, 0.740, 0.880), smoothstep(0.50, 1.0, g));\n"
    // waving flag, large squares
    "  vec2 q = p + vec2(26.0 * sin(p.y * 0.0060 + uTime * 0.35), 34.0 * sin(p.x * 0.0048 - uTime * 0.28));\n"
    "  q = mat2(0.940, 0.342, -0.342, 0.940) * q / 330.0;\n"
    "  vec2 w = fwidth(q) * 1.5 + 0.006; vec2 f = fract(q * 0.5) * 2.0;\n"
    "  vec2 sq = smoothstep(vec2(0.0), w, f) - smoothstep(vec2(1.0), vec2(1.0) + w, f) ;\n"
    "  float ck = sq.x * sq.y + (1.0 - sq.x) * (1.0 - sq.y);\n"
    "  c *= mix(0.915, 1.075, ck);\n"
    "  c *= 1.0 + 0.05 * sin(p.x * 0.0048 - uTime * 0.28 + 1.2);\n"
    "  vec2 ic = p + vec2(uTime * 9.0, -uTime * 5.0); vec2 st = vec2(236.0, 176.0);\n"
    "  float row = floor(ic.y / st.y); ic.x += mod(row, 2.0) * st.x * 0.5; vec2 l = (fract(ic / st) - 0.5) * st;\n"
    "  l = mat2(0.921, -0.390, 0.390, 0.921) * l; float d = crate(l);\n"
    "  c = mix(c, vec3(0.55, 0.85, 1.0), 0.13 * (1.0 - smoothstep(-0.8, 0.8, d)));\n"
    "  c = mix(c, vec3(0.0, 0.12, 0.35), 0.06 * (1.0 - smoothstep(0.0, 5.0, crate(l - vec2(3.0, 5.0)))) * smoothstep(0.0, 1.5, d));\n"
    "  return c;\n"
    "}\n"
    "vec3 sky(vec3 r){ float h = r.y; vec3 c = mix(vec3(0.05, 0.20, 0.34), vec3(0.45, 0.78, 0.98), smoothstep(-0.2, 0.9, h));\n"
    "  return c + vec3(1.0, 0.95, 0.85) * smoothstep(0.90, 0.995, dot(r, normalize(vec3(0.45, 0.62, -0.64)))) * 1.3; }\n"
    "void main(){\n"
    "  vec3 c = backdrop(vP);\n"
    "  vec2 l = vec2(vP.x - uLens.x - uSlide, vP.y - uLens.y) / uLens.z; float R = uLens.w;\n"
    "  vec3 ro = vec3(0.0, uCam.x, uCam.y); float s = uCam.z, k = uCam.w;\n"
    "  vec3 rd = normalize(vec3(l.x, -k * l.y - s, s * l.y - k));\n"
    "  if (abs(l.x) < 0.42 && rd.y < -0.01) {\n"
    // soft shadow of the whole table on the floor
    "    vec3 g = ro + rd * ((-H - 7.0 - ro.y) / rd.y); float gr = length(g.xz) / R;\n"
    "    c *= 1.0 - 0.55 * (1.0 - smoothstep(0.86, 1.16, gr));\n"
    "    float tt = -ro.y / rd.y; vec3 p = ro + rd * tt; float r = length(p.xz) / R; float aa = max(fwidth(r), 1e-4);\n"
    // rim: nearest hit of the side wall
    "    float A = dot(rd.xz, rd.xz), B = dot(ro.xz, rd.xz), C = dot(ro.xz, ro.xz) - R * R, D = B * B - A * C;\n"
    "    if (D > 0.0) {\n"
    "      vec3 q = ro + rd * ((-B - sqrt(D)) / A); vec3 n = vec3(q.x, 0.0, q.z) / R;\n"
    "      if (q.y < 0.0 && q.y > -H) {\n"
    "        float y = -q.y / H; float bev = smoothstep(0.0, 0.22, y); n = normalize(n * mix(0.35, 1.0, bev) + vec3(0.0, mix(1.0, -0.35 * y, bev), 0.0));\n"
    "        vec3 m = vec3(0.052, 0.125, 0.170); float groove = smoothstep(0.05, 0.0, abs(y - 0.55)) + smoothstep(0.03, 0.0, abs(y - 0.25)) * 0.7;\n"
    "        float ang = atan(q.z, q.x) + uYaw; float pn = abs(fract(ang * N / TAU * 0.5) - 0.5); groove = max(groove, smoothstep(0.010, 0.002, pn) * step(0.25, y));\n"
    "        vec3 v = -rd; float fr = pow(1.0 - max(dot(n, v), 0.0), 3.0);\n"
    "        vec3 sc = m * (0.55 + 1.7 * max(dot(n, normalize(vec3(-0.35, 0.75, 0.56))), 0.0)) + sky(reflect(rd, n)) * (0.10 + 0.45 * fr);\n"
    "        c = sc * (1.0 - 0.62 * groove) * mix(1.0, 0.55, smoothstep(0.6, 1.0, y));\n"
    "      }\n"
    "    }\n"
    "    float top = 1.0 - smoothstep(1.0 - aa, 1.0 + aa, r);\n"
    "    if (top > 0.0) {\n"
    "      float ang = atan(p.z, p.x) + uYaw; float rel = 0.0; vec3 m = vec3(0.060, 0.150, 0.205); float gl = 0.42;\n"
    "      if (r > 0.34 && r < 0.79) {\n"
    // stone tiles in three rings
    "        float ri = floor((r - 0.34) / 0.15), rf = fract((r - 0.34) / 0.15); float cnt = 14.0 + ri * 6.0; float a = ang / TAU * cnt + ri * 0.5; float id = mod(floor(a), cnt); float af = fract(a);\n"
    "        float dr = min(rf, 1.0 - rf) * 0.15 * R, da = min(af, 1.0 - af) * TAU / cnt * r * R; float e = min(dr, da); float ew = max(fwidth(r) * R, 0.05);\n"
    "        float h = hash(vec2(id, ri + 3.0)); m = mix(vec3(0.085, 0.165, 0.215), vec3(0.150, 0.245, 0.285), h);\n"
    "        m *= 0.92 + 0.16 * hash(floor(p.xz * 1.6)); m *= mix(0.30, 1.0, smoothstep(0.35 - ew, 0.75 + ew, e)); rel = (1.0 - smoothstep(0.7, 1.9, e)) * 0.35; gl = 0.20 + 0.16 * h;\n"
    "      } else if (r <= 0.34) { m = vec3(0.070, 0.140, 0.185) * (0.92 + 0.10 * sin(r * R * 5.0)); gl = 0.34; }\n"
    "      float rg = min(min(abs(r - 0.34), abs(r - 0.79)), min(abs(r - 0.815), abs(r - 0.975))) * R; m *= mix(0.35, 1.0, smoothstep(0.25, 0.9, rg));\n"
    "      float bv = smoothstep(0.965, 1.0, r); vec3 n = normalize(vec3(p.x / R * bv, 1.0, p.z / R * bv)); float fr = pow(1.0 - max(dot(n, -rd), 0.0), 4.0);\n"
    "      vec3 tc = m * (1.05 + rel) + sky(reflect(rd, n)) * gl * (0.10 + 0.62 * fr);\n"
    // contact shade under the kart
    "      tc *= 1.0 - 0.50 * (1.0 - smoothstep(0.15, 0.80, r));\n"
    // lamps set into the rim
    "      float la = (fract(ang * N / TAU) - 0.5) * TAU / N * r * R; float ld = length(vec2(la, (r - 0.895) * R));\n"
    "      tc = mix(tc, vec3(0.42, 0.25, 0.07) * (0.7 + 0.5 * step(0.0, la)), 1.0 - smoothstep(4.6, 5.1, ld));\n"
    "      tc = mix(tc, vec3(0.10, 0.06, 0.02), 1.0 - smoothstep(3.7, 4.1, ld));\n"
    "      tc = mix(tc, mix(vec3(1.0, 0.98, 0.84), vec3(1.0, 0.66, 0.16), smoothstep(0.0, 3.4, ld)), 1.0 - smoothstep(3.1, 3.6, ld));\n"
    "      tc += vec3(1.0, 0.62, 0.20) * exp(-ld * 0.24) * (0.26 + 0.55 * uFlash);\n"
    "      c = mix(c, tc, top);\n"
    "    }\n"
    "  }\n"
    // light rising from each lamp
    "  if (abs(l.x) < 0.30 && l.y > -0.12 && l.y < 0.22) {\n"
    "    vec3 glow = vec3(0.0);\n"
    "    for (int i = 0; i < 20; i++) {\n"
    "      float a = (float(i) + 0.5) * TAU / N - uYaw; vec3 q = vec3(cos(a), 0.0, sin(a)) * R * 0.895 - ro;\n"
    "      float z = -s * q.y - k * q.z; vec2 e = (vec2(l.x - q.x / z, l.y - (-k * q.y + s * q.z) / z)) * uLens.z;\n"
    "      float up = -e.y; float wd = 15.0 + max(up, 0.0) * 0.16; float fall = up > 0.0 ? exp(-up / (34.0 + 46.0 * uFlash)) : exp(up / 5.0);\n"
    "      glow += vec3(1.0, 0.70, 0.30) * exp(-e.x * e.x / (wd * wd)) * fall * (0.30 + 0.5 * uFlash + 0.06 * sin(uTime * 2.1 + float(i) * 1.7));\n"
    "    }\n"
    "    c += glow * (1.0 - 0.55 * c);\n"
    "  }\n"
    "  o = vec4(clamp(c, 0.0, 1.0), uAlpha);\n"
    "}\n";

internal void Ren_Select_Init(void)
{
	local_persist const char *vs = "#version 330 core\n"
	                               "layout(location=0) in vec2 aPos; layout(location=1) in vec2 aUv; layout(location=2) in vec4 aColor; layout(location=3) in vec4 aParam;\n"
	                               "uniform vec4 uSheet; out vec2 vUv; out vec4 vColor; out vec4 vParam;\n"
	                               "void main(){ vUv=aUv; vColor=aColor; vParam=aParam; vec2 q=(aPos-uSheet.xy)/uSheet.zw; gl_Position=vec4(q.x*2.0-1.0, 1.0-q.y*2.0, 0.0, 1.0); }\n";
	local_persist const char *fs =
	    "#version 330 core\n"
	    "in vec2 vUv; in vec4 vColor; in vec4 vParam; uniform sampler2D uTex; out vec4 o;\n"
	    "float seg(vec2 p, vec2 a, vec2 b){ vec2 d=b-a; return length(p-a-d*clamp(dot(p-a,d)/dot(d,d),0.0,1.0)); }\n"
	    "float box(vec2 p, vec2 b, float r){ vec2 q=abs(p)-b+r; return length(max(q,0.0))+min(max(q.x,q.y),0.0)-r; }\n"
	    "void main(){\n"
	    "  if (vParam.w < 0.5) {\n"
	    "    float d = texture(uTex, vUv).r; float w = max(fwidth(d) * 0.75, 0.002); float fill = smoothstep(0.5 - w, 0.5 + w, d);\n"
	    "    float outl = (vParam.x > 0.0) ? smoothstep(0.5 - vParam.x - w, 0.5 - vParam.x + w, d) : fill;\n"
	    "    o = vec4((vParam.x > 0.0) ? mix(vec3(0.03, 0.02, 0.05), vColor.rgb, fill) : vColor.rgb, outl * vColor.a);\n"
	    "  } else if (vParam.w < 1.5) { o = vColor;\n"
	    "  } else if (vParam.w < 2.5) {\n"
	    // pad button: dark glossy disc, coloured symbol (0 cross, 1 triangle, 2 arrows)
	    "    vec2 p = vUv; float r = length(p), w = fwidth(r); int k = int(vParam.x + 0.5); float d;\n"
	    "    if (k == 0) d = min(seg(p, vec2(-0.34), vec2(0.34)), seg(p, vec2(-0.34, 0.34), vec2(0.34, -0.34))) - 0.075;\n"
	    "    else if (k == 1) { vec2 a = vec2(0.0, -0.46), b = vec2(0.42, 0.28), c = vec2(-0.42, 0.28); d = min(seg(p, a, b), min(seg(p, b, c), seg(p, c, a))) - 0.075; }\n"
	    "    else if (k == 2) d = min(box(p, vec2(0.56, 0.19), 0.06), box(p, vec2(0.19, 0.56), 0.06));\n"
	    "    else d = 1.0;\n"
	    "    vec3 c = mix(vec3(0.20, 0.21, 0.25), vec3(0.07, 0.07, 0.09), smoothstep(-0.8, 0.5, p.y)); c += 0.16 * smoothstep(0.80, 0.92, r) * (1.0 - smoothstep(-0.9, 0.2, p.y));\n"
	    "    if (k == 3) { c = vColor.rgb * mix(1.15, 0.62, smoothstep(-0.7, 0.9, p.y)); c = mix(c, vec3(0.02, 0.03, 0.05), smoothstep(0.80 - w, 0.80 + w, r)); c += 0.22 * smoothstep(0.62, 0.0, length((p - vec2(0.0, -0.48)) * vec2(1.0, 1.9))); }\n"
	    "    c = mix(c, vColor.rgb, 1.0 - smoothstep(-w, w, d)); o = vec4(c, vColor.a * (1.0 - smoothstep(0.96 - w, 0.96 + w, r)));\n"
	    "  } else if (vParam.w > 4.5) { o = texture(uTex, vUv) * vColor;\n" // picture with its own alpha
	    "  } else if (vParam.w > 3.5) { o = vec4(texture(uTex, vUv).rgb, vColor.a);\n" // picture
	    "  } else { float d = box(vUv, vParam.xy, 6.0); o = vec4(vColor.rgb, vColor.a * (1.0 - smoothstep(-vParam.z, vParam.z, d))); }\n"
	    "}\n";
	u8 *atlas;
	int n = 0;

	if (s_rsel.init)
	{
		return;
	}
	s_rsel.init = 1;
	s_rsel.backProg = Ren_Hd_Compile(s_renSelBackVs, s_renSelBackFs);
	s_rsel.bSheet = glGetUniformLocation(s_rsel.backProg, "uSheet");
	s_rsel.bTime = glGetUniformLocation(s_rsel.backProg, "uTime");
	s_rsel.bAlpha = glGetUniformLocation(s_rsel.backProg, "uAlpha");
	s_rsel.bYaw = glGetUniformLocation(s_rsel.backProg, "uYaw");
	s_rsel.bCam = glGetUniformLocation(s_rsel.backProg, "uCam");
	s_rsel.bLens = glGetUniformLocation(s_rsel.backProg, "uLens");
	s_rsel.bFlash = glGetUniformLocation(s_rsel.backProg, "uFlash");
	s_rsel.bSlide = glGetUniformLocation(s_rsel.backProg, "uSlide");
	s_rsel.prog = Ren_Hd_Compile(vs, fs);
	s_rsel.uSheet = glGetUniformLocation(s_rsel.prog, "uSheet");
	s_rsel.uTex = glGetUniformLocation(s_rsel.prog, "uTex");

	atlas = (u8 *)calloc((size_t)REN_FONT_ATLAS_W_B * REN_FONT_ATLAS_H_B, 1);
	for (int i = 0; i + 1 < REN_FONT_RLE_BYTES_B && n < REN_FONT_ATLAS_W_B * REN_FONT_ATLAS_H_B; i += 2)
	{
		int run = s_renFontRle_B[i + 1];
		if (n + run > REN_FONT_ATLAS_W_B * REN_FONT_ATLAS_H_B)
		{
			run = REN_FONT_ATLAS_W_B * REN_FONT_ATLAS_H_B - n;
		}
		memset(atlas + n, s_renFontRle_B[i], (size_t)run);
		n += run;
	}
	glActiveTexture(GL_TEXTURE0 + REN_TEX_UNIT0);
	glGenTextures(1, &s_rsel.tex);
	glBindTexture(GL_TEXTURE_2D, s_rsel.tex);
	glPixelStorei(GL_UNPACK_ALIGNMENT, 1);
	glTexImage2D(GL_TEXTURE_2D, 0, GL_R8, REN_FONT_ATLAS_W_B, REN_FONT_ATLAS_H_B, 0, GL_RED, GL_UNSIGNED_BYTE, atlas);
	glPixelStorei(GL_UNPACK_ALIGNMENT, 4);
	glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MIN_FILTER, GL_LINEAR);
	glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MAG_FILTER, GL_LINEAR);
	glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_S, GL_CLAMP_TO_EDGE);
	glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_T, GL_CLAMP_TO_EDGE);
	glBindTexture(GL_TEXTURE_2D, 0);
	glActiveTexture(GL_TEXTURE0);
	free(atlas);

	glGenVertexArrays(1, &s_rsel.vao);
	glGenBuffers(1, &s_rsel.vbo);
	glBindVertexArray(s_rsel.vao);
	glBindBuffer(GL_ARRAY_BUFFER, s_rsel.vbo);
	glBufferData(GL_ARRAY_BUFFER, sizeof(s_rsel.verts), NULL, GL_DYNAMIC_DRAW);
	for (int i = 0; i < 4; i++)
	{
		local_persist const int size[4] = {2, 2, 4, 4};
		local_persist const size_t offset[4] = {offsetof(struct RenSelVertex, x), offsetof(struct RenSelVertex, u), offsetof(struct RenSelVertex, r),
		                                        offsetof(struct RenSelVertex, p0)};
		glEnableVertexAttribArray((GLuint)i);
		glVertexAttribPointer((GLuint)i, size[i], GL_FLOAT, GL_FALSE, sizeof(struct RenSelVertex), (void *)offset[i]);
	}
	glBindVertexArray(0);
	glBindBuffer(GL_ARRAY_BUFFER, 0);
}

struct RenSelColor
{
	float r, g, b, a;
};

// corners: 0 top left, 1 top right, 2 bottom right, 3 bottom left; `top` / `bottom` colours
internal void Ren_Select_Quad(const float *xy, const float *uv, struct RenSelColor top, struct RenSelColor bottom, float p0, float p1, float p2, float kind)
{
	local_persist const int corner[6] = {0, 1, 2, 0, 2, 3};
	if (s_rsel.n + 6 > REN_SEL_MAX_VERTS)
	{
		return;
	}
	for (int i = 0; i < 6; i++)
	{
		const int c = corner[i];
		const struct RenSelColor col = (c < 2) ? top : bottom;
		struct RenSelVertex *v = &s_rsel.verts[s_rsel.n++];
		v->x = xy[c * 2];
		v->y = xy[c * 2 + 1];
		v->u = (uv != NULL) ? uv[c * 2] : 0.0f;
		v->v = (uv != NULL) ? uv[c * 2 + 1] : 0.0f;
		v->r = col.r;
		v->g = col.g;
		v->b = col.b;
		v->a = col.a;
		v->p0 = p0;
		v->p1 = p1;
		v->p2 = p2;
		v->kind = kind;
	}
}

internal void Ren_Select_Poly(float x0, float y0, float x1, float y1, float x2, float y2, float x3, float y3, struct RenSelColor top, struct RenSelColor bottom)
{
	const float xy[8] = {x0, y0, x1, y1, x2, y2, x3, y3};
	Ren_Select_Quad(xy, NULL, top, bottom, 0.0f, 0.0f, 0.0f, 1.0f);
}

internal void Ren_Select_Shadow(float cx, float cy, float hw, float hh, float soft, float a)
{
	const float w = hw + soft, h = hh + soft;
	const float xy[8] = {cx - w, cy - h, cx + w, cy - h, cx + w, cy + h, cx - w, cy + h}, uv[8] = {-w, -h, w, -h, w, h, -w, h};
	const struct RenSelColor c = {0.0f, 0.04f, 0.14f, a};
	Ren_Select_Quad(xy, uv, c, c, hw, hh, soft, 3.0f);
}

internal const struct RenFontGlyph *Ren_Select_Glyph(unsigned code)
{
	for (int i = 0; i < REN_FONT_GLYPHS_B; i++)
	{
		if (s_renFontGlyphs_B[i].code == code)
		{
			return &s_renFontGlyphs_B[i];
		}
	}
	return NULL;
}

internal float Ren_Select_TextWidth(const char *text, float size)
{
	float w = 0.0f;
	for (; *text; text++)
	{
		const struct RenFontGlyph *g = Ren_Select_Glyph((unsigned char)*text);
		w += (g != NULL) ? g->adv * size / (float)REN_FONT_EM_B : 0.0f;
	}
	return w;
}

// (x, y): x by align (0 left, 1 centre, 2 right), y = middle of the capitals. slope: rise per unit of width.
internal float Ren_Select_Text(const char *text, float x, float y, float size, int align, struct RenSelColor top, struct RenSelColor bottom, float outline, float slope)
{
	const float k = size / (float)REN_FONT_EM_B, w = Ren_Select_TextWidth(text, size);
	const struct RenFontGlyph *cap = Ren_Select_Glyph('H');
	const float capTop = (cap->oy + REN_FONT_SPREAD_B) * k, capH = ((float)cap->h - 2.0f * REN_FONT_SPREAD_B) * k;
	const float y0 = y - capTop - capH * 0.5f;
	float pen = x - ((align == 1) ? w * 0.5f : (align == 2) ? w : 0.0f);
	const float origin = pen + w * 0.5f;

	for (; *text; text++)
	{
		const struct RenFontGlyph *g = Ren_Select_Glyph((unsigned char)*text);
		if (g == NULL)
		{
			continue;
		}
		if (g->w > 0)
		{
			const float gx0 = pen + g->ox * k, gx1 = gx0 + (float)g->w * k, gy0 = y0 + g->oy * k, gy1 = gy0 + (float)g->h * k;
			const float s0 = -(gx0 - origin) * slope, s1 = -(gx1 - origin) * slope;
			const float f0 = (gy0 - (y - capH * 0.5f)) / capH, f1 = (gy1 - (y - capH * 0.5f)) / capH;
			const float xy[8] = {gx0, gy0 + s0, gx1, gy0 + s1, gx1, gy1 + s1, gx0, gy1 + s0};
			const float u0 = (float)g->x / REN_FONT_ATLAS_W_B, u1 = (float)(g->x + g->w) / REN_FONT_ATLAS_W_B, v0 = (float)g->y / REN_FONT_ATLAS_H_B,
			            v1 = (float)(g->y + g->h) / REN_FONT_ATLAS_H_B;
			const float uv[8] = {u0, v0, u1, v0, u1, v1, u0, v1};
			const struct RenSelColor a = {top.r + (bottom.r - top.r) * f0, top.g + (bottom.g - top.g) * f0, top.b + (bottom.b - top.b) * f0, top.a};
			const struct RenSelColor b = {top.r + (bottom.r - top.r) * f1, top.g + (bottom.g - top.g) * f1, top.b + (bottom.b - top.b) * f1, top.a};
			Ren_Select_Quad(xy, uv, a, b, outline, 0.0f, 0.0f, 0.0f);
		}
		pen += g->adv * k;
	}
	return w;
}

internal void Ren_Select_Button(float cx, float cy, float r, int symbol, struct RenSelColor c)
{
	const float xy[8] = {cx - r, cy - r, cx + r, cy - r, cx + r, cy + r, cx - r, cy + r}, uv[8] = {-1, -1, 1, -1, 1, 1, -1, 1};
	Ren_Select_Quad(xy, uv, c, c, (float)symbol, 0.0f, 0.0f, 2.0f);
}

// A (green) and B (red), the letters of the pad in the player's hands
internal void Ren_Select_PadLetter(float cx, float cy, float r, char letter)
{
	const struct RenSelColor green = {0.16f, 0.62f, 0.16f, 1.0f}, red = {0.80f, 0.13f, 0.10f, 1.0f}, grey = {0.45f, 0.50f, 0.56f, 1.0f}, white = {1.0f, 1.0f, 1.0f, 1.0f};
	const char text[2] = {letter, '\0'};
	Ren_Select_Button(cx, cy, r, 3, letter == 'A' ? green : letter == 'B' ? red : grey);
	Ren_Select_Text(text, cx, cy, r * 1.62f, 1, white, white, 0.0f, 0.0f);
}

internal void Ren_Select_DrawBackAlpha(const struct RenSelState *st, const float *sheet, float alpha)
{
	glUseProgram(s_rsel.backProg);
	glUniform4fv(s_rsel.bSheet, 1, sheet);
	glUniform1f(s_rsel.bTime, st->time);
	glUniform1f(s_rsel.bAlpha, alpha);
	glUniform1f(s_rsel.bYaw, st->yaw);
	glUniform1f(s_rsel.bFlash, (1.0f - st->pop) * 0.8f + (st->chosen ? 0.6f : 0.0f));
	glUniform1f(s_rsel.bSlide, (1.0f - st->t) * -1100.0f);
	glUniform4f(s_rsel.bCam, REN_SEL_TARGET_Y + REN_SEL_DIST * sinf(REN_SEL_PITCH), REN_SEL_DIST * cosf(REN_SEL_PITCH), sinf(REN_SEL_PITCH), cosf(REN_SEL_PITCH));
	glUniform4f(s_rsel.bLens, REN_SEL_STAGE_X, REN_SEL_STAGE_Y, REN_SEL_FOCAL, REN_SEL_RADIUS);
	glBindVertexArray(s_rsel.vao);
	glDrawArrays(GL_TRIANGLES, 0, 3);
}

internal void Ren_Select_DrawBack(const struct RenSelState *st, const float *sheet)
{
	Ren_Select_DrawBackAlpha(st, sheet, fminf(st->t * 1.6f, 1.0f));
}

internal void Ren_Select_DrawFront(const struct RenSelState *st, const float *sheet)
{
	const struct RenSelColor navy = {0.010f, 0.250f, 0.480f, 1.0f}, navy2 = {0.005f, 0.200f, 0.420f, 1.0f}, white = {1.0f, 1.0f, 1.0f, 1.0f};
	const struct RenSelColor sky = {0.30f, 0.68f, 0.96f, 1.0f}, ink = {0.02f, 0.05f, 0.12f, 1.0f};
	const struct RenSelColor gold = {1.0f, 0.74f, 0.06f, 1.0f}, fire = {1.0f, 0.26f, 0.03f, 1.0f};
	const float in = 1.0f - st->t, left = -900.0f * in, right = 1000.0f * in, down = 260.0f * in;
	const float sheetL = sheet[0], sheetR = sheet[0] + sheet[2], sheetB = sheet[1] + sheet[3];
	const char *engine = (st->engine == ACCEL) ? "ACCELERATION" : (st->engine == SPEED) ? "SPEED" : (st->engine == TURN) ? "TURNING" : "BALANCED";
	char text[24];
	float x;

	s_rsel.n = 0;

	// player and driving class
	Ren_Select_Shadow(300.0f + left, 112.0f, 212.0f, 44.0f, 20.0f, 0.28f);
	Ren_Select_Poly(82.0f + left, 62.0f, 522.0f + left, 52.0f, 508.0f + left, 142.0f, 90.0f + left, 134.0f, navy, navy2);
	Ren_Select_Text("PLAYER 1", 112.0f + left, 97.0f, 58.0f, 0, sky, sky, 0.0f, 0.0f);
	{
		const struct RenSelColor pale = {0.80f, 0.91f, 0.98f, 0.62f}, deep = {0.01f, 0.24f, 0.46f, 1.0f};
		const float w = Ren_Select_TextWidth(engine, 40.0f);
		Ren_Select_Poly(92.0f + left, 134.0f, 176.0f + w + left, 137.0f, 170.0f + w + left, 192.0f, 97.0f + left, 190.0f, pale, pale);
		// little gauge: the stronger the class, the further the bars go
		for (int i = 0; i < 3; i++)
		{
			const float bx = 112.0f + left + (float)i * 9.0f, bh = 10.0f + (float)i * 8.0f;
			Ren_Select_Poly(bx, 177.0f - bh, bx + 6.0f, 177.0f - bh, bx + 6.0f, 177.0f, bx, 177.0f, deep, deep);
		}
		Ren_Select_Text(engine, 150.0f + left, 164.0f, 40.0f, 0, deep, deep, 0.0f, 0.0f);
	}

	// name of the driver, across the front of the turntable
	if (st->name[0] != '\0')
	{
		float size = 78.0f;
		const float room = 540.0f, w = Ren_Select_TextWidth(st->name, size), sl = left * 1.2f;
		if (w > room)
		{
			size *= room / w;
		}
		Ren_Select_Shadow(REN_SEL_STAGE_X + sl, 926.0f, 292.0f, 38.0f, 22.0f, 0.40f);
		Ren_Select_Poly(196.0f + sl, 882.0f, 796.0f + sl, 872.0f, 780.0f + sl, 958.0f, 210.0f + sl, 948.0f, navy, navy2);
		Ren_Select_Text(st->name, REN_SEL_STAGE_X + sl, 914.0f, size, 1, gold, fire, 0.26f, 0.018f);
	}

	// characters
	Ren_Select_Shadow(REN_SEL_GRID_X + right, 196.0f, 362.0f, 24.0f, 18.0f, 0.28f);
	Ren_Select_Poly(1080.0f + right, 162.0f, 1818.0f + right, 162.0f, 1812.0f + right, 212.0f, 1086.0f + right, 210.0f, navy, navy2);
	Ren_Select_Text("CHARACTERS", REN_SEL_GRID_X + right, 187.0f, 44.0f, 1, white, white, 0.0f, 0.0f);
	snprintf(text, sizeof(text), "%d/%d", st->cursor + 1, st->cells);
	Ren_Select_Text(text, 1794.0f + right, 187.0f, 34.0f, 2, sky, sky, 0.0f, 0.0f);
	for (int pass = 0; pass < 2; pass++) // the selected plate goes over its neighbours
	{
		for (int i = 0; i < st->cells; i++)
		{
			const int sel = (i == st->cursor);
			const float cx = st->cell[i].x, cy = st->cell[i].y;
			if (sel != pass)
			{
				continue;
			}
			{
				const float g = sel ? 13.0f + 2.5f * sinf(st->time * 5.0f) * (st->chosen ? 0.0f : 1.0f) : 5.0f;
				const float hw = st->iconW * 0.5f + g, hh = st->iconH * 0.5f + g;
				const struct RenSelColor a = sel ? (struct RenSelColor){1.0f, 0.90f, 0.25f, 1.0f} : navy;
				const struct RenSelColor b = sel ? (struct RenSelColor){1.0f, 0.62f, 0.05f, 1.0f} : navy2;
				Ren_Select_Shadow(cx + 6.0f, cy + 9.0f, hw - 4.0f, hh - 4.0f, sel ? 18.0f : 12.0f, 0.38f);
				Ren_Select_Poly(cx - hw + 3.0f, cy - hh, cx + hw, cy - hh - 3.0f, cx + hw - 4.0f, cy + hh, cx - hw, cy + hh + 2.0f, a, b);
				if (sel)
				{
					const struct RenSelColor in0 = st->chosen ? white : navy;
					const float q = 6.0f;
					Ren_Select_Poly(cx - hw + 3.0f + q, cy - hh + q, cx + hw - q, cy - hh - 3.0f + q, cx + hw - 4.0f - q, cy + hh - q, cx - hw + q, cy + hh + 2.0f - q, in0, in0);
				}
			}
		}
	}

	// controls
	{
		const struct RenSelColor band = {0.62f, 0.86f, 0.96f, 1.0f}, paper = {0.94f, 0.98f, 1.0f, 1.0f}, paper2 = {0.84f, 0.94f, 0.99f, 1.0f};
		local_persist const struct
		{
			int symbol;
			const char *label;
			struct RenSelColor c;
		} keys[3] = {{2, "MOVE", {0.80f, 0.84f, 0.90f, 1.0f}}, {'A', "SELECT", {0}}, {'B', "BACK", {0}}};
		Ren_Select_Poly(sheetL, 1006.0f + down, sheetR, 984.0f + down, sheetR, 1020.0f + down, sheetL, 1030.0f + down, band, band);
		Ren_Select_Poly(sheetL, 1018.0f + down, sheetR, 996.0f + down, sheetR, sheetB + 260.0f, sheetL, sheetB + 260.0f, paper, paper2);
		x = 1816.0f;
		for (int i = 2; i >= 0; i--)
		{
			x -= Ren_Select_TextWidth(keys[i].label, 46.0f);
			Ren_Select_Text(keys[i].label, x, 1043.0f + down, 46.0f, 0, ink, ink, 0.0f, 0.0f);
			x -= 36.0f;
			if (keys[i].symbol >= 'A')
			{
				Ren_Select_PadLetter(x, 1043.0f + down, 24.0f, (char)keys[i].symbol);
			}
			else
			{
				Ren_Select_Button(x, 1043.0f + down, 21.0f, keys[i].symbol, keys[i].c);
			}
			x -= 66.0f;
		}
	}

	glUseProgram(s_rsel.prog);
	glUniform4fv(s_rsel.uSheet, 1, sheet);
	glUniform1i(s_rsel.uTex, REN_TEX_UNIT0);
	glActiveTexture(GL_TEXTURE0 + REN_TEX_UNIT0);
	glBindTexture(GL_TEXTURE_2D, s_rsel.tex);
	glBindVertexArray(s_rsel.vao);
	glBindBuffer(GL_ARRAY_BUFFER, s_rsel.vbo);
	glBufferSubData(GL_ARRAY_BUFFER, 0, (GLsizeiptr)((size_t)s_rsel.n * sizeof(struct RenSelVertex)), s_rsel.verts);
	glDrawArrays(GL_TRIANGLES, 0, s_rsel.n);
	// the game has no portrait of the secret driver: it is drawn here
	for (int i = 0; i < st->cells; i++)
	{
		if (st->cellIcon[i] == REN_CAPI_CELL && Ren_Capivara_Texture() != 0)
		{
			const float cx = st->cell[i].x, cy = st->cell[i].y, hw = st->iconW * 0.5f, hh = st->iconH * 0.5f;
			const float xy[8] = {cx - hw, cy - hh, cx + hw, cy - hh, cx + hw, cy + hh, cx - hw, cy + hh}, uv[8] = {0, 0, 1, 0, 1, 1, 0, 1};
			const float v = (st->chosen && i == st->cursor) ? 1.0f : 0.94f;
			const struct RenSelColor c = {v, v, v, 1.0f};
			s_rsel.n = 0;
			Ren_Select_Quad(xy, uv, c, c, 0.0f, 0.0f, 0.0f, 5.0f);
			glBindTexture(GL_TEXTURE_2D, s_capi.tex);
			glBufferSubData(GL_ARRAY_BUFFER, 0, (GLsizeiptr)((size_t)s_rsel.n * sizeof(struct RenSelVertex)), s_rsel.verts);
			glDrawArrays(GL_TRIANGLES, 0, s_rsel.n);
		}
	}
	glBindBuffer(GL_ARRAY_BUFFER, 0);
	glBindTexture(GL_TEXTURE_2D, 0);
	glActiveTexture(GL_TEXTURE0);
}

internal void Ren_Select_Draw(const struct RenItem *item)
{
	const struct RenSelState *st = &s_rsel.ring[item->set % REN_SEL_RING];
	float s, ox, oy, tw, th;

	Ren_Select_Init();
	if (s_rsel.prog == 0 || s_rsel.backProg == 0)
	{
		return;
	}
	Ren_Select_Sheet(&s, &ox, &oy, &tw, &th);
	{
		const float sheet[4] = {-ox / s, -oy / s, tw / s, th / s};
		glViewport(0, 0, (int)tw, (int)th);
		glDisable(GL_SCISSOR_TEST);
		glDisable(GL_DEPTH_TEST);
		glDisable(GL_STENCIL_TEST);
		glDisable(GL_CULL_FACE);
		glDepthMask(GL_FALSE);
		glEnable(GL_BLEND);
		glBlendEquation(GL_FUNC_ADD);
		glBlendFuncSeparate(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA, GL_ZERO, GL_ONE);
		if (item->kind == REN_SELECT_BACK)
		{
			Ren_Select_DrawBack(st, sheet);
		}
		else
		{
			Ren_Select_DrawFront(st, sheet);
		}
		glBindVertexArray(0);
		glDisable(GL_BLEND);
	}
}
