// PSRelay's Control Center, drawn inside the stream window (v1.35).
//
// This file is plain C with no Windows or GPU code: the menu's state, how it
// is laid out on a screen of any size, and how the controller, keyboard and
// mouse move around it. The engine turns the display list it produces into
// pixels (psrelay_engine.c, cc_render); tests/test_control_center.py compiles
// this file on its own to check navigation, fitting and hit-testing, and to
// render previews.
//
// Layout (v2.2, the user's approved glass-dashboard plan; design units on a
// 1920 x 1200 screen, scaled to fit): a header, five live tiles (score ring,
// frame-rate bars, bitrate line with the PS5's aim, latency bands, lost-frame
// dots), four settings tiles (Volume, Sharpness, Bitrate and Picture for the
// next reconnect), a dock of round controls (Resume, Reconnect | Overlay,
// Wi-Fi mode, Recovery, Full screen, Mic | End stream), button hints.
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

typedef struct
{
	int focus;      // CC_VOLUME .. CC_END
	bool adjusting; // a card's value is being changed with left/right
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
	int lost;
	double ps_target; // Mbps the PS5 says it's aiming for (0: not reported yet)
	int asked;        // Mbps this stream asked for
	double pc_ms;     // this PC's share of the latency (0: not measured)
	int fps_target;   // the stream's frame rate (30 or 60)
	// v2.2: the last minute, one sample a second, oldest first (cc_history_push).
	float h_fps[60], h_mbps[60];
	uint8_t h_lost[60]; // frames lost in that second
	int hist_n;         // samples so far (up to 60)
	int lost_prev;
	// Header.
	wchar_t console[64], route[96], pad[40], band[16], clock[8];
	int pad_family; // 0 PlayStation, 1 Xbox, 2 other, 3 Nintendo Switch (button hints)
	// Two-step End stream: the first Cross arms it ("Press again"), the
	// second ends the stream. Anything else disarms it; the engine also
	// disarms it after a few seconds.
	bool end_armed;
	// Bitrate (1) / Picture (2) changed here: they apply on Reconnect.
	int apply_pending;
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
};
enum
{
	CC_LEFT,
	CC_CENTER,
	CC_RIGHT
};
typedef struct
{
	int kind;
	float x, y, w, h, r, stroke;
	uint32_t rgba; // 0xRRGGBBAA
	float size;    // text/icon size in pixels
	bool bold;
	int align;
	wchar_t text[48];
} CcDraw;

typedef struct
{
	int item; // CC_* or -1 for a part of a card
	int part; // 0 the whole item, -1/+1 the minus/plus (or prev/next) buttons, 2 a slider bar
	float x, y, w, h;
} CcHit;

#define CC_MAX_DRAW 520
#define CC_MAX_HITS 40
typedef struct
{
	CcDraw d[CC_MAX_DRAW];
	int n;
	CcHit hit[CC_MAX_HITS];
	int nhit;
	float scale, ox, oy; // design -> screen
	float panel_y0;      // top of the live tiles (the menu slides from just below)
} CcList;

// Design-space positions (1920 x 1200). v2.2 (the user's glass-dashboard
// redesign, 11 Dec): three tiers read top to bottom. "Right now": five live
// tiles, read only, so focus never visits them (Hick's law: still 12 stops).
// "Adjust": the four settings tiles. Then the dock of round controls.
#define CC_LIVE_Y 380.0f
#define CC_LIVE_H 250.0f
static const float cc_live_x[5] = {120, 470, 850, 1270, 1610};
static const float cc_live_w[5] = {330, 360, 400, 320, 190};
#define CC_ADJ_Y 694.0f
#define CC_ADJ_H 168.0f
static const float cc_adj_x[4] = {120, 540, 960, 1400};
static const float cc_adj_w[4] = {400, 400, 420, 400};
#define CC_CONTROLS 8
static const float cc_ctrl_cx[CC_CONTROLS] = {247, 440, 669, 862, 1055, 1248, 1442, 1670};
#define CC_DOCK_Y 916.0f
#define CC_DOCK_H 196.0f
#define CC_CTRL_Y 938.0f
#define CC_CTRL_D 92.0f
#define CC_HIST 60

// The score ring: 36 dots on a 270-degree arc open at the bottom (unit
// vectors, so this file needs no maths library).
static const float cc_arc[36][2] = {{-0.7071f, 0.7071f}, {-0.7956f, 0.6058f}, {-0.8697f, 0.4935f}, {-0.9281f, 0.3723f},
	{-0.9697f, 0.2443f}, {-0.9937f, 0.1120f}, {-0.9997f, -0.0224f}, {-0.9877f, -0.1564f}, {-0.9578f, -0.2876f},
	{-0.9105f, -0.4136f}, {-0.8467f, -0.5320f}, {-0.7676f, -0.6409f}, {-0.6747f, -0.7381f}, {-0.5695f, -0.8220f},
	{-0.4540f, -0.8910f}, {-0.3303f, -0.9439f}, {-0.2006f, -0.9797f}, {-0.0673f, -0.9977f}, {0.0673f, -0.9977f},
	{0.2006f, -0.9797f}, {0.3303f, -0.9439f}, {0.4540f, -0.8910f}, {0.5695f, -0.8220f}, {0.6747f, -0.7381f},
	{0.7676f, -0.6409f}, {0.8467f, -0.5320f}, {0.9105f, -0.4136f}, {0.9578f, -0.2876f}, {0.9877f, -0.1564f},
	{0.9997f, -0.0224f}, {0.9937f, 0.1120f}, {0.9697f, 0.2443f}, {0.9281f, 0.3723f}, {0.8697f, 0.4935f},
	{0.7956f, 0.6058f}, {0.7071f, 0.7071f}};

// One second of live numbers into the last-minute history (oldest first).
// `lost` is the stream's running total; the history keeps each second's share.
__attribute__((unused)) static void cc_history_push(CcState *s, double fps, double mbps, int lost)
{
	if(s->hist_n == CC_HIST)
	{
		memmove(s->h_fps, s->h_fps + 1, sizeof(float) * (CC_HIST - 1));
		memmove(s->h_mbps, s->h_mbps + 1, sizeof(float) * (CC_HIST - 1));
		memmove(s->h_lost, s->h_lost + 1, CC_HIST - 1);
		s->hist_n--;
	}
	int d = s->hist_n || s->lost_prev ? lost - s->lost_prev : 0;
	s->h_fps[s->hist_n] = (float)fps;
	s->h_mbps[s->hist_n] = (float)mbps;
	s->h_lost[s->hist_n] = (uint8_t)(d < 0 ? 0 : d > 255 ? 255 : d);
	s->hist_n++;
	s->lost_prev = lost;
}

// The live score, 0..100 (-1 before 5 s of numbers), with the same rules as
// the stream summary's grade (psrelay/core/report.py grade()) over the last
// minute: frame rate against the target, seconds that lost frames (each is a
// repair or a freeze), and the round trip.
static int cc_score(const CcState *s)
{
	if(s->hist_n < 5)
		return -1;
	double fsum = 0;
	int lossy = 0;
	for(int i = 0; i < s->hist_n; i++)
		fsum += s->h_fps[i], lossy += s->h_lost[i] > 0;
	double tgt = s->fps_target > 0 ? s->fps_target : 60, ratio = fsum / s->hist_n / tgt;
	double score = 100;
	if(ratio < 0.98)
		score -= (0.98 - ratio) * 150;
	double per_min = lossy * 60.0 / s->hist_n;
	if(per_min > 0.2)
		score -= per_min * 20 > 25 ? 25 : per_min * 20;
	if(s->rtt > 40)
		score -= 10;
	return score < 0 ? 0 : score > 100 ? (int)100 : (int)(score + 0.5);
}

static const wchar_t *cc_grade(int score)
{
	return score < 0 ? L"Measuring" : score >= 90 ? L"Excellent" : score >= 75 ? L"Good" : score >= 55 ? L"Fair" : L"Poor";
}

static void cc_add(CcList *l, CcDraw d)
{
	if(l->n < CC_MAX_DRAW)
		l->d[l->n++] = d;
}

static void cc_fill(CcList *l, float x, float y, float w, float h, float r, uint32_t rgba)
{
	CcDraw d = {0};
	d.kind = CC_FILL;
	d.x = l->ox + x * l->scale;
	d.y = l->oy + y * l->scale;
	d.w = w * l->scale;
	d.h = h * l->scale;
	d.r = r * l->scale;
	d.rgba = rgba;
	cc_add(l, d);
}

static void cc_ring(CcList *l, float x, float y, float w, float h, float r, float stroke, uint32_t rgba)
{
	CcDraw d = {0};
	d.kind = CC_RING;
	d.x = l->ox + x * l->scale;
	d.y = l->oy + y * l->scale;
	d.w = w * l->scale;
	d.h = h * l->scale;
	d.r = r * l->scale;
	d.stroke = stroke * l->scale;
	d.rgba = rgba;
	cc_add(l, d);
}

static void cc_text(CcList *l, float x, float y, float size, bool bold, int align, uint32_t rgba, const wchar_t *text)
{
	CcDraw d = {0};
	d.kind = CC_TEXT;
	d.x = l->ox + x * l->scale;
	d.y = l->oy + y * l->scale;
	d.size = size * l->scale;
	d.bold = bold;
	d.align = align;
	d.rgba = rgba;
	wcsncpy(d.text, text, 47);
	cc_add(l, d);
}

// Icons by name; the engine maps them to Segoe MDL2 Assets, the preview to
// similar characters.
static void cc_icon(CcList *l, float cx, float cy, float size, uint32_t rgba, const wchar_t *name)
{
	CcDraw d = {0};
	d.kind = CC_ICON;
	d.w = d.h = size * 1.6f * l->scale;
	d.x = l->ox + cx * l->scale - d.w / 2;
	d.y = l->oy + cy * l->scale - d.h / 2;
	d.size = size * l->scale;
	d.rgba = rgba;
	wcsncpy(d.text, name, 47);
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
#define CC_CARD 0x1A1E28B3u  // ink-3 at 70%
#define CC_CTRL 0x1A1E28C7u  // ink-3 at 78%
#define CC_BLUE 0x1670D6FFu  // = --accent in psrelay/ui/web/style.css (v1.92: one token list, docs/ux-laws.md)
#define CC_RED 0xE5484DD9u
#define CC_KNOB 0xFFFFFF24u // rgba(255,255,255,.14)
#define CC_WARN 0xF0954BFFu // orange: something worth noticing (= --warn)
#define CC_CONTACT 0xFFC247FFu // amber: the live relay contact, nothing else (= --contact)
#define CC_ACCENT 0x6EA8F2FFu // light blue: a next step to take (= --accent-2)

static void cc_focus_ring(CcList *l, float x, float y, float w, float h, float r, bool blue)
{
	uint32_t c = blue ? CC_BLUE : CC_WHITE;
	// A soft glow, then the ring itself.
	cc_ring(l, x - 4, y - 4, w + 8, h + 8, r + 4, 14, (c & 0xFFFFFF00u) | 0x10);
	cc_ring(l, x - 2, y - 2, w + 4, h + 4, r + 2, 6, (c & 0xFFFFFF00u) | 0x26);
	cc_ring(l, x, y, w, h, r, 4, c);
}

#define CC_CAPTION 20 // card captions and round-button labels (design px; v1.92: 18 -> 20, at least 15 px on a 1080p screen)
#define CC_STATE 18   // a toggle's state under its label

static void cc_hint(CcList *l, float x, const wchar_t *glyph, const wchar_t *label, bool icon_glyph)
{
	cc_ring(l, x + 2, 1114, 28, 28, 14, 2, 0xC9D0DEFFu);
	if(icon_glyph)
		cc_icon(l, x + 16, 1128, 13, 0xC9D0DEFFu, glyph);
	else
		cc_text(l, x + 16, 1117, 15, true, CC_CENTER, 0xC9D0DEFFu, glyph);
	cc_text(l, x + 42, 1116, 18, false, CC_LEFT, 0xC9D0DEFFu, label);
}

#define CC_GOOD 0x4CC38AFFu   // = --good
#define CC_BAD 0xFF8A8DFFu    // = --bad
#define CC_DIM 0xFFFFFF1Fu    // an empty meter step or dot
#define CC_TILE 0x0B0D13C7u   // ink-1 at 78%, a tile over the blurred game
#define CC_EDGE 0xFFFFFF1Fu   // its 1 px edge (3:1 against the blurred game, WCAG 1.4.11)

// A rough width for text, to put a unit after a number (Segoe UI, digits).
static float cc_text_w(const wchar_t *t, float size, bool bold)
{
	return (float)wcslen(t) * size * (bold ? 0.6f : 0.52f);
}

static void cc_tile(CcList *l, float x, float y, float w, float h)
{
	cc_fill(l, x, y, w, h, 28, CC_TILE);
	cc_ring(l, x, y, w, h, 28, 1, CC_EDGE);
}

static void cc_dot(CcList *l, float cx, float cy, float d, uint32_t rgba)
{
	cc_fill(l, cx - d / 2, cy - d / 2, d, d, d / 2, rgba);
}

// A big number with its unit after it.
static void cc_number(CcList *l, float x, float y, float size, const wchar_t *value, const wchar_t *unit)
{
	cc_text(l, x, y, size, true, CC_LEFT, CC_WHITE, value);
	if(unit && unit[0])
		cc_text(l, x + cc_text_w(value, size, true) + 10, y + size * 0.42f, 22, false, CC_LEFT, CC_TEXT2, unit);
}

static uint32_t cc_grade_color(int score)
{
	return score < 0 ? CC_TEXT2 : score >= 75 ? CC_GOOD : score >= 55 ? CC_WARN : CC_BAD;
}

// Round trip bands (the summary's own words; Great/Good/OK/Slow).
static int cc_rtt_band(double rtt)
{
	return rtt < 40 ? 0 : rtt < 80 ? 1 : rtt < 120 ? 2 : 3;
}

static void cc_live_tiles(CcList *l, const CcState *s)
{
	wchar_t b[96];
	cc_text(l, 120, CC_LIVE_Y - 46, 17, true, CC_LEFT, CC_TEXT2, L"Right now, updates every second");
	for(int i = 0; i < 5; i++)
		cc_tile(l, cc_live_x[i], CC_LIVE_Y, cc_live_w[i], CC_LIVE_H);
	float y = CC_LIVE_Y;

	// 1. Score: one dot ring, the number inside, the word under it (never
	// inside: v2.1's overflow lesson).
	int score = cc_score(s);
	uint32_t gc = cc_grade_color(score);
	float cx = cc_live_x[0] + cc_live_w[0] / 2, cy = y + 108, r = 74;
	int lit = score < 0 ? 0 : (score * 36 + 50) / 100;
	for(int k = 0; k < 36; k++)
		cc_dot(l, cx + cc_arc[k][0] * r, cy + cc_arc[k][1] * r, 10, k < lit ? gc : CC_DIM);
	if(score >= 0)
		swprintf(b, 96, L"%d", score);
	else
		swprintf(b, 96, L"–");
	cc_text(l, cx, cy - 34, 46, true, CC_CENTER, CC_WHITE, b);
	cc_text(l, cx, cy + 18, 15, false, CC_CENTER, CC_TEXT2, L"of 100");
	cc_text(l, cx, y + 196, 20, true, CC_CENTER, gc, cc_grade(score));

	// 2. Frame rate: the number, and one bar a second for the last minute.
	float x = cc_live_x[1], w = cc_live_w[1];
	double tgt = s->fps_target > 0 ? s->fps_target : 60;
	cc_text(l, x + 30, y + 26, CC_CAPTION, false, CC_LEFT, CC_TEXT3, L"Frame rate");
	swprintf(b, 96, L"%.1f", s->fps);
	cc_number(l, x + 30, y + 58, 56, b, L"fps");
	float bw = (w - 60) / CC_HIST;
	for(int i = 0; i < s->hist_n; i++)
	{
		double v = s->h_fps[i], f = (v - tgt * 0.5) / (tgt * 0.5);
		f = f < 0.08 ? 0.08 : f > 1 ? 1 : f;
		float bh = (float)(60 * f), bx = x + 30 + (CC_HIST - s->hist_n + i) * bw;
		cc_fill(l, bx, y + 212 - bh, bw * 0.66f, bh, 1, v < tgt * 0.9 ? CC_WARN : (CC_GOOD & 0xFFFFFF00u) | 0xD9);
	}
	cc_text(l, x + 30, y + 220, 15, false, CC_LEFT, CC_TEXT2, L"1 min ago");
	cc_text(l, x + w - 30, y + 220, 15, false, CC_RIGHT, CC_TEXT2, L"now");

	// 3. Bitrate: the number against what was asked, a filled line of the last
	// minute and a dashed line where the PS5 is aiming.
	x = cc_live_x[2], w = cc_live_w[2];
	cc_text(l, x + 30, y + 26, CC_CAPTION, false, CC_LEFT, CC_TEXT3, L"Bitrate");
	bool aim = s->ps_target > 0 && s->asked > 0;
	if(aim)
	{
		swprintf(b, 96, L"PS5 aims for %.0f", s->ps_target);
		cc_text(l, x + w - 30, y + 28, 17, false, CC_RIGHT, s->ps_target < s->asked * 0.55 ? CC_WARN : CC_TEXT2, b);
		float tw = cc_text_w(b, 17, false);
		for(int k = 0; k < 3; k++)
			cc_fill(l, x + w - 30 - tw - 38 + k * 9, y + 39, 6, 2, 0, 0xFFFFFF99u);
	}
	swprintf(b, 96, L"%.1f", s->mbps);
	wchar_t unit[32];
	if(s->asked > 0)
		swprintf(unit, 32, L"Mbps, %d asked", s->asked); // v2.12: what this stream asked for (Adjust is the next one)
	else
		swprintf(unit, 32, L"Mbps");
	cc_number(l, x + 30, y + 58, 56, b, unit);
	// Scaled to the line itself (and the PS5's aim), so its shape shows.
	double top = 5;
	for(int i = 0; i < s->hist_n; i++)
		if(s->h_mbps[i] > top)
			top = s->h_mbps[i];
	if(s->ps_target > top)
		top = s->ps_target;
	top *= 1.25;
	float ch = 84, cb = y + 226;
	bw = (w - 60) / CC_HIST;
	for(int i = 0; i < s->hist_n; i++)
	{
		float vh = (float)(s->h_mbps[i] / top * ch), bx = x + 30 + (CC_HIST - s->hist_n + i) * bw;
		if(vh < 2)
			vh = 2;
		cc_fill(l, bx, cb - vh, bw + 0.5f, vh, 0, (CC_ACCENT & 0xFFFFFF00u) | 0x47);
		cc_fill(l, bx, cb - vh, bw + 0.5f, 3, 0, CC_ACCENT);
	}
	if(aim)
	{
		float ty = cb - (float)(s->ps_target / top * ch);
		for(float dx = 0; dx < w - 60; dx += 14)
			cc_fill(l, x + 30 + dx, ty, 8, 2, 0, 0xFFFFFF8Cu);
	}

	// 4. Latency: the round trip, its band in words, this PC's share, and a
	// four-band meter with a marker.
	x = cc_live_x[3], w = cc_live_w[3];
	cc_text(l, x + 30, y + 26, CC_CAPTION, false, CC_LEFT, CC_TEXT3, L"Latency");
	swprintf(b, 96, L"%.0f", s->rtt);
	cc_number(l, x + 30, y + 58, 56, b, L"ms");
	static const wchar_t *const bands[4] = {L"Great", L"Good", L"OK", L"Slow"};
	static const uint32_t band_c[4] = {CC_GOOD, CC_GOOD, CC_WARN, CC_BAD};
	int band = cc_rtt_band(s->rtt);
	if(s->pc_ms > 0)
		swprintf(b, 96, L"%ls · network, plus %.0f on this PC", bands[band], s->pc_ms);
	else
		swprintf(b, 96, L"%ls · to your PS5 and back", bands[band]);
	cc_text(l, x + 30, y + 132, 16, true, CC_LEFT, band_c[band], b);
	float mx = x + 30, mw = w - 60, sw = (mw - 18) / 4;
	for(int k = 0; k < 4; k++)
	{
		cc_fill(l, mx + k * (sw + 6), y + 176, sw, 12, 6, (band_c[k] & 0xFFFFFF00u) | 0xD9);
		cc_text(l, mx + k * (sw + 6) + sw / 2, y + 198, 15, false, CC_CENTER, CC_TEXT2, bands[k]);
	}
	static const double edges[5] = {0, 40, 80, 120, 200};
	double v = s->rtt < 199 ? s->rtt : 199, frac = (v - edges[band]) / (edges[band + 1] - edges[band]);
	float px = mx + band * (sw + 6) + (float)frac * sw;
	cc_fill(l, px - 5, y + 166, 10, 32, 5, 0x000000B3u);
	cc_fill(l, px - 3, y + 168, 6, 28, 3, CC_WHITE);

	// 5. Lost: frames lost in the last 30 s, one dot a second.
	x = cc_live_x[4], w = cc_live_w[4];
	cc_text(l, x + 22, y + 26, CC_CAPTION, false, CC_LEFT, CC_TEXT3, L"Lost");
	int n30 = 0;
	for(int i = s->hist_n > 30 ? s->hist_n - 30 : 0; i < s->hist_n; i++)
		n30 += s->h_lost[i];
	swprintf(b, 96, L"%d", n30);
	cc_text(l, x + 22, y + 58, 56, true, CC_LEFT, n30 ? CC_WARN : CC_WHITE, b);
	// v2.12: a word with the amber, so colour isn't the only signal.
	cc_text(l, x + 22, y + 128, 15, false, CC_LEFT, CC_TEXT2, n30 == 0 ? L"none, last 30 s" : n30 > 10 ? L"many, last 30 s" : L"some, last 30 s");
	for(int k = 0; k < 30; k++)
	{
		int i = s->hist_n - 30 + k; // oldest of the 30 first
		uint32_t c = i < 0 ? CC_DIM : s->h_lost[i] ? CC_WARN : (CC_GOOD & 0xFFFFFF00u) | 0xD9;
		cc_dot(l, x + 27 + (k % 10) * 14.6f, y + 172 + (k / 10) * 18, 10, c);
	}
}

// A row of steps (Sharpness, Bitrate, Picture); `on` is how many are filled,
// `cur` the one ringed. Gaps after `pair` steps group them (Picture).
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

static void cc_steps(CcList *l, float x, float y, float w, int n, int on, int cur, int pair, uint32_t fill)
{
	float gap = 8, extra = pair ? 10 : 0, groups = pair ? (float)(n / pair - 1) : 0;
	float sw = (w - gap * (n - 1) - extra * groups) / n, sx = x;
	for(int k = 0; k < n; k++)
	{
		cc_fill(l, sx, y, sw, 20, 10, k < on ? fill : CC_DIM);
		if(k == cur)
			cc_ring(l, sx, y, sw, 20, 10, 3, CC_WHITE);
		sx += sw + gap + (pair && k % pair == pair - 1 ? extra : 0);
	}
}

static void cc_adjust_tiles(CcList *l, const CcState *s)
{
	wchar_t b[96];
	cc_text(l, 120, CC_ADJ_Y - 46, 17, true, CC_LEFT, CC_TEXT2, L"Adjust");
	for(int i = 0; i < 4; i++)
	{
		float x = cc_adj_x[i], w = cc_adj_w[i], y = CC_ADJ_Y;
		cc_tile(l, x, y, w, CC_ADJ_H);
		cc_hit(l, CC_VOLUME + i, 0, x, y, w, CC_ADJ_H);
		const wchar_t *cap = L"";
		float mx = x + 28, mw = w - 56, my = y + 70;
		bool pending = false;
		switch(CC_VOLUME + i)
		{
			case CC_VOLUME:
				cap = L"Volume";
				swprintf(b, 96, L"%d%%", s->volume);
				cc_fill(l, mx, my, mw, 64, 32, CC_KNOB);
				if(s->volume > 0)
					cc_fill(l, mx, my, 64 + (mw - 64) * s->volume / 100.0f, 64, 32, CC_BLUE);
				cc_icon(l, mx + 32, my + 32, 22, CC_WHITE, s->volume ? L"volume" : L"mute");
				cc_hit(l, CC_VOLUME, 2, mx, my, mw, 64);
				break;
			case CC_FSR:
				cap = L"Sharpness";
				swprintf(b, 96, L"%ls", s->fsr_on ? cc_fsr_names[s->fsr] : L"Off in Settings");
				cc_steps(l, mx, my, mw, 6, s->fsr_on ? 6 - s->fsr : 0, s->fsr_on ? 5 - s->fsr : -1, 0, CC_BLUE);
				cc_text(l, mx, my + 34, 15, false, CC_LEFT, CC_TEXT2, L"Lightest");
				cc_text(l, mx + mw, my + 34, 15, false, CC_RIGHT, CC_TEXT2, L"Strongest");
				cc_hit(l, CC_FSR, 2, mx, my - 10, mw, 40);
				break;
			case CC_BITRATE:
				cap = L"Bitrate";
				swprintf(b, 96, L"%d Mbps", s->bitrate);
			{
				int bi = cc_bitrate_index(s->bitrate);
				cc_steps(l, mx, my, mw, CC_BITRATES, bi + 1, bi, 0, CC_BLUE);
				cc_text(l, mx, my + 34, 15, false, CC_LEFT, CC_TEXT2, L"15");
				cc_text(l, mx + mw * 7.5f / CC_BITRATES, my + 34, 15, false, CC_CENTER, CC_TEXT2, L"50");
				cc_text(l, mx + mw, my + 34, 15, false, CC_RIGHT, CC_TEXT2, L"100");
			}
				cc_hit(l, CC_BITRATE, 2, mx, my - 10, mw, 40);
				pending = s->apply_pending & CC_PENDING_BITRATE;
				break;
			case CC_PICTURE:
				cap = L"Picture";
				// 2K: 1080p from the PS5, upscaled on this PC.
				if(cc_pictures[s->picture][0] == 1440)
					swprintf(b, 96, L"2K upscaled · %d", cc_pictures[s->picture][1]);
				else
					swprintf(b, 96, L"%dp · %d", cc_pictures[s->picture][0], cc_pictures[s->picture][1]);
				cc_steps(l, mx, my, mw, 6, 0, s->picture, 2, CC_BLUE);
				{
					static const wchar_t *const names[3] = {L"720p", L"1080p", L"2K"};
					for(int k = 0; k < 3; k++)
						cc_text(l, mx + mw * (k * 2 + 1) / 6.0f, my + 34, 15, false, CC_CENTER, CC_TEXT2, names[k]);
				}
				cc_hit(l, CC_PICTURE, 2, mx, my - 10, mw, 40);
				pending = s->apply_pending & CC_PENDING_PICTURE;
				break;
		}
		cc_text(l, x + 28, y + 24, CC_CAPTION, false, CC_LEFT, CC_TEXT3, cap);
		cc_text(l, x + w - 28, y + 24, CC_CAPTION, true, CC_RIGHT, CC_WHITE, b);
		if(i >= 2)
			cc_text(l, x + 28, y + 130, 16, pending, CC_LEFT, pending ? CC_ACCENT : CC_TEXT2,
					pending ? L"Reconnect to apply" : L"Next reconnect");
	}
	// Picture's selected step is blue (v2.13: blue is the selected choice): fill it on top (cc_steps fills from the left).
	{
		float x = cc_adj_x[3] + 28, mw = cc_adj_w[3] - 56, gap = 8, extra = 10;
		float sw = (mw - gap * 5 - extra * 2) / 6, sx = x;
		for(int k = 0; k < s->picture; k++)
			sx += sw + gap + (k % 2 == 1 ? extra : 0);
		cc_fill(l, sx, CC_ADJ_Y + 70, sw, 20, 10, CC_BLUE);
		cc_ring(l, sx, CC_ADJ_Y + 70, sw, 20, 10, 3, CC_WHITE);
	}
}

// Lays the menu out for a W x H window (pixels). Everything stays on screen:
// the 1920 x 1200 design is scaled down to fit (or up, on bigger screens) and
// centred.
static void cc_build(const CcState *s, int W, int H, CcList *l)
{
	memset(l, 0, sizeof(*l));
	float sx = W / 1920.0f, sy = H / 1200.0f;
	l->scale = sx < sy ? sx : sy;
	l->ox = (W - 1920.0f * l->scale) / 2;
	l->oy = (H - 1200.0f * l->scale) / 2;
	l->panel_y0 = l->oy + CC_LIVE_Y * l->scale;
	wchar_t b[96];

	// Header: the console on the left; controller, Wi-Fi band and the time on the right.
	// v2.13: the relay contact from the app icon, closed onto the amber dot
	// (the stream is live). Two circles and a level arm: drawable as fills.
	cc_fill(l, 122, 113, 14, 14, 7, CC_TEXT2);
	cc_fill(l, 132, 117, 32, 6, 3, CC_TEXT2);
	cc_fill(l, 160, 109, 22, 22, 11, CC_CONTACT);
	cc_text(l, 200, 84, 30, true, CC_LEFT, CC_WHITE, s->console[0] ? s->console : L"PS5");
	cc_text(l, 200, 124, 19, false, CC_LEFT, CC_TEXT3, s->route);
	cc_text(l, 1800, 100, 32, true, CC_RIGHT, CC_WHITE, s->clock);
	if(s->pad[0] && s->band[0])
		swprintf(b, 96, L"%ls      %ls", s->pad, s->band);
	else
		swprintf(b, 96, L"%ls", s->pad[0] ? s->pad : s->band);
	cc_text(l, 1690, 108, 20, false, CC_RIGHT, CC_TEXT3, b);

	cc_live_tiles(l, s);
	cc_adjust_tiles(l, s);

	// The dock: the round controls in one pill, as wide as the tiles above it.
	cc_fill(l, 120, CC_DOCK_Y, 1680, CC_DOCK_H, CC_DOCK_H / 2, CC_TILE);
	cc_ring(l, 120, CC_DOCK_Y, 1680, CC_DOCK_H, CC_DOCK_H / 2, 1, CC_EDGE);
	cc_fill(l, 554, CC_CTRL_Y, 1, CC_CTRL_D, 0, 0xFFFFFF2Eu);
	cc_fill(l, 1555, CC_CTRL_Y, 1, CC_CTRL_D, 0, 0xFFFFFF2Eu);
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
		uint32_t bg = CC_CTRL;
		const wchar_t *icon = L"", *label = L"", *state = NULL;
		bool on = false;
		switch(item)
		{
			case CC_RESUME: icon = L"play"; label = L"Resume"; break;
			// v1.88 (UX laws: Von Restorff, feedback loops): a waiting Bitrate or
			// Picture change makes Reconnect stand out as the way to apply it.
			case CC_RECONNECT: icon = L"refresh"; label = s->apply_pending ? L"Apply now" : L"Reconnect"; if(s->apply_pending) bg = CC_BLUE; break;
			case CC_STATS: icon = L"stats"; label = L"Overlay"; state = stats_states[s->stats % 3]; on = s->stats != 0; break;
			case CC_WIFI: icon = L"wifi"; label = L"Wi-Fi mode"; state = s->wifi ? L"On" : L"Off"; on = s->wifi; break;
			case CC_RECOVERY: icon = L"shield"; label = L"Recovery"; state = rec_states[s->recovery % 3]; on = s->recovery != 0; break;
			case CC_FULLSCREEN: icon = L"fullscreen"; label = L"Full screen"; state = s->fullscreen ? L"On" : L"Off"; on = s->fullscreen; break;
			case CC_MIC: icon = L"mic"; label = L"Mic"; state = mic_states[s->mic & 3]; on = s->mic == 1; break;
			case CC_END: icon = L"power"; label = s->end_armed ? L"Press again" : L"End stream"; bg = CC_RED; break;
		}
		if(on)
			bg = (CC_BLUE & 0xFFFFFF00u) | 0x59; // "on": a blue fill with a blue edge
		cc_fill(l, cx - d / 2, cy - d / 2, d, d, d / 2, bg);
		cc_ring(l, cx - d / 2, cy - d / 2, d, d, d / 2, on ? 2 : 1, on ? CC_ACCENT : 0xFFFFFF1Fu);
		if(sel)
			cc_focus_ring(l, cx - d / 2, cy - d / 2, d, d, d / 2, false);
		cc_icon(l, cx, cy, sel ? 36 : 32, CC_WHITE, icon);
		if(sel && item == CC_END && s->end_armed)
			cc_ring(l, cx - d / 2 - 8, cy - d / 2 - 8, d + 16, d + 16, d / 2 + 8, 3, CC_RED | 0xFFu);
		cc_text(l, cx, CC_CTRL_Y + CC_CTRL_D + 14, CC_CAPTION, sel, CC_CENTER, sel ? CC_WHITE : CC_TEXT3, label);
		if(state)
			cc_text(l, cx, CC_CTRL_Y + CC_CTRL_D + 42, CC_STATE, true, CC_CENTER, on ? CC_ACCENT : CC_TEXT2, state);
		cc_hit(l, item, 0, cx - 73, CC_CTRL_Y - 6, 146, CC_CTRL_D + 70);
	}

	// Focus on a settings tile.
	if(s->focus < CC_FIRST_CONTROL)
	{
		int i = s->focus;
		cc_focus_ring(l, cc_adj_x[i], CC_ADJ_Y, cc_adj_w[i], CC_ADJ_H, 28, s->adjusting);
		if(s->adjusting)
			cc_text(l, cc_adj_x[i] + cc_adj_w[i] - 28, CC_ADJ_Y + 130, 16, true, CC_RIGHT, CC_ACCENT, L"◀ ▶ change");
	}

	// Button hints, matching the controller in use. A Switch pad's confirm
	// button is B and its back button A (by position, like the app's glyphs).
	bool ps = s->pad_family == 0, sw = s->pad_family == 3;
	const wchar_t *ok = ps ? L"cross" : sw ? L"B" : L"A", *back = ps ? L"circle" : sw ? L"A" : L"B";
	if(s->adjusting)
	{
		cc_hint(l, 1440, ok, L"Done", ps);
		cc_hint(l, 1600, L"lr", L"Change", true);
	}
	else if(s->end_armed && s->focus == CC_END)
	{
		cc_hint(l, 1440, ok, L"End stream", ps);
		cc_hint(l, 1640, back, L"Cancel", ps);
	}
	else
	{
		cc_hint(l, 1462, ok, L"Select", ps);
		cc_hint(l, 1590, back, L"Back", ps);
		cc_hint(l, 1708, L"menu", L"Close", true);
	}
	if(!s->pad[0]) // mouse and keyboard only: controller players have the button hints
		cc_text(l, 120, 1148, 18, false, CC_LEFT, 0x9AA3B5FFu, L"Click outside the menu to close it");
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
			// Ask first, like the PS5's own Power menu: Cross again to end.
			if(s->end_armed)
				a.what = CC_DO_END;
			s->end_armed = !s->end_armed;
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
// Down from a tile: the nearest button under it, never End stream; Bitrate
// and Picture go to Reconnect, which is what applies their changes.
static int cc_other_row(int item)
{
	int best = CC_RECONNECT;
	float bd = 1e9f;
	if(item < CC_FIRST_CONTROL)
	{
		if(item == CC_BITRATE || item == CC_PICTURE)
			return CC_RECONNECT;
		float x0 = cc_adj_x[item], x1 = x0 + cc_adj_w[item], x = (x0 + x1) / 2;
		for(int k = 0; k < CC_CONTROLS; k++)
		{
			float c = cc_ctrl_cx[k], d = c > x ? c - x : x - c;
			if(CC_FIRST_CONTROL + k != CC_END && c >= x0 && c <= x1 && d < bd)
				bd = d, best = CC_FIRST_CONTROL + k;
		}
	}
	else
	{
		float x = cc_ctrl_cx[item - CC_FIRST_CONTROL];
		for(int k = 0; k < 4; k++)
		{
			float c = cc_adj_x[k] + cc_adj_w[k] / 2, d = c > x ? c - x : x - c;
			if(d < bd)
				bd = d, best = k;
		}
	}
	return best;
}

// key: "up" "down" "left" "right" "cross" "circle" "options".
static CcAction cc_key(CcState *s, const char *key)
{
	CcAction a = {CC_DO_NOTHING, s->focus};
	bool card = s->focus < CC_FIRST_CONTROL;
	bool armed = s->end_armed;
	if(strcmp(key, "cross"))
		s->end_armed = false; // any other key cancels End stream
	if(!strcmp(key, "options"))
		return (CcAction){CC_DO_CLOSE, s->focus};
	if(!strcmp(key, "circle"))
	{
		if(armed)
			return (CcAction){CC_DO_REDRAW, s->focus}; // only cancels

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

// The mouse: a click anywhere that isn't part of the menu closes it.
static CcAction cc_click(CcState *s, const CcList *l, float x, float y)
{
	const CcHit *t = cc_hit_test(l, x, y);
	if(!t || t->item != CC_END)
		s->end_armed = false;
	if(!t)
	{
		// The header is part of the menu too; everything else is "outside".
		if((y < l->oy + 170 * l->scale && y > l->oy + 70 * l->scale)
				|| (y > l->oy + (CC_LIVE_Y - 56) * l->scale && y < l->oy + (CC_DOCK_Y + CC_DOCK_H) * l->scale
					&& x > l->ox + 110 * l->scale && x < l->ox + 1810 * l->scale))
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
	if(!t || t->item == s->focus)
		return false;
	s->focus = t->item;
	s->adjusting = false;
	s->end_armed = false;
	return true;
}

__attribute__((unused)) static CcAction cc_wheel(CcState *s, const CcList *l, float x, float y, int dir)
{
	const CcHit *t = cc_hit_test(l, x, y);
	if(!t || t->item >= CC_FIRST_CONTROL)
		return (CcAction){CC_DO_NOTHING, s->focus};
	s->focus = t->item;
	s->end_armed = false;
	CcAction a = cc_adjust(s, t->item, dir);
	if(a.what == CC_DO_NOTHING)
		a.what = CC_DO_REDRAW;
	return a;
}

#endif
