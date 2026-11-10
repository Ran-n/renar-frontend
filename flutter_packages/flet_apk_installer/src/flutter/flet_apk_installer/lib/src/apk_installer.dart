import 'package:flet/flet.dart';
import 'package:flutter/foundation.dart';
import 'package:flutter/services.dart';

/// Bridges the Python `ApkInstaller.install(path)` call to the Kotlin
/// FletApkInstallerPlugin over a MethodChannel. Every failure comes back as
/// an "error:<message>" string, never an unhandled exception, so the Python
/// side always gets an answer it can show.
class ApkInstallerService extends FletService {
  ApkInstallerService({required super.control});

  static const _channel = MethodChannel("com.breren.flet_apk_installer");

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
      case "install":
        if (defaultTargetPlatform != TargetPlatform.android || kIsWeb) {
          return "error:in-app install is only supported on Android";
        }
        final path = args?["path"];
        if (path is! String || path.isEmpty) {
          return "error:no APK path given";
        }
        try {
          final result = await _channel.invokeMethod<String>("install", {"path": path});
          return result ?? "error:no answer from the native installer";
        } on PlatformException catch (e) {
          return "error:${e.code}: ${e.message ?? ''}";
        } catch (e) {
          return "error:$e";
        }
      default:
        throw Exception("Unknown ApkInstaller method: $name");
    }
  }
}
