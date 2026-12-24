// PSRelay engine: drawing the Control Center while the picture is frozen (v2.22).
//
// The render thread draws when a new picture arrives, and the Control Center
// is drawn over it. With no new pictures (a frozen stream: the case where the
// menu's Reconnect and End stream matter most) the menu opened but never
// appeared. Now the last picture is drawn again under it, only while nothing
// new has been drawn for two frame times, so a live stream draws exactly as
// before. Plain C, no Windows calls: tests/test_cc_redraw.py compiles it.
#pragma once
#include <stdbool.h>

// How long after opening or closing the menu it keeps sliding (cc_slide: 180 ms).
#define CC_REDRAW_SLIDE_MS 250.0

// Does the menu need drawing again over the last picture now?
//   on_screen: the menu is open or still sliding away
//   changed: its contents changed since it was last drawn (cc_dirty)
//   since_anim_ms: time since it started opening or closing
//   since_drawn_ms: time since a new picture was last drawn
static inline bool cc_redraw_needed(bool on_screen, bool changed, bool closing, double since_anim_ms,
		double since_drawn_ms, double frame_ms)
{
	if(!on_screen || frame_ms <= 0)
		return false;
	if(since_drawn_ms < 2.0 * frame_ms)
		return false; // pictures are arriving: the next one draws the menu
	return changed || closing || since_anim_ms < CC_REDRAW_SLIDE_MS;
}

// When the redraw may happen: at most one per frame time.
static inline double cc_redraw_due(double last_redraw_ms, double frame_ms)
{
	return last_redraw_ms + frame_ms;
}

// Is the game blurred behind the menu (v2.35, cc_blur.h)? Not while Sharpness
// is being changed, or for 2 s after (the mouse has no "done"): its effect has
// to be seen. With FSR off there is none.
//   changing: Sharpness is the setting being changed with left/right
static inline bool cc_blur_wanted(bool open, bool fsr_on, bool changing, double since_sharp_ms)
{
	return open && !(fsr_on && (changing || since_sharp_ms < 2000.0));
}
