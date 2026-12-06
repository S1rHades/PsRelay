// The microphone to the PS5 (party and game chat), ported from chiaki-ng
// v1.10.1 (gui/src/streamsession.cpp: ToggleMute, InitMic, ReadMic).
//
// Plain C with no Windows, SDL or libchiaki code, so tests/test_mic.py can
// compile it on its own: the 10 ms framing of captured sound, which input
// device to use, and what each press of the mic button has to do.
//
// The protocol, as libchiaki has it: the first unmute sends "mic connect"
// (ctrl message 0x30), then every mute/unmute sends ctrl message 0x36. The
// sound goes up as Opus, 48 kHz stereo, 10 ms (480 samples) a frame, each
// frame exactly 40 bytes (libchiaki's ChiakiOpusEncoder and audio sender).
#ifndef PSRELAY_MIC_H
#define PSRELAY_MIC_H

#include <ctype.h>
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>
#include <string.h>

#define MIC_RATE 48000
#define MIC_CHANNELS 2
#define MIC_FRAME 480 // samples per channel: 10 ms (chiaki-ng's MICROPHONE_SAMPLES)

// ---------------------------------------------------------------------------
// Framing: the capture device hands over whatever it has (SDL's buffer size
// isn't 480 on every driver); the encoder needs exactly 480 stereo samples.
// ---------------------------------------------------------------------------
typedef struct
{
	int16_t buf[MIC_FRAME * MIC_CHANNELS];
	size_t fill; // int16 values in buf
} MicFramer;

typedef void (*MicFrameFn)(int16_t *frame, void *user);

static inline void mic_framer_reset(MicFramer *f)
{
	f->fill = 0;
}

// Interleaved stereo in, whole frames out through `emit`. Returns the frames emitted.
static inline int mic_framer_push(MicFramer *f, const int16_t *pcm, size_t values, MicFrameFn emit, void *user)
{
	const size_t want = MIC_FRAME * MIC_CHANNELS;
	int frames = 0;
	while(values)
	{
		size_t n = want - f->fill;
		if(n > values)
			n = values;
		memcpy(f->buf + f->fill, pcm, n * sizeof(int16_t));
		f->fill += n;
		pcm += n;
		values -= n;
		if(f->fill == want)
		{
			emit(f->buf, user);
			f->fill = 0;
			frames++;
		}
	}
	return frames;
}

// ---------------------------------------------------------------------------
// Which input device. Asked for by name (config.json stream "mic_device",
// any part of the name, any case); else a DualSense's own microphone when
// one is plugged in (Windows: "Headset Microphone (DualSense Wireless
// Controller)" or "... (Wireless Controller)"), since that's where a player
// on a DualSense talks; else Windows' default (-1).
// ---------------------------------------------------------------------------
static inline bool mic_name_has(const char *name, const char *part)
{
	if(!name || !part || !part[0])
		return false;
	size_t n = strlen(part);
	for(; *name; name++)
	{
		size_t i = 0;
		while(i < n && name[i] && tolower((unsigned char)name[i]) == tolower((unsigned char)part[i]))
			i++;
		if(i == n)
			return true;
	}
	return false;
}

static inline bool mic_is_dualsense(const char *name)
{
	if(!name || strstr(name, "Xbox"))
		return false;
	return strstr(name, "Wireless Controller") || strstr(name, "DualSense");
}

static inline int mic_pick(const char *const *names, int n, const char *wanted)
{
	for(int i = 0; wanted && wanted[0] && i < n; i++)
		if(mic_name_has(names[i], wanted))
			return i;
	for(int i = 0; i < n; i++)
		if(mic_is_dualsense(names[i]))
			return i;
	return -1;
}

// ---------------------------------------------------------------------------
// Mute / unmute. The microphone starts muted (like the PS5 and chiaki-ng)
// unless Settings says to start with it on. Each press flips it; the steps
// are done by the engine, in this order.
// ---------------------------------------------------------------------------
enum
{
	MIC_DO_OPEN = 1,     // open the input device (unmuting)
	MIC_DO_CONNECT = 2,  // the first unmute of the stream: "mic connect" to the PS5
	MIC_DO_TOGGLE = 4,   // the PS5's mute switch; `toggle_arg` for libchiaki
	MIC_DO_CLOSE = 8,    // close the device (muting: Windows' "in use" mark goes too)
	MIC_DO_LED = 16,     // the DualSense's mic light: on while muted, like on a PS5
};

typedef struct
{
	bool enabled;   // Settings > Microphone (off: the button does nothing)
	bool connected; // "mic connect" sent this stream
	bool live;      // unmuted: sound goes to the PS5
} MicState;

typedef struct
{
	int steps;
	// chiaki_session_toggle_microphone's argument: libchiaki's "muted"
	// means "it's muted now, so unmute" (its log says so).
	bool toggle_arg;
} MicPlan;

static inline MicPlan mic_toggle(MicState *s)
{
	MicPlan p = {0, false};
	if(!s->enabled)
		return p;
	if(!s->live)
	{
		p.steps = MIC_DO_OPEN | MIC_DO_TOGGLE | MIC_DO_LED;
		if(!s->connected)
			p.steps |= MIC_DO_CONNECT;
		p.toggle_arg = true;
	}
	else
	{
		p.steps = MIC_DO_TOGGLE | MIC_DO_CLOSE | MIC_DO_LED;
		p.toggle_arg = false;
	}
	return p;
}

// The device couldn't be opened: stay muted and tell the PS5 nothing.
static inline void mic_open_failed(MicState *s)
{
	s->live = false;
}

// After a plan's steps are done.
static inline void mic_done(MicState *s, const MicPlan *p)
{
	if(p->steps & MIC_DO_CONNECT)
		s->connected = true;
	if(p->steps & MIC_DO_OPEN)
		s->live = true;
	if(p->steps & MIC_DO_CLOSE)
		s->live = false;
}

#endif
