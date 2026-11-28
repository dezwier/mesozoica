import 'package:flutter/material.dart';

import '../../theme/map_chrome_theme.dart';

/// Circular overlay action for inventory / dialog bottom chrome, with a small
/// caption under the dial.
///
/// Always dark leather (independent of Cards appearance). Rim matches the
/// museum-card top-lit gold hairline, with a soft intensity pulse.
class OverlayChromeButton extends StatelessWidget {
  const OverlayChromeButton({
    super.key,
    required this.onPressed,
    required this.icon,
    required this.label,
    this.showBadge = false,
    this.heroTag,
    this.tooltip,
  });

  static const double buttonSize = 44;
  static const double _labelGap = 3;
  static const double _labelHeight = 13;

  /// Full vertical footprint (dial + caption) for layout math.
  static const double totalHeight = buttonSize + _labelGap + _labelHeight;

  final VoidCallback onPressed;
  final IconData icon;
  final String label;
  final bool showBadge;
  final Object? heroTag;
  final String? tooltip;

  @override
  Widget build(BuildContext context) {
    Widget dial = OverlayChromeDial(
      onPressed: onPressed,
      icon: icon,
      size: OverlayChromeButton.buttonSize,
      iconSize: 21,
    );

    if (showBadge) {
      dial = Stack(
        clipBehavior: Clip.none,
        children: [
          dial,
          Positioned(
            top: 0,
            right: 0,
            child: Container(
              width: 10,
              height: 10,
              decoration: BoxDecoration(
                color: MapChromeTheme.goldBright,
                shape: BoxShape.circle,
                border: Border.all(color: const Color(0xFF161210), width: 1.4),
              ),
            ),
          ),
        ],
      );
    }

    if (heroTag != null) {
      dial = Hero(tag: heroTag!, child: dial);
    }
    if (tooltip != null) {
      dial = Tooltip(message: tooltip!, child: dial);
    }

    return Column(
      mainAxisSize: MainAxisSize.min,
      mainAxisAlignment: MainAxisAlignment.center,
      children: [
        dial,
        const SizedBox(height: OverlayChromeButton._labelGap),
        SizedBox(
          width: OverlayChromeButton.buttonSize + 12,
          height: OverlayChromeButton._labelHeight,
          child: Text(
            label.toUpperCase(),
            maxLines: 1,
            overflow: TextOverflow.ellipsis,
            textAlign: TextAlign.center,
            style: TextStyle(
              color: MapChromeTheme.mutedGold.withValues(alpha: 0.92),
              fontSize: 9.5,
              fontWeight: FontWeight.w700,
              fontFamily: MapChromeTheme.serifFont,
              letterSpacing: 0.55,
              height: 1.1,
              shadows: const [Shadow(blurRadius: 7, color: Color(0xE6000000))],
            ),
          ),
        ),
      ],
    );
  }
}

/// Icon-only leather dial: same rim and pulse as [OverlayChromeButton], no caption.
class OverlayChromeDial extends StatefulWidget {
  const OverlayChromeDial({
    super.key,
    required this.onPressed,
    this.icon,
    this.child,
    this.size = OverlayChromeButton.buttonSize,
    this.iconSize = 21,
    this.strokeWidth = 0.9,
    this.animate = true,
    this.tooltip,
  }) : assert(icon != null || child != null);

  final VoidCallback? onPressed;
  final IconData? icon;

  /// Replaces [icon] when set (Wikipedia mark on dinosaur cards).
  final Widget? child;
  final double size;
  final double iconSize;
  final double strokeWidth;

  /// Bottom chrome breathes. Card corners stay still so a carousel does not
  /// keep a ticker running on every dial.
  final bool animate;
  final String? tooltip;

  @override
  State<OverlayChromeDial> createState() => _OverlayChromeDialState();
}

class _OverlayChromeDialState extends State<OverlayChromeDial>
    with SingleTickerProviderStateMixin {
  AnimationController? _pulse;

  @override
  void initState() {
    super.initState();
    if (!widget.animate) return;
    _pulse = AnimationController(
      vsync: this,
      duration: const Duration(milliseconds: 2600),
    )..repeat(reverse: true);
  }

  @override
  void dispose() {
    _pulse?.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    const gold = MapChromeTheme.gold;
    final dialTheme = ThemeData(
      brightness: Brightness.dark,
      splashFactory: InkRipple.splashFactory,
    );
    final glyph =
        widget.child ??
        Icon(
          widget.icon,
          size: widget.iconSize,
          color: MapChromeTheme.cream.withValues(alpha: 0.92),
          shadows: const [
            Shadow(
              blurRadius: 5,
              color: Color(0x99000000),
              offset: Offset(0, 1),
            ),
          ],
        );

    Widget dial = AnimatedBuilder(
      animation: _pulse ?? const AlwaysStoppedAnimation(0.55),
      builder: (context, child) {
        final t = Curves.easeInOut.transform(_pulse?.value ?? 0.55);
        final rimStrength = 0.82 + (0.18 * t);
        final scale = widget.size / OverlayChromeButton.buttonSize;
        return SizedBox(
          width: widget.size,
          height: widget.size,
          child: DecoratedBox(
            decoration: BoxDecoration(
              shape: BoxShape.circle,
              gradient: const RadialGradient(
                center: Alignment(-0.28, -0.34),
                radius: 1.05,
                colors: [
                  Color(0xFF52463E),
                  MapChromeTheme.leatherSoft,
                  MapChromeTheme.leather,
                  Color(0xFF161210),
                ],
                stops: [0.0, 0.34, 0.72, 1.0],
              ),
              boxShadow: [
                BoxShadow(
                  color: Colors.black.withValues(alpha: 0.55),
                  blurRadius: 8 * scale,
                  offset: Offset(0, 3 * scale),
                ),
                BoxShadow(
                  color: gold.withValues(alpha: 0.06 + 0.05 * t),
                  blurRadius: 8,
                  spreadRadius: 0.2,
                ),
              ],
            ),
            child: CustomPaint(
              foregroundPainter: _GoldRimCirclePainter(
                gold: gold,
                strength: rimStrength,
                strokeWidth: widget.strokeWidth,
              ),
              child: child,
            ),
          ),
        );
      },
      child: Theme(
        data: dialTheme,
        child: Material(
          color: Colors.transparent,
          shape: const CircleBorder(),
          clipBehavior: Clip.antiAlias,
          child: InkWell(
            onTap: widget.onPressed,
            customBorder: const CircleBorder(),
            splashColor: MapChromeTheme.brassLight.withValues(alpha: 0.2),
            highlightColor: gold.withValues(alpha: 0.08),
            child: Center(child: glyph),
          ),
        ),
      ),
    );

    if (widget.tooltip != null) {
      dial = Tooltip(message: widget.tooltip!, child: dial);
    }
    return dial;
  }
}

/// Top-lit gold circle stroke — same language as museum card rims.
class _GoldRimCirclePainter extends CustomPainter {
  const _GoldRimCirclePainter({
    required this.gold,
    required this.strength,
    required this.strokeWidth,
  });

  final Color gold;
  final double strength;
  final double strokeWidth;

  @override
  void paint(Canvas canvas, Size size) {
    if (size.width <= 0 || size.height <= 0) return;
    final inset = strokeWidth / 2;
    final rect = Rect.fromLTWH(
      inset,
      inset,
      size.width - strokeWidth,
      size.height - strokeWidth,
    );
    final lip = Color.lerp(gold, const Color(0xFFFFF1D0), 0.42)!;
    final paint = Paint()
      ..style = PaintingStyle.stroke
      ..strokeWidth = strokeWidth
      ..shader = LinearGradient(
        begin: Alignment.topCenter,
        end: Alignment.bottomCenter,
        colors: [
          lip.withValues(alpha: 0.78 * strength),
          gold.withValues(alpha: 0.28 * strength),
          gold.withValues(alpha: 0.09 * strength),
          gold.withValues(alpha: 0.035 * strength),
        ],
        stops: const [0.0, 0.14, 0.55, 1.0],
      ).createShader(Offset.zero & size);
    canvas.drawOval(rect, paint);
  }

  @override
  bool shouldRepaint(covariant _GoldRimCirclePainter oldDelegate) =>
      oldDelegate.gold != gold ||
      oldDelegate.strength != strength ||
      oldDelegate.strokeWidth != strokeWidth;
}
