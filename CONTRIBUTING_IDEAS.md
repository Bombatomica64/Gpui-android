# Ideas for helping the GPUI and GPUI Kit teams

Things worth working on, based on building this Android lab against GPUI Kit
0.7.0 and 0.7.1. Current bugs and workarounds are listed in
[README.md](README.md#known-android-issues) and [MOBILE_PATCHES.md](MOBILE_PATCHES.md).

## Where GPUI / GPUI Kit fit on mobile

**Bugs fixed, verdict:** I'd still pick React Native for a typical mobile app,
and GPUI Kit for a narrower set of projects.

### What worked

- **The components are solid.** About three-quarters of the catalog worked on
  Android without changes, although Kit is built for desktop. Dialogs, sheets,
  virtualized lists and tables, charts and the Questionnaire all behaved
  correctly.
- **The API is consistent.** Stateful controls follow one pattern (a state
  entity, an element, an event enum), so after a few screens the rest were
  quick to write.
- **Rust types caught mistakes early.** Most errors showed up at compile time.
- **One renderer.** GPUI draws every pixel itself, so the app looks the same
  everywhere, and charts and custom drawing are first-class.
- **Owning the whole stack made bugs fixable.** The Slider, clipboard and
  Activity-recreation fixes were each a few dozen lines, and upstream merged
  them.

### What was painful

- **Compile loop.** Each change meant a 2–3 minute release build plus
  reinstall, and a release build needs more memory than a small build
  server has (the lab now builds its APK on GitHub Actions). React Native
  hot-reloads in about a second.
- **API churn and stale docs.** GPUI is pinned to exact pre-release snapshots,
  and several doc examples didn't match the 0.7.0 source.
- **Binary size.** Each architecture adds about 30 MB of native library
  (16 MB with a size-tuned profile), and Android stores it uncompressed in
  the APK by default.
- **You rebuild the platform yourself.** IME handling, keyboard avoidance,
  fonts, dark mode and back navigation all had to be done by hand.

### Fixable vs. structural

Fixable: the touch-drag and soft-keyboard gaps, layout overflows and the
mobile-specific hooks. What stays structural:

- **Accessibility.** A GPU-drawn UI is invisible to TalkBack unless a full
  accessibility bridge is built. A first bridge exists now (gpui-mobile
  [#25](https://github.com/longbridge/gpui-mobile/pull/25), about 250 lines on
  top of GPUI's AccessKit tree), but every control's labels and roles still
  have to be right. React Native gets this from native views.
- **Native behavior.** Autofill, spellcheck, system text-selection handles,
  share sheets and system fonts come free with native widgets. GPUI has to
  imitate each one, and the imitation drifts.
- **Ecosystem.** React Native has libraries for maps, payments, auth, camera
  and notifications. With GPUI, much of that is your job.

### Where GPUI wins

- You already have a GPUI desktop app and want one Rust codebase, UI included.
- The app is mostly custom rendering: editors, charts, trading screens, dense
  data views.
- You want the same look on every platform.
- You want no JavaScript runtime at all.

Kit's own docs position mobile as a way to embed Kit views inside a native app,
not as a full mobile framework. That matches this experience.

## Possible work items

Ordered roughly by how much they'd move the verdict above. Status as of
2026-10-16; "fork" means the fix is on one of the branches listed in
[MOBILE_PATCHES.md](MOBILE_PATCHES.md) but not yet proposed upstream.

1. **Accessibility bridge for Android.** Expose GPUI's element tree to
   TalkBack through `AccessibilityNodeProvider`.
   - Upstream: gpui-mobile [#25](https://github.com/longbridge/gpui-mobile/pull/25),
     merged 2026-10-14.
   - Upstream: Kit's clear and password buttons have names (gpui-kit
     [#3554](https://github.com/longbridge/gpui-kit/pull/3554)) and a masked
     input the password role ([#3555](https://github.com/longbridge/gpui-kit/pull/3555)),
     in v0.8.0.
   - Next: check the rest of Kit's controls for missing labels and roles
     with TalkBack.
2. **Soft-keyboard and IME support.**
   - Upstream: composing text and file picking (gpui-mobile #6); back hides
     the keyboard and a tap brings it back (#26).
   - Fork: keep focus when the keyboard's Done key hides it (gpui-mobile
     `android-ime-dismiss`); ask for the keyboard when a focused input is
     tapped, and scroll a focused input into view (gpui-kit
     `input-tap-requests-keyboard`, `input-reveal-on-focus`).
   - Upstream: touch selection handles (`touch_selection`, Kit v0.8.0).
   - Upstream (v0.8.0): back keeps the text in a `clean_on_escape` input
     (gpui-kit [#3556](https://github.com/longbridge/gpui-kit/pull/3556));
     inputs say how the keyboard should assist them
     ([#3557](https://github.com/longbridge/gpui-kit/pull/3557)), with
     autocorrect and caps off unless an input asks for them.
   - Not started: autofill.
3. **Touch-drag and gesture handling.**
   - Upstream: Slider drags (gpui-kit #3313), long-press context menus
     (#3393), Android scroll physics and fling (gpui-mobile #13, #14).
   - Fork: `on_drag` elements on touch, autoscroll in scrollable divs, and
     no axis remapping for touch pans (gpui-pre `touch-drag`, `autoscroll`,
     `touch-axis`). These belong in zed-industries/zed, which gpui-pre
     snapshots. Branches on Zed `main` and draft PR texts:
     [docs/upstream-zed](docs/upstream-zed/README.md).
4. **Faster iteration loop.** Done as a standalone package:
   [cargo-gpui](https://github.com/Bombatomica64/cargo-gpui) hot patches Rust with Dioxus's Subsecond (save to
   screen in 3.3–3.6 s through an ssh adb tunnel, state kept) and reloads
   the library without reinstalling (8.3 s). gpui-mobile only needs a
   loader for the pushed library (`GpuiLibraryLoader`), proposed as
   [longbridge/gpui-mobile#39](https://github.com/longbridge/gpui-mobile/pull/39)
   after [#34](https://github.com/longbridge/gpui-mobile/issues/34) got no
   reply. A desktop-hosted
   phone-size preview is not started.
5. **Binary size.** Measured in [docs/binary-size.md](docs/binary-size.md);
   every PR's job summary shows the APK and `.so` sizes.
   - Lab: native libraries stored compressed, APK 74 → 35 MB (#56).
   - Lab, open: a size-tuned release profile (`z`, fat LTO, one codegen
     unit, packed relocations), arm64 `.so` 29.5 → 15.6 MB (#60); R8 on
     the Java side, −1.4 MB (#57). Both wait for a phone check.
   - Upstream drafts, not opened: GPUI decoders beyond gif/jpeg/png/webp
     opt-in (−1.4 MB); gpui-mobile's example APK with compressed libraries.
   - Correction: gpui-mobile's example app uses `z`, fat LTO and
     `panic=abort`, but its root profile is `3` with thin LTO, and only the
     app's own profile applies. The lab had kept `3`/thin.
6. **Docs and examples for mobile.**
   - Open: gpui-mobile issue
     [#20](https://github.com/longbridge/gpui-mobile/issues/20), the
     example's `build.bat` launches an Activity the manifest doesn't declare;
     the issue includes the fix.
   - Not started: a minimal Android quick start.
7. **Platform services.**
   - Upstream: system clipboard (gpui-mobile #24), back navigation (#26),
     dark mode following the system (#30) and emoji (#29) on the host-driven
     path.
   - Share sheet: already upstream as `packages::share::share_text`, and it
     works on the host-driven path; the Diagnostics screen has a demo
     button.
   - Not started: flags and `❤️` (VS16) still don't render with the
     bundled emoji font; flags come from the system's COLRv1
     `NotoColorEmojiFlags.ttf`.
   - Fork: safe-area insets. The host reports the system bars, the cutout
     and the keyboard through `host::insets_changed` (gpui-mobile
     `android-host-insets`). They become GPUI's `PlatformWindow::insets`, so
     `Window::fully_visible_bounds()` works on Android. The lab is edge to
     edge, its shell pads by them, Kit inputs reveal above the keyboard
     (`input-reveal-on-focus`), and Diagnostics shows them. Upstream draft in
     [docs/upstream/safe-area-insets.md](docs/upstream/safe-area-insets.md).
     Kit sheets and toasts now stay out from under the bars and the
     keyboard too (Kit branch `upstream/overlays-safe-area`, in the lab;
     to propose once it has phone captures).
   - Not started: system fonts.
8. **Upstream the fork fixes.** The branches in
   [MOBILE_PATCHES.md](MOBILE_PATCHES.md). gpui-kit #3554–#3557 are merged
   (v0.8.0); gpui-mobile #39–#41 are open since 2026-10-16; the forks are rebased onto official
   GPUI 0.3.0, Kit v1.0.0 and gpui-mobile `main`.
   - The gpui-pre ones are ready for Zed in
     [docs/upstream-zed](docs/upstream-zed/README.md).
   - The gpui-mobile and Kit ones are in
     [docs/upstream](docs/upstream/README.md): 16 branches, rebased onto
     upstream `main` (two fork branches were split), with a status table,
     draft PR bodies and a send order. The rest wait on the open PRs, on
     GPUI changes reaching gpui-pre, or on the JNI rework (gpui-mobile
     issue #31, PRs #40 and #41 so far).
9. **Kit components for small screens.**
   - Upstream: Radio inside RadioGroup, Textarea rows, rich text color in
     filled bubbles, Shimmer in dark mode (gpui-kit #3328–#3331).
   - Next: touch-sized variants of desktop-centric controls.
