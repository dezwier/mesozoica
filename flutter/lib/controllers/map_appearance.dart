import 'package:flutter/material.dart';
import 'package:lfd_settings/lfd_settings.dart';
import 'package:shared_preferences/shared_preferences.dart';

import '../config/map_config.dart';

/// The map's look. Day or dusk follows the shared appearance setting
/// ([AppSettings.themeMode]; the rest of the app stays dark); the Mapbox
/// basemap style is Mesozoica's own setting.
class MapAppearance extends ChangeNotifier {
  MapAppearance(this.settings) {
    settings.addListener(notifyListeners);
  }

  static const _mapBasemapThemeKey = 'map_basemap_theme';

  final AppSettings settings;
  MapboxBasemapTheme _mapBasemapTheme = MapConfig.mapboxBasemapTheme;

  MapboxBasemapTheme get mapBasemapTheme => _mapBasemapTheme;

  /// Mapbox `lightPreset` day vs dusk (honors [ThemeMode.system]).
  Brightness resolveMapBrightness(BuildContext context) =>
      settings.isDark(MediaQuery.platformBrightnessOf(context))
          ? Brightness.dark
          : Brightness.light;

  Future<void> initialize() async {
    final prefs = await SharedPreferences.getInstance();
    _mapBasemapTheme = MapboxBasemapTheme.fromStored(
      prefs.getString(_mapBasemapThemeKey),
    );
    notifyListeners();
  }

  Future<void> setMapBasemapTheme(MapboxBasemapTheme theme) async {
    if (_mapBasemapTheme == theme) return;
    _mapBasemapTheme = theme;
    notifyListeners();
    final prefs = await SharedPreferences.getInstance();
    await prefs.setString(_mapBasemapThemeKey, theme.value);
  }

  @override
  void dispose() {
    settings.removeListener(notifyListeners);
    super.dispose();
  }
}
