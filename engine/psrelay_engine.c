// PSRelay's own streaming engine (stage 1: video).
//
//   libchiaki  → the PlayStation Remote Play protocol (connect, crypto, FEC,
//                congestion control). Same library chiaki-ng is built on.
//   FFmpeg     → decoding. Vulkan Video hardware decode on PSRelay's own
//                Vulkan device (zero-copy), software decode as a fallback.
//   libplacebo → presenting: a Vulkan swapchain on PSRelay's own window.
//                Decoded frames are drawn straight from the decoder's images.
//   SDL        → sound (Opus decoded by libchiaki, played with a ~50 ms cap
//                on queued audio) and controllers (sent to the console on
//                every change, polled about every millisecond).
//   PSN        → away from home: libchiaki's PSN tunnel (holepunch), the same
//                code chiaki-ng uses, with PSRelay's own PSN sign-in.
//
// PSRelay (Python) starts this program, passes the connection details on
// stdin (never on the command line), and frames the window into its own
// (psrelay/core/embed.py). Status goes to stdout, one line per event:
//   READY  CONNECTED  FIRST_FRAME  STATS fps=.. decode=hw|sw  QUIT <code> <text>
//   LATENCY n=.. total=p50/p95/max net=.. ... (every 5 s, see latency.h)
//   LATTEST press_to_frame_ms=.. press_to_screen_ms=.. (latency test mode)
//   CRASH code=0x.. <file>+<offset> run_s=.. / CRASH #n <file>+<offset> (crash.h)
//
// Test mode (CI): --test-file <annexb> --test-codec h264|h265 --test-frames N
// --test-dump out.ppm plays a local stream through the same decode/present
// path, then writes the last frame rendered as an image so CI can check it.

#define WIN32_LEAN_AND_MEAN
#define VK_USE_PLATFORM_WIN32_KHR
#define COBJMACROS
#include <windows.h>
#include <initguid.h> // the DXGI interface ids below, without linking dxguid
#include <dxgi1_6.h>  // HDR output: is Windows HDR on for the stream's screen

#include <math.h>
#include <time.h>
#include <stdarg.h>
#include <stdatomic.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include <vulkan/vulkan.h>

#include <libavcodec/avcodec.h>
#include <libavutil/hwcontext.h>
#include <libavutil/hwcontext_vulkan.h>
#include <libavutil/pixdesc.h>

#include <libplacebo/log.h>
#include <libplacebo/renderer.h>
#include <libplacebo/shaders/custom.h>
#include <libplacebo/utils/libav.h>
#include <libplacebo/vulkan.h>

#include <chiaki/common.h>
#include <chiaki/ffmpegdecoder.h>
#include <chiaki/log.h>
#include <chiaki/session.h>
#include <chiaki/opusdecoder.h>
#include <chiaki/opusencoder.h>
#include <opus/opus.h> // the microphone self-test (libchiaki links it already)
#include <chiaki/controller.h>
#include <chiaki/orientation.h>
#include <chiaki/base64.h>
#include <chiaki/remote/holepunch.h>

#define SDL_MAIN_HANDLED
#include <SDL.h>
#include "cc_layout.h"
#include "cc_symbols.h"
#include "latency.h"
#include <chiaki/time.h>
#include "dualsense.h"
#include "mic.h"
#include "soundshape.h"
#include "framegen.h"
#include "cc_redraw.h"
#include "cc_blur.h"
#include "start_gate.h"
#include "pad_gone.h"
#include "crash.h"

// Set in PSRelay's libchiaki patches (scripts/patch_libchiaki.py).
extern int psrelay_launch_rtt_ms;
extern int psrelay_start_bitrate;
extern uint32_t psrelay_known_mtu_in, psrelay_known_mtu_out; // v2.41: all three set = skip the connection test
extern uint64_t psrelay_known_rtt_us;
extern volatile bool psrelay_link_measured;
extern volatile int psrelay_state_every_ms; // v2.54: how often an unchanged controller state is repeated
extern volatile uint64_t psrelay_frame_first_us; // when the frame being built got its first packet (videoreceiver.c)

// ---------------------------------------------------------------------------
// Configuration (key=value lines on stdin; test mode uses the command line)
// ---------------------------------------------------------------------------
typedef struct {
	char host[256];
	uint8_t regist_key[CHIAKI_SESSION_AUTH_SIZE];
	uint8_t morning[0x10];
	bool ps5;
	int width, height, fps, bitrate_kbps;
	ChiakiCodec codec;
	char decoder[16]; // "vulkan" (default) or "software"
	bool pacing_adaptive; // adaptive frame pacing (else: show each frame the moment it's decoded)
	int upscale; // 0 bilinear (fastest), 1 sharp (EWA Lanczos sharp), 2 enhanced (high-quality + debanding), 3 FSR 1.0 (sharp + RCAS)
	float fsr_sharpness; // FSR RCAS, AMD's units: stops of reduction from the strongest (0 = strongest, 2 = light)
	bool fsr_denoise;    // FSR RCAS noise filter (AMD's FSR_RCAS_DENOISE): off sharpens more, compression noise too
	bool clarity;        // Clarity (v2.55): cleans up compression specks, then lifts soft texture and contrast
	bool stretch;        // picture fit: fill the window (stretch) instead of keeping the 16:9 shape
	int upscale_to;      // build the picture this tall (1440 = 2K, 2160 = 4K) with FSR, then fit it to the window; 0: the window's size
	bool vivid;          // colour: a little more saturation and contrast (else accurate)
	bool hdr_output;     // HDR stream on an HDR screen: HDR10 out (Auto, default), else tone mapped to SDR (Off)
	bool hdr_keep_10bit; // HEVC HDR on a screen without Windows HDR: still ask for HDR (10-bit) and tone map here (v2.20)
	int stretch_scaler;  // how Stretch enlarges with FSR (--stretch-scaler to compare): 0 EASU, 1 Lanczos (separable, default), 2 EWA Lanczos sharp, 3 Spline36
	int chroma_scaler;   // test only (--chroma-scaler): -1 as the upscale level sets it, 0 bilinear, 1 EWA Lanczos sharp, 2 Spline36
	bool cc_hint;        // show the "hold Options for the Control Center" hint (first streams)
	bool hide_broken; // keep the last good picture after an unrecoverable frame
	int menu_hold_ms; // hold Options this long: PSRelay's Control Center (0 = off)
	// Smart frame recovery: 0 off (show every frame), 1 smart (hold the last
	// good picture up to 100 ms), 2 strong (the same hold since v1.86, and the console is
	// told more of the real packet loss so it lowers its bitrate sooner).
	int recovery;
	bool present_immediate; // latency: present at once (may tear) instead of mailbox
	bool boost; // latency: Windows' "Games" scheduling (MMCSS) for the engine's threads
	int overlay; // performance strip: 0 off, 1 top (horizontal), 2 left (vertical)
	// Latency test (v1.71, Settings > More streaming options): a marker that
	// lights while a button is held, button-to-picture timing (latency.h) and
	// a per-frame CSV in PSRelay's logs folder (latency_csv, set by PSRelay).
	bool latency_test;
	bool frame_gen;       // v1.94: an in-between picture between the PS5's frames (framegen.h), off by default
	char latency_csv[520];
	// DualSense features: with a DualSense connected when the stream
	// starts, the PS5 is told the controller is one, and sends haptics,
	// adaptive trigger effects, light bar colour and its intensity settings.
	bool dualsense;
	int vibration, triggers; // v2.40, chosen in PSRelay: 1 strong, 2 medium, 3 weak (dualsense.h ds_weaker)
	int light_bar;           // 0xRRGGBB while the game sets none, -1 the PS5's
	int stick_rest;          // percent of a stick's way that counts as resting
	int sound;               // SOUND_* (soundshape.h)
	bool motion; // gyro and accelerometer to the PS5 (any controller with them)
	// Microphone to the PS5 (mic.h): the DualSense's mic button or the
	// Control Center mutes and unmutes it. Starts muted unless mic_start.
	bool mic, mic_start;
	char mic_device[128]; // part of an input device's name ("": a DualSense's mic, else Windows' default)
	// Experiments (hidden settings, off by default): what the PS5 is told at
	// the start, which may set how high it lets the bitrate go.
	int exp_launch_rtt_ms;   // RTT in the launch spec instead of the measured one (0: measured)
	int psn_join_wait_s;     // v1.82: how long the PS5 has to join the PSN session (0: libchiaki's 50 s)
	bool exp_start_bitrate;  // send the real bitrate in RP-StartBitrate instead of zeros
	bool exp_bitrate_nudge;  // v1.71: try Takion's DEBUG/BITRATE message when the PS5's target stays low (see nudge_decide)
	// Control Center: what PSRelay knows that the engine doesn't (UTF-8), and
	// settings shown there.
	char cc_console[128], cc_route[192], cc_band[32];
	int cc_played_s; // seconds already played before this connection (a reconnect)
	bool cc_wifi, cc_fullscreen;
	int cc_volume; // 0..100
	// v2.40, chosen in PSRelay: the round controls (cc_set_slots), the sleep
	// timer carried over a reconnect, where the sound plays (a device's name,
	// "": Windows' default), and what the overlay shows, where and how big.
	char cc_buttons[96], sound_output[128];
	int cc_timer, cc_timer_left_s;
	int overlay_show, overlay_place; // CC_SHOW_* bits (0: the usual); 0 usual, 1 top left, 2 top right, 3 bottom left, 4 bottom right
	float overlay_size;
	// Saved button mappings: vid/pid ("0x054c:0x0ce6") and an SDL mapping
	// without the GUID ("name,a:b0,..."), applied before a matching pad opens.
	int pad_maps;
	char pad_map_id[8][16];
	char pad_map[8][1024];
	// Through PSN (away from home): set when duid is
	char psn_token[8192];
	uint8_t psn_account_id[CHIAKI_PSN_ACCOUNT_ID_SIZE];
	char duid[256];
	HWND owner;
	// test mode
	const char *test_file;
	enum AVCodecID test_codec;
	int test_frames;
	const char *test_dump;
	int test_dump_w, test_dump_h; // test only (--test-dump-size): draw the dump at this size, fitted as a stream window is (else the frame's own size, 1:1)
	const char *test_cc; // open the Control Center and save what it drew (PPM)
	int test_display_hz; // --test-display-hz N: the screen's refresh rate as N Hz (frame generation tests)
	int test_dump_hdr;   // --test-dump-hdr N: draw the dump as HDR10 (PQ) for a screen of N nits, as an HDR swapchain would get it
	const char *test_freeze_cc; // v2.22: stop feeding after 3 frames, open the Control Center on the frozen picture, save what it drew (PPM)
} Config;

static int level_of(const char *v)
{
	return !strcmp(v, "weak") ? 3 : !strcmp(v, "medium") ? 2 : 1;
}

static Config cfg = {
	.overlay_size = 1, .pacing_adaptive = true, .chroma_scaler = -1, .upscale = 1, .fsr_sharpness = 0.2f, .fsr_denoise = true, .stretch_scaler = 1, .hide_broken = true, .menu_hold_ms = 600, .recovery = 1, .boost = true, .cc_volume = 100, .dualsense = true, .motion = true, .vibration = 1, .triggers = 1, .light_bar = -1, .mic = true, .hdr_output = true,
	.ps5 = true, .width = 1920, .height = 1080, .fps = 60, .bitrate_kbps = 30000,
	.codec = CHIAKI_CODEC_H265, .decoder = "vulkan",
};

// One whole line per call, written in one go: say() runs on many threads
// (render, input, libchiaki's), and a QUIT merged into a STATS line would be
// misread by PSRelay.
static void say(const char *fmt, ...)
{
	static SRWLOCK lock = SRWLOCK_INIT;
	char buf[4096];
	va_list ap;
	va_start(ap, fmt);
	int n = vsnprintf(buf, sizeof(buf) - 1, fmt, ap);
	va_end(ap);
	if(n < 0)
		return;
	if(n > (int)sizeof(buf) - 2)
		n = (int)sizeof(buf) - 2;
	buf[n++] = '\n';
	AcquireSRWLockExclusive(&lock);
	fwrite(buf, 1, (size_t)n, stdout);
	fflush(stdout);
	ReleaseSRWLockExclusive(&lock);
}

static size_t hex_to_bytes(const char *hex, uint8_t *out, size_t max)
{
	size_t n = 0;
	while(hex[0] && hex[1] && n < max)
	{
		unsigned v;
		if(sscanf(hex, "%2x", &v) != 1)
			break;
		out[n++] = (uint8_t)v;
		hex += 2;
	}
	return n;
}

static void read_stdin_config(void)
{
	char line[1024];
	while(fgets(line, sizeof(line), stdin))
	{
		line[strcspn(line, "\r\n")] = 0;
		if(!strcmp(line, "END"))
			break;
		char *eq = strchr(line, '=');
		if(!eq)
			continue;
		*eq = 0;
		const char *k = line, *v = eq + 1;
		if(!strcmp(k, "host")) snprintf(cfg.host, sizeof(cfg.host), "%s", v);
		else if(!strcmp(k, "regist_key")) { memset(cfg.regist_key, 0, sizeof(cfg.regist_key)); hex_to_bytes(v, cfg.regist_key, sizeof(cfg.regist_key)); }
		else if(!strcmp(k, "morning")) hex_to_bytes(v, cfg.morning, sizeof(cfg.morning));
		else if(!strcmp(k, "ps5")) cfg.ps5 = atoi(v) != 0;
		else if(!strcmp(k, "width")) cfg.width = atoi(v);
		else if(!strcmp(k, "height")) cfg.height = atoi(v);
		else if(!strcmp(k, "fps")) cfg.fps = atoi(v);
		else if(!strcmp(k, "bitrate_kbps")) cfg.bitrate_kbps = atoi(v);
		else if(!strcmp(k, "psn_join_wait_s")) { cfg.psn_join_wait_s = atoi(v); if(cfg.psn_join_wait_s < 0 || cfg.psn_join_wait_s > 50) cfg.psn_join_wait_s = 0; }
		else if(!strcmp(k, "exp_launch_rtt_ms")) { cfg.exp_launch_rtt_ms = atoi(v); if(cfg.exp_launch_rtt_ms < 0 || cfg.exp_launch_rtt_ms > 500) cfg.exp_launch_rtt_ms = 0; }
		else if(!strcmp(k, "known_link")) // v2.41, on a reconnect: "mtu_in mtu_out rtt_us" from the LINK line
		{
			unsigned in = 0, out = 0, rtt = 0;
			if(sscanf(v, "%u %u %u", &in, &out, &rtt) == 3 && in >= 576 && in <= 1454 && out >= 576 && out <= 1454 && rtt >= 100 && rtt <= 1000000)
			{
				psrelay_known_mtu_in = in;
				psrelay_known_mtu_out = out;
				psrelay_known_rtt_us = rtt;
			}
		}
		else if(!strcmp(k, "exp_start_bitrate")) cfg.exp_start_bitrate = atoi(v) != 0;
		else if(!strcmp(k, "exp_bitrate_nudge")) cfg.exp_bitrate_nudge = atoi(v) != 0;
		else if(!strcmp(k, "codec")) cfg.codec = !strcmp(v, "h264") ? CHIAKI_CODEC_H264 : !strcmp(v, "h265_hdr") ? CHIAKI_CODEC_H265_HDR : CHIAKI_CODEC_H265;
		else if(!strcmp(k, "decoder")) snprintf(cfg.decoder, sizeof(cfg.decoder), "%s", v);
		else if(!strcmp(k, "pacing")) cfg.pacing_adaptive = strcmp(v, "low_latency") != 0;
		else if(!strcmp(k, "upscale")) cfg.upscale = !strcmp(v, "off") ? 0 : !strcmp(v, "enhanced") ? 2 : !strcmp(v, "fsr") ? 3 : 1;
		else if(!strcmp(k, "fsr_sharpness")) { cfg.fsr_sharpness = (float)atof(v); if(cfg.fsr_sharpness < 0) cfg.fsr_sharpness = 0; if(cfg.fsr_sharpness > 2) cfg.fsr_sharpness = 2; }
		else if(!strcmp(k, "fsr_denoise")) cfg.fsr_denoise = atoi(v) != 0;
		else if(!strcmp(k, "clarity")) cfg.clarity = atoi(v) != 0;
		else if(!strcmp(k, "fit")) cfg.stretch = !strcmp(v, "stretch");
		else if(!strcmp(k, "upscale_to")) cfg.upscale_to = atoi(v) >= 1440 ? 1440 : 0; // v1.91: 4K removed, 2K at most
		else if(!strcmp(k, "color")) cfg.vivid = !strcmp(v, "vivid");
		else if(!strcmp(k, "hdr")) cfg.hdr_output = strcmp(v, "off") != 0;
		else if(!strcmp(k, "hdr_sdr")) cfg.hdr_keep_10bit = !strcmp(v, "10bit");
		else if(!strcmp(k, "cc_hint")) cfg.cc_hint = atoi(v) != 0;
		else if(!strcmp(k, "hide_broken")) cfg.hide_broken = atoi(v) != 0;
		else if(!strcmp(k, "recovery")) { cfg.recovery = atoi(v); cfg.hide_broken = cfg.recovery > 0; }
		else if(!strcmp(k, "present")) cfg.present_immediate = !strcmp(v, "immediate");
		else if(!strcmp(k, "boost")) cfg.boost = atoi(v) != 0;
		else if(!strcmp(k, "dualsense")) cfg.dualsense = atoi(v) != 0;
		else if(!strcmp(k, "motion")) cfg.motion = atoi(v) != 0;
		else if(!strcmp(k, "vibration")) cfg.vibration = level_of(v);
		else if(!strcmp(k, "triggers")) cfg.triggers = level_of(v);
		else if(!strcmp(k, "light_bar")) cfg.light_bar = v[0] ? (int)strtol(v, NULL, 16) & 0xffffff : -1;
		else if(!strcmp(k, "stick_rest")) { cfg.stick_rest = atoi(v); if(cfg.stick_rest < 0 || cfg.stick_rest > 30) cfg.stick_rest = 0; }
		else if(!strcmp(k, "sound")) cfg.sound = !strcmp(v, "night") ? SOUND_NIGHT : !strcmp(v, "voices") ? SOUND_VOICES : SOUND_NORMAL;
		else if(!strcmp(k, "mic")) cfg.mic = atoi(v) != 0;
		else if(!strcmp(k, "mic_start")) cfg.mic_start = atoi(v) != 0;
		else if(!strcmp(k, "mic_device")) snprintf(cfg.mic_device, sizeof(cfg.mic_device), "%s", v);
		else if(!strcmp(k, "menu_hold_ms")) cfg.menu_hold_ms = atoi(v);
		else if(!strcmp(k, "overlay")) cfg.overlay = atoi(v);
		else if(!strcmp(k, "overlay_show")) cfg.overlay_show = atoi(v) & 63;
		else if(!strcmp(k, "overlay_place")) cfg.overlay_place = atoi(v);
		else if(!strcmp(k, "overlay_size")) cfg.overlay_size = !strcmp(v, "small") ? 0.8f : !strcmp(v, "large") ? 1.3f : 1;
		else if(!strcmp(k, "cc_buttons")) snprintf(cfg.cc_buttons, sizeof(cfg.cc_buttons), "%s", v);
		else if(!strcmp(k, "language")) cc_set_lang(v);
		else if(!strcmp(k, "cc_timer")) cfg.cc_timer = atoi(v);
		else if(!strcmp(k, "cc_timer_left_s")) cfg.cc_timer_left_s = atoi(v);
		else if(!strcmp(k, "sound_output")) snprintf(cfg.sound_output, sizeof(cfg.sound_output), "%s", v);
		else if(!strcmp(k, "latency_test")) cfg.latency_test = atoi(v) != 0;
		else if(!strcmp(k, "frame_gen")) cfg.frame_gen = !strcmp(v, "linear");
		else if(!strcmp(k, "latency_csv")) snprintf(cfg.latency_csv, sizeof(cfg.latency_csv), "%s", v);
		else if(!strcmp(k, "cc_console")) snprintf(cfg.cc_console, sizeof(cfg.cc_console), "%s", v);
		else if(!strcmp(k, "cc_route")) snprintf(cfg.cc_route, sizeof(cfg.cc_route), "%s", v);
		else if(!strcmp(k, "cc_played_s")) cfg.cc_played_s = atoi(v);
		else if(!strcmp(k, "cc_band")) snprintf(cfg.cc_band, sizeof(cfg.cc_band), "%s", v);
		else if(!strcmp(k, "cc_wifi")) cfg.cc_wifi = atoi(v) != 0;
		else if(!strcmp(k, "cc_fullscreen")) cfg.cc_fullscreen = atoi(v) != 0;
		else if(!strcmp(k, "volume")) { cfg.cc_volume = atoi(v); if(cfg.cc_volume < 0) cfg.cc_volume = 0; if(cfg.cc_volume > 100) cfg.cc_volume = 100; }
		else if(!strcmp(k, "pad_map") && cfg.pad_maps < 8)
		{
			const char *bar = strchr(v, '|');
			if(bar && bar - v < 16)
			{
				snprintf(cfg.pad_map_id[cfg.pad_maps], sizeof(cfg.pad_map_id[0]), "%.*s", (int)(bar - v), v);
				snprintf(cfg.pad_map[cfg.pad_maps], sizeof(cfg.pad_map[0]), "%s", bar + 1);
				cfg.pad_maps++;
			}
		}
		else if(!strcmp(k, "psn_token")) snprintf(cfg.psn_token, sizeof(cfg.psn_token), "%s", v);
		else if(!strcmp(k, "duid")) snprintf(cfg.duid, sizeof(cfg.duid), "%s", v);
		else if(!strcmp(k, "psn_account_id"))
		{
			size_t n = sizeof(cfg.psn_account_id);
			chiaki_base64_decode(v, strlen(v), cfg.psn_account_id, &n);
		}
	}
}

// ---------------------------------------------------------------------------
// State
// ---------------------------------------------------------------------------
static HWND hwnd;
static void log_sizes(const char *when, int sw, int sh);
// While PSRelay's Control Center is open ("NAV 1" from PSRelay), the
// controller drives the menu: presses go to PSRelay as "NAVKEY <action>", the
// PS5 gets an idle pad (the game doesn't move behind the menu), and the
// stream keeps playing behind the menu.
static atomic_bool nav_mode;
static atomic_bool running = true;
static atomic_int win_w, win_h;
static atomic_bool resized;
static HANDLE frame_event;

static ChiakiLog engine_log;
static volatile LONG64 video_bytes; // video bytes received since the last STATS line
static volatile LONG64 video_bytes_1s; // ... since the last performance strip update
static ChiakiSession session;
static bool session_started;
static atomic_bool session_running;
// Set by the main thread once the PS5 session is stopped and joined: only
// then may the input thread close the sound device (libchiaki's audio thread
// calls audio_frame_cb until the session has stopped).
static HANDLE session_done;
static ChiakiFfmpegDecoder decoder;
static bool hw_decode;

static pl_log plog;
static pl_vk_inst vk_inst;
static pl_vulkan vk;
static pl_swapchain swapchain;
static bool hdr_hinted; // the swapchain was told the picture's colour space since it was (re)built
static pl_renderer renderer;
static VkSurfaceKHR surface;
static AVBufferRef *vk_hw_dev;
static pl_tex plane_tex[4];

static atomic_int frames_rendered;
static atomic_bool login_pin_wanted; // v2.51: the PS5 waits for its login PIN ("PIN 1234" on stdin)
static atomic_bool hold_broken; // set by other threads after a loss: the render thread starts a hold
static double hold_since;

// HOLD_DECIDE_BEGIN (compiled on its own by tests/test_frame_hold.py)
// Smart frame recovery, one frame at a time. After a loss the frames that
// refer to the missing picture decode with smears: keep the last good picture
// while frames are damaged and show the first clean one at once. The cap
// (HOLD_CAP_SMART, HOLD_CAP_STRONG on Strong) stops a long freeze: past it, damaged frames show
// until a clean frame or keyframe (v1.55: before, each damaged frame after the
// cap started a fresh hold, a ~4 fps slideshow while damage lasted).
// A keyframe is asked for once damage clearly lasts: after the round trip +
// 250 ms, or just before the cap ends the hold, whichever comes first (v1.55:
// on PSN, round trip + 250 ms came after the 250 ms cap, so it never asked).
// While packets are still being lost the first ask waits until damage has
// lasted 1 s (a short burst's keyframe would be lost too, 2 Dec). Then, as
// long as frames stay damaged (also past the cap), it asks again with a
// gap of 1 s, then every 1.5 s (v1.69 asked from 1.5 s in; asking at 1 s
// shortens a sustained burst's damage). Before v1.69 it waited for 400 ms
// without loss and at most every 3 s, so a sustained 10-20% loss burst never
// got a keyframe and the picture froze until the freeze check reconnected.
// Damage that comes and goes counts as one stretch (v1.71): the stretch lasts
// while damaged frames or losses come less than 1 s apart, and its first ask
// may come 1 s into it even if clean frames came in between. 6 Dec 14:17: on
// and off Wi-Fi loss for 15 s gave clean frames every few hundred ms, each
// one ended the episode, damage never lasted the 1 s and no keyframe was ever
// asked for. A keyframe, or a clean second, ends the stretch and resets the
// backoff.
// v1.72: retries 2.5 s, then 3 s apart (were 1 s, then 1.5 s). 6 Dec 15:16-15:25
// v1.71 asked for 61 keyframes in 9.5 minutes, often several within a few
// seconds at only 1-5% loss: on a ~12 Mbps link each keyframe's burst made
// the picture choppier. Other apps ask about every 3-4 s.
// v1.84: the hold is ~3 frames (HOLD_CAP_SMART 100 ms, Strong 250 ms; were
// 250 and 500), and the first keyframe ask comes once damage has outlasted
// the round trip + 150 ms, or 700 ms in while packets are still being lost
// (was 1 s). 7 Dec 19:28-19:55 (v1.81, PSN, ~15% ping loss): 181 lost
// packets froze 765 frames (~25 s) on the last good picture and asked for
// only 3 keyframes, while another app on the same line shows the damaged frames
// instead. A short smear the PS5 heals by re-referencing is over
// within about a round trip, so asking after it doesn't spend a keyframe on
// it. The replay (scripts/loss_replay.py) found the short hold is most of the
// gain: asking with no wait mid-loss lost the keyframe in the burst and, on a
// PS5 that ignores corrupt-frame reports, doubled the damaged time; 700 ms
// cost little there and still asks sooner. Retries stay 2.5 s, then 3 s
// apart (61 asks in 9.5 min, 6 Dec, made the picture choppier).
#define HOLD_CAP_SMART 100.0      // ms the last good picture may stay up (Smart)
#define HOLD_CAP_STRONG 100.0     // ...on Strong too (v1.86; was 250: 7 Dec on Strong, 38 lost packets froze 255 frames)
#define HOLD_IDR_AFTER_RTT 150.0  // first ask: damage has lasted the round trip + this
#define HOLD_IDR_LOSING 700.0     // ...and at least this long while packets are still being lost
#define HOLD_IDR_FIRST_GAP 2500.0 // ms between asks: the first retry...
#define HOLD_IDR_MAX_GAP 3000.0   // ...grows 1.5x per unanswered ask up to this
#define HOLD_IDR_MID_LOSS 1000.0  // on-and-off damage: a stretch this long with half its frames damaged asks
#define HOLD_TROUBLE_GAP 1000.0   // clean this long (no damage, no loss) ends a stretch of damage
typedef struct
{
	bool holding;       // the last good picture stays on screen
	bool cap_spent;     // a hold reached its cap: damaged frames show until a clean one
	double since;       // when this damage episode began (ms)
	double last_idr_ask;
	double idr_gap;     // wait before the next ask in this episode (0: none asked yet)
	double trouble_since; // the stretch of on-and-off damage this frame is in began (0: none)
	double last_trouble;  // its latest damaged frame or loss
	int trouble_frames, trouble_damaged; // frames in it, and how many of them were damaged
} FrameHold;

static bool hold_decide(FrameHold *h, bool damaged, bool keyframe, double arrival, double frame_ms,
		double cap, double rtt, double last_loss_ms, bool *ask_idr)
{
	*ask_idr = false;
	bool losing = arrival - last_loss_ms <= 400.0;
	if(keyframe)
		h->trouble_since = 0.0;
	else if(damaged || losing)
	{
		double bad = damaged ? arrival : last_loss_ms;
		if(h->trouble_since <= 0.0 || bad - h->last_trouble > HOLD_TROUBLE_GAP)
		{
			h->trouble_since = bad;
			h->trouble_frames = h->trouble_damaged = 0;
		}
		if(bad > h->last_trouble)
			h->last_trouble = bad;
	}
	else if(h->trouble_since > 0.0 && arrival - h->last_trouble > HOLD_TROUBLE_GAP)
		h->trouble_since = 0.0;
	if(h->trouble_since > 0.0)
	{
		h->trouble_frames++;
		h->trouble_damaged += damaged && !keyframe;
	}
	if(keyframe || !damaged)
	{
		h->cap_spent = false;
		if(keyframe || h->trouble_since <= 0.0)
			h->idr_gap = 0.0;
	}
	if(damaged && !keyframe && !h->holding && !h->cap_spent)
	{
		h->since = arrival;
		h->holding = true;
	}
	if(!h->holding && !h->cap_spent)
		return false;
	double held = arrival - h->since;
	double ask_after = rtt + HOLD_IDR_AFTER_RTT;
	if(losing && ask_after < HOLD_IDR_LOSING)
		ask_after = HOLD_IDR_LOSING;
	// a stretch of on-and-off damage that has lasted the mid-loss wait asks
	// too, when at least half its frames were damaged (short smears the PS5
	// heals by re-referencing don't need a keyframe's burst of data; v1.71
	// asked at a third)
	bool stretch = h->trouble_since > 0.0 && arrival - h->trouble_since >= HOLD_IDR_MID_LOSS
			&& h->trouble_damaged * 2 >= h->trouble_frames;
	double gap = h->idr_gap > 0.0 ? h->idr_gap : HOLD_IDR_FIRST_GAP;
	if(damaged && !keyframe && (held >= ask_after || stretch) && arrival - h->last_idr_ask >= gap)
	{
		h->last_idr_ask = arrival;
		*ask_idr = true;
		h->idr_gap = h->idr_gap <= 0.0 ? HOLD_IDR_FIRST_GAP
				: (h->idr_gap * 1.5 < HOLD_IDR_MAX_GAP ? h->idr_gap * 1.5 : HOLD_IDR_MAX_GAP);
	}
	if(!h->holding)
		return false; // past the cap: shown
	if(keyframe || (!damaged && held >= frame_ms * 0.5))
	{
		h->holding = false;
		return false;
	}
	if(held >= cap)
	{
		h->holding = false;
		h->cap_spent = damaged;
		return false;
	}
	return true;
}
// HOLD_DECIDE_END
static atomic_int fec_failures, frames_hidden;
static int map_failures, render_failures; // render thread only
static struct pl_render_params render_params;
static void set_upscale(int level);
static int total_lost;
// DECODE_FLUSH_BEGIN (compiled on its own by tests/test_loss_replay.py)
#define DECODE_QUEUE 128 // storage; never more than DECODE_BACKLOG frames are kept waiting
// Decoding has fallen behind when frames wait too long, not when many arrive
// at once: after a Wi-Fi hiccup the network hands over a burst of frames
// together, which decode in a few ms each. v1.41-1.43 dropped any 6 waiting
// frames, so such a burst caused a freeze and a keyframe request (a big
// burst of data: a lag spike). Now waiting frames are dropped only when the
// oldest has waited longer than DECODE_LATE_MS (and at least DECODE_BACKLOG
// are queued): then the PS5 is asked for a fresh keyframe and the last good
// picture stays up until it arrives.
#define DECODE_BACKLOG 6
#define DECODE_LATE_MS 250.0
static bool decode_fell_behind(int queued, double oldest_arrived_ms, double now)
{
	return queued >= DECODE_QUEUE || (queued >= DECODE_BACKLOG && now - oldest_arrived_ms > DECODE_LATE_MS);
}
// DECODE_FLUSH_END
// STEP_DOWN_BEGIN (compiled on its own by tests/test_step_down.py)
// GPU too slow for what the player chose: about 3 s of slow frames in a row
// (one fast frame starts the count again) takes one step down. Frame
// generation goes first; then the upscaling. FSR (level 3: EASU, one pass,
// plus RCAS) steps straight to off (v2.17): the next level, "sharp", runs
// EWA Lanczos on the whole picture, which on integrated graphics costs more
// than FSR, so it only added 3 s more stutter and a second notice.
enum { STEP_NONE = 0, STEP_FRAME_GEN_OFF = 1, STEP_UPSCALE_DOWN = 2 };
static int step_down(bool measured, int upscale_level, bool frame_gen_on, double draw_ms, double frame_ms, int fps, int *slow_draws)
{
	bool slow = draw_ms > frame_ms * 0.8;
	if(measured && (upscale_level > 0 || frame_gen_on) && slow && ++*slow_draws > fps * 3)
	{
		*slow_draws = 0;
		return frame_gen_on ? STEP_FRAME_GEN_OFF : STEP_UPSCALE_DOWN;
	}
	if(!slow)
		*slow_draws = 0;
	return STEP_NONE;
}
static int lower_upscale(int level)
{
	return level == 3 ? 0 : level > 0 ? level - 1 : 0;
}
// STEP_DOWN_END
// STEP_UP_BEGIN (compiled on its own by tests/test_v254.py)
// v2.54: back up after a step down. A chip slowed by the battery or by heat
// (26 Dec: 8 -> 20 ms a frame within 5 s) can get its speed back. The cost of
// the lighter picture just after the step is the measure: once it has stayed
// under 60% of that for a minute, the chip is fast again. A chip that is
// simply too weak never gets there.
typedef struct { int frames, fast; double slow_ms; } StepUp;
static bool step_up(StepUp *s, double draw_ms, int fps)
{
	if(s->frames < fps) // the average settles within a second
	{
		s->frames++;
		s->slow_ms = draw_ms;
		return false;
	}
	s->fast = draw_ms < s->slow_ms * 0.6 ? s->fast + 1 : 0;
	return s->fast > fps * 60;
}
// STEP_UP_END
typedef struct { uint8_t *data; size_t size; int32_t lost; bool recovered; double arrived_ms, first_ms; } QueuedFrame;
static QueuedFrame dq[DECODE_QUEUE];
static int dq_head, dq_len;
static SRWLOCK dq_lock = SRWLOCK_INIT;
static CONDITION_VARIABLE dq_cond = CONDITION_VARIABLE_INIT;
static atomic_int net_lost, local_dropped; // frames lost on the network / dropped on this PC
// The newest decoded picture, waiting to be shown. The decode thread replaces
// it as soon as a newer one is decoded, so the decoder never backs up when
// the display waits for vsync (FIFO: some drivers, e.g. AMD laptops, have no
// mailbox mode) and the screen always gets the latest picture.
static ChiakiFfmpegFrame latest;
static double latest_arrived_ms; // when the newest picture's data arrived from the network
static LatTimes latest_lat;      // its latency timestamps so far (latest_lock)
// Latency test: the last button press sent to the PS5 (input thread -> decode
// thread, µs on now_ms()'s clock), and whether a button is held (the marker).
static atomic_llong lat_press_us;
static atomic_bool lat_held;
static void lat_csv_press(double t);
static void lat_csv_frame(const LatTimes *t, bool shown);
// Damaged pictures (v1.41). A frame is damaged when FFmpeg had to decode it
// against a picture it never got ("Could not find ref with POC", "reference
// picture missing", ...: logged while that frame decodes, on the decode
// thread) or libchiaki patched it up after a loss (decode_error_flags).
static atomic_bool decode_damage;     // set by the FFmpeg log callback during a decode
static bool latest_damaged;           // with latest (latest_lock)
static bool taken_damaged;            // render thread: the picture it holds
static atomic_bool want_idr;          // decode thread: ask the PS5 for a fresh keyframe
static atomic_int idr_requests;       // keyframe requests sent to the PS5 (STATS idr_asked, v1.71)
static atomic_int queue_flushes;
// Latency on this PC, smoothed: network arrival -> decoded, and -> handed to the display.
static double decode_ms_avg, pc_ms_avg;
static volatile LONG audio_underruns, audio_dropped; // audio jitter buffer (see audio_frame_cb)
static volatile LONG audio_target_now = 40;
// Sound frames libchiaki had Opus invent because the real one was missing
// (concealment), and real ones that came after being invented (v1.53, see
// patch_audio in scripts/patch_libchiaki.py). Neither shows as an underrun.
extern volatile long psrelay_audio_concealed, psrelay_audio_late;
extern volatile long psrelay_loss_held; /* libchiaki congestioncontrol.c (patched): loss blips not reported to the PS5 */
extern volatile long psrelay_loss_reported; // v1.64: reports that carried loss to the PS5
// Per STATS interval (v1.51): the longest pause between sound packets and the
// lowest queue level, to tell a pause in delivery from a slow drain.
static volatile LONG audio_gap_max_ms, audio_q_min_ms = -1;
static double audio_queue_ms_avg;
static SRWLOCK latest_lock = SRWLOCK_INIT;
static atomic_int superseded; // decoded, then replaced by a newer one before it was shown
// Freeze guard: if no picture has reached the screen for this long while the
// session runs (the PS5 sends frames even for a still screen), the engine ends
// the stream so PSRelay reconnects, rather than leaving a frozen picture.
static atomic_llong last_shown_ms;
#define FREEZE_LIMIT_MS 6000
// v1.69: video still arriving (frames FEC rebuilt, but the picture stuck on a
// broken reference chain, 5 Dec) gets keyframe requests up to this long before
// the reconnect: one keyframe fixes that in a round trip, a reconnect through
// PSN took 25-60 s and sometimes failed.
#define FREEZE_ARRIVING_LIMIT_MS 15000
static atomic_llong last_video_in_ms;
extern volatile long psrelay_frames_seen; // libchiaki videoreceiver.c (patched): frames the PS5 started sending
// v1.93 log evidence: the link watch's numbers (scripts/patch_libchiaki.py,
// patch_link_watch): resends since the PS5 last acknowledged anything sent
// from here, and when that ack came (chiaki_time_now_monotonic_ms).
extern volatile long psrelay_link_resends_since_ack;
extern volatile uint64_t psrelay_link_last_ack_ms;
// Per STATS interval (v1.93): the worst moments, which a 5 s average hides.
// Written by the decode and render threads, read and reset by STATS; a lost
// update between them only loses one sample.
static volatile LONG stat_decode_max_ms;   // network arrival -> decoded, slowest frame
static volatile LONG stat_uplink_quiet_ms; // longest the PS5 left something sent from here unacknowledged
static volatile LONG stat_rx_gap_ms;       // longest gap with no video packet from the PS5
static volatile LONG stat_uplink_resends;  // most resends waiting for an ack
// Uplink: the PS5 hasn't acknowledged anything sent from here (the link
// watch's rule: 3+ resends, 2+ s), as in a one-way blackout.
static long uplink_ack_quiet_ms(void)
{
	if(psrelay_link_resends_since_ack <= 0 || psrelay_link_last_ack_ms == 0)
		return 0;
	uint64_t now = chiaki_time_now_monotonic_ms(), at = psrelay_link_last_ack_ms;
	return now > at ? (long)(now - at) : 0;
}
static atomic_bool ps5_blocked; // the PS5 won't share what's on its screen (cant_display_cb); its note stays up until it does
// While the PS5 blocks its picture (v2.30) it may send no video at all. Then no
// new picture isn't a fault, as long as it still acknowledges what's sent.
#define BLOCKED_ACK_MS 15000 // its control heartbeats come every 5 s
static bool blocked_but_there(void)
{
	uint64_t now = chiaki_time_now_monotonic_ms(), at = psrelay_link_last_ack_ms;
	return atomic_load(&ps5_blocked) && at && now < at + BLOCKED_ACK_MS;
}
static void stat_max(volatile LONG *slot, long v)
{
	if(v > *slot)
		InterlockedExchange(slot, (LONG)v);
}

// PICTURE_WATCH_BEGIN (compiled on its own by the loss replay, scripts/loss_replay.py)
// Starved of frames (v1.71). A frame FEC can't rebuild, or one whose
// reference is missing, never reaches the decoder. 6 Dec 14:17 (15% loss) and
// 14:19 (~75%): every frame failed, so nothing was decoded, hold_decide never
// ran, no keyframe was asked for, and the freeze check saw "no video arriving"
// and reconnected after 6 s (25-60 s through PSN, and the next one failed)
// while libchiaki logged a new frame every 33 ms. Now:
//  - frames the PS5 still sends (10 or more a second) count as arriving,
//    whole or not (psrelay_frames_seen), so the freeze check asks for keyframes up to
//    FREEZE_ARRIVING_LIMIT_MS before it reconnects;
//  - once no frame has reached the decoder for 1 s while frames keep coming,
//    a keyframe is asked for, then after 2.5 s, then every 3 s (hold_decide's
//    cadence), without waiting for a decoded frame to carry the request.
// Silence (v1.72). On 6 Dec a path test found the route to the PS5 blacking
// out about every 50-60 s for 7-16 s at a time, stream or not, while a
// reconnect cost 15-65 s. So when nothing at all comes from the PS5 (no frame,
// whole or not, for SILENT_MS) the watch waits, up to silence_limit_ms, and
// keeps the session; once frames come back it asks for a keyframe at once
// (they arrive but can't be decoded) and the freeze clocks start again from
// there. A picture frozen longer than silence_limit_ms + arriving_limit_ms
// in all reconnects whatever happens, so frames trickling in seconds apart
// can't keep a dead stream up.
// Returns PW_ASK (ask for a keyframe), PW_RECONNECT or PW_NONE.
#define PW_NONE 0
#define PW_ASK 1
#define PW_RECONNECT 2
#define STARVE_ASK_MS 1000.0
#define SILENT_MS 1000.0         // nothing at all from the PS5 this long: silence
#define SILENCE_RIDE_OUT_MS 20000.0 // the engine's silence_limit_ms
#define BLACKOUT_MIN_MS 3000.0   // a silence this long restarts the freeze clocks when it ends
typedef struct
{
	double last_ask;
	double gap; // 0: none asked yet in this starved stretch
	double silent_from; // the last frame before the current silence (0: not silent)
	double back_at;     // frames came back after a blackout then
	double last_silence_ms; // how long the last silence lasted (for the log)
} PictureWatch;

static int picture_watch(PictureWatch *w, double now, double last_decoded_in, double last_seen, double last_any,
		double last_shown, double freeze_ms, double arriving_limit_ms, double silence_limit_ms)
{
	double last_in = last_any > last_decoded_in ? last_any : last_decoded_in;
	if(last_in > 0.0 && now - last_in >= SILENT_MS)
	{
		if(w->silent_from <= 0.0)
			w->silent_from = last_in;
		w->gap = 0.0;
		return now - last_in > silence_limit_ms ? PW_RECONNECT : PW_NONE;
	}
	if(w->silent_from > 0.0)
	{
		w->last_silence_ms = now - w->silent_from;
		if(w->last_silence_ms >= BLACKOUT_MIN_MS)
			w->back_at = now;
		w->silent_from = 0.0;
	}
	bool seen = now - last_seen < 1000.0 || now - last_decoded_in < 1000.0; // the PS5 still sends frames
	bool starved = seen && now - last_decoded_in >= STARVE_ASK_MS;
	double frozen_all = last_shown > 0.0 ? now - last_shown : 0.0;
	double frozen = last_shown > 0.0 ? now - (last_shown > w->back_at ? last_shown : w->back_at) : 0.0;
	if(frozen_all > silence_limit_ms + arriving_limit_ms)
		return PW_RECONNECT;
	if(frozen > freeze_ms && !(seen && frozen <= arriving_limit_ms))
		return PW_RECONNECT;
	if(!starved && frozen <= freeze_ms)
	{
		w->gap = 0.0;
		return PW_NONE;
	}
	if(!seen)
		return PW_NONE;
	double gap = w->gap > 0.0 ? w->gap : HOLD_IDR_FIRST_GAP;
	if(now - w->last_ask < gap)
		return PW_NONE;
	w->last_ask = now;
	w->gap = w->gap <= 0.0 ? HOLD_IDR_FIRST_GAP : (w->gap * 1.5 < HOLD_IDR_MAX_GAP ? w->gap * 1.5 : HOLD_IDR_MAX_GAP);
	return PW_ASK;
}
// PICTURE_WATCH_END
static double last_loss_ms; // decode thread: start of the current loss episode

static atomic_int exit_code;
static atomic_bool user_closed; // the user closed the stream window (Alt+F4 / its close command)
// Set before the engine closes its own window (engine_quit, or PSRelay's QUIT
// command for a reconnect or Disconnect): that close is not the user's.
static atomic_bool internal_close;

// QUIT <code> <reason>: 0 = the stream ended normally, 1 = couldn't start,
// 2 = dropped or refused. The process exits with the same code, so PSRelay's
// watchdog reconnects after a drop but not after a normal end.
// After QUIT the process must end even if a library shutdown step hangs
// (seen: an engine still running minutes after "QUIT 2", so PSRelay waited
// on it). 4 s covers a clean shutdown, including telling the PS5.
// v1.72: through PSN, 9 s, so the PSN session can be deleted (the engine does
// that first, see the shutdown in main; libchiaki waits up to 3 s for PSN to
// confirm). 6 Dec: after freeze reconnects the 4 s reaper ended the engine
// before the old PSN session was deleted, and at 15:15 PSN refused the next
// session's hole-punch accept with HTTP 403.
static atomic_bool psn_session_used;
// v1.76: once the PSN session is deleted, nothing left matters to the next
// connect, so the reaper is told to exit 1 s later. 7 Dec: every engine sat
// out the full 9 s after its QUIT, adding 10 s to each reconnect attempt.
static atomic_llong reaper_deadline_ms; // GetTickCount64() at which to exit; 0 = not armed
static void reaper_hurry(int ms)
{
	long long when = (long long)GetTickCount64() + ms;
	long long cur = atomic_load(&reaper_deadline_ms);
	while(cur == 0 || when < cur)
		if(atomic_compare_exchange_weak(&reaper_deadline_ms, &cur, when))
			break;
}
static DWORD WINAPI reaper_thread(LPVOID arg)
{
	(void)arg;
	// By now the PS5 has been told (Disconnect is sent first); what's left
	// is library cleanup, which can hang on the PSN connection.
	int wait_ms = psn_session_used ? 9000 : 4000;
	reaper_hurry(wait_ms);
	while((long long)GetTickCount64() < atomic_load(&reaper_deadline_ms))
		Sleep(50);
	fprintf(stderr, "[psrelay] shutdown: exiting without the rest of the cleanup (limit %d s, 1 s after the PSN session was deleted)\n", wait_ms / 1000);
	fflush(stdout);
	fflush(stderr);
	ExitProcess((UINT)exit_code);
	return 0;
}

static void start_reaper(void)
{
	static atomic_bool started;
	if(!atomic_exchange(&started, true))
		CloseHandle(CreateThread(NULL, 0, reaper_thread, NULL, 0, NULL));
}

// v1.93: who ended the run, for the END line (first one wins): the user,
// PSRelay (its reason comes with its QUIT command), the engine itself, the
// PS5, or the link. 9 Dec: a PS5 put in rest mode was read as a one-way
// blackout, because the log didn't say whether anything sent from here was
// still being acknowledged when the PS5 closed the stream.
static char end_by[200];
static SRWLOCK end_lock = SRWLOCK_INIT;
static void end_by_set(const char *by)
{
	AcquireSRWLockExclusive(&end_lock);
	if(!end_by[0])
	{
		size_t j = 0;
		for(const char *c = by; *c && j < sizeof(end_by) - 1; c++)
			end_by[j++] = (*c == '"' || *c == '\n' || *c == '\r') ? '\'' : *c;
		end_by[j] = 0;
	}
	ReleaseSRWLockExclusive(&end_lock);
}
static double now_ms(void);
static double run_started_ms;
static double crash_run_s(void) { return run_started_ms > 0 ? (now_ms() - run_started_ms) / 1000.0 : 0.0; }
static double live_rtt_ms(void);
static void say_end(int code, const char *text)
{
	AcquireSRWLockShared(&end_lock);
	char by[sizeof(end_by)];
	memcpy(by, end_by[0] ? end_by : (code == 0 ? "engine" : "error"), sizeof(by));
	by[sizeof(by) - 1] = 0;
	ReleaseSRWLockShared(&end_lock);
	double t = now_ms();
	long long rx = last_video_in_ms, shown = last_shown_ms;
	uint64_t ack = psrelay_link_last_ack_ms, mono = chiaki_time_now_monotonic_ms();
	// by=... first word: user / app / engine / ps5 / link / error
	say("END by=\"%s\" code=%d uplink_resends=%ld uplink_last_ack_ms=%lld rx_last_ms=%lld shown_last_ms=%lld rtt_ms=%.1f run_s=%.0f text=\"%s\"",
			by, code, (long)psrelay_link_resends_since_ack,
			ack && mono >= ack ? (long long)(mono - ack) : -1LL,
			rx > 0 ? (long long)(t - (double)rx) : -1LL, shown > 0 ? (long long)(t - (double)shown) : -1LL,
			live_rtt_ms(), run_started_ms > 0 ? (t - run_started_ms) / 1000.0 : 0.0, text ? text : "");
}

static void engine_quit(int code, const char *text)
{
	// One QUIT line per run: the first reason is the real one (a later
	// "stopped" from libchiaki is only the consequence).
	// The exit code follows the same first reason: PSRelay goes by it, and a
	// normal end (0) overwritten by a later error looked like a crash.
	static atomic_bool said;
	if(!atomic_exchange(&said, true))
	{
		exit_code = code;
		say_end(code, text);
		say("QUIT %d %s", code, text ? text : "");
	}
	running = false;
	internal_close = true;
	if(hwnd)
		PostMessageW(hwnd, WM_CLOSE, 0, 0);
	start_reaper();
}

// ---------------------------------------------------------------------------
// Window
// ---------------------------------------------------------------------------
#define WM_PAD_ACTIVITY (WM_APP + 4)
static void menu_requested(void);
static bool cursor_hidden; // window thread only
static bool cc_is_open(void);
static void cc_key_input(const char *key);
static void cc_mouse_input(int what, float x, float y, int wheel);
static atomic_bool cc_by_mouse; // the right button opens it: no ring, no hints
static void cc_set_open(bool open);
#define WM_STRIP_MODE (WM_APP + 3)
static atomic_int strip_mode; // performance overlay: 0 off, 1 top, 2 side

static void display_hdr_refresh(bool force);
static double display_refresh_hz(HWND w);
// The screen's refresh rate for frame generation (v2.17): read on the window
// thread with the HDR check (screen change, move, the 5 s timer), so the
// render thread never calls into the display driver. 0: not known.
static atomic_int disp_refresh_hz;
static atomic_bool hdr_stream_seen; // set by the render thread: the stream is HDR
#define HDR_TIMER 7

static void volume_step(int dir);

static LRESULT CALLBACK wndproc(HWND h, UINT msg, WPARAM wp, LPARAM lp)
{
	switch(msg)
	{
		// HDR output: the screen changed (Windows HDR switched, resolution,
		// another screen). While an HDR stream plays, it is also looked at
		// every 5 s (Windows' HDR switch doesn't always say so); on this
		// thread, never the render thread.
		case WM_DISPLAYCHANGE:
		case WM_DPICHANGED:
		case WM_EXITSIZEMOVE:
			display_hdr_refresh(true);
			break;
		case WM_TIMER:
			if(wp == HDR_TIMER)
			{
				if(hdr_stream_seen)
					display_hdr_refresh(true);
				else if(cfg.frame_gen)
					disp_refresh_hz = (int)display_refresh_hz(h);
				return 0;
			}
			break;
		case WM_SIZE:
			win_w = LOWORD(lp);
			win_h = HIWORD(lp);
			resized = true;
			if(frame_event)
				SetEvent(frame_event);
			return 0;
		case WM_APP + 1: // first frame: show the stream
			ShowWindow(h, SW_SHOW);
			SetForegroundWindow(h);
			return 0;
		case WM_ERASEBKGND:
			return 1; // Vulkan owns every pixel: no GDI flicker
		case WM_MOVE:
			display_hdr_refresh(false); // only if it moved to another screen
			break;
		case WM_STRIP_MODE:
			strip_mode = (int)wp;
			fprintf(stderr, "[psrelay] performance overlay: %s\n", wp == 1 ? "top" : wp == 2 ? "side" : "off");
			return 0;
		case WM_CLOSE:
			if(!internal_close)
			{
				user_closed = true; // Alt+F4 or the window's close command: the user ended it
				end_by_set("user: closed the stream window");
			}
			running = false;
			start_reaper(); // a window close must end the process too, even if shutdown hangs
			DestroyWindow(h);
			return 0;
		// Keyboard, whichever way Windows routes it to this borderless window:
		// Alt+F4 ends the stream, Esc or F1 opens PSRelay's Control Center.
		case WM_SYSKEYDOWN:
		case WM_KEYDOWN:
			if(wp == VK_F4 && (GetKeyState(VK_MENU) & 0x8000))
			{
				PostMessageW(h, WM_CLOSE, 0, 0);
				return 0;
			}
			if(cc_is_open())
			{
				// The Control Center by keyboard: arrows, Enter/Space, Esc/Backspace.
				const char *k = wp == VK_UP ? "up" : wp == VK_DOWN ? "down" : wp == VK_LEFT ? "left" : wp == VK_RIGHT ? "right"
						: (wp == VK_RETURN || wp == VK_SPACE) ? "cross" : (wp == VK_ESCAPE || wp == VK_BACK) ? "circle"
						: wp == VK_F1 ? "options" : NULL;
				if(k)
				{
					cc_key_input(k);
					return 0;
				}
				break;
			}
			if(wp == VK_UP || wp == VK_DOWN) // the PS5 gets no keyboard: these are free
			{
				volume_step(wp == VK_UP ? 1 : -1);
				return 0;
			}
			if((wp == VK_ESCAPE || wp == VK_F1) && !(lp & (1 << 30))) // not auto-repeat
			{
				fprintf(stderr, "[psrelay] %s pressed: Control Center\n", wp == VK_ESCAPE ? "Esc" : "F1");
				menu_requested();
				return 0;
			}
			break;
		case WM_SYSCOMMAND:
			if((wp & 0xFFF0) == SC_CLOSE)
			{
				PostMessageW(h, WM_CLOSE, 0, 0);
				return 0;
			}
			break;
		// The mouse pointer hides while the controller is in use, and comes
		// back as soon as the mouse moves.
		case WM_MOUSEMOVE:
		{
			static LPARAM last;
			if(lp != last)
			{
				last = lp;
				cursor_hidden = false;
				cc_mouse_input(0, (float)(short)LOWORD(lp), (float)(short)HIWORD(lp), 0);
			}
			break;
		}
		case WM_SETCURSOR:
			if(LOWORD(lp) == HTCLIENT)
			{
				SetCursor(cursor_hidden ? NULL : LoadCursorW(NULL, (LPCWSTR)IDC_ARROW));
				return TRUE;
			}
			break;
		case WM_PAD_ACTIVITY:
			if(!cursor_hidden)
			{
				cursor_hidden = true;
				POINT pt;
				if(GetCursorPos(&pt) && WindowFromPoint(pt) == h)
					SetCursor(NULL);
			}
			return 0;
		// The mouse in the Control Center: click to choose, click outside (or
		// right-click) to close, the wheel changes the card under the pointer.
		case WM_LBUTTONDOWN:
			if(cc_is_open())
			{
				SetCapture(h); // a slider keeps following outside the window
				cc_mouse_input(1, (float)(short)LOWORD(lp), (float)(short)HIWORD(lp), 0);
				return 0;
			}
			break;
		case WM_LBUTTONUP:
			if(GetCapture() == h)
				ReleaseCapture(); // WM_CAPTURECHANGED lets go of the slider
			break;
		case WM_CAPTURECHANGED:
			cc_mouse_input(3, 0, 0, 0);
			return 0;
		// Right-click: the Control Center for the mouse, as Esc is for the
		// keyboard and holding Options for the controller (the PS5 gets no
		// mouse input, so nothing in the game is lost). Right-click again, or
		// the mouse's Back button, goes back.
		case WM_RBUTTONDOWN:
			if(cc_is_open())
				cc_key_input("circle");
			else
			{
				fprintf(stderr, "[psrelay] right-click: Control Center\n");
				cc_by_mouse = true;
				menu_requested();
			}
			return 0;
		case WM_XBUTTONDOWN:
			if(cc_is_open() && GET_XBUTTON_WPARAM(wp) == XBUTTON1)
			{
				cc_key_input("circle");
				return TRUE;
			}
			break;
		case WM_MOUSEWHEEL:
			if(cc_is_open())
			{
				POINT pt = {(short)LOWORD(lp), (short)HIWORD(lp)};
				ScreenToClient(h, &pt);
				cc_mouse_input(2, (float)pt.x, (float)pt.y, GET_WHEEL_DELTA_WPARAM(wp) > 0 ? 1 : -1);
				return 0;
			}
			volume_step(GET_WHEEL_DELTA_WPARAM(wp) > 0 ? 1 : -1);
			return 0;
		case WM_APP + 5: // the Control Center opened (1) or closed (0)
			if(wp)
				SetForegroundWindow(h); // keyboard and wheel come here
			return 0;
		case WM_DESTROY:
			PostQuitMessage(0);
			return 0;
	}
	return DefWindowProcW(h, msg, wp, lp);
}

static bool create_window(int w, int h)
{
	WNDCLASSEXW wc = { sizeof(wc) };
	wc.lpfnWndProc = wndproc;
	wc.hInstance = GetModuleHandleW(NULL);
	wc.hCursor = LoadCursorW(NULL, (LPCWSTR)IDC_ARROW);
	wc.hbrBackground = (HBRUSH)GetStockObject(BLACK_BRUSH);
	wc.lpszClassName = L"PSRelayStream";
	wc.hIcon = LoadIconW(wc.hInstance, MAKEINTRESOURCEW(1));
	RegisterClassExW(&wc);

	DWORD style = WS_OVERLAPPEDWINDOW;
	int x = CW_USEDEFAULT, y = CW_USEDEFAULT;
	if(cfg.owner && IsWindow(cfg.owner))
	{
		// Borderless, over PSRelay's window; embed.py keeps it there.
		RECT rc;
		POINT p = {0, 0};
		GetClientRect(cfg.owner, &rc);
		ClientToScreen(cfg.owner, &p);
		style = WS_POPUP;
		x = p.x; y = p.y; w = rc.right - rc.left; h = rc.bottom - rc.top;
	}
	else
	{
		RECT r = {0, 0, w, h};
		AdjustWindowRect(&r, style, FALSE);
		w = r.right - r.left;
		h = r.bottom - r.top;
	}
	hwnd = CreateWindowExW(0, wc.lpszClassName, L"PSRelay Stream", style, x, y, w, h,
			cfg.owner, NULL, wc.hInstance, NULL);
	if(!hwnd)
		return false;
	RECT cr;
	GetClientRect(hwnd, &cr);
	win_w = cr.right - cr.left;
	win_h = cr.bottom - cr.top;
	// Shown with the first frame, so PSRelay's own progress screen stays
	// visible while connecting (which takes a while through PSN).
	return true;
}

// ---------------------------------------------------------------------------
// Text over the stream. It is drawn with GDI into a small bitmap, uploaded as
// a texture, and libplacebo blends it into the frame it is drawing anyway.
// (v2.36: the performance overlay is drawn like the Control Center instead,
// see hud_overlays.)
// Until v1.33 it was a separate see-through window over the stream; a window
// over a Vulkan swapchain makes Windows compose the whole screen every frame
// instead of presenting the stream directly, which on integrated graphics
// competes with the stream's own drawing (draw time 4.5 -> 11 ms seen).
// ---------------------------------------------------------------------------
// Text on a dark see-through box, drawn with GDI and uploaded as a texture
// (notes and the Control Center hint). Returns false on failure.
static bool text_texture(pl_gpu g, const wchar_t *text, HFONT font, int pad_x, int pad_y, uint8_t alpha,
		pl_tex *tex, int *out_w, int *out_h)
{
	HDC dc = CreateCompatibleDC(NULL);
	if(!dc)
		return false;
	HGDIOBJ oldf = SelectObject(dc, font);
	RECT tr = {0, 0, 0, 0};
	UINT rtl = cc_rtl_text(text) ? DT_RTLREADING : 0;
	DrawTextW(dc, text, -1, &tr, DT_CALCRECT | DT_NOPREFIX | rtl);
	int w = tr.right + 2 * pad_x, h = tr.bottom + 2 * pad_y;
	BITMAPINFO bi = {0};
	bi.bmiHeader.biSize = sizeof(bi.bmiHeader);
	bi.bmiHeader.biWidth = w;
	bi.bmiHeader.biHeight = -h; // top-down
	bi.bmiHeader.biPlanes = 1;
	bi.bmiHeader.biBitCount = 32;
	bi.bmiHeader.biCompression = BI_RGB;
	uint8_t *px = NULL;
	HBITMAP bmp = CreateDIBSection(dc, &bi, DIB_RGB_COLORS, (void **)&px, NULL, 0);
	bool ok = false;
	if(bmp && px)
	{
		HGDIOBJ oldb = SelectObject(dc, bmp);
		RECT r = {0, 0, w, h};
		HBRUSH bg = CreateSolidBrush(RGB(11, 13, 19)); // ink-1
		FillRect(dc, &r, bg);
		DeleteObject(bg);
		SetBkMode(dc, TRANSPARENT);
		SetTextColor(dc, RGB(238, 240, 245)); // tx-1
		InflateRect(&r, -pad_x, -pad_y);
		DrawTextW(dc, text, -1, &r, DT_LEFT | DT_TOP | DT_NOPREFIX | rtl);
		GdiFlush();
		// GDI writes BGRx: make it RGBA, see-through by `alpha`.
		for(int i = 0; i < w * h; i++)
		{
			uint8_t *q = px + i * 4, b = q[0];
			q[0] = q[2];
			q[2] = b;
			q[3] = alpha;
		}
		pl_fmt fmt = pl_find_named_fmt(g, "rgba8");
		if(fmt && pl_tex_recreate(g, tex, pl_tex_params(.w = w, .h = h, .format = fmt, .sampleable = true, .host_writable = true))
				&& pl_tex_upload(g, pl_tex_transfer_params(.tex = *tex, .ptr = px, .row_pitch = (size_t)w * 4)))
		{
			*out_w = w;
			*out_h = h;
			ok = true;
		}
		SelectObject(dc, oldb);
	}
	if(bmp)
		DeleteObject(bmp);
	SelectObject(dc, oldf);
	DeleteDC(dc);
	return ok;
}

// The Control Center hint (v1.42): for a player's first few streams, a card at
// the bottom of the picture for 8 s (cc_hold_card since v2.40).
static double hint_until;
// A note at the bottom for 12 s ("NOTE <text>" on stdin, v1.45), e.g. when the
// picture quality dropped and a reconnect would help.
static pl_tex note_tex;
static int note_w, note_h;
static double note_until;
static wchar_t note_text[200];
static SRWLOCK note_lock = SRWLOCK_INIT;
static atomic_bool note_new;
static atomic_int note_ms = 12000; // how long it stays
static void note_say(const wchar_t *text, int ms)
{
	AcquireSRWLockExclusive(&note_lock);
	wcscpy(note_text, cc_tr(text));
	ReleaseSRWLockExclusive(&note_lock);
	note_ms = ms;
	note_new = true;
}
// Latency test (v1.71): a square in the bottom-right corner, white while any
// controller button is held (drawn with the next frame), dark otherwise, and
// above it the last button-to-picture result. Filmed in slow motion next to
// the controller, it splits glass-to-glass latency into this PC's part (thumb
// -> square) and the stream's (square -> the PS5's reaction): see
// docs/latency-test.md.
static wchar_t lat_text[256] = L"Latency test   \u00B7   on the PS5 home screen, press left or right on the D-pad";
static SRWLOCK lat_text_lock = SRWLOCK_INIT;
static atomic_bool lat_text_new = true;
static pl_tex lat_text_tex, lat_on_tex, lat_off_tex;
static int lat_text_w, lat_text_h;
static double present_submitted_ms; // present_ex(): when drawing was handed to the GPU

// Mailbox: the newest frame is shown at the next refresh, never queued behind
// older ones, no tearing. Immediate shows a frame the moment it's drawn (may
// tear). libplacebo falls back to what the driver supports (often FIFO/vsync).
// The present mode actually used. "Smooth" wants mailbox (newest frame at
// each refresh, no tearing). Many drivers don't offer it (the Radeon 820M:
// immediate, fifo, fifo-relaxed); libplacebo then fell back to plain FIFO,
// which waits for every refresh (pc_ms ~30). FIFO-relaxed waits too, but
// shows a late frame at once instead of holding it a whole refresh.
static VkPresentModeKHR present_mode_used;

static VkPresentModeKHR pick_present_mode(void)
{
	VkPresentModeKHR want = cfg.present_immediate ? VK_PRESENT_MODE_IMMEDIATE_KHR : VK_PRESENT_MODE_MAILBOX_KHR;
	PFN_vkGetPhysicalDeviceSurfacePresentModesKHR get_modes = vk_inst
			? (PFN_vkGetPhysicalDeviceSurfacePresentModesKHR)vk_inst->get_proc_addr(vk_inst->instance, "vkGetPhysicalDeviceSurfacePresentModesKHR")
			: NULL;
	VkPresentModeKHR modes[8];
	uint32_t n = 8;
	if(!get_modes || !vk || get_modes(vk->phys_device, surface, &n, modes) < 0)
		return want;
	bool has[4] = {false};
	for(uint32_t i = 0; i < n; i++)
		if((int)modes[i] >= 0 && (int)modes[i] < 4)
			has[modes[i]] = true;
	if(has[want])
		return want;
	if(has[VK_PRESENT_MODE_FIFO_RELAXED_KHR])
		return VK_PRESENT_MODE_FIFO_RELAXED_KHR;
	return VK_PRESENT_MODE_FIFO_KHR;
}

static const char *present_mode_name(VkPresentModeKHR m)
{
	return m == VK_PRESENT_MODE_IMMEDIATE_KHR ? "immediate" : m == VK_PRESENT_MODE_MAILBOX_KHR ? "mailbox"
			: m == VK_PRESENT_MODE_FIFO_RELAXED_KHR ? "fifo-relaxed" : "fifo";
}

static bool create_swapchain(void)
{
	present_mode_used = pick_present_mode();
	swapchain = pl_vulkan_create_swapchain(vk, pl_vulkan_swapchain_params(
		.surface = surface,
		.present_mode = present_mode_used,
		.swapchain_depth = 1,
	));
	if(!swapchain)
		return false;
	hdr_hinted = false; // a new swapchain starts SDR: ask again for HDR10 if the picture is HDR
	int w = win_w, h = win_h;
	pl_swapchain_resize(swapchain, &w, &h);
	return true;
}

// ---------------------------------------------------------------------------
// Vulkan (libplacebo) + FFmpeg's Vulkan device on the same VkDevice
// ---------------------------------------------------------------------------
static void pl_log_cb(void *priv, enum pl_log_level level, const char *msg)
{
	(void)priv;
	if(level <= PL_LOG_WARN)
		fprintf(stderr, "[placebo] %s\n", msg);
}

static bool has_ext(const char *const *list, int n, const char *name)
{
	for(int i = 0; i < n; i++)
		if(!strcmp(list[i], name))
			return true;
	return false;
}

static void lock_queue(struct AVHWDeviceContext *ctx, uint32_t qf, uint32_t idx)
{
	pl_vulkan v = ctx->user_opaque;
	v->lock_queue(v, qf, idx);
}

static void unlock_queue(struct AVHWDeviceContext *ctx, uint32_t qf, uint32_t idx)
{
	pl_vulkan v = ctx->user_opaque;
	v->unlock_queue(v, qf, idx);
}

// Which Vulkan device to stream on. Windows can list more than the real
// graphics chip: Microsoft's Vulkan-on-Direct3D 12 layer ("Microsoft Direct3D12
// (...)", vendor 0x1414) and software renderers. Those have no video decoding
// and offer only vsync'd presenting, and were picked by default once
// (v1.33/1.34 logs: software decode, "Immediate" falling back to FIFO, drawing
// 4.5 -> 7.6 ms). Prefer a real GPU that can decode video; log what was seen.
static char chosen_device[VK_MAX_PHYSICAL_DEVICE_NAME_SIZE];

static const char *pick_device(VkInstance inst, PFN_vkGetInstanceProcAddr gpa)
{
	PFN_vkEnumeratePhysicalDevices enum_devs = (PFN_vkEnumeratePhysicalDevices)gpa(inst, "vkEnumeratePhysicalDevices");
	PFN_vkGetPhysicalDeviceProperties get_props = (PFN_vkGetPhysicalDeviceProperties)gpa(inst, "vkGetPhysicalDeviceProperties");
	PFN_vkEnumerateDeviceExtensionProperties enum_exts = (PFN_vkEnumerateDeviceExtensionProperties)gpa(inst, "vkEnumerateDeviceExtensionProperties");
	PFN_vkGetPhysicalDeviceSurfacePresentModesKHR get_modes = (PFN_vkGetPhysicalDeviceSurfacePresentModesKHR)gpa(inst, "vkGetPhysicalDeviceSurfacePresentModesKHR");
	if(!enum_devs || !get_props || !enum_exts)
		return NULL;
	VkPhysicalDevice devs[16];
	uint32_t n = 16;
	if(enum_devs(inst, &n, devs) < 0 || n == 0)
		return NULL;
	int best = -1, best_score = -1;
	for(uint32_t i = 0; i < n; i++)
	{
		VkPhysicalDeviceProperties pr;
		get_props(devs[i], &pr);
		bool decode = false;
		uint32_t ne = 0;
		if(enum_exts(devs[i], NULL, &ne, NULL) == VK_SUCCESS && ne > 0)
		{
			VkExtensionProperties *ex = calloc(ne, sizeof(*ex));
			if(ex && enum_exts(devs[i], NULL, &ne, ex) == VK_SUCCESS)
				for(uint32_t k = 0; k < ne; k++)
					if(!strcmp(ex[k].extensionName, VK_KHR_VIDEO_DECODE_QUEUE_EXTENSION_NAME))
						decode = true;
			free(ex);
		}
		bool cpu = pr.deviceType == VK_PHYSICAL_DEVICE_TYPE_CPU;
		bool layered = pr.vendorID == 0x1414; // Microsoft: Direct3D 12 / WARP translation layers
		int score = (cpu ? 0 : layered ? 10 : 100) + (decode ? 50 : 0)
				+ (pr.deviceType == VK_PHYSICAL_DEVICE_TYPE_DISCRETE_GPU ? 5 : pr.deviceType == VK_PHYSICAL_DEVICE_TYPE_INTEGRATED_GPU ? 4 : 0);
		char modes[96] = "";
		if(get_modes && surface)
		{
			VkPresentModeKHR pm[8];
			uint32_t np = 8;
			if(get_modes(devs[i], surface, &np, pm) >= 0)
				for(uint32_t k = 0; k < np; k++)
				{
					const char *m = pm[k] == VK_PRESENT_MODE_IMMEDIATE_KHR ? "immediate" : pm[k] == VK_PRESENT_MODE_MAILBOX_KHR ? "mailbox"
							: pm[k] == VK_PRESENT_MODE_FIFO_KHR ? "fifo" : pm[k] == VK_PRESENT_MODE_FIFO_RELAXED_KHR ? "fifo-relaxed" : "other";
					strncat(modes, k ? "," : "", sizeof(modes) - strlen(modes) - 1);
					strncat(modes, m, sizeof(modes) - strlen(modes) - 1);
				}
		}
		fprintf(stderr, "[psrelay] Vulkan device %u: %s (vendor 0x%04x, %s), video decode %s, present modes %s\n", i, pr.deviceName,
				pr.vendorID, cpu ? "software" : layered ? "translation layer" : pr.deviceType == VK_PHYSICAL_DEVICE_TYPE_DISCRETE_GPU ? "discrete" : "integrated",
				decode ? "yes" : "no", modes[0] ? modes : "?");
		if(score > best_score)
		{
			best_score = score;
			best = (int)i;
			snprintf(chosen_device, sizeof(chosen_device), "%s", pr.deviceName);
		}
	}
	if(best < 0)
		return NULL;
	fprintf(stderr, "[psrelay] streaming on: %s\n", chosen_device);
	return chosen_device;
}

static bool init_vulkan(void)
{
	plog = pl_log_create(PL_API_VER, pl_log_params(.log_cb = pl_log_cb, .log_level = PL_LOG_WARN));

	const char *inst_exts[] = { VK_KHR_SURFACE_EXTENSION_NAME, VK_KHR_WIN32_SURFACE_EXTENSION_NAME };
	vk_inst = pl_vk_inst_create(plog, pl_vk_inst_params(.extensions = inst_exts, .num_extensions = 2));
	if(!vk_inst)
		return false;

	PFN_vkCreateWin32SurfaceKHR create_surface = (PFN_vkCreateWin32SurfaceKHR)
		vk_inst->get_proc_addr(vk_inst->instance, "vkCreateWin32SurfaceKHR");
	VkWin32SurfaceCreateInfoKHR sci = {
		.sType = VK_STRUCTURE_TYPE_WIN32_SURFACE_CREATE_INFO_KHR,
		.hinstance = GetModuleHandleW(NULL),
		.hwnd = hwnd,
	};
	if(!create_surface || create_surface(vk_inst->instance, &sci, NULL, &surface) != VK_SUCCESS)
		return false;

	const char *opt_dev_exts[] = {
		VK_KHR_VIDEO_QUEUE_EXTENSION_NAME,
		VK_KHR_VIDEO_DECODE_QUEUE_EXTENSION_NAME,
		VK_KHR_VIDEO_DECODE_H264_EXTENSION_NAME,
		VK_KHR_VIDEO_DECODE_H265_EXTENSION_NAME,
	};
	const char *device = pick_device(vk_inst->instance, vk_inst->get_proc_addr);
	vk = pl_vulkan_create(plog, pl_vulkan_params(
		.instance = vk_inst->instance,
		.get_proc_addr = vk_inst->get_proc_addr,
		.device_name = device,
		.surface = surface,
		.allow_software = true, // CI runs on a software Vulkan driver
		.extra_queues = VK_QUEUE_VIDEO_DECODE_BIT_KHR,
		.opt_extensions = opt_dev_exts,
		.num_opt_extensions = 4,
	));
	if(!vk)
		return false;

	if(!create_swapchain()) // depth 1: no frames buffered
		return false;
	renderer = pl_renderer_create(plog, vk->gpu);
	// Upscaling when the stream is smaller than the window (e.g. 1080p on a
	// 1440p/4K screen, or a 720p stream). Same frame cost when sizes match.
	set_upscale(cfg.upscale);
	return renderer != NULL;
}

// FFmpeg's Vulkan hwdevice built on libplacebo's device, so decoded frames
// are images libplacebo can draw directly (no copy).
static AVBufferRef *create_vk_hwdevice(void)
{
	if(!has_ext(vk->extensions, vk->num_extensions, VK_KHR_VIDEO_DECODE_QUEUE_EXTENSION_NAME))
	{
		fprintf(stderr, "[psrelay] hardware decode: this Vulkan device has no video decoding\n");
		return NULL;
	}
	PFN_vkGetPhysicalDeviceQueueFamilyProperties qfp = (PFN_vkGetPhysicalDeviceQueueFamilyProperties)
		vk_inst->get_proc_addr(vk_inst->instance, "vkGetPhysicalDeviceQueueFamilyProperties");
	uint32_t n = 0;
	qfp(vk->phys_device, &n, NULL);
	VkQueueFamilyProperties props[32];
	if(n > 32) n = 32;
	qfp(vk->phys_device, &n, props);
	int decode_qf = -1;
	for(uint32_t i = 0; i < n; i++)
		if(props[i].queueFlags & VK_QUEUE_VIDEO_DECODE_BIT_KHR) { decode_qf = (int)i; break; }
	if(decode_qf < 0)
	{
		fprintf(stderr, "[psrelay] hardware decode: no video decode queue on this device\n");
		return NULL;
	}

	AVBufferRef *ref = av_hwdevice_ctx_alloc(AV_HWDEVICE_TYPE_VULKAN);
	if(!ref)
		return NULL;
	AVHWDeviceContext *hwctx = (AVHWDeviceContext *)ref->data;
	hwctx->user_opaque = (void *)vk;
	AVVulkanDeviceContext *v = hwctx->hwctx;
	v->get_proc_addr = vk->get_proc_addr;
	v->inst = vk->instance;
	v->phys_dev = vk->phys_device;
	v->act_dev = vk->device;
	v->device_features = *vk->features;
	v->enabled_inst_extensions = vk_inst->extensions;
	v->nb_enabled_inst_extensions = vk_inst->num_extensions;
	v->enabled_dev_extensions = vk->extensions;
	v->nb_enabled_dev_extensions = vk->num_extensions;
#if LIBAVUTIL_VERSION_INT >= AV_VERSION_INT(59, 34, 100)
	v->nb_qf = 0;
#define ADD_QF(q_, flags_, caps_) if((q_).index >= 0 && (q_).count > 0) { \
		v->qf[v->nb_qf].idx = (q_).index; v->qf[v->nb_qf].num = (q_).count; \
		v->qf[v->nb_qf].flags = (flags_); v->qf[v->nb_qf].video_caps = (caps_); v->nb_qf++; }
	ADD_QF(vk->queue_graphics, VK_QUEUE_GRAPHICS_BIT, 0)
	ADD_QF(vk->queue_transfer, VK_QUEUE_TRANSFER_BIT, 0)
	ADD_QF(vk->queue_compute, VK_QUEUE_COMPUTE_BIT, 0)
#undef ADD_QF
	v->qf[v->nb_qf].idx = decode_qf;
	v->qf[v->nb_qf].num = 1;
	v->qf[v->nb_qf].flags = VK_QUEUE_VIDEO_DECODE_BIT_KHR;
	v->qf[v->nb_qf].video_caps = VK_VIDEO_CODEC_OPERATION_DECODE_H264_BIT_KHR | VK_VIDEO_CODEC_OPERATION_DECODE_H265_BIT_KHR;
	v->nb_qf++;
#else
	v->queue_family_index = vk->queue_graphics.index;
	v->nb_graphics_queues = vk->queue_graphics.count;
	v->queue_family_tx_index = vk->queue_transfer.index;
	v->nb_tx_queues = vk->queue_transfer.count;
	v->queue_family_comp_index = vk->queue_compute.index;
	v->nb_comp_queues = vk->queue_compute.count;
	v->queue_family_decode_index = decode_qf;
	v->nb_decode_queues = 1;
#endif
	v->lock_queue = lock_queue;
	v->unlock_queue = unlock_queue;
	int err = av_hwdevice_ctx_init(ref);
	if(err < 0)
	{
		char e[128];
		av_strerror(err, e, sizeof(e));
		fprintf(stderr, "[psrelay] hardware decode: FFmpeg couldn't use the Vulkan device (%s)\n", e);
		av_buffer_unref(&ref);
		return NULL;
	}
	return ref;
}

// ---------------------------------------------------------------------------
// Decoder
// ---------------------------------------------------------------------------
// libchiaki calls this unconditionally (ffmpegdecoder.c), so it can't be NULL.
static void frame_available(ChiakiFfmpegDecoder *d, void *user)
{
	// The decode thread hands pictures over itself (take_latest), right
	// after decoding: nothing to signal from here.
	(void)d; (void)user;
}

static void ffmpeg_log_cb(void *avcl, int level, const char *fmt, va_list vl);

static bool init_decoder(ChiakiCodec codec)
{
	av_log_set_callback(ffmpeg_log_cb); // FFmpeg's warnings mark damaged frames (smart recovery)
	if(!strcmp(cfg.decoder, "vulkan"))
	{
		vk_hw_dev = create_vk_hwdevice();
		if(vk_hw_dev && chiaki_ffmpeg_decoder_init(&decoder, &engine_log, codec, cfg.fps, "vulkan", vk_hw_dev,
					frame_available, NULL) == CHIAKI_ERR_SUCCESS)
		{
			hw_decode = true;
			return true;
		}
		fprintf(stderr, "Vulkan hardware decode unavailable, using software decode\n");
		// Seen when another streaming app is open and holding the
		// graphics chip's video decoder: tell the user, it costs smoothness.
		say("NOTICE Hardware video decoding isn't available right now, so this PC's processor is decoding instead. "
				"If another streaming app is open, close it fully and reconnect.");
	}
	hw_decode = false;
	return chiaki_ffmpeg_decoder_init(&decoder, &engine_log, codec, cfg.fps, NULL, NULL,
			frame_available, NULL) == CHIAKI_ERR_SUCCESS;
}

// ---------------------------------------------------------------------------
// HDR output (roadmap phase 3). With Video codec "HEVC HDR" the PS5 sends
// HDR10 (BT.2020 primaries, PQ transfer). Before, the swapchain was always
// SDR and every HDR picture was tone mapped down to SDR. Now, when Windows
// has HDR on for the screen the stream window is on (asked of DXGI: the
// same "Use HDR" switch in Windows' display settings) and "HDR output" is
// Auto, libplacebo is asked for an HDR10 swapchain (VK_COLOR_SPACE_HDR10_
// ST2084) and the picture goes out as HDR, tone mapped only where it is
// brighter than the screen's own peak. Otherwise (SDR screen, Windows HDR
// off, or HDR output Off) the swapchain stays SDR and libplacebo tone maps
// HDR to SDR, measuring each scene's real peak (peak detection, delayed one
// frame so it adds no wait). SDR streams are never touched.
// ---------------------------------------------------------------------------
// HDR_DECIDE_BEGIN (compiled on its own by tests/test_hdr_decide.py)
// What to ask of the swapchain for one stream picture on one screen.
typedef struct
{
	bool hdr;        // ask for an HDR10 (PQ) swapchain
	float max_nits;  // HDR swapchain: the peak the picture is tone mapped to (the screen's)
	float min_nits;  // ... and its black level (0: not known)
} HdrPlan;

#define HDR_DEFAULT_PEAK 1000.0f // an HDR screen that reports no peak: a typical HDR TV
#define HDR_MIN_PEAK 250.0f      // a reported peak below this is not believable for an HDR mode

static HdrPlan hdr_decide(bool setting_auto, bool stream_hdr, bool display_hdr, float display_max, float display_min)
{
	HdrPlan p = { false, 0.0f, 0.0f };
	if(!setting_auto || !stream_hdr || !display_hdr)
		return p; // SDR swapchain: an HDR picture is tone mapped to SDR
	p.hdr = true;
	p.max_nits = (display_max >= HDR_MIN_PEAK && display_max <= 10000.0f) ? display_max : HDR_DEFAULT_PEAK;
	p.min_nits = (display_min > 0.0f && display_min < 5.0f) ? display_min : 0.0f;
	return p;
}

// Is a decoded picture HDR? Its own tags first (transfer PQ or HLG). A
// 10-bit picture with no transfer tag while the PS5 was asked for HDR is
// taken as HDR10 (the PS5's HDR mode), so it is never shown washed out.
static bool hdr_assume_pq(bool asked_hdr, bool tagged_hdr, bool trc_unspecified, int bits)
{
	if(tagged_hdr)
		return false; // its tags already say so
	return asked_hdr && trc_unspecified && bits >= 10;
}
// HDR_DECIDE_END

// The screen the stream window is on, as DXGI reports it (window thread).
static atomic_bool disp_hdr;          // Windows has HDR on for this screen
static atomic_int disp_max_nits;      // its peak brightness (0: not known)
static atomic_int disp_min_mnits;     // its black level, in 1/1000 nits
static atomic_bool disp_changed;      // the render thread should look again
static HMONITOR disp_monitor;
static int test_display_hdr_nits = -1; // test only (--test-display-hdr N): pretend the screen is HDR at N nits (0: SDR)

// DXGI 1.6 (Windows 10 1703+), loaded at run time: IDXGIOutput6::GetDesc1
// gives the colour space Windows drives the screen in and its brightness.
typedef HRESULT (WINAPI *CreateDXGIFactory1Fn)(REFIID, void **);

static void display_hdr_refresh(bool force)
{
	if(!hwnd)
		return;
	HMONITOR mon = MonitorFromWindow(hwnd, MONITOR_DEFAULTTONEAREST);
	if(!force && mon == disp_monitor)
		return;
	disp_monitor = mon;
	disp_refresh_hz = (int)display_refresh_hz(hwnd);
	bool hdr = false;
	int max_nits = 0, min_mnits = 0, bits = 0;
	char name[64] = "?";
	if(test_display_hdr_nits >= 0)
	{
		hdr = test_display_hdr_nits > 0;
		max_nits = test_display_hdr_nits;
		snprintf(name, sizeof(name), "test screen");
	}
	else
	{
		static HMODULE dxgi;
		static CreateDXGIFactory1Fn create;
		if(!dxgi && (dxgi = LoadLibraryW(L"dxgi.dll")))
			create = (CreateDXGIFactory1Fn)(void *)GetProcAddress(dxgi, "CreateDXGIFactory1");
		IDXGIFactory1 *f = NULL;
		// A new factory each time: an old one keeps reporting the screens as
		// they were when it was made (HDR switched on later wouldn't show).
		if(create && SUCCEEDED(create(&IID_IDXGIFactory1, (void **)&f)))
		{
			IDXGIAdapter1 *a;
			bool found = false;
			for(UINT i = 0; !found && IDXGIFactory1_EnumAdapters1(f, i, &a) != DXGI_ERROR_NOT_FOUND; i++)
			{
				IDXGIOutput *o;
				for(UINT j = 0; !found && IDXGIAdapter1_EnumOutputs(a, j, &o) != DXGI_ERROR_NOT_FOUND; j++)
				{
					IDXGIOutput6 *o6;
					if(SUCCEEDED(IDXGIOutput_QueryInterface(o, &IID_IDXGIOutput6, (void **)&o6)))
					{
						DXGI_OUTPUT_DESC1 d;
						if(SUCCEEDED(IDXGIOutput6_GetDesc1(o6, &d)) && d.Monitor == mon)
						{
							found = true;
							hdr = d.ColorSpace == DXGI_COLOR_SPACE_RGB_FULL_G2084_NONE_P2020;
							max_nits = (int)lroundf(d.MaxLuminance);
							min_mnits = (int)lroundf(d.MinLuminance * 1000.0f);
							bits = (int)d.BitsPerColor;
							WideCharToMultiByte(CP_UTF8, 0, d.DeviceName, -1, name, sizeof(name), NULL, NULL);
						}
						IDXGIOutput6_Release(o6);
					}
					IDXGIOutput_Release(o);
				}
				IDXGIAdapter1_Release(a);
			}
			IDXGIFactory1_Release(f);
		}
	}
	if(hdr != disp_hdr || max_nits != disp_max_nits || min_mnits != disp_min_mnits || force)
	{
		static char last[160];
		char line[160];
		snprintf(line, sizeof(line), "%s: Windows HDR %s, peak %d nits, black %.3f nits, %d bits", name, hdr ? "on" : "off",
				max_nits, min_mnits / 1000.0, bits);
		if(strcmp(line, last))
		{
			fprintf(stderr, "[psrelay] screen %s\n", line);
			snprintf(last, sizeof(last), "%s", line);
		}
		disp_hdr = hdr;
		disp_max_nits = max_nits;
		disp_min_mnits = min_mnits;
		disp_changed = true;
	}
}

// Render thread: the picture's real colours (with the HDR fallback above).
static bool stream_colour(const AVFrame *f, struct pl_frame *img)
{
	bool tagged = pl_color_transfer_is_hdr(img->color.transfer);
	const AVPixFmtDescriptor *d = av_pix_fmt_desc_get(f->hw_frames_ctx
			? ((AVHWFramesContext *)f->hw_frames_ctx->data)->sw_format : (enum AVPixelFormat)f->format);
	int bits = d ? d->comp[0].depth : 8;
	if(hdr_assume_pq(cfg.codec == CHIAKI_CODEC_H265_HDR, tagged, f->color_trc == AVCOL_TRC_UNSPECIFIED, bits))
	{
		static bool logged;
		if(!logged)
			fprintf(stderr, "[psrelay] HDR: the picture has no transfer tag; taken as HDR10 (PQ, BT.2020) as asked of the PS5\n");
		logged = true;
		img->color.primaries = PL_COLOR_PRIM_BT_2020;
		img->color.transfer = PL_COLOR_TRC_PQ;
		if(f->colorspace == AVCOL_SPC_UNSPECIFIED) // libplacebo guessed BT.601/709 from the size
			img->repr.sys = PL_COLOR_SYSTEM_BT_2020_NC;
		return true;
	}
	return tagged;
}

// Peak detection for HDR pictures, one frame behind (no extra wait).
static struct pl_peak_detect_params hdr_peak;
static HdrPlan hdr_plan;            // what the swapchain was last asked for
static atomic_bool fsr_rebuild;     // FSR sharpness or HDR output changed: rebuild the shader (render thread)
static bool hdr_stream_was;
static bool hdr_out_logged;

static void hdr_render_params(bool stream_hdr)
{
	if(!hdr_peak.smoothing_period)
	{
		hdr_peak = pl_peak_detect_default_params;
		hdr_peak.allow_delayed = true;
	}
	render_params.peak_detect_params = stream_hdr ? &hdr_peak : NULL;
}

// Before each frame: ask the swapchain for HDR10 or SDR when the picture or
// the screen changed (libplacebo rebuilds it at the next frame; nothing
// happens while they stay the same).
static void hdr_update(bool stream_hdr, const struct pl_color_space *pic)
{
	bool changed = atomic_exchange(&disp_changed, false) || !hdr_hinted || stream_hdr != hdr_stream_was;
	if(!changed)
		return;
	hdr_stream_was = stream_hdr;
	HdrPlan p = hdr_decide(cfg.hdr_output, stream_hdr, disp_hdr, (float)disp_max_nits, disp_min_mnits / 1000.0f);
	if(hdr_hinted && p.hdr == hdr_plan.hdr && p.max_nits == hdr_plan.max_nits && p.min_nits == hdr_plan.min_nits)
		return;
	struct pl_color_space hint = pl_color_space_srgb;
	if(p.hdr)
	{
		hint = (struct pl_color_space) { .primaries = PL_COLOR_PRIM_BT_2020, .transfer = PL_COLOR_TRC_PQ };
		// The metadata sent to the screen describes what is sent: the
		// picture's colours, at most as bright as the screen.
		hint.hdr.prim = pic->hdr.prim;
		if(!hint.hdr.prim.red.x)
			hint.hdr.prim = *pl_raw_primaries_get(PL_COLOR_PRIM_BT_2020);
		hint.hdr.max_luma = p.max_nits;
		hint.hdr.min_luma = p.min_nits;
		hint.hdr.max_cll = pic->hdr.max_cll > 0 && pic->hdr.max_cll < p.max_nits ? pic->hdr.max_cll : p.max_nits;
		hint.hdr.max_fall = pic->hdr.max_fall > 0 && pic->hdr.max_fall < p.max_nits ? pic->hdr.max_fall : 0;
	}
	pl_swapchain_colorspace_hint(swapchain, &hint);
	if(cfg.clarity && p.hdr != hdr_plan.hdr)
		fsr_rebuild = true; // Clarity is for SDR output only
	hdr_plan = p;
	hdr_hinted = true;
	hdr_out_logged = false;
	if(stream_hdr)
		fprintf(stderr, "[psrelay] HDR picture: asking for %s (HDR output %s, Windows HDR %s on this screen)\n",
				p.hdr ? "an HDR10 swapchain" : "an SDR swapchain, tone mapped", cfg.hdr_output ? "Auto" : "Off", disp_hdr ? "on" : "off");
}

// After the swapchain gave an image: tone map to the screen's real peak
// (some drivers lack VK_EXT_hdr_metadata, and then libplacebo would assume
// 10,000 nits and leave the screen to clip the highlights).
static void hdr_target(struct pl_frame *target, bool stream_hdr)
{
	bool out_hdr = pl_color_transfer_is_hdr(target->color.transfer);
	if(out_hdr && hdr_plan.hdr)
	{
		target->color.hdr.max_luma = hdr_plan.max_nits;
		if(hdr_plan.min_nits > 0)
			target->color.hdr.min_luma = hdr_plan.min_nits;
	}
	if(!hdr_out_logged && stream_hdr)
	{
		hdr_out_logged = true;
		fprintf(stderr, "[psrelay] HDR output: %s\n",
				out_hdr ? "on, HDR10 to the screen" : hdr_plan.hdr ? "off: the driver gave no HDR10 swapchain, tone mapped to SDR"
				: "off, tone mapped to SDR");
		if(out_hdr)
			fprintf(stderr, "[psrelay] HDR output: tone mapped to the screen's %.0f nits peak\n", hdr_plan.max_nits);
	}
}

// ---------------------------------------------------------------------------
// Presenting
// ---------------------------------------------------------------------------
static bool render_picture(const struct pl_frame *img, struct pl_frame *target);
static bool draw_picture(const struct pl_frame *img, struct pl_frame *target);

// Frame generation (v1.94, framegen.h): while .on, render_picture() draws a
// blend of .prev and the picture it's given, through libplacebo's frame
// mixer, with the same upscaling and sharpening as a single frame. Each
// frame is upscaled once and kept by its signature, so the in-between costs
// a blend and the new frame after it comes from that cache.
static struct {
	bool on;
	const struct pl_frame *prev;
	uint64_t prev_sig, cur_sig;
	float t; // FG_MID for the in-between, 1 for the new frame itself
} fg_mix;
static FgMode fg_state = FG_OFF;
static double fg_display_hz;     // the screen's refresh rate (0: unknown)
static long fg_generated;        // in-between pictures shown (this STATS interval)
static double fg_gpu_ms = -1;    // the in-between's draw time, added to the new frame's
static long fg_generated_total;  // (the self-test's TEST line)

static bool render_with(const struct pl_frame *img, const struct pl_frame *target, const struct pl_render_params *p)
{
	if(!fg_mix.on || !fg_mix.prev)
		return pl_render_image(renderer, img, target, p);
	struct pl_render_params mp = *p;
	mp.frame_mixer = &pl_filter_triangle; // "linear": weights fall off with distance in frame times
	const struct pl_frame *frames[2] = { fg_mix.prev, img };
	uint64_t sigs[2] = { fg_mix.prev_sig, fg_mix.cur_sig };
	float tf[2];
	fg_timestamps(fg_mix.t, tf);
	double ts[2] = { tf[0], tf[1] }; // libplacebo 7 takes doubles
	struct pl_frame_mix mix = {
		.num_frames = 2,
		.frames = frames,
		.signatures = sigs,
		.timestamps = ts,
		.vsync_duration = 0.5f, // the screen shows two pictures per stream frame
	};
	return pl_render_image_mix(renderer, &mix, target, &mp);
}

// The screen's refresh rate, from the monitor the window is on.
static double display_refresh_hz(HWND w)
{
	if(cfg.test_display_hz > 0)
		return cfg.test_display_hz;
	HMONITOR mon = MonitorFromWindow(w, MONITOR_DEFAULTTONEAREST);
	MONITORINFOEXW mi;
	memset(&mi, 0, sizeof(mi));
	mi.cbSize = sizeof(mi);
	if(!mon || !GetMonitorInfoW(mon, (MONITORINFO *)&mi))
		return 0;
	DEVMODEW dm;
	memset(&dm, 0, sizeof(dm));
	dm.dmSize = sizeof(dm);
	if(!EnumDisplaySettingsW(mi.szDevice, ENUM_CURRENT_SETTINGS, &dm) || dm.dmDisplayFrequency <= 1)
		return 0; // 0 and 1 mean the hardware's default
	return dm.dmDisplayFrequency;
}

// prev: also draw the in-between of prev and f, as frame generation shows it.
static bool dump_frame_mix(AVFrame *prev, AVFrame *f, const char *path)
{
	pl_gpu gpu = vk->gpu;
	int w = f->width, h = f->height;
	if(cfg.test_dump_w > 0 && cfg.test_dump_h > 0)
		w = cfg.test_dump_w, h = cfg.test_dump_h;
	bool hdr_dump = cfg.test_dump_hdr > 0; // as an HDR10 swapchain gets it: 16 bits, PQ
	pl_fmt fmt = pl_find_named_fmt(gpu, hdr_dump ? "rgba16" : "rgba8");
	if(!fmt)
		return false;
	pl_tex tex = pl_tex_create(gpu, pl_tex_params(.w = w, .h = h, .format = fmt, .renderable = true, .host_readable = true));
	if(!tex)
		return false;
	struct pl_frame img, pimg;
	pl_tex dtex[4] = {0}, ptex[4] = {0};
	bool ok = false;
	bool have_prev = prev && pl_map_avframe_ex(gpu, &pimg, pl_avframe_params(.frame = prev, .tex = ptex));
	if(have_prev)
	{
		stream_colour(prev, &pimg);
		fg_mix.on = true;
		fg_mix.prev = &pimg;
		fg_mix.prev_sig = 0x7e57a;
		fg_mix.cur_sig = 0x7e57b;
		fg_mix.t = FG_MID;
	}
	if(pl_map_avframe_ex(gpu, &img, pl_avframe_params(.frame = f, .tex = dtex)))
	{
		bool stream_hdr = stream_colour(f, &img);
		hdr_render_params(stream_hdr);
		struct pl_frame target = {
			.num_planes = 1,
			.planes = {{ .texture = tex, .components = 4, .component_mapping = {0, 1, 2, 3} }},
			.repr = pl_color_repr_rgb,
			.color = pl_color_space_srgb,
		};
		if(hdr_dump)
		{
			target.color = (struct pl_color_space) { .primaries = PL_COLOR_PRIM_BT_2020, .transfer = PL_COLOR_TRC_PQ };
			target.color.hdr.max_luma = (float)cfg.test_dump_hdr;
			target.color.hdr.prim = *pl_raw_primaries_get(PL_COLOR_PRIM_BT_2020);
		}
		target.crop = (pl_rect2df){ 0, 0, (float)w, (float)h };
		if(cfg.test_dump_w > 0 && !cfg.stretch)
			pl_rect2df_aspect_copy(&target.crop, &img.crop, 0.0f); // as a stream window: Fit letterboxes
		for(int i = 0; cfg.test_cc && i < 5; i++)
		{
			Sleep(50); // the blur behind the menu fades in: draw it to the end
			draw_picture(&img, &target);
		}
		if(draw_picture(&img, &target)) // as a stream draws it
		{
			size_t px = hdr_dump ? 8 : 4;
			uint8_t *buf = malloc((size_t)w * h * px);
			if(buf && pl_tex_download(gpu, pl_tex_transfer_params(.tex = tex, .ptr = buf)))
			{
				FILE *fp = fopen(path, "wb");
				if(fp)
				{
					fprintf(fp, "P6\n%d %d\n255\n", w, h);
					for(int i = 0; i < w * h; i++)
					{
						if(hdr_dump) // 16-bit PQ codes: their top 8 bits
						{
							for(int c = 0; c < 3; c++)
								fputc(((uint16_t *)buf)[i * 4 + c] >> 8, fp);
						}
						else
							fwrite(buf + i * 4, 1, 3, fp);
					}
					fclose(fp);
					ok = true;
				}
			}
			free(buf);
		}
		pl_unmap_avframe(gpu, &img);
	}
	fg_mix.on = false;
	if(have_prev)
		pl_unmap_avframe(gpu, &pimg);
	for(int i = 0; i < 4; i++)
	{
		pl_tex_destroy(gpu, &dtex[i]);
		pl_tex_destroy(gpu, &ptex[i]);
	}
	pl_tex_destroy(gpu, &tex);
	return ok;
}

static int upscale_level;
// GPU time of the last frame's drawing (libplacebo's per-pass GPU timers).
// Measured on the GPU, so waiting for vsync isn't counted as drawing.
static uint64_t gpu_draw_ns;
static double last_gpu_ms = -1; // -1: this GPU/driver gives no timings

// Per-pass GPU time (v1.52): which libplacebo pass the drawing time goes to
// (chroma/colour conversion, FSR EASU, RCAS, dithering, a copy...), totalled
// by the pass's description and logged as the top 5 every 30 s. On a Radeon
// 820M drawing took 12-24 ms against ~3% GPU for another app (2 Dec).
#define PASS_SLOTS 24
static struct { char desc[64]; const char *ptr; uint64_t ns; uint32_t n; } pass_t[PASS_SLOTS];
static uint32_t pass_frames;

static void pass_note(const char *desc, uint64_t ns)
{
	if(!desc || !*desc)
		desc = "(unnamed)";
	// v2.16: libplacebo usually hands over the same description strings every
	// frame, so the slot last seen with this pointer is checked first (one
	// compare instead of up to 24).
	for(int i = 0; i < PASS_SLOTS && pass_t[i].desc[0]; i++)
		if(pass_t[i].ptr == desc && !strncmp(pass_t[i].desc, desc, sizeof(pass_t[i].desc) - 1))
		{
			pass_t[i].ns += ns;
			pass_t[i].n++;
			return;
		}
	for(int i = 0; i < PASS_SLOTS; i++)
	{
		if(!pass_t[i].desc[0])
			snprintf(pass_t[i].desc, sizeof(pass_t[i].desc), "%s", desc);
		if(!strncmp(pass_t[i].desc, desc, sizeof(pass_t[i].desc) - 1))
		{
			pass_t[i].ptr = desc;
			pass_t[i].ns += ns;
			pass_t[i].n++;
			return;
		}
	}
}

static void pass_log_top(void)
{
	if(!pass_frames)
		return;
	char line[512];
	int len = snprintf(line, sizeof(line), "[psrelay] GPU passes over %u frames (ms per frame):", pass_frames);
	bool used[PASS_SLOTS] = {0};
	for(int k = 0; k < 5; k++)
	{
		int best = -1;
		for(int i = 0; i < PASS_SLOTS; i++)
			if(pass_t[i].desc[0] && !used[i] && (best < 0 || pass_t[i].ns > pass_t[best].ns))
				best = i;
		if(best < 0 || !pass_t[best].ns)
			break;
		used[best] = true;
		if(len > 0 && len < (int)sizeof(line))
			len += snprintf(line + len, sizeof(line) - len, " %s %.2f (x%.1f);", pass_t[best].desc,
					pass_t[best].ns / 1e6 / pass_frames, (double)pass_t[best].n / pass_frames);
	}
	fprintf(stderr, "%s\n", line);
	memset(pass_t, 0, sizeof(pass_t));
	pass_frames = 0;
}

static void render_info_cb(void *priv, const struct pl_render_info *info)
{
	(void)priv;
	if(info && info->pass)
	{
		gpu_draw_ns += info->pass->last;
		pass_note(info->pass->shader ? info->pass->shader->description : NULL, info->pass->last);
	}
}

// FSR 1.0's sharpening pass (RCAS), for libplacebo as an mpv-style user
// shader. Ported line for line from AMD FidelityFX FSR 1 (ffx_fsr1.h,
// FsrRcasF, 32-bit path, with FSR_RCAS_DENOISE so compression noise isn't
// sharpened). Copyright (c) 2021 Advanced Micro Devices, Inc., MIT licence
// (engine/LICENSE-FidelityFX-FSR.txt, shipped next to the engine). It runs on the final output picture
// (display-encoded, after any scaling), so it also works when the stream is
// shown 1:1, where FSR's upscaling half (EASU) would have nothing to do.
static const char rcas_head[] =
	"//!HOOK OUTPUT\n"
	"//!BIND HOOKED\n"
	"//!DESC FSR 1.0 RCAS\n";
static const char rcas_body[] =
	"#define FSR_RCAS_LIMIT (0.25 - (1.0 / 16.0))\n"
	"vec4 hook() {\n"
	"  vec3 b = HOOKED_texOff(vec2( 0.0, -1.0)).rgb;\n"
	"  vec3 d = HOOKED_texOff(vec2(-1.0,  0.0)).rgb;\n"
	"  vec4 ee = HOOKED_texOff(vec2( 0.0,  0.0));\n"
	"  vec3 e = ee.rgb;\n"
	"  vec3 f = HOOKED_texOff(vec2( 1.0,  0.0)).rgb;\n"
	"  vec3 h = HOOKED_texOff(vec2( 0.0,  1.0)).rgb;\n"
	"  float bL = b.b * 0.5 + (b.r * 0.5 + b.g);\n"
	"  float dL = d.b * 0.5 + (d.r * 0.5 + d.g);\n"
	"  float eL = e.b * 0.5 + (e.r * 0.5 + e.g);\n"
	"  float fL = f.b * 0.5 + (f.r * 0.5 + f.g);\n"
	"  float hL = h.b * 0.5 + (h.r * 0.5 + h.g);\n"
	"  float nz = 0.25 * bL + 0.25 * dL + 0.25 * fL + 0.25 * hL - eL;\n"
	"  float range = max(max(max(bL, dL), max(eL, fL)), hL) - min(min(min(bL, dL), min(eL, fL)), hL);\n"
	"  nz = clamp(abs(nz) / max(range, 1e-5), 0.0, 1.0);\n"
	"  nz = -0.5 * nz + 1.0;\n"
	"  vec3 mn4 = min(min(min(b, d), f), h);\n"
	"  vec3 mx4 = max(max(max(b, d), f), h);\n"
	"  vec2 peakC = vec2(1.0, -4.0);\n"
	"  vec3 hitMin = min(mn4, e) / max(4.0 * mx4, vec3(1e-5));\n"
	"  vec3 hitMax = (peakC.x - max(mx4, e)) / min(4.0 * mn4 + peakC.y, vec3(-1e-5));\n"
	"  vec3 lobeRGB = max(-hitMin, hitMax);\n"
	"  float lobe = max(-FSR_RCAS_LIMIT, min(max(max(lobeRGB.r, lobeRGB.g), lobeRGB.b), 0.0)) * SHARPNESS;\n"
	"#if DENOISE\n"
	"  lobe *= nz;\n"
	"#endif\n"
	"  float rcpL = 1.0 / (4.0 * lobe + 1.0);\n"
	"  vec3 c = (lobe * b + lobe * d + lobe * h + lobe * f + e) * rcpL;\n"
	"  return vec4(c, ee.a);\n"
	"}\n";
static const char rcas_end[] = "  return vec4(c, ee.a);\n}\n"; // how rcas_body ends
// PSRelay's Clarity (v2.55). Not part of FSR, so AMD's text above stays as it is.
// Three passes at a quarter of the width and height: measure 8x8 blocks, then fit
// a smooth, edge-keeping base (a guided filter; x and y), mark plain places next
// to strong edges (z), where compression leaves specks, and tell how much there
// is to lift (w: next to nothing in sky or mist). Then one at full size smooths
// the specks before RCAS can sharpen them.
static const char clarity_passes[] =
	"//!HOOK OUTPUT\n"
	"//!BIND HOOKED\n"
	"//!SAVE CSTAT\n"
	"//!WIDTH HOOKED.w 4 /\n"
	"//!HEIGHT HOOKED.h 4 /\n"
	"//!COMPONENTS 2\n"
	"//!DESC Clarity measure\n"
	"vec4 hook() {\n"
	"  float s = 0.0, q = 0.0;\n"
	"  for (int j = 0; j < 4; j++) for (int i = 0; i < 4; i++) {\n"
	"    float v = dot(HOOKED_texOff(vec2(float(i), float(j)) * 2.0 - 3.0).rgb, vec3(0.2126, 0.7152, 0.0722));\n"
	"    s += v; q += v * v;\n"
	"  }\n"
	"  s /= 16.0;\n"
	"  return vec4(s, sqrt(max(q / 16.0 - s * s, 0.0)), 0.0, 0.0);\n"
	"}\n"
	"//!HOOK OUTPUT\n"
	"//!BIND CSTAT\n"
	"//!SAVE CFIT\n"
	"//!WIDTH CSTAT.w\n"
	"//!HEIGHT CSTAT.h\n"
	"//!COMPONENTS 4\n"
	"//!DESC Clarity fit\n"
	"vec4 hook() {\n"
	"  float s = 0.0, q = 0.0, act = 1.0, mx = 0.0;\n"
	"  for (int j = -2; j <= 2; j++) for (int i = -2; i <= 2; i++) {\n"
	"    vec2 t = CSTAT_texOff(vec2(float(i), float(j)) * 2.0).xy;\n"
	"    s += t.x; q += t.x * t.x + t.y * t.y; mx = max(mx, t.y);\n"
	"  }\n"
	"  for (int j = -1; j <= 1; j++) for (int i = -1; i <= 1; i++)\n"
	"    act = min(act, CSTAT_texOff(vec2(float(i), float(j))).y);\n"
	"  s /= 25.0;\n"
	"  float lo = 0.09 * mx + 0.004 * clamp(2.0 * s - 0.5, 0.0, 1.0);\n"
	"  float v = max(q / 25.0 - s * s, 0.0), a = v / (v + 0.01);\n"
	"  return vec4(a, s - a * s, 1.0 - clamp((act - lo) / (lo + 1e-4), 0.0, 1.0), v / (v + 0.001));\n"
	"}\n"
	"//!HOOK OUTPUT\n"
	"//!BIND CFIT\n"
	"//!SAVE CBASE\n"
	"//!WIDTH CFIT.w\n"
	"//!HEIGHT CFIT.h\n"
	"//!COMPONENTS 4\n"
	"//!DESC Clarity smooth\n"
	"vec4 hook() {\n"
	"  vec4 s = vec4(0.0);\n"
	"  for (int j = -2; j <= 2; j++) for (int i = -2; i <= 2; i++)\n"
	"    s += CFIT_texOff(vec2(float(i), float(j)) * 2.0);\n"
	"  float m = 0.0;\n"
	"  for (int j = -1; j <= 1; j++) for (int i = -1; i <= 1; i++)\n"
	"    m += CFIT_texOff(vec2(float(i), float(j))).z;\n"
	"  return vec4(s.xy / 25.0, m / 9.0, s.w / 25.0);\n"
	"}\n"
	"//!HOOK OUTPUT\n"
	"//!BIND HOOKED\n"
	"//!BIND CBASE\n"
	"//!DESC Clarity clean\n"
	"vec4 hook() {\n"
	"  vec4 e = HOOKED_texOff(vec2(0.0));\n"
	"  float m = CBASE_tex(CBASE_pos).z;\n"
	"  if (m < 0.01) return e;\n"
	"  vec3 s = e.rgb; float w = 1.0;\n"
	"  for (int i = 0; i < 8; i++) {\n"
	"    float a = float(i) * 0.785398, r = (i & 1) == 0 ? 1.5 : 3.2;\n"
	"    vec3 c = HOOKED_texOff(vec2(cos(a), sin(a)) * r).rgb, d = c - e.rgb;\n"
	"    float k = exp(-r * r / 13.5 - dot(d, d) / 0.003);\n"
	"    s += c * k; w += k;\n"
	"  }\n"
	"  return vec4(mix(e.rgb, s / w, m), e.a);\n"
	"}\n";
// Then, just before RCAS's return: soft texture (far trees, ground, rock) is
// lifted against a ring of 8 pixels about 3 away, not at strong outlines, and the
// step from the base is up to doubled (local contrast). Both fade out near black
// and near white, so it can't hide what's in the shadows or burn out bright spots.
// Brightness only. SDR output only: HDR10 packs the same edge into a much smaller
// step, so bright rims would show.
static const char clarity_head[] =
	"//!BIND CBASE\n"
	"// a step up or down that only ever goes part of the way to white or black\n"
	"float limited(float d, float down, float up) {\n"
	"  float room = max(d < 0.0 ? down : up, 0.0);\n"
	"  room *= min(room * 6.0, 1.0);\n"
	"  return d * room / max(room + abs(d), 1e-5);\n"
	"}\n";
static const char clarity_glsl[] =
	"  const vec3 lum = vec3(0.2126, 0.7152, 0.0722);\n"
	"  vec4 base = CBASE_tex(CBASE_pos);\n"
	"  vec4 r1 = vec4(dot(HOOKED_texOff(vec2(3.0, 0.0)).rgb, lum), dot(HOOKED_texOff(vec2(-3.0, 0.0)).rgb, lum),\n"
	"                 dot(HOOKED_texOff(vec2(0.0, 3.0)).rgb, lum), dot(HOOKED_texOff(vec2(0.0, -3.0)).rgb, lum));\n"
	"  vec4 r2 = vec4(dot(HOOKED_texOff(vec2(2.0, 2.0)).rgb, lum), dot(HOOKED_texOff(vec2(-2.0, 2.0)).rgb, lum),\n"
	"                 dot(HOOKED_texOff(vec2(2.0, -2.0)).rgb, lum), dot(HOOKED_texOff(vec2(-2.0, -2.0)).rgb, lum));\n"
	"  float y = dot(e, lum);\n"
	"  vec4 lo4 = min(r1, r2), hi4 = max(r1, r2);\n"
	"  float lo = min(y, min(min(lo4.x, lo4.y), min(lo4.z, lo4.w)));\n"
	"  float hi = max(y, max(max(hi4.x, hi4.y), max(hi4.z, hi4.w)));\n"
	"  float diff = y - dot(r1 + r2, vec4(0.125));\n"
	"  diff = (1.0 - base.z) * 1.2 * sign(diff) * max(abs(diff) - 0.004, 0.0) * clamp(1.0 - (hi - lo) / 0.35, 0.0, 1.0);\n"
	"  c += limited(diff, dot(c, lum), 1.0 - max(max(c.r, c.g), c.b));\n"
	"  float cy = dot(c, lum);\n"
	"  float by = base.x * cy + base.y;\n"
	"  float g = base.w * clamp(4.0 * by, 0.3, 1.0) * (cy - by);\n"
	"  c *= 1.0 + limited(g, cy, cy * (1.0 / max(max(max(c.r, c.g), c.b), 0.001) - 1.0)) / max(cy, 0.001);\n"
	"  c = clamp(c, 0.0, 1.0);\n";
static const struct pl_hook *rcas_hook;

// FSR 1.0's upscaling pass (EASU), ported line for line from AMD FidelityFX
// FSR 1 (ffx_fsr1.h: FsrEasuF, FsrEasuSetF, FsrEasuTapF, 32-bit path), same
// licence as RCAS above. Edge-aware: it finds the direction of edges in a
// 12-pixel neighbourhood and resamples along them, so lines stay clean when
// the picture is enlarged. It only runs when the picture is drawn larger than
// it arrives (a stream smaller than the window, or Picture fit: Stretch);
// RCAS then sharpens the result.
static const char easu_glsl[] =
	"//!HOOK MAIN\n"
	"//!BIND HOOKED\n"
	"//!DESC FSR 1.0 EASU\n"
	"//!WIDTH OUTPUT.w\n"
	"//!HEIGHT OUTPUT.h\n"
	"//!WHEN OUTPUT.w MAIN.w > OUTPUT.h MAIN.h > +\n"
	"//!COMPONENTS 4\n"
	"vec3 easu_t(vec2 fp, vec2 off) { return HOOKED_tex((fp + off + vec2(0.5)) * HOOKED_pt).rgb; }\n"
	"float easu_l(vec3 c) { return c.b * 0.5 + (c.r * 0.5 + c.g); }\n"
	"void easu_tap(inout vec3 aC, inout float aW, vec2 off, vec2 dir, vec2 len, float lob, float clp, vec3 c) {\n"
	"  vec2 v;\n"
	"  v.x = (off.x * ( dir.x)) + (off.y * dir.y);\n"
	"  v.y = (off.x * (-dir.y)) + (off.y * dir.x);\n"
	"  v *= len;\n"
	"  float d2 = min(v.x * v.x + v.y * v.y, clp);\n"
	"  float wB = (2.0 / 5.0) * d2 - 1.0;\n"
	"  float wA = lob * d2 - 1.0;\n"
	"  wB *= wB;\n"
	"  wA *= wA;\n"
	"  wB = (25.0 / 16.0) * wB - (25.0 / 16.0 - 1.0);\n"
	"  float w = wB * wA;\n"
	"  aC += c * w;\n"
	"  aW += w;\n"
	"}\n"
	"void easu_set(inout vec2 dir, inout float len, float w, float lA, float lB, float lC, float lD, float lE) {\n"
	"  float dc = lD - lC;\n"
	"  float cb = lC - lB;\n"
	"  float lenX = max(abs(dc), abs(cb));\n"
	"  float dirX = lD - lB;\n"
	"  dir.x += dirX * w;\n"
	"  lenX = clamp(abs(dirX) / max(lenX, 1e-6), 0.0, 1.0);\n"
	"  lenX *= lenX;\n"
	"  len += lenX * w;\n"
	"  float ec = lE - lC;\n"
	"  float ca = lC - lA;\n"
	"  float lenY = max(abs(ec), abs(ca));\n"
	"  float dirY = lE - lA;\n"
	"  dir.y += dirY * w;\n"
	"  lenY = clamp(abs(dirY) / max(lenY, 1e-6), 0.0, 1.0);\n"
	"  lenY *= lenY;\n"
	"  len += lenY * w;\n"
	"}\n"
	"vec4 hook() {\n"
	"  vec2 pp = HOOKED_pos * HOOKED_size - vec2(0.5);\n"
	"  vec2 fp = floor(pp);\n"
	"  pp -= fp;\n"
	"  vec3 b = easu_t(fp, vec2( 0.0, -1.0)), c = easu_t(fp, vec2( 1.0, -1.0));\n"
	"  vec3 e = easu_t(fp, vec2(-1.0,  0.0)), f = easu_t(fp, vec2( 0.0,  0.0));\n"
	"  vec3 g = easu_t(fp, vec2( 1.0,  0.0)), h = easu_t(fp, vec2( 2.0,  0.0));\n"
	"  vec3 i = easu_t(fp, vec2(-1.0,  1.0)), j = easu_t(fp, vec2( 0.0,  1.0));\n"
	"  vec3 k = easu_t(fp, vec2( 1.0,  1.0)), l = easu_t(fp, vec2( 2.0,  1.0));\n"
	"  vec3 n = easu_t(fp, vec2( 0.0,  2.0)), o = easu_t(fp, vec2( 1.0,  2.0));\n"
	"  float bL = easu_l(b), cL = easu_l(c), eL = easu_l(e), fL = easu_l(f), gL = easu_l(g), hL = easu_l(h);\n"
	"  float iL = easu_l(i), jL = easu_l(j), kL = easu_l(k), lL = easu_l(l), nL = easu_l(n), oL = easu_l(o);\n"
	"  vec2 dir = vec2(0.0);\n"
	"  float len = 0.0;\n"
	"  easu_set(dir, len, (1.0 - pp.x) * (1.0 - pp.y), bL, eL, fL, gL, jL);\n"
	"  easu_set(dir, len, pp.x * (1.0 - pp.y), cL, fL, gL, hL, kL);\n"
	"  easu_set(dir, len, (1.0 - pp.x) * pp.y, fL, iL, jL, kL, nL);\n"
	"  easu_set(dir, len, pp.x * pp.y, gL, jL, kL, lL, oL);\n"
	"  vec2 dir2 = dir * dir;\n"
	"  float dirR = dir2.x + dir2.y;\n"
	"  bool zro = dirR < (1.0 / 32768.0);\n"
	"  dirR = inversesqrt(max(dirR, 1e-30));\n"
	"  dirR = zro ? 1.0 : dirR;\n"
	"  dir.x = zro ? 1.0 : dir.x;\n"
	"  dir *= vec2(dirR);\n"
	"  len = len * 0.5;\n"
	"  len *= len;\n"
	"  float stretch = (dir.x * dir.x + dir.y * dir.y) / max(max(abs(dir.x), abs(dir.y)), 1e-6);\n"
	"  vec2 len2 = vec2(1.0 + (stretch - 1.0) * len, 1.0 - 0.5 * len);\n"
	"  float lob = 0.5 + ((1.0 / 4.0 - 0.04) - 0.5) * len;\n"
	"  float clp = 1.0 / lob;\n"
	"  vec3 min4 = min(min(f, g), min(j, k));\n"
	"  vec3 max4 = max(max(f, g), max(j, k));\n"
	"  vec3 aC = vec3(0.0);\n"
	"  float aW = 0.0;\n"
	"  easu_tap(aC, aW, vec2( 0.0, -1.0) - pp, dir, len2, lob, clp, b);\n"
	"  easu_tap(aC, aW, vec2( 1.0, -1.0) - pp, dir, len2, lob, clp, c);\n"
	"  easu_tap(aC, aW, vec2(-1.0,  1.0) - pp, dir, len2, lob, clp, i);\n"
	"  easu_tap(aC, aW, vec2( 0.0,  1.0) - pp, dir, len2, lob, clp, j);\n"
	"  easu_tap(aC, aW, vec2( 0.0,  0.0) - pp, dir, len2, lob, clp, f);\n"
	"  easu_tap(aC, aW, vec2(-1.0,  0.0) - pp, dir, len2, lob, clp, e);\n"
	"  easu_tap(aC, aW, vec2( 1.0,  1.0) - pp, dir, len2, lob, clp, k);\n"
	"  easu_tap(aC, aW, vec2( 2.0,  1.0) - pp, dir, len2, lob, clp, l);\n"
	"  easu_tap(aC, aW, vec2( 2.0,  0.0) - pp, dir, len2, lob, clp, h);\n"
	"  easu_tap(aC, aW, vec2( 1.0,  0.0) - pp, dir, len2, lob, clp, g);\n"
	"  easu_tap(aC, aW, vec2( 1.0,  2.0) - pp, dir, len2, lob, clp, o);\n"
	"  easu_tap(aC, aW, vec2( 0.0,  2.0) - pp, dir, len2, lob, clp, n);\n"
	"  vec3 pix = min(max4, max(min4, aC / aW));\n"
	"  return vec4(pix, HOOKED_tex(HOOKED_pos).a);\n"
	"}\n";
static const struct pl_hook *easu_hook;
static const struct pl_hook *fsr_hooks[2];

static const char *upscale_name(int level)
{
	return level == 3 ? (rcas_hook ? "FSR 1.0 (RCAS sharpening)" : "sharp (FSR unavailable)") : level == 2 ? "enhanced" : level == 1 ? "sharp" : "off";
}

static void set_upscale(int level)
{
	upscale_level = level;
	if(level == 0)
		render_params = pl_render_fast_params;
	else if(level == 2)
	{
		render_params = pl_render_high_quality_params; // EWA Lanczos sharp + debanding
		render_params.peak_detect_params = NULL;        // SDR stream: no HDR analysis needed
	}
	else
	{
		render_params = pl_render_default_params;
		render_params.upscaler = &pl_filter_ewa_lanczossharp;
		render_params.peak_detect_params = NULL;
		// v2.20: debanding in Sharp and FSR too (only Enhanced had it): dark
		// gradients in the PS5's stream came out blotchy (18 Dec side-by-side).
		// No grain: RCAS would sharpen it into visible noise; the output is
		// dithered anyway.
		static struct pl_deband_params deband;
		deband = pl_deband_default_params;
		deband.grain = 0.0f;
		render_params.deband_params = &deband;
	}
	if(level == 3)
	{
		if(!rcas_hook)
		{
			// AMD's sharpness in stops -> the linear factor (FsrRcasCon).
			static char src[sizeof(rcas_head) + sizeof(rcas_body) + sizeof(clarity_passes) + sizeof(clarity_head) + sizeof(clarity_glsl) + 256];
			int body = (int)(sizeof(rcas_body) - sizeof(rcas_end));
			bool clarity = cfg.clarity && !hdr_plan.hdr;
			int n = snprintf(src, sizeof(src), "%s%s%s#define SHARPNESS %.6f\n#define DENOISE %d\n%.*s%s%s",
					clarity ? clarity_passes : "", rcas_head, clarity ? clarity_head : "",
					exp2(-(double)cfg.fsr_sharpness), cfg.fsr_denoise ? 1 : 0,
					body, rcas_body, clarity ? clarity_glsl : "", rcas_end);
			if(n > 0 && (size_t)n < sizeof(src))
				rcas_hook = pl_mpv_user_shader_parse(vk->gpu, src, (size_t)n);
			if(rcas_hook)
				fprintf(stderr, "[psrelay] FSR sharpening: %.2f stops (SHARPNESS %.3f), noise filter %s, Clarity %s\n", cfg.fsr_sharpness,
						exp2(-(double)cfg.fsr_sharpness), cfg.fsr_denoise ? "on" : "off", clarity ? "on" : "off");
			if(!rcas_hook)
				fprintf(stderr, "[psrelay] FSR sharpening couldn't be set up: using Sharp\n");
		}
		if(!easu_hook)
		{
			easu_hook = pl_mpv_user_shader_parse(vk->gpu, easu_glsl, strlen(easu_glsl));
			fprintf(stderr, "[psrelay] FSR upscaling (EASU): %s\n", easu_hook ? "ready (used when the picture is enlarged)" : "couldn't be set up, using Sharp's scaler");
		}
		int nh = 0;
		if(easu_hook)
			fsr_hooks[nh++] = easu_hook;
		if(rcas_hook)
			fsr_hooks[nh++] = rcas_hook;
		if(nh)
		{
			render_params.hooks = fsr_hooks;
			render_params.num_hooks = nh;
		}
	}
	// The colour planes come at half size (4:2:0). Without plane_upscaler
	// libplacebo enlarges them with the main upscaler: EWA Lanczos sharp cost
	// 5.2 ms of 8.4 ms a frame on a Radeon 820M (3 Dec), the most of any pass.
	// Spline36 (separable) looked the same in the preview (v1.54, the user's
	// choice over bilinear, which softened fine colour detail).
	if(cfg.chroma_scaler == -1 && level != 0)
		render_params.plane_upscaler = &pl_filter_spline36;
	else if(cfg.chroma_scaler == 0)
		render_params.plane_upscaler = &pl_filter_bilinear;
	else if(cfg.chroma_scaler == 1)
		render_params.plane_upscaler = &pl_filter_ewa_lanczossharp;
	else if(cfg.chroma_scaler == 2)
		render_params.plane_upscaler = &pl_filter_spline36;
	// Vivid colour: a touch more saturation and contrast (Accurate: as sent).
	static struct pl_color_adjustment vivid;
	if(cfg.vivid)
	{
		vivid = pl_color_adjustment_neutral;
		vivid.saturation = 1.15f;
		vivid.contrast = 1.06f;
		render_params.color_adjustment = &vivid;
	}
	render_params.info_callback = render_info_cb;
}

// Returns false if the frame couldn't be shown (it's skipped, never drawn black).
static bool no_image; // set by present_ex(): the swapchain gave no image to draw into

// "Upscale to" 2K/4K (v1.46): the PS5 still sends 1080p and
// FSR (EASU + RCAS) upscales it here. Since v1.51 it upscales to the window,
// never past it: on a 2K/4K screen that's 2K/4K; on a smaller one, building
// a bigger picture and shrinking it back cost far more than it showed.

// v1.62: is the picture drawn larger than it arrives (FSR EASU has work to
// do)? Half a pixel of rounding either way counts as 1:1.
static bool fsr_enlarges(int src_w, int src_h, int dst_w, int dst_h)
{
	return src_w > 0 && src_h > 0 && (dst_w > src_w || dst_h > src_h);
}

// v1.84: Picture fit draws the picture 1:1, centred with black around it,
// when the window is only a little larger than the picture (less than
// FIT_ONE_TO_ONE_BELOW times in both directions). Enlarging 1080p by 7-25%
// has to resample every pixel, which softens the picture more than the few
// extra pixels add, and costs GPU time: 7 Dec, 1080p enlarged 1.11x on a
// 1920x1200 Radeon 820M laptop took present time from 8 to 18 ms and looked
// softer than other apps. A 2K or 4K screen (1.33x, 2x) is still upscaled.
#define FIT_ONE_TO_ONE_BELOW 1.25
static bool fit_one_to_one(int src_w, int src_h, int dst_w, int dst_h)
{
	if(src_w <= 0 || src_h <= 0 || dst_w < src_w || dst_h < src_h)
		return false; // nothing yet, or the window is smaller: fitted (shrunk)
	if(dst_w == src_w && dst_h == src_h)
		return false; // already 1:1
	return (double)dst_w / src_w < FIT_ONE_TO_ONE_BELOW && (double)dst_h / src_h < FIT_ONE_TO_ONE_BELOW;
}

static bool render_picture(const struct pl_frame *img, struct pl_frame *target)
{
	int win_h_px = (int)fabsf(pl_rect_h(target->crop));
	// v1.51: the picture is never built taller than the window. On a smaller
	// screen (1920x1200) 2K was drawn and shrunk back down: no visible gain,
	// and 24 ms a frame on a Radeon 820M (2 Dec), so it stuttered until the
	// step-down. FSR upscales the 1080p stream straight to the window, the
	// most this screen can show; on a 2K/4K screen that is 2K/4K.
	static int up_logged_h = -1;
	if(cfg.upscale_to > win_h_px + 8 && win_h_px > 0 && up_logged_h != win_h_px)
	{
		fprintf(stderr, "[psrelay] 2K is larger than this window (%d px tall): upscaling to the window instead\n", win_h_px);
		up_logged_h = win_h_px;
	}
	// v1.62: FSR's upscaling half (EASU) only when the picture is really drawn
	// larger than it arrives (its shader condition says the same; this makes
	// it certain, and logs the sizes once). At 1:1 EASU would only blur.
	// (4 Dec: the soft picture was Picture fit: Stretch on a 1920x1200 screen,
	// 1080p drawn 11% taller; the user went back to Fit.) RCAS stays.
	if(upscale_level == 3 && render_params.num_hooks == 2 && render_params.hooks == fsr_hooks)
	{
		int src_w = (int)lroundf(fabsf(pl_rect_w(img->crop))), src_h = (int)lroundf(fabsf(pl_rect_h(img->crop)));
		int dst_w = (int)lroundf(fabsf(pl_rect_w(target->crop))), dst_h = (int)lroundf(fabsf(pl_rect_h(target->crop)));
		bool enlarged = fsr_enlarges(src_w, src_h, dst_w, dst_h);
		static int logged_src_w, logged_src_h, logged_dst_w, logged_dst_h;
		if(src_w != logged_src_w || src_h != logged_src_h || dst_w != logged_dst_w || dst_h != logged_dst_h)
		{
			fprintf(stderr, "[psrelay] picture %dx%d drawn at %dx%d: FSR upscaling (EASU) %s, sharpening (RCAS) on\n",
					src_w, src_h, dst_w, dst_h, enlarged ? "on" : "off (shown 1:1)");
			logged_src_w = src_w; logged_src_h = src_h; logged_dst_w = dst_w; logged_dst_h = dst_h;
		}
		if(!enlarged)
		{
			struct pl_render_params p = render_params;
			p.hooks = &fsr_hooks[1]; // RCAS only
			p.num_hooks = 1;
			return render_with(img, target, &p);
		}
		// Stretch (16:9 on a 16:10 screen: the same width, 11% taller) is
		// enlarged in one direction only, by a little. EASU is made for even
		// enlargements and resamples both directions; a separable filter leaves
		// the width 1:1 untouched. Measured in CI (4 Dec, coloured HUD text and
		// red/blue text, scripts/engine_upscale_preview.py --stretch), detail
		// kept down the picture against the 1:1 picture / ringing: EASU 105/104%
		// / 4.7-6.8%, Lanczos 115/119% / 7.3-11.6%, Spline36 113/116% /
		// 6.4-10.6%, EWA Lanczos 116/118% / 8.4-11.8%. Lanczos (v1.62 default):
		// the most detail for about the same ringing.
		if(cfg.stretch && cfg.stretch_scaler > 0)
		{
			struct pl_render_params p = render_params;
			p.hooks = &fsr_hooks[1]; // RCAS only
			p.num_hooks = 1;
			p.upscaler = cfg.stretch_scaler == 1 ? &pl_filter_lanczos : cfg.stretch_scaler == 2 ? &pl_filter_ewa_lanczossharp : &pl_filter_spline36;
			return render_with(img, target, &p);
		}
	}
	return render_with(img, target, &render_params);
}

// ---------------------------------------------------------------------------
// Control Center (v1.35): PSRelay's in-stream menu, drawn by the engine into
// the stream window itself, over the lower part of the game. Hold Options
// (Start / Menu on other controllers; Esc or F1 on a keyboard) to open it; Circle, Options, Esc or a click outside it
// close it. The layout, focus and values live in cc_layout.h; this part
// draws the display list into a texture (rounded shapes here, text and icons
// with Windows' fonts), blends it over the picture with libplacebo, and
// handles the controller, keyboard and mouse. Settings that only PSRelay can
// apply (Wi-Fi mode, full screen, next-reconnect bitrate and picture) and
// Reconnect / End stream go to PSRelay as "CCSET ..." / "CCACT ..." lines;
// the rest (volume, FSR sharpness, stats, recovery) also apply here at once.
// ---------------------------------------------------------------------------
static CcState cc;
static CcList cc_list;
static SRWLOCK cc_lock = SRWLOCK_INIT;
static atomic_bool cc_visible;   // on screen (open, or sliding away)
static atomic_bool cc_closing;
static atomic_bool cc_dirty;
static atomic_int audio_gain_pct = 100;
static double cc_anim_t0;
static bool cc_end_was_armed;  // for the engine log: asked / cancelled, once each
static double cc_timer_end;    // when the sleep timer ends the stream (now_ms, 0: off)
static double cc_armed_ms;     // when End stream asked: its graph draws itself once
static atomic_llong hud_volume_ms; // when the volume last changed with the menu closed
static atomic_bool sound_next; // Sound was pressed: play on the next output (input thread)
static double cc_sharp_ms;     // when Sharpness was last changed (cc_blurs)
static bool cc_animate = true; // Windows "Show animations" (read when the menu opens)
static int cc_w = 1920, cc_h = 1200;
static pl_tex cc_tex;
static uint8_t *cc_px;
static int cc_pw, cc_ph;
static double now_ms(void);

static void mic_request_toggle(void);
static atomic_bool session_live;

static void cc_widen(wchar_t *dst, size_t n, const char *utf8)
{
	if(!MultiByteToWideChar(CP_UTF8, 0, utf8, -1, dst, (int)n))
		dst[0] = 0;
	dst[n - 1] = 0;
}

// A time of day the way Windows' own clock shows it: "23:30" or "11:30 PM".
static void cc_clock(wchar_t *out, int hour, int minute)
{
	static int h24 = -1;
	if(h24 < 0)
	{
		wchar_t f[80];
		h24 = !GetLocaleInfoEx(LOCALE_NAME_USER_DEFAULT, LOCALE_SSHORTTIME, f, 80) || wcschr(f, L'H') ? 1 : 0;
	}
	if(h24)
		swprintf(out, 12, L"%02d:%02d", hour, minute);
	else
		swprintf(out, 12, L"%d:%02d %ls", (hour + 11) % 12 + 1, minute, hour < 12 ? L"AM" : L"PM");
}

// With cc_lock held: the sleep timer runs out in `s` seconds (0: it's off).
static void cc_timer_set(double s)
{
	cc_timer_end = s > 0 ? now_ms() + s * 1000.0 : 0;
	cc.timer_at[0] = 0;
	if(s <= 0)
	{
		cc.timer = 0;
		return;
	}
	time_t t = time(NULL) + (time_t)s;
	struct tm *at = localtime(&t);
	if(at)
		cc_clock(cc.timer_at, at->tm_hour, at->tm_min);
}

// The words for an output: "Speakers (Realtek(R) Audio)" is "Speakers".
static void cc_output_name(const char *name)
{
	char b[24];
	snprintf(b, sizeof(b), "%s", !name || !name[0] ? "" : ds_is_haptics_device(name) ? "Controller" : name);
	char *cut = strstr(b, " (");
	if(cut)
		*cut = 0;
	cc_widen(cc.output, 24, b);
}

// Once, before the stream starts (main thread).
static void cc_init(void)
{
	memset(&cc, 0, sizeof(cc));
	cc.focus = CC_RESUME;
	cc.fps_target = cfg.fps > 0 ? cfg.fps : 60;
	cc.volume = cfg.cc_volume;
	cc.fsr_on = cfg.upscale == 3;
	cc.fsr = 1;
	for(int i = 0; i < 6; i++)
		if(fabsf(cc_fsr_stops[i] - cfg.fsr_sharpness) < 0.01f)
			cc.fsr = i;
	cc.bitrate = cfg.bitrate_kbps / 1000;
	// The picture shown: "Upscale to" when set (1080p from the PS5, built at 2K/4K here).
	int pic_h = cfg.upscale_to > cfg.height ? cfg.upscale_to : cfg.height;
	cc.picture = (pic_h >= 1440 ? 4 : pic_h >= 1080 ? 2 : 0) + (cfg.fps >= 60 ? 1 : 0);
	cc.stats = cfg.overlay;
	cc.wifi = cfg.cc_wifi;
	cc.recovery = cfg.recovery;
	cc.fullscreen = cfg.cc_fullscreen;
	cc.mic = cfg.mic ? 0 : 3;
	cc.pad_level = -1;
	cc_set_slots(&cc, cfg.cc_buttons);
	cc_output_name(cfg.sound_output);
	cc.timer = cfg.cc_timer;
	cc_timer_set(cfg.cc_timer ? cfg.cc_timer_left_s : 0);
	cc_widen(cc.console, 64, cfg.cc_console[0] ? cfg.cc_console : "PS5");
	cc_widen(cc.route, 96, cfg.cc_route);
	cc_widen(cc.band, 16, cfg.cc_band);
	audio_gain_pct = cc.volume;
}

// Call with cc_lock held: lay out again for the current window size.
static void cc_relayout(void)
{
	SYSTEMTIME t;
	GetLocalTime(&t);
	cc_clock(cc.clock, t.wHour, t.wMinute);
	cc_build(&cc, cc_w, cc_h, &cc_list);
	cc_dirty = true;
	if(frame_event)
		SetEvent(frame_event);
}

static void cc_set_open(bool open)
{
	AcquireSRWLockExclusive(&cc_lock);
	bool was = cc_visible && !cc_closing;
	if(open && !was)
	{
		cc_open(&cc);
		cc.mouse = atomic_exchange(&cc_by_mouse, false);
		cc_end_was_armed = false;
		BOOL anim = TRUE;
		cc_animate = !SystemParametersInfoW(SPI_GETCLIENTAREAANIMATION, 0, &anim, 0) || anim;
		cc_closing = false;
		cc_visible = true;
		nav_mode = true; // the game gets an idle pad
		cc_anim_t0 = now_ms();
		cc_relayout();
	}
	else if(!open && was)
	{
		cc.adjusting = false;
		cc.end_armed = false;
		cc_end_was_armed = false;
		cc_closing = true;
		cc_anim_t0 = now_ms();
		cc_dirty = true;
	}
	ReleaseSRWLockExclusive(&cc_lock);
	if(open != was)
	{
		say("CC %d", open ? 1 : 0);
		fprintf(stderr, "[psrelay] Control Center %s\n", open ? "opened" : "closed");
		if(hwnd)
			PostMessageW(hwnd, WM_APP + 5, open, 0); // pointer and focus (window thread)
	}
}

static bool cc_is_open(void)
{
	return cc_visible && !cc_closing;
}

static bool cc_blurs(void)
{
	AcquireSRWLockShared(&cc_lock);
	bool fsr_on = cc.fsr_on, changing = cc.adjusting && cc.focus == CC_FSR;
	ReleaseSRWLockShared(&cc_lock);
	return cc_blur_wanted(cc_is_open(), fsr_on, changing, now_ms() - cc_sharp_ms);
}

// v2.51: the menu's first drawing builds its fonts, textures and shaders, which
// froze the game for 25 to 524 ms (logs, December). It's done before the
// stream is shown instead (cc_get_ready). 1: half blurred, as it fades; 2: open.
static int cc_warm;

static bool draw_picture(const struct pl_frame *img, struct pl_frame *target)
{
	static bool failed;
	static float amount; // how blurred: fades in and out as the menu slides (200 ms)
	static double last;
	double now = now_ms(), step = cc_animate ? fmin(now - last, 50) / 200 : 1;
	bool on = cc_blurs();
	last = now;
	amount = cc_warm ? cc_warm / 2.0f : !cc_visible ? 0 : (float)(on ? fmin(amount + step, 1) : fmax(amount - step, 0));
	if(!cc_warm && amount != (on ? 1 : 0))
	{
		cc_dirty = true; // on a frozen picture too: draw the rest of the fade
		if(frame_event)
			SetEvent(frame_event);
	}
	if(cc_is_open() && cc.game_clear != (failed || !on))
	{
		AcquireSRWLockExclusive(&cc_lock);
		cc.game_clear = failed || !on; // a stronger shade behind the words
		cc_relayout();
		ReleaseSRWLockExclusive(&cc_lock);
	}
	if(!failed && amount > 0)
	{
		if(cc_blur_draw(plog, vk->gpu, renderer, img, target, &render_params, amount))
			return true;
		failed = true;
		fprintf(stderr, "[psrelay] the game couldn't be blurred behind the Control Center: shown as it is\n");
	}
	return render_picture(img, target);
}

// Carry out what an input asked for. Call without cc_lock.
static void cc_do(CcAction a)
{
	if(a.what == CC_DO_NOTHING)
		return;
	if(a.what == CC_DO_CLOSE)
	{
		if(cc_end_was_armed) // closed with Options or a click outside
			fprintf(stderr, "[psrelay] End stream cancelled\n");
		cc_set_open(false);
		return;
	}
	if(a.what == CC_DO_RECONNECT)
	{
		AcquireSRWLockExclusive(&cc_lock);
		if(a.item == CC_QUALITY)
			for(int i = 0; i < 3; i++)
			{
				if(cc_quality(&cc) == i)
					say("CCSET quality %s", cc_qualities[i].name); // PSRelay sets all it stands for
			}
		if(a.item == CC_BITRATE) // the lower bitrate offered while the stream was breaking up
			say("CCSET bitrate %d", cc.bitrate);
		cc.apply_pending = 0; // the reconnect applies them
		ReleaseSRWLockExclusive(&cc_lock);
		cc_set_open(false);
		say("CCACT reconnect");
		return;
	}
	if(a.what == CC_DO_END)
	{
		cc_set_open(false);
		say("CCACT end");
		return;
	}
	if(a.what == CC_DO_REST)
	{
		cc_set_open(false);
		ChiakiErrorCode err = session_live ? chiaki_session_goto_bed(&session) : CHIAKI_ERR_DISCONNECTED;
		fprintf(stderr, "[psrelay] End and rest: asking the PS5 to go into rest mode: %s\n", chiaki_error_string(err));
		say("CCACT %s", err == CHIAKI_ERR_SUCCESS ? "rest" : "end");
		return;
	}
	if(a.what == CC_DO_MARK)
	{
		cc_set_open(false);
		say("MARK");
		note_say(L"Marked. You'll find it on this stream's graph.", 5000);
		return;
	}
	AcquireSRWLockExclusive(&cc_lock);
	bool armed_now = cc.end_armed, was = cc_end_was_armed;
	cc_end_was_armed = armed_now;
	if(armed_now && !was)
		cc_armed_ms = now_ms();
	if(a.what == CC_DO_SET && a.item == CC_TIMER)
		cc_timer_set(cc.timer * 60);
	CcState s = cc;
	cc_relayout();
	ReleaseSRWLockExclusive(&cc_lock);
	// The engine log shows the question and its answer (a press, never per frame).
	if(armed_now && !was)
		fprintf(stderr, "[psrelay] End stream: asking first\n");
	else if(!armed_now && was)
		fprintf(stderr, "[psrelay] End stream cancelled\n");
	if(a.what != CC_DO_SET)
		return;
	switch(a.item)
	{
		case CC_VOLUME:
			audio_gain_pct = s.volume;
			say("CCSET volume %d", s.volume);
			break;
		case CC_FSR:
			cfg.fsr_sharpness = cc_fsr_stops[s.fsr];
			fsr_rebuild = true;
			cc_sharp_ms = now_ms();
			say("CCSET fsr_sharpness %g", cfg.fsr_sharpness);
			break;
		case CC_BITRATE:
			say("CCSET bitrate %d", s.bitrate);
			break;
		case CC_PICTURE:
			say("CCSET picture %d %d", cc_pictures[s.picture][0], cc_pictures[s.picture][1]);
			break;
		case CC_STATS:
			strip_mode = s.stats;
			say("CCSET overlay %s", s.stats == 1 ? "top" : s.stats == 2 ? "side" : "off");
			break;
		case CC_WIFI:
			say("CCSET wifi_mode %d", s.wifi ? 1 : 0);
			break;
		case CC_RECOVERY:
			cfg.recovery = s.recovery;
			cfg.hide_broken = s.recovery > 0;
			say("CCSET recovery %s", s.recovery == 2 ? "strong" : s.recovery == 1 ? "smart" : "off");
			break;
		case CC_FULLSCREEN:
			say("CCSET fullscreen %d", s.fullscreen ? 1 : 0);
			break;
		case CC_TIMER:
			say("CCSET timer %d", s.timer);
			break;
		case CC_OUTPUT:
			sound_next = true;
			break;
		case CC_MIC:
			mic_request_toggle(); // the mic thread shows the result
			break;
	}
}

// The volume with the menu closed (window thread: the mouse wheel, Up and Down).
static void volume_step(int dir)
{
	AcquireSRWLockExclusive(&cc_lock);
	int was = cc.volume, v = was + dir * 5;
	cc.volume = v < 0 ? 0 : v > 100 ? 100 : v;
	v = cc.volume;
	ReleaseSRWLockExclusive(&cc_lock);
	audio_gain_pct = v;
	hud_volume_ms = (long long)now_ms();
	if(v != was)
		say("CCSET volume %d", v);
}

// Twice a second (input thread): in its last minute the sleep timer asks, over
// the game. Keep playing, or anything that closes the question, turns it off.
static void sleep_timer_poll(void)
{
	static double next;
	static bool asked;
	double now = now_ms();
	if(now < next)
		return;
	next = now + 500.0;
	AcquireSRWLockExclusive(&cc_lock);
	int left = cc_timer_end > 0 ? (int)ceil((cc_timer_end - now) / 1000.0) : 0;
	bool on = cc_timer_end > 0, kept = asked && on && !cc.end_armed;
	if(!on || left > 60)
	{
		asked = false;
		ReleaseSRWLockExclusive(&cc_lock);
		return;
	}
	if(kept || left <= 0)
	{
		cc_timer_set(0);
		cc.asking = 0;
		asked = false;
		cc_relayout();
	}
	ReleaseSRWLockExclusive(&cc_lock);
	if(kept)
	{
		fprintf(stderr, "[psrelay] sleep timer: kept playing\n");
		say("CCSET timer 0");
		return;
	}
	if(left <= 0)
	{
		fprintf(stderr, "[psrelay] sleep timer: nobody answered, ending the stream\n");
		cc_set_open(false);
		say("CCACT sleep");
		return;
	}
	if(!asked)
		cc_set_open(true); // already open: stays as it is
	AcquireSRWLockExclusive(&cc_lock);
	if(!asked)
	{
		cc.focus = CC_END;
		cc.adjusting = cc.quality_open = false;
		cc.end_armed = true;
		cc.end_pick = 0;
		cc_armed_ms = now;
		fprintf(stderr, "[psrelay] sleep timer: asking first\n");
	}
	asked = true;
	cc.asking = left;
	cc_relayout();
	ReleaseSRWLockExclusive(&cc_lock);
}

// Controller (input thread) and keyboard (window thread).
static void cc_key_input(const char *key)
{
	if(!cc_is_open())
		return;
	AcquireSRWLockExclusive(&cc_lock);
	CcAction a = cc_key(&cc, key);
	ReleaseSRWLockExclusive(&cc_lock);
	cc_do(a);
}

// Mouse (window thread): 0 move, 1 click, 2 wheel, 3 the button let go.
static void cc_mouse_input(int what, float x, float y, int wheel)
{
	if(!cc_is_open() && what != 3) // a slider let go after the menu closed is still saved
		return;
	AcquireSRWLockExclusive(&cc_lock);
	CcAction a = {CC_DO_NOTHING, cc.focus};
	if(what == 0 && cc.drag)
	{
		a = cc_drag(&cc, &cc_list, x);
		audio_gain_pct = cc.volume; // heard while it moves; saved on letting go
	}
	else if(what == 3)
		a = cc_drop(&cc);
	else if(what == 0)
	{
		if(cc_hover(&cc, &cc_list, x, y))
			a.what = CC_DO_REDRAW;
	}
	else if(what == 1)
		a = cc_click(&cc, &cc_list, x, y);
	else
		a = cc_wheel(&cc, &cc_list, x, y, wheel);
	ReleaseSRWLockExclusive(&cc_lock);
	cc_do(a);
}

// Render thread, once a second: live numbers.
// The PS5's own bitrate target from its latest connection-quality report
// (kbps; 0 until one arrives). The protocol doesn't name the unit: values
// above 1,000,000 are taken as bits per second.
static int ps_target_kbps(void)
{
	if(!session_running)
		return 0;
	uint32_t t = session.stream_connection.psrelay_target_bitrate;
	return (int)(t > 1000000u ? t / 1000u : t);
}

// The round trip now (v1.60): libchiaki measures it once while connecting;
// the patched send buffer keeps a smoothed value from the PS5's acks (about
// one a second). Until the first ack: the connect-time measurement.
static double live_rtt_ms(void)
{
	if(!session_running)
		return 0;
	uint64_t r = session.stream_connection.takion.send_buffer.psrelay_rtt_us;
	return (r ? r : session.rtt_us) / 1000.0;
}

// Experiment (v1.71, off unless exp_bitrate_nudge): bring the PS5's bitrate
// back up without a fresh session. After lasting loss the PS5 cuts its target
// and doesn't climb back (4 Dec: five clean minutes at 7.5 of 40 Mbps); only
// a fresh session restores it (psrelay/core/report.py, TargetRecoveryWatch).
// The one message in takion.proto that names a bitrate change is DEBUG with a
// BITRATE option {bool toggle; float bitrate_change}; nothing says what the
// PS5 does with it or what unit the change is in. So once the target has been
// below 60% of the asked bitrate for 30 s with no loss told to the PS5, this
// tries one form at a time, 20 s apart, and logs the target 20 s after each:
// a rise of more than 15% (with no loss told meanwhile) marks the form that
// worked, which is then the only one sent (at most once a minute while the
// target is low). The toggles come last, and the second one undoes the first.
// The decision is pure (no globals) so tests/test_bitrate_nudge.py can run it.
// NUDGE_DECIDE_BEGIN
#define NUDGE_FORMS 8
#define NUDGE_LOW 0.6
#define NUDGE_CLEAN_MS 30000.0
#define NUDGE_JUDGE_MS 20000.0
#define NUDGE_REPEAT_MS 60000.0
#define NUDGE_RISE 1.15
static const char *const nudge_form_name[NUDGE_FORMS] = {
	"change +0.25 (a fraction)", "change 1.25 (a multiplier)", "change = shortfall in Mbps",
	"change = shortfall in kbps", "change = asked kbps", "change = asked bps",
	"toggle", "toggle again (undo)",
};
typedef struct {
	int step;            // next form to try
	int worked;          // the form that raised the target, or -1
	int pending;         // the form sent and not yet judged, or -1
	int before_kbps;     // the target when it was sent
	double sent_ms, next_ms, clean_since_ms;
	long last_reported;  // loss reports told to the PS5, as last seen
	bool started;
} Nudge;
typedef struct {
	bool send, toggle, has_change;
	float change;
	int form;
	int judged, judged_before, judged_after; // a form judged this tick (-1 none)
	bool judged_rise, judged_lossy;
} NudgeAct;

static void nudge_init(Nudge *n)
{
	*n = (Nudge){ .worked = -1, .pending = -1 };
}

static NudgeAct nudge_form(int form, int target, int asked)
{
	NudgeAct a = { .send = true, .form = form, .judged = -1, .has_change = true };
	switch(form)
	{
		case 0: a.change = 0.25f; break;
		case 1: a.change = 1.25f; break;
		case 2: a.change = (float)(asked - target) / 1000.0f; break;
		case 3: a.change = (float)(asked - target); break;
		case 4: a.change = (float)asked; break;
		case 5: a.change = (float)asked * 1000.0f; break;
		default: a.toggle = true; a.has_change = false; a.change = 0; break;
	}
	return a;
}

// Once a second: the PS5's target and the asked bitrate (kbps), and the
// count of loss reports told to the PS5 so far.
static NudgeAct nudge_decide(Nudge *n, double now, int target, int asked, long reported)
{
	NudgeAct none = { .judged = -1 };
	if(!n->started || reported != n->last_reported)
	{
		bool lossy = n->started;
		n->started = true;
		n->last_reported = reported;
		n->clean_since_ms = now;
		if(lossy && n->pending >= 0)
		{
			// Loss told meanwhile: a cut, not the message, moved the target.
			none.judged = n->pending;
			none.judged_before = n->before_kbps;
			none.judged_after = target;
			none.judged_lossy = true;
			n->pending = -1;
		}
		return none;
	}
	if(target <= 0 || asked <= 0)
		return none;
	if(n->pending >= 0)
	{
		if(now - n->sent_ms < NUDGE_JUDGE_MS)
			return none;
		none.judged = n->pending;
		none.judged_before = n->before_kbps;
		none.judged_after = target;
		none.judged_rise = target > n->before_kbps * NUDGE_RISE;
		if(none.judged_rise && n->worked < 0)
			n->worked = n->pending;
		n->pending = -1;
		return none;
	}
	if(target >= asked * NUDGE_LOW || now - n->clean_since_ms < NUDGE_CLEAN_MS || now < n->next_ms)
		return none;
	int form;
	if(n->worked >= 0)
	{
		if(n->worked >= 6)
			return none; // a toggle isn't repeated: it would flip back
		form = n->worked;
		n->next_ms = now + NUDGE_REPEAT_MS;
	}
	else if(n->step < NUDGE_FORMS)
		form = n->step++;
	else
		return none;
	n->pending = form;
	n->before_kbps = target;
	n->sent_ms = now;
	return nudge_form(form, target, asked);
}
// NUDGE_DECIDE_END

// Render thread, once a second, with the experiment on.
static void bitrate_nudge_tick(int target)
{
	static Nudge n;
	static bool ready;
	if(!ready)
	{
		nudge_init(&n);
		ready = true;
	}
	NudgeAct a = nudge_decide(&n, now_ms(), target, cfg.bitrate_kbps, (long)psrelay_loss_reported);
	if(a.judged >= 0)
		fprintf(stderr, "[psrelay] experiment: bitrate nudge \"%s\": PS5 target %d -> %d kbps in %.0f s (asked %d)%s\n",
				nudge_form_name[a.judged], a.judged_before, a.judged_after, NUDGE_JUDGE_MS / 1000.0, cfg.bitrate_kbps,
				a.judged_lossy ? ": loss was told meanwhile, no verdict" : a.judged_rise ? ": IT ROSE" : ": no change");
	if(a.send && session_running)
	{
		fprintf(stderr, "[psrelay] experiment: bitrate nudge \"%s\" (toggle=%d change=%g) at PS5 target %d kbps of %d\n",
				nudge_form_name[a.form], (int)a.toggle, (double)a.change, target, cfg.bitrate_kbps);
		psrelay_send_bitrate_debug(&session.stream_connection, a.toggle, a.has_change, a.change);
	}
}

static CcHud hud;             // the live numbers (render thread)
static bool hud_dirty = true; // they changed: draw the overlay again
static unsigned hud_lossy;    // one bit a second: frames were lost on the way (cc_weak)
static double hud_weak_since; // when the connection turned weak (0: it isn't)
static double hud_steady_at;  // when it was steady again after that

static void cc_live(double fps, double mbps, double rtt, int net, int local, double draw, int target_kbps)
{
	static int net_prev, seconds;
	static double t0;
	if(!t0)
		t0 = now_ms();
	hud_lossy = hud_lossy << 1 | (seconds++ >= 5 && net > net_prev); // the first seconds lose some on every start
	net_prev = net;
	bool weak = cc_weak(hud_lossy);
	if(weak != (hud_weak_since > 0))
	{
		hud_weak_since = weak ? now_ms() : 0;
		hud_steady_at = weak ? 0 : now_ms();
		fprintf(stderr, "[psrelay] connection %s\n", weak ? "weak: frames lost in 2 of the last 10 s" : "steady again");
	}
	hud = (CcHud){ fps, mbps, target_kbps / 1000.0, rtt, pc_ms_avg, hw_decode ? 0 : decode_ms_avg, draw, net, local, hw_decode, weak, (unsigned)cfg.overlay_show, -1, L"" };
	SYSTEMTIME lt;
	GetLocalTime(&lt);
	cc_clock(hud.clock, lt.wHour, lt.wMinute);
	hud_dirty = true;
	// v2.2: the last minute is kept whether the menu is open or not (a few
	// hundred bytes, once a second), so its tiles have history when it opens.
	AcquireSRWLockExclusive(&cc_lock);
	hud.pad_level = cc.pad_level;
	cc_history_push(&cc, fps, mbps, net + local);
	cc.minutes = (int)((cfg.cc_played_s + (now_ms() - t0) / 1000.0) / 60.0);
	cc.fps_target = cfg.fps > 0 ? cfg.fps : 60;
	cc.fps = fps;
	cc.mbps = mbps;
	cc.rtt = rtt;
	cc.ps_target = target_kbps / 1000.0;
	cc.asked = cfg.bitrate_kbps / 1000;
	if(!cc_is_open())
	{
		ReleaseSRWLockExclusive(&cc_lock);
		return;
	}
	cc_relayout();
	ReleaseSRWLockExclusive(&cc_lock);
}

// ---- drawing ----------------------------------------------------------------
static void cc_blend(uint8_t *p, uint32_t rgba, float cov)
{
	float a = ((rgba & 255) / 255.0f) * cov;
	if(a <= 0.0f)
		return;
	float da = p[3] / 255.0f, oa = a + da * (1.0f - a);
	for(int c = 0; c < 3; c++)
	{
		float src = (float)((rgba >> (24 - 8 * c)) & 255);
		p[c] = (uint8_t)((src * a + p[c] * da * (1.0f - a)) / oa + 0.5f);
	}
	p[3] = (uint8_t)(oa * 255.0f + 0.5f);
}

// Signed distance from (px, py) to a rounded rectangle's edge (negative inside).
static float cc_sd(float px, float py, float x, float y, float w, float h, float r)
{
	float hw = w / 2, hh = h / 2;
	if(r > hw) r = hw;
	if(r > hh) r = hh;
	float qx = fabsf(px - (x + hw)) - hw + r, qy = fabsf(py - (y + hh)) - hh + r;
	float ox = qx > 0 ? qx : 0, oy = qy > 0 ? qy : 0;
	float in = qx > qy ? qx : qy;
	return sqrtf(ox * ox + oy * oy) + (in < 0 ? in : 0) - r;
}

// v2.16: the rows being redrawn (cc_refresh); shapes and text outside them
// are left as they are.
static int cc_clip_y0, cc_clip_y1 = 1 << 30;

// The rows a draw can touch (text: its glyphs' height, generously).
static void cc_rows(const CcDraw *d, float *y0, float *y1)
{
	float grow = d->kind == CC_RING ? d->stroke : 0;
	if(d->kind == CC_LINE)
	{
		*y0 = fminf(d->y, d->y + d->h) - d->stroke / 2 - 2;
		*y1 = fmaxf(d->y, d->y + d->h) + d->stroke / 2 + 2;
		return;
	}
	float h = d->kind == CC_TEXT ? d->size * 1.6f : d->h;
	*y0 = d->y - grow - 3;
	*y1 = d->y + (h > d->h ? h : d->h) + grow + 4;
}

static void cc_shape(const CcDraw *d)
{
	if(d->kind == CC_SHADE)
	{
		float from = d->rgba & 0xFF;
		for(int y = (int)d->y > cc_clip_y0 ? (int)d->y : cc_clip_y0; y < (int)(d->y + d->h) && y < cc_clip_y1; y++)
		{
			// The first thing on cleared rows: written, not blended (cheap at 4K).
			uint8_t c[4] = {d->rgba >> 24, d->rgba >> 16, d->rgba >> 8, (uint8_t)(from + (d->stroke - from) * (y - d->y) / d->h + 0.5f)};
			for(int x = 0; x < cc_pw; x++)
				memcpy(cc_px + ((size_t)y * cc_pw + x) * 4, c, 4);
		}
		return;
	}
	if(d->kind == CC_LINE)
	{
		float r = d->stroke / 2, len2 = d->w * d->w + d->h * d->h, ya, yb;
		cc_rows(d, &ya, &yb);
		int x0 = (int)(fminf(d->x, d->x + d->w) - r - 1), x1 = (int)(fmaxf(d->x, d->x + d->w) + r + 2);
		int y0 = (int)ya, y1 = (int)yb;
		if(x0 < 0) x0 = 0;
		if(y0 < cc_clip_y0) y0 = cc_clip_y0;
		if(x1 > cc_pw) x1 = cc_pw;
		if(y1 > cc_clip_y1) y1 = cc_clip_y1;
		for(int y = y0; y < y1; y++)
			for(int x = x0; x < x1; x++)
			{
				float px = x + 0.5f - d->x, py = y + 0.5f - d->y;
				float t = len2 > 0 ? (px * d->w + py * d->h) / len2 : 0;
				t = t < 0 ? 0 : t > 1 ? 1 : t;
				float dx = px - t * d->w, dy = py - t * d->h, cov = r + 0.5f - sqrtf(dx * dx + dy * dy);
				if(cov > 0)
					cc_blend(cc_px + ((size_t)y * cc_pw + x) * 4, d->rgba, cov > 1 ? 1 : cov);
			}
		return;
	}
	float grow = d->kind == CC_RING ? d->stroke : 0;
	int x0 = (int)floorf(d->x - grow - 1), y0 = (int)floorf(d->y - grow - 1);
	int x1 = (int)ceilf(d->x + d->w + grow + 1), y1 = (int)ceilf(d->y + d->h + grow + 1);
	if(x0 < 0) x0 = 0;
	if(y0 < cc_clip_y0) y0 = cc_clip_y0;
	if(x1 > cc_pw) x1 = cc_pw;
	if(y1 > cc_clip_y1) y1 = cc_clip_y1;
	for(int y = y0; y < y1; y++)
		for(int x = x0; x < x1; x++)
		{
			float px = x + 0.5f, py = y + 0.5f;
			float inner = cc_sd(px, py, d->x, d->y, d->w, d->h, d->r);
			float cov;
			if(d->kind == CC_FILL)
				cov = 0.5f - inner;
			else
			{
				float outer = cc_sd(px, py, d->x - grow, d->y - grow, d->w + 2 * grow, d->h + 2 * grow, d->r + grow);
				float a = 0.5f - outer, b = 0.5f - inner;
				a = a < 0 ? 0 : a > 1 ? 1 : a;
				b = b < 0 ? 0 : b > 1 ? 1 : b;
				cov = a - b;
			}
			if(cov <= 0)
				continue;
			cc_blend(cc_px + ((size_t)y * cc_pw + x) * 4, d->rgba, cov > 1 ? 1 : cov);
		}
}

// A menu symbol (cc_symbols.h): its lines 1.5 of 24 thick, as in the menus,
// and the part in the light's colour blue where the rest is white. Each colour
// is worked out as a whole before it is blended, so lines that cross don't show.
static void cc_symbol(const CcDraw *d)
{
	const short (*p)[3] = NULL;
	int n = 0;
	for(size_t i = 0; i < sizeof(cc_symbols) / sizeof(cc_symbols[0]); i++)
		if(!wcscmp(d->text, cc_symbols[i].name))
			p = cc_symbol_points + cc_symbols[i].first, n = cc_symbols[i].n;
	float u = d->size * 1.2f / 24, r = 0.75f * u;
	int box = (int)(24 * u) + 4;
	uint8_t *cov = n ? malloc((size_t)box * box) : NULL;
	if(!cov)
		return;
	int ox = (int)floorf(d->x + d->w / 2 - 12 * u) - 1, oy = (int)floorf(d->y + d->h / 2 - 12 * u) - 1;
	float dx = d->x + d->w / 2 - 12 * u - ox, dy = d->y + d->h / 2 - 12 * u - oy;
	for(int how = 0; how < 4; how++)
	{
		bool any = false;
		for(int i = 1; i < n; i++)
		{
			if(p[i][2] != how)
				continue;
			if(!any)
				memset(cov, 0, (size_t)box * box);
			any = true;
			float ax = p[i - 1][0] * u / 100 + dx, ay = p[i - 1][1] * u / 100 + dy, vx = p[i][0] * u / 100 + dx - ax, vy = p[i][1] * u / 100 + dy - ay;
			float len2 = vx * vx + vy * vy;
			int x0 = (int)(fminf(ax, ax + vx) - r - 1), x1 = (int)(fmaxf(ax, ax + vx) + r + 2);
			int y0 = (int)(fminf(ay, ay + vy) - r - 1), y1 = (int)(fmaxf(ay, ay + vy) + r + 2);
			x0 = x0 < 0 ? 0 : x0; y0 = y0 < 0 ? 0 : y0; x1 = x1 > box ? box : x1; y1 = y1 > box ? box : y1;
			for(int y = y0; y < y1; y++)
				for(int x = x0; x < x1; x++)
				{
					float px = x + 0.5f - ax, py = y + 0.5f - ay, k = len2 > 0 ? (px * vx + py * vy) / len2 : 0;
					k = k < 0 ? 0 : k > 1 ? 1 : k;
					px -= k * vx;
					py -= k * vy;
					float c = r + 0.5f - sqrtf(px * px + py * py);
					uint8_t v = c >= 1 ? 255 : c > 0 ? (uint8_t)(c * 255) : 0;
					if(v > cov[y * box + x])
						cov[y * box + x] = v;
				}
		}
		uint32_t rgba = how & 1 && d->rgba == CC_WHITE ? CC_ACCENT : d->rgba;
		for(int y = 0; any && y < box; y++)
			for(int x = 0; x < box; x++)
			{
				int px = ox + x, py = oy + y;
				if(cov[y * box + x] && px >= 0 && px < cc_pw && py >= cc_clip_y0 && py < cc_clip_y1)
					cc_blend(cc_px + ((size_t)py * cc_pw + px) * 4, rgba, cov[y * box + x] / (how & 2 ? 510.0f : 255.0f));
			}
	}
	free(cov);
}

// Text: drawn white-on-black with GDI into a small bitmap, whose
// brightness is how much of each pixel the glyphs cover.
// The Control Center's fonts, made once per size/weight/face (v1.57): it is
// redrawn every second while open and on each key press, and made a new
// Windows font for every text item each time. Render thread only.
static HFONT cc_font(int px, bool bold)
{
	static struct { int px; bool bold; HFONT f; } cache[32];
	static int n, next;
	for(int i = 0; i < n; i++)
		if(cache[i].px == px && cache[i].bold == bold)
			return cache[i].f;
	HFONT f = CreateFontW(-px, 0, 0, 0, bold ? FW_SEMIBOLD : FW_NORMAL, FALSE, FALSE, FALSE,
			DEFAULT_CHARSET, OUT_DEFAULT_PRECIS, CLIP_DEFAULT_PRECIS, ANTIALIASED_QUALITY, DEFAULT_PITCH,
			L"Segoe UI");
	if(!f)
		return NULL;
	int slot = n < 32 ? n++ : (next++ % 32); // full (window resized many times): reuse the oldest
	if(cache[slot].f) // (a new slot is empty; a reused one held a font not selected anywhere)
		DeleteObject(cache[slot].f);
	cache[slot].px = px;
	cache[slot].bold = bold;
	cache[slot].f = f;
	return f;
}

static void cc_glyphs(const CcDraw *d, HDC dc)
{
	const wchar_t *text = d->text;
	if(d->kind == CC_ICON)
	{
		cc_symbol(d);
		return;
	}
	if(!text[0])
		return;
	HFONT font = cc_font((int)(d->size + 0.5f), d->bold);
	if(!font)
		return;
	HGDIOBJ oldf = SelectObject(dc, font);
	UINT how = DT_SINGLELINE | DT_NOPREFIX | (cc_rtl_text(text) ? DT_RTLREADING : 0);
	RECT tr = {0, 0, 0, 0};
	DrawTextW(dc, text, -1, &tr, DT_CALCRECT | how);
	int tw = tr.right + 2, th = tr.bottom + 2;
	float x = d->x, y = d->y;
	if(d->align == CC_CENTER)
		x -= tw / 2.0f;
	else if(d->align == CC_RIGHT)
		x -= tw;
	BITMAPINFO bi = {0};
	bi.bmiHeader.biSize = sizeof(bi.bmiHeader);
	bi.bmiHeader.biWidth = tw;
	bi.bmiHeader.biHeight = -th;
	bi.bmiHeader.biPlanes = 1;
	bi.bmiHeader.biBitCount = 32;
	bi.bmiHeader.biCompression = BI_RGB;
	uint8_t *mask = NULL;
	HBITMAP bmp = CreateDIBSection(dc, &bi, DIB_RGB_COLORS, (void **)&mask, NULL, 0);
	if(bmp && mask)
	{
		HGDIOBJ oldb = SelectObject(dc, bmp);
		memset(mask, 0, (size_t)tw * th * 4);
		SetBkMode(dc, TRANSPARENT);
		SetTextColor(dc, RGB(255, 255, 255));
		RECT r = {1, 1, tw, th};
		DrawTextW(dc, text, -1, &r, DT_LEFT | DT_TOP | how);
		GdiFlush();
		int ix = (int)floorf(x + 0.5f), iy = (int)floorf(y + 0.5f);
		for(int j = 0; j < th; j++)
		{
			int py = iy + j;
			if(py < cc_clip_y0 || py >= cc_clip_y1)
				continue;
			for(int i = 0; i < tw; i++)
			{
				int px = ix + i;
				if(px < 0 || px >= cc_pw)
					continue;
				uint8_t *m = mask + ((size_t)j * tw + i) * 4;
				int cov = m[0] > m[1] ? (m[0] > m[2] ? m[0] : m[2]) : (m[1] > m[2] ? m[1] : m[2]);
				if(cov)
					cc_blend(cc_px + ((size_t)py * cc_pw + px) * 4, d->rgba, cov / 255.0f);
			}
		}
		SelectObject(dc, oldb);
	}
	if(bmp)
		DeleteObject(bmp);
	SelectObject(dc, oldf); // (the font is kept: cc_font's cache)
}

// Render thread: draw the menu again if anything changed, and upload it.
static void cc_refresh(pl_gpu g, int w, int h)
{
	AcquireSRWLockExclusive(&cc_lock);
	if(w != cc_w || h != cc_h)
	{
		cc_w = w;
		cc_h = h;
		cc_relayout();
	}
	if(!atomic_exchange(&cc_dirty, false))
	{
		ReleaseSRWLockExclusive(&cc_lock);
		return;
	}
	static CcList list, prev; // a copy, so input isn't held up while drawing
	static bool prev_ok;
	list = cc_list;
	ReleaseSRWLockExclusive(&cc_lock);
	bool full = !prev_ok || cc_pw != w || cc_ph != h || !cc_px || !cc_tex || list.n != prev.n;
	if(cc_pw != w || cc_ph != h || !cc_px)
	{
		free(cc_px);
		cc_px = malloc((size_t)w * h * 4);
		cc_pw = w;
		cc_ph = h;
		prev_ok = false;
		if(!cc_px)
			return;
	}
	// v2.16: while the menu is open its live tiles change once a second.
	// Only the rows of the draws that changed are drawn again and uploaded
	// (was the whole screen: ~9 MB on this thread every second).
	int y0 = 0, y1 = h;
	if(!full)
	{
		float lo = 1e9f, hi = -1e9f;
		for(int i = 0; i < list.n; i++)
			if(memcmp(&list.d[i], &prev.d[i], sizeof(CcDraw)))
			{
				float a, b;
				cc_rows(&list.d[i], &a, &b);
				lo = fminf(lo, a); hi = fmaxf(hi, b);
				cc_rows(&prev.d[i], &a, &b);
				lo = fminf(lo, a); hi = fmaxf(hi, b);
			}
		if(hi < lo)
			return; // nothing on screen changed
		y0 = lo < 0 ? 0 : (int)floorf(lo);
		y1 = hi > h ? h : (int)ceilf(hi);
		if(y0 >= y1)
			return;
	}
	prev = list;
	prev_ok = true;
	cc_clip_y0 = y0;
	cc_clip_y1 = y1;
	memset(cc_px + (size_t)y0 * w * 4, 0, (size_t)(y1 - y0) * w * 4);
	HDC dc = CreateCompatibleDC(NULL);
	for(int i = 0; i < list.n; i++)
	{
		const CcDraw *d = &list.d[i];
		float a, b;
		cc_rows(d, &a, &b);
		if(b < y0 || a > y1)
			continue; // nothing of it in the rows being drawn
		if(d->kind == CC_FILL || d->kind == CC_RING || d->kind == CC_LINE || d->kind == CC_SHADE)
			cc_shape(d);
		else if(dc)
			cc_glyphs(d, dc);
	}
	if(dc)
		DeleteDC(dc);
	cc_clip_y0 = 0;
	cc_clip_y1 = h;
	pl_fmt fmt = pl_find_named_fmt(g, "rgba8");
	if(!fmt)
		return;
	if(full)
	{
		if(pl_tex_recreate(g, &cc_tex, pl_tex_params(.w = w, .h = h, .format = fmt, .sampleable = true, .host_writable = true)))
			pl_tex_upload(g, pl_tex_transfer_params(.tex = cc_tex, .ptr = cc_px, .row_pitch = (size_t)w * 4));
		else
			prev_ok = false;
	}
	else
		pl_tex_upload(g, pl_tex_transfer_params(.tex = cc_tex, .rc = { 0, y0, 0, w, y1, 1 },
				.ptr = cc_px + (size_t)y0 * w * 4, .row_pitch = (size_t)w * 4));
}

// ---- small things over the game (v2.36) ---------------------------------------
// The performance overlay, the edge of light while the connection is weak and
// the low battery notice. Each is drawn into a small texture of its own only
// when it changes (the overlay once a second), with the Control Center's
// drawing code; every frame then only blends it. Render thread only.
typedef struct
{
	pl_tex tex;
	int w, h;
} HudTex;
static HudTex hud_strip, hud_card, hud_pill, hud_steady, hud_volume, hud_big;
static pl_tex hud_edge_tex; // the edge's colours (hud_edge) and two plain ones, 4 px wide each
#define HUD_EDGE_GREEN 16
#define HUD_ORANGE 32
#define HUD_DIALOG 33
#define HUD_COLS 34
static CcList hud_list;
static atomic_int hud_card_level = -1; // a low battery to tell about (input thread sets it)

static bool hud_paint(pl_gpu g, HudTex *t, int w, int h)
{
	uint8_t *px = calloc((size_t)w * h, 4), *menu = cc_px;
	pl_fmt fmt = pl_find_named_fmt(g, "rgba8");
	HDC dc = px && fmt ? CreateCompatibleDC(NULL) : NULL;
	if(!dc)
	{
		free(px);
		return false;
	}
	// cc_shape and cc_glyphs draw into these: lend them this bitmap.
	int pw = cc_pw, ph = cc_ph, y0 = cc_clip_y0, y1 = cc_clip_y1;
	cc_px = px;
	cc_pw = w;
	cc_ph = h;
	cc_clip_y0 = 0;
	cc_clip_y1 = h;
	for(int i = 0; i < hud_list.n; i++)
	{
		const CcDraw *d = &hud_list.d[i];
		if(d->kind == CC_TEXT || d->kind == CC_ICON)
			cc_glyphs(d, dc);
		else
			cc_shape(d);
	}
	cc_px = menu;
	cc_pw = pw;
	cc_ph = ph;
	cc_clip_y0 = y0;
	cc_clip_y1 = y1;
	DeleteDC(dc);
	bool ok = pl_tex_recreate(g, &t->tex, pl_tex_params(.w = w, .h = h, .format = fmt, .sampleable = true, .host_writable = true))
			&& pl_tex_upload(g, pl_tex_transfer_params(.tex = t->tex, .ptr = px, .row_pitch = (size_t)w * 4));
	free(px);
	t->w = ok ? w : 0;
	t->h = ok ? h : 0;
	return ok;
}

static int hud_add(struct pl_overlay_part *parts, struct pl_overlay *ovs, int n, pl_tex tex, float w, float h, pl_rect2df dst)
{
	parts[n] = (struct pl_overlay_part) { .src = {0, 0, w, h}, .dst = dst };
	ovs[n] = (struct pl_overlay) {
		.tex = tex, .mode = PL_OVERLAY_NORMAL, .coords = PL_OVERLAY_COORDS_DST_FRAME,
		.repr = pl_color_repr_rgb, .color = pl_color_space_srgb, .parts = &parts[n], .num_parts = 1,
	};
	ovs[n].repr.alpha = PL_ALPHA_INDEPENDENT;
	return n + 1;
}

// One column of hud_edge_tex over `dst`: a move drawn this way (a fade, a bar
// filling) costs the GPU one more small blend and this thread nothing.
static int hud_column(pl_gpu g, struct pl_overlay_part *parts, struct pl_overlay *ovs, int n, int col, pl_rect2df dst)
{
	if(!hud_edge_tex)
	{
		static uint8_t px[64][HUD_COLS * 4][4];
		static const uint8_t rgb[4][3] = {{0xF0, 0x95, 0x4B}, {0x4C, 0xC3, 0x8A}, {0xF0, 0x95, 0x4B}, {0x12, 0x15, 0x1E}};
		for(int y = 0; y < 64; y++)
			for(int x = 0; x < HUD_COLS * 4; x++)
			{
				int c = x / 4, a = y >= 60 ? 230 : 130 * y * y / 3600;
				memcpy(px[y][x], rgb[c < 16 ? 0 : c < 32 ? 1 : c - 30], 3);
				px[y][x][3] = (uint8_t)(c < 32 ? a * (c % 16 + 1) / 16 : 255);
			}
		pl_fmt fmt = pl_find_named_fmt(g, "rgba8");
		if(fmt)
			hud_edge_tex = pl_tex_create(g, pl_tex_params(.w = HUD_COLS * 4, .h = 64, .format = fmt, .sampleable = true, .initial_data = px));
		if(!hud_edge_tex)
			return n;
	}
	n = hud_add(parts, ovs, n, hud_edge_tex, 1, 64, dst);
	parts[n - 1].src = (pl_rect2df){ col * 4 + 1, 0, col * 4 + 3, 64 };
	return n;
}

// 0 to 1 over `ms` from t0, easing out; at once when Windows' "Show animations" is off.
static float hud_ease(double t0, double ms)
{
	double t = cc_animate ? (now_ms() - t0) / ms : 1;
	t = t < 0 ? 0 : t > 1 ? 1 : t;
	return (float)(1 - (1 - t) * (1 - t) * (1 - t));
}

// The light along the bottom edge, `level` 0..1 strong.
static int hud_edge(pl_gpu g, const pl_rect2df *pic, float scale, struct pl_overlay_part *parts, struct pl_overlay *ovs, int n, int colour, float level)
{
	int step = (int)lroundf(level * 16);
	return step < 1 ? n : hud_column(g, parts, ovs, n, colour + step - 1, (pl_rect2df){ pic->x0, pic->y1 - roundf(56 * scale), pic->x1, pic->y1 });
}

// A small texture at (x, y).
static int hud_put(struct pl_overlay_part *parts, struct pl_overlay *ovs, int n, const HudTex *t, float x, float y)
{
	x = roundf(x);
	y = roundf(y);
	return t->w ? hud_add(parts, ovs, n, t->tex, t->w, t->h, (pl_rect2df){ x, y, x + t->w, y + t->h }) : n;
}

// Adds what's showing to the frame's overlays, at most HUD_MOST; returns how
// many there are now. `hold`: the first streams' card on opening the menu;
// `note`: words are already shown at the bottom.
#define HUD_MOST 7
static int hud_overlays(pl_gpu g, const pl_rect2df *pic, struct pl_overlay_part *parts, struct pl_overlay *ovs, int n, bool hold, bool note)
{
	static float drawn_scale;
	static int drawn_mode, volume_drawn = -1, big_drawn, card_level;
	static double card_until, card_from, strip_from;
	float pw = pic->x1 - pic->x0, ph = pic->y1 - pic->y0;
	float scale = ph / 1080.0f < 0.8f ? 0.8f : ph / 1080.0f; // readable in a small window too
	float m = 0.05f * ph, mid = pic->x0 + pw / 2; // v2.13: inside the picture's 5% margin (a TV's safe area)
	bool moved = scale != drawn_scale; // the window was resized
	double now = now_ms();
	drawn_scale = scale;
	int w, h, mode = strip_mode, place = cfg.overlay_place;
	if(mode)
	{
		if(hud_dirty || moved || mode != drawn_mode)
		{
			if(mode != drawn_mode)
				strip_from = now;
			hud_dirty = false;
			if(mode == 2)
				cc_hud_side(&hud_list, &hud, scale * cfg.overlay_size, &w, &h);
			else
				cc_hud_top(&hud_list, &hud, scale * cfg.overlay_size, &w, &h);
			hud_paint(g, &hud_strip, w, h);
		}
		// It slides in from the edge it sits at (200 ms).
		float off = 1 - hud_ease(strip_from, 200);
		bool left = place ? place % 2 == 1 : mode == 2, right = place && !left, low = place > 2;
		float x = left ? pic->x0 + m : right ? pic->x1 - m - hud_strip.w : mid - hud_strip.w / 2.0f;
		float y = low ? pic->y1 - m - hud_strip.h : pic->y0 + m;
		if(mode == 2)
			x += (right ? 1 : -1) * off * (m + hud_strip.w);
		else
			y += (low ? 1 : -1) * off * (m + hud_strip.h);
		n = hud_put(parts, ovs, n, &hud_strip, x, y);
	}
	drawn_mode = mode;
	// A weak connection: an orange edge that breathes in once and stays; steady
	// again, it is green for a moment and fades.
	double steady = hud_steady_at > 0 ? now - hud_steady_at : 1e9;
	bool weak = hud_weak_since > 0;
	if(weak)
		n = hud_edge(g, pic, scale, parts, ovs, n, 0, hud_ease(hud_weak_since, 600));
	else if(steady < 2400)
		n = hud_edge(g, pic, scale, parts, ovs, n, HUD_EDGE_GREEN, steady < 1800 ? 1 : 1 - hud_ease(hud_steady_at + 1800, 600));
	bool say_weak = weak && now - hud_weak_since < 6000.0, say_steady = !weak && steady < 2200; // the words only at first
	bool volume = now - (double)hud_volume_ms < 1200.0 && hud_volume_ms > 0;
	if((say_weak || say_steady) && !note && !hold && !volume)
	{
		HudTex *t = weak ? &hud_pill : &hud_steady;
		if(!t->w || moved)
		{
			cc_weak_pill(&hud_list, !weak, scale, &w, &h);
			hud_paint(g, t, w, h);
		}
		n = hud_put(parts, ovs, n, t, mid - t->w / 2.0f, pic->y1 - 72 * scale - t->h);
	}
	if(volume)
	{
		int v = audio_gain_pct;
		if(v != volume_drawn || moved)
		{
			cc_volume_bar(&hud_list, v, scale, &w, &h);
			hud_paint(g, &hud_volume, w, h);
			volume_drawn = v;
		}
		n = hud_put(parts, ovs, n, &hud_volume, mid - hud_volume.w / 2.0f, pic->y1 - 72 * scale - hud_volume.h);
	}
	// The PS5 hides its screen, or the first streams' card: one at a time.
	int big = atomic_load(&ps5_blocked) ? 2 : hold && !volume ? 1 : 0;
	if(big)
	{
		if(big != big_drawn || moved)
		{
			AcquireSRWLockShared(&cc_lock);
			int family = cc.pad_family;
			ReleaseSRWLockShared(&cc_lock);
			(big == 2 ? cc_blocked_card : cc_hold_card)(&hud_list, family, scale, &w, &h);
			hud_paint(g, &hud_big, w, h);
			big_drawn = big;
		}
		n = hud_put(parts, ovs, n, &hud_big, mid - hud_big.w / 2.0f, big == 2 ? pic->y0 + (ph - hud_big.h) / 2 : pic->y1 - 40 * scale - hud_big.h);
	}
	int level = atomic_exchange(&hud_card_level, -1);
	if(level >= 0)
	{
		cc_battery_card(&hud_list, level, scale, &w, &h);
		if(hud_paint(g, &hud_card, w, h))
		{
			card_from = now;
			card_until = now + 8000.0;
			card_level = level;
		}
	}
	if(now < card_until && hud_card.w)
	{
		float x = roundf(mid - hud_card.w / 2.0f), y = roundf(pic->y0 + m + (mode == 1 && place < 3 ? 60 * scale : 0));
		n = hud_put(parts, ovs, n, &hud_card, x, y);
		// Its bar drains from full to where the battery is (400 ms).
		float k = hud_card.h / 158.0f, full = cc_meter(card_level), f = 1 - (1 - full) * hud_ease(card_from, 400);
		float from = cc_lang == CC_AR ? hud_card.w / k - CC_METER_X - CC_METER_W * f : CC_METER_X; // mirrored: from the right
		n = hud_column(g, parts, ovs, n, HUD_ORANGE, (pl_rect2df){ x + from * k, y + CC_METER_Y * k, x + (from + CC_METER_W * f) * k, y + (CC_METER_Y + CC_METER_H) * k });
	}
	return n;
}

// Test mode: the menu as drawn, over mid grey (PPM).
static bool cc_dump(const char *path)
{
	if(!cc_px)
		return false;
	FILE *fp = fopen(path, "wb");
	if(!fp)
		return false;
	fprintf(fp, "P6\n%d %d\n255\n", cc_pw, cc_ph);
	for(int i = 0; i < cc_pw * cc_ph; i++)
	{
		const uint8_t *p = cc_px + (size_t)i * 4;
		uint8_t rgb[3];
		for(int c = 0; c < 3; c++)
			rgb[c] = (uint8_t)((p[c] * p[3] + 60 * (255 - p[3])) / 255);
		fwrite(rgb, 1, 3, fp);
	}
	fclose(fp);
	fprintf(stderr, "[psrelay] Control Center drawn at %dx%d (scale %.2f)\n", cc_pw, cc_ph, cc_list.scale);
	return true;
}

// How far the menu is slid down (pixels): it rises into place when it
// opens and sinks the same distance when it closes, over 200 ms (at once
// when Windows' "Show animations" is off). Returns false once it has
// finished closing (render thread).
static bool cc_slide(float *dy)
{
	double t = cc_animate ? (now_ms() - cc_anim_t0) / 200.0 : 1; // "Show animations" off: no slide
	if(t > 1)
		t = 1;
	double e = 1 - (1 - t) * (1 - t) * (1 - t); // ease out
	float dist = 24.0f * (cc_list.scale > 0 ? cc_list.scale : 1);
	if(cc_closing)
	{
		if(t >= 1)
		{
			cc_visible = false;
			cc_closing = false;
			nav_mode = false;
			return false;
		}
		*dy = (float)(e * dist); // the same distance it rose
	}
	else
		*dy = (float)((1 - e) * dist);
	if(t < 1 && frame_event)
		SetEvent(frame_event); // keep drawing until the slide ends
	return true;
}

static pl_tex fg_plane_tex[4]; // the previous frame's planes (software decode only)

// prev (frame generation, v1.94): draw the blend of prev and f at t
// (FG_MID: the in-between; 1: f itself, from the mixer's cache). Signatures
// name each frame for that cache.
static bool present_ex(AVFrame *prev, uint64_t prev_sig, AVFrame *f, uint64_t sig, float t)
{
	pl_gpu gpu = vk->gpu;
	no_image = false;
	if(resized)
	{
		resized = false;
		int w = win_w, h = win_h;
		if(w > 0 && h > 0)
		{
			pl_swapchain_resize(swapchain, &w, &h);
			log_sizes("resized", w, h);
		}
	}
	// Map the decoded picture first: if that fails, skip this frame and keep
	// the last one on screen. (Before, a swapchain image was taken first and
	// submitted undrawn, which showed as a black flash across the screen.)
	// FSR sharpness changed in the Control Center, HDR output went on or off, or Clarity was dropped: build its shader again.
	if(upscale_level == 3 && atomic_exchange(&fsr_rebuild, false)) // stepped down: kept until FSR is back
	{
		pl_mpv_user_shader_destroy(&rcas_hook);
		set_upscale(3);
	}
	struct pl_frame img;
	if(!pl_map_avframe_ex(gpu, &img, pl_avframe_params(.frame = f, .tex = plane_tex)))
	{
		map_failures++;
		return false;
	}
	bool stream_hdr = stream_colour(f, &img);
	struct pl_frame pimg;
	bool have_prev = prev && !nav_mode && pl_map_avframe_ex(gpu, &pimg, pl_avframe_params(.frame = prev, .tex = fg_plane_tex));
	if(have_prev)
	{
		stream_colour(prev, &pimg);
		pimg.crop = img.crop;
	}
	if(stream_hdr && !hdr_stream_seen)
		hdr_stream_seen = true;
	hdr_render_params(stream_hdr);
	hdr_update(stream_hdr, &img.color);
	struct pl_swapchain_frame swf;
	if(!pl_swapchain_start_frame(swapchain, &swf))
	{
		pl_unmap_avframe(gpu, &img);
		if(have_prev)
			pl_unmap_avframe(gpu, &pimg);
		no_image = true; // minimised, or the swapchain needs rebuilding
		return false;
	}
	struct pl_frame target;
	pl_frame_from_swapchain(&target, &swf);
	hdr_target(&target, stream_hdr);
	// Letterbox to the stream's aspect ratio (black around it), or fill the
	// window when Picture fit is Stretch (16:9 on a 16:10 screen
	// is stretched about 11% taller).
	if(!cfg.stretch)
	{
		int src_w = (int)lroundf(fabsf(pl_rect_w(img.crop))), src_h = (int)lroundf(fabsf(pl_rect_h(img.crop)));
		int win_w = (int)lroundf(fabsf(pl_rect_w(target.crop))), win_h = (int)lroundf(fabsf(pl_rect_h(target.crop)));
		if(fit_one_to_one(src_w, src_h, win_w, win_h))
		{
			// 1:1, centred on whole pixels (v1.84, see fit_one_to_one)
			float x0 = target.crop.x0 + (float)((win_w - src_w) / 2), y0 = target.crop.y0 + (float)((win_h - src_h) / 2);
			target.crop = (pl_rect2df){ x0, y0, x0 + src_w, y0 + src_h };
			static int logged_w, logged_h;
			if(logged_w != win_w || logged_h != win_h)
			{
				fprintf(stderr, "[psrelay] picture %dx%d in a %dx%d window: shown 1:1 with a black border (less than %.2fx larger)\n",
						src_w, src_h, win_w, win_h, FIT_ONE_TO_ONE_BELOW);
				logged_w = win_w; logged_h = win_h;
			}
		}
		else
			pl_rect2df_aspect_copy(&target.crop, &img.crop, 0.0f);
	}
	// The performance overlay (at the top or the side) and the Control Center hint
	// (bottom centre), blended into the picture; not while the menu is up.
	struct pl_overlay_part ov_parts[3 + HUD_MOST]; // latency test 2, hud_overlays, a note
	struct pl_overlay ovs[3 + HUD_MOST];
	int nov = 0;
	if(cfg.latency_test && !nav_mode)
	{
		if(!lat_on_tex)
		{
			pl_fmt fmt = pl_find_named_fmt(gpu, "rgba8");
			static uint8_t on[4 * 4 * 4], off[4 * 4 * 4];
			for(int i = 0; i < 8; i++)
			{
				memcpy(on + i * 4, (uint8_t[4]){255, 255, 255, 255}, 4);
				memcpy(off + i * 4, (uint8_t[4]){12, 12, 16, 255}, 4);
			}
			if(fmt)
			{
				lat_on_tex = pl_tex_create(gpu, pl_tex_params(.w = 4, .h = 4, .format = fmt, .sampleable = true, .initial_data = on));
				lat_off_tex = pl_tex_create(gpu, pl_tex_params(.w = 4, .h = 4, .format = fmt, .sampleable = true, .initial_data = off));
			}
		}
		if(atomic_exchange(&lat_text_new, false))
		{
			static HFONT f;
			if(!f)
				f = CreateFontW(-20, 0, 0, 0, FW_SEMIBOLD, FALSE, FALSE, FALSE, DEFAULT_CHARSET, OUT_DEFAULT_PRECIS,
						CLIP_DEFAULT_PRECIS, ANTIALIASED_QUALITY, DEFAULT_PITCH, L"Segoe UI");
			wchar_t text[256];
			AcquireSRWLockShared(&lat_text_lock);
			wcscpy(text, lat_text);
			ReleaseSRWLockShared(&lat_text_lock);
			if(f)
				text_texture(gpu, text, f, 14, 6, 220, &lat_text_tex, &lat_text_w, &lat_text_h);
		}
		pl_tex sq = lat_held ? lat_on_tex : lat_off_tex;
		float s = 96, x1 = target.crop.x1 - 16, y1 = target.crop.y1 - 16;
		if(sq)
		{
			ov_parts[nov] = (struct pl_overlay_part) { .src = {0, 0, 4, 4}, .dst = {x1 - s, y1 - s, x1, y1} };
			ovs[nov] = (struct pl_overlay) {
				.tex = sq, .mode = PL_OVERLAY_NORMAL, .coords = PL_OVERLAY_COORDS_DST_FRAME,
				.repr = pl_color_repr_rgb, .color = pl_color_space_srgb, .parts = &ov_parts[nov], .num_parts = 1,
			};
			nov++;
		}
		if(lat_text_tex && lat_text_w > 0)
		{
			float y0 = y1 - s - 10 - lat_text_h;
			nov = hud_add(ov_parts, ovs, nov, lat_text_tex, (float)lat_text_w, (float)lat_text_h, (pl_rect2df) {x1 - lat_text_w, y0, x1, y0 + lat_text_h});
		}
	}
	if(atomic_exchange(&note_new, false))
	{
		wchar_t text[200];
		AcquireSRWLockShared(&note_lock);
		wcscpy(text, note_text);
		ReleaseSRWLockShared(&note_lock);
		HFONT f = text[0] ? CreateFontW(-22, 0, 0, 0, FW_SEMIBOLD, FALSE, FALSE, FALSE, DEFAULT_CHARSET, OUT_DEFAULT_PRECIS,
				CLIP_DEFAULT_PRECIS, ANTIALIASED_QUALITY, DEFAULT_PITCH, L"Segoe UI") : NULL;
		if(f && text_texture(gpu, text, f, 22, 10, 220, &note_tex, &note_w, &note_h))
			note_until = now_ms() + atomic_load(&note_ms);
		if(f)
			DeleteObject(f);
	}
	if(!nav_mode && frames_rendered > 0)
	{
		double t = now_ms();
		bool blocked = atomic_load(&ps5_blocked), note = t < note_until && !blocked;
		if(hint_until == 0 && cfg.cc_hint)
			hint_until = t + 8000.0;
		nov = hud_overlays(gpu, &target.crop, ov_parts, ovs, nov, t < hint_until && !note, note); // a note takes the first streams' card's place
		if(note)
		{
			float x = (target.crop.x0 + target.crop.x1 - note_w) / 2, y = target.crop.y1 - 40 - note_h;
			nov = hud_add(ov_parts, ovs, nov, note_tex, (float)note_w, (float)note_h, (pl_rect2df) {x, y, x + note_w, y + note_h});
		}
	}
	if(nov)
	{
		target.overlays = ovs;
		target.num_overlays = nov;
	}
	// The Control Center, over the picture, sliding in and out.
	struct pl_overlay_part cc_part[2], cover_part[1];
	struct pl_overlay cc_ov[2];
	if((cc_visible || cc_warm) && swf.fbo)
	{
		int tw = swf.fbo->params.w, th = swf.fbo->params.h;
		cc_refresh(gpu, tw, th);
		float dy = 0;
		if((cc_warm || cc_slide(&dy)) && cc_tex && cc_tex->params.w == tw && cc_tex->params.h == th)
		{
			cc_part[0] = (struct pl_overlay_part) {
				.src = {0, 0, (float)tw, (float)th},
				.dst = {0, dy, (float)tw, (float)th + dy},
			};
			// Sliding: the shade's top row fills the gap above it.
			cc_part[1] = (struct pl_overlay_part) {
				.src = {0, 0, (float)tw, 1},
				.dst = {0, 0, (float)tw, dy},
			};
			cc_ov[0] = (struct pl_overlay) {
				.tex = cc_tex,
				.mode = PL_OVERLAY_NORMAL,
				.coords = PL_OVERLAY_COORDS_DST_FRAME,
				.repr = pl_color_repr_rgb,
				.color = pl_color_space_srgb,
				.parts = cc_part,
				.num_parts = dy > 0 ? 2 : 1,
			};
			cc_ov[0].repr.alpha = PL_ALPHA_INDEPENDENT;
			target.overlays = cc_ov;
			target.num_overlays = 1;
			// The question's graph draws itself once, left to right (400 ms): what's
			// still to come is covered, nothing is drawn again.
			float seen = hud_ease(cc_armed_ms, 400);
			if(cc.end_armed && seen < 1)
			{
				float k = cc_list.scale, y = cc_list.oy + 468 * k + dy;
				target.num_overlays = hud_column(gpu, cover_part, &cc_ov[1], 0, HUD_DIALOG,
						(pl_rect2df){ cc_list.ox + (576 + 768 * seen) * k, y, cc_list.ox + 1346 * k, y + 72 * k }) + 1;
				cc_dirty = true; // on a frozen picture too
				SetEvent(frame_event);
			}
		}
	}
	gpu_draw_ns = 0;
	if(have_prev)
	{
		fg_mix.on = true;
		fg_mix.prev = &pimg;
		fg_mix.prev_sig = prev_sig;
		fg_mix.cur_sig = sig;
		fg_mix.t = t;
	}
	bool drawn = draw_picture(&img, &target);
	fg_mix.on = false;
	// Timers report the previous run of each pass; 0 means no timer support.
	last_gpu_ms = gpu_draw_ns ? gpu_draw_ns / 1e6 : -1;
	if(gpu_draw_ns)
	{
		static double pass_log_at;
		double t = now_ms();
		pass_frames++;
		if(!pass_log_at)
			pass_log_at = t + 10000.0; // first one 10 s in, then every 30 s
		else if(t >= pass_log_at)
		{
			pass_log_top();
			pass_log_at = t + 30000.0;
		}
	}
	if(!drawn)
	{
		// Never present an undrawn image: draw it again the simplest way.
		render_failures++;
		pl_render_image(renderer, &img, &target, &pl_render_fast_params);
	}
	present_submitted_ms = now_ms();
	pl_swapchain_submit_frame(swapchain);
	pl_swapchain_swap_buffers(swapchain);
	pl_unmap_avframe(gpu, &img);
	if(have_prev)
		pl_unmap_avframe(gpu, &pimg);
	return true;
}

static double now_ms(void)
{
	static LARGE_INTEGER f;
	LARGE_INTEGER c;
	if(!f.QuadPart)
		QueryPerformanceFrequency(&f);
	QueryPerformanceCounter(&c);
	return (double)c.QuadPart * 1000.0 / (double)f.QuadPart;
}

// Render thread, while the stream's window is still hidden: draw the picture and
// the Control Center once each, so neither is slow the first time it's seen.
static void cc_get_ready(AVFrame *f)
{
	double t0 = now_ms();
	AcquireSRWLockExclusive(&cc_lock);
	bool busy = cc_visible;
	if(!busy)
	{
		cc_open(&cc);
		cc_relayout();
	}
	ReleaseSRWLockExclusive(&cc_lock);
	bool ok = present_ex(NULL, 0, f, 0, 1.0f);
	for(cc_warm = 1; ok && !busy && cc_warm <= 2; cc_warm++)
		ok = present_ex(NULL, 0, f, 0, 1.0f);
	cc_warm = 0;
	fprintf(stderr, "[psrelay] Control Center %s before the stream is shown (%.0f ms)\n", ok && !busy ? "ready" : "not made ready", now_ms() - t0);
}

// Sub-millisecond waits for frame pacing (Sleep() alone rounds up to ~1-15 ms).
static void wait_until(double target_ms)
{
	static HANDLE timer;
	if(!timer)
		timer = CreateWaitableTimerExW(NULL, NULL, 0x00000002 /* HIGH_RESOLUTION */, TIMER_ALL_ACCESS);
	double left = target_ms - now_ms();
	// The high-resolution timer wakes within ~0.5 ms, so only the last
	// ~0.4 ms is spent spinning (was up to ~1.2 ms per frame: needless CPU
	// time, heat and battery on a laptop).
	if(left > 0.6 && timer)
	{
		LARGE_INTEGER due;
		due.QuadPart = -(LONGLONG)((left - 0.4) * 10000.0); // 100 ns units, relative
		SetWaitableTimer(timer, &due, 0, NULL, NULL, FALSE);
		WaitForSingleObject(timer, (DWORD)left + 5);
	}
	while(now_ms() < target_ms)
		YieldProcessor();
}

static bool is_keyframe(const AVFrame *f)
{
	return (f->flags & AV_FRAME_FLAG_KEY) || f->pict_type == AV_PICTURE_TYPE_I;
}

// FFmpeg's warnings while a frame decodes say when it is being decoded against
// a picture that never arrived (the smears after a loss). They're logged as
// before, and mark the frame being decoded as damaged (smart recovery).
static void ffmpeg_log_cb(void *avcl, int level, const char *fmt, va_list vl)
{
	if(level <= AV_LOG_WARNING && fmt)
	{
		static const char *const damage[] = {
			"Could not find ref", "Missing reference", "reference picture missing", "Error constructing the frame RPS",
			"co located POCs unavailable", "error while decoding MB", "concealing", "Invalid reference",
		};
		for(size_t i = 0; i < sizeof(damage) / sizeof(damage[0]); i++)
			if(strstr(fmt, damage[i]))
			{
				decode_damage = true;
				break;
			}
	}
	av_log_default_callback(avcl, level, fmt, vl);
}

// Latency boost: Windows' multimedia scheduler (MMCSS, "Games" task) runs
// this thread ahead of ordinary work, so it isn't held up when the PC is busy.
// avrt.dll is loaded on demand: nothing to link.
static void boost_thread(const char *what)
{
	if(!cfg.boost)
		return;
	typedef HANDLE (WINAPI *AvSet)(LPCWSTR, LPDWORD);
	static AvSet set;
	if(!set)
	{
		HMODULE m = LoadLibraryW(L"avrt.dll");
		set = m ? (AvSet)(void *)GetProcAddress(m, "AvSetMmThreadCharacteristicsW") : NULL;
	}
	DWORD idx = 0;
	if(!set || !set(L"Games", &idx))
	{
		SetThreadPriority(GetCurrentThread(), THREAD_PRIORITY_ABOVE_NORMAL);
		fprintf(stderr, "[psrelay] %s thread: above-normal priority (no MMCSS)\n", what);
	}
}

// For libchiaki's own threads, from their callbacks: once per thread (audio
// and video may come on the same one).
static void boost_once(const char *what)
{
	static _Thread_local bool done;
	if(done)
		return;
	done = true;
	boost_thread(what);
}

static double taken_arrived_ms; // render thread: arrival time of the picture it holds
static LatTimes taken_lat;      // render thread: its latency timestamps

static ChiakiFfmpegFrame take_latest(void)
{
	AcquireSRWLockExclusive(&latest_lock);
	ChiakiFfmpegFrame fr = latest;
	if(fr.frame)
	{
		taken_arrived_ms = latest_arrived_ms;
		taken_damaged = latest_damaged;
		taken_lat = latest_lat;
		taken_lat.taken = now_ms();
	}
	latest.frame = NULL;
	ReleaseSRWLockExclusive(&latest_lock);
	return fr;
}

// The 5 s latency line (render thread): median / 95th percentile / worst per stage.
static void lat_say(LatWindow *w)
{
	char buf[640];
	if(lat_format(w, buf, sizeof(buf), NULL) > 0)
		say("LATENCY %s", buf);
}

// Latency test: a picture that answers a button press reached the screen.
static void lat_test_result(const LatTimes *t)
{
	double to_frame = t->first - t->press, to_screen = t->presented - t->press, pc = t->presented - t->first;
	say("LATTEST press_to_frame_ms=%.1f press_to_screen_ms=%.1f pc_ms=%.1f bytes=%u", to_frame, to_screen, pc, t->bytes);
	static int results;
	static double sum;
	results++;
	sum += to_screen;
	AcquireSRWLockExclusive(&lat_text_lock);
	_snwprintf(lat_text, 255, L"Latency test   \u00B7   press \u2192 picture %.0f ms   (PS5 + network %.0f, this PC %.0f)   \u00B7   average %.0f ms over %d",
			to_screen, to_frame, pc, sum / results, results);
	lat_text[255] = 0;
	ReleaseSRWLockExclusive(&lat_text_lock);
	lat_text_new = true;
}

static DWORD WINAPI render_thread(LPVOID arg)
{
	boost_thread("render");
	(void)arg;
	const double frame_ms = 1000.0 / (cfg.fps > 0 ? cfg.fps : 60);
	double last_stats = now_ms(), last_arrival = 0, last_present = 0, last_due = 0;
	double jitter = 0, wait_sum = 0, draw_ms = 0, last_strip = now_ms();
	double draw_max_ms = 0, shown_gap_max_ms = 0, prev_shown_at = 0; // v1.93, per STATS interval
	int count = 0, waits = 0, slow_draws = 0, count1 = 0, unshown = 0;
	double no_image_since = 0;
	bool rebuilt = false, freeze_noted = false;
	// The first frames after a start or a swapchain rebuild wait for the
	// console's keyframe and the swapchain: hundreds of ms that say nothing
	// about steady latency (v1.29 showed pc_ms=432 before the first picture).
	// (The self-test plays only a few frames: it counts them all.)
	int settle = cfg.test_file ? 0 : 30;
	// Frame generation (v1.94): the last frame shown, kept for the next in-between.
	AVFrame *fg_prev = NULL;
	uint64_t fg_prev_sig = 0, fg_seq = 0;
	double fg_prev_arrival = 0, fg_check_at = 0;
	// v2.22: the last picture shown, for drawing the Control Center again
	// while no new picture arrives (cc_redraw.h). With frame generation on it
	// is fg_prev instead, so at most one decoded picture is held either way.
	AVFrame *last_frame = NULL;
	double cc_redraw_at = 0;
	long cc_redraws = 0;
	// v2.51: PSRelay's screen stays up until pictures come steadily (start_gate.h).
	StartGate start = { .open = cfg.test_file != NULL };
	ChiakiFfmpegFrame start_held = {0}; // the newest picture not shown yet
	static LatWindow latw; // per-frame latency breakdown, 5 s at a time (latency.h)
	while(running)
	{
		WaitForSingleObject(frame_event, 100);
		long long shown_at = last_shown_ms;
		double frozen_ms = shown_at ? now_ms() - (double)shown_at : 0;
		// Frames the PS5 is still sending, whole or not (see picture_watch),
		// counted only while they come at a healthy rate: at least 10 a
		// second over the last second. A stream that fades away (another app
		// on the same PS5, 6 Dec 14:34: 36 Mbps down to a trickle, then nothing
		// after ~30 s) gets no grace and reconnects after FREEZE_LIMIT_MS
		// (v1.72: once nothing at all arrives, after up to SILENCE_RIDE_OUT_MS).
		static long seen_count, seen_ring[10];
		static double seen_at, seen_tick, any_at;
		static int seen_slot;
		long seen_now = psrelay_frames_seen;
		for(int k = 0; k < 10 && now_ms() - seen_tick >= 100.0; k++)
		{
			seen_tick = now_ms() - seen_tick > 1000.0 ? now_ms() : seen_tick + 100.0;
			seen_slot = (seen_slot + 1) % 10;
			seen_ring[seen_slot] = 0;
		}
		if(seen_now != seen_count)
		{
			seen_ring[seen_slot] += seen_now - seen_count;
			seen_count = seen_now;
			any_at = now_ms(); // any frame at all, whole or not (picture_watch's silence)
			long last_second = 0;
			for(int k = 0; k < 10; k++)
				last_second += seen_ring[k];
			if(last_second >= 10)
				seen_at = now_ms();
		}
		static PictureWatch pwatch;
		static double starved_noted;
		double was_silent = pwatch.silent_from, was_back = pwatch.back_at;
		int pw = session_running ? picture_watch(&pwatch, now_ms(), (double)last_video_in_ms, seen_at, any_at,
				(double)shown_at, FREEZE_LIMIT_MS, FREEZE_ARRIVING_LIMIT_MS, SILENCE_RIDE_OUT_MS) : PW_NONE;
		if(pwatch.silent_from > 0.0 && was_silent <= 0.0)
			fprintf(stderr, "[psrelay] nothing from the PS5 for %.1f s: keeping the session through up to %.0f s of silence (the link may be blacked out; uplink: %ld resends unacknowledged for %.1f s)\n",
					(now_ms() - pwatch.silent_from) / 1000.0, SILENCE_RIDE_OUT_MS / 1000.0, (long)psrelay_link_resends_since_ack, uplink_ack_quiet_ms() / 1000.0);
		else if(pwatch.silent_from <= 0.0 && was_silent > 0.0)
			fprintf(stderr, "[psrelay] frames from the PS5 again after %.1f s of silence%s\n", pwatch.last_silence_ms / 1000.0,
					pwatch.back_at != was_back ? ": asking for a keyframe once they arrive steadily" : "");
		bool arriving = now_ms() - (double)last_video_in_ms < 1000.0 || now_ms() - seen_at < 1000.0;
		// v1.93: the uplink, about every 100 ms (two reads, no work for the
		// stream). A one-way blackout (frames still arriving, nothing sent
		// from here acknowledged) looks nothing like the PS5 going to rest
		// (acks normal until its "Server shutting down").
		if(session_running)
		{
			static bool uplink_noted;
			static double uplink_from;
			long quiet = uplink_ack_quiet_ms(), resends = psrelay_link_resends_since_ack;
			stat_max(&stat_uplink_quiet_ms, quiet);
			stat_max(&stat_uplink_resends, resends);
			if(last_video_in_ms > 0)
				stat_max(&stat_rx_gap_ms, (long)(now_ms() - (double)last_video_in_ms));
			if(!uplink_noted && resends >= 3 && quiet >= 2000)
			{
				uplink_noted = true;
				uplink_from = now_ms() - quiet;
				fprintf(stderr, "[psrelay] uplink: nothing sent from here acknowledged by the PS5 for %.1f s (%ld resends); %s\n",
						quiet / 1000.0, resends, arriving ? "its frames still arrive (one-way: this side to the PS5)" : "nothing arrives from it either (both ways)");
			}
			else if(uplink_noted && resends == 0)
			{
				uplink_noted = false;
				fprintf(stderr, "[psrelay] uplink: the PS5 acknowledges again after %.1f s\n", (now_ms() - uplink_from) / 1000.0);
			}
		}
		if(pw == PW_ASK)
		{
			if(frozen_ms > FREEZE_LIMIT_MS && !freeze_noted && pwatch.back_at <= (double)shown_at)
			{
				freeze_noted = true;
				fprintf(stderr, "[psrelay] no new picture for %d s, but the PS5 is still sending frames: asking for keyframes (up to %d s before reconnecting)\n",
						FREEZE_LIMIT_MS / 1000, FREEZE_ARRIVING_LIMIT_MS / 1000);
			}
			else if(now_ms() - starved_noted > 5000.0)
			{
				starved_noted = now_ms();
				fprintf(stderr, "[psrelay] frames arrive but none can be decoded (lost or missing their reference) for %.1f s: asking for a keyframe\n",
						(now_ms() - (double)last_video_in_ms) / 1000.0);
			}
			want_idr = true; // the decode thread sends it, at most once a second, even with no frame to decode
			WakeConditionVariable(&dq_cond);
		}
		else if(pw == PW_RECONNECT && !blocked_but_there())
			// (last_shown_ms is when a decoded picture last arrived: frames
			// that arrive but can't be shown, e.g. while minimised, aren't a freeze)
		{
			if(pwatch.silent_from > 0.0)
				fprintf(stderr, "[psrelay] nothing from the PS5 for %.0f s: reconnecting\n", (now_ms() - pwatch.silent_from) / 1000.0);
			else
				fprintf(stderr, "[psrelay] no new picture for %.0f s%s: reconnecting\n", frozen_ms / 1000.0,
						arriving ? " (keyframes asked for didn't bring it back)" : ", and no video arriving");
			end_by_set(pwatch.silent_from > 0.0 ? "engine: nothing from the PS5" : "engine: picture froze");
			engine_quit(2, "The picture froze: no new frames from the PS5 for a few seconds");
			break;
		}
		ChiakiFfmpegFrame fr = take_latest();
		if(!fr.frame && start_held.frame && start_late(&start, now_ms()))
		{
			fr = start_held; // nothing newer came: show the one there is
			start_held.frame = NULL;
		}
		if(!fr.frame)
		{
			// No new picture. The Control Center is drawn over the picture, so
			// on a frozen stream it opened but never appeared: draw it again
			// over the last picture (v2.22). Not the freeze guard: a frozen
			// stream still reconnects on time with the menu open.
			AVFrame *redraw_src = last_frame ? last_frame : fg_prev;
			if(cfg.test_freeze_cc && frames_rendered >= 3 && !cc_visible && !cc_redraws && now_ms() - last_present > 300.0)
				cc_set_open(true); // test: the stream has frozen; open the menu
			if(redraw_src && frames_rendered > 0 && !IsIconic(hwnd)
					&& ((atomic_load(&ps5_blocked) && atomic_load(&note_new)) // its note, over the last picture
						|| cc_redraw_needed(cc_visible, atomic_load(&cc_dirty), cc_closing, now_ms() - cc_anim_t0, now_ms() - last_present, frame_ms)))
			{
				wait_until(cc_redraw_due(cc_redraw_at, frame_ms)); // at most one a frame time
				if(present_ex(NULL, 0, redraw_src, 0, 1.0f))
				{
					cc_redraws++;
					if(cc_redraws == 1)
						fprintf(stderr, "[psrelay] %s drawn over the last picture (no new picture for %.1f s)\n", cc_visible ? "Control Center" : "note",
								(now_ms() - last_present) / 1000.0);
				}
				cc_redraw_at = now_ms();
			}
			if(cfg.test_freeze_cc && cc_redraws >= 1 && now_ms() - cc_anim_t0 > CC_REDRAW_SLIDE_MS)
			{
				bool ok = cc_dump(cfg.test_freeze_cc);
				lat_say(&latw);
				say("TEST_%s frames=%d decode=%s cc_redraws=%ld", ok ? "OK" : "DUMP_FAILED", frames_rendered, hw_decode ? "hw" : "sw", cc_redraws);
				engine_quit(ok ? 0 : 3, "test finished");
				break;
			}
			continue;
		}
		last_shown_ms = (long long)now_ms(); // a new picture arrived (freeze guard)
		if(freeze_noted)
		{
			freeze_noted = false;
			fprintf(stderr, "[psrelay] picture back after %.1f s without a reconnect\n", frozen_ms / 1000.0);
		}


		// How evenly frames arrive: deviation from the expected interval,
		// smoothed. Measured on when each picture came off the network (v1.57):
		// this thread's own wake-up time also carried its present/vsync stalls,
		// which inflated the jitter and with it the pacing buffer below.
		double arrival = now_ms();
		double net_arrival = taken_arrived_ms > 0 ? taken_arrived_ms : arrival;
		if(last_arrival > 0)
		{
			double dev = fabs((net_arrival - last_arrival) - frame_ms);
			if(dev < 250)
				jitter = jitter * 0.95 + dev * 0.05;
		}
		last_arrival = net_arrival;

		// Smart frame recovery (v1.41: judged frame by frame; see hold_decide).
		static FrameHold fhold; // (also judges a newer frame taken while pacing, below)
		double hold_rtt = live_rtt_ms();
		double hold_cap = cfg.recovery >= 2 ? HOLD_CAP_STRONG : HOLD_CAP_SMART;
		if(cfg.hide_broken)
		{
			if(hold_broken) // a loss seen on another thread (network, decode queue)
			{
				if(!fhold.holding && !fhold.cap_spent)
				{
					fhold.holding = true;
					fhold.since = hold_since;
				}
				hold_broken = false;
			}
			bool ask_idr;
			bool hide = hold_decide(&fhold, taken_damaged, is_keyframe(fr.frame), arrival, frame_ms, hold_cap, hold_rtt, last_loss_ms, &ask_idr);
			if(ask_idr && session_running)
				want_idr = true;
			if(hide)
			{
				frames_hidden++;
				av_frame_free(&fr.frame);
				continue;
			}
		}

		if(cfg.test_cc && frames_rendered == 0)
			cc_get_ready(fr.frame); // the self-test draws it too
		if(!start.open)
		{
			bool first = start.since <= 0;
			if(!start_gate(&start, net_arrival, now_ms(), frame_ms))
			{
				if(first)
				{
					double t0 = now_ms();
					cc_get_ready(fr.frame);
					start_busy(&start, now_ms() - t0);
				}
				av_frame_free(&start_held.frame);
				start_held = fr;
				continue;
			}
			av_frame_free(&start_held.frame);
			fprintf(stderr, "[psrelay] stream shown %.0f ms after its first picture\n", now_ms() - start.since);
		}

		// Adaptive pacing: show frames on a steady rhythm. The buffer is
		// twice the measured jitter, capped at 3/4 of a frame, so on a steady
		// network it's zero and nothing is added.
		// Pacing only helps with mailbox: FIFO modes already wait for the
		// refresh (pacing on top waited twice), and immediate shows frames the
		// moment they're drawn (spacing them out only adds delay).
		// The rhythm is the previous frame's due time + one frame (v1.57). It
		// was the time the previous present() returned, which includes drawing
		// and the swap: each wait then grew by that much and settled at the
		// cap, adding 2x jitter to every frame on a steady network.
		double due = arrival;
		if(cfg.pacing_adaptive && present_mode_used == VK_PRESENT_MODE_MAILBOX_KHR && last_due > 0)
		{
			double cap = fmin(jitter * 2.0, frame_ms * 0.75);
			double target = last_due + frame_ms;
			if(target > arrival + cap)
				target = arrival + cap;
			if(target > arrival + 0.5)
			{
				due = target;
				wait_until(target);
				wait_sum += target - arrival;
				waits++;
				ChiakiFfmpegFrame newer = take_latest();
				if(newer.frame) // a newer frame arrived meanwhile: never show a stale one
				{
					av_frame_free(&fr.frame);
					superseded++;
					fr = newer;
					// Its own arrival time (v2.17): keeping the dropped frame's
					// made the next one look a frame late, so jitter (and the
					// pacing buffer) crept up and frame generation saw a gap.
					if(taken_arrived_ms > 0)
						net_arrival = taken_arrived_ms;
					last_arrival = net_arrival;
					// Smart recovery judges this one too (v1.56): before, a damaged
					// frame taken here was shown without being checked.
					if(cfg.hide_broken)
					{
						bool ask_idr;
						if(hold_decide(&fhold, taken_damaged, is_keyframe(fr.frame), now_ms(), frame_ms, hold_cap, hold_rtt, last_loss_ms, &ask_idr))
						{
							if(ask_idr && session_running)
								want_idr = true;
							frames_hidden++;
							av_frame_free(&fr.frame);
							continue;
						}
						if(ask_idr && session_running)
							want_idr = true;
					}
				}
			}
		}

		// Frame generation (v1.94, framegen.h): the in-between of the last
		// frame and this one now, this one itself half a frame later. Not
		// after a gap (a held or lost frame), and not under the Control Center.
		bool iconic = IsIconic(hwnd); // asked once a frame (v2.16)
		bool fg_blend = fg_should_blend(fg_state, fg_prev != NULL, fg_prev_arrival, net_arrival, frame_ms, nav_mode)
				&& (cfg.test_file || !iconic);
		uint64_t fg_sig = ++fg_seq;
		fg_gpu_ms = -1;
		if(fg_blend)
		{
			double blended_at = now_ms();
			if(present_ex(fg_prev, fg_prev_sig, fr.frame, fg_sig, FG_MID))
			{
				fg_generated++;
				fg_generated_total++;
				fg_gpu_ms = last_gpu_ms;
			}
			wait_until(fg_real_due(blended_at, frame_ms));
		}

		if(frames_rendered == 0)
			SendMessageW(hwnd, WM_APP + 1, 0, 0);
		// Minimised: nothing can be seen, so draw nothing (saves the GPU's
		// work and power). Frames still decode, so the picture is current the
		// moment the window comes back.
		else if(!cfg.test_file && iconic)
		{
			av_frame_free(&fr.frame);
			continue;
		}
		taken_lat.present = now_ms();
		// With frame generation on, the frame goes through the mixer too (the
		// last one weighs nothing): it's kept upscaled for the next in-between.
		bool fg_cache = fg_state == FG_ON && fg_prev && !nav_mode;
		bool shown = present_ex(fg_cache ? fg_prev : NULL, fg_prev_sig, fr.frame, fg_sig, 1.0f);
		last_present = now_ms();
		taken_lat.submitted = present_submitted_ms;
		taken_lat.presented = last_present;
		last_due = due;
		// The swapchain keeps giving no image while the window is on screen:
		// nothing reaches the display (a black or frozen stream while frames
		// still arrive). Resize it after 1 s, rebuild it after 3 s.
		if(shown || !no_image || iconic || !IsWindowVisible(hwnd))
			no_image_since = 0;
		else if(!no_image_since)
			no_image_since = last_present;
		else if(last_present - no_image_since > 3000 && !rebuilt)
		{
			fprintf(stderr, "[psrelay] nothing could be shown for 3 s: rebuilding the swapchain\n");
			pl_swapchain_destroy(&swapchain);
			if(!create_swapchain())
			{
				engine_quit(3, "The stream window stopped accepting pictures (graphics driver)");
				av_frame_free(&fr.frame);
				break;
			}
			rebuilt = true;
			settle = 30;
			no_image_since = 0;
		}
		else if(last_present - no_image_since > 1000 && !resized)
		{
			RECT cr;
			GetClientRect(hwnd, &cr);
			win_w = cr.right - cr.left;
			win_h = cr.bottom - cr.top;
			resized = true;
		}
		if(shown)
		{
			rebuilt = false;
			double pc = last_present - taken_arrived_ms;
			if(settle > 0)
				settle--;
			else
			{
				if(taken_arrived_ms > 0 && pc >= 0 && pc < 1000)
					pc_ms_avg = pc_ms_avg ? pc_ms_avg * 0.95 + pc * 0.05 : pc;
				lat_add(&latw, &taken_lat);
			}
			if(cfg.latency_test)
			{
				lat_csv_frame(&taken_lat, true);
				if(taken_lat.press > 0)
					lat_test_result(&taken_lat);
			}
		}
		else
			unshown++;
		// GPU too slow for the chosen upscaler (e.g. "enhanced" at 60 fps on
		// a laptop's integrated graphics)? Drawing would fall behind: step
		// down one level, once per level. Only on real GPU timings: the time
		// present() takes includes waiting for vsync, which isn't slowness.
		// While the Control Center is open its own drawing is the menu's cost,
		// not the upscaler's, and it must not step the upscaling down for the rest of the stream (v1.57).
		if(nav_mode)
			slow_draws = 0;
		else if(last_gpu_ms >= 0)
		{
			double frame_gpu_ms = last_gpu_ms + (fg_gpu_ms > 0 ? fg_gpu_ms : 0); // v1.94: with its in-between
			draw_ms = draw_ms * 0.9 + frame_gpu_ms * 0.1;
			if(last_gpu_ms > draw_max_ms)
				draw_max_ms = last_gpu_ms; // v1.93: the slowest frame to draw in this STATS interval
		}
		// v1.93: the longest wait between two pictures on screen (a stutter
		// the average fps hides).
		if(shown)
		{
			if(prev_shown_at > 0 && last_present - prev_shown_at > shown_gap_max_ms)
				shown_gap_max_ms = last_present - prev_shown_at;
			prev_shown_at = last_present;
		}
		// Slow drawing must last: about 3 s of slow frames in a row (a fast
		// frame starts the count again, below). It used to add up every slow
		// frame of the whole stream, so a stream drawing near the limit lost
		// FSR after a few minutes without a word (2 Dec, v1.50).
		static StepUp step_back;
		static int step_ups;
		int step = step_down(!cfg.test_file && !nav_mode && last_gpu_ms >= 0, upscale_level, fg_state == FG_ON, draw_ms, frame_ms, cfg.fps, &slow_draws);
		if(step != STEP_NONE)
		{
			if(step == STEP_FRAME_GEN_OFF)
			{
				// Frame generation goes first: it's the extra the player added,
				// and a picture that can't keep up stutters worse than 30 fps.
				fg_state = FG_GPU_TOO_SLOW;
				av_frame_free(&fg_prev);
				fprintf(stderr, "[psrelay] drawing took %.1f ms of a %.1f ms frame with frame generation: frame generation off for this stream\n",
						draw_ms, frame_ms);
				say("NOTICE Your graphics chip couldn't keep up with frame generation, so PSRelay turned it off for this stream.");
			}
			else if(upscale_level == 3 && cfg.clarity && !hdr_plan.hdr)
			{
				// Clarity goes before FSR itself, and stays off for this stream.
				cfg.clarity = false;
				fsr_rebuild = true;
				fprintf(stderr, "[psrelay] drawing took %.1f ms of a %.1f ms frame with Clarity: Clarity off for this stream\n",
						draw_ms, frame_ms);
				say("NOTICE Your graphics chip couldn't keep up with Clarity, so PSRelay turned it off for this stream.");
			}
			else
			{
				const char *was_name = upscale_name(upscale_level);
				set_upscale(lower_upscale(upscale_level));
				fprintf(stderr, "[psrelay] drawing took %.1f ms of a %.1f ms frame: upscaling lowered to %s\n",
						draw_ms, frame_ms, upscale_name(upscale_level));
				say("NOTICE Your graphics chip couldn't keep up with %s, so PSRelay uses %s for now.",
						was_name, upscale_name(upscale_level));
			}
			draw_ms = 0;
			step_back = (StepUp){0};
		}
		else if(upscale_level < cfg.upscale && step_ups < 2 && !cfg.test_file && !nav_mode && last_gpu_ms >= 0 && step_up(&step_back, draw_ms, cfg.fps))
		{
			step_ups++; // twice at most, so it can't go back and forth all evening
			fprintf(stderr, "[psrelay] drawing is fast again (%.1f ms, %.1f after the step down): upscaling back to %s\n",
					draw_ms, step_back.slow_ms, upscale_name(cfg.upscale));
			set_upscale(cfg.upscale);
			say("NOTICE Your graphics chip is fast again, so PSRelay is back to %s.", upscale_name(upscale_level));
			draw_ms = 0;
			step_back = (StepUp){0};
		}
		// Only frames that reached the screen count (fps, first frame, tests).
		int n = frames_rendered;
		if(shown)
		{
			n = ++frames_rendered;
			if(n == 1)
			{
				say("FIRST_FRAME %dx%d decode=%s", fr.frame->width, fr.frame->height, hw_decode ? "hw" : "sw");
				if(psrelay_link_measured) // for the next reconnect (known_link)
					say("LINK %u %u %llu", (unsigned)session.mtu_in, (unsigned)session.mtu_out, (unsigned long long)session.rtt_us);
				log_sizes("first frame", win_w, win_h);
				fprintf(stderr, "[psrelay] present mode: %s (asked for %s)\n", present_mode_name(present_mode_used),
						cfg.present_immediate ? "immediate" : "mailbox");
				fg_display_hz = disp_refresh_hz;
				fg_state = fg_mode(cfg.frame_gen, fg_display_hz, cfg.fps);
				fg_check_at = last_present + 5000.0;
				if(cfg.frame_gen)
					fprintf(stderr, "[psrelay] frame generation: %s (screen %.0f Hz, stream %d fps%s)\n", fg_mode_name(fg_state),
							fg_display_hz, cfg.fps, fg_state == FG_ON ? ": an in-between picture after each frame, which is shown half a frame later" : "");
				fprintf(stderr, "[psrelay] upscaling: %s, overlay: %s\n",
						upscale_name(upscale_level),
						strip_mode == 1 ? "top" : strip_mode == 2 ? "side" : "off");
				if(cfg.upscale_to > 0)
					fprintf(stderr, "[psrelay] upscale to %dp: FSR upscales straight to the %dx%d window\n", cfg.upscale_to, (int)win_w, (int)win_h);
				// How the stream tags its colours (untagged or mis-tagged
				// video looks washed out or crushed).
				fprintf(stderr, "[psrelay] picture: %s, range %s, matrix %s, primaries %s, transfer %s\n",
						av_get_pix_fmt_name((enum AVPixelFormat)fr.frame->format),
						av_color_range_name(fr.frame->color_range) ? av_color_range_name(fr.frame->color_range) : "?",
						av_color_space_name(fr.frame->colorspace) ? av_color_space_name(fr.frame->colorspace) : "?",
						av_color_primaries_name(fr.frame->color_primaries) ? av_color_primaries_name(fr.frame->color_primaries) : "?",
						av_color_transfer_name(fr.frame->color_trc) ? av_color_transfer_name(fr.frame->color_trc) : "?");
			}
			count++;
			count1++;
		}
		double secs1 = (last_present - last_strip) / 1000.0;
		if(secs1 >= 1.0)
		{
			uint64_t b1 = (uint64_t)InterlockedExchange64(&video_bytes_1s, 0);
			cc_live(count1 / secs1, b1 * 8.0 / secs1 / 1e6, live_rtt_ms(),
					(int)net_lost, (int)local_dropped, draw_ms, ps_target_kbps());
			count1 = 0;
			// The PS5 changing its target by more than a fifth: worth a log line
			// (2 Dec: it dropped after a loss burst and never came back up).
			static int logged_target;
			int tgt = ps_target_kbps();
			if(tgt > 0 && (logged_target == 0 || tgt > logged_target * 1.2 || tgt < logged_target * 0.8))
			{
				fprintf(stderr, "[psrelay] PS5 target bitrate %d -> %d kbps (asked for %d)\n", logged_target, tgt, cfg.bitrate_kbps);
				logged_target = tgt;
			}
			if(cfg.exp_bitrate_nudge && session_running)
				bitrate_nudge_tick(tgt);
			last_strip = last_present;
		}
		if(cfg.frame_gen && fg_check_at > 0 && last_present >= fg_check_at && (fg_state == FG_ON || fg_state == FG_DISPLAY_TOO_SLOW))
		{
			fg_check_at = last_present + 5000.0;
			double hz = disp_refresh_hz; // read by the window thread (v2.17)
			FgMode m = fg_mode(true, hz, cfg.fps);
			if(m != fg_state)
			{
				fprintf(stderr, "[psrelay] frame generation: %s (screen now %.0f Hz)\n", fg_mode_name(m), hz);
				fg_state = m;
				fg_display_hz = hz;
				if(m != FG_ON)
					av_frame_free(&fg_prev);
			}
		}
		double secs = (last_present - last_stats) / 1000.0;
		if(secs >= 5.0)
		{
			// One line every 5 s for PSRelay's stream summary and the log.
			double mbps = 0, loss = 0, rtt = 0;
			if(session_running)
			{
				// What actually arrived since the last line (libchiaki's own
				// figure only updates when the PS5 sends a quality report).
				uint64_t bytes = (uint64_t)InterlockedExchange64(&video_bytes, 0);
				mbps = secs > 0 ? bytes * 8.0 / secs / 1e6 : 0;
				loss = session.stream_connection.congestion_control.packet_loss;
				rtt = live_rtt_ms();
			}
			// A sudden rise in drawing time with no change in the picture (seen
			// on v1.29: 4.5 -> 10.6 ms and staying there) says something else
			// changed: name what was active, so the log can tell which.
			static double prev_draw;
			if(prev_draw > 0 && draw_ms > prev_draw * 1.6 && draw_ms - prev_draw > 3.0)
				fprintf(stderr, "[psrelay] drawing time rose from %.1f to %.1f ms (upscaling %s, overlay %s, Control Center %s, picture %dx%d to %dx%d)\n",
						prev_draw, draw_ms, upscale_name(upscale_level),
						strip_mode == 1 ? "top" : strip_mode == 2 ? "side" : "off", nav_mode ? "open" : "closed",
						fr.frame->width, fr.frame->height, win_w, win_h);
			if(draw_ms > 0)
				prev_draw = draw_ms;
			say("STATS fps=%.1f mbps=%.1f loss=%.4f lost=%d net_lost=%d local_drop=%d rtt_ms=%.1f decode=%s res=%dx%d jitter_ms=%.1f pacing_ms=%.1f fec_fail=%d hidden=%d draw_ms=%.1f upscale=%d skipped=%d superseded=%d unshown=%d decode_ms=%.1f pc_ms=%.1f audio_underrun=%ld audio_drop=%ld audio_q_ms=%.0f overlay=%d nav=%d out_h=%d ps_target=%d audio_target_ms=%ld audio_gap_max_ms=%ld audio_q_min_ms=%ld audio_concealed=%ld audio_late=%ld video_late=%llu rtt_start_ms=%.1f loss_held=%ld loss_sent=%ld idr_asked=%d frames_seen=%ld asked_kbps=%d decode_max_ms=%ld draw_max_ms=%.1f shown_gap_max_ms=%.0f rx_gap_max_ms=%ld uplink_quiet_max_ms=%ld uplink_resends_max=%ld generated=%ld",
					count / secs, mbps, loss, (int)net_lost + (int)local_dropped, (int)net_lost, (int)local_dropped, rtt, hw_decode ? "hw" : "sw", fr.frame->width, fr.frame->height,
					jitter, waits ? wait_sum / waits : 0.0, (int)fec_failures, (int)frames_hidden, draw_ms, upscale_level, map_failures + render_failures, (int)superseded, unshown, decode_ms_avg, pc_ms_avg, (long)audio_underruns, (long)audio_dropped, audio_queue_ms_avg, (int)strip_mode, nav_mode ? 1 : 0, 0 /* out_h: kept for old log readers (no separate 2K/4K picture since v1.51) */, ps_target_kbps(), (long)audio_target_now,
					(long)InterlockedExchange(&audio_gap_max_ms, 0), (long)InterlockedExchange(&audio_q_min_ms, -1), (long)psrelay_audio_concealed, (long)psrelay_audio_late,
					(unsigned long long)(session_running ? session.stream_connection.takion.psrelay_video_late : 0), session_running ? session.rtt_us / 1000.0 : 0.0, (long)psrelay_loss_held, (long)psrelay_loss_reported, (int)idr_requests, (long)psrelay_frames_seen,
					cfg.bitrate_kbps, (long)InterlockedExchange(&stat_decode_max_ms, 0), draw_max_ms, shown_gap_max_ms,
					(long)InterlockedExchange(&stat_rx_gap_ms, 0), (long)InterlockedExchange(&stat_uplink_quiet_ms, 0), (long)InterlockedExchange(&stat_uplink_resends, 0), fg_generated);
			fg_generated = 0;
			draw_max_ms = 0;
			shown_gap_max_ms = 0;
			lat_say(&latw);
			count = 0;
			waits = 0;
			wait_sum = 0;
			last_stats = last_present;
		}
		if(cfg.test_cc && n == 1)
			cc_set_open(true);
		if(cfg.test_frames && n >= cfg.test_frames)
		{
			lat_say(&latw);
			// With frame generation, the dump is the in-between of the last two frames.
			bool ok = !cfg.test_dump || dump_frame_mix(fg_state == FG_ON ? fg_prev : NULL, fr.frame, cfg.test_dump);
			if(cfg.test_cc)
				ok = ok && cc_dump(cfg.test_cc);
			say("TEST_%s frames=%d decode=%s generated=%ld", ok ? "OK" : "DUMP_FAILED", n, hw_decode ? "hw" : "sw", fg_generated_total);
			av_frame_free(&fr.frame);
			engine_quit(ok ? 0 : 3, "test finished");
			break;
		}
		if(fg_state == FG_ON && shown && !nav_mode)
		{
			// kept for the next in-between (one decoded picture, no copy)
			av_frame_free(&fg_prev);
			fg_prev = fr.frame;
			fr.frame = NULL;
			fg_prev_sig = fg_sig;
			fg_prev_arrival = net_arrival;
			av_frame_free(&last_frame); // fg_prev is now the last picture shown
		}
		else if(shown && fr.frame)
		{
			// Kept for drawing the Control Center again on a frozen picture.
			// A stale fg_prev (the menu was open) is let go: frame generation
			// never blends across that gap anyway (fg_should_blend).
			av_frame_free(&fg_prev);
			av_frame_free(&last_frame);
			last_frame = fr.frame;
			fr.frame = NULL;
		}
		av_frame_free(&fr.frame);
	}
	av_frame_free(&start_held.frame);
	av_frame_free(&last_frame);
	av_frame_free(&fg_prev);
	return 0;
}

// ---------------------------------------------------------------------------
// Latency test: per-frame CSV (v1.71). Rows go into a ring under a lock (a
// few hundred bytes a frame, no I/O on the stream's threads); a low-priority
// thread writes them out once a second, so a crash loses at most a second.
//   kind,t_s,net,queue,decode,wait,pace,draw,swap,total,bytes,press_to_frame,press_to_screen
// kind: frame (shown), superseded (decoded but replaced before it was
// shown), press (a button sent to the PS5). Times in ms, t_s since the
// first row.
// ---------------------------------------------------------------------------
typedef struct { char kind; double t; float st[LAT_STAGES]; uint32_t bytes; float to_frame, to_screen; } LatRow;
#define LAT_ROWS 8192
static LatRow lat_rows[LAT_ROWS];
static int lat_row_head, lat_row_len, lat_row_lost;
static SRWLOCK lat_row_lock = SRWLOCK_INIT;
static HANDLE lat_writer;
static atomic_bool lat_writer_stop; // set once the picture threads have finished

static void lat_row_push(const LatRow *r)
{
	AcquireSRWLockExclusive(&lat_row_lock);
	if(lat_row_len < LAT_ROWS)
	{
		lat_rows[(lat_row_head + lat_row_len) % LAT_ROWS] = *r;
		lat_row_len++;
	}
	else
		lat_row_lost++;
	ReleaseSRWLockExclusive(&lat_row_lock);
}

static void lat_csv_press(double t)
{
	if(!lat_writer)
		return;
	LatRow r = { .kind = 'p', .t = t };
	lat_row_push(&r);
}

static void lat_csv_frame(const LatTimes *t, bool shown)
{
	if(!lat_writer)
		return;
	LatRow r = { .kind = shown ? 'f' : 's', .t = t->first, .bytes = t->bytes };
	if(shown)
		lat_stages(t, r.st); // (all zero if they don't make sense)
	else
	{
		r.st[LAT_NET] = (float)(t->complete - t->first);
		r.st[LAT_QUEUE] = (float)(t->dec_start - t->complete);
		r.st[LAT_DECODE] = (float)(t->decoded - t->dec_start);
	}
	if(shown && t->press > 0)
	{
		r.to_frame = (float)(t->first - t->press);
		r.to_screen = (float)(t->presented - t->press);
	}
	lat_row_push(&r);
}

static DWORD WINAPI lat_writer_thread(LPVOID arg)
{
	FILE *fp = (FILE *)arg;
	static LatRow batch[LAT_ROWS];
	double t0 = 0;
	int lost_written = 0;
	fprintf(fp, "kind,t_s,net,queue,decode,wait,pace,draw,swap,total,bytes,press_to_frame,press_to_screen\n");
	for(;;)
	{
		bool last = lat_writer_stop;
		AcquireSRWLockExclusive(&lat_row_lock);
		int n = lat_row_len;
		for(int i = 0; i < n; i++)
			batch[i] = lat_rows[(lat_row_head + i) % LAT_ROWS];
		lat_row_head = (lat_row_head + n) % LAT_ROWS;
		lat_row_len = 0;
		int lost = lat_row_lost;
		ReleaseSRWLockExclusive(&lat_row_lock);
		for(int i = 0; i < n; i++)
		{
			const LatRow *r = &batch[i];
			if(!t0)
				t0 = r->t;
			const char *kind = r->kind == 'f' ? "frame" : r->kind == 's' ? "superseded" : "press";
			if(r->kind == 'p')
				fprintf(fp, "%s,%.4f,,,,,,,,,,,\n", kind, (r->t - t0) / 1000.0);
			else
			{
				fprintf(fp, "%s,%.4f", kind, (r->t - t0) / 1000.0);
				for(int k = 0; k < LAT_STAGES; k++)
					fprintf(fp, ",%.2f", r->st[k]);
				fprintf(fp, ",%u,", r->bytes);
				if(r->to_screen > 0)
					fprintf(fp, "%.1f,%.1f", r->to_frame, r->to_screen);
				else
					fputc(',', fp);
				fputc('\n', fp);
			}
		}
		if(lost > lost_written)
		{
			fprintf(fp, "# %d rows not written (the writer fell behind)\n", lost - lost_written);
			lost_written = lost;
		}
		fflush(fp);
		if(last)
			break;
		for(int i = 0; i < 20 && !lat_writer_stop; i++)
			Sleep(50);
	}
	fclose(fp);
	return 0;
}

static void lat_csv_start(void)
{
	if(!cfg.latency_test || !cfg.latency_csv[0])
		return;
	FILE *fp = fopen(cfg.latency_csv, "w");
	if(!fp)
	{
		fprintf(stderr, "[psrelay] latency test: couldn't write %s\n", cfg.latency_csv);
		return;
	}
	lat_writer = CreateThread(NULL, 0, lat_writer_thread, fp, 0, NULL);
	if(lat_writer)
	{
		SetThreadPriority(lat_writer, THREAD_PRIORITY_BELOW_NORMAL);
		fprintf(stderr, "[psrelay] latency test: per-frame timings to %s\n", cfg.latency_csv);
	}
	else
		fclose(fp);
}

// ---------------------------------------------------------------------------
// Session (libchiaki)
// ---------------------------------------------------------------------------
// libchiaki can log the same line for every frame (e.g. "reporting corrupt
// frame(s)" through a freeze: 49,000 lines in one run). Per kind of line (its
// first 28 characters) at most 3 a second; the rest are counted and summed up.
#define LOG_KINDS 16
static struct { char key[29]; double window; int shown, dropped; } log_kinds[LOG_KINDS];
static SRWLOCK log_lock = SRWLOCK_INIT;

static void log_cb(ChiakiLogLevel level, const char *msg, void *user)
{
	(void)user;
	if(!(level & (CHIAKI_LOG_ERROR | CHIAKI_LOG_WARNING | CHIAKI_LOG_INFO)))
		return;
	char key[29];
	snprintf(key, sizeof(key), "%s", msg);
	double t = now_ms();
	AcquireSRWLockExclusive(&log_lock);
	int slot = -1, oldest = 0;
	for(int i = 0; i < LOG_KINDS; i++)
	{
		if(!strcmp(log_kinds[i].key, key)) { slot = i; break; }
		if(log_kinds[i].window < log_kinds[oldest].window)
			oldest = i;
	}
	if(slot < 0)
	{
		slot = oldest;
		snprintf(log_kinds[slot].key, sizeof(log_kinds[slot].key), "%s", key);
		log_kinds[slot].window = 0;
		log_kinds[slot].shown = log_kinds[slot].dropped = 0;
	}
	int summary = 0;
	if(t - log_kinds[slot].window >= 1000.0)
	{
		summary = log_kinds[slot].dropped;
		log_kinds[slot].window = t;
		log_kinds[slot].shown = log_kinds[slot].dropped = 0;
	}
	bool show = log_kinds[slot].shown < 3;
	if(show)
		log_kinds[slot].shown++;
	else
		log_kinds[slot].dropped++;
	ReleaseSRWLockExclusive(&log_lock);
	if(summary)
		fprintf(stderr, "[chiaki] (%d more like \"%s...\" in the last second)\n", summary, key);
	if(show)
	{
		// Seconds since the engine started: the connect log can then be split
		// step by step (2 Dec: ~24 s between "connected through PSN" and the
		// stream, with nothing to say where they went).
		static double t0;
		if(t0 == 0)
			t0 = t;
		fprintf(stderr, "[chiaki +%.2f] %s\n", (t - t0) / 1000.0, msg);
	}
}


// ---------------------------------------------------------------------------
// Sound (SDL): libchiaki decodes the console's Opus audio to 16-bit PCM
// ---------------------------------------------------------------------------
static HANDLE sdl_ready;
static ChiakiOpusDecoder opus;
static SDL_AudioDeviceID audio_dev;
static uint32_t audio_rate, audio_channels;
static bool audio_filling = true;
static char audio_on[128]; // the output's name ("": Windows' default)
static atomic_uint audio_dev_new, audio_dev_old; // another output: opened and closed by the input thread, taken by the sound thread

static SDL_AudioDeviceID audio_open(const char *name, uint32_t rate, uint32_t channels)
{
	SDL_AudioSpec want, have;
	SDL_zero(want);
	want.freq = (int)rate;
	want.format = AUDIO_S16SYS;
	want.channels = (Uint8)channels;
	want.samples = 256; // ~5 ms device buffer at 48 kHz
	return SDL_OpenAudioDevice(name && name[0] ? name : NULL, 0, &want, &have, 0);
}

// The output that was playing is gone (headphones unplugged or switched off):
// on with Windows' own choice. SDL follows Windows by itself only when that was
// the choice already. The setting is kept, for when the headphones are back.
static bool sound_lost;
static void sound_rescue(void)
{
	static double next;
	static bool failed;
	if(!sound_lost || atomic_load(&audio_dev_new) || now_ms() < next)
		return;
	SDL_AudioDeviceID dev = audio_open(NULL, audio_rate, audio_channels);
	if(dev || !failed)
		fprintf(stderr, "[psrelay] sound: %s is gone, %s\n", audio_on, dev ? "now on Windows' default output" : SDL_GetError());
	failed = !dev;
	if(!dev)
	{
		next = now_ms() + 1000; // no output at all right now: again until there is one
		return;
	}
	sound_lost = false;
	audio_on[0] = 0;
	atomic_store(&audio_dev_new, dev);
	AcquireSRWLockExclusive(&cc_lock);
	cc_output_name(audio_on);
	cc_relayout();
	ReleaseSRWLockExclusive(&cc_lock);
	note_say(L"Sound moved to Windows' own output", 5000);
}

// Sound in the Control Center (input thread): the next output Windows has that
// opens, and after the last one Windows' own choice again.
static void sound_poll(void)
{
	SDL_AudioDeviceID old = atomic_exchange(&audio_dev_old, 0);
	if(old)
		SDL_CloseAudioDevice(old);
	sound_rescue();
	if(!atomic_load(&sound_next) || atomic_load(&audio_dev_new)) // the last press is still being taken
		return;
	sound_next = false;
	if(!audio_dev)
		return;
	int n = SDL_GetNumAudioDevices(0), at = -1;
	for(int i = 0; i < n && audio_on[0]; i++)
	{
		const char *name = SDL_GetAudioDeviceName(i, 0);
		if(name && !strcmp(name, audio_on))
			at = i;
	}
	SDL_AudioDeviceID dev = 0;
	const char *name = NULL;
	for(at++; at < n && !dev; at++)
		if((name = SDL_GetAudioDeviceName(at, 0)))
			dev = audio_open(name, audio_rate, audio_channels);
	if(!dev)
	{
		name = "";
		dev = audio_open(NULL, audio_rate, audio_channels);
	}
	if(!dev)
	{
		fprintf(stderr, "[psrelay] sound: no other output opened: %s\n", SDL_GetError());
		return;
	}
	sound_lost = false;
	snprintf(audio_on, sizeof(audio_on), "%s", name);
	atomic_store(&audio_dev_new, dev);
	fprintf(stderr, "[psrelay] sound: now on %s\n", audio_on[0] ? audio_on : "Windows' default output");
	say("CCSET sound_output %s", audio_on[0] ? audio_on : "default");
	AcquireSRWLockExclusive(&cc_lock);
	cc_output_name(audio_on);
	cc_relayout();
	ReleaseSRWLockExclusive(&cc_lock);
}

static void audio_settings_cb(uint32_t channels, uint32_t rate, void *user)
{
	(void)user;
	if(audio_dev)
		SDL_CloseAudioDevice(audio_dev);
	snprintf(audio_on, sizeof(audio_on), "%s", cfg.sound_output);
	audio_dev = audio_open(audio_on, rate, channels);
	if(!audio_dev && audio_on[0]) // unplugged since
	{
		audio_on[0] = 0;
		audio_dev = audio_open(NULL, rate, channels);
	}
	audio_rate = rate;
	audio_channels = channels;
	audio_filling = true; // starts once the cushion (audio_cushion_ms) is queued
	if(audio_dev)
	{
		say("AUDIO %u Hz %u ch", rate, channels);
	}
	else
		fprintf(stderr, "No sound output: %s\n", SDL_GetError());
}

// A small jitter buffer. Audio comes in 10 ms packets that arrive unevenly
// (a 90 ms PSN route jitters by 20 ms), and the device holds only ~5 ms: with
// nothing queued ahead, every late packet was a crackle, and the old "clear the
// queue past 50 ms" threw away all the sound after each burst (a gap and a
// click). Now ~40 ms is kept queued. On an underrun it pauses until that is
// back (one short gap instead of many fragments); past ~120 ms only the newest
// packet is dropped, so sound never drifts behind the picture.

// AUDIO_SHRINK_BEGIN (tests/test_audio_shrink.py compiles this part on its own)
// Continuous resampler (v1.41): plays the stream `step` input samples per
// output sample (step 1.003 = 0.3% faster), carrying its position and the
// previous packet's last sample across packets, so packet edges are never
// pinned and there is no audible switching. With step exactly 1 and the
// position on a sample, samples pass through unchanged (one sample late).
typedef struct { double pos; int16_t prev[8]; bool primed; } AudioResampler;

static size_t audio_resample_stream(AudioResampler *r, const int16_t *in, size_t frames, uint32_t channels,
		double step, int16_t *out, size_t out_cap)
{
	if(channels == 0 || channels > 8 || frames == 0)
		return 0;
	if(!r->primed)
	{
		for(uint32_t c = 0; c < channels; c++)
			r->prev[c] = in[c];
		r->pos = -1.0;
		r->primed = true;
	}
	size_t n = 0;
	double t = r->pos; // in this packet's sample units; -1 is the previous packet's last sample
	while(t < (double)(frames - 1) - 1e-9 && n < out_cap)
	{
		double fl = floor(t);
		long i0 = (long)fl;
		double f = t - fl;
		for(uint32_t c = 0; c < channels; c++)
		{
			double a = i0 < 0 ? r->prev[c] : in[(size_t)i0 * channels + c];
			double b = (i0 + 1) < (long)frames ? in[(size_t)(i0 + 1) * channels + c] : a;
			double v = a + (b - a) * f;
			out[n * channels + c] = (int16_t)(v < -32768.0 ? -32768.0 : v > 32767.0 ? 32767.0 : v);
		}
		n++;
		t += step;
	}
	r->pos = t - (double)frames;
	for(uint32_t c = 0; c < channels; c++)
		r->prev[c] = in[(frames - 1) * channels + c];
	return n;
}
// Adaptive cushion (v1.51): how much sound is kept queued ahead. 40 ms
// covers ordinary jitter; a loss burst on the PSN route longer than that ran
// the queue dry (about 3 dropouts a minute on 2 Dec). Each dropout raises the
// cushion by 20 ms, up to 100 ms; after a quiet minute it eases back 10 ms a
// minute to 40. Sound then lags the picture by at most 60 ms more, inside
// what viewers notice (ITU-R BT.1359).
#define AUDIO_CUSHION_MIN 40.0
#define AUDIO_CUSHION_MAX 100.0
// The first seconds are the bumpiest (the stream settling, the first
// keyframes, the drawing set up): 2 Dec, v1.51 at 30 fps had its only two
// dropouts there. So it starts at 80 ms and only eases toward 40 after a
// clean minute (v1.52).
#define AUDIO_CUSHION_START 80.0

typedef struct { double target, last_dropout, last_step, gap_peak, gap_peak_at; } AudioCushion;

static void audio_cushion_init(AudioCushion *a, double now)
{
	if(a->target <= 0.0)
	{
		a->target = AUDIO_CUSHION_START;
		a->last_dropout = a->last_step = now;
	}
}

// The longest pause between sound packets lately (kept 2 minutes). The
// cushion never eases below 60% of it (between 40 and 80 ms): on 2 Dec a
// 40 ms cushion met 97 ms pauses and the queue fell to 5 ms of empty.
static void audio_cushion_gap(AudioCushion *a, double gap, double now)
{
	if(gap > 0.0 && gap < 1000.0 && (gap >= a->gap_peak || now - a->gap_peak_at > 120000.0))
	{
		a->gap_peak = gap;
		a->gap_peak_at = now;
	}
}

static double audio_cushion_floor(const AudioCushion *a, double now)
{
	double f = now - a->gap_peak_at <= 120000.0 ? a->gap_peak * 0.6 : 0.0;
	return f < AUDIO_CUSHION_MIN ? AUDIO_CUSHION_MIN : f > 80.0 ? 80.0 : f;
}

static void audio_cushion_dropout(AudioCushion *a, double now)
{
	audio_cushion_init(a, now);
	a->target = a->target + 20.0 > AUDIO_CUSHION_MAX ? AUDIO_CUSHION_MAX : a->target + 20.0;
	a->last_dropout = a->last_step = now;
}

static double audio_cushion_ms(AudioCushion *a, double now)
{
	audio_cushion_init(a, now);
	double floor_ms = audio_cushion_floor(a, now);
	if(a->target > floor_ms && now - a->last_dropout >= 60000.0 && now - a->last_step >= 60000.0)
	{
		a->target = a->target - 10.0 < floor_ms ? floor_ms : a->target - 10.0;
		a->last_step = now;
	}
	if(a->target < floor_ms) // a long pause just seen: grow at once
		a->target = floor_ms;
	return a->target;
}

// Fade the first `ramp` frames in from silence (sound resuming after a
// dropout starts mid-waveform: a click without it).
static void audio_fade_in(int16_t *buf, size_t frames, uint32_t channels, size_t ramp)
{
	for(size_t i = 0; i < frames && i < ramp; i++)
		for(uint32_t c = 0; c < channels; c++)
			buf[i * channels + c] = (int16_t)((double)buf[i * channels + c] * (double)i / (double)ramp);
}
// AUDIO_SHRINK_END

// DOZE_BEGIN (compiled on its own by tests/test_v254.py)
// v2.54: Wi-Fi that dozes off between packets to save power holds everything
// back for about 120 ms, mostly in quiet scenes, when little arrives (26 Dec:
// all 53 lost frames sat next to such a pause). Sound comes every 10 ms
// whatever the picture does, so its gaps show it. Three in a minute count.
typedef struct { double at[2]; } Doze;
static bool wifi_dozes(Doze *d, double gap_ms, double now)
{
	if(gap_ms < 80.0 || gap_ms >= 1000.0) // longer: a blackout, or no sound sent
		return false;
	bool often = d->at[0] > 0.0 && now - d->at[0] < 60000.0;
	d->at[0] = d->at[1];
	d->at[1] = now;
	return often;
}
// DOZE_END

// The queue only grows on its own: packets that arrive in a burst after a
// late spell add to it, and from then on it plays exactly as fast as packets
// arrive, so it stayed wherever the burst left it (v1.33: ~110 ms for a whole
// stream, sound 70 ms behind the picture). While the smoothed level is more
// than 20 ms over the target, each packet plays 2% faster (a third of a
// semitone for a few seconds) until it is back within 5 ms of the target.
static double audio_last_packet_ms;
// Drift control (v1.41): the queue level smoothed over ~1.5 s steers a tiny
// speed change, at most 0.3% (about 5 cents: inaudible), instead of v1.38's
// 2% jumps (34 cents: a wobble on music).
static AudioResampler audio_rs;
static double audio_level_slow;
static AudioCushion audio_cushion;
static bool audio_fade_next;
#define AUDIO_MAX_SPEEDUP 0.003

static void audio_frame_cb(int16_t *buf, size_t samples, void *user)
{
	(void)user;
	boost_once("audio"); // libchiaki's audio thread (v1.57)
	SDL_AudioDeviceID other = atomic_exchange(&audio_dev_new, 0);
	if(other)
	{
		atomic_store(&audio_dev_old, audio_dev);
		audio_dev = other;
		audio_filling = true;
	}
	if(!audio_dev || !audio_rate || !audio_channels)
		return;
	// Sound waits for the first picture (v1.52). On 2 Dec it started 0.35 s
	// before the picture, while the connection was still switching over: a
	// 124 ms pause in delivery then emptied the cushion twice (the drops heard
	// at the very start). Starting with the picture fills it after that.
	if(frames_rendered == 0)
	{
		audio_last_packet_ms = 0;
		return;
	}
	uint32_t bytes_per_ms = audio_rate * audio_channels * 2 / 1000;
	uint32_t queued = SDL_GetQueuedAudioSize(audio_dev);
	double t_now = now_ms();
	double gap = audio_last_packet_ms ? t_now - audio_last_packet_ms : 0;
	audio_last_packet_ms = t_now;
	static Doze doze;
	if(psrelay_state_every_ms > 25 && wifi_dozes(&doze, gap, t_now))
	{
		// The controller's state goes out every 25 ms from here on, instead of
		// only every 200 ms while nothing is pressed: about 40 small packets a
		// second, as moving a stick does, so the Wi-Fi has no time to doze.
		psrelay_state_every_ms = 25;
		fprintf(stderr, "[psrelay] deliveries keep pausing (%.0f ms just now): sending the controller's state every 25 ms (keeps a Wi-Fi awake that dozes off)\n", gap);
	}
	if(!audio_filling)
		audio_cushion_gap(&audio_cushion, gap, t_now);
	double target_ms = audio_cushion_ms(&audio_cushion, t_now);
	if(gap < 5000.0 && (LONG)gap > audio_gap_max_ms)
		audio_gap_max_ms = (LONG)gap;
	{
		LONG qms = bytes_per_ms ? (LONG)(queued / bytes_per_ms) : 0;
		if(!audio_filling && (audio_q_min_ms < 0 || qms < audio_q_min_ms))
			audio_q_min_ms = qms;
	}
	if(!audio_filling && queued == 0)
	{
		// The PS5 sometimes sends no sound for a while (menus, a paused
		// game): running out then isn't an underrun anyone hears.
		if(gap < 150.0)
		{
			InterlockedIncrement(&audio_underruns);
			audio_cushion_dropout(&audio_cushion, t_now);
			target_ms = audio_cushion.target;
		}
		audio_filling = true;
		audio_fade_next = true;
		SDL_PauseAudioDevice(audio_dev, 1);
	}
	audio_target_now = (LONG)target_ms;
	if(!audio_filling && queued > (target_ms + 80.0) * bytes_per_ms)
	{
		InterlockedIncrement(&audio_dropped);
		return;
	}
	double speedup = 0;
	if(!audio_filling)
	{
		double lvl = bytes_per_ms ? (double)queued / bytes_per_ms : 0;
		audio_level_slow = audio_level_slow ? audio_level_slow * 0.993 + lvl * 0.007 : lvl;
		speedup = (audio_level_slow - target_ms) * (AUDIO_MAX_SPEEDUP / 25.0);
		speedup = speedup > AUDIO_MAX_SPEEDUP ? AUDIO_MAX_SPEEDUP : speedup < -AUDIO_MAX_SPEEDUP ? -AUDIO_MAX_SPEEDUP : speedup;
	}
	// Control Center volume (this PC only; the PS5's own volume is unchanged).
	static int16_t gained[8192];
	int gain = audio_gain_pct;
	if((gain != 100 || cfg.sound) && samples * audio_channels <= sizeof(gained) / sizeof(gained[0]))
	{
		memcpy(gained, buf, samples * audio_channels * sizeof(gained[0]));
		buf = gained;
		static SoundShape shape; // this callback only
		sound_shape(&shape, cfg.sound, buf, samples, audio_channels, audio_rate);
		for(size_t i = 0; gain != 100 && i < samples * audio_channels; i++)
			buf[i] = (int16_t)((int32_t)buf[i] * gain / 100);
	}
	static int16_t paced[8192 + 64];
	if(samples * audio_channels <= 8192 && audio_channels <= 8)
	{
		samples = audio_resample_stream(&audio_rs, buf, samples, audio_channels, 1.0 + speedup, paced, (8192 + 64) / audio_channels);
		buf = paced;
	}
	if(audio_fade_next && buf == paced)
	{
		audio_fade_in(buf, samples, audio_channels, audio_rate / 200); // 5 ms
		audio_fade_next = false;
	}
	uint32_t len = (uint32_t)(samples * audio_channels * sizeof(int16_t));
	SDL_QueueAudio(audio_dev, buf, len);
	queued += len;
	double q = bytes_per_ms ? (double)queued / bytes_per_ms : 0;
	audio_queue_ms_avg = audio_queue_ms_avg ? audio_queue_ms_avg * 0.98 + q * 0.02 : q;
	if(audio_filling && queued >= target_ms * bytes_per_ms)
	{
		audio_filling = false;
		SDL_PauseAudioDevice(audio_dev, 0);
	}
}

// ---------------------------------------------------------------------------
// Controllers (SDL game controller API, buttons by position)
// ---------------------------------------------------------------------------
#define MAX_PADS 8
static SDL_GameController *pads[MAX_PADS];
static ChiakiControllerState pad_state;
static int8_t touch_ids[MAX_PADS][4];
static atomic_bool session_live;
static atomic_int rumble_left = -1, rumble_right = -1;

// DualSense features (dualsense.h). The PS5's messages arrive on
// libchiaki's threads; SDL is only used on the input thread, so they wait here.
static atomic_bool ds_on;                // this stream told the PS5 the controller is a DualSense
static SRWLOCK ds_lock = SRWLOCK_INIT;   // guards the next five
static DsIntensity ds_intensity;         // the PS5's vibration / trigger intensity settings
static bool trig_pending;                // a trigger report to send
static bool trig_set;                    // the PS5 has sent an effect this stream
static uint8_t trig_type_l = DS_TRIGGER_OFF, trig_type_r = DS_TRIGGER_OFF, trig_l[10], trig_r[10];
static atomic_int led_pending = -1;      // light bar 0xRRGGBB from the PS5
static atomic_int player_pending = -1;   // player number (the DualSense's lights)
static atomic_bool motion_reset_pending; // the PS5 asked to re-centre motion
// Haptics: played on the DualSense's own sound device (USB), else as rumble.
static SRWLOCK haptics_lock = SRWLOCK_INIT;
static SDL_AudioDeviceID haptics_dev;    // under haptics_lock (written on the input thread)
static DsHapticsResampler haptics_rs;    // haptics callback only
static atomic_uint haptics_rumble_sum, haptics_rumble_n;
static int haptics_tries;                // input thread: looks for the sound device a few times
static Uint32 haptics_retry_at;
// Per controller (input thread).
static bool pad_ds[MAX_PADS];            // a DualSense (adaptive triggers, haptics)
static bool pad_motion[MAX_PADS];        // has a gyro and an accelerometer, turned on
static ChiakiOrientationTracker pad_orient[MAX_PADS];
static ChiakiAccelNewZero pad_accel_zero[MAX_PADS], pad_real_accel[MAX_PADS];
static uint32_t pad_motion_us[MAX_PADS];
static int motion_pad = -1;              // whose motion goes to the PS5: the first with sensors

static void ds_send(int i, DsEffects *e)
{
	if(pads[i] && pad_ds[i] && SDL_GameControllerSendEffect(pads[i], e, sizeof(*e)) != 0)
		fprintf(stderr, "[psrelay] DualSense effect not sent: %s\n", SDL_GetError());
}

// The trigger report for now: the PS5's last effect at its intensity, or free
// triggers when it set trigger effects to Off.
static void ds_current_triggers(DsEffects *e)
{
	AcquireSRWLockShared(&ds_lock);
	uint8_t ib = ds_intensity_byte(&ds_intensity);
	if(ds_intensity.trigger_byte < 0)
		ds_trigger_clear(e, ib);
	else
		ds_trigger_report(e, ib, trig_type_l, trig_l, trig_type_r, trig_r);
	ReleaseSRWLockShared(&ds_lock);
}

static void pad_motion_reset(int i)
{
	chiaki_orientation_tracker_init(&pad_orient[i]);
	chiaki_accel_new_zero_set_inactive(&pad_accel_zero[i], false);
	chiaki_accel_new_zero_set_inactive(&pad_real_accel[i], true);
	pad_motion_us[i] = 0;
}

// The PS5's "re-centre" (chiaki-ng's resetMotionControls): where the
// controller points now becomes straight ahead.
static void pad_motion_recentre(int i)
{
	ChiakiAccelNewZero *r = &pad_real_accel[i];
	chiaki_accel_new_zero_set_active(&pad_accel_zero[i], r->accel_x, r->accel_y, r->accel_z, false);
	ChiakiOrientationTracker *t = &pad_orient[i];
	float gx = t->gyro_x, gy = t->gyro_y, gz = t->gyro_z;
	chiaki_orientation_tracker_init(t);
	chiaki_orientation_tracker_update(t, gx, gy, gz, r->accel_x, r->accel_y, r->accel_z, &pad_accel_zero[i], false, pad_motion_us[i]);
	chiaki_orientation_tracker_apply_to_controller_state(t, &pad_state);
}

static void pick_motion_pad(void)
{
	motion_pad = -1;
	for(int i = 0; i < MAX_PADS; i++)
		if(pads[i] && pad_motion[i])
		{
			motion_pad = i;
			return;
		}
	// No motion: the PS5 gets a still, level controller again.
	ChiakiControllerState idle;
	chiaki_controller_state_set_idle(&idle);
	pad_state.gyro_x = idle.gyro_x; pad_state.gyro_y = idle.gyro_y; pad_state.gyro_z = idle.gyro_z;
	pad_state.accel_x = idle.accel_x; pad_state.accel_y = idle.accel_y; pad_state.accel_z = idle.accel_z;
	pad_state.orient_x = idle.orient_x; pad_state.orient_y = idle.orient_y;
	pad_state.orient_z = idle.orient_z; pad_state.orient_w = idle.orient_w;
}

// Is a DualSense plugged in or paired now? Asked once, when the stream
// starts: the PS5 is told then which controller this is.
static bool dualsense_connected(void)
{
	for(int d = 0; d < SDL_NumJoysticks(); d++)
		if(SDL_IsGameController(d) && (SDL_GameControllerTypeForIndex(d) == SDL_CONTROLLER_TYPE_PS5
				|| ds_is_dualsense_id(SDL_JoystickGetDeviceVendor(d), SDL_JoystickGetDeviceProduct(d))))
			return true;
	return false;
}

static void haptics_close(void)
{
	AcquireSRWLockExclusive(&haptics_lock);
	SDL_AudioDeviceID dev = haptics_dev;
	haptics_dev = 0;
	ReleaseSRWLockExclusive(&haptics_lock);
	if(dev)
		SDL_CloseAudioDevice(dev);
}

// The DualSense's sound device (USB only): 4 channels at 48 kHz, the haptics
// on the back pair. Its name appears a little after the controller does.
static void haptics_open(void)
{
	int n = SDL_GetNumAudioDevices(0);
	for(int d = 0; d < n; d++)
	{
		const char *name = SDL_GetAudioDeviceName(d, 0);
		if(!ds_is_haptics_device(name))
			continue;
		SDL_AudioSpec want, have;
		SDL_zero(want);
		want.freq = DS_HAPTICS_OUT_RATE;
		want.format = AUDIO_S16SYS;
		want.channels = 4;
		want.samples = 480; // 10 ms
		SDL_AudioDeviceID dev = SDL_OpenAudioDevice(name, 0, &want, &have, 0);
		if(!dev)
		{
			fprintf(stderr, "[psrelay] couldn't open %s for haptics: %s\n", name, SDL_GetError());
			continue;
		}
		SDL_PauseAudioDevice(dev, 0);
		AcquireSRWLockExclusive(&haptics_lock);
		haptics_dev = dev;
		ReleaseSRWLockExclusive(&haptics_lock);
		fprintf(stderr, "[psrelay] DualSense haptics play on \"%s\" (%d channels, %d Hz)\n", name, have.channels, have.freq);
		say("HAPTICS device");
		return;
	}
	if(haptics_tries >= 4)
	{
		fprintf(stderr, "[psrelay] no DualSense sound device (Bluetooth?): haptics play as rumble\n");
		say("HAPTICS rumble");
	}
}

// libchiaki's thread: a 10 ms haptics packet (3 kHz stereo 16-bit).
static void haptics_frame_cb(uint8_t *buf, size_t buf_size, void *user)
{
	(void)user;
	if(!buf_size || buf_size % 4 || buf_size > 4 * 64)
		return;
	AcquireSRWLockShared(&ds_lock);
	bool off = ds_intensity.rumble_byte < 0; // the PS5's vibration intensity: Off
	ReleaseSRWLockShared(&ds_lock);
	if(off)
		return;
	int16_t in[2 * 64];
	size_t frames = buf_size / 4;
	memcpy(in, buf, buf_size);
	AcquireSRWLockShared(&haptics_lock);
	SDL_AudioDeviceID dev = haptics_dev;
	if(dev)
	{
		static int16_t out[64 * DS_HAPTICS_UPSAMPLE * 4];
		size_t n = ds_haptics_to_quad48k(&haptics_rs, in, frames, out);
		// At most 60 ms waiting, so haptics never trail the picture after a
		// network stall (chiaki-ng does the same).
		if(SDL_GetQueuedAudioSize(dev) > DS_HAPTICS_OUT_RATE * 4 * 2 * 60 / 1000)
			SDL_ClearQueuedAudio(dev);
		SDL_QueueAudio(dev, out, (Uint32)(n * 4 * sizeof(int16_t)));
	}
	ReleaseSRWLockShared(&haptics_lock);
	if(!dev)
	{
		atomic_fetch_add(&haptics_rumble_sum, ds_haptics_rumble(in, frames));
		atomic_fetch_add(&haptics_rumble_n, 1);
	}
}

// ---------------------------------------------------------------------------
// Microphone to the PS5 (mic.h; chiaki-ng's ToggleMute / InitMic / ReadMic).
// Presses (the DualSense's mic button on the input thread, the Control
// Center on the window thread) are counted here; the mic thread opens and
// closes the input device and tells the PS5, so a slow device never holds
// up input or the picture. The capture callback (SDL's own thread) cuts
// the sound into 10 ms frames and libchiaki encodes and sends them.
// ---------------------------------------------------------------------------
static ChiakiOpusEncoder mic_enc;
static atomic_bool mic_enc_ready;        // main thread: set up after the session (cfg.mic)
static atomic_bool mic_sending;          // the capture callback may encode and send
static atomic_bool mic_live_shown;       // unmuted, for the DualSense's light on a pad plugged in later
static atomic_int mic_toggles;           // presses not handled yet
static atomic_int mic_led_pending = -1;  // DualSense mic light: 1 lit (muted), 0 off
static atomic_bool mic_quit;
static atomic_uint mic_frames;           // 10 ms frames encoded (log)
static HANDLE mic_wake, mic_thread_h;
static SDL_AudioDeviceID mic_dev;        // mic thread only
static MicState mic_st;                  // mic thread only
static MicFramer mic_framer;             // capture callback only (reset while the device is closed)
static char mic_name[160];               // mic thread only (log)

static void mic_encode_chiaki(int16_t *frame, void *user)
{
	(void)user;
	chiaki_opus_encoder_frame(frame, &mic_enc);
	atomic_fetch_add(&mic_frames, 1);
}
static MicFrameFn mic_encode = mic_encode_chiaki; // the self-test swaps in its own

static void SDLCALL mic_capture_cb(void *user, Uint8 *stream, int len)
{
	(void)user;
	if(!atomic_load(&mic_sending) || len <= 0)
		return;
	mic_framer_push(&mic_framer, (const int16_t *)stream, (size_t)len / sizeof(int16_t), mic_encode, NULL);
}

// The Control Center's Mic button: 0 muted, 1 on, 2 no microphone, 3 off in Settings.
static void cc_mic_show(int v)
{
	AcquireSRWLockExclusive(&cc_lock);
	cc.mic = v;
	cc_relayout();
	ReleaseSRWLockExclusive(&cc_lock);
}

static void mic_request_toggle(void)
{
	if(!cfg.mic || !mic_wake)
		return;
	atomic_fetch_add(&mic_toggles, 1);
	SetEvent(mic_wake);
}

// Mic thread: the input device named in Settings, else a DualSense's own
// mic, else Windows' default (falling back to it if the first one fails).
static bool mic_open(void)
{
	const char *names[32];
	int n = SDL_GetNumAudioDevices(1);
	if(n > 32)
		n = 32;
	for(int i = 0; i < n; i++)
		names[i] = SDL_GetAudioDeviceName(i, 1);
	int pick = mic_pick(names, n, cfg.mic_device);
	if(cfg.mic_device[0] && (pick < 0 || !mic_name_has(names[pick], cfg.mic_device)))
		fprintf(stderr, "[psrelay] microphone \"%s\" not found\n", cfg.mic_device);
	snprintf(mic_name, sizeof(mic_name), "%s", pick >= 0 && names[pick] ? names[pick] : "");
	SDL_AudioSpec want, have;
	SDL_zero(want);
	want.freq = MIC_RATE;
	want.format = AUDIO_S16SYS;
	want.channels = MIC_CHANNELS;
	want.samples = MIC_FRAME;
	want.callback = mic_capture_cb;
	mic_framer_reset(&mic_framer);
	// No format changes allowed: SDL converts whatever the device has to 48 kHz stereo.
	SDL_AudioDeviceID d = SDL_OpenAudioDevice(mic_name[0] ? mic_name : NULL, 1, &want, &have, 0);
	if(!d && mic_name[0])
	{
		fprintf(stderr, "[psrelay] couldn't open microphone \"%s\": %s; trying Windows' default\n", mic_name, SDL_GetError());
		mic_name[0] = 0;
		d = SDL_OpenAudioDevice(NULL, 1, &want, &have, 0);
	}
	if(!d)
	{
		fprintf(stderr, "[psrelay] no microphone: %s\n", SDL_GetError());
		return false;
	}
	fprintf(stderr, "[psrelay] microphone \"%s\" open (%d Hz, %d channels, %d-sample buffer)\n",
			mic_name[0] ? mic_name : "Windows default", have.freq, have.channels, have.samples);
	mic_dev = d;
	SDL_PauseAudioDevice(d, 0);
	return true;
}

static void mic_close(void)
{
	atomic_store(&mic_sending, false);
	if(mic_dev)
		SDL_CloseAudioDevice(mic_dev); // waits for a callback in progress
	mic_dev = 0;
}

static DWORD WINAPI mic_thread(LPVOID arg)
{
	(void)arg;
	while(WaitForSingleObject(mic_wake, INFINITE) == WAIT_OBJECT_0 && !atomic_load(&mic_quit))
	{
		int presses = atomic_exchange(&mic_toggles, 0);
		if(!(presses & 1))
			continue; // pressed twice before this thread got to it: no change
		if(!session_live)
		{
			fprintf(stderr, "[psrelay] mic button ignored: not connected yet\n");
			continue;
		}
		MicPlan p = mic_toggle(&mic_st);
		if(!p.steps)
			continue;
		if((p.steps & MIC_DO_OPEN) && !mic_open())
		{
			mic_open_failed(&mic_st);
			cc_mic_show(2);
			say("MIC none");
			continue;
		}
		if(p.steps & MIC_DO_CONNECT)
			chiaki_session_connect_microphone(&session);
		if(p.steps & MIC_DO_TOGGLE)
			chiaki_session_toggle_microphone(&session, p.toggle_arg);
		if(p.steps & MIC_DO_OPEN)
			atomic_store(&mic_sending, true);
		if(p.steps & MIC_DO_CLOSE)
			mic_close();
		mic_done(&mic_st, &p);
		atomic_store(&mic_live_shown, mic_st.live);
		if(p.steps & MIC_DO_LED)
			atomic_store(&mic_led_pending, mic_st.live ? 0 : 1);
		cc_mic_show(mic_st.live ? 1 : 0);
		fprintf(stderr, "[psrelay] microphone %s (%u frames sent so far)\n", mic_st.live ? "on" : "muted", atomic_load(&mic_frames));
		say("MIC %s", mic_st.live ? "on" : "muted");
	}
	mic_close();
	return 0;
}

// Main thread, after chiaki_session_init: the encoder and its sender
// (48 kHz stereo, 480-sample frames, as chiaki-ng sets them up).
static void mic_setup(void)
{
	mic_st.enabled = cfg.mic;
	if(!cfg.mic)
	{
		cc_mic_show(3);
		fprintf(stderr, "[psrelay] microphone off in Settings\n");
		return;
	}
	chiaki_opus_encoder_init(&mic_enc, &engine_log);
	ChiakiAudioHeader h;
	chiaki_audio_header_set(&h, MIC_CHANNELS, 16, MIC_RATE, MIC_FRAME);
	chiaki_opus_encoder_header(&h, &mic_enc, &session);
	mic_enc_ready = true;
	mic_wake = CreateEventW(NULL, FALSE, FALSE, NULL);
	mic_thread_h = CreateThread(NULL, 0, mic_thread, NULL, 0, NULL);
	atomic_store(&mic_led_pending, 1); // muted: the DualSense's mic light, like on a PS5
	fprintf(stderr, "[psrelay] microphone ready: %s\n", cfg.mic_start ? "turns on when connected" : "muted (mic button or Control Center to talk)");
}

// Main thread, before the session stops: nothing more goes to the PS5.
static void mic_shutdown(void)
{
	atomic_store(&mic_sending, false);
	if(!mic_thread_h)
		return;
	atomic_store(&mic_quit, true);
	SetEvent(mic_wake);
	if(WaitForSingleObject(mic_thread_h, 3000) == WAIT_TIMEOUT)
		fprintf(stderr, "[psrelay] shutdown: the microphone thread didn't finish\n");
	CloseHandle(mic_thread_h);
	mic_thread_h = NULL;
}

// Input thread: what the PS5 sent since the last pass, to the controllers.
static void apply_dualsense(void)
{
	Uint32 now = SDL_GetTicks();
	bool send_trig = false;
	AcquireSRWLockExclusive(&ds_lock);
	send_trig = trig_pending;
	trig_pending = false;
	ReleaseSRWLockExclusive(&ds_lock);
	if(send_trig)
	{
		DsEffects e;
		ds_current_triggers(&e);
		for(int i = 0; i < MAX_PADS; i++)
			ds_send(i, &e);
	}
	int led = atomic_exchange(&led_pending, -1);
	if(led >= 0)
		for(int i = 0; i < MAX_PADS; i++)
			if(pads[i] && SDL_GameControllerHasLED(pads[i]))
				SDL_GameControllerSetLED(pads[i], (Uint8)(led >> 16), (Uint8)(led >> 8), (Uint8)led);
	int player = atomic_exchange(&player_pending, -1);
	if(player >= 0)
		for(int i = 0; i < MAX_PADS; i++)
			if(pads[i])
				SDL_GameControllerSetPlayerIndex(pads[i], player);
	if(atomic_exchange(&motion_reset_pending, false) && motion_pad >= 0)
		pad_motion_recentre(motion_pad);
	int mic_led = atomic_exchange(&mic_led_pending, -1);
	if(mic_led >= 0)
	{
		DsEffects e;
		ds_mic_report(&e, mic_led == 1);
		for(int i = 0; i < MAX_PADS; i++)
			ds_send(i, &e);
	}
	if(!ds_on)
		return;
	if(!haptics_dev && haptics_tries < 5 && (Sint32)(now - haptics_retry_at) >= 0)
	{
		bool any = false;
		for(int i = 0; i < MAX_PADS; i++)
			any |= pads[i] && pad_ds[i];
		if(any)
		{
			haptics_tries++;
			haptics_retry_at = now + 2000;
			haptics_open();
		}
	}
	// Haptics as rumble, every 30 ms (3 packets, chiaki-ng's rhythm).
	static Uint32 rumble_at;
	static bool rumbling;
	if((Sint32)(now - rumble_at) >= 0)
	{
		rumble_at = now + 30;
		unsigned n = atomic_exchange(&haptics_rumble_n, 0), sum = atomic_exchange(&haptics_rumble_sum, 0);
		unsigned strength = n ? sum / (n > 3 ? n : 3) / cfg.vibration : 0; // medium half, weak a third
		if(strength > 0 || rumbling)
			for(int i = 0; i < MAX_PADS; i++)
				if(pads[i])
					SDL_GameControllerRumble(pads[i], (Uint16)strength, (Uint16)strength, 5000);
		rumbling = strength > 0;
	}
}

// A saved remap for this controller (by vendor/product): add it to SDL
// under the controller's GUID, as chiaki-ng does, before it's opened.
static void apply_saved_mapping(int index)
{
	char id[16];
	snprintf(id, sizeof(id), "0x%04x:0x%04x", SDL_JoystickGetDeviceVendor(index), SDL_JoystickGetDeviceProduct(index));
	for(int m = 0; m < cfg.pad_maps; m++)
		if(!strcmp(cfg.pad_map_id[m], id))
		{
			char guid[64];
			SDL_JoystickGetGUIDString(SDL_JoystickGetDeviceGUID(index), guid, sizeof(guid));
			char full[1200];
			snprintf(full, sizeof(full), "%s,%s", guid, cfg.pad_map[m]);
			if(SDL_GameControllerAddMapping(full) < 0)
				fprintf(stderr, "[psrelay] couldn't apply the saved button mapping: %s\n", SDL_GetError());
			else
				fprintf(stderr, "[psrelay] saved button mapping applied for %s\n", id);
		}
}

static void open_pad(int index)
{
	apply_saved_mapping(index);
	for(int i = 0; i < MAX_PADS; i++)
		if(!pads[i])
		{
			pads[i] = SDL_GameControllerOpen(index);
			if(pads[i])
			{
				memset(touch_ids[i], -1, sizeof(touch_ids[i]));
				say("PAD %s", SDL_GameControllerName(pads[i]) ? SDL_GameControllerName(pads[i]) : "controller");
				pad_ds[i] = SDL_GameControllerGetType(pads[i]) == SDL_CONTROLLER_TYPE_PS5
						|| ds_is_dualsense_id(SDL_GameControllerGetVendor(pads[i]), SDL_GameControllerGetProduct(pads[i]));
				pad_motion[i] = false;
				pad_motion_reset(i);
				if(cfg.motion && SDL_GameControllerHasSensor(pads[i], SDL_SENSOR_GYRO) && SDL_GameControllerHasSensor(pads[i], SDL_SENSOR_ACCEL)
						&& SDL_GameControllerSetSensorEnabled(pads[i], SDL_SENSOR_GYRO, SDL_TRUE) == 0
						&& SDL_GameControllerSetSensorEnabled(pads[i], SDL_SENSOR_ACCEL, SDL_TRUE) == 0)
				{
					pad_motion[i] = true;
					if(motion_pad < 0)
						motion_pad = i;
					fprintf(stderr, "[psrelay] motion controls on (%s)\n", motion_pad == i ? "sent to the PS5" : "another controller's are sent");
				}
				if(pad_ds[i] && mic_enc_ready)
				{
					DsEffects e;
					ds_mic_report(&e, !atomic_load(&mic_live_shown));
					ds_send(i, &e);
				}
				if(pad_ds[i] && ds_on)
				{
					// Plugged in during the stream: the triggers the game set, and
					// another look for the haptics sound device.
					AcquireSRWLockExclusive(&ds_lock);
					trig_pending |= trig_set;
					ReleaseSRWLockExclusive(&ds_lock);
					haptics_tries = 0;
					haptics_retry_at = SDL_GetTicks() + 1000;
				}
				// For the Control Center's header and button hints.
				SDL_GameControllerType t = SDL_GameControllerGetType(pads[i]);
				AcquireSRWLockExclusive(&cc_lock);
				bool nintendo = t == SDL_CONTROLLER_TYPE_NINTENDO_SWITCH_PRO;
#if SDL_VERSION_ATLEAST(2, 24, 0)
				nintendo = nintendo || t == SDL_CONTROLLER_TYPE_NINTENDO_SWITCH_JOYCON_LEFT
						|| t == SDL_CONTROLLER_TYPE_NINTENDO_SWITCH_JOYCON_RIGHT
						|| t == SDL_CONTROLLER_TYPE_NINTENDO_SWITCH_JOYCON_PAIR;
#endif
				cc.pad_family = (t == SDL_CONTROLLER_TYPE_PS4 || t == SDL_CONTROLLER_TYPE_PS5 || t == SDL_CONTROLLER_TYPE_PS3) ? 0
						: (t == SDL_CONTROLLER_TYPE_XBOX360 || t == SDL_CONTROLLER_TYPE_XBOXONE) ? 1 : nintendo ? 3 : 2;
				const char *nm = t == SDL_CONTROLLER_TYPE_PS5 ? "DualSense" : t == SDL_CONTROLLER_TYPE_PS4 ? "DUALSHOCK 4"
						: cc.pad_family == 1 ? "Xbox controller" : t == SDL_CONTROLLER_TYPE_NINTENDO_SWITCH_PRO ? "Switch Pro Controller"
						: nintendo ? "Joy-Con" : "Controller";
				cc_widen(cc.pad, 40, nm);
				cc_dirty = true;
				ReleaseSRWLockExclusive(&cc_lock);
			}
			return;
		}
}

static int pad_slot(SDL_JoystickID id)
{
	for(int i = 0; i < MAX_PADS; i++)
		if(pads[i] && SDL_JoystickInstanceID(SDL_GameControllerGetJoystick(pads[i])) == id)
			return i;
	return -1;
}

static int16_t bigger(int16_t a, int16_t b)
{
	return abs(b) > abs(a) ? b : a;
}

// Buttons, sticks and triggers from every connected controller, merged.
// Touches are kept as they are (they come from touchpad events).
// Hold Options: PSRelay's Control Center ("MENU" on stdout). The PS5 only
// gets Options when it's released before the hold time, as a short tap, so
// holding it for the menu never pauses the game behind it.
// (nav_mode: see the declaration near the top.)

static void menu_requested(void)
{
	// The Control Center is part of this window now (v1.35): toggle it here.
	cc_set_open(!cc_is_open());
}

static double options_down_at, options_tap_until;
static bool options_menu_fired;

static double input_now_ms(void)
{
	return (double)SDL_GetPerformanceCounter() * 1000.0 / (double)SDL_GetPerformanceFrequency();
}

// Applies the hold gesture to the raw buttons. Returns true while it needs
// polling (Options held, or a tap still being sent).
static bool options_gesture(uint32_t *buttons)
{
	if(cfg.menu_hold_ms <= 0)
		return false;
	double now = input_now_ms();
	bool held = (*buttons & CHIAKI_CONTROLLER_BUTTON_OPTIONS) != 0;
	*buttons &= ~(uint32_t)CHIAKI_CONTROLLER_BUTTON_OPTIONS;
	if(held)
	{
		if(options_down_at == 0)
		{
			options_down_at = now;
			options_menu_fired = false;
		}
		else if(!options_menu_fired && now - options_down_at >= cfg.menu_hold_ms)
		{
			options_menu_fired = true;
			menu_requested();
		}
	}
	else if(options_down_at != 0)
	{
		if(!options_menu_fired)
		{
			if(cc_is_open())
				cc_set_open(false); // a tap while the Control Center is open closes it
			else
				options_tap_until = now + 80.0; // a normal press: pass it on
		}
		options_down_at = 0;
	}
	if(options_tap_until > now)
		*buttons |= CHIAKI_CONTROLLER_BUTTON_OPTIONS;
	// Only Options (Start / Menu) opens the Control Center since v1.43: the
	// PS button always goes to the PS5 as it is, held or not.
	return options_down_at != 0 || options_tap_until > now;
}

static bool options_polling;

// The controller's battery, every 5 s: SDL knows it from the controller's own
// reports. Only on Bluetooth (an SDL id starts with the bus, 5 = Bluetooth): on
// a cable it charges. SDL gives four levels, not a percentage.
static void pad_battery_poll(void)
{
	static double next;
	static int told = 4; // the lowest level already told about
	if(input_now_ms() < next)
		return;
	next = input_now_ms() + 5000.0;
	int level = -1;
	for(int i = 0; i < MAX_PADS && level < 0; i++)
	{
		SDL_Joystick *js = pads[i] ? SDL_GameControllerGetJoystick(pads[i]) : NULL;
		if(!js || SDL_JoystickGetGUID(js).data[0] != 5)
			continue;
		switch(SDL_JoystickCurrentPowerLevel(js))
		{
			case SDL_JOYSTICK_POWER_EMPTY: level = 0; break;
			case SDL_JOYSTICK_POWER_LOW: level = 1; break;
			case SDL_JOYSTICK_POWER_MEDIUM: level = 2; break;
			case SDL_JOYSTICK_POWER_FULL:
			case SDL_JOYSTICK_POWER_MAX: level = 3; break;
			default: break;
		}
	}
	AcquireSRWLockExclusive(&cc_lock);
	bool changed = cc.pad_level != level;
	cc.pad_level = level;
	if(changed && cc_is_open())
		cc_relayout();
	ReleaseSRWLockExclusive(&cc_lock);
	if(changed)
		fprintf(stderr, "[psrelay] controller battery: %s\n", level < 0 ? "not known, or on a cable" : level == 0 ? "almost empty" : level == 1 ? "low" : level == 2 ? "half" : "full");
	if(level > 1)
		told = 4; // charged since
	else if(level >= 0 && level < told)
	{
		told = level;
		hud_card_level = level;
	}
}

// The last controller is gone in the middle of a stream, or back (pad_gone.h).
static void pad_gone_poll(void)
{
	static PadGone gone;
	bool any = false;
	for(int i = 0; i < MAX_PADS; i++)
		any |= pads[i] != NULL;
	int say_it = pad_gone(&gone, any, frames_rendered > 0, input_now_ms());
	if(say_it < 0)
		note_say(L"Controller connected", 3000);
	else if(say_it > 0)
	{
		note_say(L"Controller disconnected. The game is still running.", 12000);
		fprintf(stderr, "[psrelay] the last controller is gone\n");
	}
}

// This PC's own battery, every 30 s: told at 15% and again at 7%.
static void pc_battery_poll(void)
{
	static double next;
	static int told = 100;
	if(input_now_ms() < next)
		return;
	next = input_now_ms() + 30000.0;
	SYSTEM_POWER_STATUS p;
	bool known = GetSystemPowerStatus(&p);
	// v2.54: for the log. Unplugging can slow the graphics chip and the Wi-Fi.
	static int power_was = -1;
	int power = known ? p.ACLineStatus << 1 | (p.SystemStatusFlag & 1) : -1;
	if(power != power_was)
		fprintf(stderr, "[psrelay] power: %s, battery saver %s\n", !known || p.ACLineStatus > 1 ? "unknown" : p.ACLineStatus ? "plugged in" : "on battery",
				known && p.SystemStatusFlag & 1 ? "on" : "off");
	power_was = power;
	if(!known || p.ACLineStatus != 0 || p.BatteryLifePercent > 100)
	{
		told = 100;
		return;
	}
	int at = p.BatteryLifePercent <= 7 ? 7 : p.BatteryLifePercent <= 15 ? 15 : 100;
	if(at < told)
		hud_card_level = 100 + p.BatteryLifePercent;
	told = at;
}

static void rebuild_pad_state(void)
{
	static const struct { SDL_GameControllerButton sdl; uint32_t ps; } map[] = {
		{ SDL_CONTROLLER_BUTTON_A, CHIAKI_CONTROLLER_BUTTON_CROSS },
		{ SDL_CONTROLLER_BUTTON_B, CHIAKI_CONTROLLER_BUTTON_MOON },
		{ SDL_CONTROLLER_BUTTON_X, CHIAKI_CONTROLLER_BUTTON_BOX },
		{ SDL_CONTROLLER_BUTTON_Y, CHIAKI_CONTROLLER_BUTTON_PYRAMID },
		{ SDL_CONTROLLER_BUTTON_DPAD_LEFT, CHIAKI_CONTROLLER_BUTTON_DPAD_LEFT },
		{ SDL_CONTROLLER_BUTTON_DPAD_RIGHT, CHIAKI_CONTROLLER_BUTTON_DPAD_RIGHT },
		{ SDL_CONTROLLER_BUTTON_DPAD_UP, CHIAKI_CONTROLLER_BUTTON_DPAD_UP },
		{ SDL_CONTROLLER_BUTTON_DPAD_DOWN, CHIAKI_CONTROLLER_BUTTON_DPAD_DOWN },
		{ SDL_CONTROLLER_BUTTON_LEFTSHOULDER, CHIAKI_CONTROLLER_BUTTON_L1 },
		{ SDL_CONTROLLER_BUTTON_RIGHTSHOULDER, CHIAKI_CONTROLLER_BUTTON_R1 },
		{ SDL_CONTROLLER_BUTTON_LEFTSTICK, CHIAKI_CONTROLLER_BUTTON_L3 },
		{ SDL_CONTROLLER_BUTTON_RIGHTSTICK, CHIAKI_CONTROLLER_BUTTON_R3 },
		{ SDL_CONTROLLER_BUTTON_START, CHIAKI_CONTROLLER_BUTTON_OPTIONS },
		{ SDL_CONTROLLER_BUTTON_BACK, CHIAKI_CONTROLLER_BUTTON_SHARE },
		{ SDL_CONTROLLER_BUTTON_TOUCHPAD, CHIAKI_CONTROLLER_BUTTON_TOUCHPAD },
		{ SDL_CONTROLLER_BUTTON_GUIDE, CHIAKI_CONTROLLER_BUTTON_PS },
	};
	uint32_t buttons = 0;
	int l2 = 0, r2 = 0;
	int16_t lx = 0, ly = 0, rx = 0, ry = 0;
	for(int i = 0; i < MAX_PADS; i++)
	{
		SDL_GameController *c = pads[i];
		if(!c)
			continue;
		for(size_t b = 0; b < sizeof(map) / sizeof(map[0]); b++)
			if(SDL_GameControllerGetButton(c, map[b].sdl))
				buttons |= map[b].ps;
		int t = SDL_GameControllerGetAxis(c, SDL_CONTROLLER_AXIS_TRIGGERLEFT) >> 7;
		if(t > l2) l2 = t;
		t = SDL_GameControllerGetAxis(c, SDL_CONTROLLER_AXIS_TRIGGERRIGHT) >> 7;
		if(t > r2) r2 = t;
		int16_t s[4] = { SDL_GameControllerGetAxis(c, SDL_CONTROLLER_AXIS_LEFTX), SDL_GameControllerGetAxis(c, SDL_CONTROLLER_AXIS_LEFTY),
			SDL_GameControllerGetAxis(c, SDL_CONTROLLER_AXIS_RIGHTX), SDL_GameControllerGetAxis(c, SDL_CONTROLLER_AXIS_RIGHTY) };
		if(cfg.stick_rest)
		{
			stick_rest(&s[0], &s[1], cfg.stick_rest);
			stick_rest(&s[2], &s[3], cfg.stick_rest);
		}
		lx = bigger(lx, s[0]);
		ly = bigger(ly, s[1]);
		rx = bigger(rx, s[2]);
		ry = bigger(ry, s[3]);
	}
	options_polling = options_gesture(&buttons);
	pad_state.buttons = buttons;
	pad_state.l2_state = (uint8_t)(l2 > 255 ? 255 : l2);
	pad_state.r2_state = (uint8_t)(r2 > 255 ? 255 : r2);
	pad_state.left_x = lx;
	pad_state.left_y = ly;
	pad_state.right_x = rx;
	pad_state.right_y = ry;
}

#define TOUCH_MAX_X 1919.0f // PS5 touchpad (chiaki-ng streamsession.cpp)
#define TOUCH_MAX_Y 1079.0f

static bool handle_sdl_event(SDL_Event *e)
{
	switch(e->type)
	{
		case SDL_AUDIODEVICEREMOVED: // of an output that's open, `which` is its device id
			if(!e->adevice.iscapture && audio_dev && e->adevice.which == audio_dev && audio_on[0])
				sound_lost = true;
			return false;
		case SDL_CONTROLLERDEVICEADDED:
			open_pad(e->cdevice.which);
			return true;
		case SDL_CONTROLLERDEVICEREMOVED: {
			int i = pad_slot(e->cdevice.which);
			if(i >= 0)
			{
				for(int f = 0; f < 4; f++)
					if(touch_ids[i][f] >= 0)
						chiaki_controller_state_stop_touch(&pad_state, (uint8_t)touch_ids[i][f]);
				if(pad_ds[i] && haptics_dev)
					haptics_close(); // its sound device goes with it; looked for again on reconnect
				SDL_GameControllerClose(pads[i]);
				pads[i] = NULL;
				pad_ds[i] = pad_motion[i] = false;
				if(motion_pad == i)
					pick_motion_pad();
			}
			return true;
		}
		case SDL_CONTROLLERBUTTONDOWN:
		case SDL_CONTROLLERBUTTONUP:
			if(e->cbutton.button == SDL_CONTROLLER_BUTTON_START)
			{
				// Logged so a Control Center that doesn't open can be traced.
				static double down_at;
				double t = input_now_ms();
				if(e->type == SDL_CONTROLLERBUTTONDOWN)
					down_at = t;
				else
					fprintf(stderr, "[psrelay] Options held %.0f ms (Control Center at %d ms)\n",
							down_at ? t - down_at : -1.0, cfg.menu_hold_ms);
			}
			if(e->type == SDL_CONTROLLERBUTTONDOWN && hwnd)
				PostMessageW(hwnd, WM_PAD_ACTIVITY, 0, 0);
			// The DualSense's mic button (SDL's Misc1) mutes and unmutes the
			// mic, on release like chiaki-ng; it's never sent to the PS5 as a button.
			if(e->cbutton.button == SDL_CONTROLLER_BUTTON_MISC1)
			{
				int i = pad_slot(e->cbutton.which);
				if(e->type == SDL_CONTROLLERBUTTONUP && i >= 0 && pad_ds[i])
					mic_request_toggle();
				return false;
			}
			if(nav_mode && e->type == SDL_CONTROLLERBUTTONDOWN)
			{
				const char *a = NULL;
				switch(e->cbutton.button)
				{
					case SDL_CONTROLLER_BUTTON_DPAD_UP: a = "up"; break;
					case SDL_CONTROLLER_BUTTON_DPAD_DOWN: a = "down"; break;
					case SDL_CONTROLLER_BUTTON_DPAD_LEFT: a = "left"; break;
					case SDL_CONTROLLER_BUTTON_DPAD_RIGHT: a = "right"; break;
					case SDL_CONTROLLER_BUTTON_A: a = "cross"; break;
					case SDL_CONTROLLER_BUTTON_B: a = "circle"; break;
					case SDL_CONTROLLER_BUTTON_X: a = "square"; break;
					case SDL_CONTROLLER_BUTTON_Y: a = "triangle"; break;
					case SDL_CONTROLLER_BUTTON_LEFTSHOULDER: a = "l1"; break;
					case SDL_CONTROLLER_BUTTON_RIGHTSHOULDER: a = "r1"; break;
				}
				if(a)
					cc_key_input(a);
			}
			return true;
		case SDL_CONTROLLERAXISMOTION:
			if(nav_mode && (e->caxis.axis == SDL_CONTROLLER_AXIS_LEFTX || e->caxis.axis == SDL_CONTROLLER_AXIS_LEFTY))
			{
				// Left stick as a D-pad: one step each time it's pushed past half way.
				static int8_t dir[2];
				int k = e->caxis.axis == SDL_CONTROLLER_AXIS_LEFTY;
				int8_t d = e->caxis.value > 16000 ? 1 : e->caxis.value < -16000 ? -1 : 0;
				if(d != dir[k])
				{
					dir[k] = d;
					if(d)
						cc_key_input(k ? (d > 0 ? "down" : "up") : (d > 0 ? "right" : "left"));
				}
			}
			if((e->caxis.value > 12000 || e->caxis.value < -12000) && hwnd)
			{
				static double last_post;
				double t = input_now_ms();
				if(t - last_post > 500)
				{
					last_post = t;
					PostMessageW(hwnd, WM_PAD_ACTIVITY, 0, 0);
				}
			}
			return true;
		case SDL_CONTROLLERSENSORUPDATE: {
			// Gyro (rad/s) and accelerometer (in g) to the PS5, with the
			// orientation libchiaki works out from both (as chiaki-ng does).
			int i = pad_slot(e->csensor.which);
			if(i < 0 || i != motion_pad || nav_mode)
				return false;
			ChiakiOrientationTracker *t = &pad_orient[i];
#if SDL_VERSION_ATLEAST(2, 26, 0)
			uint32_t us = e->csensor.timestamp_us ? (uint32_t)e->csensor.timestamp_us : e->csensor.timestamp * 1000u;
#else
			uint32_t us = e->csensor.timestamp * 1000u;
#endif
			const float *d = e->csensor.data;
			if(e->csensor.sensor == SDL_SENSOR_ACCEL)
			{
				float ax = d[0] / SDL_STANDARD_GRAVITY, ay = d[1] / SDL_STANDARD_GRAVITY, az = d[2] / SDL_STANDARD_GRAVITY;
				chiaki_accel_new_zero_set_active(&pad_real_accel[i], ax, ay, az, true);
				chiaki_orientation_tracker_update(t, t->gyro_x, t->gyro_y, t->gyro_z, ax, ay, az, &pad_accel_zero[i], false, us);
			}
			else if(e->csensor.sensor == SDL_SENSOR_GYRO)
				chiaki_orientation_tracker_update(t, d[0], d[1], d[2], t->accel_x, t->accel_y, t->accel_z, &pad_accel_zero[i], true, us);
			else
				return false;
			pad_motion_us[i] = us;
			chiaki_orientation_tracker_apply_to_controller_state(t, &pad_state);
			return true;
		}
		case SDL_CONTROLLERTOUCHPADDOWN:
		case SDL_CONTROLLERTOUCHPADMOTION:
		case SDL_CONTROLLERTOUCHPADUP: {
			int i = pad_slot(e->ctouchpad.which);
			int f = e->ctouchpad.finger;
			if(i < 0 || f < 0 || f > 3)
				return false;
			uint16_t x = (uint16_t)(e->ctouchpad.x * TOUCH_MAX_X);
			uint16_t y = (uint16_t)(e->ctouchpad.y * TOUCH_MAX_Y);
			if(e->type == SDL_CONTROLLERTOUCHPADDOWN)
				touch_ids[i][f] = chiaki_controller_state_start_touch(&pad_state, x, y);
			else if(touch_ids[i][f] >= 0)
			{
				if(e->type == SDL_CONTROLLERTOUCHPADMOTION)
					chiaki_controller_state_set_touch_pos(&pad_state, (uint8_t)touch_ids[i][f], x, y);
				else
				{
					chiaki_controller_state_stop_touch(&pad_state, (uint8_t)touch_ids[i][f]);
					touch_ids[i][f] = -1;
				}
			}
			return true;
		}
	}
	return false;
}

// SDL is set up and pumped on this thread only (input and sound).
static DWORD WINAPI input_thread(LPVOID arg)
{
	(void)arg;
	boost_thread("input");
	// v2.41: Windows leaves the screen on and the PC awake while a game is
	// played by controller, which it doesn't count as being used. It lasts as
	// long as this thread, which is as long as the stream.
	if(!SetThreadExecutionState(ES_CONTINUOUS | ES_DISPLAY_REQUIRED | ES_SYSTEM_REQUIRED))
		fprintf(stderr, "[psrelay] Windows may turn the screen off during the stream (error %lu)\n", GetLastError());
	SDL_SetHint(SDL_HINT_JOYSTICK_ALLOW_BACKGROUND_EVENTS, "1");
	SDL_SetHint(SDL_HINT_GAMECONTROLLER_USE_BUTTON_LABELS, "0"); // by position, like PSRelay's menus
	SDL_SetHint(SDL_HINT_JOYSTICK_HIDAPI_PS4_RUMBLE, "1");
	SDL_SetHint(SDL_HINT_JOYSTICK_HIDAPI_PS5_RUMBLE, "1");
	if(SDL_Init(SDL_INIT_AUDIO | SDL_INIT_GAMECONTROLLER | SDL_INIT_EVENTS) != 0)
		fprintf(stderr, "SDL: %s\n", SDL_GetError());
	chiaki_controller_state_set_idle(&pad_state);
	SetEvent(sdl_ready);
	while(running)
	{
		SDL_Event e;
		bool changed = false;
		if(SDL_WaitEventTimeout(&e, 4))
		{
			do
				changed |= handle_sdl_event(&e);
			while(SDL_PollEvent(&e));
		}
		pad_battery_poll();
		pad_gone_poll();
		pc_battery_poll();
		sleep_timer_poll();
		sound_poll();
		// The Control Center opened or closed (on any thread): the game gets an
		// idle pad at once, and the real one back on close, not only at the
		// next input change (a held stick kept the character running).
		static bool nav_sent;
		bool nav_flip = nav_mode != nav_sent;
		nav_sent = nav_mode;
		if(nav_flip)
			changed = true;
		if(changed || options_polling)
		{
			uint32_t before = pad_state.buttons;
			rebuild_pad_state();
			// (when only the hold timer ticked and nothing changed, send nothing)
			if(session_live && (changed || before != pad_state.buttons))
			{
				if(nav_mode)
				{
					ChiakiControllerState idle;
					chiaki_controller_state_set_idle(&idle);
					chiaki_session_set_controller_state(&session, &idle);
				}
				else
				{
					chiaki_session_set_controller_state(&session, &pad_state);
					// Latency test: a button newly down, as it leaves for the PS5
					// (not Options or PS: they open menus, not move a focus).
					uint32_t pressed = pad_state.buttons & ~before & ~(uint32_t)(CHIAKI_CONTROLLER_BUTTON_OPTIONS | CHIAKI_CONTROLLER_BUTTON_PS);
					if(cfg.latency_test && pressed)
					{
						double t = now_ms();
						lat_press_us = (long long)(t * 1000.0);
						lat_csv_press(t);
					}
				}
			}
			if(cfg.latency_test)
				lat_held = !nav_mode && pad_state.buttons != 0;
		}
		int l = atomic_exchange(&rumble_left, -1), r = atomic_exchange(&rumble_right, -1);
		if(l >= 0 || r >= 0)
			for(int i = 0; i < MAX_PADS; i++)
				if(pads[i])
					SDL_GameControllerRumble(pads[i], (Uint16)((l < 0 ? 0 : l) << 8), (Uint16)((r < 0 ? 0 : r) << 8), 5000);
		apply_dualsense();
	}
	haptics_close();
	DsEffects free_triggers, mic_light_off;
	ds_trigger_clear(&free_triggers, 0);
	ds_mic_report(&mic_light_off, false);
	for(int i = 0; i < MAX_PADS; i++)
		if(pads[i])
		{
			SDL_GameControllerRumble(pads[i], 0, 0, 0);
			ds_send(i, &free_triggers); // the triggers stay stiff after the stream otherwise
			if(mic_enc_ready)
				ds_send(i, &mic_light_off); // the mic light and the controller's own mic back to normal
			SDL_GameControllerClose(pads[i]);
		}
	if(session_done)
		WaitForSingleObject(session_done, 20000);
	if(audio_dev)
		SDL_CloseAudioDevice(audio_dev);
	SDL_Quit();
	return 0;
}

// Test mode (CI): a virtual SDL gamepad presses Cross and PS, pulls L2 fully
// and pushes the left stick fully left; the state sent to the console must match.
static int test_input(void)
{
	SDL_SetHint(SDL_HINT_GAMECONTROLLER_USE_BUTTON_LABELS, "0");
	if(SDL_Init(SDL_INIT_GAMECONTROLLER | SDL_INIT_EVENTS) != 0)
	{
		say("INPUT_FAILED sdl %s", SDL_GetError());
		return 5;
	}
	chiaki_controller_state_set_idle(&pad_state);
	int idx = SDL_JoystickAttachVirtual(SDL_JOYSTICK_TYPE_GAMECONTROLLER, SDL_CONTROLLER_AXIS_MAX, SDL_CONTROLLER_BUTTON_MAX, 0);
	SDL_Event e;
	SDL_Delay(50);
	while(SDL_PollEvent(&e))
		handle_sdl_event(&e);
	if(!pads[0])
		open_pad(idx);
	if(!pads[0])
	{
		say("INPUT_FAILED no virtual pad: %s", SDL_GetError());
		return 5;
	}
	SDL_Joystick *j = SDL_GameControllerGetJoystick(pads[0]);
	SDL_JoystickSetVirtualButton(j, SDL_CONTROLLER_BUTTON_A, 1);
	SDL_JoystickSetVirtualButton(j, SDL_CONTROLLER_BUTTON_GUIDE, 1);
	SDL_JoystickSetVirtualButton(j, SDL_CONTROLLER_BUTTON_START, 1); // held: kept for the menu gesture
	SDL_JoystickSetVirtualAxis(j, SDL_CONTROLLER_AXIS_TRIGGERLEFT, 32767);
	SDL_JoystickSetVirtualAxis(j, SDL_CONTROLLER_AXIS_LEFTX, -32768);
	SDL_GameControllerUpdate();
	while(SDL_PollEvent(&e))
		handle_sdl_event(&e);
	rebuild_pad_state();
	bool ok = (pad_state.buttons & CHIAKI_CONTROLLER_BUTTON_CROSS) && (pad_state.buttons & CHIAKI_CONTROLLER_BUTTON_PS)
		&& !(pad_state.buttons & CHIAKI_CONTROLLER_BUTTON_MOON) && !(pad_state.buttons & CHIAKI_CONTROLLER_BUTTON_OPTIONS) && pad_state.l2_state >= 250 && pad_state.r2_state == 0
		&& pad_state.left_x <= -32000 && pad_state.right_x == 0;
	say("%s buttons=0x%x l2=%u r2=%u lx=%d rx=%d", ok ? "INPUT_OK" : "INPUT_FAILED", pad_state.buttons,
			pad_state.l2_state, pad_state.r2_state, pad_state.left_x, pad_state.right_x);
	SDL_Quit();
	return ok ? 0 : 5;
}

// ---------------------------------------------------------------------------
// Session (libchiaki): direct at home, or through PSN
// ---------------------------------------------------------------------------
static ChiakiHolepunchSession holepunch;
static atomic_bool connecting_psn;

// The PS5 says whether Remote Play may show what's on its screen (v2.30). It
// says no for cloud games and some video apps, when a stream starts or in the
// middle of one. The session stays up and still takes the controller, so the
// PS button can leave the game. "BLOCKED" is for PSRelay's own screens.
static void cant_display_cb(void *user, bool cant)
{
	(void)user;
	if(atomic_exchange(&ps5_blocked, cant) == cant)
		return; // it repeats itself
	say("BLOCKED %d", cant);
	note_say(cant ? L"" : L"Your PS5 can be shown again.", 12000); // blocked: cc_blocked_card says it
}

static void event_cb(ChiakiEvent *e, void *user)
{
	(void)user;
	switch(e->type)
	{
		case CHIAKI_EVENT_CONNECTED:
			session_live = true;
			chiaki_session_set_controller_state(&session, &pad_state);
			say("CONNECTED");
			if(cfg.mic_start)
				mic_request_toggle(); // Settings: start with the mic on
			break;
		case CHIAKI_EVENT_QUIT:
			session_live = false;
			{
				// v1.93: who ended it, unless the user or PSRelay already did.
				char by[200];
				const char *rs = e->quit.reason_str ? e->quit.reason_str : "";
				if(e->quit.reason == CHIAKI_QUIT_REASON_STREAM_CONNECTION_REMOTE_SHUTDOWN
						|| e->quit.reason == CHIAKI_QUIT_REASON_STREAM_CONNECTION_REMOTE_DISCONNECTED)
					snprintf(by, sizeof(by), "%s: %s", !strncmp(rs, "The connection to your PS5 broke", 32) ? "link" : "ps5", rs);
				else
					snprintf(by, sizeof(by), "libchiaki: %s%s%s", chiaki_quit_reason_string(e->quit.reason), rs[0] ? " - " : "", rs);
				end_by_set(by);
			}
			if(!chiaki_quit_reason_is_error(e->quit.reason) && user_closed)
				engine_quit(0, "You closed the stream");
			else
				engine_quit(chiaki_quit_reason_is_error(e->quit.reason) ? 2 : 0,
						e->quit.reason_str ? e->quit.reason_str
						// v1.86: libchiaki's quits with no reason said "Unknown"
						: e->quit.reason == CHIAKI_QUIT_REASON_NONE ? "The connection to the PS5 failed while the stream was starting"
						: chiaki_quit_reason_string(e->quit.reason));
			break;
		case CHIAKI_EVENT_LOGIN_PIN_REQUEST:
			atomic_store(&login_pin_wanted, true);
			say("LOGIN_PIN %d", e->login_pin_request.pin_incorrect ? 1 : 0); // 1: the last one was wrong
			break;
		case CHIAKI_EVENT_VIDEO_FEC_FAILURE:
			// (Only sent when waiting for keyframes, which is off: losses
			// are handled in video_sample_cb.)
			if(cfg.hide_broken && !hold_broken)
			{
				hold_since = now_ms();
				hold_broken = true;
			}
			break;
		case CHIAKI_EVENT_RUMBLE: {
			AcquireSRWLockShared(&ds_lock);
			float gain = ds_intensity.rumble_gain; // the PS5's vibration intensity
			ReleaseSRWLockShared(&ds_lock);
			rumble_left = (int)(e->rumble.left * gain);
			rumble_right = (int)(e->rumble.right * gain);
			break;
		}
		case CHIAKI_EVENT_TRIGGER_EFFECTS:
			AcquireSRWLockExclusive(&ds_lock);
			trig_type_l = e->trigger_effects.type_left;
			trig_type_r = e->trigger_effects.type_right;
			memcpy(trig_l, e->trigger_effects.left, sizeof(trig_l));
			memcpy(trig_r, e->trigger_effects.right, sizeof(trig_r));
			trig_set = trig_pending = true;
			ReleaseSRWLockExclusive(&ds_lock);
			break;
		case CHIAKI_EVENT_HAPTIC_INTENSITY:
		case CHIAKI_EVENT_TRIGGER_INTENSITY:
			AcquireSRWLockExclusive(&ds_lock);
			if(e->type == CHIAKI_EVENT_HAPTIC_INTENSITY)
				ds_intensity_set_haptic(&ds_intensity, ds_weaker((int)e->intensity, cfg.vibration));
			else
				ds_intensity_set_trigger(&ds_intensity, ds_weaker((int)e->intensity, cfg.triggers));
			trig_pending = true; // the intensity rides on the trigger report
			fprintf(stderr, "[psrelay] PS5 intensity: vibration %d, triggers %d\n", ds_intensity.rumble_byte, ds_intensity.trigger_byte);
			ReleaseSRWLockExclusive(&ds_lock);
			break;
		case CHIAKI_EVENT_LED_COLOR:
		{
			int rgb = (e->led_state[0] << 16) | (e->led_state[1] << 8) | e->led_state[2];
			static int seen = -1; // this thread only
			if(cfg.light_bar >= 0 && rgb != seen)
				fprintf(stderr, "[psrelay] light bar from the PS5: %06x%s\n", seen = rgb, ds_led_is_plain(rgb) ? ", yours stays" : "");
			led_pending = cfg.light_bar >= 0 && ds_led_is_plain(rgb) ? cfg.light_bar : rgb;
			break;
		}
		case CHIAKI_EVENT_PLAYER_INDEX:
			player_pending = e->player_index;
			break;
		case CHIAKI_EVENT_MOTION_RESET:
			motion_reset_pending = true;
			break;
		default:
			break;
	}
}

// Test mode (CI): DualSense features without a DualSense. The PS5's
// messages go through event_cb as libchiaki delivers them; the trigger
// report, intensity byte, rumble scaling, haptics (as rumble, and resampled
// for the sound device) and motion (a virtual SDL pad fed gyro and
// accelerometer events) must come out as the controller and the PS5 expect.
static int test_dualsense(void)
{
	bool ok = true;
	char why[160] = "";
#define DS_CHECK(c, m) do { if(ok && !(c)) { ok = false; snprintf(why, sizeof(why), "%s", m); } } while(0)
	DS_CHECK(sizeof(DsEffects) == 47, "effects report isn't 47 bytes");
	ds_intensity_init(&ds_intensity);
	ChiakiEvent ev;
	memset(&ev, 0, sizeof(ev));
	// An adaptive trigger effect from the PS5 becomes SDL's effects report.
	ev.type = CHIAKI_EVENT_TRIGGER_EFFECTS;
	ev.trigger_effects.type_left = 0x21;
	ev.trigger_effects.type_right = 0x26;
	for(int k = 0; k < 10; k++)
	{
		ev.trigger_effects.left[k] = (uint8_t)(k + 1);
		ev.trigger_effects.right[k] = (uint8_t)(0x80 + k);
	}
	event_cb(&ev, NULL);
	DS_CHECK(trig_pending && trig_set, "trigger effect wasn't queued");
	DsEffects e;
	const uint8_t *b = (const uint8_t *)&e;
	ds_current_triggers(&e);
	DS_CHECK(b[0] == 0x0c && b[1] == 0x40 && b[21] == 0x21 && b[22] == 1 && b[31] == 10
			&& b[10] == 0x26 && b[11] == 0x80 && b[20] == 0x89 && b[36] == 0x00, "trigger report bytes");
	// The PS5's intensity settings: triggers Weak, vibration Medium.
	ev.type = CHIAKI_EVENT_TRIGGER_INTENSITY;
	ev.intensity = Weak;
	event_cb(&ev, NULL);
	ev.type = CHIAKI_EVENT_HAPTIC_INTENSITY;
	ev.intensity = Medium;
	event_cb(&ev, NULL);
	ds_current_triggers(&e);
	DS_CHECK(b[36] == 0x92 && b[21] == 0x21, "intensity byte (weak triggers, medium vibration)");
	ev.type = CHIAKI_EVENT_RUMBLE;
	ev.rumble.left = 200;
	ev.rumble.right = 100;
	event_cb(&ev, NULL);
	DS_CHECK(rumble_left == 100 && rumble_right == 50, "rumble not scaled by the PS5's vibration intensity");
	// Trigger effects Off on the PS5: free triggers.
	ev.type = CHIAKI_EVENT_TRIGGER_INTENSITY;
	ev.intensity = Off;
	event_cb(&ev, NULL);
	ds_current_triggers(&e);
	DS_CHECK(b[21] == DS_TRIGGER_OFF && b[10] == DS_TRIGGER_OFF && b[22] == 0 && b[36] == 0xF2, "trigger effects Off didn't free the triggers");
	// Haptics: 10 ms of a 200 Hz buzz. No sound device here: rumble.
	int16_t pkt[60];
	for(int k = 0; k < 30; k++)
		pkt[2 * k] = pkt[2 * k + 1] = (int16_t)(8000 * sin(2 * M_PI * 200 * k / DS_HAPTICS_RATE));
	haptics_frame_cb((uint8_t *)pkt, sizeof(pkt), NULL);
	DS_CHECK(haptics_rumble_n == 1 && haptics_rumble_sum > 4000, "haptics didn't become rumble");
	int16_t silent[60] = { 0 };
	DS_CHECK(ds_haptics_rumble(silent, 30) == 0, "silent haptics rumbled");
	static int16_t quad[30 * DS_HAPTICS_UPSAMPLE * 4];
	DsHapticsResampler rs = { 0 };
	size_t n = ds_haptics_to_quad48k(&rs, pkt, 30, quad);
	DS_CHECK(n == 480 && quad[0] == 0 && quad[1] == 0 && quad[4 * 15 + 2] == pkt[0] && quad[4 * 479 + 3] == pkt[59]
			&& quad[4 * 31 + 2] == pkt[2], "haptics resampled to 48 kHz 4 channels");
	// Vibration Off on the PS5: haptics stop.
	ev.type = CHIAKI_EVENT_HAPTIC_INTENSITY;
	ev.intensity = Off;
	event_cb(&ev, NULL);
	haptics_frame_cb((uint8_t *)pkt, sizeof(pkt), NULL);
	DS_CHECK(haptics_rumble_n == 1, "haptics went on with vibration Off");
	DS_CHECK(ds_is_haptics_device("Speakers (DualSense Wireless Controller)") && ds_is_haptics_device("Speakers (Wireless Controller)")
			&& !ds_is_haptics_device("Headset (Xbox Wireless Controller)") && !ds_is_haptics_device("Speakers (Realtek(R) Audio)"),
			"DualSense sound device names");

	// Motion: a virtual pad (SDL2 can't give it sensors, so it's marked as
	// having them) fed 0.8 s of turning at 1 rad/s around the vertical axis.
	SDL_SetHint(SDL_HINT_GAMECONTROLLER_USE_BUTTON_LABELS, "0");
	if(SDL_Init(SDL_INIT_GAMECONTROLLER | SDL_INIT_EVENTS) != 0)
	{
		say("DUALSENSE_FAILED sdl %s", SDL_GetError());
		return 5;
	}
	chiaki_controller_state_set_idle(&pad_state);
	int idx = SDL_JoystickAttachVirtual(SDL_JOYSTICK_TYPE_GAMECONTROLLER, SDL_CONTROLLER_AXIS_MAX, SDL_CONTROLLER_BUTTON_MAX, 0);
	SDL_Event se;
	SDL_Delay(50);
	while(SDL_PollEvent(&se))
		handle_sdl_event(&se);
	if(!pads[0])
		open_pad(idx);
	if(!pads[0])
	{
		say("DUALSENSE_FAILED no virtual pad: %s", SDL_GetError());
		return 5;
	}
	SDL_JoystickID jid = SDL_JoystickInstanceID(SDL_GameControllerGetJoystick(pads[0]));
	pad_motion[0] = true;
	motion_pad = 0;
	pad_motion_reset(0);
	float start_w = 0, start_x = 0, start_y = 0, start_z = 0;
	for(int k = 0; k < 200; k++)
	{
		for(int which = 0; which < 2; which++)
		{
			memset(&se, 0, sizeof(se));
			se.type = SDL_CONTROLLERSENSORUPDATE;
			se.csensor.which = jid;
			se.csensor.sensor = which ? SDL_SENSOR_GYRO : SDL_SENSOR_ACCEL;
			se.csensor.timestamp = (Uint32)(k * 4);
#if SDL_VERSION_ATLEAST(2, 26, 0)
			se.csensor.timestamp_us = (Uint64)k * 4000 + 1;
#endif
			se.csensor.data[0] = 0.0f;
			se.csensor.data[1] = which ? 1.0f : SDL_STANDARD_GRAVITY;
			se.csensor.data[2] = 0.0f;
			DS_CHECK(handle_sdl_event(&se), "sensor event not taken");
		}
		if(k == 0)
		{
			start_w = pad_state.orient_w; start_x = pad_state.orient_x;
			start_y = pad_state.orient_y; start_z = pad_state.orient_z;
		}
	}
	DS_CHECK(fabsf(pad_state.gyro_y - 1.0f) < 1e-4f && fabsf(pad_state.accel_y - 1.0f) < 0.01f
			&& fabsf(pad_state.gyro_x) < 1e-4f, "gyro / accelerometer values");
	float dot = start_w * pad_state.orient_w + start_x * pad_state.orient_x + start_y * pad_state.orient_y + start_z * pad_state.orient_z;
	DS_CHECK(fabsf(dot) < 0.99f, "orientation didn't follow the turn");
	float turned_w = pad_state.orient_w;
	// The PS5's re-centre: back to straight ahead.
	ev.type = CHIAKI_EVENT_MOTION_RESET;
	event_cb(&ev, NULL);
	apply_dualsense();
	dot = start_w * pad_state.orient_w + start_x * pad_state.orient_x + start_y * pad_state.orient_y + start_z * pad_state.orient_z;
	DS_CHECK(fabsf(dot) > 0.999f, "re-centre didn't reset the orientation");
	// Unplugged: a still, level controller again.
	SDL_JoystickDetachVirtual(idx);
	SDL_Delay(20);
	SDL_GameControllerUpdate();
	while(SDL_PollEvent(&se))
		handle_sdl_event(&se);
	DS_CHECK(!pads[0] && motion_pad < 0 && pad_state.gyro_y == 0.0f, "motion left over after the controller went");
	say("%s %s turned_w=%.3f rumble=%u", ok ? "DUALSENSE_OK" : "DUALSENSE_FAILED", why, turned_w,
			haptics_rumble_n ? haptics_rumble_sum / haptics_rumble_n : 0);
#undef DS_CHECK
	SDL_Quit();
	return ok ? 0 : 5;
}

// Test mode (CI): the microphone without a microphone or a PS5. A 1 kHz
// tone goes through the capture callback in uneven pieces (as a sound card
// hands it over); every 10 ms frame must come out of Opus at exactly the
// 40 bytes libchiaki's sender sends (it drops any other size), and decode
// back to the tone. Also: the mic button (SDL's Misc1) on a DualSense, the
// mute/unmute steps, the DualSense's mic light and the Control Center button.
static OpusEncoder *test_mic_opus;
static OpusDecoder *test_mic_dec;
static int test_mic_packets, test_mic_bad;
static double test_mic_in_energy, test_mic_out_energy;
static int test_mic_crossings, test_mic_out_samples;
static int16_t test_mic_last;

static void test_mic_encode(int16_t *frame, void *user)
{
	(void)user;
	uint8_t pkt[64];
	int r = opus_encode(test_mic_opus, frame, MIC_FRAME, pkt, 40);
	test_mic_packets++;
	if(r != 40)
	{
		test_mic_bad++;
		return;
	}
	int16_t out[MIC_FRAME * MIC_CHANNELS];
	int n = opus_decode(test_mic_dec, pkt, r, out, MIC_FRAME, 0);
	if(n != MIC_FRAME || test_mic_packets <= 10) // the decoder settles first
		return;
	for(int i = 0; i < n; i++)
	{
		int16_t v = out[i * 2];
		test_mic_out_energy += (double)v * v;
		if((v >= 0) != (test_mic_last >= 0))
			test_mic_crossings++;
		test_mic_last = v;
		test_mic_out_samples++;
	}
}

static int test_mic(void)
{
	bool ok = true;
	char why[160] = "";
#define MIC_CHECK(c, m) do { if(ok && !(c)) { ok = false; snprintf(why, sizeof(why), "%s", m); } } while(0)
	// libchiaki's encoder settings (opusencoder.c): restricted low delay,
	// constant bitrate that fills 40 bytes per 480 samples, music, no phase inversion.
	int err;
	test_mic_opus = opus_encoder_create(MIC_RATE, MIC_CHANNELS, OPUS_APPLICATION_RESTRICTED_LOWDELAY, &err);
	MIC_CHECK(err == OPUS_OK, "opus encoder");
	test_mic_dec = opus_decoder_create(MIC_RATE, MIC_CHANNELS, &err);
	MIC_CHECK(err == OPUS_OK, "opus decoder");
	if(!ok)
	{
		say("MIC_FAILED %s", why);
		return 6;
	}
	opus_encoder_ctl(test_mic_opus, OPUS_SET_BITRATE(40 * 8 * MIC_RATE / MIC_FRAME));
	opus_encoder_ctl(test_mic_opus, OPUS_SET_VBR(0));
	opus_encoder_ctl(test_mic_opus, OPUS_SET_SIGNAL(OPUS_SIGNAL_MUSIC));
	opus_encoder_ctl(test_mic_opus, OPUS_SET_PHASE_INVERSION_DISABLED(1));
	mic_encode = test_mic_encode;

	// One second of a 1 kHz tone, handed over in uneven pieces.
	static int16_t tone[MIC_RATE * MIC_CHANNELS];
	for(int i = 0; i < MIC_RATE; i++)
	{
		int16_t v = (int16_t)(8000.0 * sin(2.0 * M_PI * 1000.0 * i / MIC_RATE));
		tone[2 * i] = tone[2 * i + 1] = v;
		if(i >= 10 * MIC_FRAME)
			test_mic_in_energy += (double)v * v;
	}
	static const int pieces[] = {441 * 2, 1024 * 2, 7 * 2, 960 * 2, 3 * 2, 480 * 2};
	atomic_store(&mic_sending, false);
	mic_capture_cb(NULL, (Uint8 *)tone, 960 * 4);
	MIC_CHECK(test_mic_packets == 0, "sound sent while muted");
	atomic_store(&mic_sending, true);
	mic_framer_reset(&mic_framer);
	size_t at = 0, total = sizeof(tone) / sizeof(tone[0]);
	for(int k = 0; at < total; k++)
	{
		size_t n = (size_t)pieces[k % 6];
		if(n > total - at)
			n = total - at;
		mic_capture_cb(NULL, (Uint8 *)(tone + at), (int)(n * sizeof(int16_t)));
		at += n;
	}
	atomic_store(&mic_sending, false);
	double secs = test_mic_out_samples / (double)MIC_RATE;
	double hz = secs > 0 ? test_mic_crossings / 2.0 / secs : 0;
	double level = test_mic_in_energy > 0 ? sqrt(test_mic_out_energy / test_mic_in_energy) : 0;
	MIC_CHECK(test_mic_packets == 100, "not 100 frames from one second");
	MIC_CHECK(test_mic_bad == 0, "an Opus frame wasn't 40 bytes (libchiaki would drop it)");
	MIC_CHECK(hz > 950 && hz < 1050, "the tone didn't come back as 1 kHz");
	MIC_CHECK(level > 0.5 && level < 1.5, "the tone came back too quiet or too loud");

	// Mute / unmute steps: "mic connect" only on the first unmute.
	MicState st = {.enabled = true};
	MicPlan p = mic_toggle(&st);
	MIC_CHECK((p.steps & (MIC_DO_OPEN | MIC_DO_CONNECT | MIC_DO_TOGGLE)) == (MIC_DO_OPEN | MIC_DO_CONNECT | MIC_DO_TOGGLE) && p.toggle_arg,
			"first unmute steps");
	mic_done(&st, &p);
	p = mic_toggle(&st);
	MIC_CHECK(p.steps == (MIC_DO_TOGGLE | MIC_DO_CLOSE | MIC_DO_LED) && !p.toggle_arg, "mute steps");
	mic_done(&st, &p);
	p = mic_toggle(&st);
	MIC_CHECK(!(p.steps & MIC_DO_CONNECT) && st.connected && !st.live, "second unmute connects again");

	// The DualSense's mic light.
	DsEffects e;
	const uint8_t *b = (const uint8_t *)&e;
	ds_mic_report(&e, true);
	MIC_CHECK(b[1] == 0x03 && b[8] == 0x01 && b[9] == 0x08 && b[0] == 0 && b[10] == 0, "mic light report (muted)");
	ds_mic_report(&e, false);
	MIC_CHECK(b[1] == 0x03 && b[8] == 0x00 && b[9] == 0x00, "mic light report (on)");

	// The Control Center's Mic button asks the engine; off in Settings it does nothing.
	CcState s;
	memset(&s, 0, sizeof(s));
	s.focus = CC_MIC;
	MIC_CHECK(cc_key(&s, "cross").what == CC_DO_SET, "Control Center Mic button");
	s.mic = 3;
	MIC_CHECK(cc_key(&s, "cross").what != CC_DO_SET, "Control Center Mic button with the mic off in Settings");

	// The mic button on a DualSense: a press for the mic thread, never a button for the PS5.
	if(SDL_Init(SDL_INIT_AUDIO | SDL_INIT_GAMECONTROLLER | SDL_INIT_EVENTS) != 0)
		MIC_CHECK(false, "SDL init");
	int idx = SDL_JoystickAttachVirtual(SDL_JOYSTICK_TYPE_GAMECONTROLLER, SDL_CONTROLLER_AXIS_MAX, SDL_CONTROLLER_BUTTON_MAX, 0);
	SDL_Event se;
	SDL_Delay(50);
	while(SDL_PollEvent(&se))
		handle_sdl_event(&se);
	if(!pads[0] && idx >= 0)
		open_pad(idx);
	MIC_CHECK(pads[0] != NULL, "no virtual pad");
	if(pads[0])
	{
		cfg.mic = true;
		mic_wake = CreateEventW(NULL, FALSE, FALSE, NULL);
		pad_ds[0] = true; // as if it were a DualSense
		memset(&se, 0, sizeof(se));
		se.type = SDL_CONTROLLERBUTTONDOWN;
		se.cbutton.which = SDL_JoystickInstanceID(SDL_GameControllerGetJoystick(pads[0]));
		se.cbutton.button = SDL_CONTROLLER_BUTTON_MISC1;
		handle_sdl_event(&se);
		MIC_CHECK(atomic_load(&mic_toggles) == 0, "mic button acted on press, not release");
		se.type = SDL_CONTROLLERBUTTONUP;
		handle_sdl_event(&se);
		MIC_CHECK(atomic_load(&mic_toggles) == 1, "mic button didn't ask to toggle");
		rebuild_pad_state();
		MIC_CHECK(pad_state.buttons == 0, "mic button reached the PS5's buttons");
		pad_ds[0] = false;
		handle_sdl_event(&se);
		MIC_CHECK(atomic_load(&mic_toggles) == 1, "another controller's Misc1 (Xbox Share) toggled the mic");
		CloseHandle(mic_wake);
		mic_wake = NULL;
	}
	// Input devices here (CI has none; on a PC this lists what Auto would pick).
	int n = SDL_GetNumAudioDevices(1);
	const char *names[32];
	for(int i = 0; i < n && i < 32; i++)
		names[i] = SDL_GetAudioDeviceName(i, 1);
	int pick = mic_pick(names, n < 32 ? n : 32, cfg.mic_device);
	fprintf(stderr, "[psrelay] %d input devices; Auto uses %s\n", n, pick >= 0 ? names[pick] : "Windows' default");
	say("%s %s packets=%d hz=%.0f level=%.2f", ok ? "MIC_OK" : "MIC_FAILED", why, test_mic_packets, hz, level);
#undef MIC_CHECK
	opus_encoder_destroy(test_mic_opus);
	opus_decoder_destroy(test_mic_dec);
	SDL_Quit();
	return ok ? 0 : 6;
}

// ---------------------------------------------------------------------------
// Decode thread. libchiaki hands over each frame on its network thread. If
// that thread also decoded (FFmpeg's send_packet), any hold-up in decoding or
// drawing (a slow GPU, a window over the stream) stalled packet reception:
// Windows then dropped packets and frames had to be recovered with a new
// keyframe. Now the network thread only copies the frame into a queue and
// goes straight back to receiving; this thread feeds the decoder.
// ---------------------------------------------------------------------------

// Counts the video that arrives (for the STATS bitrate) and queues it.
static bool video_sample_cb(uint8_t *buf, size_t buf_size, int32_t frames_lost, bool frame_recovered, void *user)
{
	(void)user;
	// libchiaki's receive thread (packets -> frames -> here) ran at normal
	// priority while the decode and render threads it feeds were boosted (v1.57).
	boost_once("network");
	last_video_in_ms = (long long)now_ms(); // the freeze guard: video is still arriving
	InterlockedExchangeAdd64(&video_bytes, (LONG64)buf_size);
	InterlockedExchangeAdd64(&video_bytes_1s, (LONG64)buf_size);
	if(frames_lost > 0)
	{
		net_lost += frames_lost;
		// A frame was lost beyond repair: the next ones may smear until the
		// PS5 has re-referenced. Smart frame recovery holds the last good
		// picture meanwhile; a burst counts as one episode.
		double t = now_ms();
		if(t - last_loss_ms > 1000.0)
			fec_failures++;
		last_loss_ms = t;
		if(cfg.hide_broken && !hold_broken)
		{
			hold_since = t;
			hold_broken = true;
		}
	}
	uint8_t *copy = malloc(buf_size + AV_INPUT_BUFFER_PADDING_SIZE);
	if(!copy)
		return false;
	memcpy(copy, buf, buf_size);
	memset(copy + buf_size, 0, AV_INPUT_BUFFER_PADDING_SIZE);
	AcquireSRWLockExclusive(&dq_lock);
	if(decode_fell_behind(dq_len, dq_len ? dq[dq_head].arrived_ms : 0.0, now_ms()))
	{
		// Decoding has fallen behind (see DECODE_BACKLOG): drop what's waiting,
		// tell the decoder how many frames it won't see, ask the PS5 for a
		// keyframe and keep the last good picture until it's here.
		int n = 0;
		while(dq_len > 0)
		{
			free(dq[dq_head].data);
			dq_head = (dq_head + 1) % DECODE_QUEUE;
			dq_len--;
			n++;
		}
		local_dropped += n;
		frames_lost += n;
		queue_flushes++;
		if(now_ms() - last_loss_ms > 400.0) // mid-loss, the render thread asks once damage has lasted 1 s (hold_decide)
			want_idr = true;
		if(cfg.hide_broken && !hold_broken)
		{
			hold_since = now_ms();
			hold_broken = true;
		}
		fprintf(stderr, "[psrelay] decoding fell behind: dropped %d waiting frames, asking for a keyframe\n", n);
	}
	// When the frame's first packet came out of libchiaki's reorder queue
	// (patched videoreceiver.c, same thread, same clock): network assembly time.
	double done = now_ms(), first = done;
	uint64_t first_us = psrelay_frame_first_us, now_us = chiaki_time_now_monotonic_us();
	if(first_us && now_us >= first_us && now_us - first_us < 2000000)
		first = done - (double)(now_us - first_us) / 1000.0;
	dq[(dq_head + dq_len) % DECODE_QUEUE] = (QueuedFrame){ copy, buf_size, frames_lost, frame_recovered, done, first };
	dq_len++;
	ReleaseSRWLockExclusive(&dq_lock);
	WakeConditionVariable(&dq_cond);
	return true;
}

// Every keyframe request goes through here (decode thread only): at most one a
// second, libchiaki's own retry interval. Before v1.55 each frame that failed
// to decode asked again, and libchiaki doesn't limit them: after a loss that
// could be one request per frame, each answered with a big keyframe burst.
// v1.72: at most one every 2.5 s (was 1 s; see HOLD_IDR_FIRST_GAP).
#define IDR_MIN_GAP_MS 2500.0
static void request_idr_limited(void)
{
	static double last_sent;
	double t = now_ms();
	if(t - last_sent < IDR_MIN_GAP_MS)
		return;
	last_sent = t;
	idr_requests++;
	chiaki_session_request_idr(&session);
}

static DWORD WINAPI decode_thread(LPVOID arg)
{
	(void)arg;
	boost_thread("decode");
	while(true)
	{
		AcquireSRWLockExclusive(&dq_lock);
		while(running && dq_len == 0 && !want_idr)
			SleepConditionVariableSRW(&dq_cond, &dq_lock, 100, 0);
		if(!running && dq_len == 0)
		{
			ReleaseSRWLockExclusive(&dq_lock);
			break;
		}
		if(dq_len == 0)
		{
			// v1.71: a keyframe asked for while no frame reaches the decoder
			// (every one lost, see picture_watch) goes out now; before, it
			// waited for a frame to decode and so never went out.
			ReleaseSRWLockExclusive(&dq_lock);
			if(atomic_exchange(&want_idr, false) && session_running)
				request_idr_limited();
			continue;
		}
		QueuedFrame f = dq[dq_head];
		dq_head = (dq_head + 1) % DECODE_QUEUE;
		dq_len--;
		ReleaseSRWLockExclusive(&dq_lock);
		if(!running)
		{
			free(f.data);
			continue;
		}
		if(atomic_exchange(&want_idr, false) && session_running)
			request_idr_limited();
		static LatProbe probe; // latency test: button -> bigger frame (latency.h)
		long long press_us = atomic_exchange(&lat_press_us, 0);
		if(press_us)
			lat_probe_press(&probe, (double)press_us / 1000.0);
		double dec_start = now_ms();
		decode_damage = false;
		bool ok = chiaki_ffmpeg_decoder_video_sample_cb(f.data, f.size, f.lost, f.recovered, &decoder);
		free(f.data);
		// v2.16: a frame the decoder rejects no longer asks for a keyframe by
		// itself. That ask skipped the tuned wait (hold_decide: 700 ms while
		// packets are still being lost) and used up request_idr_limited's
		// 2.5 s slot, so the better-timed ask just after was dropped. Damaged
		// frames go through hold_decide, and no picture at all through
		// picture_watch (after 1 s), as the loss replay models them.
		(void)ok;
		int32_t dropped = 0;
		ChiakiFfmpegFrame fr = chiaki_ffmpeg_decoder_pull_frame(&decoder, &dropped);
		// The decoder's count includes the network losses we handed it with
		// the frame (f.lost); only the rest were dropped on this PC.
		if(dropped > f.lost)
			local_dropped += dropped - (f.lost > 0 ? f.lost : 0);
		if(fr.frame)
		{
			double decoded_at = now_ms(), decoded = decoded_at - f.arrived_ms;
			decode_ms_avg = decode_ms_avg ? decode_ms_avg * 0.95 + decoded * 0.05 : decoded;
			if(decoded >= 0 && decoded < 60000)
				stat_max(&stat_decode_max_ms, (long)decoded);
			bool damaged = atomic_exchange(&decode_damage, false) || fr.recovered
					|| (fr.frame->decode_error_flags != 0) || (fr.frame->flags & AV_FRAME_FLAG_CORRUPT);
			double answers = cfg.latency_test ? lat_probe_frame(&probe, f.first_ms, (double)f.size, is_keyframe(fr.frame), damaged, decoded_at) : 0;
			LatTimes lt = { .first = f.first_ms, .complete = f.arrived_ms, .dec_start = dec_start, .decoded = decoded_at,
					.bytes = (uint32_t)f.size, .press = answers };
			AcquireSRWLockExclusive(&latest_lock);
			if(latest.frame)
			{
				av_frame_free(&latest.frame);
				superseded++;
				if(cfg.latency_test)
					lat_csv_frame(&latest_lat, false);
				if(!lt.press && latest_lat.press) // the newer picture shows the reaction too
					lt.press = latest_lat.press;
			}
			latest = fr;
			latest_arrived_ms = f.arrived_ms;
			latest_lat = lt;
			latest_damaged = damaged;
			ReleaseSRWLockExclusive(&latest_lock);
			SetEvent(frame_event);
		}
	}
	return 0;
}

// v1.73: router discovery (UPnP) alongside the PSN session create.
static DWORD WINAPI upnp_thread_func(LPVOID arg)
{
	double t0 = now_ms();
	chiaki_holepunch_upnp_discover((ChiakiHolepunchSession)arg);
	fprintf(stderr, "[psrelay] router discovery (UPnP) took %.0f ms (alongside)\n", now_ms() - t0);
	return 0;
}

static const char *psn_error_text(ChiakiErrorCode err)
{
	switch(err)
	{
		case CHIAKI_ERR_HOST_DOWN:
			return "Your PS5 didn't answer through PSN. Check it's connected to the internet (cable or Wi-Fi), and that it's on or in rest mode with Stay Connected to the Internet turned on";
		case CHIAKI_ERR_HOST_UNREACH:
			return "PSN found your PS5 but couldn't open a connection to it. A router or firewall on one side is blocking it";
		case CHIAKI_ERR_TIMEOUT:
			return "Sony's PSN servers didn't answer in time while setting up the connection";
		default:
			return "Couldn't connect to your PS5 through PSN";
	}
}

// Runs on its own thread: PSN setup takes a few seconds.
static DWORD WINAPI session_thread(LPVOID arg)
{
	(void)arg;
	ChiakiConnectInfo ci;
	memset(&ci, 0, sizeof(ci));
	bool psn = cfg.duid[0] != 0;
	ci.ps5 = cfg.ps5;
	ci.host = cfg.host;
	memcpy(ci.regist_key, cfg.regist_key, sizeof(ci.regist_key));
	memcpy(ci.morning, cfg.morning, sizeof(ci.morning));
	ci.video_profile.width = (unsigned)cfg.width;
	ci.video_profile.height = (unsigned)cfg.height;
	ci.video_profile.max_fps = (unsigned)cfg.fps;
	ci.video_profile.bitrate = (unsigned)cfg.bitrate_kbps;
	ci.video_profile.codec = cfg.codec;
	ci.video_profile_auto_downgrade = true;
	ci.enable_keyboard = false;
	// DualSense features when one is connected now (chiaki-ng always turns
	// them on; PSRelay only for a DualSense). Other controllers keep plain
	// rumble: in DualSense mode games send haptics instead, which only a
	// DualSense plays well.
	AcquireSRWLockExclusive(&ds_lock);
	ds_intensity_init(&ds_intensity);
	ds_intensity_set_haptic(&ds_intensity, cfg.vibration);
	ds_intensity_set_trigger(&ds_intensity, cfg.triggers);
	ReleaseSRWLockExclusive(&ds_lock);
	ds_on = cfg.dualsense && dualsense_connected();
	if(ds_on && (cfg.vibration > 1 || cfg.triggers > 1))
		trig_set = trig_pending = true; // the levels ride on the trigger report
	if(cfg.dualsense)
		led_pending = cfg.light_bar;
	ci.enable_dualsense = ds_on;
	fprintf(stderr, "[psrelay] DualSense features %s\n", ds_on ? "on (haptics, adaptive triggers, light bar)"
			: cfg.dualsense ? "off: no DualSense connected at the start" : "off in Settings");
	ci.audio_video_disabled = CHIAKI_NONE_DISABLED;
	// What the console is told about packet loss is capped (libchiaki's
	// congestion control); the console lowers its bitrate as reported loss
	// rises. Strong recovery reports more of it, so it backs off sooner.
	ci.packet_loss_max = cfg.recovery >= 2 ? 0.12 : 0.05;
	// Like chiaki-ng's default: after a frame FEC couldn't repair, libchiaki
	// reports it to the PS5 (which re-references good frames) and keeps
	// decoding, instead of stopping until a keyframe arrives. Waiting for the
	// keyframe froze the picture for up to a minute when the PS5's control
	// channel was slow to answer the request. Smart frame recovery hides the
	// brief smear instead.
	ci.enable_idr_on_fec_failure = false;
	if(psn)
	{
		// The console pairs with this PC again over the PSN tunnel, using
		// the PSN account (libchiaki session.c), so no keys are needed here.
		say("STATUS Signing in to PSN's connection service");
		holepunch = chiaki_holepunch_session_init(cfg.psn_token, &engine_log);
		psn_session_used = holepunch != NULL;
		if(!holepunch)
		{
			engine_quit(1, "Couldn't start a PSN connection. Sign in to PSN again in PSRelay");
			return 0;
		}
		ci.holepunch_session = holepunch;
		memcpy(ci.psn_account_id, cfg.psn_account_id, sizeof(ci.psn_account_id));
	}
	if(chiaki_session_init(&session, &ci, &engine_log) != CHIAKI_ERR_SUCCESS)
	{
		engine_quit(1, "couldn't start the session");
		return 0;
	}
	session_started = true; // from here, chiaki_session_fini frees the PSN session too
	ChiakiAudioSink sink;
	chiaki_opus_decoder_init(&opus, &engine_log);
	chiaki_opus_decoder_set_cb(&opus, audio_settings_cb, audio_frame_cb, NULL);
	chiaki_opus_decoder_get_sink(&opus, &sink);
	chiaki_session_set_audio_sink(&session, &sink);
	chiaki_session_set_video_sample_cb(&session, video_sample_cb, &decoder);
	chiaki_session_set_event_cb(&session, event_cb, NULL);
	ChiakiCtrlDisplaySink display_sink = { .user = NULL, .cantdisplay_cb = cant_display_cb };
	chiaki_session_ctrl_set_display_sink(&session, &display_sink);
	if(ds_on)
	{
		ChiakiAudioSink haptics_sink = { .user = NULL, .frame_cb = haptics_frame_cb };
		chiaki_session_set_haptics_sink(&session, &haptics_sink);
	}
	mic_setup();

	if(psn)
	{
		connecting_psn = true;
		double t_phase = now_ms(), t_start = t_phase;
#define PHASE(name) do { double t_ = now_ms(); fprintf(stderr, "[psrelay] %s took %.0f ms\n", name, t_ - t_phase); t_phase = t_; } while(0)
		uint8_t duid[128];
		size_t duid_len = hex_to_bytes(cfg.duid, duid, sizeof(duid));
		// v1.73: router discovery (UPnP) runs while PSN creates the session,
		// saving its ~2 s on every connect and reconnect. v1.47 tried this and
		// one wait could swallow the other's wake-up (libchiaki signalled one
		// waiter, 2 Dec, v1.48); libchiaki now wakes both (patch_psn_connect)
		// and each checks its own state. The offer, next, needs its result.
		HANDLE upnp_thread = CreateThread(NULL, 0, upnp_thread_func, holepunch, 0, NULL);
		ChiakiErrorCode err = CHIAKI_ERR_SUCCESS;
		if(!upnp_thread)
			upnp_thread_func(holepunch);
		say("STATUS Asking PSN for your PS5");
		err = chiaki_holepunch_session_create(holepunch);
		PHASE("PSN session create (with router discovery alongside)");
		if(upnp_thread)
		{
			WaitForSingleObject(upnp_thread, INFINITE);
			CloseHandle(upnp_thread);
			PHASE("router discovery (UPnP) after that");
		}
		if(err == CHIAKI_ERR_SUCCESS)
		{
			err = holepunch_session_create_offer(holepunch);
			PHASE("connection offer");
		}
		if(err == CHIAKI_ERR_SUCCESS)
		{
			say("STATUS Waiting for your PS5 to answer (from rest mode this can take a minute or two)");
			// v1.82: an answering PS5 joins within about 18 s; when it doesn't,
			// a fresh session works where waiting longer didn't. The app asks
			// for 20 s, and for the full wait on the try after a no-answer.
			psrelay_psn_join_wait_ms = cfg.psn_join_wait_s * 1000;
			if(cfg.psn_join_wait_s)
				fprintf(stderr, "[psrelay] the PS5 has %d s to join the PSN session\n", cfg.psn_join_wait_s);
			err = chiaki_holepunch_session_start(holepunch, duid, cfg.ps5 ? CHIAKI_HOLEPUNCH_CONSOLE_TYPE_PS5 : CHIAKI_HOLEPUNCH_CONSOLE_TYPE_PS4);
			PHASE("PS5 answer");
		}
		if(err == CHIAKI_ERR_SUCCESS)
		{
			say("STATUS Opening a connection to your PS5. Through PSN this can take up to a minute");
			err = chiaki_holepunch_session_punch_hole(holepunch, CHIAKI_HOLEPUNCH_PORT_TYPE_CTRL);
			PHASE("direct connection (hole punch)");
		}
		fprintf(stderr, "[psrelay] PSN connection took %.0f ms in all\n", now_ms() - t_start);
#undef PHASE
		connecting_psn = false;
		(void)duid_len;
		if(err != CHIAKI_ERR_SUCCESS)
		{
			if(running)
				engine_quit(2, err == CHIAKI_ERR_HOST_DOWN && psrelay_psn_join_timed_out
					? "Your PS5 didn't answer through PSN this time. Asking again with a fresh request, with more time in case it's waking from rest mode"
					: psn_error_text(err));
			return 0;
		}
		say("STATUS Connected through PSN, starting the stream");
	}
	if(!running)
		return 0;
	// Experiment switches in PSRelay's libchiaki patches (scripts/patch_libchiaki.py).
	psrelay_launch_rtt_ms = cfg.exp_launch_rtt_ms;
	psrelay_start_bitrate = cfg.exp_start_bitrate ? 1 : 0;
	if(cfg.exp_bitrate_nudge)
		fprintf(stderr, "[psrelay] experiment: bitrate nudge on (Takion DEBUG/BITRATE when the PS5 target stays low)\n");
	if(cfg.exp_launch_rtt_ms || cfg.exp_start_bitrate)
		fprintf(stderr, "[psrelay] experiment: launch rtt %s%d ms, start bitrate %s\n", cfg.exp_launch_rtt_ms ? "" : "measured, not ", cfg.exp_launch_rtt_ms, cfg.exp_start_bitrate ? "sent" : "zeros");
	if(chiaki_session_start(&session) != CHIAKI_ERR_SUCCESS)
	{
		engine_quit(1, "couldn't start the session");
		return 0;
	}
	session_running = true;
	return 0;
}

// Test mode: feed a local stream through the same decoder, frame by frame.
static DWORD WINAPI test_feed_thread(LPVOID arg)
{
	(void)arg;
	FILE *fp = fopen(cfg.test_file, "rb");
	if(!fp)
	{
		engine_quit(4, "test file missing");
		return 0;
	}
	fseek(fp, 0, SEEK_END);
	long size = ftell(fp);
	fseek(fp, 0, SEEK_SET);
	uint8_t *data = malloc((size_t)size + AV_INPUT_BUFFER_PADDING_SIZE);
	fread(data, 1, (size_t)size, fp);
	fclose(fp);
	memset(data + size, 0, AV_INPUT_BUFFER_PADDING_SIZE);

	const AVCodec *c = avcodec_find_decoder(cfg.test_codec);
	AVCodecParserContext *parser = av_parser_init(cfg.test_codec);
	AVCodecContext *pctx = avcodec_alloc_context3(c);
	uint8_t *p = data;
	int left = (int)size;
	while(running)
	{
		if(left <= 0)
		{
			// Play the clip again until the test has its frames: on a slow
			// (software) GPU the first frames can take longer than the clip.
			p = data;
			left = (int)size;
		}
		uint8_t *out;
		int out_size;
		int used = av_parser_parse2(parser, pctx, &out, &out_size, p, left, AV_NOPTS_VALUE, AV_NOPTS_VALUE, 0);
		p += used;
		left -= used;
		if(cfg.test_freeze_cc && frames_rendered >= 3)
		{
			Sleep(10); // test: the stream freezes (no more frames)
			continue;
		}
		if(out_size > 0)
		{
			video_sample_cb(out, (size_t)out_size, 0, false, &decoder);
			Sleep(1000 / (cfg.fps > 0 ? cfg.fps : 60));
			while(running && dq_len > 4) // a slow (software) GPU: never drop test frames
				Sleep(2);
		}
	}
	uint8_t *out;
	int out_size;
	av_parser_parse2(parser, pctx, &out, &out_size, NULL, 0, AV_NOPTS_VALUE, AV_NOPTS_VALUE, 0);
	if(out_size > 0)
		video_sample_cb(out, (size_t)out_size, 0, false, &decoder);
	av_parser_close(parser);
	avcodec_free_context(&pctx);
	free(data);
	return 0;
}

// ---------------------------------------------------------------------------
// Commands from PSRelay after the configuration (one per line on stdin).
// stdin closing means PSRelay itself has gone: end the stream with it.
static void login_pin_entered(char *pin)
{
	size_t n = strspn(pin, "0123456789");
	if(n > 0 && !pin[n] && atomic_exchange(&login_pin_wanted, false))
		chiaki_session_set_login_pin(&session, (const uint8_t *)pin, n);
	SecureZeroMemory(pin, strlen(pin)); // never logged, never kept
}

static DWORD WINAPI command_thread(LPVOID arg)
{
	(void)arg;
	char line[256];
	while(fgets(line, sizeof(line), stdin))
	{
		line[strcspn(line, "\r\n")] = 0;
		int v;
		if(sscanf(line, "OVERLAY %d", &v) == 1)
			PostMessageW(hwnd, WM_STRIP_MODE, (WPARAM)(v < 0 || v > 2 ? 0 : v), 0);
		else if(!strcmp(line, "QUIT") || !strncmp(line, "QUIT ", 5))
		{
			// PSRelay ending this run (Disconnect, Reconnect, or the watchdog
			// restarting it): not "You closed the stream".
			// v1.93: "QUIT <why>" says which, for the END line.
			char by[200];
			snprintf(by, sizeof(by), "app: %s", line[4] ? line + 5 : "(no reason given)");
			end_by_set(by);
			internal_close = true;
			PostMessageW(hwnd, WM_CLOSE, 0, 0);
		}
		else if(!strncmp(line, "PIN ", 4)) // the PS5's login PIN (never logged)
			login_pin_entered(line + 4);
		// The Control Center: PSRelay's own controller reader saw the hold
		// gesture, or a setting changed outside it.
		else if(!strncmp(line, "NOTE ", 5) && atomic_load(&ps5_blocked))
			fprintf(stderr, "[psrelay] note not shown (the PS5 is blocking the picture): %s\n", line + 5);
		else if(!strncmp(line, "NOTE ", 5))
		{
			wchar_t note[sizeof(note_text) / sizeof(note_text[0])];
			if(!MultiByteToWideChar(CP_UTF8, 0, line + 5, -1, note, (int)(sizeof(note) / sizeof(note[0]))))
				note[0] = 0;
			note_say(note, 12000);
			fprintf(stderr, "[psrelay] note shown: %s\n", line + 5);
		}
		else if(!strcmp(line, "CC TOGGLE"))
			cc_set_open(!cc_is_open());
		else if(!strcmp(line, "CC OPEN"))
			cc_set_open(true);
		else if(!strcmp(line, "CC CLOSE"))
			cc_set_open(false);
		else if(sscanf(line, "CCSET fullscreen %d", &v) == 1)
		{
			AcquireSRWLockExclusive(&cc_lock);
			cc.fullscreen = v != 0;
			cc_relayout();
			ReleaseSRWLockExclusive(&cc_lock);
		}
		else if(sscanf(line, "NAV %d", &v) == 1 && !cc_visible) // older PSRelay windows
		{
			if((v != 0) != nav_mode)
				fprintf(stderr, "[psrelay] Control Center %s\n", v ? "open" : "closed");
			nav_mode = v != 0;
		}
	}
	if(running)
		PostMessageW(hwnd, WM_CLOSE, 0, 0);
	return 0;
}

int main(int argc, char **argv);

// Render at the screen's real pixels. A program that doesn't declare DPI
// awareness gets a scaled-down "logical" window on a scaled display (e.g. 1536
// x 960 on a 1920 x 1200 panel at 125%): the stream was drawn into that and
// Windows stretched the result back up, a double resample that softened the
// picture. Per-monitor v2 (Windows 10 1703+), with older fallbacks.
static void make_dpi_aware(void)
{
	HMODULE u = GetModuleHandleW(L"user32.dll");
	typedef BOOL (WINAPI *SetCtx)(HANDLE);
	SetCtx set_ctx = u ? (SetCtx)(void *)GetProcAddress(u, "SetProcessDpiAwarenessContext") : NULL;
	if(set_ctx && set_ctx((HANDLE)(INT_PTR)-4)) // DPI_AWARENESS_CONTEXT_PER_MONITOR_AWARE_V2
	{
		fprintf(stderr, "[psrelay] DPI aware: per-monitor v2\n");
		return;
	}
	if(set_ctx)
		fprintf(stderr, "[psrelay] SetProcessDpiAwarenessContext failed (error %lu)\n", GetLastError());
	HMODULE shcore = LoadLibraryW(L"shcore.dll");
	typedef HRESULT (WINAPI *SetAw)(int);
	SetAw set_aw = shcore ? (SetAw)(void *)GetProcAddress(shcore, "SetProcessDpiAwareness") : NULL;
	if(set_aw && set_aw(2) == S_OK) // PROCESS_PER_MONITOR_DPI_AWARE
	{
		fprintf(stderr, "[psrelay] DPI aware: per-monitor (v1)\n");
		return;
	}
	fprintf(stderr, "[psrelay] DPI aware: system only (%s)\n", SetProcessDPIAware() ? "ok" : "failed");
}

static void log_sizes(const char *when, int sw, int sh)
{
	RECT cr = {0};
	GetClientRect(hwnd, &cr);
	HMODULE u = GetModuleHandleW(L"user32.dll");
	typedef UINT (WINAPI *GetDpi)(HWND);
	GetDpi get_dpi = u ? (GetDpi)(void *)GetProcAddress(u, "GetDpiForWindow") : NULL;
	UINT dpi = get_dpi ? get_dpi(hwnd) : 96;
	fprintf(stderr, "[psrelay] %s: window %ldx%ld px at %u dpi (%u%%), swapchain %dx%d\n", when,
			cr.right - cr.left, cr.bottom - cr.top, dpi, dpi * 100 / 96, sw, sh);
}

// A GUI-subsystem program (no console window pops up); stdout still reaches
// PSRelay through the pipe it passes.
int WINAPI WinMain(HINSTANCE inst, HINSTANCE prev, LPSTR cmd, int show)
{
	(void)inst; (void)prev; (void)cmd; (void)show;
	return main(__argc, __argv);
}

static int test_w = 640, test_h = 360;

// Windows 11 may run a process in "efficiency mode" (EcoQoS: slower cores,
// coarse timers), e.g. on battery or when its window isn't in front. That
// costs the network, decode and audio threads (only the render thread is
// marked as a multimedia task). Opt out, like a game would (v1.57). Looked up
// at run time: older Windows has no SetProcessInformation.
static void no_power_throttling(void)
{
	typedef struct { ULONG Version, ControlMask, StateMask; } Throttle;
	typedef BOOL (WINAPI *SetInfo)(HANDLE, int, LPVOID, DWORD);
	SetInfo set = (SetInfo)(void *)GetProcAddress(GetModuleHandleW(L"kernel32.dll"), "SetProcessInformation");
	if(!set)
		return;
	// ProcessPowerThrottling = 4; EXECUTION_SPEED 0x1 | IGNORE_TIMER_RESOLUTION 0x4;
	// StateMask 0 = not throttled.
	Throttle s = { 1, 0x1 | 0x4, 0 };
	if(!set(GetCurrentProcess(), 4, &s, sizeof(s)))
	{
		s.ControlMask = 0x1; // before Windows 11 only execution speed is known
		set(GetCurrentProcess(), 4, &s, sizeof(s));
	}
}

int main(int argc, char **argv)
{
	// Here, not in WinMain: MinGW's startup calls main() directly when the
	// program defines one, so WinMain never ran (v1.26's DPI fix had no effect).
	crash_install();
	make_dpi_aware(); // before any window exists
	bool test = false;
	for(int i = 1; i < argc; i++)
	{
		const char *a = argv[i];
		const char *v = i + 1 < argc ? argv[i + 1] : NULL;
		if(!strcmp(a, "--owner") && v) { cfg.owner = (HWND)(intptr_t)_strtoi64(v, NULL, 0); i++; }
		else if(!strcmp(a, "--test-file") && v) { cfg.test_file = v; test = true; i++; }
		else if(!strcmp(a, "--test-codec") && v) { cfg.test_codec = !strcmp(v, "h264") ? AV_CODEC_ID_H264 : AV_CODEC_ID_HEVC; i++; }
		else if(!strcmp(a, "--test-frames") && v) { cfg.test_frames = atoi(v); i++; }
		else if(!strcmp(a, "--test-dump") && v) { cfg.test_dump = v; i++; }
		else if(!strcmp(a, "--test-dump-size") && v) { sscanf(v, "%dx%d", &cfg.test_dump_w, &cfg.test_dump_h); i++; }
		else if(!strcmp(a, "--test-lang") && v) { cc_set_lang(v); i++; }
		else if(!strcmp(a, "--test-cc") && v) { cfg.test_cc = v; i++; }
		else if(!strcmp(a, "--clarity")) cfg.clarity = true;
		else if(!strcmp(a, "--color") && v) { cfg.vivid = !strcmp(v, "vivid"); i++; }
		else if(!strcmp(a, "--hdr") && v) { cfg.hdr_output = strcmp(v, "off") != 0; i++; }
		else if(!strcmp(a, "--test-display-hdr") && v) { test_display_hdr_nits = atoi(v); i++; }
		else if(!strcmp(a, "--test-dump-hdr") && v) { cfg.test_dump_hdr = atoi(v); i++; }
		else if(!strcmp(a, "--test-display-hz") && v) { cfg.test_display_hz = atoi(v); i++; }
		else if(!strcmp(a, "--test-freeze-cc") && v) { cfg.test_freeze_cc = v; i++; }
		else if(!strcmp(a, "--fps") && v) { cfg.fps = atoi(v); i++; }
		else if(!strcmp(a, "--frame-gen") && v) { cfg.frame_gen = !strcmp(v, "linear"); i++; }
		else if(!strcmp(a, "--test-asked-hdr")) cfg.codec = CHIAKI_CODEC_H265_HDR;
		else if(!strcmp(a, "--fit") && v) { cfg.stretch = !strcmp(v, "stretch"); i++; }
		else if(!strcmp(a, "--stretch-scaler") && v) { cfg.stretch_scaler = !strcmp(v, "lanczos") ? 1 : !strcmp(v, "ewa") ? 2 : !strcmp(v, "spline") ? 3 : 0; i++; }
		else if(!strcmp(a, "--chroma-scaler") && v) { cfg.chroma_scaler = !strcmp(v, "bilinear") ? 0 : !strcmp(v, "ewa") ? 1 : !strcmp(v, "spline") ? 2 : -1; i++; }
		else if(!strcmp(a, "--upscale-to") && v) { cfg.upscale_to = atoi(v) >= 1440 ? 1440 : 0; i++; }
		else if(!strcmp(a, "--upscale") && v) { cfg.upscale = !strcmp(v, "off") ? 0 : !strcmp(v, "enhanced") ? 2 : !strcmp(v, "fsr") ? 3 : 1; i++; }
		else if(!strcmp(a, "--pacing") && v) { cfg.pacing_adaptive = strcmp(v, "low_latency") != 0; i++; }
		else if(!strcmp(a, "--test-window") && v) { sscanf(v, "%dx%d", &test_w, &test_h); i++; }
		else if(!strcmp(a, "--decoder") && v) { snprintf(cfg.decoder, sizeof(cfg.decoder), "%s", v); i++; }
		else if(!strcmp(a, "--test-input")) return test_input();
		else if(!strcmp(a, "--latency-test")) cfg.latency_test = true;
		else if(!strcmp(a, "--latency-csv") && v) { snprintf(cfg.latency_csv, sizeof(cfg.latency_csv), "%s", v); i++; }
		else if(!strcmp(a, "--test-dualsense")) return test_dualsense();
		else if(!strcmp(a, "--test-mic")) return test_mic();
		else if(!strcmp(a, "--test-crash") && v) return test_crash(v);
		else if(!strcmp(a, "--version")) { say("psrelay-engine 1 (libchiaki, FFmpeg %s, libplacebo %d)", av_version_info(), PL_API_VER); return 0; }
	}
	if(!test)
		read_stdin_config();
	if(test && !cfg.test_codec)
		cfg.test_codec = AV_CODEC_ID_HEVC;

	chiaki_log_init(&engine_log, CHIAKI_LOG_ALL & ~CHIAKI_LOG_VERBOSE, log_cb, NULL);
	no_power_throttling();
	if(chiaki_lib_init() != CHIAKI_ERR_SUCCESS)
	{
		say("QUIT 1 couldn't initialise the protocol library");
		return 1;
	}
	frame_event = CreateEventW(NULL, FALSE, FALSE, NULL);
	if(!create_window(test ? test_w : 1280, test ? test_h : 720))
	{
		say("QUIT 1 couldn't create the stream window");
		return 1;
	}
	display_hdr_refresh(true);
	SetTimer(hwnd, HDR_TIMER, 5000, NULL);
	// v1.86: HDR asked for, but Windows HDR is off on this screen: ask the PS5
	// for SDR instead. An HDR10 stream tone mapped to an SDR screen looked
	// duller than an SDR picture (7 Dec, a 270-nit laptop with HDR off).
	// HDR is asked for again the next time the screen has it on.
	// v2.20: "Keep 10-bit" keeps HDR: 10-bit keeps dark texture (18 Dec).
	if(!test && cfg.codec == CHIAKI_CODEC_H265_HDR && !disp_hdr && test_display_hdr_nits < 0)
	{
		if(!cfg.hdr_keep_10bit)
			cfg.codec = CHIAKI_CODEC_H265;
		fprintf(stderr, "[psrelay] HDR asked for, but Windows HDR is off on this screen: %s\n",
				cfg.hdr_keep_10bit ? "keeping 10-bit HDR, tone mapped to SDR here" : "asking the PS5 for SDR (HEVC)");
	}
	cc_init();
	strip_mode = cfg.overlay;
	if(!test)
		CreateThread(NULL, 0, command_thread, NULL, 0, NULL);
	if(!init_vulkan())
	{
		say("QUIT 1 Vulkan isn't available on this PC (update the graphics driver, or use the chiaki-ng engine)");
		return 1;
	}
	ChiakiCodec codec = test ? (cfg.test_codec == AV_CODEC_ID_H264 ? CHIAKI_CODEC_H264 : CHIAKI_CODEC_H265) : cfg.codec;
	if(!init_decoder(codec))
	{
		say("QUIT 1 couldn't start the video decoder");
		return 1;
	}
	run_started_ms = now_ms();
	say("READY decode=%s", hw_decode ? "hw" : "sw");
	lat_csv_start();
	if(cfg.latency_test)
		fprintf(stderr, "[psrelay] latency test on: press marker, button-to-picture timing\n");

	HANDLE rt = CreateThread(NULL, 0, render_thread, NULL, 0, NULL);
	HANDLE dt = CreateThread(NULL, 0, decode_thread, NULL, 0, NULL);
	SetThreadPriority(rt, THREAD_PRIORITY_HIGHEST);
	HANDLE it = NULL, st = NULL;
	if(test)
		CreateThread(NULL, 0, test_feed_thread, NULL, 0, NULL);
	else
	{
		sdl_ready = CreateEventW(NULL, TRUE, FALSE, NULL);
		session_done = CreateEventW(NULL, TRUE, FALSE, NULL);
		it = CreateThread(NULL, 0, input_thread, NULL, 0, NULL);
		SetThreadPriority(it, THREAD_PRIORITY_ABOVE_NORMAL);
		WaitForSingleObject(sdl_ready, 5000); // sound and controllers ready before the stream
		st = CreateThread(NULL, 0, session_thread, NULL, 0, NULL);
	}

	MSG msg;
	while(running && GetMessageW(&msg, NULL, 0, 0) > 0)
	{
		TranslateMessage(&msg);
		DispatchMessageW(&msg);
	}
	running = false;
	SetEvent(frame_event);
	if(connecting_psn && holepunch)
		chiaki_holepunch_main_thread_cancel(holepunch, true);
	// Shutdown order matters: stop the PS5 session first (its threads call
	// into sound and the decode queue), then the decode and render threads,
	// and only then free what they use. If something doesn't finish in time,
	// skip freeing what it might still be using: the process is exiting, and
	// a crash here would look like a failed stream (and could reconnect).
	bool stuck = false;
	if(st && WaitForSingleObject(st, 15000) == WAIT_TIMEOUT)
	{
		fprintf(stderr, "[psrelay] shutdown: the connection thread didn't finish\n");
		stuck = true;
	}
	bool was_running = atomic_exchange(&session_running, false); // no more keyframe requests from here
	mic_shutdown(); // no more sound to the PS5, and its input device closed
	if(was_running && !stuck)
	{
		chiaki_session_stop(&session);
		chiaki_session_join(&session);
	}
	// v1.72: delete the PSN session before anything else is cleaned up, so a
	// reconnect right after gets a fresh one (see reaper_thread). Also after a
	// PSN connect that failed before the stream started.
	if(!stuck && session_started && session.holepunch_session)
	{
		double t0 = now_ms();
		chiaki_holepunch_session_fini(session.holepunch_session);
		session.holepunch_session = NULL;
		holepunch = NULL;
		fprintf(stderr, "[psrelay] PSN session deleted in %.0f ms\n", now_ms() - t0);
		reaper_hurry(1000); // v1.76: the rest is only freeing memory
	}
	WakeAllConditionVariable(&dq_cond);
	if(WaitForSingleObject(dt, 3000) == WAIT_TIMEOUT || WaitForSingleObject(rt, 3000) == WAIT_TIMEOUT)
	{
		fprintf(stderr, "[psrelay] shutdown: the picture threads didn't finish\n");
		stuck = true;
	}
	if(session_done)
		SetEvent(session_done); // sound can close now
	if(lat_writer)
	{
		lat_writer_stop = true; // the picture threads are done: write the last rows
		WaitForSingleObject(lat_writer, 3000);
	}
	if(it)
		WaitForSingleObject(it, 2000);
	if(stuck)
	{
		fprintf(stderr, "[psrelay] shutdown: skipping cleanup and exiting\n");
		fflush(stderr);
		return exit_code;
	}
	if(session_started)
	{
		chiaki_session_fini(&session);
		chiaki_opus_decoder_fini(&opus);
		if(mic_enc_ready)
			chiaki_opus_encoder_fini(&mic_enc);
	}
	if(latest.frame)
		av_frame_free(&latest.frame);
	chiaki_ffmpeg_decoder_fini(&decoder);
	for(int i = 0; i < 4; i++)
	{
		pl_tex_destroy(vk->gpu, &plane_tex[i]);
		pl_tex_destroy(vk->gpu, &fg_plane_tex[i]);
	}
	pl_tex_destroy(vk->gpu, &hud_strip.tex);
	pl_tex_destroy(vk->gpu, &hud_card.tex);
	pl_tex_destroy(vk->gpu, &hud_pill.tex);
	pl_tex_destroy(vk->gpu, &hud_steady.tex);
	pl_tex_destroy(vk->gpu, &hud_volume.tex);
	pl_tex_destroy(vk->gpu, &hud_big.tex);
	pl_tex_destroy(vk->gpu, &hud_edge_tex);
	pl_tex_destroy(vk->gpu, &cc_tex);
	cc_blur_free(vk->gpu);
	pl_tex_destroy(vk->gpu, &note_tex);
	pl_tex_destroy(vk->gpu, &lat_text_tex);
	pl_tex_destroy(vk->gpu, &lat_on_tex);
	pl_tex_destroy(vk->gpu, &lat_off_tex);
	pl_mpv_user_shader_destroy(&rcas_hook);
	pl_mpv_user_shader_destroy(&easu_hook);
	pl_renderer_destroy(&renderer);
	pl_swapchain_destroy(&swapchain);
	av_buffer_unref(&vk_hw_dev);
	pl_vulkan_destroy(&vk);
	if(surface)
	{
		PFN_vkDestroySurfaceKHR destroy = (PFN_vkDestroySurfaceKHR)vk_inst->get_proc_addr(vk_inst->instance, "vkDestroySurfaceKHR");
		if(destroy)
			destroy(vk_inst->instance, surface, NULL);
	}
	pl_vk_inst_destroy(&vk_inst);
	pl_log_destroy(&plog);
	return exit_code;
}
