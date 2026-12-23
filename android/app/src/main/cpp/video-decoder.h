// SPDX-License-Identifier: LicenseRef-AGPL-3.0-only-OpenSSL

#ifndef CHIAKI_JNI_VIDEO_DECODER_H
#define CHIAKI_JNI_VIDEO_DECODER_H

#include <jni.h>

#include <chiaki/thread.h>
#include <chiaki/log.h>
#include <chiaki/common.h>

struct chiaki_session_t;
struct psrelay_decoder_private;

typedef struct AMediaCodec AMediaCodec;
typedef struct ANativeWindow ANativeWindow;

typedef struct android_chiaki_video_decoder_t
{
	ChiakiLog *log;
	ChiakiMutex codec_mutex;
	AMediaCodec *codec;
	ANativeWindow *window;
	uint64_t timestamp_cur;
	ChiakiThread output_thread;
	bool shutdown_output;
	int32_t target_width;
	int32_t target_height;
	ChiakiCodec target_codec;
	// PSRelay (v1.67): the Windows engine's decode queue and smart frame
	// recovery (video-decoder.c). session is set once libchiaki's session
	// exists: keyframe requests and the live round trip come from it.
	struct chiaki_session_t *session;
	int32_t fps;
	struct psrelay_decoder_private *p;
	// PSRelay v1.80: the picture froze or nothing came from the PS5 for the
	// Windows engine's limits (picture_watch's PW_RECONNECT): the app reconnects.
	// Called once per stream, from the decoder's output thread.
	volatile bool blocked; // PSRelay v2.30: the PS5 won't share its screen, so no picture isn't a fault
	void (*reconnect_cb)(const char *reason, void *user);
	void *reconnect_user;
} AndroidChiakiVideoDecoder;

ChiakiErrorCode android_chiaki_video_decoder_init(AndroidChiakiVideoDecoder *decoder, ChiakiLog *log, int32_t target_width, int32_t target_height, int32_t fps, ChiakiCodec codec);
/** 0 off, 1 smart, 2 strong (Settings → Recovery, as on Windows). */
void android_chiaki_video_decoder_set_recovery(AndroidChiakiVideoDecoder *decoder, int level);
void android_chiaki_video_decoder_counters(AndroidChiakiVideoDecoder *decoder, int64_t out[6]); // fec failures, lost, shown, peak kbps (2 min), lossy and playing stats lines (last 4)
void android_chiaki_video_decoder_fini(AndroidChiakiVideoDecoder *decoder);
void android_chiaki_video_decoder_set_surface(AndroidChiakiVideoDecoder *decoder, JNIEnv *env, jobject surface);
bool android_chiaki_video_decoder_video_sample(uint8_t *buf, size_t buf_size, int32_t frames_lost, bool frame_recovered, void *user);

#endif