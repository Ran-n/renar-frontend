import 'dart:async';

import 'package:flet_barcode_scanner/src/barcode_camera.dart';
import 'package:flet_barcode_scanner/src/scan_frame.dart';
import 'package:flet_barcode_scanner/src/scan_page.dart';
import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';
import 'package:mobile_scanner/mobile_scanner.dart';

const _texts = {
  "title": "Scan a book's barcode",
  "hint": "Point the camera at the barcode on the back of the book",
  "not_book": "That's not a book barcode",
  "close": "Close",
  "reason": "Allow the camera to read the ISBN barcode on a book",
  "type_isbn": "Type the ISBN",
  "light": "Light on or off",
};

/// A camera that shows a plain picture and reads the codes the test gives it.
class FakeCamera extends MobileScannerPlatform {
  FakeCamera({this.failure, this.torch = TorchState.off});

  final MobileScannerErrorCode? failure;
  final TorchState torch;
  final codes = StreamController<BarcodeCapture?>.broadcast();
  final light = StreamController<TorchState>.broadcast();
  Completer<void>? permission;
  int releases = 0;
  int toggles = 0;

  void show(String code) => codes.add(BarcodeCapture(barcodes: [Barcode(rawValue: code, format: BarcodeFormat.ean13)]));

  @override
  Stream<BarcodeCapture?> get barcodesStream => codes.stream;

  @override
  Stream<TorchState> get torchStateStream => light.stream;

  @override
  Stream<double> get zoomScaleStateStream => const Stream.empty();

  @override
  Widget buildCameraView() => const ColoredBox(color: Colors.blueGrey);

  @override
  Future<MobileScannerViewAttributes> start(StartOptions startOptions) async {
    await permission?.future;
    if (failure != null) {
      throw MobileScannerException(errorCode: failure!);
    }
    return MobileScannerViewAttributes(
      cameraDirection: CameraFacing.back,
      currentTorchMode: torch,
      size: const Size(1080, 1920),
      numberOfCameras: 1,
    );
  }

  @override
  Future<void> stop() async {}

  @override
  Future<void> toggleTorch() async => toggles++;

  @override
  Future<void> updateScanWindow(Rect? window) async {}

  @override
  Future<void> dispose() async => releases++;
}

void main() {
  late List<String?> answers;

  Future<void> open(WidgetTester tester, FakeCamera camera) async {
    MobileScannerPlatform.instance = camera;
    answers = [];
    await tester.pumpWidget(
      MaterialApp(
        home: Builder(
          builder: (context) => TextButton(
            onPressed: () async => answers.add(
              await Navigator.of(context)
                  .push<String>(MaterialPageRoute(builder: (_) => const ScanPage(texts: _texts))),
            ),
            child: const Text("app page"),
          ),
        ),
      ),
    );
    await tester.tap(find.text("app page"));
    await settle(tester);
  }

  testWidgets("a book's barcode closes the camera with its ISBN, once", (tester) async {
    final camera = FakeCamera();
    await open(tester, camera);
    camera
      ..show("9780141439518")
      ..show("9780141439518");
    await settle(tester);
    expect(answers, ["9780141439518"]);
    expect(find.text("app page"), findsOneWidget);
    expect(camera.releases, 1);
  });

  testWidgets("closing answers nothing", (tester) async {
    final camera = FakeCamera();
    await open(tester, camera);
    await tester.tap(find.byTooltip("Close"));
    await settle(tester);
    expect(answers, [""]);
    expect(camera.releases, 1);
  });

  testWidgets("typing the ISBN instead is its own answer", (tester) async {
    await open(tester, FakeCamera());
    await tester.tap(find.text("Type the ISBN"));
    await settle(tester);
    expect(answers, ["type"]);
  });

  testWidgets("another product's barcode says so after three seconds, and the camera stays", (tester) async {
    final camera = FakeCamera();
    await open(tester, camera);
    expect(find.text(_texts["hint"]!), findsOneWidget);
    camera.show("4006381333931");
    await tester.pump(const Duration(seconds: 1));
    expect(find.text(_texts["not_book"]!), findsNothing);
    await tester.pump(const Duration(seconds: 3));
    expect(find.text(_texts["not_book"]!), findsOneWidget);
    expect(answers, isEmpty);
  });

  testWidgets("the reason shows while the system asks for the camera", (tester) async {
    final camera = FakeCamera()..permission = Completer<void>();
    await open(tester, camera);
    expect(find.text(_texts["reason"]!), findsOneWidget);
    camera.permission!.complete();
    await settle(tester);
    expect(find.text(_texts["hint"]!), findsOneWidget);
  });

  for (final (failure, answer) in const [
    (MobileScannerErrorCode.permissionDenied, "denied"),
    (MobileScannerErrorCode.unsupported, "error:unsupported"),
    (MobileScannerErrorCode.genericError, "error:genericError"),
  ]) {
    testWidgets("${failure.name} leaves the screen with $answer, once", (tester) async {
      await open(tester, FakeCamera(failure: failure));
      await settle(tester);
      expect(answers, [answer]);
      expect(find.text("app page"), findsOneWidget);
    });
  }

  // the test font is twice as wide as a real one, so the sideways screen is a little wider than most phones
  for (final size in const [Size(320, 568), Size(393, 851), Size(900, 400)]) {
    testWidgets("on a $size screen the window, the hint and the button don't overlap", (tester) async {
      tester.view.physicalSize = size;
      tester.view.devicePixelRatio = 1;
      addTearDown(tester.view.reset);
      await open(tester, FakeCamera());
      final window = scanWindowOf(size);
      final hint = tester.getRect(find.text(_texts["hint"]!));
      final button = tester.getRect(find.byWidgetPredicate((widget) => widget is OutlinedButton));
      expect(window.top, greaterThan(tester.getRect(find.text(_texts["title"]!)).bottom));
      expect(hint.top, greaterThan(window.bottom));
      expect(button.overlaps(hint), isFalse);
      expect(button.overlaps(window), isFalse);
      expect(button.bottom, lessThanOrEqualTo(size.height));
    });
  }

  testWidgets("the light button turns the light, and a camera without one has no button", (tester) async {
    final camera = FakeCamera();
    await open(tester, camera);
    await tester.tap(find.byTooltip("Light on or off"));
    expect(camera.toggles, 1);
    await tester.pumpWidget(const SizedBox());
    await open(tester, FakeCamera(torch: TorchState.unavailable));
    expect(find.byTooltip("Light on or off"), findsNothing);
  });

  testWidgets("its frame is drawn in the accent of the app it opens over", (tester) async {
    MobileScannerPlatform.instance = FakeCamera();
    const amber = Color(0xFFFABD2F);
    await tester.pumpWidget(
      MaterialApp(
        theme: ThemeData(colorScheme: const ColorScheme.dark(primary: amber)),
        home: const Text("app page"),
      ),
    );
    final answer = showScanPage(_texts);
    await settle(tester);
    final frame = find.descendant(of: find.byType(ScanFrame), matching: find.byType(CustomPaint)).first;
    expect(
        tester.renderObject(frame),
        paints
          ..path()
          ..path(color: amber));
    await tester.tap(find.byTooltip("Close"));
    await settle(tester);
    expect(await answer, "");
    expect(find.text("app page"), findsOneWidget);
  });

  testWidgets("the clock stays readable: white status icons over the camera, whatever the theme", (tester) async {
    await open(tester, FakeCamera());
    final region = find.descendant(
      of: find.byType(ScanPage),
      matching: find.byType(AnnotatedRegion<SystemUiOverlayStyle>),
    );
    final bars = tester.widget<AnnotatedRegion<SystemUiOverlayStyle>>(region.first).value;
    expect(bars.statusBarIconBrightness, Brightness.light);
    expect(bars.statusBarColor, Colors.transparent);
  });

  testWidgets("with no screen to show it on, it says so", (tester) async {
    await tester.pumpWidget(const SizedBox());
    expect(await showScanPage(_texts), startsWith("error:"));
  });
}

/// The moving line never rests, so pumpAndSettle would not return: a few frames past any page transition.
Future<void> settle(WidgetTester tester) async {
  for (var i = 0; i < 8; i++) {
    await tester.pump(const Duration(milliseconds: 100));
  }
}
