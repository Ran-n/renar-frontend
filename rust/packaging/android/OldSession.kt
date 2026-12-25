/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 13:42:18.743058
+ Revised: 	2026/12/25 13:43:19.791825
*/

// The Flet app's saved session, copied beside MainActivity.kt by activity.py. It was written by flutter_secure_storage
// (10.0.0 to 10.3.1, its default options): the token under AES/GCM, that AES key wrapped by an RSA key that never
// leaves Android's keystore. The Rust side (crates/platform/settings/src/flet/phone.rs) reads and deletes the files;
// this only uses the key. Every failure throws, with no part of the token in its message, and the Rust side reports it.
package dev.dioxus.main

import android.content.Context
import android.util.Base64
import java.io.IOException
import java.security.KeyStore
import java.security.PrivateKey
import java.security.spec.MGF1ParameterSpec
import javax.crypto.Cipher
import javax.crypto.spec.GCMParameterSpec
import javax.crypto.spec.OAEPParameterSpec
import javax.crypto.spec.PSource

class OldSession(context: Context) {
    private val alias = "${context.packageName}.FlutterSecureStoragePluginKeyOAEP"

    /** The token in `sealed` (a 12-byte IV, then the data), whose key is in `wrappedKey`; both are base64. */
    fun open(wrappedKey: String, sealed: String): String {
        val data = Base64.decode(sealed, Base64.DEFAULT)
        if (data.size <= IV_BYTES) throw IOException("the old session is damaged")
        val unwrapping = Cipher.getInstance("RSA/ECB/OAEPPadding", "AndroidKeyStoreBCWorkaround")
        // SHA-1 only for the mask: what the plugin used, and what the keystore pairs with SHA-256 by default
        val padding = OAEPParameterSpec("SHA-256", "MGF1", MGF1ParameterSpec.SHA1, PSource.PSpecified.DEFAULT)
        unwrapping.init(Cipher.UNWRAP_MODE, privateKey(), padding)
        val key = unwrapping.unwrap(Base64.decode(wrappedKey, Base64.DEFAULT), "AES", Cipher.SECRET_KEY)
        val cipher = Cipher.getInstance("AES/GCM/NoPadding")
        cipher.init(Cipher.DECRYPT_MODE, key, GCMParameterSpec(TAG_BITS, data, 0, IV_BYTES))
        return String(cipher.doFinal(data, IV_BYTES, data.size - IV_BYTES), Charsets.UTF_8)
    }

    /** Deletes the plugin's keys: the one above, and the one it made at every start to look for older data. */
    fun forgetKeys() {
        val store = keystore()
        for (name in listOf(alias, SEARCH_ALIAS)) if (store.containsAlias(name)) store.deleteEntry(name)
    }

    /** Only looked up, never made: a new key couldn't open anything. */
    private fun privateKey(): PrivateKey =
        keystore().getKey(alias, null) as? PrivateKey ?: throw IOException("the old session's key is gone")

    private fun keystore(): KeyStore = KeyStore.getInstance("AndroidKeyStore").apply { load(null) }

    private companion object {
        const val SEARCH_ALIAS = "_androidx_security_master_key_"
        const val TAG_BITS = 128
        const val IV_BYTES = 12
    }
}
