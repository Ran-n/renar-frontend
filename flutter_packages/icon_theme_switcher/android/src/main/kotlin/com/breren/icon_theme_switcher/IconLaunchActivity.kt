package com.breren.icon_theme_switcher

import android.app.Activity
import android.content.Intent
import android.os.Bundle

/**
 * What both launcher icons open. It opens the app through AppEntry, an alias
 * nothing ever disables, and is gone before anything is drawn.
 *
 * Android finishes every activity that was opened through an alias being
 * disabled. With the icons opening MainActivity directly, the app closed
 * itself each time IconThemeSwitcherPlugin swapped them.
 */
class IconLaunchActivity : Activity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        startActivity(
            Intent(intent)
                .setClassName(packageName, "com.breren.icon_theme_switcher.AppEntry")
                .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK),
        )
        finish()
    }
}
