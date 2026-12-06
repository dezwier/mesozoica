import '../config/game_config.dart';
import '../models/terrain_echo_kind.dart';
import 'timed_tool_session_controller.dart';

/// Active timed Terrain Echo session (vintage radar overlay).
class TerrainEchoController extends TimedToolSessionController {
  TerrainEchoController({super.toolService, super.siteService});

  @override
  String get actionKey => TerrainEchoKind.actionKey;
  @override
  String get toolName => TerrainEchoKind.toolName;
  @override
  bool matchesTool(String name) => TerrainEchoKind.matchesToolName(name);
  @override
  String get ensureReason => 'terrain_echo';
  @override
  double get configAccuracy =>
      GameConfig.instance.toolActions.terrainEcho.accuracy;

  double get rangeM =>
      session?.rangeM ?? GameConfig.instance.toolActions.terrainEcho.rangeM;

  double get ringIncrementM =>
      GameConfig.instance.toolActions.terrainEcho.ringIncrementM;

  double get sweepPeriodS =>
      GameConfig.instance.toolActions.terrainEcho.sweepPeriodS;

  @override
  double? get discoveryRadiusM => rangeM;
  @override
  Iterable<(double, double)> get ensurePoints => [
    if (origin case final o?) (o.latitude, o.longitude),
  ];
  @override
  double? get moveRefreshM => 5;
}
