/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/02 18:59:01.804313
+ Revised: 	2026/12/23 22:29:55.073786
*/

import 'dart:math' as math;

import 'package:flet/flet.dart' show BootStatus, FletBootScreen;
import 'package:flutter/foundation.dart' show ValueListenable, debugPrint;
import 'package:flutter/material.dart';
import 'package:flutter/services.dart'
    show MethodChannel, MissingPluginException, PlatformException, SystemUiOverlayStyle;
import 'package:shared_preferences/shared_preferences.dart';

import 'boot_saved_look.dart';
import 'boot_themes.dart';

/// The channel of the flet_splash_theme extension's native side, which paints the activity window from a splash style.
const MethodChannel _splashChannel = MethodChannel('com.breren.flet_splash_theme');

/// Renar's boot screen: from the tap on the icon until the first screen. It paints the saved theme's background and
/// accent, and the pulsing mark over an indeterminate bar. A boot error goes to Flet's own error view. Which look is
/// saved is decided in boot_saved_look.dart.
class RenarBootScreen extends StatefulWidget {
  final ValueListenable<BootStatus> status;

  const RenarBootScreen({super.key, required this.status});

  @override
  State<RenarBootScreen> createState() => _RenarBootScreenState();
}

class _RenarBootScreenState extends State<RenarBootScreen> with SingleTickerProviderStateMixin {
  late final AnimationController _pulse;

  // The look read earlier in this process, or null until a read ends. Nothing of this screen's own is painted before
  // that: no OS guess and no window repaint, so the system splash (already the theme's colour) stays visible (TODO 60 (a)).
  BootLook? _look = lastReadBootLook;

  @override
  void initState() {
    super.initState();
    // The ticker only sets the repaint cadence; the breath's phase comes from the wall clock in _pulseScale().
    _pulse = AnimationController(vsync: this, duration: const Duration(milliseconds: 1800))..repeat();
    // Only a look that was read paints the window: a guess here would turn the status bar and the window to the
    // signed-out look until the read ends (TODO 60 (a)).
    final read = lastReadBootLook;
    if (read != null) _paintWindow(read);
    _loadSavedTheme();
  }

  /// Names the look's splash style to the native side, which paints the activity window and the status bar with it.
  /// The app names its style only once Python runs, which is after this screen has handed over, so the screen does it
  /// while it is on show, and the status bar takes the page's colour from the first frame (TODO 60 (b)).
  Future<void> _paintWindow(BootLook look) async {
    try {
      await _splashChannel.invokeMethod<String>('setSplashStyle', {'name': look.style});
    } on PlatformException catch (e) {
      debugPrint('could not paint the window for ${look.style}: ${e.message ?? e.code}');
    } on MissingPluginException {
      debugPrint('the splash theme extension is missing: the window keeps its default colour');
    }
  }

  @override
  void dispose() {
    _pulse.dispose();
    super.dispose();
  }

  Future<void> _loadSavedTheme() async {
    try {
      final prefs = await SharedPreferences.getInstance();
      final look = savedBootLook(prefs);
      lastReadBootLook = look;
      if (!mounted) return;
      setState(() => _look = look);
      _paintWindow(look);
    } catch (e) {
      // An unreadable entry leaves the screen transparent until the app is up: a cosmetic read must not break the boot
      // screen, and a guess is never painted in its place.
      debugPrint('could not read the saved look for the boot screen: $e');
    }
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
        final look = _look;
        return look == null ? _pending() : _brand(look);
      },
    );
  }

  /// Until a look is read: a transparent page, so the window behind the screen shows.
  Widget _pending() => const Scaffold(backgroundColor: Colors.transparent, body: SizedBox.expand());

  Widget _brand(BootLook look) {
    final accent = look.accent ?? (look.isLight ? const Color(0xFF757575) : const Color(0xFFBDBDBD));
    final logo = look.isLight ? kLogoLightBg : kLogoDarkBg;
    // The status bar is the page behind it (transparent over the Scaffold's own colour, which runs under the bar), with
    // the icons dark on a light theme and pale on a dark one. Left to Android's defaults the bar was drawn 25% darker
    // than the page (TODO 60 (b)), so the contrast check is turned off here. The navigation bar is named too: left out,
    // Android draws it black under every look.
    return AnnotatedRegion<SystemUiOverlayStyle>(
      value: SystemUiOverlayStyle(
        statusBarColor: Colors.transparent,
        statusBarIconBrightness: look.isLight ? Brightness.dark : Brightness.light,
        systemStatusBarContrastEnforced: false,
        systemNavigationBarColor: look.bg,
        systemNavigationBarIconBrightness: look.isLight ? Brightness.dark : Brightness.light,
        systemNavigationBarContrastEnforced: false,
      ),
      child: Scaffold(
        backgroundColor: look.bg,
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
      ),
    );
  }
}
