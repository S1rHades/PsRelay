// Frame generation (v1.94): an in-between picture between two of the PS5's
// frames, so a 30 fps stream moves like 60 on a 60 Hz screen (and 60 like
// 120 on a 120 Hz one). Asobi sells the same idea as "Linear" frame
// generation. Here the in-between is a 50/50 blend of the previous and the
// new frame, drawn by libplacebo's frame mixer (each frame upscaled once and
// kept, then blended), so the cost is one extra blend per frame, not a
// second upscale.
//
// The price is lag: the blend needs the new frame, so the new frame itself
// is shown half a frame later (about 17 ms at 30 fps). That's why it's off
// by default and the player turns it on (Settings > Streaming > Picture
// tuning > Frame generation).
//
// Pure C with no Windows or libplacebo types, so tests/test_framegen.py
// compiles and checks these rules on Linux.
#ifndef PSRELAY_FRAMEGEN_H
#define PSRELAY_FRAMEGEN_H

#include <stdbool.h>

// The screen must show at least two pictures per stream frame, with a little
// slack for 59.94 Hz screens and the like.
#define FG_MIN_RATIO 1.9

// A frame arriving later than this many frame times after the previous one
// follows a gap (a held, damaged or lost frame, a minimised window): there is
// no motion between the two to fill in, and blending a stale picture into the
// new one would only ghost. Shown straight away instead.
#define FG_MAX_GAP 1.6

// Where the in-between sits: halfway (timestamps -0.5 and +0.5 for the
// previous and the new frame, in frame times).
#define FG_MID 0.5f

typedef enum {
	FG_OFF = 0,          // not asked for
	FG_ON,               // generating
	FG_DISPLAY_TOO_SLOW, // asked for, but the screen can't show the extra pictures
	FG_GPU_TOO_SLOW,     // asked for, turned off for this stream: drawing couldn't keep up
} FgMode;

// Whether a screen refreshing at display_hz can show an in-between picture
// for a stream at fps. An unknown refresh (0) counts as 60 Hz, Windows'
// own default.
static inline bool fg_display_ok(double display_hz, int fps)
{
	if(display_hz <= 0)
		display_hz = 60.0;
	if(fps <= 0)
		fps = 60;
	return display_hz >= FG_MIN_RATIO * fps;
}

static inline FgMode fg_mode(bool asked, double display_hz, int fps)
{
	if(!asked)
		return FG_OFF;
	return fg_display_ok(display_hz, fps) ? FG_ON : FG_DISPLAY_TOO_SLOW;
}

// Blend this new frame with the one shown before it? Only when the previous
// frame was shown, arrived about one frame time earlier, and nothing else
// (the Control Center's blurred menu) is drawn instead of the picture.
static inline bool fg_should_blend(FgMode mode, bool have_prev, double prev_arrival_ms, double arrival_ms,
		double frame_ms, bool menu_open)
{
	if(mode != FG_ON || !have_prev || menu_open || frame_ms <= 0)
		return false;
	double gap = arrival_ms - prev_arrival_ms;
	return gap > 0 && gap < frame_ms * FG_MAX_GAP;
}

// When the new frame itself is shown: half a frame after the in-between.
static inline double fg_real_due(double blended_at_ms, double frame_ms)
{
	return blended_at_ms + frame_ms * 0.5;
}

// The two frames' timestamps for libplacebo's mixer, in frame times relative
// to the picture being drawn: the in-between (t = FG_MID) or the new frame
// itself (t = 1: the previous frame weighs nothing, and the new one comes
// from the mixer's cache, already upscaled).
static inline void fg_timestamps(float t, float out[2])
{
	out[0] = -t;
	out[1] = 1.0f - t;
}

static inline const char *fg_mode_name(FgMode m)
{
	return m == FG_ON ? "on" : m == FG_DISPLAY_TOO_SLOW ? "off (screen too slow)" : m == FG_GPU_TOO_SLOW ? "off (graphics chip too slow)" : "off";
}

#endif
