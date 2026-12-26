// CTR Renaissance - spectators and small animals beside the track, with the user's own models.
//
// Visual only: nothing here is known to the game (no collision, no thread, no random numbers).
// assets_hd/atores/torcida.txt: "level actor x y z yaw(degrees) scale phase", one per line, level units, +Y up.
// The actors are assets_hd/atores/torc_*.rcg (tools/atores/bichos.py): bone 0 body, 1 and 2 arms or claws.
#define REN_FAN_MAX 64
struct RenFan
{
	int level, actor, crab, still;
	float pos[3], yaw, scale, phase;
};
global_variable struct RenFan s_fan[REN_FAN_MAX];
global_variable int s_fanCount = -1;

internal void Ren_Torcida_Load(void)
{
	char path[1024], line[200], name[64];
	FILE *f;
	s_fanCount = 0;
	Ren_Hd_AssetPath(path, sizeof(path), "atores/torcida.txt");
	f = fopen(path, "r");
	if (f == NULL)
	{
		return;
	}
	while (s_fanCount < REN_FAN_MAX && fgets(line, sizeof(line), f) != NULL)
	{
		struct RenFan *a = &s_fan[s_fanCount];
		if (sscanf(line, "%d %16s %f %f %f %f %f %f", &a->level, name, &a->pos[0], &a->pos[1], &a->pos[2], &a->yaw, &a->scale, &a->phase) != 8)
		{
			continue;
		}
		a->crab = strstr(name, "caran") != NULL;
		a->still = strstr(name, "pedra") != NULL; // statues and rocks: never move
		a->actor = -1;
		for (int i = 0; i < s_cageActorCount; i++)
		{
			if (strcmp(s_cageActor[i].name, name) == 0)
			{
				a->actor = i;
			}
		}
		if (a->actor < 0 && s_cageActorCount < REN_CAGE_ACTORS)
		{
			struct RenCageActor *c = &s_cageActor[s_cageActorCount];
			strcpy(c->name, name);
			c->state = Ren_Cage_Load(c) ? 1 : -1;
			a->actor = s_cageActorCount++;
		}
		if (a->actor >= 0 && s_cageActor[a->actor].state == 1 && s_cageActor[a->actor].jointCount == 3)
		{
			s_fanCount++;
		}
	}
	fclose(f);
}

// rotation about Z through a pivot
internal RenMat4 Ren_Torcida_Swing(float x, float y, float angle)
{
	RenMat4 m = RenM4Identity();
	const float c = cosf(angle), s = sinf(angle);
	m.m[0] = c;
	m.m[1] = s;
	m.m[4] = -s;
	m.m[5] = c;
	m.m[12] = x - c * x + s * y;
	m.m[13] = y - s * x - c * y;
	return m;
}

internal void Ren_Torcida_Draw(const float *view9, const float *cam, RenMat4 proj)
{
	int bound = -1;
	if (s_fanCount < 0)
	{
		Ren_Torcida_Load();
	}
	for (int i = 0; i < s_fanCount; i++)
	{
		const struct RenFan *a = &s_fan[i];
		const struct RenCageActor *m = &s_cageActor[a->actor];
		const float t = g_renEnvTime * (a->crab ? 5.0f : 7.0f) + a->phase;
		const float dx = a->pos[0] - cam[0], dy = a->pos[1] - cam[1], dz = a->pos[2] - cam[2];
		const float jump = a->crab || a->still ? 0.0f : fabsf(sinf(t)) * 26.0f, side = a->crab ? sinf(t * 0.35f) * 45.0f : 0.0f;
		const float lift = a->still ? 0.0f : a->crab ? 0.25f + 0.25f * sinf(t * 1.7f) : 1.75f + 0.45f * sinf(t * 2.0f);
		const float px = a->crab ? 39.0f : 40.0f, py = a->crab ? 51.0f : 139.0f;
		const float c = cosf(a->yaw * 0.0174532925f) * a->scale, s = sinf(a->yaw * 0.0174532925f) * a->scale;
		RenMat4 world = RenM4Identity(), joint[3];
		if (a->level != s_scene.level || dx * dx + dy * dy + dz * dz > 11000.0f * 11000.0f)
		{
			continue;
		}
		world.m[0] = c;
		world.m[2] = -s;
		world.m[5] = a->scale;
		world.m[8] = s;
		world.m[10] = c;
		world.m[12] = a->pos[0] + c * side;
		world.m[13] = a->pos[1] + jump * a->scale;
		world.m[14] = a->pos[2] - s * side;
		joint[0] = Ren_Torcida_Swing(0.0f, 0.0f, a->crab ? 0.05f * sinf(t * 2.0f) : 0.0f);
		joint[1] = RenM4Mul(joint[0], Ren_Torcida_Swing(px, py, lift));
		joint[2] = RenM4Mul(joint[0], Ren_Torcida_Swing(-px, py, -lift));
		if (bound < 0)
		{
			Ren_Scene_Program(view9, cam, proj);
			glUniform3f(s_renU.up, 0.0f, 1.0f, 0.0f);
			glUniform3f(s_renU.keyDir, 0.45f, 0.75f, 0.48f);
			glUniform3f(s_renU.fillDir, -0.62f, 0.28f, -0.73f);
			glUniform3f(s_renU.keyColor, 2.05f, 1.95f, 1.80f);
			glUniform3f(s_renU.fillColor, 0.30f, 0.46f, 0.80f);
			glUniform3f(s_renU.sky, 0.42f, 0.46f, 0.54f);
			glUniform3f(s_renU.ground, 0.20f, 0.19f, 0.18f);
			glDisable(GL_CULL_FACE);
		}
		if (bound != a->actor)
		{
			Ren_Hd_BindTextures(m->tex);
			bound = a->actor;
		}
		glUniformMatrix4fv(s_renU.joints, 3, GL_FALSE, joint[0].m);
		Ren_Hd_DrawPrim(&m->model.prims[0], world);
	}
}
