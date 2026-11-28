import 'package:flutter/material.dart';
import 'package:shared_preferences/shared_preferences.dart';

import '../config/map_config.dart';
import '../theme/mesozoica_theme.dart';

class ThemeController extends ChangeNotifier {
  static const _themeModeKey = 'theme_mode';
  static const _mapBasemapThemeKey = 'map_basemap_theme';

  ThemeMode _themeMode = MesozoicaTheme.defaultThemeMode;
  MapboxBasemapTheme _mapBasemapTheme = MapConfig.mapboxBasemapTheme;

  ThemeMode get themeMode => _themeMode;

  MapboxBasemapTheme get mapBasemapTheme => _mapBasemapTheme;

  /// Preference for Mapbox day/dusk only. App UI (including cards) stays dark.
  bool get isDark => _themeMode == ThemeMode.dark;

  /// Mapbox `lightPreset` day vs dusk (honors [ThemeMode.system]).
  Brightness resolveMapBrightness(BuildContext context) {
    switch (_themeMode) {
      case ThemeMode.light:
        return Brightness.light;
      case ThemeMode.dark:
        return Brightness.dark;
      case ThemeMode.system:
        return MediaQuery.platformBrightnessOf(context);
    }
  }

  Future<void> initialize() async {
    final prefs = await SharedPreferences.getInstance();
    final stored = prefs.getString(_themeModeKey);
    if (stored == 'light') {
      _themeMode = ThemeMode.light;
    } else if (stored == 'dark') {
      _themeMode = ThemeMode.dark;
    } else if (stored == 'system') {
      _themeMode = ThemeMode.system;
    }
    _mapBasemapTheme = MapboxBasemapTheme.fromStored(
      prefs.getString(_mapBasemapThemeKey),
    );
    notifyListeners();
  }

  Future<void> toggle() async {
    await setThemeMode(isDark ? ThemeMode.light : ThemeMode.dark);
  }

  Future<void> setThemeMode(ThemeMode mode) async {
    if (_themeMode == mode) return;
    _themeMode = mode;
    notifyListeners();

    final prefs = await SharedPreferences.getInstance();
    final key = switch (mode) {
      ThemeMode.light => 'light',
      ThemeMode.dark => 'dark',
      _ => 'system',
    };
    await prefs.setString(_themeModeKey, key);
  }

  Future<void> setMapBasemapTheme(MapboxBasemapTheme theme) async {
    if (_mapBasemapTheme == theme) return;
    _mapBasemapTheme = theme;
    notifyListeners();

    final prefs = await SharedPreferences.getInstance();
    await prefs.setString(_mapBasemapThemeKey, theme.value);
  }
}
