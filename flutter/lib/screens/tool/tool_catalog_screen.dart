import 'dart:async';

import 'package:flutter/foundation.dart';
import 'package:flutter/material.dart';

import '../../controllers/tool_catalog_controller.dart';
import '../../models/tool.dart';
import '../../services/tool_service.dart';
import '../../theme/dino_card_theme.dart';
import '../../utils/curated_image_url.dart';
import '../../widgets/cards/tool_card_dialog.dart';
import '../../widgets/common/catalog_album_screen.dart';
import '../../widgets/common/catalog_album_tile.dart';
import '../../widgets/common/catalog_collect_flow.dart';
import '../../widgets/tools/filters/tool_filter_sheet.dart';

/// Full-screen tool type catalog (profile-style shell overlay).
class ToolCatalogScreen extends StatefulWidget {
  const ToolCatalogScreen({super.key, this.isActive = true});

  final bool isActive;

  @override
  State<ToolCatalogScreen> createState() => _ToolCatalogScreenState();
}

class _ToolCatalogScreenState extends State<ToolCatalogScreen> {
  final ToolService _service = ToolService();
  List<ToolCategoryOption> _catalogCategories = const [];

  @override
  void initState() {
    super.initState();
    unawaited(_loadCatalogCategories());
  }

  @override
  void dispose() {
    _service.dispose();
    super.dispose();
  }

  Future<void> _loadCatalogCategories() async {
    try {
      final categories = await _service.fetchCategories(
        showAll: true,
        mode: 'catalog',
      );
      if (!mounted) return;
      setState(() => _catalogCategories = categories);
    } catch (_) {
      // Fall back to inventory categories from the controller when needed.
    }
  }

  @override
  Widget build(BuildContext context) {
    return CatalogAlbumScreen<
      ToolCatalogController,
      ToolCatalogFilters,
      ToolSummary
    >(
      isActive: widget.isActive,
      title: 'Tool Catalog',
      noun: 'tools',
      heroTag: 'tool_album_filter_fab',
      fetch: (filters, offset) {
        final options = ToolCatalogSort.optionsFor(ToolScreenMode.catalog);
        final sort = options.contains(filters.sort)
            ? filters.sort
            : ToolCatalogSort.category;
        final trimmedQuery = filters.searchQuery.trim();
        return _service.fetchTools(
          limit: 20,
          offset: offset,
          sort: sort.apiValue,
          mode: 'catalog',
          showAll: true,
          hasCustomImage: true,
          q: trimmedQuery.isNotEmpty ? trimmedQuery : null,
          categories: filters.categories,
        );
      },
      sameFilters: (a, b) =>
          a.searchQuery == b.searchQuery &&
          a.sort == b.sort &&
          setEquals(a.categories, b.categories),
      hasActiveFilters: (filters) =>
          filters.hasActiveFiltersFor(ToolScreenMode.catalog),
      openFilterSheet: (context, catalog) => ToolFilterSheet.show(
        context,
        initialFilters: catalog.filters,
        mode: ToolScreenMode.catalog,
        catalogTotal: catalog.total > 0 ? catalog.total : null,
        availableCategories: _catalogCategories.isNotEmpty
            ? _catalogCategories
            : catalog.availableCategories,
        onApply: catalog.applyFilters,
      ),
      rowId: (tool) => tool.id,
      collect: (context, tool) async {
        final created = await CatalogCollectFlow.collectTool(
          context,
          toolTypeId: tool.toolTypeId ?? tool.id,
        );
        return created == null ? null : tool.withAddedOwnedOccurrence(created);
      },
      tileBuilder: (context, tool, onCollect) => CatalogAlbumTile(
        imageUrl: tool.mainImageUrl,
        owned: tool.isCatalogOwned,
        ownedOccurrences: tool.ownedOccurrences,
        title: tool.name,
        placeholderAsset: DinoCardTheme.sitePlaceholderAsset,
        isCuratedUrl: isCuratedToolImageUrl,
        onOwnedTap: (thumb) =>
            showToolCardDialog(context, tool: tool.occurrenceFromThumb(thumb)),
        onAdminCollect: onCollect,
      ),
    );
  }
}
