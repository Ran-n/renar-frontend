/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 14:47:48.305642
+ Revised: 	2026/12/25 14:47:48.305642
*/

// What both of the launcher's icons open (launcher_icon.py), copied beside MainActivity.kt (activity.py) before Gradle runs.
//
// It opens the app through AppEntry, an alias nothing ever disables, and is gone before anything is drawn. Android
// closes every activity that was opened through an alias being disabled: were MainActivity opened by the icons
// themselves, the app would close each time they are swapped (LauncherIcon.kt).
package dev.dioxus.main

import android.app.Activity
import android.content.Context
import android.content.Intent
import android.os.Bundle

class IconLaunchActivity : Activity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        // Android marks the intent of an activity that stays out of the recent apps, as this one does. The app opens
        // with a copy, which has to drop the mark, or Renar would leave the recent apps too.
        val flags = intent.flags and Intent.FLAG_ACTIVITY_EXCLUDE_FROM_RECENTS.inv()
        startActivity(
            Intent(intent)
                .setClassName(this, APP_ENTRY)
                .setFlags(flags or Intent.FLAG_ACTIVITY_NEW_TASK),
        )
        finish()
    }

    companion object {
        private const val APP_ENTRY = "com.breren.icon_theme_switcher.AppEntry"

        /**
         * What opens the app as its icon does. The task keeps this intent: one that differs (the package set too, as
         * `getLaunchIntentForPackage` does) would make the icon add a second MainActivity instead of showing the first.
         */
        fun asFromTheIcon(context: Context): Intent =
            Intent(Intent.ACTION_MAIN).addCategory(Intent.CATEGORY_LAUNCHER).setClassName(context, APP_ENTRY)
    }
}
