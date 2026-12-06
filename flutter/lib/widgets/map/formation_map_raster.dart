import 'dart:math' as math;

import 'mosaic_raster.dart';

/// Compact site sample for rock-type mosaic generation.
class FormationMapSiteSample {
  const FormationMapSiteSample({
    required this.lat,
    required this.lon,
    required this.rockType,
  });

  final double lat;
  final double lon;
  final String rockType;
}

class FormationMapRasterRequest {
  const FormationMapRasterRequest({
    required this.west,
    required this.east,
    required this.south,
    required this.north,
    required this.accuracy,
    required this.sites,
    required this.colors,
    this.gridSize = 128,
    this.baseAlpha = 0.48,
    this.boundaryBlur = 1.0,
  });

  final double west;
  final double east;
  final double south;
  final double north;
  final double accuracy;
  final List<FormationMapSiteSample> sites;
  final Map<String, (int, int, int)> colors;
  final int gridSize;
  final double baseAlpha;
  final double boundaryBlur;

  Map<String, dynamic> toIsolatePayload() {
    return {
      'west': west,
      'east': east,
      'south': south,
      'north': north,
      'accuracy': accuracy,
      'gridSize': gridSize,
      'baseAlpha': baseAlpha,
      'boundaryBlur': boundaryBlur,
      'colors': {
        for (final e in colors.entries)
          e.key: [e.value.$1, e.value.$2, e.value.$3],
      },
      'sites': [
        for (final site in sites) [site.lat, site.lon, site.rockType],
      ],
    };
  }

  static FormationMapRasterRequest fromIsolatePayload(
    Map<String, dynamic> payload,
  ) {
    final colorsRaw = payload['colors'] as Map<dynamic, dynamic>? ?? const {};
    final colors = <String, (int, int, int)>{};
    for (final entry in colorsRaw.entries) {
      final rgb = entry.value as List<dynamic>;
      colors[entry.key.toString()] = (
        (rgb[0] as num).toInt(),
        (rgb[1] as num).toInt(),
        (rgb[2] as num).toInt(),
      );
    }
    final sitesRaw = payload['sites'] as List<dynamic>? ?? const [];
    return FormationMapRasterRequest(
      west: (payload['west'] as num).toDouble(),
      east: (payload['east'] as num).toDouble(),
      south: (payload['south'] as num).toDouble(),
      north: (payload['north'] as num).toDouble(),
      accuracy: (payload['accuracy'] as num).toDouble(),
      gridSize: (payload['gridSize'] as num?)?.toInt() ?? 128,
      baseAlpha: (payload['baseAlpha'] as num?)?.toDouble() ?? 0.48,
      boundaryBlur: (payload['boundaryBlur'] as num?)?.toDouble() ?? 1.0,
      colors: colors,
      sites: [
        for (final row in sitesRaw)
          FormationMapSiteSample(
            lat: ((row as List<dynamic>)[0] as num).toDouble(),
            lon: (row[1] as num).toDouble(),
            rockType: row[2] as String,
          ),
      ],
    );
  }
}

Map<String, dynamic> buildFormationMapPngIsolate(Map<String, dynamic> payload) =>
    buildFormationMapRaster(
      FormationMapRasterRequest.fromIsolatePayload(payload),
    ).toPngPayload();

(int, int, int) _colorFor(
  Map<String, (int, int, int)> colors,
  String rockType,
) {
  final key = rockType.trim().toLowerCase();
  if (key.isNotEmpty && colors.containsKey(key)) return colors[key]!;
  return colors['other'] ?? (0x88, 0x88, 0x88);
}

/// Fixed outer-edge soft fade for the Formation Map rectangle (meters).
/// Independent of accuracy / Orbit Survey range_fade knobs.
const formationMapEdgeFadeM = 20.0;

/// Rectangular rock-type IDW mosaic for Mapbox ImageSource.
///
/// Outer border uses a fixed soft alpha fade; rock-type blends still follow
/// accuracy / boundary_blur.
MosaicRaster buildFormationMapRaster(FormationMapRasterRequest request) {
  final size = request.gridSize.clamp(32, 256);
  final west = request.west;
  final east = request.east;
  final south = request.south;
  final north = request.north;
  final midLat = (south + north) / 2.0;
  final midLon = (west + east) / 2.0;

  final metersPerDegLat = 111320.0;
  final cosLat = math.cos(midLat * math.pi / 180.0).abs().clamp(0.2, 1.0);
  final metersPerDegLon = metersPerDegLat * cosLat;
  final widthM = ((east - west) * metersPerDegLon).abs().clamp(1.0, 1e7);
  final heightM = ((north - south) * metersPerDegLat).abs().clamp(1.0, 1e7);
  final halfW = widthM / 2.0;
  final halfH = heightM / 2.0;
  final edgeFadeM = math.min(
    formationMapEdgeFadeM,
    math.min(halfW, halfH) * 0.35,
  );

  final sites = <MosaicSite>[];
  for (final site in request.sites) {
    final dx = (site.lon - midLon) * metersPerDegLon;
    final dy = (site.lat - midLat) * metersPerDegLat;
    if (dx.abs() > halfW * 2 || dy.abs() > halfH * 2) continue;
    sites.add(
      MosaicSite(dx: dx, dy: dy, rgb: _colorFor(request.colors, site.rockType)),
    );
  }

  final rgba = paintIdwMosaic(
    size: size,
    sites: sites,
    halfW: halfW,
    halfH: halfH,
    accuracy: request.accuracy.clamp(0.0, 1.0),
    boundaryBlur: request.boundaryBlur.clamp(0.0, 1.0),
    baseAlpha: request.baseAlpha,
    maxDistance: math.max(halfW, halfH) * 4,
    fadeAt: (dx, dy) {
      if (dx.abs() > halfW + 1e-6 || dy.abs() > halfH + 1e-6) return 0;
      // Fixed soft fade toward the rectangle edge (not accuracy-linked).
      final distToEdge = math.min(halfW - dx.abs(), halfH - dy.abs());
      if (edgeFadeM <= 0 || distToEdge >= edgeFadeM) return 1;
      return easeOutFade(1.0 - distToEdge / edgeFadeM);
    },
  );

  return MosaicRaster(
    width: size,
    height: size,
    rgba: rgba,
    west: west,
    east: east,
    south: south,
    north: north,
  );
}

