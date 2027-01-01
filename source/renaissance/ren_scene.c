// CTR Renaissance - HD scenery layer.
//
// Each track can have a rebuilt scenery: assets_hd/cenarios/lvlNN/cena.bin, made
// offline by tools/cenario/ around the exported track (REN_LEVEL_EXPORT). It is
// visual only: the track blocks the game drives on, collides with and counts laps
// on are untouched; the game still draws them (re-skinned by the PSX HD shader).
//
// Level space is +Y up (glTF props need no axis change).
// Composition: a marker queued right after the sky of each viewport draws the
// scenery with the game camera into a depth buffer shared with the rest of the
// frame. The PSX polygons that follow test against it (they carry their camera
// depth) without writing depth, so they keep their original painter order among
// themselves while scenery in front of them hides them. PSX polygons whose class
// the scenery replaces (old terrain, old cliffs) are discarded by the shader.
//
// cena.bin (little endian):
//   "RSC1", u32 meshCount, u32 instanceCount, u32 hiddenCount (original blocks the scenery replaces)
//   mesh: u32 vertCount, u32 indexCount, u32 flags (1 = two-sided, 2 = material mesh), vertices (pos3 nrm3 rgba8), u32 indices
//   material mesh (flags & 2): after flags, i32 mode (1 terrain splat triplanar, 2 planar uv, 3 the track's own
//     enlarged textures: cenarios/lvlNN/tiles/NNN_{b,n}, splat = tile, detail material, detail strength), i32 layer[4]
//     (index into REN_SCENE_MATERIALS, -1 none), float scale (texture repeats per level unit);
//     each vertex then also carries uv2 tan4 (floats) and u8 splat[4] (weight of each layer); rgba8 = tint
//   instance: char model[32] (GLB under assets_hd/cenarios/props/), float world[12] (row-major 3x4, level units)
//   hidden: u32 block index, hiddenCount times (only their vertices not shared with kept blocks are hidden)

#define REN_SCENE_MAX_MESH  64
#define REN_SCENE_MAX_INST  4096
#define REN_SCENE_MAX_PROPS 32
#define REN_SCENE_NEAR      8.0f
#define REN_SCENE_FAR       120000.0f
#define REN_SCENE_MAT_SIZE  1024

// own PBR materials (tools/cenario/gerar_materiais.py): cenarios/materiais/<name>_{base,normal,orm}.png
global_variable const char *const s_sceneMatNames[] = {"areia", "grama", "rocha", "madeira", "pedra", "neve"};
#define REN_SCENE_MATERIALS ((int)(sizeof(s_sceneMatNames) / sizeof(s_sceneMatNames[0])))
global_variable GLuint s_sceneMatTex[3]; // texture arrays: base (sRGB + height), normal, orm
global_variable int s_sceneMatState;     // 0 not tried, 1 loaded, -1 failed

// textures of the current track, enlarged (tools/cenario/ladrilhos.py): one array layer per tile
#define REN_SCENE_TILE_SIZE 512
#define REN_SCENE_TILE_MAX  250
global_variable GLuint s_sceneTileTex[2];
global_variable int s_sceneTileState; // 0 not tried, 1 loaded, -1 failed
global_variable size_t s_sceneTileBytes;

struct RenSceneMat
{
	int mode;
	int layer[4];
	float scale;
};

struct RenSceneProp
{
	char name[32];
	struct RenModel model;
	GLuint tex[REN_TEX_COUNT];
	RenMat4 primLocal[REN_MAX_PRIMS];
	int vertexColour; // .rpm: colour and material per vertex, no textures
	struct RenModel lod[2]; // <name>_lod1/_lod2.glb (same textures); loaded[] = 0 when absent
	RenMat4 lodLocal[2][REN_MAX_PRIMS];
	int state; // 0 not loaded, 1 ok, -1 failed
};

struct RenSceneInst
{
	int prop;
	RenMat4 world;
	RenVec3 center;
	float radius;
};

global_variable struct
{
	int level;      // loaded level (-1 none)
	int state;      // 0 nothing tried, 1 loaded, -1 no scenery for this level
	u32 replaceMask;
	struct RenModel meshes;
	struct RenSceneMat meshMat[REN_MAX_PRIMS];
	struct RenSceneProp props[REN_SCENE_MAX_PROPS];
	int propCount;
	struct RenSceneInst *inst;
	int instCount;
	int activeThisFrame; // scenery drawn in the current viewport: PSX depth test on
	GLuint shadowTex, shadowFbo, shadowProg;
	GLint shadowMvpU, shadowWorldU;
	RenMat4 shadowMat;
	int shadowReady;
} s_scene = {-1, 0};

u32 g_renSceneReplace; // PSX geometry classes the scenery replaces

internal void Ren_Scene_FreeTiles(void)
{
	if (s_sceneTileTex[0] != 0)
	{
		glDeleteTextures(2, s_sceneTileTex);
		s_sceneTileTex[0] = s_sceneTileTex[1] = 0;
		s_renGpuBytes -= s_sceneTileBytes;
	}
	s_sceneTileBytes = 0;
	s_sceneTileState = 0;
}

int Ren_World_Active(void);
internal void Ren_World_Unload(void);
internal int Ren_World_Load(int level);
internal void Ren_World_Draw(const struct RenItem *item);
extern float g_renDebugCam[7];

internal void Ren_Scene_Unload(void)
{
	Ren_World_Unload();
	if (g_renHiddenBlocks != NULL)
	{
		u8 *h = (u8 *)g_renHiddenBlocks;
		g_renHiddenBlocks = NULL;
		g_renHiddenCount = 0;
		free(h);
	}
	Ren_Model_Free(&s_scene.meshes);
	Ren_Scene_FreeTiles();
	Ren_Replaced_Clear();
	for (int i = 0; i < s_scene.propCount; i++)
	{
		if (s_scene.props[i].state == 1)
		{
			Ren_Model_Free(&s_scene.props[i].model);
			for (int l = 0; l < 2; l++)
			{
				if (s_scene.props[i].lod[l].loaded)
				{
					Ren_Model_Free(&s_scene.props[i].lod[l]);
				}
			}
			if (!s_scene.props[i].vertexColour)
			{
				Ren_Hd_FreeTextureSet(s_scene.props[i].tex);
			}
		}
	}
	free(s_scene.inst);
	s_scene.inst = NULL;
	s_scene.instCount = 0;
	s_scene.propCount = 0;
	s_scene.state = 0;
	s_scene.level = -1;
	s_scene.replaceMask = 0;
}

internal int Ren_Scene_PropIndex(const char *name)
{
	for (int i = 0; i < s_scene.propCount; i++)
	{
		if (strcmp(s_scene.props[i].name, name) == 0)
		{
			return i;
		}
	}
	if (s_scene.propCount >= REN_SCENE_MAX_PROPS)
	{
		return -1;
	}
	memset(&s_scene.props[s_scene.propCount], 0, sizeof(s_scene.props[0]));
	snprintf(s_scene.props[s_scene.propCount].name, sizeof(s_scene.props[0].name), "%s", name);
	return s_scene.propCount++;
}

internal void Ren_Scene_UploadMesh(struct RenModel *model, struct RenVertex *verts, int vc, u32 *idx, int ic, int twoSided)
{
	struct RenPrim *out;
	GLint previousVao = 0, previousVbo = 0;

	if (model->primCount >= REN_MAX_PRIMS || vc <= 0 || ic <= 0)
	{
		return;
	}
	out = &model->prims[model->primCount];
	memset(out, 0, sizeof(*out));
	out->bmin = RenV3(1e30f, 1e30f, 1e30f);
	out->bmax = RenV3(-1e30f, -1e30f, -1e30f);
	for (int i = 0; i < vc; i++)
	{
		const RenVec3 p = RenV3(verts[i].pos[0], verts[i].pos[1], verts[i].pos[2]);
		out->bmin = RenV3(fminf(out->bmin.x, p.x), fminf(out->bmin.y, p.y), fminf(out->bmin.z, p.z));
		out->bmax = RenV3(fmaxf(out->bmax.x, p.x), fmaxf(out->bmax.y, p.y), fmaxf(out->bmax.z, p.z));
		if (verts[i].weights[0] <= 0.0f)
		{
			verts[i].tan[0] = 1.0f;
			verts[i].tan[3] = 1.0f;
			verts[i].weights[0] = 1.0f;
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
	glBufferData(GL_ELEMENT_ARRAY_BUFFER, (GLsizeiptr)((size_t)ic * sizeof(u32)), idx, GL_STATIC_DRAW);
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
	out->twoSided = twoSided;
	model->primCount++;
	model->triCount += ic / 3;
	model->vertCount += vc;
	model->gpuBytes += (size_t)vc * sizeof(*verts) + (size_t)ic * sizeof(u32);
}

internal void Ren_Scene_ReadMeshes(FILE *f, u32 meshCount, struct RenModel *model, struct RenSceneMat *mats)
{
	for (u32 m = 0; m < meshCount; m++)
	{
		u32 vc, ic, flags;
		struct RenVertex *verts;
		u32 *idx;
		int ok = 1;
		if (fread(&vc, 4, 1, f) != 1 || fread(&ic, 4, 1, f) != 1 || fread(&flags, 4, 1, f) != 1 || vc > 4000000u || ic > 12000000u)
		{
			break;
		}
		struct RenSceneMat mat = {0, {-1, -1, -1, -1}, 0.0f};
		if ((flags & 2) && (fread(&mat.mode, 4, 1, f) != 1 || fread(mat.layer, 4, 4, f) != 4 || fread(&mat.scale, 4, 1, f) != 1))
		{
			break;
		}
		verts = (struct RenVertex *)calloc(vc ? vc : 1, sizeof(*verts));
		idx = (u32 *)malloc(sizeof(u32) * (ic ? ic : 1));
		for (u32 i = 0; i < vc && ok; i++)
		{
			float pn[6];
			u8 rgba[4];
			if (fread(pn, sizeof(float), 6, f) != 6 || fread(rgba, 1, 4, f) != 4)
			{
				ok = 0;
				break;
			}
			memcpy(verts[i].pos, pn, sizeof(float) * 3);
			memcpy(verts[i].nrm, pn + 3, sizeof(float) * 3);
			memcpy(verts[i].color, rgba, 4);
			if (flags & 2)
			{
				float ut[6];
				if (fread(ut, sizeof(float), 6, f) != 6 || fread(verts[i].joints, 1, 4, f) != 4)
				{
					ok = 0;
					break;
				}
				memcpy(verts[i].uv, ut, sizeof(float) * 2);
				memcpy(verts[i].tan, ut + 2, sizeof(float) * 4);
				verts[i].color[3] = 0; // tint only: the material comes from the layers
			}
		}
		if (mats != NULL && model->primCount < REN_MAX_PRIMS)
		{
			mats[model->primCount] = mat;
		}
		if (ok && fread(idx, sizeof(u32), ic, f) == ic)
		{
			Ren_Scene_UploadMesh(model, verts, (int)vc, idx, (int)ic, (flags & 1) != 0);
		}
		free(verts);
		free(idx);
		if (!ok)
		{
			break;
		}
	}
}

internal void Ren_Scene_LoadMaterials(void)
{
	local_persist const char *const suffix[3] = {"base", "normal", "orm"};
	GLfloat maxAniso = 1.0f;
	if (s_sceneMatState != 0)
	{
		return;
	}
	s_sceneMatState = -1;
	glGetFloatv(GL_MAX_TEXTURE_MAX_ANISOTROPY_EXT, &maxAniso);
	glGenTextures(3, s_sceneMatTex);
	for (int t = 0; t < 3; t++)
	{
		glActiveTexture(GL_TEXTURE0 + REN_TEX_UNIT0 + 4 + t);
		glBindTexture(GL_TEXTURE_2D_ARRAY, s_sceneMatTex[t]);
		glTexImage3D(GL_TEXTURE_2D_ARRAY, 0, (t == 0) ? GL_SRGB8_ALPHA8 : GL_RGBA8, REN_SCENE_MAT_SIZE, REN_SCENE_MAT_SIZE, REN_SCENE_MATERIALS, 0, GL_RGBA,
		             GL_UNSIGNED_BYTE, NULL);
		for (int l = 0; l < REN_SCENE_MATERIALS; l++)
		{
			char rel[160], path[700];
			int w = 0, h = 0, comp = 0;
			unsigned char *px;
			snprintf(rel, sizeof(rel), "cenarios/materiais/%s_%s.png", s_sceneMatNames[l], suffix[t]);
			Ren_Hd_AssetPath(path, sizeof(path), rel);
			px = stbi_load(path, &w, &h, &comp, 4);
			if (px == NULL || w != REN_SCENE_MAT_SIZE || h != REN_SCENE_MAT_SIZE)
			{
				REN_LOG("scenery: material %s missing or not %dx%d\n", path, REN_SCENE_MAT_SIZE, REN_SCENE_MAT_SIZE);
				if (px)
				{
					stbi_image_free(px);
				}
				continue;
			}
			glPixelStorei(GL_UNPACK_ALIGNMENT, 1);
			glTexSubImage3D(GL_TEXTURE_2D_ARRAY, 0, 0, 0, l, w, h, 1, GL_RGBA, GL_UNSIGNED_BYTE, px);
			glPixelStorei(GL_UNPACK_ALIGNMENT, 4);
			stbi_image_free(px);
		}
		glGenerateMipmap(GL_TEXTURE_2D_ARRAY);
		glTexParameteri(GL_TEXTURE_2D_ARRAY, GL_TEXTURE_MIN_FILTER, GL_LINEAR_MIPMAP_LINEAR);
		glTexParameteri(GL_TEXTURE_2D_ARRAY, GL_TEXTURE_MAG_FILTER, GL_LINEAR);
		glTexParameteri(GL_TEXTURE_2D_ARRAY, GL_TEXTURE_WRAP_S, GL_REPEAT);
		glTexParameteri(GL_TEXTURE_2D_ARRAY, GL_TEXTURE_WRAP_T, GL_REPEAT);
		glTexParameterf(GL_TEXTURE_2D_ARRAY, GL_TEXTURE_MAX_ANISOTROPY_EXT, maxAniso < 16.0f ? maxAniso : 16.0f);
		s_renGpuBytes += (size_t)REN_SCENE_MAT_SIZE * REN_SCENE_MAT_SIZE * 4u * (size_t)REN_SCENE_MATERIALS * 4u / 3u;
	}
	glBindTexture(GL_TEXTURE_2D_ARRAY, 0);
	glActiveTexture(GL_TEXTURE0);
	s_sceneMatState = 1;
	REN_LOG("scenery: %d material(s) loaded\n", REN_SCENE_MATERIALS);
}

internal unsigned char *Ren_Scene_TileImage(int level, int tile, int map)
{
	local_persist const char *const name[3] = {"b.jpg", "b.png", "n.jpg"};
	for (int k = (map == 0) ? 0 : 2; k < ((map == 0) ? 2 : 3); k++)
	{
		char rel[160], path[700];
		int w = 0, h = 0, comp = 0;
		unsigned char *px;
		snprintf(rel, sizeof(rel), "cenarios/lvl%02d/tiles/%03d_%s", level, tile, name[k]);
		Ren_Hd_AssetPath(path, sizeof(path), rel);
		if (!Ren_Hd_FileExists(path))
		{
			continue;
		}
		px = stbi_load(path, &w, &h, &comp, 4);
		if (px != NULL && w == REN_SCENE_TILE_SIZE && h == REN_SCENE_TILE_SIZE)
		{
			return px;
		}
		if (px != NULL)
		{
			stbi_image_free(px);
		}
	}
	return NULL;
}

internal void Ren_Scene_LoadTiles(int level)
{
	GLfloat maxAniso = 1.0f;
	int layers = 0, loaded = 0;
	if (s_sceneTileState != 0)
	{
		return;
	}
	s_sceneTileState = -1;
	for (int t = 0; t < REN_SCENE_TILE_MAX; t++)
	{
		char rel[160], path[700];
		snprintf(rel, sizeof(rel), "cenarios/lvl%02d/tiles/%03d_n.jpg", level, t);
		Ren_Hd_AssetPath(path, sizeof(path), rel);
		if (Ren_Hd_FileExists(path))
		{
			layers = t + 1;
		}
	}
	if (layers == 0)
	{
		return;
	}
	glGetFloatv(GL_MAX_TEXTURE_MAX_ANISOTROPY_EXT, &maxAniso);
	glGenTextures(2, s_sceneTileTex);
	for (int m = 0; m < 2; m++)
	{
		glActiveTexture(GL_TEXTURE0 + REN_TEX_UNIT0 + 7 + m);
		glBindTexture(GL_TEXTURE_2D_ARRAY, s_sceneTileTex[m]);
		glTexImage3D(GL_TEXTURE_2D_ARRAY, 0, (m == 0) ? GL_SRGB8_ALPHA8 : GL_RGBA8, REN_SCENE_TILE_SIZE, REN_SCENE_TILE_SIZE, layers, 0, GL_RGBA, GL_UNSIGNED_BYTE, NULL);
		glPixelStorei(GL_UNPACK_ALIGNMENT, 1);
		for (int t = 0; t < layers; t++)
		{
			unsigned char *px = Ren_Scene_TileImage(level, t, m);
			if (px != NULL)
			{
				glTexSubImage3D(GL_TEXTURE_2D_ARRAY, 0, 0, 0, t, REN_SCENE_TILE_SIZE, REN_SCENE_TILE_SIZE, 1, GL_RGBA, GL_UNSIGNED_BYTE, px);
				stbi_image_free(px);
				loaded++;
			}
		}
		glPixelStorei(GL_UNPACK_ALIGNMENT, 4);
		glGenerateMipmap(GL_TEXTURE_2D_ARRAY);
		glTexParameteri(GL_TEXTURE_2D_ARRAY, GL_TEXTURE_MIN_FILTER, GL_LINEAR_MIPMAP_LINEAR);
		glTexParameteri(GL_TEXTURE_2D_ARRAY, GL_TEXTURE_MAG_FILTER, GL_LINEAR);
		glTexParameteri(GL_TEXTURE_2D_ARRAY, GL_TEXTURE_WRAP_S, GL_CLAMP_TO_EDGE);
		glTexParameteri(GL_TEXTURE_2D_ARRAY, GL_TEXTURE_WRAP_T, GL_CLAMP_TO_EDGE);
		glTexParameterf(GL_TEXTURE_2D_ARRAY, GL_TEXTURE_MAX_ANISOTROPY_EXT, maxAniso < 16.0f ? maxAniso : 16.0f);
	}
	glActiveTexture(GL_TEXTURE0);
	s_sceneTileBytes = (size_t)REN_SCENE_TILE_SIZE * REN_SCENE_TILE_SIZE * 4u * (size_t)layers * 2u * 4u / 3u;
	s_renGpuBytes += s_sceneTileBytes;
	s_sceneTileState = 1;
	REN_LOG("scenery: %d track texture(s) loaded (%d layers)\n", loaded / 2, layers);
}

internal void Ren_Scene_Load(int level)
{
	char rel[128], path[700];
	FILE *f;
	char magic[4];
	u32 meshCount = 0, instCount = 0, mask = 0;

	Ren_Scene_Unload();
	s_scene.level = level;
	s_scene.state = -1;
	if (getenv("REN_NO_SCENE") != NULL)
	{
		return;
	}
	snprintf(rel, sizeof(rel), "cenarios/lvl%02d/cena.bin", level);
	Ren_Hd_AssetPath(path, sizeof(path), rel);
	f = fopen(path, "rb");
	if (f == NULL)
	{
		return;
	}
	if (fread(magic, 1, 4, f) != 4 || memcmp(magic, "RSC1", 4) != 0 || fread(&meshCount, 4, 1, f) != 1 || fread(&instCount, 4, 1, f) != 1 ||
	    fread(&mask, 4, 1, f) != 1 || meshCount > REN_SCENE_MAX_MESH || instCount > REN_SCENE_MAX_INST)
	{
		REN_LOG("scenery: bad file %s\n", path);
		fclose(f);
		return;
	}
	memset(&s_scene.meshes, 0, sizeof(s_scene.meshes));
	s_scene.meshes.nodeCount = 1;
	memset(s_scene.meshMat, 0, sizeof(s_scene.meshMat));
	Ren_Scene_ReadMeshes(f, meshCount, &s_scene.meshes, s_scene.meshMat);
	s_scene.inst = (struct RenSceneInst *)calloc(instCount ? instCount : 1, sizeof(struct RenSceneInst));
	for (u32 i = 0; i < instCount; i++)
	{
		char name[32];
		float w[12];
		struct RenSceneInst *in = &s_scene.inst[s_scene.instCount];
		if (fread(name, 1, 32, f) != 32 || fread(w, sizeof(float), 12, f) != 12)
		{
			break;
		}
		name[31] = '\0';
		in->prop = Ren_Scene_PropIndex(name);
		if (in->prop < 0)
		{
			continue;
		}
		in->world = RenM4Identity();
		for (int r = 0; r < 3; r++)
		{
			for (int c = 0; c < 4; c++)
			{
				in->world.m[c * 4 + r] = w[r * 4 + c];
			}
		}
		in->center = RenM4Pos(in->world);
		in->radius = 0.0f;
		s_scene.instCount++;
	}
	Ren_Replaced_Clear();
	if (mask > 0 && GAME_TRACKER != NULL && GAME_TRACKER->level1 != NULL && GAME_TRACKER->level1->ptr_mesh_info != NULL)
	{
		const struct mesh_info *mi = GAME_TRACKER->level1->ptr_mesh_info;
		u8 *hide = (u8 *)calloc((size_t)mi->numQuadBlock + 1, 1);
		u8 *keep = (u8 *)calloc((size_t)mi->numVertex + 1, 1);
		u32 hidden = 0;
		for (u32 i = 0; i < mask; i++)
		{
			u32 b;
			if (fread(&b, 4, 1, f) != 1)
			{
				break;
			}
			if (b < (u32)mi->numQuadBlock)
			{
				hide[b] = 1;
				hidden++;
			}
		}
		for (int b = 0; b < mi->numQuadBlock; b++)
		{
			if (!hide[b])
			{
				for (int k = 0; k < 9; k++)
				{
					const int vi = mi->ptrQuadBlockArray[b].index[k];
					if (vi >= 0 && vi < mi->numVertex)
					{
						keep[vi] = 1;
					}
				}
			}
		}
		for (int b = 0; b < mi->numQuadBlock; b++)
		{
			if (hide[b])
			{
				// the game subdivides near blocks: their midpoints are new positions, so they are
				// listed too (both roundings). A kept block always has its own centre vertex, so
				// none of its triangles can be made only of listed positions.
				local_persist const int sub[4][4] = {{0, 4, 5, 6}, {4, 1, 6, 7}, {5, 6, 2, 8}, {6, 7, 8, 3}};
				const struct QuadBlock *q = &mi->ptrQuadBlockArray[b];
				int ok = 1;
				for (int k = 0; k < 9; k++)
				{
					ok &= (q->index[k] >= 0 && q->index[k] < mi->numVertex);
				}
				if (!ok)
				{
					continue;
				}
				for (int k = 0; k < 9; k++)
				{
					const struct LevVertex *v = &mi->ptrVertexArray[q->index[k]];
					Ren_Replaced_Add(v->pos.x, v->pos.y, v->pos.z);
				}
				for (int sq = 0; sq < 4; sq++)
				{
					// two levels of (a + b) >> 1 midpoints, as DrawLevelOvr1P_BuildSubdivideMidpoint makes them
					int pt[64][3];
					int n = 0, lvl0;
					for (int k = 0; k < 4; k++)
					{
						const struct LevVertex *v = &mi->ptrVertexArray[q->index[sub[sq][k]]];
						pt[n][0] = v->pos.x;
						pt[n][1] = v->pos.y;
						pt[n][2] = v->pos.z;
						n++;
					}
					for (int pass = 0; pass < 2; pass++)
					{
						lvl0 = n;
						for (int i0 = 0; i0 < lvl0; i0++)
						{
							for (int i1 = i0 + 1; i1 < lvl0; i1++)
							{
								const int mx = (pt[i0][0] + pt[i1][0]) >> 1, my = (pt[i0][1] + pt[i1][1]) >> 1, mz = (pt[i0][2] + pt[i1][2]) >> 1;
								Ren_Replaced_Add(mx, my, mz);
								if (pass == 0 && n < 64)
								{
									pt[n][0] = mx;
									pt[n][1] = my;
									pt[n][2] = mz;
									n++;
								}
							}
						}
					}
				}
			}
		}
		(void)keep;
		REN_LOG("scenery: %u original block(s) hidden\n", hidden);
		g_renHiddenBlocks = hide; // kept until the scenery unloads
		g_renHiddenBase = mi->ptrQuadBlockArray;
		g_renHiddenCount = mi->numQuadBlock;
		g_renHiddenStride = (int)sizeof(struct QuadBlock);
		hide = NULL;
		free(hide);
		free(keep);
	}
	fclose(f);
	s_scene.replaceMask = mask;
	s_scene.meshes.loaded = 1;
	s_scene.state = 1;
	Ren_World_Load(level);
	REN_LOG("scenery: level %d, %d mesh(es) %d triangles, %d instance(s) of %d prop(s), replaces %08x\n", level, s_scene.meshes.primCount, s_scene.meshes.triCount,
	        s_scene.instCount, s_scene.propCount, mask);
}

// "RPM1", u32 meshCount, mesh chunks as in cena.bin (glTF axes: +Y up, centred on the origin)
internal int Ren_Scene_LoadRpm(struct RenModel *model, const char *path)
{
	char magic[4];
	u32 meshCount = 0;
	FILE *f = fopen(path, "rb");
	if (f == NULL)
	{
		return 0;
	}
	memset(model, 0, sizeof(*model));
	model->nodeCount = 1;
	if (fread(magic, 1, 4, f) == 4 && memcmp(magic, "RPM1", 4) == 0 && fread(&meshCount, 4, 1, f) == 1 && meshCount <= REN_MAX_PRIMS)
	{
		Ren_Scene_ReadMeshes(f, meshCount, model, NULL);
	}
	fclose(f);
	if (model->primCount == 0)
	{
		return 0;
	}
	model->bmin = RenV3(1e30f, 1e30f, 1e30f);
	model->bmax = RenV3(-1e30f, -1e30f, -1e30f);
	for (int i = 0; i < model->primCount; i++)
	{
		model->bmin = RenV3(fminf(model->bmin.x, model->prims[i].bmin.x), fminf(model->bmin.y, model->prims[i].bmin.y), fminf(model->bmin.z, model->prims[i].bmin.z));
		model->bmax = RenV3(fmaxf(model->bmax.x, model->prims[i].bmax.x), fmaxf(model->bmax.y, model->prims[i].bmax.y), fmaxf(model->bmax.z, model->prims[i].bmax.z));
	}
	model->loaded = 1;
	return 1;
}

// cenarios/props/<name>/textures/<name>_{basecolor,normal,orm}.{jpg,png}; missing maps use the defaults
internal void Ren_Scene_LoadPropTextures(struct RenSceneProp *p)
{
	local_persist const char *const suffix[REN_TEX_COUNT] = {"basecolor", "normal", "orm", "fx"};
	local_persist const char *const ext[REN_TEX_COUNT] = {"jpg", "png", "jpg", "jpg"};
	for (int t = 0; t < REN_TEX_COUNT; t++)
	{
		char rel[200], path[700];
		snprintf(rel, sizeof(rel), "cenarios/props/%s/textures/%s_%s.%s", p->name, p->name, suffix[t], ext[t]);
		Ren_Hd_AssetPath(path, sizeof(path), rel);
		p->tex[t] = Ren_Hd_FileExists(path) ? Ren_Texture_Load(path, t == REN_TEX_BASE) : 0;
		if (p->tex[t] == 0)
		{
			p->tex[t] = s_renDefaultTex[t];
		}
	}
}

internal struct RenSceneProp *Ren_Scene_Prop(int i)
{
	struct RenSceneProp *p = &s_scene.props[i];
	if (p->state == 0)
	{
		char rel[200], path[700];
		p->state = -1;
		snprintf(rel, sizeof(rel), "cenarios/props/%s.rpm", p->name);
		Ren_Hd_AssetPath(path, sizeof(path), rel);
		p->vertexColour = Ren_Scene_LoadRpm(&p->model, path);
		if (!p->vertexColour)
		{
			snprintf(rel, sizeof(rel), "cenarios/props/%s.glb", p->name);
			Ren_Hd_AssetPath(path, sizeof(path), rel);
		}
		if (p->vertexColour || Ren_Model_Load(&p->model, path))
		{
			if (p->vertexColour)
			{
				memcpy(p->tex, s_renDefaultTex, sizeof(p->tex));
			}
			else
			{
				Ren_Scene_LoadPropTextures(p);
				for (int l = 0; l < 2; l++)
				{
					snprintf(rel, sizeof(rel), "cenarios/props/%s_lod%d.glb", p->name, l + 1);
					Ren_Hd_AssetPath(path, sizeof(path), rel);
					if (Ren_Hd_FileExists(path) && Ren_Model_Load(&p->lod[l], path))
					{
						RenMat4 g[REN_MAX_NODES];
						Ren_Model_ComputeGlobals(&p->lod[l], p->lod[l].nodes, g);
						for (int k = 0; k < p->lod[l].primCount; k++)
						{
							p->lodLocal[l][k] = g[p->lod[l].prims[k].node];
						}
					}
				}
			}
			{
				RenMat4 globals[REN_MAX_NODES];
				Ren_Model_ComputeGlobals(&p->model, p->model.nodes, globals);
				for (int k = 0; k < p->model.primCount; k++)
				{
					p->primLocal[k] = globals[p->model.prims[k].node];
				}
			}
			p->state = 1;
			for (int k = 0; k < s_scene.instCount; k++)
			{
				if (s_scene.inst[k].prop == i)
				{
					const RenVec3 c = RenV3Scale(RenV3Add(p->model.bmin, p->model.bmax), 0.5f);
					const RenVec3 e = RenV3Scale(RenV3Sub(p->model.bmax, p->model.bmin), 0.5f);
					const float sc = RenV3Len(RenV3(s_scene.inst[k].world.m[0], s_scene.inst[k].world.m[1], s_scene.inst[k].world.m[2]));
					s_scene.inst[k].center = RenM4Point(s_scene.inst[k].world, c);
					s_scene.inst[k].radius = RenV3Len(e) * sc;
				}
			}
		}
		else
		{
			REN_LOG("scenery: prop %s missing\n", path);
		}
	}
	return p;
}

// Called at the start of every game frame (from Ren_Game_FrameBegin).
void Ren_Scene_FrameBegin(int level, int racing)
{
	if (!racing)
	{
		g_renSceneReplace = 0;
		return;
	}
	if (level != s_scene.level)
	{
		Ren_Scene_Load(level);
	}
	g_renSceneReplace = (s_scene.state == 1) ? s_scene.replaceMask : 0;
}

int Ren_Scene_Active(void)
{
	return Ren_HdActive() && s_scene.state == 1;
}

internal void Ren_Scene_Program(const float *view9, const float *cam, RenMat4 proj)
{
	const struct RenEnvLight env = Ren_EnvLight_ForLevel(s_scene.level);
	const RenVec3 up = RenV3(0, 1, 0); // level space: +Y up
	const RenVec3 sun = RenV3Norm(RenV3(env.sun[0], env.sun[1], env.sun[2]));
	const RenVec3 fill = RenV3Norm(RenV3(-env.sun[0], 0.45f, -env.sun[2]));
	glUseProgram(s_renPbrProg);
	glUniformMatrix3fv(s_renU.view, 1, GL_FALSE, view9);
	glUniform3fv(s_renU.camPos, 1, cam);
	glUniformMatrix4fv(s_renU.proj, 1, GL_FALSE, proj.m);
	glUniform3f(s_renU.keyDir, sun.x, sun.y, sun.z);
	glUniform3f(s_renU.keyColor, env.key[0] * 0.88f, env.key[1] * 0.88f, env.key[2] * 0.88f);
	glUniform3f(s_renU.fillDir, fill.x, fill.y, fill.z);
	glUniform3f(s_renU.fillColor, env.fill[0] * 0.72f, env.fill[1] * 0.72f, env.fill[2] * 0.72f);
	glUniform3f(s_renU.sky, env.sky[0] * 0.90f, env.sky[1] * 0.90f, env.sky[2] * 0.90f);
	glUniform3f(s_renU.ground, env.ground[0] * 0.92f, env.ground[1] * 0.92f, env.ground[2] * 0.92f);
	glUniform3f(s_renU.up, up.x, up.y, up.z);
	glUniform3f(s_renU.tint, 1.0f, 1.0f, 1.0f);
	glUniform3f(s_renU.emissive, 0.0f, 0.0f, 0.0f);
	glUniform1f(s_renU.exposure, 1.0f);
	glUniform1f(s_renU.aoFloor, 0.0f);
	glUniform1f(s_renU.toon, 0.0f);
	glUniform1f(s_renU.alpha, 1.0f);
	glUniform1f(s_renU.shadow, 0.0f);
	glUniform1f(s_renU.kart, 0.0f);
	glUniform1i(s_renU.skinned, 0);
	glUniform4f(s_renU.fogCol, g_renLook.fog[0], g_renLook.fog[1], g_renLook.fog[2], g_renLook.fog[3]);
	glUniform4f(s_renU.fogRange, g_renLook.fogStart, g_renLook.fogEnd, 0.65f, 0.00010f);

}

internal void Ren_Scene_EnsureShadow(void)
{
	GLint prevFbo = 0, prevTex = 0;
	if (s_scene.shadowProg != 0 && s_scene.shadowFbo != 0)
	{
		return;
	}
	s_scene.shadowProg = Ren_Hd_Compile(
	    "#version 330 core\nlayout(location=0) in vec3 aPos;\nuniform mat4 uLightVP;\nuniform mat4 uWorld;\nvoid main(){ gl_Position = uLightVP * uWorld * vec4(aPos, 1.0); }",
	    "#version 330 core\nvoid main(){}");
	if (s_scene.shadowProg == 0)
	{
		return;
	}
	s_scene.shadowMvpU = glGetUniformLocation(s_scene.shadowProg, "uLightVP");
	s_scene.shadowWorldU = glGetUniformLocation(s_scene.shadowProg, "uWorld");
	glGetIntegerv(GL_FRAMEBUFFER_BINDING, &prevFbo);
	glGetIntegerv(GL_TEXTURE_BINDING_2D, &prevTex);
	glGenTextures(1, &s_scene.shadowTex);
	glBindTexture(GL_TEXTURE_2D, s_scene.shadowTex);
	glTexImage2D(GL_TEXTURE_2D, 0, GL_DEPTH_COMPONENT24, 1024, 1024, 0, GL_DEPTH_COMPONENT, GL_UNSIGNED_INT, NULL);
	glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MIN_FILTER, GL_LINEAR);
	glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MAG_FILTER, GL_LINEAR);
	glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_S, GL_CLAMP_TO_EDGE);
	glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_T, GL_CLAMP_TO_EDGE);
	glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_COMPARE_MODE, GL_COMPARE_REF_TO_TEXTURE);
	glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_COMPARE_FUNC, GL_LEQUAL);
	glGenFramebuffers(1, &s_scene.shadowFbo);
	glBindFramebuffer(GL_FRAMEBUFFER, s_scene.shadowFbo);
	glFramebufferTexture2D(GL_FRAMEBUFFER, GL_DEPTH_ATTACHMENT, GL_TEXTURE_2D, s_scene.shadowTex, 0);
	glDrawBuffer(GL_NONE);
	glReadBuffer(GL_NONE);
	glBindFramebuffer(GL_FRAMEBUFFER, (GLuint)prevFbo);
	glBindTexture(GL_TEXTURE_2D, (GLuint)prevTex);
}

internal void Ren_Scene_RenderShadow(const float *view9, const float *cam)
{
	const struct RenEnvLight env = Ren_EnvLight_ForLevel(s_scene.level);
	const RenVec3 sun = RenV3Norm(RenV3(env.sun[0], env.sun[1], env.sun[2]));
	const RenVec3 fwd = RenV3(view9[2], view9[5], view9[8]);
	// Center ortho shadow box ahead of the camera; snap to texel grid to prevent edge shimmer.
	const float halfSize = 2600.0f, zRange = 4800.0f;
	const float texel = (2.0f * halfSize) / 1024.0f;
	RenVec3 center = RenV3Add(RenV3(cam[0], cam[1], cam[2]), RenV3Scale(fwd, 950.0f));
	const RenVec3 side = RenV3Norm(RenV3Cross(RenV3(0.0f, 1.0f, 0.0f), sun));
	const RenVec3 up = RenV3Cross(sun, side);
	float sx, sy, sz;
	RenMat4 m = RenM4Identity();
	GLint prevFbo = 0, prevVp[4] = {0}, prevSc[4] = {0};
	GLboolean prevScissor = glIsEnabled(GL_SCISSOR_TEST);

	s_scene.shadowReady = 0;
	if (!g_ren.hdShadows || !g_ren.shadows)
	{
		return;
	}
	Ren_Scene_EnsureShadow();
	if (s_scene.shadowFbo == 0 || s_scene.shadowProg == 0)
	{
		return;
	}
	sx = floorf(RenV3Dot(center, side) / texel) * texel;
	sy = floorf(RenV3Dot(center, up) / texel) * texel;
	sz = RenV3Dot(center, sun);
	center = RenV3Add(RenV3Add(RenV3Scale(side, sx), RenV3Scale(up, sy)), RenV3Scale(sun, sz));

	// Ortho light VP (column-major): maps world -> NDC [-1, 1]^3
	m.m[0] = side.x / halfSize;
	m.m[4] = side.y / halfSize;
	m.m[8] = side.z / halfSize;
	m.m[12] = -RenV3Dot(center, side) / halfSize;
	m.m[1] = up.x / halfSize;
	m.m[5] = up.y / halfSize;
	m.m[9] = up.z / halfSize;
	m.m[13] = -RenV3Dot(center, up) / halfSize;
	m.m[2] = -sun.x / zRange;
	m.m[6] = -sun.y / zRange;
	m.m[10] = -sun.z / zRange;
	m.m[14] = RenV3Dot(center, sun) / zRange;
	m.m[15] = 1.0f;
	s_scene.shadowMat = m;

	glGetIntegerv(GL_FRAMEBUFFER_BINDING, &prevFbo);
	glGetIntegerv(GL_VIEWPORT, prevVp);
	glGetIntegerv(GL_SCISSOR_BOX, prevSc);
	glBindFramebuffer(GL_FRAMEBUFFER, s_scene.shadowFbo);
	glViewport(0, 0, 1024, 1024);
	glDisable(GL_SCISSOR_TEST);
	glEnable(GL_DEPTH_TEST);
	glDepthFunc(GL_LEQUAL);
	glDepthMask(GL_TRUE);
	glColorMask(GL_FALSE, GL_FALSE, GL_FALSE, GL_FALSE);
	glClearDepth(1.0);
	glClear(GL_DEPTH_BUFFER_BIT);
	glEnable(GL_POLYGON_OFFSET_FILL);
	glPolygonOffset(2.5f, 4.0f);
	glEnable(GL_CULL_FACE);
	glCullFace(GL_BACK);
	glFrontFace(GL_CCW);

	glUseProgram(s_scene.shadowProg);
	glUniformMatrix4fv(s_scene.shadowMvpU, 1, GL_FALSE, m.m);
	{
		const RenMat4 ident = RenM4Identity();
		glUniformMatrix4fv(s_scene.shadowWorldU, 1, GL_FALSE, ident.m);
		for (int p = 0; p < s_scene.meshes.primCount; p++)
		{
			const struct RenPrim *pr = &s_scene.meshes.prims[p];
			if (pr->twoSided)
			{
				glDisable(GL_CULL_FACE);
			}
			glBindVertexArray(pr->vao);
			glDrawElements(GL_TRIANGLES, pr->indexCount, GL_UNSIGNED_INT, NULL);
			if (pr->twoSided)
			{
				glEnable(GL_CULL_FACE);
			}
		}
		for (int i = 0; i < s_scene.instCount; i++)
		{
			const struct RenSceneInst *in = &s_scene.inst[i];
			struct RenSceneProp *pr = Ren_Scene_Prop(in->prop);
			if (pr->state != 1 || RenV3Len(RenV3Sub(in->center, center)) > halfSize + in->radius + 600.0f)
			{
				continue;
			}
			const struct RenModel *mdl = pr->lod[0].loaded ? &pr->lod[0] : &pr->model;
			const RenMat4 *loc = pr->lod[0].loaded ? pr->lodLocal[0] : pr->primLocal;
			for (int p = 0; p < mdl->primCount; p++)
			{
				const RenMat4 w = RenM4Mul(in->world, loc[p]);
				glUniformMatrix4fv(s_scene.shadowWorldU, 1, GL_FALSE, w.m);
				glBindVertexArray(mdl->prims[p].vao);
				glDrawElements(GL_TRIANGLES, mdl->prims[p].indexCount, GL_UNSIGNED_INT, NULL);
			}
		}
	}
	glDisable(GL_POLYGON_OFFSET_FILL);
	glColorMask(GL_TRUE, GL_TRUE, GL_TRUE, GL_TRUE);
	glBindFramebuffer(GL_FRAMEBUFFER, (GLuint)prevFbo);
	glViewport(prevVp[0], prevVp[1], prevVp[2], prevVp[3]);
	if (prevScissor)
	{
		glEnable(GL_SCISSOR_TEST);
		glScissor(prevSc[0], prevSc[1], prevSc[2], prevSc[3]);
	}
	s_scene.shadowReady = 1;
}

internal int Ren_Scene_ShadowActive(void)
{
	return s_scene.activeThisFrame && s_scene.shadowReady && !Ren_World_Active();
}

internal void Ren_Scene_BindShadow(int enable)
{
	if (enable && s_scene.shadowReady && s_scene.shadowTex != 0)
	{
		glActiveTexture(GL_TEXTURE0 + REN_TEX_UNIT0 + 9);
		glBindTexture(GL_TEXTURE_2D, s_scene.shadowTex);
		glActiveTexture(GL_TEXTURE0);
		glUniformMatrix4fv(s_renU.sceneShadowMat, 1, GL_FALSE, s_scene.shadowMat.m);
		glUniform1i(s_renU.sceneShadowOn, 1);
	}
	else
	{
		glUniform1i(s_renU.sceneShadowOn, 0);
	}
}

// Draws the scenery for one viewport; leaves its depth in the depth buffer.
internal void Ren_Scene_Draw(const struct RenItem *item)
{
	float view9[9], cam[3];
	RenMat4 proj, ident = RenM4Identity();

	if (Ren_World_Active())
	{
		Ren_World_Draw(item);
		return;
	}
	Ren_Hd_ViewOf(item, view9, cam);
	proj = Ren_Hd_Projection(item, REN_SCENE_NEAR, REN_SCENE_FAR);
	Ren_Scene_RenderShadow(view9, cam);

	Ren_Scene_Program(view9, cam, proj);
	Ren_Scene_BindShadow(1);
	glEnable(GL_DEPTH_TEST);
	glDepthFunc(GL_LEQUAL);
	glDepthMask(GL_TRUE);
	glClearDepth(1.0);
	glClear(GL_DEPTH_BUFFER_BIT);
	glDisable(GL_BLEND);
	glEnable(GL_CULL_FACE);
	glCullFace(GL_BACK);
	// level space is +Y up like glTF; the game's view matrix flips to the PSX screen
	glFrontFace(GL_CCW);

	Ren_Hd_BindTextures(s_renDefaultTex);
	for (int p = 0; p < s_scene.meshes.primCount; p++)
	{
		const struct RenSceneMat *m = &s_scene.meshMat[p];
		if (m->mode > 0 && getenv("REN_SCENE_NOMAT") != NULL)
		{
			continue; // debug: the rebuilt surfaces off (the original blocks stay hidden)
		}
		if (m->mode > 0)
		{
			Ren_Scene_LoadMaterials();
			for (int t = 0; t < 3; t++)
			{
				glActiveTexture(GL_TEXTURE0 + REN_TEX_UNIT0 + 4 + t);
				glBindTexture(GL_TEXTURE_2D_ARRAY, s_sceneMatTex[t]);
			}
			if (m->mode == 3)
			{
				Ren_Scene_LoadTiles(s_scene.level);
				for (int t = 0; t < 2; t++)
				{
					glActiveTexture(GL_TEXTURE0 + REN_TEX_UNIT0 + 7 + t);
					glBindTexture(GL_TEXTURE_2D_ARRAY, s_sceneTileTex[t]);
				}
			}
			glActiveTexture(GL_TEXTURE0);
			glUniform1i(s_renU.mat, m->mode);
			glUniform1f(glGetUniformLocation(s_renPbrProg, "uTime"), g_renEnvTime);
			glUniform4i(s_renU.mLayer, m->layer[0], m->layer[1], m->layer[2], m->layer[3]);
			glUniform1f(s_renU.mScale, m->scale);
			{
				// sand (0), grass (1) and snow (5) are loose; the first rock (2) or stone (4) channel takes the steep part
				float soft[4];
				int rockCh = -1;
				for (int k = 0; k < 4; k++)
				{
					soft[k] = (m->layer[k] == 0 || m->layer[k] == 1 || m->layer[k] == 5) ? 1.0f : 0.0f;
					if (rockCh < 0 && (m->layer[k] == 2 || m->layer[k] == 4))
					{
						rockCh = k;
					}
				}
				glUniform4f(glGetUniformLocation(s_renPbrProg, "uMSoft"), soft[0], soft[1], soft[2], soft[3]);
				glUniform1i(glGetUniformLocation(s_renPbrProg, "uMRockCh"), rockCh);
			}
			glVertexAttrib4f(6, 1.0f, 1.0f, 1.0f, 0.0f);
		}
		Ren_Hd_DrawPrim(&s_scene.meshes.prims[p], ident);
		if (m->mode > 0)
		{
			glUniform1i(s_renU.mat, 0);
		}
	}
	glVertexAttrib4f(6, 1.0f, 1.0f, 1.0f, 0.0f);
	for (int i = 0; i < s_scene.instCount; i++)
	{
		const struct RenSceneInst *in = &s_scene.inst[i];
		struct RenSceneProp *pr = Ren_Scene_Prop(in->prop);
		RenVec3 rel;
		float dz;
		if (pr->state != 1)
		{
			continue;
		}
		// cull: outside the view cone (with the bounding sphere) or beyond the far plane
		rel = RenV3Sub(in->center, RenV3(cam[0], cam[1], cam[2]));
		dz = view9[2] * rel.x + view9[5] * rel.y + view9[8] * rel.z;
		if (dz + in->radius < 0.0f || dz - in->radius > REN_SCENE_FAR)
		{
			continue;
		}
		{
			const float dx = view9[0] * rel.x + view9[3] * rel.y + view9[6] * rel.z;
			const float dy = view9[1] * rel.x + view9[4] * rel.y + view9[7] * rel.z;
			const float halfW = (float)item->rectW * 0.5f / fmaxf(item->projH, 1.0f) * 1.25f; // tan of the half angle, wide-screen margin
			const float halfH = (float)item->rectH * 0.5f / fmaxf(item->projH, 1.0f) * 1.25f;
			const float zc = fmaxf(dz, 1.0f);
			if (fabsf(dx) - in->radius * 1.5f > zc * halfW || fabsf(dy) - in->radius * 1.5f > zc * halfH)
			{
				continue;
			}
		}
		{
			// level of detail by projected size (PSX pixels at 240 lines)
			const float px = in->radius * item->projH / fmaxf(dz, 1.0f);
			const struct RenModel *mdl = &pr->model;
			const RenMat4 *loc = pr->primLocal;
			if (px < 18.0f && pr->lod[1].loaded)
			{
				mdl = &pr->lod[1];
				loc = pr->lodLocal[1];
			}
			else if (px < 70.0f && pr->lod[0].loaded)
			{
				mdl = &pr->lod[0];
				loc = pr->lodLocal[0];
			}
			Ren_Hd_BindTextures(pr->tex);
			for (int p = 0; p < mdl->primCount; p++)
			{
				Ren_Hd_DrawPrim(&mdl->prims[p], RenM4Mul(in->world, loc[p]));
			}
		}
	}
	glDisable(GL_CULL_FACE);
	glBindVertexArray(0);
	glUseProgram(0);
	// the PSX polygons that follow test against this depth (see NativeRenderer)
	glDepthMask(GL_FALSE);
	NativeRenderer_SetSceneDepth((float)REN_SCENE_NEAR, (float)REN_SCENE_FAR, 1);
}

int Ren_Scene_DepthShared(void)
{
	return NativeRenderer_SceneDepthOn();
}

// Queues the scenery of one viewport at `otSlot` (right after the sky).
void Ren_Scene_QueueViewport(void *pushBuffer, void *otSlot)
{
	const struct PushBuffer *pb = (const struct PushBuffer *)pushBuffer;
	struct RenItem *item;
	u32 *packet;
	int index;

	if (!Ren_Scene_Active() || pb == NULL || otSlot == NULL)
	{
		return;
	}
	item = Ren_Hd_AllocItem(&index);
	memset(item, 0, sizeof(*item));
	item->step = Ren_Mid_Step();
	item->link = (u32)pb;
	item->kind = REN_SCENE_VIEW;
	for (int row = 0; row < 3; row++)
	{
		for (int col = 0; col < 3; col++)
		{
			item->view[row][col] = (float)pb->matrix_ViewProj.m[row][col] / 4096.0f;
		}
	}
	item->camPos[0] = (float)pb->pos.x;
	item->camPos[1] = (float)pb->pos.y;
	item->camPos[2] = (float)pb->pos.z;
	if (g_renDebugCam[6] != 0.0f)
	{
		// script camera: same row lengths as the game's matrix (they carry the aspect)
		const RenVec3 c = RenV3(g_renDebugCam[0], g_renDebugCam[1], g_renDebugCam[2]);
		const RenVec3 fw = RenV3Norm(RenV3Sub(RenV3(g_renDebugCam[3], g_renDebugCam[4], g_renDebugCam[5]), c));
		RenVec3 rt = RenV3Norm(RenV3Cross(fw, RenV3(0, 1, 0)));
		const RenVec3 dn = RenV3Cross(fw, rt);
		const RenVec3 g0 = RenV3(item->view[0][0], item->view[0][1], item->view[0][2]), g1 = RenV3(item->view[1][0], item->view[1][1], item->view[1][2]);
		const RenVec3 g2 = RenV3(item->view[2][0], item->view[2][1], item->view[2][2]);
		const float l0 = RenV3Len(g0), l1 = RenV3Len(g1);
		if (RenV3Dot(RenV3Cross(g0, g1), g2) < 0.0f)
		{
			rt = RenV3Scale(rt, -1.0f);
		}
		item->view[0][0] = rt.x * l0, item->view[0][1] = rt.y * l0, item->view[0][2] = rt.z * l0;
		item->view[1][0] = dn.x * l1, item->view[1][1] = dn.y * l1, item->view[1][2] = dn.z * l1;
		item->view[2][0] = fw.x, item->view[2][1] = fw.y, item->view[2][2] = fw.z;
		item->camPos[0] = c.x, item->camPos[1] = c.y, item->camPos[2] = c.z;
	}
	item->projH = (float)pb->distanceToScreen_PREV;
	item->rectW = pb->rect.w;
	item->rectH = pb->rect.h;
	Ren_Mid_NoteCamera(pb, item, pb->rect.x, pb->rect.y);
	if (getenv("REN_CAMLOG") != NULL)
	{
		REN_LOG("camlog t=%.3f H=%.1f rect=%d,%d pos=%.0f,%.0f,%.0f v=%.4f,%.4f,%.4f,%.4f,%.4f,%.4f,%.4f,%.4f,%.4f\n", g_renEnvTime, item->projH, item->rectW, item->rectH, item->camPos[0],
		        item->camPos[1], item->camPos[2], item->view[0][0], item->view[0][1], item->view[0][2], item->view[1][0], item->view[1][1], item->view[1][2], item->view[2][0],
		        item->view[2][1], item->view[2][2]);
	}
	packet = Ren_Hd_MarkerPacket(index);
	packet[1] = 0xB3000000u | ((u32)index & 0xFFFFFFu);
	packet[2] = 0;
	setlen(packet, 2);
	addPrim((u32 *)otSlot, packet);
}

// ------------------------------------------------------------------ prop actors
// Game instances drawn with an original HD model (renaissance/ren_game.c, s_renPropRules).
#define REN_ACTOR_PROP_MAX 8
global_variable struct RenSceneProp s_renActorProps[REN_ACTOR_PROP_MAX];
global_variable int s_renActorPropCount;

int Ren_Scene_ActorProp(const char *name)
{
	for (int i = 0; i < s_renActorPropCount; i++)
	{
		if (strcmp(s_renActorProps[i].name, name) == 0)
		{
			return (s_renActorProps[i].state == 1) ? i : -1;
		}
	}
	if (s_renActorPropCount >= REN_ACTOR_PROP_MAX)
	{
		return -1;
	}
	{
		struct RenSceneProp *p = &s_renActorProps[s_renActorPropCount++];
		char rel[200], path[700];
		memset(p, 0, sizeof(*p));
		snprintf(p->name, sizeof(p->name), "%s", name);
		p->state = -1;
		snprintf(rel, sizeof(rel), "cenarios/props/%s.rpm", name);
		Ren_Hd_AssetPath(path, sizeof(path), rel);
		if (Ren_Scene_LoadRpm(&p->model, path))
		{
			p->vertexColour = 1;
			memcpy(p->tex, s_renDefaultTex, sizeof(p->tex));
			for (int k = 0; k < p->model.primCount; k++)
			{
				p->primLocal[k] = RenM4Identity();
			}
			p->state = 1;
			REN_LOG("prop actor '%s': %d triangles\n", name, p->model.triCount);
			return s_renActorPropCount - 1;
		}
		REN_LOG("prop actor '%s' missing (%s): classic model kept\n", name, path);
	}
	return -1;
}

internal void Ren_Scene_DrawPropActor(const struct RenItem *item)
{
	const struct RenSceneProp *p;
	float view9[9], cam[3];
	RenMat4 proj, world, fit;
	RenVec3 c, e;
	float cExt, mExt, s;
	const int shared = Ren_Scene_DepthShared();

	if (item->set < 0 || item->set >= s_renActorPropCount || s_renActorProps[item->set].state != 1)
	{
		return;
	}
	p = &s_renActorProps[item->set];
	// classic local box (PSX, +Y down) <- model box (+Y up): centre on centre, flip Y by a
	// half turn about X (keeps the winding), uniform scale by the largest extent
	c = RenV3Scale(RenV3Add(p->model.bmin, p->model.bmax), 0.5f);
	e = RenV3Sub(p->model.bmax, p->model.bmin);
	mExt = fmaxf(e.x, fmaxf(e.y, e.z));
	cExt = fmaxf(item->classicExtent[0], fmaxf(item->classicExtent[1], item->classicExtent[2]));
	s = (mExt > 1e-6f) ? cExt / mExt : 1.0f;
	fit = RenM4Identity();
	fit.m[0] = s;
	fit.m[5] = -s;
	fit.m[10] = -s;
	fit.m[12] = (item->classicMin[0] + item->classicMax[0]) * 0.5f - s * c.x;
	fit.m[13] = (item->classicMin[1] + item->classicMax[1]) * 0.5f + s * c.y;
	fit.m[14] = (item->classicMin[2] + item->classicMax[2]) * 0.5f + s * c.z;
	world = RenM4Mul(Ren_Hd_World(item), fit);
	if (getenv("REN_PROP_DEBUG"))
	{
		local_persist int n;
		if (n++ < 3)
		{
			const RenVec3 wp = RenM4Pos(world);
			REN_LOG("prop draw set=%d s=%.2f cmin=(%.0f,%.0f,%.0f) cmax=(%.0f,%.0f,%.0f) mb=(%.2f,%.2f,%.2f)-(%.2f,%.2f,%.2f) pos=(%.0f,%.0f,%.0f) cam=(%.0f,%.0f,%.0f) shared=%d\n", item->set, s,
			        item->classicMin[0], item->classicMin[1], item->classicMin[2], item->classicMax[0], item->classicMax[1], item->classicMax[2], p->model.bmin.x, p->model.bmin.y,
			        p->model.bmin.z, p->model.bmax.x, p->model.bmax.y, p->model.bmax.z, wp.x, wp.y, wp.z, item->camPos[0], item->camPos[1], item->camPos[2], shared);
		}
	}

	Ren_Hd_ViewOf(item, view9, cam);
	if (shared)
	{
		proj = Ren_Hd_Projection(item, REN_SCENE_NEAR, REN_SCENE_FAR);
	}
	else
	{
		const float zNear = fmaxf(item->viewDepth * 0.2f - 60.0f, 4.0f);
		const float zFar = fmaxf(item->viewDepth, 0.0f) * 2.0f + 1200.0f;
		proj = Ren_Hd_Projection(item, zNear, zFar);
	}
	Ren_Scene_Program(view9, cam, proj);
	glEnable(GL_DEPTH_TEST);
	glDepthFunc(GL_LEQUAL);
	glDepthMask(GL_TRUE);
	if (!shared)
	{
		glClearDepth(1.0);
		glClear(GL_DEPTH_BUFFER_BIT);
	}
	glDisable(GL_BLEND);
	glEnable(GL_CULL_FACE);
	glCullFace(GL_BACK);
	glFrontFace(GL_CCW);
	Ren_Hd_BindTextures(p->tex);
	for (int k = 0; k < p->model.primCount; k++)
	{
		Ren_Hd_DrawPrim(&p->model.prims[k], world);
	}
	glDisable(GL_CULL_FACE);
	glBindVertexArray(0);
	glUseProgram(0);
	if (shared)
	{
		glDepthMask(GL_FALSE);
	}
}
