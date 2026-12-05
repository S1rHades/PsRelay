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
// on PSN, round trip + 250 ms came after the 250 ms cap, so it never asked).
// While packets are still being lost the first ask waits until damage has
// lasted 1 s (a short burst's keyframe would be lost too, 2 Dec). Then, as
// long as frames stay damaged (also past the cap), it asks again with a
// gap of 1 s, then every 1.5 s (v1.69 asked from 1.5 s in; asking at 1 s
// shortens a sustained burst's damage). Before v1.69 it waited for 400 ms
// without loss and at most every 3 s, so a sustained 10-20% loss burst never
// got a keyframe and the picture froze until the freeze check reconnected. A keyframe or a clean frame
// resets the backoff.
#define HOLD_IDR_FIRST_GAP 1000.0 // ms between asks: the first retry...
#define HOLD_IDR_MAX_GAP 1500.0   // ...grows 1.5x per unanswered ask up to this (v1.69 cadence)
#define HOLD_IDR_MID_LOSS 1000.0  // mid-loss, damage must last this long before the first ask
typedef struct
{
	bool holding;       // the last good picture stays on screen
	bool cap_spent;     // a hold reached its cap: damaged frames show until a clean one
	double since;       // when this damage episode began (ms)
	double last_idr_ask;
	double idr_gap;     // wait before the next ask in this episode (0: none asked yet)
} FrameHold;

static bool hold_decide(FrameHold *h, bool damaged, bool keyframe, double arrival, double frame_ms,
		double cap, double rtt, double last_loss_ms, bool *ask_idr)
{
	*ask_idr = false;
	if(keyframe || !damaged)
	{
		h->cap_spent = false;
		h->idr_gap = 0.0;
	}
	if(damaged && !keyframe && !h->holding && !h->cap_spent)
	{
		h->since = arrival;
		h->holding = true;
	}
	if(!h->holding && !h->cap_spent)
		return false;
	double held = arrival - h->since;
	double ask_after = rtt + 250.0 < cap - frame_ms ? rtt + 250.0 : cap - frame_ms;
	if(arrival - last_loss_ms <= 400.0 && ask_after < HOLD_IDR_MID_LOSS)
		ask_after = HOLD_IDR_MID_LOSS;
	double gap = h->idr_gap > 0.0 ? h->idr_gap : HOLD_IDR_FIRST_GAP;
	if(damaged && !keyframe && held >= ask_after && arrival - h->last_idr_ask >= gap)
	{
		h->last_idr_ask = arrival;
		*ask_idr = true;
		h->idr_gap = h->idr_gap <= 0.0 ? HOLD_IDR_FIRST_GAP
				: (h->idr_gap * 1.5 < HOLD_IDR_MAX_GAP ? h->idr_gap * 1.5 : HOLD_IDR_MAX_GAP);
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
