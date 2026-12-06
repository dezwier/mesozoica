import 'dart:async';

import 'package:flutter/foundation.dart';
import 'package:geolocator/geolocator.dart';
import 'package:latlong2/latlong.dart';

import '../config/game_config.dart';
import '../controllers/field_discovery_coordinator.dart';
import '../models/site.dart';
import '../models/tool.dart';
import '../models/tool_session.dart';
import '../services/location_service.dart';
import '../services/site_service.dart';
import '../services/tool_service.dart';
import 'timed_session_remaining.dart';

/// An active timed tool session with a map overlay (Orbit Survey, Terrain Echo, Formation
/// Map): restore and start on the server, a countdown, a wider discoverable-site fetch while
/// active, and field sites topped up where the overlay looks.
///
/// Subclasses name the tool and say what differs: the discovery radius, where to ensure
/// field sites, and whether moving refreshes the overlay.
abstract class TimedToolSessionController extends ChangeNotifier {
  TimedToolSessionController({ToolService? toolService, SiteService? siteService})
    : toolService = toolService ?? ToolService(),
      _siteService = siteService ?? SiteService();

  @protected
  final ToolService toolService;
  final SiteService _siteService;

  FieldDiscoveryCoordinator? _discovery;
  LocationService? _location;
  VoidCallback? _discoveryListener;
  VoidCallback? _locationListener;

  ToolSession? _session;
  ToolSummary? _tool;
  bool _activating = false;
  String? _message;
  bool _requestShowOnMap = false;
  Timer? _tickTimer;
  LatLng? _lastOrigin;
  int _sitesRevision = 0;

  /// Countdown for HUD / tool cards — does not trigger [notifyListeners].
  final ValueNotifier<Duration?> remainingListenable = ValueNotifier<Duration?>(
    null,
  );

  // ---------------------------------------------------------------- per tool

  String get actionKey;
  String get toolName;
  bool matchesTool(String name);

  /// Field-site ensure reason, and the name in debug logs.
  String get ensureReason;
  double get configAccuracy;

  /// How far the discoverable cache reaches while active; null: leave it.
  double? get discoveryRadiusM;

  /// Where to ask the server to top up field sites.
  Iterable<(double, double)> get ensurePoints;

  /// Refresh the overlay after moving this far; null: the overlay ignores location.
  double? get moveRefreshM => null;

  /// Also top up field sites when a session is restored from the server.
  bool get ensureOnRestore => false;

  @protected
  Future<ToolSession> startSession(ToolSummary tool) =>
      toolService.startToolSession(toolId: tool.id);

  // ---------------------------------------------------------------- state

  bool get isActive =>
      _session != null && _session!.isActive && !_session!.isExpired;
  ToolSession? get session => _session;
  ToolSummary? get tool => _tool;
  bool get isActivating => _activating;
  String? get message => _message;
  bool get requestShowOnMap => _requestShowOnMap;

  /// Bumps when discoverable sites or the overlay origin change.
  int get sitesRevision => _sitesRevision;

  Duration? get remaining => remainingListenable.value;

  double get accuracy => _session?.accuracy ?? configAccuracy;

  LatLng? get origin => _location?.currentLocation;

  @protected
  LocationService? get location => _location;

  List<SiteSummary> get discoverableSites =>
      _discovery?.discoverableCache ?? const [];

  void bind({
    required FieldDiscoveryCoordinator discovery,
    required LocationService location,
  }) {
    if (_discovery == discovery && _location == location) {
      unawaited(restoreActiveSession());
      return;
    }
    _unbindListeners();
    _discovery = discovery;
    _location = location;
    _discoveryListener = _onDiscoveryChanged;
    discovery.addListener(_discoveryListener!);
    if (moveRefreshM != null) {
      _locationListener = _onLocationChanged;
      location.addListener(_locationListener!);
    }
    unawaited(restoreActiveSession());
  }

  Future<void> restoreActiveSession() async {
    if (_activating) return;
    try {
      final session = await toolService.fetchActiveSession(
        actionKey: actionKey,
      );
      if (session == null || !session.isActive || session.isExpired) {
        if (_session != null && !isActive) {
          await stop(notifyServer: false);
        }
        return;
      }
      if (_session?.sessionId == session.sessionId && isActive) {
        _session = session;
        _ensureTickTimer();
        await _syncDiscoveryRadius(forceRefresh: false);
        return;
      }
      _session = session;
      _tool = null;
      _ensureTickTimer();
      await _syncDiscoveryRadius(forceRefresh: true);
      if (ensureOnRestore) unawaited(_ensureFieldSites());
      _message = '$toolName active';
      _bumpSitesRevision();
      notifyListeners();
    } catch (error) {
      debugPrint('$ensureReason restore failed: $error');
    }
  }

  void consumeShowOnMapRequest() {
    _requestShowOnMap = false;
  }

  Future<void> activate(ToolSummary tool) async {
    if (!tool.isOwned) return;
    if (!matchesTool(tool.name)) return;

    _activating = true;
    _message = null;
    notifyListeners();
    try {
      final session = await startSession(tool);
      _session = session;
      _tool = tool;
      _requestShowOnMap = true;
      _ensureTickTimer();
      await _syncDiscoveryRadius(forceRefresh: true);
      unawaited(_ensureFieldSites());
      _message = '$toolName active';
      _bumpSitesRevision();
    } catch (error) {
      _message = error.toString();
    } finally {
      _activating = false;
      notifyListeners();
    }
  }

  Future<void> stop({bool notifyServer = true}) async {
    _tickTimer?.cancel();
    _tickTimer = null;
    final hadSession = _session != null;
    if (notifyServer && hadSession) {
      try {
        await toolService.cancelSession(_session!.sessionId);
      } catch (_) {
        // Local stop still clears overlays.
      }
    }
    _session = null;
    _tool = null;
    _lastOrigin = null;
    _discovery?.setCacheRadiusOverrideKm(null);
    _message = null;
    remainingListenable.value = null;
    _bumpSitesRevision();
    if (hadSession) notifyListeners();
  }

  /// Clear local UI when another tool session took over on the server.
  void clearLocalSession() {
    if (_session == null) return;
    unawaited(stop(notifyServer: false));
  }

  void _onDiscoveryChanged() {
    if (!isActive) return;
    _bumpSitesRevision();
    notifyListeners();
  }

  void _onLocationChanged() {
    if (!isActive) return;
    final loc = _location?.currentLocation;
    final threshold = moveRefreshM;
    if (loc == null || threshold == null) return;
    final prev = _lastOrigin;
    if (prev == null ||
        Geolocator.distanceBetween(
              prev.latitude,
              prev.longitude,
              loc.latitude,
              loc.longitude,
            ) >=
            threshold) {
      _lastOrigin = loc;
      _bumpSitesRevision();
      notifyListeners();
    }
    final rem = remaining;
    if (rem != null && rem <= Duration.zero) {
      unawaited(stop(notifyServer: false));
    }
  }

  Future<void> _syncDiscoveryRadius({required bool forceRefresh}) async {
    final discovery = _discovery;
    final radiusM = discoveryRadiusM;
    if (discovery == null || !isActive || radiusM == null) return;
    discovery.setCacheRadiusOverrideKm(radiusM / 1000.0);
    if (forceRefresh) {
      await discovery.refreshDiscoverableCache(force: true);
    }
  }

  Future<void> _ensureFieldSites() async {
    final points = ensurePoints.toList();
    if (points.isEmpty) return;
    // The server ignores the client radius and uses its square density; the global
    // nearby hint is sent for logging/compat only.
    final radiusKm = GameConfig.instance.siteGeneration.client.nearbyRadiusKm;
    try {
      for (final point in points) {
        await _siteService.requestFieldSiteEnsure(
          lat: point.$1,
          lon: point.$2,
          radiusKm: radiusKm,
          reason: ensureReason,
        );
      }
      await _discovery?.refreshDiscoverableCache(force: true);
      _bumpSitesRevision();
      notifyListeners();
    } catch (error) {
      debugPrint('$ensureReason ensure failed: $error');
    }
  }

  void _ensureTickTimer() {
    _tickTimer?.cancel();
    _syncRemaining();
    _tickTimer = Timer.periodic(const Duration(milliseconds: 250), (_) {
      if (_syncRemaining()) return;
      if (!isActive) {
        unawaited(stop(notifyServer: false));
      }
    });
  }

  /// Returns true when the session expired and local cleanup was started.
  bool _syncRemaining() {
    return syncTimedSessionRemaining(
      session: _session,
      remainingListenable: remainingListenable,
      onExpired: () => unawaited(stop(notifyServer: false)),
    );
  }

  void _bumpSitesRevision() {
    _sitesRevision++;
  }

  void _unbindListeners() {
    if (_discovery != null && _discoveryListener != null) {
      _discovery!.removeListener(_discoveryListener!);
    }
    if (_location != null && _locationListener != null) {
      _location!.removeListener(_locationListener!);
    }
    _discoveryListener = null;
    _locationListener = null;
  }

  @override
  void dispose() {
    _tickTimer?.cancel();
    _unbindListeners();
    remainingListenable.dispose();
    super.dispose();
  }
}
