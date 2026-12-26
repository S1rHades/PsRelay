# UX laws checklist

Every PSRelay menu, screen and feature is checked against the whole UI, UX
and motion field guide (CLAUDE.md, "UX laws"): the 46 laws below (the core 20,
then 26 more) and the chapter checks after them. Go through the lists for
anything you add or change, pick the laws and checks that apply, and apply
them. The "In PSRelay" column says what each one means for a controller-first
app on a PC or a TV.

- The field guide itself: https://claude.ai/artifact/E6NrXoQWjxg8SEgPJ2bX6W
- The 20-law audit and plan (v1.88): https://claude.ai/artifact/Dwes8hvEj2ybyUiV4AdiDX
- The full-guide audit and plan (v1.92): https://claude.ai/artifact/PQJqEtxcRTvZjZNckptQmt

## The core 20

| # | Law | In PSRelay |
|---|-----|------------|
| 1 | Aesthetic-usability | Match the PS5 look: glass panels, focus is a lit ring and glow in the chosen colour (v2.36, the user's choice over the PS5's white; since v2.49 only the ring and the lights of a drawn PS5 or controller glow, and a chosen option gets a thin line), drawn SVG icons (never text characters like ▶ ≋ ⌨ as icons). Android TV and Windows screens look like the same app. |
| 2 | Hick's law | One primary action per screen. Put a preset or a recommended choice in front of detailed options. Segmented controls: at most 4 choices. |
| 3 | Fitts's law | With a controller the cost is D-pad presses, not pointer distance. Keep lists short (aim for 7 focusable rows per page), land focus on the likely next item, offer jumps (L1/R1 categories, Triangle to the gear). Mouse targets stay at least 44 px. |
| 4 | Jakob's law | Behave like the PS5 menus, PS Remote Play and the leading Remote Play apps (see CLAUDE.md "Benchmark"). Cross = confirm, Circle = back. |
| 5 | Miller's law | Chunks of 3 to 7. Help text: one line unless the row is focused. Summaries: about 4 headline numbers, the rest on request. |
| 6 | Doherty threshold | Answer every press within 400 ms: show the next screen or a progress state at once, never a frozen screen. Settings save on change. |
| 7 | Proximity | Put a setting with the ones it works with (sound with sound, controller with controller), and in the category a player would look in. |
| 8 | Similarity | Same thing, same control, same wording, same order: every on/off switch is Off then On; one setting has one row; one stream menu design on both platforms. |
| 9 | Common region | Related items share a panel or card; a group that matters gets a visible boundary, not only a small heading. |
| 10 | Visual hierarchy | The most useful fact is biggest and first (status before an IP address, a verdict before numbers). Help text is dimmer and smaller than its label. |
| 11 | Progressive disclosure | Essentials first; tuning one step away ("More picture settings", Square for details). Rows that only matter with another setting appear only with it. |
| 12 | Recognition over recall | The prompt bar shows the buttons for the controller in hand on every screen. Gestures that can't be seen (hold Options) are written on screen where they're used. |
| 13 | Von Restorff effect | One thing stands out per screen: the primary action, a pending change, a warning. Nothing pops up over full-page screens (setup, pairing, connecting). |
| 14 | Peak-end rule | Ends matter most: the stream summary leads with a verdict in words; first launch feels like the start of setup, not a wall of terms. |
| 15 | Goal-gradient effect | Multi-step flows show a step tracker for the path the player is actually on, with honest step counts. |
| 16 | Serial position effect | Most used first, most destructive last (Resume first, End stream last). |
| 17 | Tesler's law | PSRelay absorbs complexity: automatic routes, auto bitrate, presets, waking the console. Expert knobs live under Advanced. |
| 18 | Postel's law | Accept input loosely (PINs with spaces, IPs with blanks, any controller, keyboard or mouse); be strict and clear in what PSRelay shows. |
| 19 | Occam's razor | Remove rows and steps that no longer earn their place; never two ways to set the same thing. |
| 20 | Feedback loops | Every change gets a visible response: a "Saved" tick, a toast, "Reconnect to apply" for changes that wait for the next stream. Never during a stream unless the player opened a menu. |

## 26 more laws (v1.92)

| # | Law | In PSRelay |
|---|-----|------------|
| 21 | Uniform connectedness | Steps of one flow are joined by a line (pairing tracker, connect steps, first-run steps). |
| 22 | Prägnanz and closure | Icons are simple, closed SVG shapes that read at a glance from the sofa. |
| 23 | Common fate | A panel and its contents move as one; unrelated things never animate together. |
| 24 | Change and inattentional blindness | Confirm a change where the player is looking: on the row (Saved tick), on the button (the summary's fix), or a toast next to the focused item. Never only in a far corner. |
| 25 | Banner blindness | Important notes sit inline with the content they're about, styled as content. |
| 26 | First impressions in 50 ms | The first screen is calm: one question, one block of facts, two answers. No pop-up over a live screen at first launch. |
| 27 | Cognitive load | Unfocused rows show one complete short sentence (`short:`), the focused row all of it. Plain words before jargon. |
| 28 | Zeigarnik effect | A multi-step setup shows what's left; let the player pick up where they stopped. Never nag with it. |
| 29 | Affordances and signifiers | Every control looks like one: segmented choices sit in a visible track, link rows show a chevron. |
| 30 | Power law of practice | Clear for the first time, fast for the hundredth: shoulder-button jumps, Triangle to the gear, connect on start. |
| 31 | Mere-exposure effect | Change familiar layouts gradually and keep landmarks (top bar, prompt bar, category order) where they are. |
| 32 | Choice overload | Recommended choice first (presets), the rest one step away. |
| 33 | Default effect | Defaults are the safe, best-for-most choice. Never pre-pick data sharing or anything the player would mind. |
| 34 | Satisficing | The first plausible option is the right one: Connect is first and focused. |
| 35 | Information scent | Labels say what's behind them ("Timeouts and MTU", not "Advanced"); a toggle says its state in words. |
| 36 | Paradox of the active user | No tutorials. Teach in context: the hint where the gesture is used. |
| 37 | Endowed progress | Count only real finished work as progress. |
| 38 | Labor illusion | Long waits show the real steps PSRelay is taking. Never pad a wait. |
| 39 | Anchoring | Show real reference points beside a number (the target beside the frame rate). |
| 40 | Steering law | No hover menus or thin drag paths. |
| 41 | Keystroke-level model | Count presses for frequent tasks (Connect: 1, Settings: 2) and keep them low. |
| 42 | Response-time limits | Under 0.1 s feels instant, 1 s keeps the thought, past 10 s let the player cancel. |
| 43 | Perceived waiting time | Explain a wait and how long it usually takes ("usually about 6 s"). |
| 44 | Error prevention and recovery | Prefer a way back to a warning: trying a preset keeps the Custom mix. Confirm only what can't be undone (Remove, Restore defaults). |
| 45 | Kano model | Stream stability and picture first; delighters (sounds, motion) only on a solid core, and off by default. |
| 46 | Flow | Nothing interrupts play: no notices, prompts or menus during a stream unless the player opened one. |

## Chapter checks (v1.92)

- **Accessibility (WCAG 2.2 AA).** Text 4.5:1, controls and focus rings 3:1
  (1.4.3, 1.4.11). Colour is never the only signal: a word or a mark goes with
  it (1.4.1). Everything works by controller and keyboard with a visible focus
  (2.1.1, 2.4.7, 2.4.11). Every focusable item has a role, a name and its
  value for Narrator and TalkBack (4.1.2; nav.js `aria()`). Moving things can
  be stilled (Settings > PSRelay > Reduce motion, which starts from the system's own
  choice, or the Black background); nothing flashes.
- **Typography.** Only the six `--fs-*` sizes in style.css; nothing under
  13 px at 1x. Help lines stay under about 75 characters. Tabular numerals for
  numbers that change.
- **Colour.** One accent for action. Colours come from the tokens in
  style.css; the engine's Control Center uses the same values
  (engine/cc_layout.h, checked by tests/test_ux_guide.py).
- **Layout.** Spacing in steps of 4 px. On Android TV everything sits inside
  the safe area (`--safe-x`, `--safe-y`) at 1.4x.
- **Interaction states.** Every control has default, focus, pressed (Cross
  gives a 140 ms press), busy, disabled, error and done states.
- **Forms.** Labels above, input accepted loosely, buttons name the outcome,
  honest step trackers.
- **Motion.** Each animation orients, confirms, connects or alerts; 100 to
  500 ms, eased, transform and opacity only, interruptible, and nothing runs
  while streaming. Menu motion lives in `motion.js` (v2.37). Two knowing
  exceptions: the focus ring and a switch's lit part move their edges, and the
  Connect and summary lights their size, because scaling would thicken their
  lines; all are empty boxes outside the page's flow. Loops only show work in
  progress (searching, waking, downloading, measuring) or stop within five
  seconds (the Feel lanes). Two sequences run a little over 500 ms because
  they are made of short parts: PSRelay opening and the phone sign-in tick.
  So are the controller that leaves and a saved report. A name too long for its
  card slides past once, in under five seconds, because it is there to be read.
  Closing the window waits 0.4 s for its last move, except with a stream,
  Reduce motion, an update or Windows shutting down.
  The stream graph's bend moves its points, not a transform. Connect speeds
  the background up for three seconds; it never shows over a stream.
  `moments.js` and `pictures.js` (v2.38) follow the same rules. The picture
  beside a setting plays once for three seconds and a background's tile for
  four, only while you are on them. The wake signal, the rings on the network
  question and the microphone's bars last up to 1.6 s: they show something
  travelling or sounding, and block nothing. The symbol on a setting's row
  takes 1.6 s too (v2.45): under half a second was too quick to follow.
- **Perceived speed.** A press answers within 100 ms; progress after a
  second; past ten seconds, a way to cancel.
- **10-foot UI.** One unmistakable focus, Back always goes up one level and
  never exits without a guard, D-pad paths stay short, text readable from 3 m.
- **Dark patterns.** No forced action, nagging, obstruction, sneaking or
  confirmshaming; yes and no carry the same weight. The test: would the player
  thank you for this nudge if they could see it? Stream log sharing is a real
  choice (v1.92), changeable in Settings > PSRelay.

Never trade stream performance for any of this: nothing here may run while a
stream plays (CLAUDE.md, UI rules).
