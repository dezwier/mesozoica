import 'package:latlong2/latlong.dart';

import '../config/game_config.dart';
import '../models/formation_map_kind.dart';
import '../models/tool.dart';
import '../models/tool_session.dart';
import '../utils/survey_grid.dart';
import 'timed_tool_session_controller.dart';

/// Active timed Formation Map session (fixed rock-type square overlay).
///
/// Uses the same fixed world grid as field-site density
/// ([SiteGenerationConfig.cellSizeM]). Ensure tops up every cell in the
/// footprint (server also enqueues on session start).
class FormationMapController extends TimedToolSessionController {
  FormationMapController({super.toolService, super.siteService});

  @override
  String get actionKey => FormationMapKind.actionKey;
  @override
  String get toolName => FormationMapKind.toolName;
  @override
  bool matchesTool(String name) => FormationMapKind.matchesToolName(name);
  @override
  String get ensureReason => 'formation_map';
  @override
  double get configAccuracy =>
      GameConfig.instance.toolActions.formationMap.accuracy;
  @override
  bool get ensureOnRestore => true;

  /// The square is fixed where the session started.
  @override
  Future<ToolSession> startSession(ToolSummary tool) {
    final loc = location?.currentLocation;
    return toolService.startToolSession(
      toolId: tool.id,
      lat: loc?.latitude,
      lon: loc?.longitude,
    );
  }

  double get widenessM =>
      session?.widenessM ??
      GameConfig.instance.toolActions.formationMap.resolvedWidenessM;

  /// Same fixed grid as field-site density.
  double get cellSizeM =>
      session?.cellSizeM ?? GameConfig.instance.siteGeneration.cellSizeM;

  LatLng? get center {
    final s = session;
    if (s == null) return null;
    return LatLng(s.centerLat, s.centerLon);
  }

  GridFootprint? get footprint {
    final c = center;
    if (c == null) return null;
    return footprintForCenter(
      c.latitude,
      c.longitude,
      widenessM: widenessM,
      cellSizeM: cellSizeM,
    );
  }

  /// Widen the discoverable fetch so the square can paint existing sites.
  @override
  double? get discoveryRadiusM => footprint?.halfDiagonalM;

  /// Every density cell covered by the square.
  @override
  Iterable<(double, double)> get ensurePoints =>
      footprint?.cellCenters() ?? const [];
}
