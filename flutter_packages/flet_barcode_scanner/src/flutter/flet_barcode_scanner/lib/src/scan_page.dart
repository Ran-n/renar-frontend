import 'dart:async';

import 'package:flutter/services.dart';
import 'package:material_ui/material_ui.dart';
import 'package:mobile_scanner/mobile_scanner.dart';

import 'ean13.dart';
import 'scan_frame.dart';

/// The full-screen camera: reads EAN-13 codes until one is a book's, then pops it with the ISBN-13.
/// Every other end pops a word the app maps: "" (closed), "type" (the reader types the ISBN instead), "denied"
/// (no camera permission) or "error:<code>". Disposing the screen disposes the controller, which releases the
/// camera on every way out.
class ScanPage extends StatefulWidget {
  const ScanPage({super.key, required this.texts});

  final Map<String, String> texts;

  @override
  State<ScanPage> createState() => _ScanPageState();
}

class _ScanPageState extends State<ScanPage> {
  final MobileScannerController _controller = MobileScannerController(formats: const [BarcodeFormat.ean13]);
  late final ScanTexts _texts = ScanTexts(widget.texts);
  bool _answered = false;
  bool _showNotBook = false;
  Timer? _notBookTimer;

  /// Close the screen with its one answer: a second pop would close the app's own page underneath.
  void _answer(String answer) {
    if (_answered || !mounted) {
      return;
    }
    _answered = true;
    _notBookTimer?.cancel();
    Navigator.of(context).pop(answer);
  }

  void _onDetect(BarcodeCapture capture) {
    if (_answered) {
      return;
    }
    for (final barcode in capture.barcodes) {
      final isbn = bookIsbnOf(barcode.rawValue);
      if (isbn != null) {
        unawaited(HapticFeedback.mediumImpact());
        _answer(isbn);
        return;
      }
    }
    // Only codes that aren't a book's: after three seconds of them, say so.
    _notBookTimer ??= Timer(const Duration(seconds: 3), () {
      if (mounted) {
        setState(() => _showNotBook = true);
      }
    });
  }

  /// The camera can't be used: leave with why. Runs during a build, so the pop waits for the frame to end.
  Widget _onCameraError(BuildContext context, MobileScannerException error) {
    final answer = switch (error.errorCode) {
      MobileScannerErrorCode.permissionDenied => "denied",
      MobileScannerErrorCode.unsupported || MobileScannerErrorCode.genericError => "error:${error.errorCode.name}",
      _ => null, // about the order of calls, not about the camera
    };
    if (answer != null) {
      WidgetsBinding.instance.addPostFrameCallback((_) => _answer(answer));
    }
    return const ColoredBox(color: Colors.black);
  }

  String _message(MobileScannerState state) {
    if (!state.isInitialized) {
      return _texts.reason; // behind the system's own question about the camera
    }
    return _showNotBook ? _texts.notBook : _texts.hint;
  }

  Widget _frame(BuildContext context, MobileScannerState state, Widget? _) {
    final light = state.torchState;
    return ScanFrame(
      texts: _texts,
      message: _message(state),
      warning: _showNotBook,
      onClose: () => _answer(""),
      onType: () => _answer("type"),
      lightOn: light == TorchState.unavailable ? null : light == TorchState.on,
      onLight: () => unawaited(_controller.toggleTorch()),
    );
  }

  @override
  void dispose() {
    _notBookTimer?.cancel();
    _controller.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    return AnnotatedRegion<SystemUiOverlayStyle>(
      // white icons, and the camera behind them instead of the page colour the status bar had
      value: SystemUiOverlayStyle.light.copyWith(
        statusBarColor: Colors.transparent,
        systemStatusBarContrastEnforced: false,
      ),
      child: Scaffold(
        backgroundColor: Colors.black,
        body: Stack(
          fit: StackFit.expand,
          children: [
            MobileScanner(controller: _controller, onDetect: _onDetect, errorBuilder: _onCameraError),
            ValueListenableBuilder(valueListenable: _controller, builder: _frame),
          ],
        ),
      ),
    );
  }
}
