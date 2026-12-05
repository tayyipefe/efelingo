package com.efe.altyazitr

import android.content.Context

/** Which build of the app this is, as the notebook shows it in its lower right corner. */
object AppVersion {
    fun label(name: String?): String = name?.trim()?.takeIf { it.isNotEmpty() }?.let { "Sürüm $it" } ?: ""

    @Suppress("DEPRECATION")
    fun of(context: Context): String = label(runCatching { context.packageManager.getPackageInfo(context.packageName, 0).versionName }.getOrNull())
}
