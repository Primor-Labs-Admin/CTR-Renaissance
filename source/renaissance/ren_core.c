// CTR Renaissance - configuration, CLI and autonomous test harness.
// Part of the native unity build (included from main.c).

#include "platform/renaissance.h"

#include <ctype.h>

// popen/pclose are POSIX; the capture harness is a Linux development tool.
#if !defined(_WIN32)
FILE *popen(const char *command, const char *type);
int pclose(FILE *stream);
#else
#define popen _popen
#define pclose _pclose
#endif
#include <stdarg.h>

#define REN_LOG(fmt, ...) Platform_Log("[Renaissance] " fmt, ##__VA_ARGS__)

struct RenConfig g_ren = {
    .mode = REN_MODE_HD,
    .ssaa = 2,
    .anisotropy = 16,
    .lodBias = 0,
    .shadows = 1,
    .fullscreen = 0,
    .widescreen = 1,
    .windowW = 0,
    .windowH = 0,
    .forceLod = -1,
    .textureHalf = 1,
    .profile = REN_PROFILE_HIGH,
    .hdCharacters = 1,
    .hdKarts = 1,
    .hdEnvironment = 1,
    .hdNpcs = 1,
    .hdTextures = 1,
    .hdSubpixel = 1,
    .hdLighting = 1,
    .hdShadows = 1,
    .hdParticles = 1,
    .hdInterface = 1,
    .cartoon = 1,
    .vsync = 1,
    .fps60 = 1,
};

struct RenSwitch
{
	const char *key;
	int *value;
};
global_variable const struct RenSwitch s_renSwitches[] = {
    {"hd_characters", &g_ren.hdCharacters}, {"hd_karts", &g_ren.hdKarts},       {"hd_environment", &g_ren.hdEnvironment},
    {"hd_npcs", &g_ren.hdNpcs},             {"hd_textures", &g_ren.hdTextures}, {"hd_lighting", &g_ren.hdLighting},
    {"cartoon", &g_ren.cartoon}, {"hd_shadows", &g_ren.hdShadows},       {"hd_particles", &g_ren.hdParticles}, {"hd_interface", &g_ren.hdInterface},
    {"fps60", &g_ren.fps60}, {"vsync", &g_ren.vsync},                {"widescreen", &g_ren.widescreen},
    {"hd_subpixel", &g_ren.hdSubpixel},
};
global_variable const char *const s_renProfileNames[] = {"low", "medium", "high", "ultra", "custom"};

// A named profile overrides the individual quality values; "custom" leaves
// whatever the file says. CLASSIC is not a profile here: it is graphics=classic.
internal void Ren_ApplyProfile(void)
{
	switch (g_ren.profile)
	{
	case REN_PROFILE_LOW:
		g_ren.ssaa = 1;
		g_ren.textureHalf = 1;
		g_ren.lodBias = 1;
		g_ren.anisotropy = 4;
		g_ren.shadows = 0;
		break;
	case REN_PROFILE_MEDIUM:
		g_ren.ssaa = 1;
		g_ren.textureHalf = 1;
		g_ren.lodBias = 0;
		g_ren.anisotropy = 8;
		g_ren.shadows = 1;
		break;
	case REN_PROFILE_HIGH:
		g_ren.ssaa = 2;
		g_ren.textureHalf = 1;
		g_ren.lodBias = 0;
		g_ren.anisotropy = 16;
		g_ren.shadows = 1;
		break;
	case REN_PROFILE_ULTRA:
		g_ren.ssaa = 2;
		g_ren.textureHalf = 0;
		g_ren.lodBias = -1;
		g_ren.anisotropy = 16;
		g_ren.shadows = 1;
		break;
	default:
		break;
	}
}

#define REN_CONFIG_FILE "renaissance.ini"

global_variable char s_renAssetRoot[512] = "assets_hd";
global_variable int s_renModeFromCli = -1;
float g_renDebugCam[7]; // [6] != 0: inspection camera of the test scripts
int g_renFirstRun; // no renaissance.ini yet

internal int Ren_Game_Cond(const char *name, int arg);
internal void Ren_Game_TestLevel(int level);
internal void Ren_Game_TestPodium(const char *text);
internal u16 Ren_Game_AutopilotButtons(unsigned vblank);
internal void Ren_Game_WriteTrace(FILE *f, unsigned frame);
internal void Ren_Game_PlaceKart(float x, float y, float z, float tx, float tz);
internal void Ren_Hd_OnModeChanged(void);

// ---------------------------------------------------------------- config file

internal void Ren_LoadConfig(void)
{
	FILE *f = fopen(REN_CONFIG_FILE, "r");
	char line[256];

	if (f == NULL)
	{
		// First run: the whole monitor, whatever its shape. F11 / the video menu bring the window back.
		g_ren.fullscreen = 1;
		g_renFirstRun = 1;
		return;
	}

	while (fgets(line, sizeof(line), f) != NULL)
	{
		char key[64];
		char value[128];

		if (sscanf(line, " %63[a-zA-Z_] = %127s", key, value) != 2)
		{
			continue;
		}

		for (unsigned i = 0; i < sizeof(s_renSwitches) / sizeof(s_renSwitches[0]); i++)
		{
			if (strcmp(key, s_renSwitches[i].key) == 0)
			{
				*s_renSwitches[i].value = atoi(value) != 0;
			}
		}

		if (strcmp(key, "graphics") == 0)
		{
			g_ren.mode = (strcmp(value, "classic") == 0 || strcmp(value, "CLASSIC") == 0) ? REN_MODE_CLASSIC : REN_MODE_HD;
		}
		else if (strcmp(key, "ssaa") == 0)
		{
			g_ren.ssaa = atoi(value);
		}
		else if (strcmp(key, "profile") == 0)
		{
			for (int i = 0; i < 5; i++)
			{
				if (SDL_strcasecmp(value, s_renProfileNames[i]) == 0)
				{
					g_ren.profile = i;
				}
			}
			if (SDL_strcasecmp(value, "classic") == 0)
			{
				g_ren.mode = REN_MODE_CLASSIC;
			}
		}
		else if (strcmp(key, "texturas_2k") == 0)
		{
			g_ren.textureHalf = atoi(value) != 0;
		}
		else if (strcmp(key, "anisotropy") == 0)
		{
			g_ren.anisotropy = atoi(value);
		}
		else if (strcmp(key, "lod_bias") == 0)
		{
			g_ren.lodBias = atoi(value);
		}
		else if (strcmp(key, "contact_shadows") == 0)
		{
			g_ren.shadows = atoi(value);
		}
		else if (strcmp(key, "fullscreen") == 0)
		{
			g_ren.fullscreen = atoi(value);
		}
		else if (strcmp(key, "window_width") == 0)
		{
			g_ren.windowW = atoi(value);
		}
		else if (strcmp(key, "window_height") == 0)
		{
			g_ren.windowH = atoi(value);
		}
	}

	fclose(f);
	Ren_ApplyProfile();

	if (g_ren.ssaa < 1)
	{
		g_ren.ssaa = 1;
	}
	if (g_ren.ssaa > 3)
	{
		g_ren.ssaa = 3;
	}
	if (g_ren.lodBias < -2)
	{
		g_ren.lodBias = -2;
	}
	if (g_ren.lodBias > 2)
	{
		g_ren.lodBias = 2;
	}
}

float Ren_WideFactor(void)
{
	if (!g_ren.widescreen || g_windowWidth <= 0 || g_windowHeight <= 0)
	{
		return 1.0f;
	}
	const float k = (4.0f * (float)g_windowHeight) / (3.0f * (float)g_windowWidth);
	return (k < 1.0f) ? ((k < 0.4f) ? 0.4f : k) : 1.0f;
}

int Ren_WideWindowed(int rectW)
{
	// 0xfd = the half-width viewports of 3/4-player split screen, which stay where they are.
	return (rectW > 0) && (rectW < 0x1c0) && (rectW != 0xfd) && (Ren_WideFactor() < 0.999f);
}

void Ren_SaveConfig(void)
{
	FILE *f;

	if (g_ren.headless)
	{
		// Automated test runs never rewrite the player's configuration.
		return;
	}

	f = fopen(REN_CONFIG_FILE, "w");
	if (f == NULL)
	{
		return;
	}

	fprintf(f, "# " REN_GAME_TITLE "\n");
	fprintf(f, "# graphics = classic | hd   (a tecla Tab alterna durante o jogo; \"classic\" = jogo original intacto)\n");
	fprintf(f, "graphics = %s\n", g_ren.mode == REN_MODE_HD ? "hd" : "classic");
	fprintf(f, "# profile = low | medium | high | ultra | custom  (custom = usa os valores abaixo; os demais os substituem)\n");
	fprintf(f, "profile = %s\n", s_renProfileNames[g_ren.profile]);
	fprintf(f, "# interruptores independentes da camada HD (1 = ligado, 0 = original)\n");
	fprintf(f, "# fps60: 1 = 60 imagens por segundo; 0 = 30, como no original (a corrida e os tempos sao os mesmos)\n");
	fprintf(f, "# vsync: 1 = quadros sincronizados com o monitor (sem travadas periodicas); 0 = relogio original do PS1 (59,82 Hz)\n");
	for (unsigned i = 0; i < sizeof(s_renSwitches) / sizeof(s_renSwitches[0]); i++)
	{
		fprintf(f, "%s = %d\n", s_renSwitches[i].key, *s_renSwitches[i].value);
	}
	fprintf(f, "# ssaa: 1..3 (superamostragem do quadro no modo HD)\n");
	fprintf(f, "ssaa = %d\n", g_ren.ssaa);
	fprintf(f, "anisotropy = %d\n", g_ren.anisotropy);
	fprintf(f, "# lod_bias: -2..2 (negativo = mais detalhe)\n");
	fprintf(f, "lod_bias = %d\n", g_ren.lodBias);
	fprintf(f, "contact_shadows = %d\n", g_ren.shadows);
	fprintf(f, "# texturas_2k: 1 = usa as texturas de 2048 px (menos memoria de video)\n");
	fprintf(f, "texturas_2k = %d\n", g_ren.textureHalf);
	fprintf(f, "fullscreen = %d\n", g_ren.fullscreen);
	fprintf(f, "window_width = %d\n", g_ren.windowW);
	fprintf(f, "window_height = %d\n", g_ren.windowH);
	fclose(f);
}

void Ren_ToggleMode(void)
{
	g_ren.mode = (g_ren.mode == REN_MODE_HD) ? REN_MODE_CLASSIC : REN_MODE_HD;
	REN_LOG("graphics mode: %s\n", g_ren.mode == REN_MODE_HD ? "RENAISSANCE HD" : "CLASSIC");
	Ren_Hd_OnModeChanged();
	Ren_SaveConfig();
}

// -------------------------------------------------------------------- harness

enum RenScriptOp
{
	REN_OP_WAIT,
	REN_OP_HOLD,
	REN_OP_RELEASE,
	REN_OP_RELEASEALL,
	REN_OP_UNTIL,
	REN_OP_SAVESTATE,
	REN_OP_LOADSTATE,
	REN_OP_MODE,
	REN_OP_SHOT,
	REN_OP_MENU,
	REN_OP_MARK,
	REN_OP_DUMP,
	REN_OP_TRACE,
	REN_OP_EXIT,
	REN_OP_CAM,
	REN_OP_KART,
	REN_OP_LEVEL,
	REN_OP_PODIUM,
	REN_OP_ITEM,
	REN_OP_AUTOPILOT,
	REN_OP_TAPUNTIL,
};

struct RenScriptCmd
{
	int op;
	int pad;
	int a;
	int b;
	char text[96];
};

#define REN_SCRIPT_MAX 4096

struct RenHarness
{
	struct RenScriptCmd cmds[REN_SCRIPT_MAX];
	int count;
	int pc;
	int waitLeft;
	int untilLeft;
	u16 held[4];
	int padUsed[4];
	int active;
	unsigned vblank;
	unsigned frame;
	// capture
	FILE *ffmpeg;
	int dumpW;
	int dumpH;
	int dumpEnabled;
	char dumpPath[512];
	char shotDir[512];
	char pendingShot[96];
	u8 *pixels;
	int pixelsCap;
	int presentFbo;
	unsigned presentTex;
	int presentW;
	int presentH;
	int autopilot;
	// trace
	FILE *trace;
	int traceEnabled;
	int exitFrame;
	// frame time stats
	u64 lastCounter;
	FILE *timing;
};

global_variable struct RenHarness s_rh;

internal u16 Ren_ButtonMask(const char *name)
{
	struct
	{
		const char *n;
		u16 m;
	} table[] = {{"SELECT", 0x1},  {"START", 0x8},      {"UP", 0x10},      {"RIGHT", 0x20},  {"DOWN", 0x40},  {"LEFT", 0x80},
	             {"L2", 0x100},    {"R2", 0x200},       {"L1", 0x400},     {"R1", 0x800},    {"TRIANGLE", 0x1000},
	             {"CIRCLE", 0x2000}, {"CROSS", 0x4000}, {"SQUARE", 0x8000}};

	for (size_t i = 0; i < sizeof(table) / sizeof(table[0]); i++)
	{
		if (strcmp(table[i].n, name) == 0)
		{
			return table[i].m;
		}
	}

	return 0;
}

internal u16 Ren_ButtonMaskList(char *list)
{
	u16 mask = 0;
	char *tok = strtok(list, "+,");

	while (tok != NULL)
	{
		u16 m = Ren_ButtonMask(tok);
		if (m == 0)
		{
			fprintf(stderr, "[Renaissance] unknown button '%s'\n", tok);
		}
		mask |= m;
		tok = strtok(NULL, "+,");
	}

	return mask;
}

internal struct RenScriptCmd *Ren_ScriptPush(int op, int pad, int a, int b, const char *text)
{
	struct RenScriptCmd *cmd;

	if (s_rh.count >= REN_SCRIPT_MAX)
	{
		return NULL;
	}

	cmd = &s_rh.cmds[s_rh.count++];
	cmd->op = op;
	cmd->pad = pad;
	cmd->a = a;
	cmd->b = b;
	cmd->text[0] = '\0';
	if (text != NULL)
	{
		snprintf(cmd->text, sizeof(cmd->text), "%s", text);
	}
	return cmd;
}

internal int Ren_LoadScript(const char *path)
{
	FILE *f = fopen(path, "r");
	char line[256];
	int pad = 0;

	if (f == NULL)
	{
		fprintf(stderr, "[Renaissance] cannot open script: %s\n", path);
		return 0;
	}

	while (fgets(line, sizeof(line), f) != NULL)
	{
		char op[32] = {0};
		char a1[96] = {0};
		char a2[32] = {0};
		char a3[32] = {0};
		char *hash = strchr(line, '#');
		int n;

		if (hash != NULL)
		{
			*hash = '\0';
		}

		n = sscanf(line, " %31s %95s %31s %31s", op, a1, a2, a3);
		if (n < 1)
		{
			continue;
		}

		if (strcmp(op, "wait") == 0)
		{
			Ren_ScriptPush(REN_OP_WAIT, pad, atoi(a1), 0, NULL);
		}
		else if (strcmp(op, "pad") == 0)
		{
			pad = atoi(a1) & 3;
			s_rh.padUsed[pad] = 1;
		}
		else if (strcmp(op, "tap") == 0)
		{
			// tap BTN [hold=4] [after=20]
			u16 mask = Ren_ButtonMaskList(a1);
			int hold = (n >= 3) ? atoi(a2) : 4;
			int after = (n >= 4) ? atoi(a3) : 20;
			Ren_ScriptPush(REN_OP_HOLD, pad, mask, 0, NULL);
			Ren_ScriptPush(REN_OP_WAIT, pad, hold, 0, NULL);
			Ren_ScriptPush(REN_OP_RELEASE, pad, mask, 0, NULL);
			Ren_ScriptPush(REN_OP_WAIT, pad, after, 0, NULL);
		}
		else if (strcmp(op, "hold") == 0)
		{
			Ren_ScriptPush(REN_OP_HOLD, pad, Ren_ButtonMaskList(a1), 0, NULL);
		}
		else if (strcmp(op, "release") == 0)
		{
			Ren_ScriptPush(REN_OP_RELEASE, pad, Ren_ButtonMaskList(a1), 0, NULL);
		}
		else if (strcmp(op, "releaseall") == 0)
		{
			Ren_ScriptPush(REN_OP_RELEASEALL, pad, 0, 0, NULL);
		}
		else if (strcmp(op, "until") == 0)
		{
			// until COND [arg] [timeoutVBlanks]
			Ren_ScriptPush(REN_OP_UNTIL, pad, (n >= 3) ? atoi(a2) : 0, (n >= 4) ? atoi(a3) : 36000, a1);
		}
		else if (strcmp(op, "savestate") == 0)
		{
			Ren_ScriptPush(REN_OP_SAVESTATE, pad, 0, 0, NULL);
		}
		else if (strcmp(op, "loadstate") == 0)
		{
			Ren_ScriptPush(REN_OP_LOADSTATE, pad, 0, 0, NULL);
		}
		else if (strcmp(op, "mode") == 0)
		{
			Ren_ScriptPush(REN_OP_MODE, pad, strcmp(a1, "hd") == 0 ? REN_MODE_HD : (strcmp(a1, "classic") == 0 ? REN_MODE_CLASSIC : 2), 0, NULL);
		}
		else if (strcmp(op, "menu") == 0)
		{
			// menu toggle|up|down|left|right|ok|back  (video options overlay)
			local_persist const char *const names[] = {"up", "down", "left", "right", "ok", "back", "toggle"};
			for (int k = 0; k < 7; k++)
			{
				if (strcmp(a1, names[k]) == 0)
				{
					Ren_ScriptPush(REN_OP_MENU, pad, k, 0, NULL);
				}
			}
		}
		else if (strcmp(op, "shot") == 0)
		{
			Ren_ScriptPush(REN_OP_SHOT, pad, 0, 0, a1);
		}
		else if (strcmp(op, "mark") == 0)
		{
			Ren_ScriptPush(REN_OP_MARK, pad, 0, 0, a1);
		}
		else if (strcmp(op, "dump") == 0)
		{
			Ren_ScriptPush(REN_OP_DUMP, pad, strcmp(a1, "on") == 0, 0, NULL);
		}
		else if (strcmp(op, "trace") == 0)
		{
			Ren_ScriptPush(REN_OP_TRACE, pad, strcmp(a1, "on") == 0, 0, NULL);
		}
		else if (strcmp(op, "tapuntil") == 0)
		{
			// tapuntil BTN COND [timeoutVBlanks]: presses BTN once a second until COND holds
			Ren_ScriptPush(REN_OP_TAPUNTIL, pad, Ren_ButtonMaskList(a1), (n >= 4) ? atoi(a3) : 6000, a2);
		}
		else if (strcmp(op, "autopilot") == 0)
		{
			Ren_ScriptPush(REN_OP_AUTOPILOT, pad, strcmp(a1, "on") == 0, 0, NULL);
		}
		else if (strcmp(op, "exit") == 0)
		{
			Ren_ScriptPush(REN_OP_EXIT, pad, 0, 0, NULL);
		}
		else if (strcmp(op, "kart") == 0)
		{
			Ren_ScriptPush(REN_OP_KART, pad, 0, 0, a1); // kart x,y,z,tx,tz: puts the first kart there, stopped, facing the target (collision tests)
		}
		else if (strcmp(op, "level") == 0)
		{
			Ren_ScriptPush(REN_OP_LEVEL, pad, atoi(a1), 0, NULL); // level N: loads any level in adventure mode (inspection)
		}
		else if (strcmp(op, "podium") == 0)
		{
			Ren_ScriptPush(REN_OP_PODIUM, pad, 0, 0, a1); // podium hub,first,second,third,prize model: award scene (inspection)
		}
		else if (strcmp(op, "item") == 0)
		{
			Ren_ScriptPush(REN_OP_ITEM, pad, atoi(a1), 0, NULL); // item N: puts this item in the first kart's hands (inspection)
		}
		else if (strcmp(op, "cam") == 0)
		{
			Ren_ScriptPush(REN_OP_CAM, pad, 0, 0, a1); // cam x,y,z,tx,ty,tz | cam off (inspection of the rebuilt world)
		}
		else
		{
			fprintf(stderr, "[Renaissance] unknown script op '%s'\n", op);
		}
	}

	fclose(f);
	s_rh.active = 1;
	s_rh.padUsed[0] = 1;
	return 1;
}

int Ren_Harness_TurboTiming(void)
{
	return g_ren.turbo;
}

int Ren_Harness_WantsInputOverride(void)
{
	return s_rh.active;
}

internal void Ren_Harness_Exit(void)
{
	REN_LOG("harness exit at frame %u vblank %u\n", s_rh.frame, s_rh.vblank);
	Ren_TexPack_DumpAll();
	Platform_LogFlush();
	if (s_rh.ffmpeg != NULL)
	{
		pclose(s_rh.ffmpeg);
		s_rh.ffmpeg = NULL;
	}
	if (s_rh.trace != NULL)
	{
		fclose(s_rh.trace);
		s_rh.trace = NULL;
	}
	if (s_rh.timing != NULL)
	{
		fclose(s_rh.timing);
		s_rh.timing = NULL;
	}
	exit(0);
}

// Runs script commands. Called once per emulated VBlank (60 Hz) from the pad poll.
internal void Ren_Harness_Step(void)
{
	s_rh.vblank++;

	if (s_rh.vblank == 1 && g_ren.turbo)
	{
		// Unthrottled runs must advance SPU/XA from the VBlank clock, exactly
		// like the built-in replay mode does, or audio-gated waits never end.
		NativeAudio_SetDeterministicRenderMode(1);
	}

	while (s_rh.pc < s_rh.count)
	{
		struct RenScriptCmd *cmd = &s_rh.cmds[s_rh.pc];

		if (s_rh.waitLeft > 0)
		{
			s_rh.waitLeft--;
			return;
		}

		switch (cmd->op)
		{
		case REN_OP_WAIT:
			s_rh.waitLeft = cmd->a;
			s_rh.pc++;
			if (s_rh.waitLeft > 0)
			{
				s_rh.waitLeft--;
				return;
			}
			break;
		case REN_OP_HOLD:
			s_rh.held[cmd->pad] |= (u16)cmd->a;
			s_rh.pc++;
			break;
		case REN_OP_RELEASE:
			s_rh.held[cmd->pad] &= (u16)~cmd->a;
			s_rh.pc++;
			break;
		case REN_OP_RELEASEALL:
			s_rh.held[cmd->pad] = 0;
			s_rh.pc++;
			break;
		case REN_OP_UNTIL:
			if (s_rh.untilLeft == 0)
			{
				s_rh.untilLeft = cmd->b + 1;
			}
			if (Ren_Game_Cond(cmd->text, cmd->a))
			{
				REN_LOG("until %s %d: met at vblank %u frame %u\n", cmd->text, cmd->a, s_rh.vblank, s_rh.frame);
				s_rh.untilLeft = 0;
				s_rh.pc++;
				break;
			}
			s_rh.untilLeft--;
			if (s_rh.untilLeft <= 1)
			{
				REN_LOG("until %s %d: TIMEOUT at vblank %u\n", cmd->text, cmd->a, s_rh.vblank);
				s_rh.untilLeft = 0;
				s_rh.pc++;
				break;
			}
			return;
		case REN_OP_TAPUNTIL:
			if (Ren_Game_Cond(cmd->text, 0) || s_rh.untilLeft > cmd->b)
			{
				REN_LOG("tapuntil %s: %s at vblank %u\n", cmd->text, (s_rh.untilLeft > cmd->b) ? "TIMEOUT" : "met", s_rh.vblank);
				s_rh.held[cmd->pad] &= (u16)~cmd->a;
				s_rh.untilLeft = 0;
				s_rh.pc++;
				break;
			}
			if ((s_rh.untilLeft % 60) < 8)
			{
				s_rh.held[cmd->pad] |= (u16)cmd->a;
			}
			else
			{
				s_rh.held[cmd->pad] &= (u16)~cmd->a;
			}
			s_rh.untilLeft++;
			return;
		case REN_OP_AUTOPILOT:
			s_rh.autopilot = cmd->a;
			s_rh.pc++;
			break;
		case REN_OP_SAVESTATE:
			NativeSaveState_RequestSave();
			s_rh.pc++;
			break;
		case REN_OP_LOADSTATE:
			NativeSaveState_RequestLoad();
			s_rh.pc++;
			break;
		case REN_OP_MODE:
			if (cmd->a == 2)
			{
				g_ren.mode ^= 1;
			}
			else
			{
				g_ren.mode = cmd->a;
			}
			Ren_Hd_OnModeChanged();
			REN_LOG("script mode -> %s at frame %u\n", g_ren.mode == REN_MODE_HD ? "hd" : "classic", s_rh.frame);
			s_rh.pc++;
			break;
		case REN_OP_MENU:
			Ren_Menu_Action(cmd->a);
			s_rh.pc++;
			break;
		case REN_OP_SHOT:
			snprintf(s_rh.pendingShot, sizeof(s_rh.pendingShot), "%s", cmd->text);
			s_rh.pc++;
			break;
		case REN_OP_MARK:
			REN_LOG("mark %s: vblank %u frame %u\n", cmd->text, s_rh.vblank, s_rh.frame);
			s_rh.pc++;
			break;
		case REN_OP_DUMP:
			s_rh.dumpEnabled = cmd->a;
			s_rh.pc++;
			break;
		case REN_OP_TRACE:
			s_rh.traceEnabled = cmd->a;
			s_rh.pc++;
			break;
		case REN_OP_LEVEL:
			Ren_Game_TestLevel(cmd->a);
			s_rh.pc++;
			break;
		case REN_OP_PODIUM:
			Ren_Game_TestPodium(cmd->text);
			s_rh.pc++;
			break;
		case REN_OP_ITEM:
			if (GAME_TRACKER != NULL && GAME_TRACKER->drivers[0] != NULL)
			{
				const int item = cmd->a % 100;
				GAME_TRACKER->drivers[0]->heldItemID = (DriverHeldItem)item;
				GAME_TRACKER->drivers[0]->numHeldItems = (item == 10 || item == 11) ? 3 : 0;
				GAME_TRACKER->drivers[0]->numWumpas = (cmd->a >= 100) ? 10 : 0; // 100 + N: the stronger one
				GAME_TRACKER->drivers[0]->itemRollTimer = 0;
			}
			s_rh.pc++;
			break;
		case REN_OP_KART:
		{
			float k[5];
			if (sscanf(cmd->text, "%f,%f,%f,%f,%f", &k[0], &k[1], &k[2], &k[3], &k[4]) == 5)
			{
				Ren_Game_PlaceKart(k[0], k[1], k[2], k[3], k[4]);
			}
			s_rh.pc++;
			break;
		}
		case REN_OP_CAM:
			g_renDebugCam[6] = (sscanf(cmd->text, "%f,%f,%f,%f,%f,%f", &g_renDebugCam[0], &g_renDebugCam[1], &g_renDebugCam[2], &g_renDebugCam[3], &g_renDebugCam[4],
			                           &g_renDebugCam[5]) == 6)
			                       ? 1.0f
			                       : 0.0f;
			s_rh.pc++;
			break;
		case REN_OP_EXIT:
			Ren_Harness_Exit();
			break;
		default:
			s_rh.pc++;
			break;
		}
	}
}

void Ren_Harness_OnVBlankInput(struct PlatformInputPadSnapshot *pads, int padCount)
{
	if (!s_rh.active)
	{
		return;
	}

	Ren_Harness_Step();

	for (int i = 0; i < padCount && i < 4; i++)
	{
		struct PlatformInputPadSnapshot *snapshot = &pads[i];
		u16 buttons = (u16)~(s_rh.held[i] | ((i == 0 && s_rh.autopilot) ? Ren_Game_AutopilotButtons(s_rh.vblank) : 0));

		if (!s_rh.padUsed[i])
		{
			snapshot->connected = 0;
			snapshot->status = 0xff;
			snapshot->id = 0xff;
			snapshot->buttons[0] = 0xff;
			snapshot->buttons[1] = 0xff;
			continue;
		}

		snapshot->connected = 1;
		snapshot->status = 0;
		snapshot->id = 0x41;
		snapshot->buttons[0] = (u8)(buttons & 0xff);
		snapshot->buttons[1] = (u8)(buttons >> 8);
		snapshot->analog[0] = 0x80;
		snapshot->analog[1] = 0x80;
		snapshot->analog[2] = 0x80;
		snapshot->analog[3] = 0x80;
	}
}

// Per game frame (main loop), before game logic.
internal void Ren_Harness_FrameBegin(void)
{
	s_rh.frame++;

	if (s_rh.trace != NULL && s_rh.traceEnabled)
	{
		Ren_Game_WriteTrace(s_rh.trace, s_rh.frame);
	}

	if (s_rh.timing != NULL)
	{
		const u64 now = SDL_GetPerformanceCounter();
		if (s_rh.lastCounter != 0)
		{
			const double ms = (double)(now - s_rh.lastCounter) * 1000.0 / (double)SDL_GetPerformanceFrequency();
			fprintf(s_rh.timing, "%u %.4f\n", s_rh.frame, ms);
		}
		s_rh.lastCounter = now;
	}

	if (s_rh.exitFrame > 0 && (int)s_rh.frame >= s_rh.exitFrame)
	{
		Ren_Harness_Exit();
	}
}

int Ren_GetPresentFramebuffer(void)
{
	if (!g_ren.headless)
	{
		return 0;
	}

	if (s_rh.presentFbo == 0 || s_rh.presentW != g_windowWidth || s_rh.presentH != g_windowHeight)
	{
		GLuint fbo = (GLuint)s_rh.presentFbo;
		GLuint tex = s_rh.presentTex;

		if (fbo == 0)
		{
			glGenFramebuffers(1, &fbo);
			glGenTextures(1, &tex);
		}

		glBindTexture(GL_TEXTURE_2D, tex);
		glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MIN_FILTER, GL_NEAREST);
		glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MAG_FILTER, GL_NEAREST);
		glTexImage2D(GL_TEXTURE_2D, 0, GL_RGBA, g_windowWidth, g_windowHeight, 0, GL_RGBA, GL_UNSIGNED_BYTE, NULL);
		glBindTexture(GL_TEXTURE_2D, 0);
		glBindFramebuffer(GL_FRAMEBUFFER, fbo);
		glFramebufferTexture2D(GL_FRAMEBUFFER, GL_COLOR_ATTACHMENT0, GL_TEXTURE_2D, tex, 0);
		glClearColor(0, 0, 0, 1);
		glClear(GL_COLOR_BUFFER_BIT);
		s_rh.presentFbo = (int)fbo;
		s_rh.presentTex = tex;
		s_rh.presentW = g_windowWidth;
		s_rh.presentH = g_windowHeight;
	}

	return s_rh.presentFbo;
}

internal void Ren_Harness_WriteShot(const char *name, const u8 *rgba, int w, int h)
{
	char path[768];
	FILE *f;

	snprintf(path, sizeof(path), "%s/%s.ppm", s_rh.shotDir[0] ? s_rh.shotDir : ".", name);
	f = fopen(path, "wb");
	if (f == NULL)
	{
		REN_LOG("cannot write shot %s\n", path);
		return;
	}

	fprintf(f, "P6\n%d %d\n255\n", w, h);
	for (int y = h - 1; y >= 0; y--)
	{
		const u8 *row = rgba + (size_t)y * w * 4;
		for (int x = 0; x < w; x++)
		{
			fwrite(row + x * 4, 1, 3, f);
		}
	}
	fclose(f);
	REN_LOG("shot %s (frame %u)\n", path, s_rh.frame);
}

// Sound of a recording: what the mixer rendered in this vblank goes to <dump>.s16 (44100 Hz, stereo) while the
// recording is on, and <dump>.idx keeps the vblank of every recorded frame, so picture and sound match exactly.
void Ren_Harness_DumpAudio(const s16 *pcm, int frames, int wanted)
{
	static FILE *f;
	char path[800];
	s16 silence[2] = {0, 0};
	if (s_rh.dumpPath[0] == '\0' || !s_rh.dumpEnabled)
	{
		return;
	}
	if (f == NULL)
	{
		snprintf(path, sizeof(path), "%s.s16", s_rh.dumpPath);
		f = fopen(path, "wb");
		if (f == NULL)
		{
			return;
		}
		REN_LOG("sound of the recording starts at vblank %u\n", s_rh.vblank);
	}
	fwrite(pcm, 4, (size_t)frames, f);
	for (; frames < wanted; frames++)
	{
		fwrite(silence, 4, 1, f);
	}
	fflush(f);
}

// Called right after the frame was presented into `fbo` (before swap).
void Ren_OnPresented(int fbo, int x, int y, int w, int h)
{
	const int wantDump = (s_rh.dumpPath[0] != '\0') && s_rh.dumpEnabled;
	const int wantShot = s_rh.pendingShot[0] != '\0';
	const int fullW = g_windowWidth;
	const int fullH = g_windowHeight;

	(void)x;
	(void)y;
	(void)w;
	(void)h;

	if (s_rh.timing != NULL)
	{
		// Frame-time measurements must include the GPU work of this frame.
		glFinish();
	}

	if (!wantDump && !wantShot)
	{
		return;
	}

	if (s_rh.pixelsCap < fullW * fullH * 4)
	{
		s_rh.pixelsCap = fullW * fullH * 4;
		s_rh.pixels = (u8 *)realloc(s_rh.pixels, (size_t)s_rh.pixelsCap);
	}

	glBindFramebuffer(GL_READ_FRAMEBUFFER, (GLuint)fbo);
	if (fbo == 0)
	{
		glReadBuffer(GL_BACK);
	}
	glPixelStorei(GL_PACK_ALIGNMENT, 1);
	glReadPixels(0, 0, fullW, fullH, GL_RGBA, GL_UNSIGNED_BYTE, s_rh.pixels);
	glBindFramebuffer(GL_READ_FRAMEBUFFER, 0);

	if (wantShot)
	{
		if (Ren_Mid_Drawing())
		{
			char name[160];
			snprintf(name, sizeof(name), "%s_meio", s_rh.pendingShot);
			Ren_Harness_WriteShot(name, s_rh.pixels, fullW, fullH);
		}
		else
		{
			Ren_Harness_WriteShot(s_rh.pendingShot, s_rh.pixels, fullW, fullH);
			s_rh.pendingShot[0] = '\0';
		}
	}

	if (wantDump)
	{
		if (s_rh.ffmpeg == NULL)
		{
			char cmd[1024];
			snprintf(cmd, sizeof(cmd),
			         "ffmpeg -v error -y -f rawvideo -pix_fmt rgba -s %dx%d -r %d -i - -vf vflip -c:v libx264 -preset veryfast -crf 16 -pix_fmt yuv420p '%s'",
			         fullW & ~1, fullH & ~1, (getenv("REN_60") != NULL && atoi(getenv("REN_60")) == 1) ? 60 : 30, s_rh.dumpPath);
			s_rh.ffmpeg = popen(cmd, "w");
			s_rh.dumpW = fullW;
			s_rh.dumpH = fullH;
		}

		if (s_rh.ffmpeg != NULL && s_rh.dumpW == fullW && s_rh.dumpH == fullH)
		{
			static FILE *index;
			if (index == NULL)
			{
				char path[800];
				snprintf(path, sizeof(path), "%s.idx", s_rh.dumpPath);
				index = fopen(path, "w");
			}
			if (index != NULL)
			{
				fprintf(index, "%u %u\n", s_rh.vblank, s_rh.frame);
				fflush(index);
			}
			const int evenW = fullW & ~1;
			const int evenH = fullH & ~1;
			for (int row = 0; row < evenH; row++)
			{
				fwrite(s_rh.pixels + (size_t)row * fullW * 4, 4, (size_t)evenW, s_rh.ffmpeg);
			}
		}
	}
}

// ------------------------------------------------------------------------ CLI

internal void Ren_PrintHelp(void)
{
	printf(REN_GAME_TITLE " options:\n"
	       "  --ren-mode classic|hd     graphics mode for this run (config file is not changed)\n"
	       "  --ren-assets DIR          HD asset root (default: assets_hd next to the executable)\n"
	       "  --ren-size WxH            window size\n"
	       "  --ren-ssaa N              supersampling 1..3\n"
	       "  --ren-lod N               force LOD 0..3\n"
	       "  test harness:\n"
	       "  --ren-headless            hidden window, muted audio, config never written\n"
	       "  --ren-turbo               deterministic unthrottled timing\n"
	       "  --ren-script FILE         scripted pad input\n"
	       "  --ren-dump FILE.mp4       record presented frames through ffmpeg\n"
	       "  --ren-shots DIR           directory for script 'shot NAME' captures (PPM)\n"
	       "  --ren-trace FILE          per-frame simulation trace\n"
	       "  --ren-timing FILE         per-frame wall time (ms)\n"
	       "  --ren-exit-frame N        quit after N frames\n"
	       "  --ren-debug-boxes / --ren-debug-noskip / --ren-log-models\n");
}

int Ren_ConfigureFromArgs(int argc, char **argv)
{
	Ren_LoadConfig();

	for (int i = 1; i < argc; i++)
	{
		const char *arg = argv[i];
		const char *next = (i + 1 < argc) ? argv[i + 1] : NULL;

		if (strncmp(arg, "--ren-", 6) != 0)
		{
			continue;
		}

		if (strcmp(arg, "--ren-help") == 0)
		{
			Ren_PrintHelp();
			return 2;
		}
		else if (strcmp(arg, "--ren-headless") == 0)
		{
			g_ren.headless = 1;
		}
		else if (strcmp(arg, "--ren-turbo") == 0)
		{
			g_ren.turbo = 1;
		}
		else if (strcmp(arg, "--ren-debug-boxes") == 0)
		{
			g_ren.debugBoxes = 1;
		}
		else if (strcmp(arg, "--ren-dev-partial") == 0)
		{
			g_ren.devPartial = 1;
		}
		else if (strcmp(arg, "--ren-tex-2k") == 0)
		{
			g_ren.textureHalf = 1;
		}
		else if (strcmp(arg, "--ren-tex-4k") == 0)
		{
			g_ren.textureHalf = 0;
		}
		else if (strcmp(arg, "--ren-profile") == 0)
		{
			for (int k = 0; k < 5; k++)
			{
				if (SDL_strcasecmp(next, s_renProfileNames[k]) == 0)
				{
					g_ren.profile = k;
				}
			}
			Ren_ApplyProfile();
			i++;
		}
		else if (strcmp(arg, "--ren-set") == 0)
		{
			// --ren-set hd_karts=0  (same keys as renaissance.ini)
			for (unsigned k = 0; k < sizeof(s_renSwitches) / sizeof(s_renSwitches[0]); k++)
			{
				const size_t len = strlen(s_renSwitches[k].key);
				if (strncmp(next, s_renSwitches[k].key, len) == 0 && next[len] == '=')
				{
					*s_renSwitches[k].value = atoi(next + len + 1) != 0;
				}
			}
			i++;
		}
		else if (strcmp(arg, "--ren-debug-noskip") == 0)
		{
			g_ren.debugNoSkip = 1;
		}
		else if (strcmp(arg, "--ren-log-models") == 0)
		{
			g_ren.logModels = 1;
		}
		else if (next == NULL)
		{
			fprintf(stderr, "[Renaissance] option %s needs a value\n", arg);
			return 1;
		}
		else if (strcmp(arg, "--ren-mode") == 0)
		{
			s_renModeFromCli = (strcmp(next, "classic") == 0) ? REN_MODE_CLASSIC : REN_MODE_HD;
			i++;
		}
		else if (strcmp(arg, "--ren-assets") == 0)
		{
			snprintf(s_renAssetRoot, sizeof(s_renAssetRoot), "%s", next);
			i++;
		}
		else if (strcmp(arg, "--ren-size") == 0)
		{
			sscanf(next, "%dx%d", &g_ren.windowW, &g_ren.windowH);
			i++;
		}
		else if (strcmp(arg, "--ren-ssaa") == 0)
		{
			g_ren.ssaa = atoi(next);
			i++;
		}
		else if (strcmp(arg, "--ren-lod") == 0)
		{
			g_ren.forceLod = atoi(next);
			i++;
		}
		else if (strcmp(arg, "--ren-script") == 0)
		{
			if (!Ren_LoadScript(next))
			{
				return 1;
			}
			i++;
		}
		else if (strcmp(arg, "--ren-dump") == 0)
		{
			snprintf(s_rh.dumpPath, sizeof(s_rh.dumpPath), "%s", next);
			s_rh.dumpEnabled = 1;
			i++;
		}
		else if (strcmp(arg, "--ren-shots") == 0)
		{
			snprintf(s_rh.shotDir, sizeof(s_rh.shotDir), "%s", next);
			i++;
		}
		else if (strcmp(arg, "--ren-trace") == 0)
		{
			s_rh.trace = fopen(next, "w");
			s_rh.traceEnabled = 1;
			i++;
		}
		else if (strcmp(arg, "--ren-timing") == 0)
		{
			s_rh.timing = fopen(next, "w");
			i++;
		}
		else if (strcmp(arg, "--ren-exit-frame") == 0)
		{
			s_rh.exitFrame = atoi(next);
			i++;
		}
		else
		{
			fprintf(stderr, "[Renaissance] unknown option %s\n", arg);
			return 1;
		}
	}

	if (s_renModeFromCli >= 0)
	{
		g_ren.mode = s_renModeFromCli;
	}

	if (g_ren.headless)
	{
		// Never make noise or steal focus during automated runs.
		SDL_SetHint(SDL_HINT_AUDIO_DRIVER, "dummy");
	}

	return 0;
}

// ------------------------------------------------------------------ menu input
// The original menus take cross and circle as "yes", triangle and square as "no": with the letters of the player's
// pad that made both A and B confirm. Here A is always yes and B always no; the race commands are not touched.
unsigned int Ren_Input_MenuPad(int player, unsigned int tapped)
{
	local_persist const struct RectMenu *lastMenu;
	local_persist int lastBack;
	unsigned int out = tapped & ~(unsigned int)(BTN_CIRCLE | BTN_TRIANGLE | BTN_SQUARE_one);

	if ((tapped & BTN_CIRCLE) != 0)
	{
		out |= BTN_TRIANGLE; // what the menus read as "back"
	}
	if (player == 0 && !g_ren.headless)
	{
		const bool *kb = SDL_GetKeyboardState(NULL);
		const int back = (kb != NULL && kb[SDL_SCANCODE_BACKSPACE] && !Ren_Menu_BlocksInput());
		// Enter is START: inside a menu that was already open it means "yes"
		if ((tapped & BTN_START) != 0 && kb != NULL && kb[SDL_SCANCODE_RETURN] && lastMenu == ptrActiveMenu && GAME_TRACKER->cooldownfromPauseUntilUnpause == 0)
		{
			out = (out & ~(unsigned int)BTN_START) | BTN_CROSS_one;
		}
		if (back && !lastBack)
		{
			out |= BTN_TRIANGLE;
		}
		lastBack = back;
		lastMenu = ptrActiveMenu;
	}
	return out;
}

// The texts of the disc, plus the ones of this version; the button named in a text follows the menus' A and B.
void Ren_Lang_Install(char ***strings, int count)
{
	local_persist char *table[LNG_REN_END];
	for (int i = 0; i < LNG_REN_END; i++)
	{
		table[i] = (i < count) ? (*strings)[i] : "";
		if (i < count && table[i] != NULL)
		{
			const char from = (strstr(table[i], "TO RETURN") != NULL) ? '^' : (strstr(table[i], "TO FORMAT") != NULL) ? '@' : '\0';
			for (char *c = table[i]; from != '\0' && *c != '\0'; c++)
			{
				if (*c == from)
				{
					*c = (from == '^') ? '@' : '*';
				}
			}
		}
	}
	table[LNG_REN_EXIT_GAME] = "EXIT GAME";
	table[LNG_REN_EXIT_CONFIRM] = "EXIT GAME?";
	*strings = table;
}

void Ren_ExitGame(void)
{
	SDL_Event e;
	memset(&e, 0, sizeof(e));
	e.type = SDL_EVENT_QUIT;
	REN_LOG("saida pedida pelo menu\n");
	SDL_PushEvent(&e);
}
