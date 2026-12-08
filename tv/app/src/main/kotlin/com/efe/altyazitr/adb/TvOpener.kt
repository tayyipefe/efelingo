package com.efe.altyazitr.adb

import java.net.InetAddress

/** What opening Efelingo on the television came to; [turkish] is the television's part of the status line. */
enum class TvOpenResult(val turkish: String) {
    OPENED("TV'de açık"),
    WAITING_APPROVAL("TV'deki hata ayıklama sorusunda \"Her zaman izin ver\"i seç."),
    APPROVAL_TIMEOUT("TV'deki izin sorusu yanıtlanmadı. BAŞLAT'a yeniden bas."),
    DEBUGGING_OFF("TV'de USB hata ayıklama kapalı. TV'de Geliştirici seçenekleri'nden aç."),
    NOT_FOUND("TV bulunamadı. TV açık mı, aynı ağda mı?"),
    FAILED("TV'de Efelingo açılamadı."),
}

/** Opens Efelingo on the television over its network debugging, and lets it press its own BAŞLAT. */
object TvOpener {
    /**
     * Gives the television's Efelingo the right to write over the game (many televisions hide that setting), then
     * opens it; "open" = "start" makes it start at once, as its BAŞLAT does.
     */
    const val COMMAND = "appops set com.efe.altyazitr SYSTEM_ALERT_WINDOW allow; am start -n com.efe.altyazitr/.MainActivity --es open start"

    /** [tvHost] is "host" (adb's port 5555) or "host:port". It never throws. */
    fun open(tvHost: String, key: AdbKey, onApprovalNeeded: () -> Unit, approvalTimeoutMs: Long = 90_000): TvOpenResult {
        val host = tvHost.substringBefore(':')
        val port = tvHost.substringAfter(':', "").toIntOrNull() ?: AdbConnection.DEFAULT_PORT
        if (!onHomeNetwork(host)) return TvOpenResult.NOT_FOUND
        return try {
            AdbConnection.connect(host, port, key, onApprovalNeeded, approvalTimeoutMs).use { connection ->
                val output = connection.shell(COMMAND)
                if (output.lineSequence().any { it.trimStart().startsWith("Error") }) TvOpenResult.FAILED else TvOpenResult.OPENED
            }
        } catch (problem: AdbException) {
            result(problem.problem)
        } catch (problem: Exception) {
            TvOpenResult.FAILED
        }
    }

    /**
     * Network debugging is asked only on the home network: a television has a private address, never one on the
     * internet, and this phone's key signs nothing for a host out there.
     */
    internal fun onHomeNetwork(host: String): Boolean = host.isNotBlank() && runCatching {
        InetAddress.getByName(host).let { it.isSiteLocalAddress || it.isLinkLocalAddress || it.isLoopbackAddress }
    }.getOrDefault(false)

    internal fun result(problem: AdbProblem): TvOpenResult = when (problem) {
        AdbProblem.REFUSED -> TvOpenResult.DEBUGGING_OFF
        AdbProblem.TIMEOUT -> TvOpenResult.NOT_FOUND
        AdbProblem.APPROVAL_TIMEOUT -> TvOpenResult.APPROVAL_TIMEOUT
        AdbProblem.PROTOCOL -> TvOpenResult.FAILED
    }
}
