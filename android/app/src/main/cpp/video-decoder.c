// SPDX-License-Identifier: LicenseRef-AGPL-3.0-only-OpenSSL

#include <dlfcn.h>
#include "video-decoder.h"
#include "hold-decide.h"

#include <jni.h>

#include <media/NdkMediaCodec.h>
#include <media/NdkMediaFormat.h>
#include <android/native_window_jni.h>

#include <chiaki/session.h>
#include <chiaki/time.h>

#include <stdlib.h>
#include <string.h>
#include <time.h>

#define INPUT_BUFFER_TIMEOUT_MS 10

// PSRelay (v1.67): the Windows engine's decode queue (engine/psrelay_engine.c,
// DECODE_QUEUE / DECODE_BACKLOG / DECODE_LATE_MS). libchiaki's network thread
// only copies each frame into the queue; a decoder input thread feeds
// MediaCodec. Before, the network thread itself waited for a MediaCodec input
// buffer, so a slow decoder stalled packet reception (and lost packets).
// v2.17: DECODE_QUEUE / DECODE_BACKLOG / DECODE_LATE_MS and the rule itself
// (decode_fell_behind) come from hold-decide.h, the engine's own block.
#define META_SLOTS 256

typedef struct
{
	uint8_t *data;
	size_t size;
	double arrived_ms;
	bool damaged;
	bool keyframe;
} QueuedFrame;

// What the output thread needs to know about each decoded picture, found by
// its presentation timestamp (MediaCodec hands timestamps back unchanged).
typedef struct
{
	uint64_t pts;
	bool valid;
	bool damaged;
	bool keyframe;
	double arrived_ms;
	double queued_ms; // v2.0: handed to the decoder (decode time = picture out - this)
} FrameMeta;

struct psrelay_decoder_private
{
	ChiakiMutex mutex; // the queue, meta and loss state
	ChiakiCond cond;
	QueuedFrame queue[DECODE_QUEUE];
	int q_head, q_len;
	bool quit_input;
	ChiakiThread input_thread;
	FrameMeta meta[META_SLOTS];

	// loss state (network thread writes, output thread reads; under mutex)
	double last_loss_ms;
	double last_key_ms;
	bool need_key;        // frames were dropped here: damaged until a keyframe
	bool hold_broken;     // a loss: the output thread starts a hold
	double hold_since;

	// output thread only
	FrameHold hold;
	double last_idr_ms;
	PictureWatch watch;   // keyframes while frames arrive but none can be decoded (v1.71)
	long seen_count;
	double seen_at;
	double last_in_ms;    // a frame last reached the decoder (network thread writes)
	double shown_at;      // the decoder last handed out a picture (v1.80, the freeze clock)
	bool reconnect_asked; // picture_watch said reconnect, and the app was told (v1.80)
	double stats_since;

	volatile int recovery; // 0 off, 1 smart, 2 strong

	// Mbps of the last 24 stats lines (2 minutes): auto bitrate's measured rate after a drop
	double mbps_hist[24];
	int mbps_n;
	// v1.72: whether each of the last 4 stats lines that showed pictures lost
	// frames (auto bitrate tells loss that built up from a sudden cliff)
	bool lossy_hist[4];
	int lossy_n;
	long lossy_last_lost;

	// stats (approximate counters, logged every 5 s like the Windows STATS line)
	volatile long frames_in, bytes_in, frames_shown, frames_hidden, net_lost, local_dropped, queue_flushes, fec_failures;
	volatile long shown_total; // v2.39: never reset (the stream menu's frame rate)
	// v2.0 (output thread only): how long the decoder held each picture, and
	// frame complete -> picture out (the Windows LATENCY line's net..decode)
	double dec_sum, dec_max, pipe_sum, pipe_max;
	long dec_n;
};

static double now_ms(void)
{
	struct timespec ts;
	clock_gettime(CLOCK_MONOTONIC, &ts);
	return ts.tv_sec * 1000.0 + ts.tv_nsec / 1e6;
}

static void *android_chiaki_video_decoder_output_thread_func(void *user);
static void *psrelay_input_thread_func(void *user);

ChiakiErrorCode android_chiaki_video_decoder_init(AndroidChiakiVideoDecoder *decoder, ChiakiLog *log, int32_t target_width, int32_t target_height, int32_t fps, ChiakiCodec codec)
{
	decoder->log = log;
	decoder->codec = NULL;
	decoder->window = NULL;
	decoder->timestamp_cur = 0;
	decoder->target_width = target_width;
	decoder->target_height = target_height;
	decoder->target_codec = codec;
	decoder->shutdown_output = false;
	decoder->session = NULL;
	decoder->reconnect_cb = NULL;
	decoder->reconnect_user = NULL;
	decoder->fps = fps > 0 ? fps : 60;
	decoder->p = calloc(1, sizeof(struct psrelay_decoder_private));
	if(!decoder->p)
		return CHIAKI_ERR_MEMORY;
	decoder->p->recovery = 1;
	decoder->p->last_loss_ms = -1e9;
	decoder->p->last_key_ms = -1e9;
	decoder->p->hold.last_idr_ask = -1e9;
	decoder->p->last_idr_ms = -1e9;
	ChiakiErrorCode err = chiaki_mutex_init(&decoder->codec_mutex, false);
	if(err != CHIAKI_ERR_SUCCESS)
		goto fail_p;
	err = chiaki_mutex_init(&decoder->p->mutex, false);
	if(err != CHIAKI_ERR_SUCCESS)
		goto fail_codec_mutex;
	err = chiaki_cond_init(&decoder->p->cond);
	if(err != CHIAKI_ERR_SUCCESS)
		goto fail_mutex;
	err = chiaki_thread_create(&decoder->p->input_thread, psrelay_input_thread_func, decoder);
	if(err != CHIAKI_ERR_SUCCESS)
		goto fail_cond;
	return CHIAKI_ERR_SUCCESS;
fail_cond:
	chiaki_cond_fini(&decoder->p->cond);
fail_mutex:
	chiaki_mutex_fini(&decoder->p->mutex);
fail_codec_mutex:
	chiaki_mutex_fini(&decoder->codec_mutex);
fail_p:
	free(decoder->p);
	decoder->p = NULL;
	return err;
}

// PSRelay v1.69: counters for auto bitrate (since the session started):
// out[0] frames lost beyond repair (episodes), out[1] frames lost, out[2] frames shown so far.
void android_chiaki_video_decoder_counters(AndroidChiakiVideoDecoder *decoder, int64_t out[6])
{
	struct psrelay_decoder_private *p = decoder->p;
	out[0] = p ? p->fec_failures : 0;
	out[1] = p ? p->net_lost : 0;
	out[2] = p ? p->shown_total : 0;
	double peak = 0;
	if(p)
		for(int i = 0; i < 24; i++)
			if(p->mbps_hist[i] > peak)
				peak = p->mbps_hist[i];
	out[3] = (int64_t)(peak * 1000.0); // kbps
	int lossy = 0, n = p ? (p->lossy_n < 4 ? p->lossy_n : 4) : 0;
	for(int i = 0; i < n; i++)
		lossy += p->lossy_hist[i];
	out[4] = lossy; // of the last out[5] stats lines with pictures, how many lost frames
	out[5] = n;
}

void android_chiaki_video_decoder_set_recovery(AndroidChiakiVideoDecoder *decoder, int level)
{
	if(decoder->p)
		decoder->p->recovery = level < 0 ? 0 : level > 2 ? 2 : level;
	CHIAKI_LOGI(decoder->log, "PSRelay smart frame recovery: %s", level <= 0 ? "off" : level >= 2 ? "strong" : "on");
}

// Called with codec_mutex held; returns with it held. (Upstream locked the
// mutex again here while set_surface(NULL) already held it, a deadlock when
// the stream screen went away, and returned without unlocking.)
static void kill_decoder_locked(AndroidChiakiVideoDecoder *decoder)
{
	decoder->shutdown_output = true;
	ssize_t codec_buf_index = AMediaCodec_dequeueInputBuffer(decoder->codec, 1000);
	if(codec_buf_index >= 0)
	{
		CHIAKI_LOGI(decoder->log, "Video Decoder sending EOS buffer");
		AMediaCodec_queueInputBuffer(decoder->codec, (size_t)codec_buf_index, 0, 0, decoder->timestamp_cur++, AMEDIACODEC_BUFFER_FLAG_END_OF_STREAM);
	}
	else
		CHIAKI_LOGE(decoder->log, "Failed to get input buffer for shutting down Video Decoder!");
	AMediaCodec_stop(decoder->codec);
	chiaki_mutex_unlock(&decoder->codec_mutex);
	chiaki_thread_join(&decoder->output_thread, NULL);
	chiaki_mutex_lock(&decoder->codec_mutex);
	AMediaCodec_delete(decoder->codec);
	decoder->codec = NULL;
	if(decoder->window)
		ANativeWindow_release(decoder->window);
	decoder->window = NULL;
	decoder->shutdown_output = false;
}

void android_chiaki_video_decoder_fini(AndroidChiakiVideoDecoder *decoder)
{
	struct psrelay_decoder_private *p = decoder->p;
	if(p)
	{
		chiaki_mutex_lock(&p->mutex);
		p->quit_input = true;
		chiaki_cond_signal(&p->cond);
		chiaki_mutex_unlock(&p->mutex);
		chiaki_thread_join(&p->input_thread, NULL);
	}
	chiaki_mutex_lock(&decoder->codec_mutex);
	if(decoder->codec)
		kill_decoder_locked(decoder);
	chiaki_mutex_unlock(&decoder->codec_mutex);
	chiaki_mutex_fini(&decoder->codec_mutex);
	if(p)
	{
		while(p->q_len > 0)
		{
			free(p->queue[p->q_head].data);
			p->q_head = (p->q_head + 1) % DECODE_QUEUE;
			p->q_len--;
		}
		chiaki_cond_fini(&p->cond);
		chiaki_mutex_fini(&p->mutex);
		free(p);
		decoder->p = NULL;
	}
}

// PSRelay: which decoder, and whether it accepted low latency, once per stream
// in the log. These calls are Android 9+ and the app runs from Android 7, so
// they're looked up at run time (the NDK hides them below minSdk at compile time).
static void psrelay_log_decoder(AndroidChiakiVideoDecoder *decoder)
{
	typedef media_status_t (*GetNameFn)(AMediaCodec *, char **);
	typedef void (*ReleaseNameFn)(AMediaCodec *, char *);
	typedef AMediaFormat *(*GetInputFormatFn)(AMediaCodec *);
	void *lib = dlopen("libmediandk.so", RTLD_NOW);
	GetNameFn get_name = lib ? (GetNameFn)dlsym(lib, "AMediaCodec_getName") : NULL;
	ReleaseNameFn release_name = lib ? (ReleaseNameFn)dlsym(lib, "AMediaCodec_releaseName") : NULL;
	GetInputFormatFn get_input_format = lib ? (GetInputFormatFn)dlsym(lib, "AMediaCodec_getInputFormat") : NULL;
	char *codec_name = NULL;
	if(get_name && get_name(decoder->codec, &codec_name) != AMEDIA_OK)
		codec_name = NULL;
	int32_t low_latency = -1;
	AMediaFormat *in_format = get_input_format ? get_input_format(decoder->codec) : NULL;
	if(in_format)
	{
		AMediaFormat_getInt32(in_format, "low-latency", &low_latency);
		AMediaFormat_delete(in_format);
	}
	CHIAKI_LOGI(decoder->log, "PSRelay video decoder: %s, %dx%d, low latency %s",
			codec_name ? codec_name : "(name unknown)", decoder->target_width, decoder->target_height,
			low_latency == 1 ? "on" : low_latency == 0 ? "off" : "not reported");
	if(codec_name && release_name)
		release_name(decoder->codec, codec_name);
	if(lib)
		dlclose(lib);
}

void android_chiaki_video_decoder_set_surface(AndroidChiakiVideoDecoder *decoder, JNIEnv *env, jobject surface)
{
	chiaki_mutex_lock(&decoder->codec_mutex);

	if(!surface)
	{
		if(decoder->codec)
		{
			kill_decoder_locked(decoder);
			CHIAKI_LOGI(decoder->log, "Decoder shut down after surface was removed");
		}
		goto beach;
	}

	if(decoder->codec)
	{
#if __ANDROID_API__ >= 23
		CHIAKI_LOGI(decoder->log, "Video decoder already initialized, swapping surface");
		ANativeWindow *new_window = surface ? ANativeWindow_fromSurface(env, surface) : NULL;
		AMediaCodec_setOutputSurface(decoder->codec, new_window);
		if(decoder->window)
			ANativeWindow_release(decoder->window);
		decoder->window = new_window;
#else
		CHIAKI_LOGE(decoder->log, "Video Decoder already initialized");
#endif
		goto beach;
	}

	decoder->window = ANativeWindow_fromSurface(env, surface);

	const char *mime = chiaki_codec_is_h265(decoder->target_codec) ? "video/hevc" : "video/avc";
	CHIAKI_LOGI(decoder->log, "Initializing decoder with mime %s", mime);

	decoder->codec = AMediaCodec_createDecoderByType(mime);
	if(!decoder->codec)
	{
		CHIAKI_LOGE(decoder->log, "Failed to create AMediaCodec for mime type %s", mime);
		goto error_surface;
	}

	AMediaFormat *format = AMediaFormat_new();
	AMediaFormat_setString(format, AMEDIAFORMAT_KEY_MIME, mime);
	AMediaFormat_setInt32(format, AMEDIAFORMAT_KEY_WIDTH, decoder->target_width);
	AMediaFormat_setInt32(format, AMEDIAFORMAT_KEY_HEIGHT, decoder->target_height);
	// PSRelay: decode for the lowest latency, as the Windows engine does.
	// "low-latency" (Android 11+) makes the decoder hand each frame out as soon
	// as it's decoded instead of holding a few back; "priority" 0 is realtime;
	// a high "operating-rate" keeps the decoder clocked up between frames.
	// Older Android and decoders ignore keys they don't know.
	AMediaFormat_setInt32(format, "low-latency", 1);
	AMediaFormat_setInt32(format, "priority", 0);
	AMediaFormat_setInt32(format, "operating-rate", 32767);
	// PSRelay: HEVC HDR. The PS5 sends HDR10 (BT.2020, PQ, limited range).
	// Saying so up front lets the decoder tag its output as HDR10 even if the
	// stream's own colour tags are missing, so Android switches an HDR TV into
	// HDR (and tone maps on an SDR one) instead of showing it washed out.
	// The stream's own tags still win where present. (MediaFormat's
	// COLOR_STANDARD_BT2020 = 6, COLOR_TRANSFER_ST2084 = 6, COLOR_RANGE_LIMITED = 2.)
	if(decoder->target_codec == CHIAKI_CODEC_H265_HDR)
	{
		AMediaFormat_setInt32(format, "color-standard", 6);
		AMediaFormat_setInt32(format, "color-transfer", 6);
		AMediaFormat_setInt32(format, "color-range", 2);
		CHIAKI_LOGI(decoder->log, "PSRelay HDR: decoder told the stream is HDR10 (BT.2020, PQ)");
	}

	media_status_t r = AMediaCodec_configure(decoder->codec, format, decoder->window, NULL, 0);
	if(r != AMEDIA_OK)
	{
		CHIAKI_LOGE(decoder->log, "AMediaCodec_configure() failed: %d", (int)r);
		AMediaFormat_delete(format);
		goto error_codec;
	}

	psrelay_log_decoder(decoder);

	r = AMediaCodec_start(decoder->codec);
	AMediaFormat_delete(format);
	if(r != AMEDIA_OK)
	{
		CHIAKI_LOGE(decoder->log, "AMediaCodec_start() failed: %d", (int)r);
		goto error_codec;
	}

	// v2.28: back from the background (StreamSession.leave). No picture was shown
	// meanwhile because there was no surface: that's no freeze, and picture_watch
	// would reconnect at once. Its silence check still sees a PS5 that has gone.
	// Before the output thread starts, which owns these.
	if(decoder->p && decoder->p->shown_at > 0.0)
	{
		struct psrelay_decoder_private *p = decoder->p;
		p->shown_at = now_ms();
		memset(&p->watch, 0, sizeof(p->watch));
		p->stats_since = 0;
		p->frames_in = p->bytes_in = p->frames_shown = 0;
	}

	ChiakiErrorCode err = chiaki_thread_create(&decoder->output_thread, android_chiaki_video_decoder_output_thread_func, decoder);
	if(err != CHIAKI_ERR_SUCCESS)
	{
		CHIAKI_LOGE(decoder->log, "Failed to create output thread for AMediaCodec");
		goto error_codec;
	}

	// A new decoder starts from nothing: it needs a keyframe before the picture is right.
	if(decoder->p)
	{
		chiaki_mutex_lock(&decoder->p->mutex);
		decoder->p->need_key = true;
		chiaki_mutex_unlock(&decoder->p->mutex);
	}
	if(decoder->session)
		chiaki_session_request_idr(decoder->session);

	goto beach;

error_codec:
	AMediaCodec_delete(decoder->codec);
	decoder->codec = NULL;

error_surface:
	if(decoder->window)
		ANativeWindow_release(decoder->window);
	decoder->window = NULL;

beach:
	chiaki_mutex_unlock(&decoder->codec_mutex);
}

// Whether a frame starts a fresh picture (H.264 IDR, HEVC IRAP): it needs no
// earlier picture, so it ends any damage. The first picture slice decides.
static bool psrelay_is_keyframe(const uint8_t *buf, size_t size, bool h265)
{
	for(size_t i = 0; i + 3 < size; i++)
	{
		if(buf[i] != 0 || buf[i + 1] != 0 || buf[i + 2] != 1)
			continue;
		uint8_t b = buf[i + 3];
		if(h265)
		{
			int type = (b >> 1) & 0x3f;
			if(type < 32) // a picture slice
				return type >= 16 && type <= 21;
		}
		else
		{
			int type = b & 0x1f;
			if(type >= 1 && type <= 5)
				return type == 5;
		}
		i += 2;
	}
	return false;
}

static double live_rtt_ms(AndroidChiakiVideoDecoder *decoder)
{
	ChiakiSession *s = decoder->session;
	if(!s)
		return 0;
	uint64_t r = s->stream_connection.takion.send_buffer.psrelay_rtt_us;
	return (r ? r : s->rtt_us) / 1000.0;
}

// At most one keyframe request every 2.5 s, as on Windows (request_idr_limited).
// v2.17: one shared slot for every caller (queue flush, input drops, smart
// recovery, the picture watch), as on Windows. Each used to keep its own
// timer, so one loss burst could ask up to three times in 2.5 s. Callers run
// on three threads and never hold p->mutex here.
static void request_idr_limited(AndroidChiakiVideoDecoder *decoder)
{
	struct psrelay_decoder_private *p = decoder->p;
	double t = now_ms();
	if(!decoder->session)
		return;
	chiaki_mutex_lock(&p->mutex);
	bool send = t - p->last_idr_ms >= 2500.0; // v1.72: 2.5 s, as on Windows (IDR_MIN_GAP_MS)
	if(send)
		p->last_idr_ms = t;
	chiaki_mutex_unlock(&p->mutex);
	if(send)
		chiaki_session_request_idr(decoder->session);
}

bool android_chiaki_video_decoder_video_sample(uint8_t *buf, size_t buf_size, int32_t frames_lost, bool frame_recovered, void *user)
{
	(void)frame_recovered;
	AndroidChiakiVideoDecoder *decoder = user;
	struct psrelay_decoder_private *p = decoder->p;
	double t = now_ms();
	bool keyframe = psrelay_is_keyframe(buf, buf_size, chiaki_codec_is_h265(decoder->target_codec));
	uint8_t *copy = malloc(buf_size);
	if(!copy)
		return false;
	memcpy(copy, buf, buf_size);
	p->frames_in++;
	p->bytes_in += (long)buf_size;
	p->last_in_ms = t;

	bool ask_idr = false;
	chiaki_mutex_lock(&p->mutex);
	if(frames_lost > 0)
	{
		// A frame was lost beyond repair: the next ones may smear until the
		// PS5 has re-referenced. A burst counts as one episode (as on Windows).
		p->net_lost += frames_lost;
		if(t - p->last_loss_ms > 1000.0)
			p->fec_failures++;
		p->last_loss_ms = t;
		if(!p->hold_broken)
		{
			p->hold_since = t;
			p->hold_broken = true;
		}
	}
	if(decode_fell_behind(p->q_len, p->q_len > 0 ? p->queue[p->q_head].arrived_ms : t, t))
	{
		// Decoding has fallen behind: drop what's waiting, ask the PS5 for a
		// keyframe and keep the last good picture until it's here (Windows engine).
		int n = 0;
		while(p->q_len > 0)
		{
			free(p->queue[p->q_head].data);
			p->q_head = (p->q_head + 1) % DECODE_QUEUE;
			p->q_len--;
			n++;
		}
		p->local_dropped += n;
		p->queue_flushes++;
		p->need_key = true;
		p->last_loss_ms = t;
		if(!p->hold_broken)
		{
			p->hold_since = t;
			p->hold_broken = true;
		}
		ask_idr = true;
	}
	// Android's decoders don't say when a picture referred to one that never
	// arrived (FFmpeg's warnings do, on Windows). So a frame counts as damaged
	// from a loss until a keyframe, or until the PS5 has had time to hear about
	// the loss and re-reference (about two round trips).
	if(keyframe)
	{
		p->last_key_ms = t;
		p->need_key = false;
	}
	double rtt = live_rtt_ms(decoder);
	double window = rtt * 2.0 + 100.0;
	if(window < 150.0) window = 150.0;
	if(window > 600.0) window = 600.0;
	bool damaged = !keyframe && (p->need_key || (p->last_loss_ms > p->last_key_ms && t - p->last_loss_ms < window));
	int tail = (p->q_head + p->q_len) % DECODE_QUEUE;
	p->queue[tail] = (QueuedFrame){ copy, buf_size, t, damaged, keyframe };
	p->q_len++;
	chiaki_cond_signal(&p->cond);
	chiaki_mutex_unlock(&p->mutex);
	if(ask_idr)
	{
		request_idr_limited(decoder);
	}
	return true;
}

static void *psrelay_input_thread_func(void *user)
{
	AndroidChiakiVideoDecoder *decoder = user;
	struct psrelay_decoder_private *p = decoder->p;
	bool input_drop_idr = false;
	while(true)
	{
		chiaki_mutex_lock(&p->mutex);
		while(p->q_len == 0 && !p->quit_input)
			chiaki_cond_wait(&p->cond, &p->mutex);
		if(p->quit_input)
		{
			chiaki_mutex_unlock(&p->mutex);
			break;
		}
		QueuedFrame f = p->queue[p->q_head];
		p->q_head = (p->q_head + 1) % DECODE_QUEUE;
		p->q_len--;
		chiaki_mutex_unlock(&p->mutex);

		chiaki_mutex_lock(&decoder->codec_mutex);
		if(decoder->codec && !decoder->shutdown_output)
		{
			uint64_t pts = decoder->timestamp_cur++; // raised by 1 for maximum realtime
			chiaki_mutex_lock(&p->mutex);
			p->meta[pts % META_SLOTS] = (FrameMeta){ pts, true, f.damaged, f.keyframe, f.arrived_ms, 0.0 };
			chiaki_mutex_unlock(&p->mutex);
			uint8_t *buf = f.data;
			size_t buf_size = f.size;
			double wait_from = now_ms();
			while(buf_size > 0)
			{
				ssize_t codec_buf_index = AMediaCodec_dequeueInputBuffer(decoder->codec, INPUT_BUFFER_TIMEOUT_MS * 1000);
				if(codec_buf_index < 0)
				{
					// v1.80: a busy decoder has no free input buffer for a moment.
					// Before, the frame was dropped after 10 ms with nothing marked,
					// so the next frames referred to a picture the decoder never
					// had and smeared with no keyframe asked for. Wait for one up to
					// the decode queue's lateness limit; only then drop it, as damage.
					if(!decoder->shutdown_output && now_ms() - wait_from < DECODE_LATE_MS)
						continue;
					CHIAKI_LOGE(decoder->log, "PSRelay: the decoder took no input for %.0f ms: frame dropped, asking for a keyframe", now_ms() - wait_from);
					chiaki_mutex_lock(&p->mutex);
					p->local_dropped++;
					p->need_key = true;
					p->last_loss_ms = now_ms();
					if(!p->hold_broken)
					{
						p->hold_since = p->last_loss_ms;
						p->hold_broken = true;
					}
					chiaki_mutex_unlock(&p->mutex);
					input_drop_idr = true;
					break;
				}
				if(buf == f.data) // v2.0: decode time counts from here, not from the wait for a free input buffer
				{
					chiaki_mutex_lock(&p->mutex);
					if(p->meta[pts % META_SLOTS].pts == pts)
						p->meta[pts % META_SLOTS].queued_ms = now_ms();
					chiaki_mutex_unlock(&p->mutex);
				}
				size_t codec_buf_size;
				uint8_t *codec_buf = AMediaCodec_getInputBuffer(decoder->codec, (size_t)codec_buf_index, &codec_buf_size);
				size_t n = buf_size < codec_buf_size ? buf_size : codec_buf_size;
				memcpy(codec_buf, buf, n);
				media_status_t r = AMediaCodec_queueInputBuffer(decoder->codec, (size_t)codec_buf_index, 0, n, pts, 0);
				if(r != AMEDIA_OK)
					CHIAKI_LOGE(decoder->log, "AMediaCodec_queueInputBuffer() failed: %d", (int)r);
				buf += n;
				buf_size -= n;
			}
		}
		chiaki_mutex_unlock(&decoder->codec_mutex);
		free(f.data);
		if(input_drop_idr)
		{
			input_drop_idr = false;
			request_idr_limited(decoder);
		}
	}
	return NULL;
}

// Smart frame recovery for one decoded picture: true keeps the last good
// picture on screen (this one is dropped). The decision itself is the Windows
// engine's hold_decide, unchanged (hold-decide.h).
static bool psrelay_hide(AndroidChiakiVideoDecoder *decoder, uint64_t pts)
{
	struct psrelay_decoder_private *p = decoder->p;
	int level = p->recovery;
	chiaki_mutex_lock(&p->mutex);
	FrameMeta m = p->meta[pts % META_SLOTS];
	bool broken = p->hold_broken;
	p->hold_broken = false;
	double since = p->hold_since;
	double last_loss = p->last_loss_ms;
	chiaki_mutex_unlock(&p->mutex);
	if(level <= 0 || !m.valid || m.pts != pts)
		return false;
	double arrival = now_ms();
	double frame_ms = 1000.0 / decoder->fps;
	if(broken && !p->hold.holding && !p->hold.cap_spent)
	{
		p->hold.holding = true;
		p->hold.since = since;
	}
	bool ask_idr;
	double cap = level >= 2 ? HOLD_CAP_STRONG : HOLD_CAP_SMART;
	bool hide = hold_decide(&p->hold, m.damaged, m.keyframe, arrival, frame_ms, cap, live_rtt_ms(decoder), last_loss, &ask_idr);
	if(ask_idr)
		request_idr_limited(decoder);
	return hide;
}

extern volatile long psrelay_frames_seen; // libchiaki videoreceiver.c (patched): frames the PS5 started sending
// v1.93, as the Windows STATS line: the link watch (scripts/patch_libchiaki.py)
extern volatile long psrelay_link_resends_since_ack;
extern volatile uint64_t psrelay_link_last_ack_ms;

// Frames that all fail (FEC can't rebuild them, or their reference is
// missing) never reach the decoder, so psrelay_hide never runs and nothing
// asked for a keyframe (Windows, 6 Dec 14:19). The Windows engine's
// picture_watch decides when to ask, and (v1.80) when to reconnect, with the
// Windows engine's limits: no new picture for 6 s with nothing arriving, 15 s
// while frames arrive that keyframes don't bring back, 20 s of silence, 35 s
// in all. Before v1.80 the TV only asked for keyframes and a frozen picture
// stayed frozen until you ended the stream. Output thread, about every 100 ms.
#define PSRELAY_FREEZE_LIMIT_MS 6000.0           // the engine's FREEZE_LIMIT_MS
#define PSRELAY_FREEZE_ARRIVING_LIMIT_MS 15000.0 // the engine's FREEZE_ARRIVING_LIMIT_MS
static void psrelay_watch(AndroidChiakiVideoDecoder *decoder)
{
	struct psrelay_decoder_private *p = decoder->p;
	if(!decoder->session)
		return;
	double t = now_ms();
	long seen = psrelay_frames_seen;
	if(seen != p->seen_count)
	{
		p->seen_count = seen;
		p->seen_at = t;
	}
	double last_in = p->last_in_ms;
	if(last_in <= 0.0)
		return; // nothing decoded yet: the start asks for its own keyframe
	double was_silent = p->watch.silent_from;
	int pw = picture_watch(&p->watch, t, last_in, p->seen_at, p->seen_at, p->shown_at,
			PSRELAY_FREEZE_LIMIT_MS, PSRELAY_FREEZE_ARRIVING_LIMIT_MS, SILENCE_RIDE_OUT_MS);
	if(p->watch.silent_from > 0.0 && was_silent <= 0.0)
		CHIAKI_LOGI(decoder->log, "PSRelay: nothing from the PS5 for %.1f s: keeping the session through up to %.0f s of silence",
				(t - p->watch.silent_from) / 1000.0, SILENCE_RIDE_OUT_MS / 1000.0);
	else if(p->watch.silent_from <= 0.0 && was_silent > 0.0)
		CHIAKI_LOGI(decoder->log, "PSRelay: frames from the PS5 again after %.1f s of silence", p->watch.last_silence_ms / 1000.0);
	if(pw == PW_ASK)
	{
		CHIAKI_LOGI(decoder->log, "PSRelay: frames arrive but none can be decoded for %.1f s: asking for a keyframe", (t - last_in) / 1000.0);
		request_idr_limited(decoder);
	}
	else if(pw == PW_RECONNECT && decoder->blocked && psrelay_link_last_ack_ms
			&& chiaki_time_now_monotonic_ms() < psrelay_link_last_ack_ms + 15000)
		; // v2.30, as the engine's blocked_but_there: the PS5 is there, it just won't share its screen
	else if(pw == PW_RECONNECT && !p->reconnect_asked)
	{
		p->reconnect_asked = true;
		const char *reason;
		if(p->watch.silent_from > 0.0)
		{
			CHIAKI_LOGW(decoder->log, "PSRelay: nothing from the PS5 for %.0f s: reconnecting", (t - p->watch.silent_from) / 1000.0);
			reason = "Nothing arrived from the PS5 for 20 s";
		}
		else
		{
			CHIAKI_LOGW(decoder->log, "PSRelay: no new picture for %.0f s: reconnecting", p->shown_at > 0.0 ? (t - p->shown_at) / 1000.0 : 0.0);
			reason = "The picture froze: no new frames from the PS5 for a few seconds";
		}
		if(decoder->reconnect_cb)
			decoder->reconnect_cb(reason, decoder->reconnect_user);
	}
}

// One line every 5 s in the stream log, like the Windows engine's stats: what
// arrived, what was shown, what recovery hid and what was lost.
static void psrelay_stats(AndroidChiakiVideoDecoder *decoder)
{
	struct psrelay_decoder_private *p = decoder->p;
	double t = now_ms();
	if(p->stats_since == 0)
	{
		p->stats_since = t;
		return;
	}
	double secs = (t - p->stats_since) / 1000.0;
	if(secs < 5.0)
		return;
	// v1.93: the PS5's target next to what arrived (a real cut vs a quiet
	// scene), and whether what this TV sends is still acknowledged.
	ChiakiSession *ses = decoder->session;
	uint32_t tgt = ses ? ses->stream_connection.psrelay_target_bitrate : 0;
	uint64_t ack = psrelay_link_last_ack_ms, mono = chiaki_time_now_monotonic_ms();
	long resends = psrelay_link_resends_since_ack;
	CHIAKI_LOGI(decoder->log, "PSRelay stats: %.1f fps in, %.1f fps shown, %.1f Mbps, rtt %.0f ms, lost %ld (%ld episodes), hidden %ld, dropped here %ld (%ld flushes), PS5 target %u kbps, uplink %ld resends unacknowledged for %.1f s",
			p->frames_in / secs, p->frames_shown / secs, p->bytes_in * 8.0 / secs / 1e6, live_rtt_ms(decoder),
			p->net_lost, p->fec_failures, p->frames_hidden, p->local_dropped, p->queue_flushes,
			(unsigned)(tgt > 1000000u ? tgt / 1000u : tgt), resends, resends > 0 && ack && mono > ack ? (mono - ack) / 1000.0 : 0.0);
	if(p->dec_n > 0) // v2.0: where the time goes on this TV (Windows: the LATENCY line)
		CHIAKI_LOGI(decoder->log, "PSRelay decode: %.1f ms average (worst %.1f ms), frame complete to picture %.1f ms (worst %.1f ms), %ld pictures",
				p->dec_sum / p->dec_n, p->dec_max, p->pipe_sum / p->dec_n, p->pipe_max, p->dec_n);
	p->dec_sum = p->dec_max = p->pipe_sum = p->pipe_max = 0.0;
	p->dec_n = 0;
	if(p->frames_shown > 0)
	{
		p->mbps_hist[p->mbps_n++ % 24] = p->bytes_in * 8.0 / secs / 1e6;
		p->lossy_hist[p->lossy_n++ % 4] = p->net_lost > p->lossy_last_lost;
	}
	p->lossy_last_lost = p->net_lost;
	p->frames_in = p->frames_shown = p->bytes_in = 0;
	p->stats_since = t;
}

// v2.0: decode time per picture, for the stats line (output thread).
static void psrelay_decode_time(struct psrelay_decoder_private *p, uint64_t pts)
{
	double t = now_ms(), queued = 0.0, arrived = 0.0;
	chiaki_mutex_lock(&p->mutex);
	FrameMeta *m = &p->meta[pts % META_SLOTS];
	if(m->valid && m->pts == pts)
	{
		queued = m->queued_ms;
		arrived = m->arrived_ms;
	}
	chiaki_mutex_unlock(&p->mutex);
	if(queued <= 0.0 || t < queued || t - queued > 5000.0)
		return; // no stamp, or a clock step: never skew the figures
	double dec = t - queued, pipe = arrived > 0.0 && t >= arrived ? t - arrived : dec;
	p->dec_sum += dec;
	p->pipe_sum += pipe;
	if(dec > p->dec_max)
		p->dec_max = dec;
	if(pipe > p->pipe_max)
		p->pipe_max = pipe;
	p->dec_n++;
}

static void *android_chiaki_video_decoder_output_thread_func(void *user)
{
	AndroidChiakiVideoDecoder *decoder = user;

	while(1)
	{
		AMediaCodecBufferInfo info;
		ssize_t status = AMediaCodec_dequeueOutputBuffer(decoder->codec, &info, 100000);
		if(decoder->p)
			psrelay_watch(decoder);
		if(status >= 0)
		{
			bool render = info.size != 0;
			if(render && decoder->p)
				decoder->p->shown_at = now_ms(); // a decoded picture (shown or held back by recovery)
			if(render && decoder->p)
				psrelay_decode_time(decoder->p, (uint64_t)info.presentationTimeUs);
			if(render && decoder->p && psrelay_hide(decoder, (uint64_t)info.presentationTimeUs))
			{
				render = false;
				decoder->p->frames_hidden++;
			}
			AMediaCodec_releaseOutputBuffer(decoder->codec, (size_t)status, render);
			if(render && decoder->p)
			{
				decoder->p->frames_shown++;
				decoder->p->shown_total++;
			}
			if(decoder->p)
				psrelay_stats(decoder);
			if(info.flags & AMEDIACODEC_BUFFER_FLAG_END_OF_STREAM)
			{
				CHIAKI_LOGI(decoder->log, "AMediaCodec reported EOS");
				break;
			}
		}
		else
		{
			chiaki_mutex_lock(&decoder->codec_mutex);
			bool shutdown = decoder->shutdown_output;
			chiaki_mutex_unlock(&decoder->codec_mutex);
			if(shutdown)
			{
				CHIAKI_LOGI(decoder->log, "Video Decoder Output Thread detected shutdown after reported error");
				break;
			}
		}
	}

	CHIAKI_LOGI(decoder->log, "Video Decoder Output Thread exiting");

	return NULL;
}
