// Sound balance (v2.40, Settings > Controller and sound): the PS5's sound with
// quiet parts louder (night) or voices clearer (voices). Pure C, compiled on its
// own by tests/test_v240_controller.py. Normal never runs any of this.
#pragma once

#include <math.h>
#include <stdint.h>
#include <string.h>

enum { SOUND_NORMAL = 0, SOUND_NIGHT = 1, SOUND_VOICES = 2 };

typedef struct { float b0, b1, b2, a1, a2; } SoundBand;

typedef struct
{
	uint32_t rate;       // the bands are made for this rate
	SoundBand band[2];   // voices: less bass, more of 2.5 kHz
	float z[2][2][2];    // [band][channel][state]
	float env, gain;     // night: how loud it is now, and what it is turned to
} SoundShape;

// Audio EQ Cookbook (Bristow-Johnson): a low shelf and a peak.
static inline SoundBand sound_band(int peak, float hz, float db, uint32_t rate)
{
	float A = powf(10.0f, db / 40.0f), w = 6.2831853f * hz / (float)rate, c = cosf(w), s = sinf(w);
	float a = s / 2.0f / (peak ? 0.9f : 0.707f), r = 2.0f * sqrtf(A) * a, n;
	SoundBand b;
	if(peak)
	{
		n = 1.0f + a / A;
		b = (SoundBand){ (1.0f + a * A) / n, -2.0f * c / n, (1.0f - a * A) / n, -2.0f * c / n, (1.0f - a / A) / n };
	}
	else
	{
		n = (A + 1) + (A - 1) * c + r;
		b = (SoundBand){ A * ((A + 1) - (A - 1) * c + r) / n, 2 * A * ((A - 1) - (A + 1) * c) / n, A * ((A + 1) - (A - 1) * c - r) / n,
			-2 * ((A - 1) + (A + 1) * c) / n, ((A + 1) + (A - 1) * c - r) / n };
	}
	return b;
}

static inline int16_t sound_clip(float v)
{
	return (int16_t)(v > 32767.0f ? 32767.0f : v < -32768.0f ? -32768.0f : v);
}

// Night: 3:1 above -30 dB, 9 dB up overall. A whisper (-36 dB) gains 9 dB; full volume loses 11.
static inline float sound_night_gain(float level)
{
	float db = 20.0f * log10f(level / 32768.0f + 1e-6f), over = db + 30.0f;
	return powf(10.0f, (9.0f - (over > 0.0f ? over * 2.0f / 3.0f : 0.0f)) / 20.0f);
}

static inline void sound_shape(SoundShape *s, int mode, int16_t *buf, size_t frames, uint32_t channels, uint32_t rate)
{
	if(mode == SOUND_NORMAL || channels < 1 || channels > 2 || !rate)
		return;
	if(s->rate != rate)
	{
		memset(s, 0, sizeof(*s));
		s->rate = rate;
		s->gain = 1.0f;
		s->band[0] = sound_band(0, 220.0f, -7.0f, rate);
		s->band[1] = sound_band(1, 2500.0f, 5.0f, rate);
	}
	if(mode == SOUND_VOICES)
	{
		for(size_t i = 0; i < frames * channels; i++)
		{
			float v = buf[i];
			for(int b = 0; b < 2; b++)
			{
				const SoundBand *k = &s->band[b];
				float *z = s->z[b][i % channels], y = k->b0 * v + z[0];
				z[0] = k->b1 * v - k->a1 * y + z[1];
				z[1] = k->b2 * v - k->a2 * y;
				v = y;
			}
			buf[i] = sound_clip(v);
		}
		return;
	}
	// The gain moves in steps of 48 frames (1 ms), in a straight line between them.
	for(size_t at = 0; at < frames; at += 48)
	{
		size_t n = frames - at < 48 ? frames - at : 48;
		int16_t *p = buf + at * channels;
		float top = 0.0f;
		for(size_t i = 0; i < n * channels; i++)
			top = fmaxf(top, fabsf((float)p[i]));
		s->env += (top - s->env) * (top > s->env ? 0.5f : 0.006f); // up in 2 ms, down in about 170
		float to = sound_night_gain(s->env), step = (to - s->gain) / (float)n;
		for(size_t i = 0; i < n; i++)
		{
			s->gain += step;
			for(uint32_t c = 0; c < channels; c++)
				p[i * channels + c] = sound_clip((float)p[i * channels + c] * s->gain);
		}
	}
}
