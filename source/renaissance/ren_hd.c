// CTR Renaissance - HD layer renderer.
//
// The classic renderer draws 2D PSX primitives in painter order. HD actors are
// drawn in that same order (through a marker packet placed where the classic
// instance primitives would have been), into the enlarged main render target,
// using a private depth range per actor.

enum
{
	REN_ACTOR_NONE = 0,
	REN_ACTOR_CRASH_KART, // Crash driving his kart
	REN_ACTOR_CRASH_FOOT, // Crash standing (podium / cut-scenes)
	REN_ACTOR_KART_ONLY,  // Crash's kart parked without a driver (garage)
	REN_ACTOR_DEBUG_BOX = 100,
	REN_SCENE_VIEW = 200, // HD scenery of one viewport (renaissance/ren_scene.c)
	REN_SELECT_BACK = 210, // HD character selection: backdrop and turntable (renaissance/ren_select.c)
	REN_SELECT_FRONT = 211, // panels and texts
	REN_UI_LAYER = 212, // HD menus (renaissance/ren_ui.c)
	REN_UI_PANEL = 213,
	REN_UI_BACKDROP = 214,
	REN_UI_STAGE = 219,
	REN_UI_PAUSE = 215,
	REN_HUD_BACK = 216, // HD race interface (renaissance/ren_hud.c)
	REN_HUD_FRONT = 217,
	REN_ACTOR_CAGE = 202, // HD actor that follows a classic model (renaissance/ren_cage.c)
	REN_ACTOR_PROP = 201, // game instance drawn with an original HD prop (renaissance/ren_scene.c)
	REN_ACTOR_FLAME = 203, // volumetric HD turbo exhaust flame
};

struct RenActorInput
{
	unsigned frameSerial;
	float dtMs;
	int paused;
	int hasDriver;
	int animIndex;
	int animFrame;
	int wheelRotation;
	int speed;
	int speedApprox;
	int kartState;
	u32 actions;
	int simpTurnState;
	int multDrift;
	int turnAngleCurr;
	int reserves;
	int fireSpeed;
	int baseSpeed;
	int jumpHeightCurr;
	int velY;
	int isAI;
	int driverRank;
	int raceEnded;
	int mainMenu;
	int startOfRace;
	int trafficLights;
	int extras; // ren_acoplado.c: weapon models shown on the kart
};

struct RenItem
{
	int kind;
	int set; // index into s_renSets (which HD driver + kart)
	int actorKey;
	unsigned step; // picture it was queued for (ren_quadros.c)
	u32 link;      // same thing in the previous picture
	u32 instFlags;
	u32 colorRGBA;
	int alphaScale;
	int classicLod;
	float viewDepth;
	int isGhost;
	int transparent;
	int screenSpace;
	int inMud;
	int levelID;
	float envLight[3]; // local track light probe from vertex colors under the kart (1,1,1 = neutral)
	int stage; // driver on the turntable of the HD selection (own viewport)
	float stageSlide;
	float world[3][4];
	float view[3][3];
	float camPos[3];
	float projH;
	int rectW;
	int rectH;
	float classicMin[3];
	float classicMax[3];
	float classicExtent[3]; // constant per model header
	int footClip;           // REN_ACTOR_CRASH_FOOT: 0 idle, 1 victory, 2 defeat
	int riderPosed;         // REN_ACTOR_CRASH_KART on a classic body (ren_cage.c): head turned as the classic one
	float riderYaw, riderPitch, riderRoll;
	char poseClip[40];      // classic animation shown this frame (ren_pose.c)
	float poseAt;           // 0..1 along it
	float fitSize;          // classic size to match (height standing / kart length); 0 = automatic
	struct RenActorInput input;
};

struct RenItem;
internal void Ren_Scene_Draw(const struct RenItem *item);
internal void Ren_Scene_BindShadow(int enable);
internal int Ren_Scene_ShadowActive(void);
internal RenMat4 Ren_Mid_Mat(RenMat4 a, RenMat4 b);
internal void Ren_Scene_DrawPropActor(const struct RenItem *item);
internal void Ren_Select_Draw(const struct RenItem *item);
internal void Ren_Ui_Draw(const struct RenItem *item);
internal void Ren_Hud_Draw(const struct RenItem *item);
internal void Ren_Cage_Draw(const struct RenItem *item);
internal void Ren_Extra_Draw(const struct RenItem *item);      // ren_acoplado.c
internal int Ren_Extra_Flags(const struct Driver *d, float dtMs); // ren_acoplado.c
internal void Ren_Select_SetViewport(const struct RenItem *item);
#define REN_SCENE_NEAR_SHARED 8.0f
#define REN_SCENE_FAR_SHARED  120000.0f
#define REN_ITEM_RING 1024
#define REN_LOD_COUNT 4
#define REN_ACTOR_MAX 24
#define REN_TEX_UNIT0 4

enum
{
	REN_TEX_BASE = 0,
	REN_TEX_NORMAL,
	REN_TEX_ORM,
	REN_TEX_FX,
	REN_TEX_COUNT
};

enum
{
	REN_WHEEL_FL = 0,
	REN_WHEEL_FR,
	REN_WHEEL_RL,
	REN_WHEEL_RR,
};

// Animation layers. Order matters: later layers override earlier ones.
enum
{
	REN_L_STEER_L = 0,
	REN_L_STEER_R,
	REN_L_ACCEL,
	REN_L_BRAKE,
	REN_L_DRIFT_L,
	REN_L_DRIFT_R,
	REN_L_TURBO,
	REN_L_JUMP,
	REN_L_FALL,
	REN_L_LAND,
	REN_L_HIT,
	REN_L_SPIN,
	REN_L_RECOVER,
	REN_L_VICTORY,
	REN_L_DEFEAT,
	REN_L_PRESENT,
	REN_L_COUNT
};

global_variable const char *const s_renLayerClip[REN_L_COUNT] = {
    "steer_left", "steer_right", "accel", "brake", "drift_left", "drift_right", "turbo",   "jump",
    "fall",       "land",        "hit",   "spin",  "recover",    "victory",     "defeat", "present",
};

// one-shot layers restart their clock when they become active
global_variable const u8 s_renLayerOneShot[REN_L_COUNT] = {0, 0, 0, 0, 0, 0, 0, 1, 0, 1, 1, 0, 1, 0, 0, 0};

struct RenActor
{
	int used;
	int key;
	unsigned lastSerial;
	unsigned lastSeenSerial;
	float time;
	float steer;
	float steerVel;
	float wheelSpin;
	float prevSpeed;
	float accel; // smoothed longitudinal acceleration (-1..1)
	float accelVel;
	float bob;
	float bobVel;
	float headYaw;
	float headYawVel;
	float headPitch;
	float headPitchVel;
	float prevVelY;
	int wasAir;
	int prevKartState;
	float landTimer;
	float recoverTimer;
	float jumpTimer;
	float w[REN_L_COUNT];     // smoothed weights
	float wVel[REN_L_COUNT];
	float layerT[REN_L_COUNT]; // local clock of one-shot layers
	u8 layerOn[REN_L_COUNT];
	RenMat4 jointGlobals[REN_MAX_NODES];
	RenMat4 prevJoints[REN_MAX_NODES], prevWheel[4], prevSteering, prevBody; // pose of the previous step
	int prevValid;
	RenMat4 wheelLocal[4];
	RenMat4 steeringLocal;
	RenMat4 bodyLocal; // sprung mass (body, engine, seat, driver) relative to the wheels
	float roll;
	float rollVel;
	float envLight[3];
	float envLightVel[3];
	int envLightInit;
	int poseValid;
	int classicPose; // this frame came from the original animation
};

// Per-level atmosphere & directional lighting palette (tracks 0..17, arenas 18..24, hubs 25..29, garage 40).
struct RenEnvLight
{
	float sun[3];
	float key[3];
	float fill[3];
	float sky[3];
	float ground[3];
};

internal struct RenEnvLight Ren_EnvLight_ForLevel(int level)
{
	local_persist const struct RenEnvLight def = {{-0.35f, 0.85f, 0.40f}, {2.95f, 2.75f, 2.48f}, {0.52f, 0.54f, 0.60f}, {0.72f, 0.76f, 0.86f}, {0.44f, 0.38f, 0.30f}};
	switch (level)
	{
	case 0:  // Dingo Canyon (warm desert sun)
	case 23: // Rocky Road
		return (struct RenEnvLight){{-0.42f, 0.82f, 0.38f}, {3.20f, 2.65f, 2.00f}, {0.58f, 0.46f, 0.40f}, {0.84f, 0.72f, 0.60f}, {0.56f, 0.38f, 0.24f}};
	case 1:  // Dragon Mines (deep cavern blue + warm torch bounce)
		return (struct RenEnvLight){{-0.25f, 0.90f, 0.35f}, {2.45f, 1.95f, 1.45f}, {0.35f, 0.46f, 0.68f}, {0.42f, 0.50f, 0.74f}, {0.42f, 0.30f, 0.22f}};
	case 2:  // Blizzard Bluff
	case 12: // Polar Pass
	case 28: // Glacier Park
		return (struct RenEnvLight){{-0.35f, 0.82f, 0.45f}, {2.75f, 2.88f, 3.10f}, {0.48f, 0.62f, 0.82f}, {0.68f, 0.82f, 0.98f}, {0.50f, 0.58f, 0.68f}};
	case 3:  // Crash Cove
	case 21: // Skull Rock
	case 26: // N. Sanity Beach
		return (struct RenEnvLight){{-0.35f, 0.85f, 0.40f}, {3.10f, 2.85f, 2.40f}, {0.50f, 0.60f, 0.72f}, {0.68f, 0.82f, 0.96f}, {0.52f, 0.44f, 0.32f}};
	case 4:  // Tiger Temple
	case 5:  // Papu's Pyramid
	case 19: // Rampage Ruins
	case 27: // The Lost Ruins
		return (struct RenEnvLight){{-0.30f, 0.88f, 0.36f}, {3.00f, 2.68f, 2.05f}, {0.44f, 0.56f, 0.42f}, {0.72f, 0.78f, 0.62f}, {0.44f, 0.42f, 0.24f}};
	case 6:  // Roo's Tubes (underwater teal-cyan)
		return (struct RenEnvLight){{-0.20f, 0.92f, 0.34f}, {2.25f, 2.75f, 2.95f}, {0.32f, 0.62f, 0.72f}, {0.38f, 0.76f, 0.88f}, {0.26f, 0.48f, 0.50f}};
	case 7:  // Hot Air Skyway (golden sunset)
		return (struct RenEnvLight){{-0.50f, 0.72f, 0.48f}, {3.25f, 2.48f, 1.95f}, {0.62f, 0.48f, 0.66f}, {0.88f, 0.66f, 0.68f}, {0.50f, 0.36f, 0.32f}};
	case 8:  // Sewer Speedway (reddish brick + damp green underground)
		return (struct RenEnvLight){{-0.28f, 0.88f, 0.38f}, {2.70f, 1.85f, 1.55f}, {0.38f, 0.56f, 0.36f}, {0.58f, 0.38f, 0.36f}, {0.30f, 0.40f, 0.24f}};
	case 9:  // Mystery Caves (warm orange lava glow)
		return (struct RenEnvLight){{-0.30f, 0.86f, 0.40f}, {3.10f, 2.15f, 1.38f}, {0.48f, 0.36f, 0.52f}, {0.56f, 0.40f, 0.44f}, {0.68f, 0.34f, 0.14f}};
	case 10: // Cortex Castle (stormy violet moonlight)
	case 18: // Nitro Court
	case 29: // Citadel City
		return (struct RenEnvLight){{-0.35f, 0.84f, 0.42f}, {2.35f, 2.15f, 2.75f}, {0.48f, 0.38f, 0.64f}, {0.52f, 0.44f, 0.76f}, {0.36f, 0.28f, 0.38f}};
	case 11: // N. Gin Labs (cool metallic + acid green bounce)
	case 24: // Lab Basement
		return (struct RenEnvLight){{-0.30f, 0.88f, 0.36f}, {2.65f, 2.80f, 2.65f}, {0.38f, 0.62f, 0.44f}, {0.52f, 0.68f, 0.62f}, {0.34f, 0.52f, 0.30f}};
	case 13: // Oxide Station (crisp neon space station)
		return (struct RenEnvLight){{-0.32f, 0.86f, 0.38f}, {2.80f, 2.65f, 2.95f}, {0.56f, 0.40f, 0.68f}, {0.58f, 0.50f, 0.80f}, {0.38f, 0.34f, 0.44f}};
	case 14: // Coco Park
	case 20: // Parking Lot
	case 22: // The North Bowl
	case 25: // Gem Stone Valley
		return (struct RenEnvLight){{-0.36f, 0.85f, 0.38f}, {3.10f, 2.92f, 2.60f}, {0.52f, 0.60f, 0.70f}, {0.72f, 0.84f, 0.98f}, {0.42f, 0.48f, 0.30f}};
	case 15: // Tiny Arena
	case 16: // Slide Coliseum
	case 17: // Turbo Track
		return (struct RenEnvLight){{-0.34f, 0.88f, 0.34f}, {3.05f, 2.88f, 2.55f}, {0.52f, 0.54f, 0.66f}, {0.64f, 0.70f, 0.86f}, {0.46f, 0.36f, 0.28f}};
	default:
		return def;
	}
}

struct RenAssets
{
	int kartShared; // kart resources borrowed from set 0 (own kart not installed): never freed here
	int kartOk;
	int crashOk;
	struct RenModel kart[REN_LOD_COUNT];
	int kartNode[REN_LOD_COUNT][6]; // body, wheels x4, steering wheel (-1 if absent)
	struct RenModel crash[REN_LOD_COUNT];
	int crashJointMap[REN_LOD_COUNT][REN_MAX_JOINTS]; // LOD joint -> skeleton node
	struct RenModel skeleton;
	struct RenAnimSet anims;
	const struct RenClip *layerClip[REN_L_COUNT];
	const struct RenClip *idleClip;
	const struct RenClip *standClip[3]; // idle, victory, defeat
	struct RenPoseSet poses; // body of the original animations (ren_pose.c)
	float standHeight;
	GLuint kartTex[REN_TEX_COUNT];
	GLuint crashTex[REN_TEX_COUNT];
	// rig (kart glTF space: +Y up, +Z forward, +X left, origin under wheel rectangle centre)
	RenVec3 wheelCenter[4];
	float wheelRadius[4];
	RenVec3 steerCenter;
	RenVec3 steerAxis;
	RenVec3 gripL;
	RenVec3 gripR;
	RenMat4 crashToKart; // character model space -> kart space
	float steerLockRad;
	RenVec3 exhaust[2]; // exhaust pipe mouths (kart space), [0]=+X, [1]=-X
	int exhaustOk;
	// skeleton node indices
	int nHead, nNeck, nPelvis, nSpine, nChest;
	int nUpperArm[2], nForeArm[2], nHand[2], nGrip[2];
	double loadMs;
};

global_variable struct RenItem s_renItems[REN_ITEM_RING];
global_variable u32 s_renMarkerPool[REN_ITEM_RING * 3];
global_variable unsigned s_renItemNext;
global_variable int s_renHdInit;
// One entry per HD driver. A set is only shown when BOTH its driver and its
// kart loaded completely; otherwise that driver stays classic.
#define REN_SET_COUNT 16
#define REN_SET_START 8 // sets loaded with the game; the others come in when their driver is about to appear
#define REN_SET_CAPIVARA 15
#define REN_SET_CAPIVARA_BASE 4 // plays with N. Gin's model, physics class and voice lines
struct RenSetDef
{
	const char *driver; // directory / file prefix under the asset root
	const char *kart;
};
global_variable const struct RenSetDef s_renSetDefs[REN_SET_COUNT] = {
    {"crash", "kart01"},
    {"cortex", "kart_cortex"},
    {"tiny", "kart_tiny"},
    {"coco", "kart_coco"},
    {"ngin", "kart_ngin"},
    {"dingo", "kart_dingo"},
    {"polar", "kart_polar"},
    {"pura", "kart_pura"},
    {"pinstripe", "kart_pinstripe"},
    {"papu", "kart_papu"},
    {"roo", "kart_roo"},
    {"joe", "kart_joe"},
    {"tropy", "kart_tropy"},
    {"penta", "kart_penta"},
    {"fake", "kart_fake"},
    {"capivara", "kart_capivara"},
};
global_variable struct RenAssets s_renSets[REN_SET_COUNT];
global_variable int s_renAssetsTried;
global_variable u8 s_renSetTried[REN_SET_COUNT];
global_variable struct RenActor s_renActors[REN_ACTOR_MAX];

global_variable GLuint s_renLineProg;
global_variable GLint s_renLineMvp;
global_variable GLint s_renLineColor;
global_variable GLuint s_renBoxVao;
global_variable GLuint s_renBoxVbo;

global_variable GLuint s_renPbrProg;
global_variable GLuint s_renDefaultTex[REN_TEX_COUNT];
global_variable struct
{
	GLint world, view, camPos, proj, joints, skinned, base, normal, orm, fx, keyDir, keyColor, fillDir, fillColor, sky, ground, up, alpha, tint, exposure,
	    aoFloor, shadow, toon, kart, mat, mLayer, mScale, sceneShadow, sceneShadowMat, sceneShadowOn, fogCol, fogRange, emissive;
} s_renU;

// frame statistics (reset every presented frame)
global_variable struct
{
	int drawCalls;
	int triangles;
	int actors;
	int lodHist[REN_LOD_COUNT];
	unsigned long long totalTriangles;
	unsigned long long totalDrawCalls;
	unsigned long long totalActors;
	unsigned frames;
} s_renStats;

// Fit of the HD kart into the classic instance-local space (classic units).
// Classic wheelbase is 73.75 units with the wheel rectangle centred at z=12.875.
// The HD kart is longer and narrower than the classic one (track/wheelbase
// 0.87 against 0.98), so the fit splits the difference: +8.5% over the
// wheelbase match gives 96% of the classic track and 109% of its wheelbase.
// The wheels of his kart are larger than the others', the wheelbase shorter: brought to the common size.
internal float Ren_Hd_SetScale(int set)
{
	return (set == REN_SET_CAPIVARA) ? 0.86f : 1.0f;
}

global_variable float s_renFitScale = 1.085f; // multiplies the wheelbase-derived scale
global_variable float s_renFitY = 0.0f;
global_variable float s_renFootScale = 0.9f;
global_variable float s_renFitZ = 12.875f;

internal void Ren_Hd_LoadSet(int set);
internal int Ren_Hd_SetUsable(int set, int kind)
{
	const struct RenAssets *a;

	if (set < 0 || set >= REN_SET_COUNT)
	{
		return 0;
	}
	if (set >= REN_SET_START && s_renAssetsTried && !s_renSetTried[set])
	{
		Ren_Hd_LoadSet(set);
	}
	a = &s_renSets[set];
	// The classic model fuses driver and kart, so a seated driver needs both switches.
	if (kind == REN_ACTOR_CRASH_KART)
	{
		return g_ren.hdCharacters && g_ren.hdKarts && a->kartOk && (a->crashOk || g_ren.devPartial);
	}
	if (kind == REN_ACTOR_CRASH_FOOT)
	{
		return g_ren.hdCharacters && a->kartOk && a->crashOk && a->standClip[0] != NULL;
	}
	if (kind == REN_ACTOR_KART_ONLY)
	{
		return g_ren.hdKarts && a->kartOk && a->crashOk;
	}
	return 0;
}

internal struct RenItem *Ren_Hd_AllocItem(int *indexOut)
{
	const int index = (int)(s_renItemNext++ % REN_ITEM_RING);
	*indexOut = index;
	s_renItems[index].step = Ren_Mid_Step();
	s_renItems[index].link = 0;
	s_renItems[index].stage = 0;
	return &s_renItems[index];
}

internal u32 *Ren_Hd_MarkerPacket(int index)
{
	return &s_renMarkerPool[index * 3];
}

global_variable u32 s_renUiMarkerPool[2 * 3];

internal u32 *Ren_Hd_UiMarkerPacket(int which)
{
	return &s_renUiMarkerPool[(which & 1) * 3];
}

void Ren_RegisterGpuLinks(void)
{
	NativeGpuLinks_RegisterRangeChecked("renaissance ui markers", s_renUiMarkerPool, sizeof(s_renUiMarkerPool));
	NativeGpuLinks_RegisterRangeChecked("renaissance markers", s_renMarkerPool, sizeof(s_renMarkerPool));
}

// ------------------------------------------------------------------- shaders

internal GLuint Ren_Hd_Compile(const char *vs, const char *fs)
{
	GLuint program = glCreateProgram();
	GLuint shaders[2] = {glCreateShader(GL_VERTEX_SHADER), glCreateShader(GL_FRAGMENT_SHADER)};
	const char *sources[2] = {vs, fs};
	GLint ok = 0;
	char info[2048];
	int failed = 0;

	for (int i = 0; i < 2; i++)
	{
		glShaderSource(shaders[i], 1, &sources[i], NULL);
		glCompileShader(shaders[i]);
		glGetShaderiv(shaders[i], GL_COMPILE_STATUS, &ok);
		if (!ok)
		{
			glGetShaderInfoLog(shaders[i], sizeof(info), NULL, info);
			REN_LOG("shader compile error: %s\n", info);
			failed = 1;
		}
		glAttachShader(program, shaders[i]);
	}

	glLinkProgram(program);
	glGetProgramiv(program, GL_LINK_STATUS, &ok);
	if (!ok || failed)
	{
		glGetProgramInfoLog(program, sizeof(info), NULL, info);
		REN_LOG("shader link error: %s\n", info);
		glDeleteProgram(program);
		program = 0;
	}
	glDeleteShader(shaders[0]);
	glDeleteShader(shaders[1]);
	return program;
}

global_variable const char s_renPbrVs[] =
    "#version 330 core\n"
    "layout(location=0) in vec3 aPos;\n"
    "layout(location=1) in vec3 aNrm;\n"
    "layout(location=2) in vec4 aTan;\n"
    "layout(location=3) in vec2 aUv;\n"
    "layout(location=4) in ivec4 aJoints;\n"
    "layout(location=5) in vec4 aWeights;\n"
    "layout(location=6) in vec4 aColor;\n"
    "out vec4 vColor;\n"
    "out vec4 vSplat;\n"
    "uniform mat4 uWorld;\n"
    "uniform mat3 uView;\n"
    "uniform vec3 uCamPos;\n"
    "uniform mat4 uProj;\n"
    "uniform mat4 uJoints[96];\n"
    "uniform int uSkinned;\n"
    "uniform int uMat;\n"
    "uniform float uTime;\n"
    "uniform float uClipY;\n"
    "out vec3 vWorldPos;\n"
    "out vec3 vNrm;\n"
    "out vec4 vTan;\n"
    "out vec2 vUv;\n"
    "void main(){\n"
    "  vec4 p = vec4(aPos, 1.0);\n"
    "  vec3 n = aNrm;\n"
    "  vec3 t = aTan.xyz;\n"
    "  if (uSkinned != 0) {\n"
    "    mat4 s = uJoints[aJoints.x] * aWeights.x + uJoints[aJoints.y] * aWeights.y + uJoints[aJoints.z] * aWeights.z + uJoints[aJoints.w] * aWeights.w;\n"
    "    p = s * p;\n"
    "    n = mat3(s) * n;\n"
    "    t = mat3(s) * t;\n"
    "  }\n"
    "  vec4 wp = uWorld * p;\n"
    // grass blades (uv.y = height along the blade): a light breeze
    "  if (uMat == 3 && aJoints.w > 0) wp.xz += vec2(0.8, 0.5) * aUv.y * aUv.y * 5.0 * sin(uTime * 1.7 + wp.x * 0.006 + wp.z * 0.009 + sin(wp.x * 0.03) * 0.8);\n"
    "  mat3 nm = mat3(uWorld);\n"
    "  vWorldPos = wp.xyz;\n"
    "  vNrm = nm * n;\n"
    "  vTan = vec4(nm * t, aTan.w);\n"
    "  vUv = aUv;\n"
    "  vColor = aColor;\n"
    "  vSplat = vec4(aJoints) / 255.0;\n"
    "  vec3 vp = uView * (wp.xyz - uCamPos);\n"
    "  gl_Position = uProj * vec4(vp, 1.0);\n"
    "  gl_ClipDistance[0] = uClipY - wp.y;\n"
    "}\n";

global_variable const char s_renPbrFs[] =
    "#version 330 core\n"
    "in vec3 vWorldPos;\n"
    "in vec3 vNrm;\n"
    "in vec4 vTan;\n"
    "in vec2 vUv;\n"
    "in vec4 vColor;\n"
    "in vec4 vSplat;\n"
    "uniform sampler2D uBase;\n"
    // scenery materials (ren_scene.c): 1 = terrain splat, triplanar; 2 = planar with the mesh uv
    "uniform int uMat;\n"
    "uniform ivec4 uMLayer;\n"
    "uniform float uMScale;\n"
    "uniform vec4 uMSoft;\n"
    "uniform int uMRockCh;\n"
    "uniform sampler2DArray uMBase;\n"
    "uniform sampler2DArray uMNrm;\n"
    "uniform sampler2DArray uMOrm;\n"
    // 3 = the track's own textures, enlarged (ren_scene.c): colour+cut-out; normal xy + roughness
    "uniform sampler2DArray uTBase;\n"
    "uniform sampler2DArray uTNrm;\n"
    "uniform sampler2DShadow uSceneShadow;\n"
    "uniform mat4 uSceneShadowMat;\n"
    "uniform int uSceneShadowOn;\n"
    "uniform vec4 uFogCol;\n"
    "uniform vec4 uFogRange;\n" // x start, y end, z sunGlow, w heightScale
    "float sceneVis(vec3 wp, vec3 gn){\n"
    "  if (uSceneShadowOn == 0) return 1.0;\n"
    "  vec4 sp = uSceneShadowMat * vec4(wp + gn * 14.0, 1.0);\n"
    "  vec3 sc = sp.xyz * 0.5 + 0.5;\n"
    "  float edge = smoothstep(0.80, 0.98, max(abs(sc.x - 0.5), abs(sc.y - 0.5)) * 2.0);\n"
    "  if (sc.z >= 1.0 || sc.z <= 0.0 || edge >= 1.0) return 1.0;\n"
    "  float tx = 1.0 / 1024.0, b = 0.0022;\n"
    "  float s = texture(uSceneShadow, vec3(sc.xy + vec2(-tx, -tx), sc.z - b))\n"
    "          + texture(uSceneShadow, vec3(sc.xy + vec2( tx, -tx), sc.z - b))\n"
    "          + texture(uSceneShadow, vec3(sc.xy + vec2(-tx,  tx), sc.z - b))\n"
    "          + texture(uSceneShadow, vec3(sc.xy + vec2( tx,  tx), sc.z - b));\n"
    "  return mix(s * 0.25, 1.0, edge);\n"
    "}\n"
    "uniform sampler2D uNormal;\n"
    "uniform sampler2D uOrm;\n"
    "uniform sampler2D uFx;\n"
    "uniform vec3 uCamPos;\n"
    "uniform vec3 uKeyDir;\n"
    "uniform vec3 uKeyColor;\n"
    "uniform vec3 uFillDir;\n"
    "uniform vec3 uFillColor;\n"
    "uniform vec3 uSky;\n"
    "uniform vec3 uGround;\n"
    "uniform vec3 uUp;\n"
    "uniform vec3 uTint;\n"
    "uniform float uAlpha;\n"
    "uniform float uExposure;\n"
    "uniform float uAoFloor;\n"
    "uniform float uShadow;\n"
    "uniform float uShadowReal;\n"
    "uniform float uToon;\n"
    "uniform float uKart;\n"
    "uniform vec3 uEmissive;\n"
    "out vec4 oColor;\n"
    "vec3 applyAtmos(vec3 c, vec3 wp){\n"
    "  if (uFogCol.a <= 0.001) return c;\n"
    "  vec3 diff = wp - uCamPos;\n"
    "  float d = length(diff);\n"
    "  float t = clamp((d - uFogRange.x) / max(uFogRange.y - uFogRange.x, 1.0), 0.0, 1.0);\n"
    "  float f = 1.0 - exp(-t * t * 2.4);\n"
    "  float hAtten = clamp(1.0 - max(wp.y - uCamPos.y, 0.0) * uFogRange.w, 0.45, 1.15);\n"
    "  f = clamp(f * uFogCol.a * hAtten, 0.0, 0.88);\n"
    "  vec3 vd = diff / max(d, 1.0);\n"
    "  float sunAmt = pow(max(dot(vd, normalize(uKeyDir)), 0.0), 6.0) * uFogRange.z;\n"
    "  vec3 fogLin = pow(max(uFogCol.rgb, vec3(0.0)), vec3(2.2)) + uKeyColor * sunAmt * 0.22;\n"
    "  return mix(c, fogLin, f);\n"
    "}\n"
    "const float PI = 3.14159265;\n"
    "float ggxD(float nh, float a){ float a2 = a * a; float d = nh * nh * (a2 - 1.0) + 1.0; return a2 / (PI * d * d + 1e-6); }\n"
    "float smithV(float nv, float nl, float a){ float k = a * 0.5 + 1e-4; return 0.25 / ((nv * (1.0 - k) + k) * (nl * (1.0 - k) + k)); }\n"
    "vec3 fresnel(vec3 f0, float c){ return f0 + (1.0 - f0) * pow(1.0 - c, 5.0); }\n"
    "vec3 envColor(vec3 r, float rough){\n"
    "  float h = dot(r, uUp);\n"
    "  vec3 horizon = mix(uSky, vec3(1.0), 0.35);\n"
    "  vec3 c = mix(uGround, horizon, smoothstep(-0.35 - rough * 0.4, 0.05 + rough * 0.4, h));\n"
    "  c = mix(c, uSky, smoothstep(0.05, 0.85, h));\n"
    "  return c;\n"
    "}\n"
    "vec3 lightTerm(vec3 n, vec3 v, vec3 l, vec3 lc, vec3 diff, vec3 f0, float rough, float sheen, float coat){\n"
    "  float nl = max(dot(n, l), 0.0);\n"
    "  if (nl <= 0.0) return vec3(0.0);\n"
    "  vec3 h = normalize(v + l);\n"
    "  float nv = max(dot(n, v), 1e-3);\n"
    "  float nh = max(dot(n, h), 0.0);\n"
    "  float vh = max(dot(v, h), 0.0);\n"
    "  float a = rough * rough;\n"
    "  vec3 spec = fresnel(f0, vh) * ggxD(nh, a) * smithV(nv, nl, a);\n"
    "  vec3 c = (diff / PI + spec) * nl;\n"
    // fuzz: soft retro-reflective rim for fur / fabric
    "  c += sheen * diff * pow(1.0 - vh, 4.0) * nl * 0.9;\n"
    // clear coat: thin glossy layer for paint
    "  c += coat * vec3(0.04 + 0.96 * pow(1.0 - vh, 5.0)) * ggxD(nh, 0.0064) * smithV(nv, nl, 0.08) * nl;\n"
    "  return c * lc;\n"
    "}\n"
    "void matTap(vec2 uv, int l, inout vec4 b, inout vec3 nt, inout vec3 o){\n"
    "  b = texture(uMBase, vec3(uv, float(l)));\n"
    "  nt = texture(uMNrm, vec3(uv, float(l))).xyz * 2.0 - 1.0;\n"
    "  o = texture(uMOrm, vec3(uv, float(l))).rgb;\n"
    "}\n"
    // triplanar sample of one layer: albedo+height, world normal, orm (two scales against tiling)
    "void matLayer(int l, vec3 p, vec3 n, vec3 w3, out vec4 b, out vec3 nw, out vec3 o){\n"
    "  vec4 bx, by, bz; vec3 tx, ty, tz, ox, oy, oz;\n"
    "  if (uMat == 2) { matTap(vUv, l, b, tx, o); vec3 t = normalize(vTan.xyz - n * dot(n, vTan.xyz)); vec3 bt = cross(n, t) * vTan.w;\n"
    "    nw = normalize(t * tx.x + bt * tx.y + n * tx.z); return; }\n"
    "  vec3 q = p * uMScale;\n"
    "  matTap(q.zy, l, bx, tx, ox);\n"
    "  matTap(q.xz, l, by, ty, oy);\n"
    "  matTap(q.xy, l, bz, tz, oz);\n"
    "  b = bx * w3.x + by * w3.y + bz * w3.z;\n"
    "  o = ox * w3.x + oy * w3.y + oz * w3.z;\n"
    // whiteout blend of the three tangent-space normals
    "  vec3 nX = vec3(tx.xy + n.zy, abs(tx.z) * n.x);\n"
    "  vec3 nY = vec3(ty.xy + n.xz, abs(ty.z) * n.y);\n"
    "  vec3 nZ = vec3(tz.xy + n.xy, abs(tz.z) * n.z);\n"
    "  nw = normalize(nX.zyx * w3.x + nY.xzy * w3.y + nZ.xyz * w3.z);\n"
    "}\n"
    // Track rebuilt from its own textures, upgraded with Crash-Cove-grade world-space triplanar PBR materials
    // (un-stretched 1024x1024 sand/grass/rock/wood/stone/snow albedo, normal, roughness & AO + sun/sky lighting).
    "vec4 trackTile(){\n"
    "  vec3 dpx = dFdx(vWorldPos), dpy = dFdy(vWorldPos); vec2 dux = dFdx(vUv), duy = dFdy(vUv);\n"
    "  vec3 gn = normalize(vNrm); if (!gl_FrontFacing && vSplat.w < 0.5) gn = -gn;\n"
    "  int id = int(vSplat.x * 255.0 + 0.5), ly = int(vSplat.y * 255.0 + 0.5);\n"
    "  vec3 q = vec3(vUv, float(id));\n"
    "  vec4 tb = textureGrad(uTBase, q, dux, duy);\n"
    "  vec3 tn = textureGrad(uTNrm, q, dux, duy).rgb;\n"
    "  if (id == 255) { tb = vec4(1.0); tn = vec3(0.5, 0.5, 0.7); }\n"
    "  if (tb.a < 0.5) discard;\n"
    // steep faces painted as loose sand/grass take rock triplanar detail, just like Crash Cove
    "  int ply = ((ly == 0 || ly == 1) && abs(gn.y) < 0.52) ? 2 : clamp(ly, 0, 5);\n"
    "  vec3 w3 = pow(abs(gn), vec3(4.0)); w3 /= max(w3.x + w3.y + w3.z, 1e-5);\n"
    "  vec3 tp = vWorldPos * ((ply == 0 || ply == 1) ? 0.0021 : 0.00155);\n"
    "  vec4 bx, by, bz; vec3 tx, ty, tz, ox, oy, oz;\n"
    "  matTap(tp.zy, ply, bx, tx, ox);\n"
    "  matTap(tp.xz, ply, by, ty, oy);\n"
    "  matTap(tp.xy, ply, bz, tz, oz);\n"
    "  vec3 db = bx.rgb * w3.x + by.rgb * w3.y + bz.rgb * w3.z;\n"
    "  vec3 dorm = ox * w3.x + oy * w3.y + oz * w3.z;\n"
    // second finer micro-grain tap on nearby ground/rock to eliminate any PS1 UV stretch close to the kart
    "  vec3 tp2 = tp * 2.45;\n"
    "  vec3 db2 = texture(uMBase, vec3(tp2.zy, float(ply))).rgb * w3.x + texture(uMBase, vec3(tp2.xz, float(ply))).rgb * w3.y + texture(uMBase, vec3(tp2.xy, float(ply))).rgb * w3.z;\n"
    "  db = mix(db, db2, 0.35);\n"
    "  vec3 mean = textureLod(uMBase, vec3(0.5, 0.5, float(ply)), 10.0).rgb;\n"
    "  vec3 nX = vec3(tx.xy + gn.zy, abs(tx.z) * gn.x);\n"
    "  vec3 nY = vec3(ty.xy + gn.xz, abs(ty.z) * gn.y);\n"
    "  vec3 nZ = vec3(tz.xy + gn.xy, abs(tz.z) * gn.z);\n"
    "  vec3 nw = normalize(nX.zyx * w3.x + nY.xzy * w3.y + nZ.xyz * w3.z);\n"
    "  float k = clamp(vSplat.z * 1.15, 0.25, 1.0);\n"
    "  const vec3 lw = vec3(0.2126, 0.7152, 0.0722);\n"
    // preserve crisp painted markings/waterfalls while giving broad surfaces rich un-stretched PBR texture
    "  float texDet = clamp(dot(db, lw) / max(dot(mean, lw), 0.02), 0.52, 1.72);\n"
    "  vec3 chromaDet = clamp(db / max(mean, vec3(0.06)), vec3(0.68), vec3(1.42));\n"
    "  vec3 base = tb.rgb * mix(vec3(1.0), mix(vec3(texDet), chromaDet, 0.42), 0.82 * k);\n"
    // combine world-space triplanar PBR normal with the track tile normal
    "  vec3 n = normalize(mix(gn, nw, 0.85 * k));\n"
    "  float det = dux.x * duy.y - dux.y * duy.x;\n"
    "  if (abs(det) > 1e-12) {\n"
    "    vec3 t = (dpx * duy.y - dpy * dux.y) / det, b = (dpy * dux.x - dpx * duy.x) / det;\n"
    "    t = normalize(t - gn * dot(gn, t)); b = normalize(b - gn * dot(gn, b));\n"
    "    vec2 r = (tn.xy * 2.0 - 1.0) * 0.85;\n"
    "    n = normalize(n + t * r.x + b * r.y);\n"
    "  }\n"
    "  vec3 v = normalize(uCamPos - vWorldPos);\n"
    "  vec3 baked = pow(clamp(vColor.rgb * 2.0, 0.0, 2.0), vec3(1.75));\n"
    "  float vis = sceneVis(vWorldPos, gn);\n"
    "  float nl = max(dot(n, uKeyDir), 0.0);\n"
    "  float gnl = max(dot(gn, uKeyDir), 0.0);\n"
    "  float hn = pow(dot(n, uKeyDir) * 0.5 + 0.5, 1.45), hg = pow(dot(gn, uKeyDir) * 0.5 + 0.5, 1.45);\n"
    "  float rel = clamp((0.22 + hn) / (0.22 + hg), 0.32, 1.95);\n"
    "  float ao = mix(1.0, dorm.r, 0.82 * k);\n"
    // Crash-Cove-style sun key + sky/ground hemisphere bounce modulated by baked track mood
    "  vec3 hemi = mix(uGround, uSky, clamp(n.y * 0.5 + 0.5, 0.0, 1.0));\n"
    "  vec3 keyTint = normalize(max(uKeyColor, vec3(0.01))) * 1.65;\n"
    "  vec3 sunFill = mix(0.62 + 0.38 * hemi * 1.4, keyTint * (0.72 + 0.52 * nl), clamp(0.28 + 0.58 * gnl * vis, 0.0, 1.0));\n"
    "  vec3 c = base * baked * rel * ao * sunFill * mix(0.56, 1.0, vis);\n"
    "  float rough = clamp(mix(tn.b, dorm.g, 0.68 * k), 0.22, 0.96), a = rough * rough;\n"
    "  vec3 h = normalize(v + uKeyDir); float nv = max(dot(n, v), 1e-3);\n"
    "  vec3 lit = min(baked, vec3(1.35)) * keyTint;\n"
    "  c += lit * fresnel(vec3(0.045), max(dot(v, h), 0.0)) * ggxD(max(dot(n, h), 0.0), a) * smithV(nv, nl, a) * nl * 1.9 * vis * ao;\n"
    "  c += min(baked, vec3(1.2)) * envColor(reflect(-v, n), rough) * (0.03 + 0.26 * pow(1.0 - nv, 4.5)) * (1.0 - rough * 0.85) * ao;\n"
    "  c = max(mix(vec3(dot(c, lw)), c, 1.16), vec3(0.0));\n"
    "  c = applyAtmos(c, vWorldPos);\n"
    "  c = c / (1.0 + max(c - 0.82, 0.0) * 0.35);\n"
    "  return vec4(pow(clamp(c, 0.0, 1.0), vec3(1.0 / 2.2)), 1.0);\n"
    "}\n"
    "void main(){\n"
    // projected shadow pass: flat tint; constant depth so overlapping parts darken only once
    "  if (uShadow > 0.0) { oColor = vec4(0.02, 0.02, 0.05, uShadow); gl_FragDepth = (uShadowReal > 0.0) ? max(gl_FragCoord.z - uShadowReal * gl_FragCoord.w * gl_FragCoord.w, 0.0) : 0.5; return; }\n"
    "  gl_FragDepth = gl_FragCoord.z;\n"
    "  if (uMat == 3) { gl_FragDepth = min(gl_FragCoord.z + 24.0 * gl_FragCoord.w * gl_FragCoord.w, 1.0); oColor = trackTile(); return; }\n"
    "  vec3 base = texture(uBase, vUv).rgb * uTint;\n"
    "  vec3 orm = texture(uOrm, vUv).rgb;\n"
    "  vec3 fx = texture(uFx, vUv).rgb;\n"
    "  vec3 tn = texture(uNormal, vUv).xyz * 2.0 - 1.0;\n"
    "  vec3 n = normalize(vNrm);\n"
    "  if (!gl_FrontFacing) n = -n;\n"
    "  vec3 t = vTan.xyz - n * dot(n, vTan.xyz);\n"
    "  float tl = length(t);\n"
    "  if (tl > 1e-5) {\n"
    "    t /= tl;\n"
    "    vec3 b = cross(n, t) * vTan.w;\n"
    "    n = normalize(t * tn.x + b * tn.y + n * tn.z);\n"
    "  }\n"
    // procedural meshes: colour and material come from the vertex (no textures)
    "  float emis = 0.0;\n"
    "  if (vColor.a > 0.05) {\n"
    "    int pm = int(vColor.a * 255.0 / 32.0 + 0.5) - 1;\n"
    "    base = pow(vColor.rgb, vec3(2.2)) * uTint;\n"
    "    orm = vec3(1.0, 0.78, 0.0);\n"
    "    fx = vec3(0.0);\n"
    "    if (pm == 1) { orm = vec3(1.0, 0.30, 0.0); fx.g = 0.6; }\n"
    "    else if (pm == 2) orm = vec3(1.0, 0.34, 1.0);\n"
    "    else if (pm == 3) { orm = vec3(1.0, 0.70, 0.0); fx.r = 0.5; }\n"
    "    else if (pm == 4) emis = 1.0;\n"
    "  }\n"
    "  if (uMat > 0) {\n"
    "    vec3 gn = normalize(vNrm);\n"
    "    if (!gl_FrontFacing) gn = -gn;\n"
    "    vec3 w3 = pow(abs(gn), vec3(4.0)); w3 /= (w3.x + w3.y + w3.z);\n"
    "    vec4 sw = vSplat;\n"
    // grass and sand only stay on gentle slopes; steep faces become rock
    // loose ground (sand, grass, snow) only stays on gentle slopes; steep faces go to the rock channel
    "    if (uMat == 1 && uMRockCh >= 0) { float flatK = mix(0.35, 1.0, smoothstep(0.30, 0.65, dot(gn, uUp))); vec4 soft = sw * uMSoft; float moved = (soft.x + soft.y + soft.z + soft.w) * (1.0 - flatK); sw -= soft * (1.0 - flatK); sw[uMRockCh] += moved; }\n"
    "    vec4 bsum = vec4(0.0); vec3 nsum = vec3(0.0), osum = vec3(0.0); float wsum = 0.0;\n"
    "    for (int k = 0; k < 4; k++) {\n"
    "      float wk = sw[k];\n"
    "      if (wk < 0.02 || uMLayer[k] < 0) continue;\n"
    "      vec4 b; vec3 nw, o;\n"
    "      matLayer(uMLayer[k], vWorldPos, gn, w3, b, nw, o);\n"
    "      float hw = wk * (0.35 + b.a) ; hw = hw * hw * hw;\n"
    "      bsum += b * hw; nsum += nw * hw; osum += o * hw; wsum += hw;\n"
    "    }\n"
    "    if (wsum > 0.0) { base = bsum.rgb / wsum * vColor.rgb * uTint; n = normalize(nsum); orm = osum / wsum; }\n"
    "    else { base = vColor.rgb; n = gn; orm = vec3(1.0, 0.8, 0.0); }\n"
    "    fx = vec3(0.0);\n"
    "  }\n"
    "  float ao = mix(uAoFloor, 1.0, orm.r);\n"
    "  float rough = clamp(orm.g, 0.07, 1.0);\n"
    "  float metal = orm.b;\n"
    "  float sheen = fx.r;\n"
    "  float coat = fx.g;\n"
    "  vec3 v = normalize(uCamPos - vWorldPos);\n"
    "  float nv = max(dot(n, v), 1e-3);\n"
    "  vec3 f0 = mix(vec3(0.04), base, metal);\n"
    "  vec3 diff = base * (1.0 - metal);\n"
    "  float vis = sceneVis(vWorldPos, normalize(vNrm));\n"
    "  vec3 c = lightTerm(n, v, uKeyDir, uKeyColor, diff, f0, rough, sheen, coat) * mix(0.42, 1.0, vis);\n"
    "  c += lightTerm(n, v, uFillDir, uFillColor, diff, f0, max(rough, 0.35), sheen, 0.0);\n"
    "  float hemi = dot(n, uUp) * 0.5 + 0.5;\n"
    "  vec3 amb = mix(uGround, uSky, hemi);\n"
    "  c += diff * amb * ao;\n"
    "  vec3 r = reflect(-v, n);\n"
    "  vec3 fr = f0 + (max(vec3(1.0 - rough), f0) - f0) * pow(1.0 - nv, 5.0);\n"
    "  float specOcc = clamp(ao + nv * 0.5, 0.0, 1.0) * ao;\n"
    "  c += envColor(r, rough) * fr * specOcc * (1.0 - rough * 0.6);\n"
    "  c += coat * envColor(r, 0.05) * (0.04 + 0.96 * pow(1.0 - nv, 5.0)) * specOcc;\n"
    "  c += sheen * diff * amb * pow(1.0 - nv, 3.0) * 0.6 * ao;\n"
    "  if (uToon > 0.0) {\n"
    // Cartoon shading: flat, saturated albedo; a soft two-band light ramp with
    // coloured (never grey) shadows; crisp highlights; a bright rim that
    // separates the silhouette from the PS1 scenery.
    "    vec3 alb = mix(base, base * 0.55 + vec3(0.30, 0.31, 0.34) * 0.45, metal * 0.75);\n"
    // karts: chassis greys and bare metal go towards black (painted parts keep their colour)
    "    if (uKart > 0.5) {\n"
    "      float mxa = max(alb.r, max(alb.g, alb.b)), mna = min(alb.r, min(alb.g, alb.b));\n"
    "      float grey = 1.0 - smoothstep(0.10, 0.32, (mxa - mna) / (mxa + 1e-3));\n"
    "      grey = max(grey, metal * 0.85);\n"
    "      float keepWhite = smoothstep(0.55, 0.80, mxa) * (1.0 - metal);\n"
    "      alb = mix(alb, alb * 0.22 + vec3(0.010, 0.011, 0.014), grey * (1.0 - keepWhite));\n"
    "    }\n"
    "    float nl = dot(n, uKeyDir);\n"
    "    float band = (smoothstep(-0.05, 0.22, nl) * 0.65 + smoothstep(0.45, 0.80, nl) * 0.35) * mix(0.45, 1.0, vis);\n"
    "    float al = max(alb.r, max(alb.g, alb.b)) + 1e-4;\n"
    "    vec3 hue = alb / al;\n"
    "    vec3 envTint = clamp(uKeyColor / max(dot(uKeyColor, vec3(0.2126, 0.7152, 0.0722)), 0.5) * 0.55 + vec3(0.45), vec3(0.65), vec3(1.35));\n"
    "    float envBri = clamp(dot(uKeyColor, vec3(0.2126, 0.7152, 0.0722)) / 2.8, 0.58, 1.15);\n"
    "    vec3 shadowCol = alb * mix(vec3(0.74, 0.70, 0.84), hue * 0.90, 0.50) * envTint * envBri;\n"
    "    vec3 litCol = alb * vec3(1.42, 1.38, 1.30) * envTint * envBri;\n"
    "    vec3 t = mix(shadowCol, litCol, band);\n"
    "    t *= mix(0.80, 1.0, ao);\n"
    "    t += alb * mix(uGround, uSky, hemi) * 0.16;\n"
    "    vec3 h = normalize(v + uKeyDir);\n"
    "    float nh = max(dot(n, h), 0.0);\n"
    "    float gloss = 1.0 - rough;\n"
    "    float sp = smoothstep(0.52, 0.74, pow(nh, mix(12.0, 180.0, gloss))) * gloss * gloss;\n"
    "    t += mix(vec3(1.0), hue, metal * 0.55) * sp * (0.28 + 0.62 * max(metal, coat) + 0.18 * uKart);\n"
    "    t += (coat + 0.22 * uKart * (1.0 - rough)) * envColor(r, 0.08) * (0.06 + 0.55 * pow(1.0 - nv, 4.0));\n"
    "    float rim = pow(1.0 - nv, 2.4) * smoothstep(-0.35, 0.55, dot(n, uUp) + nl * 0.5);\n"
    "    vec3 rimCol = mix(mix(hue, vec3(1.0, 0.97, 0.88), 0.55), mix(uSky, vec3(1.0, 0.98, 0.90), 0.55), 0.35 * uKart);\n"
    "    t += rimCol * rim * (0.34 + 0.30 * sheen + 0.14 * uKart) * (1.0 - 0.55 * metal);\n"
    "    c = mix(c, t, uToon);\n"
    "    vec3 emAdd = (uEmissive.r < -0.5) ? vec3(1.15, 0.14, 0.05) * smoothstep(0.42, 0.70, base.r - max(base.g, base.b)) : uEmissive * (0.35 + 0.65 * base);\n"
    "    c += emAdd;\n"
    "    c = applyAtmos(c, vWorldPos);\n"
    "    c *= uExposure;\n"
    "    float tl = dot(c, vec3(0.2126, 0.7152, 0.0722));\n"
    "    c = mix(vec3(tl), c, 1.30);\n"
    "    c = max(c, vec3(0.0));\n"
    "    c = c / (1.0 + max(c - 0.85, 0.0) * 0.35);\n"
    "    c = pow(clamp(c, 0.0, 1.0), vec3(1.0 / 2.2));\n"
    "    oColor = vec4(c, uAlpha);\n"
    "    return;\n"
    "  }\n"
    "  vec3 emAdd = (uEmissive.r < -0.5) ? vec3(1.15, 0.14, 0.05) * smoothstep(0.42, 0.70, base.r - max(base.g, base.b)) : uEmissive * (0.35 + 0.65 * base);\n"
    "  c += emAdd;\n"
    "  c = applyAtmos(c, vWorldPos);\n"
    "  c *= uExposure;\n"
    // gentle shoulder: keeps the saturated cartoon palette, avoids clipping
    "  c = c / (1.0 + max(c - 0.6, 0.0) * 0.55);\n"
    // the PS1 art direction is vivid: restore a little chroma after shading
    "  float luma = dot(c, vec3(0.2126, 0.7152, 0.0722));\n"
    "  c = mix(vec3(luma), c, 1.22);\n"
    "  c = pow(clamp(c, 0.0, 1.0), vec3(1.0 / 2.2));\n"
    "  if (emis > 0.0) c = min(base * 1.25 + vec3(0.08), vec3(1.0));\n"
    "  oColor = vec4(c, uAlpha);\n"
    "}\n";

internal GLuint Ren_Hd_SolidTexture(u8 r, u8 g, u8 b)
{
	GLuint tex = 0;
	const u8 pixel[3] = {r, g, b};
	glGenTextures(1, &tex);
	glActiveTexture(GL_TEXTURE0 + REN_TEX_UNIT0);
	glBindTexture(GL_TEXTURE_2D, tex);
	glPixelStorei(GL_UNPACK_ALIGNMENT, 1);
	glTexImage2D(GL_TEXTURE_2D, 0, GL_RGB8, 1, 1, 0, GL_RGB, GL_UNSIGNED_BYTE, pixel);
	glPixelStorei(GL_UNPACK_ALIGNMENT, 4);
	glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MIN_FILTER, GL_NEAREST);
	glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MAG_FILTER, GL_NEAREST);
	glBindTexture(GL_TEXTURE_2D, 0);
	glActiveTexture(GL_TEXTURE0);
	return tex;
}

// -------------------------------------------------------------------- assets

internal int Ren_Hd_FileExists(const char *path)
{
	FILE *f = fopen(path, "rb");
	if (f == NULL)
	{
		return 0;
	}
	fclose(f);
	return 1;
}

internal void Ren_Hd_AssetPath(char *out, size_t outSize, const char *relative)
{
	if (s_renAssetRoot[0] == '/')
	{
		snprintf(out, outSize, "%s/%s", s_renAssetRoot, relative);
	}
	else
	{
		snprintf(out, outSize, "%s/%s/%s", s_nativeAssetsBaseDir, s_renAssetRoot, relative);
	}
}

internal int Ren_Hd_LoadTextureSet(GLuint *textures, const char *name)
{
	local_persist const char *const suffix[REN_TEX_COUNT] = {"basecolor", "normal", "orm", "fx"};
	local_persist const char *const ext[REN_TEX_COUNT] = {"jpg", "png", "jpg", "jpg"};
	char relative[256];
	char path[768];

	for (int i = 0; i < REN_TEX_COUNT; i++)
	{
		textures[i] = 0;
		// Prefer the full-resolution file; "_2k" is the automatic fallback.
		snprintf(relative, sizeof(relative), "%s/textures/%s_%s%s.%s", name, name, suffix[i], g_ren.textureHalf ? "_2k" : "", ext[i]);
		Ren_Hd_AssetPath(path, sizeof(path), relative);
		if (i == REN_TEX_BASE && g_ren.cartoon)
		{
			// cartoon palette (tools/cartoonize_texture.py); falls back to the source colours
			char toon[768];
			snprintf(relative, sizeof(relative), "%s/textures/%s_basecolor_toon%s.jpg", name, name, g_ren.textureHalf ? "_2k" : "");
			Ren_Hd_AssetPath(toon, sizeof(toon), relative);
			if (Ren_Hd_FileExists(toon))
			{
				textures[i] = Ren_Texture_Load(toon, 1);
				if (textures[i] != 0)
				{
					continue;
				}
			}
		}
		if (!Ren_Hd_FileExists(path))
		{
			snprintf(relative, sizeof(relative), "%s/textures/%s_%s%s.%s", name, name, suffix[i], g_ren.textureHalf ? "" : "_2k", ext[i]);
			Ren_Hd_AssetPath(path, sizeof(path), relative);
		}
		if (Ren_Hd_FileExists(path))
		{
			textures[i] = Ren_Texture_Load(path, i == REN_TEX_BASE);
		}
		if (textures[i] == 0)
		{
			if (i == REN_TEX_BASE)
			{
				REN_LOG("missing base colour texture for %s\n", name);
				return 0;
			}
			textures[i] = s_renDefaultTex[i];
		}
	}
	return 1;
}

internal void Ren_Hd_FreeTextureSet(GLuint *textures)
{
	for (int i = 0; i < REN_TEX_COUNT; i++)
	{
		if (textures[i] != 0 && textures[i] != s_renDefaultTex[i])
		{
			glDeleteTextures(1, &textures[i]);
		}
		textures[i] = 0;
	}
}

internal void Ren_Hd_LoadKartRig(struct RenAssets *a, const char *kart)
{
	local_persist const char *const wheelNames[4] = {"fl", "fr", "rl", "rr"};
	struct RenJson json;
	char relative[160];
	char path[768];
	RenMat4 globals[REN_MAX_NODES];
	float v[4];

	// Defaults straight from the GLB node pivots.
	Ren_Model_ComputeGlobals(&a->kart[0], a->kart[0].nodes, globals);
	for (int w = 0; w < 4; w++)
	{
		const int node = a->kartNode[0][1 + w];
		a->wheelCenter[w] = (node >= 0) ? RenM4Pos(globals[node]) : RenV3((w & 1) ? -0.5f : 0.5f, 0.22f, (w < 2) ? 0.6f : -0.6f);
		a->wheelRadius[w] = (node >= 0) ? a->wheelCenter[w].y : 0.22f;
	}
	a->steerCenter = (a->kartNode[0][5] >= 0) ? RenM4Pos(globals[a->kartNode[0][5]]) : RenV3(0, 0.6f, 0.3f);
	a->steerAxis = RenV3Norm(RenV3(0, 0.45f, -0.9f));
	a->gripL = RenV3Add(a->steerCenter, RenV3(0.14f, 0.0f, 0.0f));
	a->gripR = RenV3Add(a->steerCenter, RenV3(-0.14f, 0.0f, 0.0f));

	snprintf(relative, sizeof(relative), "%s/runtime/%s_rig.json", kart, kart);
	Ren_Hd_AssetPath(path, sizeof(path), relative);
	if (!Ren_Json_Load(&json, path))
	{
		REN_LOG("kart rig description missing, using GLB pivots\n");
		return;
	}

	for (int w = 0; w < 4; w++)
	{
		char key[96];
		snprintf(key, sizeof(key), "wheels.%s.center", wheelNames[w]);
		if (Ren_Json_Path(&json, key, v, 3) == 3)
		{
			a->wheelCenter[w] = RenV3(v[0], v[1], v[2]);
		}
		snprintf(key, sizeof(key), "wheels.%s.radius", wheelNames[w]);
		if (Ren_Json_Path(&json, key, v, 1) == 1 && v[0] > 0.01f)
		{
			a->wheelRadius[w] = v[0];
		}
	}
	if (Ren_Json_Path(&json, "steering_wheel.center", v, 3) == 3)
	{
		a->steerCenter = RenV3(v[0], v[1], v[2]);
	}
	if (Ren_Json_Path(&json, "steering_wheel.axis", v, 3) == 3)
	{
		a->steerAxis = RenV3Norm(RenV3(v[0], v[1], v[2]));
	}
	if (Ren_Json_Path(&json, "steering_wheel.grip_l.pos", v, 3) == 3)
	{
		a->gripL = RenV3(v[0], v[1], v[2]);
	}
	if (Ren_Json_Path(&json, "steering_wheel.grip_r.pos", v, 3) == 3)
	{
		a->gripR = RenV3(v[0], v[1], v[2]);
	}
	a->exhaustOk = 0;
	if (Ren_Json_Path(&json, "exhaust.left", v, 3) == 3)
	{
		a->exhaust[0] = RenV3(v[0], v[1], v[2]);
		if (Ren_Json_Path(&json, "exhaust.right", v, 3) == 3)
		{
			a->exhaust[1] = RenV3(v[0], v[1], v[2]);
			a->exhaustOk = 1;
		}
	}
	Ren_Json_Free(&json);
}

internal int Ren_Hd_LoadKart(struct RenAssets *a, const char *kart)
{
	local_persist const char *const nodeNames[6] = {"body", "wheel_fl", "wheel_fr", "wheel_rl", "wheel_rr", "steering_wheel"};
	char relative[160];
	char path[768];

	for (int lod = 0; lod < REN_LOD_COUNT; lod++)
	{
		snprintf(relative, sizeof(relative), "%s/runtime/%s_lod%d.glb", kart, kart, lod);
		Ren_Hd_AssetPath(path, sizeof(path), relative);
		if (!Ren_Hd_FileExists(path) || !Ren_Model_Load(&a->kart[lod], path))
		{
			REN_LOG("HD kart unavailable (%s)\n", relative);
			return 0;
		}
		for (int n = 0; n < 6; n++)
		{
			a->kartNode[lod][n] = Ren_Model_FindNode(&a->kart[lod], nodeNames[n]);
		}
		if (a->kartNode[lod][0] < 0)
		{
			REN_LOG("%s: node 'body' missing\n", relative);
			return 0;
		}
	}

	if (!Ren_Hd_LoadTextureSet(a->kartTex, kart))
	{
		return 0;
	}

	Ren_Hd_LoadKartRig(a, kart);
	return 1;
}

internal int Ren_Hd_LoadDriver(struct RenAssets *a, const char *driver)
{
	struct RenJson json;
	char relative[160];
	char path[768];
	float v[16];

	snprintf(relative, sizeof(relative), "%s/runtime/%s_anims.glb", driver, driver);
	Ren_Hd_AssetPath(path, sizeof(path), relative);
	if (!Ren_Hd_FileExists(path) || !Ren_AnimSet_Load(&a->anims, &a->skeleton, path))
	{
		REN_LOG("HD driver unavailable (%s)\n", relative);
		return 0;
	}

	for (int lod = 0; lod < REN_LOD_COUNT; lod++)
	{
		struct RenModel *model = &a->crash[lod];
		snprintf(relative, sizeof(relative), "%s/runtime/%s_lod%d.glb", driver, driver, lod);
		Ren_Hd_AssetPath(path, sizeof(path), relative);
		if (!Ren_Hd_FileExists(path) || !Ren_Model_Load(model, path) || model->jointCount == 0)
		{
			REN_LOG("HD driver unavailable (%s)\n", relative);
			return 0;
		}
		for (int j = 0; j < model->jointCount; j++)
		{
			const int node = Ren_Model_FindNode(&a->skeleton, model->nodes[model->jointNode[j]].name);
			if (node < 0)
			{
				REN_LOG("%s: joint '%s' not in animation skeleton\n", relative, model->nodes[model->jointNode[j]].name);
				return 0;
			}
			a->crashJointMap[lod][j] = node;
		}
	}

	if (!Ren_Hd_LoadTextureSet(a->crashTex, driver))
	{
		return 0;
	}

	for (int l = 0; l < REN_L_COUNT; l++)
	{
		a->layerClip[l] = Ren_AnimSet_Find(&a->anims, s_renLayerClip[l]);
	}
	a->idleClip = Ren_AnimSet_Find(&a->anims, "sit_idle");
	a->standClip[0] = Ren_AnimSet_Find(&a->anims, "stand_idle");
	a->standClip[1] = Ren_AnimSet_Find(&a->anims, "stand_victory");
	a->standClip[2] = Ren_AnimSet_Find(&a->anims, "stand_defeat");
	a->standHeight = 1.5f;
	if (a->idleClip == NULL)
	{
		REN_LOG("%s: clip 'sit_idle' missing\n", driver);
		return 0;
	}

	a->nHead = Ren_Model_FindNode(&a->skeleton, "head");
	a->nNeck = Ren_Model_FindNode(&a->skeleton, "neck");
	a->nPelvis = Ren_Model_FindNode(&a->skeleton, "pelvis");
	a->nSpine = Ren_Model_FindNode(&a->skeleton, "spine");
	a->nChest = Ren_Model_FindNode(&a->skeleton, "chest");
	a->nUpperArm[0] = Ren_Model_FindNode(&a->skeleton, "upperarm_l");
	a->nUpperArm[1] = Ren_Model_FindNode(&a->skeleton, "upperarm_r");
	a->nForeArm[0] = Ren_Model_FindNode(&a->skeleton, "forearm_l");
	a->nForeArm[1] = Ren_Model_FindNode(&a->skeleton, "forearm_r");
	a->nHand[0] = Ren_Model_FindNode(&a->skeleton, "hand_l");
	a->nHand[1] = Ren_Model_FindNode(&a->skeleton, "hand_r");
	a->nGrip[0] = Ren_Model_FindNode(&a->skeleton, "grip_l");
	a->nGrip[1] = Ren_Model_FindNode(&a->skeleton, "grip_r");

	a->crashToKart = RenM4Identity();
	snprintf(relative, sizeof(relative), "%s/runtime/%s_rig.json", driver, driver);
	Ren_Hd_AssetPath(path, sizeof(path), relative);
	if (Ren_Json_Load(&json, path))
	{
		if (Ren_Json_Path(&json, "standing_height", v, 1) == 1 && v[0] > 0.1f)
		{
			a->standHeight = v[0];
		}
		// The driver was posed against this steering wheel: its numbers win.
		if (Ren_Json_Path(&json, "steering.wheel_center", v, 3) == 3)
		{
			a->steerCenter = RenV3(v[0], v[1], v[2]);
		}
		if (Ren_Json_Path(&json, "steering.wheel_axis_toward_driver", v, 3) == 3)
		{
			a->steerAxis = RenV3Norm(RenV3(v[0], v[1], v[2]));
		}
		if (Ren_Json_Path(&json, "steering.grip_rest_l", v, 3) == 3)
		{
			a->gripL = RenV3(v[0], v[1], v[2]);
		}
		if (Ren_Json_Path(&json, "steering.grip_rest_r", v, 3) == 3)
		{
			a->gripR = RenV3(v[0], v[1], v[2]);
		}
		if (Ren_Json_Path(&json, "steering.full_lock_deg", v, 1) == 1 && v[0] > 1.0f)
		{
			a->steerLockRad = v[0] * 3.14159265f / 180.0f;
		}
		if (Ren_Json_Path(&json, "crash_to_kart", v, 16) == 16)
		{
			memcpy(a->crashToKart.m, v, sizeof(a->crashToKart.m));
		}
		Ren_Json_Free(&json);
	}

	snprintf(relative, sizeof(relative), "%s/runtime/%s.pose", driver, driver);
	Ren_Hd_AssetPath(path, sizeof(path), relative);
	if (getenv("REN_NO_POSE") == NULL && Ren_Hd_FileExists(path) && Ren_Pose_Load(&a->poses, path, &a->skeleton))
	{
		REN_LOG("%s: %d original animations\n", driver, a->poses.clipCount);
	}
	return 1;
}

internal void Ren_Hd_FreeSet(struct RenAssets *a)
{
	for (int lod = 0; lod < REN_LOD_COUNT; lod++)
	{
		if (!a->kartShared)
		{
			Ren_Model_Free(&a->kart[lod]);
		}
		Ren_Model_Free(&a->crash[lod]);
	}
	Ren_AnimSet_Free(&a->anims);
	Ren_Pose_Free(&a->poses);
	if (!a->kartShared)
	{
		Ren_Hd_FreeTextureSet(a->kartTex);
	}
	Ren_Hd_FreeTextureSet(a->crashTex);
	memset(a, 0, sizeof(*a));
}

internal void Ren_Hd_FreeAssets(void)
{
	for (int set = 0; set < REN_SET_COUNT; set++)
	{
		Ren_Hd_FreeSet(&s_renSets[set]);
	}
	memset(s_renActors, 0, sizeof(s_renActors));
	memset(s_renSetTried, 0, sizeof(s_renSetTried));
	s_renAssetsTried = 0;
}

internal void Ren_Hd_LoadSet(int set)
{
	s_renSetTried[set] = 1;
	struct RenAssets *a = &s_renSets[set];
	const struct RenSetDef *def = &s_renSetDefs[set];
	const u64 start = SDL_GetPerformanceCounter();
	char probe[768];
	char relative[160];

	// A driver nobody shipped yet is simply absent: say so once, quietly.
	// READY is written last by the preparation pipeline, after validation.
	snprintf(relative, sizeof(relative), "%s/runtime/READY", def->driver);
	Ren_Hd_AssetPath(probe, sizeof(probe), relative);
	if (!Ren_Hd_FileExists(probe))
	{
		REN_LOG("HD set '%s': not installed, stays CLASSIC\n", def->driver);
		return;
	}

	snprintf(relative, sizeof(relative), "%s/runtime/READY", def->kart);
	Ren_Hd_AssetPath(probe, sizeof(probe), relative);
	if (set > 0 && !Ren_Hd_FileExists(probe) && s_renSets[0].kartOk)
	{
		// This driver's own kart is not installed: borrow the first HD kart
		// (same GPU buffers and textures, nothing is duplicated).
		const struct RenAssets *k = &s_renSets[0];
		memcpy(a->kart, k->kart, sizeof(a->kart));
		memcpy(a->kartNode, k->kartNode, sizeof(a->kartNode));
		memcpy(a->kartTex, k->kartTex, sizeof(a->kartTex));
		memcpy(a->wheelCenter, k->wheelCenter, sizeof(a->wheelCenter));
		memcpy(a->wheelRadius, k->wheelRadius, sizeof(a->wheelRadius));
		a->steerCenter = k->steerCenter;
		a->steerAxis = k->steerAxis;
		a->gripL = k->gripL;
		a->gripR = k->gripR;
		a->kartShared = 1;
		a->kartOk = 1;
		REN_LOG("HD set '%s': kart '%s' not installed, using '%s'\n", def->driver, def->kart, s_renSetDefs[0].kart);
	}
	else
	{
		a->kartOk = Ren_Hd_LoadKart(a, def->kart);
	}
	a->crashOk = a->kartOk && Ren_Hd_LoadDriver(a, def->driver);
	if (!a->kartOk || !a->crashOk)
	{
		// Partial sets are never shown (unless explicitly asked by a developer).
		if (!(a->kartOk && g_ren.devPartial))
		{
			Ren_Hd_FreeSet(a);
		}
	}

	a->loadMs = (double)(SDL_GetPerformanceCounter() - start) * 1000.0 / (double)SDL_GetPerformanceFrequency();
	REN_LOG("HD set '%s' + '%s': kart=%s driver=%s load=%.1f ms\n", def->driver, def->kart, a->kartOk ? "ok" : "MISSING", a->crashOk ? "ok" : "MISSING",
	        a->loadMs);
	if (a->kartOk)
	{
		for (int lod = 0; lod < REN_LOD_COUNT; lod++)
		{
			REN_LOG("  LOD%d: kart %d tris, driver %d tris\n", lod, a->kart[lod].triCount, a->crash[lod].triCount);
		}
	}
	if (!Ren_Hd_SetUsable(set, REN_ACTOR_CRASH_KART))
	{
		REN_LOG("HD set '%s' incomplete: stays CLASSIC (automatic fallback)\n", def->driver);
	}
}

// Loads (once) every HD resource. Models and textures are shared by all
// instances; nothing is loaded per frame or per instance.
internal void Ren_Hd_EnsureAssets(void)
{
	const char *fit;
	u64 allStart;

	if (s_renAssetsTried || !s_renHdInit)
	{
		return;
	}
	s_renAssetsTried = 1;
	allStart = SDL_GetPerformanceCounter();

	fit = getenv("REN_FIT");
	if (fit != NULL)
	{
		sscanf(fit, "%f,%f,%f,%f", &s_renFitScale, &s_renFitY, &s_renFitZ, &s_renFootScale);
	}

	for (int set = 0; set < REN_SET_START; set++)
	{
		Ren_Hd_LoadSet(set);
	}

	REN_LOG("HD assets: total load=%.1f ms gpu=%.1f MiB textures=%d\n",
	        (double)(SDL_GetPerformanceCounter() - allStart) * 1000.0 / (double)SDL_GetPerformanceFrequency(), (double)s_renGpuBytes / (1024.0 * 1024.0),
	        s_renGpuTextures);
}

// Exhaust pipe mouth of the HD kart, in classic instance-local units
// (same fit as the kart drawn by Ren_Hd_DrawActor). side: 0 = +X, 1 = -X.
internal int Ren_Hd_ExhaustClassicLocal(int set, int side, float out[3])
{
	const struct RenAssets *a;
	float wheelbase, k;

	if (set < 0 || set >= REN_SET_COUNT)
	{
		return 0;
	}
	a = &s_renSets[set];
	if (!a->kartOk || !a->exhaustOk)
	{
		return 0;
	}
	wheelbase = fabsf(a->wheelCenter[REN_WHEEL_FL].z - a->wheelCenter[REN_WHEEL_RL].z);
	k = (73.75f / (wheelbase > 1e-3f ? wheelbase : 1.0f)) * s_renFitScale * Ren_Hd_SetScale(set);
	out[0] = a->exhaust[side].x * k;
	out[1] = a->exhaust[side].y * k + s_renFitY;
	out[2] = a->exhaust[side].z * k + s_renFitZ;
	return 1;
}

internal void Ren_Hd_OnModeChanged(void)
{
	if (g_ren.mode == REN_MODE_HD)
	{
		Ren_Hd_EnsureAssets();
	}
	if (g_window != NULL)
	{
		SDL_SetWindowTitle(g_window, g_ren.mode == REN_MODE_HD ? REN_GAME_TITLE : REN_GAME_TITLE " - CLASSIC");
	}
}

int Ren_HdActive(void)
{
	return s_renHdInit && (g_ren.mode == REN_MODE_HD);
}

void Ren_FrameBegin(void)
{
	g_renPreciseEnabled = Ren_HdActive() && g_ren.hdEnvironment && g_ren.hdSubpixel;
	Ren_Precise_NextFrame();
	if (s_renStats.actors > 0)
	{
		s_renStats.totalTriangles += (unsigned long long)s_renStats.triangles;
		s_renStats.totalDrawCalls += (unsigned long long)s_renStats.drawCalls;
		s_renStats.totalActors += (unsigned long long)s_renStats.actors;
		s_renStats.frames++;
	}
	s_renStats.drawCalls = 0;
	s_renStats.triangles = 0;
	s_renStats.actors = 0;
}

void Ren_Init(void)
{
	local_persist const float cube[] = {
	    0, 0, 0, 1, 0, 0, 1, 0, 0, 1, 1, 0, 1, 1, 0, 0, 1, 0, 0, 1, 0, 0, 0, 0, 0, 0, 1, 1, 0, 1, 1, 0, 1, 1, 1, 1,
	    1, 1, 1, 0, 1, 1, 0, 1, 1, 0, 0, 1, 0, 0, 0, 0, 0, 1, 1, 0, 0, 1, 0, 1, 1, 1, 0, 1, 1, 1, 0, 1, 0, 0, 1, 1,
	    // axes: X, Y, Z from origin
	    0, 0, 0, 1, 0, 0, 0, 0, 0, 0, 1, 0, 0, 0, 0, 0, 0, 1,
	};

	s_renLineProg = Ren_Hd_Compile("#version 330 core\nlayout(location=0) in vec3 aPos;uniform mat4 uMvp;void main(){gl_Position=uMvp*vec4(aPos,1.0);}",
	                               "#version 330 core\nuniform vec4 uColor;out vec4 o;void main(){o=uColor;}");
	s_renLineMvp = glGetUniformLocation(s_renLineProg, "uMvp");
	s_renLineColor = glGetUniformLocation(s_renLineProg, "uColor");
	glGenVertexArrays(1, &s_renBoxVao);
	glGenBuffers(1, &s_renBoxVbo);
	glBindVertexArray(s_renBoxVao);
	glBindBuffer(GL_ARRAY_BUFFER, s_renBoxVbo);
	glBufferData(GL_ARRAY_BUFFER, sizeof(cube), cube, GL_STATIC_DRAW);
	glEnableVertexAttribArray(0);
	glVertexAttribPointer(0, 3, GL_FLOAT, GL_FALSE, 3 * sizeof(float), (void *)0);
	glBindVertexArray(0);
	glBindBuffer(GL_ARRAY_BUFFER, 0);

	s_renPbrProg = Ren_Hd_Compile(s_renPbrVs, s_renPbrFs);
	if (s_renPbrProg != 0)
	{
		s_renU.world = glGetUniformLocation(s_renPbrProg, "uWorld");
		s_renU.view = glGetUniformLocation(s_renPbrProg, "uView");
		s_renU.camPos = glGetUniformLocation(s_renPbrProg, "uCamPos");
		s_renU.proj = glGetUniformLocation(s_renPbrProg, "uProj");
		s_renU.joints = glGetUniformLocation(s_renPbrProg, "uJoints");
		s_renU.skinned = glGetUniformLocation(s_renPbrProg, "uSkinned");
		s_renU.base = glGetUniformLocation(s_renPbrProg, "uBase");
		s_renU.normal = glGetUniformLocation(s_renPbrProg, "uNormal");
		s_renU.orm = glGetUniformLocation(s_renPbrProg, "uOrm");
		s_renU.fx = glGetUniformLocation(s_renPbrProg, "uFx");
		s_renU.keyDir = glGetUniformLocation(s_renPbrProg, "uKeyDir");
		s_renU.keyColor = glGetUniformLocation(s_renPbrProg, "uKeyColor");
		s_renU.fillDir = glGetUniformLocation(s_renPbrProg, "uFillDir");
		s_renU.fillColor = glGetUniformLocation(s_renPbrProg, "uFillColor");
		s_renU.sky = glGetUniformLocation(s_renPbrProg, "uSky");
		s_renU.ground = glGetUniformLocation(s_renPbrProg, "uGround");
		s_renU.up = glGetUniformLocation(s_renPbrProg, "uUp");
		s_renU.alpha = glGetUniformLocation(s_renPbrProg, "uAlpha");
		s_renU.tint = glGetUniformLocation(s_renPbrProg, "uTint");
		s_renU.exposure = glGetUniformLocation(s_renPbrProg, "uExposure");
		s_renU.aoFloor = glGetUniformLocation(s_renPbrProg, "uAoFloor");
		s_renU.shadow = glGetUniformLocation(s_renPbrProg, "uShadow");
		s_renU.toon = glGetUniformLocation(s_renPbrProg, "uToon");
		s_renU.kart = glGetUniformLocation(s_renPbrProg, "uKart");
		s_renU.mat = glGetUniformLocation(s_renPbrProg, "uMat");
		s_renU.mLayer = glGetUniformLocation(s_renPbrProg, "uMLayer");
		s_renU.mScale = glGetUniformLocation(s_renPbrProg, "uMScale");
		s_renU.sceneShadow = glGetUniformLocation(s_renPbrProg, "uSceneShadow");
		s_renU.sceneShadowMat = glGetUniformLocation(s_renPbrProg, "uSceneShadowMat");
		s_renU.sceneShadowOn = glGetUniformLocation(s_renPbrProg, "uSceneShadowOn");
		s_renU.fogCol = glGetUniformLocation(s_renPbrProg, "uFogCol");
		s_renU.fogRange = glGetUniformLocation(s_renPbrProg, "uFogRange");
		s_renU.emissive = glGetUniformLocation(s_renPbrProg, "uEmissive");
		glUseProgram(s_renPbrProg);
		// The PSX renderer owns texture units 0 and 1.
		glUniform1i(s_renU.base, REN_TEX_UNIT0 + 0);
		glUniform1i(s_renU.normal, REN_TEX_UNIT0 + 1);
		glUniform1i(s_renU.orm, REN_TEX_UNIT0 + 2);
		glUniform1i(s_renU.fx, REN_TEX_UNIT0 + 3);
		glUniform1i(glGetUniformLocation(s_renPbrProg, "uMBase"), REN_TEX_UNIT0 + 4);
		glUniform1i(glGetUniformLocation(s_renPbrProg, "uMNrm"), REN_TEX_UNIT0 + 5);
		glUniform1i(glGetUniformLocation(s_renPbrProg, "uMOrm"), REN_TEX_UNIT0 + 6);
		glUniform1i(glGetUniformLocation(s_renPbrProg, "uTBase"), REN_TEX_UNIT0 + 7);
		glUniform1i(glGetUniformLocation(s_renPbrProg, "uTNrm"), REN_TEX_UNIT0 + 8);
		glUniform1i(s_renU.sceneShadow, REN_TEX_UNIT0 + 9);
		glUniform1i(s_renU.sceneShadowOn, 0);
		glUniform4f(s_renU.fogCol, 0.0f, 0.0f, 0.0f, 0.0f);
		glUniform4f(s_renU.fogRange, 2500.0f, 16000.0f, 0.5f, 0.00012f);
		glUniform1i(s_renU.mat, 0);
		glUseProgram(0);
	}

	s_renDefaultTex[REN_TEX_BASE] = Ren_Hd_SolidTexture(200, 200, 200);
	s_renDefaultTex[REN_TEX_NORMAL] = Ren_Hd_SolidTexture(128, 128, 255);
	s_renDefaultTex[REN_TEX_ORM] = Ren_Hd_SolidTexture(255, 150, 0);
	s_renDefaultTex[REN_TEX_FX] = Ren_Hd_SolidTexture(0, 0, 0);

	s_renHdInit = (s_renLineProg != 0) && (s_renPbrProg != 0);
	REN_LOG("init: mode=%s ssaa=%d assets=%s\n", g_ren.mode == REN_MODE_HD ? "hd" : "classic", g_ren.ssaa, s_renAssetRoot);
	if (!s_renHdInit)
	{
		REN_LOG("HD layer disabled (shader failure): running CLASSIC\n");
	}
	Ren_Hd_OnModeChanged();
}

void Ren_Shutdown(void)
{
	if (s_renStats.frames > 0)
	{
		REN_LOG("HD stats: frames=%u avg actors=%.2f avg draw calls=%.2f avg triangles=%.0f\n", s_renStats.frames,
		        (double)s_renStats.totalActors / s_renStats.frames, (double)s_renStats.totalDrawCalls / s_renStats.frames,
		        (double)s_renStats.totalTriangles / s_renStats.frames);
	}
	{
		// process memory high-water mark (Linux)
		FILE *status = fopen("/proc/self/status", "r");
		if (status != NULL)
		{
			char line[256];
			while (fgets(line, sizeof(line), status) != NULL)
			{
				if (strncmp(line, "VmHWM:", 6) == 0 || strncmp(line, "VmRSS:", 6) == 0)
				{
					line[strcspn(line, "\n")] = '\0';
					REN_LOG("memory %s\n", line);
				}
			}
			fclose(status);
		}
	}
	REN_LOG("HD GPU memory (models + textures): %.1f MiB\n", (double)s_renGpuBytes / (1024.0 * 1024.0));
	if (s_renHdInit)
	{
		Ren_Hd_FreeAssets();
		for (int i = 0; i < REN_TEX_COUNT; i++)
		{
			glDeleteTextures(1, &s_renDefaultTex[i]);
		}
		glDeleteProgram(s_renPbrProg);
		glDeleteProgram(s_renLineProg);
		glDeleteBuffers(1, &s_renBoxVbo);
		glDeleteVertexArrays(1, &s_renBoxVao);
		s_renHdInit = 0;
	}
}

// ---------------------------------------------------------------- transforms

// PSX GTE projection (sx = H*x/z, +y down) as a GL clip matrix; clip.w = view z.
internal RenMat4 Ren_Hd_Projection(const struct RenItem *item, float zNear, float zFar)
{
	RenMat4 p = {{0}};
	p.m[0] = 2.0f * item->projH / (float)item->rectW;
	p.m[5] = -2.0f * item->projH / (float)item->rectH;
	p.m[10] = (zFar + zNear) / (zFar - zNear);
	p.m[11] = 1.0f;
	p.m[14] = -2.0f * zFar * zNear / (zFar - zNear);
	return p;
}

// classic instance-local units -> lighting ("world") space
internal RenMat4 Ren_Hd_World(const struct RenItem *item)
{
	RenMat4 w = RenM4Identity();
	for (int row = 0; row < 3; row++)
	{
		for (int col = 0; col < 4; col++)
		{
			w.m[col * 4 + row] = item->world[row][col];
		}
	}
	return w;
}

internal void Ren_Hd_ViewOf(const struct RenItem *item, float *view9, float *camPos3)
{
	if (item->screenSpace)
	{
		// Screen-space instances (menus) already carry a view-space matrix.
		const float identity[9] = {1, 0, 0, 0, 1, 0, 0, 0, 1};
		memcpy(view9, identity, sizeof(identity));
		camPos3[0] = camPos3[1] = camPos3[2] = 0.0f;
		return;
	}
	for (int row = 0; row < 3; row++)
	{
		for (int col = 0; col < 3; col++)
		{
			view9[col * 3 + row] = item->view[row][col];
		}
		camPos3[row] = item->camPos[row];
	}
}

internal void Ren_Hd_SetViewport(const struct RenItem *item, int ofsX, int ofsY, int dispX, int dispY)
{
	float sx, sy;
	int tw, th;
	NativeRenderer_GetMainTargetScale(&sx, &sy);
	NativeRenderer_GetMainTargetSize(&tw, &th);
	{
		float x = (float)(ofsX - dispX) * sx;
		const float yTop = (float)(ofsY - dispY) * sy;
		float w = (float)item->rectW * sx;
		if (Ren_WideWindowed(item->rectW))
		{
			// menu preview window: narrowed as a whole around the screen centre
			const float k = Ren_WideFactor();
			x = (float)tw * 0.5f + (x - (float)tw * 0.5f) * k;
			w *= k;
		}
		const float h = (float)item->rectH * sy;
		const int ix = (int)(x + 0.5f);
		const int iy = (int)((float)th - yTop - h + 0.5f);
		const int iw = (int)(w + 0.5f);
		const int ih = (int)(h + 0.5f);
		glViewport(ix, iy, iw, ih);
		glScissor(ix, iy, iw, ih);
	}
}

internal void Ren_Hd_DrawBox(const struct RenItem *item, RenMat4 proj)
{
	const RenVec3 mn = RenV3(item->classicMin[0], item->classicMin[1], item->classicMin[2]);
	const RenVec3 size = RenV3(item->classicMax[0] - mn.x, item->classicMax[1] - mn.y, item->classicMax[2] - mn.z);
	RenMat4 world = Ren_Hd_World(item);
	RenMat4 view = RenM4Identity();
	float view9[9];
	float cam[3];
	RenMat4 mv;
	RenMat4 mvp;
	RenMat4 axes;

	Ren_Hd_ViewOf(item, view9, cam);
	for (int col = 0; col < 3; col++)
	{
		for (int row = 0; row < 3; row++)
		{
			view.m[col * 4 + row] = view9[col * 3 + row];
		}
	}
	mv = RenM4Mul(view, RenM4Mul(RenM4Translate(RenV3(-cam[0], -cam[1], -cam[2])), world));
	mvp = RenM4Mul(proj, RenM4Mul(mv, RenM4Mul(RenM4Translate(mn), RenM4Scale(size))));
	axes = RenM4Mul(proj, RenM4Mul(mv, RenM4Scale(RenV3(60, 60, 60))));

	glUseProgram(s_renLineProg);
	glBindVertexArray(s_renBoxVao);
	glDisable(GL_DEPTH_TEST);
	glDisable(GL_BLEND);
	glUniformMatrix4fv(s_renLineMvp, 1, GL_FALSE, mvp.m);
	glUniform4f(s_renLineColor, 1.0f, 1.0f, 0.0f, 1.0f);
	glDrawArrays(GL_LINES, 0, 24);
	glUniformMatrix4fv(s_renLineMvp, 1, GL_FALSE, axes.m);
	glUniform4f(s_renLineColor, 1.0f, 0.0f, 0.0f, 1.0f);
	glDrawArrays(GL_LINES, 24, 2);
	glUniform4f(s_renLineColor, 0.0f, 1.0f, 0.0f, 1.0f);
	glDrawArrays(GL_LINES, 26, 2);
	glUniform4f(s_renLineColor, 0.2f, 0.4f, 1.0f, 1.0f);
	glDrawArrays(GL_LINES, 28, 2);
}

// ----------------------------------------------------------------- animation

internal struct RenActor *Ren_Hd_ActorFor(int key, unsigned serial)
{
	struct RenActor *freeSlot = NULL;
	struct RenActor *oldest = &s_renActors[0];

	for (int i = 0; i < REN_ACTOR_MAX; i++)
	{
		struct RenActor *actor = &s_renActors[i];
		if (actor->used && actor->key == key)
		{
			// An actor that was not drawn for a while restarts from a clean state.
			if (serial - actor->lastSeenSerial > 90u)
			{
				memset(actor, 0, sizeof(*actor));
				actor->used = 1;
				actor->key = key;
			}
			actor->lastSeenSerial = serial;
			return actor;
		}
		if (!actor->used && freeSlot == NULL)
		{
			freeSlot = actor;
		}
		if (actor->lastSeenSerial < oldest->lastSeenSerial)
		{
			oldest = actor;
		}
	}

	if (freeSlot == NULL)
	{
		freeSlot = oldest;
	}
	memset(freeSlot, 0, sizeof(*freeSlot));
	freeSlot->used = 1;
	freeSlot->key = key;
	freeSlot->lastSeenSerial = serial;
	return freeSlot;
}

// Analytic two-bone IK in model space. Rewrites the local rotations of the
// upper and lower bones so that the end joint reaches `target`, with the elbow
// pushed towards `pole`. `endRot` is an extra model-space rotation
// applied to the end joint (the hand follows the steering wheel).
internal void Ren_Hd_TwoBoneIK(const struct RenModel *skel, struct RenNode *pose, RenMat4 *globals, int nUpper, int nLower, int nEnd, RenVec3 target,
                               RenVec3 pole, RenQuat endRot, float weight)
{
	RenVec3 a, b, c, dir, bend, newB, newC;
	float lab, lcb, dist, cosA, sinA;
	RenQuat upperG, lowerG, endG, parentG, q1, q2, newUpperG, newLowerG, newEndG;

	if (nUpper < 0 || nLower < 0 || nEnd < 0 || weight <= 0.001f)
	{
		return;
	}
	weight = RenClamp(weight, 0.0f, 1.0f);

	a = RenM4Pos(globals[nUpper]);
	b = RenM4Pos(globals[nLower]);
	c = RenM4Pos(globals[nEnd]);
	target = RenV3Lerp(c, target, weight);

	lab = RenV3Len(RenV3Sub(b, a));
	lcb = RenV3Len(RenV3Sub(c, b));
	if (lab < 1e-4f || lcb < 1e-4f)
	{
		return;
	}
	dist = RenClamp(RenV3Len(RenV3Sub(target, a)), fabsf(lab - lcb) + 1e-3f, (lab + lcb) * 0.998f);
	dir = RenV3Norm(RenV3Sub(target, a));
	if (RenV3Len(dir) < 0.5f)
	{
		return;
	}

	// The elbow goes where the pole says (outwards and down for a driver). The
	// pose it had before is only a fallback: animation clips leave the elbows
	// tucked in front of the chest, which reads as arms bent inwards.
	bend = RenV3Sub(pole, RenV3Scale(dir, RenV3Dot(pole, dir)));
	if (RenV3Len(bend) < 0.05f)
	{
		bend = RenV3Sub(RenV3Sub(b, a), RenV3Scale(dir, RenV3Dot(RenV3Sub(b, a), dir)));
	}
	bend = RenV3Norm(bend);

	cosA = RenClamp((lab * lab + dist * dist - lcb * lcb) / (2.0f * lab * dist), -1.0f, 1.0f);
	sinA = sqrtf(fmaxf(0.0f, 1.0f - cosA * cosA));
	newB = RenV3Add(a, RenV3Add(RenV3Scale(dir, lab * cosA), RenV3Scale(bend, lab * sinA)));
	newC = RenV3Add(a, RenV3Scale(dir, dist));

	upperG = RenQFromM4(globals[nUpper]);
	lowerG = RenQFromM4(globals[nLower]);
	endG = RenQFromM4(globals[nEnd]);
	parentG = (pose[nUpper].parent >= 0) ? RenQFromM4(globals[pose[nUpper].parent]) : RenQIdentity();

	q1 = RenQFromTo(RenV3Norm(RenV3Sub(b, a)), RenV3Norm(RenV3Sub(newB, a)));
	q2 = RenQFromTo(RenV3Norm(RenQRotate(q1, RenV3Sub(c, b))), RenV3Norm(RenV3Sub(newC, newB)));

	newUpperG = RenQNorm(RenQMul(q1, upperG));
	newLowerG = RenQNorm(RenQMul(q2, RenQMul(q1, lowerG)));
	newEndG = RenQNorm(RenQMul(RenQNlerp(RenQIdentity(), endRot, weight), endG));

	pose[nUpper].r = RenQNorm(RenQMul(RenQConj(parentG), newUpperG));
	pose[nLower].r = RenQNorm(RenQMul(RenQConj(newUpperG), newLowerG));
	pose[nEnd].r = RenQNorm(RenQMul(RenQConj(newLowerG), newEndG));

	Ren_Model_ComputeGlobals(skel, pose, globals);
}

internal float Ren_Hd_Approach(float current, float target, float *velocity, float smoothTime, float dt)
{
	if (dt <= 0.0f)
	{
		return current;
	}
	return RenDamp(current, target, velocity, smoothTime, dt);
}

internal void Ren_Hd_SetLayer(struct RenActor *actor, int layer, float target, float smoothTime, float dt)
{
	if (s_renLayerOneShot[layer])
	{
		if (target > 0.5f && !actor->layerOn[layer])
		{
			actor->layerT[layer] = 0.0f;
		}
	}
	actor->layerOn[layer] = target > 0.5f;
	actor->w[layer] = RenClamp(Ren_Hd_Approach(actor->w[layer], target, &actor->wVel[layer], smoothTime, dt), 0.0f, 1.0f);
	actor->layerT[layer] += dt;
}

// Advances the actor's presentation state from the (read-only) driver state.
// Time comes from the game's own frame clock so pauses freeze the animation
// and captures are reproducible.
// REN_LOG_POSE=<file>: joints of the arms and head in classic model units, with the animation frame they stand for.
internal void Ren_Hd_LogPose(const struct RenActor *actor, const struct RenItem *item, RenMat4 kartWorld)
{
	local_persist FILE *log;
	local_persist int init;
	const struct RenAssets *a = &s_renSets[item->set];
	const RenMat4 local = RenM4Mul(RenM4InverseAffine(Ren_Hd_World(item)), RenM4Mul(kartWorld, RenM4Mul(actor->bodyLocal, a->crashToKart)));
	if (!init)
	{
		const char *path = getenv("REN_LOG_POSE");
		init = 1;
		log = (path != NULL) ? fopen(path, "w") : NULL;
	}
	if (log == NULL || !actor->poseValid || a->nHead < 0 || item->poseClip[0] == '\0')
	{
		return;
	}
	fprintf(log, "%u %d %s %.4f %d", item->input.frameSerial, item->set, item->poseClip, item->poseAt, actor->classicPose);
	for (int j = 0; j < 7; j++)
	{
		const int side = (j - 1) & 1;
		const int node = (j == 0) ? a->nHead : (j < 3) ? a->nUpperArm[side] : (j < 5) ? a->nForeArm[side] : a->nGrip[side];
		RenVec3 v = RenV3(0, 0, 0);
		if (node >= 0)
		{
			v = RenM4Point(local, RenM4Pos(actor->jointGlobals[node]));
		}
		fprintf(log, " %.2f %.2f %.2f", v.x, v.y, v.z);
	}
	fprintf(log, "\n");
	fflush(log);
}

internal void Ren_Hd_UpdateActor(struct RenActor *actor, const struct RenItem *item)
{
	const struct RenPoseClip *classic;
	const struct RenAssets *a = &s_renSets[item->set];
	const struct RenActorInput *in = &item->input;
	const float dt = in->paused ? 0.0f : RenClamp(in->dtMs * 0.001f, 0.0f, 0.1f);
	const int air = in->hasDriver && ((in->actions & 0x00080000u) != 0);
	const int turbo = in->hasDriver && (((in->actions & 0x200u) != 0) || in->reserves > 0);
	const float steerTarget = RenClamp((float)in->wheelRotation / 64.0f, -1.0f, 1.0f);
	const float speedUnits = (float)in->speed / 256.0f * 30.0f; // classic units per second
	const float speedFrac = RenClamp(fabsf((float)in->speedApprox) / 13500.0f, 0.0f, 1.5f);
	float accelTarget = 0.0f;
	float steerL, steerR;
	int hit, spin, drifting, driftDir;
	int finished, victory;

	actor->time += dt;
	classic = Ren_Pose_Find(&a->poses, item->poseClip);
	actor->classicPose = 0;

	if (dt > 0.0f)
	{
		const float rawAccel = ((float)in->speed - actor->prevSpeed) / (dt * 30.0f); // per 30 Hz frame
		accelTarget = RenClamp(rawAccel / 220.0f, -1.0f, 1.0f);
		actor->prevSpeed = (float)in->speed;
	}
	actor->steer = Ren_Hd_Approach(actor->steer, steerTarget, &actor->steerVel, 0.07f, dt);
	actor->accel = Ren_Hd_Approach(actor->accel, accelTarget, &actor->accelVel, 0.18f, dt);

	// Vertical bob: follows changes of vertical speed (bumps, landings).
	if (dt > 0.0f)
	{
		const float jolt = RenClamp(((float)in->velY - actor->prevVelY) / 2600.0f, -1.5f, 1.5f);
		actor->bobVel -= jolt * 5.0f;
		actor->bob = RenSpring(actor->bob, 0.0f, &actor->bobVel, 190.0f, 15.0f, dt);
		actor->bob = RenClamp(actor->bob, -1.0f, 1.0f);
		actor->prevVelY = (float)in->velY;
	}

	// Wheels: roll with ground speed. The classic tyres are an animated sprite,
	// so there is no simulation value to match; rate is derived from speed.
	actor->wheelSpin += (speedUnits * dt) / 15.0f * 0.45f;
	actor->wheelSpin = fmodf(actor->wheelSpin, 6.2831853f * 64.0f);

	hit = in->hasDriver && (in->kartState == KS_CRASHING || in->kartState == KS_BLASTED || in->kartState == KS_MASK_GRABBED);
	spin = in->hasDriver && (in->kartState == KS_SPINNING);
	drifting = in->hasDriver && (in->kartState == KS_DRIFTING);
	driftDir = (in->multDrift != 0) ? (in->multDrift > 0 ? 1 : -1) : (steerTarget >= 0.0f ? 1 : -1);
	finished = in->hasDriver && in->raceEnded && ((in->actions & 0x02000000u) != 0);
	victory = finished && (in->driverRank >= 0) && (in->driverRank <= 2);

	if (actor->prevKartState != in->kartState)
	{
		if ((actor->prevKartState == KS_SPINNING || actor->prevKartState == KS_CRASHING || actor->prevKartState == KS_BLASTED) && in->kartState == KS_NORMAL)
		{
			actor->recoverTimer = 0.6f;
		}
		actor->prevKartState = in->kartState;
	}
	if (actor->wasAir && !air)
	{
		actor->landTimer = 0.35f;
	}
	if (!actor->wasAir && air)
	{
		actor->jumpTimer = 0.3f;
	}
	actor->wasAir = air;
	actor->landTimer = fmaxf(0.0f, actor->landTimer - dt);
	actor->recoverTimer = fmaxf(0.0f, actor->recoverTimer - dt);
	actor->jumpTimer = fmaxf(0.0f, actor->jumpTimer - dt);

	steerL = RenClamp(actor->steer, 0.0f, 1.0f);
	steerR = RenClamp(-actor->steer, 0.0f, 1.0f);

	// Steering layers take their weight directly (already smoothed above).
	actor->w[REN_L_STEER_L] = drifting ? 0.0f : steerL;
	actor->w[REN_L_STEER_R] = drifting ? 0.0f : steerR;
	actor->layerT[REN_L_STEER_L] += dt;
	actor->layerT[REN_L_STEER_R] += dt;
	Ren_Hd_SetLayer(actor, REN_L_ACCEL, RenClamp(actor->accel * 1.4f, 0.0f, 1.0f) * (in->hasDriver ? 1.0f : 0.0f), 0.12f, dt);
	Ren_Hd_SetLayer(actor, REN_L_BRAKE, RenClamp(-actor->accel * 1.6f, 0.0f, 1.0f) * (speedFrac > 0.05f ? 1.0f : 0.0f), 0.12f, dt);
	Ren_Hd_SetLayer(actor, REN_L_DRIFT_L, (drifting && driftDir > 0) ? 1.0f : 0.0f, 0.10f, dt);
	Ren_Hd_SetLayer(actor, REN_L_DRIFT_R, (drifting && driftDir < 0) ? 1.0f : 0.0f, 0.10f, dt);
	Ren_Hd_SetLayer(actor, REN_L_TURBO, turbo ? 1.0f : 0.0f, 0.10f, dt);
	Ren_Hd_SetLayer(actor, REN_L_JUMP, (actor->jumpTimer > 0.0f) ? 1.0f : 0.0f, 0.06f, dt);
	Ren_Hd_SetLayer(actor, REN_L_FALL, (air && actor->jumpTimer <= 0.0f) ? 1.0f : 0.0f, 0.12f, dt);
	Ren_Hd_SetLayer(actor, REN_L_LAND, (actor->landTimer > 0.0f) ? 1.0f : 0.0f, 0.05f, dt);
	Ren_Hd_SetLayer(actor, REN_L_HIT, hit ? 1.0f : 0.0f, 0.06f, dt);
	Ren_Hd_SetLayer(actor, REN_L_SPIN, spin ? 1.0f : 0.0f, 0.08f, dt);
	Ren_Hd_SetLayer(actor, REN_L_RECOVER, (actor->recoverTimer > 0.0f) ? 1.0f : 0.0f, 0.08f, dt);
	Ren_Hd_SetLayer(actor, REN_L_VICTORY, victory ? 1.0f : 0.0f, 0.2f, dt);
	Ren_Hd_SetLayer(actor, REN_L_DEFEAT, (finished && !victory) ? 1.0f : 0.0f, 0.2f, dt);
	// Menus (character select turntable): the driver simply sits with both hands
	// on the wheel, like the original. The "present" wave is only used on request.
	Ren_Hd_SetLayer(actor, REN_L_PRESENT, 0.0f, 0.2f, dt);
	{
		// test hook (visual only): REN_FORCE_LAYER=hit|spin|victory|defeat holds that layer on
		const char *force = getenv("REN_FORCE_LAYER");
		if (force != NULL)
		{
			const int layer = !strcmp(force, "hit") ? REN_L_HIT : !strcmp(force, "spin") ? REN_L_SPIN : !strcmp(force, "victory") ? REN_L_VICTORY : !strcmp(force, "defeat") ? REN_L_DEFEAT : -1;
			if (layer >= 0)
			{
				Ren_Hd_SetLayer(actor, layer, 1.0f, 0.2f, dt);
			}
		}
	}
	if (!in->hasDriver || in->mainMenu)
	{
		actor->steer = 0.0f;
		actor->steerVel = 0.0f;
	}

	// Developer aid for reviewing a single animation layer in-game.
	{
		local_persist int forced = -2;
		if (forced == -2)
		{
			const char *name = getenv("REN_FORCE_LAYER");
			forced = -1;
			for (int l = 0; name != NULL && l < REN_L_COUNT; l++)
			{
				if (strcmp(name, s_renLayerClip[l]) == 0)
				{
					forced = l;
				}
			}
			if (name != NULL && strcmp(name, "none") == 0)
			{
				forced = REN_L_COUNT;
			}
		}
		if (forced >= 0)
		{
			for (int l = 0; l < REN_L_COUNT; l++)
			{
				actor->w[l] = (l == forced) ? 1.0f : 0.0f;
			}
			if (forced == REN_L_STEER_L || forced == REN_L_DRIFT_L)
			{
				actor->steer = 1.0f;
			}
			if (forced == REN_L_STEER_R || forced == REN_L_DRIFT_R)
			{
				actor->steer = -1.0f;
			}
		}
	}

	// Head looks into the corner, a touch late; pitches with acceleration.
	actor->headYaw = RenSpring(actor->headYaw, actor->steer * 0.32f, &actor->headYawVel, 70.0f, 13.0f, dt > 0.0f ? dt : 0.0f);
	actor->headPitch = RenSpring(actor->headPitch, -actor->accel * 0.12f + actor->bob * 0.10f, &actor->headPitchVel, 90.0f, 12.0f, dt > 0.0f ? dt : 0.0f);
	actor->headYaw = RenClamp(actor->headYaw, -0.6f, 0.6f);
	actor->headPitch = RenClamp(actor->headPitch, -0.4f, 0.4f);
	if (item->riderPosed)
	{
		actor->headYaw = item->riderYaw;
		actor->headPitch = item->riderPitch;
	}

	// ---- kart moving parts (kart space)
	{
		const float steerAngle = actor->steer * 0.42f; // front wheel yaw, radians
		for (int w = 0; w < 4; w++)
		{
			const RenQuat spinQ = RenQAxisAngle(RenV3(1, 0, 0), actor->wheelSpin);
			const RenQuat yawQ = (w < 2) ? RenQAxisAngle(RenV3(0, 1, 0), steerAngle) : RenQIdentity();
			actor->wheelLocal[w] = RenM4FromTRS(a->wheelCenter[w], RenQMul(yawQ, spinQ), RenV3(1, 1, 1));
		}
		// The axis points at the driver, so a positive angle is counter-clockwise
		// from the seat: a left turn. Hands keep a fixed grip, so the rim is
		// limited to 3/4 of the authored lock to stay within arm reach.
		actor->steeringLocal = RenM4FromTRS(a->steerCenter, RenQAxisAngle(a->steerAxis, actor->steer * 0.75f * (a->steerLockRad > 0.0f ? a->steerLockRad : 1.35f)), RenV3(1, 1, 1));
	}

	// ---- sprung mass: purely visual weight transfer of the body over the wheels
	{
		const float sdt = dt > 0.0f ? dt : 0.0f;
		const RenVec3 pivot = RenV3(0.0f, 0.21f, 0.0f);
		// leans out of the corner with speed, dives under braking, squats on throttle
		const float rollTarget = -actor->steer * RenClamp(speedFrac, 0.0f, 1.0f) * 0.045f;
		float pitch, heave, t, vib;
		actor->roll = RenSpring(actor->roll, rollTarget, &actor->rollVel, 110.0f, 14.0f, sdt);
		actor->roll = RenClamp(actor->roll, -0.07f, 0.07f);
		pitch = RenClamp(-actor->accel * 0.022f + actor->bob * 0.030f, -0.05f, 0.05f);
		heave = RenClamp(-fabsf(actor->bob) * 0.022f, -0.03f, 0.0f);
		// engine: two incommensurate frequencies, louder on throttle, never a clean sine
		t = actor->time;
		vib = (sinf(t * 61.0f) * 0.6f + sinf(t * 97.3f + 1.3f) * 0.4f) * (0.0009f + 0.0011f * RenClamp(speedFrac, 0.0f, 1.0f));
		if (item->kind != REN_ACTOR_CRASH_KART || in->paused)
		{
			vib = 0.0f;
		}
		actor->bodyLocal = RenM4Mul(RenM4Translate(RenV3(0.0f, pivot.y + heave + vib, 0.0f)),
		                            RenM4Mul(RenM4FromTRS(RenV3(0, 0, 0), RenQMul(RenQAxisAngle(RenV3(0, 0, 1), actor->roll), RenQAxisAngle(RenV3(1, 0, 0), pitch)), RenV3(1, 1, 1)),
		                                     RenM4Translate(RenV3(0.0f, -pivot.y, 0.0f))));
		if (item->kind == REN_ACTOR_CRASH_FOOT)
		{
			actor->bodyLocal = RenM4Identity();
		}
	}

	// Diagnostic: REN_LOG_MOTION=<file> writes the visual-only state of each actor.
	{
		local_persist FILE *motionLog;
		local_persist int motionInit;
		if (!motionInit)
		{
			const char *path = getenv("REN_LOG_MOTION");
			motionInit = 1;
			motionLog = (path != NULL) ? fopen(path, "w") : NULL;
		}
		if (motionLog != NULL)
		{
			fprintf(motionLog, "%u %d %.1f %.4f %.4f %.4f %.4f %.4f %d %d %.1f %.1f %.1f\n", in->frameSerial, item->actorKey, in->dtMs, actor->bob, actor->roll, actor->accel, actor->steer,
			        actor->wheelSpin, in->speed, in->velY, item->world[0][3], item->world[1][3], item->world[2][3]);
		}
	}

	// ---- standing character (podium, garage): authored clip only
	if (a->crashOk && item->kind == REN_ACTOR_CRASH_FOOT)
	{
		struct RenNode pose[REN_MAX_NODES];
		const struct RenModel *skel = &a->skeleton;
		const struct RenClip *clip = a->standClip[(item->footClip >= 0 && item->footClip < 3) ? item->footClip : 0];
		if (clip == NULL)
		{
			clip = a->standClip[0];
		}
		memcpy(pose, skel->nodes, sizeof(struct RenNode) * (size_t)skel->nodeCount);
		Ren_Clip_Sample(clip, actor->time, 1, pose, skel->nodeCount);
		if (classic != NULL)
		{
			(void)Ren_Pose_Apply(&a->poses, classic, item->poseAt, skel, pose, -1, RenQIdentity(), actor->jointGlobals);
			actor->classicPose = 1;
		}
		else
		{
			Ren_Model_ComputeGlobals(skel, pose, actor->jointGlobals);
		}
		actor->poseValid = 1;
		return;
	}

	// ---- character pose
	if (a->crashOk)
	{
		struct RenNode pose[REN_MAX_NODES];
		struct RenNode layerPose[REN_MAX_NODES];
		const struct RenModel *skel = &a->skeleton;
		float armsFree;

		memcpy(pose, skel->nodes, sizeof(struct RenNode) * (size_t)skel->nodeCount);
		Ren_Clip_Sample(a->idleClip, actor->time, 1, pose, skel->nodeCount);

		if (classic != NULL)
		{
			// the original animation is the whole performance: no layers, springs or inverse kinematics on top
			const RenQuat look = RenQMul(RenQAxisAngle(RenV3(0, 1, 0), item->riderPosed ? item->riderYaw : 0.0f), RenQMul(RenQAxisAngle(RenV3(1, 0, 0), item->riderPosed ? item->riderPitch : 0.0f), RenQAxisAngle(RenV3(0, 0, 1), item->riderPosed ? item->riderRoll : 0.0f)));
			const float turn = Ren_Pose_Apply(&a->poses, classic, item->poseAt, skel, pose, a->nHead, look, actor->jointGlobals);
			actor->steeringLocal = RenM4FromTRS(RenV3Add(a->steerCenter, a->poses.wheelOffset), RenQAxisAngle(a->steerAxis, turn), RenV3(1, 1, 1));
			actor->poseValid = 1;
			actor->classicPose = 1;
			return;
		}

		for (int l = 0; l < REN_L_COUNT; l++)
		{
			if (actor->w[l] <= 0.002f || a->layerClip[l] == NULL)
			{
				continue;
			}
			memcpy(layerPose, skel->nodes, sizeof(struct RenNode) * (size_t)skel->nodeCount);
			Ren_Clip_Sample(a->layerClip[l], s_renLayerOneShot[l] ? actor->layerT[l] : actor->time, !s_renLayerOneShot[l], layerPose, skel->nodeCount);
			Ren_Pose_Blend(pose, layerPose, skel->nodeCount, RenSmooth(actor->w[l]));
		}

		// Secondary motion.
		if (a->nHead >= 0)
		{
			const RenQuat yaw = RenQAxisAngle(RenV3(0, 1, 0), actor->headYaw * 0.65f);
			const RenQuat pitch = RenQAxisAngle(RenV3(1, 0, 0), actor->headPitch);
			pose[a->nHead].r = RenQNorm(RenQMul(pose[a->nHead].r, RenQMul(yaw, pitch)));
		}
		if (a->nNeck >= 0)
		{
			pose[a->nNeck].r = RenQNorm(RenQMul(pose[a->nNeck].r, RenQAxisAngle(RenV3(0, 1, 0), actor->headYaw * 0.35f)));
		}
		if (a->nSpine >= 0)
		{
			// lean into the corner and soak up bumps
			const RenQuat roll = RenQAxisAngle(RenV3(0, 0, 1), -actor->steer * 0.09f * RenClamp(speedFrac * 1.5f, 0.0f, 1.0f));
			const RenQuat pitch = RenQAxisAngle(RenV3(1, 0, 0), actor->bob * 0.07f - actor->accel * 0.05f);
			pose[a->nSpine].r = RenQNorm(RenQMul(pose[a->nSpine].r, RenQMul(roll, pitch)));
		}
		if (a->nPelvis >= 0)
		{
			pose[a->nPelvis].t.y += actor->bob * 0.012f;
		}

		Ren_Model_ComputeGlobals(skel, pose, actor->jointGlobals);

		// Hands stay on the rim unless a full-body reaction owns the arms.
		armsFree = fmaxf(fmaxf(actor->w[REN_L_VICTORY], actor->w[REN_L_DEFEAT]), fmaxf(actor->w[REN_L_HIT], fmaxf(actor->w[REN_L_SPIN], actor->w[REN_L_PRESENT])));
		armsFree = fmaxf(armsFree, actor->w[REN_L_TURBO] * 0.0f);
		if (armsFree < 0.98f)
		{
			const RenMat4 kartToCrash = RenM4InverseAffine(a->crashToKart);
			for (int side = 0; side < 2; side++)
			{
				const RenVec3 gripRest = (side == 0) ? a->gripL : a->gripR;
				// grip point rides on the steering wheel
				const RenVec3 gripKart = RenM4Point(actor->steeringLocal, RenV3Sub(gripRest, a->steerCenter));
				RenVec3 target = RenM4Point(kartToCrash, gripKart);
				// the hand turns with the rim (the driver is modelled in kart space)
				const RenQuat handTurn = RenQFromM4(actor->steeringLocal);
				const RenVec3 gripTarget = target;
				if (a->nGrip[side] >= 0 && a->nHand[side] >= 0 && a->nUpperArm[side] >= 0)
				{
					// the wrist sits behind the palm, on the line from the shoulder to the rim.
					// (The rest-pose palm offset points sideways: subtracting it put the wrist
					// inside the grip and folded the elbows in.)
					const float palm = RenV3Len(RenV3Sub(RenM4Pos(actor->jointGlobals[a->nGrip[side]]), RenM4Pos(actor->jointGlobals[a->nHand[side]])));
					const RenVec3 reach = RenV3Norm(RenV3Sub(target, RenM4Pos(actor->jointGlobals[a->nUpperArm[side]])));
					target = RenV3Sub(target, RenV3Scale(reach, palm));
				}
				{
					// elbow pole: away from the body (this shoulder minus the other one), down and a little back
					RenVec3 out = RenV3(side == 0 ? 1.0f : -1.0f, 0.0f, 0.0f);
					if (a->nUpperArm[0] >= 0 && a->nUpperArm[1] >= 0)
					{
						const RenVec3 across = RenV3Sub(RenM4Pos(actor->jointGlobals[a->nUpperArm[side]]), RenM4Pos(actor->jointGlobals[a->nUpperArm[1 - side]]));
						if (RenV3Len(across) > 1e-4f)
						{
							out = RenV3Norm(across);
						}
					}
					// elbows open outwards (the user's reference: wide arms, never tucked against the body)
					local_persist float poleOut = 1.0f, poleDown = 0.30f, poleBack = 0.15f;
					local_persist int poleRead;
					if (!poleRead)
					{
						poleRead = 1;
						if (getenv("REN_IK_POLE") != NULL)
						{
							sscanf(getenv("REN_IK_POLE"), "%f,%f,%f", &poleOut, &poleDown, &poleBack);
						}
					}
					Ren_Hd_TwoBoneIK(skel, pose, actor->jointGlobals, a->nUpperArm[side], a->nForeArm[side], a->nHand[side], target,
					                 RenV3Add(RenV3Scale(out, poleOut), RenV3(0.0f, -poleDown, -poleBack)), handTurn, 1.0f - RenSmooth(armsFree));
					if (a->nGrip[side] >= 0 && a->nHand[side] >= 0)
					{
						// turn the hand so the palm lands on the rim
						const int nh = a->nHand[side];
						const RenVec3 h = RenM4Pos(actor->jointGlobals[nh]);
						const RenVec3 g = RenM4Pos(actor->jointGlobals[a->nGrip[side]]);
						const RenVec3 want = RenV3Sub(gripTarget, h);
						if (RenV3Len(want) > 1e-4f && RenV3Len(RenV3Sub(g, h)) > 1e-4f)
						{
							const float wgt = 1.0f - RenSmooth(armsFree);
							const RenQuat turn = RenQNlerp(RenQIdentity(), RenQFromTo(RenV3Norm(RenV3Sub(g, h)), RenV3Norm(want)), wgt);
							const RenQuat handG = RenQFromM4(actor->jointGlobals[nh]);
							const RenQuat parentG = (pose[nh].parent >= 0) ? RenQFromM4(actor->jointGlobals[pose[nh].parent]) : RenQIdentity();
							pose[nh].r = RenQNorm(RenQMul(RenQConj(parentG), RenQMul(turn, handG)));
							Ren_Model_ComputeGlobals(skel, pose, actor->jointGlobals);
						}
					}
				}
				if (getenv("REN_DEBUG_IK") != NULL && (item->input.frameSerial % 120u) == 0)
				{
					const RenVec3 h = RenM4Pos(actor->jointGlobals[a->nHand[side]]);
					const RenVec3 g = (a->nGrip[side] >= 0) ? RenM4Pos(actor->jointGlobals[a->nGrip[side]]) : h;
					const RenVec3 u = RenM4Pos(actor->jointGlobals[a->nUpperArm[side]]);
					const RenVec3 e = RenM4Pos(actor->jointGlobals[a->nForeArm[side]]);
					REN_LOG("ik side=%d steer=%.2f gripKart=(%.3f %.3f %.3f) target=(%.3f %.3f %.3f) hand=(%.3f %.3f %.3f) grip=(%.3f %.3f %.3f) shoulder=(%.3f %.3f %.3f) elbow=(%.3f %.3f %.3f)\n",
					        side, actor->steer, gripKart.x, gripKart.y, gripKart.z, target.x, target.y, target.z, h.x, h.y, h.z, g.x, g.y, g.z, u.x, u.y, u.z, e.x, e.y, e.z);
				}
			}
		}
		actor->poseValid = 1;
	}
}

// -------------------------------------------------------------------- drawing

internal void Ren_Hd_BindTextures(const GLuint *textures)
{
	for (int i = 0; i < REN_TEX_COUNT; i++)
	{
		glActiveTexture((GLenum)(GL_TEXTURE0 + REN_TEX_UNIT0 + i));
		glBindTexture(GL_TEXTURE_2D, textures[i]);
	}
	glActiveTexture(GL_TEXTURE0);
}

// ------------------------------------------------------- procedural models
// Geometry built by code (source/renaissance/proc). One RenPrim per joint value
// when splitByJoint is set (rigid parts: kart body, steering wheel, wheels),
// otherwise per material class so foliage can be drawn two-sided.
#include "proc/ren_proc.h"
#include "proc/ren_proc_registry.inc"

internal const RenProcGenDef *Ren_Proc_Find(const char *name)
{
	for (unsigned i = 0; i < sizeof(g_renProcGens) / sizeof(g_renProcGens[0]); i++)
	{
		if (strcmp(g_renProcGens[i].name, name) == 0)
		{
			return &g_renProcGens[i];
		}
	}
	return NULL;
}

internal int Ren_Proc_BuildModel(struct RenModel *model, const RenProcGenDef *def, unsigned seed, int lod, int splitByJoint)
{
	RenProc b;
	int groupCount = 0;
	int groupKey[REN_MAX_PRIMS];

	memset(model, 0, sizeof(*model));
	RenProc_Begin(&b, seed);
	def->gen(&b, seed, lod);
	if (b.vc == 0 || b.ic == 0)
	{
		RenProc_Free(&b);
		return 0;
	}
	snprintf(model->path, sizeof(model->path), "proc:%s", def->name);
	model->bmin = RenV3(1e30f, 1e30f, 1e30f);
	model->bmax = RenV3(-1e30f, -1e30f, -1e30f);

	// groups: by joint (rigid parts) or by "is foliage"
	for (int t = 0; t + 2 < b.ic; t += 3)
	{
		const RenProcVert *v = &b.v[b.idx[t]];
		const int key = splitByJoint ? (int)v->joint[0] : (v->mat == REN_PM_FOLIAGE ? 1 : 0);
		int found = 0;
		for (int g = 0; g < groupCount; g++)
		{
			found |= (groupKey[g] == key);
		}
		if (!found && groupCount < REN_MAX_PRIMS)
		{
			groupKey[groupCount++] = key;
		}
	}
	model->nodeCount = 1;
	for (int g = 0; g < groupCount; g++)
	{
		if (splitByJoint && groupKey[g] + 1 > model->nodeCount)
		{
			model->nodeCount = groupKey[g] + 1;
		}
	}
	for (int n = 0; n < model->nodeCount && n < REN_MAX_NODES; n++)
	{
		snprintf(model->nodes[n].name, sizeof(model->nodes[n].name), "part%d", n);
		model->nodes[n].parent = -1;
		model->nodes[n].r = RenQIdentity();
		model->nodes[n].s = RenV3(1, 1, 1);
		model->order[n] = n;
	}

	for (int g = 0; g < groupCount; g++)
	{
		struct RenPrim *out = &model->prims[model->primCount];
		struct RenVertex *verts = (struct RenVertex *)calloc((size_t)b.vc, sizeof(struct RenVertex));
		u32 *indices = (u32 *)malloc(sizeof(u32) * (size_t)b.ic);
		int *remap = (int *)malloc(sizeof(int) * (size_t)b.vc);
		int vc = 0, ic = 0, foliage = 0;
		GLint previousVao = 0, previousVbo = 0;

		memset(out, 0, sizeof(*out));
		out->bmin = RenV3(1e30f, 1e30f, 1e30f);
		out->bmax = RenV3(-1e30f, -1e30f, -1e30f);
		for (int i = 0; i < b.vc; i++)
		{
			remap[i] = -1;
		}
		for (int t = 0; t + 2 < b.ic; t += 3)
		{
			const RenProcVert *first = &b.v[b.idx[t]];
			const int key = splitByJoint ? (int)first->joint[0] : (first->mat == REN_PM_FOLIAGE ? 1 : 0);
			if (key != groupKey[g])
			{
				continue;
			}
			for (int k = 0; k < 3; k++)
			{
				const int src = (int)b.idx[t + k];
				if (remap[src] < 0)
				{
					const RenProcVert *pv = &b.v[src];
					struct RenVertex *v = &verts[vc];
					memcpy(v->pos, pv->pos, sizeof(v->pos));
					memcpy(v->nrm, pv->nrm, sizeof(v->nrm));
					v->uv[0] = pv->wind; // free channel: sway weight
					v->weights[0] = 1.0f;
					v->color[0] = (u8)(RenClamp(pv->col[0], 0.0f, 1.0f) * 255.0f + 0.5f);
					v->color[1] = (u8)(RenClamp(pv->col[1], 0.0f, 1.0f) * 255.0f + 0.5f);
					v->color[2] = (u8)(RenClamp(pv->col[2], 0.0f, 1.0f) * 255.0f + 0.5f);
					v->color[3] = (u8)((pv->mat + 1) * 32);
					foliage |= (pv->mat == REN_PM_FOLIAGE);
					out->bmin = RenV3(fminf(out->bmin.x, v->pos[0]), fminf(out->bmin.y, v->pos[1]), fminf(out->bmin.z, v->pos[2]));
					out->bmax = RenV3(fmaxf(out->bmax.x, v->pos[0]), fmaxf(out->bmax.y, v->pos[1]), fmaxf(out->bmax.z, v->pos[2]));
					remap[src] = vc++;
				}
				indices[ic++] = (u32)remap[src];
			}
		}
		glGetIntegerv(GL_VERTEX_ARRAY_BINDING, &previousVao);
		glGetIntegerv(GL_ARRAY_BUFFER_BINDING, &previousVbo);
		glGenVertexArrays(1, &out->vao);
		glGenBuffers(1, &out->vbo);
		glGenBuffers(1, &out->ibo);
		glBindVertexArray(out->vao);
		glBindBuffer(GL_ARRAY_BUFFER, out->vbo);
		glBufferData(GL_ARRAY_BUFFER, (GLsizeiptr)((size_t)vc * sizeof(*verts)), verts, GL_STATIC_DRAW);
		glBindBuffer(GL_ELEMENT_ARRAY_BUFFER, out->ibo);
		glBufferData(GL_ELEMENT_ARRAY_BUFFER, (GLsizeiptr)((size_t)ic * sizeof(u32)), indices, GL_STATIC_DRAW);
		glEnableVertexAttribArray(0);
		glVertexAttribPointer(0, 3, GL_FLOAT, GL_FALSE, sizeof(*verts), (void *)offsetof(struct RenVertex, pos));
		glEnableVertexAttribArray(1);
		glVertexAttribPointer(1, 3, GL_FLOAT, GL_FALSE, sizeof(*verts), (void *)offsetof(struct RenVertex, nrm));
		glEnableVertexAttribArray(2);
		glVertexAttribPointer(2, 4, GL_FLOAT, GL_FALSE, sizeof(*verts), (void *)offsetof(struct RenVertex, tan));
		glEnableVertexAttribArray(3);
		glVertexAttribPointer(3, 2, GL_FLOAT, GL_FALSE, sizeof(*verts), (void *)offsetof(struct RenVertex, uv));
		glEnableVertexAttribArray(4);
		glVertexAttribIPointer(4, 4, GL_UNSIGNED_BYTE, sizeof(*verts), (void *)offsetof(struct RenVertex, joints));
		glEnableVertexAttribArray(5);
		glVertexAttribPointer(5, 4, GL_FLOAT, GL_FALSE, sizeof(*verts), (void *)offsetof(struct RenVertex, weights));
		glEnableVertexAttribArray(6);
		glVertexAttribPointer(6, 4, GL_UNSIGNED_BYTE, GL_TRUE, sizeof(*verts), (void *)offsetof(struct RenVertex, color));
		glBindVertexArray((GLuint)previousVao);
		glBindBuffer(GL_ARRAY_BUFFER, (GLuint)previousVbo);

		out->indexCount = ic;
		out->node = splitByJoint ? groupKey[g] : 0;
		out->twoSided = foliage;
		model->primCount++;
		model->triCount += ic / 3;
		model->vertCount += vc;
		model->gpuBytes += (size_t)vc * sizeof(*verts) + (size_t)ic * sizeof(u32);
		s_renGpuBytes += (size_t)vc * sizeof(*verts) + (size_t)ic * sizeof(u32);
		model->bmin = RenV3(fminf(model->bmin.x, out->bmin.x), fminf(model->bmin.y, out->bmin.y), fminf(model->bmin.z, out->bmin.z));
		model->bmax = RenV3(fmaxf(model->bmax.x, out->bmax.x), fmaxf(model->bmax.y, out->bmax.y), fmaxf(model->bmax.z, out->bmax.z));
		free(verts);
		free(indices);
		free(remap);
	}
	model->loaded = 1;
	RenProc_Free(&b);
	return 1;
}

// Diagnostic: REN_PROC_TEST=<generator id> draws that procedural model in
// place of every HD kart+driver (object height = 1.6 kart units).
global_variable struct RenModel s_renProcTest;
global_variable int s_renProcTestState; // 0 = not tried, 1 = ready, -1 = off

internal const struct RenModel *Ren_Proc_TestModel(void)
{
	if (s_renProcTestState == 0)
	{
		const char *name = getenv("REN_PROC_TEST");
		const RenProcGenDef *def = (name != NULL) ? Ren_Proc_Find(name) : NULL;
		s_renProcTestState = -1;
		if (def != NULL && Ren_Proc_BuildModel(&s_renProcTest, def, 1u, g_ren.forceLod > 0 ? g_ren.forceLod : 0, 0))
		{
			s_renProcTestState = 1;
			REN_LOG("procedural test model '%s': %d triangles, %d prims\n", def->name, s_renProcTest.triCount, s_renProcTest.primCount);
		}
		else if (name != NULL)
		{
			REN_LOG("procedural test model '%s' not found\n", name);
		}
	}
	return (s_renProcTestState == 1) ? &s_renProcTest : NULL;
}

internal void Ren_Hd_DrawPrim(const struct RenPrim *prim, RenMat4 world)
{
	glUniformMatrix4fv(s_renU.world, 1, GL_FALSE, world.m);
	glUniform1i(s_renU.skinned, prim->skinned);
	glBindVertexArray(prim->vao);
	if (prim->twoSided)
	{
		const GLboolean cull = glIsEnabled(GL_CULL_FACE);
		glDisable(GL_CULL_FACE);
		glDrawElements(GL_TRIANGLES, prim->indexCount, GL_UNSIGNED_INT, (void *)0);
		if (cull)
		{
			glEnable(GL_CULL_FACE);
		}
	}
	else
	{
		glDrawElements(GL_TRIANGLES, prim->indexCount, GL_UNSIGNED_INT, (void *)0);
	}
	s_renStats.drawCalls++;
	s_renStats.triangles += prim->indexCount / 3;
}

internal int Ren_Hd_SelectLod(const struct RenItem *item, float kartToClassic)
{
	float sx, sy;
	float pixels;
	int lod;

	if (g_ren.forceLod >= 0 && g_ren.forceLod < REN_LOD_COUNT)
	{
		return g_ren.forceLod;
	}

	// Projected height of a ~1.6 kart-unit tall actor, in target pixels.
	NativeRenderer_GetMainTargetScale(&sx, &sy);
	(void)sx;
	pixels = item->projH * (1.6f * kartToClassic * RenV3Len(RenV3(item->world[0][1], item->world[1][1], item->world[2][1]))) / fmaxf(item->viewDepth, 1.0f) * sy;

	if (pixels > 420.0f)
	{
		lod = 0;
	}
	else if (pixels > 190.0f)
	{
		lod = 1;
	}
	else if (pixels > 80.0f)
	{
		lod = 2;
	}
	else
	{
		lod = 3;
	}

	lod += g_ren.lodBias;
	return lod < 0 ? 0 : (lod >= REN_LOD_COUNT ? REN_LOD_COUNT - 1 : lod);
}

int Ren_Cage_Stage(float *zNear, float *zFar);
void Ren_Cage_StageClear(void);
float Ren_Cage_Mouth(void);

internal void Ren_Hd_DrawActorGeometry(const struct RenItem *item, const struct RenActor *actor, int lod, RenMat4 kartWorld)
{
	const struct RenAssets *a = &s_renSets[item->set];
	const struct RenModel *kart = &a->kart[lod];
	RenMat4 globals[REN_MAX_NODES];

	{
		const struct RenModel *test = Ren_Proc_TestModel();
		if (test != NULL)
		{
			const float h = fmaxf(test->bmax.y - test->bmin.y, 0.01f);
			const RenMat4 w = RenM4Mul(kartWorld, RenM4Scale(RenV3(1.6f / h, 1.6f / h, 1.6f / h)));
			Ren_Hd_BindTextures(s_renDefaultTex);
			for (int p = 0; p < test->primCount; p++)
			{
				Ren_Hd_DrawPrim(&test->prims[p], w);
			}
			return;
		}
	}

	// kart: rigid parts
	glUniform1f(s_renU.kart, g_renLook.kartDark);
	Ren_Hd_BindTextures(a->kartTex);
	Ren_Model_ComputeGlobals(kart, kart->nodes, globals);
	for (int p = 0; p < ((item->kind == REN_ACTOR_CRASH_FOOT) ? 0 : kart->primCount); p++)
	{
		const struct RenPrim *prim = &kart->prims[p];
		RenMat4 local = RenM4Mul(actor->bodyLocal, globals[prim->node]);
		for (int w = 0; w < 4; w++)
		{
			if (prim->node == a->kartNode[lod][1 + w])
			{
				local = actor->wheelLocal[w];
			}
		}
		if (prim->node == a->kartNode[lod][5])
		{
			local = RenM4Mul(actor->bodyLocal, actor->steeringLocal);
		}
		Ren_Hd_DrawPrim(prim, RenM4Mul(kartWorld, local));
	}

	// driver: skinned
	if (a->crashOk && actor->poseValid && item->kind != REN_ACTOR_KART_ONLY)
	{
		const struct RenModel *crash = &a->crash[lod];
		RenMat4 joints[REN_MAX_JOINTS];
		const RenMat4 crashWorld = RenM4Mul(kartWorld, RenM4Mul(actor->bodyLocal, a->crashToKart));

		for (int j = 0; j < crash->jointCount; j++)
		{
			joints[j] = RenM4Mul(actor->jointGlobals[a->crashJointMap[lod][j]], crash->invBind[j]);
		}
		glUniformMatrix4fv(s_renU.joints, crash->jointCount, GL_FALSE, joints[0].m);
		glUniform1f(s_renU.kart, 0.0f);
		if (item->set == 4) // N. Gin: subtle emissive glow on his red cybernetic eye
		{
			glUniform3f(s_renU.emissive, -1.0f, 0.0f, 0.0f);
		}
		Ren_Hd_BindTextures(a->crashTex);
		for (int p = 0; p < crash->primCount; p++)
		{
			Ren_Hd_DrawPrim(&crash->prims[p], crashWorld);
		}
		if (item->set == 4)
		{
			glUniform3f(s_renU.emissive, 0.0f, 0.0f, 0.0f);
		}
	}
}

internal void Ren_Hd_DrawDriftSparks(const struct RenItem *item, const struct RenAssets *a, RenMat4 kartWorld, const float view9[9], const float cam[3], RenMat4 proj)
{
	local_persist GLuint sparkProg, sparkVao, sparkVbo;
	local_persist GLint uWorld, uView, uCamPos, uProj, uColor, uAlpha;
	if (sparkProg == 0)
	{
		sparkProg = Ren_Hd_Compile(
		    "#version 330 core\n"
		    "layout(location=0) in vec3 aPos;\n"
		    "layout(location=1) in vec2 aUv;\n"
		    "uniform mat4 uWorld;\n"
		    "uniform mat3 uView;\n"
		    "uniform vec3 uCamPos;\n"
		    "uniform mat4 uProj;\n"
		    "out vec2 vUv;\n"
		    "void main(){\n"
		    "  vec3 wp = (uWorld * vec4(aPos, 1.0)).xyz;\n"
		    "  vec3 vp = uView * (wp - uCamPos);\n"
		    "  vUv = aUv;\n"
		    "  gl_Position = uProj * vec4(vp, 1.0);\n"
		    "}\n",
		    "#version 330 core\n"
		    "in vec2 vUv;\n"
		    "uniform vec3 uColor;\n"
		    "uniform float uAlpha;\n"
		    "out vec4 oColor;\n"
		    "void main(){\n"
		    "  float core = 1.0 - abs(vUv.x * 2.0 - 1.0);\n"
		    "  core = pow(max(core, 0.0), 1.6);\n"
		    "  float tail = smoothstep(0.0, 0.15, vUv.y) * (1.0 - smoothstep(0.35, 1.0, vUv.y));\n"
		    "  float a = core * tail * uAlpha;\n"
		    "  oColor = vec4(mix(uColor, vec3(1.0, 0.98, 0.86), core * 0.55), a);\n"
		    "}\n");
		if (sparkProg == 0)
		{
			return;
		}
		uWorld = glGetUniformLocation(sparkProg, "uWorld");
		uView = glGetUniformLocation(sparkProg, "uView");
		uCamPos = glGetUniformLocation(sparkProg, "uCamPos");
		uProj = glGetUniformLocation(sparkProg, "uProj");
		uColor = glGetUniformLocation(sparkProg, "uColor");
		uAlpha = glGetUniformLocation(sparkProg, "uAlpha");

		// Crossed double ribbon (2 orthogonal quads) along -Z (0 -> -1) so sparks read from every angle
		const float verts[12 * 5] = {
		    -0.5f, 0.0f, 0.0f, 0.0f, 0.0f,  0.5f, 0.0f, 0.0f, 1.0f, 0.0f,  0.25f, 0.0f, -1.0f, 1.0f, 1.0f,
		    -0.5f, 0.0f, 0.0f, 0.0f, 0.0f,  0.25f, 0.0f, -1.0f, 1.0f, 1.0f, -0.25f, 0.0f, -1.0f, 0.0f, 1.0f,
		     0.0f, -0.5f, 0.0f, 0.0f, 0.0f, 0.0f,  0.5f, 0.0f, 1.0f, 0.0f,  0.0f,  0.25f, -1.0f, 1.0f, 1.0f,
		     0.0f, -0.5f, 0.0f, 0.0f, 0.0f, 0.0f,  0.25f, -1.0f, 1.0f, 1.0f, 0.0f, -0.25f, -1.0f, 0.0f, 1.0f,
		};
		glGenVertexArrays(1, &sparkVao);
		glGenBuffers(1, &sparkVbo);
		glBindVertexArray(sparkVao);
		glBindBuffer(GL_ARRAY_BUFFER, sparkVbo);
		glBufferData(GL_ARRAY_BUFFER, sizeof(verts), verts, GL_STATIC_DRAW);
		glEnableVertexAttribArray(0);
		glVertexAttribPointer(0, 3, GL_FLOAT, GL_FALSE, 5 * sizeof(float), (void *)0);
		glEnableVertexAttribArray(1);
		glVertexAttribPointer(1, 2, GL_FLOAT, GL_FALSE, 5 * sizeof(float), (void *)(3 * sizeof(float)));
		glBindVertexArray(0);
	}

	const int hotBoost = (item->input.reserves > 0) || (item->input.fireSpeed >= 2);
	const int blueFire = (item->input.fireSpeed >= 3) || (item->input.reserves >= 2400);
	const float steerBias = RenClamp((float)item->input.multDrift / 128.0f, -1.0f, 1.0f);
	const int rearWheels[2] = {REN_WHEEL_RL, REN_WHEEL_RR};

	glDisable(GL_CULL_FACE);
	glDepthMask(GL_FALSE);
	glEnable(GL_BLEND);
	glBlendEquation(GL_FUNC_ADD);
	glBlendFuncSeparate(GL_SRC_ALPHA, GL_ONE, GL_ZERO, GL_ONE);
	glUseProgram(sparkProg);
	glUniformMatrix3fv(uView, 1, GL_FALSE, view9);
	glUniform3fv(uCamPos, 1, cam);
	glUniformMatrix4fv(uProj, 1, GL_FALSE, proj.m);
	glBindVertexArray(sparkVao);

	for (int wi = 0; wi < 2; wi++)
	{
		const RenVec3 wc = a->wheelCenter[rearWheels[wi]];
		const float sideSign = (wi == 0) ? -1.0f : 1.0f;
		for (int s = 0; s < 3; s++)
		{
			const float phase = g_renEnvTime * 38.0f + (float)(wi * 7 + s * 11) + item->world[0][3] * 0.05f;
			const float pulse = 0.65f + 0.35f * sinf(phase);
			const float yaw = (-0.28f * steerBias) + sideSign * (0.14f + 0.16f * (float)s) + 0.12f * cosf(phase * 1.3f);
			const float pitch = 0.16f + 0.14f * (float)s + 0.08f * sinf(phase * 1.7f);
			const float width = 0.055f * (0.8f + 0.35f * pulse);
			const float len = (0.48f + 0.22f * (float)s) * (hotBoost ? 1.25f : 1.0f) * pulse;
			const RenQuat rq = RenQMul(RenQAxisAngle(RenV3(0.0f, 1.0f, 0.0f), yaw), RenQAxisAngle(RenV3(1.0f, 0.0f, 0.0f), pitch));
			const RenMat4 local = RenM4FromTRS(RenV3(wc.x + sideSign * 0.05f, 0.06f, wc.z - 0.10f), rq, RenV3(width, width, len));
			const RenMat4 sw = RenM4Mul(kartWorld, local);
			glUniformMatrix4fv(uWorld, 1, GL_FALSE, sw.m);
			if (blueFire)
			{
				glUniform3f(uColor, 0.28f, 0.78f, 1.00f);
			}
			else if (hotBoost)
			{
				glUniform3f(uColor, 1.00f, 0.42f, 0.08f);
			}
			else
			{
				glUniform3f(uColor, 1.00f, 0.78f, 0.18f);
			}
			glUniform1f(uAlpha, 0.78f * pulse);
			glDrawArrays(GL_TRIANGLES, 0, 12);
		}
	}

	glBindVertexArray(0);
	glUseProgram(0);
}

internal void Ren_Hd_DrawActor(const struct RenItem *item)
{
	const struct RenAssets *a = &s_renSets[item->set];
	struct RenActor *actor;
	float view9[9];
	float cam[3];
	RenMat4 proj;
	RenMat4 kartWorld;
	RenVec3 up;
	RenVec3 toCam;
	RenVec3 side;
	RenVec3 keyDir;
	RenVec3 fillDir;
	float kartToClassic;
	float zNear, zFar;
	float alpha = 1.0f;
	int lod;
	int fresh = 0;

	if (!a->kartOk)
	{
		return;
	}

	actor = Ren_Hd_ActorFor(item->actorKey, item->input.frameSerial);
	if (actor->lastSerial != item->input.frameSerial || !actor->poseValid)
	{
		// once per game frame, however many viewports show this actor
		actor->prevValid = actor->poseValid && actor->lastSerial + 1u == item->input.frameSerial;
		memcpy(actor->prevJoints, actor->jointGlobals, sizeof(actor->prevJoints));
		memcpy(actor->prevWheel, actor->wheelLocal, sizeof(actor->prevWheel));
		actor->prevSteering = actor->steeringLocal;
		actor->prevBody = actor->bodyLocal;
		actor->lastSerial = item->input.frameSerial;
		Ren_Hd_UpdateActor(actor, item);
		fresh = 1;
	}

	if (Ren_Mid_Drawing() && actor->prevValid && a->crashOk)
	{
		local_persist struct RenActor half;
		half = *actor;
		for (int j = 0; j < a->skeleton.nodeCount && j < REN_MAX_NODES; j++)
		{
			half.jointGlobals[j] = Ren_Mid_Mat(actor->prevJoints[j], actor->jointGlobals[j]);
		}
		for (int w = 0; w < 4; w++)
		{
			half.wheelLocal[w] = Ren_Mid_Mat(actor->prevWheel[w], actor->wheelLocal[w]);
		}
		half.steeringLocal = Ren_Mid_Mat(actor->prevSteering, actor->steeringLocal);
		half.bodyLocal = Ren_Mid_Mat(actor->prevBody, actor->bodyLocal);
		actor = &half;
	}

	// HD kart space -> classic instance-local units.
	{
		const float wheelbase = a->wheelCenter[REN_WHEEL_FL].z - a->wheelCenter[REN_WHEEL_RL].z;
		kartToClassic = (73.75f / (fabsf(wheelbase) > 1e-3f ? fabsf(wheelbase) : 1.0f)) * s_renFitScale * Ren_Hd_SetScale(item->set);
		kartWorld = RenM4Mul(Ren_Hd_World(item),
		                     RenM4Mul(RenM4Translate(RenV3(0.0f, s_renFitY, s_renFitZ)), RenM4Scale(RenV3(kartToClassic, kartToClassic, kartToClassic))));
	}
	if (item->kind == REN_ACTOR_CRASH_FOOT)
	{
		// Standing models: feet on the classic model origin, height matched to
		// the classic model's largest extent (it is also the body length when
		// the classic pose is lying down).
		const float extent = fmaxf(item->classicExtent[0], fmaxf(item->classicExtent[1], item->classicExtent[2]));
		kartToClassic = ((item->fitSize > 0.0f) ? item->fitSize : s_renFootScale * extent) / fmaxf(a->standHeight, 0.1f);
		if (g_ren.logModels && (item->input.frameSerial % 120u) == 0u)
		{
			REN_LOG("foot set=%d clip=%d extent=(%.0f,%.0f,%.0f) footScale=%.2f standH=%.3f\n", item->set, item->footClip, item->classicExtent[0], item->classicExtent[1],
			        item->classicExtent[2], s_renFootScale, a->standHeight);
		}
		kartWorld = RenM4Mul(Ren_Hd_World(item), RenM4Scale(RenV3(kartToClassic, kartToClassic, kartToClassic)));
		if (actor->classicPose)
		{
			// already in the units, place and facing of the classic model
			kartWorld = Ren_Hd_World(item);
		}
		else if (item->footClip != 0)
		{
			// Podium: each classic victory/defeat model has its own internal
			// facing, so the HD character turns (yaw only) towards the camera.
			const RenMat4 world = Ren_Hd_World(item);
			const RenMat4 inv = RenM4InverseAffine(world);
			float v9[9];
			float c3[3];
			float lx, lz;
			Ren_Hd_ViewOf(item, v9, c3);
			lx = inv.m[0] * c3[0] + inv.m[4] * c3[1] + inv.m[8] * c3[2] + inv.m[12];
			lz = inv.m[2] * c3[0] + inv.m[6] * c3[1] + inv.m[10] * c3[2] + inv.m[14];
			if (fabsf(lx) + fabsf(lz) > 1e-3f)
			{
				const RenMat4 yaw = RenM4FromTRS(RenV3(0, 0, 0), RenQAxisAngle(RenV3(0, 1, 0), atan2f(lx, lz)), RenV3(1, 1, 1));
				kartWorld = RenM4Mul(world, RenM4Mul(yaw, RenM4Scale(RenV3(kartToClassic, kartToClassic, kartToClassic))));
			}
		}
	}

	if (fresh)
	{
		Ren_Hd_LogPose(actor, item, kartWorld);
	}
	if (item->kind == REN_ACTOR_KART_ONLY)
	{
		// Parked kart: the HD kart is 2.0 units long, centred like the classic one.
		kartToClassic = ((item->fitSize > 0.0f) ? item->fitSize : item->classicExtent[2]) / 2.0f;
		kartWorld = RenM4Mul(Ren_Hd_World(item), RenM4Scale(RenV3(kartToClassic, kartToClassic, kartToClassic)));
	}

	lod = Ren_Hd_SelectLod(item, kartToClassic);
	s_renStats.lodHist[lod]++;
	s_renStats.actors++;

	Ren_Hd_ViewOf(item, view9, cam);

	// Private depth range around the actor.
	zNear = fmaxf(item->viewDepth * 0.2f - 60.0f, 4.0f);
	zFar = fmaxf(item->viewDepth, 0.0f) * 2.0f + 1200.0f;
	if (Ren_Scene_DepthShared())
	{
		// HD scenery in this viewport: same depth range as the scenery, no private clear
		zNear = REN_SCENE_NEAR_SHARED;
		zFar = REN_SCENE_FAR_SHARED;
	}
	if (item->riderPosed && Ren_Cage_Stage(&zNear, &zFar))
	{
		Ren_Cage_StageClear();
	}
	proj = Ren_Hd_Projection(item, zNear, zFar);

	// Lighting frame. Screen-space instances live in PSX view space (+Y down).
	up = item->screenSpace ? RenV3(0, -1, 0) : RenV3(0, 1, 0);
	toCam = RenV3Sub(RenV3(cam[0], cam[1], cam[2]), RenM4Pos(kartWorld));
	toCam = RenV3Norm(RenV3Sub(toCam, RenV3Scale(up, RenV3Dot(toCam, up))));
	if (RenV3Len(toCam) < 0.5f)
	{
		toCam = RenV3(0, 0, item->screenSpace ? -1.0f : 1.0f);
	}
	side = RenV3Norm(RenV3Cross(up, toCam));
	// Key light: high, slightly towards the viewer and to one side, so the
	// faces the player sees are lit while tops still read as sunlit.
	keyDir = RenV3Norm(RenV3Add(RenV3Scale(up, 0.80f), RenV3Add(RenV3Scale(toCam, 0.42f), RenV3Scale(side, 0.40f))));
	fillDir = RenV3Norm(RenV3Add(RenV3Scale(up, 0.25f), RenV3Add(RenV3Scale(toCam, 0.75f), RenV3Scale(side, -0.60f))));

	// Combine per-level atmosphere palette with smooth real-time local track light probe.
	{
		const struct RenEnvLight env = (!item->screenSpace && !item->stage) ? Ren_EnvLight_ForLevel(item->levelID) : Ren_EnvLight_ForLevel(-1);
		float loc[3] = {1.0f, 1.0f, 1.0f};
		if (!item->screenSpace && !item->stage)
		{
			const float dt = item->input.paused ? 0.0f : RenClamp(item->input.dtMs * 0.001f, 0.0f, 0.08f);
			if (!actor->envLightInit)
			{
				actor->envLight[0] = item->envLight[0];
				actor->envLight[1] = item->envLight[1];
				actor->envLight[2] = item->envLight[2];
				actor->envLightInit = 1;
			}
			else if (dt > 0.0f)
			{
				for (int c = 0; c < 3; c++)
				{
					actor->envLight[c] = RenDamp(actor->envLight[c], item->envLight[c], &actor->envLightVel[c], 0.12f, dt);
				}
			}
			loc[0] = actor->envLight[0];
			loc[1] = actor->envLight[1];
			loc[2] = actor->envLight[2];
		}
		glUseProgram(s_renPbrProg);
		glUniformMatrix3fv(s_renU.view, 1, GL_FALSE, view9);
		glUniform3fv(s_renU.camPos, 1, cam);
		glUniformMatrix4fv(s_renU.proj, 1, GL_FALSE, proj.m);
		glUniform3f(s_renU.keyDir, keyDir.x, keyDir.y, keyDir.z);
		glUniform3f(s_renU.keyColor, env.key[0] * RenLerp(1.0f, loc[0], 0.55f), env.key[1] * RenLerp(1.0f, loc[1], 0.55f), env.key[2] * RenLerp(1.0f, loc[2], 0.55f));
		glUniform3f(s_renU.fillDir, fillDir.x, fillDir.y, fillDir.z);
		glUniform3f(s_renU.fillColor, env.fill[0] * RenLerp(1.0f, loc[0], 0.65f), env.fill[1] * RenLerp(1.0f, loc[1], 0.65f), env.fill[2] * RenLerp(1.0f, loc[2], 0.65f));
		glUniform3f(s_renU.sky, env.sky[0] * RenLerp(1.0f, loc[0], 0.50f), env.sky[1] * RenLerp(1.0f, loc[1], 0.50f), env.sky[2] * RenLerp(1.0f, loc[2], 0.50f));
		glUniform3f(s_renU.ground, env.ground[0] * RenLerp(1.0f, loc[0], 0.75f), env.ground[1] * RenLerp(1.0f, loc[1], 0.75f), env.ground[2] * RenLerp(1.0f, loc[2], 0.75f));
	}
	glUniform3f(s_renU.up, up.x, up.y, up.z);
	glUniform3f(s_renU.tint, 1.0f, 1.0f, 1.0f);
	glUniform3f(s_renU.emissive, 0.0f, 0.0f, 0.0f);
	glUniform1f(s_renU.exposure, 1.0f);
	glUniform1f(s_renU.aoFloor, 0.0f);
	glUniform1f(s_renU.toon, g_ren.cartoon ? 1.0f : 0.0f);
	Ren_Scene_BindShadow(!item->screenSpace && !item->stage && Ren_Scene_ShadowActive());
	if (!item->screenSpace && !item->stage && Ren_Scene_Active())
	{
		glUniform4f(s_renU.fogCol, g_renLook.fog[0], g_renLook.fog[1], g_renLook.fog[2], g_renLook.fog[3] * 0.75f);
		glUniform4f(s_renU.fogRange, g_renLook.fogStart, g_renLook.fogEnd * 1.15f, 0.55f, 0.00010f);
	}
	else
	{
		glUniform4f(s_renU.fogCol, 0.0f, 0.0f, 0.0f, 0.0f);
	}

	if (item->transparent || item->isGhost)
	{
		alpha = 0.5f;
	}
	glUniform1f(s_renU.alpha, alpha);

	glEnable(GL_SCISSOR_TEST);
	glDisable(GL_STENCIL_TEST);
	glEnable(GL_DEPTH_TEST);
	glDepthFunc(GL_LEQUAL);
	glDepthMask(GL_TRUE);
	if (!Ren_Scene_DepthShared() && !(item->riderPosed && Ren_Cage_Stage(NULL, NULL)))
	{
		glClearDepth(1.0);
		glClear(GL_DEPTH_BUFFER_BIT);
	}
	glEnable(GL_CULL_FACE);
	glCullFace(GL_BACK);
	glVertexAttrib4f(6, 1.0f, 1.0f, 1.0f, 0.0f); // GLB meshes have no colour array: constant white, "not procedural"
	// PSX view space (+Y down, +Z forward) and the Y flip of the projection
	// cancel out: glTF counter-clockwise faces stay counter-clockwise.
	glFrontFace(GL_CCW);
	glDisable(GL_BLEND);

	glUniform1f(s_renU.shadow, 0.0f);
	if (g_ren.hdShadows && g_ren.shadows && !item->screenSpace && !item->riderPosed && !item->inMud && alpha >= 1.0f)
	{
		// Projected shadow: the actor flattened onto its own ground plane
		// (y = 0 of kart space follows the terrain under the wheels). Drawn
		// before the actor, in the painter slot of this instance. It fades
		// while airborne, where the kart plane is no longer the ground.
		const float air = fminf(fmaxf(actor->w[REN_L_JUMP] + actor->w[REN_L_FALL], 0.0f), 1.0f);
		const float strength = 0.36f * (1.0f - air);
		if (strength > 0.02f)
		{
			RenMat4 flat = RenM4Identity();
			const int shadowLod = (lod < 2) ? 2 : lod;
			// light from above, slightly from the front-left of the kart
			flat.m[4] = -0.22f; // x' = x + k*y
			flat.m[5] = 0.0f;   // y' = 0
			flat.m[6] = 0.16f;  // z' = z + k*y
			flat.m[13] = 0.004f;
			const int sharedDepth = Ren_Scene_DepthShared();
			glUniform1f(s_renU.shadow, strength);
			// with the HD scenery the depth buffer holds the world: the shadow keeps its real depth
			// (a hair above the ground) and the buffer is not cleared afterwards
			// (tested 7 units nearer: the ground may bulge between the wheels). One stencil bit makes
			// overlapping parts darken only once.
			glUniform1f(glGetUniformLocation(s_renPbrProg, "uShadowReal"), sharedDepth ? 7.0f * REN_SCENE_NEAR_SHARED : 0.0f);
			GLint st[6] = {GL_ALWAYS, 0, 0xFF, GL_KEEP, GL_KEEP, GL_KEEP}; // the PSX renderer caches its own state
			if (sharedDepth)
			{
				glGetIntegerv(GL_STENCIL_FUNC, &st[0]);
				glGetIntegerv(GL_STENCIL_REF, &st[1]);
				glGetIntegerv(GL_STENCIL_VALUE_MASK, &st[2]);
				glGetIntegerv(GL_STENCIL_FAIL, &st[3]);
				glGetIntegerv(GL_STENCIL_PASS_DEPTH_FAIL, &st[4]);
				glGetIntegerv(GL_STENCIL_PASS_DEPTH_PASS, &st[5]);
				glDepthMask(GL_FALSE);
				glStencilMask(0x80);
				glClearStencil(0);
				glClear(GL_STENCIL_BUFFER_BIT);
				glEnable(GL_STENCIL_TEST);
				glStencilFunc(GL_NOTEQUAL, 0x80, 0x80);
				glStencilOp(GL_KEEP, GL_KEEP, GL_REPLACE);
			}
			glDisable(GL_CULL_FACE);
			glDepthFunc(GL_LESS);
			glEnable(GL_BLEND);
			glBlendEquation(GL_FUNC_ADD);
			glBlendFuncSeparate(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA, GL_ZERO, GL_ONE);
			Ren_Hd_DrawActorGeometry(item, actor, shadowLod, RenM4Mul(kartWorld, flat));
			glDisable(GL_BLEND);
			glEnable(GL_CULL_FACE);
			glDepthFunc(GL_LEQUAL);
			if (sharedDepth)
			{
				glDepthMask(GL_TRUE);
				glDisable(GL_STENCIL_TEST);
				glClear(GL_STENCIL_BUFFER_BIT); // only this pass's bit (mask 0x80)
				glStencilMask(0xFF);
				glStencilFunc((GLenum)st[0], st[1], (GLuint)st[2]);
				glStencilOp((GLenum)st[3], (GLenum)st[4], (GLenum)st[5]);
			}
			else
			{
				glClear(GL_DEPTH_BUFFER_BIT);
			}
			glUniform1f(s_renU.shadow, 0.0f);
		}
	}

	if (alpha < 1.0f)
	{
		// depth pre-pass so the ghost does not show its own insides
		glColorMask(GL_FALSE, GL_FALSE, GL_FALSE, GL_FALSE);
		Ren_Hd_DrawActorGeometry(item, actor, lod, kartWorld);
		glColorMask(GL_TRUE, GL_TRUE, GL_TRUE, GL_TRUE);
		glEnable(GL_BLEND);
		glBlendEquation(GL_FUNC_ADD);
		glBlendFuncSeparate(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA, GL_ZERO, GL_ONE);
		glDepthMask(GL_FALSE);
	}

	if (item->riderPosed && Ren_Cage_Mouth() < 1e8f)
	{
		glUniform1f(glGetUniformLocation(s_renPbrProg, "uClipY"), Ren_Cage_Mouth());
		glEnable(GL_CLIP_DISTANCE0);
	}
	Ren_Hd_DrawActorGeometry(item, actor, lod, kartWorld);
	glDisable(GL_CLIP_DISTANCE0);
	if (item->kind == REN_ACTOR_CRASH_KART && item->input.extras != 0 && !item->riderPosed && !item->isGhost)
	{
		Ren_Extra_Draw(item);
	}
	if (item->kind == REN_ACTOR_CRASH_KART && item->input.hasDriver && item->input.kartState == KS_DRIFTING && !item->riderPosed && !item->isGhost && !item->inMud)
	{
		Ren_Hd_DrawDriftSparks(item, a, kartWorld, view9, cam, proj);
	}

	glFrontFace(GL_CCW);
	glDisable(GL_CULL_FACE);
	glDepthMask(GL_FALSE);
	glDisable(GL_DEPTH_TEST);
	glDisable(GL_BLEND);
	for (int i = REN_TEX_COUNT - 1; i >= 0; i--)
	{
		glActiveTexture((GLenum)(GL_TEXTURE0 + REN_TEX_UNIT0 + i));
		glBindTexture(GL_TEXTURE_2D, 0);
	}
	glActiveTexture(GL_TEXTURE0);
}

internal void Ren_Hd_DrawFlame(const struct RenItem *item)
{
	local_persist GLuint flameProg, flameVao, flameVbo, flameIbo;
	local_persist int flameIdxCount;
	local_persist GLint uWorld, uView, uCamPos, uProj, uTime, uScale, uColor, uAlpha;
	if (flameProg == 0)
	{
		flameProg = Ren_Hd_Compile(
		    "#version 330 core\n"
		    "layout(location=0) in vec3 aPos;\n"
		    "layout(location=1) in vec3 aNrm;\n"
		    "layout(location=2) in vec2 aUv;\n"
		    "uniform mat4 uWorld;\n"
		    "uniform mat3 uView;\n"
		    "uniform vec3 uCamPos;\n"
		    "uniform mat4 uProj;\n"
		    "uniform float uTime;\n"
		    "uniform vec3 uScale;\n"
		    "out vec3 vNrm;\n"
		    "out vec3 vWorldPos;\n"
		    "out vec2 vUv;\n"
		    "void main(){\n"
		    "  float t = aUv.y;\n"
		    "  vec3 p = aPos * uScale;\n"
		    "  float wob = t * t * 4.5;\n"
		    "  p.x += sin(t * 11.0 - uTime * 34.0 + aUv.x * 6.28) * wob;\n"
		    "  p.y += cos(t * 9.0 - uTime * 29.0 + aUv.x * 6.28) * wob;\n"
		    "  vec4 wp = uWorld * vec4(p, 1.0);\n"
		    "  vWorldPos = wp.xyz;\n"
		    "  vNrm = normalize(mat3(uWorld) * (aNrm / max(uScale, vec3(0.01))));\n"
		    "  vUv = aUv;\n"
		    "  vec3 rel = wp.xyz - uCamPos;\n"
		    "  vec3 cv = vec3(dot(uView[0], rel), dot(uView[1], rel), dot(uView[2], rel));\n"
		    "  gl_Position = uProj * vec4(cv, 1.0);\n"
		    "}\n",
		    "#version 330 core\n"
		    "in vec3 vNrm;\n"
		    "in vec3 vWorldPos;\n"
		    "in vec2 vUv;\n"
		    "uniform vec3 uCamPos;\n"
		    "uniform float uTime;\n"
		    "uniform vec3 uColor;\n"
		    "uniform float uAlpha;\n"
		    "out vec4 oColor;\n"
		    "void main(){\n"
		    "  vec3 v = normalize(uCamPos - vWorldPos);\n"
		    "  float nv = abs(dot(normalize(vNrm), v));\n"
		    "  float edge = pow(clamp(nv, 0.0, 1.0), 1.35);\n"
		    "  float t = vUv.y;\n"
		    "  float streak = 0.78 + 0.22 * sin(vUv.x * 31.4 + t * 14.0 - uTime * 42.0);\n"
		    "  float tail = smoothstep(0.0, 0.14, t) * (1.0 - smoothstep(0.45, 1.0, t));\n"
		    "  float a = edge * tail * streak * uAlpha;\n"
		    "  oColor = vec4(uColor * (0.85 + 0.35 * (1.0 - t)), a);\n"
		    "}\n");
		if (flameProg == 0)
		{
			return;
		}
		uWorld = glGetUniformLocation(flameProg, "uWorld");
		uView = glGetUniformLocation(flameProg, "uView");
		uCamPos = glGetUniformLocation(flameProg, "uCamPos");
		uProj = glGetUniformLocation(flameProg, "uProj");
		uTime = glGetUniformLocation(flameProg, "uTime");
		uScale = glGetUniformLocation(flameProg, "uScale");
		uColor = glGetUniformLocation(flameProg, "uColor");
		uAlpha = glGetUniformLocation(flameProg, "uAlpha");

		// Smooth teardrop plume along -Z (0 -> -1), 16 radial x 9 axial rings
		enum { NR = 16, NA = 9 };
		float verts[(NR + 1) * NA * 8];
		u16 idx[NR * (NA - 1) * 6];
		int vc = 0, ic = 0;
		for (int a = 0; a < NA; a++)
		{
			const float t = (float)a / (float)(NA - 1);
			const float r = powf(fmaxf(sinf(t * 3.14159265f), 0.0f), 0.62f) * (1.0f - 0.32f * t);
			const float z = -t;
			for (int k = 0; k <= NR; k++)
			{
				const float u = (float)k / (float)NR;
				const float ang = u * 6.2831853f;
				const float cx = cosf(ang), cy = sinf(ang);
				verts[vc++] = cx * r;
				verts[vc++] = cy * r;
				verts[vc++] = z;
				verts[vc++] = cx;
				verts[vc++] = cy;
				verts[vc++] = (t < 0.35f) ? 0.25f : -0.35f;
				verts[vc++] = u;
				verts[vc++] = t;
			}
		}
		for (int a = 0; a < NA - 1; a++)
		{
			for (int k = 0; k < NR; k++)
			{
				const u16 p0 = (u16)(a * (NR + 1) + k);
				const u16 p1 = (u16)(p0 + 1);
				const u16 p2 = (u16)((a + 1) * (NR + 1) + k + 1);
				const u16 p3 = (u16)((a + 1) * (NR + 1) + k);
				idx[ic++] = p0;
				idx[ic++] = p2;
				idx[ic++] = p1;
				idx[ic++] = p0;
				idx[ic++] = p3;
				idx[ic++] = p2;
			}
		}
		flameIdxCount = ic;
		glGenVertexArrays(1, &flameVao);
		glGenBuffers(1, &flameVbo);
		glGenBuffers(1, &flameIbo);
		glBindVertexArray(flameVao);
		glBindBuffer(GL_ARRAY_BUFFER, flameVbo);
		glBufferData(GL_ARRAY_BUFFER, sizeof(verts), verts, GL_STATIC_DRAW);
		glBindBuffer(GL_ELEMENT_ARRAY_BUFFER, flameIbo);
		glBufferData(GL_ELEMENT_ARRAY_BUFFER, sizeof(idx), idx, GL_STATIC_DRAW);
		glEnableVertexAttribArray(0);
		glVertexAttribPointer(0, 3, GL_FLOAT, GL_FALSE, 8 * sizeof(float), (void *)0);
		glEnableVertexAttribArray(1);
		glVertexAttribPointer(1, 3, GL_FLOAT, GL_FALSE, 8 * sizeof(float), (void *)(3 * sizeof(float)));
		glEnableVertexAttribArray(2);
		glVertexAttribPointer(2, 2, GL_FLOAT, GL_FALSE, 8 * sizeof(float), (void *)(6 * sizeof(float)));
		glBindVertexArray(0);
	}

	float view9[9], cam[3];
	RenMat4 world, proj;
	const float zNear = Ren_Scene_DepthShared() ? REN_SCENE_NEAR_SHARED : 8.0f;
	const float zFar = Ren_Scene_DepthShared() ? REN_SCENE_FAR_SHARED : 200000.0f;
	const float stretch = RenClamp(item->fitSize, 0.45f, 2.2f);
	const float pulse = 0.92f + 0.14f * sinf(g_renEnvTime * 48.0f + item->world[0][3] * 0.1f);
	const float rad = 14.5f * (0.75f + 0.25f * stretch) * pulse;
	const float len = 58.0f * stretch * pulse;
	const int blueFire = (item->input.fireSpeed >= 3) || (item->input.reserves >= 2400);

	Ren_Hd_ViewOf(item, view9, cam);
	proj = Ren_Hd_Projection(item, zNear, zFar);
	world = Ren_Hd_World(item);

	glEnable(GL_SCISSOR_TEST);
	glDisable(GL_STENCIL_TEST);
	glEnable(GL_DEPTH_TEST);
	glDepthFunc(GL_LEQUAL);
	glDepthMask(GL_FALSE);
	glDisable(GL_CULL_FACE);
	glEnable(GL_BLEND);
	glBlendEquation(GL_FUNC_ADD);
	glBlendFuncSeparate(GL_SRC_ALPHA, GL_ONE, GL_ZERO, GL_ONE);

	glUseProgram(flameProg);
	glUniformMatrix4fv(uWorld, 1, GL_FALSE, world.m);
	glUniformMatrix3fv(uView, 1, GL_FALSE, view9);
	glUniform3fv(uCamPos, 1, cam);
	glUniformMatrix4fv(uProj, 1, GL_FALSE, proj.m);
	glUniform1f(uTime, g_renEnvTime);
	glBindVertexArray(flameVao);

	// 3 nested volumetric shells: outer fiery orange halo -> mid plasma (blue/cyan or gold) -> hot core
	glUniform3f(uScale, rad * 1.18f, rad * 1.18f, len * 1.18f);
	glUniform3f(uColor, 1.00f, 0.34f, 0.04f);
	glUniform1f(uAlpha, 0.58f);
	glDrawElements(GL_TRIANGLES, flameIdxCount, GL_UNSIGNED_SHORT, NULL);

	glUniform3f(uScale, rad * 0.78f, rad * 0.78f, len * 0.94f);
	if (blueFire)
	{
		glUniform3f(uColor, 0.14f, 0.68f, 1.00f);
	}
	else
	{
		glUniform3f(uColor, 1.00f, 0.66f, 0.10f);
	}
	glUniform1f(uAlpha, 0.80f);
	glDrawElements(GL_TRIANGLES, flameIdxCount, GL_UNSIGNED_SHORT, NULL);

	glUniform3f(uScale, rad * 0.44f, rad * 0.44f, len * 0.64f);
	if (blueFire)
	{
		glUniform3f(uColor, 0.78f, 0.95f, 1.00f);
	}
	else
	{
		glUniform3f(uColor, 1.00f, 0.95f, 0.75f);
	}
	glUniform1f(uAlpha, 0.92f);
	glDrawElements(GL_TRIANGLES, flameIdxCount, GL_UNSIGNED_SHORT, NULL);

	glBindVertexArray(0);
	glUseProgram(0);
	glDisable(GL_BLEND);
	glDepthMask(GL_TRUE);
	glEnable(GL_CULL_FACE);
}

void Ren_DrawMarker(int markerIndex, int ofsX, int ofsY, int clipW, int clipH, int dispX, int dispY, int dispW, int dispH)
{
	const struct RenItem *item;
	GLboolean scissorWasEnabled;
	GLint scissorBox[4];

	(void)clipW;
	(void)clipH;
	(void)dispW;
	(void)dispH;

	if (markerIndex < 0 || markerIndex >= REN_ITEM_RING || !s_renHdInit)
	{
		return;
	}

	item = Ren_Mid_Item(&s_renItems[markerIndex]);
	if (item->rectW <= 0 || item->rectH <= 0 || item->projH <= 0.0f)
	{
		return;
	}

	scissorWasEnabled = glIsEnabled(GL_SCISSOR_TEST);
	glGetIntegerv(GL_SCISSOR_BOX, scissorBox);

	if (item->stage)
	{
		Ren_Select_SetViewport(item);
	}
	else
	{
		Ren_Hd_SetViewport(item, ofsX, ofsY, dispX, dispY);
	}

	if (item->kind == REN_SELECT_BACK || item->kind == REN_SELECT_FRONT)
	{
		Ren_Select_Draw(item);
	}
	else if ((item->kind >= REN_UI_LAYER && item->kind <= REN_UI_PAUSE) || item->kind == REN_UI_STAGE)
	{
		Ren_Ui_Draw(item);
	}
	else if (item->kind == REN_HUD_BACK || item->kind == REN_HUD_FRONT)
	{
		Ren_Hud_Draw(item);
	}
	else if (item->kind == REN_SCENE_VIEW)
	{
		Ren_Scene_Draw(item);
	}
	else if (item->kind == REN_ACTOR_CAGE)
	{
		Ren_Cage_Draw(item);
	}
	else if (item->kind == REN_ACTOR_PROP)
	{
		Ren_Scene_DrawPropActor(item);
	}
	else if (item->kind == REN_ACTOR_FLAME)
	{
		Ren_Hd_DrawFlame(item);
	}
	else if ((item->kind == REN_ACTOR_CRASH_KART || item->kind == REN_ACTOR_CRASH_FOOT || item->kind == REN_ACTOR_KART_ONLY) && Ren_Hd_SetUsable(item->set, item->kind))
	{
		Ren_Hd_DrawActor(item);
	}

	if (g_ren.debugBoxes || item->kind == REN_ACTOR_DEBUG_BOX)
	{
		glDisable(GL_SCISSOR_TEST);
		Ren_Hd_DrawBox(item, Ren_Hd_Projection(item, 8.0f, 200000.0f));
	}

	glScissor(scissorBox[0], scissorBox[1], scissorBox[2], scissorBox[3]);
	if (scissorWasEnabled)
	{
		glEnable(GL_SCISSOR_TEST);
	}
	else
	{
		glDisable(GL_SCISSOR_TEST);
	}
}
