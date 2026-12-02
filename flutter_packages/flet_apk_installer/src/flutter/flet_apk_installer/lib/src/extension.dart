/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/02 18:59:01.025513
+ Revised: 	2026/12/02 18:59:01.025513
*/

import 'package:flet/flet.dart';
import 'package:flutter/foundation.dart' show ValueListenable;
import 'package:flutter/widgets.dart' show Widget;

import 'apk_installer.dart';
import 'boot_screen.dart';

class Extension extends FletExtension {
  @override
  FletService? createService(Control control) {
    switch (control.type) {
      case "ApkInstaller":
        return ApkInstallerService(control: control);
      default:
        return null;
    }
  }

  /// Flet 1.1 asks for a named boot screen; `renar` is Renar's own (`[tool.flet.boot_screen]` in pyproject.toml).
  @override
  Widget? createBootScreen(String name, Map<String, dynamic> options, ValueListenable<BootStatus> status) {
    if (name == "renar") return RenarBootScreen(status: status);
    return null;
  }
}
