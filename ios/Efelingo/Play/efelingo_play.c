/* SPDX-License-Identifier: AGPL-3.0-only */
/* Based on CouchSubs by Sinan Yorulmaz (https://github.com/yorulmazsinan/couchsubs), modified on 2026-12-06 */
/* See efelingo_play.h. A plain-C copy of tv/app/src/main/cpp/play-jni.c: the rules (sweep pacing, error lines, quit
 * codes, the display sink that must be set) are the same; logging goes to the system log with the tag AltyaziTR. */

#include "efelingo_play.h"

#include <chiaki/common.h>
#include <chiaki/discovery.h>
#include <chiaki/log.h>
#include <chiaki/regist.h>
#include <chiaki/session.h>
#include <chiaki/thread.h>
#include <chiaki/time.h>

#include <arpa/inet.h>
#include <netinet/in.h>
#include <os/log.h>
#include <pthread.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>

#define LOG_MASK (CHIAKI_LOG_ERROR | CHIAKI_LOG_WARNING | CHIAKI_LOG_INFO)
#define MAX_ERRORS 8
#define MAX_CONSOLES 32

/* --- Log --- */

static os_log_t efl_log_handle;
static pthread_once_t efl_log_once = PTHREAD_ONCE_INIT;

static void efl_log_make(void)
{
	efl_log_handle = os_log_create("com.efe.efelingo", "AltyaziTR");
}

static os_log_t efl_log(void)
{
	pthread_once(&efl_log_once, efl_log_make);
	return efl_log_handle;
}

/* A log that keeps the error lines: Swift tells the person the reason from them. */
typedef struct {
	ChiakiMutex mutex;
	char *errors[MAX_ERRORS];
	int count;
	uint32_t reason;
} efl_sink;

static const char efl_reason_prefix[] = "Reported Application Reason: 0x";

static void efl_sink_cb(ChiakiLogLevel level, const char *message, void *user)
{
	if(!message)
		return;
	os_log_type_t type = (level & CHIAKI_LOG_ERROR) ? OS_LOG_TYPE_ERROR : (level & CHIAKI_LOG_WARNING) ? OS_LOG_TYPE_DEFAULT : OS_LOG_TYPE_INFO;
	os_log_with_type(efl_log(), type, "%{public}s", message);
	efl_sink *sink = user;
	if(!sink)
		return;
	chiaki_mutex_lock(&sink->mutex);
	/* the console's reason for a refusal is only in the log, not in the event */
	const char *found = strstr(message, efl_reason_prefix);
	if(found)
	{
		char *end = NULL;
		unsigned long value = strtoul(found + sizeof(efl_reason_prefix) - 1, &end, 16);
		if(end != found + sizeof(efl_reason_prefix) - 1)
			sink->reason = (uint32_t)value;
	}
	if((level & CHIAKI_LOG_ERROR) && sink->count < MAX_ERRORS)
		sink->errors[sink->count++] = strdup(message);
	chiaki_mutex_unlock(&sink->mutex);
}

static void efl_sink_init(efl_sink *sink)
{
	memset(sink, 0, sizeof(*sink));
	chiaki_mutex_init(&sink->mutex, false);
}

static void efl_sink_fini(efl_sink *sink)
{
	for(int i = 0; i < sink->count; i++)
		free(sink->errors[i]);
	sink->count = 0;
	chiaki_mutex_fini(&sink->mutex);
}

/* The error lines one under the other (NULL when none); bytes outside ASCII become '?'. */
static char *efl_sink_errors(efl_sink *sink)
{
	chiaki_mutex_lock(&sink->mutex);
	size_t total = 0;
	for(int i = 0; i < sink->count; i++)
		total += strlen(sink->errors[i]) + 1;
	char *joined = NULL;
	if(total > 0)
	{
		joined = calloc(1, total + 1);
		if(joined)
		{
			for(int i = 0; i < sink->count; i++)
			{
				strcat(joined, sink->errors[i]);
				strcat(joined, "\n");
			}
			for(char *c = joined; *c; c++)
				if(*c & 0x80) *c = '?';
		}
	}
	chiaki_mutex_unlock(&sink->mutex);
	return joined;
}

void efl_free(void *pointer)
{
	free(pointer);
}

/* --- Start --- */

static pthread_once_t efl_once = PTHREAD_ONCE_INIT;
static int efl_init_result = -1;

static void efl_init_once(void)
{
	efl_init_result = (int)chiaki_lib_init();
}

int efl_init(void)
{
	pthread_once(&efl_once, efl_init_once);
	return efl_init_result;
}

/* --- Search and wake --- */

#define EFL_KIND_PS5 1
#define EFL_KIND_PS4 2

typedef struct {
	ChiakiMutex mutex;
	char *found[MAX_CONSOLES];
	int count;
	int kinds;
} efl_discover_ctx;

static void efl_discovery_cb(ChiakiDiscoveryHost *host, void *user)
{
	efl_discover_ctx *ctx = user;
	if(!host || !host->host_addr)
		return;
	bool ps5 = chiaki_discovery_host_is_ps5(host);
	if(!(ctx->kinds & (ps5 ? EFL_KIND_PS5 : EFL_KIND_PS4)))
		return;
	char line[1024];
	snprintf(line, sizeof(line), "%s\t%s\t%d\t%s\t%s\t%s\t%d\t%s", host->host_addr,
			host->host_name ? host->host_name : (ps5 ? "PS5" : "PS4"),
			host->state == CHIAKI_DISCOVERY_HOST_STATE_READY ? 1 : 0,
			host->running_app_titleid ? host->running_app_titleid : "",
			host->running_app_name ? host->running_app_name : "",
			host->host_id ? host->host_id : "",
			ps5 ? 5 : 4,
			host->system_version ? host->system_version : "");
	for(char *c = line; *c; c++)
		if(*c == '\n' || *c == '\r') *c = ' ';
	for(char *c = line; *c; c++)
		if(*c & 0x80) *c = '?';
	chiaki_mutex_lock(&ctx->mutex);
	bool seen = false;
	size_t key = strcspn(line, "\t");
	for(int i = 0; i < ctx->count; i++)
		if(strncmp(ctx->found[i], line, key) == 0 && ctx->found[i][key] == '\t')
		{
			/* the newest answer of the same console counts (its state changes when it wakes) */
			free(ctx->found[i]);
			ctx->found[i] = strdup(line);
			seen = true;
		}
	if(!seen && ctx->count < MAX_CONSOLES)
		ctx->found[ctx->count++] = strdup(line);
	chiaki_mutex_unlock(&ctx->mutex);
}

/* A sweep of the home network is paced (as SweepPacing): two rounds, 4 ms between packets. */
#define EFL_SWEEP_MIN_TARGETS 8
#define EFL_SWEEP_ROUNDS 2
#define EFL_SWEEP_PACE_MS 4

static void efl_sleep_ms(unsigned int ms)
{
	struct timespec ts = { ms / 1000, (long)(ms % 1000) * 1000000L };
	nanosleep(&ts, NULL);
}

char *efl_discover(const char *const *targets, int count, int timeout_ms, int kinds)
{
	if(!targets || count <= 0)
		return calloc(1, 1);

	ChiakiLog log;
	chiaki_log_init(&log, CHIAKI_LOG_ERROR, efl_sink_cb, NULL);
	ChiakiDiscovery discovery;
	if(chiaki_discovery_init(&discovery, &log, AF_INET) != CHIAKI_ERR_SUCCESS)
		return NULL;

	efl_discover_ctx ctx;
	memset(&ctx, 0, sizeof(ctx));
	ctx.kinds = (kinds & (EFL_KIND_PS5 | EFL_KIND_PS4)) ? (kinds & (EFL_KIND_PS5 | EFL_KIND_PS4)) : EFL_KIND_PS5;
	chiaki_mutex_init(&ctx.mutex, false);
	ChiakiDiscoveryThread thread;
	if(chiaki_discovery_thread_start(&thread, &discovery, efl_discovery_cb, &ctx) != CHIAKI_ERR_SUCCESS)
	{
		chiaki_discovery_fini(&discovery);
		chiaki_mutex_fini(&ctx.mutex);
		return NULL;
	}

	struct sockaddr_in *addresses = calloc((size_t)count, sizeof(struct sockaddr_in));
	int address_count = 0;
	for(int i = 0; addresses && i < count; i++)
	{
		if(!targets[i])
			continue;
		struct sockaddr_in *address = &addresses[address_count];
		address->sin_family = AF_INET;
		address->sin_len = sizeof(struct sockaddr_in);
		if(inet_pton(AF_INET, targets[i], &address->sin_addr) == 1)
			address_count++;
	}

	/* one packet per kind: port and protocol version differ (PS5 9302/00030010, PS4 987/00020020) */
	char version_ps5[] = CHIAKI_DISCOVERY_PROTOCOL_VERSION_PS5;
	char version_ps4[] = CHIAKI_DISCOVERY_PROTOCOL_VERSION_PS4;
	struct { uint16_t port; char *version; } probes[2];
	int probe_count = 0;
	if(ctx.kinds & EFL_KIND_PS5)
	{
		probes[probe_count].port = CHIAKI_DISCOVERY_PORT_PS5;
		probes[probe_count++].version = version_ps5;
	}
	if(ctx.kinds & EFL_KIND_PS4)
	{
		probes[probe_count].port = CHIAKI_DISCOVERY_PORT_PS4;
		probes[probe_count++].version = version_ps4;
	}
	ChiakiDiscoveryPacket packet;
	memset(&packet, 0, sizeof(packet));
	packet.cmd = CHIAKI_DISCOVERY_CMD_SRCH;
	uint64_t end = chiaki_time_now_monotonic_ms() + (uint64_t)(timeout_ms > 0 ? timeout_ms : 0);
	int sweep = address_count > EFL_SWEEP_MIN_TARGETS;
	int round = 0;
	do
	{
		if(!sweep || round < EFL_SWEEP_ROUNDS)
		{
			for(int i = 0; i < address_count; i++)
			{
				if(sweep && chiaki_time_now_monotonic_ms() >= end)
					break;
				for(int p = 0; p < probe_count; p++)
				{
					packet.protocol_version = probes[p].version;
					addresses[i].sin_port = htons(probes[p].port);
					chiaki_discovery_send(&discovery, &packet, (struct sockaddr *)&addresses[i], sizeof(struct sockaddr_in));
				}
				if(sweep)
					efl_sleep_ms(EFL_SWEEP_PACE_MS);
			}
		}
		round++;
		efl_sleep_ms(500);
	} while(chiaki_time_now_monotonic_ms() < end);

	chiaki_discovery_thread_stop(&thread);
	chiaki_discovery_fini(&discovery);
	free(addresses);

	size_t total = 1;
	for(int i = 0; i < ctx.count; i++)
		total += strlen(ctx.found[i]) + 1;
	char *result = calloc(1, total);
	for(int i = 0; i < ctx.count; i++)
	{
		if(result)
		{
			strcat(result, ctx.found[i]);
			strcat(result, "\n");
		}
		free(ctx.found[i]);
	}
	chiaki_mutex_fini(&ctx.mutex);
	return result;
}

int efl_wake(const char *host, uint64_t credential, bool ps5)
{
	if(!host)
		return -1;
	ChiakiLog log;
	chiaki_log_init(&log, CHIAKI_LOG_ERROR, efl_sink_cb, NULL);
	ChiakiErrorCode err = chiaki_discovery_wakeup(&log, NULL, host, credential, ps5);
	return err == CHIAKI_ERR_SUCCESS ? 0 : (int)err;
}

/* --- Pairing --- */

typedef struct {
	ChiakiMutex mutex;
	ChiakiCond cond;
	bool done;
	ChiakiRegistEventType type;
	bool has_host;
	ChiakiRegisteredHost host;
} efl_regist_ctx;

static void efl_regist_event(ChiakiRegistEvent *event, void *user)
{
	efl_regist_ctx *ctx = user;
	chiaki_mutex_lock(&ctx->mutex);
	if(!ctx->done)
	{
		ctx->type = event ? event->type : CHIAKI_REGIST_EVENT_TYPE_FINISHED_FAILED;
		if(event && event->type == CHIAKI_REGIST_EVENT_TYPE_FINISHED_SUCCESS && event->registered_host)
		{
			ctx->host = *event->registered_host;
			ctx->has_host = true;
		}
		ctx->done = true;
	}
	chiaki_mutex_unlock(&ctx->mutex);
	chiaki_cond_signal(&ctx->cond);
}

static bool efl_regist_done(void *user)
{
	return ((efl_regist_ctx *)user)->done;
}

void efl_register(const char *host, const uint8_t *account, uint32_t pin, int target, bool broadcast, efl_regist_result *out)
{
	memset(out, 0, sizeof(*out));
	out->code = -1;
	if(!host || !account)
		return;
	efl_sink sink;
	efl_sink_init(&sink);
	ChiakiLog log;
	chiaki_log_init(&log, LOG_MASK, efl_sink_cb, &sink);

	efl_regist_ctx ctx;
	memset(&ctx, 0, sizeof(ctx));
	chiaki_mutex_init(&ctx.mutex, false);
	chiaki_cond_init(&ctx.cond);

	ChiakiRegistInfo info;
	memset(&info, 0, sizeof(info));
	info.target = (ChiakiTarget)target;
	info.host = host;
	/* without the multicast permission of a paid Apple account the iPhone asks the console's own address */
	info.broadcast = broadcast;
	info.psn_online_id = NULL;
	memcpy(info.psn_account_id, account, CHIAKI_PSN_ACCOUNT_ID_SIZE);
	info.pin = pin;
	info.console_pin = 0;
	info.holepunch_info = NULL;
	info.rudp = NULL;

	ChiakiRegist regist;
	ChiakiErrorCode err = chiaki_regist_start(&regist, &log, &info, efl_regist_event, &ctx);
	if(err == CHIAKI_ERR_SUCCESS)
	{
		chiaki_mutex_lock(&ctx.mutex);
		err = chiaki_cond_timedwait_pred(&ctx.cond, &ctx.mutex, 30000, efl_regist_done, &ctx);
		if(err == CHIAKI_ERR_TIMEOUT)
		{
			chiaki_mutex_unlock(&ctx.mutex);
			chiaki_regist_stop(&regist);
			chiaki_mutex_lock(&ctx.mutex);
			chiaki_cond_wait_pred(&ctx.cond, &ctx.mutex, efl_regist_done, &ctx);
		}
		chiaki_mutex_unlock(&ctx.mutex);
		chiaki_regist_fini(&regist);

		if(ctx.type == CHIAKI_REGIST_EVENT_TYPE_FINISHED_SUCCESS && ctx.has_host)
		{
			memcpy(out->nickname, ctx.host.server_nickname, sizeof(ctx.host.server_nickname));
			out->nickname[sizeof(ctx.host.server_nickname)] = '\0';
			for(char *c = out->nickname; *c; c++)
				if(*c & 0x80) *c = '?';
			memcpy(out->regist_key, ctx.host.rp_regist_key, sizeof(out->regist_key));
			memcpy(out->morning, ctx.host.rp_key, sizeof(out->morning));
			memcpy(out->server_mac, ctx.host.server_mac, sizeof(out->server_mac));
			out->code = 0;
		}
		else if(ctx.type == CHIAKI_REGIST_EVENT_TYPE_FINISHED_CANCELED)
			out->code = 2;
		else
			out->code = 1;
	}

	chiaki_mutex_lock(&sink.mutex);
	out->reason = sink.reason;
	chiaki_mutex_unlock(&sink.mutex);
	out->errors = efl_sink_errors(&sink);
	chiaki_cond_fini(&ctx.cond);
	chiaki_mutex_fini(&ctx.mutex);
	efl_sink_fini(&sink);
}

/* --- Picture stream --- */

enum { EFL_QUIT_STOPPED = 1, EFL_QUIT_IN_USE = 2, EFL_QUIT_REFUSED = 3, EFL_QUIT_NETWORK = 4, EFL_QUIT_OTHER = 5,
	EFL_QUIT_RP_CRASHED = 6, EFL_QUIT_PSN_REGIST_FAILED = 7, EFL_QUIT_CONSOLE_CLOSED = 8 };

typedef struct {
	ChiakiSession session;
	ChiakiLog log;
	efl_sink sink;
	efl_sample_cb sample;
	efl_event_cb event;
	void *user;
} efl_session;

static int efl_quit_reason(ChiakiQuitReason reason)
{
	switch(reason)
	{
		case CHIAKI_QUIT_REASON_STOPPED:
			return EFL_QUIT_STOPPED;
		case CHIAKI_QUIT_REASON_SESSION_REQUEST_RP_IN_USE:
			return EFL_QUIT_IN_USE;
		case CHIAKI_QUIT_REASON_SESSION_REQUEST_CONNECTION_REFUSED:
		case CHIAKI_QUIT_REASON_CTRL_CONNECTION_REFUSED:
			return EFL_QUIT_REFUSED;
		case CHIAKI_QUIT_REASON_PSN_REGIST_FAILED:
			return EFL_QUIT_PSN_REGIST_FAILED;
		case CHIAKI_QUIT_REASON_STREAM_CONNECTION_REMOTE_DISCONNECTED:
		case CHIAKI_QUIT_REASON_STREAM_CONNECTION_REMOTE_SHUTDOWN:
			return EFL_QUIT_CONSOLE_CLOSED;
		case CHIAKI_QUIT_REASON_CTRL_CONNECT_FAILED:
		case CHIAKI_QUIT_REASON_STREAM_CONNECTION_UNKNOWN:
			return EFL_QUIT_NETWORK;
		case CHIAKI_QUIT_REASON_SESSION_REQUEST_RP_CRASH:
			return EFL_QUIT_RP_CRASHED;
		default:
			return EFL_QUIT_OTHER;
	}
}

static void efl_session_event(ChiakiEvent *event, void *user)
{
	efl_session *session = user;
	if(!event || !session->event)
		return;
	int type = 0, reason = 0;
	const char *text = NULL;
	switch(event->type)
	{
		case CHIAKI_EVENT_CONNECTED:
			type = EFL_EVENT_CONNECTED;
			break;
		case CHIAKI_EVENT_LOGIN_PIN_REQUEST:
			type = EFL_EVENT_LOGIN_PIN;
			reason = event->login_pin_request.pin_incorrect ? 1 : 0;
			break;
		case CHIAKI_EVENT_QUIT:
			type = EFL_EVENT_QUIT;
			reason = efl_quit_reason(event->quit.reason);
			text = reason == EFL_QUIT_OTHER ? chiaki_quit_reason_string(event->quit.reason) : event->quit.reason_str;
			break;
		default:
			return;
	}
	char *clean = text ? strdup(text) : NULL;
	if(clean)
		for(char *c = clean; *c; c++)
			if(*c & 0x80) *c = '?';
	session->event(session->user, type, reason, clean);
	free(clean);
}

static bool efl_session_sample(uint8_t *buf, size_t buf_size, int32_t frames_lost, bool frame_recovered, void *user)
{
	efl_session *session = user;
	if(!session->sample)
		return true;
	return session->sample(session->user, buf, buf_size, frames_lost, frame_recovered);
}

/* The console's "this cannot be shown" (protected content) and "can be shown again": libchiaki's ctrl thread calls this
 * whatever happens, and a NULL function would crash the app. Nothing to do for the subtitles but to log it. */
static void efl_session_cant_display(void *user, bool cant_display)
{
	efl_session *session = user;
	CHIAKI_LOGI(&session->log, "PS5 stream %s", cant_display ? "can't display (protected content)" : "can display again");
}

static void efl_session_free(efl_session *session)
{
	efl_sink_fini(&session->sink);
	free(session);
}

static char *efl_text(const char *text)
{
	return text ? strdup(text) : NULL;
}

void *efl_session_start(const char *host, const uint8_t *regist_key, size_t regist_key_size, const uint8_t *morning,
		size_t morning_size, const uint8_t *account, int width, int height, bool ps5, efl_sample_cb sample, efl_event_cb event,
		void *user, char **error)
{
	(void)width;
	if(error)
		*error = NULL;
	if(!host || !regist_key || !morning || !account)
	{
		if(error) *error = efl_text("missing session values");
		return NULL;
	}
	efl_session *session = calloc(1, sizeof(efl_session));
	if(!session)
		return NULL;
	efl_sink_init(&session->sink);
	chiaki_log_init(&session->log, LOG_MASK, efl_sink_cb, &session->sink);
	session->sample = sample;
	session->event = event;
	session->user = user;

	ChiakiConnectInfo info;
	memset(&info, 0, sizeof(info));
	info.ps5 = ps5;
	info.host = host; /* libchiaki copies the address when the session opens */
	memcpy(info.regist_key, regist_key, regist_key_size < sizeof(info.regist_key) ? regist_key_size : sizeof(info.regist_key));
	memcpy(info.morning, morning, morning_size < sizeof(info.morning) ? morning_size : sizeof(info.morning));
	memcpy(info.psn_account_id, account, CHIAKI_PSN_ACCOUNT_ID_SIZE);
	chiaki_connect_video_profile_preset(&info.video_profile,
			height >= 1080 ? CHIAKI_VIDEO_RESOLUTION_PRESET_1080p : CHIAKI_VIDEO_RESOLUTION_PRESET_720p, CHIAKI_VIDEO_FPS_PRESET_30);
	info.video_profile.codec = CHIAKI_CODEC_H264;
	info.video_profile_auto_downgrade = true;
	info.enable_keyboard = false;
	info.enable_dualsense = false;
	info.audio_video_disabled = CHIAKI_AUDIO_DISABLED;
	info.auto_regist = false;
	info.holepunch_session = NULL;
	info.rudp_sock = NULL;
	info.packet_loss_max = 0.05;
	info.enable_idr_on_fec_failure = true;

	ChiakiErrorCode err = chiaki_session_init(&session->session, &info, &session->log);
	if(err != CHIAKI_ERR_SUCCESS)
	{
		char line[128];
		snprintf(line, sizeof(line), "Session init failed: %s", chiaki_error_string(err));
		if(error) *error = efl_text(line);
		efl_session_free(session);
		return NULL;
	}
	chiaki_session_set_event_cb(&session->session, efl_session_event, session);
	chiaki_session_set_video_sample_cb(&session->session, efl_session_sample, session);
	ChiakiCtrlDisplaySink display_sink = { .user = session, .cantdisplay_cb = efl_session_cant_display };
	chiaki_session_ctrl_set_display_sink(&session->session, &display_sink);
	err = chiaki_session_start(&session->session);
	if(err != CHIAKI_ERR_SUCCESS)
	{
		char line[128];
		snprintf(line, sizeof(line), "Session start failed: %s", chiaki_error_string(err));
		if(error) *error = efl_text(line);
		chiaki_session_fini(&session->session);
		efl_session_free(session);
		return NULL;
	}
	return session;
}

void efl_session_stop(void *pointer)
{
	efl_session *session = pointer;
	if(!session)
		return;
	chiaki_session_stop(&session->session);
	chiaki_session_join(&session->session);
	chiaki_session_fini(&session->session);
	efl_session_free(session);
}

char *efl_session_errors(void *pointer)
{
	efl_session *session = pointer;
	return session ? efl_sink_errors(&session->sink) : NULL;
}
