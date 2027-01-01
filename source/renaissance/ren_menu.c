// CTR Renaissance - video options menu (host overlay).
//
// Drawn by the host on top of the presented picture, after the game frame is
// finished. It never touches game state: it only edits the Renaissance
// configuration (graphics mode, aspect, window mode) and saves it.
//
// Text uses a signed-distance-field atlas generated offline from Lilita One
// (SIL Open Font License 1.1) by tools/fontgen/make_font.py.

#include "ren_font_data.inc"

enum
{
	REN_MENU_UP,
	REN_MENU_DOWN,
	REN_MENU_LEFT,
	REN_MENU_RIGHT,
	REN_MENU_ACCEPT,
	REN_MENU_BACK,
	REN_MENU_TOGGLE,
};

enum
{
	REN_MROW_GRAPHICS,
	REN_MROW_ASPECT,
	REN_MROW_RESOLUTION,
	REN_MROW_FULLSCREEN,
	REN_MROW_FPS,
	REN_MROW_VSYNC,
	REN_MROW_CLOSE,
	REN_MROW_COUNT,
};

struct RenMenuVertex
{
	float x, y;
	float u, v;
	float r, g, b, a;
	float p0, p1, p2, kind; // kind 0 = text, 1 = rounded box (p0/p1 = half size, p2 = radius)
};

#define REN_MENU_MAX_VERTS 12288

struct RenMenuRes
{
	int w, h;
	const char *tag;
};

global_variable const struct RenMenuRes s_renMenuRes[] = {
    {1280, 720, "HD"}, {1600, 900, NULL}, {1920, 1080, "Full HD"}, {2560, 1440, "Quad HD"}, {3840, 2160, "4K"},
};
#define REN_MENU_RES_COUNT ((int)(sizeof(s_renMenuRes) / sizeof(s_renMenuRes[0])))

global_variable struct
{
	int init;
	GLuint prog, vao, vbo, tex;
	GLint uScreen, uTex;
	int open;
	int cursor;
	int blockFrames; // game input stays neutral for a few polls after closing
	float openAnim;
	struct RenMenuVertex verts[REN_MENU_MAX_VERTS];
	int count;
} s_rm;

void Platform_ApplyWindowMode(int width, int height, int fullscreen); // native_platform.c
void Platform_GetDesktopSize(int *width, int *height);

// ------------------------------------------------------------------- drawing

internal void Ren_Menu_Init(void)
{
	local_persist const char *vs = "#version 330 core\n"
	                               "layout(location=0) in vec2 aPos; layout(location=1) in vec2 aUv;\n"
	                               "layout(location=2) in vec4 aColor; layout(location=3) in vec4 aParam;\n"
	                               "uniform vec2 uScreen; out vec2 vUv; out vec4 vColor; out vec4 vParam;\n"
	                               "void main(){ vUv=aUv; vColor=aColor; vParam=aParam;\n"
	                               "  gl_Position=vec4(aPos.x/uScreen.x*2.0-1.0, 1.0-aPos.y/uScreen.y*2.0, 0.0, 1.0); }\n";
	local_persist const char *fs = "#version 330 core\n"
	                               "in vec2 vUv; in vec4 vColor; in vec4 vParam; uniform sampler2D uTex; out vec4 o;\n"
	                               "void main(){\n"
	                               "  if (vParam.w < 0.5) {\n"
	                               "    float d = texture(uTex, vUv).r;\n"
	                               "    float w = max(fwidth(d), 0.002);\n"
	                               "    float fill = smoothstep(0.5 - w, 0.5 + w, d);\n"
	                               "    float edge = 0.5 - vParam.x;\n" // outline width in distance units
	                               "    float outline = smoothstep(edge - w, edge + w, d);\n"
	                               "    vec3 c = mix(vec3(0.10, 0.04, 0.12), vColor.rgb, fill);\n"
	                               "    o = vec4(c, outline * vColor.a);\n"
	                               "  } else {\n"
	                               "    vec2 q = abs(vUv) - vParam.xy + vec2(vParam.z);\n"
	                               "    float d = length(max(q, 0.0)) + min(max(q.x, q.y), 0.0) - vParam.z;\n"
	                               "    o = vec4(vColor.rgb, vColor.a * (1.0 - smoothstep(-0.75, 0.75, d)));\n"
	                               "  }\n"
	                               "}\n";
	u8 *atlas;
	int n = 0;

	if (s_rm.init)
	{
		return;
	}
	s_rm.init = 1;
	s_rm.prog = Ren_Hd_Compile(vs, fs);
	s_rm.uScreen = glGetUniformLocation(s_rm.prog, "uScreen");
	s_rm.uTex = glGetUniformLocation(s_rm.prog, "uTex");

	atlas = (u8 *)malloc((size_t)REN_FONT_ATLAS_W * REN_FONT_ATLAS_H);
	for (int i = 0; i + 1 < REN_FONT_RLE_BYTES && n < REN_FONT_ATLAS_W * REN_FONT_ATLAS_H; i += 2)
	{
		int run = s_renFontRle[i + 1];
		if (n + run > REN_FONT_ATLAS_W * REN_FONT_ATLAS_H)
		{
			run = REN_FONT_ATLAS_W * REN_FONT_ATLAS_H - n;
		}
		memset(atlas + n, s_renFontRle[i], (size_t)run);
		n += run;
	}
	glGenTextures(1, &s_rm.tex);
	glActiveTexture(GL_TEXTURE0 + REN_TEX_UNIT0);
	glBindTexture(GL_TEXTURE_2D, s_rm.tex);
	glPixelStorei(GL_UNPACK_ALIGNMENT, 1);
	glTexImage2D(GL_TEXTURE_2D, 0, GL_R8, REN_FONT_ATLAS_W, REN_FONT_ATLAS_H, 0, GL_RED, GL_UNSIGNED_BYTE, atlas);
	glPixelStorei(GL_UNPACK_ALIGNMENT, 4);
	glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MIN_FILTER, GL_LINEAR);
	glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MAG_FILTER, GL_LINEAR);
	glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_S, GL_CLAMP_TO_EDGE);
	glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_T, GL_CLAMP_TO_EDGE);
	glBindTexture(GL_TEXTURE_2D, 0);
	glActiveTexture(GL_TEXTURE0);
	free(atlas);

	glGenVertexArrays(1, &s_rm.vao);
	glGenBuffers(1, &s_rm.vbo);
	glBindVertexArray(s_rm.vao);
	glBindBuffer(GL_ARRAY_BUFFER, s_rm.vbo);
	glBufferData(GL_ARRAY_BUFFER, sizeof(s_rm.verts), NULL, GL_DYNAMIC_DRAW);
	glEnableVertexAttribArray(0);
	glEnableVertexAttribArray(1);
	glEnableVertexAttribArray(2);
	glEnableVertexAttribArray(3);
	glVertexAttribPointer(0, 2, GL_FLOAT, GL_FALSE, sizeof(struct RenMenuVertex), (void *)offsetof(struct RenMenuVertex, x));
	glVertexAttribPointer(1, 2, GL_FLOAT, GL_FALSE, sizeof(struct RenMenuVertex), (void *)offsetof(struct RenMenuVertex, u));
	glVertexAttribPointer(2, 4, GL_FLOAT, GL_FALSE, sizeof(struct RenMenuVertex), (void *)offsetof(struct RenMenuVertex, r));
	glVertexAttribPointer(3, 4, GL_FLOAT, GL_FALSE, sizeof(struct RenMenuVertex), (void *)offsetof(struct RenMenuVertex, p0));
	glBindVertexArray(0);
	glBindBuffer(GL_ARRAY_BUFFER, 0);
}

internal void Ren_Menu_Quad(float x0, float y0, float x1, float y1, float u0, float v0, float u1, float v1, const float *rgba, float p0, float p1, float p2,
                            float kind)
{
	const float px[6] = {x0, x1, x1, x0, x1, x0};
	const float py[6] = {y0, y0, y1, y0, y1, y1};
	const float pu[6] = {u0, u1, u1, u0, u1, u0};
	const float pv[6] = {v0, v0, v1, v0, v1, v1};

	if (s_rm.count + 6 > REN_MENU_MAX_VERTS)
	{
		return;
	}
	for (int i = 0; i < 6; i++)
	{
		struct RenMenuVertex *v = &s_rm.verts[s_rm.count++];
		v->x = px[i];
		v->y = py[i];
		v->u = pu[i];
		v->v = pv[i];
		v->r = rgba[0];
		v->g = rgba[1];
		v->b = rgba[2];
		v->a = rgba[3];
		v->p0 = p0;
		v->p1 = p1;
		v->p2 = p2;
		v->kind = kind;
	}
}

internal void Ren_Menu_Box(float x, float y, float w, float h, float radius, float r, float g, float b, float a)
{
	const float rgba[4] = {r, g, b, a};
	const float hw = w * 0.5f, hh = h * 0.5f;
	// local coordinates (centred) travel in the uv slot; 1 px of margin for the soft edge
	Ren_Menu_Quad(x - 1.0f, y - 1.0f, x + w + 1.0f, y + h + 1.0f, -hw - 1.0f, -hh - 1.0f, hw + 1.0f, hh + 1.0f, rgba, hw, hh, radius, 1.0f);
}

internal const struct RenFontGlyph *Ren_Menu_Glyph(unsigned code)
{
	for (int i = 0; i < REN_FONT_GLYPHS; i++)
	{
		if (s_renFontGlyphs[i].code == code)
		{
			return &s_renFontGlyphs[i];
		}
	}
	return NULL;
}

internal unsigned Ren_Menu_NextCode(const char **text)
{
	const unsigned char *s = (const unsigned char *)*text;
	unsigned code = s[0];
	int extra = 0;

	if (code >= 0xF0)
	{
		code &= 0x07;
		extra = 3;
	}
	else if (code >= 0xE0)
	{
		code &= 0x0F;
		extra = 2;
	}
	else if (code >= 0xC0)
	{
		code &= 0x1F;
		extra = 1;
	}
	s++;
	while (extra-- > 0 && (*s & 0xC0) == 0x80)
	{
		code = (code << 6) | (*s & 0x3F);
		s++;
	}
	*text = (const char *)s;
	return code;
}

internal float Ren_Menu_TextWidth(const char *text, float size)
{
	const float k = size / (float)REN_FONT_EM;
	float w = 0.0f;
	while (*text)
	{
		const struct RenFontGlyph *g = Ren_Menu_Glyph(Ren_Menu_NextCode(&text));
		if (g != NULL)
		{
			w += g->adv * k;
		}
	}
	return w;
}

// align: 0 = left, 1 = centre, 2 = right. (x, y) is the top of the text line.
internal void Ren_Menu_Text(const char *text, float x, float y, float size, int align, float r, float g, float b, float a, float outline)
{
	const float k = size / (float)REN_FONT_EM;
	const float rgba[4] = {r, g, b, a};
	float pen = x;

	if (align != 0)
	{
		const float w = Ren_Menu_TextWidth(text, size);
		pen -= (align == 1) ? w * 0.5f : w;
	}
	while (*text)
	{
		const struct RenFontGlyph *gl = Ren_Menu_Glyph(Ren_Menu_NextCode(&text));
		if (gl == NULL)
		{
			continue;
		}
		if (gl->w > 0)
		{
			const float x0 = pen + gl->ox * k, y0 = y + gl->oy * k;
			Ren_Menu_Quad(x0, y0, x0 + (float)gl->w * k, y0 + (float)gl->h * k, (float)gl->x / REN_FONT_ATLAS_W, (float)gl->y / REN_FONT_ATLAS_H,
			              (float)(gl->x + gl->w) / REN_FONT_ATLAS_W, (float)(gl->y + gl->h) / REN_FONT_ATLAS_H, rgba, outline, 0.0f, 0.0f, 0.0f);
		}
		pen += gl->adv * k;
	}
}

// --------------------------------------------------------------------- logic

internal int Ren_Menu_CurrentFullscreen(void)
{
	return (g_window != NULL) && ((SDL_GetWindowFlags(g_window) & SDL_WINDOW_FULLSCREEN) != 0);
}

internal int Ren_Menu_ResAllowed(int index)
{
	int dw = 0, dh = 0;
	Platform_GetDesktopSize(&dw, &dh);
	if (dw <= 0 || dh <= 0)
	{
		return 1;
	}
	return (s_renMenuRes[index].w <= dw) && (s_renMenuRes[index].h <= dh);
}

internal int Ren_Menu_CurrentRes(void)
{
	int best = -1;
	for (int i = 0; i < REN_MENU_RES_COUNT; i++)
	{
		if (s_renMenuRes[i].w == g_windowWidth && s_renMenuRes[i].h == g_windowHeight)
		{
			return i;
		}
		if (s_renMenuRes[i].h <= g_windowHeight)
		{
			best = i;
		}
	}
	return best;
}

internal void Ren_Menu_ApplyRes(int index)
{
	int dw = 0, dh = 0;
	const struct RenMenuRes *res = &s_renMenuRes[index];

	Platform_GetDesktopSize(&dw, &dh);
	// A size that fills the desktop is shown full screen; smaller ones in a window.
	g_ren.fullscreen = (dw > 0 && res->w >= dw && res->h >= dh);
	g_ren.windowW = res->w;
	g_ren.windowH = res->h;
	Platform_ApplyWindowMode(res->w, res->h, g_ren.fullscreen);
}

internal void Ren_Menu_Change(int row, int dir)
{
	switch (row)
	{
	case REN_MROW_GRAPHICS:
		g_ren.mode = (g_ren.mode == REN_MODE_HD) ? REN_MODE_CLASSIC : REN_MODE_HD;
		Ren_Hd_OnModeChanged();
		break;
	case REN_MROW_ASPECT:
		g_ren.widescreen = !g_ren.widescreen;
		Platform_ApplyWindowMode(0, 0, -1); // same window, new presentation rectangle
		break;
	case REN_MROW_RESOLUTION:
	{
		int index = Ren_Menu_CurrentRes();
		for (int tries = 0; tries < REN_MENU_RES_COUNT; tries++)
		{
			index = (index + dir + REN_MENU_RES_COUNT) % REN_MENU_RES_COUNT;
			if (Ren_Menu_ResAllowed(index))
			{
				Ren_Menu_ApplyRes(index);
				break;
			}
		}
		break;
	}
	case REN_MROW_FULLSCREEN:
		g_ren.fullscreen = !Ren_Menu_CurrentFullscreen();
		Platform_ApplyWindowMode((g_ren.windowW > 0) ? g_ren.windowW : 1280, (g_ren.windowH > 0) ? g_ren.windowH : 720, g_ren.fullscreen);
		break;
	case REN_MROW_FPS:
		g_ren.fps60 = !g_ren.fps60;
		break;
	case REN_MROW_VSYNC:
		g_ren.vsync = !g_ren.vsync;
		break;
	default:
		break;
	}
}

int Ren_Menu_IsOpen(void)
{
	return s_rm.open;
}

// Game pads read neutral while the menu is up and for a moment after it closes
// (so the key that closed it does not reach the game).
int Ren_Menu_BlocksInput(void)
{
	if (s_rm.open)
	{
		return 1;
	}
	if (s_rm.blockFrames > 0)
	{
		s_rm.blockFrames--;
		return 1;
	}
	return 0;
}

internal void Ren_Menu_Close(void)
{
	s_rm.open = 0;
	s_rm.blockFrames = 20;
	Ren_SaveConfig();
}

void Ren_Menu_Action(int action)
{
	if (action == REN_MENU_TOGGLE)
	{
		if (s_rm.open)
		{
			Ren_Menu_Close();
		}
		else
		{
			s_rm.open = 1;
			s_rm.cursor = 0;
			s_rm.openAnim = 0.0f;
		}
		return;
	}
	if (!s_rm.open)
	{
		return;
	}
	switch (action)
	{
	case REN_MENU_UP:
		s_rm.cursor = (s_rm.cursor + REN_MROW_COUNT - 1) % REN_MROW_COUNT;
		break;
	case REN_MENU_DOWN:
		s_rm.cursor = (s_rm.cursor + 1) % REN_MROW_COUNT;
		break;
	case REN_MENU_LEFT:
		Ren_Menu_Change(s_rm.cursor, -1);
		break;
	case REN_MENU_RIGHT:
		Ren_Menu_Change(s_rm.cursor, +1);
		break;
	case REN_MENU_ACCEPT:
		if (s_rm.cursor == REN_MROW_CLOSE)
		{
			Ren_Menu_Close();
		}
		else
		{
			Ren_Menu_Change(s_rm.cursor, +1);
		}
		break;
	case REN_MENU_BACK:
		Ren_Menu_Close();
		break;
	default:
		break;
	}
}

// Host keyboard: returns 1 when the key belongs to the menu.
int Ren_Menu_HandleKey(int scancode, int down, int repeat)
{
	if (scancode == SDL_SCANCODE_ESCAPE)
	{
		if (down && !repeat)
		{
			Ren_Menu_Action(REN_MENU_TOGGLE);
		}
		return 1;
	}
	if (!s_rm.open)
	{
		return 0;
	}
	if (down)
	{
		switch (scancode)
		{
		case SDL_SCANCODE_UP:
		case SDL_SCANCODE_W:
			Ren_Menu_Action(REN_MENU_UP);
			break;
		case SDL_SCANCODE_DOWN:
		case SDL_SCANCODE_S:
			Ren_Menu_Action(REN_MENU_DOWN);
			break;
		case SDL_SCANCODE_LEFT:
		case SDL_SCANCODE_A:
			Ren_Menu_Action(REN_MENU_LEFT);
			break;
		case SDL_SCANCODE_RIGHT:
		case SDL_SCANCODE_D:
			Ren_Menu_Action(REN_MENU_RIGHT);
			break;
		case SDL_SCANCODE_RETURN:
		case SDL_SCANCODE_KP_ENTER:
		case SDL_SCANCODE_SPACE:
			if (!repeat)
			{
				Ren_Menu_Action(REN_MENU_ACCEPT);
			}
			break;
		case SDL_SCANCODE_BACKSPACE:
			if (!repeat)
			{
				Ren_Menu_Action(REN_MENU_BACK);
			}
			break;
		default:
			break;
		}
	}
	return 1;
}

// Host gamepad: Guide opens/closes; D-pad, South (confirm) and East (back) navigate.
int Ren_Menu_HandleGamepadButton(int button, int down)
{
	if (button == SDL_GAMEPAD_BUTTON_GUIDE)
	{
		if (down)
		{
			Ren_Menu_Action(REN_MENU_TOGGLE);
		}
		return 1;
	}
	if (!s_rm.open)
	{
		return 0;
	}
	if (down)
	{
		switch (button)
		{
		case SDL_GAMEPAD_BUTTON_DPAD_UP:
			Ren_Menu_Action(REN_MENU_UP);
			break;
		case SDL_GAMEPAD_BUTTON_DPAD_DOWN:
			Ren_Menu_Action(REN_MENU_DOWN);
			break;
		case SDL_GAMEPAD_BUTTON_DPAD_LEFT:
			Ren_Menu_Action(REN_MENU_LEFT);
			break;
		case SDL_GAMEPAD_BUTTON_DPAD_RIGHT:
			Ren_Menu_Action(REN_MENU_RIGHT);
			break;
		case SDL_GAMEPAD_BUTTON_SOUTH:
			Ren_Menu_Action(REN_MENU_ACCEPT);
			break;
		case SDL_GAMEPAD_BUTTON_EAST:
		case SDL_GAMEPAD_BUTTON_START:
			Ren_Menu_Action(REN_MENU_BACK);
			break;
		default:
			break;
		}
	}
	return 1;
}

internal void Ren_Menu_RowValue(int row, char *out, size_t size, int *enabledArrows)
{
	*enabledArrows = 1;
	switch (row)
	{
	case REN_MROW_GRAPHICS:
		snprintf(out, size, "%s", (g_ren.mode == REN_MODE_HD) ? "Renaissance HD" : "Clássico");
		break;
	case REN_MROW_ASPECT:
		snprintf(out, size, "%s", g_ren.widescreen ? "Widescreen" : "4:3 original");
		break;
	case REN_MROW_RESOLUTION:
	{
		const int index = Ren_Menu_CurrentRes();
		if (index >= 0 && s_renMenuRes[index].w == g_windowWidth && s_renMenuRes[index].h == g_windowHeight && s_renMenuRes[index].tag != NULL)
		{
			snprintf(out, size, "%d × %d  (%s)", g_windowWidth, g_windowHeight, s_renMenuRes[index].tag);
		}
		else
		{
			snprintf(out, size, "%d × %d", g_windowWidth, g_windowHeight);
		}
		break;
	}
	case REN_MROW_FULLSCREEN:
		snprintf(out, size, "%s", Ren_Menu_CurrentFullscreen() ? "Sim" : "Não");
		break;
	case REN_MROW_FPS:
		snprintf(out, size, "%s", g_ren.fps60 ? "60" : "30  (original)");
		break;
	case REN_MROW_VSYNC:
		snprintf(out, size, "%s", g_ren.vsync ? "Ligada" : "Desligada");
		break;
	default:
		out[0] = '\0';
		*enabledArrows = 0;
		break;
	}
}

// Draws the menu over the picture already presented into `fbo` (window pixels).
void Ren_Menu_Draw(int fbo)
{
	local_persist const char *const labels[REN_MROW_COUNT] = {"Gráficos", "Proporção", "Resolução", "Tela cheia", "Imagens por segundo", "Sincronia vertical", "Fechar"};
	const float W = (float)g_windowWidth, H = (float)g_windowHeight;
	float s, panelW, panelH, px, py, rowH, y, ease;

	if (!s_rm.open || g_windowWidth <= 0 || g_windowHeight <= 0)
	{
		return;
	}
	Ren_Menu_Init();
	s_rm.count = 0;
	s_rm.openAnim += (1.0f - s_rm.openAnim) * 0.35f;
	ease = s_rm.openAnim;

	s = H / 1080.0f;
	if (W / 1920.0f < s)
	{
		s = W / 1920.0f;
	}
	panelW = 1040.0f * s;
	panelH = 700.0f * s;
	px = (W - panelW) * 0.5f;
	py = (H - panelH) * 0.5f + (1.0f - ease) * 40.0f * s;
	rowH = 78.0f * s;

	// backdrop + panel (shadow, orange rim, deep blue body, title band)
	Ren_Menu_Box(0.0f, 0.0f, W, H, 0.0f, 0.02f, 0.01f, 0.06f, 0.62f * ease);
	Ren_Menu_Box(px + 10.0f * s, py + 16.0f * s, panelW, panelH, 44.0f * s, 0.0f, 0.0f, 0.0f, 0.45f * ease);
	Ren_Menu_Box(px - 7.0f * s, py - 7.0f * s, panelW + 14.0f * s, panelH + 14.0f * s, 50.0f * s, 1.0f, 0.62f, 0.08f, ease);
	Ren_Menu_Box(px, py, panelW, panelH, 44.0f * s, 0.09f, 0.10f, 0.34f, ease);
	Ren_Menu_Box(px + 14.0f * s, py + 14.0f * s, panelW - 28.0f * s, 104.0f * s, 32.0f * s, 0.16f, 0.20f, 0.58f, ease);
	Ren_Menu_Text("OPÇÕES DE VÍDEO", W * 0.5f, py + 36.0f * s, 64.0f * s, 1, 1.0f, 0.80f, 0.12f, ease, 0.22f);

	y = py + 150.0f * s;
	for (int row = 0; row < REN_MROW_COUNT; row++)
	{
		const int selected = (row == s_rm.cursor);
		char value[96];
		int arrows;
		const float ry = y + (float)row * rowH + ((row == REN_MROW_CLOSE) ? 18.0f * s : 0.0f);
		const float tr = selected ? 1.0f : 0.90f, tg = selected ? 0.95f : 0.90f, tb = selected ? 0.55f : 0.96f;

		Ren_Menu_RowValue(row, value, sizeof(value), &arrows);
		if (selected)
		{
			Ren_Menu_Box(px + 34.0f * s, ry - 6.0f * s, panelW - 68.0f * s, rowH - 10.0f * s, 26.0f * s, 1.0f, 0.55f, 0.06f, 0.95f * ease);
			Ren_Menu_Box(px + 38.0f * s, ry - 2.0f * s, panelW - 76.0f * s, rowH - 18.0f * s, 22.0f * s, 0.80f, 0.30f, 0.04f, 0.95f * ease);
		}
		if (row == REN_MROW_CLOSE)
		{
			Ren_Menu_Text(labels[row], W * 0.5f, ry + 4.0f * s, 46.0f * s, 1, tr, tg, tb, ease, 0.20f);
			continue;
		}
		Ren_Menu_Text(labels[row], px + 70.0f * s, ry + 4.0f * s, 46.0f * s, 0, tr, tg, tb, ease, 0.20f);
		{
			const float right = px + panelW - 70.0f * s;
			const float slot = 470.0f * s; // fixed slot so the arrows do not jump around
			if (selected && arrows)
			{
				Ren_Menu_Text("<", right - slot, ry + 4.0f * s, 46.0f * s, 0, 1.0f, 0.85f, 0.20f, ease, 0.20f);
				Ren_Menu_Text(">", right, ry + 4.0f * s, 46.0f * s, 2, 1.0f, 0.85f, 0.20f, ease, 0.20f);
			}
			Ren_Menu_Text(value, right - slot * 0.5f, ry + 6.0f * s, 42.0f * s, 1, 1.0f, 1.0f, 1.0f, ease, 0.20f);
		}
	}
	Ren_Menu_Text("Setas: escolher e alterar     A ou Enter: confirmar     B ou Esc: fechar", W * 0.5f, py + panelH - 58.0f * s, 28.0f * s, 1, 0.72f, 0.78f, 1.0f,
	              ease, 0.16f);

	glBindFramebuffer(GL_FRAMEBUFFER, (GLuint)fbo);
	glViewport(0, 0, g_windowWidth, g_windowHeight);
	glDisable(GL_SCISSOR_TEST);
	glDisable(GL_DEPTH_TEST);
	glDisable(GL_STENCIL_TEST);
	glDisable(GL_CULL_FACE);
	glEnable(GL_BLEND);
	glBlendEquation(GL_FUNC_ADD);
	glBlendFuncSeparate(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA, GL_ONE, GL_ONE_MINUS_SRC_ALPHA);
	glUseProgram(s_rm.prog);
	glUniform2f(s_rm.uScreen, W, H);
	glUniform1i(s_rm.uTex, 0);
	glActiveTexture(GL_TEXTURE0);
	glBindTexture(GL_TEXTURE_2D, s_rm.tex);
	glBindVertexArray(s_rm.vao);
	glBindBuffer(GL_ARRAY_BUFFER, s_rm.vbo);
	glBufferSubData(GL_ARRAY_BUFFER, 0, (GLsizeiptr)((size_t)s_rm.count * sizeof(struct RenMenuVertex)), s_rm.verts);
	glDrawArrays(GL_TRIANGLES, 0, s_rm.count);
	glBindVertexArray(0);
	glBindBuffer(GL_ARRAY_BUFFER, 0);
	glDisable(GL_BLEND);
	NativeRenderer_RestoreStateAfterExternalDraw();
	glBindFramebuffer(GL_FRAMEBUFFER, (GLuint)fbo); // the caller was presenting into it
}
