/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/13 11:50:34.011002
+ Revised: 	2026/12/13 22:00:58.812683
*/

import 'dart:convert';

import 'package:flutter/material.dart';
import 'package:shared_preferences/shared_preferences.dart';

import 'boot_themes.dart';

/// What the boot screen paints: the theme's brightness, background and accent (null accent: the neutral grey), and the
/// native splash style of the same look, which paints the activity window behind the app.
typedef BootLook = ({bool isLight, Color bg, Color? accent, String style});

/// The saved look this process last read (null until the first read ends). Flet's boot overlay can be built a second
/// time before the first screen is up, and the new screen state starts from the OS's signed-out guess. It used to paint
/// that guess (Gruvbox soft or light) for the frames its own preferences read took, the flash on the cold start (TODO
/// 60 (a)). A screen built again now starts from the look already on show.
BootLook? lastReadBootLook;

BootLook bootLookOf(BootThemeSplash splash) => (
      isLight: splash.isLight,
      bg: Color(splash.bg),
      accent: splash.accent == null ? null : Color(splash.accent!),
      style: splash.style,
    );

/// The saved look: a custom theme (its JSON says the mode and the seed colour, and always gets the fallback background,
/// as the app's own splash does), else the named built-in theme. With neither, the look the app's first screen had last
/// time: following the OS (signed out; also a first launch, which has no record) or the default.
BootLook savedBootLook(SharedPreferences prefs) {
  final customRaw = prefs.getString(kCustomThemeKey);
  if (customRaw != null) {
    try {
      final custom = jsonDecode(customRaw) as Map<String, dynamic>;
      final isLight = custom['mode'] == 'light';
      final seed = custom['seed_color'];
      return (
        isLight: isLight,
        bg: Color(isLight ? kFallbackBgLight : kFallbackBgDark),
        accent: (seed is String && seed.startsWith('#')) ? _colorFromHex(seed) : null,
        style: isLight ? kCustomSplashStyleLight : kCustomSplashStyleDark,
      );
    } catch (e) {
      debugPrint('could not read the saved custom theme for the boot screen: $e');
      rethrow;
    }
  }
  final name = prefs.getString(kThemeKey);
  if (name != null) {
    return bootLookOf(kBootThemes[name] ?? kBootThemes[kDefaultThemeName]!);
  }
  if (prefs.getBool(kBootFollowsOsKey) ?? true) {
    return signedOutBootLook();
  }
  return bootLookOf(kBootThemes[kDefaultThemeName]!);
}

/// The signed-out look for the OS's brightness, as the sign-in screen paints it.
BootLook signedOutBootLook() {
  final brightness = WidgetsBinding.instance.platformDispatcher.platformBrightness;
  return bootLookOf(brightness == Brightness.light ? kSignedOutLight : kSignedOutDark);
}

Color _colorFromHex(String hex) {
  final digits = hex.startsWith('#') ? hex.substring(1) : hex;
  return Color(int.parse('FF$digits', radix: 16));
}
