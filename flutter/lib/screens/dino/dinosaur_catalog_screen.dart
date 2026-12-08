import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import '../../controllers/dinosaur_catalog_controller.dart';
import '../../models/dinosaur.dart';
import '../../theme/dino_card_theme.dart';
import '../../utils/curated_image_url.dart';
import '../../widgets/cards/dinosaur_card_dialog.dart';
import '../../widgets/common/catalog_album_screen.dart';
import '../../widgets/common/catalog_album_tile.dart';
import '../../widgets/common/catalog_collect_flow.dart';
import '../../widgets/dino/dinosaur_filter_sheet.dart';

/// Full-screen dinosaur type catalog (profile-style shell overlay).
class DinosaurCatalogScreen extends StatelessWidget {
  const DinosaurCatalogScreen({super.key, this.isActive = true});

  final bool isActive;

  @override
  Widget build(BuildContext context) {
    return CatalogAlbumScreen<
      DinosaurCatalogController,
      DinosaurCatalogFilters,
      DinosaurSummary
    >(
      isActive: isActive,
      title: 'Dinosaur Catalog',
      noun: 'dinosaurs',
      heroTag: 'dino_album_filter_fab',
      fetch: (filters, offset) =>
          context.read<DinosaurCatalogController>().fetchMatching(
            filters,
            offset: offset,
            sort: 'fossil_count',
            mode: 'catalog',
          ),
      sameFilters: (a, b) => a == b,
      hasActiveFilters: (filters) => filters.hasActiveFilters,
      openFilterSheet: (context, catalog) => DinosaurFilterSheet.show(
        context,
        initialFilters: catalog.filters,
        catalogTotal: catalog.total,
        onApply: catalog.applyFilters,
      ),
      rowId: (dino) => dino.id,
      collect: (context, dino) async {
        final created = await CatalogCollectFlow.collectDinosaur(
          context,
          dinosaurTypeId: dino.dinosaurTypeId ?? dino.id,
        );
        return created == null ? null : dino.withAddedOwnedOccurrence(created);
      },
      tileBuilder: (context, dino, onCollect) => CatalogAlbumTile(
        imageUrl: dino.mainImageUrl,
        owned: dino.isCatalogOwned,
        ownedOccurrences: dino.ownedOccurrences,
        title: dino.name,
        placeholderAsset: DinoCardTheme.frontPlaceholderAsset,
        isCuratedUrl: isCuratedDinosaurImageUrl,
        onOwnedTap: (thumb) => showDinosaurCardDialog(
          context,
          dinosaur: dino.occurrenceFromThumb(thumb),
        ),
        onAdminCollect: onCollect,
      ),
    );
  }
}
