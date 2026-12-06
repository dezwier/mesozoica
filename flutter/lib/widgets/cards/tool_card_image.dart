import 'package:flutter/material.dart';

import '../../theme/dino_card_theme.dart';
import '../../utils/curated_image_url.dart';
import 'curated_card_image.dart';

/// Card-front illustration: curated tool image or bundled placeholder.
class ToolCardImage extends StatelessWidget {
  const ToolCardImage({super.key, required this.imageUrl});

  final String? imageUrl;

  static bool isCuratedCardImageUrl(String? url) => isCuratedToolImageUrl(url);

  @override
  Widget build(BuildContext context) => CuratedCardImage(
    curatedUrl: curatedOrNull(imageUrl, isCuratedCardImageUrl),
    placeholderAsset: DinoCardTheme.sitePlaceholderAsset,
    catalog: 'tool',
    expand: true,
  );
}
