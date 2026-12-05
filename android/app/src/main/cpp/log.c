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

static void log_cb_android_file(ChiakiLogLevel level, const char *msg, void *user)
{
	log_cb_android(level, msg, user);
	FILE *f = user;
	if(!f)
		return;
	switch(level)
	{
		case CHIAKI_LOG_DEBUG:
			fwrite("[D] ", 4, 1, f);
			break;
		case CHIAKI_LOG_VERBOSE:
			fwrite("[V] ", 4, 1, f);
			break;
		case CHIAKI_LOG_INFO:
			fwrite("[I] ", 4, 1, f);
			break;
		case CHIAKI_LOG_WARNING:
			fwrite("[W] ", 4, 1, f);
			break;
		case CHIAKI_LOG_ERROR:
			fwrite("[E] ", 4, 1, f);
			break;
		default:
			fwrite("[?] ", 4, 1, f);
			break;
	}
	fwrite(msg, strlen(msg), 1, f);
	fwrite("\n", 1, 1, f);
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