import 'package:latlong2/latlong.dart';

import 'package:mesozoica/config/api_endpoints.dart';
import 'package:mesozoica/config/app_config.dart';
import 'package:mesozoica/models/tool.dart';
import 'package:mesozoica/models/tool_session.dart';

import 'catalog_repository.dart';

class ToolService extends CatalogRepository {
  ToolService({super.client, super.transport});

  @override
  String get logName => 'ToolService';

  @override
  Exception error(String message) => ToolServiceException(message);

  Future<ToolListResponse> fetchTools({
    int limit = 200,
    int offset = 0,
    String sort = 'category',
    String mode = 'inventory',
    String? seed,
    String? q,
    Set<String> categories = const {},
    bool hasCustomImage = false,
    bool showAll = false,
  }) async {
    final uri = ApiEndpoints.toolsUri(
      limit: limit,
      offset: offset,
      sort: sort,
      mode: mode,
      seed: seed,
      q: q,
      categories: categories,
      hasCustomImage: hasCustomImage,
      showAll: showAll,
    );
    return ToolListResponse.fromJson(
      await getJson(
        uri,
        failure: 'Failed to load tools',
        invalid: 'Invalid tools response',
      ),
    );
  }

  Future<List<ToolCategoryOption>> fetchCategories({
    bool showAll = false,
    String mode = 'inventory',
  }) async {
    final decoded = await getJson(
      ApiEndpoints.toolCategoriesUri(showAll: showAll, mode: mode),
      failure: 'Failed to load tool categories',
      invalid: 'Invalid tool categories response',
    );
    final rawItems = decoded['items'];
    if (rawItems is! List) return const [];
    return rawItems
        .whereType<Map<String, dynamic>>()
        .map(ToolCategoryOption.fromJson)
        .where((item) => item.value.isNotEmpty)
        .toList(growable: false);
  }

  Future<ToolSummary> fetchToolById(int id) async {
    return ToolSummary.fromJson(
      await getJson(
        ApiEndpoints.toolUri(id),
        notFound: 'Tool not found',
        failure: 'Failed to load tool',
        invalid: 'Invalid tool response',
      ),
    );
  }

  Future<List<String>> listToolImageVersions() async {
    final decoded = await getJson(
      ApiEndpoints.toolImageVersionsUri(),
      failure: 'Failed to load tool image versions',
      invalid: 'Invalid tool image versions response',
    );
    return imageVersionNames(decoded, 'Invalid tool image versions items');
  }

  Future<ToolSummary> collectTool(int id, {required String version}) async {
    return ToolSummary.fromJson(
      await postJson(
        ApiEndpoints.toolCollectUri(id),
        logDetail: 'version=$version',
        body: {'version': version},
        failure: 'Failed to collect tool',
        invalid: 'Invalid collect response',
      ),
    );
  }

  Future<void> discardTool(int toolId) => postNoContent(
    ApiEndpoints.toolDiscardUri(toolId),
    failure: 'Failed to discard tool',
  );

  Future<ToolSessionListResponse> fetchToolSessions(int toolId) async {
    return ToolSessionListResponse.fromJson(
      await getJson(
        ApiEndpoints.toolSessionsUri(toolId),
        failure: 'Failed to load tool sessions',
        invalid: 'Invalid tool sessions response',
      ),
    );
  }

  Future<ToolSummary> updateToolParams(
    int toolId,
    Map<String, dynamic> params,
  ) async {
    return ToolSummary.fromJson(
      await patchJson(
        Uri.parse('${AppConfig.baseApiUrl}/api/v1/tools/$toolId/params'),
        body: {'params': params},
        failure: 'Failed to update tool params',
        invalid: 'Invalid update params response',
      ),
    );
  }

  Future<ToolSession> startToolSession({
    required int toolId,
    List<LatLng>? route,
    LatLng? origin,
    double? lat,
    double? lon,
    int? siteId,
  }) async {
    final uri = ApiEndpoints.toolSessionsUri(toolId);
    final body = <String, dynamic>{};
    if (route != null) {
      body['route'] = [
        for (final point in route)
          {'lat': point.latitude, 'lon': point.longitude},
      ];
    }
    if (origin != null) {
      body['origin_lat'] = origin.latitude;
      body['origin_lon'] = origin.longitude;
    }
    if (lat != null) body['lat'] = lat;
    if (lon != null) body['lon'] = lon;
    if (siteId != null) body['site_id'] = siteId;
    return ToolSession.fromJson(
      await postJson(
        uri,
        body: body,
        ok: const {201, 202},
        detailFromBody: true,
        timeout: const Duration(seconds: 30),
        failure: 'Failed to start tool session',
        invalid: 'Invalid tool session response',
      ),
    );
  }

  Future<List<ToolSession>> fetchActiveSessions({String? actionKey}) async {
    final decoded = await getJson(
      ApiEndpoints.activeToolSessionsUri(actionKey: actionKey),
      failure: 'Failed to load active sessions',
      invalid: 'Invalid active sessions response',
    );
    return ToolSessionListResponse.fromJson(decoded).items;
  }

  Future<ToolSession?> fetchActiveSession({required String actionKey}) async {
    final items = await fetchActiveSessions(actionKey: actionKey);
    for (final item in items) {
      if (item.isActive && !item.isExpired) return item;
    }
    return null;
  }

  Future<ToolSession> fetchSession(int sessionId) async {
    return ToolSession.fromJson(
      await getJson(
        ApiEndpoints.toolSessionUri(sessionId),
        detailFromBody: true,
        failure: 'Failed to load session',
        invalid: 'Invalid tool session response',
      ),
    );
  }

  Future<ToolSession> cancelSession(int sessionId) async {
    return ToolSession.fromJson(
      await postJson(
        ApiEndpoints.toolSessionCancelUri(sessionId),
        detailFromBody: true,
        failure: 'Failed to cancel session',
        invalid: 'Invalid session cancel response',
      ),
    );
  }
}

class ToolServiceException extends CatalogServiceException {
  const ToolServiceException(super.message);
}
