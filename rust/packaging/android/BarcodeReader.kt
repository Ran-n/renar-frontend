/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/24 21:54:42.311200
+ Revised: 	2026/12/24 23:00:54.467800
*/

// Reads EAN-13 codes out of the camera's frames (ScanActivity.kt), with ZXing.
//
// ZXing reads along the rows of a picture. A phone held upright gets its frames lying on their side, so each frame is
// read as it comes and again turned a quarter: that covers the phone upright or sideways, and the book as well.
package dev.dioxus.main

import androidx.camera.core.ImageAnalysis
import androidx.camera.core.ImageProxy
import com.google.zxing.BarcodeFormat
import com.google.zxing.BinaryBitmap
import com.google.zxing.DecodeHintType
import com.google.zxing.MultiFormatReader
import com.google.zxing.PlanarYUVLuminanceSource
import com.google.zxing.ReaderException
import com.google.zxing.common.HybridBinarizer

/** A picture in shades of grey, a byte per point, row after row. */
class Grey(val width: Int, val height: Int, private val points: ByteArray) {
    fun turned(): Grey {
        val out = ByteArray(points.size)
        for (y in 0 until height) {
            for (x in 0 until width) out[x * height + (height - 1 - y)] = points[y * width + x]
        }
        return Grey(height, width, out)
    }

    fun bitmap() = BinaryBitmap(
        HybridBinarizer(PlanarYUVLuminanceSource(points, width, height, 0, 0, width, height, false)),
    )
}

class BarcodeReader(private val found: (String) -> Unit) : ImageAnalysis.Analyzer {
    private val reader = MultiFormatReader().apply {
        setHints(mapOf(
            DecodeHintType.POSSIBLE_FORMATS to listOf(BarcodeFormat.EAN_13),
            DecodeHintType.TRY_HARDER to true,
        ))
    }

    override fun analyze(image: ImageProxy) = image.use {
        val frame = brightness(it)
        val code = read(frame) ?: read(frame.turned())
        if (code != null) found(code)
    }

    private fun read(picture: Grey): String? = try {
        reader.decodeWithState(picture.bitmap()).text
    } catch (_: ReaderException) {
        null // no code that can be read in this frame: the next one is on its way
    } finally {
        reader.reset()
    }

    /** The first plane of the camera's YUV, which is all a barcode needs, without the padding at the end of its rows. */
    private fun brightness(image: ImageProxy): Grey {
        val plane = image.planes[0]
        val points = ByteArray(image.width * image.height)
        for (y in 0 until image.height) {
            plane.buffer.position(y * plane.rowStride)
            plane.buffer.get(points, y * image.width, image.width)
        }
        return Grey(image.width, image.height, points)
    }
}
