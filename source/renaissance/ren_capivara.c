// CTR Renaissance - O Capivara Eletrica, secret driver of this project.
//
// The game plays him as N. Gin (same driving class): only the model, the kart, the
// name and the portrait change, so nothing in the race logic or in the save layout is
// new. He takes a 16th slot of the one-player HD selection and is unlocked by the first
// win over Ripper Roo in the Adventure (four races and the boss: the first five missions).

#define REN_CAPI_CELL 15
#define REN_CAPI_NOTICE 9.0f

global_variable struct
{
	int chosen;   // the menu's cursor is, or was left, on him
	int shown;    // the turntable shows him
	float notice; // seconds left of the "unlocked" plate
	struct RenTpImage face;
	int faceSet;
	GLuint tex;
	int texTried;
} s_capi;

int Ren_Capivara_Active(void)
{
	const struct GameTracker *gGT = GAME_TRACKER;
	if (!s_capi.chosen || gGT == NULL || !Ren_HdActive())
	{
		return 0;
	}
	if (s_rsel.live && s_renGameFrame - s_rsel.submitFrame <= 1u)
	{
		return s_capi.shown;
	}
	return g_characterIDs[0] == REN_SET_CAPIVARA_BASE && gGT->numPlyrCurrGame == 1 && !gGT->boolDemoMode &&
	       (gGT->gameMode1 & (ADVENTURE_MODE | ADVENTURE_ARENA)) == 0 && gGT->levelID <= MAIN_MENU_LEVEL;
}

// The portrait of N. Gin stands for his during the race.
int Ren_Capivara_OwnsIcon(int icon)
{
	return icon == MetaDataCharacters[REN_SET_CAPIVARA_BASE].iconID && GAME_TRACKER->levelID < MAIN_MENU_LEVEL && Ren_Capivara_Active();
}

// Menu: the cell under the cursor when the game only knows the character.
int Ren_Capivara_MenuIcon(int icon)
{
	if (s_capi.chosen && g_characterIDs[0] == REN_SET_CAPIVARA_BASE && CHECK_ADV_BIT(gameSave.progress.unlocks, REN_CAPI_UNLOCK_BIT))
	{
		return REN_CAPI_CELL;
	}
	return icon;
}

// Test harness: he is the driver, as if picked in the menu.
void Ren_Capivara_Choose(void)
{
	s_capi.chosen = 1;
}

internal void Ren_Capivara_MenuPick(int icon)
{
	s_capi.chosen = (icon == REN_CAPI_CELL);
	// the previous driver leaves the turntable before the new one takes it
	if (mm_characterSelectMoveTimers[0] == 0 && mm_characterSelectCurrentIDs[0] == g_characterIDs[0])
	{
		s_capi.shown = s_capi.chosen;
	}
	else if (mm_characterSelectCurrentIDs[0] != REN_SET_CAPIVARA_BASE)
	{
		s_capi.shown = s_capi.chosen; // someone else is on it: get ready
	}
}

void Ren_Capivara_FrameUpdate(void)
{
	if (GAME_TRACKER == NULL)
	{
		return;
	}
	if (CHECK_ADV_BIT(advProgress.rewards, ADV_REWARD_FIRST_BOSS_KEY) && !CHECK_ADV_BIT(gameSave.progress.unlocks, REN_CAPI_UNLOCK_BIT))
	{
		UNLOCK_ADV_BIT(gameSave.progress.unlocks, REN_CAPI_UNLOCK_BIT);
		s_capi.notice = REN_CAPI_NOTICE;
		REN_LOG("Capivara Eletrica unlocked\n");
	}
}

// Seconds left of the plate; it waits for the hub to be on screen.
internal float Ren_Capivara_Notice(void)
{
	const float now = s_capi.notice;
	if (now > 0.0f)
	{
		s_capi.notice = fmaxf(now - fminf((float)GAME_TRACKER->elapsedTimeMS, 100.0f) / 1000.0f, 0.0f);
	}
	return now;
}

internal struct RenTpImage *Ren_Capivara_Face(void)
{
	if (!s_capi.faceSet)
	{
		s_capi.faceSet = 1;
		s_capi.face.w = s_capi.face.h = 256;
		Ren_Hd_AssetPath(s_capi.face.path, sizeof(s_capi.face.path), "icones/capivara.png");
	}
	return &s_capi.face;
}

// portrait of the selection screen, a texture of its own
internal GLuint Ren_Capivara_Texture(void)
{
	if (!s_capi.texTried)
	{
		int w, h, n;
		u8 *px;
		s_capi.texTried = 1;
		px = stbi_load(Ren_Capivara_Face()->path, &w, &h, &n, 4);
		if (px != NULL)
		{
			glGenTextures(1, &s_capi.tex);
			glActiveTexture(GL_TEXTURE0 + REN_TEX_UNIT0);
			glBindTexture(GL_TEXTURE_2D, s_capi.tex);
			glTexImage2D(GL_TEXTURE_2D, 0, GL_RGBA8, w, h, 0, GL_RGBA, GL_UNSIGNED_BYTE, px);
			glGenerateMipmap(GL_TEXTURE_2D);
			glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MIN_FILTER, GL_LINEAR_MIPMAP_LINEAR);
			glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MAG_FILTER, GL_LINEAR);
			glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_S, GL_CLAMP_TO_EDGE);
			glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_T, GL_CLAMP_TO_EDGE);
			glBindTexture(GL_TEXTURE_2D, 0);
			glActiveTexture(GL_TEXTURE0);
			stbi_image_free(px);
		}
	}
	return s_capi.tex;
}
