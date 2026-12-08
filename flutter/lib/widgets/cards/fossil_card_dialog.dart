import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import '../../controllers/catalog_mode_controller.dart';
import '../../models/fossil.dart';
import '../../services/fossil_service.dart';
import 'entity_card_dialog.dart';
import 'fossil_turnable_card.dart';

/// The fossil card of [fossilId], loaded again when the catalog switches
/// between archive and field.
Future<void> showFossilCardDialog(
  BuildContext context, {
  required int fossilId,
  FossilService? fossilService,
}) {
  final service = fossilService ?? FossilService();
  return showEntityCardDialog<FossilSummary>(
    context,
    noun: 'fossil',
    watch: (context) => context.watch<CatalogModeController>().dataSource,
    load: (source) => service.fetchFossilById(
      fossilId,
      dataSource: source! as CatalogDataSource,
    ),
    onDispose: fossilService == null ? service.dispose : null,
    builder: (fossil) => FossilTurnableCard(fossil: fossil),
  );
}
