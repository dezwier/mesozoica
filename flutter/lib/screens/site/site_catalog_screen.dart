import 'package:flutter/foundation.dart';
import 'package:flutter/material.dart';

import '../../controllers/site_catalog_controller.dart';
import '../../models/catalog_data_source.dart';
import '../../models/site.dart';
import '../../models/site_map_filters.dart';
import '../../models/site_type.dart';
import '../../services/site_service.dart';
import '../../theme/dino_card_theme.dart';
import '../../utils/curated_image_url.dart';
import '../../widgets/cards/site_card_dialog.dart';
import '../../widgets/common/catalog_album_screen.dart';
import '../../widgets/common/catalog_album_tile.dart';
import '../../widgets/map/site_filter_sheet.dart';

/// Full-screen site type catalog (profile-style shell overlay).
class SiteCatalogScreen extends StatefulWidget {
  const SiteCatalogScreen({super.key, this.isActive = true});

  final bool isActive;

  @override
  State<SiteCatalogScreen> createState() => _SiteCatalogScreenState();
}

class _SiteCatalogScreenState extends State<SiteCatalogScreen> {
  final SiteService _service = SiteService();

  @override
  void dispose() {
    _service.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    return CatalogAlbumScreen<
      SiteCatalogController,
      SiteMapFilters,
      SiteTypeSummary
    >(
      isActive: widget.isActive,
      title: 'Site Catalog',
      noun: 'sites',
      heroTag: 'site_album_filter_fab',
      fetch: (filters, offset) =>
          _service.fetchSiteTypes(limit: 20, offset: offset),
      // Site types are filtered by period and rock type on the client.
      matches: (filters, type) =>
          filters.matchesSiteType(period: type.period, rockType: type.rockType),
      snapshotFilters: (filters) => SiteMapFilters(
        periods: {...filters.periods},
        rockTypes: {...filters.rockTypes},
      ),
      sameFilters: (a, b) =>
          setEquals(a.periods, b.periods) &&
          setEquals(a.rockTypes, b.rockTypes),
      hasActiveFilters: (filters) => filters.hasActiveCatalogFilters,
      openFilterSheet: (context, catalog) => SiteFilterSheet.show(
        context,
        initialFilters: catalog.filters,
        showSortSection: false,
        showStatusSection: false,
        showDiscoveryTimeSection: false,
        showHowDiscoveredSection: false,
        showReconRoutesSection: false,
        onApply: catalog.applyFilters,
      ),
      tileBuilder: (context, siteType, _) => CatalogAlbumTile(
        imageUrl: siteType.mainImageUrl,
        owned: siteType.isCatalogOwned,
        ownedOccurrences: siteType.ownedOccurrences,
        title: siteType.displayTitle,
        placeholderAsset: DinoCardTheme.sitePlaceholderAsset,
        isCuratedUrl: isCuratedSiteTypeImageUrl,
        onOwnedTap: (thumb) => showSiteCardDialog(
          context,
          siteId: thumb.id,
          dataSource: thumb.id >= SiteSummary.fieldSiteIdBase
              ? CatalogDataSource.field
              : CatalogDataSource.archive,
        ),
      ),
    );
  }
}
