import 'dart:math' as math;

import 'package:flutter/material.dart';

import '../../models/fossil.dart';
import 'card_front_scaffold.dart';
import 'card_status_badge.dart';
import 'fossil_card_header.dart';
import 'fossil_card_image.dart';

class FossilCardFront extends StatelessWidget {
  const FossilCardFront({
    super.key,
    required this.fossil,
    this.titleFontSize = 36,
    this.subtitleFontSize = 10,
    this.overlayHeightFactor = 0.52,
    this.onStatusSelected,
  });

  final FossilSummary fossil;
  final double titleFontSize;
  final double subtitleFontSize;
  final double overlayHeightFactor;
  final ValueChanged<String>? onStatusSelected;

  @override
  Widget build(BuildContext context) {
    final status = fossil.status?.trim();

    return CardFrontScaffold(
      image: FossilCardImage(imageUrl: fossil.mainImageUrl),
      overlayHeightFactor: overlayHeightFactor,
      idBadgeLabel: fossil.isField ? fossil.occurrenceIdBadgeLabel : null,
      statusBadge: status != null && status.isNotEmpty
          ? CardStatusBadge(
              status: status,
              options: kFossilStatusOptions,
              tooltip: 'Change fossil status',
              underscoresAsSpaces: true,
              onStatusSelected: onStatusSelected,
            )
          : null,
      titleBottom: math.max(16, titleFontSize * 0.45),
      title: FossilCardHeader(
        fossil: fossil,
        titleFontSize: titleFontSize,
        subtitleFontSize: subtitleFontSize,
        centered: true,
        overlayOnImage: true,
        showOccurrenceSubtitle: true,
      ),
    );
  }
}
