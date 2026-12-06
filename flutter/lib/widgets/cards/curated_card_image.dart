import 'package:cached_network_image/cached_network_image.dart';
import 'package:flutter/material.dart';

import '../../utils/network_image_mem_cache.dart';

/// Card illustration: the curated image when [curatedUrl] is set, else the bundled
/// [placeholderAsset] (also on load errors).
class CuratedCardImage extends StatelessWidget {
  const CuratedCardImage({
    super.key,
    required this.curatedUrl,
    required this.placeholderAsset,
    required this.catalog,
    this.expand = false,
  });

  final String? curatedUrl;
  final String placeholderAsset;

  /// Catalog name in the User-Agent, e.g. "dinosaur".
  final String catalog;

  /// Fill the parent with a [SizedBox.expand].
  final bool expand;

  @override
  Widget build(BuildContext context) {
    final url = curatedUrl;
    final placeholder = Image.asset(placeholderAsset, fit: BoxFit.cover);
    if (url == null) return _sized(placeholder);
    return LayoutBuilder(
      builder: (context, constraints) {
        final cache = networkImageMemCacheBox(
          logicalWidth: constraints.maxWidth,
          logicalHeight: constraints.maxHeight,
          dpr: MediaQuery.devicePixelRatioOf(context),
        );
        return _sized(
          CachedNetworkImage(
            imageUrl: url,
            fit: BoxFit.cover,
            fadeInDuration: Duration.zero,
            placeholderFadeInDuration: Duration.zero,
            memCacheWidth: cache.width,
            memCacheHeight: cache.height,
            httpHeaders: {
              'User-Agent': 'Mesozoica/1.0 (mobile app; $catalog catalog)',
            },
            placeholder: (context, url) => const SizedBox.shrink(),
            errorWidget: (context, url, error) => _sized(placeholder),
          ),
        );
      },
    );
  }

  Widget _sized(Widget child) => expand ? SizedBox.expand(child: child) : child;
}

/// The curated URL, trimmed, when [isCurated] accepts it.
String? curatedOrNull(String? url, bool Function(String?) isCurated) =>
    isCurated(url) ? url!.trim() : null;
