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
//
// Test mode (CI): --test-file <annexb> --test-codec h264|h265 --test-frames N
// --test-dump out.ppm plays a local stream through the same decode/present
// path, then writes the last frame rendered as an image so CI can check it.

#define WIN32_LEAN_AND_MEAN
#define VK_USE_PLATFORM_WIN32_KHR
#include <windows.h>

#include <math.h>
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

#include <libplacebo/log.h>
#include <libplacebo/renderer.h>
#include <libplacebo/utils/libav.h>
#include <libplacebo/vulkan.h>

#include <chiaki/common.h>
#include <chiaki/ffmpegdecoder.h>
#include <chiaki/log.h>
#include <chiaki/session.h>
#include <chiaki/opusdecoder.h>
#include <chiaki/controller.h>
#include <chiaki/base64.h>
#include <chiaki/remote/holepunch.h>

#define SDL_MAIN_HANDLED
#include <SDL.h>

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
	int upscale; // 0 bilinear (fastest), 1 sharp (EWA Lanczos sharp), 2 enhanced (high-quality + debanding)
	bool hide_broken; // keep the last good picture after an unrecoverable frame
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
} Config;

static Config cfg = {
	.pacing_adaptive = true, .upscale = 1, .hide_broken = true,
	.ps5 = true, .width = 1920, .height = 1080, .fps = 60, .bitrate_kbps = 30000,
	.codec = CHIAKI_CODEC_H265, .decoder = "vulkan",
};

static void say(const char *fmt, ...)
{
	va_list ap;
	va_start(ap, fmt);
	vfprintf(stdout, fmt, ap);
	va_end(ap);
	fputc('\n', stdout);
	fflush(stdout);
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
		else if(!strcmp(k, "codec")) cfg.codec = !strcmp(v, "h264") ? CHIAKI_CODEC_H264 : !strcmp(v, "h265_hdr") ? CHIAKI_CODEC_H265_HDR : CHIAKI_CODEC_H265;
		else if(!strcmp(k, "decoder")) snprintf(cfg.decoder, sizeof(cfg.decoder), "%s", v);
		else if(!strcmp(k, "pacing")) cfg.pacing_adaptive = strcmp(v, "low_latency") != 0;
		else if(!strcmp(k, "upscale")) cfg.upscale = !strcmp(v, "off") ? 0 : !strcmp(v, "enhanced") ? 2 : 1;
		else if(!strcmp(k, "hide_broken")) cfg.hide_broken = atoi(v) != 0;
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
static atomic_bool running = true;
static atomic_int win_w, win_h;
static atomic_bool resized;
static HANDLE frame_event;

static ChiakiLog engine_log;
static volatile LONG64 video_bytes; // video bytes received since the last STATS line
static ChiakiSession session;
static bool session_started;
static atomic_bool session_running;
static ChiakiFfmpegDecoder decoder;
static bool hw_decode;

static pl_log plog;
static pl_vk_inst vk_inst;
static pl_vulkan vk;
static pl_swapchain swapchain;
static pl_renderer renderer;
static VkSurfaceKHR surface;
static AVBufferRef *vk_hw_dev;
static pl_tex plane_tex[4];

static atomic_int frames_rendered;
static atomic_bool hold_broken;
static double hold_since;
static atomic_int fec_failures, frames_hidden;
static struct pl_render_params render_params;
static int total_lost;

static atomic_int exit_code;

// QUIT <code> <reason>: 0 = the stream ended normally, 1 = couldn't start,
// 2 = dropped or refused. The process exits with the same code, so PSRelay's
// watchdog reconnects after a drop but not after a normal end.
static void engine_quit(int code, const char *text)
{
	if(!exit_code)
		exit_code = code;
	say("QUIT %d %s", code, text ? text : "");
	running = false;
	if(hwnd)
		PostMessageW(hwnd, WM_CLOSE, 0, 0);
}

// ---------------------------------------------------------------------------
// Window
// ---------------------------------------------------------------------------
static LRESULT CALLBACK wndproc(HWND h, UINT msg, WPARAM wp, LPARAM lp)
{
	switch(msg)
	{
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
		case WM_CLOSE:
			running = false;
			DestroyWindow(h);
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
	vk = pl_vulkan_create(plog, pl_vulkan_params(
		.instance = vk_inst->instance,
		.get_proc_addr = vk_inst->get_proc_addr,
		.surface = surface,
		.allow_software = true, // CI runs on a software Vulkan driver
		.extra_queues = VK_QUEUE_VIDEO_DECODE_BIT_KHR,
		.opt_extensions = opt_dev_exts,
		.num_opt_extensions = 4,
	));
	if(!vk)
		return false;

	// Mailbox: the newest frame is shown at the next refresh, never queued
	// behind older ones, and there is no tearing. Depth 1: no frames buffered.
	swapchain = pl_vulkan_create_swapchain(vk, pl_vulkan_swapchain_params(
		.surface = surface,
		.present_mode = VK_PRESENT_MODE_MAILBOX_KHR,
		.swapchain_depth = 1,
	));
	if(!swapchain)
		return false;
	int w = win_w, h = win_h;
	pl_swapchain_resize(swapchain, &w, &h);
	renderer = pl_renderer_create(plog, vk->gpu);
	// Upscaling when the stream is smaller than the window (e.g. 1080p on a
	// 1440p/4K screen, or a 720p stream). Same frame cost when sizes match.
	if(cfg.upscale == 0)
		render_params = pl_render_fast_params;
	else if(cfg.upscale == 2)
	{
		render_params = pl_render_high_quality_params; // EWA Lanczos sharp + debanding
		render_params.peak_detect_params = NULL;        // SDR stream: no HDR analysis needed
	}
	else
	{
		render_params = pl_render_default_params;
		render_params.upscaler = &pl_filter_ewa_lanczossharp;
		render_params.peak_detect_params = NULL;
	}
	return renderer != NULL;
}

// FFmpeg's Vulkan hwdevice built on libplacebo's device, so decoded frames
// are images libplacebo can draw directly (no copy).
static AVBufferRef *create_vk_hwdevice(void)
{
	if(!has_ext(vk->extensions, vk->num_extensions, VK_KHR_VIDEO_DECODE_QUEUE_EXTENSION_NAME))
		return NULL;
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
		return NULL;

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
	if(av_hwdevice_ctx_init(ref) < 0)
	{
		av_buffer_unref(&ref);
		return NULL;
	}
	return ref;
}

// ---------------------------------------------------------------------------
// Decoder
// ---------------------------------------------------------------------------
static void frame_available(ChiakiFfmpegDecoder *d, void *user)
{
	(void)d; (void)user;
	SetEvent(frame_event);
}

static bool init_decoder(ChiakiCodec codec)
{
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
	}
	hw_decode = false;
	return chiaki_ffmpeg_decoder_init(&decoder, &engine_log, codec, cfg.fps, NULL, NULL,
			frame_available, NULL) == CHIAKI_ERR_SUCCESS;
}

// ---------------------------------------------------------------------------
// Presenting
// ---------------------------------------------------------------------------
static bool dump_frame(AVFrame *f, const char *path)
{
	pl_gpu gpu = vk->gpu;
	int w = f->width, h = f->height;
	pl_fmt fmt = pl_find_named_fmt(gpu, "rgba8");
	if(!fmt)
		return false;
	pl_tex tex = pl_tex_create(gpu, pl_tex_params(.w = w, .h = h, .format = fmt, .renderable = true, .host_readable = true));
	if(!tex)
		return false;
	struct pl_frame img;
	pl_tex dtex[4] = {0};
	bool ok = false;
	if(pl_map_avframe_ex(gpu, &img, pl_avframe_params(.frame = f, .tex = dtex)))
	{
		struct pl_frame target = {
			.num_planes = 1,
			.planes = {{ .texture = tex, .components = 4, .component_mapping = {0, 1, 2, 3} }},
			.repr = pl_color_repr_rgb,
			.color = pl_color_space_srgb,
		};
		if(pl_render_image(renderer, &img, &target, &pl_render_fast_params))
		{
			uint8_t *buf = malloc((size_t)w * h * 4);
			if(buf && pl_tex_download(gpu, pl_tex_transfer_params(.tex = tex, .ptr = buf)))
			{
				FILE *fp = fopen(path, "wb");
				if(fp)
				{
					fprintf(fp, "P6\n%d %d\n255\n", w, h);
					for(int i = 0; i < w * h; i++)
						fwrite(buf + i * 4, 1, 3, fp);
					fclose(fp);
					ok = true;
				}
			}
			free(buf);
		}
		pl_unmap_avframe(gpu, &img);
	}
	for(int i = 0; i < 4; i++)
		pl_tex_destroy(gpu, &dtex[i]);
	pl_tex_destroy(gpu, &tex);
	return ok;
}

static void present(AVFrame *f)
{
	pl_gpu gpu = vk->gpu;
	if(resized)
	{
		resized = false;
		int w = win_w, h = win_h;
		if(w > 0 && h > 0)
			pl_swapchain_resize(swapchain, &w, &h);
	}
	struct pl_swapchain_frame swf;
	if(!pl_swapchain_start_frame(swapchain, &swf))
		return; // minimised / not visible: drop the frame, keep decoding
	struct pl_frame target;
	pl_frame_from_swapchain(&target, &swf);
	struct pl_frame img;
	if(!pl_map_avframe_ex(gpu, &img, pl_avframe_params(.frame = f, .tex = plane_tex)))
	{
		pl_swapchain_submit_frame(swapchain);
		pl_swapchain_swap_buffers(swapchain);
		return;
	}
	// Letterbox to the stream's aspect ratio; black around it.
	pl_rect2df_aspect_copy(&target.crop, &img.crop, 0.0f);
	pl_render_image(renderer, &img, &target, &render_params);
	pl_swapchain_submit_frame(swapchain);
	pl_swapchain_swap_buffers(swapchain);
	pl_unmap_avframe(gpu, &img);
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

// Sub-millisecond waits for frame pacing (Sleep() alone rounds up to ~1-15 ms).
static void wait_until(double target_ms)
{
	static HANDLE timer;
	if(!timer)
		timer = CreateWaitableTimerExW(NULL, NULL, 0x00000002 /* HIGH_RESOLUTION */, TIMER_ALL_ACCESS);
	double left = target_ms - now_ms();
	if(left > 1.2 && timer)
	{
		LARGE_INTEGER due;
		due.QuadPart = -(LONGLONG)((left - 0.8) * 10000.0); // 100 ns units, relative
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

static DWORD WINAPI render_thread(LPVOID arg)
{
	(void)arg;
	const double frame_ms = 1000.0 / (cfg.fps > 0 ? cfg.fps : 60);
	double last_stats = now_ms(), last_arrival = 0, last_present = 0;
	double jitter = 0, wait_sum = 0;
	int count = 0, waits = 0;
	while(running)
	{
		WaitForSingleObject(frame_event, 100);
		int32_t lost = 0;
		ChiakiFfmpegFrame fr = chiaki_ffmpeg_decoder_pull_frame(&decoder, &lost);
		total_lost += lost;
		if(!fr.frame)
			continue;

		// How evenly frames arrive: deviation from the expected interval, smoothed.
		double arrival = now_ms();
		if(last_arrival > 0)
		{
			double dev = fabs((arrival - last_arrival) - frame_ms);
			if(dev < 250)
				jitter = jitter * 0.95 + dev * 0.05;
		}
		last_arrival = arrival;

		// Hide broken frames: after a frame FEC couldn't repair, the following
		// frames reference damaged data and show smears until the console sends
		// a fresh keyframe (libchiaki requests one). Keep the last good picture
		// instead, for at most 250 ms.
		if(hold_broken)
		{
			if(is_keyframe(fr.frame) || arrival - hold_since >= 250.0)
				hold_broken = false;
			else
			{
				frames_hidden++;
				av_frame_free(&fr.frame);
				continue;
			}
		}

		// Adaptive pacing: show frames on a steady rhythm. The buffer is
		// twice the measured jitter, capped at 3/4 of a frame, so on a steady
		// network it's zero and nothing is added.
		if(cfg.pacing_adaptive && last_present > 0)
		{
			double cap = fmin(jitter * 2.0, frame_ms * 0.75);
			double target = last_present + frame_ms;
			if(target > arrival + cap)
				target = arrival + cap;
			if(target > arrival + 0.5)
			{
				wait_until(target);
				wait_sum += target - arrival;
				waits++;
				int32_t l2 = 0;
				ChiakiFfmpegFrame newer = chiaki_ffmpeg_decoder_pull_frame(&decoder, &l2);
				total_lost += l2;
				if(newer.frame) // a newer frame arrived meanwhile: never show a stale one
				{
					av_frame_free(&fr.frame);
					fr = newer;
				}
			}
		}

		if(frames_rendered == 0)
			SendMessageW(hwnd, WM_APP + 1, 0, 0);
		present(fr.frame);
		last_present = now_ms();
		int n = ++frames_rendered;
		if(n == 1)
			say("FIRST_FRAME %dx%d decode=%s", fr.frame->width, fr.frame->height, hw_decode ? "hw" : "sw");
		count++;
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
				rtt = session.rtt_us / 1000.0;
			}
			say("STATS fps=%.1f mbps=%.1f loss=%.4f lost=%d rtt_ms=%.1f decode=%s res=%dx%d jitter_ms=%.1f pacing_ms=%.1f fec_fail=%d hidden=%d",
					count / secs, mbps, loss, total_lost, rtt, hw_decode ? "hw" : "sw", fr.frame->width, fr.frame->height,
					jitter, waits ? wait_sum / waits : 0.0, (int)fec_failures, (int)frames_hidden);
			count = 0;
			waits = 0;
			wait_sum = 0;
			last_stats = last_present;
		}
		if(cfg.test_frames && n >= cfg.test_frames)
		{
			bool ok = !cfg.test_dump || dump_frame(fr.frame, cfg.test_dump);
			say("TEST_%s frames=%d decode=%s", ok ? "OK" : "DUMP_FAILED", n, hw_decode ? "hw" : "sw");
			av_frame_free(&fr.frame);
			engine_quit(ok ? 0 : 3, "test finished");
			break;
		}
		av_frame_free(&fr.frame);
	}
	return 0;
}

// ---------------------------------------------------------------------------
// Session (libchiaki)
// ---------------------------------------------------------------------------
static void log_cb(ChiakiLogLevel level, const char *msg, void *user)
{
	(void)user;
	if(level & (CHIAKI_LOG_ERROR | CHIAKI_LOG_WARNING | CHIAKI_LOG_INFO))
		fprintf(stderr, "[chiaki] %s\n", msg);
}

// ---------------------------------------------------------------------------
// Sound (SDL): libchiaki decodes the console's Opus audio to 16-bit PCM
// ---------------------------------------------------------------------------
static HANDLE sdl_ready;
static ChiakiOpusDecoder opus;
static SDL_AudioDeviceID audio_dev;
static uint32_t audio_rate, audio_channels;

static void audio_settings_cb(uint32_t channels, uint32_t rate, void *user)
{
	(void)user;
	if(audio_dev)
		SDL_CloseAudioDevice(audio_dev);
	SDL_AudioSpec want, have;
	SDL_zero(want);
	want.freq = (int)rate;
	want.format = AUDIO_S16SYS;
	want.channels = (Uint8)channels;
	want.samples = 256; // ~5 ms device buffer at 48 kHz
	audio_dev = SDL_OpenAudioDevice(NULL, 0, &want, &have, 0);
	audio_rate = rate;
	audio_channels = channels;
	if(audio_dev)
	{
		SDL_PauseAudioDevice(audio_dev, 0);
		say("AUDIO %u Hz %u ch", rate, channels);
	}
	else
		fprintf(stderr, "No sound output: %s\n", SDL_GetError());
}

static void audio_frame_cb(int16_t *buf, size_t samples, void *user)
{
	(void)user;
	if(!audio_dev)
		return;
	// Never let sound lag the picture: if more than ~50 ms is queued (after a
	// network hiccup), drop the stale part and carry on from now.
	uint32_t max_queued = audio_rate * audio_channels * 2 / 20;
	if(SDL_GetQueuedAudioSize(audio_dev) > max_queued)
		SDL_ClearQueuedAudio(audio_dev);
	SDL_QueueAudio(audio_dev, buf, (Uint32)(samples * audio_channels * sizeof(int16_t)));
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

static void open_pad(int index)
{
	for(int i = 0; i < MAX_PADS; i++)
		if(!pads[i])
		{
			pads[i] = SDL_GameControllerOpen(index);
			if(pads[i])
			{
				memset(touch_ids[i], -1, sizeof(touch_ids[i]));
				say("PAD %s", SDL_GameControllerName(pads[i]) ? SDL_GameControllerName(pads[i]) : "controller");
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
		lx = bigger(lx, SDL_GameControllerGetAxis(c, SDL_CONTROLLER_AXIS_LEFTX));
		ly = bigger(ly, SDL_GameControllerGetAxis(c, SDL_CONTROLLER_AXIS_LEFTY));
		rx = bigger(rx, SDL_GameControllerGetAxis(c, SDL_CONTROLLER_AXIS_RIGHTX));
		ry = bigger(ry, SDL_GameControllerGetAxis(c, SDL_CONTROLLER_AXIS_RIGHTY));
	}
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
				SDL_GameControllerClose(pads[i]);
				pads[i] = NULL;
			}
			return true;
		}
		case SDL_CONTROLLERBUTTONDOWN:
		case SDL_CONTROLLERBUTTONUP:
		case SDL_CONTROLLERAXISMOTION:
			return true;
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
		if(changed)
		{
			rebuild_pad_state();
			if(session_live)
				chiaki_session_set_controller_state(&session, &pad_state);
		}
		int l = atomic_exchange(&rumble_left, -1), r = atomic_exchange(&rumble_right, -1);
		if(l >= 0 || r >= 0)
			for(int i = 0; i < MAX_PADS; i++)
				if(pads[i])
					SDL_GameControllerRumble(pads[i], (Uint16)((l < 0 ? 0 : l) << 8), (Uint16)((r < 0 ? 0 : r) << 8), 5000);
	}
	for(int i = 0; i < MAX_PADS; i++)
		if(pads[i])
		{
			SDL_GameControllerRumble(pads[i], 0, 0, 0);
			SDL_GameControllerClose(pads[i]);
		}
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
	SDL_JoystickSetVirtualAxis(j, SDL_CONTROLLER_AXIS_TRIGGERLEFT, 32767);
	SDL_JoystickSetVirtualAxis(j, SDL_CONTROLLER_AXIS_LEFTX, -32768);
	SDL_GameControllerUpdate();
	while(SDL_PollEvent(&e))
		handle_sdl_event(&e);
	rebuild_pad_state();
	bool ok = (pad_state.buttons & CHIAKI_CONTROLLER_BUTTON_CROSS) && (pad_state.buttons & CHIAKI_CONTROLLER_BUTTON_PS)
		&& !(pad_state.buttons & CHIAKI_CONTROLLER_BUTTON_MOON) && pad_state.l2_state >= 250 && pad_state.r2_state == 0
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

static void event_cb(ChiakiEvent *e, void *user)
{
	(void)user;
	switch(e->type)
	{
		case CHIAKI_EVENT_CONNECTED:
			session_live = true;
			chiaki_session_set_controller_state(&session, &pad_state);
			say("CONNECTED");
			break;
		case CHIAKI_EVENT_QUIT:
			session_live = false;
			engine_quit(chiaki_quit_reason_is_error(e->quit.reason) ? 2 : 0,
					e->quit.reason_str ? e->quit.reason_str : chiaki_quit_reason_string(e->quit.reason));
			break;
		case CHIAKI_EVENT_LOGIN_PIN_REQUEST:
			engine_quit(2, "This console asks for a login PIN, which PSRelay's engine doesn't support yet");
			break;
		case CHIAKI_EVENT_VIDEO_FEC_FAILURE:
			fec_failures++;
			if(cfg.hide_broken && !hold_broken)
			{
				hold_since = now_ms();
				hold_broken = true;
			}
			break;
		case CHIAKI_EVENT_RUMBLE:
			rumble_left = e->rumble.left;
			rumble_right = e->rumble.right;
			break;
		default:
			break;
	}
}

// Counts the video that arrives (for the STATS bitrate), then decodes it.
static bool video_sample_cb(uint8_t *buf, size_t buf_size, int32_t frames_lost, bool frame_recovered, void *user)
{
	InterlockedExchangeAdd64(&video_bytes, (LONG64)buf_size);
	return chiaki_ffmpeg_decoder_video_sample_cb(buf, buf_size, frames_lost, frame_recovered, user);
}

static const char *psn_error_text(ChiakiErrorCode err)
{
	switch(err)
	{
		case CHIAKI_ERR_HOST_DOWN:
			return "Your PS5 didn't answer through PSN. It's off, or in rest mode without Stay Connected to the Internet turned on";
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
	ci.enable_dualsense = false;
	ci.audio_video_disabled = CHIAKI_NONE_DISABLED;
	ci.packet_loss_max = 0.05;
	ci.enable_idr_on_fec_failure = true;
	if(psn)
	{
		// The console pairs with this PC again over the PSN tunnel, using
		// the PSN account (libchiaki session.c), so no keys are needed here.
		say("STATUS Signing in to PSN's connection service");
		holepunch = chiaki_holepunch_session_init(cfg.psn_token, &engine_log);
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

	if(psn)
	{
		connecting_psn = true;
		uint8_t duid[128];
		size_t duid_len = hex_to_bytes(cfg.duid, duid, sizeof(duid));
		ChiakiErrorCode err = chiaki_holepunch_upnp_discover(holepunch);
		if(err == CHIAKI_ERR_SUCCESS)
		{
			say("STATUS Asking PSN for your PS5");
			err = chiaki_holepunch_session_create(holepunch);
		}
		if(err == CHIAKI_ERR_SUCCESS)
			err = holepunch_session_create_offer(holepunch);
		if(err == CHIAKI_ERR_SUCCESS)
		{
			say("STATUS Waiting for your PS5 to answer");
			err = chiaki_holepunch_session_start(holepunch, duid, cfg.ps5 ? CHIAKI_HOLEPUNCH_CONSOLE_TYPE_PS5 : CHIAKI_HOLEPUNCH_CONSOLE_TYPE_PS4);
		}
		if(err == CHIAKI_ERR_SUCCESS)
		{
			say("STATUS Opening a connection to your PS5. Through PSN this can take up to a minute");
			err = chiaki_holepunch_session_punch_hole(holepunch, CHIAKI_HOLEPUNCH_PORT_TYPE_CTRL);
		}
		connecting_psn = false;
		(void)duid_len;
		if(err != CHIAKI_ERR_SUCCESS)
		{
			if(running)
				engine_quit(2, psn_error_text(err));
			return 0;
		}
		say("STATUS Connected through PSN, starting the stream");
	}
	if(!running)
		return 0;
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
		if(out_size > 0)
		{
			video_sample_cb(out, (size_t)out_size, 0, false, &decoder);
			Sleep(1000 / (cfg.fps > 0 ? cfg.fps : 60));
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
int main(int argc, char **argv);

// A GUI-subsystem program (no console window pops up); stdout still reaches
// PSRelay through the pipe it passes.
int WINAPI WinMain(HINSTANCE inst, HINSTANCE prev, LPSTR cmd, int show)
{
	(void)inst; (void)prev; (void)cmd; (void)show;
	return main(__argc, __argv);
}

static int test_w = 640, test_h = 360;

int main(int argc, char **argv)
{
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
		else if(!strcmp(a, "--upscale") && v) { cfg.upscale = !strcmp(v, "off") ? 0 : !strcmp(v, "enhanced") ? 2 : 1; i++; }
		else if(!strcmp(a, "--pacing") && v) { cfg.pacing_adaptive = strcmp(v, "low_latency") != 0; i++; }
		else if(!strcmp(a, "--test-window") && v) { sscanf(v, "%dx%d", &test_w, &test_h); i++; }
		else if(!strcmp(a, "--decoder") && v) { snprintf(cfg.decoder, sizeof(cfg.decoder), "%s", v); i++; }
		else if(!strcmp(a, "--test-input")) return test_input();
		else if(!strcmp(a, "--version")) { say("psrelay-engine 1 (libchiaki, FFmpeg %s, libplacebo %d)", av_version_info(), PL_API_VER); return 0; }
	}
	if(!test)
		read_stdin_config();
	if(test && !cfg.test_codec)
		cfg.test_codec = AV_CODEC_ID_HEVC;

	chiaki_log_init(&engine_log, CHIAKI_LOG_ALL & ~CHIAKI_LOG_VERBOSE, log_cb, NULL);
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
	say("READY decode=%s", hw_decode ? "hw" : "sw");

	HANDLE rt = CreateThread(NULL, 0, render_thread, NULL, 0, NULL);
	SetThreadPriority(rt, THREAD_PRIORITY_HIGHEST);
	HANDLE it = NULL, st = NULL;
	if(test)
		CreateThread(NULL, 0, test_feed_thread, NULL, 0, NULL);
	else
	{
		sdl_ready = CreateEventW(NULL, TRUE, FALSE, NULL);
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
	if(st)
		WaitForSingleObject(st, 15000);
	if(session_running)
	{
		chiaki_session_stop(&session);
		chiaki_session_join(&session);
	}
	if(session_started)
	{
		chiaki_session_fini(&session);
		chiaki_opus_decoder_fini(&opus);
	}
	if(it)
		WaitForSingleObject(it, 2000);
	WaitForSingleObject(rt, 3000);
	chiaki_ffmpeg_decoder_fini(&decoder);
	for(int i = 0; i < 4; i++)
		pl_tex_destroy(vk->gpu, &plane_tex[i]);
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
