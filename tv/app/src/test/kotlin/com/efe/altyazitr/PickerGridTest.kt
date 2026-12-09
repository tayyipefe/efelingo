package com.efe.altyazitr

import org.junit.Assert.assertEquals
import org.junit.Test

/** The game cards stand in rows; the remote control's arrows walk between them and the list follows. */
class PickerGridTest {
    private val grid = PickerGrid(count = 10, columns = 4)   // rows: 0-3, 4-7, 8-9

    @Test fun theArrowsWalkTheCards() {
        assertEquals(6, grid.move(5, PickerGrid.RIGHT))
        assertEquals(4, grid.move(5, PickerGrid.LEFT))
        assertEquals(9, grid.move(5, PickerGrid.DOWN))
        assertEquals(1, grid.move(5, PickerGrid.UP))
    }

    @Test fun aRowEndLeadsToTheNextRow() {
        assertEquals(4, grid.move(3, PickerGrid.RIGHT))
        assertEquals(3, grid.move(4, PickerGrid.LEFT))
    }

    @Test fun theEdgesHold() {
        assertEquals(0, grid.move(0, PickerGrid.LEFT))
        assertEquals(2, grid.move(2, PickerGrid.UP))
        assertEquals(9, grid.move(9, PickerGrid.RIGHT))
        assertEquals(9, grid.move(9, PickerGrid.DOWN))
    }

    /** Below a card there may be no card; the last one is taken instead. */
    @Test fun downIntoAShortRowTakesItsLastCard() {
        assertEquals(9, grid.move(7, PickerGrid.DOWN))
        assertEquals(8, grid.move(4, PickerGrid.DOWN))
    }

    @Test fun oneCardOrNoneGoesNowhere() {
        val one = PickerGrid(count = 1, columns = 4)
        for (way in listOf(PickerGrid.LEFT, PickerGrid.RIGHT, PickerGrid.UP, PickerGrid.DOWN)) assertEquals(0, one.move(0, way))
        assertEquals(0, PickerGrid(count = 0, columns = 4).move(0, PickerGrid.DOWN))
    }

    @Test fun thereIsAlwaysOneColumn() {
        assertEquals(1, PickerGrid(count = 5, columns = 0).columns)
        assertEquals(5, PickerGrid(count = 5, columns = 0).rows)
    }

    @Test fun theListScrollsNoFurtherThanItsCards() {
        // three rows of 10 shown in 25: at most 5 can go up
        assertEquals(0f, grid.clamp(-7f, pitch = 10f, room = 25f), 0.001f)
        assertEquals(5f, grid.clamp(40f, pitch = 10f, room = 25f), 0.001f)
        assertEquals(0f, grid.clamp(3f, pitch = 10f, room = 60f), 0.001f)
    }

    @Test fun theChosenCardIsBroughtIntoView() {
        // row 2 is at 20..30; with 25 shown, the list moves up 5
        assertEquals(5f, grid.reveal(9, scroll = 0f, pitch = 10f, room = 25f), 0.001f)
        // row 0 above the shown part comes back to the top
        assertEquals(0f, grid.reveal(1, scroll = 5f, pitch = 10f, room = 25f), 0.001f)
        // a card already in view leaves the list where it is
        assertEquals(3f, grid.reveal(5, scroll = 3f, pitch = 10f, room = 25f), 0.001f)
    }
}
