// CTR Renaissance - colliders of the solid objects that stand alone where the karts reach.
//
// assets_hd/cenarios/lvlNN/colisores.txt (tools/cenario/colisao.py): "x0 z0 x1 z1 radius ylow yhigh name",
// an upright wall around a segment. They answer exactly like a wall of the track: the hit goes through the
// game's own response (COLL_MOVED_PlayerSearch). The track, its walls and its physics are untouched.
//
// Whether they exist is settled before the green light (HD mode on = yes) and kept for the whole race, so
// switching the look in the middle of a race never changes the race.

#define REN_COLLIDERS     128
#define REN_COLLIDER_KART 40.0f // half a kart

global_variable struct
{
	int level, count, active;
	float c[REN_COLLIDERS][7];
	struct QuadBlock wall[REN_COLLIDERS]; // stands for the wall in the game's own bookkeeping
} s_collide = {.level = -1};

internal void Ren_Collide_Load(int level)
{
	char rel[64], path[600], line[200];
	FILE *f;
	s_collide.level = level;
	s_collide.count = 0;
	snprintf(rel, sizeof(rel), "cenarios/lvl%02d/colisores.txt", level);
	Ren_Hd_AssetPath(path, sizeof(path), rel);
	f = fopen(path, "r");
	if (f == NULL)
	{
		return;
	}
	while (s_collide.count < REN_COLLIDERS && fgets(line, sizeof(line), f) != NULL)
	{
		float *c = s_collide.c[s_collide.count];
		if (sscanf(line, "%f %f %f %f %f %f %f", &c[0], &c[1], &c[2], &c[3], &c[4], &c[5], &c[6]) == 7)
		{
			memset(&s_collide.wall[s_collide.count], 0, sizeof(s_collide.wall[0]));
			s_collide.wall[s_collide.count].quadFlags = QUADBLOCK_FLAG_COLLISION_SURFACE;
			s_collide.count++;
		}
	}
	fclose(f);
	REN_LOG("colliders of level %d: %d\n", level, s_collide.count);
}

// Step of a driver from `a` to `b`. A hit before *fraction (4096 = whole step) replaces the one found by the game.
int Ren_Collide_Sweep(struct ScratchpadStruct *sps)
{
	const struct GameTracker *gGT = GAME_TRACKER;
	const float ax = sps->Union.QuadBlockColl.pos.x, ay = sps->Union.QuadBlockColl.pos.y, az = sps->Union.QuadBlockColl.pos.z;
	const float dx = sps->Input1.pos.x - ax, dy = sps->Input1.pos.y - ay, dz = sps->Input1.pos.z - az;
	int found = 0;
	if (gGT->levelID != s_collide.level)
	{
		Ren_Collide_Load(gGT->levelID);
		s_collide.active = Ren_HdActive();
	}
	if (gGT->trafficLightsTimer > 0)
	{
		s_collide.active = Ren_HdActive();
	}
	if (!s_collide.active)
	{
		return 0;
	}
	for (int i = 0; i < s_collide.count; i++)
	{
		const float *c = s_collide.c[i];
		const float r = c[4] + REN_COLLIDER_KART;
		const float ex = c[2] - c[0], ez = c[3] - c[1], ee = ex * ex + ez * ez;
		const float len = sqrtf(dx * dx + dz * dz);
		const int steps = 1 + (int)(len / 8.0f);
		if (fabsf(ax - (c[0] + c[2]) * 0.5f) + fabsf(az - (c[1] + c[3]) * 0.5f) > 2.0f * (len + r + sqrtf(ee)))
		{
			continue;
		}
		for (int k = 1; k <= steps; k++)
		{
			const float t = (float)k / (float)steps, y = ay + dy * t;
			const float px = ax + dx * t, pz = az + dz * t;
			float s = (ee > 0.0f) ? ((px - c[0]) * ex + (pz - c[1]) * ez) / ee : 0.0f, nx, nz, d;
			const int fraction = (int)(4096.0f * (float)(k - 1) / (float)steps);
			s = (s < 0.0f) ? 0.0f : (s > 1.0f) ? 1.0f : s;
			nx = px - (c[0] + ex * s);
			nz = pz - (c[1] + ez * s);
			d = sqrtf(nx * nx + nz * nz);
			if (fraction >= sps->hitFraction && (sps->boolDidTouchQuadblock != 0 || sps->boolDidTouchHitbox != 0))
			{
				break;
			}
			if (d >= r || d < 0.01f || y < c[5] - 20.0f || y > c[6] + 10.0f || nx * dx + nz * dz >= 0.0f)
			{
				continue; // outside, above, below or already leaving
			}
			sps->hitFraction = fraction;
			sps->boolDidTouchQuadblock = 1;
			sps->boolDidTouchHitbox = 0;
			sps->hit.ptrQuadblock = &s_collide.wall[i];
			sps->hit.triangleID = 0;
			sps->hit.plane.normal.x = (s16)(nx / d * 4096.0f);
			sps->hit.plane.normal.y = 0;
			sps->hit.plane.normal.z = (s16)(nz / d * 4096.0f);
			sps->hit.hitPos.x = (s16)(px - nx / d * REN_COLLIDER_KART);
			sps->hit.hitPos.y = (s16)y;
			sps->hit.hitPos.z = (s16)(pz - nz / d * REN_COLLIDER_KART);
			found = 1;
			if (getenv("REN_COLLIDE_LOG") != NULL)
			{
				REN_LOG("collider %d hit at %.0f %.0f %.0f\n", i, px, y, pz);
			}
			break;
		}
	}
	return found;
}
