# iPhone: Android features plan

**Request (2026-12-06):** "beğendim ama Android sürümündeki mükemmel özelliklerin hepsini ekle".
**Rule:** keep 0.2's simple use. Each feature goes into its own tab or sheet, so the existing pages stay as plain as they are now.
**Execution:** build without questions. Each group is handed over as a new version: build it in the cloud and put the ipa on the Desktop.

## Global constraints
- The logic lives in `ios/Core` (Foundation only). Its tests are the Android tests ported to XCTest and run on Linux in CI.
- A commit with "[yalnız test]" in its message runs only the logic tests and skips the Mac build.
- Code and comments are in English; the screens are in Turkish. Use the notebook look from `ios/Efelingo/App/Notebook.swift`.
- Nothing personal goes to git. Lessons and memory stay in the app's own folder.

## Version groups (in this order)
1. **0.3 Öğren** (done: commits 82c6376..d940a4c)
   - LessonBook and AnkiFile go into Core, with the LessonBookTest and AnkiFileTest cases.
   - Word meanings come from the chosen translator.
   - The words of the last line stand on Başla.
   - A new Öğren tab has: tally, "Kelime kelime oku" (each word's Turkish under it, read aloud), "Kelime sına" (four answers), most frequent words, "Anki'ye aktar" (share sheet), "Defteri sil".
   - "Ekranı karart": black overlay and brightness down while reading; a touch wakes it. "Başlayınca karart" is on by default.
2. **0.4 Görünüm** (done: commits 2dd7a70..e9887a5, with the opening film acilis.mp4 and clearer PSN, PS5 and TV-code steps)
   - The place and look of the TV subtitle: drawn TV, "İngilizceyi takip et" or "Sabit yer", size.
   - Colours: background, text and name colours, including "Bulanık".
   - Sent to the TV as on Android (Place, Placing, TalkColors, Link messages).
3. **0.5 Oyun seç** (done: commits 379fcfa..24687d8)
   - games.json (78 games) with names and terms; "Oyun seç" sheet on Başla, "Her oyun" first, with search.
   - Apple's translation runs through PhoneEngine (the CouchSubs pipeline of Android): sentence by sentence, short sentences with context, names and terms kept behind placeholders, Turkish suffixes rebuilt.
   - Gemini is told the game, its names and terms. A badly read speaker becomes the game's name. Öğren lines carry the game.
4. **0.6 Ekranı çevir + Ekran hafızası** (done: commits 77989fd..b1e76e9)
   - Core: Patch/Patches, Blur, Backdrop, Block/blocks, LiveScreen, ScreenMemory, MemoryFiles, FrameColour, PatchLook, with the Android tests (PatchesTest, BlocksTest, BackdropTest, BlurTest, LiveScreenTest, ScreenMemoryTest, MemoryFilesTest) ported.
   - "Ekranı çevir" on Başla (after Başlat): the PS5 picture on the iPhone with the Turkish over the English (blur, the game's own colours, or a box). A touch shows the English. "Yeniden çevir" and "Kapat". With a TV, `/patches` goes there too for 20 s.
   - "Her şeyi çevir: Basınca / Her zaman" on Başla. Her zaman reads the whole screen every 2 s when it changed. Its texts go to the TV (`live`, kept 9 s) and stand on Başla as "Ekrandaki yazılar". A screen seen before comes from ScreenMemory at once.
   - Bulanık: with the Bulanık box, the whole frame goes blurred (80x45) with each subtitle, as on Android.
   - Çeviri > Hafıza counts the kept translations and screens and clears them (not while reading). Yardım tells all of it.

## Rulings
- **Word meanings.** Android uses the offline ML Kit; nothing leaves the phone. On the iPhone they come from Apple's translation (iOS 18, on the device). If that is missing, they come from Gemini, only when Gemini is the chosen translator. Those words are part of lines already sent to Gemini.
  - Cost if wrong: on Gemini, single words also go to Google.
- **Tab count.** Öğren becomes a fifth tab, as on the Android notebook. The other pages are not crowded.
- **Dark screen at start only with a TV.** "Başlayınca karart" darkens the iPhone at the PS5's first picture only when a television is chosen. Without a TV the Turkish stands on the iPhone, so a black screen would hide it. The "Ekranı karart" button works in both cases.
  - Cost if wrong: someone without a TV who wants the dark screen at start must press the button once.
- **Lookups never start while a screen draws.** Missing meanings are asked once per line (`.task(id:)`), when a line is recorded, and when Öğren opens (`catchUp`). If asking on every draw failed, the page would draw and ask again in a loop.
- **No game name on lines before 0.5.** Lines kept before 0.5 have no game; from 0.5 on each line carries the chosen game.
- **Ekran hafızası moves to 0.6.** It keeps whole-screen patches, which only the screen translation of 0.6 makes.
- **A new game counts from the next line.** Android stops the reading when the game changes; the iPhone reads the chosen game on every line, so the reading goes on.
  - Cost if wrong: a line asked just before the change may come with the old game's names.
- **Gemini's terms in a fixed order.** Android sends the first 60 terms in the file's order; Swift's dictionary has no order, so they go sorted. games.json has far fewer than 60 terms per game, so all of them go either way.
- **Görünüm is its own tab, next to Başla (0.7).** Until 0.6 it sat under Bağlantı > Televizyon, and Efe could not find it ("saklamışsın resmen", 2026-12-07). The notebook's tabs are drawn by the app, so six fit side by side without scrolling; no notification or corner icon is needed. Without a TV, a note at its top says the settings are for the TV's Turkish.
- **Bulanık without the picture.** The blurred sheet needs the PS5's colour picture, which comes with 0.6. Until then the TV draws its plain Bulanık box. The drawn TV on the iPhone already shows the blur.
- **The PS5 picture's colours are read as full-range BT.709.** The decoder gives full-range brightness and colour planes; video range is turned to full range first. Android turns narrow range into colours.
  - Cost if wrong: the wipe and blur colours are a little off; the Turkish still reads, because its letters' colour is chosen against what lies behind.
- **Ekranı çevir also on the phone with a TV.** As on Android, the picture with the Turkish always opens on the iPhone; with a TV the texts go there too.
- **Her zaman on the phone is a list.** Android draws the live texts over the Remote Play app. The iPhone shows no game picture while reading, so the live texts stand on Başla as a list (Turkish over English). With a TV they go over the game there.
  - Cost if wrong: without a TV, the live texts are not where they stand on the screen.
- **Hafıza is cleared only while stopped.** The running translator keeps its memory open; clearing then would be undone by its next save.
- **Opening film at every cold start.** Android also plays it on every launch. A touch skips it, and a film that does not start lets the app go on after 20 s.
