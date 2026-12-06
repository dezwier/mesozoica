import 'dart:math' as math;

import 'mosaic_raster.dart';

/// Compact site sample for mosaic generation.
class OrbitSurveySiteSample {
  const OrbitSurveySiteSample({
    required this.lat,
    required this.lon,
    required this.period,
  });

  final double lat;
  final double lon;
  final String period;
}

class OrbitSurveyRasterColors {
  const OrbitSurveyRasterColors({
    required this.cretaceous,
    required this.jurassic,
    required this.triassic,
  });

  final (int, int, int) cretaceous;
  final (int, int, int) jurassic;
  final (int, int, int) triassic;

  (int, int, int) forPeriod(String period) {
    switch (period.toLowerCase()) {
      case 'jurassic':
        return jurassic;
      case 'triassic':
        return triassic;
      case 'cretaceous':
      default:
        return cretaceous;
    }
  }
}

class OrbitSurveyRasterRequest {
  const OrbitSurveyRasterRequest({
    required this.originLat,
    required this.originLon,
    required this.rangeM,
    required this.accuracy,
    required this.sites,
    this.gridSize = 128,
    this.baseAlpha = 0.48,
    this.rangeFade = 0.55,
    this.boundaryBlur = 0.7,
    required this.colors,
  });

  final double originLat;
  final double originLon;
  final double rangeM;
  final double accuracy;
  final List<OrbitSurveySiteSample> sites;
  final int gridSize;
  final double baseAlpha;

  /// Outer fraction of the circle that fades to transparent (0–1).
  final double rangeFade;

  /// Softness of period borders (0–1); accuracy still sharpens further.
  final double boundaryBlur;
  final OrbitSurveyRasterColors colors;

  /// SendPort-safe payload for [compute] / [buildOrbitSurveyPngIsolate].
  Map<String, dynamic> toIsolatePayload() {
    return {
      'originLat': originLat,
      'originLon': originLon,
      'rangeM': rangeM,
      'accuracy': accuracy,
      'gridSize': gridSize,
      'baseAlpha': baseAlpha,
      'rangeFade': rangeFade,
      'boundaryBlur': boundaryBlur,
      'cretaceous': [
        colors.cretaceous.$1,
        colors.cretaceous.$2,
        colors.cretaceous.$3,
      ],
      'jurassic': [colors.jurassic.$1, colors.jurassic.$2, colors.jurassic.$3],
      'triassic': [colors.triassic.$1, colors.triassic.$2, colors.triassic.$3],
      'sites': [
        for (final site in sites) [site.lat, site.lon, site.period],
      ],
    };
  }

  static OrbitSurveyRasterRequest fromIsolatePayload(
    Map<String, dynamic> payload,
  ) {
    (int, int, int) rgb(List<dynamic> raw) => (
      (raw[0] as num).toInt(),
      (raw[1] as num).toInt(),
      (raw[2] as num).toInt(),
    );
    final sitesRaw = payload['sites'] as List<dynamic>? ?? const [];
    return OrbitSurveyRasterRequest(
      originLat: (payload['originLat'] as num).toDouble(),
      originLon: (payload['originLon'] as num).toDouble(),
      rangeM: (payload['rangeM'] as num).toDouble(),
      accuracy: (payload['accuracy'] as num).toDouble(),
      gridSize: (payload['gridSize'] as num?)?.toInt() ?? 128,
      baseAlpha: (payload['baseAlpha'] as num?)?.toDouble() ?? 0.48,
      rangeFade: (payload['rangeFade'] as num?)?.toDouble() ?? 0.55,
      boundaryBlur: (payload['boundaryBlur'] as num?)?.toDouble() ?? 0.7,
      colors: OrbitSurveyRasterColors(
        cretaceous: rgb(payload['cretaceous'] as List<dynamic>),
        jurassic: rgb(payload['jurassic'] as List<dynamic>),
        triassic: rgb(payload['triassic'] as List<dynamic>),
      ),
      sites: [
        for (final row in sitesRaw)
          OrbitSurveySiteSample(
            lat: ((row as List<dynamic>)[0] as num).toDouble(),
            lon: (row[1] as num).toDouble(),
            period: row[2] as String,
          ),
      ],
    );
  }
}

/// Isolate entry: IDW raster + PNG encode off the UI thread.
Map<String, dynamic> buildOrbitSurveyPngIsolate(Map<String, dynamic> payload) =>
    buildOrbitSurveyRaster(
      OrbitSurveyRasterRequest.fromIsolatePayload(payload),
    ).toPngPayload();

/// Build a period-mosaic RGBA raster for Mapbox ImageSource (PNG-encoded later).
MosaicRaster buildOrbitSurveyRaster(OrbitSurveyRasterRequest request) {
  final size = request.gridSize.clamp(32, 256);
  final rangeM = math.max(1.0, request.rangeM);
  final rangeFade = request.rangeFade.clamp(0.0, 1.0);
  final originLat = request.originLat;
  final originLon = request.originLon;

  final metersPerDegLat = 111320.0;
  final cosLat = math.cos(originLat * math.pi / 180.0).abs().clamp(0.2, 1.0);
  final metersPerDegLon = metersPerDegLat * cosLat;
  final dLat = rangeM / metersPerDegLat;
  final dLon = rangeM / metersPerDegLon;

  final sites = <MosaicSite>[];
  for (final site in request.sites) {
    final dx = (site.lon - originLon) * metersPerDegLon;
    final dy = (site.lat - originLat) * metersPerDegLat;
    // Keep sites a bit beyond the circle so edge cells still resolve.
    if (dx * dx + dy * dy > rangeM * rangeM * 4) continue;
    sites.add(
      MosaicSite(dx: dx, dy: dy, rgb: request.colors.forPeriod(site.period)),
    );
  }

  // range_fade=0 → hard edge; 1 → fade from center.
  final fadeStart = rangeM * (1.0 - rangeFade);
  final rgba = paintIdwMosaic(
    size: size,
    sites: sites,
    halfW: rangeM,
    halfH: rangeM,
    accuracy: request.accuracy.clamp(0.0, 1.0),
    boundaryBlur: request.boundaryBlur.clamp(0.0, 1.0),
    baseAlpha: request.baseAlpha,
    maxDistance: rangeM * 4,
    fadeAt: (dx, dy) {
      final distCenter = math.sqrt(dx * dx + dy * dy);
      if (distCenter > rangeM) return 0;
      if (rangeFade <= 0 || distCenter <= fadeStart) return 1;
      final span = math.max(rangeM - fadeStart, 1e-6);
      return easeOutFade((distCenter - fadeStart) / span);
    },
  );

  return MosaicRaster(
    width: size,
    height: size,
    rgba: rgba,
    west: originLon - dLon,
    east: originLon + dLon,
    south: originLat - dLat,
    north: originLat + dLat,
  );
}

