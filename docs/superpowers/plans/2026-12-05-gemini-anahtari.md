# Gemini key in its place — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: superpowers:executing-plans. Steps use checkbox (`- [ ]`) syntax.

**Goal:** the Gemini key row sits under Çevirici, asks for a key when Gemini is chosen, and tells whether the key works.

**Architecture:** a pure `GeminiCheck` (verdict and row label) tested on the JVM; `GeminiEngine` throws `GeminiRefused(code, body)`
so the check can read Google's answer; `MainActivity` wires the row and the windows.

**Tech Stack:** Kotlin, Android AlertDialog, HttpURLConnection, JUnit 4.

**Spec:** `docs/superpowers/specs/2026-12-05-gemini-anahtari-design.md`

## Global Constraints
- User-visible text Turkish; code and comments English. Package `com.efe.altyazitr`.
- The key is never logged, shown or put in git.
- Tests: `sh ./make.sh :app:testDebugUnitTest --offline -q` from `tv/`.

## Review Focus
- Choosing Gemini, then "Vazgeç": the translator must stay "phone", not "gemini" without a key.
- A key pasted with spaces or a newline is trimmed before it is saved and tried.
- The check runs off the main thread and the result lands only while the activity lives.

---

### Task 1: GeminiCheck

**Files:** Create `tv/app/src/main/kotlin/com/efe/altyazitr/GeminiCheck.kt`; Modify `Engines.kt` (GeminiEngine);
Test `tv/app/src/test/kotlin/com/efe/altyazitr/GeminiCheckTest.kt`

**Produces:** `class GeminiRefused(val code: Int, val body: String) : IOException`;
`object GeminiCheck { fun verdict(problem: Throwable?): String; fun label(keySet: Boolean, verdict: String): String }`
with verdicts `works | wrong | quota | credit | offline | other | ""` (not tried).

- [ ] Write tests: null → works; 400 with API_KEY_INVALID → wrong; 401, 403 → wrong; 429 → quota; 402 → credit;
  UnknownHostException, ConnectException, SocketTimeoutException → offline; 500 and IOException("x") → other;
  labels: no key → "yok", "" → "kayıtlı", works → "çalışıyor", wrong → "anahtar yanlış", quota → "kota doldu",
  credit → "kredi bitti", offline → "internet yok", other → "cevap vermedi", "checking" → "deneniyor...".
- [ ] Run, see them fail (unresolved).
- [ ] Implement; GeminiEngine reads at most 4 KiB of the error body into GeminiRefused.
- [ ] Run, see them pass; commit.

### Task 2: The row and the windows

**Files:** Modify `Settings.kt` (`geminiCheck`), `MainActivity.kt` (Okuma page, key windows, check thread).

- [ ] Row "Gemini anahtarı" right after Çevirici, `.onlyWhen { settings.translator == "gemini" }`.
- [ ] Choosing gemini without a key opens the key window; translator is set only on "Kaydet" with a non-blank key.
- [ ] Key window: message, password field, "Kaydet" / "Vazgeç" / "Anahtar al" (neutral, does not close the window).
- [ ] Saved-key window: "Değiştir" / "Sil" / "Yeniden dene".
- [ ] Saving or "Yeniden dene": verdict "checking", thread runs `GeminiEngine(key, GamePack()).translate(listOf("Hello"))`,
  stores `GeminiCheck.verdict(...)`, invalidates the notebook on the UI thread if not finishing.
- [ ] Full suite, both APKs, emulator: choose Gemini → window → Vazgeç keeps Telefonda; a made-up key → "anahtar yanlış". Commit.
