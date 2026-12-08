import 'dart:math' as math;

import 'package:flutter/material.dart';

import '../../models/dinosaur.dart';
import '../../theme/dino_card_theme.dart';
import 'card_front_scaffold.dart';
import 'card_status_badge.dart';
import 'dinosaur_card_header.dart';
import 'dinosaur_card_image.dart';

class DinosaurCardFront extends StatelessWidget {
  const DinosaurCardFront({
    super.key,
    required this.dinosaur,
    this.showFacts = true,
    this.showBadges = true,
    this.titleFontSize = 36,
    this.subtitleFontSize = 10,
    this.overlayHeightFactor = 0.52,
    this.showStatus = false,
  });

  final DinosaurSummary dinosaur;
  final bool showFacts;
  final bool showBadges;
  final double titleFontSize;
  final double subtitleFontSize;
  final double overlayHeightFactor;
  final bool showStatus;

  String get _description =>
      dinosaur.shortDescription != null &&
          dinosaur.shortDescription!.trim().isNotEmpty
      ? dinosaur.shortDescription!.trim()
      : '—';

  @override
  Widget build(BuildContext context) {
    final cardTheme = DinoCardTheme.of(context);
    final status = dinosaur.status?.trim() ?? '';

    return CardFrontScaffold(
      image: DinosaurCardImage(imageUrl: dinosaur.mainImageUrl),
      overlayHeightFactor: overlayHeightFactor,
      idBadgeLabel: showBadges && dinosaur.isInventoryOccurrence
          ? dinosaur.occurrenceIdBadgeLabel
          : null,
      statusBadge: showBadges && showStatus && status.isNotEmpty
          ? CardStatusBadge(status: status)
          : null,
      titleBottom: math.max(16, titleFontSize * 0.45),
      title: Column(
        mainAxisSize: MainAxisSize.min,
        crossAxisAlignment: CrossAxisAlignment.center,
        children: [
          DinosaurCardHeader(
            dinosaur: dinosaur,
            titleFontSize: titleFontSize,
            subtitleFontSize: subtitleFontSize,
            centered: true,
            overlayOnImage: true,
          ),
          if (showFacts) ...[
            const SizedBox(height: 10),
            Text(
              _description,
              textAlign: TextAlign.center,
              style: cardTheme.frontOverlayBodyStyle(fontSize: 13),
            ),
          ],
        ],
      ),
    );
  }
}
