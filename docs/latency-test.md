# Measuring PSRelay's latency

PSRelay measures latency in two ways. Use both: the engine's own numbers say
where the time goes on this PC, and a slow-motion phone video says what you
actually feel, from your thumb to the light on the screen ("glass to glass").

## 1. What the engine measures by itself (always on)

Every 5 seconds the engine log (`logs/engine-YYYYMMDD.log`) gets a line like:

    LATENCY n=300 skipped=0 total=21.4/27.9/41.0 net=3.2/8.8/15.1 queue=0.1/0.3/1.2 decode=1.9/2.6/4.0 wait=0.3/1.0/2.2 pace=0.0/4.1/8.0 draw=1.1/1.6/3.0 swap=12.0/16.5/17.9

Each stage is `median/95th percentile/worst` in milliseconds, over the frames
shown in those 5 seconds:

| stage  | from → to |
|--------|-----------|
| net    | first packet of the frame → whole frame assembled (FEC done) |
| queue  | assembled → the decoder takes it |
| decode | decoder takes it → picture back (with hardware decode: the GPU work is queued, not finished) |
| wait   | decoded → the drawing thread picks it up |
| pace   | frame pacing wait (Adaptive pacing, Smooth mode only) |
| draw   | drawing starts → handed to the GPU |
| swap   | handed to the GPU → the swap returns (with vsync, this includes waiting for the display) |
| total  | first packet → handed to the display |

The stream summary keeps this too (`latency` in the summary: the middle of the
5 s medians and 95th percentiles per stage, and the worst frame).

What it can't see: the PS5's own time (game, encoder), the trip there and
back, and what happens after the swap (the display's next refresh and the
screen's own processing). That's what the latency test and the phone video
are for.

## 2. The latency test (Settings → Streaming → More streaming options → Latency test)

Turn it on before the stream. It adds very little work (a few timestamps a
frame and a file written once a second by a low-priority thread), but leave
it off for normal play: it draws over the corner of the picture.

While it's on:

- A square in the bottom-right corner turns **white while any controller
  button is held**, dark otherwise. It changes with the next frame drawn, so
  it can be up to one frame late (16.7 ms at 60 fps).
- PSRelay **times each button press until the PS5's answer is on screen**. On
  a still screen the PS5 sends tiny frames; the first frame after a press that
  moves the focus is much bigger. The text above the square shows the result,
  for example `press → picture 118 ms (PS5 + network 95, this PC 23)`, and the
  log gets a `LATTEST` line per press. Only presses on a still screen count
  (the PS5 home screen or a Settings list); in a moving game scene nothing is
  timed rather than something wrong.
- Every frame's timings go to `logs/latency-YYYYMMDD-HHMMSS.csv` (about 0.3 MB
  a minute at 60 fps). `python scripts/latency_report.py <file>` prints a summary.

"press" is the moment PSRelay sends the button to the PS5, and "picture" is the
moment the frame is handed to the display. So the result leaves out the
controller → PC part (Bluetooth or USB) and the display's part. The phone
video measures those.

## 3. Glass to glass with a phone in slow motion

You need: a phone that films slow motion (240 fps is best: one video frame is
4.2 ms; 120 fps works, 8.3 ms per frame), something to hold it still, and a
way to step through the video one frame at a time (iPhone: Photos → Edit and
drag the timeline; Android: Google Photos or any "frame by frame" player; on
a PC, VLC's `E` key steps one frame).

1. Turn on **Latency test**, start a stream and stay on the **PS5 home screen**.
2. Put the phone where it sees, in one shot, your thumb on the **D-pad**, the
   **white square**, and the **highlighted game tile** on the PS5 home screen.
   A bright room and the screen's brightness up make the frames easier to read.
3. Start filming in slow motion. Press **right** on the D-pad, firmly and
   quickly, about 20 times, with a second or two between presses (left, right,
   left, right, so the focus doesn't run off the end of the row).
4. For each press, find three video frames:
   - **A**: the first frame where the D-pad is fully down.
   - **B**: the first frame where the square is white.
   - **C**: the first frame where the highlight moves to the next tile.
5. Count frames and multiply by the frame time (4.17 ms at 240 fps):
   - **A → C** is the glass-to-glass latency, what you feel.
   - **A → B** is the controller and this PC on their own (input, the wait for
     the next frame, drawing, the display). No PS5 or network in it.
   - **B → C** is roughly the stream: the network both ways, the PS5's menu
     and encoder, and decoding.
6. Use the **median** of the presses, not the average (one missed frame skews
   an average). Write down the settings you streamed with (resolution, fps,
   codec, Lowest lag on or off, Wi-Fi or cable).

A sheet to fill in:

| press | A (frame) | B (frame) | C (frame) | A→B ms | A→C ms | overlay said |
|------:|----------:|----------:|----------:|-------:|-------:|-------------:|
| 1     |           |           |           |        |        |              |

### Comparisons worth filming the same way

- **The PS5 on a TV directly** (no streaming): A → C there is the console and
  TV on their own. The difference to PSRelay's A → C is what streaming adds.
- **Another Remote Play app** on the same PC, network, screen and PS5 menu: A → C only (it has
  no marker). Same settings as far as they match.
- PSRelay with **Lowest lag** on and off: the swap stage and A → C should
  drop by up to a refresh with it on.

### What to send back

The engine log for the day, the `latency-….csv` files, and the A/B/C frame
counts (or the slow-motion videos). The Diagnostics report (Settings) has the
log; the CSV files are in the same `logs` folder.

## Why this method

Filming the input and the screen together with a high-speed camera is a
standard way to measure end-to-end latency without special hardware (Ng et
al., 2012). Splitting the result with timestamps taken inside the system
follows Casiez et al. (2017), who combined an end-to-end measurement with
probes at different software layers to locate where latency comes from, and
found that much of it sits on the display side; that is why the engine's own
numbers stop at the swap and the phone video is still needed. A 240 fps camera
limits each reading to about ±4 ms, which is why the median over ~20 presses
is used.

## References

Casiez, G., Pietrzak, T., Marchal, D., Poulmane, S., Falce, M. and Roussel, N.
(2017) 'Characterizing latency in touch and button-equipped interactive
systems', in *Proceedings of the 30th Annual ACM Symposium on User Interface
Software and Technology (UIST '17)*. New York: ACM. doi:10.1145/3126594.3126606.

Ng, A., Lepinski, J., Wigdor, D., Sanders, S. and Dietz, P. (2012) 'Designing
for low-latency direct-touch input', in *Proceedings of the 25th Annual ACM
Symposium on User Interface Software and Technology (UIST '12)*. New York:
ACM, pp. 453–464.
