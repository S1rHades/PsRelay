// Test harness for engine/cc_layout.h (compiled by tests/test_control_center.py).
//   cc_harness layout W H [focus] [adjusting] [end_armed] [apply_pending] [pad_family]
//                                               -> the display list as JSON lines
//   cc_harness is-weak <bits>     -> 1 or 0, one bit a second, the newest last
//   cc_harness small top|side|battery|weak|volume|hold|blocked [weak or level] [scale] -> one of the small lists, its size first
//   cc_harness open [lossy]                     -> what the menu opens on, and Cross
//   cc_harness keys "down right cross ..."      -> state after each key
//   cc_harness click W H x y                    -> the action a click gives
//   cc_harness mouse W H "move x y down x y up x y key cross 0 ..." -> state after each
#include "../engine/cc_layout.h"
#include <stdlib.h>

static void init(CcState *s)
{
	memset(s, 0, sizeof(*s));
	s->focus = CC_RESUME;
	s->volume = 60; s->fsr = 1; s->fsr_on = true; s->bitrate = 30; s->picture = 3;
	s->pad_level = 2; s->minutes = 48;
	cc_set_slots(s, getenv("CC_SLOTS") ? getenv("CC_SLOTS") : "overlay,wifi,recovery,fullscreen,mic"); // the places of v2.26
	if(getenv("CC_TIMER")) { s->timer = atoi(getenv("CC_TIMER")); wcscpy(s->timer_at, L"23:30"); }
	if(getenv("CC_ASKING")) s->asking = atoi(getenv("CC_ASKING"));
	wcscpy(s->output, L"Headphones");
	s->stats = 1; s->wifi = true; s->recovery = 1; s->fps = 59.8; s->mbps = 10.8; s->rtt = 94; s->ps_target = 11; s->asked = 40;
	wcscpy(s->console, L"Living Room PS5"); wcscpy(s->route, L"Streaming through PSN · 1080p 60 · HEVC");
	wcscpy(s->pad, L"DualSense"); wcscpy(s->band, L"5 GHz"); wcscpy(s->clock, L"21:47");
	// v2.2: a minute of history, with a short dip and one lossy second.
	s->fps_target = 60;
	for(int i = 0; i < 60; i++)
		cc_history_push(s, i == 41 ? 51.0 : 59.6 + (i % 3) * 0.1, 9.0 + (i % 7) * 0.6 - (i > 38 && i < 42 ? 5.0 : 0.0), 94, i >= 47 ? 2 : 0);
}

static void json_text(const wchar_t *t)
{
	putchar('"');
	for(; *t; t++)
		if(*t == '"' || *t == '\\') printf("\\%c", (char)*t);
		else if(*t < 128) putchar((char)*t);
		else printf("\\u%04x", (unsigned)*t);
	putchar('"');
}

int main(int argc, char **argv)
{
	CcState s; CcList l; init(&s);
	if(getenv("CC_LANG")) cc_set_lang(getenv("CC_LANG"));
	if(getenv("CC_CLOCK")) { mbstowcs(s.clock, getenv("CC_CLOCK"), 11); if(s.timer) wcscpy(s.timer_at, s.clock); }
	if(argc >= 3 && !strcmp(argv[1], "is-weak"))
	{
		printf("%d\n", cc_weak((unsigned)strtoul(argv[2], NULL, 2)));
		return 0;
	}
	bool small = argc >= 3 && !strcmp(argv[1], "small");
	if(small || (argc >= 4 && !strcmp(argv[1], "layout")))
	{
		if(small)
		{
			int n = argc > 3 ? atoi(argv[3]) : 0, w, h;
			float k = argc > 4 ? (float)atof(argv[4]) : 1;
			CcHud hud = {60, 1.8, 38.8, 14, 9, 0, 3.1, 2, 0, true, n != 0, getenv("CC_SHOW") ? (unsigned)atoi(getenv("CC_SHOW")) : 0, 2, L"21:47"};
			wcscpy(hud.clock, s.clock);
			if(!strcmp(argv[2], "top")) cc_hud_top(&l, &hud, k, &w, &h);
			else if(!strcmp(argv[2], "side")) cc_hud_side(&l, &hud, k, &w, &h);
			else if(!strcmp(argv[2], "battery")) cc_battery_card(&l, n, k, &w, &h);
			else if(!strcmp(argv[2], "volume")) cc_volume_bar(&l, n, k, &w, &h);
			else if(!strcmp(argv[2], "hold")) cc_hold_card(&l, n, k, &w, &h);
			else if(!strcmp(argv[2], "blocked")) cc_blocked_card(&l, n, k, &w, &h);
			else cc_weak_pill(&l, n != 0, k, &w, &h);
			printf("{\"canvas\":[%d,%d]}\n", w, h);
		}
		else
		{
		if(argc > 4) s.focus = atoi(argv[4]);
		if(argc > 5) s.adjusting = atoi(argv[5]);
		if(argc > 6) s.end_armed = atoi(argv[6]);
		if(argc > 7) s.apply_pending = atoi(argv[7]);
		if(argc > 8) s.pad_family = atoi(argv[8]);
		if(argc > 9) s.end_pick = s.quality_pick = atoi(argv[9]);
		s.quality_open = getenv("CC_QUALITY_OPEN") != NULL;
		s.mouse = getenv("CC_MOUSE") != NULL;
		s.hot = s.mouse && atoi(getenv("CC_MOUSE"));
		cc_build(&s, atoi(argv[2]), atoi(argv[3]), &l);
		}
		for(int i = 0; i < l.n; i++)
		{
			CcDraw *d = &l.d[i];
			printf("{\"kind\":%d,\"x\":%.2f,\"y\":%.2f,\"w\":%.2f,\"h\":%.2f,\"r\":%.2f,\"stroke\":%.2f,\"rgba\":%u,\"size\":%.2f,\"bold\":%d,\"align\":%d,\"text\":",
					d->kind, d->x, d->y, d->w, d->h, d->r, d->stroke, d->rgba, d->size, d->bold, d->align);
			json_text(d->text); printf("}\n");
		}
		for(int i = 0; i < l.nhit; i++)
			printf("{\"hit\":%d,\"part\":%d,\"x\":%.2f,\"y\":%.2f,\"w\":%.2f,\"h\":%.2f}\n", l.hit[i].item, l.hit[i].part, l.hit[i].x, l.hit[i].y, l.hit[i].w, l.hit[i].h);
		return 0;
	}
	if(argc >= 2 && !strcmp(argv[1], "open"))
	{
		if(argc > 2) // frames lost in 5 more seconds
			for(int i = 0; i < 5; i++)
				cc_history_push(&s, 59, 9, 94, 4 + i * 2);
		if(argc > 3) s.bitrate = atoi(argv[3]);
		cc_open(&s);
		int focus = s.focus, fix = s.fix;
		cc_build(&s, 1920, 1080, &l);
		CcAction a = cc_key(&s, "cross");
		printf("focus=%d fix=%d what=%d bitrate=%d\n", focus, fix, a.what, s.bitrate);
		for(int i = 0; i < l.n; i++)
			if(l.d[i].kind == CC_TEXT) { json_text(l.d[i].text); printf("\n"); }
		return 0;
	}
	if(argc >= 3 && !strcmp(argv[1], "keys"))
	{
		if(argc > 3) s.bitrate = atoi(argv[3]); // a rate auto bitrate chose (may sit between choices)
		char *k = strtok(argv[2], " ");
		while(k)
		{
			CcAction a = cc_key(&s, k);
			printf("%s focus=%d adjusting=%d what=%d item=%d volume=%d fsr=%d bitrate=%d picture=%d stats=%d wifi=%d recovery=%d fullscreen=%d end_armed=%d end_pick=%d apply_pending=%d timer=%d quality_open=%d quality_pick=%d\n",
					k, s.focus, s.adjusting, a.what, a.item, s.volume, s.fsr, s.bitrate, s.picture, s.stats, s.wifi, s.recovery, s.fullscreen, s.end_armed, s.end_pick, s.apply_pending, s.timer, s.quality_open, s.quality_pick);
			k = strtok(NULL, " ");
		}
		return 0;
	}
	if(argc >= 6 && !strcmp(argv[1], "click"))
	{
		cc_build(&s, atoi(argv[2]), atoi(argv[3]), &l);
		CcAction a = cc_click(&s, &l, (float)atof(argv[4]), (float)atof(argv[5]));
		// A second click at the same spot (End stream asks first: this one misses its dialog).
		if(argc > 6 && !strcmp(argv[6], "twice"))
			a = cc_click(&s, &l, (float)atof(argv[4]), (float)atof(argv[5]));
		printf("what=%d item=%d focus=%d volume=%d bitrate=%d end_armed=%d\n", a.what, a.item, s.focus, s.volume, s.bitrate, s.end_armed);
		return 0;
	}
	if(argc >= 5 && !strcmp(argv[1], "mouse"))
	{
		int W = atoi(argv[2]), H = atoi(argv[3]);
		for(char *k = strtok(argv[4], " "); k; k = strtok(NULL, " "))
		{
			char *x = strtok(NULL, " "), *y = strtok(NULL, " ");
			cc_build(&s, W, H, &l);
			CcAction a = {CC_DO_NOTHING, s.focus};
			if(!strcmp(k, "move") && s.drag) a = cc_drag(&s, &l, (float)atof(x));
			else if(!strcmp(k, "move")) a.what = cc_hover(&s, &l, (float)atof(x), (float)atof(y)) ? CC_DO_REDRAW : CC_DO_NOTHING;
			else if(!strcmp(k, "down")) a = cc_click(&s, &l, (float)atof(x), (float)atof(y));
			else if(!strcmp(k, "up")) a = cc_drop(&s);
			else a = cc_key(&s, x);
			printf("%s what=%d item=%d focus=%d mouse=%d hot=%d volume=%d bitrate=%d end_armed=%d quality_open=%d\n",
					k, a.what, a.item, s.focus, s.mouse, s.hot, s.volume, s.bitrate, s.end_armed, s.quality_open);
		}
		return 0;
	}
	return 2;
}
