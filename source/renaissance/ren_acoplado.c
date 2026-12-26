// CTR Renaissance - weapons that had no model in the original, shown on the HD kart with the user's own models:
// super engine (while it is on), turbo bottle (while carried and just after it is used) and N. Tropy's clock
// (over a kart that was hit by it). Visual only: the state is read from the driver, nothing is written back.
// assets_hd/atores/kart_{motor,garrafa,relogio}.rcg (tools/atores/itens.py): unit size, +Y up, +Z front, origin at the base.
enum
{
	REN_EXTRA_ENGINE = 1,
	REN_EXTRA_BOTTLE = 2,
	REN_EXTRA_CLOCK = 4,
	REN_EXTRA_BOTTLE_MS = 700,
};
global_variable struct RenCageActor *s_extraActor[3];

internal int Ren_Extra_Flags(const struct Driver *d, float dtMs)
{
	local_persist float bottleMs[8];
	local_persist unsigned seen[8]; // once per game frame, however many viewports show the kart
	const int id = d->driverID & 7;
	int flags = 0;
	if (d->heldItemID == 0 && d->itemRollTimer == 0)
	{
		bottleMs[id] = REN_EXTRA_BOTTLE_MS;
	}
	else if (bottleMs[id] > 0.0f && seen[id] != s_renGameFrame)
	{
		bottleMs[id] -= dtMs;
	}
	seen[id] = s_renGameFrame;
	flags |= (bottleMs[id] > 0.0f) ? REN_EXTRA_BOTTLE : 0;
	if (d->superEngineTimer > 0) // same place on the kart: the engine that is running wins
	{
		flags = REN_EXTRA_ENGINE;
	}
	flags |= (d->clockReceive != 0) ? REN_EXTRA_CLOCK : 0;
	return flags;
}

internal struct RenCageActor *Ren_Extra_Actor(int k)
{
	static const char *const names[3] = {"kart_motor", "kart_garrafa", "kart_relogio"};
	if (s_extraActor[k] == NULL)
	{
		for (int i = 0; i < s_cageActorCount; i++)
		{
			if (strcmp(s_cageActor[i].name, names[k]) == 0)
			{
				s_extraActor[k] = &s_cageActor[i];
			}
		}
	}
	if (s_extraActor[k] == NULL && s_cageActorCount < REN_CAGE_ACTORS)
	{
		struct RenCageActor *c = &s_cageActor[s_cageActorCount++];
		strcpy(c->name, names[k]);
		c->state = Ren_Cage_Load(c) ? 1 : -1;
		s_extraActor[k] = c;
	}
	return (s_extraActor[k] != NULL && s_extraActor[k]->state == 1) ? s_extraActor[k] : NULL;
}

// Called inside Ren_Hd_DrawActor: program, lights, depth and blend state are those of the kart.
internal void Ren_Extra_Draw(const struct RenItem *item)
{
	// x, y, z, size, yaw in classic kart units (the kart is about 110 long)
	float place[3][5] = {{0.0f, 30.0f, -46.0f, 50.0f, 3.14159f}, {0.0f, 32.0f, -44.0f, 30.0f, 3.14159f}, {0.0f, 104.0f, 0.0f, 44.0f, 0.0f}};
	const char *test = getenv("REN_EXTRA_POS");
	int cull = 0;
	if (test != NULL) // tuning: k:x,y,z,size,yaw
	{
		int k = 0;
		float v[5];
		if (sscanf(test, "%d:%f,%f,%f,%f,%f", &k, &v[0], &v[1], &v[2], &v[3], &v[4]) == 6 && k >= 0 && k < 3)
		{
			memcpy(place[k], v, sizeof(v));
		}
	}
	for (int k = 0; k < 3; k++)
	{
		const struct RenCageActor *a;
		const float *p = place[k];
		RenMat4 world, one;
		float yaw = p[4], y = p[1];
		if (!(item->input.extras & (1 << k)) || (a = Ren_Extra_Actor(k)) == NULL)
		{
			continue;
		}
		if (k == 2)
		{
			yaw = g_renEnvTime * 2.6f;
			y += 4.0f * sinf(g_renEnvTime * 4.0f);
		}
		if (!cull)
		{
			glDisable(GL_CULL_FACE);
			cull = 1;
		}
		world = RenM4Mul(Ren_Hd_World(item), RenM4FromTRS(RenV3(p[0], y, p[2]), RenQAxisAngle(RenV3(0, 1, 0), yaw), RenV3(p[3], p[3], p[3])));
		one = RenM4Identity();
		Ren_Hd_BindTextures(a->tex);
		glUniformMatrix4fv(s_renU.joints, 1, GL_FALSE, one.m);
		Ren_Hd_DrawPrim(&a->model.prims[0], world);
	}
	if (cull)
	{
		glEnable(GL_CULL_FACE);
	}
}
