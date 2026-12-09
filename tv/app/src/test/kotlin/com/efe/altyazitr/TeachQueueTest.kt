// SPDX-License-Identifier: AGPL-3.0-only
package com.efe.altyazitr

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

/** Which lines go to the teacher next, and how long it waits between questions. */
class TeachQueueTest {
    private var time = 1_000_000L
    private val queue = TeachQueue { time }

    @Test fun theLinesWantedLastGoFirst() {
        queue.want(listOf("Command the troops.", "Hold the line."))
        queue.want(listOf("Trust the force."))
        assertEquals(listOf("Trust the force.", "Command the troops.", "Hold the line."), queue.next(5))
        assertTrue(queue.next(5).isEmpty())
    }

    @Test fun aLineWantedAgainMovesFirst() {
        queue.want(listOf("Command the troops.", "Hold the line."))
        queue.want(listOf("Hold the line!"))
        assertEquals(listOf("Hold the line!"), queue.next(1))
        assertEquals(listOf("Command the troops."), queue.next(1))
    }

    @Test fun aLineIsAskedOnce() {
        queue.want(listOf("Hold the line."))
        assertEquals(1, queue.next(5).size)
        queue.want(listOf("Hold the line."))
        assertTrue(queue.next(5).isEmpty())
        assertFalse(queue.waiting())
    }

    @Test fun theTeacherWaitsLongerWhileTheGameIsBeingRead() {
        assertEquals(0L, queue.waitBefore(busy = false))
        queue.asked()
        assertEquals(TeachQueue.GAP, queue.waitBefore(busy = false))
        time += 1_000
        assertEquals(TeachQueue.GAP - 1_000, queue.waitBefore(busy = false))
        assertEquals(TeachQueue.BUSY_GAP - 1_000, queue.waitBefore(busy = true))
    }

    @Test fun aFailurePausesTheTeacherAndItsLinesCanBeAskedAgain() {
        queue.want(listOf("Hold the line.", "Trust the force."))
        val asked = queue.next(1)
        queue.failed(asked, limit = false)
        assertTrue(queue.paused())
        assertFalse(queue.waiting())                    // the lines left go to the phone meanwhile
        time += TeachQueue.PAUSE
        assertFalse(queue.paused())
        queue.want(listOf("Hold the line."))
        assertEquals(asked, queue.next(5))
    }

    @Test fun aRefusalForTooManyQuestionsPausesLonger() {
        queue.failed(emptyList(), limit = true)
        time += TeachQueue.PAUSE
        assertTrue(queue.paused())
        time += TeachQueue.LIMIT_PAUSE - TeachQueue.PAUSE
        assertFalse(queue.paused())
    }
}
