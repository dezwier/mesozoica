import 'dart:async';
import 'dart:ui' as ui;

import 'package:cached_network_image/cached_network_image.dart';
import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:http/http.dart' as http;
import 'package:lfd_account/lfd_account.dart';

import '../../core/networking/api_client.dart';

/// Shared drawing for the map pucks that show a player's avatar (own location, aerial scouts).

const String _fallbackAvatarAsset = 'assets/images/logo.png';

/// The avatar at [imageUrl] (image cache first, then an authorized download), or the app
/// logo when there is none or it cannot load.
Future<ui.Image?> loadPuckAvatar(String? imageUrl) async {
  if (imageUrl != null && imageUrl.isNotEmpty) {
    final cached = await _imageFromProvider(
      CachedNetworkImageProvider(imageUrl),
    );
    if (cached != null) return cached;
    try {
      final token = await ApiClient.session.token();
      final response = await http.get(
        Uri.parse(imageUrl),
        headers: {
          if (token != null && token.isNotEmpty)
            'Authorization': 'Bearer $token',
        },
      );
      if (response.statusCode == 200 && response.bodyBytes.isNotEmpty) {
        return _decodeUiImage(response.bodyBytes);
      }
    } catch (_) {}
  }
  try {
    final data = await rootBundle.load(_fallbackAvatarAsset);
    return _decodeUiImage(data.buffer.asUint8List());
  } catch (_) {
    return null;
  }
}

/// The shared avatar [id] (lfd_account [Avatars]; an unknown id draws a
/// fallback) as a [dim]×[dim] image, for the location puck.
Future<ui.Image> renderAvatarImage(String id, {int dim = 256}) async {
  final recorder = ui.PictureRecorder();
  final index = Avatars.ids.indexOf(Avatars.resolve(id, seed: id));
  AvatarPainter(index).paint(Canvas(recorder), Size.square(dim.toDouble()));
  final picture = recorder.endRecording();
  try {
    return await picture.toImage(dim, dim);
  } finally {
    picture.dispose();
  }
}

/// A white disc with [avatar] clipped inside and a white ring of [borderWidth].
void paintAvatarDisc(
  Canvas canvas, {
  required Offset center,
  required double radius,
  required double borderWidth,
  ui.Image? avatar,
}) {
  final innerRadius = radius - borderWidth / 2;
  canvas.drawCircle(center, innerRadius, Paint()..color = Colors.white);
  canvas.save();
  canvas.clipPath(
    ui.Path()..addOval(Rect.fromCircle(center: center, radius: innerRadius)),
  );
  if (avatar != null) {
    paintImage(
      canvas: canvas,
      rect: Rect.fromCircle(center: center, radius: innerRadius),
      image: avatar,
      fit: BoxFit.cover,
      filterQuality: FilterQuality.medium,
      isAntiAlias: true,
    );
  }
  canvas.restore();
  canvas.drawCircle(
    center,
    radius,
    Paint()
      ..color = Colors.white
      ..style = PaintingStyle.stroke
      ..strokeWidth = borderWidth,
  );
}

/// Ends [recorder] and encodes its [dim]×[dim] picture as PNG.
Future<Uint8List> encodePuckPng(ui.PictureRecorder recorder, int dim) async {
  final picture = recorder.endRecording();
  final image = await picture.toImage(dim, dim);
  final bytes = await image.toByteData(format: ui.ImageByteFormat.png);
  image.dispose();
  if (bytes == null) {
    throw StateError('Failed to encode map puck PNG');
  }
  return bytes.buffer.asUint8List();
}

Future<ui.Image?> _imageFromProvider(ImageProvider provider) async {
  final completer = Completer<ui.Image?>();
  final stream = provider.resolve(ImageConfiguration.empty);
  late final ImageStreamListener listener;
  listener = ImageStreamListener(
    (info, _) {
      if (!completer.isCompleted) {
        completer.complete(info.image.clone());
      }
      stream.removeListener(listener);
    },
    onError: (Object error, StackTrace? stackTrace) {
      if (!completer.isCompleted) completer.complete(null);
      stream.removeListener(listener);
    },
  );
  stream.addListener(listener);
  return completer.future.timeout(
    const Duration(seconds: 8),
    onTimeout: () {
      stream.removeListener(listener);
      return null;
    },
  );
}

Future<ui.Image> _decodeUiImage(Uint8List bytes) async {
  final codec = await ui.instantiateImageCodec(bytes);
  final frame = await codec.getNextFrame();
  return frame.image;
}
