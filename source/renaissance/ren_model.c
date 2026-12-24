// CTR Renaissance - runtime asset loading (glTF 2.0 binary geometry, skeletons,
// animation clips, textures). All data here is owned by the HD layer.

#if defined(__GNUC__)
#pragma GCC diagnostic push
#pragma GCC diagnostic ignored "-Wunused-function"
#pragma GCC diagnostic ignored "-Wsign-compare"
#pragma GCC diagnostic ignored "-Wunused-parameter"
#pragma GCC diagnostic ignored "-Wmissing-field-initializers"
#endif
#define CGLTF_IMPLEMENTATION
#include "../externals/renaissance_thirdparty/cgltf.h"
#define STB_IMAGE_IMPLEMENTATION
#define STBI_ONLY_JPEG
#define STBI_ONLY_PNG
#define STB_IMAGE_STATIC
#include "../externals/renaissance_thirdparty/stb_image.h"
#if defined(__GNUC__)
#pragma GCC diagnostic pop
#endif

#define REN_MAX_NODES  128
#define REN_MAX_PRIMS  24
#define REN_MAX_JOINTS 96
#define REN_MAX_CLIPS  40

struct RenNode
{
	char name[48];
	int parent;
	RenVec3 t;
	RenQuat r;
	RenVec3 s;
};

struct RenVertex
{
	float pos[3];
	float nrm[3];
	float tan[4];
	float uv[2];
	u8 joints[4];
	float weights[4];
	u8 color[4]; // procedural meshes only: rgb = vertex colour, a = (material + 1) * 32; GLB meshes leave the attribute off (constant 1,1,1,0)
};

struct RenPrim
{
	GLuint vao;
	GLuint vbo;
	GLuint ibo;
	int indexCount;
	int node;
	int skinned;
	int hasTangent;
	int twoSided; // procedural foliage
	RenVec3 bmin;
	RenVec3 bmax;
};

struct RenModel
{
	int loaded;
	char path[512];
	int nodeCount;
	struct RenNode nodes[REN_MAX_NODES];
	int order[REN_MAX_NODES]; // parents before children
	int primCount;
	struct RenPrim prims[REN_MAX_PRIMS];
	int jointCount;
	int jointNode[REN_MAX_JOINTS];
	RenMat4 invBind[REN_MAX_JOINTS];
	int triCount;
	int vertCount;
	size_t gpuBytes;
	RenVec3 bmin;
	RenVec3 bmax;
};

struct RenChannel
{
	int node;
	int path; // 0 translation, 1 rotation, 2 scale
	int count;
	int step;
	float *times;
	float *values;
};

struct RenClip
{
	char name[40];
	float duration;
	int channelCount;
	struct RenChannel *channels;
};

struct RenAnimSet
{
	int clipCount;
	struct RenClip clips[REN_MAX_CLIPS];
};

global_variable size_t s_renGpuBytes;
global_variable int s_renGpuTextures;

internal int Ren_Model_FindNode(const struct RenModel *model, const char *name)
{
	for (int i = 0; i < model->nodeCount; i++)
	{
		if (strcmp(model->nodes[i].name, name) == 0)
		{
			return i;
		}
	}
	return -1;
}

internal void Ren_Model_BuildOrder(struct RenModel *model)
{
	int placed[REN_MAX_NODES] = {0};
	int count = 0;

	while (count < model->nodeCount)
	{
		int progressed = 0;
		for (int i = 0; i < model->nodeCount; i++)
		{
			const int parent = model->nodes[i].parent;
			if (!placed[i] && (parent < 0 || placed[parent]))
			{
				placed[i] = 1;
				model->order[count++] = i;
				progressed = 1;
			}
		}
		if (!progressed)
		{
			break;
		}
	}
}

// World (model-space) matrices of every node for a given local pose.
internal void Ren_Model_ComputeGlobals(const struct RenModel *model, const struct RenNode *pose, RenMat4 *globals)
{
	for (int k = 0; k < model->nodeCount; k++)
	{
		const int i = model->order[k];
		const RenMat4 local = RenM4FromTRS(pose[i].t, pose[i].r, pose[i].s);
		globals[i] = (pose[i].parent >= 0) ? RenM4Mul(globals[pose[i].parent], local) : local;
	}
}

internal void Ren_Model_Free(struct RenModel *model)
{
	for (int i = 0; i < model->primCount; i++)
	{
		glDeleteVertexArrays(1, &model->prims[i].vao);
		glDeleteBuffers(1, &model->prims[i].vbo);
		glDeleteBuffers(1, &model->prims[i].ibo);
	}
	if (s_renGpuBytes >= model->gpuBytes)
	{
		s_renGpuBytes -= model->gpuBytes;
	}
	memset(model, 0, sizeof(*model));
}

internal void Ren_Model_ComputeTangents(struct RenVertex *verts, int vertCount, const u32 *indices, int indexCount)
{
	float *acc = (float *)calloc((size_t)vertCount * 6, sizeof(float));
	if (acc == NULL)
	{
		return;
	}

	for (int i = 0; i + 2 < indexCount; i += 3)
	{
		const u32 ia = indices[i], ib = indices[i + 1], ic = indices[i + 2];
		const struct RenVertex *a = &verts[ia], *b = &verts[ib], *c = &verts[ic];
		const float e1[3] = {b->pos[0] - a->pos[0], b->pos[1] - a->pos[1], b->pos[2] - a->pos[2]};
		const float e2[3] = {c->pos[0] - a->pos[0], c->pos[1] - a->pos[1], c->pos[2] - a->pos[2]};
		const float du1 = b->uv[0] - a->uv[0], dv1 = b->uv[1] - a->uv[1];
		const float du2 = c->uv[0] - a->uv[0], dv2 = c->uv[1] - a->uv[1];
		float det = du1 * dv2 - du2 * dv1;
		float r;
		if (fabsf(det) < 1e-12f)
		{
			continue;
		}
		r = 1.0f / det;
		for (int k = 0; k < 3; k++)
		{
			const float tx = (e1[k] * dv2 - e2[k] * dv1) * r;
			const float bx = (e2[k] * du1 - e1[k] * du2) * r;
			acc[ia * 6 + k] += tx;
			acc[ib * 6 + k] += tx;
			acc[ic * 6 + k] += tx;
			acc[ia * 6 + 3 + k] += bx;
			acc[ib * 6 + 3 + k] += bx;
			acc[ic * 6 + 3 + k] += bx;
		}
	}

	for (int i = 0; i < vertCount; i++)
	{
		const RenVec3 n = RenV3(verts[i].nrm[0], verts[i].nrm[1], verts[i].nrm[2]);
		RenVec3 t = RenV3(acc[i * 6], acc[i * 6 + 1], acc[i * 6 + 2]);
		const RenVec3 b = RenV3(acc[i * 6 + 3], acc[i * 6 + 4], acc[i * 6 + 5]);
		t = RenV3Norm(RenV3Sub(t, RenV3Scale(n, RenV3Dot(n, t))));
		if (RenV3Len(t) < 0.5f)
		{
			t = RenV3Norm(RenV3Cross(fabsf(n.y) < 0.9f ? RenV3(0, 1, 0) : RenV3(1, 0, 0), n));
		}
		verts[i].tan[0] = t.x;
		verts[i].tan[1] = t.y;
		verts[i].tan[2] = t.z;
		// glTF: bitangent = cross(n, t) * w must point along DEcreasing v
		// (image-space up), which is what OpenGL-convention normal maps expect.
		verts[i].tan[3] = (RenV3Dot(RenV3Cross(n, t), b) < 0.0f) ? 1.0f : -1.0f;
	}

	free(acc);
}

internal const cgltf_accessor *Ren_Model_FindAttr(const cgltf_primitive *prim, cgltf_attribute_type type, int index)
{
	for (cgltf_size i = 0; i < prim->attributes_count; i++)
	{
		if (prim->attributes[i].type == type && prim->attributes[i].index == index)
		{
			return prim->attributes[i].data;
		}
	}
	return NULL;
}

internal int Ren_Model_LoadPrim(struct RenModel *model, const cgltf_primitive *prim, int nodeIndex, int skinned)
{
	const cgltf_accessor *aPos = Ren_Model_FindAttr(prim, cgltf_attribute_type_position, 0);
	const cgltf_accessor *aNrm = Ren_Model_FindAttr(prim, cgltf_attribute_type_normal, 0);
	const cgltf_accessor *aTan = Ren_Model_FindAttr(prim, cgltf_attribute_type_tangent, 0);
	const cgltf_accessor *aUv = Ren_Model_FindAttr(prim, cgltf_attribute_type_texcoord, 0);
	const cgltf_accessor *aJnt = Ren_Model_FindAttr(prim, cgltf_attribute_type_joints, 0);
	const cgltf_accessor *aWgt = Ren_Model_FindAttr(prim, cgltf_attribute_type_weights, 0);
	struct RenPrim *out;
	struct RenVertex *verts;
	u32 *indices;
	int vertCount;
	int indexCount;

	if (aPos == NULL || prim->type != cgltf_primitive_type_triangles || model->primCount >= REN_MAX_PRIMS)
	{
		return 0;
	}

	vertCount = (int)aPos->count;
	indexCount = prim->indices ? (int)prim->indices->count : vertCount;
	verts = (struct RenVertex *)calloc((size_t)vertCount, sizeof(*verts));
	indices = (u32 *)malloc((size_t)indexCount * sizeof(u32));
	if (verts == NULL || indices == NULL)
	{
		free(verts);
		free(indices);
		return 0;
	}

	out = &model->prims[model->primCount];
	memset(out, 0, sizeof(*out));
	out->bmin = RenV3(1e30f, 1e30f, 1e30f);
	out->bmax = RenV3(-1e30f, -1e30f, -1e30f);

	for (int i = 0; i < vertCount; i++)
	{
		struct RenVertex *v = &verts[i];
		cgltf_accessor_read_float(aPos, (cgltf_size)i, v->pos, 3);
		if (aNrm != NULL)
		{
			cgltf_accessor_read_float(aNrm, (cgltf_size)i, v->nrm, 3);
		}
		else
		{
			v->nrm[1] = 1.0f;
		}
		if (aTan != NULL)
		{
			cgltf_accessor_read_float(aTan, (cgltf_size)i, v->tan, 4);
		}
		if (aUv != NULL)
		{
			cgltf_accessor_read_float(aUv, (cgltf_size)i, v->uv, 2);
		}
		if (skinned && aJnt != NULL && aWgt != NULL)
		{
			cgltf_uint j[4] = {0, 0, 0, 0};
			float sum;
			cgltf_accessor_read_uint(aJnt, (cgltf_size)i, j, 4);
			cgltf_accessor_read_float(aWgt, (cgltf_size)i, v->weights, 4);
			sum = v->weights[0] + v->weights[1] + v->weights[2] + v->weights[3];
			for (int k = 0; k < 4; k++)
			{
				v->joints[k] = (u8)(j[k] < REN_MAX_JOINTS ? j[k] : 0);
				v->weights[k] = (sum > 1e-6f) ? v->weights[k] / sum : (k == 0 ? 1.0f : 0.0f);
			}
		}
		else
		{
			v->weights[0] = 1.0f;
		}
		out->bmin = RenV3(fminf(out->bmin.x, v->pos[0]), fminf(out->bmin.y, v->pos[1]), fminf(out->bmin.z, v->pos[2]));
		out->bmax = RenV3(fmaxf(out->bmax.x, v->pos[0]), fmaxf(out->bmax.y, v->pos[1]), fmaxf(out->bmax.z, v->pos[2]));
	}

	for (int i = 0; i < indexCount; i++)
	{
		indices[i] = prim->indices ? (u32)cgltf_accessor_read_index(prim->indices, (cgltf_size)i) : (u32)i;
	}

	out->hasTangent = 1;
	if (aTan == NULL)
	{
		Ren_Model_ComputeTangents(verts, vertCount, indices, indexCount);
	}

	GLint previousVao = 0, previousVbo = 0;
	glGetIntegerv(GL_VERTEX_ARRAY_BINDING, &previousVao);
	glGetIntegerv(GL_ARRAY_BUFFER_BINDING, &previousVbo);
	glGenVertexArrays(1, &out->vao);
	glGenBuffers(1, &out->vbo);
	glGenBuffers(1, &out->ibo);
	glBindVertexArray(out->vao);
	glBindBuffer(GL_ARRAY_BUFFER, out->vbo);
	glBufferData(GL_ARRAY_BUFFER, (GLsizeiptr)((size_t)vertCount * sizeof(*verts)), verts, GL_STATIC_DRAW);
	glBindBuffer(GL_ELEMENT_ARRAY_BUFFER, out->ibo);
	glBufferData(GL_ELEMENT_ARRAY_BUFFER, (GLsizeiptr)((size_t)indexCount * sizeof(u32)), indices, GL_STATIC_DRAW);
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
	glBindVertexArray((GLuint)previousVao);
	glBindBuffer(GL_ARRAY_BUFFER, (GLuint)previousVbo);

	out->indexCount = indexCount;
	out->node = nodeIndex;
	out->skinned = skinned && aJnt != NULL && aWgt != NULL;
	model->primCount++;
	model->triCount += indexCount / 3;
	model->vertCount += vertCount;
	model->gpuBytes += (size_t)vertCount * sizeof(*verts) + (size_t)indexCount * sizeof(u32);

	free(verts);
	free(indices);
	return 1;
}

internal cgltf_data *Ren_Gltf_Open(const char *path)
{
	cgltf_options options;
	cgltf_data *data = NULL;

	memset(&options, 0, sizeof(options));
	if (cgltf_parse_file(&options, path, &data) != cgltf_result_success)
	{
		return NULL;
	}
	if (cgltf_load_buffers(&options, data, path) != cgltf_result_success || cgltf_validate(data) != cgltf_result_success)
	{
		cgltf_free(data);
		return NULL;
	}
	return data;
}

internal int Ren_Model_ReadNodes(struct RenModel *model, const cgltf_data *data)
{
	if (data->nodes_count > REN_MAX_NODES)
	{
		REN_LOG("%s: too many nodes (%d)\n", model->path, (int)data->nodes_count);
		return 0;
	}

	model->nodeCount = (int)data->nodes_count;
	for (int i = 0; i < model->nodeCount; i++)
	{
		const cgltf_node *src = &data->nodes[i];
		struct RenNode *dst = &model->nodes[i];
		snprintf(dst->name, sizeof(dst->name), "%s", src->name ? src->name : "");
		dst->parent = src->parent ? (int)(src->parent - data->nodes) : -1;
		dst->t = RenV3(0, 0, 0);
		dst->r = RenQIdentity();
		dst->s = RenV3(1, 1, 1);
		if (src->has_matrix)
		{
			RenMat4 m;
			memcpy(m.m, src->matrix, sizeof(m.m));
			dst->t = RenM4Pos(m);
			dst->s = RenV3(RenV3Len(RenV3(m.m[0], m.m[1], m.m[2])), RenV3Len(RenV3(m.m[4], m.m[5], m.m[6])), RenV3Len(RenV3(m.m[8], m.m[9], m.m[10])));
			dst->r = RenQFromM4(m);
		}
		else
		{
			if (src->has_translation)
			{
				dst->t = RenV3(src->translation[0], src->translation[1], src->translation[2]);
			}
			if (src->has_rotation)
			{
				dst->r.x = src->rotation[0];
				dst->r.y = src->rotation[1];
				dst->r.z = src->rotation[2];
				dst->r.w = src->rotation[3];
			}
			if (src->has_scale)
			{
				dst->s = RenV3(src->scale[0], src->scale[1], src->scale[2]);
			}
		}
	}
	Ren_Model_BuildOrder(model);
	return 1;
}

// Loads geometry + node hierarchy + (first) skin. Returns 0 on any problem so
// the caller can fall back to the classic representation.
internal int Ren_Model_Load(struct RenModel *model, const char *path)
{
	cgltf_data *data;
	RenMat4 globals[REN_MAX_NODES];

	memset(model, 0, sizeof(*model));
	snprintf(model->path, sizeof(model->path), "%s", path);

	data = Ren_Gltf_Open(path);
	if (data == NULL)
	{
		REN_LOG("cannot load %s\n", path);
		return 0;
	}

	if (!Ren_Model_ReadNodes(model, data))
	{
		cgltf_free(data);
		return 0;
	}

	if (data->skins_count > 0)
	{
		const cgltf_skin *skin = &data->skins[0];
		if (skin->joints_count > REN_MAX_JOINTS)
		{
			REN_LOG("%s: too many joints (%d)\n", path, (int)skin->joints_count);
			cgltf_free(data);
			return 0;
		}
		model->jointCount = (int)skin->joints_count;
		for (int j = 0; j < model->jointCount; j++)
		{
			model->jointNode[j] = (int)(skin->joints[j] - data->nodes);
			model->invBind[j] = RenM4Identity();
			if (skin->inverse_bind_matrices != NULL)
			{
				cgltf_accessor_read_float(skin->inverse_bind_matrices, (cgltf_size)j, model->invBind[j].m, 16);
			}
		}
	}

	for (int i = 0; i < model->nodeCount; i++)
	{
		const cgltf_node *node = &data->nodes[i];
		if (node->mesh == NULL)
		{
			continue;
		}
		for (cgltf_size p = 0; p < node->mesh->primitives_count; p++)
		{
			if (!Ren_Model_LoadPrim(model, &node->mesh->primitives[p], i, node->skin != NULL))
			{
				REN_LOG("%s: unsupported primitive in node '%s'\n", path, model->nodes[i].name);
			}
		}
	}

	cgltf_free(data);

	if (model->primCount == 0 && model->jointCount == 0)
	{
		REN_LOG("%s: no usable geometry\n", path);
		Ren_Model_Free(model);
		return 0;
	}

	// Rest-pose bounds in model space (rigid prims use their node transform).
	Ren_Model_ComputeGlobals(model, model->nodes, globals);
	model->bmin = RenV3(1e30f, 1e30f, 1e30f);
	model->bmax = RenV3(-1e30f, -1e30f, -1e30f);
	for (int i = 0; i < model->primCount; i++)
	{
		const struct RenPrim *prim = &model->prims[i];
		for (int c = 0; c < 8; c++)
		{
			RenVec3 p = RenV3((c & 1) ? prim->bmax.x : prim->bmin.x, (c & 2) ? prim->bmax.y : prim->bmin.y, (c & 4) ? prim->bmax.z : prim->bmin.z);
			if (!prim->skinned)
			{
				p = RenM4Point(globals[prim->node], p);
			}
			model->bmin = RenV3(fminf(model->bmin.x, p.x), fminf(model->bmin.y, p.y), fminf(model->bmin.z, p.z));
			model->bmax = RenV3(fmaxf(model->bmax.x, p.x), fmaxf(model->bmax.y, p.y), fmaxf(model->bmax.z, p.z));
		}
	}

	s_renGpuBytes += model->gpuBytes;
	model->loaded = 1;
	return 1;
}

internal void Ren_AnimSet_Free(struct RenAnimSet *set)
{
	for (int i = 0; i < set->clipCount; i++)
	{
		for (int c = 0; c < set->clips[i].channelCount; c++)
		{
			free(set->clips[i].channels[c].times);
			free(set->clips[i].channels[c].values);
		}
		free(set->clips[i].channels);
	}
	memset(set, 0, sizeof(*set));
}

// Loads the skeleton (into `skeleton`, nodes only) and every animation clip.
internal int Ren_AnimSet_Load(struct RenAnimSet *set, struct RenModel *skeleton, const char *path)
{
	cgltf_data *data;

	memset(set, 0, sizeof(*set));
	memset(skeleton, 0, sizeof(*skeleton));
	snprintf(skeleton->path, sizeof(skeleton->path), "%s", path);

	data = Ren_Gltf_Open(path);
	if (data == NULL)
	{
		REN_LOG("cannot load %s\n", path);
		return 0;
	}

	if (!Ren_Model_ReadNodes(skeleton, data))
	{
		cgltf_free(data);
		return 0;
	}

	for (cgltf_size a = 0; a < data->animations_count && set->clipCount < REN_MAX_CLIPS; a++)
	{
		const cgltf_animation *anim = &data->animations[a];
		struct RenClip *clip = &set->clips[set->clipCount];
		snprintf(clip->name, sizeof(clip->name), "%s", anim->name ? anim->name : "");
		clip->channels = (struct RenChannel *)calloc(anim->channels_count ? anim->channels_count : 1, sizeof(struct RenChannel));
		if (clip->channels == NULL)
		{
			break;
		}

		for (cgltf_size c = 0; c < anim->channels_count; c++)
		{
			const cgltf_animation_channel *src = &anim->channels[c];
			struct RenChannel *dst;
			int comps;
			int stride;

			if (src->target_node == NULL || src->sampler == NULL || src->sampler->input == NULL || src->sampler->output == NULL)
			{
				continue;
			}
			if (src->target_path == cgltf_animation_path_type_translation)
			{
				comps = 3;
			}
			else if (src->target_path == cgltf_animation_path_type_rotation)
			{
				comps = 4;
			}
			else if (src->target_path == cgltf_animation_path_type_scale)
			{
				comps = 3;
			}
			else
			{
				continue;
			}

			dst = &clip->channels[clip->channelCount];
			dst->node = (int)(src->target_node - data->nodes);
			dst->path = (src->target_path == cgltf_animation_path_type_translation) ? 0 : (src->target_path == cgltf_animation_path_type_rotation ? 1 : 2);
			dst->count = (int)src->sampler->input->count;
			dst->step = src->sampler->interpolation == cgltf_interpolation_type_step;
			stride = (src->sampler->interpolation == cgltf_interpolation_type_cubic_spline) ? 3 : 1;
			dst->times = (float *)malloc((size_t)dst->count * sizeof(float));
			dst->values = (float *)malloc((size_t)dst->count * (size_t)comps * sizeof(float));
			if (dst->times == NULL || dst->values == NULL || dst->count <= 0)
			{
				free(dst->times);
				free(dst->values);
				memset(dst, 0, sizeof(*dst));
				continue;
			}
			for (int k = 0; k < dst->count; k++)
			{
				cgltf_accessor_read_float(src->sampler->input, (cgltf_size)k, &dst->times[k], 1);
				// cubic splines store (in-tangent, value, out-tangent): keep the value.
				cgltf_accessor_read_float(src->sampler->output, (cgltf_size)(k * stride + (stride == 3 ? 1 : 0)), &dst->values[k * comps], (cgltf_size)comps);
			}
			if (dst->times[dst->count - 1] > clip->duration)
			{
				clip->duration = dst->times[dst->count - 1];
			}
			clip->channelCount++;
		}
		set->clipCount++;
	}

	cgltf_free(data);
	skeleton->loaded = 1;
	return set->clipCount > 0;
}

internal const struct RenClip *Ren_AnimSet_Find(const struct RenAnimSet *set, const char *name)
{
	for (int i = 0; i < set->clipCount; i++)
	{
		if (strcmp(set->clips[i].name, name) == 0)
		{
			return &set->clips[i];
		}
	}
	return NULL;
}

// Writes the clip's pose at time t over `pose` (which should start as the rest pose).
internal void Ren_Clip_Sample(const struct RenClip *clip, float t, int loop, struct RenNode *pose, int nodeCount)
{
	if (clip == NULL)
	{
		return;
	}
	if (clip->duration > 1e-5f)
	{
		t = loop ? fmodf(t, clip->duration) : RenClamp(t, 0.0f, clip->duration);
		if (t < 0.0f)
		{
			t += clip->duration;
		}
	}
	else
	{
		t = 0.0f;
	}

	for (int c = 0; c < clip->channelCount; c++)
	{
		const struct RenChannel *ch = &clip->channels[c];
		const int comps = (ch->path == 1) ? 4 : 3;
		int lo = 0;
		int hi = ch->count - 1;
		float f = 0.0f;
		const float *a;
		const float *b;

		if (ch->node < 0 || ch->node >= nodeCount)
		{
			continue;
		}

		if (t <= ch->times[0])
		{
			hi = 0;
		}
		else if (t >= ch->times[ch->count - 1])
		{
			lo = hi;
		}
		else
		{
			while (hi - lo > 1)
			{
				const int mid = (lo + hi) / 2;
				if (ch->times[mid] <= t)
				{
					lo = mid;
				}
				else
				{
					hi = mid;
				}
			}
			f = (t - ch->times[lo]) / (ch->times[hi] - ch->times[lo] > 1e-8f ? ch->times[hi] - ch->times[lo] : 1.0f);
			if (ch->step)
			{
				f = 0.0f;
			}
		}
		if (hi < lo)
		{
			lo = hi;
		}

		a = &ch->values[lo * comps];
		b = &ch->values[hi * comps];
		if (ch->path == 1)
		{
			RenQuat qa = {a[0], a[1], a[2], a[3]};
			RenQuat qb = {b[0], b[1], b[2], b[3]};
			pose[ch->node].r = RenQNlerp(qa, qb, f);
		}
		else
		{
			const RenVec3 v = RenV3(RenLerp(a[0], b[0], f), RenLerp(a[1], b[1], f), RenLerp(a[2], b[2], f));
			if (ch->path == 0)
			{
				pose[ch->node].t = v;
			}
			else
			{
				pose[ch->node].s = v;
			}
		}
	}
}

internal void Ren_Pose_Blend(struct RenNode *dst, const struct RenNode *src, int nodeCount, float w)
{
	if (w <= 0.0005f)
	{
		return;
	}
	if (w > 1.0f)
	{
		w = 1.0f;
	}
	for (int i = 0; i < nodeCount; i++)
	{
		dst[i].t = RenV3Lerp(dst[i].t, src[i].t, w);
		dst[i].r = RenQNlerp(dst[i].r, src[i].r, w);
		dst[i].s = RenV3Lerp(dst[i].s, src[i].s, w);
	}
}

// ------------------------------------------------------------------ textures

#ifndef GL_TEXTURE_MAX_ANISOTROPY_EXT
#define GL_TEXTURE_MAX_ANISOTROPY_EXT 0x84FE
#endif
#ifndef GL_MAX_TEXTURE_MAX_ANISOTROPY_EXT
#define GL_MAX_TEXTURE_MAX_ANISOTROPY_EXT 0x84FF
#endif

internal GLuint Ren_Texture_Load(const char *path, int srgb)
{
	int w = 0, h = 0, comp = 0;
	unsigned char *pixels = stbi_load(path, &w, &h, &comp, 3);
	GLuint tex = 0;
	GLfloat maxAniso = 1.0f;

	if (pixels == NULL)
	{
		REN_LOG("cannot load texture %s (%s)\n", path, stbi_failure_reason());
		return 0;
	}

	glGenTextures(1, &tex);
	glActiveTexture(GL_TEXTURE0 + 4); // units 0/1 belong to the PSX renderer
	glBindTexture(GL_TEXTURE_2D, tex);
	glPixelStorei(GL_UNPACK_ALIGNMENT, 1);
	glTexImage2D(GL_TEXTURE_2D, 0, srgb ? GL_SRGB8 : GL_RGB8, w, h, 0, GL_RGB, GL_UNSIGNED_BYTE, pixels);
	glGenerateMipmap(GL_TEXTURE_2D);
	glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MIN_FILTER, GL_LINEAR_MIPMAP_LINEAR);
	glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MAG_FILTER, GL_LINEAR);
	glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_S, GL_REPEAT);
	glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_T, GL_REPEAT);
	glGetFloatv(GL_MAX_TEXTURE_MAX_ANISOTROPY_EXT, &maxAniso);
	if (glGetError() == GL_NO_ERROR && maxAniso > 1.0f)
	{
		const float wanted = (float)(g_ren.anisotropy > 0 ? g_ren.anisotropy : 8);
		glTexParameterf(GL_TEXTURE_2D, GL_TEXTURE_MAX_ANISOTROPY_EXT, wanted < maxAniso ? wanted : maxAniso);
	}
	glPixelStorei(GL_UNPACK_ALIGNMENT, 4);
	glBindTexture(GL_TEXTURE_2D, 0);
	glActiveTexture(GL_TEXTURE0);
	stbi_image_free(pixels);

	s_renGpuBytes += (size_t)w * (size_t)h * 4u;
	s_renGpuTextures++;
	return tex;
}

// ---------------------------------------------------------- tiny JSON reader
// The rig descriptions are small flat-ish JSON files; this reads numbers that
// follow a (unique) key, e.g. "wheel_fl": {"center": [x, y, z], ...}.

struct RenJson
{
	char *text;
};

internal int Ren_Json_Load(struct RenJson *json, const char *path)
{
	FILE *f = fopen(path, "rb");
	long size;

	json->text = NULL;
	if (f == NULL)
	{
		return 0;
	}
	fseek(f, 0, SEEK_END);
	size = ftell(f);
	fseek(f, 0, SEEK_SET);
	if (size <= 0 || size > (4 << 20))
	{
		fclose(f);
		return 0;
	}
	json->text = (char *)malloc((size_t)size + 1);
	if (json->text == NULL || fread(json->text, 1, (size_t)size, f) != (size_t)size)
	{
		fclose(f);
		free(json->text);
		json->text = NULL;
		return 0;
	}
	json->text[size] = '\0';
	fclose(f);
	return 1;
}

internal void Ren_Json_Free(struct RenJson *json)
{
	free(json->text);
	json->text = NULL;
}

// Finds `"key"` at or after `from` (NULL = start). Returns pointer just past the colon.
internal const char *Ren_Json_Find(const struct RenJson *json, const char *from, const char *key)
{
	char pattern[96];
	const char *p;

	if (json->text == NULL)
	{
		return NULL;
	}
	snprintf(pattern, sizeof(pattern), "\"%s\"", key);
	p = strstr(from ? from : json->text, pattern);
	while (p != NULL)
	{
		const char *q = p + strlen(pattern);
		while (*q == ' ' || *q == '\t' || *q == '\n' || *q == '\r')
		{
			q++;
		}
		if (*q == ':')
		{
			return q + 1;
		}
		p = strstr(q, pattern);
	}
	return NULL;
}

// Reads up to `count` numbers starting at p (skipping brackets/commas/spaces).
internal int Ren_Json_Numbers(const char *p, float *out, int count)
{
	int n = 0;

	if (p == NULL)
	{
		return 0;
	}
	while (*p != '\0' && n < count)
	{
		if (*p == ' ' || *p == '\t' || *p == '\n' || *p == '\r' || *p == '[' || *p == ',')
		{
			p++;
			continue;
		}
		if ((*p >= '0' && *p <= '9') || *p == '-' || *p == '+' || *p == '.')
		{
			char *end = NULL;
			out[n++] = strtof(p, &end);
			if (end == p)
			{
				break;
			}
			p = end;
			continue;
		}
		break;
	}
	return n;
}

// "a.b.c" path lookup: each segment is searched after the previous one.
internal int Ren_Json_Path(const struct RenJson *json, const char *path, float *out, int count)
{
	char buffer[160];
	const char *cursor = NULL;
	char *segment;

	snprintf(buffer, sizeof(buffer), "%s", path);
	segment = strtok(buffer, ".");
	while (segment != NULL)
	{
		cursor = Ren_Json_Find(json, cursor, segment);
		if (cursor == NULL)
		{
			return 0;
		}
		segment = strtok(NULL, ".");
	}
	return Ren_Json_Numbers(cursor, out, count);
}
