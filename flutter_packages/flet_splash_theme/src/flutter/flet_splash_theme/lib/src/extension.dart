/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/13 07:47:09.896185
+ Revised: 	2026/12/13 07:47:09.896185
*/

import 'package:flet/flet.dart';

import 'splash_theme.dart';

class Extension extends FletExtension {
  @override
  FletService? createService(Control control) {
    switch (control.type) {
      case "SplashTheme":
        return SplashThemeService(control: control);
      default:
        return null;
    }
  }
}
