// Newest picture first (v2.56): on a driver without mailbox, the screen takes
// the newest finished picture at each refresh (Vulkan's FIFO_LATEST_READY)
// instead of every picture waiting its turn behind the one before.
//
// The price is evenness: with nothing queued, a picture that is ready just
// after its refresh leaves the old one up for two, and the one after can
// replace it unseen. So it's off by default, and this watch turns it off for
// the stream when more than one picture in ten comes out uneven over 10 s.
//
// Pure C with no Windows or Vulkan types, so tests/test_newest.py compiles
// and checks these rules on Linux.
#ifndef PSRELAY_NEWEST_H
#define PSRELAY_NEWEST_H

#include <math.h>
#include <stdbool.h>

#define NEWEST_WINDOW 600 // pictures: 10 s at 60 fps
#define NEWEST_UNEVEN_MAX (NEWEST_WINDOW / 10)

typedef struct {
	double ready, arrived; // the picture before (0: none, after a pause)
	int judged, uneven;    // this window
	bool last_uneven;
} NewestWatch;

// The menu, a minimised window or a new swapchain: judge from the next picture on.
static inline void newest_pause(NewestWatch *w)
{
	w->ready = 0;
	w->last_uneven = false;
}

// A picture finished drawing at `ready`, having come off the network at
// `arrived`; `vblank` is any one refresh of the screen, `refresh_ms` the time
// between two (0: unknown). True once motion has been too uneven.
static inline bool newest_uneven_too_often(NewestWatch *w, double ready, double arrived, double vblank, double refresh_ms)
{
	double was_ready = w->ready, was_arrived = w->arrived;
	w->ready = ready;
	w->arrived = arrived;
	w->last_uneven = false;
	if(was_ready <= 0 || refresh_ms <= 0)
		return false;
	// How many refreshes apart the two pictures reach the screen, and how many
	// their arrival called for: a gap the network made isn't counted here.
	double shown = floor((ready - vblank) / refresh_ms) - floor((was_ready - vblank) / refresh_ms);
	double due = (arrived - was_arrived) / refresh_ms;
	w->last_uneven = shown > ceil(due - 0.25) || (shown < 1 && due > 0.5);
	w->uneven += w->last_uneven;
	if(++w->judged < NEWEST_WINDOW)
		return false;
	bool off = w->uneven > NEWEST_UNEVEN_MAX;
	w->judged = w->uneven = 0;
	return off;
}

#endif
