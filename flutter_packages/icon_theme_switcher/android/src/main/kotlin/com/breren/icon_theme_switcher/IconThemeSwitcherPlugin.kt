package com.breren.icon_theme_switcher

import android.app.Activity
import android.app.Application
import android.content.ComponentCallbacks
import android.content.ComponentName
import android.content.pm.PackageManager
import android.content.res.Configuration
import android.os.Bundle
import android.util.Log
import io.flutter.embedding.engine.plugins.FlutterPlugin
import io.flutter.embedding.engine.plugins.activity.ActivityAware
import io.flutter.embedding.engine.plugins.activity.ActivityPluginBinding

/**
 * Swaps the enabled launcher-icon activity-alias to match the system's
 * light/dark mode. No Dart API. It syncs at three moments:
 *
 * - every activity attach (cold launch);
 * - every configuration change, reading the mode from the new
 *   [Configuration] Android hands in: the callback is process-wide, and while
 *   the app is in the background the activity's own resources still hold the
 *   old mode, so reading them there kept the old icon (seen 2026-12-22 on a
 *   Redmi Note 8 Pro, Android 11);
 * - every resume of the activity, so a switch that happened while the app was
 *   stopped is caught the moment it comes back, whatever callbacks fired.
 *
 * MainActivity declares `configChanges="...|uiMode"`, so Android never
 * recreates the activity for a theme change.
 */
class IconThemeSwitcherPlugin : FlutterPlugin, ActivityAware {

    private var registeredActivity: Activity? = null
    private var componentCallbacks: ComponentCallbacks? = null
    private var lifecycleCallbacks: Application.ActivityLifecycleCallbacks? = null

    override fun onAttachedToEngine(binding: FlutterPlugin.FlutterPluginBinding) {}

    override fun onDetachedFromEngine(binding: FlutterPlugin.FlutterPluginBinding) {}

    override fun onAttachedToActivity(binding: ActivityPluginBinding) {
        syncIcon(binding.activity, binding.activity.resources.configuration.uiMode)
        registerListeners(binding.activity)
    }

    override fun onReattachedToActivityForConfigChanges(binding: ActivityPluginBinding) {
        syncIcon(binding.activity, binding.activity.resources.configuration.uiMode)
        registerListeners(binding.activity)
    }

    override fun onDetachedFromActivityForConfigChanges() {
        unregisterListeners()
    }

    override fun onDetachedFromActivity() {
        unregisterListeners()
    }

    private fun registerListeners(activity: Activity) {
        if (registeredActivity === activity) return
        unregisterListeners()
        val config = object : ComponentCallbacks {
            override fun onConfigurationChanged(newConfig: Configuration) {
                syncIcon(activity, newConfig.uiMode)
            }

            override fun onLowMemory() {}
        }
        val lifecycle = ResumeListener(activity) { syncIcon(it, it.resources.configuration.uiMode) }
        activity.registerComponentCallbacks(config)
        activity.application.registerActivityLifecycleCallbacks(lifecycle)
        registeredActivity = activity
        componentCallbacks = config
        lifecycleCallbacks = lifecycle
    }

    private fun unregisterListeners() {
        val activity = registeredActivity
        componentCallbacks?.let { activity?.unregisterComponentCallbacks(it) }
        lifecycleCallbacks?.let { activity?.application?.unregisterActivityLifecycleCallbacks(it) }
        componentCallbacks = null
        lifecycleCallbacks = null
        registeredActivity = null
    }

    private fun syncIcon(activity: Activity, uiMode: Int) {
        val isDark = (uiMode and Configuration.UI_MODE_NIGHT_MASK) == Configuration.UI_MODE_NIGHT_YES

        val pkg = activity.packageName
        val lightAlias = ComponentName(pkg, "com.breren.icon_theme_switcher.IconAliasLight")
        val darkAlias = ComponentName(pkg, "com.breren.icon_theme_switcher.IconAliasDark")
        val (toEnable, toDisable) = if (isDark) darkAlias to lightAlias else lightAlias to darkAlias

        val pm = activity.packageManager
        val changed = setEnabled(pm, toEnable, true) or setEnabled(pm, toDisable, false)
        if (changed) Log.i(TAG, "launcher icon set to ${if (isDark) "dark" else "light"}")
    }

    /** Writes the state only when it differs, and says whether it did. */
    private fun setEnabled(pm: PackageManager, component: ComponentName, enabled: Boolean): Boolean {
        val desired = if (enabled) {
            PackageManager.COMPONENT_ENABLED_STATE_ENABLED
        } else {
            PackageManager.COMPONENT_ENABLED_STATE_DISABLED
        }
        // setComponentEnabledSetting triggers a package-changed broadcast and
        // can make launchers briefly re-scan, so skip the no-op case.
        if (pm.getComponentEnabledSetting(component) == desired) return false
        pm.setComponentEnabledSetting(component, desired, PackageManager.DONT_KILL_APP)
        return true
    }

    /** Calls [onResume] each time [watched] (and only it) comes to the front. */
    private class ResumeListener(
        private val watched: Activity,
        private val onResume: (Activity) -> Unit,
    ) : Application.ActivityLifecycleCallbacks {
        override fun onActivityResumed(activity: Activity) {
            if (activity === watched) onResume(activity)
        }

        override fun onActivityCreated(activity: Activity, savedInstanceState: Bundle?) {}
        override fun onActivityStarted(activity: Activity) {}
        override fun onActivityPaused(activity: Activity) {}
        override fun onActivityStopped(activity: Activity) {}
        override fun onActivitySaveInstanceState(activity: Activity, outState: Bundle) {}
        override fun onActivityDestroyed(activity: Activity) {}
    }

    private companion object {
        const val TAG = "IconThemeSwitcher"
    }
}
