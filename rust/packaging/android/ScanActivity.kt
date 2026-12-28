/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/24 21:54:42.282922
+ Revised: 	2026/12/28 19:22:32.124457
*/

// The barcode camera (MainActivity.scanBarcode): full screen, reading EAN-13 codes until one is a book's (978 or 979).
// It answers with that ISBN-13, "type" when the person would rather type it, "denied" when the camera is refused, an
// error, or nothing when closed. CameraX shows the camera and ZXing reads it; both release it with the activity.
package dev.dioxus.main

import android.Manifest
import android.content.Intent
import android.content.pm.PackageManager
import android.graphics.Color
import android.os.Build
import android.os.Bundle
import android.util.Log
import android.util.Size
import android.view.HapticFeedbackConstants
import android.view.ViewGroup.LayoutParams.MATCH_PARENT
import android.widget.FrameLayout
import androidx.activity.SystemBarStyle
import androidx.activity.enableEdgeToEdge
import androidx.activity.result.contract.ActivityResultContracts
import androidx.appcompat.app.AppCompatActivity
import androidx.camera.core.Camera
import androidx.camera.core.CameraSelector
import androidx.camera.core.ImageAnalysis
import androidx.camera.core.Preview
import androidx.camera.core.resolutionselector.ResolutionSelector
import androidx.camera.core.resolutionselector.ResolutionStrategy
import androidx.camera.lifecycle.ProcessCameraProvider
import androidx.camera.view.PreviewView
import androidx.core.content.ContextCompat
import java.util.concurrent.Executors
import org.json.JSONObject

class ScanActivity : AppCompatActivity() {
    private val analysis = Executors.newSingleThreadExecutor()
    private lateinit var preview: PreviewView
    private lateinit var frame: ScanFrame
    private var camera: Camera? = null
    private var answered = false
    private var otherSince = 0L

    private val permission = registerForActivityResult(ActivityResultContracts.RequestPermission()) { granted ->
        if (granted) open() else answer(DENIED)
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        enableEdgeToEdge(SystemBarStyle.dark(Color.TRANSPARENT), SystemBarStyle.dark(Color.TRANSPARENT))
        preview = PreviewView(this)
        frame = ScanFrame(
            this,
            JSONObject(intent.getStringExtra(LOOK) ?: "{}"),
            onClose = { finish() },
            onType = { answer(TYPE) },
            onLight = { on -> camera?.cameraControl?.enableTorch(on) },
        )
        setContentView(FrameLayout(this).apply {
            setBackgroundColor(Color.BLACK)
            // already dark: a phone that forces dark mode would muddy its colours
            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q) isForceDarkAllowed = false
            addView(preview, MATCH_PARENT, MATCH_PARENT)
            addView(frame, MATCH_PARENT, MATCH_PARENT)
        })
        val allowed = ContextCompat.checkSelfPermission(this, Manifest.permission.CAMERA)
        if (allowed == PackageManager.PERMISSION_GRANTED) {
            open()
        } else if (savedInstanceState == null) {
            // turning the phone makes this screen again with the question still open: a second one would count as refused
            permission.launch(Manifest.permission.CAMERA)
        }
    }

    private fun open() {
        val starting = ProcessCameraProvider.getInstance(this)
        starting.addListener({
            try {
                show(starting.get())
            } catch (e: Exception) { // no camera, or one another app holds: each phone throws its own kind
                Log.e(TAG, "the camera couldn't be opened", e)
                fail(e.toString())
            }
        }, ContextCompat.getMainExecutor(this))
    }

    private fun show(cameras: ProcessCameraProvider) {
        if (isDestroyed) return
        val shown = Preview.Builder().build().also { it.surfaceProvider = preview.surfaceProvider }
        val read = ImageAnalysis.Builder()
            .setBackpressureStrategy(ImageAnalysis.STRATEGY_KEEP_ONLY_LATEST)
            .setResolutionSelector(ResolutionSelector.Builder().setResolutionStrategy(FINE).build())
            .build()
        read.setAnalyzer(analysis, BarcodeReader { code -> runOnUiThread { found(code) } })
        val opened = cameras.bindToLifecycle(this, CameraSelector.DEFAULT_BACK_CAMERA, shown, read)
        camera = opened
        frame.ready(hasLight = opened.cameraInfo.hasFlashUnit())
    }

    /** A book's code ends the scan; after three seconds of only other codes, the screen says so. */
    private fun found(code: String) {
        if (code.startsWith("978") || code.startsWith("979")) {
            frame.performHapticFeedback(HapticFeedbackConstants.LONG_PRESS)
            answer(code)
            return
        }
        val now = System.currentTimeMillis()
        if (otherSince == 0L) otherSince = now
        if (now - otherSince > OTHER_CODE_MS) frame.warn()
    }

    private fun answer(code: String) = end(Intent().putExtra(CODE, code))

    private fun fail(why: String) = end(Intent().putExtra(ERROR, why))

    private fun end(result: Intent) {
        if (answered) return
        answered = true
        setResult(RESULT_OK, result)
        finish()
    }

    override fun onDestroy() {
        super.onDestroy()
        analysis.shutdown()
    }

    companion object {
        const val LOOK = "look"
        const val CODE = "code"
        const val ERROR = "error"
        // the default 640 by 480 is too coarse for a small code held at arm's length
        private val FINE = ResolutionStrategy(
            Size(1280, 720), ResolutionStrategy.FALLBACK_RULE_CLOSEST_HIGHER_THEN_LOWER,
        )
        private const val TYPE = "type"
        private const val DENIED = "denied"
        private const val OTHER_CODE_MS = 3_000L
        private const val TAG = "renar"
    }
}
