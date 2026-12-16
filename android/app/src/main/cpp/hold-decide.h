// SPDX-License-Identifier: AGPL-3.0-only
// PSRelay: smart frame recovery, the starved-of-frames keyframe asks and the
// decode-queue flush (v2.17), the same decisions as the Windows engine.
// Everything between each pair of markers is copied byte for byte from
// engine/psrelay_engine.c
// (tests/test_android.py checks they stay identical).

#ifndef PSRELAY_HOLD_DECIDE_H
#define PSRELAY_HOLD_DECIDE_H

#include <stdbool.h>

// DECODE_FLUSH_BEGIN (compiled on its own by tests/test_loss_replay.py)
#define DECODE_QUEUE 128 // storage; never more than DECODE_BACKLOG frames are kept waiting
// Decoding has fallen behind when frames wait too long, not when many arrive
// at once: after a Wi-Fi hiccup the network hands over a burst of frames
// together, which decode in a few ms each. v1.41-1.43 dropped any 6 waiting
// frames, so such a burst caused a freeze and a keyframe request (a big
// burst of data: a lag spike). Now waiting frames are dropped only when the
// oldest has waited longer than DECODE_LATE_MS (and at least DECODE_BACKLOG
// are queued): then the PS5 is asked for a fresh keyframe and the last good
// picture stays up until it arrives.
#define DECODE_BACKLOG 6
#define DECODE_LATE_MS 250.0
static bool decode_fell_behind(int queued, double oldest_arrived_ms, double now)
{
	return queued >= DECODE_QUEUE || (queued >= DECODE_BACKLOG && now - oldest_arrived_ms > DECODE_LATE_MS);
}
// DECODE_FLUSH_END

// HOLD_DECIDE_BEGIN (compiled on its own by tests/test_frame_hold.py)
// Smart frame recovery, one frame at a time. After a loss the frames that
// refer to the missing picture decode with smears: keep the last good picture
// while frames are damaged and show the first clean one at once. The cap
// (HOLD_CAP_SMART, HOLD_CAP_STRONG on Strong) stops a long freeze: past it, damaged frames show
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
// the picture choppier. Other apps ask about every 3-4 s.
// v1.84: the hold is ~3 frames (HOLD_CAP_SMART 100 ms, Strong 250 ms; were
// 250 and 500), and the first keyframe ask comes once damage has outlasted
// the round trip + 150 ms, or 700 ms in while packets are still being lost
// (was 1 s). 7 Dec 19:28-19:55 (v1.81, PSN, ~15% ping loss): 181 lost
// packets froze 765 frames (~25 s) on the last good picture and asked for
// only 3 keyframes, while another app on the same line shows the damaged frames
// instead. A short smear the PS5 heals by re-referencing is over
// within about a round trip, so asking after it doesn't spend a keyframe on
// it. The replay (scripts/loss_replay.py) found the short hold is most of the
// gain: asking with no wait mid-loss lost the keyframe in the burst and, on a
// PS5 that ignores corrupt-frame reports, doubled the damaged time; 700 ms
// cost little there and still asks sooner. Retries stay 2.5 s, then 3 s
// apart (61 asks in 9.5 min, 6 Dec, made the picture choppier).
#define HOLD_CAP_SMART 100.0      // ms the last good picture may stay up (Smart)
#define HOLD_CAP_STRONG 100.0     // ...on Strong too (v1.86; was 250: 7 Dec on Strong, 38 lost packets froze 255 frames)
#define HOLD_IDR_AFTER_RTT 150.0  // first ask: damage has lasted the round trip + this
#define HOLD_IDR_LOSING 700.0     // ...and at least this long while packets are still being lost
#define HOLD_IDR_FIRST_GAP 2500.0 // ms between asks: the first retry...
#define HOLD_IDR_MAX_GAP 3000.0   // ...grows 1.5x per unanswered ask up to this
#define HOLD_IDR_MID_LOSS 1000.0  // on-and-off damage: a stretch this long with half its frames damaged asks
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
	double ask_after = rtt + HOLD_IDR_AFTER_RTT;
	if(losing && ask_after < HOLD_IDR_LOSING)
		ask_after = HOLD_IDR_LOSING;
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
// Silence (v1.72). On 6 Dec a path test found the route to the PS5 blacking
// out about every 50-60 s for 7-16 s at a time, stream or not, while a
// reconnect cost 15-65 s. So when nothing at all comes from the PS5 (no frame,
// whole or not, for SILENT_MS) the watch waits, up to silence_limit_ms, and
// keeps the session; once frames come back it asks for a keyframe at once
// (they arrive but can't be decoded) and the freeze clocks start again from
// there. A picture frozen longer than silence_limit_ms + arriving_limit_ms
// in all reconnects whatever happens, so frames trickling in seconds apart
// can't keep a dead stream up.
// Returns PW_ASK (ask for a keyframe), PW_RECONNECT or PW_NONE.
#define PW_NONE 0
#define PW_ASK 1
#define PW_RECONNECT 2
#define STARVE_ASK_MS 1000.0
#define SILENT_MS 1000.0         // nothing at all from the PS5 this long: silence
#define SILENCE_RIDE_OUT_MS 20000.0 // the engine's silence_limit_ms
#define BLACKOUT_MIN_MS 3000.0   // a silence this long restarts the freeze clocks when it ends
typedef struct
{
	double last_ask;
	double gap; // 0: none asked yet in this starved stretch
	double silent_from; // the last frame before the current silence (0: not silent)
	double back_at;     // frames came back after a blackout then
	double last_silence_ms; // how long the last silence lasted (for the log)
} PictureWatch;

static int picture_watch(PictureWatch *w, double now, double last_decoded_in, double last_seen, double last_any,
		double last_shown, double freeze_ms, double arriving_limit_ms, double silence_limit_ms)
{
	double last_in = last_any > last_decoded_in ? last_any : last_decoded_in;
	if(last_in > 0.0 && now - last_in >= SILENT_MS)
	{
		if(w->silent_from <= 0.0)
			w->silent_from = last_in;
		w->gap = 0.0;
		return now - last_in > silence_limit_ms ? PW_RECONNECT : PW_NONE;
	}
	if(w->silent_from > 0.0)
	{
		w->last_silence_ms = now - w->silent_from;
		if(w->last_silence_ms >= BLACKOUT_MIN_MS)
			w->back_at = now;
		w->silent_from = 0.0;
	}
	bool seen = now - last_seen < 1000.0 || now - last_decoded_in < 1000.0; // the PS5 still sends frames
	bool starved = seen && now - last_decoded_in >= STARVE_ASK_MS;
	double frozen_all = last_shown > 0.0 ? now - last_shown : 0.0;
	double frozen = last_shown > 0.0 ? now - (last_shown > w->back_at ? last_shown : w->back_at) : 0.0;
	if(frozen_all > silence_limit_ms + arriving_limit_ms)
		return PW_RECONNECT;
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
