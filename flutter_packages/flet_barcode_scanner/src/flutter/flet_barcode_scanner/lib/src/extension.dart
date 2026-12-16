import 'package:flet/flet.dart';

import 'barcode_camera.dart';

class Extension extends FletExtension {
  @override
  FletService? createService(Control control) {
    switch (control.type) {
      case "BarcodeCamera":
        return BarcodeCameraService(control: control);
      default:
        return null;
    }
  }
}
