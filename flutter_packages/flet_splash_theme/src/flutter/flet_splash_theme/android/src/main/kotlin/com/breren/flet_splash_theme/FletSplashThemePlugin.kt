/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/13 07:47:10.019469
+ Revised: 	2026/12/20 13:18:44.688256
*/

package com.breren.flet_splash_theme

import android.app.Activity
import android.graphics.drawable.ColorDrawable
import android.os.Build
import androidx.core.view.WindowInsetsControllerCompat
import io.flutter.embedding.engine.plugins.FlutterPlugin
import io.flutter.embedding.engine.plugins.activity.ActivityAware
import io.flutter.embedding.engine.plugins.activity.ActivityPluginBinding
import io.flutter.plugin.common.MethodCall
import io.flutter.plugin.common.MethodChannel

/**
 * Names the Android system splash's style (`setSplashScreenTheme`, API 33+). `setSplashStyle(name)` looks the
 * style up by name in the app's resources and answers "applied", "unsupported" below API 33, "unknown_style"
 * when the build has no such style, or "no_activity" before an activity is attached. Anything the platform
 * throws is answered as a PlatformException, which the Dart side reports as "error:<message>".
 */
class FletSplashThemePlugin : FlutterPlugin, MethodChannel.MethodCallHandler, ActivityAware {

    private var channel: MethodChannel? = null
    private var activity: Activity? = null

    override fun onAttachedToEngine(binding: FlutterPlugin.FlutterPluginBinding) {
        channel = MethodChannel(binding.binaryMessenger, CHANNEL).also { it.setMethodCallHandler(this) }
    }

    override fun onDetachedFromEngine(binding: FlutterPlugin.FlutterPluginBinding) {
        channel?.setMethodCallHandler(null)
        channel = null
    }

    override fun onAttachedToActivity(binding: ActivityPluginBinding) {
        activity = binding.activity
    }

    override fun onReattachedToActivityForConfigChanges(binding: ActivityPluginBinding) {
        activity = binding.activity
    }

    override fun onDetachedFromActivityForConfigChanges() {
        activity = null
    }

    override fun onDetachedFromActivity() {
        activity = null
    }

    override fun onMethodCall(call: MethodCall, result: MethodChannel.Result) {
        if (call.method != "setSplashStyle") {
            result.notImplemented()
            return
        }
        val name = call.argument<String>("name")
        if (name.isNullOrEmpty()) {
            result.error("bad_call", "no style name given", null)
            return
        }
        try {
            result.success(setStyle(name))
        } catch (e: Exception) {
            result.error("splash_failed", e.message ?: e.javaClass.simpleName, null)
        }
    }

    private fun setStyle(name: String): String {
        val current = activity ?: return "no_activity"
        val styleId = current.resources.getIdentifier(name, "style", current.packageName)
        if (styleId == 0) {
            return "unknown_style"
        }
        paintWindow(current, styleId)
        if (Build.VERSION.SDK_INT < Build.VERSION_CODES.TIRAMISU) {
            return "unsupported"
        }
        current.splashScreen.setSplashScreenTheme(styleId)
        return "applied"
    }

    /**
     * Paints the activity window with the colours of the style: its background, and its status bar's colour, icon
     * brightness and contrast check (TODO 60 (b)).
     * An attribute the style doesn't name is left as the window has it.
     */
    private fun paintWindow(current: Activity, styleId: Int) {
        val theme = current.resources.newTheme()
        theme.applyStyle(styleId, true)
        val attrs = theme.obtainStyledAttributes(STYLE_ATTRS)
        try {
            if (attrs.hasValue(0)) {
                current.window.setBackgroundDrawable(ColorDrawable(attrs.getColor(0, 0)))
            }
            if (attrs.hasValue(1)) {
                current.window.statusBarColor = attrs.getColor(1, 0)
            }
            if (attrs.hasValue(2)) {
                // The same helper Flutter uses: the platform's own setSystemBarsAppearance outranks it for good, so
                // a screen with other icons (the barcode camera, dark under a light theme) could not change them.
                WindowInsetsControllerCompat(current.window, current.window.decorView).isAppearanceLightStatusBars =
                    attrs.getBoolean(2, false)
            }
            if (attrs.hasValue(3) && Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q) {
                current.window.isStatusBarContrastEnforced = attrs.getBoolean(3, true)
            }
        } finally {
            attrs.recycle()
        }
    }

    companion object {
        const val CHANNEL = "com.breren.flet_splash_theme"

        // Read in this order by paintWindow(): window background, status bar colour, light status bar, contrast.
        private val STYLE_ATTRS = intArrayOf(
            android.R.attr.windowBackground,
            android.R.attr.statusBarColor,
            android.R.attr.windowLightStatusBar,
            android.R.attr.enforceStatusBarContrast,
        )
    }
}
