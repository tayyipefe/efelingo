package com.efe.altyazitr

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test

/** The right page of the notebook scrolls when its rows are taller than the page, as on a phone held sideways. */
class PageScrollTest {
    @Test fun aShortPageDoesNotScroll() = assertEquals(0f, PageScroll.clamp(120f, content = 500f, view = 600f), 0f)

    @Test fun scrollStopsAtTheLastRow() = assertEquals(400f, PageScroll.clamp(900f, content = 1000f, view = 600f), 0f)

    @Test fun scrollNeverGoesAboveTheTop() = assertEquals(0f, PageScroll.clamp(-50f, content = 1000f, view = 600f), 0f)

    @Test fun aRowBelowIsBroughtUp() = assertEquals(150f, PageScroll.follow(0f, rowTop = 680f, rowBottom = 750f, view = 600f), 0f)

    @Test fun aRowAboveIsBroughtDown() = assertEquals(100f, PageScroll.follow(300f, rowTop = 100f, rowBottom = 170f, view = 600f), 0f)

    @Test fun aVisibleRowKeepsTheScroll() = assertEquals(50f, PageScroll.follow(50f, rowTop = 100f, rowBottom = 170f, view = 600f), 0f)

    @Test fun noBarWhenAllFits() = assertNull(PageScroll.thumb(0f, content = 500f, view = 600f))

    @Test fun barShowsWhereThePageIs() {
        val (top, length) = PageScroll.thumb(400f, content = 1000f, view = 600f)!!
        assertEquals(240f, top, 0.01f)
        assertEquals(360f, length, 0.01f)
    }
}
