/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/27 06:31:23.465563
+ Revised: 	2026/12/27 06:31:23.465563
*/

// What a link to a title's page on renar.app opens (links.py), copied beside MainActivity.kt (activity.py) before Gradle
// runs.
//
// It keeps the address and opens the app as its icon does, so an app that is already open is shown and not started
// again. The page then asks for the address (MainActivity.takeOpenedLink), maybe later: nobody may be signed in yet, or
// the app may have to open in a new process (ReopenActivity.kt). So it is kept on the device and not in memory.
package dev.dioxus.main

import android.app.Activity
import android.content.Context
import android.content.Intent
import android.os.Bundle

class LinkActivity : Activity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        // any app can open this one with anything: the address is only kept, and read in crates/platform/links
        val link = if (intent.action == Intent.ACTION_VIEW) intent.dataString else null
        if (link != null && link.length <= LONGEST) kept(this).edit().putString(LINK, link).commit()
        startActivity(IconLaunchActivity.asFromTheIcon(this).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK))
        finish()
    }

    companion object {
        private const val LINK = "link"
        private const val LONGEST = 2_000

        private fun kept(context: Context) = context.getSharedPreferences("opened_link", Context.MODE_PRIVATE)

        fun isWaiting(context: Context): Boolean = kept(context).contains(LINK)

        /** The address last opened, once. */
        fun take(context: Context): String? {
            val link = kept(context).getString(LINK, null) ?: return null
            kept(context).edit().remove(LINK).commit()
            return link
        }
    }
}
