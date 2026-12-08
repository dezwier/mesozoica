import 'dart:math' as math;

import 'package:flutter/material.dart';

import '../../models/tool.dart';
import '../../theme/dino_card_theme.dart';
import 'card_front_scaffold.dart';
import 'site_card_header.dart';
import 'tool_card_header.dart';
import 'tool_card_image.dart';

class ToolCardFront extends StatelessWidget {
  const ToolCardFront({
    super.key,
    required this.tool,
    this.titleFontSize = 36,
    this.subtitleFontSize = 10,
    this.overlayHeightFactor = 0.52,
  });

  final ToolSummary tool;
  final double titleFontSize;
  final double subtitleFontSize;
  final double overlayHeightFactor;

  @override
  Widget build(BuildContext context) {
    final cardTheme = DinoCardTheme.of(context);
    final description = tool.description.trim().isNotEmpty
        ? tool.description.trim()
        : '—';
    final stars = tool.rarity.clamp(0, 5);

    return CardFrontScaffold(
      image: ToolCardImage(imageUrl: tool.mainImageUrl),
      overlayHeightFactor: overlayHeightFactor,
      idBadgeLabel: tool.isToolInstance ? tool.occurrenceIdBadgeLabel : null,
      titleBottom: math.max(16, titleFontSize * 0.45),
      title: Column(
        mainAxisSize: MainAxisSize.min,
        crossAxisAlignment: CrossAxisAlignment.center,
        children: [
          if (stars > 0) ...[
            SiteRatingStars(
              stars: stars,
              starSize: titleFontSize * 0.52,
              color: const Color(0xFFE6C35C),
            ),
            const SizedBox(height: 2),
          ],
          ToolCardHeader(
            tool: tool,
            titleFontSize: titleFontSize,
            subtitleFontSize: subtitleFontSize,
            centered: true,
            overlayOnImage: true,
          ),
          const SizedBox(height: 10),
          Text(
            description,
            textAlign: TextAlign.center,
            style: cardTheme.frontOverlayBodyStyle(fontSize: 13),
          ),
        ],
      ),
    );
  }
}
