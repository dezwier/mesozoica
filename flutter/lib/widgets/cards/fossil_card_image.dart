import 'package:flutter/material.dart';

import '../../theme/dino_card_theme.dart';
import '../../utils/curated_image_url.dart';
import 'curated_card_image.dart';

/// Card-front illustration: curated fossil image or bundled placeholder.
class FossilCardImage extends StatelessWidget {
  const FossilCardImage({super.key, required this.imageUrl});

  final String? imageUrl;

  static bool isCuratedCardImageUrl(String? url) => isCuratedFossilImageUrl(url);

  @override
  Widget build(BuildContext context) => CuratedCardImage(
    curatedUrl: curatedOrNull(imageUrl, isCuratedCardImageUrl),
    placeholderAsset: DinoCardTheme.fossilPlaceholderAsset,
    catalog: 'fossil',
    expand: true,
  );
}
