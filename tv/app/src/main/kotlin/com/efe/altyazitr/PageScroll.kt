package com.efe.altyazitr

/** How far the right page is scrolled: [content] is the height of all its rows, [view] the part of the page they have. */
object PageScroll {
    fun clamp(offset: Float, content: Float, view: Float): Float = offset.coerceIn(0f, maxOf(0f, content - view))

    /** The scroll that shows a whole row, moved as little as it can be. */
    fun follow(offset: Float, rowTop: Float, rowBottom: Float, view: Float): Float = when {
        rowTop < offset -> rowTop
        rowBottom > offset + view -> rowBottom - view
        else -> offset
    }

    /** Where the bar's thumb stands and how long it is; null when every row fits. */
    fun thumb(offset: Float, content: Float, view: Float): Pair<Float, Float>? {
        if (content <= view) return null
        return offset / content * view to view * view / content
    }
}
