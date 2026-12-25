/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 14:47:48.364471
+ Revised: 	2026/12/25 14:47:48.364471
*/

// The home screen's icon, light or dark with the phone's mode: one of the two entries of launcher_icon.py is enabled at a
// time. Copied beside MainActivity.kt (activity.py) before Gradle runs.
package dev.dioxus.main

import android.content.ComponentName
import android.content.Context
import android.content.pm.PackageManager
import android.util.Log

object LauncherIcon {
    private const val TAG = "renar"
    private const val ENTRY = "com.breren.icon_theme_switcher.IconAlias"

    /** Shows the icon of the phone's mode; the new one is there before the other goes. */
    fun follow(context: Context, dark: Boolean) {
        val (shown, hidden) = if (dark) "Dark" to "Light" else "Light" to "Dark"
        val changed = set(context, shown, PackageManager.COMPONENT_ENABLED_STATE_ENABLED) or
            set(context, hidden, PackageManager.COMPONENT_ENABLED_STATE_DISABLED)
        if (changed) Log.i(TAG, "the launcher's icon is the ${shown.lowercase()} one")
    }

    /** Says whether it changed anything: every write makes the home screen read its apps again. */
    private fun set(context: Context, mode: String, state: Int): Boolean {
        val entry = ComponentName(context.packageName, ENTRY + mode)
        val apps = context.packageManager
        if (apps.getComponentEnabledSetting(entry) == state) return false
        apps.setComponentEnabledSetting(entry, state, PackageManager.DONT_KILL_APP)
        return true
    }
}
