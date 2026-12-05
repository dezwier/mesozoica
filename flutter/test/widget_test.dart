import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:shared_preferences/shared_preferences.dart';

import 'package:mesozoica/controllers/auth_controller.dart';
import 'package:lfd_settings/lfd_settings.dart';
import 'package:mesozoica/config/map_config.dart';
import 'package:mesozoica/controllers/map_appearance.dart';
import 'package:mesozoica/models/profile.dart';

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();

  setUp(() {
    SharedPreferences.setMockInitialValues({});
  });

  test('Profile parses API payload', () {
    final profile = Profile.fromJson({
      'id': 1,
      'username': 'rex',
      'display_name': 'Dr. Rex',
      'email': 'rex@example.com',
      'specialization': 'Paleontologist',
      'level': 2,
      'achievements': ['First dig'],
      'actual_dinosaurs_count': 3,
    });

    expect(profile.username, 'rex');
    expect(profile.displayName, 'Dr. Rex');
    expect(profile.actualDinosaursCount, 3);
    expect(profile.achievements, ['First dig']);
  });

  test('AuthController starts logged out after initialize', () async {
    final authController = AuthController();
    await authController.initialize();

    expect(authController.isInitializing, isFalse);
    expect(authController.isLoggedIn, isFalse);
    expect(authController.currentUser, isNull);
  });

  test('MapAppearance keeps the basemap and follows appearance', () async {
    SharedPreferences.setMockInitialValues({});
    final settings = await AppSettings.load(defaultThemeMode: ThemeMode.dark);
    final map = MapAppearance(settings);
    await map.initialize();
    var notified = 0;
    map.addListener(() => notified++);

    final other = MapboxBasemapTheme.values
        .firstWhere((t) => t != map.mapBasemapTheme);
    await map.setMapBasemapTheme(other);
    final again = MapAppearance(settings);
    await again.initialize();
    expect(again.mapBasemapTheme, other);

    await settings.setThemeMode(ThemeMode.light);
    expect(notified, 2);
  });
}
