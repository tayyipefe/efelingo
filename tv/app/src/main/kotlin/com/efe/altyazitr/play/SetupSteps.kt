package com.efe.altyazitr.play

/** The first run on the phone asks three things, one after the other: 1 PSN, 2 the PS5's code, 3 the TV; 0 when none is left. */
object SetupSteps {
    const val DONE = 0

    fun next(accountSaved: Boolean, consoleSaved: Boolean, tvSet: Boolean): Int = when {
        !accountSaved -> 1
        !consoleSaved -> 2
        !tvSet -> 3
        else -> DONE
    }
}
