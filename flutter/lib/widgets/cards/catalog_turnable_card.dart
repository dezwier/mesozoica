import 'package:flutter/material.dart';

import '../../theme/dino_card_theme.dart';
import 'card_discard_helper.dart';
import 'turnable_y_axis_card.dart';

/// Options shared by the dinosaur, fossil, site and tool turnable cards, and
/// the museum-chrome [TurnableYAxisCard] they all build on.
abstract class CatalogTurnableCard extends StatefulWidget {
  const CatalogTurnableCard({
    super.key,
    this.turnable = true,
    this.enableDragFlip = true,
    this.enableLongPressActions = false,
    this.autoFlipOnce = false,
    this.autoFlipHoldOnBack = Duration.zero,
    this.outerPadding = const EdgeInsets.symmetric(horizontal: 16, vertical: 8),
    this.fixedFaceHeight,
    this.titleFontSize = 36,
    this.subtitleFontSize = 10,
    this.overlayHeightFactor = 0.52,
  });

  final bool turnable;
  final bool enableDragFlip;

  /// Long press opens the inventory settings (throw away).
  final bool enableLongPressActions;
  final bool autoFlipOnce;
  final Duration autoFlipHoldOnBack;
  final EdgeInsets outerPadding;
  final double? fixedFaceHeight;
  final double titleFontSize;
  final double subtitleFontSize;
  final double overlayHeightFactor;

  /// The card of [front] and [back]; [onThrowAway] discards the occurrence
  /// from the inventory settings.
  Widget buildShell(
    BuildContext context, {
    required Object? resetIdentity,
    required Future<void> Function() onThrowAway,
    required Widget front,
    required Widget back,
  }) {
    return TurnableYAxisCard(
      resetIdentity: resetIdentity,
      borderRadius: DinoCardTheme.borderRadius,
      outerPadding: outerPadding,
      fixedFaceHeight: fixedFaceHeight,
      decoration: DinoCardTheme.of(context).chromeDecoration(),
      turnable: turnable,
      enableDragFlip: enableDragFlip,
      enableLongPressActions: enableLongPressActions,
      onSettingsPressed: enableLongPressActions
          ? () => openInventoryCardSettings(
              context: context,
              onThrowAway: onThrowAway,
            )
          : null,
      autoFlipOnce: autoFlipOnce,
      autoFlipHoldOnBack: autoFlipHoldOnBack,
      front: front,
      back: back,
    );
  }
}
