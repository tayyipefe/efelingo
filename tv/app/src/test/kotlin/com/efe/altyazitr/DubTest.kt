// SPDX-License-Identifier: AGPL-3.0-only
package com.efe.altyazitr

import org.json.JSONArray
import org.json.JSONObject
import org.junit.Assert.assertArrayEquals
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test
import java.io.ByteArrayOutputStream
import java.util.Base64

class DubTest {
    private val a = DubLine("CAL", "Bir.")
    private val b = DubLine("CAL", "İki.")
    private val c = DubLine(null, "Üç.")
    private val d = DubLine(null, "Dört.")

    @Test fun theSpeedsOfTheDublajPage() {
        assertEquals(1f, DubText.speed("normal"))
        assertEquals(1.25f, DubText.speed("fast"))
        assertEquals(1.5f, DubText.speed("faster"))
        assertEquals(1f, DubText.speed("?"))
    }

    @Test fun aLineBeingSaidIsNeverCut() {
        val queue = DubQueue(1f) { 0.0 }
        val first = queue.add(a)!!
        assertEquals(a, first.line)
        assertEquals(1f, first.speed)
        assertNull(queue.add(b))                          // waits for "Bir." to end
        val second = queue.done(first.id)!!
        assertEquals(b, second.line)
        assertEquals(1.15f, second.speed, 0.001f)          // a little faster: it came late
        assertNull(queue.done(second.id))
    }

    @Test fun onlyTheNewestTwoLinesWait() {
        val queue = DubQueue(1f) { 0.0 }
        val first = queue.add(a)!!
        assertNull(queue.add(b))
        assertNull(queue.add(c))
        assertNull(queue.add(d))                          // "İki." will not be said: the voice keeps up with the game
        val second = queue.done(first.id)!!
        assertEquals(c, second.line)
        assertEquals(1.3f, second.speed, 0.001f)
        val third = queue.done(second.id)!!
        assertEquals(d, third.line)
        assertEquals(1.15f, third.speed, 0.001f)
        assertNull(queue.done(third.id))
    }

    @Test fun catchingUpIsNeverFasterThanTwice() {
        val queue = DubQueue(1.5f) { 0.0 }
        val first = queue.add(a)!!
        queue.add(b); queue.add(c)
        assertEquals(1.95f, queue.done(first.id)!!.speed, 0.001f)
        val fast = DubQueue(1.8f) { 0.0 }
        val one = fast.add(a)!!
        fast.add(b); fast.add(c)
        assertEquals(2f, fast.done(one.id)!!.speed, 0.001f)
    }

    @Test fun aLateEndOfAnOldLineChangesNothing() {
        val queue = DubQueue(1f) { 0.0 }
        val first = queue.add(a)!!
        assertNull(queue.done(first.id))
        val second = queue.add(b)!!
        assertNull(queue.done(first.id))                  // "Bir." ended twice: "İki." goes on
        assertNull(queue.add(c))
        assertEquals(c, queue.done(second.id)!!.line)
    }

    @Test fun aLineWhoseEndNeverCameIsTakenAsEnded() {
        var now = 0.0
        val queue = DubQueue(1f) { now }
        queue.add(a)!!
        now = 60.0
        assertEquals(b, queue.add(b)!!.line)
    }

    @Test fun aNewerTextOfAWaitingLineTakesItsPlace() {
        val queue = DubQueue(1f) { 0.0 }
        val first = queue.add(a, "talk 1")!!
        assertNull(queue.add(b, "talk 2"))
        assertNull(queue.add(c, "talk 3"))
        assertNull(queue.add(d, "talk 2"))               // talk 2 got a fuller Turkish: it is said once, in its place
        val second = queue.done(first.id)!!
        assertEquals(d, second.line)
        assertEquals(c, queue.done(second.id)!!.line)
    }

    @Test fun theSameLineIsNotSaidTwice() {
        val queue = DubQueue(1f) { 0.0 }
        val first = queue.add(a)!!
        assertNull(queue.add(a))
        assertNull(queue.done(first.id))
    }

    @Test fun stoppingForgetsWhatWaits() {
        val queue = DubQueue(1f) { 0.0 }
        val first = queue.add(a)!!
        queue.add(b)
        queue.clear()
        assertNull(queue.done(first.id))
        assertEquals(c, queue.add(c)!!.line)
    }

    @Test fun theSpeakersNameIsNotSaid() {
        assertEquals("Oğlum, dikkatli ol.", DubText.words("KRATOS: Oğlum, dikkatli ol.", "KRATOS"))
        assertEquals("Oğlum, dikkatli ol.", DubText.words("Kratos - Oğlum, dikkatli ol.", "KRATOS"))
    }

    @Test fun aNameIsNotSaidEvenWhenTheEnglishHadNone() {
        assertEquals("İyi denemeydi.", DubText.words("CAL: İyi denemeydi.", null))
        assertEquals("İyi denemeydi.", DubText.words("Cal: İyi denemeydi.", null))
        assertEquals("İyi denemeydi.", DubText.words("CAL - İyi denemeydi.", null))
        assertEquals("Bip bip, hadi.", DubText.words("BD-1: Bip bip, hadi.", null))
        assertEquals("köprü yıkılıyor!", DubText.words("Dikkat: köprü yıkılıyor!", null))
    }

    @Test fun aNameOnItsOwnLineOrBeforeTheSentenceIsNotSaid() {
        assertEquals("İyi denemeydi.", DubText.words("CAL\nİyi denemeydi.", null))
        assertEquals("İyi denemeydi.", DubText.words("CAL İyi denemeydi.", null))
        assertEquals("İyi denemeydi.", DubText.words("İyi denemeydi.\nCAL", null))
    }

    @Test fun theNameFoundInTheTurkishChoosesTheVoice() {
        assertEquals(DubLine("CAL", "İyi denemeydi."), DubText.line("CAL: İyi denemeydi.", null))
        assertEquals(DubLine("Kratos", "Git."), DubText.line("KRATOS: Git.", "Kratos"))
        assertEquals(DubLine(null, "Haydi gidelim!"), DubText.line("Haydi gidelim!", null))
    }

    @Test fun twoNamedTalkersAreReadWithoutTheirNames() {
        assertEquals("Hadi. Geliyorum.", DubText.words("CAL: Hadi.\nMERRIN: Geliyorum.", null))
    }

    @Test fun aSentenceCutOverTwoLinesIsReadWhole() {
        assertEquals("Oğlum, bu yolculuk çok uzun olacak.", DubText.words("Oğlum, bu yolculuk\nçok uzun olacak.", null))
    }

    @Test fun whatIsNotASentenceIsNotSaid() {
        assertNull(DubText.words("Atla", null))
        assertNull(DubText.words("Devam et", null))
        assertNull(DubText.words("KRATOS", null))
        assertNull(DubText.words("3/10", null))
        assertEquals("HAYIR!", DubText.words("HAYIR!", null))
        assertEquals("Evet.", DubText.words("Evet.", null))
        assertEquals("Saat 10:30 oldu, gidelim.", DubText.words("Saat 10:30 oldu, gidelim.", null))
    }

    @Test fun soundNotesAreDropped() {
        assertEquals("Haydi gidelim!", DubText.words("[güler] Haydi gidelim!", null))
        assertEquals("Sessiz ol.", DubText.words("(fısıldayarak) Sessiz ol.", null))
    }

    @Test fun aLineOfOnlySoundsSaysNothing() {
        assertNull(DubText.words("[Patlama]", null))
        assertNull(DubText.words("♪ müzik ♪", null))
        assertNull(DubText.words("...", null))
        assertNull(DubText.words("", null))
    }

    @Test fun twoTalkersOnOneLineAreReadOneAfterTheOther() {
        assertEquals("Nereye? Eve.", DubText.words("- Nereye?\n- Eve.", null))
    }

    @Test fun aLineWithButtonsIsNotSaid() {
        assertNull(DubText.words("Açmak için ✕ tuşuna bas, kaçmak için ○.", null))
        assertNull(DubText.words("△ ve □", null))
        assertNull(DubText.words("Nişan almak için L2'ye bas.", null))
        assertEquals("İyi denemeydi.", DubText.words("İyi denemeydi.\n□ Atla", null))
        assertEquals("R2-D2 nerede?", DubText.words("R2-D2 nerede?", null))
    }

    @Test fun aLineWithoutANameHasTheFirstVoice() {
        assertEquals(0, DubText.voice(null, 10, many = true))
    }

    @Test fun aCharacterKeepsOneVoiceAndNeverTheNarrators() {
        val first = DubText.voice("KRATOS", 10, many = true)
        assertEquals(first, DubText.voice("Kratos", 10, many = true))
        assertEquals(first, DubText.voice("KRATOS", 10, many = true))
        for (name in listOf("ATREUS", "MIMIR", "FREYA", "Brok", "Sindri", "Odin")) {
            assertTrue(DubText.voice(name, 10, many = true) in 1 until 10)
        }
    }

    @Test fun charactersGetDifferentVoices() {
        val voices = listOf("ATREUS", "MIMIR", "FREYA", "BROK", "SINDRI", "ODIN").map { DubText.voice(it, 10, many = true) }.toSet()
        assertTrue("$voices", voices.size >= 4)
    }

    @Test fun oneVoiceForAllWhenChosen() {
        assertEquals(0, DubText.voice("KRATOS", 10, many = false))
        assertEquals(0, DubText.voice("KRATOS", 1, many = true))
    }

    @Test fun eachVoiceNumberHasItsPitch() {
        assertEquals(1f, DubText.pitch(0), 0f)
        assertTrue(DubText.pitch(1) != DubText.pitch(2))
        assertTrue((0..20).all { DubText.pitch(it) in 0.7f..1.3f })
    }

    @Test fun theRequestAsksForAudioWithTheVoice() {
        val body = GeminiSpeech.body("Merhaba.", "Kore", "gemini-3.8-flash-lite-tts", keepOff = true)
        assertEquals("gemini-3.8-flash-lite-tts", body.getString("model"))
        val part = body.getJSONArray("input").getJSONObject(0)
        assertEquals("user_input", part.getString("type"))
        val text = part.getJSONArray("content").getJSONObject(0)
        assertEquals("text", text.getString("type"))
        assertEquals("Merhaba.", text.getString("text"))
        assertEquals("audio", body.getJSONObject("response_format").getString("type"))
        assertEquals("Kore", body.getJSONObject("generation_config").getJSONArray("speech_config").getJSONObject(0).getString("voice"))
        assertEquals(false, body.getBoolean("store"))
        assertTrue(!GeminiSpeech.body("Merhaba.", "Kore", "m", keepOff = false).has("store"))
    }

    @Test fun theAudioIsFoundInTheLastModelOutput() {
        val sound = byteArrayOf(1, 2, 3, 4)
        val answer = JSONObject().put("steps", JSONArray()
            .put(JSONObject().put("type", "user_input").put("content", JSONArray().put(JSONObject().put("type", "text").put("text", "Merhaba."))))
            .put(JSONObject().put("type", "model_output").put("content", JSONArray()
                .put(JSONObject().put("type", "audio").put("data", Base64.getEncoder().encodeToString(sound))))))
        assertArrayEquals(sound, GeminiSpeech.audio(answer))
    }

    @Test fun anInlineAnswerIsReadToo() {
        val sound = byteArrayOf(9, 8, 7)
        val answer = JSONObject().put("candidates", JSONArray().put(JSONObject().put("content", JSONObject().put("parts", JSONArray()
            .put(JSONObject().put("inlineData", JSONObject().put("mimeType", "audio/L16;rate=24000").put("data", Base64.getEncoder().encodeToString(sound))))))))
        assertArrayEquals(sound, GeminiSpeech.audio(answer))
    }

    @Test fun anAnswerWithoutAudioHasNone() {
        assertNull(GeminiSpeech.audio(JSONObject().put("steps", JSONArray())))
        assertNull(GeminiSpeech.audio(JSONObject()))
    }

    @Test fun aWaveGivesItsRateAndSamples() {
        val samples = byteArrayOf(10, 0, 20, 0, 30, 0, 40, 0)
        val pcm = GeminiSpeech.pcm(wave(22050, 1, samples, extra = true))
        assertEquals(22050, pcm.rate)
        assertEquals(1, pcm.channels)
        assertArrayEquals(samples, pcm.bytes)
    }

    @Test fun soundWithoutAHeaderIsGooglesUsual() {
        val pcm = GeminiSpeech.pcm(byteArrayOf(1, 0, 2, 0))
        assertEquals(24000, pcm.rate)
        assertEquals(1, pcm.channels)
        assertArrayEquals(byteArrayOf(1, 0, 2, 0), pcm.bytes)
    }

    @Test fun aStreamedWaveWithoutItsLengthIsReadToTheEnd() {
        val samples = byteArrayOf(5, 0, 6, 0)
        val bytes = wave(24000, 1, samples, extra = false)
        // a stream does not know its length: 0xFFFFFFFF stands in the data size
        bytes[40] = -1; bytes[41] = -1; bytes[42] = -1; bytes[43] = -1
        assertArrayEquals(samples, GeminiSpeech.pcm(bytes).bytes)
    }

    private fun wave(rate: Int, channels: Int, samples: ByteArray, extra: Boolean): ByteArray {
        fun le32(v: Int) = byteArrayOf(v.toByte(), (v shr 8).toByte(), (v shr 16).toByte(), (v shr 24).toByte())
        fun le16(v: Int) = byteArrayOf(v.toByte(), (v shr 8).toByte())
        val out = ByteArrayOutputStream()
        out.write("RIFF".toByteArray()); out.write(le32(0)); out.write("WAVE".toByteArray())
        out.write("fmt ".toByteArray()); out.write(le32(16)); out.write(le16(1)); out.write(le16(channels))
        out.write(le32(rate)); out.write(le32(rate * channels * 2)); out.write(le16(channels * 2)); out.write(le16(16))
        if (extra) { out.write("LIST".toByteArray()); out.write(le32(3)); out.write(byteArrayOf(1, 2, 3, 0)) }
        out.write("data".toByteArray()); out.write(le32(samples.size)); out.write(samples)
        return out.toByteArray()
    }
}
