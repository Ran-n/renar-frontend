/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 13:49:09.069244
+ Revised: 	2026/12/25 13:49:09.069244
*/

// The splash Android draws before any of the app runs, copied beside MainActivity.kt (activity.py) before Gradle runs.
//
// From Android 13 on an activity can name the style of its next splash, and Android remembers it. splash.py writes one
// for the page colour of every theme, which is also how it is found here. Older phones keep the manifest's splash,
// which follows the phone's light or dark mode.
package dev.dioxus.main

import android.app.Activity
import android.os.Build
import android.util.Log

object SplashTheme {
    private const val TAG = "renar"
    private const val PREFIX = "renar_splash_"

    /** The manifest's own splash. */
    private const val NONE = 0

    /** The style last named in this process, so moving between screens doesn't name it again. */
    private var named: Int? = null

    /** Makes the next splash the one of the theme whose page is `colour` ("#rrggbb"); null follows the phone's mode. */
    fun follow(activity: Activity, colour: String?) {
        if (Build.VERSION.SDK_INT < Build.VERSION_CODES.TIRAMISU) return
        val style = if (colour == null) NONE else styleOf(activity, colour)
        if (style == named) return
        activity.splashScreen.setSplashScreenTheme(style)
        named = style
    }

    private fun styleOf(activity: Activity, colour: String): Int {
        val name = PREFIX + colour.removePrefix("#").lowercase()
        val style = activity.resources.getIdentifier(name, "style", activity.packageName)
        if (style == NONE) Log.w(TAG, "no splash style $name: the splash follows the phone's mode")
        return style
    }
}
