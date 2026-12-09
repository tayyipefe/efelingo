// SPDX-License-Identifier: AGPL-3.0-only
package com.efe.altyazitr

import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

/** Whoever gets the app learns its licence, where its whole source is, and whose work it carries (AGPL-3.0 4-6). */
class LicensesTest {
    @Test fun theSourceIsTheProjectsPublicRepository() =
        assertEquals("https://github.com/tayyipefe/efelingo", Licenses.SOURCE)

    @Test fun theSummaryTellsTheLicenceAndWhereTheSourceIs() {
        val text = Licenses.summary()
        assertTrue(text, "GNU AGPL-3.0" in text)
        assertTrue(text, Licenses.SOURCE in text)
    }

    @Test fun theSummaryNamesTheWorkTheAppIsBuiltOn() {
        val text = Licenses.summary()
        assertTrue(text, "CouchSubs" in text && "Sinan Yorulmaz" in text && "https://github.com/yorulmazsinan/couchsubs" in text)
        assertTrue(text, "chiaki-ng" in text)
        assertTrue(text, "ML Kit" in text)
    }

    @Test fun sonyIsSaidToHaveNothingToDoWithTheApp() {
        assertTrue(Licenses.SONY, "Sony Interactive Entertainment ile bağlantılı değildir" in Licenses.SONY)
        assertTrue(Licenses.SONY, "\"PlayStation\" ve \"PS5\"" in Licenses.SONY)
    }

    @Test fun thePageCarriesTheNoticeAndTheWholeLicenceAfterTheSummary() {
        val page = Licenses.page(notice = "NOTICE TEXT", license = "LICENSE TEXT")
        assertTrue(page, page.startsWith(Licenses.summary()))
        assertTrue(page, page.indexOf("NOTICE TEXT") < page.indexOf("LICENSE TEXT"))
    }

    @Test fun aMissingTextLeavesOnlyTheSummaryAndTheLink() =
        assertEquals(Licenses.summary(), Licenses.page(notice = null, license = null))
}
