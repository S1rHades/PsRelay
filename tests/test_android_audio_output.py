"""Android TV: the sound comes back after the TV's audio output changes.
audio-output.cpp itself, compiled against a stand-in for Oboe."""
import shutil
import subprocess
from pathlib import Path

import pytest

CPP = Path(__file__).resolve().parent.parent / "android/app/src/main/cpp"

OBOE = r"""
#pragma once
#include <cstdint>
#include <cstring>
#include <memory>
namespace oboe {
enum class Result { OK, ErrorDisconnected };
enum class DataCallbackResult { Continue, Stop };
enum class PerformanceMode { LowLatency };
enum class SharingMode { Exclusive };
enum class AudioFormat { I16 };
inline const char *convertToText(Result) { return ""; }
struct AudioStream {
	Result start();
	AudioFormat getFormat() { return AudioFormat::I16; }
	int32_t getBytesPerFrame() { return 4; }
};
struct AudioStreamCallback {
	virtual ~AudioStreamCallback() {}
	virtual DataCallbackResult onAudioReady(AudioStream *, void *, int32_t) = 0;
	virtual void onErrorBeforeClose(AudioStream *, Result) {}
	virtual void onErrorAfterClose(AudioStream *, Result) {}
};
using ManagedStream = std::unique_ptr<AudioStream>;
extern int opens; extern bool open_fails, start_fails; extern AudioStreamCallback *cb;
inline Result AudioStream::start() { return start_fails ? Result::ErrorDisconnected : Result::OK; }
struct AudioStreamBuilder {
	AudioStreamBuilder *setPerformanceMode(PerformanceMode) { return this; }
	AudioStreamBuilder *setSharingMode(SharingMode) { return this; }
	AudioStreamBuilder *setFormat(AudioFormat) { return this; }
	AudioStreamBuilder *setChannelCount(int) { return this; }
	AudioStreamBuilder *setSampleRate(int) { return this; }
	AudioStreamBuilder *setCallback(AudioStreamCallback *c) { cb = c; return this; }
	Result openManagedStream(ManagedStream &s) {
		opens++; s.reset();
		if(open_fails) return Result::ErrorDisconnected;
		s.reset(new AudioStream()); return Result::OK;
	}
};
}
"""

LOG = """
#pragma once
#include <stddef.h>
typedef struct { int x; } ChiakiLog;
#define CHIAKI_LOGE(...) ((void)0)
#define CHIAKI_LOGW(...) ((void)0)
#define CHIAKI_LOGI(...) ((void)0)
#define CHIAKI_LOGV(...) ((void)0)
"""

MAIN = r"""
#include <cstdio>
#include <initializer_list>
#include <thread>
#include "audio-output.h"
#include <oboe/Oboe.h>
namespace oboe { int opens; bool open_fails, start_fails; AudioStreamCallback *cb; }
using namespace oboe;
#define CHECK(x) do { if(!(x)) { printf("line %d: %s\n", __LINE__, #x); return 1; } } while(0)
static AudioStream stream;
static bool plays() // a sound that is sent reaches the output
{
	int16_t out[512] = {0};
	cb->onAudioReady(&stream, out, 256);
	return out[0] == 7;
}
static void wait() { std::this_thread::sleep_for(std::chrono::milliseconds(1100)); }
int main()
{
	ChiakiLog log; int16_t pcm[512]; // one chunk of its buffer
	for(auto &x : pcm) x = 7;
	void *ao = android_chiaki_audio_output_new(&log);
	auto frame = [&] { android_chiaki_audio_output_frame(pcm, 512, ao); };
	android_chiaki_audio_output_settings(2, 48000, ao);
	frame(); CHECK(opens == 1 && plays());

	pcm[0] = 1; // sound sent before the loss is reported: old by the time it's opened again
	for(int i = 0; i < 5; i++) frame();
	pcm[0] = 7;
	cb->onErrorAfterClose(nullptr, Result::ErrorDisconnected);
	CHECK(opens == 1); // not from Oboe's own thread
	wait();
	frame(); CHECK(opens == 2 && plays());

	for(bool *fails : { &open_fails, &start_fails }) {
		int before = opens; *fails = true;
		cb->onErrorAfterClose(nullptr, Result::ErrorDisconnected);
		wait();
		for(int i = 0; i < 50; i++) frame();
		CHECK(opens == before + 1); // one try a second, not one a frame
		*fails = false;
		wait();
		frame(); CHECK(opens == before + 2);
	}

	int before = opens; // in the background it stays closed
	android_chiaki_audio_output_set_on(ao, false);
	cb->onErrorAfterClose(nullptr, Result::ErrorDisconnected);
	frame(); CHECK(opens == before);
	android_chiaki_audio_output_set_on(ao, true);
	frame(); CHECK(opens == before + 1);
	android_chiaki_audio_output_free(ao);
	return 0;
}
"""


@pytest.mark.skipif(not shutil.which("g++"), reason="needs g++")
def test_sound_comes_back_when_the_output_changes(tmp_path):
    for name, text in {"oboe/Oboe.h": OBOE, "chiaki/log.h": LOG, "chiaki/thread.h": "", "android/log.h": "", "main.cpp": MAIN}.items():
        p = tmp_path / name
        p.parent.mkdir(exist_ok=True)
        p.write_text(text)
    exe = tmp_path / "t"
    subprocess.run(["g++", "-std=c++17", "-pthread", f"-I{tmp_path}", f"-I{CPP}", str(tmp_path / "main.cpp"),
                    str(CPP / "audio-output.cpp"), "-o", str(exe)], check=True)
    r = subprocess.run([str(exe)], capture_output=True, text=True, errors="replace", timeout=30)
    assert r.returncode == 0, r.stdout
