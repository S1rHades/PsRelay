// Latency instrumentation (v1.71): where each frame's time goes on this PC,
// and an in-stream button-to-picture probe. Plain C with no Windows or GPU
// calls, so tests/test_latency.py compiles and checks it on its own.
//
// Every frame that reaches the screen carries timestamps (ms, one clock):
//
//   first      the first packet of the frame came out of libchiaki's reorder
//              queue (patched videoreceiver.c: psrelay_frame_first_us)
//   complete   the whole frame was assembled (FEC done): video_sample_cb
//   dec_start  the decode thread took it from the decode queue
//   decoded    FFmpeg handed back the picture (with hardware decoding this
//              is when the GPU decode was queued, not finished)
//   taken      the render thread picked it up
//   present    the render thread started drawing it (after any pacing wait)
//   submitted  drawing was recorded and handed to the GPU
//   presented  the swap returned (the picture is queued for the display)
//
// Stages are the differences between neighbours, and "total" is first ->
// presented. What comes after "presented" (the wait for the display's next
// refresh, the monitor's own processing) isn't visible to the engine; the
// phone-camera test in docs/latency-test.md measures it.
//
// Costs: one row of 8 floats per shown frame and a sort of at most
// LAT_WINDOW floats per stage every 5 s. No allocation, no locks: each
// LatWindow belongs to one thread (the render thread).

#ifndef PSRELAY_LATENCY_H
#define PSRELAY_LATENCY_H

#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

enum { LAT_NET, LAT_QUEUE, LAT_DECODE, LAT_WAIT, LAT_PACE, LAT_DRAW, LAT_SWAP, LAT_TOTAL, LAT_STAGES };
static const char *const lat_stage_names[LAT_STAGES] = {
	"net", "queue", "decode", "wait", "pace", "draw", "swap", "total",
};

typedef struct {
	double first, complete, dec_start, decoded, taken, present, submitted, presented;
	uint32_t bytes;     // the frame's compressed size
	double press;       // latency probe: the button press this picture answers (0: none)
} LatTimes;

// A frame's stages; false if the timestamps don't make sense (a clock step,
// a missing stamp), so one odd frame never skews the figures.
static bool lat_stages(const LatTimes *t, float out[LAT_STAGES])
{
	const double s[] = { t->first, t->complete, t->dec_start, t->decoded, t->taken, t->present, t->submitted, t->presented };
	for(int i = 0; i < 8; i++)
		if(s[i] <= 0)
			return false;
	for(int i = 0; i < 7; i++)
	{
		double d = s[i + 1] - s[i];
		if(d < -0.05 || d > 5000.0) // (a few µs of rounding between threads is fine)
			return false;
		out[i] = d < 0 ? 0.0f : (float)d;
	}
	out[LAT_TOTAL] = (float)(t->presented - t->first);
	return true;
}

#define LAT_WINDOW 1024 // 5 s at up to 200 fps
typedef struct {
	float v[LAT_STAGES][LAT_WINDOW];
	int n;
	int skipped; // frames with timestamps that didn't make sense
} LatWindow;

static void lat_add(LatWindow *w, const LatTimes *t)
{
	float st[LAT_STAGES];
	if(!lat_stages(t, st))
	{
		w->skipped++;
		return;
	}
	if(w->n >= LAT_WINDOW)
		return;
	for(int i = 0; i < LAT_STAGES; i++)
		w->v[i][w->n] = st[i];
	w->n++;
}

static int lat_cmp(const void *a, const void *b)
{
	float x = *(const float *)a, y = *(const float *)b;
	return x < y ? -1 : x > y;
}

// Nearest-rank percentile of a sorted array.
static float lat_pct(const float *sorted, int n, double p)
{
	if(n <= 0)
		return 0;
	int k = (int)(p * n + 0.999999) - 1;
	if(k < 0)
		k = 0;
	if(k >= n)
		k = n - 1;
	return sorted[k];
}

// "n=300 skipped=0 total=31.2/38.0/52.4 net=4.1/9.8/20.0 ..." (median / 95th
// percentile / worst, in ms), then the window starts again. Returns the
// length written, 0 when the window is empty.
static int lat_format(LatWindow *w, char *out, size_t cap, float *total_p50)
{
	if(w->n == 0 || cap == 0)
	{
		if(cap)
			out[0] = 0;
		return 0;
	}
	int len = snprintf(out, cap, "n=%d skipped=%d", w->n, w->skipped);
	// total first: it's the figure people read.
	static const int order[LAT_STAGES] = { LAT_TOTAL, LAT_NET, LAT_QUEUE, LAT_DECODE, LAT_WAIT, LAT_PACE, LAT_DRAW, LAT_SWAP };
	for(int j = 0; j < LAT_STAGES && len > 0 && (size_t)len < cap; j++)
	{
		int i = order[j];
		qsort(w->v[i], (size_t)w->n, sizeof(float), lat_cmp);
		float p50 = lat_pct(w->v[i], w->n, 0.50), p95 = lat_pct(w->v[i], w->n, 0.95), mx = w->v[i][w->n - 1];
		if(i == LAT_TOTAL && total_p50)
			*total_p50 = p50;
		len += snprintf(out + len, cap - (size_t)len, " %s=%.1f/%.1f/%.1f", lat_stage_names[i], p50, p95, mx);
	}
	w->n = 0;
	w->skipped = 0;
	return len;
}

// ---------------------------------------------------------------------------
// Button-to-picture probe (latency test mode). On a still screen (the PS5's
// home screen or a settings menu) the console sends tiny frames; the first
// frame after a button press that moves the focus is much bigger. So the
// time from the press (when the engine sent it to the PS5) to the first
// packet of that bigger frame is the round trip through the network, the
// console's menu, its encoder and back. The render thread then adds this
// PC's part exactly, from the same frame's timestamps.
//
// Keyframes and damaged frames are never taken for a reaction (they are big
// for other reasons). A busy scene (no clear still baseline) or a press with
// no visible reaction within LAT_PROBE_TIMEOUT_MS gives no result rather
// than a wrong one.
#define LAT_PROBE_SIZES 32
#define LAT_PROBE_MIN_SIZES 12
#define LAT_PROBE_TIMEOUT_MS 1000.0
#define LAT_PROBE_BUSY_BYTES 40000.0 // a still screen's median frame is far below this at any bitrate
typedef struct {
	float sizes[LAT_PROBE_SIZES]; // recent frame sizes (bytes), ring
	int nsizes, next;
	double press;      // the press being timed (0: none)
	double baseline;   // the still screen's median frame size at the press
	int found, timeouts, busy;
} LatProbe;

static void lat_probe_size(LatProbe *p, double bytes)
{
	p->sizes[p->next] = (float)bytes;
	p->next = (p->next + 1) % LAT_PROBE_SIZES;
	if(p->nsizes < LAT_PROBE_SIZES)
		p->nsizes++;
}

static double lat_probe_median(const LatProbe *p)
{
	float s[LAT_PROBE_SIZES];
	memcpy(s, p->sizes, sizeof(float) * (size_t)p->nsizes);
	qsort(s, (size_t)p->nsizes, sizeof(float), lat_cmp);
	return p->nsizes ? s[p->nsizes / 2] : 0;
}

// A button went down at `t`. Ignored while an earlier press is being timed.
static void lat_probe_press(LatProbe *p, double t)
{
	if(p->press > 0)
		return;
	if(p->nsizes < LAT_PROBE_MIN_SIZES)
		return;
	double base = lat_probe_median(p);
	if(base > LAT_PROBE_BUSY_BYTES)
	{
		p->busy++;
		return;
	}
	p->press = t;
	p->baseline = base;
}

// The threshold a frame must pass to count as the reaction.
static double lat_probe_threshold(const LatProbe *p)
{
	double a = p->baseline * 3.0, b = p->baseline + 1500.0;
	return a > b ? a : b;
}

// Each decoded frame, in order: `first` is when its first packet arrived.
// Returns the press it answers (and stops timing it), or 0.
static double lat_probe_frame(LatProbe *p, double first, double bytes, bool keyframe, bool damaged, double now)
{
	if(p->press > 0 && now - p->press > LAT_PROBE_TIMEOUT_MS)
	{
		p->press = 0;
		p->timeouts++;
	}
	if(keyframe || damaged)
		return 0; // neither a reaction nor part of the still baseline
	if(p->press > 0 && first >= p->press && bytes > lat_probe_threshold(p))
	{
		double press = p->press;
		p->press = 0;
		p->found++;
		return press;
	}
	if(p->press <= 0)
		lat_probe_size(p, bytes); // the baseline is what came before the press
	return 0;
}

#endif
