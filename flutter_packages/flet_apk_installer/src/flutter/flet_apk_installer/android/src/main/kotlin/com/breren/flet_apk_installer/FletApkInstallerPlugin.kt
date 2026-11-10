package com.breren.flet_apk_installer

import android.content.Context
import android.content.Intent
import android.net.Uri
import android.os.Build
import android.provider.Settings
import androidx.core.content.FileProvider
import io.flutter.embedding.engine.plugins.FlutterPlugin
import io.flutter.plugin.common.MethodCall
import io.flutter.plugin.common.MethodChannel
import java.io.File

/**
 * Opens Android's own package installer for a downloaded APK.
 *
 * `install(path)` answers "started" once the install dialog is launched,
 * "needs_permission" after opening the system "Install unknown apps" screen
 * for this app (Android 8+ asks the user once per installing app), or a
 * PlatformException the Dart side turns into "error:<message>".
 */
class FletApkInstallerPlugin : FlutterPlugin, MethodChannel.MethodCallHandler {

    private var channel: MethodChannel? = null
    private var context: Context? = null

    override fun onAttachedToEngine(binding: FlutterPlugin.FlutterPluginBinding) {
        context = binding.applicationContext
        channel = MethodChannel(binding.binaryMessenger, "com.breren.flet_apk_installer").also {
            it.setMethodCallHandler(this)
        }
    }

    override fun onDetachedFromEngine(binding: FlutterPlugin.FlutterPluginBinding) {
        channel?.setMethodCallHandler(null)
        channel = null
        context = null
    }

    override fun onMethodCall(call: MethodCall, result: MethodChannel.Result) {
        if (call.method != "install") {
            result.notImplemented()
            return
        }
        val ctx = context
        val path = call.argument<String>("path")
        if (ctx == null || path.isNullOrEmpty()) {
            result.error("bad_call", "no context or no APK path", null)
            return
        }
        try {
            result.success(install(ctx, File(path)))
        } catch (e: Exception) {
            result.error("install_failed", e.message ?: e.javaClass.simpleName, null)
        }
    }

    private fun install(ctx: Context, apk: File): String {
        if (!apk.isFile) throw IllegalStateException("APK not found at ${apk.path}")
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O && !ctx.packageManager.canRequestPackageInstalls()) {
            val settings = Intent(
                Settings.ACTION_MANAGE_UNKNOWN_APP_SOURCES,
                Uri.parse("package:${ctx.packageName}"),
            ).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
            ctx.startActivity(settings)
            return "needs_permission"
        }
        val uri = FileProvider.getUriForFile(ctx, "${ctx.packageName}.flet_apk_installer.fileprovider", apk)
        val intent = Intent(Intent.ACTION_VIEW)
            .setDataAndType(uri, "application/vnd.android.package-archive")
            .addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION or Intent.FLAG_ACTIVITY_NEW_TASK)
        ctx.startActivity(intent)
        return "started"
    }
}
