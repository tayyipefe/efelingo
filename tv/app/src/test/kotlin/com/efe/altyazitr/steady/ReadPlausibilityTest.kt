// SPDX-License-Identifier: AGPL-3.0-only
// Based on CouchSubs by Sinan Yorulmaz (https://github.com/yorulmazsinan/couchsubs), modified on 2026-12-04
package com.efe.altyazitr.steady

import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Test

class ReadPlausibilityTest {
    /** CouchSubs' read-plausibility.json: garbled reads have a reason, real speech has none. */
    @Test fun sharedVectors() {
        for (text in GARBLED) assertNotNull(text, ReadPlausibility.reason(text))
        for (text in KEPT) assertNull("$text: ${ReadPlausibility.reason(text)}", ReadPlausibility.reason(text))
    }

    /** No line that Efelingo's own tests and demo use as a subtitle counts as garbled, misreads included. */
    @Test fun existingSubtitleFixturesAreKept() {
        for (text in listOf(
            "AT-ST walkers are coming.", "BODE - They are close behind us.", "BODE - They are right behind us. We need to move!",
            "CAI - Run now!", "CAL - I have a bad feeling about this.", "CAL - We have to go now.", "CAL-Ihave a bad feeling.",
            "Cal: I have a bad feeling about this.", "Follow me, quickly!", "GREEZ- You know what they say.",
            "Gandalf: Show him the map.", "Ihave a bad feeling about this.", "MERRIN - Open the door before the guards come back.",
            "They are close behind us now.", "We have to find the map, before they do.", "We have to find the mep.",
            "We should find the hidden map.", "X-Wing pilots are brave.", "We have to find the map before",
        )) assertNull("$text: ${ReadPlausibility.reason(text)}", ReadPlausibility.reason(text))
    }

    private companion object {
        val GARBLED = listOf(
            "es aepressea arter Donnıas aeatIT",
            "pop ılırıe man -ın DööStet Seat",
            "Gtt rnnk flvd brrt skrt",
            "LAMAR: es aepressea arter Donnıas aeatIT",
            "ti waslheNdOne trcm the bhrnk",
            "h3p b1r wnt stvff arnd th3re",
            "to tlıeşr falır.m friend",
            "we don't need to şellto 'oğödy e ş",
            "wag HDnaering if we couıc..l rı-Jve tnaı lfttıe conua.ı",
        )
        val KEPT = listOf(
            "Ayşe said Kılıç will meet us at the docks.",
            "Yeah.",
            "What?",
            "No way.",
            "Get to the PlayStation, Lamar!",
            "WHAT THE HELL?!",
            "Hmmm, brrr, shhh.",
            "Hnnng! Nnngh! Aaargh!",
            "Pfft. Nah, bro.",
            "Sh-sh-shut up!",
            "Mmm-hmm. Psst! Over here, McReary",
            "McDonald and MacArthur on YouTube",
            "Grab the M4A1 and the AK47, CJ!",
            "Plan B, Mr. T, section C",
            "Shhh... Mmmm... Hrrrm... Pssst...",
            "omg brb ttyl",
            "Thx amigo! U find it?",
            "Fuck you, motherfucker! Get the fuck outta here!",
            "Yo, wassup homie, you good?",
            "It's 2:30, meet me at Pier 39 with $500.",
            "JASON: We got 3 minutes. Move!",
            "LUCIA: Ay, Dios mío, Jason. ¿Qué haces?",
            "Müller und Søren sind hier, Señor García.",
            "Brian's iPhone and his eBay account.",
            "Ｆｕｌｌ　ｗｉｄｔｈ ｌｉｎｅ ５０ ｃｈａｒｓ",
            "Bunu yaptığına inanamıyorum, şimdi hepimiz büyük bir belanın içindeyiz.",
            "Annen nerede? Sen değil.",
            "Ugh, CJ, you idiot. Grove Street, home.",
            "S.O.S. U.S.A. L.A.",
            "Vice City Beach",
        )
    }
}
