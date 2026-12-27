/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/24 21:32:08.216002
+ Revised: 	2026/12/27 20:18:02.854368
*/

// Renar's secrets on Android, copied beside MainActivity.kt by build.py. Each is encrypted with an AES/GCM key that never
// leaves Android's keystore; the result (a 12-byte IV, then the data) is a file in the no-backup folder, so neither a
// backup nor a move to another phone carries it. Every failure throws, and the Rust side (platform/vault) reports it.
package dev.dioxus.main

import android.content.Context
import android.security.keystore.KeyGenParameterSpec
import android.security.keystore.KeyProperties
import java.io.File
import java.io.FileOutputStream
import java.io.IOException
import java.security.KeyStore
import javax.crypto.Cipher
import javax.crypto.KeyGenerator
import javax.crypto.SecretKey
import javax.crypto.spec.GCMParameterSpec

class SecretVault(private val context: Context) {
    /** Stores `value` as the secret `name`, replacing any stored one. */
    fun save(name: String, value: String) {
        val file = fileFor(name)
        val cipher = Cipher.getInstance(TRANSFORMATION)
        cipher.init(Cipher.ENCRYPT_MODE, key())
        val sealed = cipher.iv + cipher.doFinal(value.toByteArray(Charsets.UTF_8))
        file.parentFile?.mkdirs()
        val temporary = File(file.parentFile, "${file.name}.tmp")
        try {
            // on the disk before it takes the old one's place: a phone that dies then keeps one of the two whole
            FileOutputStream(temporary).use { out ->
                out.write(sealed)
                out.fd.sync()
            }
            if (!temporary.renameTo(file)) throw IOException("the secret $name couldn't be replaced")
        } finally {
            temporary.delete() // gone already once it was renamed; a failed write leaves nothing behind
        }
    }

    /** The stored secret, or null when there is none. Throws when a stored secret can't be opened. */
    fun load(name: String): String? {
        val file = fileFor(name)
        if (!file.exists()) return null
        val sealed = file.readBytes()
        if (sealed.size <= IV_BYTES) throw IOException("the secret $name is damaged")
        val cipher = Cipher.getInstance(TRANSFORMATION)
        cipher.init(Cipher.DECRYPT_MODE, key(), GCMParameterSpec(TAG_BITS, sealed.copyOfRange(0, IV_BYTES)))
        return String(cipher.doFinal(sealed.copyOfRange(IV_BYTES, sealed.size)), Charsets.UTF_8)
    }

    /** Removes the secret `name`; none stored is not an error. */
    fun forget(name: String) {
        val file = fileFor(name)
        if (file.exists() && !file.delete()) throw IOException("the secret $name couldn't be removed")
    }

    private fun fileFor(name: String): File {
        require(NAME.matches(name)) { "not a secret name: $name" }
        return File(context.noBackupFilesDir, "$FOLDER/$name.bin")
    }

    /** The Keystore's key, made on first use. */
    private fun key(): SecretKey {
        val store = KeyStore.getInstance(KEYSTORE).apply { load(null) }
        (store.getKey(ALIAS, null) as? SecretKey)?.let { return it }
        val generator = KeyGenerator.getInstance(KeyProperties.KEY_ALGORITHM_AES, KEYSTORE)
        generator.init(
            KeyGenParameterSpec.Builder(ALIAS, KeyProperties.PURPOSE_ENCRYPT or KeyProperties.PURPOSE_DECRYPT)
                .setBlockModes(KeyProperties.BLOCK_MODE_GCM)
                .setEncryptionPaddings(KeyProperties.ENCRYPTION_PADDING_NONE)
                .setKeySize(KEY_BITS)
                .build(),
        )
        return generator.generateKey()
    }

    private companion object {
        const val KEYSTORE = "AndroidKeyStore"
        const val ALIAS = "renar.secrets"
        const val TRANSFORMATION = "AES/GCM/NoPadding"
        const val FOLDER = "secrets"
        const val KEY_BITS = 256
        const val TAG_BITS = 128
        const val IV_BYTES = 12
        val NAME = Regex("[A-Za-z0-9_.-]{1,64}")
    }
}
