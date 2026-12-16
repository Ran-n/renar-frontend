/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/13 07:47:09.970011
+ Revised: 	2026/12/13 07:47:09.970011
*/

import 'package:flet/flet.dart';
import 'package:flutter/services.dart';

/// Bridges the Python `SplashTheme.set_style(name)` call to the native side (FletSplashThemePlugin.kt). Every
/// outcome is a string the Python side maps: "applied", "unsupported", "unknown_style", "no_activity",
/// "missing_plugin" or "error:<message>".
class SplashThemeService extends FletService {
  SplashThemeService({required super.control});

  static const MethodChannel _channel = MethodChannel("com.breren.flet_splash_theme");

  @override
  void init() {
    super.init();
    control.addInvokeMethodListener(_invokeMethod);
  }

  @override
  void dispose() {
    control.removeInvokeMethodListener(_invokeMethod);
    super.dispose();
  }

  Future<dynamic> _invokeMethod(String name, dynamic args) async {
    switch (name) {
      case "set_style":
        final style = args?["name"];
        if (style is! String) {
          return "error:no style name given";
        }
        try {
          return await _channel.invokeMethod<String>("setSplashStyle", {"name": style}) ?? "error:no answer";
        } on MissingPluginException {
          return "missing_plugin";
        } on PlatformException catch (e) {
          return "error:${e.message ?? e.code}";
        }
      default:
        throw Exception("Unknown SplashTheme method: $name");
    }
  }
}
