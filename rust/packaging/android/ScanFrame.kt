/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/24 21:54:42.339280
+ Revised: 	2026/12/24 23:00:22.840515
*/

// What the barcode camera draws over the picture (ScanActivity.kt): the dimmed surroundings with a clear window and a
// sweeping line, the title with the close and light buttons, the hint under the window, and the way to typing.
package dev.dioxus.main

import android.animation.ValueAnimator
import android.annotation.SuppressLint
import android.content.Context
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.Paint
import android.graphics.Path
import android.graphics.RectF
import android.graphics.drawable.GradientDrawable
import android.view.Gravity
import android.view.View
import android.view.animation.AccelerateDecelerateInterpolator
import android.widget.Button
import android.widget.FrameLayout
import android.widget.TextView
import androidx.core.graphics.PathParser
import androidx.core.view.ViewCompat
import androidx.core.view.WindowInsetsCompat
import org.json.JSONObject

@SuppressLint("ViewConstructor") // made in code only
class ScanFrame(
    context: Context,
    private val look: JSONObject,
    onClose: () -> Unit,
    onType: () -> Unit,
    private val onLight: (Boolean) -> Unit,
) : FrameLayout(context) {
    private val window = RectF()
    private val accent = colour("accent", Color.WHITE)
    private val close = IconButton(context, CLOSE, look.optString("close"), onClose)
    private val light = IconButton(context, LIGHT, look.optString("light"), ::switchLight)
    private val title = words(look.optString("title"), 18f)
    private val message = words(look.optString("reason"), 15f)
    private val type = words(look.optString("type_isbn"), 15f)
    private var lightOn = false
    private var sweep = 0.5f
    private val sweeping = ValueAnimator.ofFloat(0f, 1f).apply {
        duration = 1_800
        repeatCount = ValueAnimator.INFINITE
        repeatMode = ValueAnimator.REVERSE
        interpolator = AccelerateDecelerateInterpolator()
        addUpdateListener { sweep = it.animatedValue as Float; invalidate() }
    }

    init {
        setWillNotDraw(false)
        light.visibility = INVISIBLE // until the camera says it has one
        message.background = panel(DIM, 12f, null)
        message.accessibilityLiveRegion = ACCESSIBILITY_LIVE_REGION_POLITE
        type.background = panel(DIM, 24f, OUTLINE)
        type.isClickable = true
        type.isFocusable = true
        type.setOnClickListener { onType() }
        listOf(close, light, title, message, type).forEach { addView(it, LayoutParams(WRAP, WRAP)) }
        ViewCompat.setOnApplyWindowInsetsListener(this) { _, insets ->
            val bars = insets.getInsets(WindowInsetsCompat.Type.systemBars() or WindowInsetsCompat.Type.displayCutout())
            setPadding(bars.left, bars.top, bars.right, bars.bottom)
            insets
        }
    }

    /** The camera is open: the hint takes the place of why it is needed, and its light button shows if it has one. */
    fun ready(hasLight: Boolean) {
        message.text = look.optString("hint")
        if (hasLight) light.visibility = VISIBLE
    }

    /** Says that what the camera sees isn't a book's barcode. */
    fun warn() {
        message.text = look.optString("not_book")
        message.setTextColor(colour("on_error", Color.WHITE))
        message.background = panel(colour("error", Color.RED), 12f, null)
    }

    private fun switchLight() {
        lightOn = !lightOn
        light.isSelected = lightOn
        light.colour = if (lightOn) accent else Color.WHITE
        onLight(lightOn)
    }

    override fun onAttachedToWindow() {
        super.onAttachedToWindow()
        if (ValueAnimator.areAnimatorsEnabled()) sweeping.start()
    }

    override fun onDetachedFromWindow() {
        sweeping.cancel()
        super.onDetachedFromWindow()
    }

    /** The window sits a little above the middle, so the hint and the button fit below; held sideways, height rules. */
    override fun onLayout(changed: Boolean, left: Int, top: Int, right: Int, bottom: Int) {
        val across = minOf((width * 0.8f).coerceIn(dp(200f), dp(360f)), height * 0.45f / SHAPE)
        val middle = height * 0.42f
        window.set((width - across) / 2, middle - across * SHAPE / 2, (width + across) / 2, middle + across * SHAPE / 2)
        val edge = dp(8f).toInt()
        val bar = paddingTop + edge
        place(close, paddingLeft + edge, bar)
        place(light, width - paddingRight - edge - light.measuredWidth, bar)
        place(title, (width - title.measuredWidth) / 2, bar + (close.measuredHeight - title.measuredHeight) / 2)
        place(message, (width - message.measuredWidth) / 2, (window.bottom + dp(24f)).toInt())
        val sideways = width > height
        val typeLeft = if (sideways) width - paddingRight - type.measuredWidth - 3 * edge else (width - type.measuredWidth) / 2
        place(type, typeLeft, height - paddingBottom - type.measuredHeight - dp(24f).toInt())
    }

    override fun onMeasure(widthMeasureSpec: Int, heightMeasureSpec: Int) {
        val room = MeasureSpec.getSize(widthMeasureSpec) - paddingLeft - paddingRight
        title.maxWidth = room - dp(2 * 64f).toInt()
        message.maxWidth = room - dp(2 * 24f).toInt()
        type.maxWidth = message.maxWidth
        super.onMeasure(widthMeasureSpec, heightMeasureSpec)
    }

    private fun place(view: View, x: Int, y: Int) = view.layout(x, y, x + view.measuredWidth, y + view.measuredHeight)

    private val hole = Path()
    private val dim = Paint(Paint.ANTI_ALIAS_FLAG).apply { color = 0x99000000.toInt() }
    private val line = Paint(Paint.ANTI_ALIAS_FLAG).apply { strokeCap = Paint.Cap.ROUND }

    override fun onDraw(canvas: Canvas) {
        val radius = dp(20f)
        hole.reset()
        hole.fillType = Path.FillType.EVEN_ODD
        hole.addRect(0f, 0f, width.toFloat(), height.toFloat(), Path.Direction.CW)
        hole.addRoundRect(window, radius, radius, Path.Direction.CW)
        canvas.drawPath(hole, dim)
        line.style = Paint.Style.STROKE
        line.color = accent
        line.strokeWidth = dp(3f)
        canvas.drawRoundRect(window, radius, radius, line)
        val inset = dp(14f)
        val y = window.top + inset + (window.height() - 2 * inset) * sweep
        line.strokeWidth = dp(2f)
        canvas.drawLine(window.left + inset, y, window.right - inset, y, line)
    }

    private fun words(text: String, size: Float) = TextView(context).apply {
        this.text = text
        textSize = size
        gravity = Gravity.CENTER
        setTextColor(Color.WHITE)
        val across = dp(16f).toInt()
        val down = dp(12f).toInt()
        setPadding(across, down, across, down)
    }

    private fun panel(fill: Int, corner: Float, outline: Int?) = GradientDrawable().apply {
        setColor(fill)
        cornerRadius = dp(corner)
        outline?.let { setStroke(dp(1f).toInt(), it) }
    }

    private fun colour(name: String, otherwise: Int): Int =
        look.optString(name).ifEmpty { null }?.let(Color::parseColor) ?: otherwise

    private fun dp(value: Float): Float = value * resources.displayMetrics.density

    private companion object {
        // Material's "close" and "flashlight on", on a 24 by 24 grid
        const val CLOSE = "M19,6.41L17.59,5 12,10.59 6.41,5 5,6.41 10.59,12 5,17.59 6.41,19 12,13.41 17.59,19 19,17.59 13.41,12z"
        const val LIGHT = "M6,2h12v3H6zM6,7v1l2,3v11h8V11l2,-3V7zM12,15.5a1.5,1.5 0 1,1 0,-3a1.5,1.5 0 0,1 0,3z"
        const val WRAP = LayoutParams.WRAP_CONTENT
        const val SHAPE = 0.58f // height over width: a little taller than a printed barcode
        const val DIM = 0x8A000000.toInt()
        const val OUTLINE = 0x8AFFFFFF.toInt()
    }
}

/** A button of 48dp with the 24dp icon `path` in its middle, read out as `name`. */
@SuppressLint("ViewConstructor") // made in code only
private class IconButton(context: Context, path: String, name: String, press: () -> Unit) : View(context) {
    private val icon = PathParser.createPathFromPathData(path)
    private val paint = Paint(Paint.ANTI_ALIAS_FLAG).apply { color = Color.WHITE }
    private val unit = resources.displayMetrics.density

    var colour: Int
        get() = paint.color
        set(value) {
            paint.color = value
            invalidate()
        }

    init {
        icon.fillType = Path.FillType.EVEN_ODD
        contentDescription = name
        isClickable = true
        isFocusable = true
        setOnClickListener { press() }
    }

    override fun getAccessibilityClassName(): CharSequence = Button::class.java.name

    override fun onMeasure(widthMeasureSpec: Int, heightMeasureSpec: Int) =
        setMeasuredDimension((48 * unit).toInt(), (48 * unit).toInt())

    override fun onDraw(canvas: Canvas) {
        canvas.translate(12 * unit, 12 * unit)
        canvas.scale(unit, unit)
        canvas.drawPath(icon, paint)
    }
}
