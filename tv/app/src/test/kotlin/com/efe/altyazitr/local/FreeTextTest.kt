package com.efe.altyazitr.local

import org.junit.Assert.assertEquals
import org.junit.Test

class FreeTextTest {
    private fun engine(vararg answers: Pair<String, String>): Pair<PhoneEngine, MutableList<String>> {
        val inputs = mutableListOf<String>()
        val map = answers.toMap()
        return PhoneEngine({ inputs += it; map[it] ?: "?" }) to inputs
    }

    @Test fun theExclamationOfTheSourceIsKept() {
        val (phone, _) = engine("Run!" to "Koş.")
        assertEquals(listOf("Koş!"), phone.translate(listOf("Run!")))
    }

    @Test fun gameSlangIsMadePlainFirst() {
        val (phone, inputs) = engine("I've got your back." to "Arkanı kolluyorum.")
        assertEquals(listOf("Arkanı kolluyorum."), phone.translate(listOf("I've got your six.")))
        assertEquals(listOf("I've got your back."), inputs)
    }

    private fun said(english: String, machine: String): String? = engine(english to machine).first.translate(listOf(english))[0]

    @Test fun anOrderTheMachineGaveAsAnInfinitiveBecomesAnOrder() {
        assertEquals("Şimdi yap!", said("Do it now!", "Şimdi yapmak!"))
        assertEquals("Bana yardım et!", said("Help me!", "Bana yardım etmek!"))
        assertEquals("Dikkatli ol.", said("Be careful.", "Dikkatli olmak."))
        assertEquals("Cal, bekle.", said("Cal, wait.", "Cal, beklemek."))
        assertEquals("Bekle, ne?", said("Wait, what?", "Beklemek, ne?"))
        assertEquals("Lütfen bekle.", said("Please wait.", "Lütfen beklemek."))
        assertEquals("Bekle!", TurkishPostEdit.orders("WAIT!", "Beklemek!"))
    }

    @Test fun aForbiddingOrderBecomesAnOrderToo() {
        assertEquals("Gitme!", said("Don't go!", "Gitmemek!"))
        assertEquals("Asla pes etme.", said("Never give up.", "Asla pes etmemek."))
    }

    @Test fun letsBecomesLetUs() {
        assertEquals("Gidelim!", said("Let's go!", "Gitmek!"))
        assertEquals("Hadi yapalım.", said("Let's do it.", "Hadi yapmak."))
        assertEquals("Burada bekleyelim.", said("Let's wait here.", "Burada beklemek."))
        assertEquals("Onlara yardım edelim.", said("Let's help them.", "Onlara yardım etmek."))
        assertEquals("Hadi, gidelim!", said("Come on, let's go!", "Hadi, gitmek!"))
    }

    @Test fun aShortPromptBecomesAnOrder() {
        assertEquals("Meditasyon yap", said("Meditate", "Meditasyon yapmak"))
        assertEquals("Devam et", said("Continue", "Devam etmek"))
        assertEquals("Atlamak için basılı tut", said("Hold to skip", "Atlamak için basılı tutmak"))
    }

    @Test fun anInfinitiveThatIsNoOrderStays() {
        assertEquals("Amacım kazanmak.", said("My goal is to win.", "Amacım kazanmak."))
        assertEquals("Gitmek istiyorum.", said("I want to go.", "Gitmek istiyorum."))
        assertEquals("Kazanmak", said("To win", "Kazanmak"))
        assertEquals("Yüzmek", said("Swimming", "Yüzmek"))
        assertEquals("Bak, bir ırmak.", said("Look, a river.", "Bak, bir ırmak."))
    }

    @Test fun onlyTheInfinitiveEndingAPartOfTheOrderChanges() {
        assertEquals("Hareket etmeye devam et, ayrılmak zorundayız.",
            said("Keep moving, we have to leave.", "Hareket etmeye devam etmek, ayrılmak zorundayız."))
    }

    @Test fun aPoliteOrderBecomesInformalWhenTheLineSaysSen() {
        val (phone, _) = engine("I told you." to "Sana söyledim.", "Wait!" to "Bekleyin!")
        assertEquals(listOf("Sana söyledim. Bekle!"), phone.translate(listOf("I told you. Wait!")))
    }
}
