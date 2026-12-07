// Burst-loss replay: a 60 fps PS5 stream played, frame by frame, through a
// simulated Wi-Fi link with bursty packet loss and a 90-130 ms round trip.
//
// Built by scripts/loss_replay.py, which puts three pieces of PSRelay's real
// code in front of this file, unchanged:
//   - hold_decide()          engine/psrelay_engine.c (HOLD_DECIDE markers)
//   - picture_watch()        engine/psrelay_engine.c (PICTURE_WATCH markers):
//                            keyframes while no frame can be decoded, and the
//                            freeze check's reconnect
//   - psrelay_report_loss()  scripts/patch_libchiaki.py (CC_FN_NEW), what
//                            libchiaki tells the PS5 about loss every 200 ms
// Everything else here is a MODEL, written to match the engine's code paths
// (video_sample_cb, request_idr_limited, the render thread's hold handling)
// and the PS5 behaviour seen in the stream logs (28 Nov - 4 Dec). Numbers the
// logs don't pin down (FEC share, keyframe size, cut spacing) are parameters,
// so they can be tuned once a real PS5 log disagrees.
//
//   sim scenario=<name> [seed=N] [recovery=0|1|2] [reref=0|1] [bitrate=kbps]
//       [fec=0.25] [fps=60] [trace=file] [duration=s]
//       impairments on top (the CI matrix, scripts/loss_replay.py MATRIX):
//       [loss=0.02 run=1] random loss everywhere (run: mean packets per loss run)
//       [jitter=ms] extra random delay per frame (frames stay in order)
//       [spikes=1] the round trip jumps to 250-450 ms for 1-4 s every 15-30 s
//       [cap=Mbps buffer=ms] a bottleneck: packets queue behind it and are
//       dropped once the queue holds more than `buffer` ms of data;
//       [capat=s] the cap starts then (a download starts mid-stream)
//       [autobitrate=1] a reconnect asks for what the app's Auto bitrate would
//       (psrelay/core/autobitrate.py after_drop): the busiest 5 s of the last
//       two minutes plus 25%, rounded up to 5 Mbps, at most one step below the
//       rate asked, never below 15 Mbps. Without it a reconnect asks again for
//       the same rate.
// prints one JSON object (the measurements) on stdout.

#include <math.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>

// ---------------------------------------------------------------- random
static uint64_t rng_state;
static double rnd(void) // [0, 1), the same on every platform
{
	rng_state ^= rng_state >> 12;
	rng_state ^= rng_state << 25;
	rng_state ^= rng_state >> 27;
	return (double)((rng_state * 2685821657736338717ULL) >> 11) / 9007199254740992.0;
}
static double uni(double a, double b) { return a + (b - a) * rnd(); }

// ---------------------------------------------------------------- the link
// Loss is a Gilbert-Elliott channel: packets in the "bad" state are lost.
// Outside bursts a tiny random loss; inside a burst the channel's loss rate is
// the burst's (10-20%), lost in runs of about `run` packets as Wi-Fi does
// (retries exhausted for several frames' airtime in a row).
typedef struct
{
	double start, end; // ms
	double loss;       // packet loss inside, 0..1
	double rtt;        // round trip during the burst
} Burst;
#define MAX_BURSTS 4096
static Burst bursts[MAX_BURSTS];
static int nbursts;
static double base_rtt = 90.0, base_loss = 0.0005, run_len = 4.0;
static int gilbert_bad;

static const Burst *burst_at(double t)
{
	for(int i = 0; i < nbursts; i++)
		if(t >= bursts[i].start && t < bursts[i].end)
			return &bursts[i];
	return NULL;
}
static double rtt_at(double t)
{
	const Burst *b = burst_at(t);
	double r = b ? b->rtt : base_rtt;
	return r + uni(-3.0, 3.0); // measurement jitter
}
static bool packet_lost(double t)
{
	const Burst *b = burst_at(t);
	double loss = b ? b->loss : base_loss;
	if(loss <= 0)
	{
		gilbert_bad = 0;
		return false;
	}
	if(loss >= 1.0) // the link is down
	{
		gilbert_bad = 1;
		return true;
	}
	double leave = 1.0 / run_len;                        // bad -> good
	double enter = loss * leave / (1.0 - loss);          // good -> bad: bad share == loss
	if(gilbert_bad) gilbert_bad = rnd() >= leave;
	else gilbert_bad = rnd() < enter;
	return gilbert_bad;
}

#define PACKET_BYTES 1400

// ---------------------------------------------------------------- the PS5
// Bitrate control as logged: a loss report can cut the target by ~23% (x0.77
// in every logged cut); cuts come at most every `cut_gap` ms; it climbs ~20%
// only after ~80 s with no reported loss at all.
static double cut_gap = 15000.0, climb_after = 80000.0, min_kbps = 2000.0;
static double keyframe_mult = 5.0; // a keyframe is this many average frames
static double fec_share = 0.25;    // FEC packets per source packet (assumption)
static double link_mbps = 150.0;   // Wi-Fi airtime: a big keyframe takes time
static double fps = 60.0;
// A bottleneck (cap=): a drop-tail queue drained at cap_mbps. 0: none.
static double cap_mbps = 0, cap_from = 0, buffer_ms = 60.0, q_bits = 0, q_t = 0;
static bool queue_drops(double t)
{
	q_bits = fmax(0.0, q_bits - cap_mbps * 1000.0 * (t - q_t));
	q_t = t;
	double bits = PACKET_BYTES * 8.0;
	if((q_bits + bits) / (cap_mbps * 1000.0) > buffer_ms) return true;
	q_bits += bits;
	return false;
}
static double queue_delay_ms(void) { return cap_mbps > 0 ? q_bits / (cap_mbps * 1000.0) : 0.0; }
static double content_kbps = 0;      // what the game needs: frames no bigger than this (0: the target)
static double reconnect_ms = 30000.0; // a reconnect through PSN: 25-60 s without a picture (6 Dec logs: 54-58 s)
#define IDR_MIN_GAP_MS 2500.0 // the engine's request_idr_limited (v1.72)
// psrelay/core/autobitrate.py (tests/test_loss_replay.py checks they match)
#define AB_STEP_KBPS 5000.0
#define AB_FLOOR_KBPS 15000.0
#define AB_HEADROOM 1.25
#define AB_MEASURE_SAMPLES 24

typedef struct
{
	double target_kbps, asked_kbps;
	double last_cut, last_lossy_report, last_climb;
	double idr_due;   // an IDR request reaches it then (0: none)
	double reref_due; // a corrupt-frame report reaches it then (0: none)
	int reref_to;     // the last good frame that report named
	int cuts, climbs;
} Ps5;

// ---------------------------------------------------------------- results
#define MAX_EPISODES 4096
typedef struct
{
	double start, end; // ms (client): first damage .. first intact frame
	int healed_by;     // 0 still open, 1 keyframe, 2 re-referenced frame
	double first_ask;  // first keyframe request sent in it (0: none)
} Episode;

static int cmp_d(const void *a, const void *b)
{
	double x = *(const double *)a, y = *(const double *)b;
	return x < y ? -1 : x > y;
}
static double pct(double *v, int n, double p)
{
	if(n == 0) return 0;
	qsort(v, (size_t)n, sizeof(double), cmp_d);
	int i = (int)ceil(p * n) - 1;
	return v[i < 0 ? 0 : i];
}

// ---------------------------------------------------------------- scenarios
static double duration_ms;
static void add_burst(double s, double e, double loss, double rtt)
{
	if(nbursts < MAX_BURSTS) bursts[nbursts++] = (Burst){s, e, loss, rtt};
}
// Bursts of `lo`-`hi` loss lasting dmin-dmax ms with gaps of gmin-gmax ms;
// the round trip rises to 110-130 ms while a burst lasts (4 Dec logs: 91 ->
// ~130 ms with the loss).
static void burst_train(double from, double to, double dmin, double dmax, double gmin, double gmax, double lo, double hi)
{
	double t = from + uni(gmin, gmax);
	while(t < to)
	{
		double d = uni(dmin, dmax);
		add_burst(t, fmin(t + d, to), uni(lo, hi), uni(110.0, 130.0));
		t += d + uni(gmin, gmax);
	}
}
static bool load_trace(const char *path)
{
	// "seconds loss rtt_ms" per line (scripts/loss_replay.py writes it from
	// the engine's STATS lines): each line holds until the next.
	FILE *f = fopen(path, "r");
	if(!f) return false;
	double t, loss, rtt, pt = -1, pl = 0, pr = 90;
	while(fscanf(f, "%lf %lf %lf", &t, &loss, &rtt) == 3)
	{
		if(pt >= 0) add_burst(pt * 1000.0, t * 1000.0, pl, pr > 0 ? pr : base_rtt);
		pt = t; pl = loss; pr = rtt;
	}
	if(pt >= 0) add_burst(pt * 1000.0, pt * 1000.0 + 5000.0, pl, pr > 0 ? pr : base_rtt), duration_ms = pt * 1000.0 + 5000.0;
	fclose(f);
	base_loss = 0; // the trace says when there's loss
	return true;
}
static bool scenario(const char *name)
{
	if(!strcmp(name, "clean")) // background loss only (0.05%)
		duration_ms = 60000;
	else if(!strcmp(name, "wifi_bursts")) // short Wi-Fi bursts: the everyday case
	{
		duration_ms = 180000;
		burst_train(5000, duration_ms - 5000, 200, 1500, 3000, 10000, 0.10, 0.20);
	}
	else if(!strcmp(name, "sustained_burst")) // one long burst: 8 s at 15%
	{
		duration_ms = 60000;
		add_burst(10000, 18000, 0.15, 130.0);
	}
	else if(!strcmp(name, "congested")) // 4 Dec 14:59: lasting bursts, other traffic
	{
		duration_ms = 180000;
		burst_train(5000, 125000, 1000, 3000, 500, 2000, 0.10, 0.20);
	}
	else if(!strcmp(name, "spiral_1417")) // 6 Dec 14:17, PSN at 92 ms, 30 fps, 1 FEC unit per frame
	{
		// On-and-off Wi-Fi loss for 25 s, growing from ~1% to ~15%: short
		// bursts with short clean gaps, so a 200 ms report is often clean.
		duration_ms = 60000;
		fps = 30.0;
		fec_share = 0.03;
		base_rtt = 92.0;
		content_kbps = 14000; // the log: 9-16 Mbps used of a 38.8 Mbps target
		double t = 10000;
		while(t < 35000)
		{
			double k = (t - 10000) / 25000.0; // 0 .. 1 through the spiral
			double d = uni(80, 250 + 650 * k), lo = 0.02 + 0.13 * k;
			add_burst(t, t + d, uni(lo, lo + 0.08), uni(92.0, 100.0));
			t += d + uni(120, 700 - 550 * k);
		}
	}
	else if(!strcmp(name, "cliff_1419")) // 6 Dec 14:19: clean, then ~75% loss at once for 10 s
	{
		duration_ms = 60000;
		fps = 30.0;
		fec_share = 0.03;
		base_rtt = 86.0;
		content_kbps = 12000; // the log: 7-13 Mbps
		add_burst(35000, 45000, 0.75, 90.0);
	}
	else if(!strcmp(name, "blackouts_1547")) // 6 Dec 15:47-16:02 path test: nothing gets through for 7-16 s about every 50-60 s
	{
		duration_ms = 300000;
		fps = 30.0;
		fec_share = 0.03;
		base_rtt = 92.0;
		content_kbps = 12000;
		double t = 20000;
		while(t < duration_ms - 20000)
		{
			double d = uni(7000, 16000);
			add_burst(t, t + d, 1.0, 92.0);
			t += uni(50000, 60000);
		}
	}
	else if(!strcmp(name, "cut_then_clean")) // v1.71: a minute of congestion, then 15 clean minutes (climb-back)
	{
		duration_ms = 960000;
		burst_train(5000, 65000, 1000, 3000, 500, 2000, 0.10, 0.20);
	}
	else
		return false;
	return true;
}

// ---------------------------------------------------------------- the run
int main(int argc, char **argv)
{
	const char *name = "wifi_bursts", *trace = NULL, *fec_arg = NULL;
	uint64_t seed = 1;
	int recovery = 1, reref = 1, timeline = 0;
	double asked = 38800, dur_override = 0, fps_arg = 0;
	double loss_arg = -1, run_arg = 0, jitter_ms = 0;
	int spikes = 0, nspikes = 0, autobitrate = 0;
	// Auto bitrate's measure: video Mbps that reached the decoder, per 5 s (a ring of 24)
	double ab_win[AB_MEASURE_SAMPLES] = {0};
	int ab_n = 0;
	double ab_bytes = 0, ab_next = 5000.0;
	double silence_ms = SILENCE_RIDE_OUT_MS; // silence=<s>: the ride-out (6 = v1.71, which reconnected at 6 s)
	for(int i = 1; i < argc; i++)
	{
		char *v = strchr(argv[i], '=');
		if(!v) continue;
		*v++ = 0;
		if(!strcmp(argv[i], "scenario")) name = v;
		else if(!strcmp(argv[i], "seed")) seed = strtoull(v, NULL, 10);
		else if(!strcmp(argv[i], "recovery")) recovery = atoi(v);
		else if(!strcmp(argv[i], "reref")) reref = atoi(v);
		else if(!strcmp(argv[i], "bitrate")) asked = atof(v);
		else if(!strcmp(argv[i], "fec")) fec_arg = v; // applied after the scenario's own
		else if(!strcmp(argv[i], "fps")) fps_arg = atof(v);
		else if(!strcmp(argv[i], "trace")) trace = v;
		else if(!strcmp(argv[i], "duration")) dur_override = atof(v) * 1000.0;
		else if(!strcmp(argv[i], "silence")) silence_ms = atof(v) * 1000.0;
		// climb=0: the PS5 as logged 4 Dec, which never climbs back after a cut
		else if(!strcmp(argv[i], "climb")) { if(atoi(v) == 0) climb_after = 1e18; }
		// timeline=1: also a sample every 5 s, as the engine's STATS line
		// (scripts/loss_replay.py feeds them to the auto refresh's watch)
		else if(!strcmp(argv[i], "timeline")) timeline = atoi(v);
		else if(!strcmp(argv[i], "loss")) loss_arg = atof(v);
		else if(!strcmp(argv[i], "run")) run_arg = atof(v);
		else if(!strcmp(argv[i], "jitter")) jitter_ms = atof(v);
		else if(!strcmp(argv[i], "spikes")) spikes = atoi(v);
		else if(!strcmp(argv[i], "cap")) cap_mbps = atof(v);
		else if(!strcmp(argv[i], "buffer")) buffer_ms = atof(v);
		else if(!strcmp(argv[i], "autobitrate")) autobitrate = atoi(v);
		else if(!strcmp(argv[i], "capat")) cap_from = atof(v) * 1000.0; // the cap starts then (s)
	}
	rng_state = seed * 0x9E3779B97F4A7C15ULL + 0x1234567ULL;
	if(trace ? !load_trace(trace) : !scenario(name))
	{
		printf("{\"error\":\"unknown scenario or unreadable trace\"}\n");
		return 2;
	}
	if(dur_override > 0) duration_ms = dur_override;
	if(fps_arg > 0) fps = fps_arg;
	if(fec_arg) fec_share = atof(fec_arg);
	if(loss_arg >= 0) base_loss = loss_arg;
	if(run_arg > 0) run_len = run_arg;
	if(spikes)
	{
		double t = uni(15000, 30000);
		while(t < duration_ms - 5000)
		{
			double d = uni(1000, 4000);
			if(!burst_at(t) && !burst_at(t + d)) add_burst(t, t + d, base_loss, uni(250, 450)), nspikes++;
			t += d + uni(15000, 30000);
		}
	}

	const double F = 1000.0 / fps;
	const int nframes = (int)(duration_ms / F);
	bool *intact = calloc((size_t)nframes, sizeof(bool)); // decoded with a sound reference chain
	int *ref = calloc((size_t)nframes, sizeof(int));
	static Episode ep[MAX_EPISODES];
	int nep = 0;
	bool in_episode = false;

	Ps5 ps = {.target_kbps = asked, .asked_kbps = asked};
	psrelay_cc_asked_kbps = (uint32_t)asked;
	psrelay_cc_target_kbps = (uint32_t)asked;
	psrelay_lossy_windows = 0;
	psrelay_lossy_run = 0;

	// Client state, named as in the engine.
	FrameHold fhold = {0};
	bool hold_broken = false, want_idr = false;
	double hold_since = 0, last_loss_ms = -1e9, last_idr_sent = -1e9;
	double hold_cap = recovery >= 2 ? HOLD_CAP_STRONG : HOLD_CAP_SMART;
	double loss_max = recovery >= 2 ? 0.12 : 0.05; // the engine's ci.packet_loss_max
	int last_good = -1;
	double last_arrival = 0;
	PictureWatch pwatch = {0};
	double last_in = 0, seen_at = 0, last_shown = 0; // last_video_in_ms, frames seen, last_shown_ms
	double reconnect_until = -1;                      // a reconnect is under way until then

	// Measurements.
	long packets = 0, packets_lost = 0, win_recv = 0, win_lost = 0;
	long reports = 0, reports_lossy = 0, reports_held = 0;
	int frames_lost = 0, shown_clean = 0, shown_damaged = 0, hidden = 0;
	int asks_mid_loss = 0, idr_asks = 0, idr_sent = 0, keyframes = 0, keyframes_lost = 0, fec_failures = 0;
	double freeze_start = -1, freeze_max = 0, hold_max = 0, smear = 0, smear_max = 0, freeze_ms = 0, smear_ms = 0;
	double next_report = 200.0, kbps_sum = 0, kbps_min = asked;
	double loss_time_ms = 0, idr_during_loss = 0, below_half_ms = 0;
	int reconnects = 0, idr_sent_starved = 0;
	long queue_lost = 0;
	double queue_max = 0;
	int late_lost = 0; // frames lost in the last third: did the stream settle?
	double blackout_ms = 0, starve_max = 0, starve_start = -1;
	// Silences (nothing at all for 3 s or more): frames back .. first intact frame.
	double silence_back = -1, after_silence_max = 0;
	int silences = 0;
	// Loss told to the PS5: from the first lossy report of a stretch (lossy
	// reports < 2 s apart) to the first one passed on. The longest wait.
	double lossy_stretch_start = -1, last_lossy_report = -1e9, report_wait_max = 0;
	bool stretch_told = false;
	// Mid-loss keyframe asks: the trouble (losses or damage < 1 s apart) began then.
	double trouble_start = -1, last_trouble = -1e9;
	// timeline=1: [seconds, PS5 target kbps, video Mbps, loss reports told, rtt ms] every 5 s
	enum { MAX_SAMPLES = 1024 };
	static double samples[MAX_SAMPLES][5];
	int nsamples = 0;
	double next_sample = 5000.0, sample_bytes = 0;

	for(int i = 0; i < nframes; i++)
	{
		double sent = i * F;
		if(reconnect_until >= 0)
		{
			// A reconnect: no picture until the new session's first keyframe.
			if(sent < reconnect_until)
			{
				blackout_ms += F;
				continue;
			}
			reconnect_until = -1;
			if(autobitrate)
			{
				double measured = 0;
				for(int k = 0; k < ab_n && k < AB_MEASURE_SAMPLES; k++)
					if(ab_win[k] > measured) measured = ab_win[k];
				double next = ps.asked_kbps - AB_STEP_KBPS;
				if(measured > 0)
					next = fmin(next, ceil(measured * AB_HEADROOM / AB_STEP_KBPS - 1e-9) * AB_STEP_KBPS);
				next = fmax(fmin(AB_FLOOR_KBPS, asked), fmin(asked, next));
				ps.asked_kbps = next;
				psrelay_cc_asked_kbps = (uint32_t)next;
				ab_n = 0;
				ab_bytes = 0;
				ab_next = sent + 5000.0;
			}
			ps.idr_due = sent; // a new session starts with a keyframe...
			ps.target_kbps = ps.asked_kbps; // ...at the rate asked for
			fhold = (FrameHold){0};
			pwatch = (PictureWatch){0};
			last_in = seen_at = last_shown = 0;
			silence_back = -1;
			last_loss_ms = -1e9;
		}
		if(burst_at(sent)) loss_time_ms += F;
		kbps_sum += ps.target_kbps;
		if(ps.target_kbps < kbps_min) kbps_min = ps.target_kbps;
		if(ps.target_kbps * 2 <= asked) below_half_ms += F;

		// --- the PS5 encodes frame i
		bool key = i == 0;
		if(ps.idr_due > 0 && ps.idr_due <= sent)
		{
			key = true;
			ps.idr_due = 0;
			ps.reref_due = 0;
		}
		ref[i] = i - 1;
		if(!key && ps.reref_due > 0 && ps.reref_due <= sent)
		{
			ref[i] = ps.reref_to; // refers back to the last frame the client had whole
			ps.reref_due = 0;
		}
		if(key) ref[i] = -1;
		double use_kbps = content_kbps > 0 && content_kbps < ps.target_kbps ? content_kbps : ps.target_kbps;
		double bytes = use_kbps * 1000.0 / 8.0 / fps * (key ? keyframe_mult : 1.0);
		sample_bytes += bytes;
		if(timeline && sent >= next_sample) // only then: rtt_at draws from the RNG
		{
			if(nsamples < MAX_SAMPLES)
			{
				double *s = samples[nsamples++];
				s[0] = next_sample / 1000.0; s[1] = ps.target_kbps; s[2] = sample_bytes * 8.0 / 5000.0 / 1000.0;
				s[3] = (double)reports_lossy; s[4] = rtt_at(sent);
			}
			sample_bytes = 0;
			next_sample += 5000.0;
		}
		int src = (int)ceil(bytes / PACKET_BYTES);
		int fec = (int)ceil(src * fec_share);
		int lost = 0;
		for(int p = 0; p < src + fec; p++)
		{
			double tp = sent + F * p / (src + fec);
			bool gone = packet_lost(tp);
			if(cap_mbps > 0 && tp >= cap_from && !gone && queue_drops(tp)) gone = true, queue_lost++;
			lost += gone;
		}
		packets += src + fec;
		packets_lost += lost;
		win_recv += src + fec - lost;
		win_lost += lost;
		bool whole = lost <= fec; // FEC repairs up to `fec` missing packets
		double qd = queue_delay_ms();
		if(qd > queue_max) queue_max = qd;
		double rtt = rtt_at(sent) + qd; // the queue delays the round trip as well (bufferbloat)
		double arrival = sent + rtt / 2.0 + qd / 2.0 + bytes * 8.0 / (link_mbps * 1000.0) + uni(0, 2.0);
		if(jitter_ms > 0) arrival += uni(0, jitter_ms);
		if(arrival < last_arrival) arrival = last_arrival;
		last_arrival = arrival;
		if(key)
		{
			keyframes++;
			if(!whole) keyframes_lost++;
		}

		// --- libchiaki's congestion reports, every 200 ms (real code)
		while(next_report <= arrival)
		{
			// libchiaki caps the loss it tells at packet_loss_max before PSRelay's
			// filter sees it (5%, 12% on Strong: the engine's ci.packet_loss_max)
			long win_total = win_recv + win_lost, capped = win_lost;
			if(win_total > 0 && (double)win_lost / win_total > loss_max) capped = (long)(win_total * loss_max);
			uint64_t told = psrelay_report_loss((uint64_t)(win_total - capped), (uint64_t)capped, (uint64_t)win_lost);
			reports++;
			if(win_lost * 100 > win_recv + win_lost)
			{
				if(next_report - last_lossy_report > 2000.0)
				{
					lossy_stretch_start = next_report;
					stretch_told = false;
				}
				last_lossy_report = next_report;
			}
			if(lossy_stretch_start >= 0 && !stretch_told)
			{
				double w = next_report - lossy_stretch_start;
				if(told) stretch_told = true;
				if(told && w > report_wait_max) report_wait_max = w;
			}
			if(told) reports_lossy++;
			else if(win_lost) reports_held++;
			double at_ps5 = next_report + rtt / 2.0;
			if(told)
			{
				ps.last_lossy_report = at_ps5;
				if(at_ps5 - ps.last_cut >= cut_gap)
				{
					ps.target_kbps = fmax(min_kbps, ps.target_kbps * 0.77);
					ps.last_cut = at_ps5;
					ps.cuts++;
				}
			}
			else if(at_ps5 - fmax(ps.last_lossy_report, fmax(ps.last_cut, ps.last_climb)) >= climb_after && ps.target_kbps < ps.asked_kbps)
			{
				ps.target_kbps = fmin(ps.asked_kbps, ps.target_kbps * 1.2);
				ps.last_climb = at_ps5;
				ps.climbs++;
			}
			psrelay_cc_target_kbps = (uint32_t)ps.target_kbps;
			win_recv = win_lost = 0;
			next_report += 200.0;
		}

		// --- the client receives it
		if(lost < src + fec)
		{
			if(seen_at > 0 && arrival - seen_at >= 3000.0)
			{
				silences++;
				silence_back = arrival;
			}
			seen_at = arrival; // libchiaki started receiving it (psrelay_frames_seen)
		}

		// render thread, ~every frame: the freeze check and keyframes while
		// nothing can be decoded (real picture_watch); a request goes out
		// from the decode thread at once, frame or not (request_idr_limited)
		{
			double now = arrival;
			int pw = picture_watch(&pwatch, now, last_in, seen_at, seen_at, last_shown, 6000.0, 15000.0, silence_ms);
			if(last_in > 0 && now - last_in > 1000.0)
			{
				if(starve_start < 0) starve_start = last_in;
				if(now - starve_start > starve_max) starve_max = now - starve_start;
			}
			if(pw == PW_RECONNECT)
			{
				reconnects++;
				reconnect_until = sent + reconnect_ms;
				if(in_episode) { ep[nep - 1].end = arrival; ep[nep - 1].healed_by = 3; in_episode = false; }
				continue;
			}
			if(pw == PW_ASK && now - last_idr_sent >= IDR_MIN_GAP_MS)
			{
				last_idr_sent = now;
				idr_sent++;
				idr_sent_starved++;
				ps.idr_due = now + rtt_at(now) / 2.0;
				if(in_episode && ep[nep - 1].first_ask == 0) ep[nep - 1].first_ask = now;
				if(now - last_loss_ms < 400.0) idr_during_loss++;
			}
		}
		if(!whole)
		{
			if(arrival - last_trouble > 1000.0) trouble_start = arrival;
			last_trouble = arrival;
			// video_sample_cb: a frame lost beyond repair
			frames_lost++;
			if(sent >= duration_ms * 2.0 / 3.0) late_lost++;
			intact[i] = false;
			if(arrival - last_loss_ms > 1000.0) fec_failures++;
			last_loss_ms = arrival;
			if(recovery > 0 && !hold_broken)
			{
				hold_since = arrival;
				hold_broken = true;
			}
			// libchiaki reports the corrupt frame; the PS5 can re-reference
			if(reref)
			{
				ps.reref_due = arrival + rtt_at(arrival) / 2.0;
				ps.reref_to = last_good;
			}
			if(!in_episode && nep < MAX_EPISODES)
			{
				ep[nep++] = (Episode){arrival, 0, 0, 0};
				in_episode = true;
			}
			continue;
		}
		intact[i] = key || (ref[i] >= 0 && intact[ref[i]]);
		bool damaged = !intact[i];
		last_in = last_shown = arrival; // video_sample_cb, then the render thread takes it
		if(autobitrate)
		{
			while(sent >= ab_next) // a STATS sample every 5 s; only those with pictures count
			{
				if(ab_bytes > 0) ab_win[ab_n++ % AB_MEASURE_SAMPLES] = ab_bytes * 8.0 / 5000.0;
				ab_bytes = 0;
				ab_next += 5000.0;
			}
			ab_bytes += bytes;
		}
		starve_start = -1;
		if(damaged)
		{
			if(arrival - last_trouble > 1000.0) trouble_start = arrival;
			last_trouble = arrival;
		}
		if(intact[i]) last_good = i;
		if(intact[i] && silence_back >= 0)
		{
			if(arrival - silence_back > after_silence_max) after_silence_max = arrival - silence_back;
			silence_back = -1;
		}
		if(damaged && !in_episode && nep < MAX_EPISODES)
		{
			ep[nep++] = (Episode){arrival, 0, 0, 0};
			in_episode = true;
		}
		if(intact[i] && in_episode)
		{
			ep[nep - 1].end = arrival;
			ep[nep - 1].healed_by = key ? 1 : 2;
			in_episode = false;
		}

		// decode thread: a keyframe asked for by the render thread goes out
		// (request_idr_limited: at most one every IDR_MIN_GAP_MS)
		if(want_idr)
		{
			want_idr = false;
			if(arrival - last_idr_sent >= IDR_MIN_GAP_MS)
			{
				last_idr_sent = arrival;
				idr_sent++;
				ps.idr_due = arrival + rtt_at(arrival) / 2.0;
				if(in_episode && ep[nep - 1].first_ask == 0) ep[nep - 1].first_ask = arrival;
				if(arrival - last_loss_ms < 400.0) idr_during_loss++;
			}
		}

		// render thread: Smart frame recovery (real hold_decide)
		bool hide = false;
		if(recovery > 0)
		{
			if(hold_broken)
			{
				if(!fhold.holding && !fhold.cap_spent)
				{
					fhold.holding = true;
					fhold.since = hold_since;
				}
				hold_broken = false;
			}
			bool ask;
			hide = hold_decide(&fhold, damaged, key, arrival, F, hold_cap, rtt, last_loss_ms, &ask);
			if(ask)
			{
				idr_asks++;
				// mid-loss, and less than HOLD_IDR_LOSING (700 ms since v1.84;
				// was 1 s) into the trouble (losses or damage less than 1 s
				// apart, clean frames or not)
				if(arrival - last_loss_ms <= 400.0 && arrival - trouble_start < HOLD_IDR_LOSING) asks_mid_loss++;
				want_idr = true;
			}
		}
		if(hide)
		{
			hidden++;
			if(freeze_start < 0) freeze_start = arrival;
			if(arrival - fhold.since > hold_max) hold_max = arrival - fhold.since;
		}
		else
		{
			// the last good picture stayed up from the first hidden frame's
			// arrival until this one replaced it
			if(freeze_start >= 0)
			{
				double d = arrival - freeze_start;
				freeze_ms += d;
				if(d > freeze_max) freeze_max = d;
				freeze_start = -1;
			}
			if(damaged)
			{
				shown_damaged++;
				smear += F;
				smear_ms += F;
				if(smear > smear_max) smear_max = smear;
			}
			else
			{
				shown_clean++;
				smear = 0;
			}
		}
	}

	// Recovery times: from the first damage to the first intact frame.
	double *rec = malloc(sizeof(double) * (size_t)(nep + 1)), *ask_after = malloc(sizeof(double) * (size_t)(nep + 1));
	int nrec = 0, nask = 0, by_key = 0, by_reref = 0, open = 0, asked_eps = 0;
	double rec_max = 0;
	for(int e = 0; e < nep; e++)
	{
		if(ep[e].healed_by == 0) { open++; continue; }
		double d = ep[e].end - ep[e].start;
		rec[nrec++] = d;
		if(d > rec_max) rec_max = d;
		if(ep[e].healed_by == 1) by_key++; else by_reref++;
		if(ep[e].first_ask > 0)
		{
			asked_eps++;
			ask_after[nask++] = ep[e].first_ask - ep[e].start;
		}
	}
	double rec_p50 = pct(rec, nrec, 0.5), rec_p95 = pct(rec, nrec, 0.95), ask_p50 = pct(ask_after, nask, 0.5);

	printf("{\"scenario\":\"%s\",\"seed\":%llu,\"recovery\":%d,\"reref\":%d,\"duration_s\":%.0f,\"frames\":%d,"
			"\"bursts\":%d,\"loss_time_s\":%.1f,\"packet_loss\":%.5f,\"frames_lost\":%d,\"fec_failures\":%d,"
			"\"episodes\":%d,\"episodes_open\":%d,\"healed_by_keyframe\":%d,\"healed_by_reref\":%d,"
			"\"recovery_p50_ms\":%.1f,\"recovery_p95_ms\":%.1f,\"recovery_max_ms\":%.1f,"
			"\"episodes_with_keyframe_ask\":%d,\"keyframe_ask_after_p50_ms\":%.1f,"
			"\"idr_asks\":%d,\"idr_asks_mid_loss\":%d,\"idr_sent\":%d,\"idr_sent_mid_loss\":%.0f,\"keyframes\":%d,\"keyframes_lost\":%d,"
			"\"shown_clean\":%d,\"shown_damaged\":%d,\"hidden\":%d,\"freeze_s\":%.2f,\"freeze_max_ms\":%.1f,\"hold_max_ms\":%.1f,"
			"\"smear_s\":%.2f,\"smear_max_ms\":%.1f,"
			"\"asked_mbps\":%.1f,\"end_mbps\":%.2f,\"min_mbps\":%.2f,\"mean_mbps\":%.2f,\"below_half_s\":%.1f,\"cuts\":%d,\"climbs\":%d,"
			"\"reports\":%ld,\"reports_lossy\":%ld,\"reports_held\":%ld,\"hold_cap_ms\":%.0f,"
			"\"report_wait_max_ms\":%.0f,\"reconnects\":%d,\"blackout_s\":%.1f,\"starve_max_ms\":%.0f,\"idr_sent_starved\":%d,\"silences\":%d,\"after_silence_max_ms\":%.0f,\"fps\":%.0f,"
			"\"queue_lost\":%ld,\"queue_max_ms\":%.0f,\"late_frames_lost\":%d,\"rtt_spikes\":%d",
			trace ? "trace" : name, (unsigned long long)seed, recovery, reref, duration_ms / 1000.0, nframes,
			nbursts, loss_time_ms / 1000.0, packets ? (double)packets_lost / packets : 0.0, frames_lost, fec_failures,
			nep, open, by_key, by_reref, rec_p50, rec_p95, rec_max, asked_eps, ask_p50,
			idr_asks, asks_mid_loss, idr_sent, idr_during_loss, keyframes, keyframes_lost,
			shown_clean, shown_damaged, hidden, freeze_ms / 1000.0, freeze_max, hold_max, smear_ms / 1000.0, smear_max,
			asked / 1000.0, ps.target_kbps / 1000.0, kbps_min / 1000.0, nframes ? kbps_sum / nframes / 1000.0 : 0.0, below_half_ms / 1000.0, ps.cuts, ps.climbs,
			reports, reports_lossy, reports_held, recovery > 0 ? hold_cap : 0.0,
			report_wait_max, reconnects, blackout_ms / 1000.0, starve_max, idr_sent_starved, silences, after_silence_max, fps,
			queue_lost, queue_max, late_lost, nspikes);
	if(timeline)
	{
		printf(",\"timeline\":[");
		for(int k = 0; k < nsamples; k++)
			printf("%s[%.0f,%.0f,%.2f,%.0f,%.1f]", k ? "," : "", samples[k][0], samples[k][1], samples[k][2], samples[k][3], samples[k][4]);
		printf("]");
	}
	printf("}\n");
	free(intact); free(ref); free(rec); free(ask_after);
	return 0;
}
