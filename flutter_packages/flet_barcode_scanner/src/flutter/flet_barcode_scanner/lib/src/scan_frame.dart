import 'dart:math' as math;

import 'package:material_ui/material_ui.dart';

/// The words of the camera screen, translated by the app. A missing one is empty rather than a crash.
class ScanTexts {
  const ScanTexts(this._texts);

  final Map<String, String> _texts;

  String get title => _texts["title"] ?? "";
  String get hint => _texts["hint"] ?? "";
  String get notBook => _texts["not_book"] ?? "";
  String get close => _texts["close"] ?? "";
  String get reason => _texts["reason"] ?? "";
  String get typeIsbn => _texts["type_isbn"] ?? "";
  String get light => _texts["light"] ?? "";
}

const _windowShape = 0.58; // height over width: a little taller than a printed barcode

/// Where the barcode goes: a wide window a little above the middle, so the hint and the button fit below it. On a
/// phone held sideways the height sets its size.
Rect scanWindowOf(Size size) {
  final width = math.min((size.width * 0.8).clamp(200.0, 360.0), size.height * 0.45 / _windowShape);
  return Rect.fromCenter(
    center: Offset(size.width / 2, size.height * 0.42),
    width: width,
    height: width * _windowShape,
  );
}

/// Everything drawn over the camera: the dimmed surroundings with a clear window, the moving line, the title with
/// the close and light buttons, the hint under the window and the way to typing the ISBN.
class ScanFrame extends StatelessWidget {
  const ScanFrame({
    super.key,
    required this.texts,
    required this.message,
    required this.warning,
    required this.onClose,
    required this.onType,
    this.lightOn,
    this.onLight,
  });

  final ScanTexts texts;
  final String message;

  /// The message is about a wrong barcode: drawn to be noticed.
  final bool warning;
  final VoidCallback onClose;
  final VoidCallback onType;

  /// Null where the camera has no light: no button then.
  final bool? lightOn;
  final VoidCallback? onLight;

  @override
  Widget build(BuildContext context) {
    final colors = Theme.of(context).colorScheme;
    // the dimmed camera is always a dark background, so the light theme gives its own light accent here
    final accent = colors.brightness == Brightness.dark ? colors.primary : colors.inversePrimary;
    return LayoutBuilder(
      builder: (context, constraints) {
        final window = scanWindowOf(constraints.biggest);
        final sideways = constraints.maxWidth > constraints.maxHeight;
        return Stack(
          children: [
            Positioned.fill(
              child: IgnorePointer(child: CustomPaint(painter: _WindowPainter(window, accent))),
            ),
            Positioned.fromRect(
              rect: window.deflate(14),
              child: IgnorePointer(child: _ScanLine(color: accent)),
            ),
            Positioned(
              left: 24,
              right: 24,
              top: window.bottom + 24,
              child: Center(child: _Message(text: message, warning: warning)),
            ),
            SafeArea(
              child: Column(
                children: [
                  _topBar(),
                  const Spacer(),
                  Align(
                    alignment: sideways ? Alignment.centerRight : Alignment.center,
                    child: Padding(padding: const EdgeInsets.symmetric(horizontal: 24), child: _typeButton()),
                  ),
                  if (sideways) const Spacer(flex: 2) else const SizedBox(height: 24),
                ],
              ),
            ),
          ],
        );
      },
    );
  }

  Widget _topBar() {
    return Padding(
      padding: const EdgeInsets.all(8),
      child: Row(
        children: [
          IconButton(
            tooltip: texts.close,
            color: Colors.white,
            icon: const Icon(Icons.close),
            onPressed: onClose,
          ),
          Expanded(
            child: Text(
              texts.title,
              textAlign: TextAlign.center,
              style: const TextStyle(color: Colors.white, fontSize: 18, fontWeight: FontWeight.w600),
            ),
          ),
          if (lightOn == null)
            const SizedBox(width: 48)
          else
            IconButton(
              tooltip: texts.light,
              color: Colors.white,
              isSelected: lightOn,
              icon: const Icon(Icons.flashlight_off),
              selectedIcon: const Icon(Icons.flashlight_on, color: Colors.white),
              onPressed: onLight,
            ),
        ],
      ),
    );
  }

  Widget _typeButton() {
    return OutlinedButton.icon(
      onPressed: onType,
      icon: const Icon(Icons.keyboard),
      label: Text(texts.typeIsbn),
      style: OutlinedButton.styleFrom(
        foregroundColor: Colors.white,
        backgroundColor: Colors.black45,
        side: const BorderSide(color: Colors.white54),
        padding: const EdgeInsets.symmetric(horizontal: 24, vertical: 14),
      ),
    );
  }
}

class _Message extends StatelessWidget {
  const _Message({required this.text, required this.warning});

  final String text;
  final bool warning;

  @override
  Widget build(BuildContext context) {
    final colors = Theme.of(context).colorScheme;
    return Semantics(
      liveRegion: true,
      child: AnimatedContainer(
        duration: const Duration(milliseconds: 200),
        padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 10),
        decoration: BoxDecoration(
          color: warning ? colors.errorContainer : Colors.black54,
          borderRadius: BorderRadius.circular(12),
        ),
        child: Text(
          text,
          textAlign: TextAlign.center,
          style: TextStyle(color: warning ? colors.onErrorContainer : Colors.white, fontSize: 15),
        ),
      ),
    );
  }
}

/// A line that sweeps the window, so the screen reads as working. Still when the phone asks for no animations.
class _ScanLine extends StatefulWidget {
  const _ScanLine({required this.color});

  final Color color;

  @override
  State<_ScanLine> createState() => _ScanLineState();
}

class _ScanLineState extends State<_ScanLine> with SingleTickerProviderStateMixin {
  late final AnimationController _sweep = AnimationController(
    vsync: this,
    duration: const Duration(milliseconds: 1800),
    value: 0.5,
  );

  @override
  void didChangeDependencies() {
    super.didChangeDependencies();
    if (MediaQuery.disableAnimationsOf(context)) {
      _sweep.value = 0.5;
    } else if (!_sweep.isAnimating) {
      _sweep.repeat(reverse: true);
    }
  }

  @override
  void dispose() {
    _sweep.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    return AnimatedBuilder(
      animation: _sweep,
      builder: (context, line) => Align(
        alignment: Alignment(0, Curves.easeInOut.transform(_sweep.value) * 2 - 1),
        child: line,
      ),
      child: Container(
        height: 2,
        decoration: BoxDecoration(
          color: widget.color,
          borderRadius: BorderRadius.circular(1),
          boxShadow: [BoxShadow(color: widget.color, blurRadius: 8)],
        ),
      ),
    );
  }
}

class _WindowPainter extends CustomPainter {
  const _WindowPainter(this.window, this.accent);

  static const _radius = Radius.circular(20);
  static const _arm = 28.0;

  final Rect window;
  final Color accent;

  @override
  void paint(Canvas canvas, Size size) {
    final hole = RRect.fromRectAndRadius(window, _radius);
    canvas.drawPath(
      Path()
        ..fillType = PathFillType.evenOdd
        ..addRect(Offset.zero & size)
        ..addRRect(hole),
      Paint()..color = Colors.black.withValues(alpha: 0.6),
    );
    canvas.drawRRect(
      hole,
      Paint()
        ..style = PaintingStyle.stroke
        ..color = Colors.white38,
    );
    _paintCorners(canvas);
  }

  /// The window's four corners, drawn once at the top left and turned over for the others.
  void _paintCorners(Canvas canvas) {
    final paint = Paint()
      ..style = PaintingStyle.stroke
      ..strokeWidth = 4
      ..strokeCap = StrokeCap.round
      ..color = accent;
    final halfWidth = window.width / 2;
    final halfHeight = window.height / 2;
    final corner = Path()
      ..moveTo(-halfWidth, -halfHeight + _radius.y + _arm)
      ..lineTo(-halfWidth, -halfHeight + _radius.y)
      ..arcToPoint(Offset(-halfWidth + _radius.x, -halfHeight), radius: _radius)
      ..lineTo(-halfWidth + _radius.x + _arm, -halfHeight);
    for (final (x, y) in const [(1.0, 1.0), (-1.0, 1.0), (1.0, -1.0), (-1.0, -1.0)]) {
      canvas.save();
      canvas.translate(window.center.dx, window.center.dy);
      canvas.scale(x, y);
      canvas.drawPath(corner, paint);
      canvas.restore();
    }
  }

  @override
  bool shouldRepaint(_WindowPainter old) => old.window != window || old.accent != accent;
}
