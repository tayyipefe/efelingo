# Ekranı karart — short design

Approved by Efe on 2026-12-05 ("Onaylıyorum").

## Why
On the phone, after a while the screen turns off by itself; Android then puts Efelingo to sleep, Wi-Fi goes into
power saving (the low-latency Wi-Fi lock works only with the screen on) and the PS5 connection drops. CouchSubs met
the same and answers it with "Ekranı Karart" (its ScreenDimmer / ScreenDim); Efelingo does the same.

## What the user gets
1. While the PS5's picture is read, the phone screen never turns off by itself.
2. "Ekranı karart": the screen stays on but black, window brightness at its lowest (0.01), system bars hidden.
   Reading and sending to the TV go on.
3. In "Okuyucu", the screen darkens by itself when the PS5's picture first comes in a session; Başla page row
   "Başlayınca karart" (Açık / Kapalı, Açık by default) turns that off. After a wake it does not darken again by itself
   until the next start.
4. A touch or the back key wakes it; it also wakes when reading stops or the app is left.
5. On darkening, a very faint "Dokununca açılır" shows for 4 s and fades; its place changes each time.
6. In "Tek başına" the Turkish is on the phone, so it never darkens; the screen only stays on.
7. While darkening is allowed, a hand-drawn "Ekranı karart" button stands on the left page, right of "Son konuşma".

## Approaches
- **CouchSubs' way (chosen):** keep the screen on and black. Works on every phone, no extra permission.
- Let the screen turn off and keep Wi-Fi with locks only: Android ends the low-latency lock with the screen off,
  and Xiaomi stops apps with the screen off; this is what drops today.

## Builder's calls
- The rule lives in a tested `ScreenDimmer` adapted from CouchSubs (AGPL header, NOTICE entry).
- Brightness before darkening is kept and given back on wake.
- The TV never darkens: the rule needs the PS5 read on this device.
