// SPDX-License-Identifier: AGPL-3.0-only
// PSRelay: smart frame recovery and the starved-of-frames keyframe asks, the
// same decisions as the Windows engine. Everything between each pair of
// markers is copied byte for byte from engine/psrelay_engine.c
// (tests/test_android.py checks they stay identical).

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
// got a keyframe and the picture froze until the freeze check reconnected.
// Damage that comes and goes counts as one stretch (v1.71): the stretch lasts
// while damaged frames or losses come less than 1 s apart, and its first ask
// may come 1 s into it even if clean frames came in between. 6 Dec 14:17: on
// and off Wi-Fi loss for 15 s gave clean frames every few hundred ms, each
// one ended the episode, damage never lasted the 1 s and no keyframe was ever
// asked for. A keyframe, or a clean second, ends the stretch and resets the
// backoff.
// v1.72: retries 2.5 s, then 3 s apart (were 1 s, then 1.5 s). 6 Dec 15:16-15:25
// v1.71 asked for 61 keyframes in 9.5 minutes, often several within a few
// seconds at only 1-5% loss: on a ~12 Mbps link each keyframe's burst made
// the picture choppier. PXPlay asks about every 3-4 s.
#define HOLD_IDR_FIRST_GAP 2500.0 // ms between asks: the first retry...
#define HOLD_IDR_MAX_GAP 3000.0   // ...grows 1.5x per unanswered ask up to this
#define HOLD_IDR_MID_LOSS 1000.0  // mid-loss, damage must last this long before the first ask
#define HOLD_TROUBLE_GAP 1000.0   // clean this long (no damage, no loss) ends a stretch of damage
typedef struct
{
	bool holding;       // the last good picture stays on screen
	bool cap_spent;     // a hold reached its cap: damaged frames show until a clean one
	double since;       // when this damage episode began (ms)
	double last_idr_ask;
	double idr_gap;     // wait before the next ask in this episode (0: none asked yet)
	double trouble_since; // the stretch of on-and-off damage this frame is in began (0: none)
	double last_trouble;  // its latest damaged frame or loss
	int trouble_frames, trouble_damaged; // frames in it, and how many of them were damaged
} FrameHold;

static bool hold_decide(FrameHold *h, bool damaged, bool keyframe, double arrival, double frame_ms,
		double cap, double rtt, double last_loss_ms, bool *ask_idr)
{
	*ask_idr = false;
	bool losing = arrival - last_loss_ms <= 400.0;
	if(keyframe)
		h->trouble_since = 0.0;
	else if(damaged || losing)
	{
		double bad = damaged ? arrival : last_loss_ms;
		if(h->trouble_since <= 0.0 || bad - h->last_trouble > HOLD_TROUBLE_GAP)
		{
			h->trouble_since = bad;
			h->trouble_frames = h->trouble_damaged = 0;
		}
		if(bad > h->last_trouble)
			h->last_trouble = bad;
	}
	else if(h->trouble_since > 0.0 && arrival - h->last_trouble > HOLD_TROUBLE_GAP)
		h->trouble_since = 0.0;
	if(h->trouble_since > 0.0)
	{
		h->trouble_frames++;
		h->trouble_damaged += damaged && !keyframe;
	}
	if(keyframe || !damaged)
	{
		h->cap_spent = false;
		if(keyframe || h->trouble_since <= 0.0)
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
	if(losing && ask_after < HOLD_IDR_MID_LOSS)
		ask_after = HOLD_IDR_MID_LOSS;
	// a stretch of on-and-off damage that has lasted the mid-loss wait asks
	// too, when at least half its frames were damaged (short smears the PS5
	// heals by re-referencing don't need a keyframe's burst of data; v1.71
	// asked at a third)
	bool stretch = h->trouble_since > 0.0 && arrival - h->trouble_since >= HOLD_IDR_MID_LOSS
			&& h->trouble_damaged * 2 >= h->trouble_frames;
	double gap = h->idr_gap > 0.0 ? h->idr_gap : HOLD_IDR_FIRST_GAP;
	if(damaged && !keyframe && (held >= ask_after || stretch) && arrival - h->last_idr_ask >= gap)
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

// PICTURE_WATCH_BEGIN (compiled on its own by the loss replay, scripts/loss_replay.py)
// Starved of frames (v1.71). A frame FEC can't rebuild, or one whose
// reference is missing, never reaches the decoder. 6 Dec 14:17 (15% loss) and
// 14:19 (~75%): every frame failed, so nothing was decoded, hold_decide never
// ran, no keyframe was asked for, and the freeze check saw "no video arriving"
// and reconnected after 6 s (25-60 s through PSN, and the next one failed)
// while libchiaki logged a new frame every 33 ms. Now:
//  - frames the PS5 still sends (10 or more a second) count as arriving,
//    whole or not (psrelay_frames_seen), so the freeze check asks for keyframes up to
//    FREEZE_ARRIVING_LIMIT_MS before it reconnects;
//  - once no frame has reached the decoder for 1 s while frames keep coming,
//    a keyframe is asked for, then after 2.5 s, then every 3 s (hold_decide's
//    cadence), without waiting for a decoded frame to carry the request.
// Returns PW_ASK (ask for a keyframe), PW_RECONNECT or PW_NONE.
#define PW_NONE 0
#define PW_ASK 1
#define PW_RECONNECT 2
#define STARVE_ASK_MS 1000.0
typedef struct
{
	double last_ask;
	double gap; // 0: none asked yet in this starved stretch
} PictureWatch;

static int picture_watch(PictureWatch *w, double now, double last_decoded_in, double last_seen,
		double last_shown, double freeze_ms, double arriving_limit_ms)
{
	bool seen = now - last_seen < 1000.0 || now - last_decoded_in < 1000.0; // the PS5 still sends frames
	bool starved = seen && now - last_decoded_in >= STARVE_ASK_MS;
	double frozen = last_shown > 0.0 ? now - last_shown : 0.0;
	if(frozen > freeze_ms && !(seen && frozen <= arriving_limit_ms))
		return PW_RECONNECT;
	if(!starved && frozen <= freeze_ms)
	{
		w->gap = 0.0;
		return PW_NONE;
	}
	if(!seen)
		return PW_NONE;
	double gap = w->gap > 0.0 ? w->gap : HOLD_IDR_FIRST_GAP;
	if(now - w->last_ask < gap)
		return PW_NONE;
	w->last_ask = now;
	w->gap = w->gap <= 0.0 ? HOLD_IDR_FIRST_GAP : (w->gap * 1.5 < HOLD_IDR_MAX_GAP ? w->gap * 1.5 : HOLD_IDR_MAX_GAP);
	return PW_ASK;
}
// PICTURE_WATCH_END

#endif
