// CTR Renaissance - HD actors that follow the animation of a classic model.
//
// The game animates its models per vertex. An actor file (assets_hd/atores/<model>.rcg, made by
// tools/atores/) holds an HD mesh with bones; each bone lists classic vertices and their place in
// a reference frame. Every drawn frame the classic vertices are decoded as the game would, each
// bone receives the rigid motion of its group and the mesh is skinned on the GPU. The instance,
// its animation and its timing stay the game's. A missing file keeps the classic model.

#define REN_CAGE_ACTORS 96
#define REN_CAGE_JOINTS 64
#define REN_CAGE_POSES 512 // crates and fruit: many instances in view, up to four views, two frames in flight

struct RenCageBind
{
	u32 vertex;
	float weight;
	float ref[3];
};

// RCG3 (tools/atores/boca.py): a bone that rides on another one and slides along it as the distance between two
// groups of classic vertices goes from d0 to d1 - the lips of the original drive the lips of the HD face.
#define REN_CAGE_GROUP 32
struct RenCageMover
{
	u32 joint, parent, count[2];
	float d0, d1, slide[3];
	u32 vertex[2][REN_CAGE_GROUP];
};

struct RenCageActor
{
	char name[MODEL_NAME_BYTE_COUNT + 1];
	int state; // 0 not loaded, 1 ready, -1 missing
	struct RenModel model;
	GLuint tex[REN_TEX_COUNT];
	int jointCount, cageVerts;
	int bindFirst[REN_CAGE_JOINTS + 1];
	struct RenCageBind *bind;
	float rough, metal;
	int maskIndices; // RCG2: first indices only hide what is behind them (parts of the classic model that stay)
	int hideCount;
	u8 *hide; // RCG2: classic triangles replaced, in stream order
	int moverCount;
	struct RenCageMover *mover; // RCG3: mouths
	int tawnaArms;              // podium girls (tawna1..4): procedural arm animation instead of twisted classic arms
	RenVec3 armHinge[6];        // reference-frame hinges: S_R, E_R, W_R, S_L, E_L, W_L
	RenVec3 handCenterL;        // reference-frame left hand grip on the umbrella shaft
};

struct RenCagePose
{
	int actor;
	unsigned frame;
	RenMat4 joint[REN_CAGE_JOINTS];
};

global_variable struct RenCageActor s_cageActor[REN_CAGE_ACTORS];
global_variable int s_cageActorCount;
global_variable struct RenCagePose s_cagePose[REN_CAGE_POSES];
global_variable int s_cagePoseNext;
global_variable struct
{
	char file[32];
	GLuint tex;
} s_cageTexture[REN_CAGE_ACTORS];

internal int Ren_Cage_Load(struct RenCageActor *a)
{
	char rel[96], path[1024], magic[4], texture[32];
	u32 head[4];
	float mat[2];
	struct RenVertex *verts = NULL;
	u32 *idx = NULL;
	int ok = 0, binds = 0;
	FILE *f;

	snprintf(rel, sizeof(rel), "atores/%s.rcg", a->name);
	Ren_Hd_AssetPath(path, sizeof(path), rel);
	f = fopen(path, "rb");
	if (f == NULL)
	{
		return 0;
	}
	if (fread(magic, 1, 4, f) == 4 && (memcmp(magic, "RCG1", 4) == 0 || memcmp(magic, "RCG2", 4) == 0 || memcmp(magic, "RCG3", 4) == 0) && fread(texture, 1, 32, f) == 32 && fread(head, 4, 4, f) == 4 && fread(mat, 4, 2, f) == 2 &&
	    head[0] > 0 && head[0] < 1000000u && head[1] > 0 && head[1] < 6000000u && head[2] > 0 && head[2] <= REN_CAGE_JOINTS && head[3] <= REN_CAGE_MAX)
	{
		verts = (struct RenVertex *)calloc(head[0], sizeof(*verts));
		idx = (u32 *)malloc((size_t)head[1] * sizeof(u32));
		ok = verts != NULL && idx != NULL;
		for (u32 i = 0; i < head[0] && ok; i++)
		{
			ok = fread(verts[i].pos, 4, 3, f) == 3 && fread(verts[i].nrm, 4, 3, f) == 3 && fread(verts[i].uv, 4, 2, f) == 2 && fread(verts[i].joints, 1, 4, f) == 4 &&
			     fread(verts[i].weights, 4, 4, f) == 4;
			for (int k = 0; k < 4 && ok; k++)
			{
				ok = verts[i].joints[k] < head[2];
			}
		}
		ok = ok && fread(idx, 4, head[1], f) == head[1];
		for (u32 i = 0; i < head[1] && ok; i++)
		{
			ok = idx[i] < head[0];
		}
		for (u32 j = 0; j < head[2] && ok; j++)
		{
			u32 n = 0;
			ok = fread(&n, 4, 1, f) == 1 && n <= REN_CAGE_MAX;
			a->bindFirst[j] = binds;
			if (ok && n > 0)
			{
				struct RenCageBind *grown = (struct RenCageBind *)realloc(a->bind, (size_t)(binds + (int)n) * sizeof(*a->bind));
				ok = grown != NULL;
				if (ok)
				{
					a->bind = grown;
					ok = fread(a->bind + binds, sizeof(*a->bind), n, f) == n;
					for (u32 k = 0; k < n && ok; k++)
					{
						ok = a->bind[binds + (int)k].vertex < head[3];
					}
					binds += (int)n;
				}
			}
			a->bindFirst[j + 1] = binds;
		}
		if (ok && magic[3] == '2')
		{
			u32 more[2] = {0, 0};
			ok = fread(more, 4, 2, f) == 2 && more[0] <= head[1] && more[1] > 0 && more[1] < 8192u;
			a->hide = ok ? (u8 *)malloc(more[1]) : NULL;
			ok = ok && a->hide != NULL && fread(a->hide, 1, more[1], f) == more[1];
			a->maskIndices = ok ? (int)more[0] : 0;
			a->hideCount = ok ? (int)more[1] : 0;
		}
		if (ok && magic[3] == '3')
		{
			u32 count = 0;
			ok = fread(&count, 4, 1, f) == 1 && count > 0 && count <= 16;
			a->mover = ok ? (struct RenCageMover *)calloc(count, sizeof(*a->mover)) : NULL;
			ok = ok && a->mover != NULL;
			for (u32 i = 0; i < count && ok; i++)
			{
				struct RenCageMover *m = &a->mover[i];
				ok = fread(m, 4, 9, f) == 9 && m->joint < head[2] && m->parent < m->joint && m->d0 != m->d1;
				for (int g = 0; g < 2 && ok; g++)
				{
					ok = m->count[g] > 0 && m->count[g] <= REN_CAGE_GROUP && fread(m->vertex[g], 4, m->count[g], f) == m->count[g];
					for (u32 k = 0; ok && k < m->count[g]; k++)
					{
						ok = m->vertex[g][k] < head[3];
					}
				}
			}
			a->moverCount = ok ? (int)count : 0;
		}
	}
	fclose(f);
	if (ok)
	{
		int slot = -1;
		a->jointCount = (int)head[2];
		a->cageVerts = (int)head[3];
		if (strncmp(a->name, "tawna", 5) == 0 && head[2] >= 16)
		{
			static const u8 pairs[6][2] = {{1, 3}, {3, 4}, {4, 5}, {1, 9}, {9, 10}, {10, 11}};
			RenVec3 sum[6] = {{0}};
			int cnt[6] = {0};
			RenVec3 handSum = RenV3(0.0f, 0.0f, 0.0f);
			int handCnt = 0;
			for (u32 i = 0; i < head[0]; i++)
			{
				float wj[16] = {0};
				for (int k = 0; k < 4; k++)
				{
					if (verts[i].joints[k] < 16)
					{
						wj[verts[i].joints[k]] += verts[i].weights[k];
					}
				}
				const RenVec3 pt = RenV3(verts[i].pos[0], verts[i].pos[1], verts[i].pos[2]);
				for (int h = 0; h < 6; h++)
				{
					if (wj[pairs[h][0]] > 0.15f && wj[pairs[h][1]] > 0.15f)
					{
						sum[h] = RenV3Add(sum[h], pt);
						cnt[h]++;
					}
				}
				if (wj[11] > 0.5f)
				{
					handSum = RenV3Add(handSum, pt);
					handCnt++;
				}
			}
			int allOk = (handCnt > 0);
			for (int h = 0; h < 6; h++)
			{
				if (cnt[h] > 0)
				{
					a->armHinge[h] = RenV3Scale(sum[h], 1.0f / (float)cnt[h]);
				}
				else
				{
					allOk = 0;
				}
			}
			if (allOk)
			{
				a->handCenterL = RenV3Scale(handSum, 1.0f / (float)handCnt);
				a->tawnaArms = 1;
			}
		}
		a->model.nodeCount = 1;
		Ren_Model_ComputeTangents(verts, (int)head[0], idx, (int)head[1]);
		Ren_Scene_UploadMesh(&a->model, verts, (int)head[0], idx, (int)head[1], 0);
		ok = a->model.primCount == 1;
		a->model.prims[0].skinned = 1;
		memcpy(a->tex, s_renDefaultTex, sizeof(a->tex));
		texture[31] = '\0';
		if (texture[0] == '@') // textures of an HD character
		{
			ok = ok && Ren_Hd_LoadTextureSet(a->tex, texture + 1);
		}
		for (int i = 0; i < REN_CAGE_ACTORS && slot < 0 && texture[0] != '@'; i++)
		{
			if (strcmp(s_cageTexture[i].file, texture) == 0 || s_cageTexture[i].file[0] == '\0')
			{
				slot = i;
			}
		}
		if (slot >= 0 && s_cageTexture[slot].file[0] == '\0')
		{
			snprintf(s_cageTexture[slot].file, sizeof(s_cageTexture[slot].file), "%s", texture);
			snprintf(rel, sizeof(rel), "atores/%s", texture);
			Ren_Hd_AssetPath(path, sizeof(path), rel);
			s_cageTexture[slot].tex = Ren_Hd_FileExists(path) ? Ren_Texture_Load(path, 1) : 0;
		}
		if (slot >= 0 && s_cageTexture[slot].tex != 0)
		{
			a->tex[REN_TEX_BASE] = s_cageTexture[slot].tex;
		}
		if (texture[0] != '@')
		{
			const u8 orm[4] = {255, (u8)(mat[0] * 255.0f), (u8)(mat[1] * 255.0f), 255};
			GLuint t = 0;
			glGenTextures(1, &t);
			glActiveTexture(GL_TEXTURE0 + REN_TEX_UNIT0);
			glBindTexture(GL_TEXTURE_2D, t);
			glTexImage2D(GL_TEXTURE_2D, 0, GL_RGBA8, 1, 1, 0, GL_RGBA, GL_UNSIGNED_BYTE, orm);
			glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MIN_FILTER, GL_NEAREST);
			glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MAG_FILTER, GL_NEAREST);
			glBindTexture(GL_TEXTURE_2D, 0);
			glActiveTexture(GL_TEXTURE0);
			a->tex[REN_TEX_ORM] = t;
		}
		REN_LOG("cage actor '%s': %d triangles, %d bones, %d classic vertices\n", a->name, a->model.triCount, a->jointCount, a->cageVerts);
	}
	free(verts);
	free(idx);
	return ok;
}

int Ren_Cage_Find(const struct Model *model)
{
	char name[MODEL_NAME_BYTE_COUNT + 1];
	int i;
	for (i = 0; i < MODEL_NAME_BYTE_COUNT && model->name[i] != '\0'; i++)
	{
		const unsigned char c = (unsigned char)model->name[i];
		if (!isalnum(c) && c != '_')
		{
			return -1;
		}
		name[i] = (char)tolower(c);
	}
	name[i] = '\0';
	if (strcmp(name, "scan") == 0) // Adventure save machine: each area may have its own set piece beside it (scan_28.rcg)
	{
		char rel[96], path[1024], local[MODEL_NAME_BYTE_COUNT + 1];
		snprintf(local, sizeof(local), "scan_%d", (int)GAME_TRACKER->levelID);
		snprintf(rel, sizeof(rel), "atores/%s.rcg", local);
		Ren_Hd_AssetPath(path, sizeof(path), rel);
		if (Ren_Hd_FileExists(path))
		{
			strcpy(name, local);
		}
	}
	for (i = 0; i < s_cageActorCount; i++)
	{
		if (strcmp(s_cageActor[i].name, name) == 0)
		{
			return (s_cageActor[i].state == 1) ? i : -1;
		}
	}
	{
		// only the few models that have a file take a slot
		char rel[96], path[1024];
		snprintf(rel, sizeof(rel), "atores/%s.rcg", name);
		Ren_Hd_AssetPath(path, sizeof(path), rel);
		if (s_cageActorCount >= REN_CAGE_ACTORS || !Ren_Hd_FileExists(path))
		{
			return -1;
		}
	}
	strcpy(s_cageActor[s_cageActorCount].name, name);
	s_cageActor[s_cageActorCount].state = -1; // loaded at draw time, with the GL state saved
	s_cageActorCount++;
	{
		GLint vao = 0, vbo = 0, prog = 0, active = 0, bound = 0;
		glGetIntegerv(GL_VERTEX_ARRAY_BINDING, &vao);
		glGetIntegerv(GL_ARRAY_BUFFER_BINDING, &vbo);
		glGetIntegerv(GL_CURRENT_PROGRAM, &prog);
		glGetIntegerv(GL_ACTIVE_TEXTURE, &active);
		glGetIntegerv(GL_TEXTURE_BINDING_2D, &bound);
		s_cageActor[s_cageActorCount - 1].state = Ren_Cage_Load(&s_cageActor[s_cageActorCount - 1]) ? 1 : -1;
		glBindVertexArray((GLuint)vao);
		glBindBuffer(GL_ARRAY_BUFFER, (GLuint)vbo);
		glUseProgram((GLuint)prog);
		glActiveTexture((GLenum)active);
		glBindTexture(GL_TEXTURE_2D, (GLuint)bound);
	}
	return (s_cageActor[s_cageActorCount - 1].state == 1) ? s_cageActorCount - 1 : -1;
}

// Rigid motion (rotation + translation) that best takes the reference points of a bone to the current ones:
// largest eigenvector of Horn's quaternion matrix, by shifted power iteration from the identity.
internal RenMat4 Ren_Cage_Joint(const struct RenCageBind *b, int n, float (*v)[3])
{
	RenMat4 out = RenM4Identity();
	double a[3] = {0, 0, 0}, c[3] = {0, 0, 0}, w = 0.0, sizeRef = 0.0, sizeNow = 0.0, scale = 1.0, s[3][3] = {{0}}, m[4][4], q[4] = {1, 0, 0, 0}, shift = 0.0;
	if (n < 3)
	{
		return out;
	}
	for (int i = 0; i < n; i++)
	{
		w += b[i].weight;
		for (int k = 0; k < 3; k++)
		{
			a[k] += b[i].weight * b[i].ref[k];
			c[k] += b[i].weight * v[b[i].vertex][k];
		}
	}
	if (w <= 0.0)
	{
		return out;
	}
	for (int k = 0; k < 3; k++)
	{
		a[k] /= w;
		c[k] /= w;
	}
	for (int i = 0; i < n; i++)
	{
		for (int r = 0; r < 3; r++)
		{
			const double ar = b[i].ref[r] - a[r], cr = v[b[i].vertex][r] - c[r];
			sizeRef += b[i].weight * ar * ar;
			sizeNow += b[i].weight * cr * cr;
			for (int k = 0; k < 3; k++)
			{
				s[r][k] += b[i].weight * (b[i].ref[r] - a[r]) * (v[b[i].vertex][k] - c[k]);
			}
		}
	}
	// a part the original folds into a point (the armadillo's head inside the ball) goes away with it
	if (sizeRef > 1e-9 && sizeNow < 0.25 * sizeRef)
	{
		scale = 2.0 * sqrt(sizeNow / sizeRef);
	}
	m[0][0] = s[0][0] + s[1][1] + s[2][2];
	m[1][1] = s[0][0] - s[1][1] - s[2][2];
	m[2][2] = s[1][1] - s[0][0] - s[2][2];
	m[3][3] = s[2][2] - s[0][0] - s[1][1];
	m[0][1] = m[1][0] = s[1][2] - s[2][1];
	m[0][2] = m[2][0] = s[2][0] - s[0][2];
	m[0][3] = m[3][0] = s[0][1] - s[1][0];
	m[1][2] = m[2][1] = s[0][1] + s[1][0];
	m[1][3] = m[3][1] = s[2][0] + s[0][2];
	m[2][3] = m[3][2] = s[1][2] + s[2][1];
	for (int r = 0; r < 4; r++)
	{
		double row = 0.0;
		for (int k = 0; k < 4; k++)
		{
			row += fabs(m[r][k]);
		}
		shift = (row > shift) ? row : shift;
	}
	if (shift > 1e-9)
	{
		// squaring the shifted matrix converges for any rotation in a few steps
		double p[4][4];
		for (int r = 0; r < 4; r++)
		{
			for (int k = 0; k < 4; k++)
			{
				p[r][k] = (m[r][k] + ((r == k) ? shift : 0.0)) / (2.0 * shift);
			}
		}
		for (int it = 0; it < 14; it++)
		{
			double t[4][4], big = 0.0;
			for (int r = 0; r < 4; r++)
			{
				for (int k = 0; k < 4; k++)
				{
					t[r][k] = p[r][0] * p[0][k] + p[r][1] * p[1][k] + p[r][2] * p[2][k] + p[r][3] * p[3][k];
					big = (fabs(t[r][k]) > big) ? fabs(t[r][k]) : big;
				}
			}
			for (int r = 0; r < 4; r++)
			{
				for (int k = 0; k < 4; k++)
				{
					p[r][k] = t[r][k] / big;
				}
			}
		}
		{
			int best = 0;
			double len;
			for (int r = 1; r < 4; r++)
			{
				best = (p[r][r] > p[best][best]) ? r : best;
			}
			len = sqrt(p[0][best] * p[0][best] + p[1][best] * p[1][best] + p[2][best] * p[2][best] + p[3][best] * p[3][best]);
			for (int r = 0; r < 4; r++)
			{
				q[r] = p[r][best] / len;
			}
		}
	}
	{
		const double x = q[1], y = q[2], z = q[3], e = q[0];
		const double rot[3][3] = {{1 - 2 * (y * y + z * z), 2 * (x * y - z * e), 2 * (x * z + y * e)},
		                          {2 * (x * y + z * e), 1 - 2 * (x * x + z * z), 2 * (y * z - x * e)},
		                          {2 * (x * z - y * e), 2 * (y * z + x * e), 1 - 2 * (x * x + y * y)}};
		for (int r = 0; r < 3; r++)
		{
			for (int k = 0; k < 3; k++)
			{
				out.m[k * 4 + r] = (float)(rot[r][k] * scale);
			}
			out.m[12 + r] = (float)(c[r] - scale * (rot[r][0] * a[0] + rot[r][1] * a[1] + rot[r][2] * a[2]));
		}
	}
	return out;
}

// ------------------------------------------------------------------ race karts on a classic body
//
// assets_hd/atores/<model>.rck (tools/atores/pilotos_caixa.py): the HD kart and driver of the race stand in
// for a classic model with driver and kart in one mesh (opening, out of the crate). The kart follows
// the rigid motion of the classic chassis; the driver's head follows the classic head.
struct RenRider
{
	char name[MODEL_NAME_BYTE_COUNT + 1];
	int state; // 1 ready, -1 no file
	u32 head[4]; // HD set, classic vertices, chassis points, head points
	int boss;       // garage scenes of the bosses (tools/atores/chefes.py): 1 body with kart, 2 talking head
	float axles;    // boss body: distance between the axles, origin on the ground at their middle
	struct RenCageBind bind[2][256];
};
global_variable struct RenRider s_rider[24];
global_variable RenMat4 s_bossHead; // where the classic head looks (world), taken by the body
global_variable unsigned s_bossHeadFrame;
global_variable int s_riderCount;

int Ren_Rider_BossName(const char *name)
{
	static const char *const names[] = {"pinstipebody", "papubody", "roobody", "joebody", "pinstripehead", "pinstripeheadlo", "papuhead", "papuheadlose", "roohead", "rooheadlose", "joehead", "joeheadlose"};
	for (size_t i = 0; i < sizeof(names) / sizeof(names[0]); i++)
	{
		if (strncmp(name, names[i], MODEL_NAME_BYTE_COUNT) == 0)
		{
			return 1;
		}
	}
	return 0;
}

int Ren_Rider_Find(const struct Model *model)
{
	char name[MODEL_NAME_BYTE_COUNT + 1], rel[96], path[1024], magic[4];
	struct RenRider *r;
	FILE *f;
	int i;
	memcpy(name, model->name, MODEL_NAME_BYTE_COUNT);
	name[MODEL_NAME_BYTE_COUNT] = '\0';
	if (strncmp(name, "ndi_box_", 8) != 0 && !Ren_Rider_BossName(name))
	{
		return -1;
	}
	for (i = 0; i < s_riderCount; i++)
	{
		if (strcmp(s_rider[i].name, name) == 0)
		{
			return (s_rider[i].state == 1 && Ren_Hd_SetUsable((int)s_rider[i].head[0], REN_ACTOR_CRASH_KART)) ? i : -1;
		}
	}
	snprintf(rel, sizeof(rel), "atores/%s.rck", name);
	Ren_Hd_AssetPath(path, sizeof(path), rel);
	if (s_riderCount >= 24 || !Ren_Hd_FileExists(path) || (f = fopen(path, "rb")) == NULL)
	{
		return -1;
	}
	r = &s_rider[s_riderCount++];
	strcpy(r->name, name);
	r->state = -1;
	if (fread(magic, 1, 4, f) == 4 && memcmp(magic, "RCK", 3) == 0 && fread(r->head, 4, 4, f) == 4 && (magic[3] == '1' || fread(&r->axles, 4, 1, f) == 1) && r->head[0] < REN_SET_COUNT && r->head[1] <= REN_CAGE_MAX && r->head[2] >= 3 &&
	    r->head[2] <= 256 && r->head[3] >= 3 && r->head[3] <= 256)
	{
		int ok = 1;
		r->boss = (magic[3] == '1') ? 0 : (r->axles > 0.0f) ? 1 : 2;
		for (int g = 0; g < 2; g++)
		{
			ok = ok && fread(r->bind[g], sizeof(struct RenCageBind), r->head[2 + g], f) == r->head[2 + g];
			for (u32 k = 0; k < r->head[2 + g] && ok; k++)
			{
				ok = r->bind[g][k].vertex < r->head[1];
			}
		}
		r->state = ok ? 1 : -1;
	}
	fclose(f);
	REN_LOG("rider '%s': set %u, %s\n", r->name, r->head[0], (r->state == 1) ? "ready" : "invalid file");
	return (r->state == 1 && Ren_Hd_SetUsable((int)r->head[0], REN_ACTOR_CRASH_KART)) ? s_riderCount - 1 : -1;
}

int Ren_Rider_Set(int rider)
{
	return (int)s_rider[rider].head[0];
}

int Ren_Rider_IsHead(int rider)
{
	return s_rider[rider].boss == 2;
}

internal RenMat4 Ren_Rider_Turn(RenMat4 m) // rotation alone
{
	for (int c = 0; c < 3; c++)
	{
		const float len = fmaxf(RenV3Len(RenV3(m.m[c * 4], m.m[c * 4 + 1], m.m[c * 4 + 2])), 1e-6f);
		for (int k = 0; k < 3; k++)
		{
			m.m[c * 4 + k] /= len;
		}
		m.m[12 + c] = 0.0f;
	}
	return m;
}

// Puts the item on the classic chassis of the frame shown. 0 = keep the classic model.
int Ren_Rider_Pose(int rider, const struct InstDrawPerPlayer *idpp, struct RenItem *item)
{
	static float v[REN_CAGE_MAX][3], next[REN_CAGE_MAX][3];
	const struct RenRider *r = &s_rider[rider];
	const u32 *delta = (const u32 *)(size_t)idpp->ptrDeltaArray;
	const int n = Ren_Game_DecodeFrame(idpp->mh, idpp->ptrCurrFrame, delta, v, REN_CAGE_MAX, NULL, NULL, NULL);
	RenMat4 body, head, world, rel;
	if (n != (int)r->head[1])
	{
		return 0;
	}
	if (idpp->ptrNextFrame != NULL && Ren_Game_DecodeFrame(idpp->mh, idpp->ptrNextFrame, delta, next, REN_CAGE_MAX, NULL, NULL, NULL) == n)
	{
		for (int i = 0; i < n; i++)
		{
			for (int k = 0; k < 3; k++)
			{
				v[i][k] = 0.5f * (v[i][k] + next[i][k]);
			}
		}
	}
	body = Ren_Cage_Joint(r->bind[0], (int)r->head[2], v);
	head = Ren_Cage_Joint(r->bind[1], (int)r->head[3], v);
	world = RenM4Mul(Ren_Hd_World(item), body);
	if (r->boss == 2)
	{
		s_bossHead = Ren_Rider_Turn(world);
		s_bossHeadFrame = s_renGameFrame;
		return 1;
	}
	if (r->boss == 1)
	{
		// the race kart is 73.75 * fit between the axles, centred at fitZ (Ren_Hd_DrawActor)
		const float k = r->axles / (73.75f * s_renFitScale * Ren_Hd_SetScale(item->set));
		body = Ren_Rider_Turn(world);
		head = (s_renGameFrame - s_bossHeadFrame <= 2u) ? s_bossHead : body;
		world = RenM4Mul(world, RenM4Mul(RenM4Translate(RenV3(0.0f, -s_renFitY * k, -s_renFitZ * k)), RenM4Scale(RenV3(k, k, k))));
	}
	for (int row = 0; row < 3; row++)
	{
		for (int col = 0; col < 4; col++)
		{
			item->world[row][col] = world.m[col * 4 + row];
		}
	}
	rel = RenM4Mul(RenM4InverseAffine(body), head);
	item->riderPosed = 1;
	item->riderYaw = RenClamp(atan2f(rel.m[8], rel.m[10]), -1.2f, 1.2f);
	item->riderPitch = RenClamp(-asinf(RenClamp(rel.m[9], -1.0f, 1.0f)), -0.55f, 0.55f);
	if (r->boss == 1 && item->set == 11) // Komodo Joe's race.0 head pose has a +1.07 rad forward pitch baked in
	{
		item->riderPitch -= 1.05f;
	}
	item->riderRoll = (r->boss == 1) ? RenClamp(atan2f(rel.m[1], rel.m[5]), -0.6f, 0.6f) : 0.0f;
	return 1;
}

// Far away the game shows a simpler model with other vertices: the same moment of the same animation in the detailed one.
internal int Ren_Cage_NearFrame(const struct Model *model, const struct InstDrawPerPlayer *idpp, const struct ModelHeader **mh, const struct ModelFrame **frame, const u32 **delta)
{
	const struct ModelHeader *hi = (model != NULL) ? model->headers : NULL;
	const u8 *shown = (const u8 *)idpp->ptrCurrFrame;
	if (hi == NULL || hi == idpp->mh)
	{
		return 0;
	}
	*mh = hi;
	if (hi->ptrAnimations == NULL || hi->numAnimations == 0)
	{
		*frame = hi->ptrFrameData;
		*delta = (const u32 *)(size_t)hi->ptrDeltaArray;
		return *frame != NULL;
	}
	for (int n = 0; n < (int)hi->numAnimations; n++)
	{
		const struct ModelAnim *an = hi->ptrAnimations[n];
		const struct ModelAnim *low = (idpp->mh->ptrAnimations != NULL && n < (int)idpp->mh->numAnimations) ? idpp->mh->ptrAnimations[n] : NULL;
		const int lowFrames = (low == NULL) ? 0 : (low->numFrames & 0x8000) ? ((low->numFrames & 0x7fff) + 1) / 2 : low->numFrames;
		const int frames = (an == NULL) ? 0 : (an->numFrames & 0x8000) ? ((an->numFrames & 0x7fff) + 1) / 2 : an->numFrames;
		int at = 0;
		if (frames <= 0)
		{
			continue;
		}
		if (low != NULL)
		{
			const u8 *first = (const u8 *)(low + 1);
			if (low->frameSize <= 0 || shown < first || shown >= first + lowFrames * low->frameSize)
			{
				continue;
			}
			at = (int)((shown - first) / low->frameSize) % frames;
		}
		*frame = (const struct ModelFrame *)((const u8 *)(an + 1) + at * an->frameSize);
		*delta = an->ptrDeltaArray;
		return 1;
	}
	return 0;
}

// Classic instance whose triangles are partly replaced this frame.
global_variable const struct InstDrawPerPlayer *s_cageHideIdpp;
global_variable const struct RenCageActor *s_cageHideActor;
global_variable unsigned s_cageHideFrame;
global_variable int s_cageHideFirst; // the list goes on with the triangles of the simpler model shown far away

int Ren_Cage_TriangleHidden(const struct InstDrawPerPlayer *idpp, int tri)
{
	return idpp == s_cageHideIdpp && s_cageHideFrame == s_renGameFrame && Ren_HdActive() && tri + s_cageHideFirst < s_cageHideActor->hideCount && s_cageHideActor->hide[tri + s_cageHideFirst] != 0;
}

int Ren_Cage_KeepsClassic(int actor, const struct Model *model, const struct InstDrawPerPlayer *idpp)
{
	int first = 0;
	if (s_cageActor[actor].hideCount == 0)
	{
		return 0;
	}
	if (model != NULL && idpp->mh != model->headers)
	{
		static float v[REN_CAGE_MAX][3];
		static u16 tris[REN_CAGE_MAX * 12];
		static u32 colors[REN_CAGE_MAX * 12];
		const struct ModelHeader *hi = NULL;
		const struct ModelFrame *frame = NULL;
		const u32 *delta = NULL;
		if (Ren_Cage_NearFrame(model, idpp, &hi, &frame, &delta))
		{
			Ren_Game_DecodeFrame(hi, frame, delta, v, REN_CAGE_MAX, tris, colors, &first);
		}
		if (first >= s_cageActor[actor].hideCount) // nothing known about this model: the HD part alone
		{
			return 0;
		}
	}
	s_cageHideFirst = first;
	s_cageHideIdpp = idpp;
	s_cageHideActor = &s_cageActor[actor];
	s_cageHideFrame = s_renGameFrame;
	return 1;
}

// Pose of this instance for the frame being built. -1 = keep the classic model.
int Ren_Cage_Submit(int actor, const struct Model *model, const struct InstDrawPerPlayer *idpp)
{
	static float v[REN_CAGE_MAX][3], next[REN_CAGE_MAX][3];
	const struct RenCageActor *a = &s_cageActor[actor];
	const u32 *delta = (const u32 *)(size_t)idpp->ptrDeltaArray;
	const int slot = s_cagePoseNext;
	struct RenCagePose *p = &s_cagePose[slot];
	const struct ModelHeader *near = NULL;
	const struct ModelFrame *frame = NULL;
	int n = Ren_Game_DecodeFrame(idpp->mh, idpp->ptrCurrFrame, delta, v, REN_CAGE_MAX, NULL, NULL, NULL);
	if (n != a->cageVerts && Ren_Cage_NearFrame(model, idpp, &near, &frame, &delta))
	{
		n = Ren_Game_DecodeFrame(near, frame, delta, v, REN_CAGE_MAX, NULL, NULL, NULL);
	}
	if (n != a->cageVerts)
	{
		return -1;
	}
	if (near == NULL && idpp->ptrNextFrame != NULL && Ren_Game_DecodeFrame(idpp->mh, idpp->ptrNextFrame, delta, next, REN_CAGE_MAX, NULL, NULL, NULL) == n)
	{
		for (int i = 0; i < n; i++) // the game shows the halfway frame
		{
			for (int k = 0; k < 3; k++)
			{
				v[i][k] = 0.5f * (v[i][k] + next[i][k]);
			}
		}
	}
	s_cagePoseNext = (s_cagePoseNext + 1) % REN_CAGE_POSES;
	p->actor = actor;
	p->frame = s_renGameFrame;
	for (int j = 0; j < a->jointCount; j++)
	{
		p->joint[j] = Ren_Cage_Joint(a->bind + a->bindFirst[j], a->bindFirst[j + 1] - a->bindFirst[j], v);
	}
	for (int i = 0; i < a->moverCount; i++)
	{
		const struct RenCageMover *m = &a->mover[i];
		float c[2][3] = {{0}}, d, at;
		for (int g = 0; g < 2; g++)
		{
			for (u32 k = 0; k < m->count[g]; k++)
			{
				for (int e = 0; e < 3; e++)
				{
					c[g][e] += v[m->vertex[g][k]][e] / (float)m->count[g];
				}
			}
		}
		d = RenV3Len(RenV3(c[0][0] - c[1][0], c[0][1] - c[1][1], c[0][2] - c[1][2]));
		at = RenClamp((d - m->d0) / (m->d1 - m->d0), 0.0f, 1.0f);
		p->joint[m->joint] = RenM4Mul(p->joint[m->parent], RenM4Translate(RenV3(m->slide[0] * at, m->slide[1] * at, m->slide[2] * at)));
	}
	if (a->tawnaArms)
	{
		// Replace the twisted classic arm transforms of tawna1..4 with clean hierarchical 2-bone IK
		// parented to the chest (bone 1): right arm waves cheerfully, left arm holds the umbrella handle.
		const RenMat4 chest = p->joint[1];
		const RenMat4 chestInv = RenM4InverseAffine(chest);
		const RenVec3 sR = a->armHinge[0], eR = a->armHinge[1], wR = a->armHinge[2];
		const RenVec3 sL = a->armHinge[3], eL = a->armHinge[4], wL = a->armHinge[5];
		const RenVec3 rightAxis = RenV3Norm(RenV3Sub(sL, sR));
		const RenVec3 upAxis = RenV3Norm(RenV3Sub(RenV3(0.0f, 1.0f, 0.0f), RenV3Scale(rightAxis, rightAxis.y)));
		const RenVec3 fwdAxis = RenV3Norm(RenV3Cross(rightAxis, upAxis));
		const float waveT = (float)s_renGameFrame * 0.14f;
		// Right arm: natural raised cheer/wave out to her right side (parallel to camera, clear silhouette)
		const RenVec3 targetR = RenV3Add(
		    RenV3Add(sR, RenV3Scale(rightAxis, -(32.0f + 9.0f * sinf(waveT)))),
		    RenV3Add(RenV3Scale(upAxis, 30.0f + 5.0f * cosf(waveT)), RenV3Scale(fwdAxis, 2.0f)));
		const RenVec3 poleR = RenV3Add(RenV3Add(RenV3Scale(rightAxis, -0.75f), RenV3Scale(upAxis, -0.65f)), RenV3Scale(fwdAxis, 0.05f));
		// Left arm: track the umbrella handle grip (bone 15) with a relaxed downward elbow bend
		const RenVec3 gripNow = RenM4Point(p->joint[15], a->handCenterL);
		const RenVec3 targetL = RenM4Point(chestInv, gripNow);
		const RenVec3 poleL = RenV3Add(RenV3Add(RenV3Scale(rightAxis, 0.55f), RenV3Scale(upAxis, -0.82f)), RenV3Scale(fwdAxis, -0.15f));
		const RenVec3 S[2] = {sR, sL}, E[2] = {eR, eL}, W[2] = {wR, wL}, Tgt[2] = {targetR, targetL}, Pole[2] = {poleR, poleL};
		const int idx[2][3] = {{3, 4, 5}, {9, 10, 11}};
		for (int arm = 0; arm < 2; arm++)
		{
			const float l1 = fmaxf(RenV3Len(RenV3Sub(E[arm], S[arm])), 1.0f);
			const float l2 = fmaxf(RenV3Len(RenV3Sub(W[arm], E[arm])), 1.0f);
			const RenVec3 toT = RenV3Sub(Tgt[arm], S[arm]);
			const float d = RenClamp(RenV3Len(toT), fabsf(l1 - l2) + 1.0f, (l1 + l2) * 0.96f);
			const RenVec3 dir = RenV3Norm(toT);
			const float cosA = RenClamp((l1 * l1 + d * d - l2 * l2) / (2.0f * l1 * d), -1.0f, 1.0f);
			const float sinA = sqrtf(fmaxf(0.0f, 1.0f - cosA * cosA));
			RenVec3 side = RenV3Sub(Pole[arm], RenV3Scale(dir, RenV3Dot(Pole[arm], dir)));
			side = (RenV3Len(side) > 1e-4f) ? RenV3Norm(side) : RenV3(0.0f, -1.0f, 0.0f);
			const RenVec3 e2 = RenV3Add(RenV3Add(S[arm], RenV3Scale(dir, l1 * cosA)), RenV3Scale(side, l1 * sinA));
			const RenVec3 w2 = RenV3Add(S[arm], RenV3Scale(dir, d));
			const RenQuat q1 = RenQFromTo(RenV3Sub(E[arm], S[arm]), RenV3Sub(e2, S[arm]));
			const RenMat4 r1 = RenM4FromTRS(RenV3(0.0f, 0.0f, 0.0f), q1, RenV3(1.0f, 1.0f, 1.0f));
			const RenMat4 mUp = RenM4Mul(RenM4Mul(RenM4Translate(S[arm]), r1), RenM4Translate(RenV3Scale(S[arm], -1.0f)));
			const RenVec3 w1 = RenM4Point(mUp, W[arm]);
			const RenQuat q2 = RenQFromTo(RenV3Sub(w1, e2), RenV3Sub(w2, e2));
			const RenMat4 r2 = RenM4FromTRS(RenV3(0.0f, 0.0f, 0.0f), q2, RenV3(1.0f, 1.0f, 1.0f));
			const RenMat4 mFore = RenM4Mul(RenM4Mul(RenM4Mul(RenM4Translate(e2), r2), RenM4Translate(RenV3Scale(e2, -1.0f))), mUp);
			RenMat4 mHand = mFore;
			if (arm == 0)
			{
				const RenQuat qw = RenQAxisAngle(fwdAxis, 0.25f * sinf(waveT - 0.6f));
				const RenMat4 rw = RenM4FromTRS(RenV3(0.0f, 0.0f, 0.0f), qw, RenV3(1.0f, 1.0f, 1.0f));
				mHand = RenM4Mul(RenM4Mul(RenM4Mul(RenM4Translate(w2), rw), RenM4Translate(RenV3Scale(w2, -1.0f))), mFore);
			}
			p->joint[idx[arm][0]] = RenM4Mul(chest, mUp);
			p->joint[idx[arm][1]] = RenM4Mul(chest, mFore);
			p->joint[idx[arm][2]] = RenM4Mul(chest, mHand);
		}
	}
	return slot;
}

// ------------------------------------------------------------------ HD parts on a baked surface
//
// assets_hd/atores/<model>.rcs (tools/atores/caixa_malha.py): faces with a control grid per animation frame of the
// classic model. The HD vertices live in (s, t, height) over a face, so planks and lettering bend with it.
// "RCS0": the classic part is drawn by another actor and only disappears.
#define REN_SURF_ACTORS 16
struct RenSurfVert
{
	u32 face;
	float p[3], n[3], uv[2];
	u8 color[4];
};
struct RenSurf
{
	char name[MODEL_NAME_BYTE_COUNT + 1];
	int state; // 1 ready, 2 hidden, -1 none
	u32 head[6]; // vertices, indices, faces, grid, frames, keep the classic part
	struct RenSurfVert *v;
	struct RenVertex *out;
	s16 *grid;
	float *now; // grid of the frame shown
	struct RenModel model;
	GLuint tex[REN_TEX_COUNT];
	float mat[2];
	unsigned frame;
	int shownA, shownB;
};
global_variable struct RenSurf s_surf[REN_SURF_ACTORS];
global_variable int s_surfCount;

internal int Ren_Surf_Load(struct RenSurf *a, FILE *f)
{
	char magic[4], tex[32], rel[96], path[1024];
	u32 *idx = NULL, *h = a->head;
	size_t gridCount;
	int ok;
	if (fread(magic, 1, 4, f) != 4)
	{
		return -1;
	}
	if (memcmp(magic, "RCS0", 4) == 0)
	{
		return 2;
	}
	if (memcmp(magic, "RCS1", 4) != 0 || fread(tex, 1, 32, f) != 32 || fread(h, 4, 6, f) != 6 || fread(a->mat, 4, 2, f) != 2 || h[0] == 0 || h[0] > 200000u || h[1] == 0 ||
	    h[1] > 1200000u || h[2] == 0 || h[2] > 16 || h[3] < 4 || h[3] > 64 || h[4] == 0 || h[4] > 1024)
	{
		return -1;
	}
	gridCount = (size_t)h[2] * h[3] * h[3] * 3;
	a->v = (struct RenSurfVert *)malloc(h[0] * sizeof(*a->v));
	a->out = (struct RenVertex *)calloc(h[0], sizeof(*a->out));
	idx = (u32 *)malloc(h[1] * sizeof(u32));
	a->grid = (s16 *)malloc(gridCount * h[4] * sizeof(s16));
	a->now = (float *)malloc(gridCount * sizeof(float));
	ok = a->v != NULL && a->out != NULL && idx != NULL && a->grid != NULL && a->now != NULL && fread(a->v, sizeof(*a->v), h[0], f) == h[0] && fread(idx, 4, h[1], f) == h[1] &&
	     fread(a->grid, 2 * gridCount, h[4], f) == h[4];
	for (u32 i = 0; i < h[0] && ok; i++)
	{
		ok = a->v[i].face < h[2];
		memcpy(a->out[i].uv, a->v[i].uv, sizeof(a->out[i].uv));
		memcpy(a->out[i].color, a->v[i].color, 4);
		a->out[i].weights[0] = 1.0f;
	}
	for (u32 i = 0; i < h[1] && ok; i++)
	{
		ok = idx[i] < h[0];
	}
	if (ok)
	{
		Ren_Scene_UploadMesh(&a->model, a->out, (int)h[0], idx, (int)h[1], 0);
		ok = a->model.primCount == 1;
		memcpy(a->tex, s_renDefaultTex, sizeof(a->tex));
		tex[31] = '\0';
		if (tex[0] == '#')
		{
			local_persist const char *const part[3] = {"basecolor.jpg", "normal.png", "orm.jpg"};
			local_persist const int unit[3] = {REN_TEX_BASE, REN_TEX_NORMAL, REN_TEX_ORM};
			for (int k = 0; k < 3; k++)
			{
				GLuint t = 0;
				char key[32];
				snprintf(key, sizeof(key), "%.14s_%s", tex + 1, part[k]);
				for (int i = 0; i < REN_CAGE_ACTORS && t == 0; i++)
				{
					if (s_cageTexture[i].file[0] == '\0')
					{
						snprintf(rel, sizeof(rel), "atores/%s", key);
						Ren_Hd_AssetPath(path, sizeof(path), rel);
						snprintf(s_cageTexture[i].file, sizeof(s_cageTexture[i].file), "%s", key);
						s_cageTexture[i].tex = Ren_Hd_FileExists(path) ? Ren_Texture_Load(path, k == 0) : 0;
					}
					if (strcmp(s_cageTexture[i].file, key) == 0)
					{
						t = s_cageTexture[i].tex;
						break;
					}
				}
				a->tex[unit[k]] = (t != 0) ? t : a->tex[unit[k]];
			}
		}
	}
	free(idx);
	a->shownA = -1;
	REN_LOG("surface actor '%s': %u triangles, %u frames%s\n", a->name, h[1] / 3, h[4], ok ? "" : " (invalid)");
	return ok ? 1 : -1;
}

int Ren_Surf_Find(const struct Model *model)
{
	char name[MODEL_NAME_BYTE_COUNT + 1], rel[96], path[1024];
	FILE *f;
	if (strncmp(model->name, "ndi_box_", 8) != 0 && strncmp(model->name, "banner", 7) != 0)
	{
		return -1;
	}
	memcpy(name, model->name, MODEL_NAME_BYTE_COUNT);
	name[MODEL_NAME_BYTE_COUNT] = '\0';
	if (model->id == NDI_BOX_BOX_02_BOTTOM)
	{
		name[MODEL_NAME_BYTE_COUNT - 1] = 'b';
	}
	for (int i = 0; i < s_surfCount; i++)
	{
		if (strcmp(s_surf[i].name, name) == 0)
		{
			return (s_surf[i].state > 0) ? i : -1;
		}
	}
	snprintf(rel, sizeof(rel), "atores/%s.rcs", name);
	Ren_Hd_AssetPath(path, sizeof(path), rel);
	if (s_surfCount >= REN_SURF_ACTORS || !Ren_Hd_FileExists(path) || (f = fopen(path, "rb")) == NULL)
	{
		return -1;
	}
	{
		struct RenSurf *a = &s_surf[s_surfCount++];
		GLint vao = 0, vbo = 0, prog = 0, active = 0, bound = 0;
		strcpy(a->name, name);
		glGetIntegerv(GL_VERTEX_ARRAY_BINDING, &vao);
		glGetIntegerv(GL_ARRAY_BUFFER_BINDING, &vbo);
		glGetIntegerv(GL_CURRENT_PROGRAM, &prog);
		glGetIntegerv(GL_ACTIVE_TEXTURE, &active);
		glGetIntegerv(GL_TEXTURE_BINDING_2D, &bound);
		a->state = Ren_Surf_Load(a, f);
		glBindVertexArray((GLuint)vao);
		glBindBuffer(GL_ARRAY_BUFFER, (GLuint)vbo);
		glUseProgram((GLuint)prog);
		glActiveTexture((GLenum)active);
		glBindTexture(GL_TEXTURE_2D, (GLuint)bound);
		fclose(f);
		return (a->state > 0) ? s_surfCount - 1 : -1;
	}
}

// Order of a frame in the dump the file was made from: all frames of animation 0, then of animation 1...
internal int Ren_Surf_FrameIndex(const struct ModelHeader *mh, const struct ModelFrame *mf)
{
	int first = 0;
	for (int a = 0; a < (int)mh->numAnimations && mh->ptrAnimations != NULL; a++)
	{
		const struct ModelAnim *an = mh->ptrAnimations[a];
		const int frames = (an == NULL) ? 0 : (((s16)an->numFrames < 0) ? ((an->numFrames & 0x7fff) + 1) / 2 : an->numFrames);
		if (an != NULL && an->frameSize != 0)
		{
			const int at = (int)((const u8 *)mf - (const u8 *)(an + 1));
			if (at >= 0 && at < frames * (int)an->frameSize)
			{
				return first + at / (int)an->frameSize;
			}
		}
		first += frames;
	}
	return -1;
}

// 0 = keep the classic model, 1 = drawn, 2 = drawn, classic part stays too, 3 = nothing to draw here
int Ren_Surf_Submit(int actor, const struct InstDrawPerPlayer *idpp)
{
	struct RenSurf *a = &s_surf[actor];
	int fa, fb;
	if (a->state == 2)
	{
		return 3;
	}
	fa = Ren_Surf_FrameIndex(idpp->mh, idpp->ptrCurrFrame);
	fb = (idpp->ptrNextFrame != NULL) ? Ren_Surf_FrameIndex(idpp->mh, idpp->ptrNextFrame) : fa;
	if (fa < 0 || fa >= (int)a->head[4])
	{
		return 0;
	}
	fb = (fb < 0 || fb >= (int)a->head[4]) ? fa : fb;
	a->frame = s_renGameFrame;
	if (fa == a->shownA && fb == a->shownB)
	{
		return (a->head[5] != 0) ? 2 : 1;
	}
	a->shownA = fa;
	a->shownB = fb;
	{
		const u32 g = a->head[3], count = a->head[2] * g * g * 3;
		const s16 *ga = a->grid + (size_t)fa * count, *gb = a->grid + (size_t)fb * count;
		for (u32 i = 0; i < count; i++)
		{
			a->now[i] = ((float)ga[i] + (float)gb[i]) * (0.5f / 32.0f);
		}
		for (u32 i = 0; i < a->head[0]; i++)
		{
			const struct RenSurfVert *v = &a->v[i];
			struct RenVertex *o = &a->out[i];
			const float *face = a->now + (size_t)v->face * g * g * 3;
			float w[2][4], d[2][4], P[3] = {0, 0, 0}, S[3] = {0, 0, 0}, T[3] = {0, 0, 0};
			int at[2];
			RenVec3 s, t, n;
			for (int k = 0; k < 2; k++) // Catmull-Rom weights and slopes
			{
				const float x = v->p[k] * (float)(g - 1);
				int c = (int)floorf(x);
				float u;
				c = (c < 0) ? 0 : ((c > (int)g - 2) ? (int)g - 2 : c);
				u = x - (float)c;
				at[k] = c - 1;
				w[k][0] = 0.5f * (-u + 2 * u * u - u * u * u);
				w[k][1] = 0.5f * (2 - 5 * u * u + 3 * u * u * u);
				w[k][2] = 0.5f * (u + 4 * u * u - 3 * u * u * u);
				w[k][3] = 0.5f * (-u * u + u * u * u);
				d[k][0] = 0.5f * (-1 + 4 * u - 3 * u * u);
				d[k][1] = 0.5f * (-10 * u + 9 * u * u);
				d[k][2] = 0.5f * (1 + 8 * u - 9 * u * u);
				d[k][3] = 0.5f * (-2 * u + 3 * u * u);
			}
			for (int r = 0; r < 4; r++)
			{
				for (int c = 0; c < 4; c++)
				{
					// past the border the grid continues in a straight line
					int y = at[1] + r, x = at[0] + c;
					const int y1 = (y < 0) ? 0 : ((y > (int)g - 1) ? (int)g - 1 : y), x1 = (x < 0) ? 0 : ((x > (int)g - 1) ? (int)g - 1 : x);
					const float *q = face + (y1 * (int)g + x1) * 3;
					const float *m = (y1 != y || x1 != x) ? face + ((2 * y1 - y) * (int)g + (2 * x1 - x)) * 3 : NULL;
					const float ww = w[1][r] * w[0][c], ws = w[1][r] * d[0][c], wt = d[1][r] * w[0][c];
					for (int k = 0; k < 3; k++)
					{
						const float p = (m != NULL) ? 2.0f * q[k] - m[k] : q[k];
						P[k] += ww * p;
						S[k] += ws * p;
						T[k] += wt * p;
					}
				}
			}
			s = RenV3Norm(RenV3(S[0], S[1], S[2]));
			t = RenV3Norm(RenV3(T[0], T[1], T[2]));
			n = RenV3Norm(RenV3Cross(t, s));
			o->pos[0] = P[0] + n.x * v->p[2];
			o->pos[1] = P[1] + n.y * v->p[2];
			o->pos[2] = P[2] + n.z * v->p[2];
			o->nrm[0] = s.x * v->n[0] + t.x * v->n[1] + n.x * v->n[2];
			o->nrm[1] = s.y * v->n[0] + t.y * v->n[1] + n.y * v->n[2];
			o->nrm[2] = s.z * v->n[0] + t.z * v->n[1] + n.z * v->n[2];
			o->tan[0] = s.x;
			o->tan[1] = s.y;
			o->tan[2] = s.z;
			// the normal map's green points down the picture (+t): t = -(n x s) seen from the front
			o->tan[3] = (v->n[2] < -0.01f) ? 1.0f : -1.0f;
		}
	}
	a->model.prims[0].node = 1; // new vertices to send
	return (a->head[5] != 0) ? 2 : 1;
}

// The opening shows many HD actors at once (level NAUGHTY_DOG_CRATE): one depth range, cleared once per frame.
int Ren_Cage_Stage(float *zNear, float *zFar)
{
	if (GAME_TRACKER == NULL || GAME_TRACKER->levelID != NAUGHTY_DOG_CRATE)
	{
		return 0;
	}
	if (zNear != NULL)
	{
		*zNear = 24.0f;
		*zFar = 16000.0f;
	}
	return 1;
}

// While the crate opens, whatever is still above its mouth is inside it: height (world) of the mouth, or a huge value.
global_variable float s_stageMouthY;
global_variable unsigned s_stageMouthFrame;

void Ren_Cage_NoteMouth(int set, const struct RenItem *item)
{
	const int i = set - REN_CAGE_POSES;
	const struct RenSurf *a;
	if (i < 0 || i >= s_surfCount || strcmp(s_surf[i].name, "ndi_box_box_03") != 0)
	{
		return;
	}
	a = &s_surf[i];
	{
		const RenMat4 world = Ren_Hd_World(item);
		const u32 g = a->head[3];
		float low = 1e9f;
		for (u32 k = 0; k < 4u * g * g; k++) // the four sides
		{
			const float *q = a->now + k * 3;
			const float y = world.m[1] * q[0] + world.m[5] * q[1] + world.m[9] * q[2] + world.m[13];
			low = (y < low) ? y : low;
		}
		s_stageMouthY = low;
		s_stageMouthFrame = s_renGameFrame + 1u;
	}
}

float Ren_Cage_Mouth(void)
{
	return (Ren_Cage_Stage(NULL, NULL) && s_stageMouthFrame != 0 && s_renGameFrame + 1u - s_stageMouthFrame <= 1u) ? s_stageMouthY : 1e9f;
}

void Ren_Cage_StageClear(void)
{
	local_persist unsigned done;
	if (done != s_renGameFrame + 1u)
	{
		done = s_renGameFrame + 1u;
		glDepthMask(GL_TRUE);
		glClearDepth(1.0);
		glClear(GL_DEPTH_BUFFER_BIT);
	}
}

// One shape, several prizes: the game only changes the colour of the relic (sapphire, gold, platinum) and of the
// token and gem (the five cups). relic.rcg, token.rcg and gem1.rcg carry the first colour; the files named here carry the others.
internal const struct RenCageActor *Ren_Cage_ColorOf(const struct RenCageActor *a, u32 rgba)
{
	static const char *const names[10] = {"relic_ouro", "relic_platina", "token_verde", "token_azul", "token_amarelo", "token_roxo", "gem1_verde", "gem1_azul", "gem1_amarelo", "gem1_roxo"};
	local_persist struct RenCageActor other[10];
	const char *test = getenv("REN_PRIZE_TEST");
	const int r = (int)((rgba >> 20) & 0xff), g = (int)((rgba >> 12) & 0xff), b = (int)((rgba >> 4) & 0xff);
	int k = -1;
	if (strcmp(a->name, "relic") == 0)
	{
		k = (test != NULL) ? atoi(test) - 1 : (r < 0x80) ? -1 : (b < 0x60) ? 0 : 1;
		k = (k > 1) ? -1 : k;
	}
	else if (strcmp(a->name, "token") == 0 || strcmp(a->name, "gem1") == 0)
	{
		const int hr = r >= 0x40, hg = g >= 0x40, hb = b >= 0x40;
		k = (test != NULL) ? atoi(test) + 1 : (hr && hg) ? 4 : (hr && hb) ? 5 : hg ? 2 : hb ? 3 : -1;
		k = (k < 2 || k > 5) ? -1 : (a->name[0] == 'g') ? k + 4 : k; // the gems follow the tokens in the list
	}
	if (k < 0)
	{
		return a;
	}
	if (other[k].state == 0)
	{
		strcpy(other[k].name, names[k]);
		other[k].state = Ren_Cage_Load(&other[k]) ? 1 : -1;
	}
	return (other[k].state == 1) ? &other[k] : a;
}

internal void Ren_Cage_Draw(const struct RenItem *item)
{
	local_persist unsigned lastFrame;
	local_persist float zNear, zFar;
	struct RenSurf *surf = (item->set >= REN_CAGE_POSES) ? &s_surf[(item->set - REN_CAGE_POSES) % REN_SURF_ACTORS] : NULL;
	const struct RenCagePose *p = &s_cagePose[item->set % REN_CAGE_POSES];
	const struct RenCageActor *a = &s_cageActor[p->actor];
	const unsigned poseFrame = (surf != NULL) ? surf->frame : p->frame;
	const RenMat4 world = Ren_Hd_World(item);
	const RenVec3 up = item->screenSpace ? RenV3(0, -1, 0) : RenV3(0, 1, 0);
	const int shared = Ren_Scene_DepthShared();
	const int front = shared && surf == NULL && (strcmp(a->name, "akubig") == 0 || strcmp(a->name, "ukabig") == 0);
	float view9[9], cam[3];
	RenVec3 toCam, side, key, fill;

	if ((surf != NULL) ? surf->state != 1 : a->state != 1)
	{
		return;
	}
	Ren_Hd_ViewOf(item, view9, cam);
	if (shared)
	{
		zNear = REN_SCENE_NEAR_SHARED;
		zFar = REN_SCENE_FAR_SHARED;
	}
	else if (Ren_Cage_Stage(&zNear, &zFar))
	{
		// opening: crate, lids and drivers hide each other
	}
	else if (lastFrame != poseFrame + 1u)
	{
		// the actors of one frame (head and body, Crash and trophy) share one depth range
		zNear = fmaxf(item->viewDepth * 0.1f - 60.0f, 4.0f);
		zFar = fmaxf(item->viewDepth, 0.0f) * 3.0f + 2400.0f;
	}
	Ren_Scene_Program(view9, cam, Ren_Hd_Projection(item, zNear, zFar));
	toCam = RenV3Sub(RenV3(cam[0], cam[1], cam[2]), RenM4Pos(world));
	toCam = RenV3Norm(RenV3Sub(toCam, RenV3Scale(up, RenV3Dot(toCam, up))));
	side = RenV3Norm(RenV3Cross(up, toCam));
	key = RenV3Norm(RenV3Add(RenV3Scale(up, 0.75f), RenV3Add(RenV3Scale(toCam, 0.60f), RenV3Scale(side, 0.45f))));
	fill = RenV3Norm(RenV3Add(RenV3Scale(up, 0.20f), RenV3Add(RenV3Scale(toCam, 0.55f), RenV3Scale(side, -0.80f))));
	glUniform3f(s_renU.up, up.x, up.y, up.z);
	glUniform3f(s_renU.keyDir, key.x, key.y, key.z);
	glUniform3f(s_renU.fillDir, fill.x, fill.y, fill.z);
	{
		const struct RenEnvLight env = (!item->screenSpace && !item->stage) ? Ren_EnvLight_ForLevel(item->levelID) : Ren_EnvLight_ForLevel(-1);
		glUniform3f(s_renU.keyColor, env.key[0] * 0.78f, env.key[1] * 0.78f, env.key[2] * 0.78f);
		glUniform3f(s_renU.fillColor, env.fill[0] * 0.85f, env.fill[1] * 0.85f, env.fill[2] * 0.85f);
		glUniform3f(s_renU.sky, env.sky[0] * 0.65f, env.sky[1] * 0.65f, env.sky[2] * 0.65f);
		glUniform3f(s_renU.ground, env.ground[0] * 0.55f, env.ground[1] * 0.55f, env.ground[2] * 0.55f);
	}
	// Selective emissive glow for glowing hazards, collectibles, and trackside lamps
	{
		float em[3] = {0.0f, 0.0f, 0.0f};
		const float pulse = 0.82f + 0.18f * sinf(g_renEnvTime * 5.2f + world.m[12] * 0.01f);
		if (a != NULL)
		{
			if (strcmp(a->name, "crate_nitro") == 0)
			{
				em[0] = 0.06f * pulse; em[1] = 0.54f * pulse; em[2] = 0.05f * pulse;
			}
			else if (strcmp(a->name, "crate_tnt") == 0)
			{
				em[0] = 0.30f; em[1] = 0.04f; em[2] = 0.02f;
			}
			else if (strcmp(a->name, "beakergreen") == 0)
			{
				em[0] = 0.05f * pulse; em[1] = 0.48f * pulse; em[2] = 0.08f * pulse;
			}
			else if (strcmp(a->name, "beakerred") == 0)
			{
				em[0] = 0.48f * pulse; em[1] = 0.06f * pulse; em[2] = 0.04f * pulse;
			}
			else if (strcmp(a->name, "crystal") == 0)
			{
				em[0] = 0.42f * pulse; em[1] = 0.10f * pulse; em[2] = 0.56f * pulse;
			}
			else if (strncmp(a->name, "gem1", 4) == 0 || strncmp(a->name, "relic", 5) == 0 || strncmp(a->name, "token", 5) == 0 || strcmp(a->name, "key") == 0 || strcmp(a->name, "trophylow") == 0)
			{
				em[0] = 0.16f * pulse; em[1] = 0.14f * pulse; em[2] = 0.10f * pulse;
			}
			else if (strcmp(a->name, "lantern") == 0 || strcmp(a->name, "hanginglamp") == 0 || strcmp(a->name, "introlamp") == 0 || strcmp(a->name, "flamejet") == 0)
			{
				const float flick = 0.85f + 0.15f * sinf(g_renEnvTime * 19.0f + world.m[14] * 0.03f);
				em[0] = 0.45f * flick; em[1] = 0.24f * flick; em[2] = 0.06f * flick;
			}
			else if (strcmp(a->name, "warpball") == 0)
			{
				em[0] = 0.12f * pulse; em[1] = 0.44f * pulse; em[2] = 0.68f * pulse;
			}
		}
		glUniform3f(s_renU.emissive, em[0], em[1], em[2]);
	}
	if (surf != NULL || Ren_Cage_Stage(NULL, NULL))
	{
		glUniform3f(s_renU.keyColor, 2.75f, 2.55f, 2.30f);
		glUniform3f(s_renU.fillColor, 0.62f, 0.52f, 0.46f);
		glUniform3f(s_renU.sky, 0.56f, 0.48f, 0.42f);
		glUniform3f(s_renU.ground, 0.20f, 0.15f, 0.12f);
		if (surf != NULL && strcmp(surf->name, "ndi_box_lid2") == 0) // the light that pours out of the crate
		{
			glUniform3f(s_renU.ground, 2.60f, 1.70f, 0.70f);
			glUniform3f(s_renU.sky, 1.30f, 0.85f, 0.45f);
		}
		if (surf == NULL) // Oxide: dark skin against a dark sky
		{
			glUniform3f(s_renU.keyColor, 4.60f, 4.30f, 3.90f);
			glUniform3f(s_renU.fillColor, 1.60f, 1.60f, 1.80f);
			glUniform3f(s_renU.sky, 1.10f, 1.10f, 1.20f);
			glUniform3f(s_renU.ground, 0.50f, 0.50f, 0.55f);
		}
	}
	glEnable(GL_DEPTH_TEST);
	glDepthFunc(GL_LEQUAL);
	glDepthMask(GL_TRUE);
	if (Ren_Cage_Stage(NULL, NULL))
	{
		Ren_Cage_StageClear();
	}
	else if (!shared && lastFrame != poseFrame + 1u)
	{
		glClearDepth(1.0);
		glClear(GL_DEPTH_BUFFER_BIT);
	}
	lastFrame = poseFrame + 1u;
	glDisable(GL_BLEND);
	glDisable(GL_CULL_FACE);
	{
		// Mirrored instances (e.g. Adventure Hub right-hand wooden doors with scale.x = -1) flip winding;
		// adjust front-face orientation so gl_FrontFacing stays true and PBR normals are not inverted.
		const float det = world.m[0] * (world.m[5] * world.m[10] - world.m[6] * world.m[9]) -
		                  world.m[4] * (world.m[1] * world.m[10] - world.m[2] * world.m[9]) +
		                  world.m[8] * (world.m[1] * world.m[6] - world.m[2] * world.m[5]);
		glFrontFace(det < 0.0f ? GL_CW : GL_CCW);
	}
	if (front) // the classic mask is sorted over the ground it reaches into
	{
		glDepthRange(0.0, 0.02);
	}
	if (surf != NULL)
	{
		struct RenPrim prim = surf->model.prims[0];
		if (prim.node == 1)
		{
			glBindBuffer(GL_ARRAY_BUFFER, prim.vbo);
			glBufferData(GL_ARRAY_BUFFER, (GLsizeiptr)(surf->head[0] * sizeof(*surf->out)), surf->out, GL_STREAM_DRAW);
			glBindBuffer(GL_ARRAY_BUFFER, 0);
			surf->model.prims[0].node = 0;
		}
		Ren_Hd_BindTextures(surf->tex);
		Ren_Hd_DrawPrim(&prim, world);
	}
	else
	{
		Ren_Hd_BindTextures(Ren_Cage_ColorOf(a, item->colorRGBA)->tex);
		glUniformMatrix4fv(s_renU.joints, a->jointCount, GL_FALSE, p->joint[0].m);
		if (a->maskIndices > 0)
		{
			const struct RenPrim *prim = &a->model.prims[0];
			glUniformMatrix4fv(s_renU.world, 1, GL_FALSE, world.m);
			glUniform1i(s_renU.skinned, 1);
			glBindVertexArray(prim->vao);
			glColorMask(GL_FALSE, GL_FALSE, GL_FALSE, GL_FALSE);
			glDrawElements(GL_TRIANGLES, a->maskIndices, GL_UNSIGNED_INT, (void *)0);
			glColorMask(GL_TRUE, GL_TRUE, GL_TRUE, GL_TRUE);
			glDrawElements(GL_TRIANGLES, prim->indexCount - a->maskIndices, GL_UNSIGNED_INT, (void *)(size_t)((size_t)a->maskIndices * 4u));
		}
		else
		{
			Ren_Hd_DrawPrim(&a->model.prims[0], world);
		}
	}
	if (front)
	{
		glDepthRange(0.0, 1.0);
	}
	glFrontFace(GL_CCW);
	glBindVertexArray(0);
	glUseProgram(0);
	glDepthMask(GL_FALSE);
	if (shared)
	{
		return;
	}
	glDisable(GL_DEPTH_TEST);
}
