import 'dart:async';

import 'package:flutter/widgets.dart';
import 'package:provider/provider.dart';

import '../../controllers/auth_controller.dart';
import '../../controllers/field_discovery_coordinator.dart';
import '../../controllers/map_controller.dart';
import '../../controllers/site_catalog_controller.dart';
import '../../controllers/tool_catalog_controller.dart';
import '../../services/api_response_cache.dart';

/// After "Delete data" in the Account tab: the user's sites, fossils,
/// dinosaurs and tools are gone, so drop the cached responses and reload the
/// map, the field discovery and the catalogs as for a new user.
///
/// [fallbackUserId] is used while [AuthController] has no user.
Future<void> reloadAfterDataDeleted(
  BuildContext context, {
  required int fallbackUserId,
  ResponseCache? cache,
}) async {
  if (!context.mounted) return;
  // Read everything before the first await: the sheet may close meanwhile.
  final auth = context.read<AuthController>();
  final map = context.read<MapController>();
  final tools = context.read<ToolCatalogController>();
  final discovery = context.read<FieldDiscoveryCoordinator>();
  final sites = context.read<SiteCatalogController>();
  final user = auth.currentUser;
  final isAdmin = user?.isAdmin ?? false;

  await (cache ?? ApiResponseCache.instance).clearForUser(
    user?.id ?? fallbackUserId,
  );

  map.onUserChanged(isAdmin: isAdmin);
  tools.onUserChanged(isAdmin: isAdmin);
  discovery.clearForUserChange();
  unawaited(discovery.refreshDiscoverableCache(force: true));
  unawaited(sites.load(force: true));
  unawaited(tools.load(force: true));
}
