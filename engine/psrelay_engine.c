// PSRelay's own streaming engine (stage 1: video).
//
//   libchiaki  → the PlayStation Remote Play protocol (connect, crypto, FEC,
//                congestion control). Same library chiaki-ng is built on.
//   FFmpeg     → decoding. Vulkan Video hardware decode on PSRelay's own
//                Vulkan device (zero-copy), software decode as a fallback.
//   libplacebo → presenting: a Vulkan swapchain on PSRelay's own window.
//                Decoded frames are drawn straight from the decoder's images.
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
	HWND owner;
	// test mode
	const char *test_file;
	enum AVCodecID test_codec;
	int test_frames;
	const char *test_dump;
} Config;

static Config cfg = {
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
static ChiakiSession session;
static bool session_started;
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

static void engine_quit(int code, const char *text)
{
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
	ShowWindow(hwnd, SW_SHOW);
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
	pl_render_image(renderer, &img, &target, &pl_render_fast_params);
	pl_swapchain_submit_frame(swapchain);
	pl_swapchain_swap_buffers(swapchain);
	pl_unmap_avframe(gpu, &img);
}

static DWORD WINAPI render_thread(LPVOID arg)
{
	(void)arg;
	LARGE_INTEGER freq, last, now;
	QueryPerformanceFrequency(&freq);
	QueryPerformanceCounter(&last);
	int count = 0;
	while(running)
	{
		WaitForSingleObject(frame_event, 100);
		int32_t lost = 0;
		ChiakiFfmpegFrame fr = chiaki_ffmpeg_decoder_pull_frame(&decoder, &lost);
		if(!fr.frame)
			continue;
		present(fr.frame);
		int n = ++frames_rendered;
		if(n == 1)
			say("FIRST_FRAME %dx%d decode=%s", fr.frame->width, fr.frame->height, hw_decode ? "hw" : "sw");
		count++;
		QueryPerformanceCounter(&now);
		double secs = (double)(now.QuadPart - last.QuadPart) / freq.QuadPart;
		if(secs >= 5.0)
		{
			say("STATS fps=%.1f lost=%d decode=%s", count / secs, lost, hw_decode ? "hw" : "sw");
			count = 0;
			last = now;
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

static void event_cb(ChiakiEvent *e, void *user)
{
	(void)user;
	switch(e->type)
	{
		case CHIAKI_EVENT_CONNECTED:
			say("CONNECTED");
			break;
		case CHIAKI_EVENT_QUIT:
			engine_quit(chiaki_quit_reason_is_error(e->quit.reason) ? 2 : 0,
					e->quit.reason_str ? e->quit.reason_str : chiaki_quit_reason_string(e->quit.reason));
			break;
		case CHIAKI_EVENT_LOGIN_PIN_REQUEST:
			engine_quit(2, "This console asks for a login PIN, which PSRelay's engine doesn't support yet");
			break;
		default:
			break;
	}
}

static bool start_session(void)
{
	ChiakiConnectInfo ci;
	memset(&ci, 0, sizeof(ci));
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
	ci.audio_video_disabled = CHIAKI_AUDIO_DISABLED; // stage 1: video only
	ci.packet_loss_max = 0.05;
	ci.enable_idr_on_fec_failure = true;
	if(chiaki_session_init(&session, &ci, &engine_log) != CHIAKI_ERR_SUCCESS)
		return false;
	chiaki_session_set_video_sample_cb(&session, chiaki_ffmpeg_decoder_video_sample_cb, &decoder);
	chiaki_session_set_event_cb(&session, event_cb, NULL);
	if(chiaki_session_start(&session) != CHIAKI_ERR_SUCCESS)
	{
		chiaki_session_fini(&session);
		return false;
	}
	session_started = true;
	return true;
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
	while(running && (left > 0))
	{
		uint8_t *out;
		int out_size;
		int used = av_parser_parse2(parser, pctx, &out, &out_size, p, left, AV_NOPTS_VALUE, AV_NOPTS_VALUE, 0);
		p += used;
		left -= used;
		if(out_size > 0)
		{
			chiaki_ffmpeg_decoder_video_sample_cb(out, (size_t)out_size, 0, false, &decoder);
			Sleep(1000 / (cfg.fps > 0 ? cfg.fps : 60));
		}
	}
	uint8_t *out;
	int out_size;
	av_parser_parse2(parser, pctx, &out, &out_size, NULL, 0, AV_NOPTS_VALUE, AV_NOPTS_VALUE, 0);
	if(out_size > 0)
		chiaki_ffmpeg_decoder_video_sample_cb(out, (size_t)out_size, 0, false, &decoder);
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
		else if(!strcmp(a, "--decoder") && v) { snprintf(cfg.decoder, sizeof(cfg.decoder), "%s", v); i++; }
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
	if(!create_window(test ? 640 : 1280, test ? 360 : 720))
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
	if(test)
		CreateThread(NULL, 0, test_feed_thread, NULL, 0, NULL);
	else if(!start_session())
	{
		say("QUIT 1 couldn't start the session");
		running = false;
	}

	MSG msg;
	while(running && GetMessageW(&msg, NULL, 0, 0) > 0)
	{
		TranslateMessage(&msg);
		DispatchMessageW(&msg);
	}
	running = false;
	SetEvent(frame_event);
	if(session_started)
	{
		chiaki_session_stop(&session);
		chiaki_session_join(&session);
		chiaki_session_fini(&session);
	}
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
	return 0;
}
