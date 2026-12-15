import 'package:flutter/material.dart';

import '../../shell/shell_overlay_panel.dart';

/// Shared presentation for card detail overlays (map taps, cross-links).
///
/// Catalog screens embed turnable cards inline; this sheet is only for the
/// floating overlays that appear in front of the map / other tabs.
///
/// Layout matches [ShellOverlayPanel] catalog screens: card centered in the
/// band above the dismiss chrome (same vertical slot as Cover Flow focus).
/// [openCount] lets [AppShell] freeze map chrome / Mapbox while any card
/// dialog is up (GPS stays map-grade via [MapScreen.highPrecisionGps]).
class CardDetailSheet {
  CardDetailSheet._();

  /// Nested show/dismiss depth; AppShell listens to hide map chrome + freeze.
  static final ValueNotifier<int> openCount = ValueNotifier<int>(0);
  static final Map<CardDetailIdentity, Route<dynamic>> _routes = {};

  static bool get isOpen => openCount.value > 0;

  /// Cap content like the catalog Cover Flow middle card (~72% of the band
  /// above the dismiss chrome).
  static double maxContentHeight(
    BuildContext context, {
    // Kept for call-site compatibility; layout always matches catalog.
    bool clearTopForXpBadges = true,
  }) {
    final size = MediaQuery.sizeOf(context);
    final padding = MediaQuery.paddingOf(context);
    // Same band as [CatalogListScreen]: SafeArea top → above dismiss chrome.
    final available =
        size.height -
        padding.top -
        ShellOverlayPanel.bottomChromeHeight(context);
    const verticalInset = 8.0 * 2;
    return (available * 0.72 - verticalInset).clamp(120.0, 2000.0);
  }

  /// Show a card overlay centered like the catalog Cover Flow focus card.
  static Future<T?> show<T>(
    BuildContext context, {
    required WidgetBuilder builder,
    // Kept for call-site compatibility; layout always matches catalog.
    bool clearTopForXpBadges = true,
    CardDetailIdentity? identity,
  }) {
    // A tap can land after its card left the tree; its context is then gone.
    if (!context.mounted) return Future<T?>.value();
    final barrierLabel = MaterialLocalizations.of(
      context,
    ).modalBarrierDismissLabel;
    openCount.value += 1;
    final navigator = Navigator.of(context, rootNavigator: true);
    final route = RawDialogRoute<T>(
      pageBuilder: (context, animation, secondaryAnimation) {
        return CardDetailSheetShell(child: builder(context));
      },
      barrierDismissible: false,
      barrierLabel: barrierLabel,
      // Dim is painted by [MapScreen] as soon as the map goes inactive, so the
      // card can fade in on top of an already dimmed map.
      barrierColor: Colors.transparent,
      transitionDuration: const Duration(milliseconds: 280),
      transitionBuilder: (context, animation, secondaryAnimation, child) {
        final curved = CurvedAnimation(
          parent: animation,
          curve: Curves.easeOutCubic,
          reverseCurve: Curves.easeInCubic,
        );
        return FadeTransition(opacity: curved, child: child);
      },
    );
    if (identity != null) _routes[identity] = route;
    return navigator.push<T>(route).whenComplete(() {
      if (identity != null && identical(_routes[identity], route)) {
        _routes.remove(identity);
      }
      if (openCount.value > 0) {
        openCount.value -= 1;
      }
    });
  }

  static void dismissMatching(CardDetailIdentity identity) {
    final route = _routes.remove(identity);
    final navigator = route?.navigator;
    if (route != null && navigator != null && route.isActive) {
      navigator.removeRoute(route);
    }
  }
}

class CardDetailIdentity {
  const CardDetailIdentity(this.entityType, this.entityId);
  const CardDetailIdentity.site(int siteId) : this('site', siteId);

  final String entityType;
  final int entityId;

  @override
  bool operator ==(Object other) =>
      other is CardDetailIdentity &&
      other.entityType == entityType &&
      other.entityId == entityId;

  @override
  int get hashCode => Object.hash(entityType, entityId);
}

class CardDetailSheetShell extends StatelessWidget {
  const CardDetailSheetShell({
    super.key,
    required this.child,
    // Kept for call-site compatibility; layout always matches catalog.
    this.clearTopForXpBadges = true,
    this.onClose,
  });

  final Widget child;
  final bool clearTopForXpBadges;
  final VoidCallback? onClose;

  @override
  Widget build(BuildContext context) {
    return ShellOverlayPanel(
      opaque: false,
      onClose: onClose ?? () => Navigator.of(context).maybePop(),
      child: Padding(
        // Same band as catalog Cover Flow: no extra top inset.
        padding: EdgeInsets.only(
          bottom: ShellOverlayPanel.bottomChromeHeight(context),
        ),
        child: _PullDownToDismiss(
          onDismiss: onClose ?? () => Navigator.of(context).maybePop(),
          child: Center(
            child: Material(color: Colors.transparent, child: child),
          ),
        ),
      ),
    );
  }
}

/// Vertical drag-down on a dialog card dismisses the sheet (mirrors inventory
/// first-card pull-to-close). Horizontal drags stay free for card flip.
class _PullDownToDismiss extends StatefulWidget {
  const _PullDownToDismiss({required this.onDismiss, required this.child});

  final VoidCallback onDismiss;
  final Widget child;

  @override
  State<_PullDownToDismiss> createState() => _PullDownToDismissState();
}

class _PullDownToDismissState extends State<_PullDownToDismiss> {
  static const double _dismissThreshold = 88;
  static const double _flingVelocity = 400;

  double _drag = 0;

  void _onUpdate(DragUpdateDetails details) {
    final next = (_drag + details.delta.dy).clamp(0.0, 240.0);
    if (next != _drag) {
      setState(() => _drag = next);
    }
  }

  void _onEnd(DragEndDetails details) {
    final vy = details.velocity.pixelsPerSecond.dy;
    if (_drag >= _dismissThreshold || (vy > _flingVelocity && _drag > 24)) {
      widget.onDismiss();
      return;
    }
    setState(() => _drag = 0);
  }

  void _onCancel() {
    if (_drag != 0) {
      setState(() => _drag = 0);
    }
  }

  @override
  Widget build(BuildContext context) {
    return GestureDetector(
      behavior: HitTestBehavior.translucent,
      onVerticalDragUpdate: _onUpdate,
      onVerticalDragEnd: _onEnd,
      onVerticalDragCancel: _onCancel,
      child: Transform.translate(
        offset: Offset(0, _drag * 0.55),
        child: widget.child,
      ),
    );
  }
}

/// Card body capped by [CardDetailSheet.maxContentHeight].
///
/// No inner scroll view — fixed-aspect turnable cards fit. Celebration titles
/// still fit on small phones.
class CardDetailSheetContent extends StatelessWidget {
  const CardDetailSheetContent({
    super.key,
    required this.child,
    // Kept for call-site compatibility; layout always matches catalog.
    this.clearTopForXpBadges = true,
  });

  final Widget child;
  final bool clearTopForXpBadges;

  @override
  Widget build(BuildContext context) {
    return ConstrainedBox(
      constraints: BoxConstraints(
        maxHeight: CardDetailSheet.maxContentHeight(context),
      ),
      child: child,
    );
  }
}
