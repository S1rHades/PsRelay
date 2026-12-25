# PSRelay: working conventions

## Benchmark: "how would the leading Remote Play app do it?"
Before designing or changing any user-facing flow (pairing, sign-in, settings,
navigation, connecting, updating), first ask how the benchmark app handles it
(named in project memory, not here), and match
that experience unless there's a concrete reason not to. If PSRelay has to
differ (a missing chiaki-ng capability, a permission, a legal limit), say so
to the user explicitly rather than quietly shipping something different.
Never name other Remote Play apps anywhere in this repo (app text, README,
CHANGELOG, comments, tests): say "another Remote Play app".
`tests/test_no_app_names.py` checks it.

## UI rules (PS5 system-menu conventions)
- Everything is controller-navigable; never require a mouse or keyboard.
- With the mouse in hand (`body.mouse`, `mouse.js`) the ring and the hints go: one
  click chooses, pointing changes nothing, and every button hint needs something to
  click (`tests/ui/screens.js` checks it). The TV never switches.
- Cross = confirm, Circle = back. On the home screen Start (Options) switches
  full screen and Square opens the focused console's own menu (the user's choice,
  over the PS5 convention of Options = options for the focused item).
- Triangle moves focus to the Settings gear (top right); it does not open
  Settings by itself. Cross on the gear opens Settings.
- Settings is a full page: categories on the left, contents on the right.
- Button prompts always match the connected controller family.
- Never sacrifice stream performance for UI: no work while streaming.

## UX laws (the user's rule, 9 Dec 2026; widened to the full field guide in v1.92)
Every menu, screen or feature, existing or new, must follow the whole UI, UX
and motion field guide as written down in `docs/ux-laws.md`: its 46 laws and
its chapter checks (WCAG 2.2 accessibility, type, colour, layout, states,
forms, motion, perceived speed, 10-foot TV UI, dark patterns). Before adding
or changing one, go through that checklist, decide which laws and checks
apply to it, and apply them. Say in the PR which were checked and what each
changed; when one is knowingly broken, say why. `tests/test_ux_guide.py`
checks the parts a machine can.

## Engineering rules
- PSRelay's own engine (`engine/`, libchiaki + FFmpeg + libplacebo) streams.
  chiaki-ng only pairs consoles; it ships inside the release zip
  (`PSRelay/chiaki-ng/`) and users never install it separately.
- Releases: bump `psrelay/__version__` + add a `## v1.X` CHANGELOG section,
  push to main. The release workflow refuses to publish unless the
  downloaded-style self-test and the in-place update test pass.
- Don't claim anything works on real hardware unless it was tested there.
