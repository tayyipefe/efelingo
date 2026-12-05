package com.efe.altyazitr

import com.efe.altyazitr.steady.ReadPlausibility
import org.json.JSONArray
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test
import java.io.File
import java.util.Locale

/** The games the phone knows from the start: their names and a few terms, never their script. */
class GameCatalogTest {
    private val text = File("src/main/assets/games.json").readText()
    private val games = GamePack.parseAll(text)

    @Test fun manyGamesComeWithTheApp() {
        assertTrue("${games.size} games", games.size >= 60)
        assertTrue(games.all { it.game.isNotBlank() })
        assertEquals(games.size, games.map { it.game }.distinct().size)
    }

    @Test fun theLaptopsGamesHaveTheSameNameHere() {
        val names = games.map { it.game }
        assertTrue("Star Wars Jedi: Survivor" in names)
        assertTrue("LEGO The Hobbit" in names)
    }

    @Test fun noGameCarriesItsScript() {
        val raw = JSONArray(text)
        for (i in 0 until raw.length()) assertTrue(raw.getJSONObject(i).optString("game"), !raw.getJSONObject(i).has("lines"))
        assertTrue(games.all { it.size == 0 })
    }

    @Test fun everyGameKnowsItsPeopleAndPlaces() {
        for (game in games) {
            assertTrue(game.game, game.names.size >= 5)
            assertEquals(game.game, game.names.size, game.names.distinct().size)
            assertTrue(game.game, game.terms.values.all { it.isNotBlank() })
        }
    }

    /** A name stays English in the translation wherever it occurs, so an everyday word must not be one. */
    @Test fun noNameIsAnEverydayWord() {
        for (game in games) for (name in game.names) {
            assertTrue("${game.game}: $name", name.trim().length >= 2 && name == name.trim())
            if (' ' !in name) assertTrue("${game.game}: $name", name.lowercase(Locale.ROOT) !in ReadPlausibility.COMMON)
            assertTrue("${game.game}: $name", name.lowercase(Locale.ROOT) !in EVERYDAY)
        }
    }

    private companion object {
        /** Words a game calls someone or something by, but that a line can also simply say. */
        val EVERYDAY = setOf("fragile", "rainy", "watery", "sister", "hack", "gizmo", "flame", "haven", "immortals", "mold", "severed",
            "scars", "wolves", "mama", "king", "shoreline", "farewell", "polymer", "ergo", "tyrant", "licker", "clicker", "clickers",
            "bloater", "shambler", "black iron", "hot springs", "mongrels", "inner demons", "afterlife", "ghost", "boy", "rot", "kit",
            "wolf", "owl", "snake", "zero", "rook", "rude", "wedge", "grunt", "legion", "rogue", "misty", "reed", "fig", "patches",
            "torrent", "mid", "may", "rose", "max", "jack", "uncle", "strawberry", "underground", "lizard", "rocket")
    }

    @Test fun oneOrManyGamesAreRead() {
        assertEquals(listOf("A"), GamePack.parseAll("""{"game":"A","names":["Ann"]}""").map { it.game })
        assertEquals(listOf("A", "B"), GamePack.parseAll("""[{"game":"A"},"çöp",{"game":"B"}]""").map { it.game })
        assertEquals(emptyList<String>(), GamePack.parseAll("bozuk").map { it.game })
    }
}
