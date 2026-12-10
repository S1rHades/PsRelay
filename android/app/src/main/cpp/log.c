// SPDX-License-Identifier: LicenseRef-AGPL-3.0-only-OpenSSL

#include "log.h"

#include <android/log.h>

#include <stdio.h>
#include <string.h>
#include <errno.h>
#include <jni.h>

#include "chiaki-jni.h"

#define LOG_TAG "Chiaki"

// PSRelay v1.68: libchiaki's last error line, so a failed PSN connection can
// say exactly what went wrong on screen (there's no log viewer on the TV).
#include <pthread.h>
static pthread_mutex_t psrelay_err_mutex = PTHREAD_MUTEX_INITIALIZER;
static char psrelay_err[300];

void psrelay_last_error_clear(void)
{
	pthread_mutex_lock(&psrelay_err_mutex);
	psrelay_err[0] = '\0';
	pthread_mutex_unlock(&psrelay_err_mutex);
}

void psrelay_last_error(char *out, size_t size)
{
	pthread_mutex_lock(&psrelay_err_mutex);
	snprintf(out, size, "%s", psrelay_err);
	pthread_mutex_unlock(&psrelay_err_mutex);
}

void log_cb_android(ChiakiLogLevel level, const char *msg, void *user)
{
	int prio;
	switch(level)
	{
		case CHIAKI_LOG_DEBUG:
			prio = ANDROID_LOG_DEBUG;
			break;
		case CHIAKI_LOG_VERBOSE:
			prio = ANDROID_LOG_VERBOSE;
			break;
		case CHIAKI_LOG_INFO:
			prio = ANDROID_LOG_INFO;
			break;
		case CHIAKI_LOG_WARNING:
			prio = ANDROID_LOG_ERROR;
			break;
		case CHIAKI_LOG_ERROR:
			prio = ANDROID_LOG_ERROR;
			break;
		default:
			prio = ANDROID_LOG_INFO;
			break;
	}
	__android_log_write(prio, LOG_TAG, msg);
	if(level == CHIAKI_LOG_ERROR && msg)
	{
		pthread_mutex_lock(&psrelay_err_mutex);
		snprintf(psrelay_err, sizeof(psrelay_err), "%s", msg);
		size_t n = strlen(psrelay_err);
		while(n && (psrelay_err[n - 1] == '\n' || psrelay_err[n - 1] == ' '))
			psrelay_err[--n] = '\0';
		pthread_mutex_unlock(&psrelay_err_mutex);
	}
}

// PSRelay v1.69: the session log file stays small and readable, as on
// Windows: lines of the same shape (numbers aside) beyond LOG_BURST in 2 s are
// counted and written once as "... N more like: <line>", and past LOG_MAX_BYTES
// only errors and PSRelay's own lines are written. Android's logcat still
// gets every line.
#include <ctype.h>
#include <stdbool.h>
#include <stdint.h>
#include <time.h>
#define LOG_BURST 5
#define LOG_SHAPES 16
#define LOG_MAX_BYTES (16L * 1024 * 1024)
typedef struct { uint32_t hash; double since; int lines; int suppressed; char example[160]; } LogShape;
static LogShape log_shapes[LOG_SHAPES];
static long log_bytes;
static double log_t0; // v1.97: lines carry seconds since the log opened, as Windows' [chiaki +s]
static bool log_full;
static pthread_mutex_t log_file_mutex = PTHREAD_MUTEX_INITIALIZER;

static double log_now_s(void)
{
	struct timespec ts;
	clock_gettime(CLOCK_MONOTONIC, &ts);
	return ts.tv_sec + ts.tv_nsec / 1e9;
}

static uint32_t log_shape_hash(const char *msg)
{
	uint32_t h = 2166136261u;
	bool digit = false;
	for(const char *c = msg; *c && c - msg < 200; c++)
	{
		bool d = isdigit((unsigned char)*c) || (digit && *c == '.');
		if(d && digit)
			continue;
		digit = d;
		h = (h ^ (uint32_t)(d ? '#' : (unsigned char)*c)) * 16777619u;
	}
	return h;
}

static void log_write_summary(FILE *f, LogShape *s)
{
	if(s->suppressed > 0)
		log_bytes += fprintf(f, "[log] ... %d more like: %s\n", s->suppressed, s->example);
}

// true: write this line (log_file_mutex held)
static bool log_admit(FILE *f, ChiakiLogLevel level, const char *msg)
{
	bool own = strncmp(msg, "PSRelay", 7) == 0;
	if(log_bytes >= LOG_MAX_BYTES && level != CHIAKI_LOG_ERROR && !own)
	{
		if(!log_full)
		{
			log_full = true;
			log_bytes += fprintf(f, "[log] this log reached 16 MB: only errors and PSRelay's own lines from here\n");
		}
		return false;
	}
	if(own || level == CHIAKI_LOG_ERROR)
		return true;
	double now = log_now_s();
	uint32_t h = log_shape_hash(msg);
	LogShape *slot = NULL, *oldest = &log_shapes[0];
	for(int i = 0; i < LOG_SHAPES; i++)
	{
		LogShape *s = &log_shapes[i];
		if(s->lines && now - s->since >= 2.0)
		{
			log_write_summary(f, s);
			s->lines = 0;
			s->suppressed = 0;
		}
		if(s->lines && s->hash == h)
			slot = s;
		if(oldest->lines && (!s->lines || s->since < oldest->since))
			oldest = s; // an empty slot, else the longest-running one
	}
	if(!slot)
	{
		slot = oldest;
		log_write_summary(f, slot);
		*slot = (LogShape){ .hash = h, .since = now };
	}
	if(++slot->lines > LOG_BURST)
	{
		slot->suppressed++;
		snprintf(slot->example, sizeof(slot->example), "%s", msg);
		return false;
	}
	return true;
}

static void log_cb_android_file(ChiakiLogLevel level, const char *msg, void *user)
{
	log_cb_android(level, msg, user);
	FILE *f = user;
	if(!f || !msg)
		return;
	pthread_mutex_lock(&log_file_mutex);
	if(!log_admit(f, level, msg))
	{
		pthread_mutex_unlock(&log_file_mutex);
		return;
	}
	char tag = '?';
	switch(level)
	{
		case CHIAKI_LOG_DEBUG: tag = 'D'; break;
		case CHIAKI_LOG_VERBOSE: tag = 'V'; break;
		case CHIAKI_LOG_INFO: tag = 'I'; break;
		case CHIAKI_LOG_WARNING: tag = 'W'; break;
		case CHIAKI_LOG_ERROR: tag = 'E'; break;
		default: break;
	}
	int n = fprintf(f, "[%c +%.2f] ", tag, log_now_s() - log_t0);
	log_bytes += (n > 0 ? n : 0) + 1 + (long)strlen(msg);
	fwrite(msg, strlen(msg), 1, f);
	fwrite("\n", 1, 1, f);
	pthread_mutex_unlock(&log_file_mutex);
}

ChiakiErrorCode android_chiaki_file_log_init(ChiakiLog *log, uint32_t level, const char *file)
{
	chiaki_log_init(log, level, log_cb_android, NULL);
	if(file)
	{
		FILE *f = fopen(file, "w+");
		if(!f)
		{
			CHIAKI_LOGE(log, "Failed to open log file %s for writing: %s", file, strerror(errno));
			return CHIAKI_ERR_UNKNOWN;
		}
		else
		{
			pthread_mutex_lock(&log_file_mutex);
			memset(log_shapes, 0, sizeof(log_shapes));
			log_bytes = 0;
			log_full = false;
			log_t0 = log_now_s();
			pthread_mutex_unlock(&log_file_mutex);
			log->user = f;
			log->cb = log_cb_android_file;
			CHIAKI_LOGI(log, "Logging to file %s", file);
		}
	}
	return CHIAKI_ERR_SUCCESS;
}

void android_chiaki_file_log_fini(ChiakiLog *log)
{
	if(log->user)
	{
		FILE *f = log->user;
		fclose(f);
		log->user = NULL;
	}
}



static void android_chiaki_log_cb(ChiakiLogLevel level, const char *msg, void *user)
{
	log_cb_android(level, msg, NULL);

	AndroidChiakiJNILog *log = user;
	JNIEnv *env = attach_thread_jni();
	if(!env)
		return;
	E->CallVoidMethod(env, log->java_log, log->java_log_meth, (jint)level, jnistr_from_ascii(env, msg));
	(*global_vm)->DetachCurrentThread(global_vm);
}

void android_chiaki_jni_log_init(AndroidChiakiJNILog *log, JNIEnv *env, jobject java_log)
{
	log->java_log = E->NewGlobalRef(env, java_log);
	jclass log_class = E->GetObjectClass(env, log->java_log);
	log->java_log_meth = E->GetMethodID(env, log_class, "log", "(ILjava/lang/String;)V");
	log->log.level_mask = (uint32_t)E->GetIntField(env, log->java_log, E->GetFieldID(env, log_class, "levelMask", "I"));
	log->log.cb = android_chiaki_log_cb;
	log->log.user = log;
}

void android_chiaki_jni_log_fini(AndroidChiakiJNILog *log, JNIEnv *env)
{
	E->DeleteGlobalRef(env, log->java_log);
}