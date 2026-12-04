package com.efe.altyazitr.adb

import com.efe.altyazitr.play.PlayStatus
import com.efe.altyazitr.play.SessionState
import org.junit.Assert.assertEquals
import org.junit.Test

class TvOpenerTest {
    private val key = AdbKey(tempKeyDir())

    @Test fun opensEfelingoAndPressesStart() {
        val adbd = FakeAdbd(mutableListOf(decodePublicKey(key.publicKey)),
            services = { "Starting: Intent { cmp=com.efe.altyazitr/.MainActivity (has extras) }\n" }).start()
        assertEquals(TvOpenResult.OPENED, TvOpener.open("127.0.0.1:${adbd.port}", key, {}))
        adbd.join()
        assertEquals(listOf("shell:am start -n com.efe.altyazitr/.MainActivity --es open start"), adbd.opened)
    }

    @Test fun anAppThatIsNotThereFails() {
        val adbd = FakeAdbd(mutableListOf(decodePublicKey(key.publicKey)),
            services = { "Starting: Intent { cmp=com.efe.altyazitr/.MainActivity }\nError type 3\nError: Activity class {com.efe.altyazitr/com.efe.altyazitr.MainActivity} does not exist.\n" }).start()
        assertEquals(TvOpenResult.FAILED, TvOpener.open("127.0.0.1:${adbd.port}", key, {}))
        adbd.join()
    }

    @Test fun approvalTimeoutBecomesAResult() {
        val silentAdbd = FakeAdbd(approve = false).start()
        var asked = 0
        assertEquals(TvOpenResult.APPROVAL_TIMEOUT, TvOpener.open("127.0.0.1:${silentAdbd.port}", key, { asked++ }, approvalTimeoutMs = 200))
        assertEquals(1, asked)
    }

    @Test fun refusedPortMeansDebuggingOff() =
        assertEquals(TvOpenResult.DEBUGGING_OFF, TvOpener.open("127.0.0.1:${closedPort()}", key, {}))

    @Test fun everyProblemHasItsResult() {
        assertEquals(TvOpenResult.DEBUGGING_OFF, TvOpener.result(AdbProblem.REFUSED))
        assertEquals(TvOpenResult.NOT_FOUND, TvOpener.result(AdbProblem.TIMEOUT))
        assertEquals(TvOpenResult.APPROVAL_TIMEOUT, TvOpener.result(AdbProblem.APPROVAL_TIMEOUT))
        assertEquals(TvOpenResult.FAILED, TvOpener.result(AdbProblem.PROTOCOL))
    }

    @Test fun tvPartOfStatus() =
        assertEquals("PS5'e bağlı · 30 kare/sn · TV'de açık", PlayStatus.line(SessionState.Streaming(1920, 1080), 30f, TvOpenResult.OPENED.turkish))
}
