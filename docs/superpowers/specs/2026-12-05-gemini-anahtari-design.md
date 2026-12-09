# Gemini key in its place — short design

Approved by Efe on 2026-12-05 ("Onaylıyorum").

## Why
Efe asked that the user can add a Gemini key where it makes sense, and only if Gemini really helps.
Today the "Gemini anahtarı" row is always on the Okuma page, and when Gemini is chosen without a key,
or with a wrong key, the device quietly translates by itself: the user believes Gemini works when it does not.

## What the user gets
- The key row stands right under "Çevirici" and is shown only while "Gemini" is chosen.
- Choosing "Gemini" with no key opens a small window: Gemini needs a free key from Google;
  "Anahtar al" opens Google's key page (aistudio.google.com/apikey) and the window stays open;
  the key is pasted and saved with "Kaydet". "Vazgeç" leaves "Telefonda" chosen.
- On saving, the app tries the key at once with the single word "Hello" and the row says
  "çalışıyor", "anahtar yanlış", "kota doldu", "kredi bitti", "internet yok" or "cevap vermedi".
  The try costs one request of the free quota.
- Tapping the row with a saved key: "Değiştir", "Yeniden dene", "Sil". Deleting makes "Telefonda" the translator.
- The key is never shown; it only goes to Gemini. It is never logged.

## Approaches
- **Under Çevirici, shown with Gemini (chosen).** One tap from the choice it belongs to.
- A separate settings page: more taps, and the notebook has five tabs only.
- Sending the key from the laptop: useless while the laptop is off.

## Builder's calls
- Verdict from the API answer (checked against Google's error table): 200 works; 400 with
  `API_KEY_INVALID`, 401, 403 wrong key; 429 quota; 402 prepaid credit; no network (unknown host,
  refused, timed out) no internet; anything else no answer.
- The verdict is kept in settings so the row still tells it after a restart; changing the key clears it.
- On a television without a browser, "Anahtar al" says to open the address on the phone.
