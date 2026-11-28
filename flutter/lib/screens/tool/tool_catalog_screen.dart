import 'dart:async';

import 'package:flutter/foundation.dart';
import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import '../../controllers/tool_catalog_controller.dart';
import '../../models/tool.dart';
import '../../services/tool_service.dart';
import '../../shell/overlay_bottom_chrome.dart';
import '../../theme/dino_card_theme.dart';
import '../../utils/curated_image_url.dart';
import '../../widgets/common/overlay_chrome_button.dart';
import '../../widgets/cards/tool_card_dialog.dart';
import '../../widgets/common/catalog_album_page.dart';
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
  static const _pageSize = 20;

  final ToolService _service = ToolService();
  final ScrollController _scrollController = ScrollController();

  final List<ToolSummary> _items = [];
  String? _error;
  bool _loading = false;
  bool _hasMore = true;
  ToolCatalogController? _catalog;
  ToolCatalogFilters? _appliedFilters;
  List<ToolCategoryOption> _catalogCategories = const [];

  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addPostFrameCallback((_) {
      if (!mounted) return;
      _catalog = context.read<ToolCatalogController>();
      _catalog!.addListener(_onCatalogChanged);
      _load(reset: true);
      unawaited(_loadCatalogCategories());
    });
  }

  @override
  void didUpdateWidget(covariant ToolCatalogScreen oldWidget) {
    super.didUpdateWidget(oldWidget);
    if (widget.isActive && !oldWidget.isActive) {
      _load(reset: true);
    }
  }

  @override
  void dispose() {
    _catalog?.removeListener(_onCatalogChanged);
    _scrollController.dispose();
    _service.dispose();
    super.dispose();
  }

  void _onCatalogChanged() {
    final catalog = _catalog;
    if (catalog == null || !mounted) return;
    if (_filtersEqual(catalog.filters, _appliedFilters)) return;
    _load(reset: true);
  }

  bool _filtersEqual(ToolCatalogFilters a, ToolCatalogFilters? b) {
    if (b == null) return false;
    return a.searchQuery == b.searchQuery &&
        a.sort == b.sort &&
        setEquals(a.categories, b.categories);
  }

  ToolCatalogSort _catalogSort(ToolCatalogFilters filters) {
    final options = ToolCatalogSort.optionsFor(ToolScreenMode.catalog);
    return options.contains(filters.sort)
        ? filters.sort
        : ToolCatalogSort.category;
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

  Future<void> _load({required bool reset}) async {
    if (_loading) return;
    if (!reset && !_hasMore) return;
    final catalog = _catalog ?? context.read<ToolCatalogController>();
    final filters = catalog.filters;
    final sort = _catalogSort(filters);
    setState(() {
      _loading = true;
      if (reset) {
        _error = null;
        _items.clear();
        _hasMore = true;
        _appliedFilters = filters;
      }
    });
    try {
      final trimmedQuery = filters.searchQuery.trim();
      final response = await _service.fetchTools(
        limit: _pageSize,
        offset: reset ? 0 : _items.length,
        sort: sort.apiValue,
        mode: 'catalog',
        showAll: true,
        hasCustomImage: true,
        q: trimmedQuery.isNotEmpty ? trimmedQuery : null,
        categories: filters.categories,
      );
      if (!mounted) return;
      setState(() {
        _items.addAll(response.items);
        _hasMore = response.hasMore;
        _loading = false;
        _error = null;
      });
    } on ToolServiceException catch (error) {
      if (!mounted) return;
      setState(() {
        _loading = false;
        _error = error.message;
      });
    } catch (_) {
      if (!mounted) return;
      setState(() {
        _loading = false;
        _error = 'Could not load catalog.';
      });
    }
  }

  Future<void> _openFilterSheet() async {
    final catalog = context.read<ToolCatalogController>();
    final categories = _catalogCategories.isNotEmpty
        ? _catalogCategories
        : catalog.availableCategories;
    await ToolFilterSheet.show(
      context,
      initialFilters: catalog.filters,
      mode: ToolScreenMode.catalog,
      catalogTotal: catalog.total > 0 ? catalog.total : null,
      availableCategories: categories,
      onApply: catalog.applyFilters,
    );
  }

  void _openOccurrence(ToolSummary catalogRow, OwnedOccurrenceThumb thumb) {
    final occurrence = catalogRow.occurrenceFromThumb(thumb);
    showToolCardDialog(context, tool: occurrence);
  }

  Future<void> _collectOccurrence(ToolSummary catalogRow) async {
    final typeId = catalogRow.toolTypeId ?? catalogRow.id;
    final created = await CatalogCollectFlow.collectTool(
      context,
      toolTypeId: typeId,
    );
    if (!mounted || created == null) return;
    final index = _items.indexWhere((item) => item.id == catalogRow.id);
    if (index < 0) return;
    setState(() {
      _items[index] = _items[index].withAddedOwnedOccurrence(created);
    });
    context.read<ToolCatalogController>().load(force: true);
  }

  @override
  Widget build(BuildContext context) {
    final catalog = context.watch<ToolCatalogController>();
    final hasActive = catalog.filters.hasActiveFiltersFor(
      ToolScreenMode.catalog,
    );

    return Stack(
      fit: StackFit.expand,
      children: [
        CatalogAlbumPage(
          scrollController: _scrollController,
          title: 'Tool Catalog',
          body: CatalogAlbumGrid(
        scrollController: _scrollController,
        itemCount: _items.length,
        hasMore: _hasMore,
        isLoading: _loading,
        errorMessage: _error,
        onRetry: () => _load(reset: true),
        onLoadMore: () => _load(reset: false),
        emptyMessage: hasActive
            ? 'No tools match these filters.'
            : 'No tools in the catalog yet.',
        itemBuilder: (context, index) {
          final tool = _items[index];
          return CatalogAlbumTile(
            imageUrl: tool.mainImageUrl,
            owned: tool.isCatalogOwned,
            ownedOccurrences: tool.ownedOccurrences,
            title: tool.name,
            placeholderAsset: DinoCardTheme.sitePlaceholderAsset,
            isCuratedUrl: isCuratedToolImageUrl,
            onOwnedTap: (thumb) => _openOccurrence(tool, thumb),
            onAdminCollect: () => _collectOccurrence(tool),
          );
        },
      ),
        ),
        OverlayFloatingActions(
          actions: [
            OverlayChromeButton(
              heroTag: 'tool_album_filter_fab',
              tooltip: 'Filter',
              icon: Icons.filter_list,
              label: 'Filter',
              showBadge: hasActive,
              onPressed: _openFilterSheet,
            ),
          ],
        ),
      ],
    );
  }
}
