/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/02 18:59:01.804313
+ Revised: 	2026/12/02 22:47:37.962114
*/

import 'dart:convert';
import 'dart:math' as math;

import 'package:flet/flet.dart' show BootStatus, FletBootScreen;
import 'package:flutter/foundation.dart' show ValueListenable;
import 'package:flutter/material.dart';
import 'package:shared_preferences/shared_preferences.dart';

import 'boot_themes.dart';

/// Renar's boot screen: from the tap on the icon until the first screen. It paints the saved theme's background and
/// accent, and the pulsing mark over an indeterminate bar. A boot error goes to Flet's own error view.
class RenarBootScreen extends StatefulWidget {
  final ValueListenable<BootStatus> status;

  const RenarBootScreen({super.key, required this.status});

  @override
  State<RenarBootScreen> createState() => _RenarBootScreenState();
}

/// What the screen paints: the theme's brightness, background and accent (null accent: the neutral grey).
typedef _Look = ({bool isLight, Color bg, Color? accent});

_Look _lookOf(BootThemeSplash splash) => (
      isLight: splash.isLight,
      bg: Color(splash.bg),
      accent: splash.accent == null ? null : Color(splash.accent!),
    );

class _RenarBootScreenState extends State<RenarBootScreen> with SingleTickerProviderStateMixin {
  late final AnimationController _pulse;

  // A first launch's look until the saved one is read (the read is quick): signed out, following the OS.
  _Look _look = _signedOutLook();

  @override
  void initState() {
    super.initState();
    // The ticker only sets the repaint cadence; the breath's phase comes from the wall clock in _pulseScale().
    _pulse = AnimationController(vsync: this, duration: const Duration(milliseconds: 1800))..repeat();
    _loadSavedTheme();
  }

  @override
  void dispose() {
    _pulse.dispose();
    super.dispose();
  }

  Future<void> _loadSavedTheme() async {
    try {
      final prefs = await SharedPreferences.getInstance();
      final look = _savedLook(prefs);
      if (!mounted) return;
      setState(() => _look = look);
    } catch (_) {
      // An unreadable entry keeps the default-theme guess: a cosmetic read must not break the boot screen.
    }
  }

  /// The saved look: a custom theme (its JSON says the mode and the seed colour, and always gets the fallback
  /// background, as the app's own splash does), else the named built-in theme. With neither, the look the app's first
  /// screen had last time: following the OS (signed out; also a first launch, which has no record) or the default.
  _Look _savedLook(SharedPreferences prefs) {
    final customRaw = prefs.getString(kCustomThemeKey);
    if (customRaw != null) {
      final custom = jsonDecode(customRaw) as Map<String, dynamic>;
      final isLight = custom['mode'] == 'light';
      final seed = custom['seed_color'];
      return (
        isLight: isLight,
        bg: Color(isLight ? kFallbackBgLight : kFallbackBgDark),
        accent: (seed is String && seed.startsWith('#')) ? _fromHex(seed) : null,
      );
    }
    final name = prefs.getString(kThemeKey);
    if (name != null) {
      return _lookOf(kBootThemes[name] ?? kBootThemes[kDefaultThemeName]!);
    }
    if (prefs.getBool(kBootFollowsOsKey) ?? true) {
      return _signedOutLook();
    }
    return _lookOf(kBootThemes[kDefaultThemeName]!);
  }

  /// The signed-out look for the OS's brightness, as the sign-in screen paints it.
  static _Look _signedOutLook() {
    final brightness = WidgetsBinding.instance.platformDispatcher.platformBrightness;
    return _lookOf(brightness == Brightness.light ? kSignedOutLight : kSignedOutDark);
  }

  Color _fromHex(String hex) {
    final digits = hex.startsWith('#') ? hex.substring(1) : hex;
    return Color(int.parse('FF$digits', radix: 16));
  }

  /// The breath of the mark: the cosine the frames in branding/ are baked with, quantized to their 24 steps, so this
  /// screen and the app's first splash draw the mark at the same size at any instant.
  double _pulseScale() {
    final t = (DateTime.now().millisecondsSinceEpoch % 1800) / 1800.0;
    final step = (t * 24).floor() / 24.0;
    return 1.0 + 0.08 * (1 - math.cos(2 * math.pi * step)) / 2;
  }

  @override
  Widget build(BuildContext context) {
    return ValueListenableBuilder<BootStatus>(
      valueListenable: widget.status,
      builder: (context, status, _) {
        if (status.error != null) {
          return FletBootScreen(options: const {}, status: widget.status);
        }
        return _brand();
      },
    );
  }

  Widget _brand() {
    final accent = _look.accent ?? (_look.isLight ? const Color(0xFF757575) : const Color(0xFFBDBDBD));
    final logo = _look.isLight ? kLogoLightBg : kLogoDarkBg;
    return Scaffold(
      backgroundColor: _look.bg,
      body: Center(
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            AnimatedBuilder(
              animation: _pulse,
              builder: (context, _) => Transform.scale(
                scale: _pulseScale(),
                child: Image.memory(logo, width: 72, height: 72),
              ),
            ),
            const SizedBox(height: 12),
            SizedBox(
              width: 130,
              height: 3,
              // value null: an interpreter's cold boot has no fraction to report, so a moving bar is the honest sign.
              child: LinearProgressIndicator(
                value: null,
                minHeight: 3,
                year2023: true,
                backgroundColor: accent.withValues(alpha: 0.14),
                valueColor: AlwaysStoppedAnimation<Color>(accent),
              ),
            ),
          ],
        ),
      ),
    );
  }
}
