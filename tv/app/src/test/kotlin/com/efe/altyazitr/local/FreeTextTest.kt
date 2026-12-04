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

    @Test fun aPoliteOrderBecomesInformalWhenTheLineSaysSen() {
        val (phone, _) = engine("I told you." to "Sana söyledim.", "Wait!" to "Bekleyin!")
        assertEquals(listOf("Sana söyledim. Bekle!"), phone.translate(listOf("I told you. Wait!")))
    }
}
