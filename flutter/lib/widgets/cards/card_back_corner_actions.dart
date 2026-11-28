import 'package:flutter/material.dart';

import '../../theme/dino_card_theme.dart';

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
            _GoldCircleButton(
              onPressed: wiki,
              icon: wikiIcon,
              mark: wikiMark,
              tooltip: wikiTooltip,
            ),
            const SizedBox(width: 6),
          ],
          _GoldCircleButton(
            onPressed: onHistory,
            icon: Icons.history,
            tooltip: 'History',
          ),
        ],
      ),
    );
  }
}

class _GoldCircleButton extends StatelessWidget {
  const _GoldCircleButton({
    required this.onPressed,
    required this.icon,
    required this.tooltip,
    this.mark,
  });

  final VoidCallback? onPressed;
  final IconData icon;
  final String tooltip;
  final Widget? mark;

  @override
  Widget build(BuildContext context) {
    final gold = DinoCardTheme.of(context).cardAccent;
    return Material(
      color: const Color(0x8C120E0B),
      shape: CircleBorder(side: BorderSide(color: gold, width: 1.1)),
      elevation: 0,
      shadowColor: gold.withValues(alpha: 0.6),
      child: IconButton(
        onPressed: onPressed,
        icon: mark ?? Icon(icon, size: 16),
        color: const Color(0xFFF6EFE4),
        tooltip: tooltip,
        visualDensity: VisualDensity.compact,
        padding: EdgeInsets.zero,
        constraints: const BoxConstraints.tightFor(width: 30, height: 30),
      ),
    );
  }
}
