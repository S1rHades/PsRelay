// SPDX-License-Identifier: AGPL-3.0-only
// PSRelay: smart frame recovery, the same decision as the Windows engine.
// Everything between the markers is copied byte for byte from
// engine/psrelay_engine.c (tests/test_android.py checks it stays identical).

#ifndef PSRELAY_HOLD_DECIDE_H
#define PSRELAY_HOLD_DECIDE_H

#include <stdbool.h>

// HOLD_DECIDE_BEGIN (compiled on its own by tests/test_frame_hold.py)
// Smart frame recovery, one frame at a time. After a loss the frames that
// refer to the missing picture decode with smears: keep the last good picture
// while frames are damaged and show the first clean one at once. The cap
// (1/4 s, 1/2 s on Strong) stops a long freeze: past it, damaged frames show
// until a clean frame or keyframe (v1.55: before, each damaged frame after the
// cap started a fresh hold, a ~4 fps slideshow while damage lasted).
// A keyframe is asked for once damage clearly lasts: after the round trip +
// 250 ms, or just before the cap ends the hold, whichever comes first (v1.55:
// on PSN, round trip + 250 ms came after the 250 ms cap, so it never asked);
// at most every 3 s, and not while packets are still being lost (the
// keyframe's burst would be lost too and deepen the collapse, 2 Dec).
typedef struct
{
	bool holding;       // the last good picture stays on screen
	bool cap_spent;     // a hold reached its cap: damaged frames show until a clean one
	double since;       // when this damage episode began (ms)
	double last_idr_ask;
} FrameHold;

static bool hold_decide(FrameHold *h, bool damaged, bool keyframe, double arrival, double frame_ms,
		double cap, double rtt, double last_loss_ms, bool *ask_idr)
{
	*ask_idr = false;
	if(keyframe || !damaged)
		h->cap_spent = false;
	if(damaged && !keyframe && !h->holding && !h->cap_spent)
	{
		h->since = arrival;
		h->holding = true;
	}
	if(!h->holding && !h->cap_spent)
		return false;
	double held = arrival - h->since;
	double ask_after = rtt + 250.0 < cap - frame_ms ? rtt + 250.0 : cap - frame_ms;
	// v1.69: damage lasting 1.5 s (a long loss burst: every frame failing,
	// 5 Dec) asks again even while loss goes on, every 1.5 s: waiting for the
	// loss to end left the picture frozen until the 6-s freeze check
	// reconnected (25-35 s through PSN).
	bool lasting = held >= 1500.0 && arrival - h->last_idr_ask > 1500.0;
	if(damaged && !keyframe && ((held >= ask_after && arrival - h->last_idr_ask > 3000.0 && arrival - last_loss_ms > 400.0) || lasting))
	{
		h->last_idr_ask = arrival;
		*ask_idr = true;
	}
	if(!h->holding)
		return false; // past the cap: shown
	if(keyframe || (!damaged && held >= frame_ms * 0.5))
	{
		h->holding = false;
		return false;
	}
	if(held >= cap)
	{
		h->holding = false;
		h->cap_spent = damaged;
		return false;
	}
	return true;
}
// HOLD_DECIDE_END

#endif
