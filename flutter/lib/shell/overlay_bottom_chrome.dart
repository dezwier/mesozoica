import 'package:flutter/material.dart';

import '../widgets/common/overlay_chrome_button.dart';
import 'shell_overlay_scope.dart';

/// Bottom action strip for overlay panels — sized for [OverlayChromeButton].
///
/// [showFade] paints the readability gradient used over the map; opaque
/// screens (profile / catalog albums) leave it off so Close floats alone.
class OverlayBottomChrome extends StatelessWidget {
  const OverlayBottomChrome({
    super.key,
    required this.child,
    this.showFade = true,
  });

  final Widget child;

  /// Dark gradient behind the buttons (inventory over map). Off = floating.
  final bool showFade;

  /// Button row height above the home indicator.
  static const double rowHeight = 80;

  /// Extra fade height above the button row.
  static const double fadeExtra = 82;

  /// Full clearance: home indicator + button row.
  static double height(BuildContext context) =>
      MediaQuery.paddingOf(context).bottom + rowHeight;

  /// Gradient band height (fade + row + home indicator).
  static double fadeHeight(BuildContext context) => height(context) + fadeExtra;

  @override
  Widget build(BuildContext context) {
    final bottomInset = MediaQuery.paddingOf(context).bottom;

    return Positioned(
      left: 0,
      right: 0,
      bottom: 0,
      height: showFade ? fadeHeight(context) : height(context),
      child: Stack(
        children: [
          if (showFade)
            Positioned.fill(
              child: IgnorePointer(
                child: DecoratedBox(
                  decoration: BoxDecoration(
                    gradient: LinearGradient(
                      begin: Alignment.bottomCenter,
                      end: Alignment.topCenter,
                      colors: [
                        Colors.black.withValues(alpha: 0.78),
                        Colors.black.withValues(alpha: 0.42),
                        Colors.black.withValues(alpha: 0.0),
                      ],
                      stops: const [0.0, 0.42, 1.0],
                    ),
                  ),
                ),
              ),
            ),
          Positioned(
            left: 0,
            right: 0,
            bottom: bottomInset + 2,
            child: SizedBox(
              height: rowHeight - 2,
              child: Padding(
                padding: const EdgeInsets.symmetric(horizontal: 16),
                // Right-align so Close stays put when leading actions change.
                child: Align(
                  alignment: Alignment.centerRight,
                  child: child,
                ),
              ),
            ),
          ),
        ],
      ),
    );
  }
}

/// Right-aligned floating actions plus Close, over a bottom readability fade.
class OverlayFloatingActions extends StatelessWidget {
  const OverlayFloatingActions({super.key, this.actions = const []});

  /// Shown to the left of Close.
  final List<Widget> actions;

  @override
  Widget build(BuildContext context) {
    final onClose = ShellOverlayScope.maybeOf(context)?.onClose;
    final buttons = <Widget>[
      ...actions,
      if (onClose != null)
        OverlayChromeButton(
          onPressed: onClose,
          icon: Icons.close_rounded,
          label: 'Close',
        ),
    ];
    return OverlayBottomChrome(
      child: Row(
        mainAxisSize: MainAxisSize.min,
        children: [
          for (var i = 0; i < buttons.length; i++) ...[
            if (i > 0) const SizedBox(width: 6),
            buttons[i],
          ],
        ],
      ),
    );
  }
}
