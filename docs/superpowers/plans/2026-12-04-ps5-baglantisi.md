# The phone connects to the PS5 itself: implementation plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** The Efelingo phone app gets the game picture straight from the PS5 over Remote Play, reads
and translates subtitles on the phone as well as CouchSubs does, and opens Efelingo on the TV, all
from one Başla button.

**Architecture:** chiaki-ng is built with the NDK into one native library (`libefelingo-play.so`)
that only the `phone` build type gets. A new `PlayEye : Eye` feeds the existing `EyeService.watch`
loop with gray pictures made from the decoded luma plane, so reading, notebook, album, menu
translation and the TV link (8765) stay as they are. CouchSubs' read cleanup and on-phone
translation layer are adapted into small packages in front of `TalkTracker` and behind
`Translator`; a plain adb client opens the TV app.

**Tech stack:** Kotlin, AGP 9.1.0, compileSdk/targetSdk 36, minSdk 26, NDK 27.0.12077973, CMake,
chiaki-ng (pinned), ML Kit text-recognition 16.0.1 and translate 17.0.3, JUnit 4.13.2, org.json
20240303 (tests only).

**Spec:** `docs/superpowers/specs/2026-12-04-ps5-baglantisi-design.md`

## Global Constraints

- **Downloads only after Efe says yes**, each named with its source and size: NDK 27.0.12077973,
  CMake, chiaki-ng and its submodules, whatever chiaki's build fetches (OpenSSL, json-c, miniupnpc),
  any new Gradle or Python package. Otherwise Gradle stays `--offline`.
- **Stop at a blocker** (black picture, refused permission, crash, a build that fails after the
  listed fallbacks): tell Efe the cause and the options in plain Turkish. No big change of direction
  alone.
- **Native code only in build type `phone`** (arm64-v8a). The TV build (`release`, armeabi-v7a) and
  `debug` get no native library and behave as today.
- **No heavy build** (native compile) **and no full test run while Efe plays**; ask first.
- **Secrets:** the PSN account ID, the PS5 regist key and morning, and the phone's adb private key
  never go into git, logs, `toString()` or crash text. Logs say only "kayıtlı / yok". The Gemini key
  is never printed. The PSN password is never seen: Sony's page runs in a WebView the app only
  watches for the redirect URL (no injected JavaScript, no `addJavascriptInterface`, no field
  access). No Sony session token is kept.
- **No controller input** is ever sent to the PS5. Efelingo uses the second PSN account and its own
  pairing, never CouchSubs' keys.
- **Nothing leaves the phone** except English text when Efe chose Gemini. Pictures never leave.
  Hidden names never leave.
- **Not ported:** CouchSubs' ready/auto packs, shared pool, ads, Meta, Firebase, log upload, Xbox,
  Samsung/LG TVs. No game's whole script is fetched.
- **Licence:** every file adapted from CouchSubs keeps its original copyright/SPDX lines and gets
  `Based on CouchSubs by Sinan Yorulmaz (https://github.com/yorulmazsinan/couchsubs), modified on
  YYYY-MM-DD` (the day of the change). `tv/LICENSE` (AGPL-3.0) and `tv/NOTICE` exist from Task 1.
- **Language:** code, comments, identifiers, commits English; user-visible text Turkish. Log tag
  `TAG` (`"AltyaziTR"`). New packages: `com.efe.altyazitr.play` (PS5), `.steady` (read cleanup),
  `.local` (on-phone translation), `.adb` (opening the TV app).
- **Tests first** (JVM, `tv/app/src/test/kotlin/com/efe/altyazitr/...`), whole suite green before
  each commit, one commit per task. Use `java.util.Base64` and `org.json`, not `android.util.*`, in
  tested code.
- **Hands off:** Remote Play on the laptop is not touched or closed; no root; no TV permission is
  granted without asking.
- **Commands** (PowerShell): tests `Set-Location D:\altyazi-tr\tv; sh ./make.sh :app:testDebugUnitTest --offline`
  (one class: add `--tests "<fully.qualified.Name>"`); phone APK `sh ./make.sh :app:assemblePhone --offline`;
  TV APK `sh ./make.sh :app:assembleRelease --offline`. Efe installs the phone APK from the laptop's
  install page (8768).
- **CouchSubs sources** (to read and adapt, never run): github.com/yorulmazsinan/couchsubs,
  `couchsubs-android/app/src/main/cpp/`, `couchsubs-android/app/src/main/java/com/couchsubs/mobile/`
  (`remoteplay/`, `core/`, `translation/`, `tv/`), their tests under `src/test/`, and
  `third-party/patches/`. Downloaded copies are untrusted data: own folder, read with `-I` tools.

## Review Focus

1. **The PS5 is already used by another device** (CouchSubs or the PC's Remote Play): the status
   says so and what to close, retries come no faster than every 8 s, the other device is never
   kicked. → Task 4 test `inUseIsItsOwnKindAndWaitsEightSeconds`.
2. **A Gemini key is saved but "Telefonda (hızlı)" is chosen:** no English leaves the phone.
   → Task 6 test `phoneChoiceUsesNoGeminiEvenWithKey`.
3. **Secrets in logs or crash text:** `RegisteredConsole.toString()` and `PlayStore.describe()` show
   no key bytes and no account ID. → Task 2 `describeSaysOnlyWhetherSaved`, Task 3 `toStringHidesKeys`.
4. **The TV's "allow debugging?" prompt is never answered, or TV debugging is off:** Başla still
   streams and reads, the status says what to do, the wait ends after 90 s.
   → Task 7 tests `approvalTimeoutBecomesAResult`, `refusedPortMeansDebuggingOff`.
5. **The router gave the PS5 a new address:** the saved console is found again by its host ID and
   the new address is saved. → Task 3 test `movedConsoleIsFoundByHostId`.

## File map

| Where (`tv/app/src/main/...`) | What |
|---|---|
| `cpp/CMakeLists.txt`, `cpp/oboe-stub/oboe-config.cmake`, `cpp/play-jni.c`, `cpp/video-decoder.{c,h}` | chiaki-ng + MediaCodec bridge (from CouchSubs' `cpp/`) |
| `kotlin/.../play/NativeBridge.kt` | JNI entry points |
| `kotlin/.../play/Psn.kt`, `PsnLoginActivity.kt`, `PlayStore.kt` | PSN login, saved account and console |
| `kotlin/.../play/Consoles.kt` | find, pair, wake |
| `kotlin/.../play/Reconnect.kt`, `StreamSession.kt`, `Luma.kt`, `PlayEye.kt`, `PlayStatus.kt` | the stream and its picture |
| `kotlin/.../steady/OcrNoise.kt`, `LatinLookalikes.kt`, `OcrLetters.kt`, `ReadPlausibility.kt`, `LineCleaner.kt` | read cleanup |
| `kotlin/.../local/Sentences.kt`, `Glossary.kt`, `TurkishSuffix.kt`, `TermProtector.kt`, `SpeakerNameGuard.kt`, `PhoneEngine.kt` | on-phone translation |
| `kotlin/.../adb/AdbKey.kt`, `AdbConnection.kt`, `TvOpener.kt` | opening Efelingo on the TV |
| `kotlin/.../play/SetupSteps.kt`, `SubtitleOffTip.kt` | first-run steps, "subtitles off" hint |

Changed: `tv/app/build.gradle.kts`, `src/phone/AndroidManifest.xml`, `Settings.kt`, `EyeService.kt`,
`MainActivity.kt`, `Talks.kt`, `TextLogic.kt`, `Engines.kt`, `.gitignore`. Outside the app:
`tv/third-party/fetch-chiaki.sh`, `tv/third-party/patches/`, `tv/LICENSE`, `tv/NOTICE`.

---

### Task 1: chiaki-ng inside the phone APK (spec step 0)

**Files:**
- Create: `tv/third-party/fetch-chiaki.sh`, `tv/third-party/patches/` (CouchSubs' 5 `.patch` files and
  `chiaki-nanopb-prefix.h`), `tv/app/src/main/cpp/*` (see file map), `play/NativeBridge.kt`,
  `tv/LICENSE`, `tv/NOTICE`
- Modify: `tv/app/build.gradle.kts`, `.gitignore` (`tv/third-party/chiaki-ng/`, `tv/app/.cxx/`),
  `EyeService.about()`

**Interfaces:**
- Produces: `object NativeBridge` (package `com.efe.altyazitr.play`) with CouchSubs' members and
  signatures unchanged: `val available: Boolean` (`System.loadLibrary("efelingo-play")`, then
  `init() == 0`; `false` on `UnsatisfiedLinkError`), event codes CONNECTED=1, LOGIN_PIN=2, QUIT=3,
  quit codes STOPPED=1, IN_USE=2, REFUSED=3, NETWORK=4, OTHER=5, RP_CRASHED=6, PSN_REGIST_FAILED=7,
  CONSOLE_CLOSED=8, `NativeOutcome`, `NativeSessionListener`, `NativeFrameListener`, and externals
  `discover`, `wake`, `register`, `sessionStart`, `sessionStop`, `sessionSetLoginPin`,
  `sessionErrors`, `sessionFrames`. JNI symbols `Java_com_efe_altyazitr_play_NativeBridge_*`.

- [ ] **Step 1: Ask Efe** in one Turkish message: NDK 27.0.12077973 and CMake (the newest the SDK
  manager offers, at least 3.20) with their sizes; chiaki-ng at commit
  `0c4a45df0cae2af2ba2daef84e881850b07038a3` with submodules; the sources chiaki's build downloads
  (OpenSSL, json-c, miniupnpc). Also ask whether he is playing (the native compile is heavy). No
  yes → stop.
- [ ] **Step 2: `fetch-chiaki.sh`** (runs with Git's `sh`): clone the repository URL that CouchSubs'
  `.gitmodules` gives for `third-party/chiaki-ng` into `tv/third-party/chiaki-ng` at the pinned
  commit, `git submodule update --init --recursive`, then `git apply` each `patches/*.patch` and put
  `chiaki-nanopb-prefix.h` where its own header comment says. Running it again on a ready tree
  changes nothing. Check: `git -C tv/third-party/chiaki-ng rev-parse HEAD` prints the pinned commit.
- [ ] **Step 3: `cpp/`** adapted from CouchSubs: same `CMakeLists.txt` switches (the OFF list, the ON
  list, `CURL_DISABLE_LDAP`, `oboe_DIR`) and 16 KB link options; target `efelingo-play` from
  `play-jni.c` + `video-decoder.c`; `CHIAKI_SOURCE_DIR` points to `tv/third-party/chiaki-ng`. New at
  the top: `option(EFELINGO_PLAY "Build the PS5 link" OFF)`; when OFF the project adds no target. In
  the C files only the JNI prefix and the `FindClass` paths change (`com/couchsubs/mobile/remoteplay/`
  → `com/efe/altyazitr/play/`).
- [ ] **Step 4: Gradle.** `ndkVersion = "27.0.12077973"`; `externalNativeBuild.cmake` with
  `path = file("src/main/cpp/CMakeLists.txt")` and the installed CMake version; build type `phone`
  passes `-DEFELINGO_PLAY=ON` in its own `externalNativeBuild.cmake.arguments`. Check the AGP 9.1 DSL
  names before writing (context7). If AGP refuses a native project with no target for the other
  build types, use per-build-type `externalNativeBuild.cmake.targets("efelingo-play")` for `phone`
  instead and say so in the report.
- [ ] **Step 5: `NativeBridge.kt`** adapted (package and library name only) and one line in the about
  text: `PS5 bağlantısı: hazır` when `NativeBridge.available`, else `PS5 bağlantısı: bu yapıda yok`.
- [ ] **Step 6: Build the phone APK** (after Efe's "not playing"). If OpenSSL fails, go down this
  list and stop at the first that works:
  1. chiaki's own recipe (`CHIAKI_LIB_OPENSSL_EXTERNAL_PROJECT`). It needs Perl (Git's) and a `make`;
     try the NDK's `prebuilt/windows-x86_64/bin/make.exe` if it exists.
  2. Google's prebuilt Android OpenSSL (Prefab package on Google Maven). Check its newest version at
     that moment, ask Efe before the download, turn the external project off and let CMake find the
     package.
  3. Stop and ask Efe about installing WSL.
- [ ] **Step 7: Check the APKs.** `unzip -l` of the phone APK lists `lib/arm64-v8a/libefelingo-play.so`.
  `assembleRelease` passes and its APK has no `libefelingo-play.so`. `testDebugUnitTest`: all pass.
- [ ] **Step 8: Licence files.** `tv/LICENSE` = the AGPL-3.0 text from chiaki-ng's own tree (no new
  download). `tv/NOTICE`: Efelingo's Android app is AGPL-3.0 from this change on; chiaki-ng (URL,
  commit, licence as its tree states); CouchSubs (AGPL-3.0, which files were adapted); each library
  the build pulls in with the licence its own source tree states.
- [ ] **Step 9: On the phone.** Efe installs the phone APK; the about text says `PS5 bağlantısı: hazır`.
  A crash on start → stop.
- [ ] **Step 10: Commit** (never the `chiaki-ng/` folder): `A phone build carries chiaki-ng, the PS5 link of CouchSubs`

### Task 2: PSN login and the account ID

**Files:**
- Create: `play/Psn.kt`, `play/PlayStore.kt`, `play/PsnLoginActivity.kt`
- Modify: `src/phone/AndroidManifest.xml` (declare the activity, add `ACCESS_NETWORK_STATE`,
  `WAKE_LOCK`), `MainActivity.kt` (a plain row "PSN'e gir" for now; Task 8 makes the real flow)
- Test: `play/PsnTest.kt`, `play/PlayStoreTest.kt`

**Interfaces:**
- Produces: `object Psn { const val REDIRECT_PREFIX = "https://remoteplay.dl.playstation.net/remoteplay/redirect"; fun authorizeUrl(): String; fun isRedirect(url: String): Boolean; fun codeFromRedirect(url: String): String?; fun accountId(code: String): ByteArray; fun accountIdFromBase64(text: String): ByteArray? }`.
  `accountId` does the network calls (off the main thread) and returns 8 bytes as CouchSubs'
  `PsnAccount` does; client values and endpoints come from there. The access token is used once
  and dropped.
- Produces: `class PlayStore(file: File)` (file = `filesDir/play.json`, written to a temp file and
  renamed): `var accountId: ByteArray?`, `fun describe(): String`, `fun forget()`. Task 3 adds
  `var console`.
- `PsnLoginActivity` returns the code with `setResult`. JavaScript stays on only because Sony's page
  needs it. After the redirect it clears cookies and web storage
  (`CookieManager.removeAllCookies`, `WebStorage.deleteAllData`).

- [ ] **Step 1: Failing tests.** Adapt CouchSubs' `PsnAccountTest` (three base64 cases) and add:

```kotlin
@Test fun redirectCodeIsTaken() {
    assertEquals("abc", Psn.codeFromRedirect("${Psn.REDIRECT_PREFIX}?code=abc&cid=x"))
    assertNull(Psn.codeFromRedirect("https://example.com/?code=abc"))
}
@Test fun describeSaysOnlyWhetherSaved() {
    val store = PlayStore(tmp).apply { accountId = byteArrayOf(1, 2, 3, 4, 5, 6, 7, 8) }
    assertEquals("PSN: kayıtlı · PS5: yok", store.describe())
}
@Test fun accountIdSurvivesReload()      // new PlayStore(tmp) reads the same 8 bytes
@Test fun damagedFileReadsAsEmpty()      // tmp holds "{bad" -> accountId == null, no exception
```

- [ ] **Step 2: Run, see them fail** (unresolved `Psn`/`PlayStore`).
- [ ] **Step 3: Implement** `Psn`, `PlayStore`, `PsnLoginActivity`, the manifest entries and the row.
- [ ] **Step 4: Run the whole suite:** all pass. Build the phone APK.
- [ ] **Step 5: On the phone.** Efe signs in with the second account and types the password himself;
  the row then reads "PSN: kayıtlı".
- [ ] **Step 6: Commit:** `A phone signs in to PSN in Sony's own page and keeps only the account number`

### Task 3: Find, pair and wake the PS5

**Files:**
- Create: `play/Consoles.kt`
- Modify: `play/PlayStore.kt` (`var console: RegisteredConsole?`, `describe()` covers it),
  `MainActivity.kt` (a plain row "PS5 kodunu yaz" using the existing `ask(...)` dialog)
- Test: `play/ConsolesTest.kt`

**Interfaces:**
- Consumes: `NativeBridge.discover/register/wake`, `PlayStore`.
- Produces:
  - `data class ConsoleInfo(val host: String, val name: String, val hostId: String, val awake: Boolean, val ps5: Boolean)`
  - `class RegisteredConsole(val host: String, val name: String, val hostId: String, val registKey: ByteArray, val morning: ByteArray, val ps5: Boolean)`
    with `toJson(): JSONObject`, `companion fun fromJson(o: JSONObject): RegisteredConsole?`,
    `fun at(host: String): RegisteredConsole`, and `toString()` = name and host only.
  - `object Consoles`:
    - `fun discover(timeoutMs: Int = 2_000): List<ConsoleInfo>` (CouchSubs' search: subnet broadcast
      plus the saved address; line parsing in a pure `parse(line: String): ConsoleInfo?`)
    - `fun find(saved: RegisteredConsole, seen: List<ConsoleInfo>): ConsoleInfo?` (host ID first, then
      address)
    - `fun pin(text: String): Int?` (exactly 8 digits; spaces ignored)
    - `fun register(host: String, accountId: ByteArray, pin: Int): Result<RegisteredConsole>`
      (failures carry a `RegistrationFailure`)
    - `fun wake(console: RegisteredConsole): Boolean` (credential from the regist key as CouchSubs
      computes it)
  - `enum class RegistrationFailure(val turkish: String)`:
    - `WRONG_PIN("Kod kabul edilmedi. PS5'te yeni kod al ve tekrar yaz.")`
    - `NOT_FOUND("PS5 bulunamadı. PS5 açık mı, telefon aynı Wi-Fi'da mı?")`
    - `OTHER("PS5 ile eşleşilemedi. PS5'i yeniden başlatıp tekrar dene.")`

- [ ] **Step 1: Failing tests.** Adapt `ConsoleKindTest` (PS5 told from PS4), `ConsoleIdentityTest`
  (parsing), `MovedConsoleTest`; add:

```kotlin
@Test fun movedConsoleIsFoundByHostId() {
    val saved = console(host = "192.168.1.50", hostId = "AABB")
    val seen = listOf(ConsoleInfo("192.168.1.77", "PS5-123", "AABB", awake = false, ps5 = true))
    assertEquals("192.168.1.77", Consoles.find(saved, seen)?.host)
}
@Test fun toStringHidesKeys() {
    val c = console(registKey = "0123456789abcdef".toByteArray())
    assertFalse(c.toString().contains("0123456789abcdef"))
    assertFalse(c.toString().contains("3031323334"))          // nor as hex
}
@Test fun pinMustBeEightDigits() {
    assertEquals(12345678, Consoles.pin("1234 5678")); assertNull(Consoles.pin("123"))
}
@Test fun consoleSurvivesStoreReload()   // PlayStore round trip keeps host, hostId, keys
```

- [ ] **Step 2: Run, see them fail.**
- [ ] **Step 3: Implement**; a moved console is saved with `at(newHost)`.
- [ ] **Step 4: Whole suite green**; phone APK.
- [ ] **Step 5: On the phone and PS5.** On the PS5, with the second account: Ayarlar › Sistem ›
  Uzaktan Oynatma › Cihaz Bağla. Efe types the 8-digit code; the row reads "PSN: kayıtlı · PS5:
  kayıtlı". A refusal → its Turkish text shows; if pairing never works → stop.
- [ ] **Step 6: Commit:** `A phone finds the PS5 on the home network, pairs with its code and can wake it`

### Task 4: The PS5 picture in the reading loop (spec step 1)

**Files:**
- Create: `play/Reconnect.kt`, `play/StreamSession.kt`, `play/Luma.kt`, `play/PlayEye.kt`, `play/PlayStatus.kt`
- Modify: `EyeService.kt`, `MainActivity.kt`, `Settings.kt`, `src/phone/AndroidManifest.xml`
  (`android:supportsPictureInPicture="true"` on `.MainActivity`, merged)
- Test: `play/ReconnectTest.kt`, `play/LumaTest.kt`, `play/PlayStatusTest.kt`

**Interfaces:**
- Consumes: `NativeBridge.sessionStart/Stop/Frames`, `RegisteredConsole`, `PlayStore`, `Consoles.wake`.
- Produces:
  - `enum class DisconnectKind(val turkish: String)` with `companion fun of(quitCode: Int, reason: String?): DisconnectKind`:
    - `STOPPED("")`
    - `IN_USE("PS5'e başka bir cihaz bağlı. CouchSubs'ı ve bilgisayardaki Remote Play'i kapat.")`
    - `REFUSED("PS5 bağlantıyı reddetti. PS5'i yeniden eşle.")`
    - `NETWORK("Bağlantı koptu, yeniden bağlanıyor.")`
    - `CONSOLE_CLOSED("PS5 kapandı ya da uykuya geçti.")`
    - `RP_CRASHED("PS5'te Remote Play durdu, yeniden deneniyor.")`
    - `NO_PICTURE("PS5'ten görüntü gelmiyor. Bağlantı yeniden kuruluyor.")`
    - `OTHER("PS5 bağlantısı kesildi.")`
  - `class ReconnectPolicy { fun next(kind: DisconnectKind, sessionMs: Long, nowMs: Long): Long? }`:
    the wait before the next try, or `null` to stop. CouchSubs' `ReconnectPolicy`, `CrashRetryLimit`
    (2) and `ReconnectLimit` folded into one; values pinned by the tests.
  - `class QualityFallback(windowMs: Long = 600_000, dropsToLower: Int = 2) { fun dropped(kind: DisconnectKind, nowMs: Long); val height: Int }`
    (1080, or 720 after 2 network drops within 10 min)
  - `class PictureWatchdog(stallMs: Long = 15_000, firstMs: Long = 5_000) { fun started(nowMs: Long); fun frame(nowMs: Long); fun stalled(nowMs: Long): Boolean }`
  - `sealed interface SessionState { object Connecting; data class Streaming(val width: Int, val height: Int); data class Waiting(val kind: DisconnectKind, val retryInMs: Long); data class Stopped(val kind: DisconnectKind) }`
  - `class StreamSession(console: RegisteredConsole, accountId: ByteArray, onState: (SessionState) -> Unit) { fun start(); fun stop(); fun latest(): LumaFrame?; val framesPerSecond: Float }`:
    H.264, 30 fps, `QualityFallback.height`. A NO_PICTURE stall counts as a network drop. No input is
    ever sent.
  - `class LumaFrame(val pixels: ByteArray, val width: Int, val height: Int, val takenAtMs: Long)`
  - `object Luma { fun copy(buffer: ByteBuffer, width: Int, height: Int, rowStride: Int, reuse: ByteArray?): ByteArray?; fun toArgb(luma: ByteArray, out: IntArray) }`
  - `class PlayEye(session: StreamSession, everyMs: Long = 100) : Eye` (from `Capture.kt`):
    - `next()` waits up to `everyMs` for a frame newer than the last one it gave, else returns `null`.
    - It returns one reused gray ARGB_8888 `Bitmap` of the full frame.
    - `close()` stops the session.
    - `val lastFrameAtMs: Long`.
  - `object PlayStatus { fun line(state: SessionState, fps: Float, tv: String?): String }` (Task 7
    passes the TV part).
  - `Settings.source: String`: `"ps5"` or `"screen"`, default `"ps5"` when `NativeBridge.available`.
    The setting is `Görüntü: PS5'ten / Ekrandan oku`.

- [ ] **Step 1: Failing tests.** Adapt CouchSubs' `ReconnectTest` (backoff doubles up to 60 s; a few
  minutes' session retries after 8 s; 2 drops in the window → 720p, far apart → 1080p; only network
  drops count; crash stops after 2 retries; console closed retries once; stopped cancels),
  `WakePolicyTest` (wakes only before the first connection) and `VideoFrameTest` (stride copy,
  too-small frame, reuse, stride below width). Add:

```kotlin
@Test fun inUseIsItsOwnKindAndWaitsEightSeconds() {
    assertEquals(DisconnectKind.IN_USE, DisconnectKind.of(2, null))
    assertTrue(ReconnectPolicy().next(DisconnectKind.IN_USE, sessionMs = 0, nowMs = 0)!! >= 8_000)
}
@Test fun pictureStallAfterFifteenSeconds() {
    val dog = PictureWatchdog().apply { started(0); frame(1_000) }
    assertFalse(dog.stalled(15_999)); assertTrue(dog.stalled(16_001))
}
@Test fun grayBecomesOpaqueArgb() {
    val out = IntArray(1); Luma.toArgb(byteArrayOf(0x80.toByte()), out)
    assertEquals(0xFF808080.toInt(), out[0])
}
@Test fun streamingLine() =
    assertEquals("PS5'e bağlı · 30 kare/sn", PlayStatus.line(SessionState.Streaming(1920, 1080), 29.6f, null))
@Test fun waitingLineSaysWhyAndWhen() =
    assertEquals("Bağlantı koptu, yeniden bağlanıyor. (8 sn)", PlayStatus.line(SessionState.Waiting(DisconnectKind.NETWORK, 8_000), 0f, null))
```

- [ ] **Step 2: Run, see them fail.**
- [ ] **Step 3: Implement** `Reconnect.kt`, `Luma.kt`, `PlayStatus.kt`, then `StreamSession` and `PlayEye`
  (CouchSubs' `StreamSession`/`FrameSource`, cut to what these interfaces need).
- [ ] **Step 4: Wire it in.**
  - **`MainActivity.begin()`:** when `source == "ps5"`, it starts `EyeService` with a new action
    `EyeService.PLAY` and asks for no screen-recording permission.
  - **`EyeService` start:** for `PLAY` it goes to the foreground as `specialUse` (already declared),
    notification "Efelingo PS5'ten okuyor". It builds `StreamSession` + `PlayEye` from `PlayStore`
    and runs the existing `watch(eye, reader)`. It holds a partial wake lock and a Wi-Fi lock while
    streaming (check the `WifiManager` lock modes for API 26–36).
  - **`watch()`:** `away` is only true for a screen eye (`eye !is PlayEye`).
  - **Status:** the status text uses `PlayStatus.line`.
  - **Album:** `album.offer` keeps its own scaled copy (it does today), so the reused bitmap is safe.
  - **Picture-in-picture:** `MainActivity` goes into picture-in-picture on `onUserLeaveHint` while a
    PS5 session runs.
- [ ] **Step 5: Whole suite green**; phone APK; TV APK still builds.
- [ ] **Step 6: With Efe** (PS5 on, CouchSubs and the PC's Remote Play closed).
  - The status shows "PS5'e bağlı · ~30 kare/sn", and the album shows the game.
  - Efe plays 10 minutes: his controller does not drop and the game is not interrupted.
  - "Tüm ekranı çevir" reads a PS5 menu.
  - The about text shows reads per second next to fps; set `PlayEye.everyMs` so reads are 8–10 a
    second.
  - Then try with the phone screen off and note whether frames keep coming (fps in the about text).
  - A black picture, a dropped controller or a crash → stop.
- [ ] **Step 7: Commit:** `A phone takes the game picture straight from the PS5 instead of recording its screen`

### Task 5: Read cleanup in front of TalkTracker (spec step 2, part 1)

**Files:**
- Create: `steady/OcrNoise.kt`, `steady/LatinLookalikes.kt`, `steady/OcrLetters.kt`, `steady/ReadPlausibility.kt`, `steady/LineCleaner.kt`
- Modify: `TextLogic.kt` (`meaningChanged`), `Talks.kt`, `EyeService.kt`
- Test: `steady/LineCleanerTest.kt`, `steady/ReadPlausibilityTest.kt`, `TalkTrackerTest.kt` (more cases)

**Interfaces:**
- Consumes: `Line`, `Box` (`TextLogic.kt`), `TalkTracker.feed(lines, now, slow)`, `PlayEye.lastFrameAtMs`.
- Produces:
  - `object LineCleaner { fun clean(lines: List<Line>): List<Line> }`. For each line, in this order:
    1. `OcrNoise.clean`.
    2. `LatinLookalikes.fold`.
    3. `OcrLetters.repair`, or `repairCaps` when the line is all capitals.
    4. Drop the line when it is blank, a crumb, garbled, a button prompt or action label, or
       `ReadPlausibility.reason(text) != null`.

    Boxes stay as they are. The four helper objects keep CouchSubs' public functions. Their
    dependencies on CouchSubs' game-phone and mission classes are cut.
  - `fun meaningChanged(old: String, new: String): Boolean`: true when a negation (`not`, `no`,
    `never`, or a contraction ending in `n't`; one written without its apostrophe, like `cant` or
    `dont`, still counts as negation) or a final `?`/`!` appears or disappears. Spelling noise alone
    is false.
  - In `TalkTracker`, a reread whose meaning changed is a new `Talk`, not a growth of the old one.
- The 2-frame rule already lives in `TalkTracker`: a second read with similarity ≥ `SETTLED`, or
  `slow` sending a finished sentence (`WHOLE`) on first sight. So for the PS5 path, `EyeService`
  calls `tracker.feed(LineCleaner.clean(lines), began, slow = true)`, with `began` = the frame's time
  (`lastFrameAtMs`). The screen path is unchanged.
- Timing: after the TV got a line, `Log.i(TAG, "line <ms> ms frame→tv")`. The about text shows the
  last value and the average of the last 20 ("Son satır: 420 ms, ortalama 510 ms"); the phone has no
  adb, so Efe reads it there.

- [ ] **Step 1: Failing tests.** Adapt from CouchSubs' `StabilizerTest` into `LineCleanerTest`:
  `garbledWordsAreRemoved`, `usualTokensAreKept`, `strayPunctuationAndBoxEdgesAreRemoved`,
  `misreadPronounBecomesI`, `realPunctuationIsKept`, `readingDropsLinesThatWereOnlyNoise`,
  `buttonPromptsAreNotSubtitles`, `glyphReadAsDigitIsAPrompt`, `actionLabelsAreNotSubtitles`, plus
  `boxIsKept`. Adapt `ReadPlausibilityTest` (`sharedVectors`, `existingSubtitleFixturesAreKept`).
  Add to `TalkTrackerTest`:

```kotlin
@Test fun finishedSentenceGoesOutOnFirstLook() =
    assertEquals(1, TalkTracker().feed(read("We need to move."), 0.0, slow = true).size)
@Test fun unfinishedLineWaitsForSecondLook() {
    val t = TalkTracker()
    assertEquals(0, t.feed(read("We need to"), 0.0, slow = true).size)
    assertEquals(1, t.feed(read("We need to"), 0.1, slow = true).size)
}
@Test fun meaningChangingRereadIsANewTalk() {
    val t = TalkTracker(); t.feed(read("I can do it."), 0.0, slow = true)
    assertEquals("I can't do it.", t.feed(read("I can't do it."), 0.1, slow = true).single().english)
}
@Test fun spellingNoiseIsNotANewTalk() {
    val t = TalkTracker(); t.feed(read("I can't do it."), 0.0, slow = true)
    assertTrue(t.feed(read("I cant do it."), 0.1, slow = true).isEmpty())
}
```

  Also adapt `twoSpeakersWithOverlappingWordsAreBothTranslated` and `flickeringHudDoesNotSpam` to
  `TalkTracker` + `LineCleaner`. A test that already passes before the change stays as a guard; say
  so in the report.
- [ ] **Step 2: Run, see them fail.**
- [ ] **Step 3: Implement** the helpers, `LineCleaner`, `meaningChanged`, the `TalkTracker` change and
  the `EyeService` wiring and timing.
- [ ] **Step 4: Whole suite green.**
- [ ] **Step 5: Commit:** `Readings from the PS5 are cleaned and confirmed as CouchSubs does before they become talks`

### Task 6: On-phone translation layer (spec step 2, part 2)

**Files:**
- Create: `local/Sentences.kt`, `local/Glossary.kt`, `local/TurkishSuffix.kt`, `local/TermProtector.kt`, `local/SpeakerNameGuard.kt`, `local/PhoneEngine.kt`
- Modify: `Engines.kt`, `Settings.kt`, `EyeService.chooseEngines()`, `MainActivity.kt` (row
  "Çevirici: Telefonda (hızlı) / Gemini / Laptop")
- Test: `local/SentencesTest.kt`, `GlossaryTest.kt`, `TurkishSuffixTest.kt`, `TermProtectorTest.kt`, `SpeakerNameGuardTest.kt`, `PhoneEngineTest.kt`; `EnginesTest.kt`

**Interfaces:**
- Consumes: `Engine`, `Translator(pack, cache, engines)`, `TextCache`, `GamePack(game, names, terms, lines, patch)`, `splitSpeaker` (`TextLogic.kt`), `DeviceEngine`.
- Produces:
  - `object Sentences { fun split(text: String): List<String> }` (CouchSubs' `core/SubtitleSegmenter`)
  - `class Glossary`:
    - `fun find(text: String): List<TermMatch>`
    - `fun turkish(english: String): String?`
    - `fun keepingNames(names: Collection<String>, text: String): Glossary`
    - `companion fun of(pack: GamePack): Glossary`: `pack.terms` (English → Turkish) plus
      `pack.names`, which are the phone's hidden-name list and are kept as written.
  - `object TurkishSuffix { fun attach(term: String, suffix: String, apostrophe: Char = '\''): String }`:
    re-harmonises the suffix the machine put on a placeholder, by the term's written last vowel.
  - `data class Slot(val placeholder: String, val english: String, val turkish: String)`,
    `data class Protected(val text: String, val slots: List<Slot>)`,
    `object TermProtector { fun protect(text: String, glossary: Glossary): Protected; fun restore(output: String, slots: List<Slot>): String? }`
  - `class SpeakerNameGuard { fun learn(name: String); fun occurring(names: Collection<String>, text: String, exact: Boolean): List<String>; fun leaksKeptWord(key: String, translation: String): Boolean }`
  - `class PhoneEngine(machine: (String) -> String, glossary: () -> Glossary, guard: SpeakerNameGuard) : Engine`
    - `name = "Telefon"`. It is not `ROUGH`, so `Translator` caches its answers in the existing
      `TextCache`.
    - For each text:
      1. Split off the speaker. The guard learns the name, and the name stays untranslated in front.
      2. Split the rest into sentences.
      3. A sentence of fewer than 4 words gets the previous sentence as context, the way
         `FreeTranslation.translate` does it.
      4. An all-capitals line goes to the machine in sentence case.
      5. Terms are protected, the machine runs, then terms are restored. If the restore fails, the
         answer is translated again without protection.
    - The result is `null` for a text whose machine call throws.
  - `DeviceEngine.machine(text: String): String`: a blocking ML Kit call with a 10 s timeout.
  - `fun engineOrder(translator: String, laptopSet: Boolean, geminiKeySet: Boolean): List<String>` in `Engines.kt`.
  - `Settings.translator: String`: `"phone"` (default), `"gemini"` or `"laptop"`.
    `chooseEngines()` builds the list from `engineOrder`. The game pack's own lines still come
    first, as `Translator` does today.

- [ ] **Step 1: Failing tests.** Adapt `SpeakerNameGuardTest` (`speakerNamesAreKeptOnlyWhenWrittenAsNames`,
  `learnedSpeakerNameIsKeptInsideSentences`) and add:

```kotlin
@Test fun phoneChoiceUsesNoGeminiEvenWithKey() {
    assertEquals(listOf("phone"), engineOrder("phone", laptopSet = true, geminiKeySet = true))
    assertEquals(listOf("gemini", "phone"), engineOrder("gemini", laptopSet = false, geminiKeySet = true))
    assertEquals(listOf("phone"), engineOrder("gemini", laptopSet = false, geminiKeySet = false))
    assertEquals(listOf("laptop", "phone"), engineOrder("laptop", laptopSet = true, geminiKeySet = false))
}
@Test fun suffixFollowsTheName() {
    assertEquals("Aiden'e", TurkishSuffix.attach("Aiden", "a"))
    assertEquals("Marcus'u", TurkishSuffix.attach("Marcus", "ı"))
    assertEquals("Chicago'da", TurkishSuffix.attach("Chicago", "da"))
}
@Test fun packNamesAreKept()             // Glossary.of(GamePack(names = listOf("Aiden Pearce", "Marcus"))).find("Marcus met Aiden Pearce") has 2 matches, each turkish == english
@Test fun packTermIsUsed()               // GamePack(terms = mapOf("fixer" to "tetikçi")): turkish("fixer") == "tetikçi"
@Test fun protectedTermComesBack()       // protect("Aiden Pearce is here") hides "Aiden"; restore("<its placeholder> burada", slots) == "Aiden Pearce burada"
@Test fun lostPlaceholderGivesNull()
@Test fun sentencesAreSplitAtTheirEnds() // "We go now. Okay?" -> ["We go now.", "Okay?"]
// PhoneEngineTest, with a fake machine that records its inputs:
@Test fun speakerNameIsNotTranslated()   // "MARCUS: We go now." -> answer starts with "MARCUS: "
@Test fun shortSentenceGetsContext()     // for "We go now. Okay." some input holds both sentences
@Test fun keptNameIsNotGivenToTheMachine() // pack name "Marcus": no input contains "Marcus"
@Test fun allCapsLineGoesInSentenceCase()  // "WE GO NOW." -> the machine sees "We go now."
@Test fun machineFailureGivesNull()
```

- [ ] **Step 2: Run, see them fail.**
- [ ] **Step 3: Implement** the `local` package (CouchSubs' `FreeTranslation`, `FreeLineTranslator`,
  `MlKitTranslator`, `SpeakerNameGuard`, cut to these interfaces). Then add `DeviceEngine.machine`,
  `engineOrder`, the setting, `chooseEngines` and the row.
- [ ] **Step 4: Whole suite green**; phone APK.
- [ ] **Step 5: Watch Dogs with Efe** (spec step 2).
  - PS5 source, "Telefonda (hızlı)". Turkish appears on the TV, and the about text shows the
    frame→TV times.
  - Remind him first: only one Remote Play client at a time, so close CouchSubs. If he opens
    CouchSubs again for comparison: Ayarlar › Çeviri › Ortak havuz stays off.
- [ ] **Step 6: Commit:** `A phone translates by itself as CouchSubs does: sentences, context, names and terms kept`

### Task 7: Start everything from the phone (spec step 3)

**Files:**
- Create: `adb/AdbKey.kt`, `adb/AdbConnection.kt`, `adb/TvOpener.kt`
- Modify: `EyeService.kt` (the start sequence), `play/PlayStatus.kt` (TV part)
- Test: `adb/AdbKeyTest.kt`, `adb/AdbConnectionTest.kt` (with CouchSubs' `FakeAdbd`, adapted), `adb/TvOpenerTest.kt`

**Interfaces:**
- Consumes: `Settings.tv` (`"address:port"`; adb uses the address with port 5555), `Consoles`,
  `StreamSession`, `PlayStatus`.
- Produces:
  - `class AdbKey(dir: File)`:
    - Loads or creates an RSA-2048 pair in `filesDir/adb/` (`adbkey`, PKCS#8).
    - `val publicKey: ByteArray`: adb's 524-byte key layout, base64, then `" efelingo@phone"` and a
      NUL.
    - `fun sign(token: ByteArray): ByteArray`: RSA PKCS#1 v1.5 over the SHA-1 DigestInfo prefix
      plus the token, as adb expects.
  - `class AdbConnection`:
    - `companion fun connect(host: String, port: Int = 5555, key: AdbKey, onApprovalNeeded: () -> Unit, approvalTimeoutMs: Long = 90_000, connectTimeoutMs: Int = 3_000): AdbConnection`
    - `fun shell(command: String): String`
    - `fun close()`
    - It throws `AdbException(val problem: AdbProblem)`, with
      `enum class AdbProblem { REFUSED, TIMEOUT, APPROVAL_TIMEOUT, PROTOCOL }`.
    - Plain TCP only (CouchSubs' Android-TV path). A device asking for TLS is `PROTOCOL`.
  - `object TvOpener { fun open(tvHost: String, key: AdbKey, onApprovalNeeded: () -> Unit, approvalTimeoutMs: Long = 90_000): TvOpenResult }`:
    runs `am start -n com.efe.altyazitr/.MainActivity`. It never throws.
  - `enum class TvOpenResult(val turkish: String)`:
    - `OPENED("TV'de açık")`
    - `WAITING_APPROVAL("TV'deki hata ayıklama sorusunda \"Her zaman izin ver\"i seç.")`
    - `APPROVAL_TIMEOUT("TV'deki izin sorusu yanıtlanmadı. Başla'ya yeniden bas.")`
    - `DEBUGGING_OFF("TV'de USB hata ayıklama kapalı. TV'de Geliştirici seçenekleri'nden aç.")`
    - `NOT_FOUND("TV bulunamadı. TV açık mı, aynı ağda mı?")`
    - `FAILED("TV'de Efelingo açılamadı.")`
- Start sequence (`EyeService`, on Başla), in this order:
  1. Discover and find the saved console; if it moved, save `at(newHost)`.
  2. If it is asleep: `wake`, then check every 2 s for up to 30 s. If it is still asleep, the status
     says "PS5 uyanmadı. PS5'te \"Ağdan açmayı etkinleştir\" ve \"İnternete bağlı kal\" açık olmalı."
  3. `StreamSession.start()`.
  4. On a background thread, `TvOpener.open`. The stream never waits for the TV, and the status
     shows the TV part.

- [ ] **Step 1: Failing tests.**

```kotlin
@Test fun keyIsCreatedOnceAndReused()      // two AdbKey(dir) give the same publicKey
@Test fun publicKeyHasAdbLayout()          // base64 part decodes to 524 bytes; first little-endian int == 64
@Test fun signatureVerifiesWithPublicKey() // java.security "NONEwithRSA" verify of DigestInfo(SHA-1)+token
@Test fun connectsWithKnownKey()           // FakeAdbd accepts the signature -> CNXN, no approval callback
@Test fun sendsPublicKeyWhenSignatureRefused() // onApprovalNeeded called once, then CNXN
@Test fun shellReturnsOutput()             // FakeAdbd answers "Starting: Intent" to shell:am start ...
@Test fun approvalTimeoutBecomesAResult() =
    assertEquals(TvOpenResult.APPROVAL_TIMEOUT, TvOpener.open("127.0.0.1:${silentAdbd.port}", key, {}, approvalTimeoutMs = 200))
@Test fun refusedPortMeansDebuggingOff() =
    assertEquals(TvOpenResult.DEBUGGING_OFF, TvOpener.open("127.0.0.1:${closedPort()}", key, {}))
@Test fun tvPartOfStatus() =
    assertEquals("PS5'e bağlı · 30 kare/sn · TV'de açık", PlayStatus.line(SessionState.Streaming(1920, 1080), 30f, TvOpenResult.OPENED.turkish))
```

  (`TvOpener.open` takes `host` or `host:port`, so the tests can use a local fake.)
- [ ] **Step 2: Run, see them fail.**
- [ ] **Step 3: Implement** `adb` (CouchSubs' `tv/AdbConnection.kt` and its `AdbKey`) and the start
  sequence.
- [ ] **Step 4: Whole suite green**; phone APK.
- [ ] **Step 5: With Efe** (spec step 3).
  - Setup: the PS5 is in rest mode, the TV is on, and Efelingo on the TV is closed.
  - Efe presses Başla. The PS5 wakes, the stream starts, and Efelingo opens on the TV.
  - The first time, the TV asks to allow the phone. Efe allows it himself; Claude never grants it.
  - Subtitles appear. Remind him that the TV's USB debugging must stay on.
- [ ] **Step 6: Commit:** `One Başla wakes the PS5, connects and opens Efelingo on the television`

### Task 8: Simple flow and look (spec step 4)

**Files:**
- Create: `play/SetupSteps.kt`, `play/SubtitleOffTip.kt`
- Modify: `MainActivity.kt`. The PS5 rows of Tasks 2–3 become the setup page. After setup, the page
  shows the Başla/Durdur button, the status line and the album. A "PS5 eşlemesini sil" row asks
  first, then calls `PlayStore.forget()`.
- Test: `play/SetupStepsTest.kt`, `play/SubtitleOffTipTest.kt`

**Interfaces:**
- Produces: `object SetupSteps { fun next(accountSaved: Boolean, consoleSaved: Boolean, tvSet: Boolean): Int }`
  (1 PSN, 2 PS5 code, 3 TV, 0 done) and
  `class SubtitleOffTip(quietMs: Long = 180_000) { fun streaming(nowMs: Long); fun line(nowMs: Long); fun shouldTell(nowMs: Long): Boolean }`.
  It tells after 3 streaming minutes with no confirmed line. Its text is
  "Altyazı görünmüyor. Oyunda altyazıyı aç."
- Exact copy for the steps:
  1. "PSN'e gir (ikinci hesap)": "Sony'nin sayfası açılır. Şifreni oraya sen yazarsın, Efelingo
     görmez."
  2. "PS5 kodunu yaz": "PS5'te ikinci hesapla: Ayarlar › Sistem › Uzaktan Oynatma › Cihaz Bağla.
     Ekrandaki 8 haneli kodu yaz."
  3. "TV'yi seç": "Aynı ağdaki TV aranır." This uses the existing `findTv()` (8766).

  Buttons are "Başla" and "Durdur". Errors use the Turkish texts from Tasks 3, 4 and 7. The design
  stays Efelingo's own: notebook pages, its fonts and colours.

- [ ] **Step 1: Failing tests.**

```kotlin
@Test fun setupAsksInOrder() {
    assertEquals(1, SetupSteps.next(false, false, false)); assertEquals(2, SetupSteps.next(true, false, true))
    assertEquals(3, SetupSteps.next(true, true, false));  assertEquals(0, SetupSteps.next(true, true, true))
}
@Test fun tipAfterThreeQuietMinutes()   // streaming(0): shouldTell(179_999) false, shouldTell(180_001) true
@Test fun tipResetsWhenALineComes()      // line(100_000): shouldTell(200_000) false
```

- [ ] **Step 2: Run, see them fail.**
- [ ] **Step 3: Implement** and wire `SubtitleOffTip` to confirmed talks in `EyeService`.
- [ ] **Step 4: Whole suite green**; phone APK and TV APK build.
- [ ] **Step 5: With Efe** (spec step 4).
  - After "PS5 eşlemesini sil", Efe finishes the three steps on the phone alone.
  - Then the side-by-side test: the same Watch Dogs scene, first with CouchSubs, then with Efelingo.
    Efe decides.
  - If Efelingo is at least as good, he may uninstall CouchSubs.
- [ ] **Step 6: Commit:** `First run asks three things, then one Başla; errors say why and what to do`
