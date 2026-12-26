// CTR Renaissance - 60 pictures per second.
//
// The game computes 30 steps per second and that does not change: input, physics, times and the
// random numbers are exactly the same with this on or off. Here each step is drawn twice: first the
// picture half way between the previous step and this one, then this one, one display refresh later.
//
// HD items (scenery, karts, characters, crates) carry their own matrices: they are blended with the
// ones of the previous step. The PSX polygons that remain (sky, smoke, sparks) are already projected:
// the vertex shader brings them back to the camera, moves them and projects them again.
//
// Presentation only; one player views (split screen keeps 30).

struct RenMidCam
{
	unsigned serial;
	int count;
	const void *pb;
	float view[3][3], pos[3], projH, cx, cy;
};

global_variable struct
{
	unsigned step;  // game pictures drawn so far
	int drawing;    // the half-way picture is being drawn
	int karts;
	struct RenMidCam cam[2]; // [step & 1]
	float m[9], t[3];        // view space of this step -> view space of the half-way picture
	float kart[8][4], kartMove[8][4];
	unsigned mids, cuts;
} s_mid;

internal int Ren_Mid_Wanted(void)
{
	local_persist int force = -1;
	if (force < 0)
	{
		force = (getenv("REN_60") != NULL) ? atoi(getenv("REN_60")) : 2;
	}
	if (!Ren_HdActive() || GAME_TRACKER == NULL || GAME_TRACKER->numPlyrCurrGame != 1)
	{
		return 0;
	}
	return (force < 2) ? force : (g_ren.fps60 && !g_ren.headless);
}

// the scenery of a view was queued: its camera is the camera of the step
void Ren_Mid_NoteCamera(const void *pb, const struct RenItem *item, int x, int y)
{
	struct RenMidCam *c = &s_mid.cam[s_mid.step & 1u];
	if (c->serial != s_mid.step)
	{
		c->serial = s_mid.step;
		c->count = 0;
	}
	c->count++;
	c->pb = pb;
	memcpy(c->view, item->view, sizeof(c->view));
	memcpy(c->pos, item->camPos, sizeof(c->pos));
	c->projH = item->projH;
	c->cx = (float)x + (float)item->rectW * 0.5f;
	c->cy = (float)y + (float)item->rectH * 0.5f;
}

// Half way between two sets of axes: `n` vectors of 3, `step` floats apart, keeping the blended lengths.
internal void Ren_Mid_Axes(float *out, const float *a, const float *b, int vecStep, int compStep)
{
	for (int v = 0; v < 3; v++)
	{
		float r[3], la = 0.0f, lb = 0.0f, lr = 0.0f;
		for (int k = 0; k < 3; k++)
		{
			const float x = a[v * vecStep + k * compStep], y = b[v * vecStep + k * compStep];
			r[k] = (x + y) * 0.5f;
			la += x * x, lb += y * y, lr += r[k] * r[k];
		}
		la = sqrtf(la), lb = sqrtf(lb), lr = sqrtf(lr);
		for (int k = 0; k < 3; k++)
		{
			out[v * vecStep + k * compStep] = (lr > 0.35f * lb && lr > 1e-9f) ? r[k] * ((la + lb) * 0.5f / lr) : b[v * vecStep + k * compStep];
		}
	}
}

internal RenMat4 Ren_Mid_Mat(RenMat4 a, RenMat4 b)
{
	RenMat4 r = b;
	Ren_Mid_Axes(r.m, a.m, b.m, 4, 1);
	for (int k = 12; k < 15; k++)
	{
		r.m[k] = (a.m[k] + b.m[k]) * 0.5f;
	}
	return r;
}

internal const struct RenItem *Ren_Mid_Previous(const struct RenItem *item)
{
	if (item->link == 0)
	{
		return NULL;
	}
	for (int i = 0; i < REN_ITEM_RING; i++)
	{
		const struct RenItem *p = &s_renItems[i];
		if (p->step + 1u == item->step && p->link == item->link && p->kind == item->kind && p->set == item->set && p->screenSpace == item->screenSpace && p->stage == item->stage)
		{
			const float dx = p->world[0][3] - item->world[0][3], dy = p->world[1][3] - item->world[1][3], dz = p->world[2][3] - item->world[2][3];
			return (dx * dx + dy * dy + dz * dz < 500.0f * 500.0f) ? p : NULL; // farther than that it was put there
		}
	}
	return NULL;
}

// The item as it stands in the picture being drawn.
const struct RenItem *Ren_Mid_Item(const struct RenItem *item)
{
	local_persist struct RenItem out;
	const struct RenItem *p;
	const struct RenMidCam *c1, *c0;
	if (!s_mid.drawing)
	{
		return item;
	}
	out = *item;
	p = Ren_Mid_Previous(item);
	if (p != NULL)
	{
		Ren_Mid_Axes(&out.world[0][0], &p->world[0][0], &item->world[0][0], 1, 4);
		for (int k = 0; k < 3; k++)
		{
			out.world[k][3] = (p->world[k][3] + item->world[k][3]) * 0.5f;
		}
		out.viewDepth = (p->viewDepth + item->viewDepth) * 0.5f;
	}
	c1 = &s_mid.cam[s_mid.step & 1u];
	c0 = &s_mid.cam[(s_mid.step + 1u) & 1u];
	if (!item->screenSpace && !item->stage && memcmp(item->camPos, c1->pos, sizeof(c1->pos)) == 0)
	{
		Ren_Mid_Axes(&out.view[0][0], &c0->view[0][0], &c1->view[0][0], 3, 1);
		for (int k = 0; k < 3; k++)
		{
			out.camPos[k] = (c0->pos[k] + c1->pos[k]) * 0.5f;
		}
		out.projH = (c0->projH + c1->projH) * 0.5f;
	}
	return &out;
}

// 1: draw the list now for the half-way picture. 0: this step gets a single picture.
int Ren_Mid_Begin(void)
{
	const struct RenMidCam *c1 = &s_mid.cam[s_mid.step & 1u], *c0 = &s_mid.cam[(s_mid.step + 1u) & 1u];
	float mv[3][3], mp[3], inv[3][3], det, dot = 0.0f, d2 = 0.0f, l0 = 0.0f, l1 = 0.0f;
	if (!Ren_Mid_Wanted() || s_mid.step == 0 || c1->serial != s_mid.step || c0->serial != s_mid.step - 1u || c1->count != 1 || c0->count != 1 || c1->pb != c0->pb)
	{
		return 0;
	}
	for (int k = 0; k < 3; k++)
	{
		const float d = c1->pos[k] - c0->pos[k];
		d2 += d * d;
		dot += c1->view[2][k] * c0->view[2][k], l0 += c0->view[2][k] * c0->view[2][k], l1 += c1->view[2][k] * c1->view[2][k];
	}
	if (d2 > 700.0f * 700.0f || dot < 0.88f * sqrtf(l0 * l1)) // the camera changed place: nothing in between
	{
		s_mid.cuts++;
		return 0;
	}
	Ren_Mid_Axes(&mv[0][0], &c0->view[0][0], &c1->view[0][0], 3, 1);
	for (int k = 0; k < 3; k++)
	{
		mp[k] = (c0->pos[k] + c1->pos[k]) * 0.5f;
	}
	{
		const float(*v)[3] = (const float(*)[3])c1->view;
		det = v[0][0] * (v[1][1] * v[2][2] - v[1][2] * v[2][1]) - v[0][1] * (v[1][0] * v[2][2] - v[1][2] * v[2][0]) + v[0][2] * (v[1][0] * v[2][1] - v[1][1] * v[2][0]);
		if (fabsf(det) < 1e-6f)
		{
			return 0;
		}
		for (int r = 0; r < 3; r++)
		{
			for (int c = 0; c < 3; c++)
			{
				const int a = (c + 1) % 3, b = (c + 2) % 3, e = (r + 1) % 3, f = (r + 2) % 3;
				inv[r][c] = (v[a][e] * v[b][f] - v[a][f] * v[b][e]) / det;
			}
		}
	}
	for (int r = 0; r < 3; r++)
	{
		s_mid.t[r] = 0.0f;
		for (int c = 0; c < 3; c++)
		{
			s_mid.m[c * 3 + r] = mv[r][0] * inv[0][c] + mv[r][1] * inv[1][c] + mv[r][2] * inv[2][c];
			s_mid.t[r] += mv[r][c] * (c1->pos[c] - mp[c]);
		}
	}
	// smoke and flames go with their kart
	s_mid.karts = 0;
	memset(s_mid.kart, 0, sizeof(s_mid.kart));
	memset(s_mid.kartMove, 0, sizeof(s_mid.kartMove));
	for (int i = 0; i < REN_ITEM_RING && s_mid.karts < 8; i++)
	{
		const struct RenItem *it = &s_renItems[i], *p;
		if (it->step != s_mid.step || it->kind != REN_ACTOR_CRASH_KART || it->screenSpace || it->stage || (p = Ren_Mid_Previous(it)) == NULL)
		{
			continue;
		}
		for (int r = 0; r < 3; r++)
		{
			for (int c = 0; c < 3; c++)
			{
				s_mid.kart[s_mid.karts][r] += c1->view[r][c] * (it->world[c][3] - c1->pos[c]);
				s_mid.kartMove[s_mid.karts][r] += mv[r][c] * (p->world[c][3] - it->world[c][3]) * 0.5f;
			}
		}
		s_mid.kart[s_mid.karts][3] = 1.0f;
		s_mid.karts++;
	}
	s_mid.drawing = 1;
	s_mid.mids++;
	return 1;
}

void Ren_Mid_End(void)
{
	s_mid.drawing = 0;
}

// the last picture of the step was drawn
void Ren_Mid_StepDone(void)
{
	s_mid.step++;
	if (s_mid.step % 600u == 0u && getenv("REN_60_LOG") != NULL)
	{
		REN_LOG("60 fps: %u steps, %u half-way pictures, %u cuts\n", s_mid.step, s_mid.mids, s_mid.cuts);
	}
}

unsigned Ren_Mid_Step(void)
{
	return s_mid.step;
}

int Ren_Mid_Drawing(void)
{
	return s_mid.drawing;
}

// Uniforms of the PSX polygon shader. `loc`: midOn, midM, midT, midCam, midKart, midMove
void Ren_Mid_Uniforms(const int *loc)
{
	const struct RenMidCam *c1 = &s_mid.cam[s_mid.step & 1u], *c0 = &s_mid.cam[(s_mid.step + 1u) & 1u];
	if (loc[0] < 0)
	{
		return;
	}
	glUniform1i(loc[0], s_mid.drawing ? 1 + s_mid.karts : 0);
	if (s_mid.drawing)
	{
		glUniformMatrix3fv(loc[1], 1, GL_FALSE, s_mid.m);
		glUniform3fv(loc[2], 1, s_mid.t);
		glUniform4f(loc[3], c1->cx, c1->cy, c1->projH, (c0->projH + c1->projH) * 0.5f);
		glUniform4fv(loc[4], 8, &s_mid.kart[0][0]);
		glUniform4fv(loc[5], 8, &s_mid.kartMove[0][0]);
	}
}
