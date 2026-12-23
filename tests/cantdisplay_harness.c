/* The PS5 saying "this can't be shown over Remote Play" (test_cant_display.py).
 * libchiaki's own ctrl.c, given the two display messages it gets when the PS5
 * starts and ends something it won't share, with and without someone
 * listening. The rest of libchiaki isn't needed and isn't linked. */
#include "ctrl.c"
#include <stdio.h>
#include <string.h>

static int calls, last = -1;
static void heard(void *user, bool cant) { (void)user; calls++; last = cant; }
static void quiet(ChiakiLogLevel l, const char *m, void *u) { (void)l; (void)m; (void)u; }

static void messages(ChiakiCtrl *c)
{
	uint8_t a_on[] = {1}, a_off[] = {0}, b_block[] = {0, 0}, b_clear[] = {1, 0xff};
	ctrl_message_received_displaya(c, a_off, 0); /* empty: ignored */
	ctrl_message_received_displaya(c, a_on, 1);
	ctrl_message_received_displayb(c, b_block, 1); /* too short: ignored */
	ctrl_message_received_displayb(c, b_block, 2);
	ctrl_message_received_displayb(c, b_clear, 2);
	ctrl_message_received_displaya(c, a_off, 1);
}

int main(int argc, char **argv)
{
	static ChiakiSession s;
	static ChiakiLog log = {CHIAKI_LOG_ALL, quiet, NULL};
	s.log = &log;
	s.ctrl.session = &s;
	if(argc > 1 && !strcmp(argv[1], "listen"))
		s.display_sink.cantdisplay_cb = heard;
	messages(&s.ctrl);
	printf("calls=%d last=%d\n", calls, last);
	return 0;
}
