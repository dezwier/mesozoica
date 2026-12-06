import 'dart:io';
import 'dart:math' as math;
import 'dart:typed_data';

/// A colour mosaic over a lat/lon box, for a Mapbox ImageSource (Orbit Survey, Formation Map).
class MosaicRaster {
  const MosaicRaster({
    required this.width,
    required this.height,
    required this.rgba,
    required this.west,
    required this.east,
    required this.south,
    required this.north,
    this.pngBytes,
  });

  final int width;
  final int height;

  /// Straight (non-premultiplied) RGBA — encode to PNG before Mapbox update.
  final Uint8List rgba;
  final double west;
  final double east;
  final double south;
  final double north;

  /// Pre-encoded PNG when built in an isolate ([toPngPayload]).
  final Uint8List? pngBytes;

  /// ImageSource corner order: top-left, top-right, bottom-right, bottom-left.
  List<List<double>> get coordinates => [
    [west, north],
    [east, north],
    [east, south],
    [west, south],
  ];

  /// SendPort-safe result of an isolate build: the PNG and the bounds.
  Map<String, dynamic> toPngPayload() => {
    'width': width,
    'height': height,
    'png': encodeRgbaToPng(rgba, width, height),
    'west': west,
    'east': east,
    'south': south,
    'north': north,
  };

  static MosaicRaster fromPngPayload(Map<String, dynamic> result) {
    return MosaicRaster(
      width: (result['width'] as num).toInt(),
      height: (result['height'] as num).toInt(),
      rgba: Uint8List(0),
      west: (result['west'] as num).toDouble(),
      east: (result['east'] as num).toDouble(),
      south: (result['south'] as num).toDouble(),
      north: (result['north'] as num).toDouble(),
      pngBytes: result['png'] as Uint8List,
    );
  }
}

/// A coloured site in metres from the raster centre (+y north).
class MosaicSite {
  const MosaicSite({
    required this.dx,
    required this.dy,
    required this.rgb,
  });

  final double dx;
  final double dy;
  final (int, int, int) rgb;
}

/// Fill a [size]×[size] RGBA grid spanning ±[halfW]/±[halfH] metres with an inverse-distance
/// blend of the nearest [sites].
///
/// [fadeAt] gives each pixel's edge fade (0 transparent .. 1 full) from its offset; 0 also
/// marks pixels outside the shape. Softness rises with [boundaryBlur] and falls with
/// [accuracy].
Uint8List paintIdwMosaic({
  required int size,
  required List<MosaicSite> sites,
  required double halfW,
  required double halfH,
  required double accuracy,
  required double boundaryBlur,
  required double baseAlpha,
  required double maxDistance,
  required double Function(double dx, double dy) fadeAt,
}) {
  final bytes = Uint8List(size * size * 4);
  if (sites.isEmpty) return bytes;
  final softness = (boundaryBlur * (1.0 - accuracy * 0.85)).clamp(0.0, 1.0);
  // High IDW power → sharp; low → soft blends.
  final power = 6.0 + (0.45 - 6.0) * softness;
  final neighborCount = (3 + (8 - 3) * softness).round().clamp(3, 8);
  final alphaMax = (baseAlpha * 255).round().clamp(0, 255);

  for (var row = 0; row < size; row++) {
    final dy = halfH * (1.0 - 2.0 * row / (size - 1)); // north → south
    for (var col = 0; col < size; col++) {
      final dx = halfW * (2.0 * col / (size - 1) - 1.0); // west → east
      final alpha = (alphaMax * fadeAt(dx, dy)).round().clamp(0, 255);
      if (alpha == 0) continue;

      final nearest = <(MosaicSite, double)>[];
      for (final site in sites) {
        final ddx = site.dx - dx;
        final ddy = site.dy - dy;
        final d = math.sqrt(ddx * ddx + ddy * ddy).clamp(0.5, maxDistance);
        nearest.add((site, d));
      }
      nearest.sort((a, b) => a.$2.compareTo(b.$2));
      final take = math.min(nearest.length, neighborCount);
      var wSum = 0.0;
      var rAcc = 0.0;
      var gAcc = 0.0;
      var bAcc = 0.0;
      for (var i = 0; i < take; i++) {
        final (site, d) = nearest[i];
        final w = 1.0 / math.pow(d, power);
        wSum += w;
        rAcc += site.rgb.$1 * w;
        gAcc += site.rgb.$2 * w;
        bAcc += site.rgb.$3 * w;
      }
      final offset = (row * size + col) * 4;
      bytes[offset] = (rAcc / wSum).round().clamp(0, 255);
      bytes[offset + 1] = (gAcc / wSum).round().clamp(0, 255);
      bytes[offset + 2] = (bAcc / wSum).round().clamp(0, 255);
      bytes[offset + 3] = alpha;
    }
  }
  return bytes;
}

/// Smoothstep ease-out: 1 at [t] = 0, 0 at [t] = 1.
double easeOutFade(double t) {
  final c = t.clamp(0.0, 1.0);
  return 1.0 - c * c * (3.0 - 2.0 * c);
}

/// Minimal RGBA8888 → PNG (zlib) encoder safe for background isolates.
Uint8List encodeRgbaToPng(Uint8List rgba, int width, int height) {
  final rowStride = width * 4;
  final raw = Uint8List((rowStride + 1) * height);
  for (var y = 0; y < height; y++) {
    final dst = y * (rowStride + 1);
    raw[dst] = 0; // filter none
    raw.setRange(dst + 1, dst + 1 + rowStride, rgba, y * rowStride);
  }
  final compressed = ZLibEncoder().convert(raw);

  final bytes = BytesBuilder(copy: false);
  bytes.add(const [137, 80, 78, 71, 13, 10, 26, 10]);
  void chunk(String type, List<int> data) {
    final typeCodes = type.codeUnits;
    final len = ByteData(4)..setUint32(0, data.length);
    bytes.add(len.buffer.asUint8List());
    bytes.add(typeCodes);
    bytes.add(data);
    final crc = _pngCrc([...typeCodes, ...data]);
    final crcBytes = ByteData(4)..setUint32(0, crc);
    bytes.add(crcBytes.buffer.asUint8List());
  }

  final ihdr = ByteData(13)
    ..setUint32(0, width)
    ..setUint32(4, height)
    ..setUint8(8, 8) // bit depth
    ..setUint8(9, 6) // RGBA
    ..setUint8(10, 0)
    ..setUint8(11, 0)
    ..setUint8(12, 0);
  chunk('IHDR', ihdr.buffer.asUint8List());
  chunk('IDAT', compressed);
  chunk('IEND', const []);
  return bytes.toBytes();
}

int _pngCrc(List<int> data) {
  var c = 0xffffffff;
  for (final b in data) {
    c ^= b;
    for (var i = 0; i < 8; i++) {
      c = (c & 1) != 0 ? (0xedb88320 ^ (c >> 1)) : (c >> 1);
    }
  }
  return c ^ 0xffffffff;
}
