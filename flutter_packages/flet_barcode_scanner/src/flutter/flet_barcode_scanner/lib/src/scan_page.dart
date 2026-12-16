import 'dart:async';

import 'package:flutter/material.dart';
import 'package:mobile_scanner/mobile_scanner.dart';

import 'ean13.dart';

/// The full-screen camera: reads EAN-13 codes until one is a book's, then pops it with the ISBN-13.
/// Disposing the screen disposes the controller, which releases the camera on every way out.
class ScanPage extends StatefulWidget {
  const ScanPage({super.key, required this.texts});

  final Map<String, String> texts;

  @override
  State<ScanPage> createState() => _ScanPageState();
}

class _ScanPageState extends State<ScanPage> {
  final MobileScannerController _controller = MobileScannerController(formats: const [BarcodeFormat.ean13]);
  bool _answered = false;
  bool _deniedPopped = false;
  bool _showNotBook = false;
  Timer? _notBookTimer;

  String _text(String key) => widget.texts[key] ?? "";

  void _onDetect(BarcodeCapture capture) {
    if (_answered) {
      return;
    }
    for (final barcode in capture.barcodes) {
      final isbn = bookIsbnOf(barcode.rawValue);
      if (isbn != null) {
        _answered = true;
        _notBookTimer?.cancel();
        Navigator.of(context).pop(isbn);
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

  @override
  void dispose() {
    _notBookTimer?.cancel();
    _controller.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(
        title: Text(_text("title")),
        leading: IconButton(
          tooltip: _text("close"),
          icon: const Icon(Icons.close),
          onPressed: () => Navigator.of(context).pop(""),
        ),
      ),
      body: Stack(
        alignment: Alignment.center,
        children: [
          MobileScanner(
            controller: _controller,
            onDetect: _onDetect,
            errorBuilder: (context, error) {
              // errorBuilder runs on every build while the error persists: pop once, or a later pop
              // would close the app's own page underneath.
              if (error.errorCode == MobileScannerErrorCode.permissionDenied && !_deniedPopped) {
                _deniedPopped = true;
                WidgetsBinding.instance.addPostFrameCallback((_) {
                  if (mounted) {
                    Navigator.of(context).pop("denied");
                  }
                });
              }
              return const SizedBox.shrink();
            },
          ),
          IgnorePointer(
            child: Container(
              width: 260,
              height: 160,
              decoration: BoxDecoration(
                border: Border.all(color: Colors.white, width: 3),
                borderRadius: BorderRadius.circular(12),
              ),
            ),
          ),
          Positioned(
            left: 16,
            right: 16,
            bottom: 32,
            child: Text(
              _showNotBook ? _text("not_book") : _text("hint"),
              textAlign: TextAlign.center,
              style: const TextStyle(color: Colors.white, fontSize: 16),
            ),
          ),
        ],
      ),
    );
  }
}
