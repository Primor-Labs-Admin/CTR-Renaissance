// CTR Renaissance - HD texture pack for the PSX scenery.
//
// Every textured primitive names a 256x256 texture page and (for 4/8-bit
// pages) a colour table. The pair is identified by the content hash of the page
// pixels plus the colour table, so it does not depend on where a level loaded
// it. Inside a pair, the pack stores one image per rectangle the game actually
// samples (found while dumping). At run time the images are packed into an
// atlas (array texture with mipmaps) and each primitive whose texture
// coordinates fall inside a rectangle gets a mapping into the atlas. The shader
// takes the colour from the atlas and keeps transparency from the PSX texel.
// Nothing here touches game memory: the CPU mirror of VRAM is only read.
//
// Pack: assets_hd/texturas/indice.txt, one line per image:
//   <pagehash> <x> <y> <w> <h> <file.png>      (image = 4 x (w, h))
// REN_TEXDUMP=<existing dir> writes, at exit, every rectangle used in HD mode
// as <pagehash>_<x>_<y>_<w>_<h>.ppm (tools/texpack/ampliar.sh builds a pack).

#define REN_TP_SLOTS     4096
#define REN_TP_RECHECK   90 // frames before an entry is hashed again
#define REN_TP_ATLAS     2048
#define REN_TP_LAYERS    16
#define REN_TP_LEVELS    4
#define REN_TP_PAD       8 // atlas border (pixels) filled by edge clamping
#define REN_TP_MAXRECT   8

struct RenTpImage
{
	u64 hash;
	int x, y, w, h; // rectangle in page texels
	char path[600];
	int state; // 0 = not loaded, 1 = in the atlas, -1 = failed
	float map[4]; // atlas uv = map.xy + texel * map.zw
	int layer;
};

struct RenTpEntry
{
	u32 key; // page | format << 6 | clut << 8 (+1 so 0 means empty)
	u64 hash;
	unsigned checkedFrame;
	int page, fmt, clut;
	int first, count; // images of this hash (sorted pack index)
	int bx0, by0, bx1, by1; // dump: union of the sampled rectangles
	int dumpRects;
	int dirty; // dump: rectangles grew since they were last written
	int rx0[REN_TP_MAXRECT], ry0[REN_TP_MAXRECT], rx1[REN_TP_MAXRECT], ry1[REN_TP_MAXRECT];
};

global_variable struct
{
	int init;
	unsigned frame;
	struct RenTpEntry slots[REN_TP_SLOTS];
	struct RenTpImage *img;
	int imgCount;
	GLuint array;
	int shelfX, shelfY, shelfH, layer;
	char dumpDir[512];
} s_tp;

struct RenTpEntry;
internal int Ren_Tp_WriteEntry(struct RenTpEntry *e);

internal u64 Ren_Tp_Fnv(u64 h, const void *data, size_t size)
{
	const u8 *p = (const u8 *)data;
	for (size_t i = 0; i < size; i++)
	{
		h ^= p[i];
		h *= 1099511628211ull;
	}
	return h;
}

internal int Ren_Tp_ImageCompare(const void *a, const void *b)
{
	const u64 x = ((const struct RenTpImage *)a)->hash, y = ((const struct RenTpImage *)b)->hash;
	return (x < y) ? -1 : (x > y);
}

internal void Ren_Tp_Init(void)
{
	char dirPath[700];
	char indexPath[760];
	char line[900];
	FILE *f;
	int cap = 0;

	if (s_tp.init)
	{
		return;
	}
	s_tp.init = 1;
	if (getenv("REN_TEXDUMP") != NULL)
	{
		snprintf(s_tp.dumpDir, sizeof(s_tp.dumpDir), "%s", getenv("REN_TEXDUMP")); // folder must exist
	}
	if (getenv("REN_NO_TEXPACK") != NULL)
	{
		return;
	}
	Ren_Hd_AssetPath(dirPath, sizeof(dirPath), "texturas");
	snprintf(indexPath, sizeof(indexPath), "%s/indice.txt", dirPath);
	f = fopen(indexPath, "r");
	if (f == NULL)
	{
		REN_LOG("texture pack: no index %s\n", indexPath);
		return;
	}
	while (fgets(line, sizeof(line), f) != NULL)
	{
		unsigned long long h;
		int x, y, w, hh;
		char file[400];
		if (sscanf(line, "%16llx %d %d %d %d %399s", &h, &x, &y, &w, &hh, file) != 6 || w <= 0 || hh <= 0)
		{
			continue;
		}
		if (s_tp.imgCount == cap)
		{
			cap = cap ? cap * 2 : 256;
			s_tp.img = (struct RenTpImage *)realloc(s_tp.img, sizeof(*s_tp.img) * (size_t)cap);
		}
		memset(&s_tp.img[s_tp.imgCount], 0, sizeof(s_tp.img[0]));
		s_tp.img[s_tp.imgCount].hash = (u64)h;
		s_tp.img[s_tp.imgCount].x = x;
		s_tp.img[s_tp.imgCount].y = y;
		s_tp.img[s_tp.imgCount].w = w;
		s_tp.img[s_tp.imgCount].h = hh;
		snprintf(s_tp.img[s_tp.imgCount].path, sizeof(s_tp.img[0].path), "%s/%s", dirPath, file);
		s_tp.imgCount++;
	}
	fclose(f);
	if (s_tp.imgCount > 0)
	{
		qsort(s_tp.img, (size_t)s_tp.imgCount, sizeof(*s_tp.img), Ren_Tp_ImageCompare);
	}
	REN_LOG("texture pack: %d image(s) in %s\n", s_tp.imgCount, dirPath);
}

internal void Ren_Tp_FindImages(u64 hash, int *first, int *count)
{
	int lo = 0, hi = s_tp.imgCount - 1, at = -1;
	*first = 0;
	*count = 0;
	while (lo <= hi)
	{
		const int mid = (lo + hi) / 2;
		if (s_tp.img[mid].hash == hash)
		{
			at = mid;
			hi = mid - 1; // leftmost
		}
		else if (s_tp.img[mid].hash < hash)
		{
			lo = mid + 1;
		}
		else
		{
			hi = mid - 1;
		}
	}
	if (at < 0)
	{
		return;
	}
	*first = at;
	while (at < s_tp.imgCount && s_tp.img[at].hash == hash)
	{
		at++;
		(*count)++;
	}
}

internal void Ren_Tp_AllocAtlas(void)
{
	GLfloat maxAniso = 1.0f;
	glGenTextures(1, &s_tp.array);
	glBindTexture(GL_TEXTURE_2D_ARRAY, s_tp.array);
	for (int l = 0; l <= REN_TP_LEVELS; l++)
	{
		glTexImage3D(GL_TEXTURE_2D_ARRAY, l, GL_RGBA8, REN_TP_ATLAS >> l, REN_TP_ATLAS >> l, REN_TP_LAYERS, 0, GL_RGBA, GL_UNSIGNED_BYTE, NULL);
	}
	glTexParameteri(GL_TEXTURE_2D_ARRAY, GL_TEXTURE_MIN_FILTER, GL_LINEAR_MIPMAP_LINEAR);
	glTexParameteri(GL_TEXTURE_2D_ARRAY, GL_TEXTURE_MAG_FILTER, GL_LINEAR);
	glTexParameteri(GL_TEXTURE_2D_ARRAY, GL_TEXTURE_WRAP_S, GL_CLAMP_TO_EDGE);
	glTexParameteri(GL_TEXTURE_2D_ARRAY, GL_TEXTURE_WRAP_T, GL_CLAMP_TO_EDGE);
	glTexParameteri(GL_TEXTURE_2D_ARRAY, GL_TEXTURE_BASE_LEVEL, 0);
	glTexParameteri(GL_TEXTURE_2D_ARRAY, GL_TEXTURE_MAX_LEVEL, REN_TP_LEVELS);
	glGetFloatv(GL_MAX_TEXTURE_MAX_ANISOTROPY_EXT, &maxAniso);
	glTexParameterf(GL_TEXTURE_2D_ARRAY, GL_TEXTURE_MAX_ANISOTROPY_EXT, maxAniso < 16.0f ? maxAniso : 16.0f);
	glBindTexture(GL_TEXTURE_2D_ARRAY, 0);
	s_tp.layer = 0;
	s_tp.shelfX = s_tp.shelfY = s_tp.shelfH = 0;
}

// Uploads one image with an edge-clamped border and its mip chain (box filter).
internal void Ren_Tp_Upload(const u8 *src, int w, int h, int ax, int ay, int layer)
{
	const int pw = w + 2 * REN_TP_PAD, ph = h + 2 * REN_TP_PAD;
	u8 *level = (u8 *)malloc((size_t)pw * ph * 4);
	int lw = pw, lh = ph, lx = ax, ly = ay;

	for (int y = 0; y < ph; y++)
	{
		const int sy = (y < REN_TP_PAD) ? 0 : ((y >= h + REN_TP_PAD) ? h - 1 : y - REN_TP_PAD);
		for (int x = 0; x < pw; x++)
		{
			const int sx = (x < REN_TP_PAD) ? 0 : ((x >= w + REN_TP_PAD) ? w - 1 : x - REN_TP_PAD);
			memcpy(&level[(y * pw + x) * 4], &src[(sy * w + sx) * 4], 4);
		}
	}
	glBindTexture(GL_TEXTURE_2D_ARRAY, s_tp.array);
	glPixelStorei(GL_UNPACK_ALIGNMENT, 1);
	for (int l = 0; l <= REN_TP_LEVELS && lw > 0 && lh > 0; l++)
	{
		glTexSubImage3D(GL_TEXTURE_2D_ARRAY, l, lx, ly, layer, lw, lh, 1, GL_RGBA, GL_UNSIGNED_BYTE, level);
		if (l == REN_TP_LEVELS || lw < 2 || lh < 2)
		{
			break;
		}
		{
			const int nw = lw / 2, nh = lh / 2;
			u8 *next = (u8 *)malloc((size_t)nw * nh * 4);
			for (int y = 0; y < nh; y++)
			{
				for (int x = 0; x < nw; x++)
				{
					for (int ch = 0; ch < 4; ch++)
					{
						const int a = level[((2 * y) * lw + 2 * x) * 4 + ch], b = level[((2 * y) * lw + 2 * x + 1) * 4 + ch];
						const int c = level[((2 * y + 1) * lw + 2 * x) * 4 + ch], d = level[((2 * y + 1) * lw + 2 * x + 1) * 4 + ch];
						next[(y * nw + x) * 4 + ch] = (u8)((a + b + c + d + 2) / 4);
					}
				}
			}
			free(level);
			level = next;
			lw = nw;
			lh = nh;
			lx /= 2;
			ly /= 2;
		}
	}
	free(level);
	glPixelStorei(GL_UNPACK_ALIGNMENT, 4);
	glBindTexture(GL_TEXTURE_2D_ARRAY, 0);
}

internal int Ren_Tp_Load(struct RenTpImage *im)
{
	int w, h, n, pw, ph;
	u8 *pixels;

	if (im->state != 0)
	{
		return im->state;
	}
	im->state = -1;
	pixels = stbi_load(im->path, &w, &h, &n, 4);
	if (pixels == NULL)
	{
		REN_LOG("texture pack: cannot read %s\n", im->path);
		return -1;
	}
	pw = w + 2 * REN_TP_PAD;
	ph = h + 2 * REN_TP_PAD;
	// positions stay multiples of 16 so the mip levels keep the border
	pw = (pw + 15) & ~15;
	ph = (ph + 15) & ~15;
	if (pw > REN_TP_ATLAS || ph > REN_TP_ATLAS)
	{
		stbi_image_free(pixels);
		return -1;
	}
	if (s_tp.array == 0)
	{
		Ren_Tp_AllocAtlas();
	}
	if (s_tp.shelfX + pw > REN_TP_ATLAS)
	{
		s_tp.shelfX = 0;
		s_tp.shelfY += s_tp.shelfH;
		s_tp.shelfH = 0;
	}
	if (s_tp.shelfY + ph > REN_TP_ATLAS)
	{
		s_tp.layer++;
		s_tp.shelfX = s_tp.shelfY = s_tp.shelfH = 0;
	}
	if (s_tp.layer >= REN_TP_LAYERS)
	{
		stbi_image_free(pixels);
		return -1;
	}
	Ren_Tp_Upload(pixels, w, h, s_tp.shelfX, s_tp.shelfY, s_tp.layer);
	stbi_image_free(pixels);
	{
		const float inv = 1.0f / (float)REN_TP_ATLAS;
		const float sx = (float)w / (float)im->w, sy = (float)h / (float)im->h; // atlas pixels per page texel
		im->map[2] = sx * inv;
		im->map[3] = sy * inv;
		im->map[0] = ((float)(s_tp.shelfX + REN_TP_PAD) - (float)im->x * sx) * inv;
		im->map[1] = ((float)(s_tp.shelfY + REN_TP_PAD) - (float)im->y * sy) * inv;
		im->layer = s_tp.layer;
	}
	s_tp.shelfX += pw;
	if (ph > s_tp.shelfH)
	{
		s_tp.shelfH = ph;
	}
	im->state = 1;
	return 1;
}

unsigned int Ren_TexPack_Array(void)
{
	return s_tp.array;
}

internal void Ren_Icon_Reset(void);
internal void Ren_Icon_DumpTables(void);

// Empties the atlas and the lookup table (a new level brings new texture pages).
internal void Ren_Tp_Reset(void)
{
	for (int i = 0; i < s_tp.imgCount; i++)
	{
		if (s_tp.img[i].state == 1)
		{
			s_tp.img[i].state = 0;
		}
	}
	if (s_tp.dumpDir[0] == '\0')
	{
		memset(s_tp.slots, 0, sizeof(s_tp.slots));
	}
	s_tp.layer = 0;
	s_tp.shelfX = s_tp.shelfY = s_tp.shelfH = 0;
	Ren_Icon_Reset();
}

void Ren_TexPack_FrameBegin(int level)
{
	local_persist int lastLevel = -1000;
	s_tp.frame++;
	if (s_tp.frame % 300 == 0 && getenv("REN_ICONDUMP") != NULL)
	{
		Ren_Icon_DumpTables();
	}
	if (level != lastLevel)
	{
		if (s_tp.dumpDir[0] != '\0')
		{
			for (int i = 0; i < REN_TP_SLOTS; i++)
			{
				if (s_tp.slots[i].dirty)
				{
					Ren_Tp_WriteEntry(&s_tp.slots[i]);
				}
			}
		}
		if (lastLevel != -1000 && s_tp.layer > 0)
		{
			REN_LOG("texture pack: level %d -> %d, atlas emptied (%d layer(s) used)\n", lastLevel, level, s_tp.layer + 1);
			Ren_Tp_Reset();
		}
		lastLevel = level;
	}
}

// page base: x page in bits 0..3, y page in bit 4 (as GetTPageBase); fmt 0/1/2 = 4/8/16 bit
internal void Ren_Tp_Region(int page, int fmt, int *px, int *py, int *words)
{
	*px = (page & 0xf) * 64;
	*py = (page & 0x10) ? 256 : 0;
	*words = (fmt == 0) ? 64 : ((fmt == 1) ? 128 : 256);
}

internal int Ren_Tp_OverlapsFramebuffer(int x, int y, int w, int h)
{
	// CTR draws into two 512x216 buffers at y = 0 and y = 0x128 (icons live right below the first)
	const int fbW = 512, fbH = 216;
	for (int b = 0; b < 2; b++)
	{
		const int fy = b ? 0x128 : 0;
		if (x < fbW && x + w > 0 && y < fy + fbH && y + h > fy)
		{
			return 1;
		}
	}
	return 0;
}

internal u64 Ren_Tp_Hash(int page, int fmt, int clut)
{
	int px, py, words;
	u64 h = 1469598103934665603ull;
	const u16 *vram = s_vram.cpuPixels;

	Ren_Tp_Region(page, fmt, &px, &py, &words);
	for (int y = 0; y < 256; y++)
	{
		h = Ren_Tp_Fnv(h, &vram[(py + y) * VRAM_WIDTH + px], (size_t)words * 2);
	}
	if (fmt != 2)
	{
		const int cx = (clut & 0x3f) << 4, cy = (clut >> 6) & 0x1ff;
		h = Ren_Tp_Fnv(h, &vram[cy * VRAM_WIDTH + cx], (size_t)((fmt == 0) ? 16 : 256) * 2);
	}
	h = Ren_Tp_Fnv(h, &fmt, sizeof(fmt));
	return h;
}

internal u16 Ren_Tp_Texel(int page, int fmt, int clut, int x, int y)
{
	int px, py, words;
	const u16 *vram = s_vram.cpuPixels;
	const int cx = (clut & 0x3f) << 4, cy = (clut >> 6) & 0x1ff;
	const u16 *row;
	Ren_Tp_Region(page, fmt, &px, &py, &words);
	row = &vram[(py + y) * VRAM_WIDTH + px];
	if (fmt == 0)
	{
		return vram[cy * VRAM_WIDTH + cx + ((row[x >> 2] >> ((x & 3) * 4)) & 0xf)];
	}
	if (fmt == 1)
	{
		return vram[cy * VRAM_WIDTH + cx + ((row[x >> 1] >> ((x & 1) * 8)) & 0xff)];
	}
	return row[x];
}

// Writes every sampled rectangle of every entry (called at exit in dump mode).
// Writes the sampled rectangles of one entry, only while the page still holds the content
// the entry was hashed with (VRAM is reused: writing later mixes other textures in).
internal int Ren_Tp_WriteEntry(struct RenTpEntry *e)
{
	int files = 0;
	if (e->key == 0 || e->hash == 0 || e->dumpRects == 0 || e->dumpRects >= 1000)
	{
		return 0;
	}
	if (Ren_Tp_Hash(e->page, e->fmt, e->clut) != e->hash)
	{
		return 0;
	}
	for (int r = 0; r < e->dumpRects; r++)
	{
		const int x0 = e->rx0[r], y0 = e->ry0[r], x1 = e->rx1[r], y1 = e->ry1[r];
		char path[800];
		FILE *f;
		if (x1 <= x0 || y1 <= y0)
		{
			continue;
		}
		snprintf(path, sizeof(path), "%s/%016llx_%d_%d_%d_%d.ppm", s_tp.dumpDir, (unsigned long long)e->hash, x0, y0, x1 - x0, y1 - y0);
		f = fopen(path, "wb");
		if (f == NULL)
		{
			continue;
		}
		fprintf(f, "P6\n%d %d\n255\n", x1 - x0, y1 - y0);
		for (int y = y0; y < y1; y++)
		{
			for (int x = x0; x < x1; x++)
			{
				const u16 c = Ren_Tp_Texel(e->page, e->fmt, e->clut, x, y);
				u8 rgb[3];
				rgb[0] = (u8)(((c & 31) * 255 + 15) / 31);
				rgb[1] = (u8)((((c >> 5) & 31) * 255 + 15) / 31);
				rgb[2] = (u8)((((c >> 10) & 31) * 255 + 15) / 31);
				fwrite(rgb, 1, 3, f);
			}
		}
		fclose(f);
		files++;
	}
	e->dirty = 0;
	return files;
}

void Ren_TexPack_DumpAll(void)
{
	int files = 0;
	if (s_tp.dumpDir[0] == '\0')
	{
		return;
	}
	for (int i = 0; i < REN_TP_SLOTS; i++)
	{
		if (s_tp.slots[i].dirty)
		{
			files += Ren_Tp_WriteEntry(&s_tp.slots[i]);
		}
	}
	REN_LOG("texture pack: dumped %d rectangle(s) at exit to %s\n", files, s_tp.dumpDir);
}

internal void Ren_Tp_NoteRect(struct RenTpEntry *e, int x0, int y0, int x1, int y1)
{
	// grow to 4-texel steps; merge with a rectangle it touches, else keep it apart
	x0 &= ~3;
	y0 &= ~3;
	x1 = (x1 + 3) & ~3;
	y1 = (y1 + 3) & ~3;
	x1 = (x1 > 256) ? 256 : x1;
	y1 = (y1 > 256) ? 256 : y1;
	for (int r = 0; r < e->dumpRects; r++)
	{
		if (x0 <= e->rx1[r] && x1 >= e->rx0[r] && y0 <= e->ry1[r] && y1 >= e->ry0[r])
		{
			e->rx0[r] = (x0 < e->rx0[r]) ? x0 : e->rx0[r];
			e->ry0[r] = (y0 < e->ry0[r]) ? y0 : e->ry0[r];
			e->rx1[r] = (x1 > e->rx1[r]) ? x1 : e->rx1[r];
			e->ry1[r] = (y1 > e->ry1[r]) ? y1 : e->ry1[r];
			e->dirty = 1;
			return;
		}
	}
	if (e->dumpRects < REN_TP_MAXRECT)
	{
		const int r = e->dumpRects++;
		e->rx0[r] = x0;
		e->ry0[r] = y0;
		e->rx1[r] = x1;
		e->ry1[r] = y1;
		e->dirty = 1;
	}
}

// ---------------------------------------------------------------- 2D pictures (HUD, letters, menus)
// Icons share their page with textures that change with the track, so the page hash cannot name them.
// Each one is named by the hash of its own decoded pixels. The image brings its own outline: alpha
// 0 = nothing, 128 = the console's semi-transparent texels, 255 = opaque.
// Pack: assets_hd/icones/<hash>.png; REN_ICONDUMP=<existing dir> writes <hash>_<w>x<h>.rgba and,
// the icon numbers (or 1000 + group * 1000 + index) in tabela.txt.
#define REN_ICON_SLOTS 2048
#define REN_ICON_LAYER 100 // added to the layer: tells the shader to use the image's alpha

struct RenIconEntry
{
	u64 key, hash;
	unsigned checkedFrame;
	struct RenTpImage img; // state 0 not tried, 1 in the atlas, -1 no image
};
global_variable struct RenIconEntry s_renIcons[REN_ICON_SLOTS];

internal void Ren_Icon_Reset(void)
{
	memset(s_renIcons, 0, sizeof(s_renIcons));
}

internal u64 Ren_Icon_Hash(int page, int fmt, int clut, int x, int y, int w, int h)
{
	u64 hash = 1469598103934665603ull;
	for (int j = 0; j < h; j++)
	{
		for (int i = 0; i < w; i++)
		{
			hash = (hash ^ Ren_Tp_Texel(page, fmt, clut, x + i, y + j)) * 1099511628211ull;
		}
	}
	return (hash ^ (u64)(w * 1000 + h)) * 1099511628211ull;
}

internal void Ren_Icon_Dump(u64 hash, int page, int fmt, int clut, int x, int y, int w, int h)
{
	char path[800];
	FILE *f;
	snprintf(path, sizeof(path), "%s/%016llx_%dx%d.rgba", getenv("REN_ICONDUMP"), (unsigned long long)hash, w, h);
	f = fopen(path, "wb");
	if (f == NULL)
	{
		return;
	}
	for (int j = 0; j < h; j++)
	{
		for (int i = 0; i < w; i++)
		{
			const u16 c = Ren_Tp_Texel(page, fmt, clut, x + i, y + j);
			u8 o[4];
			o[0] = (u8)(((c & 31) * 255 + 15) / 31);
			o[1] = (u8)((((c >> 5) & 31) * 255 + 15) / 31);
			o[2] = (u8)((((c >> 10) & 31) * 255 + 15) / 31);
			o[3] = (c == 0) ? 0 : ((c & 0x8000) ? 128 : 255);
			fwrite(o, 1, 4, f);
		}
	}
	fclose(f);
}

internal void Ren_Icon_DumpOne(const struct Icon *ic, int id)
{
	const struct TextureLayout *t = &ic->texLayout;
	const int page = t->tpage & 0x1f, mode = (t->tpage >> 7) & 3, fmt = (mode == 3) ? 2 : mode;
	const int w = t->u1 - t->u0, h = t->v2 - t->v0;
	char path[800];
	FILE *f;
	u64 hash;
	if (w < 4 || h < 4)
	{
		return;
	}
	hash = Ren_Icon_Hash(page, fmt, (fmt == 2) ? 0 : t->clut, t->u0, t->v0, w, h);
	Ren_Icon_Dump(hash, page, fmt, (fmt == 2) ? 0 : t->clut, t->u0, t->v0, w, h);
	snprintf(path, sizeof(path), "%s/tabela.txt", getenv("REN_ICONDUMP"));
	f = fopen(path, "a");
	if (f != NULL)
	{
		fprintf(f, "%d %016llx\n", id, (unsigned long long)hash);
		fclose(f);
	}
}

// Every picture the game has in its icon tables, whether drawn or not.
internal void Ren_Icon_DumpTables(void)
{
	if (GAME_TRACKER == NULL)
	{
		return;
	}
	for (int id = 0; id < (int)len(GAME_TRACKER->ptrIcons); id++)
	{
		if (GAME_TRACKER->ptrIcons[id] != NULL)
		{
			Ren_Icon_DumpOne(GAME_TRACKER->ptrIcons[id], id);
		}
	}
	for (int g = 0; g < (int)len(GAME_TRACKER->iconGroup); g++)
	{
		struct IconGroup *ig = GAME_TRACKER->iconGroup[g];
		for (int i = 0; ig != NULL && i < ig->numIcons; i++)
		{
			const struct Icon *ic = (ICONGROUP_GETICONS(ig))[i];
			if (ic != NULL)
			{
				Ren_Icon_DumpOne(ic, 1000 + g * 1000 + i);
			}
		}
	}
}

int Ren_TexPack_LookupIcon(int rawTpage, int clut, const u8 *const *uv, float *map)
{
	const int page = rawTpage & 0x1f, mode = (rawTpage >> 7) & 3, fmt = (mode == 3) ? 2 : mode;
	int x0 = 255, y0 = 255, x1 = 0, y1 = 0, w, h, px, py, words;
	struct RenIconEntry *e = NULL;
	u64 key;
	u32 slot;
	int secret = 0;

	if (!Ren_HdActive() || !g_ren.hdTextures)
	{
		return 0;
	}
	for (int i = 0; i < 4; i++)
	{
		x0 = (uv[i][0] < x0) ? uv[i][0] : x0;
		y0 = (uv[i][1] < y0) ? uv[i][1] : y0;
		x1 = (uv[i][0] > x1) ? uv[i][0] : x1;
		y1 = (uv[i][1] > y1) ? uv[i][1] : y1;
	}
	// the game may draw only a strip of a portrait: it is still named by the whole picture
	for (int id = 32; id < 56 && GAME_TRACKER != NULL; id++)
	{
		const struct Icon *ic = GAME_TRACKER->ptrIcons[id];
		if (ic != NULL && ic->texLayout.clut == (u16)clut && (ic->texLayout.tpage & 0x1f) == page && ic->texLayout.u0 <= x0 && ic->texLayout.v0 <= y0 &&
		    ic->texLayout.u1 >= x1 && ic->texLayout.v2 >= y1)
		{
			x0 = ic->texLayout.u0;
			y0 = ic->texLayout.v0;
			x1 = ic->texLayout.u1;
			y1 = ic->texLayout.v2;
			secret = Ren_Capivara_OwnsIcon(id);
			break;
		}
	}
	w = x1 - x0;
	h = y1 - y0;
	if (w < 4 || h < 4)
	{
		return 0;
	}
	Ren_Tp_Region(page, fmt, &px, &py, &words);
	if (Ren_Tp_OverlapsFramebuffer(px + (x0 >> (2 - fmt)), py + y0, (w >> (2 - fmt)) + 1, h))
	{
		return 0;
	}
	clut = (fmt == 2) ? 0 : (clut & 0xffff);
	key = ((u64)page | ((u64)fmt << 5) | ((u64)clut << 8) | ((u64)x0 << 24) | ((u64)y0 << 32) | ((u64)w << 40) | ((u64)h << 48) | ((u64)secret << 60)) + 1u;
	slot = (u32)((key * 0x9E3779B97F4A7C15ull) >> 53);
	for (int probe = 0; probe < 16 && e == NULL; probe++, slot = (slot + 1) & (REN_ICON_SLOTS - 1))
	{
		if (s_renIcons[slot].key == key || s_renIcons[slot].key == 0)
		{
			e = &s_renIcons[slot];
		}
	}
	if (e == NULL)
	{
		memset(s_renIcons, 0, sizeof(s_renIcons)); // crowded: start again (the atlas keeps what it has)
		return 0;
	}
	if (e->key == 0 || s_tp.frame - e->checkedFrame > 4)
	{
		const u64 hash = Ren_Icon_Hash(page, fmt, clut, x0, y0, w, h);
		if (e->key == 0 || hash != e->hash)
		{
			char rel[80];
			memset(e, 0, sizeof(*e));
			e->key = key;
			e->hash = hash;
			e->img.x = x0;
			e->img.y = y0;
			e->img.w = w;
			e->img.h = h;
			snprintf(rel, sizeof(rel), "icones/%016llx.png", (unsigned long long)hash);
			if (secret)
			{
				snprintf(rel, sizeof(rel), "icones/capivara.png");
			}
			Ren_Hd_AssetPath(e->img.path, sizeof(e->img.path), rel);
			e->img.state = Ren_Hd_FileExists(e->img.path) ? 0 : -1;
		}
		e->checkedFrame = s_tp.frame;
	}
	if (Ren_Tp_Load(&e->img) != 1)
	{
		return 0;
	}
	memcpy(map, e->img.map, sizeof(e->img.map));
	return REN_ICON_LAYER + e->img.layer + 1;
}

// Fills `map` (atlas uv = map.xy + texel * map.zw) and returns the atlas layer + 1,
// or 0 when the primitive keeps its PSX texture.
int Ren_TexPack_Lookup(int rawTpage, int clut, const u8 *const *uv, int n, float *map)
{
	const int page = (rawTpage & 0xf) | (rawTpage & 0x10);
	const int mode = (rawTpage >> 7) & 3;
	const int fmt = (mode == 3) ? 2 : mode;
	int u0 = 255, v0 = 255, u1 = 0, v1 = 0;
	u32 key, slot;
	struct RenTpEntry *e = NULL;

	if (!Ren_HdActive() || !g_ren.hdTextures)
	{
		return 0;
	}
	Ren_Tp_Init();
	if (s_tp.imgCount == 0 && s_tp.dumpDir[0] == '\0')
	{
		return 0;
	}
	{
		int px, py, words;
		Ren_Tp_Region(page, fmt, &px, &py, &words);
		if (Ren_Tp_OverlapsFramebuffer(px, py, words, 256))
		{
			return 0; // screen-copy effects: content changes every frame
		}
	}
	if (fmt == 2)
	{
		clut = 0;
	}
	for (int i = 0; i < n; i++)
	{
		u0 = (uv[i][0] < u0) ? uv[i][0] : u0;
		v0 = (uv[i][1] < v0) ? uv[i][1] : v0;
		u1 = (uv[i][0] > u1) ? uv[i][0] : u1;
		v1 = (uv[i][1] > v1) ? uv[i][1] : v1;
	}
	key = ((u32)page | ((u32)fmt << 6) | ((u32)(u16)clut << 8)) + 1u;
	slot = (key * 2654435761u) & (REN_TP_SLOTS - 1);
	for (int probe = 0; probe < 32; probe++, slot = (slot + 1) & (REN_TP_SLOTS - 1))
	{
		if (s_tp.slots[slot].key == key || s_tp.slots[slot].key == 0)
		{
			e = &s_tp.slots[slot];
			break;
		}
	}
	if (e == NULL)
	{
		return 0; // table crowded: no replacement rather than a wrong one
	}
	if (e->key != key)
	{
		memset(e, 0, sizeof(*e));
		e->key = key;
		e->page = page;
		e->fmt = fmt;
		e->clut = clut;
		e->checkedFrame = s_tp.frame - REN_TP_RECHECK - 1;
	}
	if ((s_tp.frame - e->checkedFrame) > (unsigned)((s_tp.dumpDir[0] != '\0') ? 8 : REN_TP_RECHECK))
	{
		const u64 hash = Ren_Tp_Hash(page, fmt, clut);
		e->checkedFrame = s_tp.frame;
		if (hash == e->hash && e->dirty && s_tp.dumpDir[0] != '\0')
		{
			Ren_Tp_WriteEntry(e); // still the same content: safe to write now
		}
		if (hash != e->hash)
		{
			e->dirty = 0; // content replaced before it was written: those rectangles are dropped
			e->hash = hash;
			e->dumpRects = 0;
			Ren_Tp_FindImages(hash, &e->first, &e->count);
		}
	}
	if (s_tp.dumpDir[0] != '\0')
	{
		Ren_Tp_NoteRect(e, u0, v0, u1 + 1, v1 + 1);
	}
	for (int i = 0; i < e->count; i++)
	{
		struct RenTpImage *im = &s_tp.img[e->first + i];
		if (u0 >= im->x && v0 >= im->y && u1 < im->x + im->w && v1 < im->y + im->h)
		{
			if (Ren_Tp_Load(im) != 1)
			{
				return 0;
			}
			memcpy(map, im->map, sizeof(im->map));
			if (getenv("REN_TP_DEBUG") && e->dumpRects < 1000)
			{
				e->dumpRects += 1000; // log once per entry
				REN_LOG("texpack hit: page=%d fmt=%d clut=%04x uv=%d,%d-%d,%d -> %s frame=%d\n", page, fmt, clut, u0, v0, u1, v1, im->path, s_tp.frame);
			}
			return im->layer + 1;
		}
	}
	return 0;
}
