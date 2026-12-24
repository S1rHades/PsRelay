// PSRelay's Control Center, drawn inside the stream window (v1.35).
//
// This file is plain C with no Windows or GPU code: the menu's state, how it
// is laid out on a screen of any size, and how the controller, keyboard and
// mouse move around it. The engine turns the display list it produces into
// pixels (psrelay_engine.c, cc_render); tests/test_control_center.py compiles
// this file on its own to check navigation, fitting and hit-testing, and to
// render previews.
//
// Layout (v2.26, the approved improved menus; design units on a 1920 x 1080
// screen, scaled to fit): a header, one line on how the stream is going, four
// live tiles, four settings tiles (Volume, Sharpness; Bitrate and Picture for
// the next reconnect), eight round controls, button hints. The game shows
// through above them.
#ifndef PSRELAY_CC_LAYOUT_H
#define PSRELAY_CC_LAYOUT_H

#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <wchar.h>

enum
{
	CC_VOLUME,
	CC_FSR,
	CC_BITRATE,
	CC_PICTURE,
	CC_RESUME,
	CC_RECONNECT,
	CC_STATS,
	CC_WIFI,
	CC_RECOVERY,
	CC_FULLSCREEN,
	CC_MIC,
	CC_END,
	CC_ITEMS
};
#define CC_FIRST_CONTROL CC_RESUME

// What a key press or click asks the engine to do.
enum
{
	CC_DO_NOTHING,
	CC_DO_REDRAW,    // focus or a value changed: draw again
	CC_DO_CLOSE,     // back to the game
	CC_DO_RECONNECT, // close, and PSRelay reconnects
	CC_DO_END,       // close, and PSRelay ends the stream
	CC_DO_SET,       // a setting changed (item says which): apply it and tell PSRelay
};
typedef struct
{
	int what;
	int item;
} CcAction;

static const float cc_fsr_stops[6] = {0.0f, 0.2f, 0.5f, 1.0f, 1.5f, 2.0f}; // strongest first (AMD's units)
static const wchar_t *const cc_fsr_names[6] = {L"Strongest", L"Strong", L"Medium", L"Light", L"Lighter", L"Lightest"};
#define CC_PICTURES 6  /* v1.91: 4K upscaled removed (user's choice) */
static const int cc_pictures[CC_PICTURES][2] = {{720, 30}, {720, 60}, {1080, 30}, {1080, 60}, {1440, 30}, {1440, 60}};
// v2.25: the Bitrate steps, as in Settings (psrelay/core/config.py BITRATE_STEPS;
// a test keeps the two in step). The PS5 takes up to 100 Mbps at 1080p.
static const int cc_bitrates[] = { 15, 20, 25, 30, 35, 40, 45, 50, 60, 70, 80, 100 };
#define CC_BITRATES ((int)(sizeof(cc_bitrates) / sizeof(cc_bitrates[0])))

// The step a bitrate is on: the nearest one (the lower on a tie).
static int cc_bitrate_index(int mbps)
{
	int best = 0;
	for(int i = 1; i < CC_BITRATES; i++)
		if(abs(cc_bitrates[i] - mbps) < abs(cc_bitrates[best] - mbps))
			best = i;
	return best;
}

typedef struct
{
	int focus;      // CC_VOLUME .. CC_END
	bool adjusting; // a card's value is being changed with left/right
	bool game_clear; // the game behind isn't blurred (Sharpness is being changed)
	// Settings shown and changed here.
	int volume;     // 0..100
	int fsr;        // index into cc_fsr_stops
	bool fsr_on;    // Upscaling is FSR 1.0 (else the slider says it's off)
	int bitrate;    // Mbps, one of cc_bitrates (15..100), next reconnect
	int picture;    // index into cc_pictures (resolution x fps), next reconnect
	int stats;      // performance overlay: 0 off, 1 top, 2 side
	bool wifi;      // Wi-Fi performance mode
	int recovery;   // 0 off, 1 smart, 2 strong
	bool fullscreen;
	int mic;        // microphone to the PS5: 0 muted, 1 on, 2 no microphone found, 3 off in Settings
	// Live numbers (once a second).
	double fps, mbps, rtt;
	double ps_target; // Mbps the PS5 says it's aiming for (0: not reported yet)
	int asked;        // Mbps this stream asked for
	int fps_target;   // the stream's frame rate (30 or 60)
	// v2.2: the last minute, one sample a second, oldest first (cc_history_push).
	float h_fps[60], h_mbps[60], h_rtt[60], h_lost[60]; // h_lost: frames lost in that second
	int hist_n;         // samples so far (up to 60)
	int lost_prev;
	// Header.
	wchar_t console[64], route[96], pad[40], band[16], clock[8];
	int pad_family; // 0 PlayStation, 1 Xbox, 2 other, 3 Nintendo Switch (button hints)
	int pad_level;  // its battery on Bluetooth: 0 almost empty, 1 low, 2 half, 3 full; -1 not known (or on a cable)
	int minutes;    // played so far, reconnects included
	// End stream asks first: its dialog is open, and the button in focus there
	// (false Keep playing, true End stream).
	bool end_armed, end_pick;
	// Bitrate (1) / Picture (2) changed here: they apply on Reconnect.
	int apply_pending;
	// Opened while the stream breaks up: the lower bitrate Cross would apply (0: none).
	int fix;
} CcState;
#define CC_PENDING_BITRATE 1
#define CC_PENDING_PICTURE 2

// ---------------------------------------------------------------------------
// Display list
// ---------------------------------------------------------------------------
enum
{
	CC_FILL, // rounded rectangle (a circle when r = w/2)
	CC_RING, // outline just outside a rounded rectangle, `stroke` wide
	CC_TEXT, // text, top-left/top-right/top-centre at (x, y)
	CC_ICON, // a symbol (Segoe MDL2 Assets on Windows), centred in the rectangle
	CC_LINE, // a line from (x, y) to (x + w, y + h), `stroke` wide, with round ends
	CC_SHADE, // a plain rectangle fading down from rgba's alpha to alpha `stroke` (0..255)
};
enum
{
	CC_LEFT,
	CC_CENTER,
	CC_RIGHT
};
#define CC_TEXT_MAX 64
typedef struct
{
	int kind;
	float x, y, w, h, r, stroke;
	uint32_t rgba; // 0xRRGGBBAA
	float size;    // text/icon size in pixels
	bool bold;
	int align;
	wchar_t text[CC_TEXT_MAX];
} CcDraw;

typedef struct
{
	int item; // CC_* or -1 for a part of a card
	int part; // 0 the whole item, -1/+1 the minus/plus (or prev/next) buttons, 2 a slider bar,
	          // CC_KEEP / CC_LEAVE the buttons of the End stream dialog
	float x, y, w, h;
} CcHit;

#define CC_KEEP 3
#define CC_LEAVE 4

#define CC_MAX_DRAW 640
#define CC_MAX_HITS 40
typedef struct
{
	CcDraw d[CC_MAX_DRAW];
	int n;
	CcHit hit[CC_MAX_HITS];
	int nhit;
	float scale, ox, oy; // design -> screen
} CcList;

// Design-space positions (1920 x 1080). v2.26 (the improved menus): the game
// shows above (blurred since v2.35, cc_blur.h); everything sits in the lower half, on the same four
// columns. One line says how the stream is going, then four read-only numbers
// (focus never visits them: still 12 stops), four settings and eight round
// controls.
#define CC_DESIGN_W 1920.0f
#define CC_DESIGN_H 1080.0f
static const float cc_col_x[4] = {96, 533, 970, 1406};
#define CC_COL_W 418.0f
#define CC_SAY_Y 376.0f
#define CC_LIVE_Y 481.0f
#define CC_LIVE_H 184.0f
#define CC_ADJ_Y 685.0f
#define CC_ADJ_H 112.0f
#define CC_CONTROLS 8
static const float cc_ctrl_cx[CC_CONTROLS] = {175, 399, 623, 847, 1072, 1296, 1520, 1745};
#define CC_CTRL_Y 822.0f
#define CC_CTRL_D 80.0f
#define CC_HINT_Y 1014.0f
#define CC_HIST 60

// One second of live numbers into the last-minute history (oldest first).
// `lost` is the stream's running total; the history keeps each second's share.
__attribute__((unused)) static void cc_history_push(CcState *s, double fps, double mbps, double rtt, int lost)
{
	if(s->hist_n == CC_HIST)
	{
		memmove(s->h_fps, s->h_fps + 1, sizeof(float) * (CC_HIST - 1));
		memmove(s->h_mbps, s->h_mbps + 1, sizeof(float) * (CC_HIST - 1));
		memmove(s->h_rtt, s->h_rtt + 1, sizeof(float) * (CC_HIST - 1));
		memmove(s->h_lost, s->h_lost + 1, sizeof(float) * (CC_HIST - 1));
		s->hist_n--;
	}
	int d = s->hist_n || s->lost_prev ? lost - s->lost_prev : 0;
	s->h_fps[s->hist_n] = (float)fps;
	s->h_mbps[s->hist_n] = (float)mbps;
	s->h_rtt[s->hist_n] = (float)rtt;
	s->h_lost[s->hist_n] = (float)(d < 0 ? 0 : d);
	s->hist_n++;
	s->lost_prev = lost;
}

// Frames lost in the last minute.
static int cc_lost(const CcState *s)
{
	float n = 0;
	for(int i = 0; i < s->hist_n; i++)
		n += s->h_lost[i];
	return (int)n;
}

static double cc_fps_target(const CcState *s)
{
	return s->fps_target > 0 ? s->fps_target : 60;
}

// Is the stream breaking up? Frames lost in three or more of the last 60
// seconds, or the last 10 seconds averaging under 90% of the frame rate.
static bool cc_breaking_up(const CcState *s)
{
	if(s->hist_n < 5)
		return false; // still measuring
	int lossy = 0, from = s->hist_n > 10 ? s->hist_n - 10 : 0;
	double fps = 0;
	for(int i = 0; i < s->hist_n; i++)
	{
		lossy += s->h_lost[i] > 0;
		if(i >= from)
			fps += s->h_fps[i];
	}
	return lossy >= 3 || fps / (s->hist_n - from) < cc_fps_target(s) * 0.9;
}

static void cc_add(CcList *l, CcDraw d)
{
	if(l->n < CC_MAX_DRAW)
		l->d[l->n++] = d;
}

// The shape at (x, y) in design units.
static CcDraw cc_at(const CcList *l, int kind, float x, float y, float w, float h, uint32_t rgba)
{
	CcDraw d = {0};
	d.kind = kind;
	d.x = l->ox + x * l->scale;
	d.y = l->oy + y * l->scale;
	d.w = w * l->scale;
	d.h = h * l->scale;
	d.rgba = rgba;
	return d;
}

static void cc_fill(CcList *l, float x, float y, float w, float h, float r, uint32_t rgba)
{
	CcDraw d = cc_at(l, CC_FILL, x, y, w, h, rgba);
	d.r = r * l->scale;
	cc_add(l, d);
}

static void cc_ring(CcList *l, float x, float y, float w, float h, float r, float stroke, uint32_t rgba)
{
	CcDraw d = cc_at(l, CC_RING, x, y, w, h, rgba);
	d.r = r * l->scale;
	d.stroke = stroke * l->scale;
	cc_add(l, d);
}

static void cc_text(CcList *l, float x, float y, float size, bool bold, int align, uint32_t rgba, const wchar_t *text)
{
	CcDraw d = cc_at(l, CC_TEXT, x, y, 0, 0, rgba);
	d.size = size * l->scale;
	d.bold = bold;
	d.align = align;
	wcsncpy(d.text, text, CC_TEXT_MAX - 1);
	cc_add(l, d);
}

// Icons by name; the engine maps them to Segoe MDL2 Assets, the preview to
// similar characters.
static void cc_icon(CcList *l, float cx, float cy, float size, uint32_t rgba, const wchar_t *name)
{
	float box = size * 1.6f;
	CcDraw d = cc_at(l, CC_ICON, cx - box / 2, cy - box / 2, box, box, rgba);
	d.size = size * l->scale;
	wcsncpy(d.text, name, CC_TEXT_MAX - 1);
	cc_add(l, d);
}

static void cc_seg(CcList *l, float x0, float y0, float x1, float y1, float stroke, uint32_t rgba)
{
	CcDraw d = cc_at(l, CC_LINE, x0, y0, x1 - x0, y1 - y0, rgba);
	d.stroke = stroke * l->scale;
	cc_add(l, d);
}

static void cc_hit(CcList *l, int item, int part, float x, float y, float w, float h)
{
	if(l->nhit >= CC_MAX_HITS)
		return;
	CcHit *t = &l->hit[l->nhit++];
	t->item = item;
	t->part = part;
	t->x = l->ox + x * l->scale;
	t->y = l->oy + y * l->scale;
	t->w = w * l->scale;
	t->h = h * l->scale;
}

#define CC_WHITE 0xFFFFFFFFu
#define CC_TEXT2 0xA3A9B8FFu // captions
#define CC_TEXT3 0xEEF0F5FFu // labels
#define CC_CTRL 0x1A1E28C7u  // ink-3 at 78%
#define CC_END_BG 0xE5484D48u   // End stream: a red tint over CC_CTRL
#define CC_END_EDGE 0xFF8A8DFFu // = --bad
#define CC_WARN 0xF0954BFFu // orange: something worth noticing (= --warn)
#define CC_ACCENT 0x6EA8F2FFu // light blue: a chart line, a next step to take (= --accent-2)
#define CC_LIT 0x8CC2FFFFu    // = --lit: the focus ring, a filled meter
#define CC_LIT_GLOW 0x2F7BFF2Eu // = --lit-glow, one of the four rings of light
#define CC_ON 0x1670D650u     // a control that is on: a tint of --accent in psrelay/ui/web/style.css over CC_CTRL
#define CC_GOOD 0x4CC38AFFu   // = --good
#define CC_DIM 0xFFFFFF2Eu    // an empty meter step
#define CC_INK 0x07080C00u    // = --ink-0, the shade's colour (its strength is added)
#define CC_TILE 0x0B0D1380u   // ink-1 at 50%, a tile over the blurred game
#define CC_TILE_ON 0x1A1E28F0u // the focused tile (ink-3)
#define CC_EDGE 0xFFFFFF1Fu   // a tile's 1 px edge

#define CC_CAPTION 24 // captions, values and round-button labels (design px: 24 on a 1080p screen)
#define CC_STATE 22   // a toggle's state under its label

// Light round a shape (v2.36): four rings, each reaching less far than the
// last, so it fades outwards without a blur pass.
static void cc_glow(CcList *l, float x, float y, float w, float h, float r, float reach)
{
	for(int k = 4; k > 0; k--)
		cc_ring(l, x, y, w, h, r, reach * k / 4, CC_LIT_GLOW);
}

// Focus is the blue light the menus use. `blue`: the control is being changed,
// and the light reaches further.
static void cc_focus_ring(CcList *l, float x, float y, float w, float h, float r, bool blue)
{
	cc_glow(l, x - 4, y - 4, w + 8, h + 8, r + 4, blue ? 22 : 16);
	cc_ring(l, x, y, w, h, r, 4, CC_LIT);
}

// The controller of the menus (psrelay/ui/web/pad.svg), w wide with its top
// left at (x, y); `light` is the light round its touchpad. The outline is the
// left half, from the middle of the top edge round to the middle of the
// bottom one, and is drawn mirrored too.
static void cc_pad_art(CcList *l, float x, float y, float w, uint32_t light)
{
	static const short edge[][2] = {
		{480, 14}, {431, 15}, {381, 16}, {332, 19}, {284, 23}, {240, 28}, {237, 12}, {199, 14}, {160, 22}, {120, 38}, {122, 56},
		{107, 68}, {95, 84}, {86, 104}, {59, 174}, {38, 248}, {22, 324}, {12, 402}, {8, 480}, {12, 541}, {24, 598}, {50, 641}, {92, 657},
		{134, 639}, {158, 598}, {177, 552}, {196, 509}, {216, 468}, {240, 430}, {248, 421}, {258, 416}, {270, 414}, {480, 420}};
	static const short bar[][2] = {{284, 44}, {307, 150}, {332, 196}, {385, 212}, {480, 212}};
	static const short dot[][3] = {{780, 114, 27}, {716, 179, 27}, {844, 179, 27}, {780, 243, 27}, {358, 311, 50}, {602, 311, 50}};
	float k = w / 960;
	const float line = 34, grey = 20;
	cc_seg(l, x + 181 * k, y + 95 * k, x + 181 * k, y + 262 * k, 48 * k, CC_TEXT2); // the D-pad
	cc_seg(l, x + 98 * k, y + 179 * k, x + 264 * k, y + 179 * k, 48 * k, CC_TEXT2);
	for(size_t i = 0; i < sizeof(dot) / sizeof(dot[0]); i++)
	{
		float r = (dot[i][2] - grey / 2) * k;
		cc_ring(l, x + dot[i][0] * k - r, y + dot[i][1] * k - r, 2 * r, 2 * r, r, grey * k, CC_TEXT2);
	}
	for(int m = 0; m < 2; m++)
	{
		#define PAD_X(v) (x + (m ? 960 - (v) : (v)) * k)
		for(size_t i = 1; i < sizeof(bar) / sizeof(bar[0]); i++)
			cc_seg(l, PAD_X(bar[i - 1][0]), y + bar[i - 1][1] * k, PAD_X(bar[i][0]), y + bar[i][1] * k, line * k, light);
		for(size_t i = 1; i < sizeof(edge) / sizeof(edge[0]); i++)
			cc_seg(l, PAD_X(edge[i - 1][0]), y + edge[i - 1][1] * k, PAD_X(edge[i][0]), y + edge[i][1] * k, line * k, CC_WHITE);
		#undef PAD_X
	}
}

// A rough width for text, to put something after it (Segoe UI).
static float cc_text_w(const wchar_t *t, float size, bool bold)
{
	float w = 0;
	for(; *t; t++)
		w += wcschr(L" .,iIl", *t) ? 0.28f : bold ? 0.6f : 0.54f;
	return w * size;
}

// One button hint ending at x; returns where the one before it ends.
static float cc_hint(CcList *l, float x, const wchar_t *glyph, const wchar_t *label, bool icon_glyph)
{
	x -= cc_text_w(label, CC_CAPTION, false) + 44;
	cc_ring(l, x + 2, CC_HINT_Y + 2, 30, 30, 15, 2, CC_TEXT3);
	if(icon_glyph)
		cc_icon(l, x + 17, CC_HINT_Y + 17, 15, CC_TEXT3, glyph);
	else
		cc_text(l, x + 17, CC_HINT_Y + 4, 18, true, CC_CENTER, CC_TEXT3, glyph);
	cc_text(l, x + 44, CC_HINT_Y + 1, CC_CAPTION, false, CC_LEFT, CC_TEXT3, label);
	return x - 36;
}

// The game darkens towards the edges the words sit on, across the whole
// window: `from` to `to` (0..1 of its height), strength a0 to a1 (0..255).
static void cc_shade(CcList *l, float W, float H, float from, float to, uint32_t a0, uint32_t a1)
{
	CcDraw d = {0};
	d.kind = CC_SHADE;
	d.y = from * H;
	d.w = W;
	d.h = (to - from) * H;
	d.rgba = CC_INK | a0;
	d.stroke = (float)a1;
	cc_add(l, d);
}

// The last minute as one line, `lo` to `hi` over the height h. Always CC_HIST
// pieces (clear until there's a sample): a draw list that keeps its length is
// redrawn only where it changed, once a second.
static void cc_line(CcList *l, const float *v, int n, float x, float y, float w, float h, float lo, float hi, uint32_t rgba)
{
	float step = w / (CC_HIST - 1), last = 0;
	for(int k = n; k < CC_HIST; k++)
		cc_fill(l, x + (CC_HIST - 1 - k) * step, y + h, step, 3, 0, 0);
	for(int i = 0; i < n; i++)
	{
		float f = (v[i] - lo) / (hi - lo);
		f = f < 0 ? 0 : f > 1 ? 1 : f;
		float at = y + h - f * h, up = i && last < at ? last : at, down = i && last > at ? last : at;
		cc_fill(l, x + (CC_HIST - n + i) * step, up, step + 0.5f, down - up + 3, 0, rgba);
		last = at;
	}
}

static float cc_max(const float *v, int n, float least)
{
	for(int i = 0; i < n; i++)
		if(v[i] > least)
			least = v[i];
	return least;
}

static const wchar_t *const cc_live_icons[4] = {L"frames", L"clock", L"rate", L"lost"};

static void cc_live_tiles(CcList *l, const CcState *s)
{
	wchar_t b[CC_TEXT_MAX];
	bool bad = cc_breaking_up(s);
	int lost = cc_lost(s);
	const wchar_t *word = s->hist_n < 5 ? L"Measuring" : bad ? L"Breaking up" : L"Smooth";
	cc_text(l, 96, CC_SAY_Y, 66, true, CC_LEFT, s->hist_n < 5 ? CC_WHITE : bad ? CC_WARN : CC_GOOD, word);
	const wchar_t *fix = s->bitrate > cc_bitrates[0] ? L". A lower bitrate should steady it" : L"";
	if(bad && lost)
		swprintf(b, CC_TEXT_MAX, L"%d frame%ls lost%ls", lost, lost == 1 ? L"" : L"s", fix);
	else if(bad)
		swprintf(b, CC_TEXT_MAX, L"%.0f frames a second, not %.0f%ls", s->fps, cc_fps_target(s), fix);
	else if(lost)
		swprintf(b, CC_TEXT_MAX, L"%d frame%ls lost in the last minute", lost, lost == 1 ? L"" : L"s");
	else
		swprintf(b, CC_TEXT_MAX, L"No frames lost in the last minute");
	if(s->hist_n >= 5)
		cc_text(l, 96 + cc_text_w(word, 66, true) + 24, CC_SAY_Y + 37, 28, false, CC_LEFT, CC_TEXT3, b);

	double tgt = cc_fps_target(s);
	const struct { const wchar_t *cap, *fmt, *unit; double v; bool warn; const float *h; float lo, hi; } t[4] = {
		{L"Frame rate", L"%.1f", L"fps", s->fps, s->fps < tgt * 0.9, s->h_fps, (float)(tgt * 0.5), (float)(tgt * 1.05)},
		{L"Delay", L"%.0f", L"ms", s->rtt, s->rtt >= 80, s->h_rtt, 0, cc_max(s->h_rtt, s->hist_n, 30) * 1.25f},
		// Orange when the PS5 aims for much less than this stream asked for.
		{L"Bitrate", L"%.1f", L"Mbps", s->mbps, s->ps_target > 0 && s->ps_target < s->asked * 0.55, s->h_mbps, 0, cc_max(s->h_mbps, s->hist_n, 5) * 1.25f},
		{L"Frames lost", L"%.0f", L"in a minute", lost, lost > 0, s->h_lost, 0, cc_max(s->h_lost, s->hist_n, 4)},
	};
	for(int i = 0; i < 4; i++)
	{
		float x = cc_col_x[i], y = CC_LIVE_Y;
		cc_fill(l, x, y, CC_COL_W, CC_LIVE_H, 24, CC_TILE);
		cc_ring(l, x, y, CC_COL_W, CC_LIVE_H, 24, 1, CC_EDGE);
		cc_text(l, x + 30, y + 20, CC_CAPTION, false, CC_LEFT, CC_TEXT2, t[i].cap);
		cc_icon(l, x + CC_COL_W - 46, y + 38, 26, t[i].warn ? CC_WARN : CC_LIT, cc_live_icons[i]);
		swprintf(b, CC_TEXT_MAX, t[i].fmt, t[i].v);
		cc_text(l, x + 30, y + 48, 44, true, CC_LEFT, t[i].warn ? CC_WARN : CC_WHITE, b);
		cc_text(l, x + 30 + cc_text_w(b, 44, true) + 8, y + 69, CC_STATE, false, CC_LEFT, CC_TEXT2, t[i].unit);
		cc_line(l, t[i].h, s->hist_n, x + 30, y + 122, CC_COL_W - 60, 40, t[i].lo, t[i].hi, t[i].warn ? CC_WARN : CC_ACCENT);
	}
}

// A row of steps, `on` of them filled.
static void cc_steps(CcList *l, float x, float y, float w, int n, int on)
{
	float gap = 6, sw = (w - gap * (n - 1)) / n;
	for(int k = 0; k < n; k++)
		cc_fill(l, x + k * (sw + gap), y, sw, 17, 8.5f, k < on ? CC_LIT : CC_DIM);
}

static void cc_adjust_tiles(CcList *l, const CcState *s)
{
	wchar_t b[CC_TEXT_MAX];
	for(int i = CC_VOLUME; i < CC_FIRST_CONTROL; i++)
	{
		float x = cc_col_x[i], w = CC_COL_W, y = CC_ADJ_Y, mx = x + 30, mw = w - 60, my = y + 73;
		cc_fill(l, x, y, w, CC_ADJ_H, 24, s->focus == i ? CC_TILE_ON : CC_TILE);
		cc_ring(l, x, y, w, CC_ADJ_H, 24, 1, CC_EDGE);
		cc_hit(l, i, 0, x, y, w, CC_ADJ_H);
		cc_hit(l, i, 2, mx, my - 16, mw, 49);
		const wchar_t *cap = L"";
		bool pending = false;
		switch(i)
		{
			case CC_VOLUME:
				cap = L"Volume";
				swprintf(b, CC_TEXT_MAX, L"%d%%", s->volume);
				cc_fill(l, mx, my, mw, 17, 8.5f, CC_DIM);
				if(s->volume > 0)
					cc_fill(l, mx, my, 17 + (mw - 17) * s->volume / 100.0f, 17, 8.5f, CC_LIT);
				break;
			case CC_FSR:
				cap = L"Sharpness";
				swprintf(b, CC_TEXT_MAX, L"%ls", s->fsr_on ? cc_fsr_names[s->fsr] : L"Off in Settings");
				cc_steps(l, mx, my, mw, 6, s->fsr_on ? 6 - s->fsr : 0);
				break;
			case CC_BITRATE:
				pending = s->apply_pending & CC_PENDING_BITRATE;
				cap = L"Bitrate limit";
				if(s->fix)
					swprintf(b, CC_TEXT_MAX, L"%d to %d Mbps", s->bitrate, s->fix);
				else
					swprintf(b, CC_TEXT_MAX, L"%d Mbps", s->bitrate);
				cc_steps(l, mx, my, mw, CC_BITRATES, cc_bitrate_index(s->fix ? s->fix : s->bitrate) + 1);
				break;
			case CC_PICTURE:
				pending = s->apply_pending & CC_PENDING_PICTURE;
				cap = L"Picture";
				// 2K: 1080p from the PS5, upscaled on this PC.
				if(cc_pictures[s->picture][0] == 1440)
					swprintf(b, CC_TEXT_MAX, L"2K upscaled, %d", cc_pictures[s->picture][1]);
				else
					swprintf(b, CC_TEXT_MAX, L"%dp, %d", cc_pictures[s->picture][0], cc_pictures[s->picture][1]);
				cc_steps(l, mx, my, mw, CC_PICTURES, s->picture + 1);
				break;
		}
		cc_text(l, mx, y + 21, pending ? 20 : CC_CAPTION, pending, CC_LEFT, pending ? CC_ACCENT : CC_TEXT2, pending ? L"Reconnect to apply" : cap);
		cc_text(l, x + w - 30, y + 21, CC_CAPTION, true, CC_RIGHT, CC_WHITE, b);
		if(s->focus == i)
			cc_focus_ring(l, x, y, w, CC_ADJ_H, 24, s->adjusting);
	}
}

// The controller in the header, ending at x: its drawing, its name and, on
// Bluetooth, its battery as five lights with the level in words.
static void cc_pad_header(CcList *l, const CcState *s, float x)
{
	static const wchar_t *const words[4] = {L"Almost empty", L"Low", L"Half", L"Full"};
	static const int lights[4] = {1, 1, 3, 5};
	bool known = s->pad_level >= 0 && s->pad_level < 4, low = known && s->pad_level < 2;
	if(known)
	{
		cc_text(l, x, 88, CC_STATE, false, CC_RIGHT, low ? CC_WARN : CC_TEXT3, words[s->pad_level]);
		float bx = x - cc_text_w(words[s->pad_level], CC_STATE, false) - 16 - 5 * 26;
		for(int k = 0; k < 5; k++)
			cc_fill(l, bx + k * 26, 100, 20, 8, 4, k >= lights[s->pad_level] ? CC_DIM : low ? CC_WARN : CC_LIT);
	}
	cc_text(l, x, known ? 52 : 68, CC_STATE, false, CC_RIGHT, CC_TEXT3, s->pad);
	float name = cc_text_w(s->pad, CC_STATE, false), bat = known ? cc_text_w(words[s->pad_level], CC_STATE, false) + 146 : 0;
	cc_pad_art(l, x - (name > bat ? name : bat) - 28 - 92, 50, 92, low ? CC_WARN : CC_LIT);
}

// "End the stream?": how long it has been, its last minute, and two buttons.
// Keep playing has the focus, so pressing Cross twice never ends a stream.
static void cc_end_dialog(CcList *l, const CcState *s)
{
	const float x = 520, y = 300, w = 880, h = 420, in = x + 56;
	wchar_t b[CC_TEXT_MAX];
	cc_fill(l, x, y, w, h, 32, 0x12151EF5u);
	cc_glow(l, x, y, w, h, 32, 28);
	cc_ring(l, x, y, w, h, 32, 2, CC_LIT);
	cc_text(l, in, y + 40, 44, true, CC_LEFT, CC_WHITE, L"End the stream?");
	int m = s->minutes, hours = m / 60;
	if(hours)
		swprintf(b, CC_TEXT_MAX, L"%d h %d min so far. Your PS5 stays on.", hours, m % 60);
	else if(m > 0)
		swprintf(b, CC_TEXT_MAX, L"%d minute%ls so far. Your PS5 stays on.", m, m == 1 ? L"" : L"s");
	else
		swprintf(b, CC_TEXT_MAX, L"Your PS5 stays on.");
	cc_text(l, in, y + 106, 26, false, CC_LEFT, CC_TEXT3, b);
	cc_line(l, s->h_mbps, s->hist_n, in, y + 172, w - 112, 64, 0, cc_max(s->h_mbps, s->hist_n, 5) * 1.25f, CC_ACCENT);
	cc_text(l, in, y + 244, CC_STATE, false, CC_LEFT, CC_TEXT2, L"Bitrate, the last minute");
	for(int k = 0; k < 2; k++)
	{
		float bx = in + k * 296, bw = k ? 240 : 272, by = y + 302, bh = 76;
		bool sel = s->end_pick == (k == 1);
		cc_fill(l, bx, by, bw, bh, bh / 2, CC_TILE_ON);
		if(sel)
		{
			cc_fill(l, bx, by, bw, bh, bh / 2, k ? CC_END_BG : CC_ON);
			cc_focus_ring(l, bx, by, bw, bh, bh / 2, false);
		}
		cc_text(l, bx + bw / 2, by + 20, 28, true, CC_CENTER, CC_WHITE, k ? L"End stream" : L"Keep playing");
		cc_hit(l, CC_END, k ? CC_LEAVE : CC_KEEP, bx, by, bw, bh);
	}
	bool ps = s->pad_family == 0, sw = s->pad_family == 3;
	float hx = cc_hint(l, 1824, ps ? L"circle" : sw ? L"A" : L"B", L"Keep playing", ps);
	cc_hint(l, hx, ps ? L"cross" : sw ? L"B" : L"A", L"Select", ps);
}

// Lays the menu out for a W x H window (pixels). Everything stays on screen:
// the 1920 x 1080 design is scaled down to fit (or up, on bigger screens) and
// centred; only the shade behind it covers the whole window.
static void cc_build(const CcState *s, int W, int H, CcList *l)
{
	memset(l, 0, sizeof(*l));
	float sx = W / CC_DESIGN_W, sy = H / CC_DESIGN_H;
	l->scale = sx < sy ? sx : sy;
	l->ox = (W - CC_DESIGN_W * l->scale) / 2;
	l->oy = (H - CC_DESIGN_H * l->scale) / 2;
	if(s->end_armed) // the question has the screen to itself
		cc_shade(l, W, H, 0, 1, 0xC0, 0xE0);
	else if(s->game_clear)
	{
		// Not blurred: strong behind the words, and the game bright between them.
		cc_shade(l, W, H, 0, 0.12f, 0xB0, 0xB0);
		cc_shade(l, W, H, 0.12f, 0.2f, 0xB0, 0);
		cc_shade(l, W, H, 0.24f, 0.5f, 0, 0xE0);
		cc_shade(l, W, H, 0.5f, 1, 0xE0, 0xF5);
	}
	else
	{
		// One light, even dim over the blurred game (v2.35): over a white one
		// the small words keep 4.5:1 and the big one 3:1 (CC_BLUR_WHITE).
		cc_shade(l, W, H, 0, 0.36f, 0x48, 0x74);
		cc_shade(l, W, H, 0.36f, 1, 0x74, 0xB4);
	}

	// Header, as on the page's own stream screens: the PS5 and how it's reached
	// on the left; controller, Wi-Fi band and the time on the right.
	const wchar_t *ps5 = s->console[0] ? s->console : L"PS5";
	cc_text(l, 96, 48, 30, true, CC_LEFT, CC_WHITE, ps5);
	cc_text(l, 96, 88, CC_STATE, false, CC_LEFT, CC_TEXT3, s->route);
	cc_text(l, 1824, 62, 30, true, CC_RIGHT, CC_WHITE, s->clock);
	float hx = 1716;
	cc_text(l, hx, 68, CC_STATE, false, CC_RIGHT, CC_TEXT3, s->band);
	if(s->band[0])
		hx -= cc_text_w(s->band, CC_STATE, false) + 44;
	if(s->pad[0])
		cc_pad_header(l, s, hx);
	if(s->end_armed)
	{
		cc_end_dialog(l, s);
		return;
	}

	cc_live_tiles(l, s);
	cc_adjust_tiles(l, s);

	// v1.92 (field guide: WCAG 1.4.1 colour alone, similarity, information
	// scent): every toggle says its state in words on a second line, and "on"
	// is one colour (blue) for all of them; the label is only the name.
	static const wchar_t *const stats_states[3] = {L"Off", L"Top", L"Side"};
	static const wchar_t *const rec_states[3] = {L"Off", L"On", L"Strong"};
	static const wchar_t *const mic_states[4] = {L"Muted", L"On", L"No mic found", L"Off in Settings"};
	for(int k = 0; k < CC_CONTROLS; k++)
	{
		int item = CC_FIRST_CONTROL + k;
		bool sel = s->focus == item;
		float d = sel ? CC_CTRL_D * 1.08f : CC_CTRL_D;
		float cx = cc_ctrl_cx[k], cy = CC_CTRL_Y + CC_CTRL_D / 2;
		uint32_t tint = 0, edge = CC_EDGE;
		const wchar_t *icon = L"", *label = L"", *state = NULL;
		bool on = false;
		switch(item)
		{
			case CC_RESUME: icon = L"play"; label = L"Resume"; break;
			// v1.88 (UX laws: Von Restorff, feedback loops): a waiting Bitrate or
			// Picture change makes Reconnect stand out as the way to apply it.
			case CC_RECONNECT: icon = L"refresh"; label = s->apply_pending ? L"Apply now" : L"Reconnect"; if(s->apply_pending) { tint = CC_ON; edge = CC_ACCENT; } break;
			case CC_STATS: icon = L"stats"; label = L"Overlay"; state = stats_states[s->stats % 3]; on = s->stats != 0; break;
			case CC_WIFI: icon = L"wifi"; label = L"Wi-Fi mode"; state = s->wifi ? L"On" : L"Off"; on = s->wifi; break;
			case CC_RECOVERY: icon = L"shield"; label = L"Recovery"; state = rec_states[s->recovery % 3]; on = s->recovery != 0; break;
			case CC_FULLSCREEN: icon = L"fullscreen"; label = L"Full screen"; state = s->fullscreen ? L"On" : L"Off"; on = s->fullscreen; break;
			case CC_MIC: icon = L"mic"; label = L"Microphone"; state = mic_states[s->mic & 3]; on = s->mic == 1; break;
			case CC_END: icon = L"power"; label = L"End stream"; tint = CC_END_BG; edge = CC_END_EDGE; break;
		}
		if(on)
		{
			tint = CC_ON;
			edge = CC_ACCENT;
		}
		cc_fill(l, cx - d / 2, cy - d / 2, d, d, d / 2, CC_CTRL);
		if(tint)
			cc_fill(l, cx - d / 2, cy - d / 2, d, d, d / 2, tint);
		float st = edge == CC_EDGE ? 1 : 2; // a coloured outline sits inside, clear of the focus ring
		cc_ring(l, cx - d / 2 + st - 1, cy - d / 2 + st - 1, d - 2 * st + 2, d - 2 * st + 2, d / 2 - st + 1, st, edge);
		if(sel)
			cc_focus_ring(l, cx - d / 2, cy - d / 2, d, d, d / 2, false);
		cc_icon(l, cx, cy, sel ? 34 : 30, CC_WHITE, icon);
		cc_text(l, cx, CC_CTRL_Y + CC_CTRL_D + 10, CC_CAPTION, sel, CC_CENTER, sel ? CC_WHITE : CC_TEXT3, label);
		if(state)
			cc_text(l, cx, CC_CTRL_Y + CC_CTRL_D + 41, CC_STATE, false, CC_CENTER, CC_TEXT2, state);
		cc_hit(l, item, 0, cx - 100, CC_CTRL_Y - 6, 200, CC_CTRL_D + 76);
	}

	// Button hints from the right, matching the controller in use. A Switch
	// pad's confirm button is B and its back button A (by position, like the
	// app's glyphs).
	bool ps = s->pad_family == 0, sw = s->pad_family == 3;
	const wchar_t *ok = ps ? L"cross" : sw ? L"B" : L"A", *back = ps ? L"circle" : sw ? L"A" : L"B";
	float x = 1824;
	if(s->adjusting)
	{
		x = cc_hint(l, x, ok, L"Done", ps);
		cc_hint(l, x, L"lr", L"Change", true);
	}
	else
	{
		x = cc_hint(l, x, back, L"Back to the game", ps);
		cc_hint(l, x, ok, s->fix ? L"Lower and reconnect" : L"Select", ps);
	}
	if(!s->pad[0]) // mouse and keyboard only: controller players have the button hints
		cc_text(l, 96, CC_HINT_Y + 1, CC_CAPTION, false, CC_LEFT, CC_TEXT2, L"Click the game to close this");
}

// ---------------------------------------------------------------------------
// Changing values
// ---------------------------------------------------------------------------
static CcAction cc_adjust(CcState *s, int item, int dir)
{
	CcAction a = {CC_DO_NOTHING, item};
	int before;
	switch(item)
	{
		case CC_VOLUME:
			before = s->volume;
			s->volume += dir * 5;
			s->volume = s->volume < 0 ? 0 : s->volume > 100 ? 100 : s->volume;
			if(s->volume != before)
				a.what = CC_DO_SET;
			break;
		case CC_FSR:
			before = s->fsr;
			s->fsr -= dir; // right = stronger
			s->fsr = s->fsr < 0 ? 0 : s->fsr > 5 ? 5 : s->fsr;
			if(s->fsr != before)
				a.what = CC_DO_SET;
			break;
		case CC_BITRATE:
			before = s->bitrate;
			// The next choice up or down from the rate now, which auto bitrate
			// may have put between two choices (95 after a drop at 100).
			for(int k = 0; k < CC_BITRATES; k++)
			{
				int c = cc_bitrates[dir > 0 ? k : CC_BITRATES - 1 - k];
				if(dir > 0 ? c > before : c < before)
				{
					s->bitrate = c;
					break;
				}
			}
			if(s->bitrate != before)
				a.what = CC_DO_SET, s->apply_pending |= CC_PENDING_BITRATE;
			break;
		case CC_PICTURE:
			before = s->picture;
			s->picture += dir;
			s->picture = s->picture < 0 ? 0 : s->picture > CC_PICTURES - 1 ? CC_PICTURES - 1 : s->picture;
			if(s->picture != before)
				a.what = CC_DO_SET, s->apply_pending |= CC_PENDING_PICTURE;
			break;
	}
	return a;
}

static CcAction cc_activate(CcState *s, int item)
{
	CcAction a = {CC_DO_REDRAW, item};
	switch(item)
	{
		case CC_VOLUME:
		case CC_FSR:
			s->adjusting = !s->adjusting;
			break;
		case CC_BITRATE:
		case CC_PICTURE:
			// Done with a change that needs a reconnect: go straight to Reconnect.
			if(s->adjusting && (s->apply_pending & (item == CC_BITRATE ? CC_PENDING_BITRATE : CC_PENDING_PICTURE)))
				s->focus = CC_RECONNECT;
			s->adjusting = !s->adjusting;
			break;
		case CC_RESUME: a.what = CC_DO_CLOSE; break;
		case CC_RECONNECT: a.what = CC_DO_RECONNECT; break;
		case CC_END:
			s->end_armed = true; // ask first
			s->end_pick = false;
			break;
		case CC_STATS: s->stats = (s->stats + 1) % 3; a.what = CC_DO_SET; break;
		case CC_WIFI: s->wifi = !s->wifi; a.what = CC_DO_SET; break;
		case CC_RECOVERY: s->recovery = (s->recovery + 1) % 3; a.what = CC_DO_SET; break;
		case CC_FULLSCREEN: s->fullscreen = !s->fullscreen; a.what = CC_DO_SET; break;
		// The engine mutes or unmutes, and shows the result when it's done
		// (it can fail: no microphone). Off in Settings: nothing to do here.
		case CC_MIC: if(s->mic != 3) a.what = CC_DO_SET; break;
	}
	return a;
}

// The item in the other row. Up from a button: the nearest settings tile.
// Down from a tile: the first button under it, except that Bitrate and
// Picture go to Reconnect, which is what applies their changes.
static int cc_other_row(int item)
{
	int best = CC_VOLUME;
	float bd = 1e9f;
	if(item < CC_FIRST_CONTROL)
		return item == CC_VOLUME ? CC_RESUME : item == CC_FSR ? CC_STATS : CC_RECONNECT;
	float x = cc_ctrl_cx[item - CC_FIRST_CONTROL];
	for(int k = 0; k < 4; k++)
	{
		float c = cc_col_x[k] + CC_COL_W / 2, d = c > x ? c - x : x - c;
		if(d < bd)
			bd = d, best = k;
	}
	return best;
}

// key: "up" "down" "left" "right" "cross" "circle" "options".
static CcAction cc_key(CcState *s, const char *key)
{
	CcAction a = {CC_DO_NOTHING, s->focus};
	bool card = s->focus < CC_FIRST_CONTROL;
	if(s->end_armed)
	{
		// The dialog: Left and Right pick a button, Cross presses it, Circle
		// keeps playing, Options closes the whole menu.
		if(!strcmp(key, "left") || !strcmp(key, "right"))
			s->end_pick = !strcmp(key, "right");
		else if(strcmp(key, "up") && strcmp(key, "down"))
		{
			bool end = !strcmp(key, "cross") && s->end_pick;
			s->end_armed = false;
			return (CcAction){end ? CC_DO_END : !strcmp(key, "options") ? CC_DO_CLOSE : CC_DO_REDRAW, CC_END};
		}
		return (CcAction){CC_DO_REDRAW, CC_END};
	}
	if(!strcmp(key, "cross") && s->focus == CC_BITRATE && s->fix)
	{
		s->bitrate = s->fix;
		s->fix = 0;
		return (CcAction){CC_DO_RECONNECT, CC_BITRATE}; // the engine sets it, then reconnects
	}
	s->fix = 0; // any other key leaves the offer
	if(!strcmp(key, "options"))
		return (CcAction){CC_DO_CLOSE, s->focus};
	if(!strcmp(key, "circle"))
	{
		if(s->adjusting)
		{
			s->adjusting = false;
			return (CcAction){CC_DO_REDRAW, s->focus};
		}
		return (CcAction){CC_DO_CLOSE, s->focus};
	}
	if(!strcmp(key, "cross"))
		return cc_activate(s, s->focus);
	int dx = !strcmp(key, "right") - !strcmp(key, "left");
	int dy = !strcmp(key, "down") - !strcmp(key, "up");
	if(s->adjusting && card)
	{
		if(dx)
		{
			a = cc_adjust(s, s->focus, dx);
			if(a.what == CC_DO_NOTHING)
				a.what = CC_DO_REDRAW;
			return a;
		}
		if(dy)
			s->adjusting = false; // leaving the card ends adjusting
	}
	if(dx)
	{
		int lo = card ? 0 : CC_FIRST_CONTROL, hi = card ? CC_FIRST_CONTROL - 1 : CC_END;
		int f = s->focus + dx;
		if(f >= lo && f <= hi)
			s->focus = f;
		a.what = CC_DO_REDRAW;
	}
	else if(dy)
	{
		if((dy > 0 && card) || (dy < 0 && !card))
			s->focus = cc_other_row(s->focus);
		a.what = CC_DO_REDRAW;
	}
	return a;
}

// ---------------------------------------------------------------------------
// Small things shown over the game, menu closed (v2.36). Each is a list of its
// own, laid out from (0, 0) at `scale`; w and h are its size in pixels.
// ---------------------------------------------------------------------------
typedef struct
{
	double fps, mbps, target, rtt, pc, dec, draw; // target: Mbps the PS5 aims for (0: not known); dec: 0 not measured
	int net, local; // frames lost on the way, and dropped on this PC
	bool hw, weak;
} CcHud;

// Frames lost on the way in two or more of the last 10 seconds: `bits` has one
// bit a second, newest first.
__attribute__((unused)) static bool cc_weak(unsigned bits)
{
	int n = 0;
	for(int i = 0; i < 10; i++)
		n += bits >> i & 1;
	return n >= 2;
}

static void cc_small(CcList *l, float scale, float dw, float dh, int *w, int *h)
{
	memset(l, 0, sizeof(*l));
	l->scale = scale;
	*w = (int)(dw * scale + 0.999f);
	*h = (int)(dh * scale + 0.999f);
}

// A number and its unit; returns where they end.
static float cc_number(CcList *l, float x, float y, float size, const wchar_t *v, const wchar_t *unit)
{
	cc_text(l, x, y, size, true, CC_LEFT, CC_WHITE, v);
	x += cc_text_w(v, size, true) + 8;
	cc_text(l, x, y + size * 0.2f, size * 0.82f, false, CC_LEFT, CC_TEXT3, unit);
	return x + cc_text_w(unit, size * 0.82f, false);
}

// The performance overlay at the top: three numbers and a light.
// v1.88: Mbps is what arrived, which falls to 1-2 in a still scene, so the
// PS5's own target stays next to it: "1.8 of 39 Mbps".
__attribute__((unused)) static void cc_hud_top(CcList *l, const CcHud *s, float scale, int *w, int *h)
{
	const float W = s->weak ? 672 : 596, H = 52;
	wchar_t v[CC_TEXT_MAX], u[CC_TEXT_MAX];
	cc_small(l, scale, W, H, w, h);
	cc_fill(l, 1, 1, W - 2, H - 2, H / 2 - 1, 0x0B0D13D8u);
	cc_ring(l, 2, 2, W - 4, H - 4, H / 2 - 2, 1, CC_EDGE);
	const float at[3] = {40, 178, 308};
	for(int i = 0; i < 3; i++)
	{
		cc_icon(l, at[i], H / 2, 20, CC_LIT, cc_live_icons[i]);
		swprintf(v, CC_TEXT_MAX, i == 2 ? L"%.1f" : L"%.0f", i == 0 ? s->fps : i == 1 ? s->rtt : s->mbps);
		if(i == 2 && s->target > 0)
			swprintf(u, CC_TEXT_MAX, L"of %.0f Mbps", s->target);
		else
			swprintf(u, CC_TEXT_MAX, L"%ls", i == 0 ? L"fps" : i == 1 ? L"ms" : L"Mbps");
		cc_number(l, at[i] + 22, 10, 22, v, u);
	}
	cc_fill(l, 540, H / 2 - 4, 26, 8, 4, s->weak ? CC_WARN : CC_GOOD);
	if(s->weak)
		cc_text(l, 580, 12, 20, false, CC_LEFT, CC_WARN, L"Weak");
}

// The overlay at the side: every number, one to a row.
__attribute__((unused)) static void cc_hud_side(CcList *l, const CcHud *s, float scale, int *w, int *h)
{
	const float W = 324, row = 34, H = 8 * row + 32;
	cc_small(l, scale, W, H, w, h);
	cc_fill(l, 1, 1, W - 2, H - 2, 20, 0x0B0D13D8u);
	cc_ring(l, 2, 2, W - 4, H - 4, 19, 1, CC_EDGE);
	static const wchar_t *const cap[8] = {L"Connection", L"Frame rate", L"Bitrate", L"Delay", L"This PC", L"Lost, dropped", L"Drawing", L"Decoder"};
	for(int i = 0; i < 8; i++)
	{
		wchar_t v[CC_TEXT_MAX];
		float y = 16 + i * row;
		switch(i)
		{
			case 0: swprintf(v, CC_TEXT_MAX, L"%ls", s->weak ? L"Weak" : L"Good"); break;
			case 1: swprintf(v, CC_TEXT_MAX, L"%.0f fps", s->fps); break;
			case 2:
				if(s->target > 0)
					swprintf(v, CC_TEXT_MAX, L"%.1f of %.0f Mbps", s->mbps, s->target);
				else
					swprintf(v, CC_TEXT_MAX, L"%.1f Mbps", s->mbps);
				break;
			case 3: swprintf(v, CC_TEXT_MAX, L"%.0f ms", s->rtt); break;
			// Hardware decoding is only queued when FFmpeg returns, so its time isn't known.
			case 4:
				if(s->dec > 0)
					swprintf(v, CC_TEXT_MAX, L"%.0f ms (decode %.0f)", s->pc, s->dec);
				else
					swprintf(v, CC_TEXT_MAX, L"%.0f ms", s->pc);
				break;
			case 5: swprintf(v, CC_TEXT_MAX, L"%d, %d", s->net, s->local); break;
			case 6: swprintf(v, CC_TEXT_MAX, L"%.1f ms", s->draw); break;
			case 7: swprintf(v, CC_TEXT_MAX, L"%ls", s->hw ? L"Hardware" : L"Software"); break;
		}
		cc_text(l, 20, y + 4, 19, false, CC_LEFT, CC_TEXT2, cap[i]);
		cc_text(l, W - 20, y + 4, 19, true, CC_RIGHT, i ? CC_WHITE : s->weak ? CC_WARN : CC_GOOD, v);
	}
}

// The controller's battery is low: its drawing, lit orange, and what to do.
__attribute__((unused)) static void cc_battery_card(CcList *l, int level, float scale, int *w, int *h)
{
	const float W = 560, H = 150, in = 20;
	cc_small(l, scale, W, H, w, h);
	cc_fill(l, in, in, W - 2 * in, H - 2 * in, 26, 0x0B0D13EBu);
	for(int k = 4; k > 0; k--)
		cc_ring(l, in, in, W - 2 * in, H - 2 * in, 26, 4 * k, (CC_WARN & ~0xFFu) | 0x24);
	cc_ring(l, in, in, W - 2 * in, H - 2 * in, 26, 2, CC_WARN);
	cc_pad_art(l, in + 26, in + 15, 116, CC_WARN);
	cc_text(l, in + 168, in + 18, 26, true, CC_LEFT, CC_WHITE, level > 0 ? L"Battery low" : L"Battery almost empty");
	cc_text(l, in + 168, in + 56, 21, false, CC_LEFT, CC_TEXT3, level > 0 ? L"Plug in your controller soon" : L"Plug in your controller now");
}

// The words of a weak connection, over the orange edge.
__attribute__((unused)) static void cc_weak_pill(CcList *l, float scale, int *w, int *h)
{
	const float W = 356, H = 52;
	cc_small(l, scale, W, H, w, h);
	cc_fill(l, 1, 1, W - 2, H - 2, H / 2 - 1, 0x0B0D13EBu);
	cc_text(l, W / 2, 11, 22, false, CC_CENTER, CC_WHITE, L"The connection is weak");
}

static const CcHit *cc_hit_test(const CcList *l, float x, float y)
{
	// Parts first (buttons, sliders), then whole items.
	for(int pass = 0; pass < 2; pass++)
		for(int i = 0; i < l->nhit; i++)
		{
			const CcHit *t = &l->hit[i];
			if((t->part != 0) == (pass == 0) && x >= t->x && x < t->x + t->w && y >= t->y && y < t->y + t->h)
				return t;
		}
	return NULL;
}

// The menu opens on Resume, or on the way out when the stream is breaking up:
// Bitrate, one step lower, waiting for Cross.
__attribute__((unused)) static void cc_open(CcState *s)
{
	s->focus = CC_RESUME;
	s->adjusting = false;
	s->end_armed = false;
	s->fix = 0;
	if(!cc_breaking_up(s) || s->bitrate <= cc_bitrates[0])
		return;
	s->focus = CC_BITRATE;
	for(int i = 0; i < CC_BITRATES && cc_bitrates[i] < s->bitrate; i++)
		s->fix = cc_bitrates[i];
}

// The mouse: a click anywhere that isn't part of the menu closes it.
static CcAction cc_click(CcState *s, const CcList *l, float x, float y)
{
	const CcHit *t = cc_hit_test(l, x, y);
	s->fix = 0;
	if(s->end_armed)
	{
		// A click outside the dialog's buttons keeps playing.
		s->end_armed = false;
		return (CcAction){t && t->part == CC_LEAVE ? CC_DO_END : CC_DO_REDRAW, CC_END};
	}
	if(!t)
	{
		// The header is part of the menu too; the game between them isn't.
		if(y < l->oy + 130 * l->scale || y > l->oy + CC_SAY_Y * l->scale)
			return (CcAction){CC_DO_NOTHING, s->focus};
		return (CcAction){CC_DO_CLOSE, s->focus};
	}
	s->focus = t->item;
	if(t->part == -1 || t->part == 1)
	{
		CcAction a = cc_adjust(s, t->item, t->part);
		if(a.what == CC_DO_NOTHING)
			a.what = CC_DO_REDRAW;
		return a;
	}
	if(t->part == 2)
	{
		float f = (x - t->x) / t->w;
		f = f < 0 ? 0 : f > 1 ? 1 : f;
		if(t->item == CC_VOLUME)
		{
			int v = (int)(f * 20.0f + 0.5f) * 5;
			if(v != s->volume)
			{
				s->volume = v;
				return (CcAction){CC_DO_SET, CC_VOLUME};
			}
		}
		else if(t->item == CC_BITRATE || t->item == CC_PICTURE)
		{
			bool br = t->item == CC_BITRATE;
			int n = br ? CC_BITRATES : CC_PICTURES, i = (int)(f * n);
			i = i < 0 ? 0 : i > n - 1 ? n - 1 : i;
			if(br && cc_bitrates[i] != s->bitrate)
			{
				s->bitrate = cc_bitrates[i];
				s->apply_pending |= CC_PENDING_BITRATE;
				return (CcAction){CC_DO_SET, CC_BITRATE};
			}
			if(!br && i != s->picture)
			{
				s->picture = i;
				s->apply_pending |= CC_PENDING_PICTURE;
				return (CcAction){CC_DO_SET, CC_PICTURE};
			}
		}
		else if(t->item == CC_FSR)
		{
			int i = 6 - (int)(f * 6.0f + 0.5f);
			i = i < 0 ? 0 : i > 5 ? 5 : i;
			if(i != s->fsr)
			{
				s->fsr = i;
				return (CcAction){CC_DO_SET, CC_FSR};
			}
		}
		return (CcAction){CC_DO_REDRAW, t->item};
	}
	if(t->item >= CC_FIRST_CONTROL)
		return cc_activate(s, t->item);
	s->adjusting = false;
	return (CcAction){CC_DO_REDRAW, t->item};
}

// Mouse over an item focuses it (like the PS5 cursor); returns true if focus moved.
__attribute__((unused)) static bool cc_hover(CcState *s, const CcList *l, float x, float y)
{
	const CcHit *t = cc_hit_test(l, x, y);
	if(s->end_armed)
	{
		if(!t || s->end_pick == (t->part == CC_LEAVE))
			return false;
		s->end_pick = !s->end_pick;
		return true;
	}
	if(!t || t->item == s->focus)
		return false;
	s->focus = t->item;
	s->adjusting = false;
	s->fix = 0;
	return true;
}

__attribute__((unused)) static CcAction cc_wheel(CcState *s, const CcList *l, float x, float y, int dir)
{
	const CcHit *t = cc_hit_test(l, x, y);
	if(!t || t->item >= CC_FIRST_CONTROL)
		return (CcAction){CC_DO_NOTHING, s->focus};
	s->focus = t->item;
	s->fix = 0;
	CcAction a = cc_adjust(s, t->item, dir);
	if(a.what == CC_DO_NOTHING)
		a.what = CC_DO_REDRAW;
	return a;
}

#endif
