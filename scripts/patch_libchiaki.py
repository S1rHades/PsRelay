"""PSRelay's changes to libchiaki's PSN connection code (applied at engine build).

Why (from a user's engine log, PS5 in another house, another Remote Play app
working from the same laptop): requests to Sony's PSN servers kept hanging until libchiaki's
limit ran out, at nearly every step, even with 30 s allowed. libchiaki keeps
connections to Sony open and reuses them; a kept-open connection that has
silently died (routers, mobile networks, some ISPs' filtering) makes the next
request hang until it times out, and libchiaki never retries.

So every request to Sony (not the push-notification websocket) now:
  - is retried up to 3 times, and a retry always uses a fresh connection
  - gives up on a stalled attempt after 6 s, then 9 s, then 12 s, instead of
    waiting out one long timeout (Sony normally answers in under a second)
  - uses IPv4 (a half-working IPv6 route can stall connections)
  - doesn't hang on certificate revocation checks Windows can't complete
    (best effort; the certificate itself is still fully verified)

It also keeps a failed PSN registration reported as a failure: libchiaki's
session thread overwrote "PSN regist failed" with "stopped" (CHECK_STOP),
so a one-off RUDP init failure looked like the user ending the stream and
was never retried. As an error, PSRelay's watchdog reconnects by itself.

And it gives the stream socket a 2 MB receive buffer instead of libchiaki's
100 KB (the Takion window it advertises to the console is unchanged). At
20-40 Mbps, 100 KB is about 20-40 ms of video: a keyframe burst arriving
while the receive thread is briefly descheduled overflows it, Windows drops
the packets, and the frame fails FEC and needs a new keyframe. A bigger
buffer only holds packets when the reader is behind, so it adds no latency.

    python scripts/patch_libchiaki.py <chiaki-ng source>
"""

import re
import sys
from pathlib import Path

HELPER = r'''
/* ---- PSRelay: resilient requests to Sony's PSN servers (scripts/patch_libchiaki.py) ---- */
/* resp_size: the call's reply length (cleared before a retry, so a reply cut
   off mid-way isn't glued to the next one), or NULL. is_post: a request that
   changes something at Sony (create/start a session, send a message): it is
   retried only when it can't have reached Sony: the connection never opened,
   or it stalled on a reused connection (the silently-dead kind this retry is
   for), never after a fresh connection that may have delivered it. */
static CURLcode psrelay_perform(CURL *curl, size_t *resp_size, int is_post)
{
    curl_easy_setopt(curl, CURLOPT_IPRESOLVE, (long)CURL_IPRESOLVE_V4);
#ifdef CURLSSLOPT_REVOKE_BEST_EFFORT
    curl_easy_setopt(curl, CURLOPT_SSL_OPTIONS, (long)CURLSSLOPT_REVOKE_BEST_EFFORT);
#endif
    CURLcode res = CURLE_OK;
    for(int attempt = 1; attempt <= 3; attempt++)
    {
        /* Sony answers in well under a second, so a first attempt that takes
           longer is almost always a dead connection: give up on it early,
           and allow more time on each retry. */
        static const long connect_s[] = {0, 4L, 6L, 10L}, total_s[] = {0, 6L, 9L, 12L};
        curl_easy_setopt(curl, CURLOPT_CONNECTTIMEOUT, connect_s[attempt]);
        curl_easy_setopt(curl, CURLOPT_TIMEOUT, total_s[attempt]);
        if(attempt > 1)
        {
            /* never reuse a connection that may be the stalled one */
            curl_easy_setopt(curl, CURLOPT_FRESH_CONNECT, 1L);
            curl_easy_setopt(curl, CURLOPT_FORBID_REUSE, 1L);
            fprintf(stderr, "[psrelay] PSN request retry %d/3 after: %s\n", attempt, curl_easy_strerror(res));
        }
        if(resp_size)
            *resp_size = 0;
        res = curl_easy_perform( curl ); /* spaced: not rewritten below */
        int never_sent = res == CURLE_COULDNT_CONNECT || res == CURLE_COULDNT_RESOLVE_HOST || res == CURLE_SSL_CONNECT_ERROR;
        int retryable = never_sent || res == CURLE_OPERATION_TIMEDOUT || res == CURLE_SEND_ERROR
            || res == CURLE_RECV_ERROR || res == CURLE_GOT_NOTHING;
        if(!retryable)
            break;
        if(is_post && !never_sent)
        {
            long new_conns = 1;
            curl_easy_getinfo(curl, CURLINFO_NUM_CONNECTS, &new_conns);
            if(new_conns != 0) /* a fresh connection: Sony may have it already */
                break;
        }
    }
    return res;
}
/* ---- end PSRelay ---- */
'''

MARK = "psrelay_perform"


def patch(src: Path) -> int:
    p = src / "lib" / "src" / "remote" / "holepunch.c"
    text = p.read_text(encoding="utf-8")
    if MARK in text:
        print("libchiaki already patched")
        return 0
    inc = "#include <curl/curl.h>\n"
    assert inc in text, "curl include not found"
    text = text.replace(inc, inc + "#include <stdio.h>\n" + HELPER, 1)
    lines = text.split("\n")
    replaced = 0
    for i, line in enumerate(lines):
        if line.strip() == "res = curl_easy_perform(curl);":
            # Keep the long-lived push-notification websocket as it is.
            context = "\n".join(lines[max(0, i - 6):i])
            if "websocket_thread_func" in context:
                continue
            # This call's function: from its opening line to here.
            start = i
            while start > 0 and not (lines[start].startswith(("static ", "CHIAKI_EXPORT ")) and "(" in lines[start]):
                start -= 1
            body = "\n".join(lines[start:i])
            has_buf = "HttpResponseData response_data" in body and "CURLOPT_WRITEDATA, (void*)&response_data" in body
            is_post = "CURLOPT_POSTFIELDS" in body or "CURLOPT_CUSTOMREQUEST" in body
            lines[i] = line.replace("curl_easy_perform(curl)",
                                    f"psrelay_perform(curl, {'&response_data.size' if has_buf else 'NULL'}, {int(is_post)})")
            replaced += 1
    if replaced != 11:
        sys.exit(f"patch_libchiaki: expected 11 PSN requests, found {replaced}")
    p.write_text("\n".join(lines), encoding="utf-8")
    print(f"libchiaki: {replaced} PSN requests now retry on a fresh connection (IPv4, 6/9/12 s per attempt)")
    return replaced


DECODER_OLD = "	if(avcodec_open2(decoder->codec_context, decoder->av_codec, NULL) < 0)"
DECODER_NEW = """	/* PSRelay: open the decoder for lowest latency. FFmpeg's defaults can
	   use frame threading, which holds frames back to decode several in
	   parallel (up to a frame of delay per thread). Slice threading keeps
	   software decoding parallel within each frame (the PS5 sends many
	   slices) with no added delay; hardware decoding needs one thread. Two
	   extra hardware frames cover the newest picture waiting while the
	   previous one is still on screen. */
	decoder->codec_context->flags |= AV_CODEC_FLAG_LOW_DELAY;
	decoder->codec_context->thread_type = FF_THREAD_SLICE;
	if(decoder->hw_device_ctx)
	{
		decoder->codec_context->thread_count = 1;
		decoder->codec_context->extra_hw_frames = 2;
	}
	if(avcodec_open2(decoder->codec_context, decoder->av_codec, NULL) < 0)"""


def patch_decoder(src: Path) -> None:
    p = src / "lib" / "src" / "ffmpegdecoder.c"
    text = p.read_text(encoding="utf-8")
    if "PSRelay: open the decoder for lowest latency" in text:
        print("decoder already patched")
        return
    if text.count(DECODER_OLD) != 1:
        sys.exit("patch_libchiaki: avcodec_open2 not found in ffmpegdecoder.c")
    p.write_text(text.replace(DECODER_OLD, DECODER_NEW), encoding="utf-8")
    print("libchiaki: decoder opened for low latency (no frame threading)")


LOST_OLD = "		int32_t lost = video_receiver->frame_index_cur - next_frame_expected + 1;"
LOST_NEW = ("		/* PSRelay: count only frames not counted before. Measured from the last\n"
            "		   complete frame, every further failure while waiting for a keyframe\n"
            "		   recounted the whole range (seen: 4 million \"lost\" in one freeze). */\n"
            "		int32_t lost = (int32_t)(ChiakiSeqNum16)(video_receiver->frame_index_cur - video_receiver->frame_index_prev);\n"
            "		if(lost < 1 || lost > 1000)\n"
            "			lost = 1;")


def patch_lost(src: Path) -> None:
    p = src / "lib" / "src" / "videoreceiver.c"
    text = p.read_text(encoding="utf-8")
    if "PSRelay: count only frames not counted before" in text:
        print("lost-frame count already patched")
        return
    if text.count(LOST_OLD) != 1:
        sys.exit("patch_libchiaki: lost-frame count not found in videoreceiver.c")
    p.write_text(text.replace(LOST_OLD, LOST_NEW), encoding="utf-8")
    print("libchiaki: each lost frame counted once")


UPNP_OLD = "#define UPNP_DISCOVER_TIMEOUT_MS 7000"
UPNP_NEW = "#define UPNP_DISCOVER_TIMEOUT_MS 2500 /* PSRelay: was 7000; routers answer within 2 s or not at all */"


def patch_upnp(src: Path) -> None:
    p = src / "lib" / "src" / "remote" / "holepunch.c"
    text = p.read_text(encoding="utf-8")
    if UPNP_NEW in text:
        print("UPnP wait already shortened")
        return
    if text.count(UPNP_OLD) != 1:
        sys.exit("patch_libchiaki: UPnP timeout not found")
    p.write_text(text.replace(UPNP_OLD, UPNP_NEW), encoding="utf-8")
    print("libchiaki: UPnP router discovery waits 2.5 s at most")


REGIST_OLD = """		chiaki_regist_stop(&regist);
		chiaki_regist_fini(&regist);
		CHECK_STOP(quit);"""
# v1.71: a failed PSN registration is tried twice more, 1 s apart, on the same
# connection (each try starts its RUDP session again with INIT). 6 Dec 14:19:
# the PS5 answered the registration with an Ack where libchiaki expected its
# reply, the registration failed, and the whole PSN connect (25-60 s) had to
# be redone, after which the PS5 didn't answer at all.
REGIST_NEW = """		chiaki_regist_stop(&regist);
		chiaki_regist_fini(&regist);
		for(int psrelay_try = 1; psrelay_try <= 2 && session->quit_reason == CHIAKI_QUIT_REASON_PSN_REGIST_FAILED && !session->psn_regist_succeeded && psrelay_stop_asked_for != session; psrelay_try++)
		{
			/* PSRelay: try the registration again before giving up the PSN connection */
			CHIAKI_LOGW(session->log, "PSRelay: PSN registration failed, trying again (%d of 2)", psrelay_try);
			session->should_stop = false;
			session->quit_reason = CHIAKI_QUIT_REASON_NONE;
			chiaki_cond_timedwait(&session->state_cond, &session->state_mutex, 1000);
			if(session->should_stop)
				break;
			chiaki_regist_start(&regist, session->log, &info, regist_cb, session);
			chiaki_cond_timedwait_pred(&session->state_cond, &session->state_mutex, 10000, session_check_state_pred_regist, session);
			chiaki_regist_stop(&regist);
			chiaki_regist_fini(&regist);
		}
		if(session->quit_reason == CHIAKI_QUIT_REASON_PSN_REGIST_FAILED) /* PSRelay: keep the real reason */
			QUIT(quit);
		CHECK_STOP(quit);"""


# v2.16 (ponytail audit 4): a stop asked for by the app (chiaki_session_stop)
# is remembered apart from should_stop. Stopping cancels the registration, and
# libchiaki reports a cancel as PSN_REGIST_FAILED, so the retry above cleared
# the user's stop and registered again for up to 2 x (1 + 30) s; the engine's
# 9 s shutdown limit then exited without deleting the PSN session.
STOP_FLAG_DECL_OLD = "static void regist_cb(ChiakiRegistEvent *event, void *user);\n"
STOP_FLAG_DECL_NEW = ("static ChiakiSession *psrelay_stop_asked_for; /* PSRelay: the app asked this session to stop */\n"
                      + STOP_FLAG_DECL_OLD)
STOP_FLAG_SET_OLD = "\tsession->should_stop = true;\n\tchiaki_stop_pipe_stop(&session->stop_pipe);\n"
STOP_FLAG_SET_NEW = "\tsession->should_stop = true;\n\tpsrelay_stop_asked_for = session; /* PSRelay */\n\tchiaki_stop_pipe_stop(&session->stop_pipe);\n"
STOP_FLAG_RESET_OLD = ("CHIAKI_EXPORT ChiakiErrorCode chiaki_session_start(ChiakiSession *session)\n{\n")
STOP_FLAG_RESET_NEW = STOP_FLAG_RESET_OLD + ("\tif(psrelay_stop_asked_for == session) /* PSRelay: a new run of this session */\n"
                                             "\t\tpsrelay_stop_asked_for = NULL;\n")


def patch_session(src: Path) -> None:
    p = src / "lib" / "src" / "session.c"
    text = p.read_text(encoding="utf-8")
    if "psrelay_try" in text or REGIST_NEW in text:
        print("session.c already patched")
        return
    if text.count(REGIST_OLD) != 1:
        sys.exit("patch_libchiaki: PSN regist block not found in session.c")
    for old, what in ((STOP_FLAG_DECL_OLD, "regist_cb prototype"), (STOP_FLAG_SET_OLD, "chiaki_session_stop"),
                      (STOP_FLAG_RESET_OLD, "chiaki_session_start")):
        if text.count(old) != 1:
            sys.exit(f"patch_libchiaki: {what} not found in session.c")
    text = text.replace(STOP_FLAG_DECL_OLD, STOP_FLAG_DECL_NEW).replace(STOP_FLAG_SET_OLD, STOP_FLAG_SET_NEW)
    text = text.replace(STOP_FLAG_RESET_OLD, STOP_FLAG_RESET_NEW)
    p.write_text(text.replace(REGIST_OLD, REGIST_NEW), encoding="utf-8")
    print("libchiaki: a failed PSN registration is tried twice more, then reported as an error")


RCVBUF_OLD = "const int rcvbuf_val = takion->a_rwnd;"
# v1.71: 8 MB, as another Remote Play app uses (same laptop and PS5, 6 Dec),
# up from 2 MB: room for a keyframe burst while the receive thread is busy.
RCVBUF_NEW = "const int rcvbuf_val = 8 * 1024 * 1024; /* PSRelay: OS buffer, not the advertised a_rwnd */"


def patch_takion(src: Path) -> None:
    p = src / "lib" / "src" / "takion.c"
    text = p.read_text(encoding="utf-8")
    if RCVBUF_NEW in text:
        print("takion.c already patched")
        return
    if text.count(RCVBUF_OLD) != 2:
        sys.exit("patch_libchiaki: expected 2 SO_RCVBUF settings in takion.c")
    p.write_text(text.replace(RCVBUF_OLD, RCVBUF_NEW), encoding="utf-8")
    print("libchiaki: 8 MB stream receive buffer")


# The PS5's own bitrate target. The console sends CONNECTIONQUALITY reports
# carrying the rate its encoder is aiming for; libchiaki only logged them at
# verbose level. Kept so the engine can show it and the stream summary can
# tell a PS5 that lowered its target (2 Dec: stuck at ~11 Mbps for 21 minutes
# with no loss) from a scene that simply needs little data.
QUALITY_H_OLD = "	double measured_bitrate;\n} ChiakiStreamConnection;"
QUALITY_H_NEW = ("	double measured_bitrate;\n"
                 "	/* PSRelay: the PS5's latest CONNECTIONQUALITY report (0 until the first) */\n"
                 "	uint32_t psrelay_target_bitrate;\n"
                 "	double psrelay_quality_rtt;\n"
                 "	uint64_t psrelay_quality_reports;\n"
                 "} ChiakiStreamConnection;")
QUALITY_C_OLD = "		tkproto_ConnectionQualityPayload q = msg.connection_quality_payload;\n"
QUALITY_C_NEW = (QUALITY_C_OLD +
                 "		if(q.has_target_bitrate) /* PSRelay */\n"
                 "		{\n"
                 "			stream_connection->psrelay_target_bitrate = q.target_bitrate;\n"
                 "			psrelay_cc_target_kbps = q.target_bitrate > 1000000u ? q.target_bitrate / 1000u : q.target_bitrate;\n"
                 "		}\n"
                 "		if(q.has_rtt)\n"
                 "			stream_connection->psrelay_quality_rtt = q.rtt;\n"
                 "		stream_connection->psrelay_quality_reports++;\n")

# Two experiment switches (off unless the engine sets them; see the engine's
# exp_launch_rtt_ms / exp_start_bitrate): what the PS5 is told at the start
# may make it cap the rate lower than another app gets (~30 vs ~38 Mbps at 40).
LAUNCH_OLD = "	launch_spec.rtt = session->rtt_us / 1000;"
LAUNCH_NEW = ("	psrelay_cc_asked_kbps = session->connect_info.video_profile.bitrate; /* PSRelay: the loss reports' floor */\n"
              "	psrelay_cc_target_kbps = 0;\n"
              "	launch_spec.rtt = psrelay_launch_rtt_ms > 0 ? (unsigned)psrelay_launch_rtt_ms : session->rtt_us / 1000; /* PSRelay experiment */\n"
              "	CHIAKI_LOGI(stream_connection->log, \"PSRelay: launch spec bwKbpsSent=%u mtu=%u rtt=%u (measured rtt %u ms)\",\n"
              "		(unsigned)session->connect_info.video_profile.bitrate, (unsigned)session->mtu_in, (unsigned)launch_spec.rtt, (unsigned)(session->rtt_us / 1000));")
LAUNCH_DECL_OLD = "#include <chiaki/launchspec.h>\n"
LAUNCH_DECL_NEW = (LAUNCH_DECL_OLD + "int psrelay_launch_rtt_ms = 0; /* PSRelay experiment: 0 = libchiaki's measured RTT */\n"
                   "/* PSRelay: for the loss reports' floor (congestioncontrol.c) */\n"
                   "extern volatile uint32_t psrelay_cc_target_kbps;\n"
                   "extern volatile uint32_t psrelay_cc_asked_kbps;\n")

START_OLD = ("		uint8_t bitrate[4] = { 0 };\n"
             "		uint8_t bitrate_enc[4] = { 0 };")
START_NEW = ("		uint8_t bitrate[4] = { 0 };\n"
             "		if(psrelay_start_bitrate) /* PSRelay experiment: the real rate (kbps, little-endian) instead of zeros */\n"
             "		{\n"
             "			uint32_t kbps = session->connect_info.video_profile.bitrate;\n"
             "			bitrate[0] = kbps & 0xff; bitrate[1] = (kbps >> 8) & 0xff; bitrate[2] = (kbps >> 16) & 0xff; bitrate[3] = (kbps >> 24) & 0xff;\n"
             "		}\n"
             "		uint8_t bitrate_enc[4] = { 0 };")
START_DECL_OLD = "#include <chiaki/ctrl.h>\n"
START_DECL_NEW = START_DECL_OLD + "int psrelay_start_bitrate = 0; /* PSRelay experiment: 0 = zeros, as libchiaki sends */\n"


def _replace_once(p: Path, old: str, new: str, what: str) -> str:
    text = p.read_text(encoding="utf-8")
    if text.count(old) != 1:
        sys.exit(f"patch_libchiaki: {what} not found in {p.name}")
    text = text.replace(old, new)
    p.write_text(text, encoding="utf-8")
    return text


def patch_quality(src: Path) -> None:
    h = src / "lib" / "include" / "chiaki" / "streamconnection.h"
    if "psrelay_target_bitrate" in h.read_text(encoding="utf-8"):
        print("connection quality already kept")
        return
    _replace_once(h, QUALITY_H_OLD, QUALITY_H_NEW, "end of ChiakiStreamConnection")
    c = src / "lib" / "src" / "streamconnection.c"
    _replace_once(c, QUALITY_C_OLD, QUALITY_C_NEW, "CONNECTIONQUALITY handler")
    _replace_once(c, LAUNCH_DECL_OLD, LAUNCH_DECL_NEW, "launchspec include")
    _replace_once(c, LAUNCH_OLD, LAUNCH_NEW, "launch spec rtt")
    ctrl = src / "lib" / "src" / "ctrl.c"
    _replace_once(ctrl, START_DECL_OLD, START_DECL_NEW, "ctrl include")
    _replace_once(ctrl, START_OLD, START_NEW, "RP-StartBitrate bytes")
    print("libchiaki: the PS5's bitrate target is kept; launch-spec experiment switches added (off)")



# Experiment (v1.71, off unless the engine's exp_bitrate_nudge is set): the
# Takion DEBUG message with a BITRATE option. takion.proto has
#   DebugOption { type = BITRATE; BitratePayload { bool toggle; float bitrate_change; } }
# and nothing documents what the PS5 does with it, or the unit of
# bitrate_change. It is the only message in the protocol that names a bitrate
# change, so the engine tries it (logging the PS5's target before and after)
# when the target has stayed low on a clean network: if one form works, the
# bitrate can climb back without a fresh session.
NUDGE_H_OLD = "CHIAKI_EXPORT ChiakiErrorCode stream_connection_send_idr_request(ChiakiStreamConnection *stream_connection);\n"
NUDGE_H_NEW = (NUDGE_H_OLD +
               "/* PSRelay experiment: Takion DEBUG / BITRATE (see scripts/patch_libchiaki.py) */\n"
               "CHIAKI_EXPORT ChiakiErrorCode psrelay_send_bitrate_debug(ChiakiStreamConnection *stream_connection, bool toggle, bool has_change, float change);\n")
NUDGE_C = r"""

/* PSRelay experiment: Takion DEBUG message with a BITRATE option. */
CHIAKI_EXPORT ChiakiErrorCode psrelay_send_bitrate_debug(ChiakiStreamConnection *stream_connection, bool toggle, bool has_change, float change)
{
	tkproto_TakionMessage msg = { 0 };
	msg.type = tkproto_TakionMessage_PayloadType_DEBUG;
	msg.has_debug_payload = true;
	msg.debug_payload.type = tkproto_DebugOption_Type_BITRATE;
	msg.debug_payload.has_bitrate = true;
	msg.debug_payload.bitrate.has_toggle = toggle;
	msg.debug_payload.bitrate.toggle = toggle;
	msg.debug_payload.bitrate.has_bitrate_change = has_change;
	msg.debug_payload.bitrate.bitrate_change = change;

	uint8_t buf[0x20];
	pb_ostream_t stream = pb_ostream_from_buffer(buf, sizeof(buf));
	if(!pb_encode(&stream, tkproto_TakionMessage_fields, &msg))
	{
		CHIAKI_LOGE(stream_connection->log, "PSRelay: bitrate debug message encoding failed");
		return CHIAKI_ERR_UNKNOWN;
	}
	CHIAKI_LOGI(stream_connection->log, "PSRelay: sent DEBUG/BITRATE toggle=%d change=%s%g", (int)toggle, has_change ? "" : "(none) ", (double)change);
	return chiaki_takion_send_message_data(&stream_connection->takion, 1, 2, buf, stream.bytes_written, NULL);
}
"""


def patch_bitrate_debug(src: Path) -> None:
    h = src / "lib" / "include" / "chiaki" / "streamconnection.h"
    if "psrelay_send_bitrate_debug" in h.read_text(encoding="utf-8"):
        print("bitrate debug message already added")
        return
    _replace_once(h, NUDGE_H_OLD, NUDGE_H_NEW, "IDR request declaration")
    c = src / "lib" / "src" / "streamconnection.c"
    c.write_text(c.read_text(encoding="utf-8") + NUDGE_C, encoding="utf-8")
    print("libchiaki: experimental DEBUG/BITRATE message added (sent only when the engine's experiment is on)")

# The connection test before the stream (Senkusha) sends 10 pings and waits
# up to 1 s for each answer. Through PSN only 3-8 of 10 came back (2 Dec logs),
# so each connect spent several seconds waiting out lost pings. 6 pings and
# 600 ms (PSN round trips seen: 90-240 ms) measure the same RTT in less time.
SENKUSHA_OLD = ("#define SENKUSHA_PING_COUNT_DEFAULT 10", "#define EXPECT_PONG_TIMEOUT_MS 1000")
SENKUSHA_NEW = ("#define SENKUSHA_PING_COUNT_DEFAULT 6 /* PSRelay: was 10 */",
                "#define EXPECT_PONG_TIMEOUT_MS 600 /* PSRelay: was 1000; PSN round trips are 90-240 ms */")


def patch_senkusha(src: Path) -> None:
    p = src / "lib" / "src" / "senkusha.c"
    if SENKUSHA_NEW[0] in p.read_text(encoding="utf-8"):
        print("senkusha already patched")
        return
    for old, new in zip(SENKUSHA_OLD, SENKUSHA_NEW):
        _replace_once(p, old, new, old.split()[1])
    print("libchiaki: connection test sends 6 pings, 600 ms each at most")


# Packet loss reported to the PS5 (2 Dec, v1.50). libchiaki counts sound
# packets by sequence number every 200 ms: lost = (newest - oldest) - received.
# When more arrived than the range spans (one late packet from the window
# before, or a duplicate), it reported the whole range as LOST instead of none,
# and a 16-bit wrap of the sequence counter made the range enormous. With
# little video moving (menus, a paused game) sound is most of the traffic, so
# one late packet reported 27-31% loss; the PS5 then cut its bitrate by about a
# quarter each time, from 37 down to 2 Mbps with no real loss at all.
PSTATS_OLD = ("uint64_t seq_diff = stats->seq_max - stats->seq_min; // overflow on purpose if max < min\n"
              "\tuint64_t seq_lost = stats->seq_received > seq_diff ? seq_diff : seq_diff - stats->seq_received;")
PSTATS_NEW = ("uint64_t seq_diff = (uint16_t)(stats->seq_max - stats->seq_min); /* PSRelay: 16-bit wrap */\n"
              "\tuint64_t seq_lost = stats->seq_received >= seq_diff ? 0 : seq_diff - stats->seq_received; /* PSRelay: was seq_diff (all lost) */")


def patch_packetstats(src: Path) -> None:
    p = src / "lib" / "src" / "packetstats.c"
    if "PSRelay: was seq_diff" in p.read_text(encoding="utf-8"):
        print("packet stats already patched")
        return
    _replace_once(p, PSTATS_OLD, PSTATS_NEW, "sequence loss count")
    print("libchiaki: late or duplicate sound packets no longer count as lost")


# Sound frames (3 Dec, v1.53). Each sound packet carries its new 10 ms frame
# plus backup (FEC) copies of the frames just before it. libchiaki handled the
# new frame first, and with fewer than 3 frames waiting it gave up on a missing
# earlier frame at once: Opus invented a replacement (concealment) and the real
# backup copy, next in the same packet, was thrown away as too late. A packet
# that was merely out of order lost its sound the same way. These drops never
# showed as underruns. Now:
#  - backup copies are handled before the new frame, so one lost packet costs nothing;
#  - a missing frame is waited for until 4 newer frames (40 ms) are in, never at once;
#  - room for 16 frames instead of 8, so waiting never pushes newer frames out;
#  - psrelay_audio_concealed / psrelay_audio_late count invented frames and real
#    frames that arrived after being invented (the engine logs both in STATS).
AREC_H_OLD = "\t} jitter_buffer[8];"
AREC_H_NEW = "\t} jitter_buffer[16]; /* PSRelay: was 8 */"
AREC_DEF_OLD = "#define CHIAKI_AUDIO_JITTER_BUFFER_SIZE 8\n"
AREC_DEF_NEW = ("#define CHIAKI_AUDIO_JITTER_BUFFER_SIZE 16 /* PSRelay: was 8 */\n"
                "#define PSRELAY_AUDIO_CONCEAL_WAIT 4 /* PSRelay: newer frames in before a missing one is invented */\n"
                "volatile long psrelay_audio_concealed, psrelay_audio_late;\n"
                "static ChiakiSeqNum16 psrelay_concealed_idx[16];\n"
                "static bool psrelay_concealed_set[16];\n"
                "static unsigned psrelay_concealed_n;\n")
AREC_LOOP_OLD = ("\tfor(size_t i = 0; i < source_units_count + fec_units_count; i++)\n"
                 "\t{\n"
                 "\t\tChiakiSeqNum16 frame_index;\n")
AREC_LOOP_NEW = ("\tfor(size_t j = 0; j < source_units_count + fec_units_count; j++)\n"
                 "\t{\n"
                 "\t\t/* PSRelay: backup copies of earlier frames first, then the new frames */\n"
                 "\t\tsize_t i = j < fec_units_count ? source_units_count + j : j - fec_units_count;\n"
                 "\t\tChiakiSeqNum16 frame_index;\n")
AREC_LATE_OLD = ("\t\t\tif(audio_receiver->next_frame_index_valid && chiaki_seq_num_16_lt(frame_index, audio_receiver->next_frame_index))\n"
                 "\t\t\t\tgoto unlock_and_exit;\n")
AREC_LATE_NEW = ("\t\t\tif(audio_receiver->next_frame_index_valid && chiaki_seq_num_16_lt(frame_index, audio_receiver->next_frame_index))\n"
                 "\t\t\t{\n"
                 "\t\t\t\tfor(int k = 0; k < 16; k++) /* PSRelay: the real frame came after it was invented */\n"
                 "\t\t\t\t\tif(psrelay_concealed_set[k] && psrelay_concealed_idx[k] == frame_index)\n"
                 "\t\t\t\t\t{\n"
                 "\t\t\t\t\t\tpsrelay_concealed_set[k] = false;\n"
                 "\t\t\t\t\t\tpsrelay_audio_late++;\n"
                 "\t\t\t\t\t}\n"
                 "\t\t\t\tgoto unlock_and_exit;\n"
                 "\t\t\t}\n")
AREC_WAIT_OLD = ("\t\t\t\t\tif(audio_receiver->jitter_buffer_count >= CHIAKI_AUDIO_JITTER_PREFILL)\n"
                 "\t\t\t\t\t{\n"
                 "\t\t\t\t\t\tChiakiSeqNum16 required_lookahead = audio_receiver->next_frame_index + CHIAKI_AUDIO_JITTER_PREFILL;\n"
                 "\t\t\t\t\t\tcan_conceal_loss = chiaki_seq_num_16_gt(audio_receiver->jitter_buffer[newest].frame_index, required_lookahead - 1);\n"
                 "\t\t\t\t\t}\n"
                 "\t\t\t\t\telse\n"
                 "\t\t\t\t\t{\n"
                 "\t\t\t\t\t\tcan_conceal_loss = true;\n"
                 "\t\t\t\t\t}\n")
AREC_WAIT_NEW = ("\t\t\t\t\t/* PSRelay: always wait for 4 newer frames (was: at once with fewer than 3 waiting) */\n"
                 "\t\t\t\t\tChiakiSeqNum16 required_lookahead = audio_receiver->next_frame_index + PSRELAY_AUDIO_CONCEAL_WAIT;\n"
                 "\t\t\t\t\tcan_conceal_loss = chiaki_seq_num_16_gt(audio_receiver->jitter_buffer[newest].frame_index, required_lookahead - 1);\n")
AREC_CONC_OLD = ("\t\t\t\tif(can_conceal_loss)\n"
                 "\t\t\t\t{\n")
AREC_CONC_NEW = ("\t\t\t\tif(can_conceal_loss)\n"
                 "\t\t\t\t{\n"
                 "\t\t\t\t\tpsrelay_audio_concealed++; /* PSRelay */\n"
                 "\t\t\t\t\tpsrelay_concealed_idx[psrelay_concealed_n % 16] = audio_receiver->next_frame_index;\n"
                 "\t\t\t\t\tpsrelay_concealed_set[psrelay_concealed_n % 16] = true;\n"
                 "\t\t\t\t\tpsrelay_concealed_n++;\n")


def patch_audio(src: Path) -> None:
    c = src / "lib" / "src" / "audioreceiver.c"
    if "PSRELAY_AUDIO_CONCEAL_WAIT" in c.read_text(encoding="utf-8"):
        print("sound frames already patched")
        return
    _replace_once(src / "lib" / "include" / "chiaki" / "audioreceiver.h", AREC_H_OLD, AREC_H_NEW, "jitter buffer size")
    for old, new, what in ((AREC_DEF_OLD, AREC_DEF_NEW, "jitter buffer define"),
                           (AREC_LOOP_OLD, AREC_LOOP_NEW, "sound unit loop"),
                           (AREC_LATE_OLD, AREC_LATE_NEW, "late frame check"),
                           (AREC_WAIT_OLD, AREC_WAIT_NEW, "concealment wait"),
                           (AREC_CONC_OLD, AREC_CONC_NEW, "concealment")):
        _replace_once(c, old, new, what)
    print("libchiaki: sound backup copies used before giving up on a frame; missing frames waited for 40 ms")


# Video (3 Dec, v1.55), found in a read-only audit and checked against the code.
#
# 1. Corrupt-frame reports to the PS5 repeated. libchiaki reports frames from
#    the last COMPLETE frame onward, and that only moves on success: after a
#    failed frame, the next frame's arrival reported the same frames again, and
#    while frames kept failing every new frame re-sent the same start with a
#    growing end. Now only frames not reported yet are reported.
VREC_HELPER_OLD = "static ChiakiErrorCode chiaki_video_receiver_flush_frame(ChiakiVideoReceiver *video_receiver);\n"
VREC_HELPER_NEW = VREC_HELPER_OLD + (
    "\n"
    "/* PSRelay: frames already reported to the PS5 as corrupt end here. Narrows\n"
    "   start..end to the frames not reported yet; false if there are none. Only a\n"
    "   start up to 1000 frames behind counts as a repeat: frame numbers wrap every\n"
    "   ~18 min at 60 fps, so a report after a long clean spell is always sent. */\n"
    "static ChiakiSeqNum16 psrelay_corrupt_end;\n"
    "static bool psrelay_corrupt_valid;\n"
    "static bool psrelay_unreported(ChiakiSeqNum16 *start, ChiakiSeqNum16 end)\n"
    "{\n"
    "\tif(psrelay_corrupt_valid && (ChiakiSeqNum16)(psrelay_corrupt_end - *start) < 1000)\n"
    "\t\t*start = (ChiakiSeqNum16)(psrelay_corrupt_end + 1);\n"
    "\tif(chiaki_seq_num_16_gt(*start, end))\n"
    "\t\treturn false;\n"
    "\tpsrelay_corrupt_end = end;\n"
    "\tpsrelay_corrupt_valid = true;\n"
    "\treturn true;\n"
    "}\n")
VREC_GAP_OLD = ("\t\t\tCHIAKI_LOGW(video_receiver->log, \"Detected missing or corrupt frame(s) from %d to %d\", next_frame_expected, (int)frame_index);\n"
                "\t\t\terr = stream_connection_send_corrupt_frame(&video_receiver->session->stream_connection, next_frame_expected, frame_index - 1);\n")
VREC_GAP_NEW = ("\t\t\tChiakiSeqNum16 psrelay_start = next_frame_expected; /* PSRelay: only frames not reported yet */\n"
                "\t\t\terr = CHIAKI_ERR_SUCCESS;\n"
                "\t\t\tif(psrelay_unreported(&psrelay_start, (ChiakiSeqNum16)(frame_index - 1)))\n"
                "\t\t\t{\n"
                "\t\t\t\tCHIAKI_LOGW(video_receiver->log, \"Detected missing or corrupt frame(s) from %d to %d\", psrelay_start, (int)frame_index);\n"
                "\t\t\t\terr = stream_connection_send_corrupt_frame(&video_receiver->session->stream_connection, psrelay_start, frame_index - 1);\n"
                "\t\t\t}\n")
VREC_INIT_OLD = "\tvideo_receiver->session = session;\n\tvideo_receiver->log = session->log;\n"
VREC_INIT_NEW = VREC_INIT_OLD + "\tpsrelay_corrupt_valid = false; /* PSRelay: a new session reports afresh */\n"
VREC_FEC_OLD ="\t\t\tstream_connection_send_corrupt_frame(&video_receiver->session->stream_connection, next_frame_expected, video_receiver->frame_index_cur);\n"
VREC_FEC_NEW = ("\t\t\tChiakiSeqNum16 psrelay_start = next_frame_expected; /* PSRelay: only frames not reported yet */\n"
                "\t\t\tif(psrelay_unreported(&psrelay_start, (ChiakiSeqNum16)video_receiver->frame_index_cur))\n"
                "\t\t\t\tstream_connection_send_corrupt_frame(&video_receiver->session->stream_connection, psrelay_start, video_receiver->frame_index_cur);\n")

# 2. Video packets that DID arrive were thrown away when the reorder queue
#    (64 packets, less than one 1080p frame) overflowed: after a long loss
#    burst, the packets waiting behind the gap were freed instead of passed on,
#    so FEC had less to rebuild the frame from than had arrived. Only the
#    overflow path changes; duplicates and too-old packets are still dropped.
RQ_H_OLD = "\tChiakiReorderQueueDropCb drop_cb;\n\tvoid *drop_cb_user;\n} ChiakiReorderQueue;"
RQ_H_NEW = ("\tChiakiReorderQueueDropCb drop_cb;\n\tvoid *drop_cb_user;\n"
            "\tChiakiReorderQueueDropCb psrelay_overflow_cb; /* PSRelay: set entries pushed out by overflow are handed here, not dropped */\n"
            "} ChiakiReorderQueue;")
RQ_INIT_OLD = "\tqueue->drop_cb = NULL;\n\tqueue->drop_cb_user = NULL;\n"
RQ_INIT_NEW = RQ_INIT_OLD + "\tqueue->psrelay_overflow_cb = NULL;\n"
RQ_OVER_OLD = ("\t\t\tif(entry->set && queue->drop_cb)\n"
               "\t\t\t\tqueue->drop_cb(queue->begin, entry->user, queue->drop_cb_user);\n"
               "\t\t\tqueue->begin = add(queue->begin, 1);\n")
RQ_OVER_NEW = ("\t\t\tif(entry->set && queue->psrelay_overflow_cb) /* PSRelay: hand on what arrived */\n"
               "\t\t\t\tqueue->psrelay_overflow_cb(queue->begin, entry->user, queue->drop_cb_user);\n"
               "\t\t\telse if(entry->set && queue->drop_cb)\n"
               "\t\t\t\tqueue->drop_cb(queue->begin, entry->user, queue->drop_cb_user);\n"
               "\t\t\tqueue->begin = add(queue->begin, 1);\n")
TAKION_OVER_OLD = ("\tTakionAVPacketEntry *entry = elem_user;\n"
                   "\tfree(entry->buf);\n"
                   "\tfree(entry);\n"
                   "}\n")
TAKION_OVER_NEW = TAKION_OVER_OLD + (
    "\n"
    "/* PSRelay: a packet pushed out of the full video queue had arrived: pass it on */\n"
    "static void takion_av_overflow(uint64_t seq_num, void *elem_user, void *cb_user)\n"
    "{\n"
    "\t(void)seq_num;\n"
    "\tChiakiTakion *takion = cb_user;\n"
    "\tTakionAVPacketEntry *entry = elem_user;\n"
    "\tif(takion->cb)\n"
    "\t{\n"
    "\t\tChiakiTakionEvent event = { 0 };\n"
    "\t\tevent.type = CHIAKI_TAKION_EVENT_TYPE_AV;\n"
    "\t\tevent.av = &entry->packet;\n"
    "\t\ttakion->cb(&event, takion->cb_user);\n"
    "\t}\n"
    "\tfree(entry->buf);\n"
    "\tfree(entry);\n"
    "}\n")
TAKION_SET_OLD = "\t\tchiaki_reorder_queue_set_drop_cb(queue, takion_av_drop, takion);\n"
TAKION_SET_NEW = TAKION_SET_OLD + "\t\tqueue->psrelay_overflow_cb = takion_av_overflow; /* PSRelay */\n"

# 3. The sound-packet counter (the loss the PS5 is told every 200 ms) was
#    updated without its lock while the report read and reset it.
PSEQ_OLD = ("\tstats->seq_received++;\n"
            "\tif(chiaki_seq_num_16_gt(seq_num, stats->seq_max))\n"
            "\t\tstats->seq_max = seq_num;\n")
PSEQ_NEW = ("\tchiaki_mutex_lock(&stats->mutex); /* PSRelay: the 200 ms report reads and resets these */\n"
            + PSEQ_OLD +
            "\tchiaki_mutex_unlock(&stats->mutex);\n")


def patch_video(src: Path) -> None:
    v = src / "lib" / "src" / "videoreceiver.c"
    if "psrelay_unreported" in v.read_text(encoding="utf-8"):
        print("video fixes already patched")
        return
    _replace_once(v, VREC_HELPER_OLD, VREC_HELPER_NEW, "video receiver prototype")
    _replace_once(v, VREC_INIT_OLD, VREC_INIT_NEW, "video receiver init")
    _replace_once(v, VREC_GAP_OLD, VREC_GAP_NEW, "missing-frame report")
    _replace_once(v, VREC_FEC_OLD, VREC_FEC_NEW, "FEC-failure report")
    _replace_once(src / "lib" / "include" / "chiaki" / "reorderqueue.h", RQ_H_OLD, RQ_H_NEW, "reorder queue struct")
    rq = src / "lib" / "src" / "reorderqueue.c"
    _replace_once(rq, RQ_INIT_OLD, RQ_INIT_NEW, "reorder queue init")
    _replace_once(rq, RQ_OVER_OLD, RQ_OVER_NEW, "reorder queue overflow")
    t = src / "lib" / "src" / "takion.c"
    _replace_once(t, TAKION_OVER_OLD, TAKION_OVER_NEW, "takion AV drop")
    _replace_once(t, TAKION_SET_OLD, TAKION_SET_NEW, "takion video queue setup")
    _replace_once(src / "lib" / "src" / "packetstats.c", PSEQ_OLD, PSEQ_NEW, "sound packet count")
    print("libchiaki: corrupt frames reported once; overflowed video packets passed on; sound count locked")


# Network (3 Dec, v1.56), from a second audit, checked against the code.
#
# 1. A frame sent with no error-correction (FEC) units gets a pretend one, so
#    the FEC maths has a slot. That unit can never arrive, and it was counted
#    as a lost packet in the loss report to the PS5 for every such frame (the
#    report the PS5 cuts the bitrate on). It's left out of the report now.
FP_H_OLD = "\tunsigned int units_fec_expected;\n"
FP_H_NEW = FP_H_OLD + "\tunsigned int psrelay_fec_phantom; /* PSRelay: 1 if units_fec_expected was padded from 0 */\n"
FP_ALLOC_OLD = ("\tif(frame_processor->units_fec_expected < 1)\n"
                "\t\tframe_processor->units_fec_expected = 1;\n")
FP_ALLOC_NEW = ("\tframe_processor->psrelay_fec_phantom = frame_processor->units_fec_expected < 1 ? 1 : 0; /* PSRelay */\n"
                + FP_ALLOC_OLD)
FP_REPORT_OLD = "\tuint64_t expected = frame_processor->units_source_expected + frame_processor->units_fec_expected;\n\tchiaki_packet_stats_push_generation"
FP_REPORT_NEW = ("\tuint64_t expected = frame_processor->units_source_expected + frame_processor->units_fec_expected\n"
                 "\t\t- frame_processor->psrelay_fec_phantom; /* PSRelay: the pretend FEC unit never comes */\n"
                 "\tif(received > expected) /* PSRelay: never a negative (huge) loss */\n"
                 "\t\texpected = received;\n"
                 "\tchiaki_packet_stats_push_generation")

# 2. The reorder wait (16 ms for a missing video packet) started when the
#    queue reached the gap, not when the packets behind it arrived: in a burst
#    several gaps cost 16 ms waits back to back, the queue backed up and whole
#    frames were dropped and reported, and the PS5 answers a run of reports by
#    lowering its bitrate for the rest of the stream (v1.60 tried libchiaki's
#    timing again and got exactly that). Each packet carries its arrival time
#    and a gap's wait starts at the first packet behind it. Packets that arrive
#    after their wait are counted, so the engine's STATS show whether waits
#    are too short.
TK_ENTRY_OLD = "\tChiakiTakionAVPacket packet;\n} TakionAVPacketEntry;"
TK_ENTRY_NEW = "\tChiakiTakionAVPacket packet;\n\tint64_t psrelay_arrived_us; /* PSRelay */\n} TakionAVPacketEntry;"
TK_STAMP_OLD = "\tentry->buf_size = buf_size;\n\tentry->packet = packet;\n\n\tchiaki_reorder_queue_push(queue, packet.packet_index, entry);\n"
TK_STAMP_NEW = ("\tentry->buf_size = buf_size;\n\tentry->packet = packet;\n"
                "\tentry->psrelay_arrived_us = chiaki_time_now_monotonic_us(); /* PSRelay */\n"
                "\n\tchiaki_reorder_queue_push(queue, packet.packet_index, entry);\n")
TK_STRUCT_OLD = "\tbool enable_dualsense;\n} ChiakiTakion;"
TK_STRUCT_NEW = ("\tbool enable_dualsense;\n"
                 "\tvolatile uint64_t psrelay_video_late; /* PSRelay: video packets that came after their reorder wait */\n"
                 "} ChiakiTakion;")
TK_GAP_FN_OLD = "/**\n * Pull and dispatch all in-order entries from the given AV queue."
TK_GAP_FN_NEW = (
    "/* PSRelay: a video packet that came after its reorder wait: counted, then passed on */\n"
    "static void takion_av_late(uint64_t seq_num, void *elem_user, void *cb_user)\n"
    "{\n"
    "\t((ChiakiTakion *)cb_user)->psrelay_video_late++;\n"
    "\ttakion_av_overflow(seq_num, elem_user, cb_user);\n"
    "}\n\n"
    "/* PSRelay: a gap is known from when the first packet behind it arrived */\n"
    "static int64_t psrelay_gap_since(ChiakiReorderQueue *queue, int64_t now)\n"
    "{\n"
    "\tfor(uint64_t i = 0; i < queue->count; i++)\n"
    "\t{\n"
    "\t\tuint64_t seq;\n"
    "\t\tvoid *user;\n"
    "\t\tif(chiaki_reorder_queue_peek(queue, i, &seq, &user))\n"
    "\t\t{\n"
    "\t\t\tint64_t t = ((TakionAVPacketEntry *)user)->psrelay_arrived_us;\n"
    "\t\t\treturn t > 0 && t <= now ? t : now;\n"
    "\t\t}\n"
    "\t}\n"
    "\treturn now;\n"
    "}\n\n" + TK_GAP_FN_OLD)
TK_NEWGAP_OLD = ("\t\t\t\t// A genuinely new gap appeared; start a fresh timeout window.\n"
                 "\t\t\t\t*head_wait_start_us = now;\n"
                 "\t\t\t\t*head_wait_seq_num = queue->begin;\n"
                 "\t\t\t\tbreak;\n")
TK_NEWGAP_NEW = ("\t\t\t\t// A genuinely new gap appeared; start a fresh timeout window.\n"
                 "\t\t\t\t*head_wait_start_us = psrelay_gap_since(queue, now); /* PSRelay: from when it was known */\n"
                 "\t\t\t\t*head_wait_seq_num = queue->begin;\n")
TK_FIRSTGAP_OLD = ("\t\tif(*head_wait_start_us == 0)\n"
                   "\t\t{\n"
                   "\t\t\t*head_wait_start_us = now;\n"
                   "\t\t\t*head_wait_seq_num = queue->begin;\n"
                   "\t\t\tbreak;\n"
                   "\t\t}\n")
TK_FIRSTGAP_NEW = ("\t\tif(*head_wait_start_us == 0)\n"
                   "\t\t{\n"
                   "\t\t\t*head_wait_start_us = psrelay_gap_since(queue, now); /* PSRelay: from when it was known */\n"
                   "\t\t\t*head_wait_seq_num = queue->begin;\n"
                   "\t\t}\n")

# 3. A video packet that came just after that wait gave up was freed, and its
#    frame counted it as lost in the report to the PS5 (and, if the frame was
#    still being built, error correction had one unit less). It's passed on
#    now: the receiver ignores packets of older frames and duplicate units.
RQ_H2_OLD = "\tChiakiReorderQueueDropCb psrelay_overflow_cb;"
RQ_H2_NEW = ("\tChiakiReorderQueueDropCb psrelay_late_cb; /* PSRelay: entries older than the queue start are handed here, not dropped */\n"
             + RQ_H2_OLD)
# peek() wrote through seq_num without a check, and libchiaki's own crypt
# re-check passes NULL: made safe for NULL.
RQ_PEEK_OLD = "\t*seq_num = seq_num_val;\n\t*user = entry->user;\n\treturn true;\n"
RQ_PEEK_NEW = ("\tif(seq_num) /* PSRelay: callers may pass NULL */\n\t\t*seq_num = seq_num_val;\n"
               "\tif(user)\n\t\t*user = entry->user;\n\treturn true;\n")
RQ_INIT2_OLD = "\tqueue->psrelay_overflow_cb = NULL;\n"
RQ_INIT2_NEW = RQ_INIT2_OLD + "\tqueue->psrelay_late_cb = NULL;\n"
RQ_LATE_OLD = "\tif(lt(seq_num, queue->begin))\n\t\tgoto drop_it;\n"
RQ_LATE_NEW = ("\tif(lt(seq_num, queue->begin))\n"
               "\t{\n"
               "\t\tif(queue->psrelay_late_cb) /* PSRelay: came after its wait: hand it on */\n"
               "\t\t{\n"
               "\t\t\tqueue->psrelay_late_cb(seq_num, user, queue->drop_cb_user);\n"
               "\t\t\treturn;\n"
               "\t\t}\n"
               "\t\tgoto drop_it;\n"
               "\t}\n")
TK_LATE_SET_OLD = "\t\tqueue->psrelay_overflow_cb = takion_av_overflow; /* PSRelay */\n"
TK_LATE_SET_NEW = TK_LATE_SET_OLD + "\t\tqueue->psrelay_late_cb = takion_av_late; /* PSRelay: late packets too, counted */\n"

# 4. A control message the PS5 resent (because our acknowledgement was lost)
#    was dropped as already delivered and never acknowledged again, so the PS5
#    kept resending it. It's acknowledged now.
TK_DACK_OLD = "\tchiaki_reorder_queue_push(&takion->data_queue, seq_num, entry);\n\ttakion_flush_data_queue(takion);\n"
TK_DACK_NEW = ("\tif(chiaki_seq_num_32_lt(seq_num, (ChiakiSeqNum32)takion->data_queue.begin)) /* PSRelay: a resend of one we have */\n"
               "\t\tchiaki_takion_send_message_data_ack(takion, (uint32_t)seq_num);\n"
               + TK_DACK_OLD)


def patch_net(src: Path) -> None:
    fp = src / "lib" / "src" / "frameprocessor.c"
    if "psrelay_fec_phantom" in fp.read_text(encoding="utf-8"):
        print("network fixes already patched")
        return
    _replace_once(src / "lib" / "include" / "chiaki" / "frameprocessor.h", FP_H_OLD, FP_H_NEW, "frame processor struct")
    _replace_once(fp, FP_ALLOC_OLD, FP_ALLOC_NEW, "pretend FEC unit")
    _replace_once(fp, FP_REPORT_OLD, FP_REPORT_NEW, "frame loss report")
    t = src / "lib" / "src" / "takion.c"
    _replace_once(src / "lib" / "include" / "chiaki" / "takion.h", TK_STRUCT_OLD, TK_STRUCT_NEW, "takion struct")
    _replace_once(t, TK_ENTRY_OLD, TK_ENTRY_NEW, "AV packet entry")
    _replace_once(t, TK_STAMP_OLD, TK_STAMP_NEW, "AV packet push")
    _replace_once(t, TK_GAP_FN_OLD, TK_GAP_FN_NEW, "AV queue flush")
    _replace_once(t, TK_NEWGAP_OLD, TK_NEWGAP_NEW, "new reorder gap")
    _replace_once(t, TK_FIRSTGAP_OLD, TK_FIRSTGAP_NEW, "first reorder gap")
    _replace_once(t, TK_LATE_SET_OLD, TK_LATE_SET_NEW, "video queue late packets")
    _replace_once(t, TK_DACK_OLD, TK_DACK_NEW, "data packet ack")
    _replace_once(src / "lib" / "include" / "chiaki" / "reorderqueue.h", RQ_H2_OLD, RQ_H2_NEW, "reorder queue late field")
    rq = src / "lib" / "src" / "reorderqueue.c"
    _replace_once(rq, RQ_INIT2_OLD, RQ_INIT2_NEW, "reorder queue late init")
    _replace_once(rq, RQ_LATE_OLD, RQ_LATE_NEW, "reorder queue late packet")
    _replace_once(rq, RQ_PEEK_OLD, RQ_PEEK_NEW, "reorder queue peek")
    print("libchiaki: no pretend FEC loss; reorder waits from arrival; late video packets passed on and counted; resent data acked")


# Live round trip (v1.60). libchiaki measures the round trip once, while
# connecting (senkusha), and never again: the engine's rtt_ms, the overlay,
# the Control Center and smart recovery's keyframe timing all used that one
# number for the whole stream. Every reliable message PSRelay sends (a
# heartbeat about once a second, corrupt-frame reports, keyframe requests) is
# acked by the PS5: time each one sent once and acked (a resent one can't be
# timed: Karn's rule) and keep a smoothed value, like TCP's SRTT (7/8 old,
# 1/8 new). 0 until the first sample.
SB_H_OLD = "\tChiakiMutex mutex;\n\tChiakiCond cond;\n\tbool should_stop;\n\tChiakiThread thread;\n} ChiakiTakionSendBuffer;"
SB_H_NEW = ("\tChiakiMutex mutex;\n\tChiakiCond cond;\n\tbool should_stop;\n\tChiakiThread thread;\n"
            "\tvolatile uint64_t psrelay_rtt_us; /* PSRelay: smoothed round trip from acks, 0 until measured */\n"
            "\tvolatile uint64_t psrelay_rtt_samples;\n"
            "} ChiakiTakionSendBuffer;")
SB_PKT_OLD = "\tuint64_t last_send_ms; // chiaki_time_now_monotonic_ms()\n"
SB_PKT_NEW = SB_PKT_OLD + "\tuint64_t psrelay_sent_us; /* PSRelay: first send, for the round trip */\n"
SB_INIT_OLD = "\tsend_buffer->packets_size = size;\n\tsend_buffer->packets_count = 0;\n"
SB_INIT_NEW = SB_INIT_OLD + "\tsend_buffer->psrelay_rtt_us = 0;\n\tsend_buffer->psrelay_rtt_samples = 0;\n"
SB_PUSH_OLD = "\tpacket->last_send_ms = chiaki_time_now_monotonic_ms();\n\tpacket->buf = buf;\n"
SB_PUSH_NEW = "\tpacket->psrelay_sent_us = chiaki_time_now_monotonic_us();\n\tpacket->last_send_ms = packet->psrelay_sent_us / 1000;\n\tpacket->buf = buf;\n"
SB_ACK_OLD = ("\t\t\tif(acked_seq_nums && acked_seq_nums_count)\n"
              "\t\t\t\tacked_seq_nums[(*acked_seq_nums_count)++] = send_buffer->packets[i].seq_num;\n")
SB_ACK_NEW = ("\t\t\t/* PSRelay: the packet acked by name, sent only once: a round-trip sample */\n"
              "\t\t\tif(send_buffer->packets[i].seq_num == seq_num && send_buffer->packets[i].tries == 0)\n"
              "\t\t\t{\n"
              "\t\t\t\tuint64_t psrelay_rtt = chiaki_time_now_monotonic_us() - send_buffer->packets[i].psrelay_sent_us;\n"
              "\t\t\t\tif(psrelay_rtt < 5000000)\n"
              "\t\t\t\t{\n"
              "\t\t\t\t\tuint64_t r = send_buffer->psrelay_rtt_us;\n"
              "\t\t\t\t\tsend_buffer->psrelay_rtt_us = r ? (r * 7 + psrelay_rtt) / 8 : psrelay_rtt;\n"
              "\t\t\t\t\tsend_buffer->psrelay_rtt_samples++;\n"
              "\t\t\t\t}\n"
              "\t\t\t}\n") + SB_ACK_OLD


def patch_rtt(src: Path) -> None:
    h = src / "lib" / "include" / "chiaki" / "takionsendbuffer.h"
    if "psrelay_rtt_us" in h.read_text(encoding="utf-8"):
        print("live round trip already patched")
        return
    _replace_once(h, SB_H_OLD, SB_H_NEW, "send buffer struct")
    c = src / "lib" / "src" / "takionsendbuffer.c"
    _replace_once(c, SB_PKT_OLD, SB_PKT_NEW, "send buffer packet")
    _replace_once(c, SB_INIT_OLD, SB_INIT_NEW, "send buffer init")
    _replace_once(c, SB_PUSH_OLD, SB_PUSH_NEW, "send buffer push")
    _replace_once(c, SB_ACK_OLD, SB_ACK_NEW, "send buffer ack")
    print("libchiaki: live round trip from acks")


# A PS5 waking from rest through PSN (3 Dec, 22:48): it joined the session
# after about 30 s, then needed longer than libchiaki's second 30 s wait to
# send its connection data, so the attempt failed; each retry then made a new
# session the waking console ignored. Another app, at the same time, waited it out.
# Each wait is 50 s now (the app allows 150 s for a PSN start), and every PSN
# notification is logged by name (never its contents) so a failure shows how
# far the console got.
HP_START_OLD = "#define SESSION_START_TIMEOUT_SEC 30"
HP_START_NEW = "#define SESSION_START_TIMEOUT_SEC 50 /* PSRelay: was 30; a PS5 waking from rest needs longer */"
HP_NOTIF_OLD = '            CHIAKI_LOGV(session->log, "Received notification of type %d", type);\n'
HP_NOTIF_NEW = ('            CHIAKI_LOGI(session->log, "PSN notification: %s", /* PSRelay: how far the console got */\n'
                '                type == NOTIFICATION_TYPE_SESSION_CREATED ? "session created"\n'
                '                : type == NOTIFICATION_TYPE_MEMBER_CREATED ? "PS5 joined"\n'
                '                : type == NOTIFICATION_TYPE_CUSTOM_DATA1_UPDATED ? "PS5 connection data"\n'
                '                : type == NOTIFICATION_TYPE_SESSION_MESSAGE_CREATED ? "session message"\n'
                '                : type == NOTIFICATION_TYPE_MEMBER_DELETED ? "member left"\n'
                '                : type == NOTIFICATION_TYPE_SESSION_DELETED ? "session deleted" : "other");\n')


def patch_psn_wait(src: Path) -> None:
    p = src / "lib" / "src" / "remote" / "holepunch.c"
    if HP_START_NEW in p.read_text(encoding="utf-8"):
        print("PSN start wait already patched")
        return
    _replace_once(p, HP_START_OLD, HP_START_NEW, "session start timeout")
    _replace_once(p, HP_NOTIF_OLD, HP_NOTIF_NEW, "notification log")
    print("libchiaki: PSN start waits 50 s per step; notifications logged")


# Remote Play through PSN on Android (v1.68), from chiaki-ng PR #854
# ("lib: Remote Play over PSN on Android"), Android-only:
#  - The local candidate address is the one the default route uses (a UDP
#    socket "connected" to a public address, then getsockname: no packet is
#    sent). getifaddrs()'s first running interface can be one that doesn't
#    reach the internet (a TV box's second network, a VPN).
#  - Candidate sockets are watched with poll(), as on Switch, not select():
#    select() can't take a descriptor number of 1024 or more (FD_SETSIZE), and
#    an Android app with a WebView has many open descriptors; port guessing
#    opens dozens more. (The CA bundle and chain-repair half of that PR is
#    CaBundle.kt plus patch_android_ca, v1.67/v1.78.)
ANDROID_INC_OLD = "#include <ifaddrs.h>\n#include <net/if.h>\n"
ANDROID_INC_NEW = ANDROID_INC_OLD + "#ifdef __ANDROID__\n#include <poll.h> /* PSRelay: PR #854 */\n#endif\n"
ANDROID_POLL_DEF_OLD = "#include <miniupnpc/miniupnpc.h>\n"
ANDROID_POLL_DEF_NEW = ANDROID_POLL_DEF_OLD + "#if defined(__SWITCH__) || defined(__ANDROID__)\n#define HOLEPUNCH_USE_POLL /* PSRelay: poll() on Android too (chiaki-ng PR #854) */\n#endif\n"
ANDROID_ADDR_OLD = """    if(getifaddrs(&local_addrs) != 0)
    {
        CHIAKI_LOGE(session->log, "Couldn't get local address");
        return CHIAKI_ERR_NETWORK;
    }"""
ANDROID_ADDR_NEW = """#ifdef __ANDROID__
    // PSRelay (chiaki-ng PR #854): the address the default route uses.
    {
        int probe = socket(AF_INET, SOCK_DGRAM, 0);
        struct sockaddr_in dst, src;
        socklen_t src_len = sizeof(src);
        memset(&dst, 0, sizeof(dst));
        dst.sin_family = AF_INET;
        dst.sin_port = htons(53);
        inet_pton(AF_INET, "1.1.1.1", &dst.sin_addr);
        bool found = probe >= 0 && connect(probe, (struct sockaddr *)&dst, sizeof(dst)) == 0
            && getsockname(probe, (struct sockaddr *)&src, &src_len) == 0
            && src.sin_addr.s_addr != htonl(INADDR_ANY)
            && inet_ntop(AF_INET, &src.sin_addr, local_console_candidate->addr, sizeof(local_console_candidate->addr));
        if(probe >= 0)
            close(probe);
        if(found)
        {
            CHIAKI_LOGI(session->log, "Using local address %s of the default route", local_console_candidate->addr);
            return CHIAKI_ERR_SUCCESS;
        }
        CHIAKI_LOGW(session->log, "Could not get the default route's address, falling back to the first interface");
    }
#endif
""" + ANDROID_ADDR_OLD


def patch_android_psn(src: Path) -> None:
    p = src / "lib" / "src" / "remote" / "holepunch.c"
    text = p.read_text(encoding="utf-8")
    if "HOLEPUNCH_USE_POLL" in text:
        print("Android PSN already patched")
        return
    _replace_once(p, ANDROID_INC_OLD, ANDROID_INC_NEW, "Android includes")
    _replace_once(p, ANDROID_POLL_DEF_OLD, ANDROID_POLL_DEF_NEW, "poll define")
    _replace_once(p, ANDROID_ADDR_OLD, ANDROID_ADDR_NEW, "local address")
    text = p.read_text(encoding="utf-8")
    starts = [i for i in range(len(text)) if text.startswith("static ChiakiErrorCode check_candidates(", i)]
    a = starts[-1]  # the definition (the first is the prototype)
    b = text.index("\n}\n", text.index("cleanup_sockets:", a)) + 3
    body = text[a:b]
    n = body.count("#ifdef __SWITCH__")
    if n != 5:
        sys.exit(f"patch_libchiaki: check_candidates has {n} Switch blocks, expected 5")
    body = body.replace("#ifdef __SWITCH__", "#ifdef HOLEPUNCH_USE_POLL")
    old_tv = "#if !defined(__SWITCH__)\n        struct timeval timeout;\n#endif"
    if body.count(old_tv) != 1:
        sys.exit("patch_libchiaki: timeval declaration not found")
    body = body.replace(old_tv, "#ifndef HOLEPUNCH_USE_POLL\n        struct timeval timeout;\n#endif")
    fd_decl = "#ifdef __ANDROID__\n    fd_set fds;\n#endif\n"
    if body.count(fd_decl) != 1:
        sys.exit("patch_libchiaki: Android fd_set not found")
    body = body.replace(fd_decl, "")
    e = body.index("#elif defined(__ANDROID__)\n        chiaki_socket_t maxfd = -1;")
    f = body.index("\n#else\n", e)
    body = body[:e] + body[f + 1:]
    # The select() branch raised a port-guessing socket's TTL back to 64 once it
    # answered; keep that on the poll() path.
    ttl_old = """                ready_sock = pollfds[pi].fd;
                break;"""
    ttl_new = """                ready_sock = pollfds[pi].fd;
#ifdef __ANDROID__
                if(ready_sock != session->ipv4_sock && ready_sock != session->ipv6_sock)
                {
                    int ttl = 64;
                    if(setsockopt(ready_sock, IPPROTO_IP, IP_TTL, (const CHIAKI_SOCKET_BUF_TYPE)&ttl, sizeof(ttl)) < 0)
                        CHIAKI_LOGW(session->log, "setsockopt(IP_TTL) failed with error " CHIAKI_SOCKET_ERROR_FMT, CHIAKI_SOCKET_ERROR_VALUE);
                }
#endif
                break;"""
    if body.count(ttl_old) != 1:
        sys.exit("patch_libchiaki: poll ready socket not found")
    body = body.replace(ttl_old, ttl_new)
    p.write_text(text[:a] + body + text[b:], encoding="utf-8")
    print("libchiaki: Android PSN uses the default route's address and poll()")


# Android: libcurl's CA bundle is set at run time (v1.78). v1.67 built curl
# with a fixed bundle path, /data/data/io.psrelay.tv/files/cacert.pem. That is
# only the app's files dir for Android's primary user: on a TV with more than
# one profile (Google TV), or wherever the files dir lives elsewhere, curl
# couldn't open it and every PSN connect failed at once with "Problem with the
# SSL CA cert (path? access rights?)" (curl 77; 7 Dec, v1.77 on the TV). Now
# every curl handle libchiaki makes (holepunch.c, aia.c, and PSRelay's own TLS
# check, which all include aia.h) reads the file CaBundle really wrote, from
# PSRELAY_CA_FILE, and curl has no built-in path (CURL_CA_BUNDLE=none).
CA_H_OLD = "#include <curl/curl.h>\n"
CA_H_NEW = CA_H_OLD + """
#ifdef __ANDROID__
/* PSRelay v1.78: the CA bundle CaBundle.kt wrote (its real path, set at run
   time), for every curl handle. A fixed build-time path broke on a TV whose
   app files aren't under /data/data (a second profile). */
#include <stdlib.h>
static inline CURL *psrelay_curl_easy_init(void)
{
	CURL *curl = curl_easy_init();
	const char *ca = getenv("PSRELAY_CA_FILE");
	if(curl && ca && ca[0])
		curl_easy_setopt(curl, CURLOPT_CAINFO, ca);
	return curl;
}
#define curl_easy_init psrelay_curl_easy_init
#endif
"""


# Where curl's CA file is, for chiaki-ng's certificate-chain repair (v1.79).
# Sony's push notification websocket leaves out its intermediate certificate:
# on Windows, Schannel fetches it itself; on Android, chiaki-ng repairs the
# chain (aia.c) from the CA file curl reports with CURLINFO_CAINFO. That is
# only curl's built-in path: none since v1.78 (unreadable on the TV before),
# so the repair had no trust store and the websocket failed every time
# ("Push notification websocket failed to open", 7 Dec, v1.78 on the TV).
# On Android it is now the file every handle really reads (PSRELAY_CA_FILE).
CAINFO_H_NEW = """
/* PSRelay v1.79: the CA file a curl handle reads. On Android that is
   PSRELAY_CA_FILE (see below); CURLINFO_CAINFO is only curl's built-in default,
   which there is none of. */
#include <stdlib.h>
static inline CURLcode psrelay_curl_cainfo(CURL *curl, const char **out)
{
#ifdef __ANDROID__
	const char *ca = getenv("PSRELAY_CA_FILE");
	if(ca && ca[0])
	{
		*out = ca;
		return CURLE_OK;
	}
#endif
	return curl_easy_getinfo(curl, CURLINFO_CAINFO, out);
}
"""
CAINFO_USES = [
    ("aia_openssl.c", "curl_easy_getinfo(connection, CURLINFO_CAINFO, &file)", "psrelay_curl_cainfo(connection, &file)"),
    ("remote/holepunch.c", "curl_easy_getinfo(curl, CURLINFO_CAINFO, &ca_path)", "psrelay_curl_cainfo(curl, &ca_path)"),
]
# And the websocket's own reason goes on screen: the line the app shows is
# the last error, "failed to open", which said nothing about why.
WS_ERR_DECL_OLD = '#include "../aia.h"\n'
WS_ERR_DECL_NEW = WS_ERR_DECL_OLD + "static char psrelay_ws_error[200]; /* PSRelay v1.79: why the websocket didn't open */\n"
WS_ERR_CLEAR_OLD = "    char ws_url[128] = {0};\n"
WS_ERR_CLEAR_NEW = "    psrelay_ws_error[0] = '\\0';\n" + WS_ERR_CLEAR_OLD
WS_ERR_HTTP_OLD = """            CHIAKI_LOGE(session->log, "websocket_thread_func: Connecting to push notification WebSocket %s failed with HTTP code %ld", ws_url, http_code);"""
WS_ERR_HTTP_NEW = WS_ERR_HTTP_OLD + """
            snprintf(psrelay_ws_error, sizeof(psrelay_ws_error), "HTTP %ld", http_code);"""
WS_ERR_CURL_OLD = """            CHIAKI_LOGE(session->log, "websocket_thread_func: Connecting to push notification WebSocket %s failed with CURL error %s", ws_url, curl_easy_strerror(res));"""
WS_ERR_CURL_NEW = WS_ERR_CURL_OLD + """
            long psrelay_verify = 0;
            curl_easy_getinfo(curl, CURLINFO_SSL_VERIFYRESULT, &psrelay_verify);
            snprintf(psrelay_ws_error, sizeof(psrelay_ws_error), "%s (curl %d, verify %ld)", curl_easy_strerror(res), (int)res, psrelay_verify);"""
WS_ERR_MSG_OLD = """        CHIAKI_LOGE(session->log, "chiaki_holepunch_session_create: Push notification websocket failed to open");"""
WS_ERR_MSG_NEW = """        CHIAKI_LOGE(session->log, "chiaki_holepunch_session_create: Push notification websocket failed to open: %s", psrelay_ws_error[0] ? psrelay_ws_error : "no reason logged");"""


def patch_cainfo(src: Path) -> None:
    h = src / "lib" / "src" / "aia.h"
    if "psrelay_curl_cainfo" in h.read_text(encoding="utf-8"):
        print("CA file lookup already patched")
        return
    _replace_once(h, CA_H_OLD, CA_H_OLD + CAINFO_H_NEW, "curl include")
    for f, old, new in CAINFO_USES:
        _replace_once(src / "lib" / "src" / f, old, new, "CURLINFO_CAINFO lookup")
    hp = src / "lib" / "src" / "remote" / "holepunch.c"
    _replace_once(hp, WS_ERR_DECL_OLD, WS_ERR_DECL_NEW, "aia include")
    _replace_once(hp, WS_ERR_CLEAR_OLD, WS_ERR_CLEAR_NEW, "websocket url")
    _replace_once(hp, WS_ERR_HTTP_OLD, WS_ERR_HTTP_NEW, "websocket HTTP error")
    _replace_once(hp, WS_ERR_CURL_OLD, WS_ERR_CURL_NEW, "websocket curl error")
    _replace_once(hp, WS_ERR_MSG_OLD, WS_ERR_MSG_NEW, "websocket failed to open")
    for f in ("remote/holepunch.c", "aia.c", "aia_openssl.c"):
        if "CURLINFO_CAINFO" in (src / "lib" / "src" / f).read_text(encoding="utf-8"):
            sys.exit(f"patch_libchiaki: {f} still asks curl for CURLINFO_CAINFO")
    print("libchiaki: chain repair reads the CA file curl really uses; the websocket's failure says why")


def patch_android_ca(src: Path) -> None:
    h = src / "lib" / "src" / "aia.h"
    if "psrelay_curl_easy_init" in h.read_text(encoding="utf-8"):
        print("Android CA bundle already patched")
        return
    _replace_once(h, CA_H_OLD, CA_H_NEW, "curl include")
    for f in ("remote/holepunch.c", "aia.c"):
        text = (src / "lib" / "src" / f).read_text(encoding="utf-8")
        if "aia.h\"" not in text:
            sys.exit(f"patch_libchiaki: {f} no longer includes aia.h, so its curl handles wouldn't get the CA bundle")
    print("libchiaki: Android curl handles read the CA bundle from PSRELAY_CA_FILE")


# Loss reports to the PS5 (4 Dec, v1.61). Every 200 ms libchiaki tells the
# PS5 how many packets arrived and how many were lost, and the PS5 sets its
# bitrate from that: a report with loss can cut it by about a quarter (x0.77
# in every logged cut), and it only climbs back, about +20% every 80 s or so,
# after minutes of reports with no loss at all (the logs, 28 Nov to 4 Dec).
# Two cuts that shouldn't have happened:
#  - v1.60, 4 Dec +78 s: a 2 s Wi-Fi hiccup, 38.8 -> 30.4 Mbps;
#  - the same run +327 s, in menus: ~35 packets per report, so 4-7 lost
#    packets read as 20% loss, 30.4 -> 23.3 Mbps.
# A blip like that is already handled where it matters (error correction,
# corrupt-frame reports and keyframes); it isn't congestion, and reporting it
# costs the rest of the stream a quarter of its bitrate. So a report carries
# loss only when it keeps going: more than 1% in 5 reports in a row (one
# second). Then the PS5 is told in full and backs off as it should; anything
# shorter is reported as no loss, which also lets its climb back start. The
# engine still shows the loss measured (control->packet_loss is set before).
#
# A floor (v1.64). 4 Dec 14:59: twice the Wi-Fi had lasting loss with the
# round trip up from 91 to ~130 ms (other traffic on the network) while the
# stream used only 9-13 Mbps of its 38.8 Mbps target. Every report carried
# loss, so the PS5 cut five times in 90 s (38.8 -> 9.1 Mbps), then again to
# 2.6 Mbps, and never climbed back. Cutting PSRelay's bitrate can't clear
# loss that comes from other traffic. So once the PS5's target is at or below
# half the bitrate asked for, lasting loss is held back too, unless it's
# severe (15% or more, the link really failing), which is still reported.
#
# A hard floor and a guarded climb (v1.69). The v1.64 floor still let 15%+
# bursts through, and each one cost another quarter: on a Wi-Fi with
# repeated bursts the target still walked down toward ~2 Mbps, where nothing
# but a fresh session brings it back (the PS5 doesn't climb from a deep cut,
# see TargetRecoveryWatch in psrelay/core/report.py). So:
#  - no loss at all is reported once another cut (x0.77) would take the
#    target below 30% of the bitrate asked for (12 Mbps at 40): the PS5's
#    target never goes below about 30%, however bad the bursts;
#  - while the target is below 90% of the asked bitrate (the PS5 has cut and
#    is, or should be, climbing back), loss has to last 2 s (10 reports in a
#    row), not 1 s, before it is told, so a short burst doesn't undo the climb.
# Between 30% and 50%, as in v1.64, only severe loss is reported.
#
# Lasting loss, counted over a sliding second (v1.71). Until v1.70 loss had
# to fill 5 reports in a row; one clean 200 ms report in between started the
# count again. 6 Dec 14:17 (PSN, 92 ms): Wi-Fi loss came on and off, report by
# report, for 15 s while it grew to 15% and fps fell from 30 to 11, and 38
# lossy reports were held back before one got through; by then most frames
# failed and the picture froze. Now loss is lasting when this report and 5 of
# the last 6 carry it (10 of the last 12 while the PS5 is below 90% of the
# asked rate): still a second (two) of loss, but one clean report in it no
# longer starts the count again. Not sooner than that: in the burst-loss
# replay, 3 of 5 (or telling 10%+ loss at once) cut the bitrate on everyday
# short Wi-Fi bursts down to the 30% floor (27.6 -> 12.8 Mbps).
# A lone blip still isn't told, and both floors stay as they were.
#
# The floor gives way to a bottleneck (v1.83). The network-impairment matrix
# (scripts/loss_replay.py MATRIX) puts a 10 Mbps cap under a 38.8 Mbps stream
# a minute in, as a download on the same line would: the hard floor held the
# PS5 at ~12.6 Mbps, above what the line carries, so every frame failed until
# the freeze check reconnected (twice, 7,600-10,800 frames lost). Now loss of
# 10% to 67% in every report for 5 s (25 reports in a row) is told even at the
# floors. Wi-Fi bursts have clean reports between them, FEC-sized random loss
# stays under 10%, and a cliff or blackout loses more than two thirds, so
# none of those builds the run, and the floor still holds for them (the
# replay's other scenarios are unchanged).
#
# v1.85: measured loss. libchiaki caps the loss it tells the PS5 at
# packet_loss_max (5%, 12% on Strong) BEFORE psrelay_report_loss sees it, so
# v1.83's 10% rule could never fire on a real PS5 (the replay fed it the raw
# loss). The filter now also gets the loss libchiaki measured (its
# control->packet_loss, before the cap) for the bottleneck run, and the upper
# bound is 85% (a 8 Mbps cap under a 13 Mbps stream loses ~50-70%). Everything
# else still reads the capped value, as before, so the soft floor's "15% or
# more" path stays out of reach on a real PS5, as it has been since v1.64; the
# replay now caps the same way.
CC_FN_OLD = "static void *congestion_control_thread_func(void *user)\n{\n"
CC_FN_NEW = (
    "/* PSRelay: the last 16 reports, newest in bit 0: 1 when it measured more\n"
    "   than 1% loss. One stream at a time; reset when it starts. */\n"
    "static unsigned psrelay_lossy_windows;\n"
    "/* PSRelay: lossy reports in a row (v1.83: a bottleneck's loss never stops) */\n"
    "static unsigned psrelay_lossy_run;\n"

    "static unsigned psrelay_bits(unsigned v, int n)\n"
    "{\n"
    "\tunsigned c = 0;\n"
    "\tfor(int i = 0; i < n; i++)\n"
    "\t\tc += (v >> i) & 1u;\n"
    "\treturn c;\n"
    "}\n"
    "/* PSRelay: reports with loss told as none (the engine's STATS loss_held) */\n"
    "volatile long psrelay_loss_held;\n"
    "/* PSRelay: the PS5's latest target and the bitrate asked for at launch\n"
    "   (kbps, set by streamconnection.c), and the reports that carried loss */\n"
    "volatile uint32_t psrelay_cc_target_kbps;\n"
    "volatile uint32_t psrelay_cc_asked_kbps;\n"
    "volatile long psrelay_loss_reported;\n"
    "\n"
    "/* PSRelay: the loss to tell the PS5 for this window: all of it once loss has\n"
    "   lasted a second (congestion), none for a blip. `lost` is what libchiaki\n"
    "   would tell, already capped at packet_loss_max (5%, 12% on Strong);\n"
    "   `measured` is the loss really measured (v1.85: the bottleneck rule). */\n"
    "static uint64_t psrelay_report_loss(uint64_t received, uint64_t lost, uint64_t measured)\n"
    "{\n"
    "\tuint64_t total = received + lost;\n"
    "\tpsrelay_lossy_windows = ((psrelay_lossy_windows << 1) | (total > 0 && lost * 100 > total ? 1u : 0u)) & 0xffffu;\n"
    "\t/* a bottleneck's loss: 10% or more measured in every report, while more\n"
    "\t   than 15% still gets through (not FEC-sized random loss, not a blackout) */\n"
    "\tpsrelay_lossy_run = total > 0 && measured * 10 >= total && measured * 20 < total * 17 ? psrelay_lossy_run + 1 : 0;\n"

    "\tuint64_t target = psrelay_cc_target_kbps, asked = psrelay_cc_asked_kbps;\n"
    "\tint known = target > 0 && asked > 0;\n"
    "\t/* lasting: this report and 5 of the last 6 carried loss (1 s, one clean\n"
    "\t   report allowed); while the PS5 is below 90% of the asked bitrate, 10 of\n"
    "\t   the last 12 (2 s) */\n"
    "\tint below = known && target * 10 < asked * 9;\n"
    "\tint lasting = below ? psrelay_bits(psrelay_lossy_windows, 12) >= 10 : psrelay_bits(psrelay_lossy_windows, 6) >= 5;\n"
    "\tif(lost * 100 > total && lasting)\n"
    "\t{\n"
    "\t\t/* the hard floor: never a cut (x0.77) that lands below 30% of the asked bitrate */\n"
    "\t\tint hard_floor = known && target * 77 < asked * 30;\n"
    "\t\t/* ...unless the link can't carry it: 10-85% loss in every report for 5 s */\n"
    "\t\tint bottleneck = psrelay_lossy_run >= 25;\n"
    "\t\tif(bottleneck)\n"
    "\t\t\thard_floor = 0;\n"
    "\t\t/* the soft floor: at or below half the asked bitrate, only severe loss */\n"
    "\t\tint at_half = known && target * 2 <= asked;\n"
    "\t\tif(!hard_floor && (!at_half || bottleneck || lost * 100 >= total * 15))\n"
    "\t\t{\n"
    "\t\t\tpsrelay_loss_reported++;\n"
    "\t\t\treturn lost;\n"
    "\t\t}\n"
    "\t}\n"
    "\tif(lost)\n"
    "\t\tpsrelay_loss_held++;\n"
    "\treturn 0;\n"
    "}\n\n" + CC_FN_OLD)
CC_GET_OLD = "\t\tpacket.received = (uint16_t)received;\n"
CC_GET_NEW = (
    "\t\t{\n"
    "\t\t\t/* PSRelay: a blip isn't congestion: only lasting loss is reported */\n"
    "\t\t\tuint64_t psrelay_sent = received + lost;\n"
    "\t\t\t/* the loss measured before the clamp above (v1.85) */\n"
    "\t\t\tuint64_t psrelay_measured = (uint64_t)(control->packet_loss * (double)psrelay_sent + 0.5);\n"
    "\t\t\tif(psrelay_measured < lost)\n"
    "\t\t\t\tpsrelay_measured = lost;\n"
    "\t\t\tlost = psrelay_report_loss(received, lost, psrelay_measured);\n"
    "\t\t\treceived = psrelay_sent - lost;\n"
    "\t\t}\n" + CC_GET_OLD)
CC_START_OLD = "\tcontrol->packet_loss = 0;\n"
CC_START_NEW = CC_START_OLD + "\tpsrelay_lossy_windows = 0; /* PSRelay */\n\tpsrelay_lossy_run = 0;\n\tpsrelay_loss_held = 0;\n\tpsrelay_loss_reported = 0;\n"


# Frames the PS5 is still sending (v1.71). A frame that FEC can't rebuild, or
# a P-frame whose reference is missing, never reaches the engine's video
# callback. 6 Dec 14:17 and 14:19: at 15% and then ~75% loss every frame
# failed, so the engine saw no video at all, asked for no keyframe and the
# freeze check took it for a dead link ("no video arriving") and reconnected
# after 6 s, while libchiaki logged a new frame every 33 ms. This counts each
# frame libchiaki starts to receive, whole or not.
FRAMES_OLD = ("\t\tvideo_receiver->frame_index_cur = frame_index;\n"
              "\t\terr = chiaki_frame_processor_alloc_frame(&video_receiver->frame_processor, packet);\n")
FRAMES_NEW = ("\t\tpsrelay_frames_seen++; /* PSRelay: a new frame started arriving */\n" + FRAMES_OLD)
FRAMES_DECL_OLD = "#include <chiaki/videoreceiver.h>\n"
FRAMES_DECL_NEW = (FRAMES_DECL_OLD + "/* PSRelay: frames the PS5 started sending, whole or not (the engine's freeze check) */\n"
                   "volatile long psrelay_frames_seen;\n")


def patch_frames_seen(src: Path) -> None:
    p = src / "lib" / "src" / "videoreceiver.c"
    if "psrelay_frames_seen" in p.read_text(encoding="utf-8"):
        print("frames seen already patched")
        return
    _replace_once(p, FRAMES_OLD, FRAMES_NEW, "frames seen")
    _replace_once(p, FRAMES_DECL_OLD, FRAMES_DECL_NEW, "frames seen declaration")
    print("libchiaki: counts every frame the PS5 starts sending (psrelay_frames_seen)")


def patch_congestion(src: Path) -> None:
    p = src / "lib" / "src" / "congestioncontrol.c"
    if "psrelay_report_loss" in p.read_text(encoding="utf-8"):
        print("loss reports already patched")
        return
    _replace_once(p, CC_FN_OLD, CC_FN_NEW, "congestion thread")
    _replace_once(p, CC_GET_OLD, CC_GET_NEW, "congestion report")
    _replace_once(p, CC_START_OLD, CC_START_NEW, "congestion start")
    print("libchiaki: only lasting loss (5 of 6 reports) is reported to the PS5, never below 30% of the asked bitrate unless the link can't carry it")


# Silence (v1.72). On 6 Dec the route to the PS5 blacked out about every
# 50-60 s for 7-16 s, stream or not; a reconnect costs 15-65 s, so the engine
# now keeps the session through up to 20 s of silence. Two things in libchiaki
# could end it sooner:
#  - a router on a flapping route can answer with "unreachable" (ICMP). On
#    Windows the next recv() on the UDP socket then fails (WSAECONNRESET,
#    WSAENETUNREACH...) and Takion's receive thread ended the session at once.
#    Those errors are now treated like a quiet socket, unless they last 30 s;
#  - the PSN control channel gave up after 10 s of receive errors; now 30 s.
SILENCE_RECV_OLD = ("	CHIAKI_SSIZET_TYPE received_sz = recv(takion->sock, buf, *buf_size, 0);\n"
                    "	if(received_sz <= 0)\n")
SILENCE_RECV_NEW = ("	CHIAKI_SSIZET_TYPE received_sz = recv(takion->sock, buf, *buf_size, 0);\n"
                    "	static uint64_t psrelay_unreach_since, psrelay_unreach_logged; /* PSRelay: a blacked-out route */\n"
                    "	if(received_sz < 0 && psrelay_net_unreachable())\n"
                    "	{\n"
                    "		uint64_t now = chiaki_time_now_monotonic_ms();\n"
                    "		if(!psrelay_unreach_since)\n"
                    "			psrelay_unreach_since = now;\n"
                    "		if(now - psrelay_unreach_since < 30000)\n"
                    "		{\n"
                    "			if(now - psrelay_unreach_logged >= 5000)\n"
                    "			{\n"
                    "				CHIAKI_LOGW(takion->log, \"PSRelay: the route to the console reports it unreachable (\" CHIAKI_SOCKET_ERROR_FMT \"): waiting for it to come back\", CHIAKI_SOCKET_ERROR_VALUE);\n"
                    "				psrelay_unreach_logged = now;\n"
                    "			}\n"
                    "			return CHIAKI_ERR_TIMEOUT;\n"
                    "		}\n"
                    "	}\n"
                    "	else if(received_sz > 0)\n"
                    "		psrelay_unreach_since = 0;\n"
                    "	if(received_sz <= 0)\n")
SILENCE_FN_OLD = "static ChiakiErrorCode takion_recv(ChiakiTakion *takion, uint8_t *buf, size_t *buf_size, uint64_t timeout_ms)\n{\n"
SILENCE_FN_NEW = ("/* PSRelay: an \"unreachable\" answer from a router (ICMP), not a broken socket */\n"
                  "static bool psrelay_net_unreachable(void)\n"
                  "{\n"
                  "#ifdef _WIN32\n"
                  "	int e = WSAGetLastError();\n"
                  "	return e == WSAECONNRESET || e == WSAENETRESET || e == WSAENETUNREACH || e == WSAEHOSTUNREACH || e == WSAECONNREFUSED;\n"
                  "#else\n"
                  "	return errno == ECONNREFUSED || errno == ENETUNREACH || errno == EHOSTUNREACH;\n"
                  "#endif\n"
                  "}\n\n" + SILENCE_FN_OLD)
SILENCE_CTRL_OLD = "#define CTRL_RUDP_ERROR_LIMIT_MS 10000"
SILENCE_CTRL_NEW = "#define CTRL_RUDP_ERROR_LIMIT_MS 30000 /* PSRelay: was 10 s; the engine rides out 20 s of silence */"


def patch_silence(src: Path) -> None:
    p = src / "lib" / "src" / "takion.c"
    if "psrelay_net_unreachable" in p.read_text(encoding="utf-8"):
        print("silence already patched")
        return
    _replace_once(p, SILENCE_FN_OLD, SILENCE_FN_NEW, "takion_recv")
    _replace_once(p, SILENCE_RECV_OLD, SILENCE_RECV_NEW, "takion recv")
    _replace_once(src / "lib" / "src" / "ctrl.c", SILENCE_CTRL_OLD, SILENCE_CTRL_NEW, "ctrl rudp error limit")
    print("libchiaki: a route that reports the console unreachable is waited out (30 s), PSN control errors too")


# ---------------------------------------------------------------------------
# Faster, steadier PSN connects (v1.73). From the 6 Dec PS5 tests over a link
# that blacks out for 7-16 s about once a minute: reconnects through PSN took
# 15-65 s.
# ---------------------------------------------------------------------------

# 1. The registration "Ack instead of expected reply" (6 Dec 14:19). libchiaki's
# chiaki_rudp_send_recv() sent its request again the moment any other message
# arrived. The PS5 acknowledges a request (a bare RUDP Ack) before its reply
# comes, so libchiaki took that Ack as a wrong answer and sent the request a
# second time, under a new message counter, while the PS5 was answering the
# first one; the registration then failed to read the answer and the whole PSN
# connect (25-60 s) had to be redone. Now a message that isn't the reply is
# put aside and the reply is waited for: a request is sent again only when
# nothing at all comes back in its window.
# And a request that gets no answer is no longer given up after 3 s (3 tries,
# 1 s each): opening the session (INIT, COOKIE) and the HTTP-style requests
# keep trying for 20 s, the length of blackout the stream rides out (v1.72),
# instead of failing the connect. The closing Ack -> FINISH keeps libchiaki's
# 3 tries (its failure is only a warning).
RUDP_FN_START = "CHIAKI_EXPORT ChiakiErrorCode chiaki_rudp_send_recv(RudpInstance *rudp, RudpMessage *message, uint8_t *buf, size_t buf_size, uint16_t remote_counter, RudpPacketType send_type, RudpPacketType recv_type, size_t min_data_size, size_t tries)\n{\n"
RUDP_FN_END = "static bool assign_submessage_to_message(RudpMessage *message)\n"
RUDP_FN_NEW = r"""/* PSRelay: is this message (or one inside it) the reply asked for? Leaves the
   reply itself in *message when it is. */
static bool psrelay_rudp_is_reply(RudpMessage *message, RudpPacketType recv_type)
{
    while(true)
    {
        bool match;
        switch(recv_type)
        {
            case INIT_RESPONSE: match = message->subtype == 0xD0; break;
            case COOKIE_RESPONSE: match = message->subtype == 0xA0; break;
            case CTRL_MESSAGE: match = (message->subtype & 0x0F) == 0x2 || (message->subtype & 0x0F) == 0x6; break;
            case FINISH: match = message->subtype == 0xC0; break;
            default: match = false; break;
        }
        if(match)
            return true;
        if(!assign_submessage_to_message(message))
            return false;
    }
}

/* PSRelay: how long one request is waited for with no reply at all before it
   is sent again (1, 1, 1, 2, 2, 3, 3, 4, 4 s...), and how long in all (20 s:
   a blackout of that length is ridden out, see patch_libchiaki.py). */
#define PSRELAY_RUDP_RIDE_OUT_MS 20000
static uint64_t psrelay_rudp_window_ms(size_t attempt)
{
    return attempt < 3 ? 1000 : attempt < 5 ? 2000 : attempt < 7 ? 3000 : 4000;
}

CHIAKI_EXPORT ChiakiErrorCode chiaki_rudp_send_recv(RudpInstance *rudp, RudpMessage *message, uint8_t *buf, size_t buf_size, uint16_t remote_counter, RudpPacketType send_type, RudpPacketType recv_type, size_t min_data_size, size_t tries)
{
    if(recv_type != INIT_RESPONSE && recv_type != COOKIE_RESPONSE && recv_type != CTRL_MESSAGE && recv_type != FINISH)
    {
        CHIAKI_LOGE(rudp->log, "Selected RudpPacketType 0x%04x to receive that is not supported by rudp send receive.", recv_type);
        return CHIAKI_ERR_INVALID_DATA;
    }
    /* the closing Ack -> FINISH keeps libchiaki's tries; the rest ride out silence */
    bool ride_out = send_type != ACK;
    uint64_t start = chiaki_time_now_monotonic_ms();
    size_t set_aside = 0;
    for(size_t attempt = 0; ; attempt++)
    {
        if(ride_out ? (attempt > 0 && chiaki_time_now_monotonic_ms() - start >= PSRELAY_RUDP_RIDE_OUT_MS) : attempt >= tries)
            break;
        if(attempt > 0)
            CHIAKI_LOGW(rudp->log, "PSRelay: no RUDP reply in %llu ms, sending again (try %zu)", (unsigned long long)psrelay_rudp_window_ms(attempt - 1), attempt + 1);
        ChiakiErrorCode err;
        switch(send_type)
        {
            case INIT_REQUEST:
                err = chiaki_rudp_send_init_message(rudp);
                break;
            case COOKIE_REQUEST:
                err = chiaki_rudp_send_cookie_message(rudp, buf, buf_size);
                break;
            case ACK:
                err = chiaki_rudp_send_ack_message(rudp, remote_counter);
                break;
            case SESSION_MESSAGE:
                err = chiaki_rudp_send_session_message(rudp, remote_counter, buf, buf_size);
                break;
            default:
                CHIAKI_LOGE(rudp->log, "Selected RudpPacketType 0x%04x to send that is not supported by rudp send receive.", send_type);
                return CHIAKI_ERR_INVALID_DATA;
        }
        (void)err; /* a failed send (a blackout) is waited out like a lost one */
        uint64_t sent = chiaki_time_now_monotonic_ms();
        uint64_t window = psrelay_rudp_window_ms(attempt);
        while(true)
        {
            uint64_t now = chiaki_time_now_monotonic_ms();
            if(now - sent >= window)
                break; /* nothing that answers it: send again */
            err = chiaki_rudp_stop_pipe_select_single(rudp, &rudp->stop_pipe, window - (now - sent));
            if(err == CHIAKI_ERR_TIMEOUT)
                break;
            if(err != CHIAKI_ERR_SUCCESS)
                return err; /* stopped (canceled) or a broken socket */
            err = chiaki_rudp_recv_only(rudp, 1500, message);
            if(err != CHIAKI_ERR_SUCCESS)
                continue; /* a runt or an ICMP error: keep listening */
            if(!psrelay_rudp_is_reply(message, recv_type))
            {
                /* e.g. the PS5's Ack of this request, ahead of its reply:
                   not a reason to send the request again */
                if(set_aside++ < 3)
                    CHIAKI_LOGI(rudp->log, "PSRelay: RUDP message of type 0x%04x (subtype 0x%02x) while waiting for the reply, still waiting", message->type, message->subtype);
                chiaki_rudp_message_pointers_free(message);
                continue;
            }
            if(message->data_size < min_data_size)
            {
                chiaki_rudp_message_pointers_free(message);
                CHIAKI_LOGE(rudp->log, "Received message with too small of data size");
                continue;
            }
            return CHIAKI_ERR_SUCCESS;
        }
    }
    CHIAKI_LOGE(rudp->log, "Could not receive correct RUDP message after %llu ms", (unsigned long long)(chiaki_time_now_monotonic_ms() - start));
    print_rudp_message_type(rudp, recv_type);
    return CHIAKI_ERR_INVALID_RESPONSE;
}

"""
RUDP_PROTO_OLD = "static bool assign_submessage_to_message(RudpMessage *message);\n"
RUDP_INC_OLD = "#define RUDP_EXPECT_TIMEOUT_MS 1000\n"
RUDP_INC_NEW = RUDP_INC_OLD + "#include <chiaki/time.h> /* PSRelay */\n"


def patch_rudp(src: Path) -> None:
    p = src / "lib" / "src" / "remote" / "rudp.c"
    text = p.read_text(encoding="utf-8")
    if "psrelay_rudp_is_reply" in text:
        print("RUDP replies already patched")
        return
    a = text.find(RUDP_FN_START)
    b = text.find(RUDP_FN_END, a + 1)
    if a < 0 or b < 0 or text.count(RUDP_FN_START) != 1:
        sys.exit("patch_libchiaki: chiaki_rudp_send_recv not found in rudp.c")
    if "Received unexpected RUDP message ... retrying" not in text[a:b]:
        sys.exit("patch_libchiaki: chiaki_rudp_send_recv isn't the expected v1.10.1 one")
    if text.count(RUDP_PROTO_OLD) != 1 or text.count(RUDP_INC_OLD) != 1:
        sys.exit("patch_libchiaki: rudp.c declarations not found")
    text = text[:a] + RUDP_FN_NEW + text[b:]
    text = text.replace(RUDP_INC_OLD, RUDP_INC_NEW)
    p.write_text(text, encoding="utf-8")
    print("libchiaki: RUDP waits for the reply past an Ack and rides out 20 s of silence")


# 2. The registration and the session request get time to ride out a blackout:
# libchiaki gave a PSN registration 10 s in all (v1.71's retries too), less
# than one 16 s blackout. 30 s now (each RUDP request rides out 20 s).
REGIST_WAIT_OLD = "chiaki_cond_timedwait_pred(&session->state_cond, &session->state_mutex, 10000, session_check_state_pred_regist, session);"
REGIST_WAIT_NEW = "chiaki_cond_timedwait_pred(&session->state_cond, &session->state_mutex, 30000, session_check_state_pred_regist, session); /* PSRelay: was 10 s */"

# 3. No 10 s wait before the data connection through PSN. After the control
# connection's login, libchiaki waited for the PS5's session id (10 s at
# most) before punching the data hole, but through PSN the PS5 sends its
# session id ("InvalidSessionId", answered with libchiaki's own id) only after
# the data hole is open: 6 Dec 14:17, login 32.62 s, data hole started 42.04 s.
# Every PSN connect lost those 10 s. Through PSN the login's success now ends
# that wait; the session id is still waited for after the data hole (5 s), as
# before.
CTRL_LOGIN_OLD = """			CHIAKI_LOGI(ctrl->session->log, "Ctrl received Login message: success");
			ctrl->login_pin_requested = false;
"""
CTRL_LOGIN_NEW = """			CHIAKI_LOGI(ctrl->session->log, "Ctrl received Login message: success");
			ctrl->login_pin_requested = false;
			/* PSRelay: through PSN the data connection can start now */
			chiaki_mutex_lock(&ctrl->session->state_mutex);
			psrelay_ctrl_login_ok = true;
			chiaki_mutex_unlock(&ctrl->session->state_mutex);
			chiaki_cond_broadcast(&ctrl->session->state_cond);
"""
CTRL_DECL_OLD = "static void ctrl_message_received_login(ChiakiCtrl *ctrl, uint8_t *payload, size_t payload_size);\n"
CTRL_DECL_NEW = CTRL_DECL_OLD + "/* PSRelay: the PS5 accepted the control connection's login (reset per session in session.c) */\nvolatile bool psrelay_ctrl_login_ok;\n"
SESSION_PRED_OLD = "static bool session_check_state_pred_pin(void *user)\n"
SESSION_PRED_NEW = """/* PSRelay: the first wait after the control connection starts. Through PSN
   the PS5 sends its session id only after the data hole is punched, so its
   login's success is enough to go on (libchiaki waited 10 s for nothing). */
extern volatile bool psrelay_ctrl_login_ok;
static bool session_check_state_pred_ctrl_start(void *user);
static bool psrelay_pred_ctrl_start_psn(void *user)
{
	ChiakiSession *session = user;
	return session_check_state_pred_ctrl_start(user) || (session->rudp && psrelay_ctrl_login_ok);
}

""" + SESSION_PRED_OLD
SESSION_CTRL_WAIT_OLD = """	err = chiaki_ctrl_start(&session->ctrl);
	if(err != CHIAKI_ERR_SUCCESS)
		QUIT(quit);

	err = chiaki_cond_timedwait_pred(&session->state_cond, &session->state_mutex, SESSION_EXPECT_CTRL_START_MS, session_check_state_pred_ctrl_start, session);
"""
SESSION_CTRL_WAIT_NEW = """	psrelay_ctrl_login_ok = false; /* PSRelay */
	err = chiaki_ctrl_start(&session->ctrl);
	if(err != CHIAKI_ERR_SUCCESS)
		QUIT(quit);

	err = chiaki_cond_timedwait_pred(&session->state_cond, &session->state_mutex, SESSION_EXPECT_CTRL_START_MS, psrelay_pred_ctrl_start_psn, session);
	if(session->rudp && psrelay_ctrl_login_ok && !session->ctrl_session_id_received)
		CHIAKI_LOGI(session->log, "PSRelay: logged in through PSN, opening the data connection without waiting for the session id");
"""

# 4. NAT keepalive between the data hole punch and the stream handshake, as
# another Remote Play app does. After the punch, libchiaki answered the PS5's follow-up
# checks for 1 s and then left the data socket alone until the stream's
# handshake (up to 5 s for the session id, more if the PS5 is slow): nothing
# kept the routers' mappings for that path fresh, and a check that came in
# late sat in the socket where the handshake would read it as a broken answer.
# Now a thread keeps answering the PS5's checks and, when the path has been
# quiet for a second, sends our last answer again, until the handshake starts.
HP_KA_FN_OLD = "CHIAKI_EXPORT void chiaki_holepunch_session_fini(Session* session)\n{\n"
HP_KA_FN_NEW = """/* ---- PSRelay: NAT keepalive on the data path until the stream handshake ---- */
static uint8_t psrelay_ka_req[88];
static bool psrelay_ka_have_req;
static Candidate psrelay_ka_cand;
static ChiakiThread psrelay_ka_thread;
static ChiakiStopPipe psrelay_ka_pipe;
static bool psrelay_ka_running;

static void *psrelay_ka_thread_func(void *user)
{
    Session *session = user;
    chiaki_socket_t sock = session->data_sock;
    uint64_t last_sent = chiaki_time_now_monotonic_ms();
    unsigned answered = 0, refreshed = 0, other = 0;
    while(true)
    {
        ChiakiErrorCode err = chiaki_stop_pipe_select_single(&psrelay_ka_pipe, sock, false, 250);
        if(err == CHIAKI_ERR_CANCELED)
            break;
        if(err == CHIAKI_ERR_SUCCESS)
        {
            uint8_t req[88];
            CHIAKI_SSIZET_TYPE len = recv(sock, (CHIAKI_SOCKET_BUF_TYPE) req, sizeof(req), 0);
            if(len == (CHIAKI_SSIZET_TYPE)sizeof(req) && ntohl(*(uint32_t*)req) == MSG_TYPE_REQ)
            {
                memcpy(psrelay_ka_req, req, sizeof(req));
                if(send_response_ps(session, req, &sock, &psrelay_ka_cand) == CHIAKI_ERR_SUCCESS)
                {
                    answered++;
                    last_sent = chiaki_time_now_monotonic_ms();
                }
            }
            else if(len > 0)
                other++;
        }
        else if(err != CHIAKI_ERR_TIMEOUT)
            break;
        if(psrelay_ka_have_req && chiaki_time_now_monotonic_ms() - last_sent >= 1000)
        {
            if(send_response_ps(session, psrelay_ka_req, &sock, &psrelay_ka_cand) == CHIAKI_ERR_SUCCESS)
                refreshed++;
            last_sent = chiaki_time_now_monotonic_ms();
        }
    }
    CHIAKI_LOGI(session->log, "PSRelay: data path kept open until the stream handshake: %u checks answered, %u refreshes, %u other packets", answered, refreshed, other);
    return NULL;
}

CHIAKI_EXPORT void psrelay_holepunch_keepalive_start(Session *session)
{
    if(psrelay_ka_running || !psrelay_ka_have_req || CHIAKI_SOCKET_IS_INVALID(session->data_sock))
        return;
    if(chiaki_stop_pipe_init(&psrelay_ka_pipe) != CHIAKI_ERR_SUCCESS)
        return;
    if(chiaki_thread_create(&psrelay_ka_thread, psrelay_ka_thread_func, session) != CHIAKI_ERR_SUCCESS)
    {
        chiaki_stop_pipe_fini(&psrelay_ka_pipe);
        return;
    }
    psrelay_ka_running = true;
}

CHIAKI_EXPORT void psrelay_holepunch_keepalive_stop(Session *session)
{
    (void)session;
    if(!psrelay_ka_running)
        return;
    chiaki_stop_pipe_stop(&psrelay_ka_pipe);
    chiaki_thread_join(&psrelay_ka_thread, NULL);
    chiaki_stop_pipe_fini(&psrelay_ka_pipe);
    psrelay_ka_running = false;
}

/* the next session (Android keeps the process) starts without this one's answer */
static void psrelay_holepunch_keepalive_forget(void)
{
    psrelay_ka_have_req = false;
}
/* ---- end PSRelay ---- */

""" + HP_KA_FN_OLD + "    psrelay_holepunch_keepalive_stop(session); /* PSRelay */\n    psrelay_holepunch_keepalive_forget();\n"
HP_KA_PROTO_OLD = "static ChiakiErrorCode send_response_ps(Session *session, uint8_t *req, chiaki_socket_t *sock,\n    Candidate *candidate);\n"
HP_KA_SENT_OLD = """        CHIAKI_LOGI(session->log, "Sent response to %s:%d", candidate->addr, candidate->port);
        return CHIAKI_ERR_SUCCESS;
}

/**
 * Sends a response buf for a given request buf from the console"""
HP_KA_SENT_NEW = """        CHIAKI_LOGI(session->log, "Sent response to %s:%d", candidate->addr, candidate->port);
        if(req != psrelay_ka_req) /* PSRelay: remembered for the keepalive */
        {
            memcpy(psrelay_ka_req, req, sizeof(psrelay_ka_req));
            if(candidate != &psrelay_ka_cand)
                psrelay_ka_cand = *candidate;
            psrelay_ka_have_req = true;
        }
        return CHIAKI_ERR_SUCCESS;
}

/**
 * Sends a response buf for a given request buf from the console"""
HP_KA_H_OLD = "CHIAKI_EXPORT chiaki_socket_t *chiaki_get_holepunch_sock(ChiakiHolepunchSession session, ChiakiHolepunchPortType type);\n"
HP_KA_H_NEW = HP_KA_H_OLD + ("/* PSRelay: keep the data path's NAT mappings fresh between the hole punch and the stream handshake */\n"
                             "CHIAKI_EXPORT void psrelay_holepunch_keepalive_start(ChiakiHolepunchSession session);\n"
                             "CHIAKI_EXPORT void psrelay_holepunch_keepalive_stop(ChiakiHolepunchSession session);\n")
SESSION_KA_START_OLD = """		CHIAKI_LOGI(session->log, ">> Punched hole for data connection!");
		data_sock = chiaki_get_holepunch_sock(session->holepunch_session, CHIAKI_HOLEPUNCH_PORT_TYPE_DATA);
"""
SESSION_KA_START_NEW = SESSION_KA_START_OLD + "		psrelay_holepunch_keepalive_start(session->holepunch_session); /* PSRelay */\n"
SESSION_KA_STOP_OLD = """#ifdef ENABLE_SENKUSHA
	CHIAKI_LOGI(session->log, "Starting Senkusha");
"""
SESSION_KA_STOP_NEW = """	if(session->holepunch_session) /* PSRelay: the handshake reads the data socket from here */
		psrelay_holepunch_keepalive_stop(session->holepunch_session);
""" + SESSION_KA_STOP_OLD
SESSION_KA_QUIT_OLD = "quit_ctrl:\n\tchiaki_ctrl_stop(&session->ctrl);\n"
SESSION_KA_QUIT_NEW = "quit_ctrl:\n\tif(session->holepunch_session) /* PSRelay */\n\t\tpsrelay_holepunch_keepalive_stop(session->holepunch_session);\n\tchiaki_ctrl_stop(&session->ctrl);\n"

# 5. Fewer round trips to Sony. libchiaki fetched the PSN session's state
# (http_check_session) after each session-create notification, after the
# session start and after our offer's ack, only to print it at verbose level:
# 3 blocking requests per connect (more when notifications repeat), each up to 27 s with the retries above when
# the route to Sony stalls (14:17: session create took 17 s). They're skipped.

# 6. Router discovery (UPnP) runs while PSN creates the session (engine and
# Android): 2.1 s saved on every connect. v1.47 tried that and a wake-up
# meant for one waiter could be taken by the other (libchiaki signals one
# waiter): both waits now wake every waiter, and each checks its own state.
HP_SIGNAL_OLD = "chiaki_cond_signal(&session->state_cond);"
HP_SIGNAL_NEW = "chiaki_cond_broadcast(&session->state_cond); /* PSRelay: UPnP and session create wait together */"


def patch_psn_connect(src: Path) -> None:
    hp = src / "lib" / "src" / "remote" / "holepunch.c"
    if "psrelay_holepunch_keepalive_start" in hp.read_text(encoding="utf-8"):
        print("PSN connect already patched")
        return
    text = hp.read_text(encoding="utf-8")
    lines = text.split("\n")
    calls = [i for i, l in enumerate(lines) if l.strip().startswith("http_check_session(session, ") and l.strip().endswith(");")]
    if len(calls) != 3:
        sys.exit(f"patch_libchiaki: expected 3 http_check_session calls in holepunch.c, found {len(calls)}")
    for i in calls:
        lines[i] = lines[i].replace("http_check_session(", "(void)0; /* PSRelay: skipped, it only logged the state */ // http_check_session(")
    text = "\n".join(lines)
    if text.count(HP_SIGNAL_OLD) != 4:
        sys.exit("patch_libchiaki: expected 4 state_cond signals in holepunch.c")
    text = text.replace(HP_SIGNAL_OLD, HP_SIGNAL_NEW)
    hp.write_text(text, encoding="utf-8")
    session = src / "lib" / "src" / "session.c"
    text = session.read_text(encoding="utf-8")
    if text.count(REGIST_WAIT_OLD) != 2:  # libchiaki's wait + v1.71's retry (patch_session)
        sys.exit("patch_libchiaki: PSN regist waits not found in session.c (patch_session first)")
    session.write_text(text.replace(REGIST_WAIT_OLD, REGIST_WAIT_NEW), encoding="utf-8")
    _replace_once(src / "lib" / "src" / "ctrl.c", CTRL_DECL_OLD, CTRL_DECL_NEW, "ctrl login declaration")
    _replace_once(src / "lib" / "src" / "ctrl.c", CTRL_LOGIN_OLD, CTRL_LOGIN_NEW, "ctrl login success")
    _replace_once(session, SESSION_PRED_OLD, SESSION_PRED_NEW, "session predicates")
    _replace_once(session, SESSION_CTRL_WAIT_OLD, SESSION_CTRL_WAIT_NEW, "ctrl start wait")
    _replace_once(session, SESSION_KA_START_OLD, SESSION_KA_START_NEW, "data hole punched")
    _replace_once(session, SESSION_KA_STOP_OLD, SESSION_KA_STOP_NEW, "senkusha start")
    _replace_once(session, SESSION_KA_QUIT_OLD, SESSION_KA_QUIT_NEW, "ctrl quit")
    _replace_once(src / "lib" / "include" / "chiaki" / "remote" / "holepunch.h", HP_KA_H_OLD, HP_KA_H_NEW, "holepunch header")
    _replace_once(hp, HP_KA_PROTO_OLD, HP_KA_PROTO_OLD, "send_response_ps prototype")
    _replace_once(hp, HP_KA_SENT_OLD, HP_KA_SENT_NEW, "send_response_ps")
    _replace_once(hp, HP_KA_FN_OLD, HP_KA_FN_NEW, "holepunch session fini")
    print("libchiaki: PSN connect: no 10 s session id wait, data path keepalive, fewer Sony requests, regist 30 s")


# Latency (v1.71): when each video frame's first packet came out of the reorder
# queue, so the engine can split "network" time (first packet -> frame
# assembled) from what happens on this PC. Read by the engine's
# video_sample_cb, which libchiaki calls on this same thread before the next
# frame's first packet can overwrite it (the flush happens before alloc).
LAT_DECL_OLD = "static ChiakiErrorCode chiaki_video_receiver_flush_frame(ChiakiVideoReceiver *video_receiver);\n"
LAT_DECL_NEW = (LAT_DECL_OLD +
                "volatile uint64_t psrelay_frame_first_us; /* PSRelay: first packet of the frame being built */\n")
LAT_STAMP_OLD = ("\t\tvideo_receiver->frame_index_cur = frame_index;\n"
                 "\t\terr = chiaki_frame_processor_alloc_frame(&video_receiver->frame_processor, packet);\n")
LAT_STAMP_NEW = ("\t\tvideo_receiver->frame_index_cur = frame_index;\n"
                 "\t\tpsrelay_frame_first_us = chiaki_time_now_monotonic_us(); /* PSRelay: latency */\n"
                 "\t\terr = chiaki_frame_processor_alloc_frame(&video_receiver->frame_processor, packet);\n")


def patch_latency(src: Path) -> None:
    v = src / "lib" / "src" / "videoreceiver.c"
    if "psrelay_frame_first_us" in v.read_text(encoding="utf-8"):
        print("frame timing already patched")
        return
    _replace_once(v, LAT_DECL_OLD, LAT_DECL_NEW, "video receiver frame timing declaration")
    _replace_once(v, LAT_STAMP_OLD, LAT_STAMP_NEW, "video receiver first-packet stamp")
    print("libchiaki: each video frame's first packet is timed (latency breakdown)")


# ---------------------------------------------------------------------------
# PSN hole punch (v1.76), from the 7 Dec v1.74 stream: only 2 of 6 connects
# got through. In every failed hole punch the PS5's own checks reached this
# PC from its public address every 0.5 s and PSRelay answered them, but the
# PS5 never answered PSRelay's checks, and libchiaki only accepts a route
# when one of its own checks is answered: it gave up after 6 s ("PSN found
# your PS5 but couldn't open a connection"). In the good ones the PS5
# answered within 0.3 s.
#  - A route the PS5's checks came in on, and that PSRelay answered, is used
#    when the wait for answers to PSRelay's own checks ends without one. The
#    PS5 sees its checks answered on it, the same proof libchiaki asks of its
#    own.
#  - v1.77: the wait is about 20 s, not 6 s (40 rounds of checks 0.5 s apart).
#    The 7 Dec 02:06-02:15 logs (PSRelay and another app) show the outages are
#    one-way, this PC to the PS5, for 10-20 s, while the PS5's packets still
#    arrive: the PS5 keeps checking because our answers don't reach it, so
#    taking its route early (v1.76 did after 1.5 s) only moves the failure
#    on. Waiting the outage out lets one of our checks through.
#  - The PS5's "0.0.0.0" candidate is skipped: sending to it fails (Windows
#    error 10049) on every try.
# ---------------------------------------------------------------------------
HP_PS5_VARS_OLD = "    int retry_counter = 0;\n"
HP_PS5_VARS_NEW = HP_PS5_VARS_OLD + (
    "    /* PSRelay: the PS5's own checks that reached us and were answered */\n"
    "    int psrelay_ps5_idx = -1;\n"
    "    chiaki_socket_t psrelay_ps5_sock = CHIAKI_INVALID_SOCKET;\n"
    "    unsigned psrelay_ps5_checks = 0;\n"
    "    uint64_t psrelay_ps5_first = 0;\n")


def _ps5_select(indent: str) -> str:
    lines = [
        "{",
        "    selected_sock = psrelay_ps5_sock;",
        "    selected_candidate = &candidates[psrelay_ps5_idx];",
        "    CHIAKI_LOGW(session->log, \"PSRelay: no answer to our checks, but %u of the PS5's own checks came in from %s:%d and were answered: using that route\", psrelay_ps5_checks, selected_candidate->addr, selected_candidate->port);",
        "    if (connect(selected_sock, (struct sockaddr *)&addrs[psrelay_ps5_idx], lens[psrelay_ps5_idx]) < 0)",
        "    {",
        "        CHIAKI_LOGE(session->log, \"check_candidates: Connecting socket failed for %s:%d with error \" CHIAKI_SOCKET_ERROR_FMT, selected_candidate->addr, selected_candidate->port, CHIAKI_SOCKET_ERROR_VALUE);",
        "        err = CHIAKI_ERR_NETWORK;",
        "        goto cleanup_sockets;",
        "    }",
        "    err = CHIAKI_ERR_SUCCESS;",
        "    break;",
        "}",
    ]
    return "".join(indent + l + "\n" for l in lines)


HP_PS5_ANSWER_OLD = ("            err = send_responseto_ps(session, response_buf, &candidate_sock, candidate, (struct sockaddr *)&addrs[i], lens[i]);\n"
                     "            if(err != CHIAKI_ERR_SUCCESS && candidate->type != CANDIDATE_TYPE_DERIVED)\n"
                     "                goto cleanup_sockets;\n")
HP_PS5_ANSWER_NEW = HP_PS5_ANSWER_OLD + (
    "            if(err == CHIAKI_ERR_SUCCESS) /* PSRelay: a route the PS5's check proved */\n"
    "            {\n"
    "                if(psrelay_ps5_idx != i || psrelay_ps5_sock != candidate_sock)\n"
    "                {\n"
    "                    psrelay_ps5_idx = i;\n"
    "                    psrelay_ps5_sock = candidate_sock;\n"
    "                    psrelay_ps5_checks = 0;\n"
    "                    psrelay_ps5_first = chiaki_time_now_monotonic_ms();\n"
    "                }\n"
    "                psrelay_ps5_checks++;\n"
    "            }\n")
HP_TRIES_OLD = "#define SELECT_CANDIDATE_TRIES 20\n"
HP_TRIES_NEW = "#define SELECT_CANDIDATE_TRIES 40 /* PSRelay: was 20 (6 s); ride out a 20 s one-way outage */\n"
HP_PS5_GIVEUP_OLD = '                CHIAKI_LOGE(session->log, "check_candidates: Waiting for candidate responses timed out");\n'
HP_PS5_GIVEUP_NEW = ("                if(!received_response && psrelay_ps5_idx >= 0) /* PSRelay: the PS5's checks got through */\n"
                     + _ps5_select("                ") + HP_PS5_GIVEUP_OLD)
HP_ZERO_OLD = '        responses_received[i] = 0;\n\n        sprintf(service_remote, "%d", candidate->port);\n'
HP_ZERO_NEW = ('        responses_received[i] = 0;\n'
               '        if(strcmp(candidate->addr, "0.0.0.0") == 0 || strcmp(candidate->addr, "::") == 0 || candidate->port == 0)\n'
               '        {\n'
               '            /* PSRelay: not an address anything can be sent to (Windows: error 10049 on every try) */\n'
               '            CHIAKI_LOGI(session->log, "check_candidates: skipping the unusable candidate %s:%d", candidate->addr, candidate->port);\n'
               '            memset(&addrs[i], 0, sizeof(addrs[i]));\n'
               '            lens[i] = 0;\n'
               '            continue;\n'
               '        }\n'
               '        sprintf(service_remote, "%d", candidate->port);\n')
HP_ZERO_RETRY_OLD = ("                        if(((struct sockaddr *)&addrs[i])->sa_family == AF_INET)\n"
                     "                            sock = session->ipv4_sock;\n")
HP_ZERO_RETRY_NEW = ("                        if(((struct sockaddr *)&addrs[i])->sa_family == AF_UNSPEC)\n"
                     "                            continue; /* PSRelay: a skipped candidate */\n" + HP_ZERO_RETRY_OLD)

# The data connection's hole punch failing ended the stream as "Unknown"
# (libchiaki left no quit reason): it's told like the control connection's.
SESSION_DATA_FAIL_OLD = ('\t\t\tCHIAKI_LOGE(session->log, "!! Failed to punch hole for data connection.");\n'
                         '\t\t\tQUIT(quit_ctrl);')
SESSION_DATA_FAIL_NEW = ('\t\t\tCHIAKI_LOGE(session->log, "!! Failed to punch hole for data connection.");\n'
                         '\t\t\t/* PSRelay: a real reason, not "Unknown" (psrelay/core/report.py reads it) */\n'
                         '\t\t\tsession->quit_reason = CHIAKI_QUIT_REASON_STREAM_CONNECTION_UNKNOWN;\n'
                         '\t\t\tfree(session->quit_reason_str);\n'
                         '\t\t\tsession->quit_reason_str = strdup("PSN found your PS5 but couldn\'t open a connection to it for the video. A router or firewall on one side is blocking it");\n'
                         '\t\t\tQUIT(quit_ctrl);')


def patch_psn_punch(src: Path) -> None:
    hp = src / "lib" / "src" / "remote" / "holepunch.c"
    if "psrelay_ps5_idx" in hp.read_text(encoding="utf-8"):
        print("PSN hole punch already patched")
        return
    text = hp.read_text(encoding="utf-8")
    pairs = ((HP_PS5_VARS_OLD, HP_PS5_VARS_NEW, "check_candidates variables"),
             (HP_PS5_ANSWER_OLD, HP_PS5_ANSWER_NEW, "answer to the PS5's check"),
             (HP_TRIES_OLD, HP_TRIES_NEW, "candidate tries"),
             (HP_PS5_GIVEUP_OLD, HP_PS5_GIVEUP_NEW, "candidate wait give-up"),
             (HP_ZERO_OLD, HP_ZERO_NEW, "candidate addresses"),
             (HP_ZERO_RETRY_OLD, HP_ZERO_RETRY_NEW, "candidate resend"))
    for old, _, what in pairs:
        if text.count(old) != 1:
            sys.exit(f"patch_libchiaki: {what} not found in holepunch.c")
    for old, new, _ in pairs:
        text = text.replace(old, new)
    hp.write_text(text, encoding="utf-8")
    _replace_once(src / "lib" / "src" / "session.c", SESSION_DATA_FAIL_OLD, SESSION_DATA_FAIL_NEW, "data hole punch failure")
    print("libchiaki: hole punch uses a route the PS5's checks proved, skips 0.0.0.0; data punch failure has a reason")


# v1.77: a stream that ends with "Server shutting down" right after a stretch
# where nothing PSRelay sent was acknowledged (7 Dec 02:06-02:15: unacked Ctrl
# and Takion resends for 10-20 s while the PS5's packets kept arriving) is a
# one-way network outage, not the PS5 being put to rest. libchiaki calls it a
# remote shutdown, which isn't an error, so nothing reconnected and the user
# read "Your PS5 ended the stream". Every resend is counted and every real ack
# resets the count; a remote disconnect after 3+ unacked resends and 2+ s
# without an ack is reported as a dropped connection (an error), with how long
# nothing got through, so the app and the Android TV app reconnect.
LINK_GLOBALS = """
/* PSRelay: link watch. Resends since the PS5 last acknowledged anything we
 * sent (Takion or Ctrl RUDP), and when that ack came. */
volatile long psrelay_link_resends_since_ack = 0;
volatile uint64_t psrelay_link_last_ack_ms = 0;
"""
LINK_EXTERN = """
extern volatile long psrelay_link_resends_since_ack; /* PSRelay: takionsendbuffer.c */
extern volatile uint64_t psrelay_link_last_ack_ms;
"""
LINK_SB_INC_OLD = "\t\t\tchiaki_takion_send_raw(send_buffer->takion, packet->buf, packet->buf_size);\n\t\t\tpacket->tries++;\n"
LINK_SB_INC_NEW = LINK_SB_INC_OLD + "\t\t\tpsrelay_link_resends_since_ack++; /* PSRelay */\n"
LINK_RSB_INC_OLD = "\t\t\tchiaki_rudp_send_raw(send_buffer->rudp, packet->buf, packet->buf_size);\n\t\t\tpacket->tries++;\n"
LINK_RSB_INC_NEW = LINK_RSB_INC_OLD + "\t\t\tpsrelay_link_resends_since_ack++; /* PSRelay */\n"
LINK_TAKION_ACK_OLD = "\tchiaki_takion_send_buffer_ack(&takion->send_buffer, cumulative_seq_num, acked_seq_nums, &acked_seq_nums_count);\n"
LINK_TAKION_ACK_NEW = ("\tpsrelay_link_resends_since_ack = 0; /* PSRelay: the PS5 heard us */\n"
                       "\tpsrelay_link_last_ack_ms = chiaki_time_now_monotonic_ms();\n") + LINK_TAKION_ACK_OLD
LINK_RUDP_ACK_OLD = "\tChiakiErrorCode err = chiaki_rudp_send_buffer_ack(&rudp->send_buffer, counter_to_ack, acked_seq_nums, &acked_seq_nums_count);\n"
LINK_RUDP_ACK_NEW = ("\tpsrelay_link_resends_since_ack = 0; /* PSRelay: the PS5 heard us */\n"
                     "\tpsrelay_link_last_ack_ms = chiaki_time_now_monotonic_ms();\n") + LINK_RUDP_ACK_OLD
LINK_START_OLD = "\tpsrelay_ctrl_login_ok = false; /* PSRelay */\n"
LINK_START_NEW = LINK_START_OLD + ("\tpsrelay_link_resends_since_ack = 0; /* PSRelay: link watch starts fresh */\n"
                                   "\tpsrelay_link_last_ack_ms = chiaki_time_now_monotonic_ms();\n")
LINK_QUIT_OLD = """		CHIAKI_LOGE(session->log, "Remote disconnected from StreamConnection");
		if(!strcmp(session->stream_connection.remote_disconnect_reason, "Server shutting down"))
			session->quit_reason = CHIAKI_QUIT_REASON_STREAM_CONNECTION_REMOTE_SHUTDOWN;
		else
			session->quit_reason = CHIAKI_QUIT_REASON_STREAM_CONNECTION_REMOTE_DISCONNECTED;
		session->quit_reason_str = strdup(session->stream_connection.remote_disconnect_reason);
"""
LINK_QUIT_NEW = """		CHIAKI_LOGE(session->log, "Remote disconnected from StreamConnection");
		long psrelay_unacked = psrelay_link_resends_since_ack;
		uint64_t psrelay_quiet_ms = chiaki_time_now_monotonic_ms() - psrelay_link_last_ack_ms;
		if(psrelay_unacked >= PSRELAY_LINK_DEAD_RESENDS && psrelay_quiet_ms >= PSRELAY_LINK_DEAD_MS)
		{
			/* PSRelay: our side of the link was dead first. The PS5 closed a
			 * stream it stopped hearing from: reconnect, as after any drop. */
			CHIAKI_LOGW(session->log, "PSRelay: the PS5 closed the stream (\\"%s\\") after %ld resends with no ack for %llu ms: treating it as a dropped connection",
				session->stream_connection.remote_disconnect_reason, psrelay_unacked, (unsigned long long)psrelay_quiet_ms);
			session->quit_reason = CHIAKI_QUIT_REASON_STREAM_CONNECTION_REMOTE_DISCONNECTED;
			char psrelay_text[256];
			snprintf(psrelay_text, sizeof(psrelay_text),
				"The connection to your PS5 broke: nothing PSRelay sent got through for %llu s, then the PS5 closed the stream (%s)",
				(unsigned long long)((psrelay_quiet_ms + 500) / 1000), session->stream_connection.remote_disconnect_reason);
			session->quit_reason_str = strdup(psrelay_text);
		}
		else
		{
		if(!strcmp(session->stream_connection.remote_disconnect_reason, "Server shutting down"))
			session->quit_reason = CHIAKI_QUIT_REASON_STREAM_CONNECTION_REMOTE_SHUTDOWN;
		else
			session->quit_reason = CHIAKI_QUIT_REASON_STREAM_CONNECTION_REMOTE_DISCONNECTED;
		session->quit_reason_str = strdup(session->stream_connection.remote_disconnect_reason);
		}
"""
LINK_DEFINES = """
#define PSRELAY_LINK_DEAD_RESENDS 3 /* PSRelay: link watch, see patch_link_watch */
#define PSRELAY_LINK_DEAD_MS 2000
""" + LINK_EXTERN


def _after_includes(p: Path, block: str, what: str) -> None:
    text = p.read_text(encoding="utf-8")
    lines = text.split("\n")
    last = max(i for i, l in enumerate(lines) if l.startswith("#include"))
    # Past any #endif closing an include block (e.g. #ifdef _WIN32 ... #endif).
    j = last + 1
    while j < len(lines) and lines[j].strip() == "#endif":
        j += 1
    lines.insert(j, block)
    p.write_text("\n".join(lines), encoding="utf-8")


def patch_link_watch(src: Path) -> None:
    lib = src / "lib" / "src"
    sb = lib / "takionsendbuffer.c"
    if "psrelay_link_resends_since_ack" in sb.read_text(encoding="utf-8"):
        print("link watch already patched")
        return
    rsb = lib / "remote" / "rudpsendbuffer.c"
    tk = lib / "takion.c"
    ru = lib / "remote" / "rudp.c"
    se = lib / "session.c"
    # Check every target before writing any.
    for p, old in ((sb, LINK_SB_INC_OLD), (rsb, LINK_RSB_INC_OLD), (tk, LINK_TAKION_ACK_OLD),
                   (ru, LINK_RUDP_ACK_OLD), (se, LINK_START_OLD), (se, LINK_QUIT_OLD)):
        n = p.read_text(encoding="utf-8").count(old)
        if n != 1:
            raise SystemExit(f"link watch: expected 1 match in {p.name}, found {n}")
    _replace_once(sb, LINK_SB_INC_OLD, LINK_SB_INC_NEW, "takion resend count")
    _after_includes(sb, LINK_GLOBALS, "link watch globals")
    _replace_once(rsb, LINK_RSB_INC_OLD, LINK_RSB_INC_NEW, "rudp resend count")
    _after_includes(rsb, "#include <stdint.h>\n" + LINK_EXTERN, "link watch extern")
    _replace_once(tk, LINK_TAKION_ACK_OLD, LINK_TAKION_ACK_NEW, "takion ack")
    _after_includes(tk, "#include <stdint.h>\n#include <chiaki/time.h>\n" + LINK_EXTERN, "link watch extern")
    _replace_once(ru, LINK_RUDP_ACK_OLD, LINK_RUDP_ACK_NEW, "rudp ack")
    _after_includes(ru, "#include <stdint.h>\n#include <chiaki/time.h>\n" + LINK_EXTERN, "link watch extern")
    _replace_once(se, LINK_START_OLD, LINK_START_NEW, "link watch start")
    _replace_once(se, LINK_QUIT_OLD, LINK_QUIT_NEW, "remote disconnect after a dead link")
    _after_includes(se, "#include <stdint.h>\n#include <chiaki/time.h>\n" + LINK_DEFINES, "link watch defines")
    print("libchiaki: a remote close after our side of the link went dead reconnects")


# v1.82: shorter PSN waits once it's clear the PS5 isn't coming.
# Logs from 29 Nov to 7 Dec (about 130 PSN connects on the user's laptop): a
# PS5 that answered joined the session within 18 s, apart from two at 32 and
# 40 s (one of them with PSRelay's own Sony requests timing out). When it
# didn't join, the full 50 s ran out (4 times on 6-7 Dec) and the next try,
# a fresh session, worked every time. So the app can ask for a shorter wait
# for the PS5 to *join* (psrelay_psn_join_wait_ms, set by the engine; 0 keeps
# the 50 s): the app asks for 20 s, and for the full wait on the try after one
# the PS5 never answered, so a PS5 waking from rest (3 Dec: joined after
# about 30 s) still gets its time. Once the PS5 has joined, its connection
# data gets the full 50 s, as before.
# The hole punch's own waits (the PS5's OFFER, the ack of ours, its ACCEPT)
# go back to libchiaki's 30 s: by then the PS5 is awake and answering, and 30 s
# still covers the remote link's one-way blackouts (10-20 s). 7 Dec: the
# PS5's ACCEPT never came and the try sat 52 s before giving up (02:30). (libchiaki's
# wait_for_session_message also ignored the time it was given.)
HP_JOIN_GLOBAL = """
/* PSRelay: how long chiaki_holepunch_session_start waits for the PS5 to join
 * (0: SESSION_START_TIMEOUT_SEC); set by the engine (patch_psn_answer). */
int psrelay_psn_join_wait_ms = 0;
volatile int psrelay_psn_join_timed_out = 0;
#define PSRELAY_PUNCH_TIMEOUT_SEC 30
"""
HP_JOIN_WAIT_OLD = """    while (!finished)
    {
        err = wait_for_notification(session, &notif, notif_query, SESSION_START_TIMEOUT_SEC * 1000);
        if (err == CHIAKI_ERR_TIMEOUT)
        {
            CHIAKI_LOGE(session->log, "chiaki_holepunch_session_start: Timed out waiting for holepunch session start notifications.");
            return CHIAKI_ERR_HOST_DOWN;
        }
"""
HP_JOIN_WAIT_NEW = """    psrelay_psn_join_timed_out = 0;
    uint64_t psrelay_wait_start_ms = chiaki_time_now_monotonic_ms();
    while (!finished)
    {
        /* PSRelay: until the PS5 joins (or sends its data), wait only as long
         * as the engine asked for, counted from the start of this step. */
        uint64_t psrelay_wait_ms = SESSION_START_TIMEOUT_SEC * 1000;
        chiaki_mutex_lock(&session->state_mutex);
        bool psrelay_join_wait = psrelay_psn_join_wait_ms > 0
            && !(session->state & (SESSION_STATE_CONSOLE_JOINED | SESSION_STATE_CUSTOMDATA1_RECEIVED));
        chiaki_mutex_unlock(&session->state_mutex);
        if(psrelay_join_wait)
        {
            uint64_t psrelay_waited = chiaki_time_now_monotonic_ms() - psrelay_wait_start_ms;
            psrelay_wait_ms = psrelay_waited < (uint64_t)psrelay_psn_join_wait_ms ? (uint64_t)psrelay_psn_join_wait_ms - psrelay_waited : 1;
        }
        err = wait_for_notification(session, &notif, notif_query, psrelay_wait_ms);
        if (err == CHIAKI_ERR_TIMEOUT)
        {
            if(psrelay_join_wait)
            {
                psrelay_psn_join_timed_out = 1;
                CHIAKI_LOGW(session->log, "PSRelay: the PS5 didn't join this PSN session within %d s (an answering PS5 joins within about 18 s): giving up on it", psrelay_psn_join_wait_ms / 1000);
            }
            else
                CHIAKI_LOGE(session->log, "chiaki_holepunch_session_start: Timed out waiting for holepunch session start notifications.");
            return CHIAKI_ERR_HOST_DOWN;
        }
"""
HP_MSG_WAIT_OLD = """    uint32_t notif_query = NOTIFICATION_TYPE_SESSION_MESSAGE_CREATED;
    while (!finished)
    {
        err = wait_for_notification(session, &notif, notif_query, SESSION_START_TIMEOUT_SEC * 1000);
"""
HP_MSG_WAIT_NEW = """    uint32_t notif_query = NOTIFICATION_TYPE_SESSION_MESSAGE_CREATED;
    while (!finished)
    {
        err = wait_for_notification(session, &notif, notif_query, timeout_ms); /* PSRelay: was SESSION_START_TIMEOUT_SEC */
"""
HP_ACK_WAIT_OLD = "        err = wait_for_session_message(session, &msg, msg_query, SESSION_START_TIMEOUT_SEC * 1000);\n"
HP_ACK_WAIT_NEW = "        err = wait_for_session_message(session, &msg, msg_query, timeout_ms); /* PSRelay: was SESSION_START_TIMEOUT_SEC */\n"
HP_PUNCH_WAITS = (
    ("wait_for_session_message(session, &console_offer_msg, SESSION_MESSAGE_ACTION_OFFER, SESSION_START_TIMEOUT_SEC * 1000);",
     "wait_for_session_message(session, &console_offer_msg, SESSION_MESSAGE_ACTION_OFFER, PSRELAY_PUNCH_TIMEOUT_SEC * 1000);"),
    ("        session, our_offer_req_id, SESSION_START_TIMEOUT_SEC * 1000);",
     "        session, our_offer_req_id, PSRELAY_PUNCH_TIMEOUT_SEC * 1000);"),
    ("wait_for_session_message(session, &msg, SESSION_MESSAGE_ACTION_ACCEPT, SESSION_START_TIMEOUT_SEC * 1000);",
     "wait_for_session_message(session, &msg, SESSION_MESSAGE_ACTION_ACCEPT, PSRELAY_PUNCH_TIMEOUT_SEC * 1000);"),
)
HP_JOIN_H_OLD = "CHIAKI_EXPORT void chiaki_holepunch_session_set_ws_fqdn_override("
HP_JOIN_H_NEW = ("/** PSRelay: how long chiaki_holepunch_session_start waits for the console to\n"
                 " * join (ms, 0: the full wait), and whether the last start gave up for that. */\n"
                 "extern int psrelay_psn_join_wait_ms;\n"
                 "extern volatile int psrelay_psn_join_timed_out;\n\n" + HP_JOIN_H_OLD)


def patch_psn_answer(src: Path) -> None:
    hp = src / "lib" / "src" / "remote" / "holepunch.c"
    text = hp.read_text(encoding="utf-8")
    if "psrelay_psn_join_wait_ms" in text:
        print("PSN answer waits already patched")
        return
    pairs = [(HP_JOIN_WAIT_OLD, HP_JOIN_WAIT_NEW, "session start wait"),
             (HP_MSG_WAIT_OLD, HP_MSG_WAIT_NEW, "session message wait"),
             (HP_ACK_WAIT_OLD, HP_ACK_WAIT_NEW, "session message ack wait")]
    pairs += [(old, new, "hole punch wait") for old, new in HP_PUNCH_WAITS]
    for old, _, what in pairs:  # check every target before writing any
        if text.count(old) != 1:
            sys.exit(f"patch_libchiaki: {what} not found in holepunch.c")
    for old, new, _ in pairs:
        text = text.replace(old, new)
    if "SESSION_START_TIMEOUT_SEC * 1000" in text.split("CHIAKI_EXPORT ChiakiErrorCode chiaki_holepunch_session_punch_hole(")[1].split("\nCHIAKI_EXPORT ")[0]:
        sys.exit("patch_libchiaki: a hole punch wait still uses SESSION_START_TIMEOUT_SEC")
    hp.write_text(text, encoding="utf-8")
    _after_includes(hp, HP_JOIN_GLOBAL, "PSN join wait")
    _replace_once(src / "lib" / "include" / "chiaki" / "remote" / "holepunch.h", HP_JOIN_H_OLD, HP_JOIN_H_NEW, "holepunch header")
    print("libchiaki: PSN start gives up when the PS5 hasn't joined in the asked time; hole punch waits 30 s")


# v2.51, shortened in v2.54: the PS5's data offer comes within 2 s or it's no
# use. In 47 logged connects (9 to 26 Dec, no VPN) 39 of the 41 offers within
# 2 s led to a picture, none of the 6 after 14 s or more did, and the next try
# worked 5 times out of 6. So a try gives up after 10 s, not 30 to 45. A wait
# that runs out says so, instead of blaming a router.
OFFER_GLOBAL = """
volatile int psrelay_offer_timed_out = 0; /* PSRelay: session.c gives the reason */
#define PSRELAY_DATA_OFFER_SEC 10
"""
OFFER_WAIT_OLD = "    err = " + HP_PUNCH_WAITS[0][1] + "\n"
OFFER_WAIT_NEW = (OFFER_WAIT_OLD.replace("PSRELAY_PUNCH_TIMEOUT_SEC", "(port_type == CHIAKI_HOLEPUNCH_PORT_TYPE_DATA ? PSRELAY_DATA_OFFER_SEC : PSRELAY_PUNCH_TIMEOUT_SEC)")
                  + "    psrelay_offer_timed_out = err == CHIAKI_ERR_TIMEOUT;\n")
OFFER_H_NEW = ("/** PSRelay: see patch_offer_wait. */\n"
               "extern volatile int psrelay_offer_timed_out;\n\n" + HP_JOIN_H_OLD)
DATA_REASON_OLD = """strdup("PSN found your PS5 but couldn't open a connection to it for the video. A router or firewall on one side is blocking it");"""
DATA_REASON_NEW = """strdup(psrelay_offer_timed_out ? "Your PS5 took too long to send its details for the video"
\t\t\t\t: "PSN found your PS5 but couldn't open a connection to it for the video. A router or firewall on one side is blocking it");"""


def patch_offer_wait(src: Path) -> None:
    lib = src / "lib"
    hp = lib / "src" / "remote" / "holepunch.c"
    if "psrelay_offer_timed_out" in hp.read_text(encoding="utf-8"):
        print("offer wait already patched")
        return
    _replace_once(hp, OFFER_WAIT_OLD, OFFER_WAIT_NEW, "data offer wait")
    _after_includes(hp, OFFER_GLOBAL, "data offer wait")
    _replace_once(lib / "include" / "chiaki" / "remote" / "holepunch.h", HP_JOIN_H_OLD, OFFER_H_NEW, "holepunch header")
    _replace_once(lib / "src" / "session.c", DATA_REASON_OLD, DATA_REASON_NEW, "data offer reason")
    print("libchiaki: a data offer that isn't here in 10 s ends the try")


# v1.86: a reconnect whose switch-to-stream message the PS5 never acknowledged
# quit with no reason at all, so PSRelay said "Unknown" (7 Dec 20:00-20:15,
# the user's internet losing 6-11% of its packets). It now says what failed,
# and both apps show that (Windows maps it in core/report.py; Android TV shows
# libchiaki's text as it is). Also the other silent quits before the stream
# connection: its own reason instead of "Unknown".
SWITCH_ACK_OLD = """			CHIAKI_LOGE(session->log, "Failed to receive switch to stream connection ack!");
			QUIT(quit_ctrl);"""
SWITCH_ACK_NEW = """			CHIAKI_LOGE(session->log, "Failed to receive switch to stream connection ack!");
			if(!session->quit_reason_str) /* PSRelay: say what failed (was "Unknown") */
				session->quit_reason_str = strdup("The PS5 didn't confirm the start of the stream: packets were lost on the way");
			QUIT(quit_ctrl);"""
SWITCH_SEND_OLD = """			CHIAKI_LOGE(session->log, "Failed to send switch to stream connection message");
			QUIT(quit_ctrl);"""
SWITCH_SEND_NEW = """			CHIAKI_LOGE(session->log, "Failed to send switch to stream connection message");
			if(!session->quit_reason_str) /* PSRelay */
				session->quit_reason_str = strdup("Couldn't send the start of the stream to the PS5: the connection failed");
			QUIT(quit_ctrl);"""


def patch_quit_reasons(src: Path) -> None:
    p = src / "lib" / "src" / "session.c"
    if "didn't confirm the start of the stream" in p.read_text(encoding="utf-8"):
        print("quit reasons already patched")
        return
    _replace_once(p, SWITCH_ACK_OLD, SWITCH_ACK_NEW, "switch-to-stream ack wait")
    _replace_once(p, SWITCH_SEND_OLD, SWITCH_SEND_NEW, "switch-to-stream send")
    print("libchiaki: a missing switch-to-stream ack says so instead of \"Unknown\"")



# v2.0: STUN servers asked all at once, the silent ones skipped. libchiaki
# fetches a list of public STUN servers and asks them one after another, each
# with a 5 s wait; on 9 Dec the first one on the list (stun.atagverwarming.nl)
# never answered, on all 4 tries, so every hole punch lost about 4.5 s to it
# (the connection offer took 6.0 s instead of 2.6 s), twice per connect (the
# control and the data connections). Now every server is looked up, then one
# binding request goes to each at the same moment, from a throwaway socket (so
# the hole punch socket and its port-allocation test see no extra traffic),
# resent every 500 ms to those that haven't answered, and the list is
# reordered by who answered first; servers that didn't answer within 1.5 s
# are dropped, as long as at least one did. If none answers (UDP blocked, no
# network) the list is left exactly as it was. The port-allocation test then
# uses the four fastest servers, as it used the first four before.
STUN_RANK_FN = r"""
/* PSRelay (v2.0): ask every STUN server at once, keep the ones that answer,
 * fastest first. Returns the new count (servers dropped have their host freed). */
#define PSRELAY_STUN_RACE_MS 1500        /* after the first request to every server went out */
#define PSRELAY_STUN_LOOKUP_BUDGET_MS 500 /* name lookups; servers not looked up by then are kept, untried, at the end */
#define PSRELAY_STUN_RACE_RESEND_MS 500  /* resend to the silent ones (STUN's own first retransmit) */
#define PSRELAY_STUN_RACE_SETTLE_MS 250  /* after the 4th answer */
#define PSRELAY_STUN_RACE_MAX 16
#ifndef _WIN32
#include <poll.h>
#include <errno.h>
#endif
static bool psrelay_stun_send(chiaki_socket_t s, const struct sockaddr_storage *to, socklen_t to_len, const uint8_t *id)
{
	uint8_t req[STUN_HEADER_SIZE];
	memset(req, 0, sizeof(req));
	*(uint16_t *)(&req[0]) = htons(STUN_MSG_TYPE_BINDING_REQUEST);
	*(uint32_t *)(&req[4]) = htonl(STUN_MAGIC_COOKIE);
	memcpy(&req[8], id, STUN_TRANSACTION_ID_LENGTH);
	return sendto(s, (CHIAKI_SOCKET_BUF_TYPE)req, sizeof(req), 0, (const struct sockaddr *)to, to_len) == (CHIAKI_SSIZET_TYPE)sizeof(req);
}
/* 1: readable, 0: timed out, -1: error. An interrupted wait counts as timed out. */
static int psrelay_stun_wait(chiaki_socket_t s, uint64_t ms)
{
#ifdef _WIN32
	fd_set fds;
	FD_ZERO(&fds);
	FD_SET(s, &fds);
	struct timeval tv;
	tv.tv_sec = (long)(ms / 1000);
	tv.tv_usec = (long)((ms % 1000) * 1000);
	int r = select(0, &fds, NULL, NULL, &tv);
	return r > 0 ? 1 : r == 0 ? 0 : -1;
#else
	struct pollfd pfd;
	pfd.fd = s;
	pfd.events = POLLIN;
	pfd.revents = 0;
	int r = poll(&pfd, 1, (int)ms);
	if(r < 0)
		return errno == EINTR ? 0 : -1;
	return r > 0 ? 1 : 0;
#endif
}
static size_t psrelay_stun_rank(ChiakiLog *log, StunServer *servers, size_t n)
{
	if(n < 2 || n > PSRELAY_STUN_RACE_MAX)
		return n;
	/* Each server is asked as soon as its name is looked up; the wait counts
	 * from the last of those first requests, so slow lookups don't eat into
	 * it, and lookups stop after PSRELAY_STUN_LOOKUP_BUDGET_MS. */
	struct sockaddr_storage addr[PSRELAY_STUN_RACE_MAX];
	socklen_t addr_len[PSRELAY_STUN_RACE_MAX];
	uint8_t ids[PSRELAY_STUN_RACE_MAX][STUN_TRANSACTION_ID_LENGTH];
	bool tried[PSRELAY_STUN_RACE_MAX], asked[PSRELAY_STUN_RACE_MAX], got[PSRELAY_STUN_RACE_MAX];
	size_t order[PSRELAY_STUN_RACE_MAX], answered = 0, num_asked = 0;
	for(size_t i = 0; i < n; i++)
		tried[i] = asked[i] = got[i] = false;
	chiaki_socket_t s = socket(AF_INET, SOCK_DGRAM, IPPROTO_UDP);
	if(CHIAKI_SOCKET_IS_INVALID(s))
		return n;
	uint64_t t_lookup = chiaki_time_now_monotonic_ms();
	for(size_t i = 0; i < n; i++)
	{
		if(!servers[i].host)
			continue;
		if(chiaki_time_now_monotonic_ms() - t_lookup >= PSRELAY_STUN_LOOKUP_BUDGET_MS)
			break;
		tried[i] = true;
		struct addrinfo hints, *res = NULL;
		memset(&hints, 0, sizeof(hints));
		hints.ai_family = AF_INET;
		hints.ai_socktype = SOCK_DGRAM;
		char service[8];
		snprintf(service, sizeof(service), "%u", (unsigned)servers[i].port);
		if(getaddrinfo(servers[i].host, service, &hints, &res) != 0 || !res)
			continue;
		if(res->ai_addrlen <= sizeof(addr[i]))
		{
			memcpy(&addr[i], res->ai_addr, res->ai_addrlen);
			addr_len[i] = (socklen_t)res->ai_addrlen;
			chiaki_random_bytes_crypt(ids[i], STUN_TRANSACTION_ID_LENGTH);
			if(psrelay_stun_send(s, &addr[i], addr_len[i], ids[i]))
			{
				asked[i] = true;
				num_asked++;
			}
		}
		freeaddrinfo(res);
	}
	uint64_t t0 = chiaki_time_now_monotonic_ms(), lookup_ms = t0 - t_lookup;
	if(num_asked == 0) /* nothing could be sent (no names, no IPv4 route): leave the list alone at once */
	{
		CHIAKI_SOCKET_CLOSE(s);
		return n;
	}
	uint64_t settle_from = 0, last_send = t0;
	while(answered < num_asked)
	{
		uint64_t now = chiaki_time_now_monotonic_ms();
		bool resending = now - t0 < PSRELAY_STUN_RACE_MS - PSRELAY_STUN_RACE_RESEND_MS / 2;
		if(resending && now - last_send >= PSRELAY_STUN_RACE_RESEND_MS)
		{
			/* a lost request or answer shouldn't drop a working server */
			for(size_t i = 0; i < n; i++)
				if(asked[i] && !got[i])
					psrelay_stun_send(s, &addr[i], addr_len[i], ids[i]);
			last_send = now;
		}
		uint64_t left = now - t0 >= PSRELAY_STUN_RACE_MS ? 0 : PSRELAY_STUN_RACE_MS - (now - t0);
		if(settle_from)
		{
			uint64_t settle_left = now - settle_from >= PSRELAY_STUN_RACE_SETTLE_MS ? 0 : PSRELAY_STUN_RACE_SETTLE_MS - (now - settle_from);
			if(settle_left < left)
				left = settle_left;
		}
		uint64_t to_resend = !resending ? left : now - last_send >= PSRELAY_STUN_RACE_RESEND_MS ? 1 : PSRELAY_STUN_RACE_RESEND_MS - (now - last_send);
		int r = psrelay_stun_wait(s, left == 0 ? 0 : (to_resend < left ? to_resend : left));
		if(r < 0)
			break;
		if(r == 0)
		{
			if(left == 0)
				break; /* (a zero wait still read whatever had already arrived) */
			continue;
		}
		uint8_t resp[256];
		CHIAKI_SSIZET_TYPE got_n = recvfrom(s, (CHIAKI_SOCKET_BUF_TYPE)resp, sizeof(resp), 0, NULL, NULL);
		if(got_n < STUN_HEADER_SIZE) /* an error (e.g. an ICMP unreachable) or a runt: keep listening */
			continue;
		if(*(uint16_t *)(&resp[0]) != htons(STUN_MSG_TYPE_BINDING_RESPONSE) || *(uint32_t *)(&resp[4]) != htonl(STUN_MAGIC_COOKIE))
			continue;
		size_t attrs = ntohs(*(uint16_t *)(&resp[2]));
		if(attrs < 12 || (size_t)got_n != STUN_HEADER_SIZE + attrs) /* no room for a mapped address, or a bad length */
			continue;
		for(size_t i = 0; i < n; i++)
		{
			if(asked[i] && !got[i] && memcmp(&resp[8], ids[i], STUN_TRANSACTION_ID_LENGTH) == 0)
			{
				got[i] = true;
				order[answered++] = i;
				if(answered == 4) /* enough for the port-allocation test: give the rest a moment more */
					settle_from = chiaki_time_now_monotonic_ms();
				break;
			}
		}
	}
	CHIAKI_SOCKET_CLOSE(s);
	uint64_t took = chiaki_time_now_monotonic_ms() - t0;
	if(answered == 0)
	{
		CHIAKI_LOGW(log, "PSRelay STUN: none of %zu servers answered within %" PRIu64 " ms; trying them one by one as before", n, took);
		return n;
	}
	/* Who answered, fastest first; then the ones never asked (their name
	 * wasn't looked up in time), in their old order; the rest (silent, or
	 * their name didn't resolve) are dropped. */
	StunServer ranked[PSRELAY_STUN_RACE_MAX];
	size_t kept = 0;
	for(size_t k = 0; k < answered; k++)
		ranked[kept++] = servers[order[k]];
	for(size_t i = 0; i < n; i++)
	{
		if(got[i])
			continue;
		if(!tried[i] && servers[i].host)
		{
			ranked[kept++] = servers[i];
			continue;
		}
		if(servers[i].host)
			CHIAKI_LOGI(log, "PSRelay STUN: skipping %s:%u (no answer)", servers[i].host, (unsigned)servers[i].port);
		free(servers[i].host);
		servers[i].host = NULL;
	}
	for(size_t k = 0; k < kept; k++)
		servers[k] = ranked[k];
	for(size_t i = kept; i < n; i++)
		servers[i].host = NULL;
	CHIAKI_LOGI(log, "PSRelay STUN: %zu of %zu servers answered in %" PRIu64 " ms (names looked up in %" PRIu64 " ms), fastest %s:%u",
			answered, n, took, lookup_ms, servers[0].host, (unsigned)servers[0].port);
	return kept;
}
"""
STUN_RANK_ANCHOR = "static bool get_client_addr_remote_stun(Session *session, char *address, uint16_t *port, chiaki_socket_t *sock, bool ipv4)\n{"
STUN_RANK_CALL_OLD = """            CHIAKI_LOGW(session->log, "Getting stun servers returned error %s", chiaki_error_string(err));
        }
"""
STUN_RANK_CALL_NEW = """            CHIAKI_LOGW(session->log, "Getting stun servers returned error %s", chiaki_error_string(err));
        }
        session->num_stun_servers = psrelay_stun_rank(session->log, session->stun_server_list, session->num_stun_servers); /* PSRelay */
"""


def patch_stun(src: Path) -> None:
    hp = src / "lib" / "src" / "remote" / "holepunch.c"
    text = hp.read_text(encoding="utf-8")
    if "psrelay_stun_rank" in text:
        print("STUN race already patched")
        return
    for old, what in ((STUN_RANK_ANCHOR, "get_client_addr_remote_stun"), (STUN_RANK_CALL_OLD, "STUN server list fetch")):
        if text.count(old) != 1:
            sys.exit(f"patch_libchiaki: {what} not found in holepunch.c")
    text = text.replace(STUN_RANK_ANCHOR, STUN_RANK_FN.lstrip("\n") + "\n" + STUN_RANK_ANCHOR)
    text = text.replace(STUN_RANK_CALL_OLD, STUN_RANK_CALL_NEW)
    hp.write_text(text, encoding="utf-8")
    print("libchiaki: STUN servers asked all at once, silent ones skipped")


# v2.30: "this can't be shown over Remote Play". The PS5 says so while it plays
# a cloud game or a video app: in its answer when a stream starts (RP-Prohibit)
# and with two control messages while one runs. libchiaki passes it on through a
# callback without checking that there is one, and PSRelay never set it, so on
# 23 Dec a cloud game crashed the engine, and again on every reconnect. Both
# apps listen now; this makes a missing listener, or a short message, harmless.
def patch_cant_display(src: Path) -> None:
    p = src / "lib" / "src" / "ctrl.c"
    text = p.read_text(encoding="utf-8")
    if "psrelay_cant_display" in text:
        print("can't-display message already patched")
        return
    text, n = re.subn(r"ctrl->session->display_sink\.cantdisplay_cb\(ctrl->session->display_sink\.user, (true|false)\);",
                      r"psrelay_cant_display(ctrl, \1);", text)
    if n != 3:
        sys.exit(f"patch_libchiaki: expected 3 can't-display calls, found {n}")
    p.write_text(text, encoding="utf-8")
    _after_includes(p, """
/* PSRelay (v2.30): tell the app, if it listens, that the PS5 won't share what's on its screen */
static void psrelay_cant_display(ChiakiCtrl *ctrl, bool cant)
{
	if(ctrl->session->display_sink.cantdisplay_cb)
		ctrl->session->display_sink.cantdisplay_cb(ctrl->session->display_sink.user, cant);
}
""", "ctrl.c includes")
    for name, size in (("displaya", 1), ("displayb", 2)):
        head = f"static void ctrl_message_received_{name}(ChiakiCtrl *ctrl, uint8_t *payload, size_t payload_size)\n{{\n"
        _replace_once(p, head, head + f"\tif(payload_size < {size})\n\t\treturn; /* PSRelay */\n", f"{name} message")
    print("libchiaki: \"can't be shown over Remote Play\" no longer crashes when nobody listens")


# Reconnecting after a drop (v2.41). libchiaki's connection test (Senkusha:
# round trip and packet size) took 1.6 to 3.8 s of each of 39 logged PSN
# connects, and measured the same 1454-byte packets every time. On a reconnect
# the engine may pass in what this stream's first connect measured and skip it.
# Without a known link (a first connect, Android) nothing changes.
KNOWN_LINK_DECL_OLD = "#define ENABLE_SENKUSHA\n"
KNOWN_LINK_DECL_NEW = (KNOWN_LINK_DECL_OLD +
                       "/* PSRelay: what an earlier connect of this stream measured; all set = skip the test */\n"
                       "uint32_t psrelay_known_mtu_in = 0, psrelay_known_mtu_out = 0;\n"
                       "uint64_t psrelay_known_rtt_us = 0;\n"
                       "volatile bool psrelay_link_measured = false; /* the last test succeeded */\n")
KNOWN_LINK_OLD = ("#ifdef ENABLE_SENKUSHA\n"
                  "\tCHIAKI_LOGI(session->log, \"Starting Senkusha\");\n")
KNOWN_LINK_NEW = ("#ifdef ENABLE_SENKUSHA\n"
                  "\tpsrelay_link_measured = false;\n"
                  "\tif(psrelay_known_mtu_in && psrelay_known_mtu_out && psrelay_known_rtt_us)\n"
                  "\t{\n"
                  "\t\tsession->mtu_in = psrelay_known_mtu_in;\n"
                  "\t\tsession->mtu_out = psrelay_known_mtu_out;\n"
                  "\t\tsession->rtt_us = psrelay_known_rtt_us;\n"
                  "\t\tCHIAKI_LOGI(session->log, \"PSRelay: connection test skipped, using the last one (%.1f ms)\", session->rtt_us / 1000.0);\n"
                  "\t}\n"
                  "\telse\n"
                  "\t{\n"
                  "\tCHIAKI_LOGI(session->log, \"Starting Senkusha\");\n")
KNOWN_LINK_OK_OLD = ("\tif(err == CHIAKI_ERR_SUCCESS)\n"
                     "\t\tCHIAKI_LOGI(session->log, \"Senkusha completed successfully\");\n")
KNOWN_LINK_OK_NEW = ("\tif(err == CHIAKI_ERR_SUCCESS)\n"
                     "\t{\n"
                     "\t\tpsrelay_link_measured = true;\n"
                     "\t\tCHIAKI_LOGI(session->log, \"Senkusha completed successfully\");\n"
                     "\t}\n")
KNOWN_LINK_END_OLD = "\t\tsession->dontfrag = false;\n\t}\n#endif\n"
KNOWN_LINK_END_NEW = "\t\tsession->dontfrag = false;\n\t}\n\t}\n#endif\n"


def patch_known_link(src: Path) -> None:
    p = src / "lib" / "src" / "session.c"
    if "psrelay_known_rtt_us" in p.read_text(encoding="utf-8"):
        print("known link already patched")
        return
    _replace_once(p, KNOWN_LINK_DECL_OLD, KNOWN_LINK_DECL_NEW, "known link values")
    _replace_once(p, KNOWN_LINK_OLD, KNOWN_LINK_NEW, "known link skip")
    _replace_once(p, KNOWN_LINK_OK_OLD, KNOWN_LINK_OK_NEW, "known link measured")
    _replace_once(p, KNOWN_LINK_END_OLD, KNOWN_LINK_END_NEW, "known link end")
    print("libchiaki: a reconnect can skip the connection test")


# v2.54: the controller's state is repeated every 200 ms while nothing changes.
# The engine shortens that when this PC's Wi-Fi dozes off between packets: the
# small packets keep it awake. A repeat changes nothing on the PS5.
STATE_EVERY = "FEEDBACK_STATE_TIMEOUT_MAX_MS"
STATE_EVERY_LOOP_OLD = "\twhile(true)\n\t{\n\t\tif(feedback_sender->history_packet_len == 0)\n"
STATE_EVERY_LOOP_NEW = ("\twhile(true)\n\t{\n\t\tconst uint64_t state_every_ms = psrelay_state_every_ms; /* PSRelay: once a round, it can change */\n"
                        "\t\tif(feedback_sender->history_packet_len == 0)\n")


def patch_state_every(src: Path) -> None:
    p = src / "lib" / "src" / "feedbacksender.c"
    text = p.read_text(encoding="utf-8")
    if "psrelay_state_every_ms" in text:
        print("state repeat already patched")
        return
    head, loop = text.split(STATE_EVERY_LOOP_OLD) if text.count(STATE_EVERY_LOOP_OLD) == 1 else ("", "")
    if loop.count(STATE_EVERY) != 4:
        sys.exit("patch_libchiaki: the controller state's repeat not found in feedbacksender.c")
    p.write_text(head + STATE_EVERY_LOOP_NEW + loop.replace(STATE_EVERY, "state_every_ms"), encoding="utf-8")
    _after_includes(p, "\nvolatile int psrelay_state_every_ms = 200; /* PSRelay: libchiaki's own */\n", "state repeat")
    print("libchiaki: how often an unchanged controller state is repeated can be set")


if __name__ == "__main__":
    patch_audio(Path(sys.argv[1]))
    patch_quality(Path(sys.argv[1]))
    patch_bitrate_debug(Path(sys.argv[1]))
    patch_packetstats(Path(sys.argv[1]))
    # patch_senkusha: off from v1.49 while the v1.48 PSN stalls were looked
    # into (they were Sony's requests hanging: patch()). Back on in v1.82: on
    # 6-7 Dec the 10 pings took 1.1-2.4 s of each 2-4 s connection test, with
    # every pong back in 115-205 ms; 6 pings measure it in about half that.
    patch_senkusha(Path(sys.argv[1]))
    patch(Path(sys.argv[1]))
    patch_session(Path(sys.argv[1]))
    patch_takion(Path(sys.argv[1]))
    patch_upnp(Path(sys.argv[1]))
    patch_lost(Path(sys.argv[1]))
    patch_decoder(Path(sys.argv[1]))
    patch_video(Path(sys.argv[1]))  # after patch_lost (same file)
    patch_net(Path(sys.argv[1]))  # after patch_video (builds on its queue field)
    patch_rtt(Path(sys.argv[1]))
    patch_psn_wait(Path(sys.argv[1]))
    patch_android_psn(Path(sys.argv[1]))
    patch_android_ca(Path(sys.argv[1]))
    patch_cainfo(Path(sys.argv[1]))  # after patch_android_ca (same spot in aia.h)
    patch_congestion(Path(sys.argv[1]))
    patch_frames_seen(Path(sys.argv[1]))
    patch_silence(Path(sys.argv[1]))
    patch_rudp(Path(sys.argv[1]))
    patch_psn_connect(Path(sys.argv[1]))  # after patch_session
    patch_psn_punch(Path(sys.argv[1]))
    patch_link_watch(Path(sys.argv[1]))  # after patch_psn_connect (session start)
    patch_latency(Path(sys.argv[1]))  # after patch_video (same file)
    patch_psn_answer(Path(sys.argv[1]))
    patch_offer_wait(Path(sys.argv[1]))  # after patch_psn_answer and patch_psn_punch
    patch_quit_reasons(Path(sys.argv[1]))
    patch_stun(Path(sys.argv[1]))
    patch_cant_display(Path(sys.argv[1]))
    patch_known_link(Path(sys.argv[1]))  # after patch_psn_connect (same place)
    patch_state_every(Path(sys.argv[1]))
