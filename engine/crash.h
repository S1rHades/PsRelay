// Where the engine crashed (v2.32). A crash used to leave no trace: the log
// just stopped. Now the last lines of the engine's output say what happened:
//
//   CRASH code=0xC0000005 psrelay-engine.exe+0x1a2b3 run_s=812 writing 0x0
//   CRASH #0 psrelay-engine.exe+0x1a2b3
//   CRASH #1 libplacebo-360.dll+0x4c5d6 ...
//
// Lines in the log rather than a memory dump: a dump holds the PSN token and
// the console's keys. These hold only file names and offsets, and go where the
// log goes, so sharing them follows the player's "Share stream logs" choice.
// scripts/read_crash.py turns them into function names.
//
// Not seen here: heap corruption and stack-cookie failures (Windows ends the
// process without asking); PSRelay logs their exit code.
#pragma once
#include <windows.h>
#include <signal.h>
#include <stdarg.h>
#include <stdio.h>
#include <stdlib.h>

static double crash_run_s(void); // how long this run had been going

// Straight to the pipe: the crashed thread may hold stdio's locks or the heap's.
static void crash_line(const char *fmt, ...)
{
	char buf[400];
	va_list ap;
	va_start(ap, fmt);
	int n = vsnprintf(buf, sizeof(buf), fmt, ap);
	va_end(ap);
	DWORD wrote;
	if(n > 0)
		WriteFile(GetStdHandle(STD_OUTPUT_HANDLE), buf, n < (int)sizeof(buf) ? (DWORD)n : (DWORD)sizeof(buf) - 1, &wrote, NULL);
}

// "file.dll+0x123" (never the folder: it can hold the Windows user name).
static const char *crash_where(DWORD64 pc, char *out, size_t size)
{
	HMODULE m = NULL;
	char path[MAX_PATH] = "";
	if(!pc || !GetModuleHandleExA(GET_MODULE_HANDLE_EX_FLAG_FROM_ADDRESS | GET_MODULE_HANDLE_EX_FLAG_UNCHANGED_REFCOUNT, (LPCSTR)(uintptr_t)pc, &m)
			|| !GetModuleFileNameA(m, path, sizeof(path)))
		snprintf(out, size, "?+0x%llx", (unsigned long long)pc);
	else
	{
		const char *name = strrchr(path, '\\');
		snprintf(out, size, "%s+0x%llx", name ? name + 1 : path, (unsigned long long)(pc - (DWORD64)(uintptr_t)m));
	}
	return out;
}

static void crash_report(DWORD code, const CONTEXT *at, const char *what)
{
	static volatile LONG crashed_thread;
	LONG first = InterlockedCompareExchange(&crashed_thread, (LONG)GetCurrentThreadId(), 0);
	if(first && first != (LONG)GetCurrentThreadId())
		Sleep(INFINITE); // another thread crashed first: let it finish its lines
	if(!first) // (else walking the stack crashed too: what's written is what there is)
	{
		CONTEXT c = *at;
		char where[MAX_PATH + 24];
		crash_line("\nCRASH code=0x%08lX %s run_s=%.0f %s\n", code, crash_where(c.Rip, where, sizeof(where)), crash_run_s(), what);
		for(int i = 0; i < 40 && (i == 0 || c.Rip); i++) // the first can be 0: a call to a null function pointer
		{
			crash_line("CRASH #%d %s\n", i, crash_where(c.Rip, where, sizeof(where)));
			DWORD64 base, frame;
			void *handler;
			RUNTIME_FUNCTION *f = RtlLookupFunctionEntry(c.Rip, &base, NULL);
			if(f)
				RtlVirtualUnwind(UNW_FLAG_NHANDLER, base, c.Rip, f, &c, &handler, &frame, NULL);
			else if(i == 0) // a leaf function, or a call to a bad address: the caller is on top of the stack
			{
				c.Rip = *(DWORD64 *)(uintptr_t)c.Rsp;
				c.Rsp += 8;
			}
			else
				break;
		}
	}
	// Ended here rather than by Windows, whose error reporting may take
	// seconds (PSRelay is waiting to reconnect) and keep a memory dump.
	TerminateProcess(GetCurrentProcess(), code);
}

static LONG WINAPI crash_filter(EXCEPTION_POINTERS *e)
{
	const EXCEPTION_RECORD *r = e->ExceptionRecord;
	char what[64] = "";
	if(r->ExceptionCode == EXCEPTION_ACCESS_VIOLATION && r->NumberParameters >= 2)
		snprintf(what, sizeof(what), "%s 0x%llx", r->ExceptionInformation[0] == 1 ? "writing" : r->ExceptionInformation[0] == 8 ? "running" : "reading",
				(unsigned long long)r->ExceptionInformation[1]);
	crash_report(r->ExceptionCode, e->ContextRecord, what);
	return EXCEPTION_EXECUTE_HANDLER;
}

static void crash_abort(int sig)
{
	(void)sig;
	CONTEXT c;
	RtlCaptureContext(&c);
	crash_report(3, &c, "abort"); // 3: abort()'s own exit code
}

static void crash_install(void)
{
	_set_error_mode(_OUT_TO_STDERR); // a failed assert() goes to the log, not to a message box the stream waits behind
	SetUnhandledExceptionFilter(crash_filter);
	signal(SIGABRT, crash_abort);
}

// --test-crash main|thread|call|abort (CI, scripts/read_crash.py --selftest).
static __attribute__((noinline)) void test_crash_here(const char *how)
{
	int *volatile nowhere = NULL;
	void (*volatile no_function)(void) = NULL;
	if(!strcmp(how, "abort"))
		abort();
	if(!strcmp(how, "call"))
		no_function();
	*(volatile int *)nowhere = 1;
}

static DWORD WINAPI test_crash_thread(LPVOID arg)
{
	(void)arg;
	test_crash_here("thread");
	return 0;
}

static int test_crash(const char *how)
{
	if(!strcmp(how, "thread"))
		WaitForSingleObject(CreateThread(NULL, 0, test_crash_thread, NULL, 0, NULL), INFINITE);
	else
		test_crash_here(how);
	return 0;
}
