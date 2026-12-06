import 'dart:async';
import 'dart:developer' as developer;
import 'dart:ui' as ui;

import 'package:flutter/foundation.dart';
import 'package:mapbox_maps_flutter/mapbox_maps_flutter.dart';

import 'mosaic_raster.dart';

/// Mapbox ImageSource + RasterLayer showing a [MosaicRaster] (Orbit Survey, Formation Map).
class MapboxMosaicOverlay {
  MapboxMosaicOverlay._(this.sourceId, this.layerId, this.label);

  /// The Orbit Survey period mosaic.
  MapboxMosaicOverlay.orbitSurvey()
    : this._('orbit-survey-source', 'orbit-survey-layer', 'Orbit survey');

  /// The Formation Map rock-type square.
  MapboxMosaicOverlay.formationMap()
    : this._('formation-map-source', 'formation-map-layer', 'Formation map');

  final String sourceId;
  final String layerId;

  /// Name in log lines.
  final String label;

  MapboxMap? _map;
  int _syncSeq = 0;

  void attach(MapboxMap map) {
    _map = map;
  }

  Future<void> clear() async {
    _syncSeq++;
    final map = _map;
    if (map == null) return;
    try {
      if (await map.style.styleLayerExists(layerId)) {
        await map.style.removeStyleLayer(layerId);
      }
      if (await map.style.styleSourceExists(sourceId)) {
        await map.style.removeStyleSource(sourceId);
      }
    } catch (error) {
      developer.log('$label clear failed: $error', name: 'mosaic_overlay');
    }
  }

  Future<void> sync({required MosaicRaster raster}) async {
    final map = _map;
    if (map == null) return;
    final seq = ++_syncSeq;

    // Prefer isolate-preencoded PNG; fall back to UI-thread encode.
    final Uint8List pngBytes =
        raster.pngBytes ??
        await _rgbaToPng(raster.rgba, raster.width, raster.height);
    if (seq != _syncSeq) return;

    final image = MbxImage(
      width: raster.width,
      height: raster.height,
      data: pngBytes,
    );
    final coords = raster.coordinates;

    try {
      final hasSource = await map.style.styleSourceExists(sourceId);
      if (seq != _syncSeq) return;

      if (!hasSource) {
        // Match Mapbox ImageSource example order: source → layer → image.
        await map.style.addSource(
          ImageSource(id: sourceId, coordinates: coords),
        );
        if (seq != _syncSeq) return;
        await _ensureLayer(map);
        if (seq != _syncSeq) return;
        await map.style.updateStyleImageSourceImage(sourceId, image);
        developer.log(
          '$label installed '
          '${raster.width}x${raster.height} png=${pngBytes.length}B',
          name: 'mosaic_overlay',
        );
        return;
      }

      await map.style.setStyleSourceProperty(
        sourceId,
        'coordinates',
        coords,
      );
      if (seq != _syncSeq) return;
      await _ensureLayer(map);
      if (seq != _syncSeq) return;
      await map.style.updateStyleImageSourceImage(sourceId, image);
    } catch (error, stack) {
      developer.log(
        '$label sync failed: $error\n$stack',
        name: 'mosaic_overlay',
      );
      if (kDebugMode) {
        debugPrint('$label sync failed: $error\n$stack');
      }
    }
  }

  Future<void> _ensureLayer(MapboxMap map) async {
    if (await map.style.styleLayerExists(layerId)) return;
    // Standard style lightPreset dims custom rasters unless emissive strength
    // is raised (see mapbox_maps_flutter image_source_example.dart).
    await map.style.addLayer(
      RasterLayer(
        id: layerId,
        sourceId: sourceId,
        slot: 'middle',
        rasterOpacity: 1.0,
        rasterFadeDuration: 0,
        // Keep some emissive so Standard lightPreset doesn't crush the
        // mosaic, but below 1.0 so mosaic colors stay soft (not fluorescent).
        rasterEmissiveStrength: 0.65,
      ),
    );
  }

  static Future<Uint8List> _rgbaToPng(
    Uint8List rgba,
    int width,
    int height,
  ) async {
    final completer = Completer<ui.Image>();
    ui.decodeImageFromPixels(
      rgba,
      width,
      height,
      ui.PixelFormat.rgba8888,
      completer.complete,
    );
    final image = await completer.future;
    try {
      final byteData = await image.toByteData(format: ui.ImageByteFormat.png);
      if (byteData == null) {
        throw StateError('PNG encode failed for a mosaic raster');
      }
      return byteData.buffer.asUint8List();
    } finally {
      image.dispose();
    }
  }

  void dispose() {
    _map = null;
  }
}
