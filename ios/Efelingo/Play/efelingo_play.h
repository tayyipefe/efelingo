/* SPDX-License-Identifier: AGPL-3.0-only */
/* Based on CouchSubs by Sinan Yorulmaz (https://github.com/yorulmazsinan/couchsubs), modified on 2026-12-06 */
/* The iPhone's bridge to libchiaki: the same work as tv/app/src/main/cpp/play-jni.c (search, wake, pairing, picture
 * stream at 1080p/720p 30 fps H.264, no sound, no controller input), with plain C callbacks instead of JNI. The H.264
 * samples go to Swift (VideoToolbox decodes them). Only this small API is seen by Swift; libchiaki's headers are not. */
#ifndef EFELINGO_PLAY_H
#define EFELINGO_PLAY_H

#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

/** 0 when libchiaki is ready (once per run). */
int efl_init(void);

/** Frees what this API handed out. */
void efl_free(void *pointer);

/** Asks every address in targets whether it is a PS5 (kinds 1) or PS4 (kinds 2); blocks for timeout_ms. The answers are
 * lines "address\tname\tawake\ttitle id\ttitle name\thost-id\tkind(5/4)\tsystem version" joined with "\n"; NULL when the
 * search could not start. Free with efl_free. */
char *efl_discover(const char *const *targets, int count, int timeout_ms, int kinds);

/** Wakes a resting console; 0 when the packet went. */
int efl_wake(const char *host, uint64_t credential, bool ps5);

typedef struct {
	/** 0 success, 1 the console refused or failed, 2 no answer, -1 could not start. */
	int code;
	/** The reason the console gave (such as 0x80108b09), else 0. */
	uint32_t reason;
	char nickname[0x21];
	uint8_t regist_key[0x10];
	uint8_t morning[0x10];
	uint8_t server_mac[6];
	/** libchiaki's error lines, NULL when none; free with efl_free. */
	char *errors;
} efl_regist_result;

/** Pairs with the console at host using the code on its "Cihaz Bağla" screen (blocks, up to ~30 s). target: 1000100 PS5,
 * 1000 PS4. account: the 8-byte PSN account ID. */
void efl_register(const char *host, const uint8_t *account, uint32_t pin, int target, bool broadcast, efl_regist_result *out);

enum { EFL_EVENT_CONNECTED = 1, EFL_EVENT_LOGIN_PIN = 2, EFL_EVENT_QUIT = 3 };

/** Session events come on libchiaki's thread; text may be NULL. */
typedef void (*efl_event_cb)(void *user, int type, int reason, const char *text);
/** One H.264 access unit (Annex B) on libchiaki's thread; valid only during the call. Return false when it could not be
 * decoded (libchiaki then asks the console for a new key frame). */
typedef bool (*efl_sample_cb)(void *user, const uint8_t *buf, size_t size, int32_t frames_lost, bool frame_recovered);

/** Starts a session; NULL on failure with the reason in *error (free with efl_free). */
void *efl_session_start(const char *host, const uint8_t *regist_key, size_t regist_key_size, const uint8_t *morning,
		size_t morning_size, const uint8_t *account, int width, int height, bool ps5, efl_sample_cb sample, efl_event_cb event,
		void *user, char **error);

/** Stops the session and waits for its threads; no callback comes afterwards. Never from a callback of the session. */
void efl_session_stop(void *session);

/** The error lines the session gathered, NULL when none; free with efl_free. */
char *efl_session_errors(void *session);

#ifdef __cplusplus
}
#endif

#endif
