package com.breren.flet_apk_installer

import androidx.core.content.FileProvider

/**
 * Distinct FileProvider class for the updater's content:// URIs. The host
 * Flet app already declares androidx.core.content.FileProvider, and Android's
 * manifest merger treats two providers with the same class name as one,
 * failing the build on their differing authorities.
 */
class ApkFileProvider : FileProvider()
