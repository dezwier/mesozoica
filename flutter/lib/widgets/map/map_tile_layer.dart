import 'package:flutter/foundation.dart';
import 'package:flutter/material.dart';
import 'package:flutter_map/flutter_map.dart';
import 'package:provider/provider.dart';

import '../../config/map_config.dart';
import '../../controllers/theme_controller.dart';
import '../../services/map_tile_cache.dart';

class MapTileLayer extends StatelessWidget {
  const MapTileLayer({super.key});

  @override
  Widget build(BuildContext context) {
    final mapBrightness =
        context.watch<ThemeController>().resolveMapBrightness(context);

    return TileLayer(
      urlTemplate: MapConfig.tileUrlForBrightness(mapBrightness),
      retinaMode: RetinaMode.isHighDensity(context),
      subdomains: MapConfig.tileSubdomains,
      userAgentPackageName: MapConfig.userAgentPackageName,
      tileProvider: MapTileCache.tileProvider,
      errorTileCallback: (tile, error, stackTrace) {
        if (kDebugMode) {
          debugPrint('MapTileLayer error: $error');
        }
      },
    );
  }
}
