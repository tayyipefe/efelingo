// SPDX-License-Identifier: AGPL-3.0-only
package com.efe.altyazitr

import android.content.Context

/**
 * The Lisanslar page: the licence, where the whole source is and whose work the app carries. AGPL-3.0 (sections 4-6)
 * wants every receiver to get the licence and a way to the source; the texts come from tv/LICENSE and tv/NOTICE,
 * which the build copies into the app (assets/legal).
 */
object Licenses {
    const val SOURCE = "https://github.com/tayyipefe/efelingo"

    const val SONY = "Efelingo, Sony Interactive Entertainment ile bağlantılı değildir ve onun tarafından onaylanmamıştır. " +
        "\"PlayStation\" ve \"PS5\", Sony Interactive Entertainment Inc.'in ticari markalarıdır."

    fun summary(): String =
        "Efelingo özgür yazılımdır ve GNU AGPL-3.0 ile lisanslanmıştır. Kaynak kodun tamamı herkese açıktır: $SOURCE\n\n" +
            "CouchSubs'tan (Sinan Yorulmaz, https://github.com/yorulmazsinan/couchsubs) uyarlanan parçalar taşır; " +
            "uyarlanan dosyaların başında bu yazılıdır. PS5 bağlantısı chiaki-ng ile kurulur. " +
            "Yazı tanıma ve telefondaki çeviri Google ML Kit ile yapılır.\n\n$SONY"

    /** The summary, then the notices of every part and the whole licence; a missing text is left out. */
    fun page(notice: String?, license: String?): String =
        listOfNotNull(summary(), notice?.trim(), license?.trim()).joinToString("\n\n\n")

    fun page(context: Context): String = page(read(context, "legal/NOTICE"), read(context, "legal/LICENSE"))

    private fun read(context: Context, name: String): String? =
        runCatching { context.assets.open(name).bufferedReader().use { it.readText() } }.getOrNull()
}
