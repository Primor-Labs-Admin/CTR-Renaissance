// CTR Renaissance - body poses of the original animations on the HD skeletons.
//
// assets_hd/<driver>/runtime/<driver>.pose (tools/atores/poses_originais/): for every stored frame of every
// classic animation of a driver (race: turn, reverse, bump, jump; podium and garage: all of them), where the
// shoulders, elbows, hands, head, hips, knees and feet are. The HD character takes the frame the game is showing.
// Read-only for the simulation: only the picture changes. Without the file the authored clips are used.

#define REN_POSE_KEYS 20

struct RenPoseKey
{
	RenVec3 t; // joint in the space of the clip
	RenQuat r;
	float stretch; // along the bone
};

struct RenPoseClip
{
	char name[40]; // "race.<anim>" (kart space) or "<model>.<header>.<anim>" (classic units)
	int frames;
	float scale;             // size of the character in that space
	float *steer;            // per frame: steering wheel angle
	struct RenPoseKey *keys; // frames * keyCount
};

struct RenPoseSet
{
	int keyCount;
	int node[REN_POSE_KEYS];
	RenVec3 axis[REN_POSE_KEYS];
	RenVec3 wheelOffset; // steering column brought to the reach of the original one (kart space)
	int clipCount;
	struct RenPoseClip *clips;
};

internal void Ren_Pose_Free(struct RenPoseSet *p)
{
	for (int i = 0; i < p->clipCount; i++)
	{
		free(p->clips[i].steer);
		free(p->clips[i].keys);
	}
	free(p->clips);
	memset(p, 0, sizeof(*p));
}

internal int Ren_Pose_Load(struct RenPoseSet *p, const char *path, const struct RenModel *skel)
{
	char magic[4], name[24];
	u32 head[2];
	int ok;
	FILE *f = fopen(path, "rb");
	memset(p, 0, sizeof(*p));
	if (f == NULL)
	{
		return 0;
	}
	ok = fread(magic, 1, 4, f) == 4 && memcmp(magic, "RPS1", 4) == 0 && fread(head, 4, 2, f) == 2 && head[0] > 0 && head[0] <= REN_POSE_KEYS && head[1] > 0 && head[1] <= 64 &&
	     fread(&p->wheelOffset, 4, 3, f) == 3;
	for (u32 k = 0; ok && k < head[0]; k++)
	{
		ok = fread(name, 1, sizeof(name), f) == sizeof(name) && fread(&p->axis[k], 4, 3, f) == 3;
		name[sizeof(name) - 1] = '\0';
		p->node[k] = ok ? Ren_Model_FindNode(skel, name) : -1;
		ok = ok && p->node[k] >= 0;
	}
	p->clips = ok ? (struct RenPoseClip *)calloc(head[1], sizeof(struct RenPoseClip)) : NULL;
	ok = ok && p->clips != NULL;
	for (u32 c = 0; ok && c < head[1]; c++)
	{
		struct RenPoseClip *clip = &p->clips[c];
		u32 frames = 0;
		size_t n;
		p->clipCount = (int)c + 1;
		p->keyCount = (int)head[0];
		ok = fread(clip->name, 1, sizeof(clip->name), f) == sizeof(clip->name) && fread(&frames, 4, 1, f) == 1 && fread(&clip->scale, 4, 1, f) == 1 && frames > 0 && frames <= 1024;
		clip->name[sizeof(clip->name) - 1] = '\0';
		if (!ok)
		{
			break;
		}
		clip->frames = (int)frames;
		n = (size_t)frames * head[0];
		clip->steer = (float *)malloc(frames * sizeof(float));
		clip->keys = (struct RenPoseKey *)malloc(n * sizeof(struct RenPoseKey));
		ok = clip->steer != NULL && clip->keys != NULL && fread(clip->steer, 4, frames, f) == frames && fread(clip->keys, sizeof(struct RenPoseKey), n, f) == n;
	}
	fclose(f);
	if (!ok)
	{
		REN_LOG("%s: invalid pose file\n", path);
		Ren_Pose_Free(p);
	}
	return ok;
}

internal const struct RenPoseClip *Ren_Pose_Find(const struct RenPoseSet *p, const char *name)
{
	for (int i = 0; i < p->clipCount; i++)
	{
		if (strcmp(p->clips[i].name, name) == 0)
		{
			return &p->clips[i];
		}
	}
	return NULL;
}

// `pose` holds the local transforms of the other joints (fingers, hair, ears...). at: 0..1 along the clip.
// turnNode: joint turned on top of the clip (-1 none).
internal float Ren_Pose_Apply(const struct RenPoseSet *p, const struct RenPoseClip *clip, float at, const struct RenModel *skel, const struct RenNode *pose, int turnNode, RenQuat turn,
                              RenMat4 *globals)
{
	signed char keyOf[REN_MAX_NODES];
	float stretch[REN_POSE_KEYS];
	const float x = RenClamp(at, 0.0f, 1.0f) * (float)(clip->frames - 1);
	const int i0 = (int)x;
	const int i1 = (i0 + 1 < clip->frames) ? i0 + 1 : i0;
	const float w = x - (float)i0;
	const struct RenPoseKey *a = &clip->keys[i0 * p->keyCount], *b = &clip->keys[i1 * p->keyCount];
	const RenVec3 size = RenV3(clip->scale, clip->scale, clip->scale);

	memset(keyOf, -1, sizeof(keyOf));
	for (int k = 0; k < p->keyCount; k++)
	{
		keyOf[p->node[k]] = (signed char)k;
		stretch[k] = a[k].stretch + (b[k].stretch - a[k].stretch) * w;
	}
	for (int o = 0; o < skel->nodeCount; o++)
	{
		const int n = skel->order[o], k = keyOf[n];
		if (k >= 0)
		{
			globals[n] = RenM4FromTRS(RenV3Lerp(a[k].t, b[k].t, w), (n == turnNode) ? RenQMul(turn, RenQNlerp(a[k].r, b[k].r, w)) : RenQNlerp(a[k].r, b[k].r, w), size);
		}
		else if (pose[n].parent < 0)
		{
			globals[n] = RenM4Scale(size);
		}
		else
		{
			globals[n] = RenM4Mul(globals[pose[n].parent], RenM4FromTRS(pose[n].t, pose[n].r, pose[n].s));
		}
	}
	for (int k = 0; k < p->keyCount; k++) // the bone alone, not what hangs from it
	{
		if (fabsf(stretch[k] - 1.0f) > 1e-4f)
		{
			const RenVec3 ax = p->axis[k];
			const float v[3] = {ax.x, ax.y, ax.z};
			RenMat4 s = RenM4Identity();
			for (int c = 0; c < 3; c++)
			{
				for (int r = 0; r < 3; r++)
				{
					s.m[c * 4 + r] += (stretch[k] - 1.0f) * v[r] * v[c];
				}
			}
			globals[p->node[k]] = RenM4Mul(globals[p->node[k]], s);
		}
	}
	return clip->steer[i0] + (clip->steer[i1] - clip->steer[i0]) * w;
}
