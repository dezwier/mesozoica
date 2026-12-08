import 'package:flutter/material.dart';

import '../../theme/dino_card_theme.dart';
import 'museum_card_frame.dart';
import 'occurrence_id_badge.dart';

/// Layout of every card front: the full-bleed [image] under a bottom
/// gradient [overlayHeightFactor] high, the occurrence id top left, a
/// [statusBadge] top right, the [title] block [titleBottom] above the bottom
/// edge, and the museum hairline on top.
class CardFrontScaffold extends StatelessWidget {
  const CardFrontScaffold({
    super.key,
    required this.image,
    required this.overlayHeightFactor,
    required this.title,
    required this.titleBottom,
    this.titleInset = 18,
    this.idBadgeLabel,
    this.statusBadge,
  });

  final Widget image;
  final double overlayHeightFactor;
  final Widget title;
  final double titleBottom;
  final double titleInset;

  /// Occurrence id, for cards of an owned occurrence.
  final String? idBadgeLabel;
  final Widget? statusBadge;

  @override
  Widget build(BuildContext context) {
    final cardTheme = DinoCardTheme.of(context);
    final idBadgeLabel = this.idBadgeLabel;
    final statusBadge = this.statusBadge;
    return AspectRatio(
      aspectRatio: DinoCardTheme.cardAspectRatio,
      child: Stack(
        fit: StackFit.expand,
        children: [
          image,
          Positioned.fill(
            child: Align(
              alignment: Alignment.bottomCenter,
              child: FractionallySizedBox(
                heightFactor: overlayHeightFactor,
                widthFactor: 1,
                child: DecoratedBox(
                  decoration: BoxDecoration(
                    gradient: cardTheme.frontOverlayGradient(),
                  ),
                ),
              ),
            ),
          ),
          if (idBadgeLabel != null)
            Positioned(
              top: 9,
              left: 9,
              child: OccurrenceIdBadge(label: idBadgeLabel),
            ),
          if (statusBadge != null)
            Positioned(top: 9, right: 9, child: statusBadge),
          Positioned(
            left: titleInset,
            right: titleInset,
            bottom: titleBottom,
            child: title,
          ),
          const Positioned.fill(child: MuseumCardHairline()),
        ],
      ),
    );
  }
}
