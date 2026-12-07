/* PSRelay test: chiaki_rudp_send_recv against a fake PS5 on a local UDP pair. */
#include <chiaki/remote/rudp.h>
#include <chiaki/log.h>
#include <chiaki/thread.h>
#include <chiaki/time.h>
#include <stdio.h>
#include <string.h>
#include <stdlib.h>
#include <unistd.h>
#include <arpa/inet.h>
#include <sys/socket.h>
#include <stdint.h>

/* The patched rudp.c counts resends and acks here; libchiaki keeps these in
 * takionsendbuffer.c, which the harness doesn't build. */
volatile long psrelay_link_resends_since_ack = 0;
volatile uint64_t psrelay_link_last_ack_ms = 0;

static int ps5;               /* the fake PS5's socket */
static int mode;              /* 1: Ack then reply; 2: silent 4 s then reply; 3: never answer */
static volatile int requests; /* requests the PS5 got */

static void put(uint8_t *b, uint16_t type, const uint8_t *data, size_t n, size_t *len)
{
	uint16_t size = (uint16_t)((0xC << 12) | (8 + n));
	*(uint16_t *)b = htons(size);
	*(uint32_t *)(b + 2) = htonl(0x244F244F);
	*(uint16_t *)(b + 6) = htons(type);
	memcpy(b + 8, data, n);
	*len = 8 + n;
}

static void *ps5_func(void *u)
{
	(void)u;
	uint64_t t0 = chiaki_time_now_monotonic_ms();
	while(1)
	{
		uint8_t in[1500];
		ssize_t r = recv(ps5, in, sizeof(in), 0);
		if(r <= 0)
			return NULL;
		uint16_t type = ntohs(*(uint16_t *)(in + 6));
		if(type == 0x2030) /* SESSION_MESSAGE: an HTTP-style request */
			requests++;
		else
			continue;
		uint8_t out[256]; size_t n;
		if(mode == 1)
		{
			uint8_t ack[6] = { 0xfb, 0x88, 0x29, 0xef, 0x00, 0xfd };
			put(out, 0x2430, ack, sizeof(ack), &n); /* a bare Ack first, like 6 Dec 14:19 */
			send(ps5, out, n, 0);
			usleep(300 * 1000); /* the reply 300 ms later */
		}
		if(mode == 2 && chiaki_time_now_monotonic_ms() - t0 < 4000)
			continue; /* a blackout: requests lost */
		if(mode == 3)
			continue;
		const char reply[] = "\x00\x07HTTP/1.1 200 OK\r\n\r\n";
		put(out, 0x0230, (const uint8_t *)reply, sizeof(reply) - 1, &n);
		send(ps5, out, n, 0);
	}
}

int main(int argc, char **argv)
{
	mode = atoi(argv[1]);
	int s[2];
	if(socketpair(AF_UNIX, SOCK_DGRAM, 0, s) != 0)
		return 2;
	ps5 = s[1];
	ChiakiLog log;
	chiaki_log_init(&log, CHIAKI_LOG_ALL & ~CHIAKI_LOG_VERBOSE, chiaki_log_cb_print, NULL);
	chiaki_socket_t sock = s[0];
	ChiakiRudp rudp = chiaki_rudp_init(&sock, &log);
	ChiakiThread t;
	chiaki_thread_create(&t, ps5_func, NULL);
	RudpMessage msg;
	uint8_t req[] = "GET /x HTTP/1.1\r\n\r\n";
	uint64_t t0 = chiaki_time_now_monotonic_ms();
	ChiakiErrorCode err = mode == 3
		? chiaki_rudp_send_recv(rudp, &msg, NULL, 0, 1, ACK, FINISH, 0, 3)
		: chiaki_rudp_send_recv(rudp, &msg, req, sizeof(req) - 1, 1, SESSION_MESSAGE, CTRL_MESSAGE, 2, 3);
	uint64_t ms = chiaki_time_now_monotonic_ms() - t0;
	printf("RESULT err=%d requests=%d ms=%llu\n", (int)err, requests, (unsigned long long)ms);
	if(err == CHIAKI_ERR_SUCCESS)
		chiaki_rudp_message_pointers_free(&msg);
	printf("OK\n");
	fflush(stdout);
	_exit(0);
}
