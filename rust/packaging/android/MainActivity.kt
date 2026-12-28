/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/24 21:54:42.368332
+ Revised: 	2026/12/28 16:33:09.508099
*/

// Renar's activity, copied over the one dx writes (activity.py) before Gradle runs.
//
// Back is the page's to answer (crates/ui/workspace/src/back.rs). Leaving moves the app to the background: the activity
// is never finished, since tao can't survive its activity being destroyed. For the same reason it takes every
// configuration change in place, and an activity Android puts into a used process runs no app: it hands over to
// ReopenActivity.kt.
//
// What the page can't do itself is asked from Rust: the document picker, "save as" (DocumentSaver.kt) and the
// share sheet (crates/platform/files), the barcode camera (crates/platform/scanner, ScanActivity.kt), the secrets
// (crates/platform/vault, SecretVault.kt), the Flet app's saved session (crates/platform/settings, OldSession.kt) and
// the install of a verified update (crates/platform/update, UpdateInstaller.kt). It also asks for the link the app was
// opened with (crates/platform/links, LinkActivity.kt).
// Whatever waits for the person answers later through `answer` (crates/platform/android/src/request.rs).
package dev.dioxus.main

import android.content.ActivityNotFoundException
import android.content.ClipData
import android.content.ClipboardManager
import android.content.Intent
import android.content.res.Configuration
import android.graphics.Color
import android.graphics.drawable.ColorDrawable
import android.net.Uri
import android.os.Build
import android.os.Bundle
import android.os.Handler
import android.os.Looper
import android.os.Process
import android.provider.OpenableColumns
import android.util.Log
import android.view.View
import android.webkit.WebSettings
import android.webkit.WebView
import androidx.activity.OnBackPressedCallback
import androidx.activity.result.contract.ActivityResultContracts
import androidx.annotation.Keep
import androidx.core.content.ContextCompat
import androidx.core.content.FileProvider
import androidx.core.view.ViewCompat
import androidx.core.view.WindowCompat
import androidx.core.view.WindowInsetsCompat
import app.renar.rust.R
import java.io.File
import java.io.IOException
import java.io.InputStream
import java.util.concurrent.Executors

typealias BuildConfig = app.renar.rust.BuildConfig

class MainActivity : WryActivity() {
    private var page: WebView? = null

    /** Whether this activity runs the app: only the first one of a process can (activity.py makes WryActivity ask). */
    override val runsApp: Boolean = !processUsed

    /** WryActivity's own back handling asks the WebView, which an activity that runs no app doesn't have. */
    override val handleBackNavigation: Boolean get() = runsApp

    override fun onCreate(savedInstanceState: Bundle?) {
        processUsed = true
        super.onCreate(savedInstanceState)
        if (runsApp) {
            appShown = true
            reads.execute { forgetPicked() }
            LauncherIcon.follow(this, isDark(resources.configuration))
        } else {
            ending.removeCallbacksAndMessages(null) // ReopenActivity ends this process, once it is up itself
            handingOver = handOver
            ending.postDelayed(handOver, if (appShown) HAND_OVER_TIMEOUT_MS else 0)
        }
    }

    /**
     * Opens the app in a new process. While the activity that ran it isn't destroyed yet, this waits for that (up to
     * HAND_OVER_TIMEOUT_MS): a process ended with a removed activity still in it makes Android end, a second after the
     * removal, whatever then runs under the app's name.
     */
    private val handOver = Runnable {
        handingOver = null
        startActivity(ReopenActivity.insteadOfThisProcess(this))
    }

    override fun onWebViewCreate(webView: WebView) {
        page = webView
        webView.setBackgroundColor(Color.TRANSPARENT) // the window's colour shows until the first frame, not white
        keepOwnColours(webView)
        keepClearOfSystemBars()
        onBackPressedDispatcher.addCallback(this, back)
    }

    /** In dark mode Android, and Xiaomi's version of it, would repaint a light theme's page as a dark one. */
    @Suppress("DEPRECATION")
    private fun keepOwnColours(webView: WebView) {
        if (Build.VERSION.SDK_INT < Build.VERSION_CODES.Q) return
        window.decorView.isForceDarkAllowed = false
        webView.isForceDarkAllowed = false
        if (Build.VERSION.SDK_INT < Build.VERSION_CODES.TIRAMISU) {
            webView.settings.forceDark = WebSettings.FORCE_DARK_OFF
        }
    }

    /**
     * Targeting API 35 and up draws the app edge to edge (sdk_level.py): the page is padded clear of the system bars, a
     * display cutout and the keyboard, which no longer resizes the window.
     */
    private fun keepClearOfSystemBars() {
        val content = findViewById<View>(android.R.id.content)
        ViewCompat.setOnApplyWindowInsetsListener(content) { view, insets ->
            val kinds = WindowInsetsCompat.Type.systemBars() or WindowInsetsCompat.Type.displayCutout() or
                WindowInsetsCompat.Type.ime()
            val clear = insets.getInsets(kinds)
            view.setPadding(clear.left, clear.top, clear.right, clear.bottom)
            WindowInsetsCompat.CONSUMED
        }
        paintBars()
    }

    /**
     * The window and its bars in the theme's colour, else in the phone's mode (build.py's colours), with icons that read
     * on it. Before Android 15
     * the bars have a colour of their own; before Android 8 the navigation buttons are always white, so it stays black.
     */
    @Suppress("DEPRECATION")
    private fun paintBars() {
        val theme = getPreferences(MODE_PRIVATE)
        val own = theme.contains(BARS_COLOUR)
        val colour = if (own) theme.getInt(BARS_COLOUR, 0) else ContextCompat.getColor(this, R.color.renar_window)
        val dark = if (own) !theme.getBoolean(BARS_LIGHT, false) else isDark(resources.configuration)
        window.setBackgroundDrawable(ColorDrawable(colour))
        if (Build.VERSION.SDK_INT in Build.VERSION_CODES.O until Build.VERSION_CODES.VANILLA_ICE_CREAM) {
            window.statusBarColor = colour
            window.navigationBarColor = colour
        }
        val bars = WindowCompat.getInsetsController(window, window.decorView)
        bars.isAppearanceLightStatusBars = !dark
        bars.isAppearanceLightNavigationBars = !dark
    }

    /**
     * Paints the bars in the theme's `colour` ("#rrggbb"), now and at every start, and the next splash
     * (SplashTheme.kt); null follows the phone's mode.
     */
    @Keep
    fun setBars(colour: String?, light: Boolean) = runOnUiThread {
        getPreferences(MODE_PRIVATE).edit().apply {
            if (colour == null) clear() else putInt(BARS_COLOUR, Color.parseColor(colour)).putBoolean(BARS_LIGHT, light)
        }.apply()
        paintBars()
        SplashTheme.follow(this, colour)
    }

    /** Asks the page, which answers at once: "exit" leaves the app, anything else stays. */
    private val back = object : OnBackPressedCallback(true) {
        override fun handleOnBackPressed() {
            val view = page
            if (view == null) {
                moveTaskToBack(true)
                return
            }
            view.evaluateJavascript("window.renarBack ? window.renarBack() : 'exit'") { answer ->
                if (answer == "\"exit\"") moveTaskToBack(true)
            }
        }
    }

    override fun onConfigurationChanged(newConfig: Configuration) {
        super.onConfigurationChanged(newConfig)
        paintBars()
        // in the background only `newConfig` knows the new mode, not the activity's own resources
        LauncherIcon.follow(this, isDark(newConfig))
    }

    private fun isDark(config: Configuration): Boolean =
        (config.uiMode and Configuration.UI_MODE_NIGHT_MASK) == Configuration.UI_MODE_NIGHT_YES

    override fun onDestroy() {
        super.onDestroy() // without tao's teardown, which aborts the app's threads (activity.py takes it out)
        reads.shutdownNow()
        if (!runsApp) return
        appShown = false
        // Later, not here: Android would never hear that the activity is destroyed, and a second later it ends the app
        // by name, which by then can be the app opened again.
        val next = handingOver
        if (next == null) {
            ending.postDelayed({ Process.killProcess(Process.myPid()) }, END_DELAY_MS)
        } else {
            ending.removeCallbacks(next)
            ending.post(next)
        }
    }

    /**
     * The answer to the request `id`: what came (where the copy of a file is and, on the next line, its name; a barcode),
     * or why it failed. Both null when the person closed it.
     */
    private external fun answer(id: Long, text: String?, error: String?)

    /** The request waiting for the picker, and the most bytes it takes. */
    private var picking: Pair<Long, Int>? = null
    private val picker = registerForActivityResult(ActivityResultContracts.OpenDocument()) { uri -> picked(uri) }

    /** Reads a picked file, and writes a saved one, off the UI thread. */
    private val reads = Executors.newSingleThreadExecutor()

    private val saver = DocumentSaver(this, reads) { id, document, error -> answer(id, document, error) }

    /** Lets the reader choose where a copy of the app's file at `path` goes, with `name` suggested. */
    @Keep
    fun saveFile(id: Long, path: String, name: String, mime: String) = runOnUiThread {
        saver.save(id, path, name, mime)
    }

    /** Opens the document picker for the comma-separated MIME types `mimes`, for a file of at most `limit` bytes. */
    @Keep
    fun pickFile(id: Long, mimes: String, limit: Int) = runOnUiThread {
        picking?.let { (earlier, _) -> answer(earlier, null, null) }
        picking = id to limit
        try {
            picker.launch(mimes.split(',').toTypedArray())
        } catch (e: ActivityNotFoundException) {
            picking = null
            answer(id, null, "no app picks files: ${e.message}")
        }
    }

    private fun picked(uri: Uri?) {
        val (id, limit) = picking ?: return
        picking = null
        if (uri == null) {
            answer(id, null, null)
            return
        }
        reads.execute { read(id, uri, limit) }
    }

    /** Deletes the copies nobody read: the app was ended before, or the screen that asked was gone. */
    private fun forgetPicked() {
        File(cacheDir, PICKED_FOLDER).listFiles()?.forEach { it.delete() }
    }

    /** Copies the file to the cache folder, where Rust reads and deletes it: the largest ones don't fit in Java's memory. */
    private fun read(id: Long, uri: Uri, limit: Int) {
        forgetPicked()
        val folder = File(cacheDir, PICKED_FOLDER)
        val copy = File(folder, id.toString())
        try {
            if (!folder.isDirectory && !folder.mkdirs()) throw IOException("couldn't make $folder")
            contentResolver.openInputStream(uri)?.use { copyAtMost(it, copy, limit) }
                ?: throw IOException("the file couldn't be opened")
        } catch (e: Exception) { // a provider is another app: it can throw anything
            Log.e(TAG, "the picked file couldn't be read", e)
            copy.delete()
            answer(id, null, e.toString())
            return
        }
        answer(id, "${copy.path}\n${displayName(uri)}", null)
    }

    /** Writes `input` to `copy`, stopping soon after `limit` bytes, so Rust sees a file over it without all of it being copied. */
    private fun copyAtMost(input: InputStream, copy: File, limit: Int) = copy.outputStream().use { out ->
        val buffer = ByteArray(64 * 1024)
        var written = 0L
        while (written <= limit) {
            val read = input.read(buffer)
            if (read < 0) break
            out.write(buffer, 0, read)
            written += read
        }
    }

    /** The file's name, or one made up when its provider doesn't tell it. */
    private fun displayName(uri: Uri): String {
        val told = try {
            contentResolver.query(uri, arrayOf(OpenableColumns.DISPLAY_NAME), null, null, null)?.use { cursor ->
                if (cursor.moveToFirst()) cursor.getString(0) else null
            }
        } catch (e: Exception) { // a provider is another app: it can throw anything
            Log.w(TAG, "the picked file's name isn't known", e)
            null
        }
        return told ?: uri.lastPathSegment ?: "file"
    }

    /**
     * Opens the share sheet on `bytes` as the file `name`, on `text`, or on both. The file lives in the cache folder and is handed on through the
     * app's FileProvider, so it never lands in the gallery. Throws when it can't be written.
     */
    @Keep
    fun share(name: String?, mime: String, bytes: ByteArray?, text: String?) {
        val uri = if (name != null && bytes != null) sharedFile(name, bytes) else null
        val send = Intent(Intent.ACTION_SEND).apply {
            type = if (uri == null) "text/plain" else mime
            text?.let { putExtra(Intent.EXTRA_TEXT, it) }
            uri?.let {
                putExtra(Intent.EXTRA_STREAM, it)
                clipData = ClipData.newRawUri(name, it)
                addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
            }
        }
        startActivity(Intent.createChooser(send, null))
    }

    /** Writes `bytes` as the file `name` in the cache folder, and answers the address other apps read it at. */
    private fun sharedFile(name: String, bytes: ByteArray): Uri {
        val folder = File(cacheDir, SHARED_FOLDER)
        folder.listFiles()?.forEach { it.delete() } // only the latest share is kept
        if (!folder.isDirectory && !folder.mkdirs()) throw IOException("couldn't make $folder")
        val file = File(folder, name)
        try {
            file.writeBytes(bytes)
        } catch (e: IOException) {
            file.delete()
            throw e
        }
        return FileProvider.getUriForFile(this, "$packageName.files", file)
    }

    /** The text on the clipboard, or null when it holds none. */
    @Keep
    fun copiedText(): String? {
        val clip = getSystemService(ClipboardManager::class.java).primaryClip ?: return null
        return if (clip.itemCount > 0) clip.getItemAt(0).coerceToText(this)?.toString() else null
    }

    /** The address on renar.app the app was last opened with (LinkActivity.kt), once. */
    @Keep
    fun takeOpenedLink(): String? = LinkActivity.take(this)

    private var scanning: Long? = null
    private val scanner = registerForActivityResult(ActivityResultContracts.StartActivityForResult()) { result ->
        val id = scanning
        scanning = null
        val error = result.data?.getStringExtra(ScanActivity.ERROR)
        if (id != null) answer(id, result.data?.getStringExtra(ScanActivity.CODE), error)
    }

    /** Opens the barcode camera (ScanActivity.kt) with its words and colours, `look` as JSON. */
    @Keep
    fun scanBarcode(id: Long, look: String) = runOnUiThread {
        scanning?.let { answer(it, null, null) }
        scanning = id
        scanner.launch(Intent(this, ScanActivity::class.java).putExtra(ScanActivity.LOOK, look))
    }

    /** Hands the verified update at `path` to Android: "started", "needs_permission" or "error:<why>". */
    @Keep
    fun installApk(path: String): String = UpdateInstaller(this).install(path)

    /** The build number Android knows this copy by; 0 when it can't be read. */
    @Keep
    fun installedBuild(): Long = UpdateInstaller.installedBuild(this)

    /**
     * An install question asked for while the reader was in another app opens now, a missed change of mode shows, and the
     * page hears of an opened link (crates/ui/workspace/src/returns.rs); one that isn't up yet asks by itself.
     */
    override fun onResume() {
        super.onResume()
        if (!runsApp) return
        LauncherIcon.follow(this, isDark(resources.configuration))
        UpdateInstaller.showWaiting(this)
        if (LinkActivity.isWaiting(this)) page?.evaluateJavascript(LINK_OPENED, null)
    }

    @Keep
    fun secretSave(name: String, value: String) = SecretVault(this).save(name, value)

    @Keep
    fun secretLoad(name: String): String? = SecretVault(this).load(name)

    @Keep
    fun secretForget(name: String) = SecretVault(this).forget(name)

    /** The Flet app's session token, out of what its files held (crates/platform/settings/src/flet/phone.rs). */
    @Keep
    fun oldSessionOpen(wrappedKey: String, sealed: String): String = OldSession(this).open(wrappedKey, sealed)

    @Keep
    fun oldSessionForgetKeys() = OldSession(this).forgetKeys()

    private companion object {
        const val TAG = "renar"
        const val SHARED_FOLDER = "shared"
        const val PICKED_FOLDER = "picked"
        const val LINK_OPENED = "window.dispatchEvent(new Event('renar-link'))"
        const val BARS_COLOUR = "bars_colour"
        const val BARS_LIGHT = "bars_light"

        /** From the activity's end to the process's: longer than Android takes to note the destroyed activity. */
        const val END_DELAY_MS = 3_000L

        /** The longest an activity that runs no app waits for the one that did to be destroyed. */
        const val HAND_OVER_TIMEOUT_MS = 1_500L

        /** Whether the activity that ran the app in this process is still there. */
        @Volatile
        var appShown = false

        /** What opens the app in a new process, while it waits for that. */
        @Volatile
        var handingOver: Runnable? = null

        /** Whether an activity has already run the app in this process. */
        var processUsed = false

        /** Holds the process's end while it waits. */
        val ending = Handler(Looper.getMainLooper())
    }
}
