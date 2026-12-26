// PSRelay engine: when a lost controller is said over the game (v2.53).
//
// The PS5 can't tell that the last controller is gone, so nothing pauses. Said
// once, after PAD_GONE_MS: moving from Bluetooth to a cable takes less. Plain
// C, no Windows calls: tests/test_v253.py compiles it.
#pragma once
#include <stdbool.h>

#define PAD_GONE_MS 1500.0

typedef struct
{
	bool had;       // there was a controller
	bool told;      // "disconnected" was said
	double gone_at; // since when there is none
} PadGone;

// 1: say it's gone; -1: say it's back; 0: nothing. playing: the game is shown.
static inline int pad_gone(PadGone *g, bool any, bool playing, double now)
{
	if(any)
	{
		int back = g->told ? -1 : 0;
		*g = (PadGone){ .had = true };
		return back;
	}
	if(!g->had || g->told)
		return 0;
	if(g->gone_at <= 0)
		g->gone_at = now;
	if(!playing || now - g->gone_at <= PAD_GONE_MS)
		return 0;
	g->told = true;
	return 1;
}
