import 'package:flet/flet.dart';
import 'package:material_ui/material_ui.dart';

import 'scan_page.dart';

/// Bridges the Python `BarcodeCamera.scan(texts)` call to the camera screen. Every outcome is a string the
/// Python side maps: the ISBN-13, "" (closed), "type" (the reader types it instead), "denied" (no camera
/// permission) or "error:<message>".
class BarcodeCameraService extends FletService {
  BarcodeCameraService({required super.control});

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
      case "scan":
        final texts = args?["texts"];
        if (texts is! Map) {
          return "error:no texts given";
        }
        try {
          return await showScanPage(Map<String, String>.from(texts));
        } catch (e) {
          return "error:$e";
        }
      default:
        throw Exception("Unknown BarcodeCamera method: $name");
    }
  }
}

/// Opens the camera screen on top of the app and waits for its answer.
Future<String> showScanPage(Map<String, String> texts) async {
  final navigator = _rootNavigator();
  if (navigator == null) {
    return "error:no screen to show the camera on";
  }
  final answer = await navigator.push<String>(
    MaterialPageRoute<String>(builder: (_) => ScanPage(texts: texts)),
  );
  return answer ?? "";
}

/// The app's outermost Navigator: the first one below the root element, found by walking down the tree.
NavigatorState? _rootNavigator() {
  NavigatorState? found;
  void visit(Element element) {
    if (found != null) {
      return;
    }
    if (element is StatefulElement && element.state is NavigatorState) {
      found = element.state as NavigatorState;
      return;
    }
    element.visitChildren(visit);
  }

  final root = WidgetsBinding.instance.rootElement;
  if (root != null) {
    visit(root);
  }
  return found;
}
