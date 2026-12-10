"""v2.0 STUN race (scripts/patch_libchiaki.py, patch_stun): every STUN server
is asked at once, the list is reordered by who answered first and the silent
ones are dropped. Checked with fake STUN servers on this machine, compiled
against the real chiaki-ng v1.10.1 headers (CHIAKI_SRC or build/chiaki-ng-src);
skipped when the source or gcc is missing. The patch itself is also applied to
a copy of holepunch.c to check it lands where it should."""

import os
import shutil
import socket
import struct
import subprocess
import threading
import time

import pytest

from tests.test_libchiaki_video import _patcher, _src

COOKIE = 0x2112A442


class FakeStun:
    """A STUN server on 127.0.0.1 that answers after `delay` s, or never."""

    def __init__(self, delay, ignore_first=0, empty=False):
        self.delay = delay
        self.empty = empty
        self.ignore_first = ignore_first
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.sock.bind(("127.0.0.1", 0))
        self.sock.settimeout(0.2)
        self.port = self.sock.getsockname()[1]
        self.asked = 0
        self.stop = False
        self.t = threading.Thread(target=self.run, daemon=True)
        self.t.start()

    def run(self):
        while not self.stop:
            try:
                data, addr = self.sock.recvfrom(512)
            except OSError:
                continue
            self.asked += 1
            if self.delay is None or len(data) < 20 or self.asked <= self.ignore_first:
                continue
            tid = data[8:20]
            time.sleep(self.delay)
            ip = struct.unpack("!I", socket.inet_aton(addr[0]))[0]
            attr = b"" if self.empty else struct.pack("!HHBBHI", 0x0020, 8, 0, 1, addr[1] ^ (COOKIE >> 16), ip ^ COOKIE)
            self.sock.sendto(struct.pack("!HHI", 0x0101, len(attr), COOKIE) + tid + attr, addr)

    def close(self):
        self.stop = True
        self.t.join()
        self.sock.close()


HARNESS = r"""
#include <stdio.h>
#include <stdarg.h>
#include <time.h>
#ifdef _WIN32
#include <winsock2.h>
#include <ws2tcpip.h>
#include <windows.h>
#else
#include <netinet/in.h>
#include <arpa/inet.h>
#include <sys/select.h>
#include <netdb.h>
#endif
#include <chiaki/log.h>
#include <chiaki/time.h>
#include "stun.h"
void chiaki_log(ChiakiLog *log, ChiakiLogLevel level, const char *fmt, ...)
{ va_list a; va_start(a, fmt); vprintf(fmt, a); va_end(a); printf("\n"); }
uint32_t chiaki_random_32(void) { return (uint32_t)rand(); }
ChiakiErrorCode chiaki_random_bytes_crypt(uint8_t *buf, size_t n) { for(size_t i = 0; i < n; i++) buf[i] = (uint8_t)rand(); return CHIAKI_ERR_SUCCESS; }
#ifdef _WIN32
uint64_t chiaki_time_now_monotonic_us(void) { LARGE_INTEGER f, c; QueryPerformanceFrequency(&f); QueryPerformanceCounter(&c); return (uint64_t)(c.QuadPart * 1000000.0 / f.QuadPart); }
#else
uint64_t chiaki_time_now_monotonic_us(void) { struct timespec t; clock_gettime(CLOCK_MONOTONIC, &t); return (uint64_t)t.tv_sec * 1000000 + t.tv_nsec / 1000; }
#endif
%(fn)s
int main(int argc, char **argv)
{
#ifdef _WIN32
	WSADATA wsa;
	WSAStartup(MAKEWORD(2, 2), &wsa);
#endif
	srand((unsigned)time(NULL));
	StunServer list[16];
	size_t n = 0;
	for(int i = 1; i < argc; i++)
	{
		char *c = strrchr(argv[i], ':');
		*c = 0;
		list[n].host = strdup(argv[i]);
		list[n].port = (uint16_t)atoi(c + 1);
		n++;
	}
	uint64_t t0 = chiaki_time_now_monotonic_ms();
	size_t m = psrelay_stun_rank(NULL, list, n);
	printf("RESULT %zu %llu\n", m, (unsigned long long)(chiaki_time_now_monotonic_ms() - t0));
	for(size_t i = 0; i < m; i++)
		printf("SERVER %s:%u\n", list[i].host, (unsigned)list[i].port);
	return 0;
}
"""


@pytest.fixture(scope="module")
def race(tmp_path_factory):
    src = _src()
    if src is None or shutil.which("gcc") is None:
        pytest.skip("no chiaki-ng source or gcc")
    tmp = tmp_path_factory.mktemp("stun")
    m = _patcher()
    c = tmp / "race.c"
    c.write_text(HARNESS.replace("%(fn)s", m.STUN_RANK_FN), encoding="utf-8")
    exe = tmp / "race"
    libs = ["-lws2_32"] if os.name == "nt" else []  # the Windows CI job runs this with MSYS2's gcc
    subprocess.run(["gcc", "-O1", "-w", f"-I{src}/lib/include", f"-I{src}/lib/src/remote", str(c), "-o", str(exe), *libs], check=True)

    def run(*servers):
        out = subprocess.run([str(exe), *servers], capture_output=True, text=True, timeout=20).stdout
        res = [l for l in out.splitlines() if l.startswith("RESULT")][0].split()
        kept = [l.split()[1] for l in out.splitlines() if l.startswith("SERVER")]
        return int(res[1]), int(res[2]), kept, out

    return run


def test_fastest_first_and_silent_servers_dropped(race):
    fast, slow, mid, dead1, dead2 = FakeStun(0), FakeStun(0.12), FakeStun(0.04), FakeStun(None), FakeStun(None)
    try:
        n, ms, kept, out = race(*(f"127.0.0.1:{s.port}" for s in (dead1, slow, fast, dead2, mid)),
                                "no-such-stun.invalid:3478")
    finally:
        for s in (fast, slow, mid, dead1, dead2):
            s.close()
    assert n == 3, out
    assert kept == [f"127.0.0.1:{s.port}" for s in (fast, mid, slow)], out
    assert 1400 <= ms <= 2500, out  # fewer than 4 answered: waits the whole 1.5 s, never the old 5 s per dead server
    assert "skipping 127.0.0.1:%d (no answer)" % dead1.port in out
    assert all(s.asked == 1 for s in (fast, slow, mid))  # answered: asked once
    assert all(s.asked == 3 for s in (dead1, dead2))  # silent: resent at 0.5 s and 1 s, then given up


def test_a_lost_request_does_not_drop_a_working_server(race):
    lossy, ok = FakeStun(0, ignore_first=1), FakeStun(0)
    try:
        n, ms, kept, out = race(f"127.0.0.1:{lossy.port}", f"127.0.0.1:{ok.port}")
    finally:
        lossy.close()
        ok.close()
    assert n == 2 and kept == [f"127.0.0.1:{ok.port}", f"127.0.0.1:{lossy.port}"], out
    assert 450 <= ms < 1000, out  # answered after the 0.5 s resend; all answered, so no full wait


def test_four_answers_end_the_wait_early(race):
    live = [FakeStun(d) for d in (0, 0.01, 0.02, 0.03, 0.05)]
    dead = FakeStun(None)
    try:
        n, ms, kept, out = race(f"127.0.0.1:{dead.port}", *(f"127.0.0.1:{s.port}" for s in live))
    finally:
        for s in live + [dead]:
            s.close()
    assert n == 5, out
    assert ms < 900, out  # 4th answer + 250 ms settle, not the full 1.5 s
    assert kept[0] == f"127.0.0.1:{live[0].port}"


def test_no_answers_leave_the_list_as_it_was(race):
    dead = [FakeStun(None) for _ in range(3)]
    try:
        n, ms, kept, out = race(*(f"127.0.0.1:{s.port}" for s in dead))
    finally:
        for s in dead:
            s.close()
    assert n == 3 and kept == [f"127.0.0.1:{s.port}" for s in dead], out
    assert "trying them one by one as before" in out


def test_patch_lands_in_holepunch(tmp_path):
    src = _src()
    if src is None:
        pytest.skip("no chiaki-ng source")
    shutil.copytree(src / "lib", tmp_path / "lib")
    m = _patcher()
    m.patch_stun(tmp_path)
    text = (tmp_path / "lib" / "src" / "remote" / "holepunch.c").read_text(encoding="utf-8")
    assert text.index("static size_t psrelay_stun_rank(") < text.index("static bool get_client_addr_remote_stun(Session *session, char *address, uint16_t *port, chiaki_socket_t *sock, bool ipv4)\n{")
    call = text.index("psrelay_stun_rank(session->log, session->stun_server_list")
    assert text.index("get_stun_servers(session);", text.index("static bool get_client_addr_remote_stun(Session *session, char *address, uint16_t *port, chiaki_socket_t *sock, bool ipv4)\n{")) < call
    m.patch_stun(tmp_path)  # running it twice changes nothing
    assert (tmp_path / "lib" / "src" / "remote" / "holepunch.c").read_text(encoding="utf-8") == text


def test_an_answer_with_no_address_does_not_count(race):
    empty, ok = FakeStun(0, empty=True), FakeStun(0.05)
    try:
        n, ms, kept, out = race(f"127.0.0.1:{empty.port}", f"127.0.0.1:{ok.port}")
    finally:
        empty.close()
        ok.close()
    assert n == 1 and kept == [f"127.0.0.1:{ok.port}"], out


def test_nothing_sendable_returns_at_once(race):
    n, ms, kept, out = race("no-such-stun.invalid:3478", "also-not.invalid:3478")
    assert n == 2 and kept == ["no-such-stun.invalid:3478", "also-not.invalid:3478"], out
    assert ms < 1000, out  # no 1.5 s wait when no request went out (here: the name lookups failing)
