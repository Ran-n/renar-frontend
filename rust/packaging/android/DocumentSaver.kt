/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 13:49:09.000080
+ Revised: 	2026/12/28 05:36:15.626937
*/

// "Save as", copied beside MainActivity.kt (activity.py) before Gradle runs: Android's create-document screen, where
// the reader chooses the folder and the name, and a copy of the app's file into the document it makes.
//
// It answers once the copy has ended: the document's address when it is there, nothing when the reader closed the
// screen, or why it failed. A document that couldn't be filled is deleted again, so no broken file stays behind; an
// older one that the reader chose to replace never is.
package dev.dioxus.main

import android.app.Activity
import android.content.ActivityNotFoundException
import android.content.Intent
import android.net.Uri
import android.provider.DocumentsContract
import android.provider.DocumentsContract.Document
import android.util.Log
import androidx.activity.ComponentActivity
import androidx.activity.result.contract.ActivityResultContracts
import java.io.File
import java.io.IOException
import java.util.concurrent.Executor

/** What to save: the request it answers, the app's own file, and when the reader was asked where it goes. */
private class Saving(val id: Long, val file: File) {
    val since = System.currentTimeMillis()
}

/**
 * Make it while `activity` is being made: Android takes no new screens to wait for later. `copies` runs the copying,
 * and `answer` gets the request's number, the document and the error.
 */
class DocumentSaver(
    private val activity: ComponentActivity,
    private val copies: Executor,
    private val answer: (Long, String?, String?) -> Unit,
) {
    private var saving: Saving? = null
    private val contract = ActivityResultContracts.StartActivityForResult()
    private val screen = activity.registerForActivityResult(contract) { result ->
        chosen(if (result.resultCode == Activity.RESULT_OK) result.data?.data else null)
    }

    /** Asks where the file at `path` goes, with `name` suggested. Call it on the UI thread. */
    fun save(id: Long, path: String, name: String, mime: String) {
        saving?.let { answer(it.id, null, null) }
        saving = Saving(id, File(path))
        val create = Intent(Intent.ACTION_CREATE_DOCUMENT)
            .addCategory(Intent.CATEGORY_OPENABLE)
            .setType(mime)
            .putExtra(Intent.EXTRA_TITLE, name)
        try {
            screen.launch(create)
        } catch (e: ActivityNotFoundException) {
            saving = null
            answer(id, null, "no app saves files: ${e.message}")
        }
    }

    private fun chosen(document: Uri?) {
        val asked = saving ?: return
        saving = null
        if (document == null) {
            answer(asked.id, null, null)
        } else {
            copies.execute { copy(asked, document) }
        }
    }

    private fun copy(asked: Saving, document: Uri) {
        val isNew = isNew(document, asked.since) // before opening it, which empties an older one
        try {
            // "wt": the reader can pick an older, longer file, whose end must not stay
            val out = activity.contentResolver.openOutputStream(document, "wt")
                ?: throw IOException("the document couldn't be opened")
            out.use { asked.file.inputStream().use { input -> input.copyTo(it) } }
        } catch (e: Exception) { // a provider is another app: it can throw anything
            Log.e(TAG, "the file couldn't be saved", e)
            if (isNew) discard(document)
            answer(asked.id, null, e.toString())
            return
        }
        answer(asked.id, document.toString(), null)
    }

    /** Whether Android's screen made `document` since then: empty and just written. No when its provider doesn't tell. */
    private fun isNew(document: Uri, since: Long): Boolean = try {
        val facts = arrayOf(Document.COLUMN_SIZE, Document.COLUMN_LAST_MODIFIED)
        activity.contentResolver.query(document, facts, null, null, null)?.use { cursor ->
            cursor.moveToFirst() && !cursor.isNull(0) && cursor.getLong(0) == 0L && !cursor.isNull(1) &&
                cursor.getLong(1) >= since - CLOCK_STEP_MS
        } ?: false
    } catch (e: Exception) {
        Log.w(TAG, "whether the document is new isn't known", e)
        false
    }

    private fun discard(document: Uri) {
        try {
            DocumentsContract.deleteDocument(activity.contentResolver, document)
        } catch (e: Exception) {
            Log.w(TAG, "the unfinished document couldn't be deleted", e)
        }
    }

    private companion object {
        const val TAG = "renar"

        /** The coarsest clock a memory card's files have. */
        const val CLOCK_STEP_MS = 2_000L
    }
}
