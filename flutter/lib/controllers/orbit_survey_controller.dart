import '../config/game_config.dart';
import '../models/orbit_survey_kind.dart';
import 'timed_tool_session_controller.dart';

/// Active timed Orbit Survey session (period mosaic overlay).
class OrbitSurveyController extends TimedToolSessionController {
  OrbitSurveyController({super.toolService, super.siteService});

  @override
  String get actionKey => OrbitSurveyKind.actionKey;
  @override
  String get toolName => OrbitSurveyKind.toolName;
  @override
  bool matchesTool(String name) => OrbitSurveyKind.matchesToolName(name);
  @override
  String get ensureReason => 'orbit_survey';
  @override
  double get configAccuracy =>
      GameConfig.instance.toolActions.orbitSurvey.accuracy;

  double get rangeM =>
      session?.resolvedRangeM ??
      GameConfig.instance.toolActions.orbitSurvey.resolvedRangeM;

  @override
  double? get discoveryRadiusM => rangeM;
  @override
  Iterable<(double, double)> get ensurePoints => [
    if (origin case final o?) (o.latitude, o.longitude),
  ];
  @override
  double? get moveRefreshM => 15;
}
