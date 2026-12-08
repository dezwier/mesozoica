import 'dart:async';

import 'package:firebase_core/firebase_core.dart';
import 'package:lfd_notifications/lfd_notifications.dart';
import 'package:flutter/foundation.dart';
import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:lfd_app_check/lfd_app_check.dart';
import 'package:lfd_app_update/lfd_app_update.dart';
import 'package:lfd_errors/lfd_errors.dart';
import 'package:lfd_settings/lfd_settings.dart';
import 'package:mapbox_maps_flutter/mapbox_maps_flutter.dart';
import 'package:provider/provider.dart';

import 'config/app_config.dart';
import 'config/map_config.dart';
import 'controllers/catalog_mode_controller.dart';
import 'controllers/map_appearance.dart';
import 'core/analytics/app_analytics.dart';
import 'core/di/app_providers.dart';
import 'core/networking/api_client.dart';
import 'core/networking/token_storage.dart';
import 'features/game_config/data/game_config_asset_loader.dart';
import 'features/notifications/presentation/celebration_host.dart';
import 'firebase_options.dart';
import 'services/map_tile_cache.dart';
import 'shell/app_navigator.dart';
import 'shell/app_shell.dart';
import 'theme/mesozoica_theme.dart';
import 'widgets/common/app_splash_screen.dart';
import 'widgets/xp/xp_award_overlay.dart';

/// Crash reporting (shared lfd_errors): the mesozoica-flutter Sentry project.
const _sentryDsn =
    'https://3a2567500a2b20abd056e8f3f8115029@o4510934646587392.ingest.de.sentry.io/4512547643457616';

Future<void> main() async {
  WidgetsFlutterBinding.ensureInitialized();
  // Opt into edge-to-edge on Android 14 and below; Android 15+ already
  // enforces it for targetSdk 35+. Do not set status/navigation bar colors
  // — those Window APIs are deprecated on API 35.
  await SystemChrome.setEnabledSystemUIMode(SystemUiMode.edgeToEdge);
  // Use the native-picked splash dinosaur so system + Flutter match.
  await AppSplashScreen.prepare();
  await GameConfigAssetLoader.load();
  await TokenStorage.reloadToken();
  await _configureMapboxAccessToken();
  try {
    await Firebase.initializeApp(
      options: DefaultFirebaseOptions.currentPlatform,
    );
    // App Check token for the API (learnfromdata shared/app_check/SPEC.md); never throws.
    await LfdAppCheck.activate();
    await LfdPush.setUp();
  } catch (error) {
    if (kDebugMode) {
      debugPrint('Firebase init skipped/failed: $error');
    }
  }
  final settings = await AppSettings.load(
    defaultThemeMode: MesozoicaTheme.defaultThemeMode,
  );
  final mapAppearance = MapAppearance(settings);
  await mapAppearance.initialize();
  final catalogModeController = CatalogModeController();
  await catalogModeController.initialize();
  await MapTileCache.initialize();
  final appUpdate = AppUpdate(
    fetchPolicy: () => ApiClient.instance.get(
      '/api/v1/config/app-version',
      skipAuth: true,
    ),
    // Set once Mesozoica is in the App Store: https://apps.apple.com/app/id…
    appStoreUrl: null,
  )..start();
  // app_open, with the stored session token when signed in (TokenStorage.reloadToken above).
  unawaited(analytics.start());
  await LfdErrors.run(
    MesozoicaApp(
      settings: settings,
      mapAppearance: mapAppearance,
      catalogModeController: catalogModeController,
      appUpdate: appUpdate,
    ),
    dsn: _sentryDsn,
  );
}

/// [MapboxOptions.setAccessToken] is fire-and-forget async. Wait until the
/// native side actually has the token before any MapWidget is created.
Future<void> _configureMapboxAccessToken() async {
  if (!MapConfig.hasMapboxAccessToken) {
    if (kDebugMode) {
      debugPrint(
        'Mapbox: MAPBOX_ACCESS_TOKEN not set — rotate/3D map disabled. '
        'Pass --dart-define-from-file=.dart_defines.json',
      );
    }
    return;
  }
  final token = MapConfig.mapboxAccessToken;
  MapboxOptions.setAccessToken(token);
  for (var i = 0; i < 40; i++) {
    try {
      final current = await MapboxOptions.getAccessToken();
      if (current == token) {
        if (kDebugMode) {
          debugPrint('Mapbox: access token ready (len=${token.length})');
        }
        return;
      }
    } catch (_) {
      // Platform channel may not be ready yet on the first ticks.
    }
    await Future<void>.delayed(const Duration(milliseconds: 50));
  }
  if (kDebugMode) {
    debugPrint('Mapbox: timed out waiting for access token acknowledgement');
  }
}

class MesozoicaApp extends StatelessWidget {
  const MesozoicaApp({
    super.key,
    required this.settings,
    required this.mapAppearance,
    required this.catalogModeController,
    required this.appUpdate,
  });

  final AppSettings settings;
  final MapAppearance mapAppearance;
  final CatalogModeController catalogModeController;
  final AppUpdate appUpdate;

  @override
  Widget build(BuildContext context) {
    return MultiProvider(
      providers: buildAppProviders(
        settings: settings,
        mapAppearance: mapAppearance,
        catalogModeController: catalogModeController,
      ),
      child: Builder(
        builder: (context) {
          return MaterialApp(
            title: 'Mesozoica',
            navigatorKey: appNavigatorKey,
            debugShowCheckedModeBanner: AppConfig.isDebugMode,
            // Entire app UI (including cards) stays dark. Mapbox day/dusk is
            // driven by [AppSettings.themeMode] (see [MapAppearance]).
            theme: MesozoicaTheme.dark,
            darkTheme: MesozoicaTheme.dark,
            themeMode: ThemeMode.dark,
            builder: (context, child) {
              // Above the root Navigator so drawers / sheets / dialogs
              // never cover the XP badge.
              return AppUpdateGate(
                update: appUpdate,
                child: CelebrationHost(
                  child: Stack(
                    fit: StackFit.expand,
                    children: [?child, const XpAwardOverlay()],
                  ),
                ),
              );
            },
            home: const AppShell(),
          );
        },
      ),
    );
  }
}
