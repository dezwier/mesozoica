import 'package:flutter_test/flutter_test.dart';
import 'package:mapbox_maps_flutter/mapbox_maps_flutter.dart';
import 'package:mesozoica/widgets/map/mapbox_site_annotations.dart';

void main() {
  test('a camera with only finite numbers may fly', () {
    expect(
      mapboxCameraIsFinite(
        CameraOptions(
          center: Point(coordinates: Position(4.35, 50.85)),
          zoom: 12,
          bearing: 0,
          pitch: 0,
        ),
      ),
      isTrue,
    );
    expect(mapboxCameraIsFinite(CameraOptions()), isTrue);
  });

  test('a NaN or infinite zoom, bearing or centre does not fly', () {
    expect(mapboxCameraIsFinite(CameraOptions(zoom: double.nan)), isFalse);
    expect(
      mapboxCameraIsFinite(CameraOptions(bearing: double.infinity)),
      isFalse,
    );
    expect(
      mapboxCameraIsFinite(
        CameraOptions(center: Point(coordinates: Position(double.nan, 50))),
      ),
      isFalse,
    );
  });
}
