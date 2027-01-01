// CTR Renaissance - HD interface shared by the menus.
//
// Presentation only. The game keeps running its own menus (input, rows, timing);
// in HD mode it hands over what it was about to draw and this file draws it:
// menu boxes, panels, the track selection, the blue backdrop behind the main menu
// and the picture behind the pause menu. Uses the 1920x1080 sheet, the font and
// the drawing helpers of the character selection (ren_select.c).

#define REN_UI_RING 4
#define REN_UI_MENUS 6
#define REN_UI_ROWS 16
#define REN_UI_PANELS 48
#define REN_UI_TRACKS 10
#define REN_UI_TEXT 72

struct RenUiMenu
{
	float x, y, w, h; // box on the sheet
	int small, n, sel;
	char title[REN_UI_TEXT];
	struct
	{
		char text[REN_UI_TEXT];
		int locked, sel;
		float y; // middle of the row
	} row[REN_UI_ROWS];
};

struct RenUiFrame
{
	unsigned serial;
	int queued, menus, panels, tracks, footer, hint, brand;
	float time;
	struct RenUiMenu menu[REN_UI_MENUS];
	struct
	{
		float x, y, w, h;
		int hl;
	} panel[REN_UI_PANELS];
	struct
	{
		float x, y, w, h;
		int sel;
		char text[REN_UI_TEXT];
	} track[REN_UI_TRACKS];
	struct
	{
		int on, title, box;
		float cx, slide, x, y, w, h;
	} preview;
	struct
	{
		int n; // rows + 1, 0 = no options screen
		char title[REN_UI_TEXT];
		struct
		{
			char label[REN_UI_TEXT], value[REN_UI_TEXT];
			int volume, sel, grey;
		} row[14];
	} opt;
};

global_variable struct
{
	struct RenUiFrame ring[REN_UI_RING];
	int head;
	float time;
	GLuint shot, shotProg;
	GLint uShot, uTime;
	int shotW, shotH, shotOk;
	// preview video: a file of JPEG frames, read one at a time
	FILE *video;
	int videoLevel, videoFrames, videoFps, videoW, videoH, videoShown, videoReady;
	unsigned *videoOffset;
	float videoTime;
	GLuint videoTex;
} s_rui = {.videoLevel = -1, .videoShown = -1};

int Ren_Ui_Active(void)
{
	return Ren_HdActive() && g_ren.hdInterface && GAME_TRACKER != NULL;
}

internal struct RenUiFrame *Ren_Ui_Frame(void)
{
	struct RenUiFrame *f = &s_rui.ring[s_rui.head];
	if (f->serial != s_renGameFrame + 1u)
	{
		s_rui.head = (s_rui.head + 1) % REN_UI_RING;
		f = &s_rui.ring[s_rui.head];
		memset(f, 0, sizeof(*f));
		f->serial = s_renGameFrame + 1u;
		s_rui.time += fminf((float)GAME_TRACKER->elapsedTimeMS, 100.0f) / 1000.0f;
		f->time = s_rui.time;
	}
	return f;
}

internal struct RenUiFrame *Ren_Ui_Layer(void)
{
	struct RenUiFrame *f = Ren_Ui_Frame();
	if (!f->queued)
	{
		f->queued = 1;
		Ren_Select_Queue(REN_UI_LAYER, s_rui.head, (u32 *)GAME_TRACKER->backBuffer->otMem.uiOT);
	}
	return f;
}

internal void Ren_Ui_CopyText(char *out, const char *in)
{
	int n = 0;
	for (; in != NULL && *in != '\0' && n < REN_UI_TEXT - 1; in++)
	{
		const unsigned char c = (unsigned char)*in;
		if (c == '~' && in[1] != '\0' && in[2] != '\0') // colour code
		{
			in += 2;
			continue;
		}
		out[n++] = (c == '\r' || c == '\n') ? ' ' : (char)((c >= 'a' && c <= 'z') ? c - 32 : c);
	}
	out[n] = '\0';
}

// ------------------------------------------------------------------ collecting

void *Ren_Ui_MenuBegin(void)
{
	struct RenUiFrame *f;
	if (!Ren_Ui_Active())
	{
		return NULL;
	}
	f = Ren_Ui_Layer();
	if (f->menus >= REN_UI_MENUS)
	{
		return NULL;
	}
	return &f->menu[f->menus++];
}

void Ren_Ui_MenuTitle(void *menu, const char *text)
{
	Ren_Ui_CopyText(((struct RenUiMenu *)menu)->title, text);
}

void Ren_Ui_MenuRow(void *menu, const char *text, int gameY, int gameH, int selected, int locked)
{
	struct RenUiMenu *m = (struct RenUiMenu *)menu;
	float x;
	if (m->n >= REN_UI_ROWS)
	{
		return;
	}
	Ren_Ui_CopyText(m->row[m->n].text, text);
	m->row[m->n].sel = selected;
	m->row[m->n].locked = locked;
	Ren_Select_FromGame(0.0f, (float)gameY + (float)gameH * 0.5f, &x, &m->row[m->n].y);
	m->n++;
}

void Ren_Ui_MenuBox(void *menu, int gx, int gy, int gw, int gh, int small)
{
	struct RenUiMenu *m = (struct RenUiMenu *)menu;
	float x1, y1, wide = 0.0f;
	Ren_Select_FromGame((float)gx, (float)gy, &m->x, &m->y);
	Ren_Select_FromGame((float)(gx + gw), (float)(gy + gh), &x1, &y1);
	m->w = x1 - m->x;
	m->h = y1 - m->y;
	m->small = small;
	if (small)
	{
		// the game's small rows are too tight for the plates: same centre, roomier box
		const float pitch = 66.0f, head = (m->title[0] != '\0') ? 112.0f : 0.0f, cx = m->x + m->w * 0.5f;
		float cy = m->y + m->h * 0.5f;
		for (int i = 0; i < m->n; i++)
		{
			wide = fmaxf(wide, Ren_Select_TextWidth(m->row[i].text, 48.0f));
		}
		wide = fmaxf(wide + 120.0f, Ren_Select_TextWidth(m->title, 74.0f) + 130.0f);
		m->w = fmaxf(wide, 470.0f);
		m->h = head + pitch * (float)m->n + 44.0f;
		cy = fminf(fmaxf(cy, m->h * 0.5f + 40.0f), 1040.0f - m->h * 0.5f);
		m->x = cx - m->w * 0.5f;
		m->y = cy - m->h * 0.5f;
		for (int i = 0; i < m->n; i++)
		{
			m->row[i].y = m->y + head + 22.0f + pitch * ((float)i + 0.5f);
		}
	}
}

global_variable int s_ruiNextPanelHl;

void Ren_Ui_NextPanelHighlight(int style)
{
	s_ruiNextPanelHl = style;
}

// A panel of any other screen, in the place of the game's own box. 0 = draw the original.
int Ren_Ui_Panel(int gx, int gy, int gw, int gh, u32 *ot)
{
	struct RenUiFrame *f;
	float x1, y1;
	int i;
	const int hl = s_ruiNextPanelHl;
	s_ruiNextPanelHl = 0;
	if (!Ren_Ui_Active() || gw <= 0 || gh <= 0)
	{
		return 0;
	}
	f = Ren_Ui_Frame();
	if (f->panels >= REN_UI_PANELS)
	{
		return 0;
	}
	i = f->panels++;
	Ren_Select_FromGame((float)gx, (float)gy, &f->panel[i].x, &f->panel[i].y);
	Ren_Select_FromGame((float)(gx + gw), (float)(gy + gh), &x1, &y1);
	f->panel[i].w = x1 - f->panel[i].x;
	f->panel[i].h = y1 - f->panel[i].y;
	f->panel[i].hl = hl;
	Ren_Select_Queue(REN_UI_PANEL, s_rui.head * REN_UI_PANELS + i, ot);
	return 1;
}

void Ren_Ui_Footer(void)
{
	Ren_Ui_Layer()->footer = 1;
}

// Called once per frame for the open menu, after it was drawn.
void Ren_Ui_Hint(void)
{
	struct RenUiFrame *f;
	const struct RectMenu *menu = ptrActiveMenu;
	if (!Ren_Ui_Active() || menu == NULL || (menu->state & NEEDS_TO_CLOSE) != 0 || g_loadingStage != LOAD_IDLE ||
	    (menu == &mm_menuCharacterSelect && Ren_Select_Active()))
	{
		return;
	}
	if (menu == &mm_menuMain)
	{
		if ((menu->state & DISABLE_INPUT_ALLOW_FUNCPTRS) != 0)
		{
			return; // the letters of the title are still falling
		}
		f = Ren_Ui_Layer();
		f->brand = 1;
		f->hint = (menu->state & DRAW_NEXT_MENU_IN_HIERARCHY) ? 2 : 1;
		return;
	}
	f = Ren_Ui_Layer();
	f->hint = ((menu->state & MENU_CANT_GO_BACK) != 0) ? 1 : 2;
}

void Ren_Ui_TrackRow(const char *text, int x, int y, int w, int h, int selected)
{
	struct RenUiFrame *f = Ren_Ui_Layer();
	float x1, y1;
	const int i = f->tracks;
	if (i >= REN_UI_TRACKS)
	{
		return;
	}
	f->tracks++;
	Ren_Ui_CopyText(f->track[i].text, text);
	f->track[i].sel = selected;
	Ren_Select_FromGame((float)x, (float)y, &f->track[i].x, &f->track[i].y);
	Ren_Select_FromGame((float)(x + w), (float)(y + h), &x1, &y1);
	f->track[i].w = x1 - f->track[i].x;
	f->track[i].h = y1 - f->track[i].y;
}

// The blue backdrop in the place of the flag that fills the screen behind the main menu.
int Ren_Ui_Backdrop(u32 *ot)
{
	if (!Ren_Ui_Active() || GAME_TRACKER->levelID != MAIN_MENU_LEVEL || (GAME_TRACKER->gameMode1 & LOADING) != 0 || g_loadingStage != LOAD_IDLE ||
	    !RaceFlag_IsFullyOnScreen())
	{
		return 0;
	}
	Ren_Ui_Frame();
	Ren_Select_Queue(REN_UI_BACKDROP, s_rui.head, ot);
	return 1;
}

// The flag of the loading screens, in the blues of the backdrop.
u32 Ren_Ui_FlagColor(int shade, int dark)
{
	const float k = (float)shade / (dark ? 160.0f : 255.0f);
	const int r = (int)((dark ? 6.0f : 34.0f) * k), g = (int)((dark ? 78.0f : 140.0f) * k), b = (int)((dark ? 156.0f : 214.0f) * k);
	return (u32)(r | (g << 8) | (b << 16));
}

// ---------------------------------------------------------------- pause picture

void Ren_Ui_PauseCapture(void)
{
	s_rui.shotOk = 0;
	if (!Ren_Ui_Active())
	{
		return;
	}
	if (s_rui.shot == 0)
	{
		glGenTextures(1, &s_rui.shot);
	}
	s_rui.shotOk = NativeRenderer_CopyMainTarget(s_rui.shot, &s_rui.shotW, &s_rui.shotH);
}

int Ren_Ui_PauseDraw(u32 *ot)
{
	if (!Ren_Ui_Active() || !s_rui.shotOk)
	{
		return 0;
	}
	Ren_Ui_Frame();
	Ren_Select_Queue(REN_UI_PAUSE, s_rui.head, ot);
	return 1;
}

// --------------------------------------------------------------- preview videos

internal unsigned Ren_Ui_ReadU32(FILE *f)
{
	u8 b[4] = {0, 0, 0, 0};
	if (fread(b, 1, 4, f) != 4)
	{
		return 0;
	}
	return (unsigned)b[0] | ((unsigned)b[1] << 8) | ((unsigned)b[2] << 16) | ((unsigned)b[3] << 24);
}

internal void Ren_Ui_VideoClose(void)
{
	if (s_rui.video != NULL)
	{
		fclose(s_rui.video);
	}
	free(s_rui.videoOffset);
	s_rui.video = NULL;
	s_rui.videoOffset = NULL;
	s_rui.videoShown = -1;
	s_rui.videoReady = 0;
	s_rui.videoTime = 0.0f;
}

internal int Ren_Ui_VideoOpen(int level)
{
	char path[1024];
	if (s_rui.videoLevel == level)
	{
		return s_rui.video != NULL;
	}
	Ren_Ui_VideoClose();
	s_rui.videoLevel = level;
	char name[64];
	snprintf(name, sizeof(name), "videos/lvl%02d.rmj", level);
	Ren_Hd_AssetPath(path, sizeof(path), name);
	s_rui.video = fopen(path, "rb");
	if (s_rui.video == NULL)
	{
		return 0;
	}
	if (Ren_Ui_ReadU32(s_rui.video) == 0x314A4D52u) // "RMJ1"
	{
		s_rui.videoW = (int)Ren_Ui_ReadU32(s_rui.video);
		s_rui.videoH = (int)Ren_Ui_ReadU32(s_rui.video);
		s_rui.videoFps = (int)Ren_Ui_ReadU32(s_rui.video);
		s_rui.videoFrames = (int)Ren_Ui_ReadU32(s_rui.video);
		if (s_rui.videoFrames > 0 && s_rui.videoFrames < 4096 && s_rui.videoFps > 0 && s_rui.videoFps <= 60)
		{
			s_rui.videoOffset = (unsigned *)malloc(((size_t)s_rui.videoFrames + 1u) * sizeof(unsigned));
			for (int i = 0; s_rui.videoOffset != NULL && i <= s_rui.videoFrames; i++)
			{
				s_rui.videoOffset[i] = Ren_Ui_ReadU32(s_rui.video);
			}
		}
	}
	if (s_rui.videoOffset == NULL)
	{
		Ren_Ui_VideoClose();
		return 0;
	}
	return 1;
}

internal void Ren_Ui_VideoUpload(void)
{
	const int frame = (int)(s_rui.videoTime * (float)s_rui.videoFps) % s_rui.videoFrames;
	const unsigned at = s_rui.videoOffset[frame], end = s_rui.videoOffset[frame + 1];
	int w = 0, h = 0, n = 0;
	u8 *data, *px = NULL;
	if (frame == s_rui.videoShown || end <= at || end - at > 8u * 1024u * 1024u)
	{
		return;
	}
	s_rui.videoShown = frame;
	data = (u8 *)malloc(end - at);
	if (data != NULL && fseek(s_rui.video, (long)at, SEEK_SET) == 0 && fread(data, 1, end - at, s_rui.video) == end - at)
	{
		px = stbi_load_from_memory(data, (int)(end - at), &w, &h, &n, 3);
	}
	free(data);
	if (px == NULL)
	{
		return;
	}
	if (s_rui.videoTex == 0)
	{
		glGenTextures(1, &s_rui.videoTex);
	}
	glActiveTexture(GL_TEXTURE0 + REN_TEX_UNIT0);
	glBindTexture(GL_TEXTURE_2D, s_rui.videoTex);
	glPixelStorei(GL_UNPACK_ALIGNMENT, 1);
	glTexImage2D(GL_TEXTURE_2D, 0, GL_RGB8, w, h, 0, GL_RGB, GL_UNSIGNED_BYTE, px);
	glPixelStorei(GL_UNPACK_ALIGNMENT, 4);
	glGenerateMipmap(GL_TEXTURE_2D);
	glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MIN_FILTER, GL_LINEAR_MIPMAP_LINEAR);
	glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MAG_FILTER, GL_LINEAR);
	glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_S, GL_CLAMP_TO_EDGE);
	glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_T, GL_CLAMP_TO_EDGE);
	glBindTexture(GL_TEXTURE_2D, 0);
	glActiveTexture(GL_TEXTURE0);
	stbi_image_free(px);
	s_rui.videoReady = 1;
}

// How far (game units) the right column of the track selection moves to centre it in its half.
int Ren_Ui_TrackColumnShift(void)
{
	float a, b, y;
	Ren_Select_ToGame(1460.0f, 0.0f, &a, &y);
	Ren_Select_ToGame(1354.0f, 0.0f, &b, &y);
	return (int)lrintf(a - b);
}

// Preview of a track. 0 = no HD video for it, the game shows its own.
int Ren_Ui_TrackPreview(int level, int gameCentreX, int playing, int title)
{
	struct RenUiFrame *f;
	float y;
	if (!Ren_Ui_Active() || !Ren_Ui_VideoOpen(level))
	{
		return 0;
	}
	f = Ren_Ui_Layer();
	f->preview.on = 1;
	f->preview.title = title;
	Ren_Select_FromGame((float)(gameCentreX + Ren_Ui_TrackColumnShift()), 0.0f, &f->preview.cx, &y);
	s_rui.videoTime = playing ? s_rui.videoTime + fminf((float)GAME_TRACKER->elapsedTimeMS, 100.0f) / 1000.0f : 0.0f;
	return 1;
}

// --------------------------------------------------------------------- drawing

global_variable const struct RenSelColor s_ruiNavy = {0.010f, 0.250f, 0.480f, 1.0f}, s_ruiNavy2 = {0.005f, 0.170f, 0.370f, 1.0f};
global_variable const struct RenSelColor s_ruiGold = {1.0f, 0.86f, 0.18f, 1.0f}, s_ruiFire = {1.0f, 0.56f, 0.03f, 1.0f};
global_variable const struct RenSelColor s_ruiWhite = {1.0f, 1.0f, 1.0f, 1.0f}, s_ruiInk = {0.02f, 0.07f, 0.17f, 1.0f}, s_ruiSky = {0.30f, 0.68f, 0.96f, 1.0f};

// The same video inside a box of another screen (high scores).
int Ren_Ui_TrackPreviewBox(int level, int gx, int gy, int gw, int gh, int playing)
{
	struct RenUiFrame *f;
	float x1, y1;
	if (!Ren_Ui_TrackPreview(level, 0, playing, 0))
	{
		return 0;
	}
	f = Ren_Ui_Layer();
	f->preview.box = 1;
	Ren_Select_FromGame((float)gx, (float)gy, &f->preview.x, &f->preview.y);
	Ren_Select_FromGame((float)(gx + gw), (float)(gy + gh), &x1, &y1);
	f->preview.w = x1 - f->preview.x;
	f->preview.h = y1 - f->preview.y;
	return 1;
}

// Options of the pause menu: sliders and values in rows.
int Ren_Ui_OptionsBegin(const char *title)
{
	struct RenUiFrame *f;
	if (!Ren_Ui_Active())
	{
		return 0;
	}
	f = Ren_Ui_Layer();
	f->opt.n = 1;
	Ren_Ui_CopyText(f->opt.title, title);
	return 1;
}

void Ren_Ui_OptionRow(const char *label, const char *value, int volume, int selected, int grey)
{
	struct RenUiFrame *f = Ren_Ui_Layer();
	const int i = f->opt.n - 1;
	if (i < 0 || i >= 14)
	{
		return;
	}
	Ren_Ui_CopyText(f->opt.row[i].label, label);
	Ren_Ui_CopyText(f->opt.row[i].value, value);
	{
		// "MUSIC:" -> "MUSIC"
		const size_t n = strlen(f->opt.row[i].label);
		if (n > 1 && f->opt.row[i].label[n - 1] == ':')
		{
			f->opt.row[i].label[n - 1] = '\0';
		}
	}
	f->opt.row[i].volume = volume;
	f->opt.row[i].sel = selected;
	f->opt.row[i].grey = grey;
	f->opt.n++;
}

internal void Ren_Ui_Plate(float x, float y, float w, float h, float skew, struct RenSelColor a, struct RenSelColor b)
{
	Ren_Select_Poly(x + skew, y, x + w, y - skew * 0.25f, x + w - skew, y + h, x, y + h + skew * 0.25f, a, b);
}

internal void Ren_Ui_FitText(const char *text, float x, float y, float size, float room, int align, struct RenSelColor a, struct RenSelColor b, float outline)
{
	const float w = Ren_Select_TextWidth(text, size);
	Ren_Select_Text(text, x, y, (w > room) ? size * room / w : size, align, a, b, outline, 0.0f);
}

internal void Ren_Ui_DrawPanelEx(float x, float y, float w, float h, int hl, float time)
{
	const struct RenSelColor edge = {0.30f, 0.68f, 0.96f, 0.95f}, in = {0.010f, 0.200f, 0.420f, 0.90f}, in2 = {0.005f, 0.110f, 0.270f, 0.93f};
	if (hl > 0)
	{
		const float pulse = 2.5f + 2.5f * sinf(time * 6.0f);
		const struct RenSelColor hlEdge = (hl == 2) ? (struct RenSelColor){0.42f, 1.00f, 0.45f, 1.0f} : (struct RenSelColor){1.00f, 0.84f, 0.16f, 1.0f};
		const struct RenSelColor hlIn1 = (hl == 2) ? (struct RenSelColor){0.08f, 0.44f, 0.16f, 0.94f} : (struct RenSelColor){0.36f, 0.22f, 0.03f, 0.94f};
		const struct RenSelColor hlIn2 = (hl == 2) ? (struct RenSelColor){0.04f, 0.26f, 0.10f, 0.96f} : (struct RenSelColor){0.20f, 0.11f, 0.02f, 0.96f};
		Ren_Select_Shadow(x + w * 0.5f + 6.0f, y + h * 0.5f + 10.0f, w * 0.5f + pulse, h * 0.5f + pulse, 22.0f, 0.46f);
		Ren_Select_Poly(x - pulse, y - pulse, x + w + pulse, y - pulse, x + w + pulse, y + h + pulse, x - pulse, y + h + pulse, hlEdge, hlEdge);
		Ren_Select_Poly(x + 6.0f, y + 6.0f, x + w - 6.0f, y + 6.0f, x + w - 6.0f, y + h - 6.0f, x + 6.0f, y + h - 6.0f, hlIn1, hlIn2);
		return;
	}
	Ren_Select_Shadow(x + w * 0.5f + 6.0f, y + h * 0.5f + 10.0f, w * 0.5f, h * 0.5f, 18.0f, 0.36f);
	Ren_Select_Poly(x, y, x + w, y, x + w, y + h, x, y + h, edge, edge);
	Ren_Select_Poly(x + 4.0f, y + 4.0f, x + w - 4.0f, y + 4.0f, x + w - 4.0f, y + h - 4.0f, x + 4.0f, y + h - 4.0f, in, in2);
}

internal void Ren_Ui_DrawPanel(float x, float y, float w, float h)
{
	Ren_Ui_DrawPanelEx(x, y, w, h, 0, 0.0f);
}

internal void Ren_Ui_DrawRow(const char *text, float x, float y, float w, float h, float size, int sel, int locked, float time)
{
	const float pulse = sel ? 3.0f + 3.0f * sinf(time * 5.0f) : 0.0f;
	const struct RenSelColor grey = {0.52f, 0.62f, 0.72f, 1.0f};
	if (sel)
	{
		x -= 10.0f + pulse;
		w += 20.0f + 2.0f * pulse;
	}
	Ren_Select_Shadow(x + w * 0.5f + 4.0f, y + 7.0f, w * 0.5f - 8.0f, h * 0.5f - 4.0f, 13.0f, 0.34f);
	if (sel)
	{
		Ren_Ui_Plate(x - 5.0f, y - h * 0.5f - 5.0f, w + 10.0f, h + 10.0f, 14.0f, s_ruiWhite, s_ruiWhite);
		Ren_Ui_Plate(x, y - h * 0.5f, w, h, 14.0f, s_ruiGold, s_ruiFire);
	}
	else
	{
		Ren_Ui_Plate(x, y - h * 0.5f, w, h, 14.0f, s_ruiNavy, s_ruiNavy2);
	}
	Ren_Ui_FitText(text, x + w * 0.5f, y, size, w - 56.0f, 1, sel ? s_ruiInk : locked ? grey : s_ruiWhite, sel ? s_ruiInk : locked ? grey : s_ruiWhite, 0.0f);
}

internal void Ren_Ui_DrawMenu(const struct RenUiMenu *m, float time)
{
	const float rowH = m->small ? 56.0f : 78.0f, size = m->small ? 46.0f : 62.0f;
	if (m->w <= 0.0f)
	{
		return;
	}
	if (m->title[0] != '\0')
	{
		const float head = m->small ? 96.0f : 88.0f;
		if (m->small)
		{
			Ren_Ui_DrawPanel(m->x, m->y, m->w, m->h);
		}
		Ren_Select_Shadow(m->x + m->w * 0.5f, m->y + head * 0.5f + 4.0f, m->w * 0.5f, head * 0.5f, 18.0f, 0.38f);
		Ren_Ui_Plate(m->x - 22.0f, m->y - 6.0f, m->w + 44.0f, head, 16.0f, s_ruiNavy, s_ruiNavy2);
		Ren_Ui_FitText(m->title, m->x + m->w * 0.5f, m->y - 6.0f + head * 0.5f, m->small ? 74.0f : 66.0f, m->w - 20.0f, 1, s_ruiGold, (struct RenSelColor){1.0f, 0.26f, 0.03f, 1.0f},
		               0.26f);
	}
	else if (m->small)
	{
		Ren_Ui_DrawPanel(m->x, m->y, m->w, m->h);
	}
	for (int pass = 0; pass < 2; pass++)
	{
		for (int i = 0; i < m->n; i++)
		{
			if (m->row[i].sel == pass)
			{
				const float in = m->small ? 26.0f : 0.0f;
				Ren_Ui_DrawRow(m->row[i].text, m->x + in, m->row[i].y, m->w - 2.0f * in, rowH, size, pass, m->row[i].locked, time);
			}
		}
	}
}

internal void Ren_Ui_DrawOptions(const struct RenUiFrame *f)
{
	const int n = f->opt.n - 1;
	const struct RenSelColor grey = {0.52f, 0.62f, 0.72f, 1.0f}, groove = {0.002f, 0.050f, 0.140f, 1.0f}, deep = {0.80f, 0.20f, 0.02f, 1.0f};
	const float pitch = (n > 9) ? 62.0f : 80.0f, w = 1060.0f, h = 128.0f + pitch * (float)n + 34.0f, x = 960.0f - w * 0.5f, y = 540.0f - h * 0.5f;
	Ren_Ui_DrawPanel(x, y, w, h);
	Ren_Select_Shadow(960.0f, y + 52.0f, w * 0.5f, 48.0f, 18.0f, 0.38f);
	Ren_Ui_Plate(x - 22.0f, y - 6.0f, w + 44.0f, 98.0f, 16.0f, s_ruiNavy, s_ruiNavy2);
	Ren_Ui_FitText(f->opt.title, 960.0f, y + 43.0f, 76.0f, w - 40.0f, 1, s_ruiGold, (struct RenSelColor){1.0f, 0.26f, 0.03f, 1.0f}, 0.26f);
	for (int pass = 0; pass < 2; pass++)
	{
		for (int i = 0; i < n; i++)
		{
			const int sel = f->opt.row[i].sel, plain = (f->opt.row[i].volume < 0 && f->opt.row[i].value[0] == '\0');
			const struct RenSelColor ink = sel ? s_ruiInk : f->opt.row[i].grey ? grey : s_ruiWhite;
			const float cy = y + 128.0f + pitch * ((float)i + 0.5f), rx = x + 34.0f, rw = w - 68.0f, size = (n > 9) ? 44.0f : 52.0f;
			if (sel != pass)
			{
				continue;
			}
			Ren_Ui_DrawRow(plain ? f->opt.row[i].label : "", rx, cy, rw, pitch - 14.0f, size, sel, f->opt.row[i].grey, f->time);
			if (plain)
			{
				continue;
			}
			Ren_Ui_FitText(f->opt.row[i].label, rx + 44.0f, cy, size, 420.0f, 0, ink, ink, 0.0f);
			if (f->opt.row[i].volume >= 0)
			{
				const float k = fminf((float)f->opt.row[i].volume / 255.0f, 1.0f), bx = rx + 400.0f, bw = rw - 460.0f, bh = 22.0f, kx = bx + bw * k;
				Ren_Ui_Plate(bx - 4.0f, cy - bh * 0.5f - 4.0f, bw + 8.0f, bh + 8.0f, 6.0f, sel ? s_ruiWhite : s_ruiSky, sel ? s_ruiWhite : s_ruiSky);
				Ren_Ui_Plate(bx, cy - bh * 0.5f, bw, bh, 5.0f, groove, groove);
				if (k > 0.02f)
				{
					Ren_Ui_Plate(bx, cy - bh * 0.5f, bw * k, bh, 5.0f, sel ? s_ruiFire : s_ruiGold, sel ? deep : s_ruiFire);
				}
				Ren_Select_Shadow(kx + 3.0f, cy + 4.0f, 14.0f, 24.0f, 8.0f, 0.4f);
				Ren_Ui_Plate(kx - 14.0f, cy - 26.0f, 28.0f, 52.0f, 6.0f, s_ruiInk, s_ruiInk);
				Ren_Ui_Plate(kx - 10.0f, cy - 22.0f, 20.0f, 44.0f, 5.0f, s_ruiWhite, s_ruiWhite);
			}
			else
			{
				const float room = 440.0f, tw = Ren_Select_TextWidth(f->opt.row[i].value, size);
				Ren_Ui_FitText(f->opt.row[i].value, rx + rw - 48.0f - fminf(tw, room), cy, size, room, 0, ink, ink, 0.0f);
			}
		}
	}
}

internal void Ren_Ui_DrawFooter(const float *sheet)
{
	const struct RenSelColor band = {0.62f, 0.86f, 0.96f, 1.0f}, paper = {0.94f, 0.98f, 1.0f, 1.0f}, paper2 = {0.84f, 0.94f, 0.99f, 1.0f};
	local_persist const struct
	{
		int symbol;
		const char *label;
		struct RenSelColor c;
	} keys[3] = {{2, "MOVE", {0.80f, 0.84f, 0.90f, 1.0f}}, {'A', "SELECT", {0}}, {'B', "BACK", {0}}};
	const float l = sheet[0], r = sheet[0] + sheet[2], b = sheet[1] + sheet[3];
	float x = 1816.0f;
	Ren_Select_Poly(l, 1006.0f, r, 984.0f, r, 1020.0f, l, 1030.0f, band, band);
	Ren_Select_Poly(l, 1018.0f, r, 996.0f, r, b + 260.0f, l, b + 260.0f, paper, paper2);
	for (int i = 2; i >= 0; i--)
	{
		x -= Ren_Select_TextWidth(keys[i].label, 46.0f);
		Ren_Select_Text(keys[i].label, x, 1043.0f, 46.0f, 0, s_ruiInk, s_ruiInk, 0.0f, 0.0f);
		x -= 36.0f;
		if (keys[i].symbol >= 'A')
		{
			Ren_Select_PadLetter(x, 1043.0f, 24.0f, (char)keys[i].symbol);
		}
		else
		{
			Ren_Select_Button(x, 1043.0f, 21.0f, keys[i].symbol, keys[i].c);
		}
		x -= 66.0f;
	}
}

internal void Ren_Ui_Flush(const float *sheet, GLuint texture);

// Small reminder in the lower right corner: A confirms, B goes back.
internal void Ren_Ui_DrawHint(int back)
{
	const char *label[2] = {"SELECT", "BACK"};
	const float size = 40.0f, y = 1022.0f, right = 1872.0f;
	float w = 44.0f, x;
	for (int i = 0; i < 1 + back; i++)
	{
		w += 58.0f + Ren_Select_TextWidth(label[i], size) + (i > 0 ? 34.0f : 0.0f);
	}
	x = right - w;
	Ren_Select_Shadow(x + w * 0.5f + 3.0f, y + 6.0f, w * 0.5f - 6.0f, 26.0f, 12.0f, 0.34f);
	Ren_Ui_Plate(x, y - 32.0f, w, 64.0f, 12.0f, s_ruiNavy, s_ruiNavy2);
	x += 22.0f;
	for (int i = 0; i < 1 + back; i++)
	{
		x += 24.0f;
		Ren_Select_PadLetter(x, y, 23.0f, i ? 'B' : 'A');
		x += 34.0f;
		x += Ren_Select_Text(label[i], x, y, size, 0, s_ruiWhite, s_ruiWhite, 0.0f, 0.0f) + 34.0f;
	}
}

// The studio's mark, small, in the lower left corner of the main menu.
internal void Ren_Ui_DrawBrand(const float *sheet)
{
	local_persist GLuint tex;
	local_persist int state, w, h;
	if (state == 0)
	{
		char path[1024];
		int n;
		u8 *px;
		state = -1;
		Ren_Hd_AssetPath(path, sizeof(path), "telas/capivara_eletrica.png");
		px = Ren_Hd_FileExists(path) ? stbi_load(path, &w, &h, &n, 4) : NULL;
		if (px != NULL)
		{
			glGenTextures(1, &tex);
			glActiveTexture(GL_TEXTURE0 + REN_TEX_UNIT0);
			glBindTexture(GL_TEXTURE_2D, tex);
			glTexImage2D(GL_TEXTURE_2D, 0, GL_RGBA8, w, h, 0, GL_RGBA, GL_UNSIGNED_BYTE, px);
			glGenerateMipmap(GL_TEXTURE_2D);
			glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MIN_FILTER, GL_LINEAR_MIPMAP_LINEAR);
			glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MAG_FILTER, GL_LINEAR);
			glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_S, GL_CLAMP_TO_EDGE);
			glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_T, GL_CLAMP_TO_EDGE);
			glActiveTexture(GL_TEXTURE0);
			state = 1;
		}
		stbi_image_free(px);
	}
	if (state == 1)
	{
		// In a 4:3 window the title's ribbon reaches that corner, so the mark goes to the free strip below the hints.
		const float bottom = sheet[1] + sheet[3];
		const int tall = bottom > 1180.0f;
		const float bw = 236.0f, bh = bw * (float)h / (float)w, x = tall ? 1920.0f - 48.0f - bw : 48.0f, y = (tall ? bottom - 24.0f : 1056.0f) - bh;
		const float xy[8] = {x, y, x + bw, y, x + bw, y + bh, x, y + bh}, uv[8] = {0, 0, 1, 0, 1, 1, 0, 1};
		Ren_Ui_Flush(sheet, s_rsel.tex);
		Ren_Select_Quad(xy, uv, s_ruiWhite, s_ruiWhite, 0.0f, 0.0f, 0.0f, 5.0f);
		Ren_Ui_Flush(sheet, tex);
	}
}

internal void Ren_Ui_Flush(const float *sheet, GLuint texture)
{
	if (s_rsel.n > 0)
	{
		glUseProgram(s_rsel.prog);
		glUniform4fv(s_rsel.uSheet, 1, sheet);
		glUniform1i(s_rsel.uTex, REN_TEX_UNIT0);
		glActiveTexture(GL_TEXTURE0 + REN_TEX_UNIT0);
		glBindTexture(GL_TEXTURE_2D, texture);
		glBindVertexArray(s_rsel.vao);
		glBindBuffer(GL_ARRAY_BUFFER, s_rsel.vbo);
		glBufferSubData(GL_ARRAY_BUFFER, 0, (GLsizeiptr)((size_t)s_rsel.n * sizeof(struct RenSelVertex)), s_rsel.verts);
		glDrawArrays(GL_TRIANGLES, 0, s_rsel.n);
		glBindBuffer(GL_ARRAY_BUFFER, 0);
		glBindTexture(GL_TEXTURE_2D, 0);
		glActiveTexture(GL_TEXTURE0);
	}
	s_rsel.n = 0;
}

internal void Ren_Ui_DrawLayer(const struct RenUiFrame *f, const float *sheet)
{
	for (int pass = 0; pass < 2; pass++)
	{
		for (int i = 0; i < f->tracks; i++)
		{
			if (f->track[i].sel == pass)
			{
				Ren_Ui_DrawRow(f->track[i].text, f->track[i].x + 20.0f, f->track[i].y + f->track[i].h * 0.5f, f->track[i].w - 20.0f, 84.0f, 60.0f, pass, 0, f->time);
			}
		}
	}
	if (f->preview.on)
	{
		const int box = f->preview.box;
		const float w = box ? f->preview.w : 660.0f, h = box ? f->preview.h : w * 9.0f / 16.0f, x = box ? f->preview.x : f->preview.cx - w * 0.5f, y = box ? f->preview.y : 150.0f;
		const float cu = fmaxf(0.0f, 0.5f - 0.5f * (w / fmaxf(h, 1.0f)) / (16.0f / 9.0f)); // a box narrower than the film shows its middle
		if (f->preview.title)
		{
			Ren_Select_Shadow(f->preview.cx, 84.0f, 340.0f, 36.0f, 18.0f, 0.32f);
			Ren_Ui_Plate(x - 16.0f, 40.0f, w + 32.0f, 84.0f, 16.0f, s_ruiNavy, s_ruiNavy2);
			Ren_Select_Text("SELECT TRACK", f->preview.cx, 82.0f, 66.0f, 1, s_ruiGold, (struct RenSelColor){1.0f, 0.26f, 0.03f, 1.0f}, 0.26f, 0.0f);
		}
		Ren_Select_Shadow(x + w * 0.5f + 8.0f, y + h * 0.5f + 12.0f, w * 0.5f, h * 0.5f, 24.0f, 0.42f);
		Ren_Select_Poly(x - 10.0f, y - 10.0f, x + w + 10.0f, y - 10.0f, x + w + 10.0f, y + h + 10.0f, x - 10.0f, y + h + 10.0f, s_ruiNavy, s_ruiNavy2);
		Ren_Select_Poly(x - 4.0f, y - 4.0f, x + w + 4.0f, y - 4.0f, x + w + 4.0f, y + h + 4.0f, x - 4.0f, y + h + 4.0f, s_ruiSky, s_ruiSky);
		Ren_Ui_Flush(sheet, s_rsel.tex);
		Ren_Ui_VideoUpload();
		if (s_rui.videoReady)
		{
			const float xy[8] = {x, y, x + w, y, x + w, y + h, x, y + h}, uv[8] = {cu, 0, 1.0f - cu, 0, 1.0f - cu, 1, cu, 1};
			Ren_Select_Quad(xy, uv, s_ruiWhite, s_ruiWhite, 0.0f, 0.0f, 0.0f, 4.0f);
			Ren_Ui_Flush(sheet, s_rui.videoTex);
		}
	}
	for (int i = 0; i < f->menus; i++)
	{
		Ren_Ui_DrawMenu(&f->menu[i], f->time);
	}
	if (f->opt.n > 0)
	{
		Ren_Ui_DrawOptions(f);
	}
	if (f->brand)
	{
		Ren_Ui_DrawBrand(sheet);
	}
	if (f->footer)
	{
		Ren_Ui_DrawFooter(sheet);
	}
	else if (f->hint)
	{
		Ren_Ui_DrawHint(f->hint > 1);
	}
	Ren_Ui_Flush(sheet, s_rsel.tex);
}

internal void Ren_Ui_DrawShot(float time)
{
	local_persist const char *vs = "#version 330 core\nout vec2 vUv; void main(){ vec2 c = vec2((gl_VertexID & 1) * 2, (gl_VertexID >> 1) * 2); vUv = c; gl_Position = vec4(c * 2.0 - 1.0, 0.0, 1.0); }\n";
	local_persist const char *fs =
	    "#version 330 core\nin vec2 vUv; out vec4 o; uniform sampler2D uShot;\n"
	    "void main(){ vec2 px = 3.2 / vec2(textureSize(uShot, 0)) * (float(textureSize(uShot, 0).y) / 1080.0); vec3 c = vec3(0.0); float n = 0.0;\n"
	    "  float lod = 2.0 + log2(max(float(textureSize(uShot, 0).y) / 1080.0, 0.25));\n"
	    "  for (int j = -2; j <= 2; j++) for (int i = -2; i <= 2; i++) { float w = exp(-float(i * i + j * j) * 0.28); c += textureLod(uShot, vUv + vec2(i, j) * px * 1.6, lod).rgb * w; n += w; }\n"
	    "  c /= n; float l = dot(c, vec3(0.299, 0.587, 0.114)); c = mix(vec3(l), c, 0.62) * vec3(0.40, 0.56, 0.78);\n"
	    "  vec2 v = vUv - 0.5; c *= 1.0 - 0.75 * dot(v, v); o = vec4(c + vec3(0.0, 0.015, 0.05), 1.0); }\n";
	(void)time;
	if (s_rui.shotProg == 0)
	{
		s_rui.shotProg = Ren_Hd_Compile(vs, fs);
		s_rui.uShot = glGetUniformLocation(s_rui.shotProg, "uShot");
	}
	glUseProgram(s_rui.shotProg);
	glUniform1i(s_rui.uShot, REN_TEX_UNIT0);
	glActiveTexture(GL_TEXTURE0 + REN_TEX_UNIT0);
	glBindTexture(GL_TEXTURE_2D, s_rui.shot);
	glBindVertexArray(s_rsel.vao);
	glDisable(GL_BLEND);
	glDrawArrays(GL_TRIANGLES, 0, 3);
	glBindTexture(GL_TEXTURE_2D, 0);
	glActiveTexture(GL_TEXTURE0);
}

// The opening's crate scene: sunburst, waving chequered bands, drifting lights and a warm heart behind the crate.
internal void Ren_Ui_DrawStage(float time, float aspect)
{
	local_persist GLuint prog;
	local_persist const char *vs = "#version 330 core\nout vec2 vUv; void main(){ vec2 c = vec2((gl_VertexID & 1) * 2, (gl_VertexID >> 1) * 2); vUv = c; gl_Position = vec4(c * 2.0 - 1.0, 0.0, 1.0); }\n";
	local_persist const char *fs =
	    "#version 330 core\nin vec2 vUv; out vec4 o; uniform float uTime, uAspect;\n"
	    "float h1(float n){ return fract(sin(n * 91.345) * 47453.545); }\n"
	    "vec4 band(vec2 p, float base, float slope, float width, float phase){\n"
	    "  float w = 0.055 * sin(p.x * 2.1 + uTime * 0.55 + phase) + 0.025 * sin(p.x * 4.7 - uTime * 0.8 + phase * 2.0);\n"
	    "  float y = (p.y - base - slope * p.x - w) / width; float e = fwidth(y) * 1.2;\n"
	    "  float in_ = smoothstep(0.0, e, y) * smoothstep(0.0, e, 1.0 - y);\n"
	    "  vec2 c = vec2((p.x + uTime * 0.045) / (width * 0.25), y * 4.0); vec2 f = abs(fract(c) - 0.5); vec2 d = fwidth(c);\n"
	    "  float k = mod(floor(c.x) + floor(c.y), 2.0);\n"
	    "  float lit = 0.72 + 0.42 * cos(p.x * 2.1 + uTime * 0.55 + phase);\n"
	    "  vec3 col = mix(vec3(0.012, 0.075, 0.24), vec3(0.10, 0.50, 0.93), k) * lit;\n"
	    "  float trim = 1.0 - smoothstep(0.035, 0.035 + e, min(y, 1.0 - y)); col = mix(col, vec3(1.0, 0.50, 0.06), trim * 0.95);\n"
	    "  return vec4(col, in_); }\n"
	    "void main(){\n"
	    "  vec2 p = (vUv - 0.5) * vec2(uAspect, 1.0); float r = length(p - vec2(0.0, 0.02)), a = atan(p.y - 0.02, p.x);\n"
	    "  vec3 c = mix(vec3(0.045, 0.36, 0.80), vec3(0.010, 0.045, 0.17), smoothstep(0.05, 1.0, r));\n"
	    "  float s = sin(a * 14.0 + uTime * 0.16); float e = fwidth(a * 14.0) * 1.2; e = min(e, 0.6);\n"
	    "  float ray = smoothstep(-e, e, s) * smoothstep(0.04, 0.30, r); c += vec3(0.03, 0.17, 0.33) * ray * (1.0 - smoothstep(0.35, 1.05, r));\n"
	    "  vec2 g = vec2(p.x + p.y, p.x - p.y) * 27.0; float dot_ = length(fract(g) - 0.5); float size = 0.40 * smoothstep(0.35, 1.05, r);\n"
	    "  c += vec3(0.02, 0.15, 0.32) * (1.0 - smoothstep(size, size + 0.10, dot_)) * step(0.02, size);\n"
	    "  vec4 b = band(p, 0.30, 0.16, 0.17, 0.0); c = mix(c * (1.0 - 0.35 * smoothstep(0.0, 1.0, b.a)), b.rgb, b.a);\n"
	    "  b = band(p, -0.50, -0.13, 0.17, 2.4); c = mix(c, b.rgb, b.a);\n"
	    "  c += vec3(1.0, 0.45, 0.10) * 0.55 * exp(-r * r * 9.0) + vec3(1.0, 0.75, 0.35) * 0.18 * exp(-r * r * 42.0);\n"
	    "  for (int i = 0; i < 26; i++) { float k = float(i); float sp = 0.03 + 0.06 * h1(k + 3.1); float y = fract(h1(k) + uTime * sp) * 1.3 - 0.65;\n"
	    "    vec2 q = vec2((h1(k + 7.7) - 0.5) * uAspect * 1.1 + 0.05 * sin(uTime * 0.7 + k), y); float R = 0.006 + 0.034 * pow(h1(k + 1.9), 3.0);\n"
	    "    float d = length(p - q) / R; float f = (1.0 - smoothstep(0.80, 1.0, d)) * (0.55 + 0.45 * smoothstep(0.4, 0.95, d));\n"
	    "    c += mix(vec3(1.0, 0.55, 0.12), vec3(0.25, 0.75, 1.0), step(0.45, h1(k + 5.5))) * f * (0.10 + 0.30 * (1.0 - R / 0.04)); }\n"
	    "  c *= 1.0 - 0.45 * smoothstep(0.55, 1.15, r);\n"
	    "  c += (fract(sin(dot(gl_FragCoord.xy, vec2(12.9898, 78.233))) * 43758.5453) - 0.5) / 255.0;\n"
	    "  o = vec4(c, 1.0); }\n";
	if (prog == 0)
	{
		prog = Ren_Hd_Compile(vs, fs);
	}
	if (prog == 0)
	{
		return;
	}
	glDisable(GL_BLEND);
	glUseProgram(prog);
	glUniform1f(glGetUniformLocation(prog, "uTime"), time);
	glUniform1f(glGetUniformLocation(prog, "uAspect"), aspect);
	glBindVertexArray(s_rsel.vao);
	glDrawArrays(GL_TRIANGLES, 0, 3);
	glEnable(GL_BLEND);
}

// Queues it right after the sky of the crate scene.
void Ren_Ui_StageBackdrop(void *otSlot)
{
	if (Ren_Ui_Active() && GAME_TRACKER->levelID == NAUGHTY_DOG_CRATE)
	{
		Ren_Select_Queue(REN_UI_STAGE, (int)s_renGameFrame, (u32 *)otSlot);
	}
}

// The tunnel of ones and zeros of 1999 goes with the old sky.
int Ren_Ui_StageHides(const char *model)
{
	return Ren_Ui_Active() && GAME_TRACKER->levelID == NAUGHTY_DOG_CRATE && strncmp(model, "ndi_box_code", 12) == 0;
}

internal void Ren_Ui_Draw(const struct RenItem *item)
{
	const int frame = (item->kind == REN_UI_PANEL) ? item->set / REN_UI_PANELS : item->set;
	const struct RenUiFrame *f = &s_rui.ring[frame % REN_UI_RING];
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
		s_rsel.n = 0;
		if (item->kind == REN_UI_PAUSE)
		{
			Ren_Ui_DrawShot(f->time);
		}
		else if (item->kind == REN_UI_STAGE)
		{
			Ren_Ui_DrawStage((float)(item->set % 216000) / 30.0f, tw / th);
		}
		else if (item->kind == REN_UI_BACKDROP)
		{
			struct RenSelState st;
			memset(&st, 0, sizeof(st));
			st.t = -90.0f; // turntable far out of the picture
			st.time = f->time;
			st.pop = 1.0f;
			Ren_Select_DrawBackAlpha(&st, sheet, 1.0f);
		}
		else if (item->kind == REN_UI_PANEL)
		{
			const int i = item->set % REN_UI_PANELS;
			Ren_Ui_DrawPanelEx(f->panel[i].x, f->panel[i].y, f->panel[i].w, f->panel[i].h, f->panel[i].hl, f->time);
			Ren_Ui_Flush(sheet, s_rsel.tex);
		}
		else
		{
			Ren_Ui_DrawLayer(f, sheet);
		}
		glBindVertexArray(0);
		glDisable(GL_BLEND);
	}
}

// ---------------------------------------------------------------- boot screens
// The game shows two still pictures from VRAM before the crate: the publisher's line and the copyright page.
// In HD the same words are shown with high-resolution letters (assets_hd/telas/abertura_<n>.png, made by
// tools/menu/telas_abertura.py), chosen by the picture that is in VRAM.
internal void Ren_Splash_Draw(int i)
{
	local_persist GLuint tex[3], prog;
	local_persist int state[3], w[3], h[3];
	local_persist const char *vs = "#version 330 core\nuniform vec2 uFit; out vec2 vUv; void main(){ vec2 c = vec2(gl_VertexID & 1, gl_VertexID >> 1); vUv = vec2(c.x, 1.0 - c.y); gl_Position = vec4((c * 2.0 - 1.0) * uFit, 0.0, 1.0); }\n";
	local_persist const char *fs = "#version 330 core\nin vec2 vUv; out vec4 o; uniform sampler2D uTex; void main(){ o = vec4(texture(uTex, vUv).rgb, 1.0); }\n";
	const char *dump = getenv("REN_SPLASHDUMP");
	GLint vp[4];

	glGetIntegerv(GL_VIEWPORT, vp);
	if (dump == NULL && (!Ren_HdActive() || !g_ren.hdInterface))
	{
		return;
	}
	if (state[i] == 0)
	{
		char name[64], path[1024];
		int n;
		u8 *px;
		state[i] = -1;
		snprintf(name, sizeof(name), "telas/abertura_%d.png", i);
		Ren_Hd_AssetPath(path, sizeof(path), name);
		px = Ren_Hd_FileExists(path) ? stbi_load(path, &w[i], &h[i], &n, 3) : NULL;
		if (prog == 0)
		{
			prog = Ren_Hd_Compile(vs, fs);
		}
		if (px != NULL && prog != 0)
		{
			glGenTextures(1, &tex[i]);
			glActiveTexture(GL_TEXTURE0 + REN_TEX_UNIT0);
			glBindTexture(GL_TEXTURE_2D, tex[i]);
			glPixelStorei(GL_UNPACK_ALIGNMENT, 1);
			glTexImage2D(GL_TEXTURE_2D, 0, GL_RGB8, w[i], h[i], 0, GL_RGB, GL_UNSIGNED_BYTE, px);
			glPixelStorei(GL_UNPACK_ALIGNMENT, 4);
			glGenerateMipmap(GL_TEXTURE_2D);
			glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MIN_FILTER, GL_LINEAR_MIPMAP_LINEAR);
			glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MAG_FILTER, GL_LINEAR);
			glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_S, GL_CLAMP_TO_EDGE);
			glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_T, GL_CLAMP_TO_EDGE);
			glActiveTexture(GL_TEXTURE0);
			state[i] = 1;
		}
		stbi_image_free(px);
	}
	if (state[i] == 1 && Ren_HdActive() && g_ren.hdInterface && vp[2] > 0 && vp[3] > 0)
	{
		const float screen = (float)vp[2] / (float)vp[3], pic = (float)w[i] / (float)h[i];
		Ren_Select_Init();
		glBindFramebuffer(GL_FRAMEBUFFER, (GLuint)Ren_GetPresentFramebuffer());
		glDisable(GL_SCISSOR_TEST);
		glDisable(GL_DEPTH_TEST);
		glDisable(GL_STENCIL_TEST);
		glDisable(GL_CULL_FACE);
		glDisable(GL_BLEND);
		glClearColor(0.0f, 0.0f, 0.0f, 1.0f);
		glClear(GL_COLOR_BUFFER_BIT);
		glUseProgram(prog);
		glUniform2f(glGetUniformLocation(prog, "uFit"), fminf(pic / screen, 1.0f), fminf(screen / pic, 1.0f));
		glUniform1i(glGetUniformLocation(prog, "uTex"), REN_TEX_UNIT0);
		glActiveTexture(GL_TEXTURE0 + REN_TEX_UNIT0);
		glBindTexture(GL_TEXTURE_2D, tex[i]);
		glBindVertexArray(s_rsel.vao);
		glDrawArrays(GL_TRIANGLE_STRIP, 0, 4);
		glBindTexture(GL_TEXTURE_2D, 0);
		glBindVertexArray(0);
		glActiveTexture(GL_TEXTURE0);
		glEnable(GL_STENCIL_TEST);
	}
	if (dump != NULL)
	{
		local_persist int n;
		u8 *px = (u8 *)malloc((size_t)vp[2] * (size_t)vp[3] * 3u);
		char path[700];
		FILE *f;
		glPixelStorei(GL_PACK_ALIGNMENT, 1);
		glReadPixels(vp[0], vp[1], vp[2], vp[3], GL_RGB, GL_UNSIGNED_BYTE, px);
		glPixelStorei(GL_PACK_ALIGNMENT, 4);
		snprintf(path, sizeof(path), "%s/splash%d.ppm", dump, n++);
		f = (n <= 3) ? fopen(path, "wb") : NULL;
		if (f != NULL)
		{
			fprintf(f, "P6\n%d %d\n255\n", vp[2], vp[3]);
			for (int y = vp[3] - 1; y >= 0; y--)
			{
				fwrite(px + (size_t)y * (size_t)vp[2] * 3u, 3, (size_t)vp[2], f);
			}
			fclose(f);
		}
		free(px);
	}
}

void Ren_Splash_Present(void)
{
	// the first screen is shown while the game is still starting; the copyright page then waits for the music of the
	// opening, and the second half of that wait belongs to the credits of this version
	const int late = (songPool[0].flags & 3) == 1 && songPool[0].timeSpentPlaying > LOAD_NATIVE_NDBOX_INTRO_SONG_SYNC_TIME * 7 / 10;
	Ren_Splash_Draw((mainGameState == 0) ? 0 : late ? 2 : 1);
}

// While the crate of the opening is being loaded, the game keeps showing whatever is in the frame buffer: the old
// copyright page. In HD that time belongs to the credits of this version, until the crate's first own picture.
void Ren_Splash_Cover(void)
{
	local_persist int done;
	if (done || GAME_TRACKER == NULL)
	{
		return;
	}
	if (mainGameState != 0 && GAME_TRACKER->levelID == NAUGHTY_DOG_CRATE && g_loadingStage == LOAD_IDLE)
	{
		done = 1;
		return;
	}
	if (mainGameState != 0 && GAME_TRACKER->levelID != NAUGHTY_DOG_CRATE)
	{
		done = 1; // the game started somewhere else (tests)
		return;
	}
	if (Ren_HdActive() && g_ren.hdInterface)
	{
		Ren_Splash_Draw(2);
	}
}
