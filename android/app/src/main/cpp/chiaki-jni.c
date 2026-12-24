// SPDX-License-Identifier: LicenseRef-AGPL-3.0-only-OpenSSL

#include <jni.h>

#include <android/log.h>

#include <chiaki/common.h>
#include <chiaki/log.h>
#include <stdio.h>
#include <stdlib.h>
#include <errno.h>
#include <string.h>
#include <netinet/in.h>
#include <arpa/inet.h>
#include <chiaki/remote/holepunch.h>
#include <chiaki/time.h>
#include <curl/curl.h>
// chiaki-ng's certificate-chain repair (lib/src, not a public header; the APK
// is built inside the chiaki-ng checkout, see scripts/build_android.sh)
#include "../../../../../lib/src/aia.h"
#ifndef curl_easy_init
#error "aia.h must set the CA file for every curl handle (patch_android_ca, v1.78)"
#endif
#include <chiaki/session.h>
#include <chiaki/discoveryservice.h>
#include <chiaki/regist.h>

#include <string.h>
#include <linux/in.h>
#include <linux/in6.h>
#include <arpa/inet.h>

#include "video-decoder.h"
#include "audio-decoder.h"
#include "audio-output.h"
#include "log.h"
#include "chiaki-jni.h"

// v1.93: the link watch (scripts/patch_libchiaki.py), for the END log line
extern volatile long psrelay_link_resends_since_ack;
extern volatile uint64_t psrelay_link_last_ack_ms;

static char *strdup_jni(const char *str)
{
	if(!str)
		return NULL;
	char *r = strdup(str);
	if(!r)
		return NULL;
	for(char *c=r; *c; c++)
	{
		if(*c & (1 << 7))
			*c = '?';
	}
	return r;
}

jobject jnistr_from_ascii(JNIEnv *env, const char *str)
{
	if(!str)
		return NULL;
	char *s = strdup_jni(str);
	if(!s)
		return NULL;
	jobject r = E->NewStringUTF(env, s);
	free(s);
	return r;
}

static jbyteArray jnibytearray_create(JNIEnv *env, const uint8_t *buf, size_t buf_size)
{
	jbyteArray r = E->NewByteArray(env, buf_size);
	E->SetByteArrayRegion(env, r, 0, buf_size, (const jbyte *)buf);
	return r;
}

static jobject get_kotlin_global_object(JNIEnv *env, const char *id)
{
	size_t idlen = strlen(id);
	char *sig = malloc(idlen + 3);
	if(!sig)
		return NULL;
	sig[0] = 'L';
	memcpy(sig + 1, id, idlen);
	sig[1 + idlen] = ';';
	sig[1 + idlen + 1] = '\0';
	jclass cls = E->FindClass(env, id);
	jfieldID field_id = E->GetStaticFieldID(env, cls, "INSTANCE", sig);
	jobject r = E->GetStaticObjectField(env, cls, field_id);
	free(sig);
	return r;
}

static ChiakiLog global_log;
JavaVM *global_vm;

JNIEXPORT jint JNI_OnLoad(JavaVM *vm, void *reserved)
{
	global_vm = vm;

	android_chiaki_file_log_init(&global_log, CHIAKI_LOG_ALL & ~CHIAKI_LOG_VERBOSE, NULL);
	CHIAKI_LOGI(&global_log, "Loading Chiaki Library");
	ChiakiErrorCode err = chiaki_lib_init();
	CHIAKI_LOGI(&global_log, "Chiaki Library Init Result: %s\n", chiaki_error_string(err));
	return JNI_VERSION;
}

JNIEnv *attach_thread_jni()
{
	JNIEnv *env;
	int r = (*global_vm)->GetEnv(global_vm, (void **)&env, JNI_VERSION);
	if(r == JNI_OK)
		return env;

	if((*global_vm)->AttachCurrentThread(global_vm, &env, NULL) == 0)
		return env;

	CHIAKI_LOGE(&global_log, "Failed to get JNIEnv from JavaVM or attach");
	return NULL;
}

JNIEXPORT jstring JNICALL JNI_FCN(errorCodeToString)(JNIEnv *env, jobject obj, jint value)
{
	return E->NewStringUTF(env, chiaki_error_string((ChiakiErrorCode)value));
}

JNIEXPORT jstring JNICALL JNI_FCN(quitReasonToString)(JNIEnv *env, jobject obj, jint value)
{
	return E->NewStringUTF(env, chiaki_quit_reason_string((ChiakiQuitReason)value));
}

JNIEXPORT jboolean JNICALL JNI_FCN(quitReasonIsError)(JNIEnv *env, jobject obj, jint value)
{
	return chiaki_quit_reason_is_error(value);
}

JNIEXPORT jobject JNICALL JNI_FCN(videoProfilePreset)(JNIEnv *env, jobject obj, jint resolution_preset, jint fps_preset, jobject codec)
{
	ChiakiConnectVideoProfile profile = { 0 };
	chiaki_connect_video_profile_preset(&profile, (ChiakiVideoResolutionPreset)resolution_preset, (ChiakiVideoFPSPreset)fps_preset);
	jclass profile_class = E->FindClass(env, BASE_PACKAGE"/ConnectVideoProfile");
	jmethodID profile_ctor = E->GetMethodID(env, profile_class, "<init>", "(IIIIL"BASE_PACKAGE"/Codec;)V");
	return E->NewObject(env, profile_class, profile_ctor, profile.width, profile.height, profile.max_fps, profile.bitrate, codec);
}

// PSRelay: the PS5's PSN device ID, from hex.
static size_t psrelay_hex_to_bytes(const char *hex, uint8_t *out, size_t max)
{
	size_t n = 0;
	for(; hex[0] && hex[1] && n < max; hex += 2)
	{
		unsigned v;
		if(sscanf(hex, "%2x", &v) != 1)
			return 0;
		out[n++] = (uint8_t)v;
	}
	return n;
}

typedef struct android_chiaki_session_t
{
	ChiakiSession session;
	ChiakiLog *log;
	// PSRelay: connecting through PSN (as the Windows engine does)
	ChiakiHolepunchSession holepunch;
	uint8_t psn_duid[32];
	size_t psn_duid_len;
	bool ps5;
	ChiakiThread psn_thread;
	bool psn_thread_started;
	volatile bool session_started;
	volatile bool stopping;
	jobject java_session;
	jclass java_session_class;
	jmethodID java_session_event_connected_meth;
	jmethodID java_session_event_cant_display_meth;
	jmethodID java_session_event_login_pin_request_meth;
	jmethodID java_session_event_quit_meth;
	jmethodID java_session_event_rumble_meth;
	jfieldID java_controller_state_buttons;
	jfieldID java_controller_state_l2_state;
	jfieldID java_controller_state_r2_state;
	jfieldID java_controller_state_left_x;
	jfieldID java_controller_state_left_y;
	jfieldID java_controller_state_right_x;
	jfieldID java_controller_state_right_y;
	jfieldID java_controller_state_touches;
	jfieldID java_controller_state_gyro_x;
	jfieldID java_controller_state_gyro_y;
	jfieldID java_controller_state_gyro_z;
	jfieldID java_controller_state_accel_x;
	jfieldID java_controller_state_accel_y;
	jfieldID java_controller_state_accel_z;
	jfieldID java_controller_state_orient_x;
	jfieldID java_controller_state_orient_y;
	jfieldID java_controller_state_orient_z;
	jfieldID java_controller_state_orient_w;
	jfieldID java_controller_touch_x;
	jfieldID java_controller_touch_y;
	jfieldID java_controller_touch_id;

	AndroidChiakiVideoDecoder video_decoder;
	AndroidChiakiAudioDecoder audio_decoder;
	void *audio_output;
} AndroidChiakiSession;

// PSRelay v2.30: whether the PS5 lets Remote Play show what's on its screen (no
// for cloud games and some video apps). Nobody listened, which crashed the app.
static void psrelay_cant_display_cb(void *user, bool cant)
{
	AndroidChiakiSession *session = user;
	session->video_decoder.blocked = cant;
	JNIEnv *env = attach_thread_jni();
	if(!env)
		return;
	CHIAKI_LOGI(session->log, "PSRelay: the PS5 %s", cant ? "won't let Remote Play show its screen" : "can be shown again");
	E->CallVoidMethod(env, session->java_session, session->java_session_event_cant_display_meth, (jboolean)cant);
	(*global_vm)->DetachCurrentThread(global_vm);
}

static void android_chiaki_event_cb(ChiakiEvent *event, void *user)
{
	AndroidChiakiSession *session = user;

	JNIEnv *env = attach_thread_jni();
	if(!env)
		return;

	switch(event->type)
	{
		case CHIAKI_EVENT_CONNECTED:
			E->CallVoidMethod(env, session->java_session,
							  session->java_session_event_connected_meth);
			break;
		case CHIAKI_EVENT_LOGIN_PIN_REQUEST:
			E->CallVoidMethod(env, session->java_session,
							  session->java_session_event_login_pin_request_meth,
							  (jboolean)event->login_pin_request.pin_incorrect);
			break;
		case CHIAKI_EVENT_QUIT:
		{
			// v1.93, as the Windows engine's END line: who ended it and how
			// the link looked then (9 Dec: a PS5 put in rest mode was read as
			// a one-way blackout). ps5 = it closed the stream; link = it did
			// after nothing sent from here got through; engine = the picture
			// watch; app = this app stopped it (StreamActivity logs why).
			{
				const char *rs = event->quit.reason_str ? event->quit.reason_str : "";
				ChiakiQuitReason qr = event->quit.reason;
				const char *who = qr == CHIAKI_QUIT_REASON_STOPPED ? "app"
					: qr == CHIAKI_QUIT_REASON_SESSION_REQUEST_UNKNOWN ? "engine"
					: (qr == CHIAKI_QUIT_REASON_STREAM_CONNECTION_REMOTE_SHUTDOWN || qr == CHIAKI_QUIT_REASON_STREAM_CONNECTION_REMOTE_DISCONNECTED)
						? (!strncmp(rs, "The connection to your PS5 broke", 32) ? "link" : "ps5") : "libchiaki";
				uint64_t ack = psrelay_link_last_ack_ms, mono = chiaki_time_now_monotonic_ms();
				CHIAKI_LOGI(session->log, "PSRelay END by=%s reason=%s uplink_resends=%ld uplink_last_ack_ms=%lld text=\"%s\"",
						who, chiaki_quit_reason_string(qr), (long)psrelay_link_resends_since_ack,
						ack && mono >= ack ? (long long)(mono - ack) : -1LL, rs);
			}
			char *reason_str = strdup_jni(event->quit.reason_str);
			jstring reason_str_java = reason_str ? E->NewStringUTF(env, reason_str) : NULL;
			E->CallVoidMethod(env, session->java_session,
							  session->java_session_event_quit_meth,
							  (jint)event->quit.reason,
							  reason_str_java);
			if(reason_str_java)
				E->DeleteLocalRef(env, reason_str_java);
			free(reason_str);
			break;
		}
		case CHIAKI_EVENT_RUMBLE:
			E->CallVoidMethod(env, session->java_session,
							  session->java_session_event_rumble_meth,
							  (jint)event->rumble.left,
							  (jint)event->rumble.right);
			break;
		default:
			break;
	}

	(*global_vm)->DetachCurrentThread(global_vm);
}

static void psrelay_picture_reconnect(const char *reason, void *user);

JNIEXPORT void JNICALL JNI_FCN(sessionCreate)(JNIEnv *env, jobject obj, jobject result, jobject connect_info_obj, jstring log_file_str, jboolean log_verbose, jobject java_session)
{
	AndroidChiakiSession *session = NULL;
	ChiakiLog *log = malloc(sizeof(ChiakiLog));
	const char *log_file = log_file_str ? E->GetStringUTFChars(env, log_file_str, NULL) : NULL;
	android_chiaki_file_log_init(log, log_verbose ? CHIAKI_LOG_ALL : (CHIAKI_LOG_ALL & ~CHIAKI_LOG_VERBOSE), log_file);
	if(log_file)
		E->ReleaseStringUTFChars(env, log_file_str, log_file);

	ChiakiErrorCode err = CHIAKI_ERR_SUCCESS;
	char *host_str = NULL;

	jclass result_class = E->GetObjectClass(env, result);

	jclass connect_info_class = E->GetObjectClass(env, connect_info_obj);
	jboolean ps5 = E->GetBooleanField(env, connect_info_obj, E->GetFieldID(env, connect_info_class, "ps5", "Z"));
	jstring host_string = E->GetObjectField(env, connect_info_obj, E->GetFieldID(env, connect_info_class, "host", "Ljava/lang/String;"));
	jbyteArray regist_key_array = E->GetObjectField(env, connect_info_obj, E->GetFieldID(env, connect_info_class, "registKey", "[B"));
	jbyteArray morning_array = E->GetObjectField(env, connect_info_obj, E->GetFieldID(env, connect_info_class, "morning", "[B"));
	// PSRelay: through PSN (null at home)
	jstring psn_token_string = E->GetObjectField(env, connect_info_obj, E->GetFieldID(env, connect_info_class, "psnToken", "Ljava/lang/String;"));
	jstring psn_duid_string = E->GetObjectField(env, connect_info_obj, E->GetFieldID(env, connect_info_class, "psnDuid", "Ljava/lang/String;"));
	jbyteArray psn_account_array = E->GetObjectField(env, connect_info_obj, E->GetFieldID(env, connect_info_class, "psnAccountId", "[B"));
	jobject connect_video_profile_obj = E->GetObjectField(env, connect_info_obj, E->GetFieldID(env, connect_info_class, "videoProfile", "L"BASE_PACKAGE"/ConnectVideoProfile;"));
	jclass connect_video_profile_class = E->GetObjectClass(env, connect_video_profile_obj);

	ChiakiConnectInfo connect_info = { 0 };
	connect_info.ps5 = ps5;

	const char *str_borrow = E->GetStringUTFChars(env, host_string, NULL);
	connect_info.host = host_str = strdup(str_borrow);
	E->ReleaseStringUTFChars(env, host_string, str_borrow);
	if(!connect_info.host)
	{
		err = CHIAKI_ERR_MEMORY;
		goto beach;
	}

	if(E->GetArrayLength(env, regist_key_array) != sizeof(connect_info.regist_key))
	{
		CHIAKI_LOGE(log, "Regist Key passed from Java has invalid length");
		err = CHIAKI_ERR_INVALID_DATA;
		goto beach;
	}
	jbyte *bytes = E->GetByteArrayElements(env, regist_key_array, NULL);
	memcpy(connect_info.regist_key, bytes, sizeof(connect_info.regist_key));
	E->ReleaseByteArrayElements(env, regist_key_array, bytes, JNI_ABORT);

	if(E->GetArrayLength(env, morning_array) != sizeof(connect_info.morning))
	{
		CHIAKI_LOGE(log, "Morning passed from Java has invalid length");
		err = CHIAKI_ERR_INVALID_DATA;
		goto beach;
	}
	bytes = E->GetByteArrayElements(env, morning_array, NULL);
	memcpy(connect_info.morning, bytes, sizeof(connect_info.morning));
	E->ReleaseByteArrayElements(env, morning_array, bytes, JNI_ABORT);

	connect_info.video_profile.width = (unsigned int)E->GetIntField(env, connect_video_profile_obj, E->GetFieldID(env, connect_video_profile_class, "width", "I"));
	connect_info.video_profile.height = (unsigned int)E->GetIntField(env, connect_video_profile_obj, E->GetFieldID(env, connect_video_profile_class, "height", "I"));
	connect_info.video_profile.max_fps = (unsigned int)E->GetIntField(env, connect_video_profile_obj, E->GetFieldID(env, connect_video_profile_class, "maxFPS", "I"));
	connect_info.video_profile.bitrate = (unsigned int)E->GetIntField(env, connect_video_profile_obj, E->GetFieldID(env, connect_video_profile_class, "bitrate", "I"));

	jobject codec_obj = E->GetObjectField(env, connect_video_profile_obj, E->GetFieldID(env, connect_video_profile_class, "codec", "L"BASE_PACKAGE"/Codec;"));
	jclass codec_class = E->GetObjectClass(env, codec_obj);
	jint target_value = E->GetIntField(env, codec_obj, E->GetFieldID(env, codec_class, "value", "I"));
	connect_info.video_profile.codec = (ChiakiCodec)target_value;

	connect_info.video_profile_auto_downgrade = true;
	// PSRelay v1.80: as the Windows engine sets them (engine/psrelay_engine.c).
	// Before, packet_loss_max was left at 0, and libchiaki's congestion control
	// clamps the loss it reports to the PS5 to that: the TV never told the PS5
	// about any loss, so the PS5 never backed off under congestion, and the
	// loss-report filter and the auto refresh's "network clean" check saw none.
	// Settings → Recovery: Strong reports more (sessionSetRecovery).
	connect_info.packet_loss_max = 0.05;
	connect_info.enable_idr_on_fec_failure = false;

	session = CHIAKI_NEW(AndroidChiakiSession);
	if(!session)
	{
		err = CHIAKI_ERR_MEMORY;
		goto beach;
	}
	memset(session, 0, sizeof(AndroidChiakiSession));
	session->log = log;
	session->ps5 = connect_info.ps5;
	if(psn_token_string && psn_duid_string && psn_account_array)
	{
		// PSRelay: the console pairs with this device again over the PSN
		// tunnel, using the PSN account (libchiaki session.c): no keys needed.
		const char *token = E->GetStringUTFChars(env, psn_token_string, NULL);
		session->holepunch = chiaki_holepunch_session_init(token, log);
		E->ReleaseStringUTFChars(env, psn_token_string, token);
		const char *duid = E->GetStringUTFChars(env, psn_duid_string, NULL);
		session->psn_duid_len = psrelay_hex_to_bytes(duid, session->psn_duid, sizeof(session->psn_duid));
		E->ReleaseStringUTFChars(env, psn_duid_string, duid);
		if(!session->holepunch || !session->psn_duid_len || E->GetArrayLength(env, psn_account_array) != CHIAKI_PSN_ACCOUNT_ID_SIZE)
		{
			CHIAKI_LOGE(log, "PSRelay: couldn't start a PSN connection");
			if(session->holepunch)
				chiaki_holepunch_session_fini(session->holepunch);
			free(session);
			session = NULL;
			err = CHIAKI_ERR_INVALID_DATA;
			goto beach;
		}
		E->GetByteArrayRegion(env, psn_account_array, 0, CHIAKI_PSN_ACCOUNT_ID_SIZE, (jbyte *)connect_info.psn_account_id);
		connect_info.holepunch_session = session->holepunch;
		CHIAKI_LOGI(log, "PSRelay: connecting through PSN");
	}
	err = android_chiaki_video_decoder_init(&session->video_decoder, log, connect_info.video_profile.width, connect_info.video_profile.height, connect_info.video_profile.max_fps,
			connect_info.ps5 ? connect_info.video_profile.codec : CHIAKI_CODEC_H264);
	if(err != CHIAKI_ERR_SUCCESS)
	{
		if(session->holepunch)
			chiaki_holepunch_session_fini(session->holepunch); // PSRelay
		free(session);
		session = NULL;
		goto beach;
	}

	err = android_chiaki_audio_decoder_init(&session->audio_decoder, log);
	if(err != CHIAKI_ERR_SUCCESS)
	{
		android_chiaki_video_decoder_fini(&session->video_decoder);
		if(session->holepunch)
			chiaki_holepunch_session_fini(session->holepunch); // PSRelay
		free(session);
		session = NULL;
		goto beach;
	}

	session->audio_output = android_chiaki_audio_output_new(log);

	android_chiaki_audio_decoder_set_cb(&session->audio_decoder, android_chiaki_audio_output_settings, android_chiaki_audio_output_frame, session->audio_output);

	err = chiaki_session_init(&session->session, &connect_info, log);
	if(err != CHIAKI_ERR_SUCCESS)
	{
		CHIAKI_LOGE(log, "JNI ChiakiSession failed to init");
		android_chiaki_video_decoder_fini(&session->video_decoder);
		android_chiaki_audio_decoder_fini(&session->audio_decoder);
		android_chiaki_audio_output_free(session->audio_output);
		if(session->holepunch)
			chiaki_holepunch_session_fini(session->holepunch); // PSRelay
		free(session);
		session = NULL;
		goto beach;
	}

	session->java_session = E->NewGlobalRef(env, java_session);
	session->java_session_class = E->NewGlobalRef(env, E->GetObjectClass(env, session->java_session));
	session->java_session_event_connected_meth = E->GetMethodID(env, session->java_session_class, "eventConnected", "()V");
	session->java_session_event_cant_display_meth = E->GetMethodID(env, session->java_session_class, "eventCantDisplay", "(Z)V");
	session->java_session_event_login_pin_request_meth = E->GetMethodID(env, session->java_session_class, "eventLoginPinRequest", "(Z)V");
	session->java_session_event_quit_meth = E->GetMethodID(env, session->java_session_class, "eventQuit", "(ILjava/lang/String;)V");
	session->java_session_event_rumble_meth = E->GetMethodID(env, session->java_session_class, "eventRumble", "(II)V");

	jclass controller_state_class = E->FindClass(env, BASE_PACKAGE"/ControllerState");
	session->java_controller_state_buttons = E->GetFieldID(env, controller_state_class, "buttons", "I");
	session->java_controller_state_l2_state = E->GetFieldID(env, controller_state_class, "l2State", "B");
	session->java_controller_state_r2_state = E->GetFieldID(env, controller_state_class, "r2State", "B");
	session->java_controller_state_left_x = E->GetFieldID(env, controller_state_class, "leftX", "S");
	session->java_controller_state_left_y = E->GetFieldID(env, controller_state_class, "leftY", "S");
	session->java_controller_state_right_x = E->GetFieldID(env, controller_state_class, "rightX", "S");
	session->java_controller_state_right_y = E->GetFieldID(env, controller_state_class, "rightY", "S");
	session->java_controller_state_touches = E->GetFieldID(env, controller_state_class, "touches", "[L"BASE_PACKAGE"/ControllerTouch;");
	session->java_controller_state_gyro_x = E->GetFieldID(env, controller_state_class, "gyroX", "F");
	session->java_controller_state_gyro_y = E->GetFieldID(env, controller_state_class, "gyroY", "F");
	session->java_controller_state_gyro_z = E->GetFieldID(env, controller_state_class, "gyroZ", "F");
	session->java_controller_state_accel_x = E->GetFieldID(env, controller_state_class, "accelX", "F");
	session->java_controller_state_accel_y = E->GetFieldID(env, controller_state_class, "accelY", "F");
	session->java_controller_state_accel_z = E->GetFieldID(env, controller_state_class, "accelZ", "F");
	session->java_controller_state_orient_x = E->GetFieldID(env, controller_state_class, "orientX", "F");
	session->java_controller_state_orient_y = E->GetFieldID(env, controller_state_class, "orientY", "F");
	session->java_controller_state_orient_z = E->GetFieldID(env, controller_state_class, "orientZ", "F");
	session->java_controller_state_orient_w = E->GetFieldID(env, controller_state_class, "orientW", "F");

	jclass controller_touch_class = E->FindClass(env, BASE_PACKAGE"/ControllerTouch");
	session->java_controller_touch_x = E->GetFieldID(env, controller_touch_class, "x", "S");
	session->java_controller_touch_y = E->GetFieldID(env, controller_touch_class, "y", "S");
	session->java_controller_touch_id = E->GetFieldID(env, controller_touch_class, "id", "B");

	chiaki_session_set_event_cb(&session->session, android_chiaki_event_cb, session);
	ChiakiCtrlDisplaySink display_sink = { .user = session, .cantdisplay_cb = psrelay_cant_display_cb };
	chiaki_session_ctrl_set_display_sink(&session->session, &display_sink);
	chiaki_session_set_video_sample_cb(&session->session, android_chiaki_video_decoder_video_sample, &session->video_decoder);
	session->video_decoder.session = &session->session; // PSRelay: keyframe requests, live round trip
	session->video_decoder.reconnect_cb = psrelay_picture_reconnect; // v1.80: freeze/silence reconnect
	session->video_decoder.reconnect_user = session;

	ChiakiAudioSink audio_sink;
	android_chiaki_audio_decoder_get_sink(&session->audio_decoder, &audio_sink);
	chiaki_session_set_audio_sink(&session->session, &audio_sink);

beach:
	if(!session && log)
	{
		android_chiaki_file_log_fini(log);
		free(log);
	}

	free(host_str);
	E->SetIntField(env, result, E->GetFieldID(env, result_class, "errorCode", "I"), (jint)err);
	E->SetLongField(env, result, E->GetFieldID(env, result_class, "ptr", "J"), (jlong)session);
}

JNIEXPORT void JNICALL JNI_FCN(sessionFree)(JNIEnv *env, jobject obj, jlong ptr)
{
	AndroidChiakiSession *session = (AndroidChiakiSession *)ptr;
	if(!session)
		return;
	CHIAKI_LOGI(session->log, "Shutting down JNI Session");
	// PSRelay: the decoder's output thread asks the session for keyframes; stop
	// it before the session goes away.
	session->stopping = true; // v1.80: no freeze reconnect from the decoder while it stops
	android_chiaki_video_decoder_set_surface(&session->video_decoder, env, NULL);
	session->video_decoder.session = NULL;
	chiaki_session_fini(&session->session);
	android_chiaki_video_decoder_fini(&session->video_decoder);
	android_chiaki_audio_decoder_fini(&session->audio_decoder);
	android_chiaki_audio_output_free(session->audio_output);
	E->DeleteGlobalRef(env, session->java_session);
	E->DeleteGlobalRef(env, session->java_session_class);
	CHIAKI_LOGI(session->log, "JNI Session has quit");
	android_chiaki_file_log_fini(session->log);
	free(session->log);
	free(session);
}

// PSRelay v1.66/v1.67: can libcurl reach Sony over HTTPS with the CA
// certificates it has (CaBundle)? Without them every PSN request failed in
// v1.65. v1.67 checks the hosts libchiaki's PSN connection really talks to
// (holepunch.c), says exactly why one fails (OpenSSL's reason and the
// certificate it was shown), and if a server leaves out its intermediate
// certificate, repairs the chain the way chiaki-ng does for its websocket
// (fetching the issuer from the certificate's own AIA link and verifying it
// up to a trusted root) and adds it to the bundle for every later connection.
// Called on the home screen's worker at start; CI's start-up test needs "ok".
static const char *const psrelay_psn_hosts[] = {
	"web.np.playstation.com",
	"mobile-pushcl.np.communication.playstation.net",
	"asm.np.community.playstation.net",
};

// PSRelay v1.78: the CA file curl is given (CaBundle.kt's real path, through
// PSRELAY_CA_FILE and aia.h's curl_easy_init), and whether curl can read it.
// Named in the TLS check and in a PSN failure that is about certificates.
static bool psrelay_ca_status(char *out, size_t out_size)
{
	const char *ca = getenv("PSRELAY_CA_FILE");
	if(!ca || !ca[0])
	{
		snprintf(out, out_size, "no CA file set (CaBundle didn't run or failed)");
		return false;
	}
	FILE *f = fopen(ca, "rb");
	if(!f)
	{
		snprintf(out, out_size, "CA file %s can't be opened: %s", ca, strerror(errno));
		return false;
	}
	fseek(f, 0, SEEK_END);
	long size = ftell(f);
	fclose(f);
	snprintf(out, out_size, "CA file %s, %ld bytes", ca, size);
	return size > 0;
}

static CURLcode psrelay_tls_try(const char *host, CURL **curl_out, long *code, char *detail, size_t detail_size)
{
	char url[256];
	snprintf(url, sizeof(url), "https://%s/", host);
	CURL *curl = curl_easy_init();
	*curl_out = curl;
	if(!curl)
		return CURLE_FAILED_INIT;
	char errbuf[CURL_ERROR_SIZE];
	errbuf[0] = '\0';
	curl_easy_setopt(curl, CURLOPT_URL, url);
	curl_easy_setopt(curl, CURLOPT_NOBODY, 1L);
	curl_easy_setopt(curl, CURLOPT_TIMEOUT, 15L);
	curl_easy_setopt(curl, CURLOPT_ERRORBUFFER, errbuf);
	curl_easy_setopt(curl, CURLOPT_CERTINFO, 1L);
	curl_easy_setopt(curl, CURLOPT_FORBID_REUSE, 1L);
	curl_easy_setopt(curl, CURLOPT_SSL_VERIFYPEER, 1L);
	curl_easy_setopt(curl, CURLOPT_SSL_VERIFYHOST, 2L);
	CURLcode res = curl_easy_perform(curl);
	*code = 0;
	curl_easy_getinfo(curl, CURLINFO_RESPONSE_CODE, code);
	long verify = 0;
	curl_easy_getinfo(curl, CURLINFO_SSL_VERIFYRESULT, &verify);
	if(res != CURLE_OK)
		snprintf(detail, detail_size, "%s (curl %d, verify %ld): %s", curl_easy_strerror(res), (int)res, verify, errbuf);
	curl_easy_setopt(curl, CURLOPT_ERRORBUFFER, NULL);
	return res;
}

static bool psrelay_cert_failure(CURLcode res)
{
	return res == CURLE_PEER_FAILED_VERIFICATION || res == CURLE_SSL_CACERT || res == CURLE_SSL_CERTPROBLEM;
}

// The chain repair: the issuer certificates of host's certificate, verified to
// a root in curl's bundle, appended to that bundle. True if anything was added.
static bool psrelay_repair_chain(const char *host, CURL *failed)
{
	// v1.78: the file every curl handle reads (aia.h). CURLINFO_CAINFO is only
	// curl's built-in default, and there is none any more.
	const char *bundle = getenv("PSRELAY_CA_FILE");
	if(!bundle || !bundle[0])
	{
		CHIAKI_LOGE(&global_log, "PSRelay TLS: curl has no CA bundle path, can't repair %s", host);
		return false;
	}
	ChiakiAiaControl control = { 0 };
	control.connection = failed;
	control.deadline_ms = chiaki_time_now_monotonic_ms() + 20000;
	uint8_t *leaf = NULL;
	size_t leaf_len = 0;
	if(!chiaki_aia_peek_leaf(host, &leaf, &leaf_len, &global_log, &control))
		return false;
	char *desc = chiaki_aia_cert_describe(leaf, leaf_len);
	CHIAKI_LOGI(&global_log, "PSRelay TLS: %s shows %s", host, desc ? desc : "(a certificate)");
	free(desc);
	char *pem = NULL;
	size_t pem_len = 0;
	ChiakiErrorCode err = chiaki_aia_recover(leaf, leaf_len, &pem, &pem_len, &global_log, &control);
	free(leaf);
	bool added = false;
	if(err == CHIAKI_ERR_SUCCESS && pem && pem_len)
	{
		FILE *f = fopen(bundle, "ab");
		if(f)
		{
			added = fwrite("\n", 1, 1, f) == 1 && fwrite(pem, 1, pem_len, f) == pem_len;
			fclose(f);
		}
		CHIAKI_LOGI(&global_log, "PSRelay TLS: repaired the certificate chain of %s (%zu bytes)%s", host, pem_len, added ? "" : ", but couldn't save it");
	}
	else
		CHIAKI_LOGE(&global_log, "PSRelay TLS: couldn't repair the certificate chain of %s: %s", host, chiaki_error_string(err));
	free(pem);
	return added;
}

JNIEXPORT jstring JNICALL JNI_FCN(psrelayTlsCheck)(JNIEnv *env, jobject obj)
{
	char out[1024];
	size_t len = 0;
	bool all_ok = true;
	out[0] = '\0';
	char ca_note[400] = "";
	for(size_t i = 0; i < sizeof(psrelay_psn_hosts) / sizeof(psrelay_psn_hosts[0]); i++)
	{
		const char *host = psrelay_psn_hosts[i];
		CURL *curl = NULL;
		long code = 0;
		char detail[512] = "";
		CURLcode res = psrelay_tls_try(host, &curl, &code, detail, sizeof(detail));
		if(i == 0)
		{
			// v1.78: curl must read the file CaBundle wrote, through aia.h's
			// curl_easy_init, not a built-in path (CI's start-up test fails if
			// it doesn't). curl can't say which file a handle reads, so one
			// handle is made while PSRELAY_CA_FILE names a file that doesn't
			// exist: only a handle that really reads it fails with curl 77.
			char status[300];
			bool ca_ok = psrelay_ca_status(status, sizeof(status));
			CURLcode probe = CURLE_OK;
			if(ca_ok)
			{
				const char *ca = getenv("PSRELAY_CA_FILE");
				char real[512], missing[560];
				snprintf(real, sizeof(real), "%s", ca);
				snprintf(missing, sizeof(missing), "%s.missing", real);
				setenv("PSRELAY_CA_FILE", missing, 1);
				CURL *p = curl_easy_init();
				setenv("PSRELAY_CA_FILE", real, 1);
				if(p)
				{
					char purl[256];
					snprintf(purl, sizeof(purl), "https://%s/", host);
					curl_easy_setopt(p, CURLOPT_URL, purl);
					curl_easy_setopt(p, CURLOPT_NOBODY, 1L);
					curl_easy_setopt(p, CURLOPT_TIMEOUT, 15L);
					probe = curl_easy_perform(p);
					curl_easy_cleanup(p);
				}
			}
			// v1.79: chiaki-ng's chain repair (Sony's websocket leaves out its
			// intermediate) builds its trust store from the CA file it's told
			// curl reads. In v1.78 that was none, and the websocket never opened.
			const char *repair_ca = NULL;
			void *repair_store = NULL;
			if(curl && psrelay_curl_cainfo(curl, &repair_ca) == CURLE_OK && repair_ca)
				repair_store = chiaki_aia_trust_store(curl);
			bool repair_ok = repair_store != NULL;
			if(repair_store)
				chiaki_aia_trust_store_free(repair_store);
			if(ca_ok && !repair_ok)
			{
				all_ok = false;
				snprintf(ca_note, sizeof(ca_note), "chain repair has no trust store (CA file %s); ", repair_ca ? repair_ca : "(none)");
			}
			else if(!ca_ok || probe != CURLE_SSL_CACERT_BADFILE)
			{
				all_ok = false;
				snprintf(ca_note, sizeof(ca_note), "curl doesn't read the CA file it's given (%s, probe curl %d); ", status, (int)probe);
			}
			else
				snprintf(ca_note, sizeof(ca_note), "%s, read by curl; ", status);
		}
		bool repaired = false;
		if(psrelay_cert_failure(res) && curl)
		{
			CHIAKI_LOGW(&global_log, "PSRelay TLS: %s: %s", host, detail);
			repaired = psrelay_repair_chain(host, curl);
			if(repaired)
			{
				curl_easy_cleanup(curl);
				res = psrelay_tls_try(host, &curl, &code, detail, sizeof(detail));
			}
		}
		if(curl)
			curl_easy_cleanup(curl);
		if(res == CURLE_OK)
			len += snprintf(out + len, sizeof(out) - len, "%s%s HTTP %ld%s", len ? ", " : "", host, code, repaired ? " (chain repaired)" : "");
		else
		{
			all_ok = false;
			len += snprintf(out + len, sizeof(out) - len, "%s%s: %s", len ? ", " : "", host, detail);
		}
		if(len >= sizeof(out))
			len = sizeof(out) - 1;
	}
	char result[1500];
	snprintf(result, sizeof(result), "%s: %s%s", all_ok ? "ok" : "fail", ca_note, out);
	return E->NewStringUTF(env, result);
}

// PSRelay: a stream that couldn't start, told to the app like any other end.
static void psrelay_quit(AndroidChiakiSession *session, const char *reason)
{
	ChiakiEvent event = { 0 };
	event.type = CHIAKI_EVENT_QUIT;
	event.quit.reason = CHIAKI_QUIT_REASON_SESSION_REQUEST_UNKNOWN;
	event.quit.reason_str = (char *)reason;
	android_chiaki_event_cb(&event, session);
}

// PSRelay v1.80: the decoder's picture watch says the picture froze, or nothing
// came from the PS5 for 20 s (the Windows engine's limits): the stream ends as a
// drop, and StreamActivity reconnects (as the Windows engine's exit code 2 does).
static void psrelay_picture_reconnect(const char *reason, void *user)
{
	AndroidChiakiSession *session = user;
	if(session->stopping)
		return;
	CHIAKI_LOGW(session->log, "PSRelay: %s: ending this session to reconnect", reason);
	psrelay_quit(session, reason);
}

// PSRelay (v1.73): router discovery (UPnP), alongside the PSN session create.
static void *psrelay_upnp_thread_func(void *user)
{
	chiaki_holepunch_upnp_discover((ChiakiHolepunchSession)user);
	return NULL;
}

// PSRelay v1.82: the PS5 gets 20 s to join the PSN session (an answering PS5
// joins within about 18 s, and a fresh session worked where waiting longer
// didn't), and the full 50 s on the try after one it didn't answer, in case
// it's waking from rest mode (Windows: core/runner.py, PSN_JOIN_WAIT_S).
#define PSRELAY_PSN_JOIN_WAIT_MS 20000
static bool psrelay_psn_full_wait_next = false;

// PSRelay: the Windows engine's PSN connect (engine/psrelay_engine.c), step by step.
static void *psrelay_psn_thread_func(void *user)
{
	AndroidChiakiSession *session = user;
	ChiakiHolepunchSession hp = session->holepunch;
	psrelay_last_error_clear();
	// The step in progress, named on screen if it fails (v1.68).
	// v1.73: router discovery (UPnP) runs while PSN creates the session, as
	// in the Windows engine (libchiaki wakes both waits: patch_psn_connect).
	const char *step = "asking PSN for your PS5";
	CHIAKI_LOGI(session->log, "PSRelay: PSN: asking PSN for the PS5, router discovery (UPnP) alongside");
	ChiakiThread upnp_thread;
	bool upnp_threaded = chiaki_thread_create(&upnp_thread, psrelay_upnp_thread_func, hp) == CHIAKI_ERR_SUCCESS;
	if(!upnp_threaded)
		psrelay_upnp_thread_func(hp);
	ChiakiErrorCode err = CHIAKI_ERR_SUCCESS;
	if(!session->stopping)
		err = chiaki_holepunch_session_create(hp);
	if(upnp_threaded)
		chiaki_thread_join(&upnp_thread, NULL);
	if(err == CHIAKI_ERR_SUCCESS && !session->stopping)
	{
		step = "preparing the connection offer";
		err = holepunch_session_create_offer(hp);
	}
	if(err == CHIAKI_ERR_SUCCESS && !session->stopping)
	{
		step = "waiting for your PS5 to answer";
		psrelay_psn_join_wait_ms = psrelay_psn_full_wait_next ? 0 : PSRELAY_PSN_JOIN_WAIT_MS;
		psrelay_psn_full_wait_next = false;
		CHIAKI_LOGI(session->log, "PSRelay: PSN: waiting for the PS5 to answer (%d s to join)", psrelay_psn_join_wait_ms ? psrelay_psn_join_wait_ms / 1000 : 50);
		err = chiaki_holepunch_session_start(hp, session->psn_duid, session->ps5 ? CHIAKI_HOLEPUNCH_CONSOLE_TYPE_PS5 : CHIAKI_HOLEPUNCH_CONSOLE_TYPE_PS4);
	}
	if(err == CHIAKI_ERR_SUCCESS && !session->stopping)
	{
		step = "opening the connection (hole punch)";
		CHIAKI_LOGI(session->log, "PSRelay: PSN: opening the connection (hole punch)");
		err = chiaki_holepunch_session_punch_hole(hp, CHIAKI_HOLEPUNCH_PORT_TYPE_CTRL);
	}
	if(session->stopping)
		return NULL;
	if(err != CHIAKI_ERR_SUCCESS)
	{
		char detail[600];
		psrelay_last_error(detail, sizeof(detail));
		if(strstr(detail, "SSL") || strstr(detail, "certificate"))
		{
			// v1.78: a certificate failure names the CA file curl was given.
			size_t dl = strlen(detail);
			char status[200];
			psrelay_ca_status(status, sizeof(status));
			if(dl < sizeof(detail) - 4)
				snprintf(detail + dl, sizeof(detail) - dl, "; %s", status);
		}
		CHIAKI_LOGE(session->log, "PSRelay: PSN connection failed while %s: %s", step, chiaki_error_string(err));
		bool join_timed_out = err == CHIAKI_ERR_HOST_DOWN && psrelay_psn_join_timed_out;
		if(err == CHIAKI_ERR_HOST_DOWN)
			psrelay_psn_full_wait_next = true; // v1.82: the next try gives the PS5 the full wait
		char msg[1200];
		snprintf(msg, sizeof(msg), "%s (%s, while %s%s%s)", join_timed_out
				? "Your PS5 didn't answer through PSN this time. Asking again with a fresh request, with more time in case it's waking from rest mode."
				: err == CHIAKI_ERR_TIMEOUT
				? "Your PS5 didn't answer through PSN in time. Check it's on or in rest mode with Remote Play enabled, then try again."
				: err == CHIAKI_ERR_HOST_DOWN ? "Your PS5 didn't answer through PSN. Check it's connected to the internet, and on or in rest mode with Stay Connected to the Internet turned on."
				: err == CHIAKI_ERR_HOST_UNREACH ? "PSN found your PS5 but couldn't open a connection to it. A router or firewall on one side is blocking it."
				: "Couldn't connect to your PS5 through PSN.",
				chiaki_error_string(err), step, detail[0] ? ": " : "", detail);
		psrelay_quit(session, msg);
		return NULL;
	}
	CHIAKI_LOGI(session->log, "PSRelay: connected through PSN, starting the stream");
	if(chiaki_session_start(&session->session) == CHIAKI_ERR_SUCCESS)
	{
		session->session_started = true;
		if(session->stopping) // ended while it was starting
			chiaki_session_stop(&session->session);
	}
	else
		psrelay_quit(session, "Couldn't start the stream.");
	return NULL;
}

JNIEXPORT jint JNICALL JNI_FCN(sessionStart)(JNIEnv *env, jobject obj, jlong ptr)
{
	AndroidChiakiSession *session = (AndroidChiakiSession *)ptr;
	CHIAKI_LOGI(session->log, "Start JNI Session");
	if(session->holepunch)
	{
		ChiakiErrorCode err = chiaki_thread_create(&session->psn_thread, psrelay_psn_thread_func, session);
		if(err == CHIAKI_ERR_SUCCESS)
			session->psn_thread_started = true;
		return err;
	}
	ChiakiErrorCode err = chiaki_session_start(&session->session);
	if(err == CHIAKI_ERR_SUCCESS)
		session->session_started = true;
	return err;
}

JNIEXPORT jint JNICALL JNI_FCN(sessionStop)(JNIEnv *env, jobject obj, jlong ptr)
{
	AndroidChiakiSession *session = (AndroidChiakiSession *)ptr;
	CHIAKI_LOGI(session->log, "Stop JNI Session");
	session->stopping = true;
	if(session->psn_thread_started && !session->session_started)
		chiaki_holepunch_main_thread_cancel(session->holepunch, true); // PSRelay: still connecting through PSN
	if(!session->session_started)
		return CHIAKI_ERR_SUCCESS;
	return chiaki_session_stop(&session->session);
}

// PSRelay v2.40: "End and rest", the PS5 goes into rest mode as this stream ends.
JNIEXPORT jint JNICALL JNI_FCN(sessionGotoBed)(JNIEnv *env, jobject obj, jlong ptr)
{
	AndroidChiakiSession *session = (AndroidChiakiSession *)ptr;
	if(!session->session_started)
		return CHIAKI_ERR_DISCONNECTED;
	return chiaki_session_goto_bed(&session->session);
}

JNIEXPORT jint JNICALL JNI_FCN(sessionJoin)(JNIEnv *env, jobject obj, jlong ptr)
{
	AndroidChiakiSession *session = (AndroidChiakiSession *)ptr;
	CHIAKI_LOGI(session->log, "Join JNI Session");
	if(session->psn_thread_started)
	{
		chiaki_thread_join(&session->psn_thread, NULL); // PSRelay
		session->psn_thread_started = false;
	}
	if(!session->session_started)
		return CHIAKI_ERR_SUCCESS;
	return chiaki_session_join(&session->session);
}

JNIEXPORT void JNICALL JNI_FCN(sessionSetSurface)(JNIEnv *env, jobject obj, jlong ptr, jobject surface)
{
	AndroidChiakiSession *session = (AndroidChiakiSession *)ptr;
	android_chiaki_video_decoder_set_surface(&session->video_decoder, env, surface);
}

// PSRelay v2.28: no sound while the app is in the background (StreamSession.leave).
JNIEXPORT void JNICALL JNI_FCN(sessionSetAudioOn)(JNIEnv *env, jobject obj, jlong ptr, jboolean on)
{
	AndroidChiakiSession *session = (AndroidChiakiSession *)ptr;
	android_chiaki_audio_output_set_on(session->audio_output, on);
}

// PSRelay v1.67: Settings → Recovery (0 off, 1 on, 2 strong), as on Windows.
JNIEXPORT void JNICALL JNI_FCN(sessionSetRecovery)(JNIEnv *env, jobject obj, jlong ptr, jint level)
{
	AndroidChiakiSession *session = (AndroidChiakiSession *)ptr;
	android_chiaki_video_decoder_set_recovery(&session->video_decoder, level);
	// v1.80: the loss the PS5 is told about is capped here, as on Windows
	// (Strong backs off sooner). Read when the stream connection starts, so
	// StreamSession sets it before start().
	session->session.stream_connection.packet_loss_max = level >= 2 ? 0.12 : 0.05;
}

// PSRelay v1.69: {unrepaired episodes, frames lost, frames shown} for auto bitrate.
JNIEXPORT jlongArray JNICALL JNI_FCN(sessionCounters)(JNIEnv *env, jobject obj, jlong ptr)
{
	AndroidChiakiSession *session = (AndroidChiakiSession *)ptr;
	int64_t c[6] = { 0, 0, 0, 0, 0, 0 };
	if(session)
		android_chiaki_video_decoder_counters(&session->video_decoder, c);
	jlongArray r = E->NewLongArray(env, 6);
	if(!r)
		return NULL;
	jlong v[6] = { (jlong)c[0], (jlong)c[1], (jlong)c[2], (jlong)c[3], (jlong)c[4], (jlong)c[5] };
	E->SetLongArrayRegion(env, r, 0, 6, v);
	return r;
}

// PSRelay v1.71: what the auto refresh watches, as the Windows engine's STATS
// line has it: {the PS5's target kbps, the video bitrate it measured (kbps),
// loss reports told to the PS5 so far, the live round trip in microseconds}.
// libchiaki keeps them (scripts/patch_libchiaki.py: CONNECTIONQUALITY, the
// loss-report filter and the send buffer's round trip).
extern volatile long psrelay_loss_reported;
JNIEXPORT jlongArray JNICALL JNI_FCN(sessionBitrate)(JNIEnv *env, jobject obj, jlong ptr)
{
	AndroidChiakiSession *session = (AndroidChiakiSession *)ptr;
	jlong v[4] = { 0, 0, 0, 0 };
	if(session && session->session_started)
	{
		ChiakiStreamConnection *sc = &session->session.stream_connection;
		uint32_t t = sc->psrelay_target_bitrate;
		v[0] = (jlong)(t > 1000000u ? t / 1000u : t);
		v[1] = (jlong)(sc->measured_bitrate * 1000.0);
		v[2] = (jlong)psrelay_loss_reported;
		uint64_t r = sc->takion.send_buffer.psrelay_rtt_us;
		v[3] = (jlong)(r ? r : session->session.rtt_us);
	}
	jlongArray r = E->NewLongArray(env, 4);
	if(!r)
		return NULL;
	E->SetLongArrayRegion(env, r, 0, 4, v);
	return r;
}

JNIEXPORT void JNICALL JNI_FCN(sessionSetControllerState)(JNIEnv *env, jobject obj, jlong ptr, jobject controller_state_java)
{
	AndroidChiakiSession *session = (AndroidChiakiSession *)ptr;
	ChiakiControllerState controller_state;
	chiaki_controller_state_set_idle(&controller_state);
	controller_state.buttons = (uint32_t)E->GetIntField(env, controller_state_java, session->java_controller_state_buttons);
	controller_state.l2_state = (uint8_t)E->GetByteField(env, controller_state_java, session->java_controller_state_l2_state);
	controller_state.r2_state = (uint8_t)E->GetByteField(env, controller_state_java, session->java_controller_state_r2_state);
	controller_state.left_x = (int16_t)E->GetShortField(env, controller_state_java, session->java_controller_state_left_x);
	controller_state.left_y = (int16_t)E->GetShortField(env, controller_state_java, session->java_controller_state_left_y);
	controller_state.right_x = (int16_t)E->GetShortField(env, controller_state_java, session->java_controller_state_right_x);
	controller_state.right_y = (int16_t)E->GetShortField(env, controller_state_java, session->java_controller_state_right_y);
	jobjectArray touch_array = E->GetObjectField(env, controller_state_java, session->java_controller_state_touches);
	size_t touch_array_len = (size_t)E->GetArrayLength(env, touch_array);
	for(size_t i = 0; i < CHIAKI_CONTROLLER_TOUCHES_MAX; i++)
	{
		if(i < touch_array_len)
		{
			jobject touch = E->GetObjectArrayElement(env, touch_array, i);
			controller_state.touches[i].x = (uint16_t)E->GetShortField(env, touch, session->java_controller_touch_x);
			controller_state.touches[i].y = (uint16_t)E->GetShortField(env, touch, session->java_controller_touch_y);
			controller_state.touches[i].id = (int8_t)E->GetByteField(env, touch, session->java_controller_touch_id);
		}
		else
		{
			controller_state.touches[i].x = 0;
			controller_state.touches[i].y = 0;
			controller_state.touches[i].id = -1;
		}
	}
	controller_state.gyro_x = E->GetFloatField(env, controller_state_java, session->java_controller_state_gyro_x);
	controller_state.gyro_y = E->GetFloatField(env, controller_state_java, session->java_controller_state_gyro_y);
	controller_state.gyro_z = E->GetFloatField(env, controller_state_java, session->java_controller_state_gyro_z);
	controller_state.accel_x = E->GetFloatField(env, controller_state_java, session->java_controller_state_accel_x);
	controller_state.accel_y = E->GetFloatField(env, controller_state_java, session->java_controller_state_accel_y);
	controller_state.accel_z = E->GetFloatField(env, controller_state_java, session->java_controller_state_accel_z);
	controller_state.orient_x = E->GetFloatField(env, controller_state_java, session->java_controller_state_orient_x);
	controller_state.orient_y = E->GetFloatField(env, controller_state_java, session->java_controller_state_orient_y);
	controller_state.orient_z = E->GetFloatField(env, controller_state_java, session->java_controller_state_orient_z);
	controller_state.orient_w = E->GetFloatField(env, controller_state_java, session->java_controller_state_orient_w);
	chiaki_session_set_controller_state(&session->session, &controller_state);
}

JNIEXPORT void JNICALL JNI_FCN(sessionSetLoginPin)(JNIEnv *env, jobject obj, jlong ptr, jstring pin_java)
{
	AndroidChiakiSession *session = (AndroidChiakiSession *)ptr;
	const char *pin = E->GetStringUTFChars(env, pin_java, NULL);
	chiaki_session_set_login_pin(&session->session, (const uint8_t *)pin, strlen(pin));
	E->ReleaseStringUTFChars(env, pin_java, pin);
}

typedef struct android_discovery_service_t
{
	ChiakiDiscoveryService service;
	jobject java_service;
	jclass java_service_class;
	jmethodID java_service_hosts_updated_meth;

	jclass host_class;
	jmethodID host_ctor;
	jobject host_state_unknown;
	jobject host_state_ready;
	jobject host_state_standby;
} AndroidDiscoveryService;

static void android_discovery_service_cb(ChiakiDiscoveryHost *hosts, size_t hosts_count, void *user)
{
	AndroidDiscoveryService *service = user;

	CHIAKI_LOGI(&global_log, "JNI Discovery Callback got %llu hosts", (unsigned long long)hosts_count);

	JNIEnv *env = attach_thread_jni();
	if(!env)
		return;

	jobjectArray r = E->NewObjectArray(env, hosts_count, service->host_class, NULL);

	for(size_t i=0; i<hosts_count; i++)
	{
		jobject state;
		ChiakiDiscoveryHost *host = hosts + i;
		switch(host->state)
		{
			case CHIAKI_DISCOVERY_HOST_STATE_STANDBY:
				state = service->host_state_standby;
				break;
			case CHIAKI_DISCOVERY_HOST_STATE_READY:
				state = service->host_state_ready;
				break;
			default:
				state = service->host_state_unknown;
				break;
		}

		jobject o = E->NewObject(env, service->host_class, service->host_ctor,
				state,
				host->host_request_port,
				jnistr_from_ascii(env, host->host_addr),
				jnistr_from_ascii(env, host->system_version),
				jnistr_from_ascii(env, host->device_discovery_protocol_version),
				jnistr_from_ascii(env, host->host_name),
				jnistr_from_ascii(env, host->host_type),
				jnistr_from_ascii(env, host->host_id),
				jnistr_from_ascii(env, host->running_app_titleid),
				jnistr_from_ascii(env, host->running_app_name));

		E->SetObjectArrayElement(env, r, i, o);
	}

	E->CallVoidMethod(env, service->java_service, service->java_service_hosts_updated_meth, r);

	(*global_vm)->DetachCurrentThread(global_vm);
}

static ChiakiErrorCode sockaddr_from_java(JNIEnv *env, jobject /*InetSocketAddress*/ sockaddr_obj, struct sockaddr **addr, size_t *addr_size)
{
	jclass sockaddr_class = E->GetObjectClass(env, sockaddr_obj);
	uint16_t port = (uint16_t)E->CallIntMethod(env, sockaddr_obj, E->GetMethodID(env, sockaddr_class, "getPort", "()I"));
	jobject addr_obj = E->CallObjectMethod(env, sockaddr_obj, E->GetMethodID(env, sockaddr_class, "getAddress", "()Ljava/net/InetAddress;"));
	jclass addr_class = E->GetObjectClass(env, addr_obj);
	jbyteArray addr_byte_array = E->CallObjectMethod(env, addr_obj, E->GetMethodID(env, addr_class, "getAddress", "()[B"));
	jsize addr_byte_array_len = E->GetArrayLength(env, addr_byte_array);

	if(addr_byte_array_len == 4)
	{
		struct sockaddr_in *inaddr = CHIAKI_NEW(struct sockaddr_in);
		if(!inaddr)
			return CHIAKI_ERR_MEMORY;
		memset(inaddr, 0, sizeof(*inaddr));
		inaddr->sin_family = AF_INET;
		jbyte *bytes = E->GetByteArrayElements(env, addr_byte_array, NULL);
		memcpy(&inaddr->sin_addr.s_addr, bytes, sizeof(inaddr->sin_addr.s_addr));
		E->ReleaseByteArrayElements(env, addr_byte_array, bytes, JNI_ABORT);
		inaddr->sin_port = htons(port);

		*addr = (struct sockaddr *)inaddr;
		*addr_size = sizeof(*inaddr);
	}
	else if(addr_byte_array_len == 0x10)
	{
		struct sockaddr_in6 *inaddr6 = CHIAKI_NEW(struct sockaddr_in6);
		if(!inaddr6)
			return CHIAKI_ERR_MEMORY;
		memset(inaddr6, 0, sizeof(*inaddr6));
		inaddr6->sin6_family = AF_INET6;
		jbyte *bytes = E->GetByteArrayElements(env, addr_byte_array, NULL);
		memcpy(&inaddr6->sin6_addr.in6_u, bytes, sizeof(inaddr6->sin6_addr.in6_u));
		E->ReleaseByteArrayElements(env, addr_byte_array, bytes, JNI_ABORT);
		inaddr6->sin6_port = htons(port);

		*addr = (struct sockaddr *)inaddr6;
		*addr_size = sizeof(*inaddr6);
	}
	else
		return CHIAKI_ERR_INVALID_DATA;

	return CHIAKI_ERR_SUCCESS;
}

JNIEXPORT void JNICALL JNI_FCN(discoveryServiceCreate)(JNIEnv *env, jobject obj, jobject result, jobject options_obj, jobject java_service)
{
	jclass result_class = E->GetObjectClass(env, result);
	ChiakiErrorCode err = CHIAKI_ERR_SUCCESS;
	ChiakiDiscoveryServiceOptions options = { 0 };

	AndroidDiscoveryService *service = CHIAKI_NEW(AndroidDiscoveryService);
	if(!service)
	{
		err = CHIAKI_ERR_MEMORY;
		goto beach;
	}

	jclass options_class = E->GetObjectClass(env, options_obj);

	options.hosts_max = (size_t)E->GetLongField(env, options_obj, E->GetFieldID(env, options_class, "hostsMax", "J"));
	options.host_drop_pings = (uint64_t)E->GetLongField(env, options_obj, E->GetFieldID(env, options_class, "hostDropPings", "J"));
	options.ping_ms = (uint64_t)E->GetLongField(env, options_obj, E->GetFieldID(env, options_class, "pingMs", "J"));
	options.cb = android_discovery_service_cb;
	options.cb_user = service;

	struct sockaddr *send_addr_tmp = NULL;
	err = sockaddr_from_java(env, E->GetObjectField(env, options_obj, E->GetFieldID(env, options_class, "sendAddr", "Ljava/net/InetSocketAddress;")), &send_addr_tmp, &options.send_addr_size);
	options.send_addr = (struct sockaddr_storage *)send_addr_tmp;
	if(err != CHIAKI_ERR_SUCCESS)
	{
		CHIAKI_LOGE(&global_log, "Failed to get sockaddr from InetSocketAddress");
		goto beach;
	}

	service->java_service = E->NewGlobalRef(env, java_service);
	service->java_service_class = E->GetObjectClass(env, service->java_service);
	service->java_service_hosts_updated_meth = E->GetMethodID(env, service->java_service_class, "hostsUpdated", "([L"BASE_PACKAGE"/DiscoveryHost;)V");

	service->host_class = E->NewGlobalRef(env, E->FindClass(env, BASE_PACKAGE"/DiscoveryHost"));
	service->host_ctor = E->GetMethodID(env, service->host_class, "<init>", "("
		"L"BASE_PACKAGE"/DiscoveryHost$State;"
		"S" // hostRequestPort: UShort
		"Ljava/lang/String;" // hostAddr: String?,
		"Ljava/lang/String;" // systemVersion: String?,
		"Ljava/lang/String;" // deviceDiscoveryProtocolVersion: String?,
		"Ljava/lang/String;" // hostName: String?,
		"Ljava/lang/String;" // hostType: String?,
		"Ljava/lang/String;" // hostId: String?,
		"Ljava/lang/String;" // runningAppTitleid: String?,
		"Ljava/lang/String;" // runningAppName: String?
		")V");

	jclass host_state_class = E->FindClass(env, BASE_PACKAGE"/DiscoveryHost$State");
	service->host_state_unknown = E->NewGlobalRef(env, E->GetStaticObjectField(env, host_state_class, E->GetStaticFieldID(env, host_state_class, "UNKNOWN", "L"BASE_PACKAGE"/DiscoveryHost$State;")));
	service->host_state_standby = E->NewGlobalRef(env, E->GetStaticObjectField(env, host_state_class, E->GetStaticFieldID(env, host_state_class, "STANDBY", "L"BASE_PACKAGE"/DiscoveryHost$State;")));
	service->host_state_ready = E->NewGlobalRef(env, E->GetStaticObjectField(env, host_state_class, E->GetStaticFieldID(env, host_state_class, "READY", "L"BASE_PACKAGE"/DiscoveryHost$State;")));


	err = chiaki_discovery_service_init(&service->service, &options, &global_log);
	if(err != CHIAKI_ERR_SUCCESS)
	{
		CHIAKI_LOGE(&global_log, "Failed to create discovery service (JNI)");
		E->DeleteGlobalRef(env, service->java_service);
		E->DeleteGlobalRef(env, service->host_state_unknown);
		E->DeleteGlobalRef(env, service->host_state_standby);
		E->DeleteGlobalRef(env, service->host_state_ready);
		E->DeleteGlobalRef(env, service->host_class);
		free(service);
		goto beach;
	}

beach:
	free(options.send_addr);
	E->SetIntField(env, result, E->GetFieldID(env, result_class, "errorCode", "I"), (jint)err);
	E->SetLongField(env, result, E->GetFieldID(env, result_class, "ptr", "J"), (jlong)service);
}

JNIEXPORT void JNICALL JNI_FCN(discoveryServiceFree)(JNIEnv *env, jobject obj, jlong ptr)
{
	AndroidDiscoveryService *service = (AndroidDiscoveryService *)ptr;
	if(!service)
		return;
	chiaki_discovery_service_fini(&service->service);
	E->DeleteGlobalRef(env, service->java_service);
	E->DeleteGlobalRef(env, service->host_state_unknown);
	E->DeleteGlobalRef(env, service->host_state_standby);
	E->DeleteGlobalRef(env, service->host_state_ready);
	E->DeleteGlobalRef(env, service->host_class);
	free(service);
}

JNIEXPORT jint JNICALL JNI_FCN(discoveryServiceWakeup)(JNIEnv *env, jobject obj, jlong ptr, jstring host_string, jlong user_credential, jboolean ps5)
{
	AndroidDiscoveryService *service = (AndroidDiscoveryService *)ptr;
	const char *host = E->GetStringUTFChars(env, host_string, NULL);
	ChiakiErrorCode r = chiaki_discovery_wakeup(&global_log, service ? &service->service.discovery : NULL, host, (uint64_t)user_credential, ps5);
	E->ReleaseStringUTFChars(env, host_string, host);
	return r;
}


typedef struct android_chiaki_regist_t
{
	AndroidChiakiJNILog log;
	ChiakiRegist regist;

	jobject java_regist;
	jmethodID java_regist_event_meth;

	jclass java_target_class;

	jobject java_regist_event_canceled;
	jobject java_regist_event_failed;
	jclass java_regist_event_success_class;
	jmethodID java_regist_event_success_ctor;

	jclass java_regist_host_class;
	jmethodID java_regist_host_ctor;
} AndroidChiakiRegist;

static jobject create_jni_target(JNIEnv *env, jclass target_class, ChiakiTarget target)
{
	jmethodID meth = E->GetStaticMethodID(env, target_class, "fromValue", "(I)L"BASE_PACKAGE"/Target;");
	return E->CallStaticObjectMethod(env, target_class, meth, (jint)target);
}

static void android_chiaki_regist_cb(ChiakiRegistEvent *event, void *user)
{
	AndroidChiakiRegist *regist = user;

	JNIEnv *env = attach_thread_jni();
	if(!env)
		return;

	jobject java_event = NULL;
	switch(event->type)
	{
		case CHIAKI_REGIST_EVENT_TYPE_FINISHED_CANCELED:
			java_event = regist->java_regist_event_canceled;
			break;
		case CHIAKI_REGIST_EVENT_TYPE_FINISHED_FAILED:
			java_event = regist->java_regist_event_failed;
			break;
		case CHIAKI_REGIST_EVENT_TYPE_FINISHED_SUCCESS:
		{
			ChiakiRegisteredHost *host = event->registered_host;
			jobject java_host = E->NewObject(env, regist->java_regist_host_class, regist->java_regist_host_ctor,
					create_jni_target(env, regist->java_target_class, host->target),
					jnistr_from_ascii(env, host->ap_ssid),
					jnistr_from_ascii(env, host->ap_bssid),
					jnistr_from_ascii(env, host->ap_key),
					jnistr_from_ascii(env, host->ap_name),
					jnibytearray_create(env, host->server_mac, sizeof(host->server_mac)),
					jnistr_from_ascii(env, host->server_nickname),
					jnibytearray_create(env, (const uint8_t *)host->rp_regist_key, sizeof(host->rp_regist_key)),
					(jint)host->rp_key_type,
					jnibytearray_create(env, host->rp_key, sizeof(host->rp_key)));
			java_event = E->NewObject(env, regist->java_regist_event_success_class, regist->java_regist_event_success_ctor, java_host);
			break;
		}
	}

	if(java_event)
		E->CallVoidMethod(env, regist->java_regist, regist->java_regist_event_meth, java_event);

	(*global_vm)->DetachCurrentThread(global_vm);
}

static void android_chiaki_regist_fini_partial(JNIEnv *env, AndroidChiakiRegist *regist)
{
	android_chiaki_jni_log_fini(&regist->log, env);
	E->DeleteGlobalRef(env, regist->java_regist);
	E->DeleteGlobalRef(env, regist->java_target_class);
	E->DeleteGlobalRef(env, regist->java_regist_event_canceled);
	E->DeleteGlobalRef(env, regist->java_regist_event_failed);
	E->DeleteGlobalRef(env, regist->java_regist_event_success_class);
	E->DeleteGlobalRef(env, regist->java_regist_host_class);
}

JNIEXPORT void JNICALL JNI_FCN(registStart)(JNIEnv *env, jobject obj, jobject result, jobject regist_info_obj, jobject log_obj, jobject java_regist)
{
	jclass result_class = E->GetObjectClass(env, result);
	ChiakiErrorCode err = CHIAKI_ERR_SUCCESS;
	AndroidChiakiRegist *regist = CHIAKI_NEW(AndroidChiakiRegist);
	if(!regist)
	{
		err = CHIAKI_ERR_MEMORY;
		goto beach;
	}

	android_chiaki_jni_log_init(&regist->log, env, log_obj);

	regist->java_regist = E->NewGlobalRef(env, java_regist);
	regist->java_regist_event_meth = E->GetMethodID(env, E->GetObjectClass(env, regist->java_regist), "event", "(L"BASE_PACKAGE"/RegistEvent;)V");

	regist->java_target_class = E->NewGlobalRef(env, E->FindClass(env, BASE_PACKAGE"/Target"));

	regist->java_regist_event_canceled = E->NewGlobalRef(env, get_kotlin_global_object(env, BASE_PACKAGE"/RegistEventCanceled"));
	regist->java_regist_event_failed = E->NewGlobalRef(env, get_kotlin_global_object(env, BASE_PACKAGE"/RegistEventFailed"));
	regist->java_regist_event_success_class = E->NewGlobalRef(env, E->FindClass(env, BASE_PACKAGE"/RegistEventSuccess"));
	regist->java_regist_event_success_ctor = E->GetMethodID(env, regist->java_regist_event_success_class, "<init>", "(L"BASE_PACKAGE"/RegistHost;)V");

	regist->java_regist_host_class = E->NewGlobalRef(env, E->FindClass(env, BASE_PACKAGE"/RegistHost"));
	regist->java_regist_host_ctor = E->GetMethodID(env, regist->java_regist_host_class, "<init>", "("
			  "L"BASE_PACKAGE"/Target;" // target: Target
			  "Ljava/lang/String;" // apSsid: String
			  "Ljava/lang/String;" // apBssid: String
			  "Ljava/lang/String;" // apKey: String
			  "Ljava/lang/String;" // apName: String
			  "[B" // serverMac: ByteArray
			  "Ljava/lang/String;" // serverNickname: String
			  "[B" // rpRegistKey: ByteArray
			  "I" // rpKeyType: UInt
			  "[B" // rpKey: ByteArray
			  ")V");

	jclass regist_info_class = E->GetObjectClass(env, regist_info_obj);

	jobject target_obj = E->GetObjectField(env, regist_info_obj, E->GetFieldID(env, regist_info_class, "target", "L"BASE_PACKAGE"/Target;"));
	jclass target_class = E->GetObjectClass(env, target_obj);
	jint target_value = E->GetIntField(env, target_obj, E->GetFieldID(env, target_class, "value", "I"));

	jstring host_string = E->GetObjectField(env, regist_info_obj, E->GetFieldID(env, regist_info_class, "host", "Ljava/lang/String;"));
	jboolean broadcast = E->GetBooleanField(env, regist_info_obj, E->GetFieldID(env, regist_info_class, "broadcast", "Z"));
	jstring psn_online_id_string = E->GetObjectField(env, regist_info_obj, E->GetFieldID(env, regist_info_class, "psnOnlineId", "Ljava/lang/String;"));
	jbyteArray psn_account_id_array = E->GetObjectField(env, regist_info_obj, E->GetFieldID(env, regist_info_class, "psnAccountId", "[B"));
	jint pin = E->GetIntField(env, regist_info_obj, E->GetFieldID(env, regist_info_class, "pin", "I"));

	ChiakiRegistInfo regist_info = { 0 };
	regist_info.target = (ChiakiTarget)target_value;
	regist_info.host = E->GetStringUTFChars(env, host_string, NULL);
	regist_info.broadcast = broadcast;
	if(psn_online_id_string)
		regist_info.psn_online_id = E->GetStringUTFChars(env, psn_online_id_string, NULL);
	if(psn_account_id_array && E->GetArrayLength(env, psn_account_id_array) == sizeof(regist_info.psn_account_id))
		E->GetByteArrayRegion(env, psn_account_id_array, 0, sizeof(regist_info.psn_account_id), (jbyte *)regist_info.psn_account_id);
	regist_info.pin = (uint32_t)pin;

	err = chiaki_regist_start(&regist->regist, &regist->log.log, &regist_info, android_chiaki_regist_cb, regist);

	E->ReleaseStringUTFChars(env, host_string, regist_info.host);
	if(regist_info.psn_online_id)
		E->ReleaseStringUTFChars(env, psn_online_id_string, regist_info.psn_online_id);

	if(err != CHIAKI_ERR_SUCCESS)
	{
		android_chiaki_regist_fini_partial(env, regist);
		free(regist);
		regist = NULL;
	}

beach:
	E->SetIntField(env, result, E->GetFieldID(env, result_class, "errorCode", "I"), (jint)err);
	E->SetLongField(env, result, E->GetFieldID(env, result_class, "ptr", "J"), (jlong)regist);
}

JNIEXPORT void JNICALL JNI_FCN(registStop)(JNIEnv *env, jobject obj, jlong ptr)
{
	AndroidChiakiRegist *regist = (AndroidChiakiRegist *)ptr;
	chiaki_regist_stop(&regist->regist);
}

JNIEXPORT void JNICALL JNI_FCN(registFree)(JNIEnv *env, jobject obj, jlong ptr)
{
	AndroidChiakiRegist *regist = (AndroidChiakiRegist *)ptr;
	chiaki_regist_fini(&regist->regist);
	android_chiaki_regist_fini_partial(env, regist);
	free(regist);
}
