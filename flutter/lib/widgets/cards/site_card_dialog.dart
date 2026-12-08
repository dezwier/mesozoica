import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import '../../controllers/auth_controller.dart';
import '../../models/catalog_data_source.dart';
import '../../models/site.dart';
import '../../services/site_service.dart';
import 'card_detail_sheet.dart';
import 'entity_card_dialog.dart';
import 'site_turnable_card.dart';

/// The site card of [siteId]; admins get the exact odds (loaded again when
/// the admin view toggles).
Future<void> showSiteCardDialog(
  BuildContext context, {
  required int siteId,
  CatalogDataSource dataSource = CatalogDataSource.archive,
  SiteService? siteService,
}) {
  final service = siteService ?? SiteService();
  return showEntityCardDialog<SiteSummary>(
    context,
    noun: 'site',
    identity: CardDetailIdentity.site(siteId),
    watch: (context) {
      try {
        return context.watch<AuthController>().showAdminUi;
      } on ProviderNotFoundException {
        return false; // Previews / tests without AuthController.
      }
    },
    load: (includeExactOdds) => service.fetchSiteById(
      siteId,
      dataSource: dataSource,
      includeExactOdds: includeExactOdds! as bool,
    ),
    onDispose: siteService == null ? service.dispose : null,
    builder: (site) => SiteTurnableCard(site: site),
  );
}
