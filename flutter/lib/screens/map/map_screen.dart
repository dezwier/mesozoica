import 'dart:async';

import 'package:flutter/material.dart';
import 'package:lfd_account/lfd_account.dart';
import 'package:flutter_map/flutter_map.dart';
import 'package:latlong2/latlong.dart';
import 'package:provider/provider.dart';

import '../../config/map_config.dart';
import '../../controllers/aerial_session_controller.dart';
import '../../controllers/auth_controller.dart';
import '../../controllers/catalog_mode_controller.dart';
import '../../controllers/field_discovery_coordinator.dart';
import '../../controllers/field_session_coordinator.dart';
import '../../controllers/formation_map_controller.dart';
import '../../controllers/orbit_survey_controller.dart';
import '../../controllers/main_param_buff_controller.dart';
import '../../controllers/disguise_session_controller.dart';
import '../../models/disguise_tool_kind.dart';
import '../../widgets/common/app_toast.dart';
import '../../widgets/map/disguise_hud.dart';
import '../../controllers/terrain_echo_controller.dart';
import '../../controllers/fossil_catalog_controller.dart';
import '../../controllers/guidance_session_controller.dart';
import '../../controllers/map_controller.dart' as map_data;
import '../../controllers/site_catalog_controller.dart';
import '../../controllers/site_exploration_controller.dart';
import '../../controllers/splash_hold_controller.dart';
import '../../controllers/map_appearance.dart';
import '../../controllers/tool_catalog_controller.dart';
import '../../models/site.dart';
import '../../models/site_map_filters.dart';
import '../../models/tool_session.dart';
import '../../services/location_service.dart';
import '../../services/site_service.dart';
import '../../shell/map_chrome_insets.dart';
import '../../theme/map_chrome_theme.dart';
import '../../shell/map_top_chrome.dart';
import '../../widgets/common/chrome_fab.dart';
import '../../widgets/dino/dinosaur_filter_fab.dart';
import '../../widgets/map/aerial_draw_overlay.dart';
import '../../widgets/map/aerial_hud.dart';
import '../../widgets/map/main_param_buff_hud.dart';
import '../../widgets/map/field_data_purge_dialog.dart';
import '../../widgets/map/formation_map_hud.dart';
import '../../widgets/map/orbit_survey_hud.dart';
import '../../widgets/map/terrain_echo_hud.dart';
import '../../widgets/map/guidance_overlay.dart';
import '../../widgets/map/map_control_buttons.dart';
import '../../widgets/map/map_perf_hud.dart';
import '../../utils/map_visible_bounds.dart';
import '../../widgets/map/mapbox_camera_coordinator.dart';
import '../../widgets/map/mapbox_field_map.dart';
import '../../widgets/map/mapbox_site_annotations.dart';
import '../../widgets/map/site_filter_sheet.dart';
import '../../widgets/map/site_map_card_dialog.dart';

part 'map_screen_camera.dart';
part 'map_screen_field_ops.dart';

class MapScreen extends StatefulWidget {
  const MapScreen({
    super.key,
    this.isActive = false,
    this.showControls = true,
    this.highPrecisionGps = false,
    this.freezeMotion = false,
  });

  final bool isActive;

  /// When false, hides zoom / location / filter FABs (e.g. Catalog/Tools overlay).
  final bool showControls;

  /// Keep map-grade GPS (tight distance filter) even when [isActive] is false.
  ///
  /// Used while a site card is open over the map so documentation progress on the
  /// card back update as often as they do on the live map.
  final bool highPrecisionGps;

  /// Pause heading / follow / high-rate GPS without tearing down Mapbox markers
  /// (field assistant). Unlike [isActive]=false, leaves map overlays up and
  /// does not dim the map.
  final bool freezeMotion;

  @override
  State<MapScreen> createState() => _MapScreenState();
}

class _MapScreenState extends State<MapScreen>
    with
        WidgetsBindingObserver,
        _MapScreenCameraMixin,
        _MapScreenFieldOpsMixin {
  /// Mapbox's native view clears to white when the app is backgrounded, and
  /// on iOS that view is composited above the Flutter dim and cards until the
  /// next frame. Drop it as soon as we leave, and keep it dropped until the
  /// cards close, so resume shows the dim with the cards still on top.
  bool _suppressPlatformMap = false;

  /// Cover a freshly recreated map until it has painted, so closing the cards
  /// does not flash the blank style.
  bool _coverUntilPainted = false;

  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addObserver(this);
    _activateIfNeeded();
    if (!MapConfig.hasMapboxAccessToken) {
      WidgetsBinding.instance.addPostFrameCallback((_) {
        if (!mounted) return;
        _dismissSplash();
      });
    }
    _splashSafetyTimer = Timer(const Duration(seconds: 20), () {
      if (!mounted || _splashDismissed) return;
      _dismissSplash();
    });
  }

  @override
  void didUpdateWidget(covariant MapScreen oldWidget) {
    super.didUpdateWidget(oldWidget);
    if (widget.isActive && _suppressPlatformMap) {
      _suppressPlatformMap = false;
      _coverUntilPainted = true;
    }
    // Parent rebuilds (shell setState, auth, splash) recreate MapScreen; only
    // react when map foreground / GPS preference actually changes — otherwise
    // startTracking would refetch /api/.../sessions/active on every notify.
    if (oldWidget.isActive != widget.isActive ||
        oldWidget.highPrecisionGps != widget.highPrecisionGps ||
        oldWidget.freezeMotion != widget.freezeMotion) {
      _activateIfNeeded();
    }
  }

  @override
  void didChangeAppLifecycleState(AppLifecycleState state) {
    if (!mounted || state == AppLifecycleState.resumed) return;
    // Stay suppressed across resume. Putting Mapbox back while the cards are
    // up is what paints the bright white map over them.
    if (widget.isActive || _suppressPlatformMap) return;
    setState(() => _suppressPlatformMap = true);
  }

  @override
  void dispose() {
    WidgetsBinding.instance.removeObserver(this);
    _disposeFieldOpsMixin();
    _disposeCameraMixin();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final isFieldMode = context.watch<CatalogModeController>().isField;
    final auth = context.watch<AuthController>();
    final isAdmin = auth.isAdmin;
    final showAdminUi = auth.showAdminUi;
    final adminMode = auth.adminModeEnabled;
    final themeController = context.watch<MapAppearance>();
    final basemapTheme = themeController.mapBasemapTheme;
    final mapBrightness = themeController.resolveMapBrightness(context);
    final user = auth.currentUser;
    final avatarId = user == null
        ? null
        : Avatars.resolve(user.avatar, seed: user.id);
    final aerialRecon = context.watch<AerialSessionController>();
    final aerialDrawMode = aerialRecon.isDrawMode;
    final guidance = context.watch<GuidanceSessionController>();
    final orbitSurvey = context.watch<OrbitSurveyController>();
    final formationMap = context.watch<FormationMapController>();
    final terrainEcho = context.watch<TerrainEchoController>();
    final mainParamBuff = context.watch<MainParamBuffController>();
    final disguise = context.watch<DisguiseSessionController>();

    if (guidance.requestShowOnMap) {
      WidgetsBinding.instance.addPostFrameCallback((_) {
        if (!mounted) return;
        final g = context.read<GuidanceSessionController>();
        if (!g.requestShowOnMap) return;
        g.consumeShowOnMapRequest();
        _ensureGuidanceVisibleOnMap();
      });
    }

    if (orbitSurvey.requestShowOnMap) {
      WidgetsBinding.instance.addPostFrameCallback((_) {
        if (!mounted) return;
        final f = context.read<OrbitSurveyController>();
        if (!f.requestShowOnMap) return;
        f.consumeShowOnMapRequest();
        _ensureGuidanceVisibleOnMap();
      });
    }

    if (formationMap.requestShowOnMap) {
      WidgetsBinding.instance.addPostFrameCallback((_) {
        if (!mounted) return;
        final f = context.read<FormationMapController>();
        if (!f.requestShowOnMap) return;
        f.consumeShowOnMapRequest();
        _ensureGuidanceVisibleOnMap();
      });
    }

    if (terrainEcho.requestShowOnMap) {
      WidgetsBinding.instance.addPostFrameCallback((_) {
        if (!mounted) return;
        final e = context.read<TerrainEchoController>();
        if (!e.requestShowOnMap) return;
        e.consumeShowOnMapRequest();
        _ensureGuidanceVisibleOnMap();
      });
    }

    if (mainParamBuff.requestShowOnMap) {
      WidgetsBinding.instance.addPostFrameCallback((_) {
        if (!mounted) return;
        final b = context.read<MainParamBuffController>();
        if (!b.requestShowOnMap) return;
        b.consumeShowOnMapRequest();
        _ensureGuidanceVisibleOnMap();
      });
    }

    if (disguise.requestShowOnMap) {
      WidgetsBinding.instance.addPostFrameCallback((_) {
        if (!mounted) return;
        final d = context.read<DisguiseSessionController>();
        if (!d.requestShowOnMap) return;
        d.consumeShowOnMapRequest();
        _ensureGuidanceVisibleOnMap();
      });
    }

    return Consumer<map_data.MapController>(
      builder: (context, mapData, _) {
        final locationService = context.read<LocationService>();
        WidgetsBinding.instance.addPostFrameCallback((_) {
          if (!mounted) return;
          if (!showAdminUi && mapData.showAllFieldSites) {
            mapData.setShowAllFieldSites(false);
          }
          _setInitialCamera(locationService: locationService);
          _maybeFollowAerialScout();
          _consumePendingFocus();
          _consumePendingAerialFocus();
          _consumePendingDrawCamera();
        });

        final startCenter =
            locationService.locationListenable.value ??
            locationService.currentLocation ??
            MapConfig.defaultCenter;
        final topInset = MapChromeInsets.top(context);
        final fabBottom = MapChromeInsets.fabBottom(context);

        return Stack(
          children: [
            if (!MapConfig.hasMapboxAccessToken)
              const ColoredBox(
                color: Color(0xFFE8DFD4),
                child: Center(
                  child: Padding(
                    padding: EdgeInsets.all(24),
                    child: Text(
                      'Mapbox token missing.\nRun with ./run.sh so '
                      '.dart_defines.json is applied.',
                      textAlign: TextAlign.center,
                    ),
                  ),
                ),
              )
            else
              Positioned.fill(
                child: _suppressPlatformMap
                    ? const ColoredBox(color: Color(0xFF141210))
                    : TickerMode(
                        enabled: widget.isActive,
                        child: MapboxFieldMap(
                          camera: _mapboxCamera,
                          rotateWithHeading:
                              aerialDrawMode || widget.freezeMotion
                              ? false
                              : _rotateMap,
                          mapActive: widget.isActive,
                          sites: mapData.filteredGeoSites,
                          selectedSite: mapData.selectedSite,
                          markerDatasetKey: mapData.mapMarkerDatasetKey(
                            isFieldMode: isFieldMode,
                          ),
                          currentLocation: locationService.currentLocation,
                          locationListenable:
                              locationService.locationListenable,
                          headingDeg: locationService.headingDeg,
                          headingListenable: locationService.headingListenable,
                          followUser: aerialDrawMode || widget.freezeMotion
                              ? false
                              : (_followUser || _rotateMap),
                          initialCenter: startCenter,
                          initialZoom: _zoomLevel,
                          basemapTheme: basemapTheme,
                          brightness: mapBrightness,
                          avatarId: avatarId,
                          rotateCardCount: _rotateCardCount,
                          aerialRecon: aerialRecon,
                          orbitSurvey: orbitSurvey,
                          formationMap: formationMap,
                          disguisedSiteId: disguise.isActive
                              ? disguise.coveredSiteId
                              : null,
                          showAerialReconOverlays: isFieldMode,
                          showPastAerialRoutes:
                              mapData.filters.showPastAerialRoutes,
                          onSiteTap: aerialDrawMode ? (_) {} : _onSiteTap,
                          onFollowCancelled: () {
                            // Rotate mode is always locked to the user.
                            if (_rotateMap) return;
                            if (_followUser || _followAerialScout) {
                              setState(() {
                                _followUser = false;
                                _followAerialScout = false;
                                _aerialFocusAnimating = false;
                              });
                              // Guidance sessions keep running until Stop / expiry.
                            }
                          },
                          onRotatePinchZoomOut: _exitToNorthFixedCentered,
                          onLocationPuckTap: aerialDrawMode
                              ? () {}
                              : _enterRotationMode,
                          onZoomChanged: _onMapboxZoomChanged,
                          onReadyChanged: (ready) {
                            if (!mounted) return;
                            setState(() {
                              _mapboxReady = ready;
                              if (ready) _coverUntilPainted = false;
                            });
                            if (ready) {
                              _consumePendingFocus();
                              _consumePendingAerialFocus();
                              _consumePendingDrawCamera();
                              _setInitialCamera(
                                locationService: locationService,
                              );
                              _dismissSplash();
                            }
                          },
                          onError: _onMapboxError,
                        ),
                      ),
              ),
            // Dim while the map is only a backdrop, and while a map that was
            // removed for an app switch is painting again.
            if (!widget.isActive || _coverUntilPainted)
              const Positioned.fill(
                child: IgnorePointer(
                  child: ColoredBox(color: MapChromeTheme.mapScrim),
                ),
              ),
            // Fade under tool HUDs so chips can slide over the scrim.
            if (widget.isActive && !aerialDrawMode && widget.showControls)
              const MapTopFade(),
            // Tool HUDs: above map + fade, below shell chrome (profile / bar).
            if (widget.isActive &&
                !aerialDrawMode &&
                aerialRecon.hudSession != null)
              const AerialHud(),
            if (widget.isActive && !aerialDrawMode && guidance.isActive)
              GuidanceOverlay(
                rotateWithHeading: _rotateMap,
                followUser: _followUser || _rotateMap,
              ),
            if (widget.isActive && !aerialDrawMode && orbitSurvey.isActive)
              const OrbitSurveyHud(),
            if (widget.isActive && !aerialDrawMode && formationMap.isActive)
              const FormationMapHud(),
            if (widget.isActive && !aerialDrawMode && terrainEcho.isActive)
              const TerrainEchoHud(),
            if (widget.isActive && !aerialDrawMode && mainParamBuff.isActive)
              const MainParamBuffHud(),
            if (widget.isActive &&
                !aerialDrawMode &&
                (disguise.isPickMode || disguise.isActive))
              const DisguiseHud(),
            if (showAdminUi && widget.isActive && !aerialDrawMode)
              Positioned(
                top: topInset,
                left: 8,
                child: MapPerfHud(
                  rotateMap: _rotateMap,
                  followUser: _followUser || _rotateMap,
                  mapActive: widget.isActive,
                  mapboxReady: _mapboxReady,
                  rotateCardCount: _rotateCardCount,
                ),
              ),
            if (_mapboxBannerMessage != null)
              Positioned(
                top: topInset,
                left: 16,
                right: 16,
                child: Material(
                  color: Theme.of(
                    context,
                  ).colorScheme.errorContainer.withValues(alpha: 0.92),
                  borderRadius: BorderRadius.circular(12),
                  child: Padding(
                    padding: const EdgeInsets.symmetric(
                      horizontal: 12,
                      vertical: 10,
                    ),
                    child: Row(
                      children: [
                        Expanded(
                          child: Text(
                            _mapboxBannerMessage!,
                            style: Theme.of(context).textTheme.bodySmall,
                          ),
                        ),
                        IconButton(
                          visualDensity: VisualDensity.compact,
                          onPressed: () =>
                              setState(() => _mapboxBannerMessage = null),
                          icon: const Icon(Icons.close, size: 18),
                        ),
                      ],
                    ),
                  ),
                ),
              ),
            if (_scanBannerMessage != null && !aerialDrawMode)
              Positioned(
                top: topInset,
                left: 16,
                right: 16,
                child: Material(
                  color: Theme.of(
                    context,
                  ).colorScheme.primaryContainer.withValues(alpha: 0.92),
                  borderRadius: BorderRadius.circular(12),
                  child: Padding(
                    padding: const EdgeInsets.symmetric(
                      horizontal: 12,
                      vertical: 10,
                    ),
                    child: Row(
                      children: [
                        Icon(
                          Icons.radar_outlined,
                          size: 18,
                          color: Theme.of(
                            context,
                          ).colorScheme.onPrimaryContainer,
                        ),
                        const SizedBox(width: 8),
                        Expanded(
                          child: Text(
                            _scanBannerMessage!,
                            style: Theme.of(context).textTheme.bodySmall
                                ?.copyWith(
                                  color: Theme.of(
                                    context,
                                  ).colorScheme.onPrimaryContainer,
                                ),
                          ),
                        ),
                      ],
                    ),
                  ),
                ),
              ),
            if (mapData.error != null && !aerialDrawMode)
              Positioned(
                top: topInset,
                left: 16,
                right: 16,
                child: Material(
                  color: Theme.of(
                    context,
                  ).colorScheme.errorContainer.withValues(alpha: 0.92),
                  borderRadius: BorderRadius.circular(12),
                  child: Padding(
                    padding: const EdgeInsets.symmetric(
                      horizontal: 12,
                      vertical: 10,
                    ),
                    child: Row(
                      children: [
                        Expanded(
                          child: Text(
                            mapData.error!,
                            style: Theme.of(context).textTheme.bodySmall,
                          ),
                        ),
                        IconButton(
                          visualDensity: VisualDensity.compact,
                          onPressed: mapData.refresh,
                          icon: const Icon(Icons.refresh, size: 18),
                          tooltip: 'Retry',
                        ),
                      ],
                    ),
                  ),
                ),
              ),
            if (!aerialDrawMode && widget.showControls)
              MapControlButtons(
                currentZoom: _zoomLevel,
                onZoomChanged: _onZoomChanged,
                locationFabMode: _locationFabMode,
                onLocationFabPressed: () =>
                    _onLocationFabPressed(locationService),
                bottom: fabBottom,
                leadingActions: [
                  if (isAdmin) ...[
                    if (isFieldMode && showAdminUi) ...[
                      ChromeFab(
                        heroTag: 'show_all_field_sites',
                        tone: mapData.showAllFieldSites
                            ? ChromeFabTone.warm
                            : ChromeFabTone.grey,
                        active: mapData.showAllFieldSites,
                        onPressed: () {
                          final enabling = !mapData.showAllFieldSites;
                          mapData.setShowAllFieldSites(enabling);
                          if (enabling) {
                            unawaited(_loadSitesInViewport());
                          }
                        },
                        tooltip: mapData.showAllFieldSites
                            ? 'Hide sites in view'
                            : 'Show all sites in view',
                        child: Icon(
                          mapData.showAllFieldSites
                              ? Icons.visibility
                              : Icons.visibility_outlined,
                        ),
                      ),
                      ChromeFab(
                        heroTag: 'scan_field_area',
                        tone: ChromeFabTone.grey,
                        onPressed: _onScanFieldArea,
                        tooltip: 'Scan map center for field sites',
                        child: const Icon(Icons.radar_outlined),
                      ),
                      ChromeFab(
                        heroTag: 'purge_field_data',
                        tone: ChromeFabTone.grey,
                        onPressed: _onPurgeFieldData,
                        tooltip: 'Delete field data',
                        child: const Icon(Icons.delete_forever_outlined),
                      ),
                    ],
                    ChromeFab(
                      heroTag: 'admin_mode_toggle',
                      tone: adminMode ? ChromeFabTone.warm : ChromeFabTone.grey,
                      active: adminMode,
                      onPressed: auth.toggleAdminMode,
                      tooltip: adminMode
                          ? 'Exit admin mode'
                          : 'Enter admin mode',
                      child: Icon(
                        adminMode
                            ? Icons.admin_panel_settings
                            : Icons.admin_panel_settings_outlined,
                      ),
                    ),
                  ],
                ],
                filterFab: DinosaurFilterFab(
                  heroTag: 'site_filter_fab',
                  hasActiveFilters: mapData.hasActiveFilters,
                  onPressed: () => _openFilterSheet(mapData, isFieldMode),
                ),
              ),
            Selector<LocationService, String?>(
              selector: (_, loc) => loc.error,
              builder: (context, locationError, _) {
                if (locationError == null || aerialDrawMode) {
                  return const SizedBox.shrink();
                }
                return Positioned(
                  top: topInset + (mapData.loading || isFieldMode ? 44 : 0),
                  left: 16,
                  right: 16,
                  child: Material(
                    color: Theme.of(context).colorScheme.surfaceContainerHighest
                        .withValues(alpha: 0.92),
                    borderRadius: BorderRadius.circular(12),
                    child: Padding(
                      padding: const EdgeInsets.symmetric(
                        horizontal: 12,
                        vertical: 10,
                      ),
                      child: Text(
                        locationError,
                        style: Theme.of(context).textTheme.bodySmall,
                      ),
                    ),
                  ),
                );
              },
            ),
            if (aerialDrawMode && widget.isActive)
              AerialDrawOverlay(
                camera: _mapboxCamera,
                currentZoom: _zoomLevel,
                onZoomChanged: _onZoomChanged,
              ),
          ],
        );
      },
    );
  }
}
