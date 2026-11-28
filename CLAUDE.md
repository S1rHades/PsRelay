# PSRelay: working conventions

## Benchmark: "how would PXPlay do it?"
Before designing or changing any user-facing flow (pairing, sign-in, settings,
navigation, connecting, updating), first ask how PXPlay handles it, and match
that experience unless there's a concrete reason not to. If PSRelay has to
differ (a missing chiaki-ng capability, a permission, a legal limit), say so
to the user explicitly rather than quietly shipping something different.

## UI rules (PS5 system-menu conventions)
- Everything is controller-navigable; never require a mouse or keyboard.
- Cross = confirm, Circle = back, Options = options for the focused item.
- Triangle moves focus to the Settings gear (top right); it does not open
  Settings by itself. Cross on the gear opens Settings.
- Settings is a full page: categories on the left, contents on the right.
- Button prompts always match the connected controller family.
- Never sacrifice stream performance for UI: no work while streaming.

## Engineering rules
- chiaki-ng is the streaming engine and ships inside the release zip
  (`PSRelay/chiaki-ng/`); users never install it separately.
- Releases: bump `psrelay/__version__` + add a `## v1.X` CHANGELOG section,
  push to main. The release workflow refuses to publish unless the
  downloaded-style self-test and the in-place update test pass.
- Don't claim anything works on real hardware unless it was tested there.
