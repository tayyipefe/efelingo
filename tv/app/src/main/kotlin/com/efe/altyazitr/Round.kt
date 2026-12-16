// SPDX-License-Identifier: AGPL-3.0-only
package com.efe.altyazitr

/**
 * Kısa pratik: a round of [size] exercises (a card, a word heard, or one matching), then a stop that offers the game
 * or one more round. Only counts; the answers themselves go to the lesson book and [Progress] as before.
 */
class Round(val size: Int = SIZE) {
    /** Exercises finished in this round. */
    var finished = 0
        private set

    /** Right answers in this round (a matching counts each word matched at the first try). */
    var right = 0
        private set

    val over get() = finished >= size

    /** An exercise was finished; ones after the round is over are not counted. */
    fun finish() {
        if (!over) finished++
    }

    fun rightAnswer() {
        if (!over) right++
    }

    fun again() {
        finished = 0
        right = 0
    }

    /** "3 / 5": the exercise on the screen while it waits for its answer, the finished ones after. */
    fun shown(waiting: Boolean): String = "${minOf(if (waiting) finished + 1 else finished, size)} / $size"

    /** What the stop at the end of a round says. */
    fun summary(): String = "$size / $size tamam. Bu turda $right doğru."

    companion object {
        const val SIZE = 5
    }
}
