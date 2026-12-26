// CTR Renaissance - HD race interface, laid out like the one of the 2019 remake: stopwatch and fruit at
// the top, portraits on the left, big position in the corner, map and meters on the right. One to four
// players, every mode. All pictures are ours (tools/hud_icones.py) or come from our own models.
//
// Presentation only. The game's own HUD functions still run every frame (some of them also keep times
// and counters). While they run, what they draw goes to a list nobody shows (Ren_Hud_MuteBegin/End) and
// this file draws the same values; loose texts (Ren_Hud_Text) are redrawn with the sharp letters.

#define REN_HUD_RING 4
#define REN_HUD_PLAYERS 4
#define REN_HUD_MARKS 16
#define REN_HUD_COUNTERS 4
#define REN_HUD_ROWS 8
#define REN_HUD_TEXTS 16
#define REN_HUD_LAPS 7
#define REN_HUD_ARROWS 12
#define REN_HUD_MAP_UP 8 // the hub's map is enlarged this many times and smoothed
#define REN_HUD_MAP_BOX_W 320.0f
#define REN_HUD_MAP_BOX_H 340.0f
#define REN_HUD_MAP_ROAD 11.0f // half width of the drawn road
#define REN_HUD_MAP_PAD 20.0f
#define REN_HUD_MAP_RES 2 // texels per sheet unit

enum RenHudIcon // cells of assets_hd/hud/icones.png
{
	REN_HI_CLOCK, REN_HI_WUMPA, REN_HI_SHINE, REN_HI_CRATE, REN_HI_SKULL, REN_HI_HEART, REN_HI_CRYSTAL, REN_HI_TROPHY, REN_HI_KEY, REN_HI_RELIC,
	REN_HI_TURBO, REN_HI_BOMB, REN_HI_MISSILE, REN_HI_TNT, REN_HI_POTION, REN_HI_SHIELD, REN_HI_AKU, REN_HI_ALARM, REN_HI_ORB, REN_HI_BOMB3, REN_HI_MISSILE3,
	REN_HI_INVISIBLE, REN_HI_ENGINE, REN_HI_NITRO, REN_HI_POTION_RED, REN_HI_SHIELD_BLUE, REN_HI_UKA
};

struct RenHudPlayer
{
	int on, id;
	float x, y, w, h; // viewport in game units
	int lap, laps, rank, rankShown, wumpa, wumpaShown, slot, icon, itemCount, juiced;
	float rankPop, wumpaPop, itemPop;
	int meter, meterReady;
	float meterValue, meterMark;
	int gauge; // 1: big speedometer
	float speed, jump;
	int jumpColor;
	char jumpText[8];
	int fly; // fruit on its way to the counter
	float flyX, flyY, flyT;
	int score, scoreShown, scoreIcon, team; // battle
	int crates, cratesAll, cratesIcon;
	int lock, lockBall, lockWhite; // something is chasing this driver
	float lockX, lockY, lockDist;
	float finalLap; // 0..1 of the banner's life, <0 = none
	int arrows;
	struct
	{
		float x, y, s;
		int team;
	} arrow[3];
};

struct RenHudFrame
{
	unsigned serial;
	int players, hub, active;
	float time;
	struct RenHudPlayer p[REN_HUD_PLAYERS];
	// clock
	int clock, clockBlue, clockFlash; // clock: 1 corner, 2 middle of a split screen
	char timeText[16];
	int lapTimes;
	char lapTime[REN_HUD_LAPS][16];
	int goal;
	char goalLabel[24], goalTime[16];
	struct RenSelColor goalColor;
	// drivers' list
	int rows, rowDone, faces;
	struct
	{
		float x, y;
		int driver, character, hurt;
	} face[10];
	// map
	int map, mapVector;
	float mapX, mapY;
	int marks;
	struct
	{
		float x, y, r; // texels of the vector map, radius on the sheet
		int kind;      // 0 driver, 1 player, 2 ghost, 3 warp ball, 4 its target
		int character, driver;
	} mark[REN_HUD_MARKS];
	int counters;
	struct
	{
		float x, y;
		int anchor; // 0 left, 1 centre, 2 right
		char text[24];
	} counter[REN_HUD_COUNTERS];
	int texts;
	struct
	{
		float x, y, size;
		int align;
		struct RenSelColor a, b;
		char text[64];
	} text[REN_HUD_TEXTS];
	int lights, lightOn; // start lights: how many are on (4 = green)
	float lightY;
	float notice; // seconds left of the plate of the secret driver
};

global_variable struct
{
	struct RenHudFrame ring[REN_HUD_RING];
	int head;
	int open, muted, shineMuted;
	u32 *savedOt, *shineOt;
	u32 sink[1024];
	float time;
	int lastRank[4], lastWumpa[4], lastItem[4];
	float rankAge[4], wumpaAge[4], itemAge[4];
	unsigned lightSerial, bannerSerial[4];
	int lightOn;
	float lightY, banner[4];
	// hub map (picture) and track map (drawn from the path of the track)
	int mapLevel, mapW, mapH, mapDirty;
	u32 mapHash;
	u8 *mapPixels;
	int lineLevel, lineW, lineH, lineDirty, lineOk;
	const void *linePath;
	u8 *linePixels;
	float lineScale, lineX0, lineY0;
	GLuint mapTex, lineTex, iconTex, prog;
	GLint uSheet, uTex, uAtlas;
	int mode;
	GLuint modeTex;
	const float *sheet;
} s_rhud = {.lastRank = {-1, -1, -1, -1}, .lastWumpa = {-1, -1, -1, -1}, .lastItem = {-1, -1, -1, -1}, .mapLevel = -1, .lineLevel = -1};

int Ren_Hud_Active(void)
{
	const struct GameTracker *gGT = GAME_TRACKER;
	return Ren_Ui_Active() && gGT->numPlyrCurrGame >= 1 && gGT->numPlyrCurrGame <= 4 && (gGT->hudFlags & HUD_FLAG_RACE_HUD) != 0 &&
	       (gGT->gameMode1 & (PAUSE_ALL | END_OF_RACE | LOADING | MAIN_MENU)) == 0 && g_loadingStage == LOAD_IDLE;
}

internal int Ren_Hud_Now(void)
{
	return Ren_Hud_Active() && s_rhud.ring[s_rhud.head].serial == s_renGameFrame + 1u;
}

void Ren_Hud_MuteBegin(void)
{
	if (!s_rhud.muted && Ren_Hud_Now())
	{
		s_rhud.muted = 1;
		s_rhud.savedOt = (u32 *)GAME_TRACKER->pushBuffer_UI.ptrOT;
		memset(s_rhud.sink, 0xff, sizeof(s_rhud.sink));
		GAME_TRACKER->pushBuffer_UI.ptrOT = (void *)s_rhud.sink;
	}
}

void Ren_Hud_MuteEnd(void)
{
	if (s_rhud.muted)
	{
		s_rhud.muted = 0;
		GAME_TRACKER->pushBuffer_UI.ptrOT = (void *)s_rhud.savedOt;
	}
}

// what is drawn through the driver's own list
void Ren_Hud_ShineBegin(const struct Driver *d)
{
	if (!s_rhud.shineMuted && Ren_Hud_Now())
	{
		s_rhud.shineMuted = 1;
		s_rhud.shineOt = (u32 *)GAME_TRACKER->pushBuffer[d->driverID].ptrOT;
		memset(s_rhud.sink, 0xff, sizeof(s_rhud.sink));
		GAME_TRACKER->pushBuffer[d->driverID].ptrOT = (void *)s_rhud.sink;
	}
}

void Ren_Hud_ShineEnd(const struct Driver *d)
{
	if (s_rhud.shineMuted)
	{
		s_rhud.shineMuted = 0;
		GAME_TRACKER->pushBuffer[d->driverID].ptrOT = (void *)s_rhud.shineOt;
	}
}

internal struct RenHudFrame *Ren_Hud_Frame(void)
{
	return &s_rhud.ring[s_rhud.head];
}

internal struct RenHudPlayer *Ren_Hud_P(const struct Driver *d)
{
	return (d != NULL && d->driverID < REN_HUD_PLAYERS && Ren_Hud_Now()) ? &Ren_Hud_Frame()->p[d->driverID] : NULL;
}

// ------------------------------------------------------------------ collecting

internal void Ren_Hud_Colors(int flags, struct RenSelColor *a, struct RenSelColor *b)
{
	const int c = flags & 0xfff;
	if (c == ORANGE || c == ORANGE_RED || c >= NUM_COLORS)
	{
		*a = (struct RenSelColor){1.0f, 0.80f, 0.06f, 1.0f};
		*b = (struct RenSelColor){0.98f, 0.24f, 0.02f, 1.0f};
	}
	else if (c == SILVER)
	{
		*a = (struct RenSelColor){1.0f, 1.0f, 1.0f, 1.0f};
		*b = (struct RenSelColor){0.62f, 0.68f, 0.78f, 1.0f};
	}
	else
	{
		const u32 t = g_ptrColor[c][0], u = g_ptrColor[c][2];
		*a = (struct RenSelColor){(float)(t & 255) / 255.0f, (float)((t >> 8) & 255) / 255.0f, (float)((t >> 16) & 255) / 255.0f, 1.0f};
		*b = (struct RenSelColor){(float)(u & 255) / 255.0f, (float)((u >> 8) & 255) / 255.0f, (float)((u >> 16) & 255) / 255.0f, 1.0f};
	}
}

// Before the game draws its HUD: this layer ends up in front of it.
void Ren_Hud_Begin(void)
{
	struct GameTracker *gGT = GAME_TRACKER;
	struct RenHudFrame *f;
	s_rhud.open = 0;
	if (!Ren_Hud_Active())
	{
		return;
	}
	s_rhud.open = 1;
	s_rhud.head = (s_rhud.head + 1) % REN_HUD_RING;
	f = Ren_Hud_Frame();
	memset(f, 0, sizeof(*f));
	s_rhud.time += fminf((float)gGT->elapsedTimeMS, 100.0f) / 1000.0f;
	f->time = s_rhud.time;
	f->serial = s_renGameFrame + 1u;
	f->players = gGT->numPlyrCurrGame;
	f->hub = gGT->levelID >= GEM_STONE_VALLEY && gGT->levelID <= CITADEL_CITY;
	f->notice = f->hub ? Ren_Capivara_Notice() : 0.0f;
	for (int i = 0; i < f->players; i++)
	{
		const RECT16 *r = &gGT->pushBuffer[i].rect;
		struct RenHudPlayer *p = &f->p[i];
		p->on = gGT->drivers[i] != NULL;
		p->id = i;
		p->x = (float)r->x;
		p->y = (float)r->y;
		p->w = (float)r->w;
		p->h = (float)r->h;
		p->icon = -1;
		p->finalLap = (s_renGameFrame + 1u - s_rhud.bannerSerial[i] <= 1u && s_rhud.bannerSerial[i] != 0) ? s_rhud.banner[i] : -1.0f;
	}
	f->lights = s_renGameFrame - s_rhud.lightSerial <= 2u && s_rhud.lightSerial != 0;
	f->lightOn = s_rhud.lightOn;
	f->lightY = s_rhud.lightY;
	Ren_Select_Queue(REN_HUD_FRONT, s_rhud.head, (u32 *)gGT->pushBuffer_UI.ptrOT);
}

// After it: this one ends up behind.
void Ren_Hud_End(void)
{
	s_rhud.open = 0;
	if (Ren_Hud_Now())
	{
		Ren_Select_Queue(REN_HUD_BACK, s_rhud.head, (u32 *)GAME_TRACKER->pushBuffer_UI.ptrOT + 4);
	}
}

// A line of text of the game's HUD. 1 = this layer draws it (or drops it, inside a muted stretch).
int Ren_Hud_Text(const char *str, int len, int x, int y, int font, int flags)
{
	struct RenHudFrame *f = Ren_Hud_Frame();
	int i;
	if (!s_rhud.open || !Ren_Hud_Now())
	{
		return 0;
	}
	if (s_rhud.muted)
	{
		return 1;
	}
	for (i = 0; str[i] != '\0' && (len < 0 || i < len); i++)
	{
		if ((u8)str[i] >= 0x80 || str[i] == '@' || str[i] == '[' || str[i] == '^' || str[i] == '*') // pad buttons, other alphabets
		{
			return 0;
		}
	}
	if (f->texts >= REN_HUD_TEXTS || i >= (int)sizeof(f->text[0].text))
	{
		return 0;
	}
	memcpy(f->text[f->texts].text, str, (size_t)i);
	f->text[f->texts].text[i] = '\0';
	f->text[f->texts].x = (float)x;
	f->text[f->texts].y = (float)y + ((font == FONT_BIG) ? 8.5f : 4.0f);
	f->text[f->texts].size = (font == FONT_BIG) ? 92.0f : 48.0f;
	f->text[f->texts].align = (flags & JUSTIFY_CENTER) ? 1 : (flags & JUSTIFY_RIGHT) ? 2 : 0;
	Ren_Hud_Colors(flags, &f->text[f->texts].a, &f->text[f->texts].b);
	f->texts++;
	return 1;
}

internal void Ren_Hud_TimeText(char *out, size_t n, int t)
{
	const int m = t / 0xe100;
	snprintf(out, n, "%d:%02d:%02d", m, (t / 0x3c0) % 60, (int)(((long long)t * 100 / 0x3c0) % 100));
}

void Ren_Hud_Clock(const struct Driver *d)
{
	struct GameTracker *gGT = GAME_TRACKER;
	struct RenHudFrame *f = Ren_Hud_Frame();
	if (!Ren_Hud_Now())
	{
		return;
	}
	f->clock = 1;
	f->clockBlue = gGT->frozenTimeRemaining != 0;
	Ren_Hud_TimeText(f->timeText, sizeof(f->timeText), d->timeElapsedInRace);
	if ((gGT->gameMode1 & RELIC_RACE) != 0)
	{
		const u32 *won = advProgress.rewards;
		const int id = gGT->levelID;
		int kind = 0, color;
		if (CHECK_ADV_BIT(won, id + ADV_REWARD_FIRST_PLATINUM_RELIC) || CHECK_ADV_BIT(won, id + ADV_REWARD_FIRST_GOLD_RELIC))
		{
			kind = 2;
		}
		else if (CHECK_ADV_BIT(won, id + ADV_REWARD_FIRST_SAPPHIRE_RELIC))
		{
			kind = 1;
		}
		color = (kind == 2) ? SILVER : (kind == 1) ? PAPU_YELLOW : TROPY_LIGHT_BLUE;
		f->goal = 1;
		Ren_Ui_CopyText(f->goalLabel, lngStrings[(kind == 2) ? LNG_PLATINUM : (kind == 1) ? LNG_GOLD : LNG_SAPPHIRE]);
		snprintf(f->goalTime, sizeof(f->goalTime), "%d:%d%d:%d%d", (int)relicTime_1min, (int)relicTime_10sec, (int)relicTime_1sec, (int)relicTime_10ms, (int)relicTime_1ms);
		{
			struct RenSelColor unused;
			Ren_Hud_Colors(color, &f->goalColor, &unused);
		}
	}
	else if ((gGT->gameMode1 & TIME_TRIAL) != 0)
	{
		const int n = (d->lapIndex + 1 < gGT->numLaps) ? d->lapIndex + 1 : gGT->numLaps;
		for (int i = 0; i < n && i < REN_HUD_LAPS; i++)
		{
			const int k = d->driverID * 7 + i;
			snprintf(f->lapTime[i], sizeof(f->lapTime[i]), "%d:%d%d:%d%d", (int)lapMinuteUnits[k], (int)lapSecondTens[k], (int)lapSecondUnits[k], (int)lapCentisecondTens[k], (int)lapCentisecondUnits[k]);
			f->lapTimes = i + 1;
		}
	}
}

// Time that runs down: crystal challenge (corner) and battles of two or more (middle).
void Ren_Hud_LimitClock(int left, int middle)
{
	struct RenHudFrame *f = Ren_Hud_Frame();
	if (Ren_Hud_Now())
	{
		f->clock = middle ? 2 : 1;
		f->clockFlash = left < 0x3840 && (GAME_TRACKER->timer & 4) != 0;
		Ren_Hud_TimeText(f->timeText, sizeof(f->timeText), (left > 0) ? left : 0);
	}
}

void Ren_Hud_Meter(const struct Driver *d)
{
	struct RenHudPlayer *p = Ren_Hud_P(d);
	if (p != NULL)
	{
		const float normal = (float)d->const_AccelSpeed_ClassStat, top = (float)d->const_SacredFireSpeed, v = (float)d->speedometerNeedleValue;
		p->meter = 1;
		if (d->turbo_MeterRoomLeft != 0 && d->const_turboMaxRoom > 0)
		{
			p->meterValue = 1.0f - (float)d->turbo_MeterRoomLeft / (float)(d->const_turboMaxRoom * ELAPSED_MS);
			p->meterReady = d->turbo_MeterRoomLeft <= d->const_turboLowRoomWarning * ELAPSED_MS;
		}
		p->meterMark = (d->const_turboMaxRoom > 0) ? 1.0f - (float)d->const_turboLowRoomWarning / (float)d->const_turboMaxRoom : 0.7f;
		p->gauge = GAME_TRACKER->numPlyrCurrGame == 1 && (HudAndDebugFlags & 8) != 0;
		// same scale as the game's needle: the last part of the dial is the turbo's
		p->speed = (v <= normal) ? 0.62f * fmaxf(v, 0.0f) / fmaxf(normal, 1.0f) : 0.62f + 0.38f * fminf((v - normal) / fmaxf(top, 1.0f), 1.0f);
		p->jump = fminf((float)d->jumpMeter / (float)UI_JUMP_METER_MAX, 1.0f);
		p->jumpColor = (d->jumpMeter < UI_JUMP_METER_HANG_TIME_SMALL) ? 0 : (d->jumpMeter < UI_JUMP_METER_HANG_TIME_MEDIUM) ? 1 : (d->jumpMeter < UI_JUMP_METER_HANG_TIME_LARGE) ? 2 : 3;
		snprintf(p->jumpText, sizeof(p->jumpText), "%03d", ((int)d->jumpMeter * 100 / 0x3c0) % 1000);
	}
}

void Ren_Hud_Player(const struct Driver *d)
{
	struct GameTracker *gGT = GAME_TRACKER;
	struct RenHudPlayer *p = Ren_Hud_P(d);
	const float dt = fminf((float)gGT->elapsedTimeMS, 100.0f) / 1000.0f;
	const int i = d->driverID;
	if (p == NULL)
	{
		return;
	}
	if ((d->actionsFlagSet & ACTION_RACE_FINISHED) != 0)
	{
		if (gGT->numPlyrCurrGame > 1 && (gGT->gameMode1 & (BATTLE_MODE | CRYSTAL_CHALLENGE)) == 0)
		{
			p->rankShown = 2;
			p->rank = d->driverRank + 1;
		}
		return;
	}
	if ((gGT->gameMode1 & (BATTLE_MODE | CRYSTAL_CHALLENGE)) == 0)
	{
		p->laps = gGT->numLaps;
		p->lap = (d->lapIndex + 1 > gGT->numLaps) ? gGT->numLaps : d->lapIndex + 1;
	}
	Ren_Hud_Meter(d);
	if ((gGT->gameMode1 & (RELIC_RACE | TIME_TRIAL | BATTLE_MODE | CRYSTAL_CHALLENGE)) == 0)
	{
		if (s_rhud.lastRank[i] != d->driverRank)
		{
			s_rhud.lastRank[i] = d->driverRank;
			s_rhud.rankAge[i] = 0.0f;
		}
		s_rhud.rankAge[i] += dt;
		p->rankShown = 1;
		p->rank = d->driverRank + 1;
		p->rankPop = fmaxf(0.0f, 1.0f - s_rhud.rankAge[i] / 0.35f);
	}
	if ((gGT->gameMode1 & (RELIC_RACE | TIME_TRIAL | CRYSTAL_CHALLENGE)) == 0)
	{
		if (s_rhud.lastWumpa[i] != d->numWumpas)
		{
			s_rhud.lastWumpa[i] = d->numWumpas;
			s_rhud.wumpaAge[i] = 0.0f;
		}
		s_rhud.wumpaAge[i] += dt;
		p->wumpaShown = 1;
		p->wumpa = d->numWumpas;
		p->juiced = d->numWumpas >= DRIVER_WUMPA_JUICED_COUNT;
		p->wumpaPop = fmaxf(0.0f, 1.0f - s_rhud.wumpaAge[i] / 0.25f);
	}
	if ((gGT->gameMode1 & RELIC_RACE) != 0)
	{
		p->crates = d->numTimeCrates;
		p->cratesAll = gGT->timeCratesInLEV;
		p->cratesIcon = REN_HI_CRATE;
	}
	if ((gGT->gameMode1 & CRYSTAL_CHALLENGE) != 0)
	{
		p->crates = d->numCrystals;
		p->cratesAll = gGT->numCrystalsInLEV;
		p->cratesIcon = REN_HI_CRYSTAL;
	}
	if ((gGT->gameMode1 & BATTLE_MODE) != 0)
	{
		p->team = d->BattleHUD.teamID & 3;
		if ((gGT->gameMode1 & POINT_LIMIT) != 0)
		{
			p->scoreShown = 1;
			p->scoreIcon = REN_HI_SKULL;
			p->score = gGT->battleSetup.pointsPerTeam[d->BattleHUD.teamID];
		}
		else if ((gGT->gameMode1 & LIFE_LIMIT) != 0)
		{
			p->scoreShown = 1;
			p->scoreIcon = REN_HI_HEART;
			p->score = d->BattleHUD.numLives;
		}
	}
}

// The item the game is about to draw (also each picture of the roulette).
int Ren_Hud_Item(const struct Driver *d, int iconID, int count)
{
	local_persist const s8 plain[14] = {REN_HI_TURBO, REN_HI_BOMB, REN_HI_MISSILE, REN_HI_TNT, REN_HI_POTION, REN_HI_TURBO, REN_HI_SHIELD, REN_HI_AKU, REN_HI_ALARM, REN_HI_ORB, REN_HI_BOMB3, REN_HI_MISSILE3, REN_HI_INVISIBLE, REN_HI_ENGINE};
	struct RenHudPlayer *p = Ren_Hud_P(d);
	const int i = d->driverID;
	if (p == NULL)
	{
		return 0;
	}
	p->icon = (iconID == 0x32) ? REN_HI_UKA : (iconID == 0x14) ? REN_HI_NITRO : (iconID == 0x15) ? REN_HI_POTION_RED : (iconID == 0x17) ? REN_HI_SHIELD_BLUE : (iconID >= 5 && iconID < 19) ? plain[iconID - 5] : -1;
	if (p->icon < 0)
	{
		return 0;
	}
	p->slot = 1;
	p->itemCount = (d->heldItemID != HELD_ITEM_ROULETTE) ? count : 0;
	if (s_rhud.lastItem[i] != d->heldItemID)
	{
		s_rhud.lastItem[i] = d->heldItemID;
		s_rhud.itemAge[i] = 0.0f;
	}
	s_rhud.itemAge[i] += fminf((float)GAME_TRACKER->elapsedTimeMS, 100.0f) / 1000.0f;
	p->itemPop = (d->heldItemID == HELD_ITEM_ROULETTE) ? 0.0f : fmaxf(0.0f, 1.0f - s_rhud.itemAge[i] / 0.3f);
	return 1;
}

int Ren_Hud_Fly(const struct Driver *d, int x, int y, int left)
{
	struct RenHudPlayer *p = Ren_Hud_P(d);
	if (p == NULL)
	{
		return 0;
	}
	p->fly = 1;
	p->flyX = (float)x;
	p->flyY = (float)y;
	p->flyT = 1.0f - fminf((float)left / 5.0f, 1.0f);
	return 1;
}

void Ren_Hud_Lock(int player, int x, int y, int dist, int ball, int white)
{
	if (Ren_Hud_Now() && player >= 0 && player < REN_HUD_PLAYERS)
	{
		struct RenHudPlayer *p = &Ren_Hud_Frame()->p[player];
		p->lock = 1;
		p->lockBall = ball;
		p->lockWhite = white;
		p->lockX = (float)x;
		p->lockY = (float)y;
		p->lockDist = (float)dist;
	}
}

void Ren_Hud_HeadArrow(int player, int x, int y, int half, int team)
{
	if (Ren_Hud_Now() && player >= 0 && player < REN_HUD_PLAYERS)
	{
		struct RenHudPlayer *p = &Ren_Hud_Frame()->p[player];
		if (p->arrows < 3)
		{
			p->arrow[p->arrows].x = (float)x;
			p->arrow[p->arrows].y = (float)y;
			p->arrow[p->arrows].s = (float)half;
			p->arrow[p->arrows].team = team & 3;
			p->arrows++;
		}
	}
}

int Ren_Hud_Lights(int red1, int red2, int red3, int green, int y)
{
	if (!Ren_Hud_Active())
	{
		return 0;
	}
	s_rhud.lightSerial = s_renGameFrame + 1u;
	s_rhud.lightOn = green ? 4 : red1 + red2 + red3;
	s_rhud.lightY = (float)y / 4096.0f;
	return 1;
}

int Ren_Hud_FinalLap(int player, int left)
{
	if (!Ren_Hud_Active() || player < 0 || player >= REN_HUD_PLAYERS)
	{
		return 0;
	}
	s_rhud.bannerSerial[player] = s_renGameFrame + 1u;
	s_rhud.banner[player] = 1.0f - (float)left / 90.0f;
	return 1;
}

// One line of the drivers' list; 0 = the game draws its number.
int Ren_Hud_RankRow(int row, int finished)
{
	struct RenHudFrame *f = Ren_Hud_Frame();
	if (!Ren_Hud_Now() || row >= REN_HUD_ROWS)
	{
		return 0;
	}
	f->rows = row + 1;
	f->rowDone = finished;
	return 1;
}

// A driver's portrait: in the list (one player) or on the strip between the screens (x along the track).
#define UI_RANK_FACE_LAST_Y (3 * 27 + 57 + 12)
int Ren_Hud_RankFace(int driver, int x, int y)
{
	struct RenHudFrame *f = Ren_Hud_Frame();
	const struct Driver *d = (driver >= 0) ? GAME_TRACKER->drivers[driver] : NULL; // -1 = warp ball
	if (!Ren_Hud_Now() || f->faces >= 10)
	{
		return 0;
	}
	if (GAME_TRACKER->numPlyrCurrGame == 1 && x < 100 && y > UI_RANK_FACE_LAST_Y) // fifth to eighth are only passing by, under the big position number
	{
		return 1;
	}
	f->face[f->faces].x = (float)x;
	f->face[f->faces].y = (float)y;
	f->face[f->faces].driver = driver;
	f->face[f->faces].character = (driver >= 0) ? g_characterIDs[driver] : -1;
	f->face[f->faces].hurt = d != NULL && d->damageColorTimer != 0;
	f->faces++;
	return 1;
}

// ------------------------------------------------------------------------ map

// world -> flat map with the orientation the game gives this track, one scale for both axes
internal void Ren_Hud_MapFlat(const struct UIMap *map, float wx, float wz, float *x, float *y)
{
	const float sx = ((map->worldEndX - map->worldStartX) * map->iconSizeX < 0) ? -1.0f : 1.0f, sz = ((map->worldEndY - map->worldStartY) * map->iconSizeY < 0) ? -1.0f : 1.0f;
	switch (map->mode)
	{
	case 0: *x = wx * sx; *y = wz * sz; break;
	case 1: *x = -wz * sz; *y = wx * sx; break;
	case 2: *x = -wx * sx; *y = -wz * sz; break;
	default: *x = wz * sz; *y = -wx * sx; break;
	}
}

internal void Ren_Hud_LineSplat(float x0, float y0, float x1, float y1)
{
	const float reach = REN_HUD_MAP_ROAD * 2.0f * REN_HUD_MAP_RES, dx = x1 - x0, dy = y1 - y0, len = dx * dx + dy * dy;
	const int ax = (int)fmaxf(fminf(x0, x1) - reach, 0.0f), ay = (int)fmaxf(fminf(y0, y1) - reach, 0.0f);
	const int bx = (int)fminf(fmaxf(x0, x1) + reach, (float)(s_rhud.lineW - 1)), by = (int)fminf(fmaxf(y0, y1) + reach, (float)(s_rhud.lineH - 1));
	for (int y = ay; y <= by; y++)
	{
		for (int x = ax; x <= bx; x++)
		{
			const float px = (float)x + 0.5f - x0, py = (float)y + 0.5f - y0;
			const float t = (len > 0.0f) ? fminf(fmaxf((px * dx + py * dy) / len, 0.0f), 1.0f) : 0.0f;
			const float ex = px - dx * t, ey = py - dy * t, v = 1.0f - sqrtf(ex * ex + ey * ey) / reach;
			if (v > 0.0f)
			{
				const u8 c = (u8)(v * 255.0f + 0.5f);
				u8 *out = &s_rhud.linePixels[y * s_rhud.lineW + x];
				*out = (c > *out) ? c : *out;
			}
		}
	}
}

// The track as a smooth line of even width: a distance field drawn from the path points of the level,
// so its edge is sharp at any resolution and every shortcut the game knows is there.
internal void Ren_Hud_LineBuild(const struct UIMap *map)
{
	const struct Level *lev = GAME_TRACKER->level1;
	const int n = lev->cnt_restart_points;
	const struct CheckpointNode *cn = lev->ptr_restart_points;
	float lo[2] = {1e9f, 1e9f}, hi[2] = {-1e9f, -1e9f};
	float *p;
	if (s_rhud.lineLevel == GAME_TRACKER->levelID && s_rhud.linePath == (const void *)cn)
	{
		return;
	}
	s_rhud.lineLevel = GAME_TRACKER->levelID;
	s_rhud.linePath = cn;
	s_rhud.lineOk = 0;
	if (cn == NULL || n < 8 || n > 255)
	{
		return;
	}
	p = (float *)malloc((size_t)n * 2 * sizeof(float));
	for (int i = 0; i < n; i++)
	{
		Ren_Hud_MapFlat(map, (float)cn[i].pos.x, (float)cn[i].pos.z, &p[i * 2], &p[i * 2 + 1]);
		for (int k = 0; k < 2; k++)
		{
			lo[k] = fminf(lo[k], p[i * 2 + k]);
			hi[k] = fmaxf(hi[k], p[i * 2 + k]);
		}
	}
	s_rhud.lineScale = fminf((REN_HUD_MAP_BOX_W - 2.0f * REN_HUD_MAP_PAD) / fmaxf(hi[0] - lo[0], 1.0f), (REN_HUD_MAP_BOX_H - 2.0f * REN_HUD_MAP_PAD) / fmaxf(hi[1] - lo[1], 1.0f)) * REN_HUD_MAP_RES;
	s_rhud.lineX0 = REN_HUD_MAP_PAD * REN_HUD_MAP_RES - lo[0] * s_rhud.lineScale;
	s_rhud.lineY0 = REN_HUD_MAP_PAD * REN_HUD_MAP_RES - lo[1] * s_rhud.lineScale;
	s_rhud.lineW = ((int)((hi[0] - lo[0]) * s_rhud.lineScale + 2.0f * REN_HUD_MAP_PAD * REN_HUD_MAP_RES) + 3) & ~3;
	s_rhud.lineH = (int)((hi[1] - lo[1]) * s_rhud.lineScale + 2.0f * REN_HUD_MAP_PAD * REN_HUD_MAP_RES) + 1;
	free(s_rhud.linePixels);
	s_rhud.linePixels = (u8 *)calloc((size_t)(s_rhud.lineW * s_rhud.lineH), 1);
	for (int i = 0; i < n * 2; i++)
	{
		p[i] = p[i] * s_rhud.lineScale + ((i & 1) ? s_rhud.lineY0 : s_rhud.lineX0);
	}
	for (int i = 0; i < n; i++)
	{
		const int link[3] = {cn[i].nextIndex_forward, cn[i].nextIndex_left, cn[i].nextIndex_right};
		for (int k = 0; k < 3; k++)
		{
			const int b = link[k];
			int a0 = cn[i].nextIndex_backward, b1;
			float px, py;
			if (b >= n || b == i || (k > 0 && b == link[0]))
			{
				continue;
			}
			b1 = cn[b].nextIndex_forward;
			a0 = (a0 < n && a0 != b) ? a0 : i;
			b1 = (b1 < n && b1 != i) ? b1 : b;
			px = p[i * 2];
			py = p[i * 2 + 1];
			for (int s = 1; s <= 10; s++) // Catmull-Rom through the points
			{
				const float t = (float)s / 10.0f, t2 = t * t, t3 = t2 * t;
				const float w0 = -0.5f * t3 + t2 - 0.5f * t, w1 = 1.5f * t3 - 2.5f * t2 + 1.0f, w2 = -1.5f * t3 + 2.0f * t2 + 0.5f * t, w3 = 0.5f * t3 - 0.5f * t2;
				const float x = p[a0 * 2] * w0 + p[i * 2] * w1 + p[b * 2] * w2 + p[b1 * 2] * w3, y = p[a0 * 2 + 1] * w0 + p[i * 2 + 1] * w1 + p[b * 2 + 1] * w2 + p[b1 * 2 + 1] * w3;
				Ren_Hud_LineSplat(px, py, x, y);
				px = x;
				py = y;
			}
		}
	}
	free(p);
	s_rhud.lineDirty = 1;
	s_rhud.lineOk = 1;
}

internal void Ren_Hud_Mark(const struct UIMap *map, const s32 *pos, int kind, int driver, float radius)
{
	struct RenHudFrame *f = Ren_Hud_Frame();
	float x, y;
	if (f->marks >= REN_HUD_MARKS)
	{
		return;
	}
	Ren_Hud_MapFlat(map, (float)pos[0], (float)pos[2], &x, &y);
	f->mark[f->marks].x = x * s_rhud.lineScale + s_rhud.lineX0;
	f->mark[f->marks].y = y * s_rhud.lineScale + s_rhud.lineY0;
	f->mark[f->marks].r = radius;
	f->mark[f->marks].kind = kind;
	f->mark[f->marks].driver = driver;
	f->mark[f->marks].character = (driver >= 0) ? g_characterIDs[driver] : -1;
	f->marks++;
}

// The map of the race. 0 = this level has no path (arenas): the picture is used, if there is one.
int Ren_Hud_MapMarks(const struct UIMap *map)
{
	struct GameTracker *gGT = GAME_TRACKER;
	struct RenHudFrame *f = Ren_Hud_Frame();
	if (!Ren_Hud_Now() || map == NULL || f->hub)
	{
		return 0;
	}
	Ren_Hud_LineBuild(map);
	if (!s_rhud.lineOk)
	{
		return 0;
	}
	f->map = f->mapVector = 1;
	for (struct Thread *t = gGT->threadBuckets[GHOST].thread; t != NULL; t = t->siblingThread)
	{
		const struct Driver *d = (const struct Driver *)t->object;
		if (d != NULL && t->inst != NULL && d->ghostBoolInit != 0)
		{
			Ren_Hud_Mark(map, t->inst->matrix.t, 2, -1, 14.0f);
		}
	}
	for (int i = 7; i >= 0; i--) // the players last, on top
	{
		const struct Driver *d = gGT->drivers[i];
		if (d != NULL && d->instSelf != NULL)
		{
			const int human = i < gGT->numPlyrCurrGame;
			Ren_Hud_Mark(map, d->instSelf->matrix.t, human, i, human ? 25.0f : 18.0f);
		}
	}
	for (struct Thread *t = gGT->threadBuckets[TRACKING].thread; t != NULL; t = t->siblingThread)
	{
		if (t->inst != NULL && t->inst->model->id == DYNAMIC_WARPBALL)
		{
			const struct Driver *target = ((const struct TrackerWeapon *)t->inst->thread->object)->driverTarget;
			Ren_Hud_Mark(map, t->inst->matrix.t, 3, -1, 15.0f);
			if (target != NULL && target->instSelf != NULL)
			{
				Ren_Hud_Mark(map, target->instSelf->matrix.t, 4, -1, 30.0f);
			}
		}
	}
	return 1;
}

// The picture of the map as one grey image: how much road there is in each texel, enlarged and
// smoothed, so the shader can cut a clean edge out of it. Both halves, or only the bottom one.
internal void Ren_Hud_MapBuild(const struct Icon *top, const struct Icon *bottom)
{
	const struct Icon *part[2] = {top, bottom};
	const int up = REN_HUD_MAP_UP, pad = 4;
	int w = 0, h = 0, W, H, y0 = 0;
	float *src, *mid;
	u32 hash = 2166136261u;

	for (int k = 0; k < 2; k++)
	{
		if (part[k] != NULL)
		{
			const int pw = part[k]->texLayout.u1 - part[k]->texLayout.u0;
			w = (pw > w) ? pw : w;
			h += part[k]->texLayout.v2 - part[k]->texLayout.v0;
		}
	}
	if (w < 4 || h < 4 || w > 256 || h > 512)
	{
		return;
	}
	w += 2 * pad;
	h += 2 * pad;
	src = (float *)calloc((size_t)(w * h), sizeof(float));
	y0 = pad;
	for (int k = 0; k < 2; k++)
	{
		const struct TextureLayout *t;
		int pw, ph, mode;
		if (part[k] == NULL)
		{
			continue;
		}
		t = &part[k]->texLayout;
		pw = t->u1 - t->u0;
		ph = t->v2 - t->v0;
		mode = (t->tpage >> 7) & 3;
		for (int y = 0; y < ph; y++)
		{
			for (int x = 0; x < pw; x++)
			{
				const u16 c = Ren_Tp_Texel(t->tpage & 0x1f, (mode == 3) ? 2 : mode, t->clut, t->u0 + x, t->v0 + y);
				const int r = c & 31, g = (c >> 5) & 31, b = (c >> 10) & 31, m = (r > g) ? ((r > b) ? r : b) : ((g > b) ? g : b);
				src[(y0 + y) * w + (w - pad - pw) + x] = (float)m / 31.0f; // right aligned, like the game's
				hash = (hash ^ c) * 16777619u;
			}
		}
		y0 += ph;
	}
	if (hash == s_rhud.mapHash && s_rhud.mapW == w - 2 * pad && s_rhud.mapH == h - 2 * pad)
	{
		free(src);
		return;
	}
	s_rhud.mapHash = hash;
	s_rhud.mapW = w - 2 * pad;
	s_rhud.mapH = h - 2 * pad;
	W = w * up;
	H = h * up;
	mid = (float *)calloc((size_t)(W * h), sizeof(float));
	free(s_rhud.mapPixels);
	s_rhud.mapPixels = (u8 *)malloc((size_t)(W * H));
	for (int pass = 0; pass < 2; pass++)
	{
		const int n = pass ? H : W, m = pass ? h : w;
		for (int i = 0; i < n; i++)
		{
			const float at = ((float)i + 0.5f) / (float)up - 0.5f;
			const int c = (int)floorf(at + 0.5f);
			float k[7], sum = 0.0f;
			for (int j = 0; j < 7; j++)
			{
				const float d = (float)(c + j - 3) - at;
				k[j] = expf(-d * d / (2.0f * 0.92f * 0.92f));
				sum += k[j];
			}
			for (int o = 0; o < (pass ? W : h); o++)
			{
				float v = 0.0f;
				for (int j = 0; j < 7; j++)
				{
					const int q = c + j - 3;
					if (q >= 0 && q < m)
					{
						v += k[j] / sum * (pass ? mid[q * W + o] : src[o * w + q]);
					}
				}
				if (pass)
				{
					s_rhud.mapPixels[i * W + o] = (u8)(fminf(v, 1.0f) * 255.0f + 0.5f);
				}
				else
				{
					mid[o * W + i] = v;
				}
			}
		}
	}
	free(mid);
	free(src);
	s_rhud.mapDirty = 1;
}

void Ren_Hud_Map(const struct Icon *top, const struct Icon *bottom, int x, int y)
{
	struct RenHudFrame *f = Ren_Hud_Frame();
	struct GameTracker *gGT = GAME_TRACKER;
	int half = 0;
	if (!Ren_Hud_Now() || bottom == NULL)
	{
		return;
	}
	if (gGT->level1 != NULL && gGT->level1->ptrSpawnType1 != NULL && gGT->level1->ptrSpawnType1->count != 0)
	{
		const struct UIMapSpawnMetadata *meta = (const struct UIMapSpawnMetadata *)(ST1_GETPOINTERS(gGT->level1->ptrSpawnType1))[ST1_MAP];
		half = meta == NULL || meta->topHalfMode != 0;
	}
	if (s_rhud.mapLevel != gGT->levelID || (s_renGameFrame & 63u) == 0)
	{
		s_rhud.mapLevel = gGT->levelID;
		Ren_Hud_MapBuild(half ? NULL : top, bottom);
	}
	f->map = s_rhud.mapPixels != NULL;
	f->mapX = (float)x;
	f->mapY = (float)y;
	}

// Adventure counters, in the order relics, keys, trophies.
internal void Ren_Hud_Counter(int gameX, int gameY, int value)
{
	struct RenHudFrame *f = Ren_Hud_Frame();
	if (Ren_Hud_Now() && f->counters < REN_HUD_COUNTERS)
	{
		f->counter[f->counters].anchor = (gameX < 161) ? 0 : (gameX > 399) ? 2 : 1;
		f->counter[f->counters].x = (float)gameX;
		f->counter[f->counters].y = (float)gameY;
		snprintf(f->counter[f->counters].text, sizeof(f->counter[0].text), "%d", value);
		f->counters++;
	}
}

void Ren_Hud_HubCounters(int relicX, int keyX, int trophyX, int gameY)
{
	const struct GameTracker *gGT = GAME_TRACKER;
	Ren_Hud_Counter(relicX, gameY, gGT->currAdvProfile.numRelics - ((gGT->gameMode2 & INC_RELIC) != 0));
	Ren_Hud_Counter(keyX, gameY, gGT->currAdvProfile.numKeys - ((gGT->gameMode2 & INC_KEY) != 0));
	Ren_Hud_Counter(trophyX, gameY, gGT->currAdvProfile.numTrophies - ((gGT->gameMode2 & INC_TROPHY) != 0));
}

// The game's 3D pieces of the HUD (position number, fruit, crate, crystal, hub prizes) are drawn here instead.
int Ren_Hud_HidesModel(const struct Instance *inst)
{
	const struct RenHudFrame *f = Ren_Hud_Frame();
	const struct GameTracker *gGT = GAME_TRACKER;
	int id, slot;
	if (inst->model == NULL || !Ren_Hud_Active() || s_renGameFrame + 2u - f->serial >= 5u)
	{
		return 0;
	}
	id = inst->model->id;
	if (id == STATIC_BIG1 || id == STATIC_FRUITDISP || inst == ptrTimebox1)
	{
		return 1;
	}
	if (id == STATIC_CRYSTAL)
	{
		return (gGT->gameMode1 & CRYSTAL_CHALLENGE) != 0 && (inst == ptrMenuCrystal || inst == ptrHudCrystal);
	}
	slot = (id == STATIC_RELIC) ? UI_HUD_SLOT_RELIC : (id == STATIC_KEY) ? UI_HUD_SLOT_KEY : (id == STATIC_TROPHY) ? UI_HUD_SLOT_TROPHY : -1;
	if (f->counters > 0 && slot >= 0) // only the ones resting beside the counters, never a prize on its way
	{
		const struct UiElement2D *e = &g_hudStructPtr[0][slot];
		return inst->matrix.t[2] == e->z && inst->matrix.t[0] == UI_ConvertX_2(e->x, e->z);
	}
	return 0;
}

// --------------------------------------------------------------------- drawing

#define REN_HUD_RGBA(r, g, b, a) ((struct RenSelColor){r, g, b, a})
#define REN_HUD_ORANGE_A REN_HUD_RGBA(1.0f, 0.82f, 0.08f, 1.0f)
#define REN_HUD_ORANGE_B REN_HUD_RGBA(0.98f, 0.24f, 0.02f, 1.0f)
#define REN_HUD_PALE REN_HUD_RGBA(0.80f, 0.86f, 0.94f, 1.0f)

struct RenHudView
{
	float x0, y0, x1, y1, u; // place on the sheet, size of things
};

// sheet position of a point of the game's picture, held by the edge the game holds it by
internal void Ren_Hud_FromGame(const float *sheet, int anchor, float gx, float gy, float *x, float *y)
{
	const float wide = Ren_WideFactor() / 512.0f * sheet[2];
	*x = (anchor == 0) ? sheet[0] + gx * wide : (anchor == 2) ? sheet[0] + sheet[2] - (512.0f - gx) * wide : sheet[0] + sheet[2] * 0.5f + (gx - 256.0f) * wide;
	*y = sheet[1] + gy / 216.0f * sheet[3];
}

internal void Ren_Hud_Upload(GLuint *tex, const u8 *px, int w, int h)
{
	glActiveTexture(GL_TEXTURE0 + REN_TEX_UNIT0);
	if (*tex == 0)
	{
		glGenTextures(1, tex);
	}
	glBindTexture(GL_TEXTURE_2D, *tex);
	glPixelStorei(GL_UNPACK_ALIGNMENT, 1);
	glTexImage2D(GL_TEXTURE_2D, 0, GL_R8, w, h, 0, GL_RED, GL_UNSIGNED_BYTE, px);
	glPixelStorei(GL_UNPACK_ALIGNMENT, 4);
	glGenerateMipmap(GL_TEXTURE_2D);
	glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MIN_FILTER, GL_LINEAR_MIPMAP_LINEAR);
	glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MAG_FILTER, GL_LINEAR);
	glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_S, GL_CLAMP_TO_EDGE);
	glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_T, GL_CLAMP_TO_EDGE);
	glBindTexture(GL_TEXTURE_2D, 0);
	glActiveTexture(GL_TEXTURE0);
}

internal void Ren_Hud_Init(void)
{
	local_persist const char *vs = "#version 330 core\n"
	                               "layout(location=0) in vec2 aPos; layout(location=1) in vec2 aUv; layout(location=2) in vec4 aColor; layout(location=3) in vec4 aParam;\n"
	                               "uniform vec4 uSheet; out vec2 vUv; out vec4 vColor; out vec4 vParam;\n"
	                               "void main(){ vUv=aUv; vColor=aColor; vParam=aParam; vec2 q=(aPos-uSheet.xy)/uSheet.zw; gl_Position=vec4(q.x*2.0-1.0, 1.0-q.y*2.0, 0.0, 1.0); }\n";
	// 0 disc or ring (p0 = inner radius, p1 = soft edge), 1 map, 2 portrait cut in a disc, 3 in a square (p0/p1 = place in it, p2 = layer),
	// 4 arc from 180 to 270 degrees (p0 = inner radius, p1 = how much is lit)
	local_persist const char *fs =
	    "#version 330 core\n"
	    "in vec2 vUv; in vec4 vColor; in vec4 vParam; uniform sampler2D uTex; uniform sampler2DArray uAtlas; out vec4 o;\n"
	    "void main(){\n"
	    "  if (vParam.w < 0.5) { float r = length(vUv), w = max(fwidth(r), vParam.y);\n"
	    "    o = vec4(vColor.rgb, vColor.a * (1.0 - smoothstep(1.0 - w, 1.0, r)) * (vParam.x > 0.0 ? smoothstep(vParam.x - w, vParam.x, r) : 1.0));\n"
	    "  } else if (vParam.w < 1.5) {\n"
	    "    float d = texture(uTex, vUv).r, w = max(fwidth(d) * 0.8, 0.004); vec2 px = 1.0 / vec2(textureSize(uTex, 0));\n"
	    "    float road = smoothstep(0.50 - w, 0.50 + w, d), rim = smoothstep(0.24 - w, 0.24 + w, d);\n"
	    "    float sh = smoothstep(0.02, 0.30, texture(uTex, vUv - px * vec2(3.0, 7.0)).r) * 0.35;\n"
	    "    vec3 c = mix(vec3(0.03, 0.05, 0.10), vec3(1.0), road);\n"
	    "    float a = max(rim * mix(0.80, 0.92, road), sh); o = vec4(mix(vec3(0.0, 0.02, 0.06), c, rim), a * vColor.a);\n"
	    "  } else if (vParam.w < 3.5) { vec2 q = abs(vParam.xy); float r = vParam.w < 2.5 ? length(vParam.xy) : max(q.x, q.y), w = fwidth(r); vec4 t = texture(uAtlas, vec3(vUv, vParam.z));\n"
	    "    o = vec4(mix(vColor.rgb, t.rgb, t.a), vColor.a * (1.0 - smoothstep(1.0 - w, 1.0, r)));\n"
	    "  } else { float r = length(vUv), w = fwidth(r), a = clamp(atan(-vUv.y, -vUv.x) / 1.5707963, 0.0, 1.0), wa = w * 0.7;\n"
	    "    vec3 c = a < 0.6 ? mix(vec3(0.10, 0.85, 0.20), vec3(1.0, 0.86, 0.05), a / 0.6) : mix(vec3(1.0, 0.60, 0.03), vec3(0.95, 0.06, 0.03), (a - 0.6) / 0.4);\n"
	    "    float on = 1.0 - smoothstep(vParam.y - wa, vParam.y + wa, a), notch = smoothstep(0.012, 0.012 + wa, abs(fract(a * 8.0 + 0.5) - 0.5) / 8.0 + (a < 0.02 || a > 0.98 ? 1.0 : 0.0));\n"
	    "    float band = (1.0 - smoothstep(1.0 - w, 1.0, r)) * smoothstep(vParam.x - w, vParam.x, r);\n"
	    "    o = vec4(mix(c * 0.22, c, on) * mix(0.35, 1.0, notch), band * vColor.a * mix(0.72, 1.0, on)); }\n"
	    "}\n";
	if (s_rhud.prog == 0)
	{
		char path[1024];
		int w, h, n;
		u8 *px;
		s_rhud.prog = Ren_Hd_Compile(vs, fs);
		s_rhud.uSheet = glGetUniformLocation(s_rhud.prog, "uSheet");
		s_rhud.uTex = glGetUniformLocation(s_rhud.prog, "uTex");
		s_rhud.uAtlas = glGetUniformLocation(s_rhud.prog, "uAtlas");
		Ren_Hd_AssetPath(path, sizeof(path), "hud/icones.png");
		px = Ren_Hd_FileExists(path) ? stbi_load(path, &w, &h, &n, 4) : NULL;
		if (px != NULL)
		{
			glGenTextures(1, &s_rhud.iconTex);
			glActiveTexture(GL_TEXTURE0 + REN_TEX_UNIT0);
			glBindTexture(GL_TEXTURE_2D, s_rhud.iconTex);
			glTexImage2D(GL_TEXTURE_2D, 0, GL_RGBA8, w, h, 0, GL_RGBA, GL_UNSIGNED_BYTE, px);
			glGenerateMipmap(GL_TEXTURE_2D);
			glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MIN_FILTER, GL_LINEAR_MIPMAP_LINEAR);
			glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MAG_FILTER, GL_LINEAR);
			glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MAX_LEVEL, 4);
			glBindTexture(GL_TEXTURE_2D, 0);
			glActiveTexture(GL_TEXTURE0);
		}
		stbi_image_free(px);
	}
	if (s_rhud.mapDirty && s_rhud.mapPixels != NULL)
	{
		s_rhud.mapDirty = 0;
		Ren_Hud_Upload(&s_rhud.mapTex, s_rhud.mapPixels, (s_rhud.mapW + 8) * REN_HUD_MAP_UP, (s_rhud.mapH + 8) * REN_HUD_MAP_UP);
	}
	if (s_rhud.lineDirty && s_rhud.linePixels != NULL)
	{
		s_rhud.lineDirty = 0;
		Ren_Hud_Upload(&s_rhud.lineTex, s_rhud.linePixels, s_rhud.lineW, s_rhud.lineH);
	}
}

// sends what was gathered with this file's own shapes
internal void Ren_Hud_Flush(GLuint tex)
{
	if (s_rsel.n > 0)
	{
		glUseProgram(s_rhud.prog);
		glUniform4fv(s_rhud.uSheet, 1, s_rhud.sheet);
		glUniform1i(s_rhud.uTex, REN_TEX_UNIT0);
		glUniform1i(s_rhud.uAtlas, REN_TEX_UNIT0 + 1);
		glActiveTexture(GL_TEXTURE0 + REN_TEX_UNIT0 + 1);
		glBindTexture(GL_TEXTURE_2D_ARRAY, s_tp.array);
		glActiveTexture(GL_TEXTURE0 + REN_TEX_UNIT0);
		glBindTexture(GL_TEXTURE_2D, tex);
		glBindVertexArray(s_rsel.vao);
		glBindBuffer(GL_ARRAY_BUFFER, s_rsel.vbo);
		glBufferSubData(GL_ARRAY_BUFFER, 0, (GLsizeiptr)((size_t)s_rsel.n * sizeof(struct RenSelVertex)), s_rsel.verts);
		glDrawArrays(GL_TRIANGLES, 0, s_rsel.n);
		glBindBuffer(GL_ARRAY_BUFFER, 0);
		glBindTexture(GL_TEXTURE_2D, 0);
		glActiveTexture(GL_TEXTURE0 + REN_TEX_UNIT0 + 1);
		glBindTexture(GL_TEXTURE_2D_ARRAY, 0);
		glActiveTexture(GL_TEXTURE0);
	}
	s_rsel.n = 0;
}

// Things are drawn in the order they are asked for; what can share a draw call does.
// mode: 0 letters and flat shapes, 1 this file's shapes, 2 icons, 3 nothing pending
internal void Ren_Hud_Mode(int mode, GLuint tex)
{
	if (s_rhud.mode != mode || s_rhud.modeTex != tex || s_rsel.n > REN_SEL_MAX_VERTS - 600)
	{
		if (s_rhud.mode == 1)
		{
			Ren_Hud_Flush(s_rhud.modeTex);
		}
		else if (s_rhud.mode != 3)
		{
			Ren_Ui_Flush(s_rhud.sheet, (s_rhud.mode == 2) ? s_rhud.iconTex : s_rsel.tex);
		}
		s_rhud.mode = mode;
		s_rhud.modeTex = tex;
	}
}

internal float Ren_Hud_Say(const char *text, float x, float y, float size, int align, struct RenSelColor a, struct RenSelColor b)
{
	Ren_Hud_Mode(0, 0);
	return Ren_Select_Text(text, x, y, size, align, a, b, 0.26f, 0.0f);
}

internal void Ren_Hud_Icon(int icon, float x, float y, float size, float tilt, float alpha)
{
	const float u = (float)(icon % 8) / 8.0f, v = (float)(icon / 8) / 4.0f, h = size * 0.5f, c = cosf(tilt) * h, s = sinf(tilt) * h;
	const float xy[8] = {x - c + s, y - s - c, x + c + s, y + s - c, x + c - s, y + s + c, x - c - s, y - s + c};
	const float uv[8] = {u, v, u + 0.125f, v, u + 0.125f, v + 0.25f, u, v + 0.25f};
	if (icon >= 0 && s_rhud.iconTex != 0)
	{
		Ren_Hud_Mode(2, 0);
		Ren_Select_Quad(xy, uv, REN_HUD_RGBA(1, 1, 1, alpha), REN_HUD_RGBA(1, 1, 1, alpha), 0.0f, 0.0f, 0.0f, 5.0f);
	}
}

internal void Ren_Hud_Disc(float x, float y, float r, float inner, float soft, struct RenSelColor a, struct RenSelColor b)
{
	const float xy[8] = {x - r, y - r, x + r, y - r, x + r, y + r, x - r, y + r}, uv[8] = {-1, -1, 1, -1, 1, 1, -1, 1};
	Ren_Hud_Mode(1, 0);
	Ren_Select_Quad(xy, uv, a, b, inner, soft, 0.0f, 0.0f);
}

internal void Ren_Hud_Poly(float x0, float y0, float x1, float y1, float x2, float y2, float x3, float y3, struct RenSelColor a, struct RenSelColor b)
{
	Ren_Hud_Mode(0, 0);
	Ren_Select_Poly(x0, y0, x1, y1, x2, y2, x3, y3, a, b);
}

// a box leaning the way the remake's frames do
internal void Ren_Hud_Tile(float x, float y, float r, struct RenSelColor a, struct RenSelColor b)
{
	Ren_Hud_Poly(x - r * 0.98f, y - r * 0.93f, x + r * 1.03f, y - r, x + r * 0.98f, y + r * 0.93f, x - r * 1.03f, y + r, a, b);
}

// square: 0 = cut in a disc, 1 = tile
internal void Ren_Hud_FaceQuad(float x, float y, float r, int square, const float *map, int layer, float u0, float v0, float u1, float v1, float red)
{
	local_persist const float cx[4] = {-1, 1, 1, -1}, cy[4] = {-1, -1, 1, 1};
	local_persist const float tx[4] = {-0.98f, 1.03f, 0.98f, -1.03f}, ty[4] = {-0.93f, -1.0f, 0.93f, 1.0f};
	local_persist const int corner[6] = {0, 1, 2, 0, 2, 3};
	Ren_Hud_Mode(1, 0);
	for (int i = 0; i < 6; i++)
	{
		const int c = corner[i];
		struct RenSelVertex *v = &s_rsel.verts[s_rsel.n++];
		// the frame painted around the portrait stays out
		const float u = u0 + (u1 - u0) * (0.5f + cx[c] * 0.40f), w = v0 + (v1 - v0) * (0.5f + cy[c] * 0.40f);
		memset(v, 0, sizeof(*v));
		v->x = x + (square ? tx[c] : cx[c]) * r;
		v->y = y + (square ? ty[c] : cy[c]) * r;
		v->u = map[0] + u * map[2];
		v->v = map[1] + w * map[3];
		v->r = 0.05f + 0.8f * red, v->g = 0.30f * (1.0f - red), v->b = 0.55f * (1.0f - red), v->a = 1.0f;
		v->p0 = cx[c];
		v->p1 = cy[c];
		v->p2 = (float)layer;
		v->kind = square ? 3.0f : 2.0f;
	}
}

// a driver's portrait; 0 = there is no HD picture of it
internal int Ren_Hud_Face(float x, float y, float r, int square, int character, float red)
{
	const struct Icon *ic = (character >= 0 && character < 16) ? GAME_TRACKER->ptrIcons[MetaDataCharacters[character].iconID] : NULL;
	const struct TextureLayout *t;
	u8 uv[4][2];
	const u8 *puv[4] = {uv[0], uv[1], uv[2], uv[3]};
	float map[4];
	int layer;
	if (ic == NULL)
	{
		return 0;
	}
	t = &ic->texLayout;
	uv[0][0] = t->u0, uv[0][1] = t->v0, uv[1][0] = t->u1, uv[1][1] = t->v1, uv[2][0] = t->u2, uv[2][1] = t->v2, uv[3][0] = t->u3, uv[3][1] = t->v3;
	layer = Ren_TexPack_LookupIcon(t->tpage, t->clut, puv, map) - REN_ICON_LAYER - 1;
	if (layer < 0)
	{
		return 0;
	}
	Ren_Hud_FaceQuad(x, y, r, square, map, layer, (float)t->u0, (float)t->v0, (float)t->u1, (float)t->v2, red);
	return 1;
}

// "unlocked" plate of the secret driver: slides down, waits, slides back
internal float Ren_Hud_NoticeY(const struct RenHudFrame *f)
{
	const float in = fminf(fminf((REN_CAPI_NOTICE - f->notice) * 3.0f, f->notice * 3.0f), 1.0f);
	return -160.0f + 420.0f * in * in * (3.0f - 2.0f * in);
}

internal void Ren_Hud_Notice(const struct RenHudFrame *f, float mid)
{
	const float y = Ren_Hud_NoticeY(f);
	struct RenTpImage *face = Ren_Capivara_Face();
	Ren_Hud_Mode(0, 0);
	Ren_Select_Shadow(mid + 24.0f, y + 8.0f, 410.0f, 60.0f, 16.0f, 0.34f);
	Ren_Ui_Plate(mid - 400.0f, y - 66.0f, 840.0f, 132.0f, 16.0f, REN_HUD_RGBA(0.012f, 0.170f, 0.360f, 0.86f), REN_HUD_RGBA(0.004f, 0.070f, 0.190f, 0.90f));
	Ren_Hud_Disc(mid - 380.0f, y, 98.0f, 0.0f, 0.0f, s_ruiGold, s_ruiFire);
	if (Ren_Tp_Load(face) == 1)
	{
		Ren_Hud_FaceQuad(mid - 380.0f, y, 90.0f, 0, face->map, face->layer, 0.0f, 0.0f, 256.0f, 256.0f, 0.0f);
	}
	Ren_Hud_Say("CAPIVARA EL\xC9" "TRICA", mid + 78.0f, y - 20.0f, 78.0f, 1, s_ruiGold, s_ruiFire);
	Ren_Hud_Say("LIBERADO!", mid + 78.0f, y + 38.0f, 46.0f, 1, s_ruiWhite, REN_HUD_PALE);
}

// digits in fixed places, so the clock does not dance; returns its width
internal float Ren_Hud_Digits(const char *text, float x, float y, float size, int middle, struct RenSelColor a, struct RenSelColor b)
{
	float w = 0.0f;
	char one[2] = {0, 0};
	for (const char *c = text; *c; c++)
	{
		w += (*c == ':' ? 0.28f : 0.52f) * size;
	}
	x -= middle ? w * 0.5f : 0.0f;
	for (const char *c = text; *c; c++)
	{
		const float k = (*c == ':' ? 0.28f : 0.52f) * size;
		one[0] = *c;
		Ren_Hud_Say(one, x + k * 0.5f, y, size, 1, a, b);
		x += k;
	}
	return w;
}

internal void Ren_Hud_DrawClock(const struct RenHudFrame *f, const struct RenHudView *v, float mid)
{
	struct RenSelColor a = REN_HUD_ORANGE_A, b = REN_HUD_ORANGE_B;
	if (f->clockBlue)
	{
		a = REN_HUD_RGBA(0.75f, 0.95f, 1.0f, 1.0f);
		b = REN_HUD_RGBA(0.10f, 0.50f, 1.0f, 1.0f);
	}
	if (f->clockFlash)
	{
		a = b = s_ruiWhite;
	}
	if (f->clock == 2)
	{
		const float y = (v->y0 + v->y1) * 0.5f;
		const float w = Ren_Hud_Digits(f->timeText, mid + 28.0f, y, 62.0f, 1, a, b);
		Ren_Hud_Icon(REN_HI_CLOCK, mid - w * 0.5f - 24.0f, y - 2.0f, 82.0f, -0.10f, 1.0f);
		return;
	}
	Ren_Hud_Icon(REN_HI_CLOCK, v->x0 + 92.0f, 84.0f, 118.0f, -0.10f, 1.0f);
	Ren_Hud_Digits(f->timeText, v->x0 + 154.0f, 84.0f, 82.0f, 0, a, b);
	for (int i = 0; i < f->lapTimes; i++)
	{
		char n[8];
		const float y = 162.0f + 42.0f * (float)i;
		snprintf(n, sizeof(n), "L%d", i + 1);
		Ren_Hud_Say(n, v->x0 + 92.0f, y, 38.0f, 1, s_ruiGold, REN_HUD_ORANGE_B);
		Ren_Hud_Digits(f->lapTime[i], v->x0 + 132.0f, y, 40.0f, 0, s_ruiWhite, REN_HUD_PALE);
	}
	if (f->goal)
	{
		Ren_Hud_Icon(REN_HI_RELIC, v->x0 + 92.0f, 186.0f, 84.0f, 0.0f, 1.0f);
		Ren_Hud_Say(f->goalLabel, v->x0 + 154.0f, 166.0f, 36.0f, 0, f->goalColor, f->goalColor);
		Ren_Hud_Digits(f->goalTime, v->x0 + 154.0f, 206.0f, 46.0f, 0, s_ruiWhite, REN_HUD_PALE);
	}
}

// curved wedge that fills while the kart slides, with a pin where the boost starts to count; jump bar beside it
internal void Ren_Hud_DrawMeter(const struct RenHudFrame *f, const struct RenHudPlayer *p, float right, float bottom, float u)
{
	const float w = 330.0f * u, x0 = right - w - 34.0f * u, low = 20.0f * u, high = 92.0f * u;
	const float flash = p->meterReady ? 0.5f + 0.5f * sinf(f->time * 26.0f) : 0.0f;
	const int parts = 22;
#define REN_HUD_RISE(t) (low + (high - low) * (t) * (t))
#define REN_HUD_BASE(t) (bottom - 16.0f * u * (t) * (t))
	for (int layer = 0; layer < 3; layer++)
	{
		const float grow = (layer == 0) ? 7.0f * u : 0.0f;
		for (int i = 0; i < parts; i++)
		{
			float t0 = (float)i / (float)parts, t1 = (float)(i + 1) / (float)parts;
			struct RenSelColor c0, c1;
			if (layer == 2)
			{
				if (t0 >= p->meterValue)
				{
					break;
				}
				t1 = fminf(t1, p->meterValue);
				c0 = (t0 < p->meterMark) ? REN_HUD_RGBA(0.30f + 0.70f * t0 / fmaxf(p->meterMark, 0.01f), 0.95f, 0.10f, 1.0f) : REN_HUD_RGBA(1.0f, 0.30f + 0.70f * flash, 0.05f + 0.75f * flash, 1.0f);
				c1 = REN_HUD_RGBA(c0.r * 0.80f, c0.g * 0.62f, c0.b * 0.6f, 1.0f);
			}
			else
			{
				c0 = c1 = layer ? REN_HUD_RGBA(0.90f, 0.94f, 1.0f, 0.34f) : REN_HUD_RGBA(0.02f, 0.04f, 0.10f, 0.62f);
			}
			Ren_Hud_Poly(x0 + t0 * w - ((i == 0) ? grow : 0.0f), REN_HUD_BASE(t0) - REN_HUD_RISE(t0) - grow, x0 + t1 * w + ((i == parts - 1) ? grow : 0.0f), REN_HUD_BASE(t1) - REN_HUD_RISE(t1) - grow,
			             x0 + t1 * w + ((i == parts - 1) ? grow : 0.0f), REN_HUD_BASE(t1) + grow, x0 + t0 * w - ((i == 0) ? grow : 0.0f), REN_HUD_BASE(t0) + grow, c0, c1);
		}
	}
	{
		const float t = p->meterMark, x = x0 + t * w, y0 = REN_HUD_BASE(t) - REN_HUD_RISE(t), y1 = REN_HUD_BASE(t), g = 3.0f * u;
		Ren_Hud_Poly(x - g * 2.0f, y0 - 12.0f * u, x + g * 2.0f, y0 - 12.0f * u, x + g * 1.2f, y1 + 4.0f * u, x - g * 1.2f, y1 + 4.0f * u, REN_HUD_RGBA(0.03f, 0.05f, 0.12f, 1), REN_HUD_RGBA(0.03f, 0.05f, 0.12f, 1));
		Ren_Hud_Poly(x - g, y0 - 9.0f * u, x + g, y0 - 9.0f * u, x + g * 0.5f, y1 + 1.0f, x - g * 0.5f, y1 + 1.0f, s_ruiWhite, s_ruiGold);
	}
	{
		const float bx = right - 16.0f * u, top = bottom - high - 16.0f * u, h = (bottom - top) * p->jump;
		const struct RenSelColor c = (p->jumpColor == 0) ? REN_HUD_RGBA(0.20f, 0.62f, 1.0f, 1) : (p->jumpColor == 1) ? REN_HUD_RGBA(0.20f, 0.92f, 0.25f, 1) : (p->jumpColor == 2) ? REN_HUD_RGBA(1.0f, 0.86f, 0.10f, 1) : REN_HUD_RGBA(1.0f, 0.22f, 0.08f, 1);
		Ren_Hud_Poly(bx - 4.0f * u, top - 6.0f * u, bx + 20.0f * u, top - 6.0f * u, bx + 20.0f * u, bottom + 6.0f * u, bx - 4.0f * u, bottom + 6.0f * u, REN_HUD_RGBA(0.02f, 0.04f, 0.10f, 0.62f), REN_HUD_RGBA(0.02f, 0.04f, 0.10f, 0.62f));
		Ren_Hud_Poly(bx, top, bx + 16.0f * u, top, bx + 16.0f * u, bottom, bx, bottom, REN_HUD_RGBA(0.90f, 0.94f, 1.0f, 0.34f), REN_HUD_RGBA(0.90f, 0.94f, 1.0f, 0.34f));
		if (h > 1.0f)
		{
			Ren_Hud_Poly(bx, bottom - h, bx + 16.0f * u, bottom - h, bx + 16.0f * u, bottom, bx, bottom, c, REN_HUD_RGBA(c.r * 0.7f, c.g * 0.7f, c.b * 0.7f, 1));
		}
	}
#undef REN_HUD_RISE
#undef REN_HUD_BASE
}

// quarter dial, green to red, with the speed in the corner (Triangle shows and hides it)
internal void Ren_Hud_DrawGauge(const struct RenHudPlayer *p, float cx, float cy)
{
	const float r = 222.0f, a = p->speed * 1.5707963f, dx = -cosf(a), dy = -sinf(a), l = 196.0f, t = 9.0f;
	const float xy[8] = {cx - r, cy - r, cx, cy - r, cx, cy, cx - r, cy}, uv[8] = {-1, -1, 0, -1, 0, 0, -1, 0};
	const float o[8] = {cx - r - 7.0f, cy - r - 7.0f, cx + 7.0f, cy - r - 7.0f, cx + 7.0f, cy + 7.0f, cx - r - 7.0f, cy + 7.0f};
	const float ou[8] = {-1, -1, 7.0f / (r + 7.0f), -1, 7.0f / (r + 7.0f), 7.0f / (r + 7.0f), -1, 7.0f / (r + 7.0f)};
	char text[8];
	Ren_Hud_Mode(1, 0);
	Ren_Select_Quad(o, ou, REN_HUD_RGBA(0.02f, 0.04f, 0.10f, 0.66f), REN_HUD_RGBA(0.02f, 0.04f, 0.10f, 0.66f), 0.0f, 0.0f, 0.0f, 0.0f);
	Ren_Select_Quad(xy, uv, s_ruiWhite, s_ruiWhite, 0.76f, p->speed, 0.0f, 4.0f);
	Ren_Hud_Poly(cx + dx * l, cy + dy * l, cx + dx * l, cy + dy * l, cx - dy * t, cy + dx * t, cx + dy * t, cy - dx * t, s_ruiWhite, REN_HUD_RGBA(1.0f, 0.25f, 0.10f, 1.0f));
	Ren_Hud_Disc(cx, cy, 24.0f, 0.0f, 0.0f, REN_HUD_RGBA(0.90f, 0.94f, 1.0f, 1.0f), REN_HUD_RGBA(0.45f, 0.52f, 0.62f, 1.0f));
	Ren_Hud_Disc(cx, cy, 13.0f, 0.0f, 0.0f, s_ruiFire, s_ruiFire);
	snprintf(text, sizeof(text), "%03d", (int)(p->speed * 180.0f + 0.5f));
	Ren_Hud_Digits(text, cx - 78.0f, cy - 48.0f, 60.0f, 1, s_ruiWhite, REN_HUD_PALE);
}

internal void Ren_Hud_DrawMarks(const struct RenHudFrame *f, float x0, float y0, float k)
{
	for (int i = 0; i < f->marks; i++)
	{
		const float r = f->mark[i].r * fmaxf(k * REN_HUD_MAP_RES, 0.7f), pulse = 0.5f + 0.5f * sinf(f->time * 9.0f), cx = x0 + f->mark[i].x * k, cy = y0 + f->mark[i].y * k;
		const int kind = f->mark[i].kind;
		if (kind == 2)
		{
			Ren_Hud_Disc(cx, cy, r, 0.0f, 0.0f, REN_HUD_RGBA(0.45f, 0.86f, 1.0f, 0.75f), REN_HUD_RGBA(0.20f, 0.56f, 0.95f, 0.75f));
			Ren_Hud_Disc(cx, cy, r, 0.76f, 0.0f, s_ruiWhite, s_ruiWhite);
		}
		else if (kind == 3)
		{
			Ren_Hud_Disc(cx, cy, r * 2.0f, 0.0f, 0.95f, REN_HUD_RGBA(0.30f, 0.80f, 1.0f, 0.9f), REN_HUD_RGBA(0.05f, 0.35f, 1.0f, 0.9f));
			Ren_Hud_Icon(REN_HI_ORB, cx, cy, r * 2.2f, 0.0f, 1.0f);
		}
		else if (kind == 4)
		{
			Ren_Hud_Disc(cx, cy, r + 5.0f * pulse, 0.80f, 0.0f, REN_HUD_RGBA(1.0f, 0.18f, 0.10f, 1.0f), REN_HUD_RGBA(0.85f, 0.04f, 0.02f, 1.0f));
		}
		else
		{
			struct RenSelColor a = s_ruiWhite, b = REN_HUD_PALE;
			if (kind == 1)
			{
				if (f->players > 1)
				{
					Ren_Hud_Colors(PLAYER_BLUE + f->mark[i].driver, &a, &b);
				}
				else
				{
					a = s_ruiGold;
					b = s_ruiFire;
				}
			}
			Ren_Hud_Disc(cx + 1.0f, cy + 3.0f, r + 5.0f, 0.0f, 0.35f, REN_HUD_RGBA(0, 0.02f, 0.06f, 0.6f), REN_HUD_RGBA(0, 0.02f, 0.06f, 0.6f));
			Ren_Hud_Disc(cx, cy, r + (kind ? 4.0f : 2.0f), 0.0f, 0.0f, a, b);
			if (!Ren_Hud_Face(cx, cy, r, 0, f->mark[i].character, 0.0f))
			{
				Ren_Hud_Disc(cx, cy, r * 0.8f, 0.0f, 0.0f, REN_HUD_RGBA(0.30f, 0.68f, 0.96f, 1.0f), s_ruiNavy);
			}
		}
	}
}

internal void Ren_Hud_DrawMap(const struct RenHudFrame *f, const float *sheet)
{
	const float right = sheet[0] + sheet[2];
	if (f->mapVector)
	{
		float k = 1.0f / REN_HUD_MAP_RES, w, h, x, y;
		if (f->players == 3) // the free quarter of the picture
		{
			const float qx = sheet[0] + sheet[2] * 0.5f, qy = sheet[1] + sheet[3] * 0.5f, qw = sheet[2] * 0.5f, qh = sheet[3] * 0.5f;
			Ren_Hud_Poly(qx, qy, qx + qw, qy, qx + qw, qy + qh, qx, qy + qh, REN_HUD_RGBA(0.05f, 0.30f, 0.62f, 1), REN_HUD_RGBA(0.02f, 0.10f, 0.30f, 1));
			for (int i = 0; i < 9; i++)
			{
				const float a = qx + qw * (float)i / 9.0f, g = qw / 18.0f;
				Ren_Hud_Poly(a + g * 0.5f, qy, a + g * 1.5f, qy, a + g, qy + qh, a, qy + qh, REN_HUD_RGBA(1, 1, 1, 0.05f), REN_HUD_RGBA(1, 1, 1, 0.02f));
			}
			k *= fminf((qh - 90.0f) * REN_HUD_MAP_RES / (float)s_rhud.lineH, (qw - 90.0f) * REN_HUD_MAP_RES / (float)s_rhud.lineW);
			w = (float)s_rhud.lineW * k;
			h = (float)s_rhud.lineH * k;
			x = qx + (qw - w) * 0.5f;
			y = qy + (qh - h) * 0.5f + 12.0f;
		}
		else
		{
			w = (float)s_rhud.lineW * k;
			h = (float)s_rhud.lineH * k;
			x = right - 22.0f - w;
			y = 898.0f - h;
		}
		{
			const float xy[8] = {x, y, x + w, y, x + w, y + h, x, y + h}, uv[8] = {0, 0, 1, 0, 1, 1, 0, 1};
			Ren_Hud_Mode(1, s_rhud.lineTex);
			Ren_Select_Quad(xy, uv, s_ruiWhite, s_ruiWhite, 0.0f, 0.0f, 0.0f, 1.0f);
		}
		Ren_Hud_DrawMarks(f, x, y, k);
	}
	else if (f->map)
	{
		float x, y, x1, y1, mx, my;
		Ren_Hud_FromGame(sheet, 2, f->mapX, f->mapY, &x1, &y1);
		Ren_Hud_FromGame(sheet, 2, f->mapX - (float)s_rhud.mapW, f->mapY - (float)s_rhud.mapH, &x, &y);
		mx = (x1 - x) / (float)s_rhud.mapW * 4.0f; // its margin, for the rim and the shadow
		my = (y1 - y) / (float)s_rhud.mapH * 4.0f;
		{
			const float xy[8] = {x - mx, y - my, x1 + mx, y - my, x1 + mx, y1 + my, x - mx, y1 + my}, uv[8] = {0, 0, 1, 0, 1, 1, 0, 1};
			Ren_Hud_Mode(1, s_rhud.mapTex);
			Ren_Select_Quad(xy, uv, s_ruiWhite, s_ruiWhite, 0.0f, 0.0f, 0.0f, 1.0f);
		}
	}
}

internal void Ren_Hud_DrawItem(const struct RenHudFrame *f, const struct RenHudPlayer *p, float x, float y, float r)
{
	const float pop = 1.0f + 0.35f * p->itemPop * p->itemPop;
	char text[16];
	if (!p->slot)
	{
		return;
	}
	if (p->juiced)
	{
		Ren_Hud_Icon(REN_HI_SHINE, x, y, r * 4.6f, f->time * 0.9f, 0.95f);
	}
	Ren_Hud_Tile(x + r * 0.05f, y + r * 0.09f, r * 1.16f, REN_HUD_RGBA(0, 0.02f, 0.06f, 0.40f), REN_HUD_RGBA(0, 0.02f, 0.06f, 0.40f));
	Ren_Hud_Tile(x, y, r * 1.12f, p->juiced ? s_ruiGold : s_ruiWhite, p->juiced ? s_ruiFire : REN_HUD_RGBA(0.62f, 0.70f, 0.82f, 1.0f));
	Ren_Hud_Tile(x, y, r, REN_HUD_RGBA(0.10f, 0.42f, 0.78f, 1.0f), REN_HUD_RGBA(0.02f, 0.13f, 0.36f, 1.0f));
	Ren_Hud_Icon(p->icon, x, y, r * 1.86f * pop, 0.0f, 1.0f);
	if (p->itemCount > 0)
	{
		snprintf(text, sizeof(text), "%d", p->itemCount);
		Ren_Hud_Say(text, x + r * 0.86f, y + r * 0.74f, r * 0.98f, 1, REN_HUD_ORANGE_A, REN_HUD_ORANGE_B);
	}
}

internal void Ren_Hud_DrawRank(const struct RenHudPlayer *p, float x, float y, float size)
{
	char text[8], suffix[16];
	const float k = size * (1.0f + 0.35f * p->rankPop * p->rankPop);
	struct RenSelColor a = REN_HUD_ORANGE_A, b = REN_HUD_ORANGE_B;
	float w;
	if (p->rankShown == 2 && ((int)(s_rhud.time * 8.0f) & 1))
	{
		a = b = s_ruiWhite;
	}
	snprintf(text, sizeof(text), "%d", p->rank & 15);
	w = Ren_Select_TextWidth(text, size);
	Ren_Ui_CopyText(suffix, lngStrings[stringIndexSuffix[(p->rank - 1) & 7]]);
	Ren_Hud_Say(text, x + w * 0.5f, y, k, 1, a, b);
	Ren_Hud_Say(suffix, x + w + size * 0.02f, y - size * 0.22f, size * 0.36f, 0, a, b);
}

internal void Ren_Hud_DrawLock(const struct RenHudPlayer *p, const struct RenHudView *v, float x, float y)
{
	const float u = v->u, r = 62.0f * u, g = 9.0f * u, side = r + (26.0f + p->lockDist * 5.0f) * u;
	const struct RenSelColor c = p->lockWhite ? s_ruiWhite : REN_HUD_RGBA(1.0f, 0.10f, 0.05f, 1.0f), dark = REN_HUD_RGBA(0.08f, 0.0f, 0.0f, 0.75f);
	const struct RenSelColor sa = p->lockBall ? REN_HUD_RGBA(0.45f, 0.90f, 1.0f, 1) : REN_HUD_RGBA(1.0f, 0.92f, 0.20f, 1), sb = p->lockBall ? REN_HUD_RGBA(0.05f, 0.35f, 1.0f, 1) : REN_HUD_RGBA(1.0f, 0.45f, 0.02f, 1);
	for (int pass = 0; pass < 2; pass++)
	{
		const float o = pass ? 0.0f : 4.0f * u;
		const struct RenSelColor q = pass ? c : dark;
		for (int i = 0; i < 4; i++)
		{
			const float sx = (i & 1) ? 1.0f : -1.0f, sy = (i & 2) ? 1.0f : -1.0f, ex = x + sx * r, ey = y + sy * r, l = r * 0.55f;
			Ren_Hud_Poly(ex + sx * o, ey + sy * o, ex - sx * (l + o), ey + sy * o, ex - sx * (l + o), ey - sy * (g + o), ex + sx * o, ey - sy * (g + o), q, q);
			Ren_Hud_Poly(ex + sx * o, ey + sy * o, ex + sx * o, ey - sy * (l + o), ex - sx * (g + o), ey - sy * (l + o), ex - sx * (g + o), ey + sy * o, q, q);
		}
		Ren_Hud_Poly(x - 18.0f * u - o, y - 3.0f * u - o, x + 18.0f * u + o, y - 3.0f * u - o, x + 18.0f * u + o, y + 3.0f * u + o, x - 18.0f * u - o, y + 3.0f * u + o, q, q);
		Ren_Hud_Poly(x - 3.0f * u - o, y - 18.0f * u - o, x + 3.0f * u + o, y - 18.0f * u - o, x + 3.0f * u + o, y + 18.0f * u + o, x - 3.0f * u - o, y + 18.0f * u + o, q, q);
		for (int i = -1; i <= 1; i += 2)
		{
			const float s = (float)i, tip = x + s * side, w = 46.0f * u + o, h = 30.0f * u + o;
			Ren_Hud_Poly(tip - s * o * 1.6f, y, tip + s * w, y - h, tip + s * (w - 12.0f * u), y, tip + s * w, y + h, pass ? sa : dark, pass ? sb : dark);
		}
	}
}

internal void Ren_Hud_DrawPlayer(const struct RenHudFrame *f, const struct RenHudPlayer *p, const float *sheet)
{
	const int one = f->players == 1;
	const float sx = sheet[2] / 512.0f, sy = sheet[3] / 216.0f;
	const struct RenHudView v = {sheet[0] + p->x * sx, sheet[1] + p->y * sy, sheet[0] + (p->x + p->w) * sx, sheet[1] + (p->y + p->h) * sy, one ? 1.0f : (f->players == 2) ? 0.72f : 0.60f};
	const float u = v.u, mid = (v.x0 + v.x1) * 0.5f, m = one ? 0.0f : 18.0f;
	// the strip of portraits lies on the line between the screens
	const float bottom = v.y1 - ((!one && v.y1 < sheet[1] + sheet[3] * 0.75f) ? 44.0f : one ? 0.0f : 14.0f), top = v.y0 + ((!one && v.y0 > sheet[1] + sheet[3] * 0.25f) ? 40.0f : m);
	char text[32];
	if (!p->on)
	{
		return;
	}
	for (int i = 0; i < p->arrows; i++)
	{
		struct RenSelColor a, b;
		const float ax = mid + (p->arrow[i].x - p->w * 0.5f) * sx, ay = v.y0 + p->arrow[i].y * sy, h = fmaxf(p->arrow[i].s * sy, 16.0f);
		if (ax < v.x0 || ax > v.x1 || ay < v.y0 + h || ay > v.y1)
		{
			continue;
		}
		Ren_Hud_Colors(PLAYER_BLUE + p->arrow[i].team, &a, &b);
		Ren_Hud_Poly(ax - h - 6.0f, ay - h * 1.3f - 5.0f, ax + h + 6.0f, ay - h * 1.3f - 5.0f, ax, ay + 7.0f, ax, ay + 7.0f, REN_HUD_RGBA(0, 0.02f, 0.06f, 0.8f), REN_HUD_RGBA(0, 0.02f, 0.06f, 0.8f));
		Ren_Hud_Poly(ax - h, ay - h * 1.3f, ax + h, ay - h * 1.3f, ax, ay, ax, ay, a, b);
	}
	if (p->lock)
	{
		Ren_Hud_DrawLock(p, &v, mid + (p->lockX - p->w * 0.5f) * sx, v.y0 + p->lockY * sy);
	}
	if (p->laps > 0)
	{
		const int last = p->lap == p->laps;
		char lap[16];
		Ren_Ui_CopyText(lap, lngStrings[LNG_LAP]);
		if (one)
		{
			const float r = v.x1 - 46.0f;
			float w;
			snprintf(text, sizeof(text), "/%d", p->laps);
			w = Ren_Hud_Say(text, r, 94.0f, 70.0f, 2, s_ruiWhite, REN_HUD_PALE);
			snprintf(text, sizeof(text), "%d", p->lap);
			w += Ren_Hud_Say(text, r - w - 2.0f, 84.0f, 124.0f, 2, last ? REN_HUD_ORANGE_A : s_ruiWhite, last ? REN_HUD_ORANGE_B : REN_HUD_PALE);
			Ren_Hud_Say(lap, r - w - 14.0f, 96.0f, 62.0f, 2, s_ruiWhite, REN_HUD_PALE);
		}
		else
		{
			snprintf(text, sizeof(text), "%s %d/%d", lap, p->lap, p->laps);
			Ren_Hud_Say(text, v.x0 + 30.0f, bottom - (p->rankShown ? 206.0f : 40.0f) * u, 58.0f * u, 0, last ? REN_HUD_ORANGE_A : s_ruiWhite, last ? REN_HUD_ORANGE_B : REN_HUD_PALE);
		}
	}
	if (p->rankShown)
	{
		Ren_Hud_DrawRank(p, v.x0 + (one ? 44.0f : 28.0f), bottom - (one ? 142.0f : 92.0f * u), one ? 330.0f : 210.0f * u);
	}
	if (p->wumpaShown)
	{
		const float x = one ? mid + 330.0f : v.x1 - 176.0f * u, y = one ? 84.0f : top + 62.0f * u, k = one ? 1.0f : 0.95f * u, pop = 1.0f + 0.25f * p->wumpaPop;
		if (p->juiced)
		{
			Ren_Hud_Icon(REN_HI_SHINE, x, y, 300.0f * k, f->time * 0.9f, 0.95f);
		}
		Ren_Hud_Icon(REN_HI_WUMPA, x, y, 128.0f * k * pop, 0.0f, 1.0f);
		Ren_Hud_Say("x", x + 72.0f * k, y + 14.0f * k, 52.0f * k, 1, REN_HUD_ORANGE_A, REN_HUD_ORANGE_B);
		snprintf(text, sizeof(text), "%d", p->wumpa);
		Ren_Hud_Say(text, x + 94.0f * k, y + 2.0f * k, 96.0f * k, 0, REN_HUD_ORANGE_A, REN_HUD_ORANGE_B);
		if (p->fly)
		{
			float gx, gy;
			if (one)
			{
				Ren_Hud_FromGame(sheet, 1, p->flyX, p->flyY, &gx, &gy);
			}
			else
			{
				gx = sheet[0] + p->flyX * sx;
				gy = sheet[1] + p->flyY * sy;
			}
			// the game flies to its own counter: end on ours
			gx += (x - gx) * p->flyT;
			gy += (y - gy) * p->flyT;
			Ren_Hud_Icon(REN_HI_WUMPA, gx, gy, 104.0f * k, 0.0f, 1.0f);
		}
	}
	if (p->cratesAll > 0)
	{
		const float x = mid + 300.0f, y = 86.0f;
		float w;
		Ren_Hud_Icon(p->cratesIcon, x, y, 132.0f, 0.0f, 1.0f);
		snprintf(text, sizeof(text), "%d", p->crates);
		w = Ren_Hud_Say(text, x + 78.0f, y, 96.0f, 0, REN_HUD_ORANGE_A, REN_HUD_ORANGE_B);
		snprintf(text, sizeof(text), "/%d", p->cratesAll);
		Ren_Hud_Say(text, x + 82.0f + w, y + 10.0f, 62.0f, 0, s_ruiWhite, REN_HUD_PALE);
	}
	if (one)
	{
		Ren_Hud_DrawItem(f, p, mid, 116.0f, 80.0f);
	}
	else
	{
		Ren_Hud_DrawItem(f, p, v.x0 + 110.0f * u, top + 104.0f * u, 72.0f * u);
	}
	if (p->scoreShown)
	{
		struct RenSelColor a, b;
		const float w = 236.0f * u, h = 118.0f * u, x = v.x0 + 30.0f, y = bottom - 26.0f * u - h;
		Ren_Hud_Colors(PLAYER_BLUE + p->team, &a, &b);
		Ren_Hud_Mode(0, 0);
		Ren_Ui_Plate(x - 7.0f * u, y - 7.0f * u, w + 14.0f * u, h + 14.0f * u, 14.0f * u, a, b);
		Ren_Ui_Plate(x, y, w, h, 12.0f * u, REN_HUD_RGBA(0.03f, 0.05f, 0.12f, 0.92f), REN_HUD_RGBA(0.06f, 0.10f, 0.22f, 0.92f));
		Ren_Hud_Icon(p->scoreIcon, x + 62.0f * u, y + h * 0.5f, 118.0f * u, 0.0f, 1.0f);
		snprintf(text, sizeof(text), "%d", p->score);
		Ren_Hud_Say(text, x + 168.0f * u, y + h * 0.5f, 104.0f * u, 1, s_ruiWhite, REN_HUD_PALE);
	}
	if (p->meter)
	{
		if (p->gauge)
		{
			Ren_Hud_DrawGauge(p, v.x1 - 446.0f, 1042.0f);
		}
		Ren_Hud_DrawMeter(f, p, v.x1 - (one ? 40.0f : 28.0f), one ? 1040.0f : bottom - 22.0f * u, one ? 1.0f : u * 0.95f);
	}
}

// the drivers' list, or the strip between the screens
internal void Ren_Hud_DrawFaces(const struct RenHudFrame *f, const float *sheet)
{
	const float left = sheet[0];
	float x, y;
	for (int k = f->faces - 1; k >= 0; k--) // the players last, on top
	{
		struct RenSelColor a = s_ruiWhite, b = REN_HUD_RGBA(0.62f, 0.70f, 0.82f, 1.0f);
		const int d = f->face[k].driver, human = d >= 0 && d < f->players;
		float r;
		if (f->players == 1)
		{
			// 27 units of the game's list per line; the first one below the clock
			Ren_Hud_FromGame(sheet, 0, f->face[k].x, 0.0f, &x, &y);
			x += 62.0f;
			y = 236.0f + (f->face[k].y - 57.0f) / 27.0f * 122.0f + 38.0f;
			r = 50.0f;
			if (human)
			{
				a = s_ruiGold;
				b = s_ruiFire;
			}
		}
		else
		{
			x = left + sheet[2] * (f->face[k].x + 10.0f) / 512.0f;
			y = sheet[1] + sheet[3] * 0.5f;
			r = human ? 32.0f : 25.0f;
			if (human)
			{
				Ren_Hud_Colors(PLAYER_BLUE + d, &a, &b);
			}
		}
		if (d < 0)
		{
			Ren_Hud_Icon(REN_HI_ORB, x, y, 74.0f, 0.0f, 1.0f);
			continue;
		}
		Ren_Hud_Tile(x + 3.0f, y + 5.0f, r + 7.0f, REN_HUD_RGBA(0, 0.02f, 0.06f, 0.45f), REN_HUD_RGBA(0, 0.02f, 0.06f, 0.45f));
		Ren_Hud_Tile(x, y, r + 5.0f, a, b);
		Ren_Hud_Tile(x, y, r, REN_HUD_RGBA(0.05f, 0.30f, 0.55f, 1.0f), REN_HUD_RGBA(0.05f, 0.30f, 0.55f, 1.0f));
		Ren_Hud_Face(x, y, r, 1, f->face[k].character, f->face[k].hurt ? 0.5f + 0.5f * sinf(f->time * 30.0f) : 0.0f);
	}
}

internal void Ren_Hud_DrawBack(const struct RenHudFrame *f, const float *sheet)
{
	const float mid = sheet[0] + sheet[2] * 0.5f;
	const struct RenHudView all = {sheet[0], sheet[1], sheet[0] + sheet[2], sheet[1] + sheet[3], 1.0f};
	float x, y;
	char text[8];
	if (f->players != 3)
	{
		Ren_Hud_DrawMap(f, sheet);
	}
	for (int i = 0; i < f->players; i++)
	{
		Ren_Hud_DrawPlayer(f, &f->p[i], sheet);
	}
	if (f->players == 1)
	{
		Ren_Hud_DrawFaces(f, sheet);
	}
	if (f->players == 1)
	{
		Ren_Hud_FromGame(sheet, 0, 20.0f, 0.0f, &x, &y);
		for (int i = 0; i < f->rows; i++)
		{
			snprintf(text, sizeof(text), "%d", (i + 1) & 15);
			Ren_Hud_Say(text, x + 14.0f, 236.0f + 122.0f * (float)i + 74.0f, 58.0f, 1, (i < f->rowDone) ? REN_HUD_ORANGE_A : s_ruiWhite, (i < f->rowDone) ? REN_HUD_ORANGE_B : REN_HUD_PALE);
		}
	}
	if (f->clock == 1)
	{
		Ren_Hud_DrawClock(f, &all, mid);
	}
	for (int i = 0; i < f->counters; i++)
	{
		Ren_Hud_FromGame(sheet, f->counter[i].anchor, f->counter[i].x, f->counter[i].y + 8.0f, &x, &y);
		Ren_Hud_Icon(REN_HI_RELIC - ((i == 1) ? 1 : (i == 2) ? 2 : 0), x - 48.0f, y, 112.0f, 0.0f, 1.0f);
		Ren_Hud_Say("x", x + 18.0f, y + 10.0f, 46.0f, 1, REN_HUD_ORANGE_A, REN_HUD_ORANGE_B);
		Ren_Hud_Say(f->counter[i].text, x + 38.0f, y, 84.0f, 0, REN_HUD_ORANGE_A, REN_HUD_ORANGE_B);
	}
	Ren_Hud_Mode(3, 0);
}

internal void Ren_Hud_DrawLights(const struct RenHudFrame *f, const float *sheet, const struct RenHudPlayer *p)
{
	const float sx = sheet[2] / 512.0f, sy = sheet[3] / 216.0f, u = (f->players == 1) ? 1.0f : (f->players == 2) ? 0.62f : 0.5f;
	const float mid = sheet[0] + (p->x + p->w * 0.5f) * sx, r = 74.0f * u, gap = 172.0f * u, h = p->h * sy;
	const float y = sheet[1] + p->y * sy - r * 1.4f + (h * 0.30f + r * 1.4f) * fminf(f->lightY, 1.0f);
	if (y < sheet[1] + p->y * sy - r)
	{
		return;
	}
	for (int i = 0; i < 4; i++)
	{
		const float x = mid + ((float)i - 1.5f) * gap;
		const int green = i == 3, on = green ? f->lightOn == 4 : f->lightOn > i;
		const struct RenSelColor ca = green ? REN_HUD_RGBA(0.55f, 1.0f, 0.45f, 1) : REN_HUD_RGBA(1.0f, 0.42f, 0.30f, 1), cb = green ? REN_HUD_RGBA(0.03f, 0.72f, 0.10f, 1) : REN_HUD_RGBA(0.85f, 0.03f, 0.02f, 1);
		const float k = on ? 1.0f : 0.24f;
		if (on)
		{
			Ren_Hud_Disc(x, y, r * 1.9f, 0.0f, 0.95f, REN_HUD_RGBA(ca.r, ca.g, ca.b, 0.55f), REN_HUD_RGBA(cb.r, cb.g, cb.b, 0.55f));
		}
		Ren_Hud_Disc(x + 3.0f * u, y + 7.0f * u, r * 1.18f, 0.0f, 0.12f, REN_HUD_RGBA(0, 0, 0.03f, 0.5f), REN_HUD_RGBA(0, 0, 0.03f, 0.5f));
		Ren_Hud_Disc(x, y, r * 1.14f, 0.0f, 0.0f, REN_HUD_RGBA(0.88f, 0.92f, 0.98f, 1), REN_HUD_RGBA(0.30f, 0.35f, 0.45f, 1));
		Ren_Hud_Disc(x, y, r * 0.98f, 0.0f, 0.0f, REN_HUD_RGBA(0.05f, 0.06f, 0.10f, 1), REN_HUD_RGBA(0.14f, 0.16f, 0.22f, 1));
		Ren_Hud_Disc(x, y, r * 0.88f, 0.0f, 0.0f, REN_HUD_RGBA(ca.r * k, ca.g * k, ca.b * k, 1), REN_HUD_RGBA(cb.r * k, cb.g * k, cb.b * k, 1));
		Ren_Hud_Disc(x - r * 0.26f, y - r * 0.34f, r * 0.36f, 0.0f, 0.8f, REN_HUD_RGBA(1, 1, 1, on ? 0.75f : 0.28f), REN_HUD_RGBA(1, 1, 1, on ? 0.55f : 0.18f));
	}
}

internal void Ren_Hud_DrawFront(const struct RenHudFrame *f, const float *sheet)
{
	const float mid = sheet[0] + sheet[2] * 0.5f, sx = sheet[2] / 512.0f, sy = sheet[3] / 216.0f;
	const float small = (f->players == 1) ? 1.0f : (f->players == 2) ? 0.8f : 0.62f;
	float x, y;
	for (int i = 0; i < f->players && f->players > 2; i++)
	{
		const struct RenHudPlayer *p = &f->p[i];
		if (p->scoreShown) // battle: each window has its owner's colour
		{
			struct RenSelColor a, b;
			const float x0 = sheet[0] + p->x * sx, y0 = sheet[1] + p->y * sy, x1 = x0 + p->w * sx, y1 = y0 + p->h * sy, t = 7.0f;
			Ren_Hud_Colors(PLAYER_BLUE + p->team, &a, &b);
			Ren_Hud_Poly(x0, y0, x1, y0, x1, y0 + t, x0, y0 + t, a, b);
			Ren_Hud_Poly(x0, y1 - t, x1, y1 - t, x1, y1, x0, y1, a, b);
			Ren_Hud_Poly(x0, y0, x0 + t, y0, x0 + t, y1, x0, y1, a, b);
			Ren_Hud_Poly(x1 - t, y0, x1, y0, x1, y1, x1 - t, y1, a, b);
		}
	}
	if (f->players > 1) // in front of what the game draws between the screens and in the free quarter
	{
		if (f->players == 3)
		{
			Ren_Hud_DrawMap(f, sheet);
		}
		Ren_Hud_DrawFaces(f, sheet);
	}
	for (int i = 0; i < f->players; i++)
	{
		const struct RenHudPlayer *p = &f->p[i];
		if (f->lights)
		{
			Ren_Hud_DrawLights(f, sheet, p);
		}
		if (p->finalLap >= 0.0f) // comes in from the right, waits, leaves by the left
		{
			const float t = p->finalLap, in = fmaxf(0.0f, 1.0f - t * 9.0f), out = fmaxf(0.0f, t * 9.0f - 8.0f), half = p->w * sx * 0.5f + 420.0f * small;
			char text[48];
			Ren_Ui_CopyText(text, lngStrings[LNG_FINAL_LAP]);
			x = sheet[0] + (p->x + p->w * 0.5f) * sx + (in * in - out * out) * half;
			y = sheet[1] + (p->y + p->h * 0.30f) * sy;
			Ren_Hud_Say(text, x, y, 150.0f * small * (1.0f + 0.04f * sinf(f->time * 10.0f)), 1, REN_HUD_ORANGE_A, REN_HUD_ORANGE_B);
		}
	}
	for (int i = 0; i < f->texts; i++)
	{
		const float gx = f->text[i].x;
		if (f->players == 1)
		{
			Ren_Hud_FromGame(sheet, (gx < 161.0f) ? 0 : (gx > 399.0f) ? 2 : 1, gx, f->text[i].y, &x, &y);
		}
		else
		{
			x = sheet[0] + gx * sx;
			y = sheet[1] + f->text[i].y * sy;
		}
		Ren_Hud_Say(f->text[i].text, x, y, f->text[i].size * small, f->text[i].align, f->text[i].a, f->text[i].b);
	}
	if (f->clock == 2)
	{
		const struct RenHudView all = {sheet[0], sheet[1], sheet[0] + sheet[2], sheet[1] + sheet[3], 1.0f};
		Ren_Hud_DrawClock(f, &all, mid);
	}
	if (f->notice > 0.0f)
	{
		Ren_Hud_Notice(f, mid);
	}
	Ren_Hud_Mode(3, 0);
}

internal void Ren_Hud_Draw(const struct RenItem *item)
{
	const struct RenHudFrame *f = &s_rhud.ring[item->set % REN_HUD_RING];
	float s, ox, oy, tw, th;
	Ren_Select_Init();
	Ren_Hud_Init();
	if (s_rsel.prog == 0 || s_rhud.prog == 0)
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
		s_rsel.n = 0;
		s_rhud.mode = 3;
		s_rhud.modeTex = 0;
		s_rhud.sheet = sheet;
		if (item->kind == REN_HUD_BACK)
		{
			Ren_Hud_DrawBack(f, sheet);
		}
		else
		{
			Ren_Hud_DrawFront(f, sheet);
		}
		glBindVertexArray(0);
		glDisable(GL_BLEND);
	}
}
