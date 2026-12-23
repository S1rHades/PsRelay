// SPDX-License-Identifier: LicenseRef-AGPL-3.0-only-OpenSSL

#include "audio-output.h"

#include "circular-buf.hpp"

#include <chiaki/log.h>
#include <chiaki/thread.h>

#include <oboe/Oboe.h>

#include <atomic>
#include <chrono>
#include <mutex>

#define BUFFER_CHUNK_SIZE 1024
#define BUFFER_CHUNKS_COUNT 32

using AudioBuffer = CircularBuffer<BUFFER_CHUNKS_COUNT, BUFFER_CHUNK_SIZE>;

class AudioOutput;

class AudioOutputCallback: public oboe::AudioStreamCallback
{
private:
	AudioOutput *audio_output;

public:
	AudioOutputCallback(AudioOutput *audio_output) : audio_output(audio_output) {}
	oboe::DataCallbackResult onAudioReady(oboe::AudioStream *stream, void *audioData, int32_t numFrames) override;
	void onErrorBeforeClose(oboe::AudioStream *stream, oboe::Result error) override;
	void onErrorAfterClose(oboe::AudioStream *stream, oboe::Result error) override;
};

struct AudioOutput
{
	ChiakiLog *log;
	oboe::ManagedStream stream;
	AudioOutputCallback stream_callback;
	AudioBuffer buf;
	std::mutex mutex; // stream, channels, rate: the network thread and the app's
	uint32_t channels = 0, rate = 0;
	std::atomic<bool> on{true};
	std::atomic<bool> lost{false}; // no working stream: audio_output_frame opens it again
	std::chrono::steady_clock::time_point retry_at; // with the mutex

	AudioOutput() : stream_callback(this) {}
};

extern "C" void *android_chiaki_audio_output_new(ChiakiLog *log)
{
	auto r = new AudioOutput();
	r->log = log;
	return r;
}

extern "C" void android_chiaki_audio_output_free(void *audio_output)
{
	if(!audio_output)
		return;
	auto ao = reinterpret_cast<AudioOutput *>(audio_output);
	ao->stream = nullptr;
	delete ao;
}

// Called with ao->mutex held.
static void open_stream(AudioOutput *ao)
{
	ao->lost = false; // first: the new stream may report an error at once
	ao->retry_at = std::chrono::steady_clock::now() + std::chrono::seconds(1); // one try a second at most
	// Sound left from the old stream would keep the new one that much late, for good.
	ao->stream = nullptr; // so that nothing else reads the buffer
	uint8_t old[BUFFER_CHUNK_SIZE];
	while(ao->buf.Pop(old, sizeof(old))) {}

	oboe::AudioStreamBuilder builder;
	builder.setPerformanceMode(oboe::PerformanceMode::LowLatency)
		->setSharingMode(oboe::SharingMode::Exclusive)
		->setFormat(oboe::AudioFormat::I16)
		->setChannelCount(ao->channels)
		->setSampleRate(ao->rate)
		->setCallback(&ao->stream_callback);

	auto result = builder.openManagedStream(ao->stream);
	if(result != oboe::Result::OK)
	{
		ao->lost = true;
		CHIAKI_LOGE(ao->log, "Audio Output failed to open Oboe stream: %s", oboe::convertToText(result));
		return;
	}
	CHIAKI_LOGI(ao->log, "Audio Output opened Oboe stream");

	result = ao->stream->start();
	if(result == oboe::Result::OK)
		CHIAKI_LOGI(ao->log, "Audio Output started Oboe stream");
	else
	{
		ao->lost = true;
		CHIAKI_LOGE(ao->log, "Audio Output failed to start Oboe stream: %s", oboe::convertToText(result));
	}
}

extern "C" void android_chiaki_audio_output_settings(uint32_t channels, uint32_t rate, void *audio_output)
{
	auto ao = reinterpret_cast<AudioOutput *>(audio_output);
	std::lock_guard<std::mutex> lock(ao->mutex);
	ao->channels = channels;
	ao->rate = rate;
	if(ao->on)
		open_stream(ao);
}

// PSRelay v2.28: off while the app is in the background. The stream is closed,
// not paused: another app may take the output or change its format meanwhile,
// and Android then ends a paused stream for good.
extern "C" void android_chiaki_audio_output_set_on(void *audio_output, bool on)
{
	auto ao = reinterpret_cast<AudioOutput *>(audio_output);
	std::lock_guard<std::mutex> lock(ao->mutex);
	if(ao->on == on)
		return;
	ao->on = on;
	if(!on)
		ao->stream = nullptr;
	else if(ao->rate) // 0: the PS5 hasn't said the format yet
		open_stream(ao);
}

extern "C" void android_chiaki_audio_output_frame(int16_t *buf, size_t samples_count, void *audio_output)
{
	auto ao = reinterpret_cast<AudioOutput *>(audio_output);
	if(!ao->on)
		return;
	if(ao->lost)
	{
		std::lock_guard<std::mutex> lock(ao->mutex);
		if(ao->on && ao->lost && std::chrono::steady_clock::now() >= ao->retry_at)
			open_stream(ao);
		if(ao->lost)
			return;
	}

	size_t buf_size = samples_count * sizeof(int16_t);
	size_t pushed = ao->buf.Push(reinterpret_cast<uint8_t *>(buf), buf_size);
	if(pushed < buf_size)
		CHIAKI_LOGW(ao->log, "Audio Output Buffer Overflow!");
}

oboe::DataCallbackResult AudioOutputCallback::onAudioReady(oboe::AudioStream *stream, void *audio_data, int32_t num_frames)
{
	if(stream->getFormat() != oboe::AudioFormat::I16)
	{
		CHIAKI_LOGE(audio_output->log, "Oboe stream has invalid format in callback");
		return oboe::DataCallbackResult::Stop;
	}

	int32_t bytes_per_frame = stream->getBytesPerFrame();
	size_t buf_size_requested = static_cast<size_t>(bytes_per_frame * num_frames);
	auto buf = reinterpret_cast<uint8_t *>(audio_data);

	size_t buf_size_delivered = audio_output->buf.Pop(buf, buf_size_requested);
	//CHIAKI_LOGW(audio_output->log, "Delivered %llu", (unsigned long long)buf_size_delivered);

	if(buf_size_delivered < buf_size_requested)
	{
		CHIAKI_LOGV(audio_output->log, "Audio Output Buffer Underflow!");
		memset(buf + buf_size_delivered, 0, buf_size_requested - buf_size_delivered);
	}

	return oboe::DataCallbackResult::Continue;
}

void AudioOutputCallback::onErrorBeforeClose(oboe::AudioStream *stream, oboe::Result error)
{
	CHIAKI_LOGE(audio_output->log, "Oboe reported error before close: %s", oboe::convertToText(error));
}

void AudioOutputCallback::onErrorAfterClose(oboe::AudioStream *stream, oboe::Result error)
{
	CHIAKI_LOGE(audio_output->log, "Oboe reported error after close: %s", oboe::convertToText(error));
	// The TV's audio output changed (a soundbar or headphones, say) and Android
	// ended the stream. Opened again on the decoder's thread, not in here: that
	// deletes this stream.
	audio_output->lost = true;
}
