// SPDX-License-Identifier: AGPL-3.0-only
package com.metallic.chiaki.stream

// PSRelay v1.67: FSR 1.0's two passes, the same shader code the Windows engine
// runs (engine/psrelay_engine.c: easu_glsl and rcas_body, minus libplacebo's
// "//!" header lines). tests/test_android.py checks they stay identical.
// Ported from AMD FidelityFX FSR 1 (ffx_fsr1.h), Copyright (c) 2021 Advanced
// Micro Devices, Inc., MIT licence (engine/LICENSE-FidelityFX-FSR.txt).
internal object FsrShaders
{
	const val EASU = """vec3 easu_t(vec2 fp, vec2 off) { return HOOKED_tex((fp + off + vec2(0.5)) * HOOKED_pt).rgb; }
float easu_l(vec3 c) { return c.b * 0.5 + (c.r * 0.5 + c.g); }
void easu_tap(inout vec3 aC, inout float aW, vec2 off, vec2 dir, vec2 len, float lob, float clp, vec3 c) {
  vec2 v;
  v.x = (off.x * ( dir.x)) + (off.y * dir.y);
  v.y = (off.x * (-dir.y)) + (off.y * dir.x);
  v *= len;
  float d2 = min(v.x * v.x + v.y * v.y, clp);
  float wB = (2.0 / 5.0) * d2 - 1.0;
  float wA = lob * d2 - 1.0;
  wB *= wB;
  wA *= wA;
  wB = (25.0 / 16.0) * wB - (25.0 / 16.0 - 1.0);
  float w = wB * wA;
  aC += c * w;
  aW += w;
}
void easu_set(inout vec2 dir, inout float len, float w, float lA, float lB, float lC, float lD, float lE) {
  float dc = lD - lC;
  float cb = lC - lB;
  float lenX = max(abs(dc), abs(cb));
  float dirX = lD - lB;
  dir.x += dirX * w;
  lenX = clamp(abs(dirX) / max(lenX, 1e-6), 0.0, 1.0);
  lenX *= lenX;
  len += lenX * w;
  float ec = lE - lC;
  float ca = lC - lA;
  float lenY = max(abs(ec), abs(ca));
  float dirY = lE - lA;
  dir.y += dirY * w;
  lenY = clamp(abs(dirY) / max(lenY, 1e-6), 0.0, 1.0);
  lenY *= lenY;
  len += lenY * w;
}
vec4 hook() {
  vec2 pp = HOOKED_pos * HOOKED_size - vec2(0.5);
  vec2 fp = floor(pp);
  pp -= fp;
  vec3 b = easu_t(fp, vec2( 0.0, -1.0)), c = easu_t(fp, vec2( 1.0, -1.0));
  vec3 e = easu_t(fp, vec2(-1.0,  0.0)), f = easu_t(fp, vec2( 0.0,  0.0));
  vec3 g = easu_t(fp, vec2( 1.0,  0.0)), h = easu_t(fp, vec2( 2.0,  0.0));
  vec3 i = easu_t(fp, vec2(-1.0,  1.0)), j = easu_t(fp, vec2( 0.0,  1.0));
  vec3 k = easu_t(fp, vec2( 1.0,  1.0)), l = easu_t(fp, vec2( 2.0,  1.0));
  vec3 n = easu_t(fp, vec2( 0.0,  2.0)), o = easu_t(fp, vec2( 1.0,  2.0));
  float bL = easu_l(b), cL = easu_l(c), eL = easu_l(e), fL = easu_l(f), gL = easu_l(g), hL = easu_l(h);
  float iL = easu_l(i), jL = easu_l(j), kL = easu_l(k), lL = easu_l(l), nL = easu_l(n), oL = easu_l(o);
  vec2 dir = vec2(0.0);
  float len = 0.0;
  easu_set(dir, len, (1.0 - pp.x) * (1.0 - pp.y), bL, eL, fL, gL, jL);
  easu_set(dir, len, pp.x * (1.0 - pp.y), cL, fL, gL, hL, kL);
  easu_set(dir, len, (1.0 - pp.x) * pp.y, fL, iL, jL, kL, nL);
  easu_set(dir, len, pp.x * pp.y, gL, jL, kL, lL, oL);
  vec2 dir2 = dir * dir;
  float dirR = dir2.x + dir2.y;
  bool zro = dirR < (1.0 / 32768.0);
  dirR = inversesqrt(max(dirR, 1e-30));
  dirR = zro ? 1.0 : dirR;
  dir.x = zro ? 1.0 : dir.x;
  dir *= vec2(dirR);
  len = len * 0.5;
  len *= len;
  float stretch = (dir.x * dir.x + dir.y * dir.y) / max(max(abs(dir.x), abs(dir.y)), 1e-6);
  vec2 len2 = vec2(1.0 + (stretch - 1.0) * len, 1.0 - 0.5 * len);
  float lob = 0.5 + ((1.0 / 4.0 - 0.04) - 0.5) * len;
  float clp = 1.0 / lob;
  vec3 min4 = min(min(f, g), min(j, k));
  vec3 max4 = max(max(f, g), max(j, k));
  vec3 aC = vec3(0.0);
  float aW = 0.0;
  easu_tap(aC, aW, vec2( 0.0, -1.0) - pp, dir, len2, lob, clp, b);
  easu_tap(aC, aW, vec2( 1.0, -1.0) - pp, dir, len2, lob, clp, c);
  easu_tap(aC, aW, vec2(-1.0,  1.0) - pp, dir, len2, lob, clp, i);
  easu_tap(aC, aW, vec2( 0.0,  1.0) - pp, dir, len2, lob, clp, j);
  easu_tap(aC, aW, vec2( 0.0,  0.0) - pp, dir, len2, lob, clp, f);
  easu_tap(aC, aW, vec2(-1.0,  0.0) - pp, dir, len2, lob, clp, e);
  easu_tap(aC, aW, vec2( 1.0,  1.0) - pp, dir, len2, lob, clp, k);
  easu_tap(aC, aW, vec2( 2.0,  1.0) - pp, dir, len2, lob, clp, l);
  easu_tap(aC, aW, vec2( 2.0,  0.0) - pp, dir, len2, lob, clp, h);
  easu_tap(aC, aW, vec2( 1.0,  0.0) - pp, dir, len2, lob, clp, g);
  easu_tap(aC, aW, vec2( 1.0,  2.0) - pp, dir, len2, lob, clp, o);
  easu_tap(aC, aW, vec2( 0.0,  2.0) - pp, dir, len2, lob, clp, n);
  vec3 pix = min(max4, max(min4, aC / aW));
  return vec4(pix, HOOKED_tex(HOOKED_pos).a);
}
"""

	const val RCAS = """#define FSR_RCAS_LIMIT (0.25 - (1.0 / 16.0))
vec4 hook() {
  vec3 b = HOOKED_texOff(vec2( 0.0, -1.0)).rgb;
  vec3 d = HOOKED_texOff(vec2(-1.0,  0.0)).rgb;
  vec4 ee = HOOKED_texOff(vec2( 0.0,  0.0));
  vec3 e = ee.rgb;
  vec3 f = HOOKED_texOff(vec2( 1.0,  0.0)).rgb;
  vec3 h = HOOKED_texOff(vec2( 0.0,  1.0)).rgb;
  float bL = b.b * 0.5 + (b.r * 0.5 + b.g);
  float dL = d.b * 0.5 + (d.r * 0.5 + d.g);
  float eL = e.b * 0.5 + (e.r * 0.5 + e.g);
  float fL = f.b * 0.5 + (f.r * 0.5 + f.g);
  float hL = h.b * 0.5 + (h.r * 0.5 + h.g);
  float nz = 0.25 * bL + 0.25 * dL + 0.25 * fL + 0.25 * hL - eL;
  float range = max(max(max(bL, dL), max(eL, fL)), hL) - min(min(min(bL, dL), min(eL, fL)), hL);
  nz = clamp(abs(nz) / max(range, 1e-5), 0.0, 1.0);
  nz = -0.5 * nz + 1.0;
  vec3 mn4 = min(min(min(b, d), f), h);
  vec3 mx4 = max(max(max(b, d), f), h);
  vec2 peakC = vec2(1.0, -4.0);
  vec3 hitMin = min(mn4, e) / max(4.0 * mx4, vec3(1e-5));
  vec3 hitMax = (peakC.x - max(mx4, e)) / min(4.0 * mn4 + peakC.y, vec3(-1e-5));
  vec3 lobeRGB = max(-hitMin, hitMax);
  float lobe = max(-FSR_RCAS_LIMIT, min(max(max(lobeRGB.r, lobeRGB.g), lobeRGB.b), 0.0)) * SHARPNESS;
#if DENOISE
  lobe *= nz;
#endif
  float rcpL = 1.0 / (4.0 * lobe + 1.0);
  vec3 c = (lobe * b + lobe * d + lobe * h + lobe * f + e) * rcpL;
  return vec4(c, ee.a);
}
"""
}
