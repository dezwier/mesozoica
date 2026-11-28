import 'package:flutter/material.dart';

import '../common/overlay_chrome_button.dart';

/// Wikipedia wordmark used on dinosaur card backs.
class WikipediaMark extends StatelessWidget {
  const WikipediaMark({
    super.key,
    this.size = 16,
    this.color = const Color(0xFFF6EFE4),
  });

  final double size;
  final Color color;

  @override
  Widget build(BuildContext context) {
    return SizedBox(
      width: size,
      height: size,
      child: CustomPaint(painter: _WikipediaMarkPainter(color)),
    );
  }
}

class _WikipediaMarkPainter extends CustomPainter {
  const _WikipediaMarkPainter(this.color);

  final Color color;

  @override
  void paint(Canvas canvas, Size size) {
    final paint = Paint()
      ..color = color
      ..style = PaintingStyle.stroke
      ..strokeWidth = size.width * 0.11
      ..strokeCap = StrokeCap.round
      ..strokeJoin = StrokeJoin.round;
    final w = size.width;
    final h = size.height;
    final path = Path()
      ..moveTo(w * 0.08, h * 0.18)
      ..lineTo(w * 0.30, h * 0.84)
      ..lineTo(w * 0.50, h * 0.40)
      ..lineTo(w * 0.70, h * 0.84)
      ..lineTo(w * 0.92, h * 0.18);
    canvas.drawPath(path, paint);
  }

  @override
  bool shouldRepaint(covariant _WikipediaMarkPainter oldDelegate) =>
      oldDelegate.color != color;
}

/// Gold circles on the hero: optional details, then history.
class CardBackCornerActions extends StatelessWidget {
  const CardBackCornerActions({
    super.key,
    this.wiki,
    this.wikiIcon = Icons.info_outline,
    this.wikiMark,
    this.wikiTooltip = 'Details',
    required this.onHistory,
  });

  /// Optional wiki / record / info action to the left of history.
  final VoidCallback? wiki;
  final IconData wikiIcon;

  /// Replaces [wikiIcon] when set (Wikipedia mark on dinosaur cards).
  final Widget? wikiMark;
  final String wikiTooltip;
  final VoidCallback onHistory;

  @override
  Widget build(BuildContext context) {
    return Positioned(
      top: 8,
      right: 8,
      child: Row(
        mainAxisSize: MainAxisSize.min,
        children: [
          if (wiki != null) ...[
            OverlayChromeDial(
              onPressed: wiki,
              icon: wikiIcon,
              tooltip: wikiTooltip,
              size: _CardCornerDial.size,
              iconSize: _CardCornerDial.iconSize,
              strokeWidth: _CardCornerDial.strokeWidth,
              animate: false,
              child: wikiMark,
            ),
            const SizedBox(width: 6),
          ],
          OverlayChromeDial(
            onPressed: onHistory,
            icon: Icons.history,
            tooltip: 'History',
            size: _CardCornerDial.size,
            iconSize: _CardCornerDial.iconSize,
            strokeWidth: _CardCornerDial.strokeWidth,
            animate: false,
          ),
        ],
      ),
    );
  }
}

class _CardCornerDial {
  static const double size = 32;
  static const double iconSize = 15;
  static const double strokeWidth = 0.75;
}
