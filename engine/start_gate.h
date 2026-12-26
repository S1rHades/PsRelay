// PSRelay engine: when a new stream is shown (v2.51).
//
// The first second after connecting is often rough: 16 of 23 logged streams
// had a gap of 100 ms or more in their first 10 s, most of them right at the
// start. PSRelay's own screen now stays up until pictures come steadily, and
// never longer than START_MAX_MS after the first one. Plain C, no Windows
// calls: tests/test_v251.py compiles it.
#pragma once
#include <stdbool.h>

#define START_STEADY_MS 300.0 // pictures this long without a gap
#define START_MAX_MS 1000.0   // shown by now, steady or not

typedef struct
{
	bool open;     // the stream is shown; never closes again
	double since;  // when the first picture came
	double last;   // when the last one arrived
	double steady; // since when they come without a gap
} StartGate;

// Has the wait lasted long enough, with or without a new picture?
static inline bool start_late(const StartGate *g, double now)
{
	return g->since > 0 && now - g->since >= START_MAX_MS;
}

// This thread was busy for `ms` and pictures went by unseen: that isn't a gap.
static inline void start_busy(StartGate *g, double ms)
{
	g->last += ms;
}

// A whole picture came. arrived: off the network. True: show the stream.
static inline bool start_gate(StartGate *g, double arrived, double now, double frame_ms)
{
	double most = frame_ms * 2.5 > 50.0 ? frame_ms * 2.5 : 50.0;
	if(g->since <= 0)
		g->since = now;
	if(g->last <= 0 || arrived - g->last > most)
		g->steady = arrived;
	g->last = arrived;
	if(arrived - g->steady >= START_STEADY_MS || start_late(g, now))
		g->open = true;
	return g->open;
}
