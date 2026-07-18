package com.breren.icon_theme_switcher

import android.app.Activity
import android.content.ComponentCallbacks
import android.content.ComponentName
import android.content.pm.PackageManager
import android.content.res.Configuration
import io.flutter.embedding.engine.plugins.FlutterPlugin
import io.flutter.embedding.engine.plugins.activity.ActivityAware
import io.flutter.embedding.engine.plugins.activity.ActivityPluginBinding

/**
 * Swaps the enabled launcher-icon activity-alias to match the system's
 * current light/dark mode. No Dart API: runs on every activity attach
 * (cold launch) plus every live config change (theme toggled while the
 * app is foregrounded or backgrounded), since MainActivity declares
 * `configChanges="...|uiMode"` in the manifest — Android never recreates
 * the activity for a theme change, it only calls onConfigurationChanged,
 * so that's the one reliable hook for anything past the first launch.
 */
class IconThemeSwitcherPlugin : FlutterPlugin, ActivityAware {

    private var registeredActivity: Activity? = null
    private var componentCallbacks: ComponentCallbacks? = null

    override fun onAttachedToEngine(binding: FlutterPlugin.FlutterPluginBinding) {}

    override fun onDetachedFromEngine(binding: FlutterPlugin.FlutterPluginBinding) {}

    override fun onAttachedToActivity(binding: ActivityPluginBinding) {
        syncIconToSystemTheme(binding.activity)
        registerConfigListener(binding.activity)
    }

    override fun onReattachedToActivityForConfigChanges(binding: ActivityPluginBinding) {
        syncIconToSystemTheme(binding.activity)
        registerConfigListener(binding.activity)
    }

    override fun onDetachedFromActivityForConfigChanges() {
        unregisterConfigListener()
    }

    override fun onDetachedFromActivity() {
        unregisterConfigListener()
    }

    private fun registerConfigListener(activity: Activity) {
        if (registeredActivity === activity) return
        unregisterConfigListener()
        val callbacks = object : ComponentCallbacks {
            override fun onConfigurationChanged(newConfig: Configuration) {
                syncIconToSystemTheme(activity)
            }

            override fun onLowMemory() {}
        }
        activity.registerComponentCallbacks(callbacks)
        registeredActivity = activity
        componentCallbacks = callbacks
    }

    private fun unregisterConfigListener() {
        componentCallbacks?.let { registeredActivity?.unregisterComponentCallbacks(it) }
        componentCallbacks = null
        registeredActivity = null
    }

    private fun syncIconToSystemTheme(activity: Activity) {
        val isDark = (activity.resources.configuration.uiMode and Configuration.UI_MODE_NIGHT_MASK) ==
            Configuration.UI_MODE_NIGHT_YES

        val pkg = activity.packageName
        val lightAlias = ComponentName(pkg, "com.breren.icon_theme_switcher.IconAliasLight")
        val darkAlias = ComponentName(pkg, "com.breren.icon_theme_switcher.IconAliasDark")
        val (toEnable, toDisable) = if (isDark) darkAlias to lightAlias else lightAlias to darkAlias

        val pm = activity.packageManager
        setEnabled(pm, toEnable, true)
        setEnabled(pm, toDisable, false)
    }

    private fun setEnabled(pm: PackageManager, component: ComponentName, enabled: Boolean) {
        val desired = if (enabled) {
            PackageManager.COMPONENT_ENABLED_STATE_ENABLED
        } else {
            PackageManager.COMPONENT_ENABLED_STATE_DISABLED
        }
        // Only write when it actually differs — setComponentEnabledSetting
        // triggers a package-changed broadcast and can make launchers
        // briefly re-scan, so skip the no-op case.
        if (pm.getComponentEnabledSetting(component) != desired) {
            pm.setComponentEnabledSetting(component, desired, PackageManager.DONT_KILL_APP)
        }
    }
}
