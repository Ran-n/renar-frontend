/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 13:52:30.898754
+ Revised: 	2026/12/25 13:52:30.898754
*/

// Renar's update install, copied beside MainActivity.kt (activity.py) before Gradle runs.
//
// A verified update (crates/platform/update/src/install/android.rs) goes to Android through a PackageInstaller
// session, the API Android gives an app to update itself, not as a file opened with ACTION_VIEW, which Android treats
// like one opened from a browser. Before that the file is read as a package: it must be Renar, numbered over the
// installed copy, or Android would refuse it after the reader said yes. The session is written and committed on the
// caller's thread (the updater's worker); Android then asks the reader through its own screen, which also shows a
// refused install. Android lets an app open that screen only while it is in front: one asked for while the reader is
// in another app waits, and opens when they come back (MainActivity.onResume calls showWaiting). A newer install asked
// for while one still waits replaces it: the older session is abandoned and its receiver released.
//
// `install` answers as the released app's installer did: "started", "needs_permission" once Android's "Install unknown
// apps" screen for Renar is open (Android asks once per installing app), or "error:<why>".
package dev.dioxus.main

import android.app.Activity
import android.app.PendingIntent
import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import android.content.IntentFilter
import android.content.pm.PackageInstaller
import android.net.Uri
import android.os.Build
import android.provider.Settings
import android.util.Log
import androidx.core.content.ContextCompat
import androidx.core.content.pm.PackageInfoCompat
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.LifecycleOwner
import java.io.File

class UpdateInstaller(private val activity: Activity) {
    /** Hands the APK at `path` to Android: "started", "needs_permission", or "error:<why>". */
    fun install(path: String): String {
        val apk = File(path)
        if (!apk.isFile) return "error:no file at the update's path"
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O && !activity.packageManager.canRequestPackageInstalls()) {
            return askForPermission()
        }
        refusalOf(apk)?.let { return "error:$it" }
        return commit(apk)?.let { "error:$it" } ?: "started"
    }

    /** Opens Android's "Install unknown apps" screen for Renar. */
    private fun askForPermission(): String {
        val settings = Intent(Settings.ACTION_MANAGE_UNKNOWN_APP_SOURCES, Uri.parse("package:${activity.packageName}"))
        return try {
            activity.startActivity(settings.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK))
            "needs_permission"
        } catch (e: Exception) { // a phone without that screen
            Log.e(TAG, "no screen to allow installs", e)
            "error:Android has no screen to allow installs: ${e.message}"
        }
    }

    /** Why Android would refuse `apk` after the reader agreed: another app's file, or one not numbered higher. */
    private fun refusalOf(apk: File): String? {
        val offered = activity.packageManager.getPackageArchiveInfo(apk.path, 0)
            ?: return "the update is not an Android package"
        if (offered.packageName != activity.packageName) return "the update is another app's (${offered.packageName})"
        val installed = installedBuild(activity)
        val number = PackageInfoCompat.getLongVersionCode(offered)
        if (number <= installed) return "the update's build number $number is not over the installed $installed"
        return null
    }

    /** Writes `apk` into a session and commits it; null once committed, else why not. */
    private fun commit(apk: File): String? {
        val installer = activity.packageManager.packageInstaller
        val params = PackageInstaller.SessionParams(PackageInstaller.SessionParams.MODE_FULL_INSTALL)
        params.setAppPackageName(activity.packageName)
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.S) {
            params.setRequireUserAction(PackageInstaller.SessionParams.USER_ACTION_REQUIRED)
        }
        val sessionId = try {
            installer.createSession(params)
        } catch (e: Exception) { // IOException, or SecurityException where Android refuses the app sessions
            Log.e(TAG, "no install session", e)
            return "could not start the install: ${e.message}"
        }
        val receiver = statusReceiver(sessionId)
        try {
            register(receiver, sessionId)
            installer.openSession(sessionId).use { session ->
                session.openWrite(ENTRY, 0, apk.length()).use { out ->
                    apk.inputStream().use { it.copyTo(out) }
                    session.fsync(out)
                }
                session.commit(statusSender(sessionId))
            }
        } catch (e: Exception) {
            unregister(activity.applicationContext, receiver)
            abandon(installer, sessionId)
            Log.e(TAG, "install session not written", e)
            return "could not hand the update to Android: ${e.message}"
        }
        Log.i(TAG, "install session committed: ${apk.length()} bytes")
        return null
    }

    private fun actionFor(sessionId: Int): String = "${activity.packageName}.INSTALL_STATUS.$sessionId"

    /** The receiver for the session's answers: the confirmation screen to open, or the result. */
    private fun statusReceiver(sessionId: Int): BroadcastReceiver = object : BroadcastReceiver() {
        override fun onReceive(context: Context, intent: Intent) {
            val status = intent.getIntExtra(PackageInstaller.EXTRA_STATUS, PackageInstaller.STATUS_FAILURE)
            if (status == PackageInstaller.STATUS_PENDING_USER_ACTION) {
                val confirm = confirmation(intent)
                if (confirm == null) {
                    Log.e(TAG, "install needs confirming but Android gave no screen for it")
                } else {
                    show(activity, Waiting(sessionId, this, confirm.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)))
                }
                return
            }
            forget(sessionId)
            unregister(activity.applicationContext, this)
            val message = intent.getStringExtra(PackageInstaller.EXTRA_STATUS_MESSAGE).orEmpty()
            when (status) {
                PackageInstaller.STATUS_SUCCESS -> Log.i(TAG, "update installed")
                PackageInstaller.STATUS_FAILURE_ABORTED -> Log.i(TAG, "update install cancelled: $message")
                else -> Log.e(TAG, "update install refused: status $status: $message")
            }
        }
    }

    private fun register(receiver: BroadcastReceiver, sessionId: Int) {
        ContextCompat.registerReceiver(
            activity.applicationContext,
            receiver,
            IntentFilter(actionFor(sessionId)),
            ContextCompat.RECEIVER_NOT_EXPORTED,
        )
    }

    /** Where Android answers the session: the receiver's action, sent through a PendingIntent. */
    private fun statusSender(sessionId: Int): android.content.IntentSender {
        val answer = Intent(actionFor(sessionId)).setPackage(activity.packageName)
        val flags = if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.S) PendingIntent.FLAG_MUTABLE else 0
        return PendingIntent.getBroadcast(activity, sessionId, answer, flags or PendingIntent.FLAG_UPDATE_CURRENT)
            .intentSender
    }

    private fun confirmation(intent: Intent): Intent? =
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU) {
            intent.getParcelableExtra(Intent.EXTRA_INTENT, Intent::class.java)
        } else {
            @Suppress("DEPRECATION")
            intent.getParcelableExtra(Intent.EXTRA_INTENT)
        }

    companion object {
        private const val TAG = "renar.update"
        private const val ENTRY = "update.apk"

        /** A confirmation asked for while the app wasn't in front, with the session and receiver it belongs to. */
        private class Waiting(val sessionId: Int, val receiver: BroadcastReceiver, val confirm: Intent)

        /** The newest waiting confirmation. Touched only on the main thread: receivers and onResume run there. */
        private var waiting: Waiting? = null

        /** Opens the confirmation now if the app is in front, else when it next is; it replaces a waiting one. */
        private fun show(activity: Activity, next: Waiting) {
            waiting?.let { supersede(activity, it) }
            val inFront = (activity as? LifecycleOwner)?.lifecycle?.currentState?.isAtLeast(Lifecycle.State.RESUMED)
            if (inFront == true) {
                activity.startActivity(next.confirm)
            } else {
                Log.i(TAG, "install confirmation waits for the app to be in front")
                waiting = next
            }
        }

        /** Gives up a waiting confirmation that a newer install replaces: its session abandoned, its receiver freed. */
        private fun supersede(activity: Activity, older: Waiting) {
            Log.i(TAG, "a newer install replaces the one waiting for its confirmation")
            waiting = null
            unregister(activity.applicationContext, older.receiver)
            abandon(activity.packageManager.packageInstaller, older.sessionId)
        }

        /** Drops the waiting confirmation of a session that has ended, if it is the one waiting. */
        private fun forget(sessionId: Int) {
            if (waiting?.sessionId == sessionId) {
                waiting = null
            }
        }

        private fun unregister(context: Context, receiver: BroadcastReceiver) {
            try {
                context.unregisterReceiver(receiver)
            } catch (e: IllegalArgumentException) {
                Log.e(TAG, "install status receiver not released", e)
            }
        }

        private fun abandon(installer: PackageInstaller, sessionId: Int) {
            try {
                installer.abandonSession(sessionId)
            } catch (e: Exception) {
                Log.e(TAG, "install session $sessionId not abandoned", e)
            }
        }

        /** The build number Android knows the installed copy by; 0 when it can't be read. */
        fun installedBuild(context: Context): Long = try {
            PackageInfoCompat.getLongVersionCode(context.packageManager.getPackageInfo(context.packageName, 0))
        } catch (e: Exception) { // NameNotFoundException can't happen for the running app; anything else is logged
            Log.e(TAG, "the installed build number couldn't be read", e)
            0
        }

        /** Opens a confirmation that waited for the app to come to the front. */
        fun showWaiting(activity: Activity) {
            val next = waiting ?: return
            waiting = null
            Log.i(TAG, "opening the install confirmation that waited")
            activity.startActivity(next.confirm)
        }
    }
}
