// PSRelay's Control Center, drawn inside the stream window (v1.35).
//
// This file is plain C with no Windows or GPU code: the menu's state, how it
// is laid out on a screen of any size, and how the controller, keyboard and
// mouse move around it. The engine turns the display list it produces into
// pixels (psrelay_engine.c, cc_render); tests/test_control_center.py compiles
// this file on its own to check navigation, fitting and hit-testing, and to
// render previews.
//
// Layout (approved mockup, design units on a 1920 x 1200 screen, scaled to
// fit): a PS5-style header, a row of cards (live numbers, Volume, FSR
// sharpness, Bitrate and Picture for the next reconnect), a row of round
// controls (Resume, Reconnect | Stats, Wi-Fi mode, Recovery, Full screen,
// Mic | End stream), button hints bottom right.
#ifndef PSRELAY_CC_LAYOUT_H
#define PSRELAY_CC_LAYOUT_H

#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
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
	int bitrate;    // Mbps, 15..50, next reconnect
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

#define CC_MAX_DRAW 192
#define CC_MAX_HITS 32
typedef struct
{
	CcDraw d[CC_MAX_DRAW];
	int n;
	CcHit hit[CC_MAX_HITS];
	int nhit;
	float scale, ox, oy; // design -> screen
	float panel_y0;      // top of the cards row (the menu slides from just below)
} CcList;

// Design-space positions (1920 x 1200).
static const float cc_card_x[5] = {120, 562, 870, 1178, 1500};
static const float cc_card_w[5] = {420, 286, 286, 300, 300};
#define CC_CARD_Y 636.0f
#define CC_CARD_H 250.0f
#define CC_CONTROLS 8
static const float cc_ctrl_cx[CC_CONTROLS] = {180, 326, 510, 656, 802, 948, 1094, 1279};
#define CC_CTRL_Y 920.0f
#define CC_CTRL_D 96.0f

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
#define CC_TEXT2 0xAAB3C5FFu // captions
#define CC_TEXT3 0xCFD5E2FFu // labels
#define CC_CARD 0x282C389Eu  // rgba(40,44,56,.62)
#define CC_CTRL 0x282C38B3u  // rgba(40,44,56,.70)
#define CC_BLUE 0x2F6BFFFFu  // = --accent in psrelay/ui/web/style.css (v1.92: one token list, docs/ux-laws.md)
#define CC_RED 0xDC2626D9u
#define CC_KNOB 0xFFFFFF24u // rgba(255,255,255,.14)
#define CC_WARN 0xFFC857FFu // amber: something worth noticing (= --warn)
#define CC_ACCENT 0x8FB4FFFFu // light blue: a next step to take (= --accent-2)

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

static void cc_card_caption_c(CcList *l, int i, const wchar_t *text, uint32_t rgba)
{
	cc_text(l, cc_card_x[i] + 30, CC_CARD_Y + 28, CC_CAPTION, false, CC_LEFT, rgba, text);
}

static void cc_card_caption(CcList *l, int i, const wchar_t *text)
{
	cc_card_caption_c(l, i, text, CC_TEXT2);
}

static void cc_slider_card(CcList *l, const CcState *s, int i, int item, const wchar_t *caption, const wchar_t *value,
		float frac, const wchar_t *icon)
{
	float x = cc_card_x[i], w = cc_card_w[i];
	cc_card_caption(l, i, caption);
	cc_text(l, x + 32, CC_CARD_Y + 88, 30, true, CC_LEFT, CC_WHITE, value);
	float bx = x + 32, by = CC_CARD_Y + 164, bw = w - 64, bh = 58;
	cc_fill(l, bx, by, bw, bh, 29, CC_KNOB);
	if(frac > 0)
		cc_fill(l, bx, by, bh + (bw - bh) * frac, bh, 29, 0xFFFFFFEBu);
	cc_icon(l, bx + 29, by + 29, 22, frac > 0 ? 0x1A1D26FFu : CC_WHITE, icon);
	cc_hit(l, item, 2, bx, by, bw, bh);
	(void)s;
}

static void cc_stepper_card(CcList *l, int i, int item, const wchar_t *caption, const wchar_t *value, bool arrows,
		bool pending)
{
	float x = cc_card_x[i];
	cc_card_caption_c(l, i, pending ? L"Reconnect to apply" : caption, pending ? CC_ACCENT : CC_TEXT2);
	cc_text(l, x + 30, CC_CARD_Y + 88, 32, true, CC_LEFT, CC_WHITE, value);
	for(int k = 0; k < 2; k++)
	{
		float bx = x + 30 + k * 64, by = CC_CARD_Y + 166;
		cc_fill(l, bx, by, 52, 52, 26, CC_KNOB);
		cc_icon(l, bx + 26, by + 26, 20, CC_WHITE, arrows ? (k ? L"next" : L"prev") : (k ? L"plus" : L"minus"));
		cc_hit(l, item, k ? 1 : -1, bx, by, 52, 52);
	}
}

static void cc_hint(CcList *l, float x, const wchar_t *glyph, const wchar_t *label, bool icon_glyph)
{
	cc_ring(l, x + 2, 1114, 28, 28, 14, 2, 0xC9D0DEFFu);
	if(icon_glyph)
		cc_icon(l, x + 16, 1128, 13, 0xC9D0DEFFu, glyph);
	else
		cc_text(l, x + 16, 1117, 15, true, CC_CENTER, 0xC9D0DEFFu, glyph);
	cc_text(l, x + 42, 1116, 18, false, CC_LEFT, 0xC9D0DEFFu, label);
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
	l->panel_y0 = l->oy + CC_CARD_Y * l->scale;
	wchar_t b[96];

	// Header: the console on the left; controller, Wi-Fi band and the time on the right.
	cc_fill(l, 120, 100, 44, 44, 22, CC_KNOB);
	cc_icon(l, 142, 122, 18, CC_WHITE, L"play");
	cc_text(l, 180, 92, 24, true, CC_LEFT, CC_WHITE, s->console[0] ? s->console : L"PS5");
	cc_text(l, 180, 126, 18, false, CC_LEFT, CC_TEXT2, s->route);
	cc_text(l, 1800, 106, 24, true, CC_RIGHT, CC_WHITE, s->clock);
	if(s->pad[0] && s->band[0])
		swprintf(b, 96, L"%ls   \u00B7   %ls", s->pad, s->band);
	else
		swprintf(b, 96, L"%ls", s->pad[0] ? s->pad : s->band);
	cc_text(l, 1716, 110, 20, false, CC_RIGHT, CC_TEXT3, b);

	// Cards.
	for(int i = 0; i < 5; i++)
	{
		cc_fill(l, cc_card_x[i], CC_CARD_Y, cc_card_w[i], CC_CARD_H, 30, CC_CARD);
		cc_ring(l, cc_card_x[i], CC_CARD_Y, cc_card_w[i], CC_CARD_H, 30, 1, 0xFFFFFF0Fu);
	}
	// Live numbers.
	cc_card_caption(l, 0, L"Right now");
	const float vx[3] = {150, 307, 457};
	const wchar_t *units[3] = {L"fps", L"Mbps", L"ms"};
	double vals[3] = {s->fps, s->mbps, s->rtt};
	for(int k = 0; k < 3; k++)
	{
		swprintf(b, 96, k == 1 ? L"%.1f" : k == 0 ? L"%.1f" : L"%.0f", vals[k]);
		cc_text(l, vx[k], CC_CARD_Y + 88, 40, true, CC_LEFT, CC_WHITE, b);
		cc_text(l, vx[k], CC_CARD_Y + 140, CC_CAPTION, false, CC_LEFT, CC_TEXT2, units[k]);
	}
	// What the PS5 is aiming for: low after a network hiccup (it can stay
	// there; Reconnect resets it), which explains a soft picture.
	if(s->ps_target > 0 && s->asked > 0)
	{
		swprintf(b, 96, L"PS5 aiming for %.0f of %d Mbps", s->ps_target, s->asked);
		cc_text(l, 150, CC_CARD_Y + 186, 17, false, CC_LEFT,
				s->ps_target < s->asked * 0.55 ? CC_WARN : CC_TEXT2, b);
	}
	if(s->lost > 0)
		swprintf(b, 96, L"%d frame%ls lost so far", s->lost, s->lost == 1 ? L"" : L"s");
	else
		swprintf(b, 96, L"No frames lost so far");
	cc_text(l, 150, CC_CARD_Y + (s->ps_target > 0 && s->asked > 0 ? 212 : 202), 18, false, CC_LEFT, CC_TEXT2, b);

	swprintf(b, 96, L"%d%%", s->volume);
	cc_slider_card(l, s, 1, CC_VOLUME, L"Volume", b, s->volume / 100.0f, s->volume ? L"volume" : L"mute");
	swprintf(b, 96, L"%ls", s->fsr_on ? cc_fsr_names[s->fsr] : L"FSR is off");
	cc_slider_card(l, s, 2, CC_FSR, s->fsr_on ? L"FSR sharpness" : L"FSR sharpness \u00B7 Settings", b,
			(6 - s->fsr) / 6.0f, L"sharp");
	swprintf(b, 96, L"%d Mbps", s->bitrate);
	cc_stepper_card(l, 3, CC_BITRATE, L"Bitrate \u00B7 next reconnect", b, false, s->apply_pending & CC_PENDING_BITRATE);
	// 2K: 1080p from the PS5, upscaled on this PC (like PXPlay).
	if(cc_pictures[s->picture][0] == 1440)
		swprintf(b, 96, L"2K upscaled \u00B7 %d", cc_pictures[s->picture][1]);
	else
		swprintf(b, 96, L"%dp \u00B7 %d", cc_pictures[s->picture][0], cc_pictures[s->picture][1]);
	cc_stepper_card(l, 4, CC_PICTURE, L"Picture \u00B7 next reconnect", b, true, s->apply_pending & CC_PENDING_PICTURE);
	for(int i = 1; i < 5; i++)
		cc_hit(l, CC_VOLUME + i - 1, 0, cc_card_x[i], CC_CARD_Y, cc_card_w[i], CC_CARD_H);

	// Controls row, PS5-style: round buttons, the focused one a little bigger.
	cc_fill(l, 418, CC_CTRL_Y, 1, CC_CTRL_D, 0, 0xFFFFFF2Eu);
	cc_fill(l, 1187, CC_CTRL_Y, 1, CC_CTRL_D, 0, 0xFFFFFF2Eu);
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
			bg = CC_BLUE;
		cc_fill(l, cx - d / 2, cy - d / 2, d, d, d / 2, bg);
		cc_ring(l, cx - d / 2, cy - d / 2, d, d, d / 2, 1, 0xFFFFFF14u);
		if(sel)
			cc_focus_ring(l, cx - d / 2, cy - d / 2, d, d, d / 2, false);
		cc_icon(l, cx, cy, sel ? 38 : 34, CC_WHITE, icon);
		if(sel && item == CC_END && s->end_armed)
			cc_ring(l, cx - d / 2 - 8, cy - d / 2 - 8, d + 16, d + 16, d / 2 + 8, 3, CC_RED | 0xFFu);
		cc_text(l, cx, CC_CTRL_Y + CC_CTRL_D + 20, CC_CAPTION, sel, CC_CENTER, sel ? CC_WHITE : CC_TEXT3, label);
		if(state)
			cc_text(l, cx, CC_CTRL_Y + CC_CTRL_D + 48, CC_STATE, true, CC_CENTER, on ? CC_ACCENT : CC_TEXT2, state);
		cc_hit(l, item, 0, cx - 73, CC_CTRL_Y - 6, 146, CC_CTRL_D + 54);
	}

	// Focus on a card.
	if(s->focus < CC_FIRST_CONTROL)
	{
		int i = s->focus + 1;
		cc_focus_ring(l, cc_card_x[i], CC_CARD_Y, cc_card_w[i], CC_CARD_H, 30, s->adjusting);
		if(s->adjusting)
			cc_text(l, cc_card_x[i] + cc_card_w[i] - 26, CC_CARD_Y + 28, CC_CAPTION, true, CC_RIGHT, CC_ACCENT, L"\u25C0 \u25B6");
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
		cc_hint(l, 1400, ok, L"End stream", ps);
		cc_hint(l, 1600, back, L"Cancel", ps);
	}
	else
	{
		cc_hint(l, 1462, ok, L"Select", ps);
		cc_hint(l, 1590, back, L"Back", ps);
		cc_hint(l, 1708, L"menu", L"Close", true);
	}
	if(!s->pad[0]) // mouse and keyboard only: controller players have the button hints
		cc_text(l, 120, 1118, 18, false, CC_LEFT, 0x9AA3B5FFu, L"Click outside the menu to close it");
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
			s->bitrate += dir * 5;
			s->bitrate = s->bitrate < 15 ? 15 : s->bitrate > 50 ? 50 : s->bitrate;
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

// The item in the other row. Up from a button: the nearest card. Down from a
// card: the nearest button under that card, never End stream; with none
// (Bitrate, Picture), Reconnect, which is what applies their changes.
static int cc_other_row(int item)
{
	float x;
	if(item < CC_FIRST_CONTROL)
		x = cc_card_x[item + 1] + cc_card_w[item + 1] / 2;
	else
		x = cc_ctrl_cx[item - CC_FIRST_CONTROL];
	int best = CC_RECONNECT;
	float bd = 1e9f;
	if(item < CC_FIRST_CONTROL)
		for(int k = 0; k < CC_CONTROLS; k++)
		{
			float c = cc_ctrl_cx[k], x0 = cc_card_x[item + 1], x1 = x0 + cc_card_w[item + 1];
			float d = c > x ? c - x : x - c;
			if(CC_FIRST_CONTROL + k != CC_END && c >= x0 && c <= x1 && d < bd)
				bd = d, best = CC_FIRST_CONTROL + k;
		}
	else
		for(int k = 0; k < 4; k++)
		{
			float c = cc_card_x[k + 1] + cc_card_w[k + 1] / 2;
			float d = c > x ? c - x : x - c;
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
		if(y < l->oy + 170 * l->scale && y > l->oy + 70 * l->scale)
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
