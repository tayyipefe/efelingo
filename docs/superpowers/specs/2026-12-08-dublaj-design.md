# Dublaj (Turkish voice) — short design

From the roadmap's Faz 6, which Efe set on 2026-12-08 ("Dublaj moduna geç"): the Turkish of every spoken line
is read aloud, on every version, as the last update.

## What the user gets
- A new notebook page **Dublaj** (its own tab, next to Görünüm), on Android, iPhone and PC.
  - **Dublaj:** Kapalı (default) / Cihazın sesi / Google sesi.
    - Cihazın sesi: the device's own Turkish voice. Free and works offline, but sounds a bit robotic.
    - Google sesi: Gemini's speech model. More natural, and it uses the player's own Gemini key, the same one as
      for translation. Only the Turkish text goes to Google. Choosing it with no key opens the key window first.
  - **Hız:** Normal / Hızlı (1.0 / 1.25), so the voice keeps up with the game.
  - **Karakterler:** Her birine ayrı ses / Tek ses.
  - **Sesi dene:** says a sample sentence with the chosen voice.
  - Notes: whether the device has a Turkish voice; what Google's voice answered last ("kota doldu", ...); and
    "Oyunun sesini biraz kıs ya da kulaklık tak."
- Only spoken lines (altyazı) are voiced. Whole-screen translations (Ekranı çevir) and menus are not.
- The speaker's name is not read. Sound notes in [brackets] or (parentheses) are dropped. Controller buttons
  are read as words (✕ çarpı, ○ daire, △ üçgen, □ kare).
- When a new line comes while the old one is still being read, the old one stops at once.
- The voice comes from the device that reads the game: the phone (also in "Okuyucu", while the TV shows the
  text), the iPhone, or the PC. The TV that only shows text says so on its Dublaj page.

## Voices per character
- A line without a name gets the first voice; each name gets a fixed voice from the rest, picked by a stable hash
  of its letters, so a character keeps the same voice across sessions.
- Google: 10 prebuilt voices, alternating deep and light ones (Charon, Kore, Puck, Aoede, Fenrir, Leda, Orus,
  Zephyr, Algenib, Despina). The docs give no gender, so a character may get a voice that does not fit;
  "Tek ses" is the way out.
- Device voice: the device's Turkish voices in turn, and a different pitch per voice number.

## Google's speech API (checked 2026-12-08 on aistudio.google.com/docs/speech-generation)
- POST `https://generativelanguage.googleapis.com/v1beta/interactions`, header `x-goog-api-key`.
- Body: `model`, `input: [{type: "user_input", content: [{type: "text", text}]}]`,
  `response_format: {type: "audio"}`, `generation_config: {speech_config: [{voice}]}`, `store: false`.
- Answer: base64 audio in `steps[] (type "model_output") → content[] (type "audio") → data`; a WAV with a RIFF
  header, 24 kHz, mono, 16-bit little-endian PCM. The parser also accepts headerless PCM and a generateContent
  `inlineData` answer.
- Model: `gemini-3.8-flash-lite-tts` first (fastest, cheapest on the player's key); on 404 the next one
  (`gemini-3.8-flash-tts`, then `gemini-3.1-flash-tts-preview`). If a 400 names `store`, the field is left out.
- The audio is fetched as soon as the translation arrives, so it is ready when the line is shown.
- Any failure: that line is read by the device voice and the page shows the verdict (GeminiCheck's words).

## Approaches
- **Voice on the reading device (chosen).** It already has the text, the key and the timing; nothing new
  goes over the network to the TV.
- Voice on the TV: the TV would need its own Turkish voice (often missing on Android TV) and the key.
- Pre-recorded voices per game: no, there is no such audio to use.

## Privacy
- GIZLILIK.md gains a Dublaj part: the device voice keeps everything on the device; Google's voice sends only
  the Turkish text of each spoken line with the player's key; no picture, no name list.

## Builder's calls
- Settings keys: `dub` (off/device/gemini), `dubFast` (bool), `dubVoices` (many/one).
- Tests cover the pure parts: the words to say, the voice choice, the request body, reading the answer, WAV.
