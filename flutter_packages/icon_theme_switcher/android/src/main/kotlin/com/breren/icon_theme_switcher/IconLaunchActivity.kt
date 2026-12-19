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
 *
 * Android marks the intent of an activity that stays out of the recent apps,
 * as this one does, with FLAG_ACTIVITY_EXCLUDE_FROM_RECENTS. The app opens
 * with a copy of that intent, so the copy drops the mark: with it, the app
 * left the recent apps as soon as another one was opened.
 */
class IconLaunchActivity : Activity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        val flags = intent.flags and Intent.FLAG_ACTIVITY_EXCLUDE_FROM_RECENTS.inv()
        startActivity(
            Intent(intent)
                .setClassName(packageName, "com.breren.icon_theme_switcher.AppEntry")
                .setFlags(flags or Intent.FLAG_ACTIVITY_NEW_TASK),
        )
        finish()
    }
}
