# UX laws checklist

Every PSRelay menu, screen and feature is checked against these 20 laws
(CLAUDE.md, "UX laws"). Go through the list for anything you add or change,
pick the laws that apply, and apply them. The "In PSRelay" column says what
each law means for a controller-first app on a PC or a TV.

The audit and plan that introduced this list (v1.88 to v1.90):
https://claude.ai/artifact/Dwes8hvEj2ybyUiV4AdiDX

| # | Law | In PSRelay |
|---|-----|------------|
| 1 | Aesthetic-usability | Match the PS5 look: glass panels, white primary pill, drawn SVG icons (never text characters like ▶ ≋ ⌨ as icons). Android TV and Windows screens look like the same app. |
| 2 | Hick's law | One primary action per screen. Put a preset or a recommended choice in front of detailed options. Segmented controls: at most 4 choices. |
| 3 | Fitts's law | With a controller the cost is D-pad presses, not pointer distance. Keep lists short (aim for 7 focusable rows per page), land focus on the likely next item, offer jumps (L1/R1 categories, Triangle to the gear). Mouse targets stay at least 44 px. |
| 4 | Jakob's law | Behave like the PS5 menus and like PXPlay, Asobi and PS Remote Play (see CLAUDE.md "how would PXPlay do it?"). Cross = confirm, Circle = back. |
| 5 | Miller's law | Chunks of 3 to 7. Help text: one line unless the row is focused. Summaries: about 4 headline numbers, the rest on request. |
| 6 | Doherty threshold | Answer every press within 400 ms: show the next screen or a progress state at once, never a frozen screen. Settings save on change. |
| 7 | Proximity | Put a setting with the ones it works with (sound with sound, controller with controller), and in the category a player would look in. |
| 8 | Similarity | Same thing, same control, same wording, same order: every on/off switch is Off then On; one setting has one row; one stream menu design on both platforms. |
| 9 | Common region | Related items share a panel or card; a group that matters gets a visible boundary, not only a small heading. |
| 10 | Visual hierarchy | The most useful fact is biggest and first (status before an IP address, a verdict before numbers). Help text is dimmer and smaller than its label. |
| 11 | Progressive disclosure | Essentials first; tuning one step away ("Picture tuning", "Advanced", Square for details). Rows that only matter with another setting appear only with it. |
| 12 | Recognition over recall | The prompt bar shows the buttons for the controller in hand on every screen. Gestures that can't be seen (hold Options) are written on screen where they're used. |
| 13 | Von Restorff effect | One thing stands out per screen: the primary action, a pending change, a warning. Nothing pops up over full-page screens (setup, pairing, connecting). |
| 14 | Peak-end rule | Ends matter most: the stream summary leads with a verdict in words; first launch feels like the start of setup, not a wall of terms. |
| 15 | Goal-gradient effect | Multi-step flows show a step tracker for the path the player is actually on, with honest step counts. |
| 16 | Serial position effect | Most used first, most destructive last (Resume first, End stream last). |
| 17 | Tesler's law | PSRelay absorbs complexity: automatic routes, auto bitrate, presets, waking the console. Expert knobs live under Advanced. |
| 18 | Postel's law | Accept input loosely (PINs with spaces, IPs with blanks, any controller, keyboard or mouse); be strict and clear in what PSRelay shows. |
| 19 | Occam's razor | Remove rows and steps that no longer earn their place; never two ways to set the same thing. |
| 20 | Feedback loops | Every change gets a visible response: a "Saved" tick, a toast, "Reconnect to apply" for changes that wait for the next stream. Never during a stream unless the player opened a menu. |

Never trade stream performance for any of this: nothing here may run while a
stream plays (CLAUDE.md, UI rules).
