package com.efe.altyazitr

/** [count] cards in rows of [columns]: where an arrow of the remote control leads, and how far the list may scroll. */
class PickerGrid(val count: Int, columns: Int) {
    val columns = columns.coerceAtLeast(1)
    val rows get() = (count + columns - 1) / columns

    fun move(from: Int, way: Int): Int {
        if (count <= 1) return 0
        val last = count - 1
        val at = from.coerceIn(0, last)
        return when (way) {
            LEFT -> (at - 1).coerceAtLeast(0)
            RIGHT -> (at + 1).coerceAtMost(last)
            UP -> if (at - columns >= 0) at - columns else at
            DOWN -> if (at + columns <= last) at + columns else if (at / columns < last / columns) last else at
            else -> at
        }
    }

    /** [scroll] kept between the top and the last row; [pitch] is a row's height with its gap, [room] the height shown. */
    fun clamp(scroll: Float, pitch: Float, room: Float): Float = scroll.coerceIn(0f, (rows * pitch - room).coerceAtLeast(0f))

    /** The scroll that shows card [index] whole, moving the list as little as it can. */
    fun reveal(index: Int, scroll: Float, pitch: Float, room: Float): Float {
        val top = (index.coerceIn(0, (count - 1).coerceAtLeast(0)) / columns) * pitch
        val bottom = top + pitch
        val wanted = when {
            top < scroll -> top
            bottom > scroll + room -> bottom - room
            else -> scroll
        }
        return clamp(wanted, pitch, room)
    }

    companion object {
        const val LEFT = 0
        const val RIGHT = 1
        const val UP = 2
        const val DOWN = 3
    }
}
