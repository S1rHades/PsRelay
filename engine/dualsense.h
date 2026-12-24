// DualSense features for PSRelay's engine: adaptive triggers, haptics and
// the PS5's intensity settings. Ported from chiaki-ng v1.10.1
// (gui/src/controllermanager.cpp, gui/src/streamsession.cpp) so the console
// sees the same client it already works with. Pure C, no SDL or Windows calls,
// so the logic is tested on its own (tests/test_dualsense_logic.py) and with
// the engine (--test-dualsense).
#ifndef PSRELAY_DUALSENSE_H
#define PSRELAY_DUALSENSE_H

#include <math.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>

// The effects report SDL's DualSense driver takes in SDL_GameControllerSendEffect
// (SDL2 test/testgamecontroller.c; chiaki-ng's DS5EffectsState_t). 47 bytes.
typedef struct
{
	uint8_t enable_bits1;           // 0
	uint8_t enable_bits2;           // 1
	uint8_t rumble_right;           // 2
	uint8_t rumble_left;            // 3
	uint8_t headphone_volume;       // 4
	uint8_t speaker_volume;         // 5
	uint8_t mic_volume;             // 6
	uint8_t audio_enable_bits;      // 7
	uint8_t mic_light_mode;         // 8
	uint8_t audio_mute_bits;        // 9
	uint8_t right_trigger[11];      // 10
	uint8_t left_trigger[11];       // 21
	uint8_t unknown1[6];            // 32 ([4]: the PS5's vibration / trigger intensity)
	uint8_t enable_bits3;           // 38
	uint8_t unknown2[2];            // 39
	uint8_t led_anim;               // 41
	uint8_t led_brightness;         // 42
	uint8_t pad_lights;             // 43
	uint8_t led_red;                // 44
	uint8_t led_green;              // 45
	uint8_t led_blue;               // 46
} DsEffects;

#define DS_TRIGGER_OFF 0x05 // trigger effect mode "off": a free trigger again

// The adaptive trigger effects the PS5 sent (CHIAKI_EVENT_TRIGGER_EFFECTS):
// type byte + 10 parameter bytes per trigger, as the controller takes them.
// intensity: the byte from ds_intensity_byte (the PS5's own settings).
static inline void ds_trigger_report(DsEffects *e, uint8_t intensity, uint8_t type_left, const uint8_t *left,
		uint8_t type_right, const uint8_t *right)
{
	memset(e, 0, sizeof(*e));
	e->unknown1[4] = intensity;
	e->enable_bits2 |= 0x40;
	e->enable_bits1 |= 0x04 /* left trigger */ | 0x08 /* right trigger */;
	e->left_trigger[0] = type_left;
	memcpy(e->left_trigger + 1, left, 10);
	e->right_trigger[0] = type_right;
	memcpy(e->right_trigger + 1, right, 10);
}

// Both triggers free again (end of the stream, a controller closed, or the
// PS5's trigger effect intensity set to Off): the controller keeps the last
// effect otherwise, even in other games on this PC.
static inline void ds_trigger_clear(DsEffects *e, uint8_t intensity)
{
	static const uint8_t none[10] = { 0 };
	ds_trigger_report(e, intensity, DS_TRIGGER_OFF, none, DS_TRIGGER_OFF, none);
}

// The PS5's Settings > Accessories > Controllers intensity levels arrive as
// CHIAKI_EVENT_HAPTIC_INTENSITY / TRIGGER_INTENSITY with libchiaki's
// ChiakiDualSenseEffectIntensity: 0 off, 1 strong, 2 medium, 3 weak.
// rumble_byte / trigger_byte < 0 mean off (chiaki-ng's values).
typedef struct
{
	int rumble_byte;   // -1 off, 0x00 strong, 0x02 medium, 0x03 weak
	int trigger_byte;  // -1 off, 0x00 strong, 0x60 medium, 0x90 weak
	float rumble_gain; // what plain rumble is scaled by
} DsIntensity;

static inline void ds_intensity_init(DsIntensity *i)
{
	i->rumble_byte = 0;
	i->trigger_byte = 0;
	i->rumble_gain = 1.0f;
}

static inline void ds_intensity_set_haptic(DsIntensity *i, int level)
{
	switch(level)
	{
		case 0: i->rumble_byte = -1; i->rumble_gain = 0.0f; break;
		case 3: i->rumble_byte = 0x03; i->rumble_gain = 0.33f; break;
		case 2: i->rumble_byte = 0x02; i->rumble_gain = 0.5f; break;
		default: i->rumble_byte = 0x00; i->rumble_gain = 1.0f; break;
	}
}

static inline void ds_intensity_set_trigger(DsIntensity *i, int level)
{
	switch(level)
	{
		case 0: i->trigger_byte = -1; break;
		case 3: i->trigger_byte = 0x90; break;
		case 2: i->trigger_byte = 0x60; break;
		default: i->trigger_byte = 0x00; break;
	}
}

// v2.39: the weaker of the PS5's level and the one chosen in PSRelay (1 strong to 3 weak).
static inline int ds_weaker(int ps5, int ours)
{
	return ps5 == 0 ? 0 : ps5 > ours ? ps5 : ours;
}

// A PS5 gives player 1 a plain blue light when the game sets none. Assumed from its
// look, not from a capture: the log line "light bar" shows what really arrives.
static inline bool ds_led_is_plain(int rgb)
{
	return (rgb & 0xffff00) == 0;
}

// Stick rest zone: movements up to pct% of the way count as none, and the rest
// is stretched so the edge is still the edge. Both axes together, so a circle.
static inline void stick_rest(int16_t *x, int16_t *y, int pct)
{
	float fx = *x, fy = *y, r = sqrtf(fx * fx + fy * fy), z = 327.67f * (float)pct;
	float k = r <= z || r <= 0.0f ? 0.0f : (r - z) / (32767.0f - z) * 32767.0f / r;
	fx *= k; fy *= k;
	*x = (int16_t)(fx > 32767.0f ? 32767.0f : fx < -32768.0f ? -32768.0f : fx);
	*y = (int16_t)(fy > 32767.0f ? 32767.0f : fy < -32768.0f ? -32768.0f : fy);
}

static inline uint8_t ds_intensity_byte(const DsIntensity *i)
{
	uint8_t t = i->trigger_byte < 0 ? 0xF0 : (uint8_t)i->trigger_byte;
	uint8_t r = i->rumble_byte < 0 ? 0x0F : (uint8_t)i->rumble_byte;
	return (uint8_t)(t | r);
}

// ---------------------------------------------------------------------------
// Haptics. With DualSense features on, the PS5 sends the controller's haptics
// as a sound stream: 3 kHz, 2 channels (left / right actuator), 16-bit, in
// packets of 10 ms (30 frames). Over USB, Windows shows the DualSense as a
// 4-channel 48 kHz sound device whose channels 3 and 4 drive the actuators,
// which is how chiaki-ng plays them. Over Bluetooth there is no such device:
// then the haptics become rumble (chiaki-ng's "rumble haptics").
// ---------------------------------------------------------------------------
#define DS_HAPTICS_RATE 3000
#define DS_HAPTICS_OUT_RATE 48000
#define DS_HAPTICS_UPSAMPLE (DS_HAPTICS_OUT_RATE / DS_HAPTICS_RATE) // 16

typedef struct
{
	int16_t prev_l, prev_r; // the last input frame, so packets join smoothly
} DsHapticsResampler;

static inline int16_t ds_clamp16(int32_t v)
{
	return (int16_t)(v > 32767 ? 32767 : v < -32768 ? -32768 : v);
}

// in: frames x (left, right) at 3 kHz. out: frames * 16 x 4 channels at 48 kHz
// (front left/right silent, haptics on the back pair), linear interpolation.
// Returns the frames written.
static inline size_t ds_haptics_to_quad48k(DsHapticsResampler *rs, const int16_t *in, size_t frames, int16_t *out)
{
	size_t o = 0;
	for(size_t i = 0; i < frames; i++)
	{
		int32_t l = in[2 * i], r = in[2 * i + 1];
		for(int k = 1; k <= DS_HAPTICS_UPSAMPLE; k++)
		{
			int16_t *f = out + 4 * o++;
			f[0] = 0;
			f[1] = 0;
			f[2] = ds_clamp16(rs->prev_l + (l - rs->prev_l) * k / DS_HAPTICS_UPSAMPLE);
			f[3] = ds_clamp16(rs->prev_r + (r - rs->prev_r) * k / DS_HAPTICS_UPSAMPLE);
		}
		rs->prev_l = (int16_t)l;
		rs->prev_r = (int16_t)r;
	}
	return o;
}

#define DS_HAPTIC_RUMBLE_MIN 100 // chiaki-ng's HAPTIC_RUMBLE_MIN_STRENGTH

// Rumble strength (0..65535, for SDL_GameControllerRumble) for one haptics
// packet: chiaki-ng's formula at its Normal setting (twice the mean
// amplitude of the stronger side, nothing below the floor, and at least 1 << 9
// so controllers that drop the low bits still feel it).
static inline uint16_t ds_haptics_rumble(const int16_t *in, size_t frames)
{
	if(!frames)
		return 0;
	uint32_t sl = 0, sr = 0;
	for(size_t i = 0; i < frames; i++)
	{
		sl += (uint32_t)abs(in[2 * i]) * 2;
		sr += (uint32_t)abs(in[2 * i + 1]) * 2;
	}
	uint32_t l = sl / (uint32_t)frames, r = sr / (uint32_t)frames;
	l = l > DS_HAPTIC_RUMBLE_MIN ? l : 0;
	r = r > DS_HAPTIC_RUMBLE_MIN ? r : 0;
	uint32_t s = l > r ? l : r;
	if(s > 65535)
		s = 65535;
	if(s > 0 && s < (1u << 9))
		s = 1u << 9;
	return (uint16_t)s;
}

// Is this vendor/product a DualSense or DualSense Edge (chiaki-ng's lists)?
static inline bool ds_is_dualsense_id(uint16_t vendor, uint16_t product)
{
	return vendor == 0x054c && (product == 0x0ce6 || product == 0x0df2);
}

// Is this sound device a DualSense's own (Windows names it "Speakers
// (DualSense Wireless Controller)" or "Speakers (Wireless Controller)")?
// chiaki-ng looks for "Wireless Controller"; an Xbox controller's headset
// jack is "Xbox Wireless Controller", which isn't one.
static inline bool ds_is_haptics_device(const char *name)
{
	if(!name || strstr(name, "Xbox"))
		return false;
	return strstr(name, "Wireless Controller") || strstr(name, "DualSense");
}

// The mic light and the controller's own mic mute (chiaki-ng's
// SetDualsenseMic): lit, and its mic muted, while PSRelay's mic is muted.
static inline void ds_mic_report(DsEffects *e, bool muted)
{
	memset(e, 0, sizeof(*e));
	e->enable_bits2 = 0x01 /* mic light */ | 0x02 /* mic mute */;
	e->mic_light_mode = muted ? 0x01 : 0x00;
	e->audio_mute_bits = muted ? 0x08 : 0x00;
}

#endif
