# Ekranı karart — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: superpowers:executing-plans. Steps use checkbox (`- [ ]`) syntax.

**Goal:** the phone screen stays on while the PS5 is read, and can be darkened (by hand or at the first picture).

**Architecture:** a pure `ScreenDimmer` (state and rules) tested on the JVM; `Curtain` (a black View with a fading hint);
`MainActivity` applies window flags and brightness on service changes; `NotebookView` draws the button.

**Tech Stack:** Kotlin, Android View, WindowManager.LayoutParams, JUnit 4.

**Spec:** `docs/superpowers/specs/2026-12-05-ekran-karart-design.md`

## Global Constraints
- User-visible text Turkish; code and comments English. Adapted CouchSubs code carries the AGPL header and a NOTICE line.
- Tests: `sh ./make.sh :app:testDebugUnitTest --offline -q` from `tv/`.

## Review Focus
- A wake while reading must not darken again by itself in the same session.
- Reading stops while dark: brightness comes back and the screen may turn off again.
- Leaving the app while dark (small window): the screen wakes.

---

### Task 1: ScreenDimmer

**Files:** Create `tv/app/src/main/kotlin/com/efe/altyazitr/ScreenDimmer.kt`; Test `tv/app/src/test/kotlin/com/efe/altyazitr/ScreenDimmerTest.kt`; Modify `tv/NOTICE`.

**Produces:** `class ScreenDimmer { isDimmed; count; fun dim(brightness: Float, allowed: Boolean): Boolean;
fun streamingStarted(auto: Boolean, allowed: Boolean, brightness: Float): Boolean; fun wake(stopped: Boolean): Float?; val hintSpot }`,
`companion { DIMMED_BRIGHTNESS = 0.01f; HINT_MS = 4000L; fun keepOn(working, readsPs5); fun allowed(working, readsPs5, task) }`.

- [ ] Tests: keepOn only while working and reading the PS5; allowed only for "reader"; dim refused when not allowed or already dark;
  wake gives back the brightness kept and null when not dark; auto darkens once per session, again after a stop wake;
  hint spot changes with each darkening.
- [ ] See them fail; implement; see them pass; commit.

### Task 2: Curtain, button, setting

**Files:** Create `Curtain.kt`; Modify `Settings.kt` (`dimOnStart`, default true), `MainActivity.kt`, `NotebookView.kt`.

- [ ] `updateScreen()` on every service change and on resume: keep-screen-on flag by `keepOn`; wake on stop; auto darken.
- [ ] Darken: brightness 0.01, bars hidden, curtain added on top; wake on touch, back key, onPause, stop.
- [ ] Başla row "Başlayınca karart" shown on the phone only; button "Ekranı karart" on the left page while allowed.
- [ ] Full suite, both APKs, emulator check of the curtain with the demo stream state; commit.
