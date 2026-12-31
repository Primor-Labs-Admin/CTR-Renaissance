// CTR Renaissance - game-facing glue.
//
// Everything in this file only READS simulation state (Instance, Driver,
// PushBuffer, GameTracker). The single thing it writes into game-owned memory
// is one link inside the instance's private ordering-table range, which is
// render-frame scratch data rebuilt every frame and never read by the
// simulation.

#include "platform/renaissance.h"

internal unsigned s_renGameFrame;
internal int s_renBossTest = -1; // test harness (script op podium)
internal void Ren_Select_PatchItem(struct RenItem *item, const struct Instance *inst);

// ----------------------------------------------------------- identification


struct RenModelRule
{
	const char *name;
	int set; // HD driver set (see s_renSetDefs)
	int kind;
	int footClip;
	float fitSize; // classic local units (standing height / kart length); 0 = from the model extents
};

// Model group names found in the retail data (see reports/R01.09 coverage
// matrix). Identity is decided by the 3D model, never by player index.
global_variable const struct RenModelRule s_renModelRules[] = {
    // crash
    {"crash", 0, REN_ACTOR_CRASH_KART, 0, 0.0f},        // race, menus, ghost
    {"crashdance", 0, REN_ACTOR_CRASH_FOOT, 1, 148.0f},   // podium, first place
    {"crashlose", 0, REN_ACTOR_CRASH_FOOT, 2, 148.0f},    // podium, second/third place
    {"crashselect", 0, REN_ACTOR_CRASH_FOOT, 0, 135.0f}, // adventure garage (model extents include the walk)
    {"selectkart", 0, REN_ACTOR_KART_ONLY, 0, 430.0f},  // adventure garage: parked kart
    {"introcrashkart", 0, REN_ACTOR_KART_ONLY, 0, 384.0f},  // opening: kart parked beside the sleeping Crash
    // cortex
    {"cortex", 1, REN_ACTOR_CRASH_KART, 0, 0.0f},        // race, menus, ghost
    {"cortexdance", 1, REN_ACTOR_CRASH_FOOT, 1, 132.0f},   // podium, first place
    {"cortexlose", 1, REN_ACTOR_CRASH_FOOT, 2, 132.0f},    // podium, second/third place
    {"cortexselect", 1, REN_ACTOR_CRASH_FOOT, 0, 135.0f}, // adventure garage (model extents include the walk)
    {"selectkartcorte", 1, REN_ACTOR_KART_ONLY, 0, 430.0f},  // adventure garage: parked kart
    // tiny
    {"tiny", 2, REN_ACTOR_CRASH_KART, 0, 0.0f},        // race, menus, ghost
    {"tinydance", 2, REN_ACTOR_CRASH_FOOT, 1, 205.0f},   // podium, first place
    {"tinylose", 2, REN_ACTOR_CRASH_FOOT, 2, 205.0f},    // podium, second/third place
    {"tinyselect", 2, REN_ACTOR_CRASH_FOOT, 0, 135.0f}, // adventure garage (model extents include the walk)
    {"selectkarttiny", 2, REN_ACTOR_KART_ONLY, 0, 430.0f},  // adventure garage: parked kart
    // coco
    {"coco", 3, REN_ACTOR_CRASH_KART, 0, 0.0f},        // race, menus, ghost
    {"cocodance", 3, REN_ACTOR_CRASH_FOOT, 1, 135.0f},   // podium, first place
    {"cocolose", 3, REN_ACTOR_CRASH_FOOT, 2, 135.0f},    // podium, second/third place
    {"cocoselect", 3, REN_ACTOR_CRASH_FOOT, 0, 135.0f}, // adventure garage (model extents include the walk)
    {"selectkartcoco", 3, REN_ACTOR_KART_ONLY, 0, 430.0f},  // adventure garage: parked kart
    // ngin
    {"ngin", 4, REN_ACTOR_CRASH_KART, 0, 0.0f},        // race, menus, ghost
    {"ngindance", 4, REN_ACTOR_CRASH_FOOT, 1, 138.0f},   // podium, first place
    {"nginlose", 4, REN_ACTOR_CRASH_FOOT, 2, 138.0f},    // podium, second/third place
    {"nginselect", 4, REN_ACTOR_CRASH_FOOT, 0, 135.0f}, // adventure garage (model extents include the walk)
    {"selectkartngin", 4, REN_ACTOR_KART_ONLY, 0, 430.0f},  // adventure garage: parked kart
    // dingo
    {"dingo", 5, REN_ACTOR_CRASH_KART, 0, 0.0f},        // race, menus, ghost
    {"dingodance", 5, REN_ACTOR_CRASH_FOOT, 1, 170.0f},   // podium, first place
    {"dingolose", 5, REN_ACTOR_CRASH_FOOT, 2, 170.0f},    // podium, second/third place
    {"dingoselect", 5, REN_ACTOR_CRASH_FOOT, 0, 135.0f}, // adventure garage (model extents include the walk)
    {"selectkartdingo", 5, REN_ACTOR_KART_ONLY, 0, 430.0f},  // adventure garage: parked kart
    // polar
    {"polar", 6, REN_ACTOR_CRASH_KART, 0, 0.0f},        // race, menus, ghost
    {"polardance", 6, REN_ACTOR_CRASH_FOOT, 1, 118.0f},   // podium, first place
    {"polarlose", 6, REN_ACTOR_CRASH_FOOT, 2, 118.0f},    // podium, second/third place
    {"polarselect", 6, REN_ACTOR_CRASH_FOOT, 0, 135.0f}, // adventure garage (model extents include the walk)
    {"selectkartpolar", 6, REN_ACTOR_KART_ONLY, 0, 430.0f},  // adventure garage: parked kart
    // pura
    {"pura", 7, REN_ACTOR_CRASH_KART, 0, 0.0f},        // race, menus, ghost
    {"puradance", 7, REN_ACTOR_CRASH_FOOT, 1, 118.0f},   // podium, first place
    {"puralose", 7, REN_ACTOR_CRASH_FOOT, 2, 118.0f},    // podium, second/third place
    {"puraselect", 7, REN_ACTOR_CRASH_FOOT, 0, 135.0f}, // adventure garage (model extents include the walk)
    {"selectkartpura", 7, REN_ACTOR_KART_ONLY, 0, 430.0f},  // adventure garage: parked kart
    // pinstripe
    {"pinstripe", 8, REN_ACTOR_CRASH_KART, 0, 0.0f},
    {"pinstripedance", 8, REN_ACTOR_CRASH_FOOT, 1, 152.0f},
    {"pinstripelose", 8, REN_ACTOR_CRASH_FOOT, 2, 152.0f},
    // papu
    {"papu", 9, REN_ACTOR_CRASH_KART, 0, 0.0f},
    {"papudance", 9, REN_ACTOR_CRASH_FOOT, 1, 205.0f},
    {"papulose", 9, REN_ACTOR_CRASH_FOOT, 2, 205.0f},
    // roo
    {"roo", 10, REN_ACTOR_CRASH_KART, 0, 0.0f},
    {"roodance", 10, REN_ACTOR_CRASH_FOOT, 1, 158.0f},
    {"roolose", 10, REN_ACTOR_CRASH_FOOT, 2, 158.0f},
    // joe
    {"joe", 11, REN_ACTOR_CRASH_KART, 0, 0.0f},
    {"joedance", 11, REN_ACTOR_CRASH_FOOT, 1, 150.0f},
    {"joelose", 11, REN_ACTOR_CRASH_FOOT, 2, 150.0f},
    // ntropy
    {"ntropy", 12, REN_ACTOR_CRASH_KART, 0, 0.0f},
    {"ntropydance", 12, REN_ACTOR_CRASH_FOOT, 1, 205.0f},
    {"ntropylose", 12, REN_ACTOR_CRASH_FOOT, 2, 205.0f},
    // pen
    {"pen", 13, REN_ACTOR_CRASH_KART, 0, 0.0f},
    {"penguindance", 13, REN_ACTOR_CRASH_FOOT, 1, 95.0f},
    {"penguinlose", 13, REN_ACTOR_CRASH_FOOT, 2, 95.0f},
    // fake
    {"fake", 14, REN_ACTOR_CRASH_KART, 0, 0.0f},
    {"fakedance", 14, REN_ACTOR_CRASH_FOOT, 1, 148.0f},
    {"fakelose", 14, REN_ACTOR_CRASH_FOOT, 2, 148.0f},
};

internal int Ren_Game_NameEquals(const char *modelName, const char *rule)
{
	char lowered[MODEL_NAME_BYTE_COUNT + 1];
	int i;

	for (i = 0; i < MODEL_NAME_BYTE_COUNT && modelName[i] != '\0'; i++)
	{
		lowered[i] = (char)tolower((unsigned char)modelName[i]);
	}
	lowered[i] = '\0';
	return strcmp(lowered, rule) == 0;
}

// Game objects shown in HD with an original model of the project (assets_hd/cenarios/props/<prop>.rpm,
// tools/cenario/props_originais.py). Only the picture changes: the instance, its collision and timing stay.
global_variable const struct
{
	const char *model;
	const char *prop;
} s_renPropRules[] = {
    // vazio: os objetos do jogo ficam com o modelo da própria cópia (sem substitutos inventados)
    {"", ""},
};

int Ren_Scene_ActorProp(const char *name);
int Ren_Rider_BossName(const char *name);
int Ren_Rider_IsHead(int rider);
int Ren_Cage_Find(const struct Model *model);
int Ren_Cage_Submit(int actor, const struct Model *model, const struct InstDrawPerPlayer *idpp);
int Ren_Cage_KeepsClassic(int actor, const struct Model *model, const struct InstDrawPerPlayer *idpp);
void Ren_Cage_NoteMouth(int set, const struct RenItem *item);
int Ren_Surf_Find(const struct Model *model);
int Ren_Surf_Submit(int actor, const struct InstDrawPerPlayer *idpp);
int Ren_Rider_Find(const struct Model *model);
int Ren_Rider_Set(int rider);
int Ren_Rider_Pose(int rider, const struct InstDrawPerPlayer *idpp, struct RenItem *item);

// The secret driver is played as N. Gin (renaissance/ren_capivara.c).
internal const struct RenModelRule *Ren_Game_RuleSwap(const struct RenModelRule *rule)
{
	local_persist struct RenModelRule swapped;
	if (rule->set != REN_SET_CAPIVARA_BASE || !Ren_Capivara_Active() || !Ren_Hd_SetUsable(REN_SET_CAPIVARA, REN_ACTOR_CRASH_KART))
	{
		return rule;
	}
	swapped = *rule;
	swapped.set = REN_SET_CAPIVARA;
	return &swapped;
}

// While a level loads: brings in the HD drivers that are about to race, so nothing stalls on track.
void Ren_Game_PrepareDrivers(void)
{
	if (!Ren_HdActive())
	{
		return;
	}
	for (int i = 0; i < 8; i++)
	{
		const int id = g_characterIDs[i];
		if (id < 0 || id >= 16)
		{
			continue;
		}
		for (size_t r = 0; r < sizeof(s_renModelRules) / sizeof(s_renModelRules[0]); r++)
		{
			if (s_renModelRules[r].kind == REN_ACTOR_CRASH_KART && strcmp(MetaDataCharacters[id].name_Debug, s_renModelRules[r].name) == 0)
			{
				(void)Ren_Hd_SetUsable(Ren_Game_RuleSwap(&s_renModelRules[r])->set, REN_ACTOR_CRASH_KART);
			}
		}
	}
}

internal const struct RenModelRule *Ren_Game_RuleFor(const struct Model *model)
{
	if (model == NULL)
	{
		return NULL;
	}

	for (size_t i = 0; i < sizeof(s_renModelRules) / sizeof(s_renModelRules[0]); i++)
	{
		if (Ren_Game_NameEquals(model->name, s_renModelRules[i].name))
		{
			return Ren_Game_RuleSwap(&s_renModelRules[i]);
		}
	}

	return NULL;
}

internal int Ren_Game_ClassifyModel(const struct Model *model)
{
	const struct RenModelRule *rule = Ren_Game_RuleFor(model);
	return (rule != NULL) ? rule->kind : REN_ACTOR_NONE;
}

internal struct Driver *Ren_Game_DriverOfInstance(const struct Instance *inst)
{
	struct Thread *thread = inst->thread;

	if (thread == NULL || thread->object == NULL)
	{
		return NULL;
	}

	if (thread->modelIndex != DYNAMIC_PLAYER && thread->modelIndex != DYNAMIC_ROBOT_CAR && thread->modelIndex != DYNAMIC_GHOST)
	{
		return NULL;
	}

	return (struct Driver *)thread->object;
}

// -------------------------------------------------------------- model log

#define REN_MODEL_LOG_MAX 512
global_variable const struct Model *s_renLoggedModels[REN_MODEL_LOG_MAX];
global_variable char s_renLoggedNames[REN_MODEL_LOG_MAX][MODEL_NAME_BYTE_COUNT + 1];
global_variable int s_renLoggedCount;

internal void Ren_Game_LogModel(const struct Instance *inst, const struct InstDrawPerPlayer *idpp)
{
	const struct Model *model = inst->model;
	const struct ModelHeader *mh = idpp->mh;
	const struct ModelFrame *mf = idpp->ptrCurrFrame;
	char name[MODEL_NAME_BYTE_COUNT + 1];

	memcpy(name, model->name, MODEL_NAME_BYTE_COUNT);
	name[MODEL_NAME_BYTE_COUNT] = '\0';

	for (int i = 0; i < s_renLoggedCount; i++)
	{
		if (s_renLoggedModels[i] == model && strcmp(s_renLoggedNames[i], name) == 0)
		{
			return;
		}
	}

	if (s_renLoggedCount < REN_MODEL_LOG_MAX)
	{
		s_renLoggedModels[s_renLoggedCount] = model;
		memcpy(s_renLoggedNames[s_renLoggedCount], name, sizeof(name));
		s_renLoggedCount++;
	}

	REN_LOG("model name='%s' id=%d headers=%d lod='%.16s' thread=%s modelIndex=%d instName='%.16s' mhScale=(%d,%d,%d) framePos=(%d,%d,%d) instScale=(%d,%d,%d) "
	        "flags=%08x anims=%u frame=%u level=%d\n",
	        name, model->id, model->numHeaders, mh ? mh->name : "?", (inst->thread && inst->thread->name) ? inst->thread->name : "-",
	        inst->thread ? inst->thread->modelIndex : -1, inst->name, mh ? mh->scale.x : 0, mh ? mh->scale.y : 0, mh ? mh->scale.z : 0, mf ? mf->pos.x : 0,
	        mf ? mf->pos.y : 0, mf ? mf->pos.z : 0, inst->scale.x, inst->scale.y, inst->scale.z, inst->flags, mh ? mh->numAnimations : 0, s_renGameFrame,
	        GAME_TRACKER ? GAME_TRACKER->levelID : -1);
}

// --------------------------------------------------------------- submission

internal float Ren_Game_Fx(int v)
{
	return (float)v * (1.0f / 4096.0f);
}

internal void Ren_Game_FillTransform(struct RenItem *item, const struct Instance *inst, const struct InstDrawPerPlayer *idpp)
{
	const struct PushBuffer *pb = idpp->pushBuffer;
	const struct ModelHeader *mh = idpp->mh;
	const struct ModelFrame *mf = idpp->ptrCurrFrame;
	const float sx = Ren_Game_Fx(inst->scale.x);
	const float sy = Ren_Game_Fx(inst->scale.y);
	const float sz = Ren_Game_Fx(inst->scale.z);

	// world = R * diag(instScale) * local + t   (same composition as retail QueueDraw)
	for (int row = 0; row < 3; row++)
	{
		item->world[row][0] = Ren_Game_Fx(inst->matrix.m[row][0]) * sx;
		item->world[row][1] = Ren_Game_Fx(inst->matrix.m[row][1]) * sy;
		item->world[row][2] = Ren_Game_Fx(inst->matrix.m[row][2]) * sz;
		item->world[row][3] = (float)inst->matrix.t[row];
		for (int col = 0; col < 3; col++)
		{
			item->view[row][col] = Ren_Game_Fx(pb->matrix_ViewProj.m[row][col]);
		}
	}

	item->screenSpace = (inst->flags & SCREENSPACE_INSTANCE) != 0;
	item->camPos[0] = (float)pb->pos.x;
	item->camPos[1] = (float)pb->pos.y;
	item->camPos[2] = (float)pb->pos.z;
	item->projH = (float)pb->distanceToScreen_PREV;
	item->rectW = pb->rect.w;
	item->rectH = pb->rect.h;

	// Classic local bounding box: (framePos + [0,255]) * headerScale / 4096.
	{
		const float hx = Ren_Game_Fx((u16)mh->scale.x);
		const float hy = Ren_Game_Fx((u16)mh->scale.y);
		const float hz = Ren_Game_Fx((u16)mh->scale.z);
		// pos.x keeps a flag in bit 15: the position is a signed 15-bit value
		const int px = ((mf->pos.x & 0x7fff) ^ 0x4000) - 0x4000;
		item->classicMin[0] = (float)px * hx;
		item->classicMin[1] = (float)mf->pos.y * hy;
		item->classicMin[2] = (float)mf->pos.z * hz;
		item->classicMax[0] = item->classicMin[0] + 255.0f * hx;
		item->classicMax[1] = item->classicMin[1] + 255.0f * hy;
		item->classicMax[2] = item->classicMin[2] + 255.0f * hz;
		item->classicExtent[0] = 255.0f * hx;
		item->classicExtent[1] = 255.0f * hy;
		item->classicExtent[2] = 255.0f * hz;
	}
}

// Award scene: the prize comes down on the axis of the winner, at one height for every driver, and goes through whoever
// is taller than that or jumps. HD only, picture only (the instance keeps its place): the prize goes up to the top of
// the head of the winner's usual stance, as far as the framing allows, and then back along the line of the camera,
// growing as it goes. On the screen it has the same place and size; in depth it is always behind the winner.
#define REN_PRIZE_BACK 330.0f    // winner's reach + half a trophy, world units
#define REN_PRIZE_RISE_MAX 80.0f // more than this and the trophy leaves the top of the picture
global_variable float s_winnerTop; // usual top of the head, units of the classic model
global_variable char s_winnerName[40];

internal int Ren_Game_FloatOrder(const void *a, const void *b)
{
	const float x = *(const float *)a, y = *(const float *)b;
	return (x > y) - (x < y);
}

internal void Ren_Game_NoteWinner(const struct RenItem *item, const struct Instance *inst)
{
	const struct RenAssets *a;
	const char *dot = strchr(item->poseClip, '.');
	const size_t len = (dot != NULL) ? (size_t)(dot - item->poseClip) + 1 : 0;
	RenMat4 rest[REN_MAX_NODES];
	float above;
	if (item->kind != REN_ACTOR_CRASH_FOOT || inst->model->id != (s16)GAME_TRACKER->podium_modelIndex_First || len == 0 || strncmp(s_winnerName, item->poseClip, len) == 0)
	{
		return;
	}
	snprintf(s_winnerName, sizeof(s_winnerName), "%s", item->poseClip);
	s_winnerTop = 0.0f;
	a = &s_renSets[item->set];
	if (a->nHead < 0)
	{
		return;
	}
	Ren_Model_ComputeGlobals(&a->skeleton, a->skeleton.nodes, rest);
	above = fmaxf(a->standHeight - RenM4Pos(rest[a->nHead]).y, 0.0f);
	for (int c = 0; c < a->poses.clipCount; c++)
	{
		const struct RenPoseClip *clip = &a->poses.clips[c];
		float *y = (strncmp(clip->name, s_winnerName, len) == 0) ? (float *)malloc((size_t)clip->frames * sizeof(float)) : NULL;
		for (int k = 0; y != NULL && k < a->poses.keyCount; k++)
		{
			if (a->poses.node[k] == a->nHead)
			{
				for (int f = 0; f < clip->frames; f++)
				{
					y[f] = clip->keys[f * a->poses.keyCount + k].t.y;
				}
				qsort(y, (size_t)clip->frames, sizeof(float), Ren_Game_FloatOrder);
				s_winnerTop = fmaxf(s_winnerTop, y[clip->frames / 2] + above * clip->scale);
			}
		}
		free(y);
	}
}

internal void Ren_Game_PlacePrize(struct RenItem *item, const struct Instance *inst)
{
	const struct Prize *prize;
	const char *test = getenv("REN_PRIZE_BACK");
	const float back = (test != NULL) ? (float)atof(test) : REN_PRIZE_BACK;
	float base, rise, dx, dy, dz, k;
	if (inst->thread == NULL || inst->thread->funcThTick != CS_Podium_Prize_ThTick1 || item->screenSpace)
	{
		return;
	}
	prize = (const struct Prize *)inst->thread->object;
	base = (float)prize->posStart.y + item->classicMin[1] * item->world[1][1];
	// characters of the award scene are drawn at 2.5 times the size of their model
	rise = RenClamp((float)(prize->posStart.y - 0x1c0) + s_winnerTop * 2.5f - base, 0.0f, REN_PRIZE_RISE_MAX);
	item->world[1][3] += rise;
	dx = item->world[0][3] - item->camPos[0];
	dy = item->world[1][3] - item->camPos[1];
	dz = item->world[2][3] - item->camPos[2];
	k = 1.0f + back / fmaxf(sqrtf(dx * dx + dz * dz), 200.0f);
	if (getenv("REN_PRIZE_LOG") != NULL)
	{
		REN_LOG("prize %s top=%.0f base=%.0f height=%.0f rise=%.0f dist=%.0f k=%.2f\n", s_winnerName, s_winnerTop * 2.5f, base - (float)(prize->posStart.y - 0x1c0),
		        item->classicExtent[1] * item->world[1][1], rise, sqrtf(dx * dx + dz * dz), k);
	}
	item->world[0][3] = item->camPos[0] + dx * k;
	item->world[1][3] = item->camPos[1] + dy * k;
	item->world[2][3] = item->camPos[2] + dz * k;
	for (int row = 0; row < 3; row++)
	{
		for (int col = 0; col < 3; col++)
		{
			item->world[row][col] *= k;
		}
	}
}

// Things that always face the camera (warp orb, potions): the game replaces the turn of the instance by a basis built in
// view space (RenderBucket_BuildCustomMatrix); the same basis taken back to the world.
internal void Ren_Game_FaceCamera(struct RenItem *item, const struct Instance *inst, const struct InstDrawPerPlayer *idpp)
{
	const float x = (float)idpp->mvp.t[0], z = (float)idpp->mvp.t[2], len = sqrtf(x * x + z * z);
	const float size[3] = {Ren_Game_Fx(inst->scale.x), Ren_Game_Fx(inst->scale.y), Ren_Game_Fx(inst->scale.z)};
	float r[3][3], b[3][3] = {{0}};
	if (((idpp->instFlags & CUSTOM_MATRIX) == 0 && (idpp->mh->flags & 1) == 0) || len < 1.0f || item->screenSpace)
	{
		return;
	}
	for (int i = 0; i < 3; i++)
	{
		const float n = sqrtf(item->view[i][0] * item->view[i][0] + item->view[i][1] * item->view[i][1] + item->view[i][2] * item->view[i][2]);
		for (int k = 0; k < 3; k++)
		{
			r[i][k] = item->view[i][k] / fmaxf(n, 1e-6f);
		}
	}
	b[0][0] = z / len, b[0][2] = x / len;
	b[1][1] = -1.0f;
	b[2][0] = -x / len, b[2][2] = z / len;
	for (int pass = 0; pass < 2; pass++) // same handedness as the turn it replaces: a mirrored mesh would be lit from inside
	{
		const float(*m)[4] = item->world;
		float t[3][3], before, after;
		for (int row = 0; row < 3; row++)
		{
			for (int col = 0; col < 3; col++)
			{
				t[row][col] = r[0][row] * b[0][col] + r[1][row] * b[1][col] + r[2][row] * b[2][col];
			}
		}
		before = m[0][0] * (m[1][1] * m[2][2] - m[1][2] * m[2][1]) - m[0][1] * (m[1][0] * m[2][2] - m[1][2] * m[2][0]) + m[0][2] * (m[1][0] * m[2][1] - m[1][1] * m[2][0]);
		after = t[0][0] * (t[1][1] * t[2][2] - t[1][2] * t[2][1]) - t[0][1] * (t[1][0] * t[2][2] - t[1][2] * t[2][0]) + t[0][2] * (t[1][0] * t[2][1] - t[1][1] * t[2][0]);
		if (before * after >= 0.0f)
		{
			break;
		}
		b[0][0] = -b[0][0];
		b[2][0] = -b[2][0];
	}
	for (int row = 0; row < 3; row++)
	{
		for (int col = 0; col < 3; col++)
		{
			item->world[row][col] = (r[0][row] * b[0][col] + r[1][row] * b[1][col] + r[2][row] * b[2][col]) * size[col];
		}
	}
}

internal void Ren_Game_FillDriverState(struct RenItem *item, const struct Instance *inst, const struct Driver *driver)
{
	struct RenActorInput *in = &item->input;
	const struct GameTracker *gGT = GAME_TRACKER;

	memset(in, 0, sizeof(*in));
	in->frameSerial = s_renGameFrame;
	in->dtMs = (gGT != NULL) ? (float)gGT->elapsedTimeMS : 33.0f;
	in->paused = (gGT != NULL) && ((gGT->gameMode1 & PAUSE_ALL) != 0);
	in->animIndex = inst->animIndex;
	in->animFrame = inst->animFrame;
	in->hasDriver = driver != NULL;
	item->actorKey = item->set * 64 + ((driver != NULL) ? (int)driver->driverID : 8 + (int)(((u32)inst >> 4) & 0x1f));

	if (driver == NULL)
	{
		return;
	}

	in->wheelRotation = driver->wheelRotation; // +-64, left positive
	in->speed = driver->speed;
	in->speedApprox = driver->speedApprox;
	in->kartState = driver->kartState;
	in->actions = (u32)driver->actionsFlagSet;
	in->simpTurnState = driver->simpTurnState;
	in->multDrift = driver->multDrift;
	in->turnAngleCurr = driver->turnAngleCurr;
	in->reserves = driver->reserves;
	in->fireSpeed = driver->fireSpeed;
	in->baseSpeed = driver->baseSpeed;
	in->jumpHeightCurr = driver->jumpHeightCurr;
	in->velY = driver->velocity.y;
	in->isAI = (driver->actionsFlagSet & 0x00100000) != 0;
	in->driverRank = -1;
	if (gGT != NULL)
	{
		for (int i = 0; i < 8; i++)
		{
			if (gGT->driversInRaceOrder[i] == driver)
			{
				in->driverRank = i;
			}
		}
		in->raceEnded = (gGT->gameMode1 & END_OF_RACE) != 0;
		in->mainMenu = (gGT->gameMode1 & MAIN_MENU) != 0;
		in->startOfRace = (gGT->gameMode1 & START_OF_RACE) != 0;
		in->trafficLights = gGT->trafficLightsTimer;
	}
	in->extras = Ren_Extra_Flags(driver, in->paused ? 0.0f : in->dtMs);
}

int Ren_Game_ShouldSkipTires(struct Driver *driver, struct Instance *inst)
{
	(void)driver;

	if (!Ren_HdActive() || g_ren.debugNoSkip)
	{
		return 0;
	}

	{
		const struct RenModelRule *rule = (inst != NULL) ? Ren_Game_RuleFor(inst->model) : NULL;
		if (rule == NULL || rule->kind != REN_ACTOR_CRASH_KART)
		{
			return 0;
		}
		return Ren_Hd_SetUsable(rule->set, REN_ACTOR_CRASH_KART);
	}
}

// Vertices of one frame of a classic model, in stream order, model local units (+Y down like the game).
// Same decoding as RenderBucket_UncompressAnimationFrame. tris: vertex indices of the strips (optional).
#define REN_CAGE_MAX 1024
internal int Ren_Game_DecodeFrame(const struct ModelHeader *mh, const struct ModelFrame *mf, const u32 *delta, float out[][3], int max, u16 *tris, u32 *colors, int *triCount)
{
	const u32 *cmd = (const u32 *)(size_t)mh->ptrCommandList;
	const u32 *palette = mh->ptrColors;
	const u8 *data = (const u8 *)mf + mf->vertexOffset;
	const float s[3] = {(float)(u16)mh->scale.x / 4096.0f, (float)(u16)mh->scale.y / 4096.0f, (float)(u16)mh->scale.z / 4096.0f};
	const int px = ((mf->pos.x & 0x7fff) ^ 0x4000) - 0x4000;
	int acc[3] = {0, 0, 0}, bit = 0, n = 0, strip = 0, nt = 0;
	int slot[256], t[4] = {0, 0, 0, 0};
	u32 c[4] = {0, 0, 0, 0};

	if (cmd == NULL)
	{
		return 0;
	}
	memset(slot, 0, sizeof(slot));
	for (cmd++; *cmd != 0xffffffffu; cmd++)
	{
		const u32 command = *cmd;
		const int stack = (int)((command >> 16) & 0xff);
		if ((command >> 16) == 0)
		{
			continue;
		}
		if ((command & 0x04000000u) == 0)
		{
			int v[3];
			if (n >= max)
			{
				break;
			}
			if (delta != NULL)
			{
				const u32 d = delta[n];
				const int bits[3] = {(int)((d >> 6) & 7), (int)((d >> 3) & 7), (int)(d & 7)};
				const int base[3] = {((s32)d >> 25) * 2, (s32)(d << 7) >> 24, (s32)(d << 15) >> 24};
				for (int k = 0; k < 3; k++)
				{
					const int value = RenderBucket_GetSignedBits(data, &bit, bits[k] + 1);
					acc[k] = (s8)((bits[k] == 7) ? value : acc[k] + value + base[k]);
				}
				v[0] = (u8)acc[0];
				v[1] = (u8)acc[2];
				v[2] = (u8)acc[1];
			}
			else
			{
				const RenderBucketCompVertex *cv = (const RenderBucketCompVertex *)data;
				v[0] = (u8)cv[n].x;
				v[1] = (u8)cv[n].y;
				v[2] = (u8)cv[n].z;
			}
			// the byte named y is the depth and z the height (see RenderBucket_PackModelVertexXY)
			out[n][0] = (float)(v[0] + px) * s[0];
			out[n][1] = (float)(v[2] + mf->pos.y) * s[1];
			out[n][2] = (float)(v[1] + mf->pos.z) * s[2];
			slot[stack] = n++;
		}
		t[0] = t[1], t[1] = t[2], t[2] = t[3], t[3] = slot[stack];
		c[0] = c[1], c[1] = c[2], c[2] = c[3], c[3] = (palette != NULL) ? palette[(command >> 9) & 0x7f] : 0;
		if ((command & 0x80000000u) != 0)
		{
			strip = 0;
		}
		if (strip > 2 && (command & 0x40000000u) != 0)
		{
			t[1] = t[0];
			c[1] = c[0];
		}
		if (strip >= 2 && tris != NULL && nt < REN_CAGE_MAX * 4)
		{
			for (int k = 0; k < 3; k++)
			{
				tris[nt * 3 + k] = (u16)t[1 + k];
				colors[nt * 3 + k] = c[1 + k];
			}
			nt++;
		}
		strip++;
	}
	if (triCount != NULL)
	{
		*triCount = nt;
	}
	return n;
}

// REN_CAGEDUMP=<folder>: writes every animation frame of the models seen, as text (tools/cenario/gaiola.py reads it).
internal void Ren_Game_DumpCage(const struct Instance *inst, const struct InstDrawPerPlayer *idpp)
{
	local_persist char done[256][MODEL_NAME_BYTE_COUNT + 1];
	local_persist int doneCount;
	static float v[REN_CAGE_MAX][3];
	static u16 tris[REN_CAGE_MAX * 12];
	static u32 colors[REN_CAGE_MAX * 12];
	const char *dir = getenv("REN_CAGEDUMP");
	const struct ModelHeader *mh = idpp->mh;
	char name[MODEL_NAME_BYTE_COUNT + 1], path[700];
	int nt = 0, anims;
	FILE *f;
	if (dir == NULL || mh == NULL || inst->model == NULL)
	{
		return;
	}
	memcpy(name, inst->model->name, MODEL_NAME_BYTE_COUNT);
	name[MODEL_NAME_BYTE_COUNT] = '\0';
	if (inst->model->id == NDI_BOX_BOX_02_BOTTOM) // two parts of the crate share one cut name
	{
		name[MODEL_NAME_BYTE_COUNT - 1] = 'b';
	}
	for (int i = 0; i < doneCount; i++)
	{
		if (strcmp(done[i], name) == 0)
		{
			return;
		}
	}
	if (doneCount >= 256)
	{
		return;
	}
	memcpy(done[doneCount++], name, sizeof(name));
	for (char *p = name; *p != '\0'; p++)
	{
		*p = (char)((*p == '/' || *p == ' ') ? '_' : *p);
	}
	snprintf(path, sizeof(path), "%s/%s.txt", dir, name);
	f = fopen(path, "w");
	if (f == NULL)
	{
		return;
	}
	anims = (mh->ptrAnimations != NULL) ? (int)mh->numAnimations : 0;
	for (int a = -1; a < anims; a++)
	{
		const struct ModelAnim *an = (a >= 0) ? mh->ptrAnimations[a] : NULL;
		const int frames = (an != NULL) ? (((s16)an->numFrames < 0) ? ((an->numFrames & 0x7fff) + 1) / 2 : an->numFrames) : 1;
		if ((a < 0) != (anims == 0) || (a >= 0 && an == NULL))
		{
			continue;
		}
		for (int k = 0; k < frames; k++)
		{
			const struct ModelFrame *mf = (an != NULL) ? (const struct ModelFrame *)((const u8 *)(an + 1) + k * an->frameSize) : mh->ptrFrameData;
			const u32 *delta = (an != NULL) ? an->ptrDeltaArray : (const u32 *)(size_t)mh->ptrDeltaArray;
			const int n = Ren_Game_DecodeFrame(mh, mf, delta, v, REN_CAGE_MAX, tris, colors, &nt);
			if (k == 0 && a <= 0)
			{
				fprintf(f, "tris %d\n", nt);
				for (int i = 0; i < nt; i++)
				{
					fprintf(f, "%u %u %u %06x %06x %06x\n", tris[i * 3], tris[i * 3 + 1], tris[i * 3 + 2], colors[i * 3] & 0xffffff, colors[i * 3 + 1] & 0xffffff, colors[i * 3 + 2] & 0xffffff);
				}
			}
			fprintf(f, "frame %d %d %d\n", a, k, n);
			for (int i = 0; i < n; i++)
			{
				fprintf(f, "%.2f %.2f %.2f\n", v[i][0], v[i][1], v[i][2]);
			}
		}
	}
	fclose(f);
}

// Which classic animation and frame this instance shows (the HD body takes the same one, ren_pose.c).
internal void Ren_Game_FillPose(struct RenItem *item, const struct Instance *inst, const struct InstDrawPerPlayer *idpp)
{
	const struct ModelHeader *mh = idpp->mh;
	char model[MODEL_NAME_BYTE_COUNT + 1];
	int i;

	item->poseClip[0] = '\0';
	item->poseAt = 0.0f;
	if (item->kind != REN_ACTOR_CRASH_KART && item->kind != REN_ACTOR_CRASH_FOOT)
	{
		return;
	}
	if (item->kind == REN_ACTOR_CRASH_KART)
	{
		strcpy(item->poseClip, "race.0"); // menus and one-frame models: hands on the wheel, straight ahead
		item->poseAt = 0.5f;
		if (strncmp(inst->model->name, "ndi_box_", 8) == 0 || Ren_Rider_BossName(inst->model->name)) // driver on a classic body (Ren_Rider_Pose)
		{
			return;
		}
	}
	for (i = 0; i < MODEL_NAME_BYTE_COUNT && inst->model->name[i] != '\0'; i++)
	{
		model[i] = (char)tolower((unsigned char)inst->model->name[i]);
	}
	model[i] = '\0';
	for (int n = 0; mh->ptrAnimations != NULL && n < (int)mh->numAnimations; n++)
	{
		const struct ModelAnim *an = mh->ptrAnimations[n];
		const int frames = (an == NULL) ? 0 : ((s16)an->numFrames < 0) ? ((an->numFrames & 0x7fff) + 1) / 2 : an->numFrames;
		const u8 *first = (const u8 *)(an + 1);
		const u8 *shown = (const u8 *)idpp->ptrCurrFrame;
		if (frames <= 0 || an->frameSize <= 0 || shown < first || shown >= first + frames * an->frameSize)
		{
			continue;
		}
		if (item->kind == REN_ACTOR_CRASH_KART)
		{
			snprintf(item->poseClip, sizeof(item->poseClip), "race.%d", n);
		}
		else
		{
			snprintf(item->poseClip, sizeof(item->poseClip), "%s.%d.%d", model, (int)(mh - inst->model->headers), n);
		}
		item->poseAt = (frames > 1) ? ((float)((shown - first) / an->frameSize) + ((idpp->ptrNextFrame != NULL) ? 0.5f : 0.0f)) / (float)(frames - 1) : 0.0f;
		if (frames == 1 && item->kind == REN_ACTOR_CRASH_FOOT) // the penguin's spin: one blurred mesh
		{
			item->poseAt = (float)(item->input.frameSerial % 10) * 0.1f;
		}
		break;
	}
}

int Ren_Game_TryReplaceInstance(struct Instance *inst, struct InstDrawPerPlayer *idpp, int playerIndex)
{

	struct RenItem *item;
	struct Driver *driver;
	const struct RenModelRule *rule;
	int kind;
	int set;
	int rider = -1, surf = -1, keepClassic = 0;
	int index;
	u32 *slot;
	u32 *packet;

	(void)playerIndex;
	Ren_Game_DumpCage(inst, idpp);

	if (g_ren.logModels)
	{
		Ren_Game_LogModel(inst, idpp);
	}

	if (!Ren_HdActive())
	{
		return 0;
	}

	if (Ren_Hud_HidesModel(inst) || Ren_Ui_StageHides(inst->model->name))
	{
		return 1;
	}

	rule = Ren_Game_RuleFor(inst->model);
	kind = (rule != NULL) ? rule->kind : REN_ACTOR_NONE;
	set = (rule != NULL) ? rule->set : 0;
	if (kind == REN_ACTOR_NONE && inst->thread != NULL && inst->thread->modelIndex == STATIC_TURBO_EFFECT && inst->thread->funcThDestroy == VehTurbo_ThDestroy)
	{
		const struct Turbo *tb = (const struct Turbo *)inst->thread->object;
		if (tb != NULL && tb->driver != NULL && tb->driver->instSelf != NULL)
		{
			const struct RenModelRule *kr = Ren_Game_RuleFor(tb->driver->instSelf->model);
			if (kr != NULL && kr->kind == REN_ACTOR_CRASH_KART && Ren_Hd_SetUsable(kr->set, REN_ACTOR_CRASH_KART))
			{
				kind = REN_ACTOR_FLAME;
				set = kr->set;
			}
		}
	}
	if (kind == REN_ACTOR_NONE && g_ren.hdEnvironment && inst->model != NULL)
	{
		// original HD props in place of game objects (classic mode keeps the originals)
		for (size_t i = 0; i < sizeof(s_renPropRules) / sizeof(s_renPropRules[0]); i++)
		{
			if (Ren_Game_NameEquals(inst->model->name, s_renPropRules[i].model))
			{
				const int prop = Ren_Scene_ActorProp(s_renPropRules[i].prop);
				if (prop >= 0)
				{
					kind = REN_ACTOR_PROP;
					set = prop;
				}
				break;
			}
		}
	}
	if (kind == REN_ACTOR_NONE && g_ren.hdCharacters && inst->model != NULL && idpp->mh != NULL && idpp->ptrCurrFrame != NULL)
	{
		rider = Ren_Rider_Find(inst->model);
		if (rider >= 0)
		{
			kind = REN_ACTOR_CRASH_KART;
			set = Ren_Rider_Set(rider);
		}
	}
	if (kind == REN_ACTOR_NONE && g_ren.hdCharacters && inst->model != NULL)
	{
		const int actor = Ren_Cage_Find(inst->model);
		surf = (idpp->mh != NULL && idpp->ptrCurrFrame != NULL) ? Ren_Surf_Find(inst->model) : -1;
		if (surf >= 0)
		{
			kind = REN_ACTOR_CAGE;
		}
		else if (actor >= 0)
		{
			kind = REN_ACTOR_CAGE;
			set = actor;
		}
	}
	if (g_ren.debugBoxes && kind == REN_ACTOR_NONE && Ren_Game_DriverOfInstance(inst) != NULL)
	{
		kind = REN_ACTOR_DEBUG_BOX;
	}

	if (kind == REN_ACTOR_NONE)
	{
		return 0;
	}

	if (kind != REN_ACTOR_DEBUG_BOX && kind != REN_ACTOR_PROP && kind != REN_ACTOR_CAGE && kind != REN_ACTOR_FLAME && !Ren_Hd_SetUsable(set, kind) && !g_ren.debugBoxes)
	{
		// Missing / corrupt HD asset: keep the classic representation.
		return 0;
	}

	if ((kind == REN_ACTOR_PROP || kind == REN_ACTOR_CAGE) && getenv("REN_PROP_DEBUG") && strstr(inst->model->name, getenv("REN_PROP_DEBUG")) != NULL)
	{
		local_persist int n;
		if (n++ < 400)
		{
			REN_LOG("prop '%.16s': skipOt=%d otRange=%p pb=%p mh=%p frame=%p depth=%d..%d at %d %d %d\n", inst->model->name, (idpp->instFlags & RB_INSTANCE_SKIP_OT_RANGE) != 0,
			        (void *)(size_t)idpp->otRangeNormal, (void *)idpp->pushBuffer, (void *)idpp->mh, (void *)idpp->ptrCurrFrame, idpp->depthOffset[0], idpp->depthOffset[1], (int)inst->matrix.t[0], (int)inst->matrix.t[1], (int)inst->matrix.t[2]);
		}
	}
	// Cases the HD path does not reproduce yet stay classic (never invisible).
	if ((idpp->instFlags & RB_INSTANCE_SKIP_OT_RANGE) != 0 && kind != REN_ACTOR_CAGE && rider < 0)
	{
		return 0;
	}

	if (idpp->otRangeNormal == 0 || idpp->pushBuffer == NULL || idpp->mh == NULL || idpp->ptrCurrFrame == NULL)
	{
		return 0;
	}

	if ((idpp->depthOffset[1] - idpp->depthOffset[0]) < 2)
	{
		return 0;
	}

	if (kind == REN_ACTOR_CAGE)
	{
		if (surf >= 0)
		{
			const int shown = Ren_Surf_Submit(surf, idpp);
			if (shown == 0 || shown == 3)
			{
				return shown == 3;
			}
			keepClassic = shown == 2;
			set = 512 + surf; // REN_CAGE_POSES + actor
		}
		else
		{
			const int actor = set;
			set = Ren_Cage_Submit(actor, inst->model, idpp);
			keepClassic = set >= 0 && Ren_Cage_KeepsClassic(actor, inst->model, idpp);
		}
		if (set < 0)
		{
			return 0;
		}
	}

	if (rider >= 0 && Ren_Rider_IsHead(rider)) // nothing to draw: the head of the HD driver on the body turns with it
	{
		local_persist struct RenItem look;
		look.set = set;
		Ren_Game_FillTransform(&look, inst, idpp);
		return Ren_Rider_Pose(rider, idpp, &look);
	}

	item = Ren_Hd_AllocItem(&index);
	if (item == NULL)
	{
		return 0;
	}

	driver = Ren_Game_DriverOfInstance(inst);
	item->kind = kind;
	item->set = set;
	item->instFlags = idpp->instFlags;
	item->colorRGBA = inst->colorRGBA;
	item->alphaScale = idpp->alphaScale;
	item->classicLod = idpp->lodIndex;
	item->viewDepth = (float)idpp->mvp.t[2];
	item->isGhost = (inst->thread != NULL) && (inst->thread->modelIndex == DYNAMIC_GHOST);
	item->transparent = (idpp->instFlags & (DRAW_TRANSPARENT | GHOST_DRAW_TRANSPARENT)) != 0;
	item->inMud = 0;
	item->levelID = (GAME_TRACKER != NULL) ? GAME_TRACKER->levelID : -1;
	item->envLight[0] = item->envLight[1] = item->envLight[2] = 1.0f;
	if (driver != NULL && driver->underDriver != NULL && GAME_TRACKER != NULL && GAME_TRACKER->level1 != NULL && GAME_TRACKER->level1->ptr_mesh_info != NULL)
	{
		const struct mesh_info *mi = GAME_TRACKER->level1->ptr_mesh_info;
		const struct QuadBlock *qb = driver->underDriver;
		if (mi->ptrVertexArray != NULL && mi->numVertex > 0)
		{
			float rgb[3] = {0.0f, 0.0f, 0.0f};
			int cnt = 0;
			for (int k = 0; k < 4; k++)
			{
				const u16 vi = qb->index[k];
				if ((int)vi < mi->numVertex)
				{
					const struct LevVertex *lv = &mi->ptrVertexArray[vi];
					rgb[0] += (float)lv->color_hi[0];
					rgb[1] += (float)lv->color_hi[1];
					rgb[2] += (float)lv->color_hi[2];
					cnt++;
				}
			}
			if (cnt > 0)
			{
				for (int c = 0; c < 3; c++)
				{
					// PS1 neutral vertex lighting is 128; clamp gently so tunnels darken and lava/sewer/lab tints read clearly.
					item->envLight[c] = RenClamp((rgb[c] / (float)cnt) / 128.0f, 0.42f, 1.38f);
				}
			}
		}
	}
	item->footClip = (rule != NULL) ? rule->footClip : 0;
	item->fitSize = (rule != NULL) ? rule->fitSize : 0.0f;
	Ren_Game_FillTransform(item, inst, idpp);
	if (kind == REN_ACTOR_FLAME)
	{
		const struct Turbo *tb = (const struct Turbo *)inst->thread->object;
		const struct Driver *td = (tb != NULL) ? tb->driver : NULL;
		const struct Instance *kart = (td != NULL) ? td->instSelf : NULL;
		int dx = 0, dy = 0, dz = 0;
		if (Ren_Game_InstanceDrawOffset(inst, &dx, &dy, &dz))
		{
			item->world[0][3] += (float)dx;
			item->world[1][3] += (float)dy;
			item->world[2][3] += (float)dz;
		}
		if (kart != NULL)
		{
			for (int row = 0; row < 3; row++)
			{
				for (int col = 0; col < 3; col++)
				{
					item->world[row][col] = Ren_Game_Fx(kart->matrix.m[row][col]);
				}
			}
		}
		item->fitSize = fmaxf(Ren_Game_Fx(inst->scale.z), 0.55f);
		memset(&item->input, 0, sizeof(item->input));
		if (td != NULL)
		{
			item->input.fireSpeed = td->fireSpeed;
			item->input.reserves = td->reserves;
		}
	}
	// Visual-only clamp in mud (Tiny Arena): keep the chassis visible above the mud depth buffer
	// instead of sinking completely under it and leaving only the driver and spoiler.
	if (kind == REN_ACTOR_CRASH_KART && (inst->flags & SPLIT_LINE) != 0 &&
	    ((GAME_TRACKER != NULL && GAME_TRACKER->levelID == TINY_ARENA) || (driver != NULL && driver->underDriver != NULL && driver->underDriver->terrain_type == TERRAIN_MUD)))
	{
		const float mudY = (float)inst->vertSplit;
		if (item->world[1][3] < mudY)
		{
			item->inMud = 1;
			if (item->world[1][3] < mudY - 14.0f)
			{
				item->world[1][3] = mudY - 14.0f;
			}
		}
	}
	item->link = (u32)idpp;
	if (kind == REN_ACTOR_CAGE && surf < 0)
	{
		Ren_Game_FaceCamera(item, inst, idpp);
		Ren_Game_PlacePrize(item, inst);
	}
	Ren_Game_FillDriverState(item, inst, driver);
	Ren_Game_FillPose(item, inst, idpp);
	Ren_Game_NoteWinner(item, inst);
	if (surf >= 0)
	{
		Ren_Cage_NoteMouth(set, item);
	}
	item->stage = 0;
	item->riderPosed = 0;
	if (rider >= 0 && !Ren_Rider_Pose(rider, idpp, item))
	{
		return 0;
	}
	Ren_Select_PatchItem(item, inst);
	if (item->isGhost && g_ren.logModels)
	{
		local_persist int loggedGhost;
		if (!loggedGhost)
		{
			loggedGhost = 1;
			REN_LOG("ghost instance: model='%.16s' flags=%08x instFlags=%08x alphaScale=%d frame=%u\n", inst->model->name, inst->flags, idpp->instFlags, idpp->alphaScale,
			        s_renGameFrame);
		}
	}

	// Link the marker into the instance's private OT range (slot 1: slot 0 can
	// be rewritten by PUSHBUFFER_EXISTS consumers).
	packet = Ren_Hd_MarkerPacket(index);
	slot = (u32 *)(u32)(idpp->otRangeNormal + (idpp->depthOffset[0] + 1) * 4);
	packet[1] = 0xB3000000u | ((u32)index & 0xFFFFFFu);
	packet[2] = 0;
	setlen(packet, 2);
	addPrim(slot, packet);

	if (keepClassic || g_ren.debugNoSkip || kind == REN_ACTOR_DEBUG_BOX || (kind != REN_ACTOR_PROP && kind != REN_ACTOR_CAGE && !Ren_Hd_SetUsable(set, kind)))
	{
		return 0;
	}

	return 1;
}

// ---------------------------------------------------------------------------
// Exhaust smoke follows the HD kart.
// The game emits the smoke from the classic model's pipe positions. The particle
// itself is left untouched (simulation state identical in both modes); only a
// draw-time offset is recorded here, moving the sprite to the HD pipe mouth.
// ---------------------------------------------------------------------------
#define REN_PARTICLE_TAGS 1024
struct RenParticleTag
{
	const struct Particle *p;
	s32 d[3]; // draw offset, particle draw units (world units * 4)
	s16 set;
};
global_variable struct RenParticleTag s_renParticleTags[REN_PARTICLE_TAGS];

internal struct RenParticleTag *Ren_Game_ParticleSlot(const struct Particle *p)
{
	return &s_renParticleTags[((uintptr_t)p / sizeof(struct Particle)) % REN_PARTICLE_TAGS];
}

void Ren_Game_ParticleCreated(struct Particle *p)
{
	struct RenParticleTag *t = Ren_Game_ParticleSlot(p);
	if (t->p == p)
	{
		t->p = NULL;
	}
}

void Ren_Game_ExhaustEmitted(struct Particle *p, struct Instance *inst, int posX, int posY, int posZ)
{
	const struct RenModelRule *rule;
	struct RenParticleTag *t;
	float local[3], hd[3], r[3][3];
	int side;

	if (p == NULL || inst == NULL)
	{
		return;
	}
	rule = Ren_Game_RuleFor(inst->model);
	if (rule == NULL || rule->kind != REN_ACTOR_CRASH_KART)
	{
		return;
	}
	for (int row = 0; row < 3; row++)
	{
		for (int col = 0; col < 3; col++)
		{
			r[row][col] = Ren_Game_Fx(inst->matrix.m[row][col]);
		}
	}
	// classic pipe in kart axes (world units): R^T * pos
	local[0] = (r[0][0] * (float)posX + r[1][0] * (float)posY + r[2][0] * (float)posZ) / 256.0f;
	side = (local[0] >= 0.0f) ? 0 : 1;
	if (!Ren_Hd_ExhaustClassicLocal(rule->set, side, hd))
	{
		return;
	}
	// Start the smoke puff slightly behind the pipe mouth so the billboard does not wash out the rear chassis.
	hd[2] -= 18.0f;
	hd[0] *= Ren_Game_Fx(inst->scale.x);
	hd[1] *= Ren_Game_Fx(inst->scale.y);
	hd[2] *= Ren_Game_Fx(inst->scale.z);
	t = Ren_Game_ParticleSlot(p);
	t->p = p;
	t->set = (s16)rule->set;
	t->d[0] = (s32)lroundf((r[0][0] * hd[0] + r[0][1] * hd[1] + r[0][2] * hd[2]) * 4.0f - (float)posX / 64.0f);
	t->d[1] = (s32)lroundf((r[1][0] * hd[0] + r[1][1] * hd[1] + r[1][2] * hd[2]) * 4.0f - (float)posY / 64.0f);
	t->d[2] = (s32)lroundf((r[2][0] * hd[0] + r[2][1] * hd[1] + r[2][2] * hd[2]) * 4.0f - (float)posZ / 64.0f);
}

int Ren_Game_ParticleDrawOffset(const struct Particle *p, int *dx, int *dy, int *dz)
{
	const struct RenParticleTag *t = Ren_Game_ParticleSlot(p);
	if (t->p != p || !Ren_HdActive() || !Ren_Hd_SetUsable(t->set, REN_ACTOR_CRASH_KART))
	{
		return 0;
	}
	*dx = t->d[0];
	*dy = t->d[1];
	*dz = t->d[2];
	return 1;
}

// Turbo fire: the game places the two flame instances on the classic pipes.
// World-unit shift that moves a flame to the HD kart's pipe mouth (draw only).
int Ren_Game_InstanceDrawOffset(struct Instance *inst, int *dx, int *dy, int *dz)
{
	const struct RenModelRule *rule;
	const struct Turbo *turbo;
	const struct Instance *kart;
	float r[3][3], rel[3], local[3], hd[3], d[3];
	int side;

	if (inst == NULL || inst->thread == NULL || inst->thread->modelIndex != STATIC_TURBO_EFFECT || !Ren_HdActive())
	{
		return 0;
	}
	// only genuine turbo threads (other threads can carry the same model index)
	if (inst->thread->funcThDestroy != VehTurbo_ThDestroy)
	{
		return 0;
	}
	turbo = (const struct Turbo *)inst->thread->object;
	if (turbo == NULL || turbo->driver == NULL)
	{
		return 0;
	}
	kart = NULL;
	for (int i = 0; i < 8; i++)
	{
		if (GAME_TRACKER->drivers[i] == turbo->driver)
		{
			kart = turbo->driver->instSelf;
		}
	}
	if (kart == NULL)
	{
		return 0;
	}
	rule = Ren_Game_RuleFor(kart->model);
	if (rule == NULL || rule->kind != REN_ACTOR_CRASH_KART || !Ren_Hd_SetUsable(rule->set, REN_ACTOR_CRASH_KART))
	{
		return 0;
	}
	for (int row = 0; row < 3; row++)
	{
		rel[row] = (float)(inst->matrix.t[row] - kart->matrix.t[row]);
		for (int col = 0; col < 3; col++)
		{
			r[row][col] = Ren_Game_Fx(kart->matrix.m[row][col]);
		}
	}
	for (int col = 0; col < 3; col++)
	{
		local[col] = r[0][col] * rel[0] + r[1][col] * rel[1] + r[2][col] * rel[2]; // classic flame, kart axes, world units
	}
	side = (local[0] >= 0.0f) ? 0 : 1;
	if (!Ren_Hd_ExhaustClassicLocal(rule->set, side, hd))
	{
		return 0;
	}
	d[0] = hd[0] * Ren_Game_Fx(kart->scale.x) - local[0];
	d[1] = hd[1] * Ren_Game_Fx(kart->scale.y) - local[1];
	d[2] = hd[2] * Ren_Game_Fx(kart->scale.z) - local[2];
	*dx = (int)lroundf(r[0][0] * d[0] + r[0][1] * d[1] + r[0][2] * d[2]);
	*dy = (int)lroundf(r[1][0] * d[0] + r[1][1] * d[1] + r[1][2] * d[2]);
	*dz = (int)lroundf(r[2][0] * d[0] + r[2][1] * d[1] + r[2][2] * d[2]);
	return 1;
}

float g_renEnvTime, g_renEnvYaw;
struct RenLook g_renLook = {{0.80f, 0.72f, 0.90f, 0.60f}, 1500.0f, 12000.0f, 1.0f, 1.0f, {0.22f, 0.18f, 0.16f, 0.18f, 0.85f, 0.5f, 1.0f, 0.015f}, {1.0f, 1.0f, 1.0f}, 0.55f};

// Haze per track (level ids of the retail game). Indoor tracks get little haze in a dark tone,
// open ones a tint taken from their sky; the space station has none.
struct RenLevelFog
{
	float r, g, b, a, start, end;
	float grass, sand, rock;
};
internal const struct RenLevelFog s_renLevelFog[30] = {
    {0.94f, 0.80f, 0.64f, 0.42f, 2400.0f, 15000.0f, 1.00f, 1.00f, 1.00f}, // 0 Dingo Canyon
    {0.26f, 0.24f, 0.34f, 0.34f, 2200.0f, 12000.0f, 0.30f, 0.60f, 1.00f}, // 1 Dragon Mines
    {0.78f, 0.88f, 0.98f, 0.40f, 2600.0f, 14000.0f, 0.30f, 1.00f, 1.00f}, // 2 Blizzard Bluff
    {0.74f, 0.84f, 0.96f, 0.55f, 1800.0f, 13000.0f, 1.00f, 1.00f, 1.00f}, // 3 Crash Cove
    {0.72f, 0.82f, 0.68f, 0.42f, 2000.0f, 13500.0f, 1.00f, 0.80f, 1.00f}, // 4 Tiger Temple
    {0.84f, 0.86f, 0.72f, 0.36f, 2600.0f, 16000.0f, 1.00f, 1.00f, 1.00f}, // 5 Papu's Pyramid
    {0.14f, 0.42f, 0.50f, 0.38f, 2200.0f, 12000.0f, 0.00f, 0.35f, 0.60f}, // 6 Roo's Tubes
    {0.94f, 0.74f, 0.62f, 0.48f, 2800.0f, 19000.0f, 0.60f, 0.80f, 0.80f}, // 7 Hot Air Skyway
    {0.18f, 0.30f, 0.20f, 0.36f, 2200.0f, 12000.0f, 0.00f, 0.35f, 0.60f}, // 8 Sewer Speedway
    {0.34f, 0.20f, 0.14f, 0.34f, 2200.0f, 12500.0f, 0.40f, 0.60f, 1.00f}, // 9 Mystery Caves
    {0.14f, 0.46f, 0.36f, 0.46f, 2200.0f, 13500.0f, 0.00f, 0.35f, 0.60f}, // 10 Cortex Castle (emerald-mist dramatic atmosphere)
    {0.16f, 0.36f, 0.26f, 0.32f, 2200.0f, 12500.0f, 0.00f, 0.35f, 0.60f}, // 11 N. Gin Labs
    {0.76f, 0.88f, 0.98f, 0.40f, 2600.0f, 14500.0f, 0.30f, 1.00f, 1.00f}, // 12 Polar Pass
    {0.08f, 0.06f, 0.16f, 0.14f, 6000.0f, 22000.0f, 0.00f, 0.35f, 0.60f}, // 13 Oxide Station
    {0.70f, 0.88f, 0.98f, 0.42f, 2400.0f, 15000.0f, 1.00f, 0.60f, 0.70f}, // 14 Coco Park
    {0.88f, 0.78f, 0.66f, 0.32f, 2600.0f, 15000.0f, 1.00f, 1.00f, 1.00f}, // 15 Tiny Arena
    {0.76f, 0.84f, 0.96f, 0.36f, 2600.0f, 15000.0f, 0.00f, 0.35f, 0.60f}, // 16 Slide Coliseum
    {0.76f, 0.86f, 0.98f, 0.38f, 2600.0f, 15500.0f, 0.00f, 0.35f, 0.60f}, // 17 Turbo Track
    {0.22f, 0.24f, 0.38f, 0.34f, 2400.0f, 14000.0f, 0.00f, 0.35f, 0.60f}, // 18 Nitro Court
    {0.72f, 0.80f, 0.66f, 0.36f, 2400.0f, 14000.0f, 1.00f, 0.80f, 1.00f}, // 19 Rampage Ruins
    {0.74f, 0.82f, 0.94f, 0.34f, 2600.0f, 15000.0f, 0.50f, 0.50f, 0.60f}, // 20 Parking Lot
    {0.68f, 0.82f, 0.92f, 0.38f, 2400.0f, 14500.0f, 1.00f, 1.00f, 1.00f}, // 21 Skull Rock
    {0.74f, 0.86f, 0.96f, 0.36f, 2400.0f, 14500.0f, 1.00f, 0.60f, 0.70f}, // 22 The North Bowl
    {0.92f, 0.78f, 0.64f, 0.38f, 2400.0f, 14500.0f, 1.00f, 1.00f, 1.00f}, // 23 Rocky Road
    {0.18f, 0.32f, 0.26f, 0.30f, 2200.0f, 12500.0f, 0.00f, 0.35f, 0.60f}, // 24 Lab Basement
    {0.64f, 0.84f, 0.96f, 0.44f, 3200.0f, 22000.0f, 1.00f, 0.80f, 1.00f}, // 25 Gem Stone Valley
    {0.62f, 0.86f, 0.98f, 0.46f, 3200.0f, 24000.0f, 1.00f, 1.00f, 1.00f}, // 26 N. Sanity Beach
    {0.68f, 0.78f, 0.58f, 0.46f, 3200.0f, 22000.0f, 1.00f, 0.80f, 1.00f}, // 27 The Lost Ruins
    {0.76f, 0.88f, 0.98f, 0.48f, 3200.0f, 23000.0f, 0.30f, 1.00f, 1.00f}, // 28 Glacier Park
    {0.34f, 0.28f, 0.46f, 0.46f, 3200.0f, 22000.0f, 0.00f, 0.35f, 0.60f}, // 29 Citadel City
};

// tools/menu/videos_pistas.py: REN_RECORD_LEVEL=N turns the title's demo mode into the shoot of one track
int Ren_Game_RecordLevel(void)
{
	local_persist int level = -2;
	if (level == -2)
	{
		const char *text = getenv("REN_RECORD_LEVEL");
		level = (text != NULL) ? atoi(text) : -1;
	}
	return level;
}

int Ren_Game_SkipPodiumForBoss(void)
{
	return s_renBossTest >= 0 && cs_podiumCameraFrame > 10;
}

internal void Ren_Look_ApplyEnv(void)
{
	{
		// test hook: REN_LOOK="fogStart=2000,fogEnd=9000,..." overrides the look values
		if (getenv("REN_LOOK") != NULL)
		{
			char buf[1024];
			char *tok;
			snprintf(buf, sizeof(buf), "%s", getenv("REN_LOOK"));
			for (tok = strtok(buf, ","); tok != NULL; tok = strtok(NULL, ","))
			{
				char key[32];
				float v;
				if (sscanf(tok, "%31[^=]=%f", key, &v) != 2)
				{
					continue;
				}
				local_persist const char *const names[] = {"fogR", "fogG", "fogB", "fogA", "fogStart", "fogEnd", "detail", "kartDark", "glow", "contrast", "vibrance",
				                                           "vignette", "sharpen", "warmth", "exposure", "black"};
				for (int k = 0; k < 16; k++)
				{
					if (strcmp(key, names[k]) == 0)
					{
						((float *)&g_renLook)[k] = v;
					}
				}
			}
		}
	}
}

internal void Ren_Look_ForLevel(int level)
{
	local_persist int lastLevel = -1000;
	if (level == lastLevel)
	{
		return;
	}
	lastLevel = level;
	if (level >= 0 && level < 30)
	{
		const struct RenLevelFog *f = &s_renLevelFog[level];
		g_renLook.fog[0] = f->r;
		g_renLook.fog[1] = f->g;
		g_renLook.fog[2] = f->b;
		g_renLook.fog[3] = f->a;
		g_renLook.fogStart = f->start;
		g_renLook.fogEnd = f->end;
		g_renLook.mat[0] = f->grass;
		g_renLook.mat[1] = f->sand;
		g_renLook.mat[2] = f->rock;
	}
	else
	{
		g_renLook.mat[0] = g_renLook.mat[1] = g_renLook.mat[2] = 1.0f;
	}
	Ren_Look_ApplyEnv();
}

// One texture of the track, decoded from VRAM: RGBA, corners 0 1 / 2 3 = the layout's uv corners.
// Near the camera the game swaps many of them for a set of detailed pieces; how many pieces (4x4, 4x2,
// 4x1, 2x2...) depends on the drawing list, so the 16 candidates are written and the tool that builds
// the track finds the arrangement that matches the plain texture.
// lvlNN_tiles.bin: u32 id, flags (1 = has pieces, 2 = semi-transparent, 4 = animated), image, [16 images]
//   image: u32 w, h, RGBA (a: 0 / 128 stp / 255)
#define REN_TILE_MAX 2048
internal void Ren_Tile_Blit(const struct TextureLayout *t, u8 *out, int stride, int w, int h)
{
	const int page = t->tpage & 0x1f, fmt = (t->tpage >> 7) & 3;
	for (int y = 0; y < h; y++)
	{
		for (int x = 0; x < w; x++)
		{
			const float a = (w > 1) ? (float)x / (float)(w - 1) : 0.0f, b = (h > 1) ? (float)y / (float)(h - 1) : 0.0f;
			const float u = (t->u0 * (1 - a) + t->u1 * a) * (1 - b) + (t->u2 * (1 - a) + t->u3 * a) * b;
			const float v = (t->v0 * (1 - a) + t->v1 * a) * (1 - b) + (t->v2 * (1 - a) + t->v3 * a) * b;
			const u16 c = Ren_Tp_Texel(page, (fmt == 3) ? 2 : fmt, t->clut, (int)(u + 0.5f), (int)(v + 0.5f));
			u8 *o = &out[(y * stride + x) * 4];
			o[0] = (u8)(((c & 31) * 255 + 15) / 31);
			o[1] = (u8)((((c >> 5) & 31) * 255 + 15) / 31);
			o[2] = (u8)((((c >> 10) & 31) * 255 + 15) / 31);
			o[3] = (c == 0) ? 0 : ((c & 0x8000) ? 128 : 255);
		}
	}
}

internal void Ren_Tile_Size(const struct TextureLayout *t, int *w, int *h)
{
	const int du = abs(t->u1 - t->u0), dv = abs(t->v1 - t->v0), eu = abs(t->u2 - t->u0), ev = abs(t->v2 - t->v0);
	*w = ((du > dv) ? du : dv) + 1;
	*h = ((eu > ev) ? eu : ev) + 1;
}

internal void Ren_Tile_Image(FILE *f, const struct TextureLayout *t)
{
	int w, h;
	u32 size[2];
	u8 *px;
	Ren_Tile_Size(t, &w, &h);
	size[0] = (u32)w;
	size[1] = (u32)h;
	px = (u8 *)calloc((size_t)w * h, 4);
	Ren_Tile_Blit(t, px, w, w, h);
	fwrite(size, 4, 2, f);
	fwrite(px, 4, (size_t)w * h, f);
	free(px);
}

internal void Ren_Tile_Write(FILE *f, u32 id, const struct TextureLayout *tex, int animated)
{
	const struct TextureLayout *nearTex = tex + 2; // far, middle, near, mosaic
	const u32 mosaic = CTR_ReadU32LE((const u8 *)tex + 0x24);
	const int set = DrawLevelOvr1P_IsNativeLevelTexturePointer(mosaic);
	u32 head[2];
	head[0] = id;
	head[1] = (set ? 1u : 0u) | (((nearTex->tpage & 0x60) != 0x60) ? 2u : 0u) | (animated ? 4u : 0u);
	fwrite(head, 4, 2, f);
	Ren_Tile_Image(f, nearTex);
	for (int k = 0; set && k < 16; k++)
	{
		Ren_Tile_Image(f, (const struct TextureLayout *)mosaic + k);
	}
}

// REN_LEVEL_EXPORT=<existing dir>: on the first race frame of each level, writes the track
// geometry (quadblocks, 4 sub-quads each) as lvl<id>.obj and per-block data as lvl<id>.json.
// Read-only: base for the HD scenery reconstruction (the layout itself never changes).
internal void Ren_Level_Export(void)
{
	local_persist int done[64];
	const char *dir = getenv("REN_LEVEL_EXPORT");
	struct GameTracker *gt = GAME_TRACKER;
	struct mesh_info *mi;
	char path[600];
	FILE *fo, *fj, *ft;
	const struct TextureLayout *tiles[REN_TILE_MAX];
	int tileCount = 0;
	int level;
	local_persist const int sub[4][4] = {{0, 4, 6, 5}, {4, 1, 7, 6}, {5, 6, 8, 2}, {6, 7, 3, 8}};

	if (dir == NULL || gt == NULL || gt->level1 == NULL || (gt->gameMode1 & LOADING) != 0 || g_loadingStage != LOAD_IDLE)
	{
		return;
	}
	level = gt->levelID;
	if (level < 0 || level >= 64 || done[level])
	{
		return;
	}
	mi = gt->level1->ptr_mesh_info;
	if (mi == NULL || mi->numQuadBlock <= 0 || mi->numVertex <= 0)
	{
		return;
	}
	done[level] = 1;
	snprintf(path, sizeof(path), "%s/lvl%02d.obj", dir, level);
	fo = fopen(path, "w");
	snprintf(path, sizeof(path), "%s/lvl%02d.json", dir, level);
	fj = fopen(path, "w");
	if (fo == NULL || fj == NULL)
	{
		if (fo) fclose(fo);
		if (fj) fclose(fj);
		return;
	}
	fprintf(fo, "# CTR level %d: %d quadblocks, %d vertices (PSX units, y down)\n", level, mi->numQuadBlock, mi->numVertex);
	for (int i = 0; i < mi->numVertex; i++)
	{
		const struct LevVertex *v = &mi->ptrVertexArray[i];
		fprintf(fo, "v %d %d %d %.3f %.3f %.3f\n", v->pos.x, v->pos.y, v->pos.z, v->color_hi[0] / 255.0f, v->color_hi[1] / 255.0f, v->color_hi[2] / 255.0f);
	}
	fprintf(fj, "{\"level\": %d, \"blocks\": [\n", level);
	snprintf(path, sizeof(path), "%s/lvl%02d_tiles.bin", dir, level);
	ft = fopen(path, "wb");
	for (int b = 0; b < mi->numQuadBlock; b++)
	{
		const struct QuadBlock *q = &mi->ptrQuadBlockArray[b];
		fprintf(fo, "g b%d_t%d_f%04x\n", b, q->terrain_type, q->quadFlags);
		for (int f = 0; f < 4; f++)
		{
			fprintf(fo, "f %d %d %d %d\n", q->index[sub[f][0]] + 1, q->index[sub[f][1]] + 1, q->index[sub[f][2]] + 1, q->index[sub[f][3]] + 1);
		}
		fprintf(fj, "%s{\"id\": %d, \"terrain\": %d, \"flags\": %d, \"checkpoint\": %d, \"dlow\": %u, \"idx\": [%d,%d,%d,%d,%d,%d,%d,%d,%d], \"tex\": [", b ? "," : "", q->blockID,
		        q->terrain_type, q->quadFlags, q->checkpointIndex, q->draw_order_low, q->index[0], q->index[1], q->index[2], q->index[3], q->index[4], q->index[5],
		        q->index[6], q->index[7], q->index[8]);
		// texture of each mid quad: texture-pack hash (same key as REN_TEXDUMP file names) and uv box
		for (int t = 0; t < 4; t++)
		{
			const struct IconGroup4 *ig = (const struct IconGroup4 *)q->ptr_texture_mid[t];
			if (ig == NULL)
			{
				fprintf(fj, "%s\"\"", t ? "," : "");
				continue;
			}
			{
				const struct TextureLayout *tl = &ig->middle;
				const int page = tl->tpage & 0x1f, fmt = (tl->tpage >> 7) & 3;
				const u64 h = (fmt <= 2) ? Ren_Tp_Hash(page, fmt, tl->clut) : 0;
				fprintf(fj, "%s\"%016llx_%d_%d_%d_%d\"", t ? "," : "", (unsigned long long)h, tl->u0, tl->v0, tl->u3, tl->v3);
			}
		}
		fprintf(fj, "], \"tile\": [");
		for (int t = 0; t < 4; t++)
		{
			const u32 raw = (u32)q->ptr_texture_mid[t];
			const struct TextureLayout *tex = DrawLevelOvr1P_ResolveTexturePointerChecked(raw);
			int id = -1;
			if (tex != NULL && ft != NULL)
			{
				for (id = 0; id < tileCount && tiles[id] != tex; id++)
				{
				}
				if (id == tileCount)
				{
					if (tileCount == REN_TILE_MAX)
					{
						id = -1;
					}
					else
					{
						tiles[tileCount++] = tex;
						Ren_Tile_Write(ft, (u32)id, tex, raw & 1);
					}
				}
			}
			fprintf(fj, "%s%d", t ? "," : "", id);
		}
		fprintf(fj, "]}\n");
	}
	if (ft != NULL)
	{
		fclose(ft);
	}
	fprintf(fj, "], \"water\": [");
	for (int w = 0; w < gt->level1->numWaterVertices && gt->level1->ptr_water != NULL; w++)
	{
		const struct LevVertex *v = gt->level1->ptr_water[w].v;
		fprintf(fj, "%s%d", w ? "," : "", (v != NULL) ? (int)(v - mi->ptrVertexArray) : -1);
	}
	fprintf(fj, "]}\n");
	fclose(fo);
	fclose(fj);
	// respawn path of the track: centre line for the wear of the ground (tools/cenario/mundo_*.py)
	snprintf(path, sizeof(path), "%s/lvl%02d_rota.txt", dir, level);
	fj = fopen(path, "w");
	if (fj != NULL)
	{
		for (int r = 0; r < gt->level1->cnt_restart_points && gt->level1->ptr_restart_points != NULL; r++)
		{
			const struct CheckpointNode *c = &gt->level1->ptr_restart_points[r];
			fprintf(fj, "%d %d %d %d %d %d %d\n", r, c->pos.x, c->pos.y, c->pos.z, c->distToFinish, c->nextIndex_forward, c->nextIndex_left);
		}
		fclose(fj);
	}
	REN_LOG("level export: level %d, %d blocks -> %s\n", level, mi->numQuadBlock, dir);
}

void Ren_Game_FrameBegin(void)
{
	s_renGameFrame++;
	if (s_renBossTest >= 0 && cs_cutsceneState == CS_FADE_OUT)
	{
		cs_bossCutsceneIndex = s_renBossTest;
		s_renBossTest = -1;
	}
	Ren_Capivara_FrameUpdate();
	Ren_Voice_FrameUpdate();
	g_renSkyBegin = g_renSkyEnd = NULL;
	Ren_TexPack_FrameBegin(GAME_TRACKER ? GAME_TRACKER->levelID : -1);
	Ren_Look_ForLevel(GAME_TRACKER ? GAME_TRACKER->levelID : -1);
	Ren_Level_Export();
	Ren_Scene_FrameBegin(GAME_TRACKER ? GAME_TRACKER->levelID : -1, GAME_TRACKER != NULL && (GAME_TRACKER->gameMode1 & LOADING) == 0 && g_loadingStage == LOAD_IDLE && GAME_TRACKER->level1 != NULL);
	if (GAME_TRACKER != NULL)
	{
		g_renEnvTime = (float)s_renGameFrame / 30.0f;
		g_renEnvYaw = (float)(GAME_TRACKER->pushBuffer[0].rot.y & 0xfff) / 4096.0f;
	}
	Ren_FrameBegin();
	Ren_Harness_FrameBegin();
}

// -------------------------------------------------------------- test harness

internal int Ren_Game_Cond(const char *name, int arg)
{
	const struct GameTracker *gGT = GAME_TRACKER;
	const struct Driver *d0;

	if (gGT == NULL)
	{
		return 0;
	}

	d0 = gGT->drivers[0];

	if (strcmp(name, "loaded") == 0)
	{
		return ((gGT->gameMode1 & LOADING) == 0) && (g_loadingStage == LOAD_IDLE);
	}
	if (strcmp(name, "menu") == 0)
	{
		return ((gGT->gameMode1 & (LOADING | MAIN_MENU)) == MAIN_MENU) && (g_loadingStage == LOAD_IDLE);
	}
	if (strcmp(name, "level") == 0)
	{
		return ((gGT->gameMode1 & LOADING) == 0) && (g_loadingStage == LOAD_IDLE) && (gGT->levelID == arg);
	}
	if (strcmp(name, "ingame") == 0)
	{
		return (d0 != NULL) && ((gGT->gameMode1 & (LOADING | MAIN_MENU)) == 0) && (g_loadingStage == LOAD_IDLE);
	}
	if (strcmp(name, "go") == 0)
	{
		return (d0 != NULL) && ((gGT->gameMode1 & (LOADING | MAIN_MENU | START_OF_RACE)) == 0) && (g_loadingStage == LOAD_IDLE) &&
		       (gGT->trafficLightsTimer <= 0);
	}
	if (strcmp(name, "countdown") == 0)
	{
		// intro fly-by / traffic lights of a (re)started race
		return (d0 != NULL) && ((gGT->gameMode1 & (LOADING | MAIN_MENU | END_OF_RACE)) == 0) && (g_loadingStage == LOAD_IDLE) &&
		       ((gGT->gameMode1 & START_OF_RACE) != 0) && (gGT->trafficLightsTimer > 0) && ((d0->actionsFlagSet & 0x02000000) == 0);
	}
	if (strcmp(name, "fresh") == 0)
	{
		// a race that has just been given the green light (clock near zero)
		return (d0 != NULL) && ((gGT->gameMode1 & (LOADING | MAIN_MENU | START_OF_RACE | END_OF_RACE)) == 0) && (g_loadingStage == LOAD_IDLE) &&
		       (gGT->trafficLightsTimer <= 0) && (gGT->elapsedEventTime > 0) && (gGT->elapsedEventTime < 1500) && (d0->lapIndex == 0) &&
		       ((d0->actionsFlagSet & 0x02000000) == 0);
	}
	if (strcmp(name, "lap") == 0)
	{
		return (d0 != NULL) && (d0->lapIndex >= arg);
	}
	if (strcmp(name, "finished") == 0)
	{
		return (d0 != NULL) && ((d0->actionsFlagSet & 0x02000000) != 0);
	}
	if (strcmp(name, "endofrace") == 0)
	{
		return (gGT->gameMode1 & END_OF_RACE) != 0;
	}

	return 0;
}

// Test harness: first kart stopped at a place of the track, facing a target.
internal void Ren_Game_PlaceKart(float x, float y, float z, float tx, float tz)
{
	struct Driver *d = GAME_TRACKER->drivers[0];
	const int angle = (int)(atan2f(tx - x, tz - z) * (4096.0f / 6.2831853f)) & 0xfff;
	if (d == NULL)
	{
		return;
	}
	d->posCurr.x = d->posPrev.x = (s32)(x * 256.0f);
	d->posCurr.y = d->posPrev.y = (s32)(y * 256.0f);
	d->posCurr.z = d->posPrev.z = (s32)(z * 256.0f);
	d->rotCurr.y = d->rotPrev.y = d->angle = (s16)angle;
	d->velocity.x = d->velocity.y = d->velocity.z = 0;
	d->speed = d->speedApprox = 0;
	d->baseSpeed = d->fireSpeed = 0;
	HudAndDebugFlags |= 0x1000; // the game's own debug switch: no rescue by the mask from here on
	if (d->kartState == KS_MASK_GRABBED)
	{
		REN_LOG("kart placed while being rescued\n");
	}
}

// Test harness: any level of the disc, as the adventure would load it.
// Test only: REN_TEST_MODE = arcade | trial | relic | token | crystal | battle | vs, REN_TEST_PLAYERS = 1..4
internal void Ren_Game_TestMode(void)
{
	struct GameTracker *gGT = GAME_TRACKER;
	const char *mode = getenv("REN_TEST_MODE"), *players = getenv("REN_TEST_PLAYERS");
	const int n = (players != NULL) ? atoi(players) : 1;
	if (mode == NULL)
	{
		return;
	}
	gGT->gameMode1 &= ~(ADVENTURE_MODE | RELIC_RACE | CRYSTAL_CHALLENGE | POINT_LIMIT | LIFE_LIMIT | TIME_LIMIT);
	gGT->gameMode2 &= ~TOKEN_RACE;
	gGT->numPlyrNextGame = (n >= 1 && n <= 4) ? n : 1;
	gGT->numLaps = 3;
	if (getenv("REN_TEST_CAPIVARA") != NULL)
	{
		g_characterIDs[0] = REN_SET_CAPIVARA_BASE; // the secret driver races
		Ren_Capivara_Choose();
	}
	if (strcmp(mode, "arcade") == 0)
	{
		gGT->gameMode1 |= ARCADE_MODE;
	}
	else if (strcmp(mode, "trial") == 0)
	{
		gGT->gameMode1 |= TIME_TRIAL;
	}
	else if (strcmp(mode, "relic") == 0)
	{
		gGT->gameMode1 |= ADVENTURE_MODE | RELIC_RACE;
	}
	else if (strcmp(mode, "token") == 0)
	{
		gGT->gameMode1 |= ADVENTURE_MODE;
		gGT->gameMode2 |= TOKEN_RACE;
	}
	else if (strcmp(mode, "crystal") == 0)
	{
		gGT->gameMode1 |= ADVENTURE_MODE | CRYSTAL_CHALLENGE;
	}
	else if (strcmp(mode, "battle") == 0)
	{
		gGT->gameMode1 |= BATTLE_MODE | POINT_LIMIT | TIME_LIMIT;
		gGT->battleSetup.killLimit = 10;
		gGT->battleSetup.teamFlags = (1 << gGT->numPlyrNextGame) - 1;
		gGT->battleSetup.numTeams = gGT->numPlyrNextGame;
		gGT->originalEventTime = 0x3c0 * 180;
	}
}

internal void Ren_Game_TestLevel(int level)
{
	GAME_TRACKER->gameMode1 = (GAME_TRACKER->gameMode1 & ~(BATTLE_MODE | TIME_TRIAL | ARCADE_MODE | ADVENTURE_CUP)) | ADVENTURE_MODE;
	GAME_TRACKER->numPlyrNextGame = 1;
	Ren_Game_TestMode();
	MainRaceTrack_RequestLoad((s16)level);
}

// Test harness: award scene with the given drivers (character numbers) and prize model.
internal void Ren_Game_TestPodium(const char *text)
{
	int hub = N_SANITY_BEACH, a = 0, b = 1, c = 2, prize = STATIC_TROPHY;
	int boss = -1; // sixth number: boss scene of the garage (cs_bossCS) that follows the prize; the hub must be the one of that boss
	sscanf(text, "%d,%d,%d,%d,%d,%d", &hub, &a, &b, &c, &prize, &boss);
	s_renBossTest = boss;
	ptrActiveMenu = NULL;
	GAME_TRACKER->podium_modelIndex_First = (u8)(STATIC_CRASHDANCE + a);
	GAME_TRACKER->podium_modelIndex_Second = (u8)(STATIC_CRASHDANCE + b);
	GAME_TRACKER->podium_modelIndex_Third = (u8)(STATIC_CRASHDANCE + c);
	GAME_TRACKER->podium_modelIndex_tawna = (u8)((a == CRASH_BANDICOOT || a == COCO_BANDICOOT) ? STATIC_TAWNA2 : (a == POLAR || a == PURA) ? STATIC_TAWNA3 : (a == NEO_CORTEX || a == N_GIN) ? STATIC_TAWNA4 : STATIC_TAWNA1);
	GAME_TRACKER->podiumRewardID = (s16)prize;
	Ren_Game_TestLevel(hub);
}

internal void Ren_Game_WriteTrace(FILE *f, unsigned frame)
{
	const struct GameTracker *gGT = GAME_TRACKER;

	if (gGT == NULL)
	{
		return;
	}

	fprintf(f, "F %u gm1=%08x lvl=%d timer=%d ms=%d ev=%d rng=%08x tl=%d", frame, (u32)gGT->gameMode1, gGT->levelID, gGT->timer, gGT->elapsedTimeMS,
	        gGT->elapsedEventTime, (u32)randomNumber, gGT->trafficLightsTimer);
	for (int i = 0; i < 8; i++)
	{
		const struct Driver *d = gGT->drivers[i];
		if (d == NULL || (gGT->gameMode1 & LOADING) != 0 || g_loadingStage != LOAD_IDLE)
		{
			// driver slots hold stale pointers while a level is loading
			continue;
		}
		fprintf(f, " | D%d p=%d,%d,%d v=%d,%d,%d s=%d a=%d r=%d,%d,%d ks=%d af=%08x lap=%d lt=%d tu=%d rs=%d wr=%d", i, d->posCurr.x, d->posCurr.y, d->posCurr.z,
		        d->velocity.x, d->velocity.y, d->velocity.z, d->speed, d->angle, d->rotCurr.x, d->rotCurr.y, d->rotCurr.z, d->kartState,
		        (u32)d->actionsFlagSet, d->lapIndex, d->lapTime, d->numTurbos, d->reserves, d->wheelRotation);
	}
	fputc('\n', f);
}

// Test-only autopilot: produces ordinary pad presses (accelerate + d-pad) for
// pad 0 by following the level's own AI path. It is a pure function of the
// simulation state, so identical simulations receive identical inputs.
internal int s_renAutoSteerSign = -1;

// Arenas have no AI path: chase the item boxes one after the other.
internal int Ren_Game_ArenaTarget(const struct Driver *d, float px, float pz, float *tx, float *tz)
{
	const struct GameTracker *gGT = GAME_TRACKER;
	const struct Level *lev = gGT->level1;
	local_persist int target = -1, age, seen[512];
	float bestDist = 1e30f;

	if (lev == NULL || lev->ptrInstDefs == NULL)
	{
		return 0;
	}
	if (target >= (int)lev->numInstances)
	{
		target = -1;
	}
	if (target >= 0)
	{
		const float dx = (float)lev->ptrInstDefs[target].pos.x - px, dz = (float)lev->ptrInstDefs[target].pos.z - pz;
		if (dx * dx + dz * dz < 260.0f * 260.0f || ++age > 420)
		{
			seen[target]++;
			target = -1;
		}
	}
	if (target < 0)
	{
		const float fx = (float)d->instSelf->matrix.m[0][2] / 4096.0f, fz = (float)d->instSelf->matrix.m[2][2] / 4096.0f;
		age = 0;
		for (int i = 0; i < (int)lev->numInstances && i < 512; i++)
		{
			const struct InstDef *def = &lev->ptrInstDefs[i];
			if (def->modelID == PU_RANDOM_CRATE || def->modelID == PU_FRUIT_CRATE || def->modelID == PU_WUMPA_FRUIT)
			{
				const float dx = (float)def->pos.x - px, dz = (float)def->pos.z - pz, dy = (float)def->pos.y - (float)(d->posCurr.y >> 8);
				const float len = sqrtf(dx * dx + dz * dz) + 1.0f;
				// near, ahead, on the same floor, and not visited yet
				const float cost = len * (1.8f - (dx * fx + dz * fz) / len) + 5.0f * fabsf(dy) + 9000.0f * (float)seen[i] + ((len < 400.0f) ? 4000.0f : 0.0f);
				if (cost < bestDist)
				{
					bestDist = cost;
					target = i;
				}
			}
		}
	}
	if (target < 0)
	{
		return 0;
	}
	*tx = (float)lev->ptrInstDefs[target].pos.x - px;
	*tz = (float)lev->ptrInstDefs[target].pos.z - pz;
	return 1;
}

internal u16 Ren_Game_AutopilotButtons(unsigned vblank)
{
	const struct GameTracker *gGT = GAME_TRACKER;
	const struct Driver *d;
	const struct NavHeader *header = NavPath_ptrHeader[0];
	const struct NavFrame *frames = NavPath_ptrNavFrameArray[0];
	u16 buttons = 0x4000; // CROSS
	int count;
	int best = 0;
	float bestDist = 1e30f;
	float px, pz, fx, fz, tx, tz, cross, dot, err;
	const struct Instance *inst;

	const int arena = (gGT != NULL) && gGT->levelID >= NITRO_COURT && gGT->levelID <= LAB_BASEMENT;

	if (gGT == NULL || (d = gGT->drivers[0]) == NULL || (!arena && (header == NULL || frames == NULL)) || d->instSelf == NULL)
	{
		return 0;
	}
	if ((gGT->gameMode1 & (LOADING | MAIN_MENU)) != 0 || g_loadingStage != LOAD_IDLE)
	{
		return 0;
	}

	count = arena ? 0 : header->numPoints;
	if (count < 8 && !arena)
	{
		return buttons;
	}

	inst = d->instSelf;
	px = (float)(d->posCurr.x >> 8);
	pz = (float)(d->posCurr.z >> 8);
	for (int i = 0; i < count; i++)
	{
		const float dx = (float)frames[i].pos.x - px;
		const float dz = (float)frames[i].pos.z - pz;
		const float dy = (float)frames[i].pos.y - (float)(d->posCurr.y >> 8);
		const float dist = dx * dx + dz * dz + 4.0f * dy * dy;
		if (dist < bestDist)
		{
			bestDist = dist;
			best = i;
		}
	}

	if (arena)
	{
		if (!Ren_Game_ArenaTarget(d, px, pz, &tx, &tz))
		{
			return buttons;
		}
	}
	else
	{
		const struct NavFrame *target = &frames[(best + 6) % count];
		tx = (float)target->pos.x - px;
		tz = (float)target->pos.z - pz;
	}
	fx = (float)inst->matrix.m[0][2];
	fz = (float)inst->matrix.m[2][2];
	cross = fx * tz - fz * tx;
	dot = fx * tx + fz * tz;
	err = atan2f(cross, dot) * (float)s_renAutoSteerSign; // >0: turn one way

	// Stuck against scenery: back up with opposite lock for a moment.
	{
		local_persist int slowCount;
		local_persist int reverseLeft;
		const int started = ((gGT->gameMode1 & START_OF_RACE) == 0) && (gGT->trafficLightsTimer <= 0);
		if (!started || (d->actionsFlagSet & 0x02000000) != 0)
		{
			slowCount = 0;
			reverseLeft = 0;
		}
		else if (reverseLeft > 0)
		{
			reverseLeft--;
			return (u16)(0x8000 | 0x40 | ((err > 0.0f) ? 0x20 : 0x80)); // SQUARE + DOWN + opposite lock
		}
		else
		{
			slowCount = (abs(d->speedApprox) < 1200) ? slowCount + 1 : 0;
			if (slowCount > (arena ? 30 : 150))
			{
				slowCount = 0;
				reverseLeft = arena ? 50 : 75;
			}
		}
	}

	{
		// Pulse-width modulated d-pad so small errors give gentle steering.
		const float mag = fabsf(err);
		const int period = 6;
		int duty = (int)(mag * 14.0f + 0.5f);
		if (duty > period)
		{
			duty = period;
		}
		if (mag > 0.03f && (int)(vblank % (unsigned)period) < duty)
		{
			buttons |= (err > 0.0f) ? 0x80 : 0x20;
		}
		if (mag > 1.2f)
		{
			buttons &= (u16)~0x4000; // lift off when badly misaligned
			if ((vblank & 7) < 4)
			{
				buttons |= 0x4000;
			}
		}
	}

	return buttons;
}


// ---------------------------------------------------------------------------
// Widescreen: the game keeps its 512-wide 4:3 picture; we narrow the X row of
// the view-projection so more of the world fits in it, and the presentation
// stretches that picture over the wide window. Draw-side matrix only.
// ---------------------------------------------------------------------------
void Ren_Game_ApplyWidescreen(struct PushBuffer *pb)
{
	const float k = Ren_WideFactor();
	if (k >= 0.999f || Ren_WideWindowed(pb->rect.w))
	{
		return;
	}
	for (int col = 0; col < 3; col++)
	{
		pb->matrix_ViewProj.m[0][col] = (s16)lrintf((float)pb->matrix_ViewProj.m[0][col] * k);
	}
	pb->matrix_ViewProj.t[0] = (s32)lrintf((float)pb->matrix_ViewProj.t[0] * k);
}

// A line of text is one thing: in the wide picture all its letters go to the same edge (or stay in the middle).
// Deciding it letter by letter cut the sentences that cross the picture ("TO HEAR    THIS HINT AGAIN PR    ESS").
#define REN_TEXT_SPANS 512
global_variable struct { const u8 *start, *end; int edge; } s_renTextSpan[REN_TEXT_SPANS];
global_variable int s_renTextSpans;

void Ren_TextSpan_Reset(const void *start, const void *end)
{
	int kept = 0;
	for (int i = 0; i < s_renTextSpans; i++)
	{
		if (s_renTextSpan[i].start < (const u8 *)start || s_renTextSpan[i].start >= (const u8 *)end)
		{
			s_renTextSpan[kept++] = s_renTextSpan[i];
		}
	}
	s_renTextSpans = kept;
}

void Ren_TextSpan_Add(const void *start, const void *end, int x0, int x1)
{
	const int mid = (x0 + x1) / 2;
	if (end <= start || s_renTextSpans >= REN_TEXT_SPANS)
	{
		return;
	}
	s_renTextSpan[s_renTextSpans].start = (const u8 *)start;
	s_renTextSpan[s_renTextSpans].end = (const u8 *)end;
	s_renTextSpan[s_renTextSpans].edge = (x1 - x0 > 200) ? 1 : (mid < 161) ? 0 : (mid > 399) ? 2 : 1;
	s_renTextSpans++;
}

int Ren_TextSpan_Edge(const void *prim)
{
	for (int i = 0; i < s_renTextSpans; i++)
	{
		if ((const u8 *)prim >= s_renTextSpan[i].start && (const u8 *)prim < s_renTextSpan[i].end)
		{
			return s_renTextSpan[i].edge;
		}
	}
	return -1;
}

int Ren_Game_HudToEdges(void)
{
	const struct GameTracker *gGT = GAME_TRACKER;
	return gGT != NULL && gGT->numPlyrCurrGame == 1 && (gGT->hudFlags & HUD_FLAG_RACE_HUD) != 0 && (gGT->gameMode1 & (PAUSE_ALL | END_OF_RACE | LOADING | MAIN_MENU)) == 0 && g_loadingStage == LOAD_IDLE;
}

void Ren_Game_UiScopeBegin(void)
{
	if (Ren_WideFactor() >= 0.999f)
	{
		return;
	}
	struct GameTracker *gGT = GAME_TRACKER;
	local_persist int flip;
	u32 *packet = Ren_Hd_UiMarkerPacket(flip ^= 1);
	packet[1] = 0xB3000000u | 0xFFFFFFu;
	packet[2] = 0;
	setlen(packet, 2);
	addPrim(&gGT->pushBuffer_UI.ptrOT[4], packet);
}
