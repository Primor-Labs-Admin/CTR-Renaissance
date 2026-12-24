// CTR Renaissance - small float math helpers (column-major 4x4, column vectors).
#ifndef REN_MATH_H
#define REN_MATH_H

#include <math.h>

typedef struct
{
	float x, y, z;
} RenVec3;

typedef struct
{
	float x, y, z, w;
} RenQuat;

typedef struct
{
	float m[16];
} RenMat4;

internal RenVec3 RenV3(float x, float y, float z)
{
	RenVec3 v = {x, y, z};
	return v;
}
internal RenVec3 RenV3Add(RenVec3 a, RenVec3 b) { return RenV3(a.x + b.x, a.y + b.y, a.z + b.z); }
internal RenVec3 RenV3Sub(RenVec3 a, RenVec3 b) { return RenV3(a.x - b.x, a.y - b.y, a.z - b.z); }
internal RenVec3 RenV3Scale(RenVec3 a, float s) { return RenV3(a.x * s, a.y * s, a.z * s); }
internal float RenV3Dot(RenVec3 a, RenVec3 b) { return a.x * b.x + a.y * b.y + a.z * b.z; }
internal RenVec3 RenV3Cross(RenVec3 a, RenVec3 b) { return RenV3(a.y * b.z - a.z * b.y, a.z * b.x - a.x * b.z, a.x * b.y - a.y * b.x); }
internal float RenV3Len(RenVec3 a) { return sqrtf(RenV3Dot(a, a)); }
internal RenVec3 RenV3Norm(RenVec3 a)
{
	float l = RenV3Len(a);
	return (l > 1e-8f) ? RenV3Scale(a, 1.0f / l) : RenV3(0, 0, 0);
}
internal RenVec3 RenV3Lerp(RenVec3 a, RenVec3 b, float t) { return RenV3(a.x + (b.x - a.x) * t, a.y + (b.y - a.y) * t, a.z + (b.z - a.z) * t); }

internal float RenClamp(float v, float lo, float hi) { return v < lo ? lo : (v > hi ? hi : v); }
internal float RenLerp(float a, float b, float t) { return a + (b - a) * t; }
internal float RenSmooth(float t)
{
	t = RenClamp(t, 0.0f, 1.0f);
	return t * t * (3.0f - 2.0f * t);
}

internal RenMat4 RenM4Identity(void)
{
	RenMat4 r = {{1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1}};
	return r;
}

internal RenMat4 RenM4Mul(RenMat4 a, RenMat4 b)
{
	RenMat4 r;
	for (int c = 0; c < 4; c++)
	{
		for (int row = 0; row < 4; row++)
		{
			r.m[c * 4 + row] = a.m[0 * 4 + row] * b.m[c * 4 + 0] + a.m[1 * 4 + row] * b.m[c * 4 + 1] + a.m[2 * 4 + row] * b.m[c * 4 + 2] +
			                   a.m[3 * 4 + row] * b.m[c * 4 + 3];
		}
	}
	return r;
}

internal RenMat4 RenM4Translate(RenVec3 t)
{
	RenMat4 r = RenM4Identity();
	r.m[12] = t.x;
	r.m[13] = t.y;
	r.m[14] = t.z;
	return r;
}

internal RenMat4 RenM4Scale(RenVec3 s)
{
	RenMat4 r = RenM4Identity();
	r.m[0] = s.x;
	r.m[5] = s.y;
	r.m[10] = s.z;
	return r;
}

internal RenVec3 RenM4Point(RenMat4 m, RenVec3 p)
{
	return RenV3(m.m[0] * p.x + m.m[4] * p.y + m.m[8] * p.z + m.m[12], m.m[1] * p.x + m.m[5] * p.y + m.m[9] * p.z + m.m[13],
	             m.m[2] * p.x + m.m[6] * p.y + m.m[10] * p.z + m.m[14]);
}

internal RenVec3 RenM4Dir(RenMat4 m, RenVec3 p)
{
	return RenV3(m.m[0] * p.x + m.m[4] * p.y + m.m[8] * p.z, m.m[1] * p.x + m.m[5] * p.y + m.m[9] * p.z, m.m[2] * p.x + m.m[6] * p.y + m.m[10] * p.z);
}

internal RenVec3 RenM4Pos(RenMat4 m) { return RenV3(m.m[12], m.m[13], m.m[14]); }

// Inverse of an affine matrix (general 3x3 + translation).
internal RenMat4 RenM4InverseAffine(RenMat4 m)
{
	RenMat4 r = RenM4Identity();
	const float a = m.m[0], b = m.m[4], c = m.m[8];
	const float d = m.m[1], e = m.m[5], f = m.m[9];
	const float g = m.m[2], h = m.m[6], i = m.m[10];
	const float A = e * i - f * h, B = -(d * i - f * g), C = d * h - e * g;
	float det = a * A + b * B + c * C;
	if (fabsf(det) < 1e-20f)
	{
		return r;
	}
	det = 1.0f / det;
	r.m[0] = A * det;
	r.m[4] = -(b * i - c * h) * det;
	r.m[8] = (b * f - c * e) * det;
	r.m[1] = B * det;
	r.m[5] = (a * i - c * g) * det;
	r.m[9] = -(a * f - c * d) * det;
	r.m[2] = C * det;
	r.m[6] = -(a * h - b * g) * det;
	r.m[10] = (a * e - b * d) * det;
	{
		const RenVec3 t = RenV3(m.m[12], m.m[13], m.m[14]);
		r.m[12] = -(r.m[0] * t.x + r.m[4] * t.y + r.m[8] * t.z);
		r.m[13] = -(r.m[1] * t.x + r.m[5] * t.y + r.m[9] * t.z);
		r.m[14] = -(r.m[2] * t.x + r.m[6] * t.y + r.m[10] * t.z);
	}
	return r;
}

internal RenQuat RenQIdentity(void)
{
	RenQuat q = {0, 0, 0, 1};
	return q;
}

internal RenQuat RenQNorm(RenQuat q)
{
	float l = sqrtf(q.x * q.x + q.y * q.y + q.z * q.z + q.w * q.w);
	if (l < 1e-8f)
	{
		return RenQIdentity();
	}
	l = 1.0f / l;
	q.x *= l;
	q.y *= l;
	q.z *= l;
	q.w *= l;
	return q;
}

internal RenQuat RenQMul(RenQuat a, RenQuat b)
{
	RenQuat q;
	q.x = a.w * b.x + a.x * b.w + a.y * b.z - a.z * b.y;
	q.y = a.w * b.y - a.x * b.z + a.y * b.w + a.z * b.x;
	q.z = a.w * b.z + a.x * b.y - a.y * b.x + a.z * b.w;
	q.w = a.w * b.w - a.x * b.x - a.y * b.y - a.z * b.z;
	return q;
}

internal RenQuat RenQConj(RenQuat a)
{
	RenQuat q = {-a.x, -a.y, -a.z, a.w};
	return q;
}

internal RenQuat RenQAxisAngle(RenVec3 axis, float angle)
{
	RenQuat q;
	const float s = sinf(angle * 0.5f);
	axis = RenV3Norm(axis);
	q.x = axis.x * s;
	q.y = axis.y * s;
	q.z = axis.z * s;
	q.w = cosf(angle * 0.5f);
	return q;
}

internal RenVec3 RenQRotate(RenQuat q, RenVec3 v)
{
	const RenVec3 u = RenV3(q.x, q.y, q.z);
	const RenVec3 t = RenV3Scale(RenV3Cross(u, v), 2.0f);
	return RenV3Add(v, RenV3Add(RenV3Scale(t, q.w), RenV3Cross(u, t)));
}

// Normalized lerp along the shortest arc.
internal RenQuat RenQNlerp(RenQuat a, RenQuat b, float t)
{
	RenQuat q;
	const float dot = a.x * b.x + a.y * b.y + a.z * b.z + a.w * b.w;
	const float s = dot < 0.0f ? -1.0f : 1.0f;
	q.x = a.x + (b.x * s - a.x) * t;
	q.y = a.y + (b.y * s - a.y) * t;
	q.z = a.z + (b.z * s - a.z) * t;
	q.w = a.w + (b.w * s - a.w) * t;
	return RenQNorm(q);
}

// Shortest rotation taking unit vector a to unit vector b.
internal RenQuat RenQFromTo(RenVec3 a, RenVec3 b)
{
	RenQuat q;
	const float d = RenV3Dot(a, b);
	RenVec3 c;
	if (d < -0.99999f)
	{
		RenVec3 ortho = fabsf(a.x) < 0.9f ? RenV3(1, 0, 0) : RenV3(0, 1, 0);
		return RenQAxisAngle(RenV3Cross(a, ortho), 3.14159265f);
	}
	c = RenV3Cross(a, b);
	q.x = c.x;
	q.y = c.y;
	q.z = c.z;
	q.w = 1.0f + d;
	return RenQNorm(q);
}

internal RenMat4 RenM4FromTRS(RenVec3 t, RenQuat q, RenVec3 s)
{
	RenMat4 r;
	const float x = q.x, y = q.y, z = q.z, w = q.w;
	r.m[0] = (1 - 2 * (y * y + z * z)) * s.x;
	r.m[1] = (2 * (x * y + z * w)) * s.x;
	r.m[2] = (2 * (x * z - y * w)) * s.x;
	r.m[3] = 0;
	r.m[4] = (2 * (x * y - z * w)) * s.y;
	r.m[5] = (1 - 2 * (x * x + z * z)) * s.y;
	r.m[6] = (2 * (y * z + x * w)) * s.y;
	r.m[7] = 0;
	r.m[8] = (2 * (x * z + y * w)) * s.z;
	r.m[9] = (2 * (y * z - x * w)) * s.z;
	r.m[10] = (1 - 2 * (x * x + y * y)) * s.z;
	r.m[11] = 0;
	r.m[12] = t.x;
	r.m[13] = t.y;
	r.m[14] = t.z;
	r.m[15] = 1;
	return r;
}

// Rotation part of an (orthonormal-ish) matrix to quaternion.
internal RenQuat RenQFromM4(RenMat4 m)
{
	RenQuat q;
	RenVec3 cx = RenV3Norm(RenV3(m.m[0], m.m[1], m.m[2]));
	RenVec3 cy = RenV3Norm(RenV3(m.m[4], m.m[5], m.m[6]));
	RenVec3 cz = RenV3Norm(RenV3(m.m[8], m.m[9], m.m[10]));
	const float tr = cx.x + cy.y + cz.z;
	if (tr > 0.0f)
	{
		const float s = sqrtf(tr + 1.0f) * 2.0f;
		q.w = 0.25f * s;
		q.x = (cy.z - cz.y) / s;
		q.y = (cz.x - cx.z) / s;
		q.z = (cx.y - cy.x) / s;
	}
	else if ((cx.x > cy.y) && (cx.x > cz.z))
	{
		const float s = sqrtf(1.0f + cx.x - cy.y - cz.z) * 2.0f;
		q.w = (cy.z - cz.y) / s;
		q.x = 0.25f * s;
		q.y = (cy.x + cx.y) / s;
		q.z = (cz.x + cx.z) / s;
	}
	else if (cy.y > cz.z)
	{
		const float s = sqrtf(1.0f + cy.y - cx.x - cz.z) * 2.0f;
		q.w = (cz.x - cx.z) / s;
		q.x = (cy.x + cx.y) / s;
		q.y = 0.25f * s;
		q.z = (cz.y + cy.z) / s;
	}
	else
	{
		const float s = sqrtf(1.0f + cz.z - cx.x - cy.y) * 2.0f;
		q.w = (cx.y - cy.x) / s;
		q.x = (cz.x + cx.z) / s;
		q.y = (cz.y + cy.z) / s;
		q.z = 0.25f * s;
	}
	return RenQNorm(q);
}

// Critically damped spring (value follows target smoothly, no overshoot).
internal float RenDamp(float current, float target, float *velocity, float smoothTime, float dt)
{
	const float omega = 2.0f / (smoothTime > 1e-4f ? smoothTime : 1e-4f);
	const float x = omega * dt;
	const float e = 1.0f / (1.0f + x + 0.48f * x * x + 0.235f * x * x * x);
	const float change = current - target;
	const float temp = (*velocity + omega * change) * dt;
	*velocity = (*velocity - omega * temp) * e;
	return target + (change + temp) * e;
}

// Under-damped spring for secondary motion (overshoots a little).
internal float RenSpring(float current, float target, float *velocity, float stiffness, float damping, float dt)
{
	const float accel = (target - current) * stiffness - (*velocity) * damping;
	*velocity += accel * dt;
	return current + (*velocity) * dt;
}

#endif
