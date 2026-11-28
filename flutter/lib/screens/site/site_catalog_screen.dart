import 'package:flutter/foundation.dart';
import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import '../../controllers/site_catalog_controller.dart';
import '../../models/catalog_data_source.dart';
import '../../models/site.dart';
import '../../models/site_map_filters.dart';
import '../../models/site_type.dart';
import '../../services/site_service.dart';
import '../../shell/overlay_bottom_chrome.dart';
import '../../theme/dino_card_theme.dart';
import '../../utils/curated_image_url.dart';
import '../../widgets/cards/site_card_dialog.dart';
import '../../widgets/common/catalog_album_page.dart';
import '../../widgets/common/catalog_album_tile.dart';
import '../../widgets/common/overlay_chrome_button.dart';
import '../../widgets/map/site_filter_sheet.dart';

/// Full-screen site type catalog (profile-style shell overlay).
class SiteCatalogScreen extends StatefulWidget {
  const SiteCatalogScreen({super.key, this.isActive = true});

  final bool isActive;

  @override
  State<SiteCatalogScreen> createState() => _SiteCatalogScreenState();
}

class _SiteCatalogScreenState extends State<SiteCatalogScreen> {
  static const _pageSize = 20;

  final SiteService _service = SiteService();
  final ScrollController _scrollController = ScrollController();

  final List<SiteTypeSummary> _items = [];
  String? _error;
  bool _loading = false;
  bool _hasMore = true;
  int _fetchOffset = 0;
  SiteCatalogController? _catalog;
  SiteMapFilters? _appliedFilters;

  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addPostFrameCallback((_) {
      if (!mounted) return;
      _catalog = context.read<SiteCatalogController>();
      _catalog!.addListener(_onCatalogChanged);
      _load(reset: true);
    });
  }

  @override
  void didUpdateWidget(covariant SiteCatalogScreen oldWidget) {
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
    if (_catalogFiltersEqual(catalog.filters, _appliedFilters)) return;
    _load(reset: true);
  }

  bool _catalogFiltersEqual(SiteMapFilters a, SiteMapFilters? b) {
    if (b == null) return false;
    return setEquals(a.periods, b.periods) &&
        setEquals(a.rockTypes, b.rockTypes);
  }

  Future<void> _load({required bool reset}) async {
    if (_loading) return;
    if (!reset && !_hasMore) return;
    final catalog = _catalog ?? context.read<SiteCatalogController>();
    final filters = catalog.filters;
    setState(() {
      _loading = true;
      if (reset) {
        _error = null;
        _items.clear();
        _hasMore = true;
        _fetchOffset = 0;
        _appliedFilters = SiteMapFilters(
          periods: {...filters.periods},
          rockTypes: {...filters.rockTypes},
        );
      }
    });
    try {
      if (reset) {
        await _fillPage(filters: filters, targetCount: _pageSize);
      } else {
        await _fetchNextMatchingPage(filters: filters);
      }
      if (!mounted) return;
      setState(() {
        _loading = false;
        _error = null;
      });
    } on SiteServiceException catch (error) {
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

  Future<void> _fillPage({
    required SiteMapFilters filters,
    required int targetCount,
  }) async {
    while (mounted && _hasMore && _items.length < targetCount) {
      final before = _items.length;
      await _fetchNextMatchingPage(filters: filters);
      if (_items.length == before) break;
    }
  }

  Future<void> _fetchNextMatchingPage({required SiteMapFilters filters}) async {
    while (mounted && _hasMore) {
      final response = await _service.fetchSiteTypes(
        limit: _pageSize,
        offset: _fetchOffset,
      );
      final matched = [
        for (final type in response.items)
          if (filters.matchesSiteType(
            period: type.period,
            rockType: type.rockType,
          ))
            type,
      ];
      _fetchOffset += response.items.length;
      _hasMore = response.hasMore;
      if (response.items.isEmpty) {
        _hasMore = false;
      }
      if (!mounted) return;
      if (matched.isNotEmpty) {
        setState(() => _items.addAll(matched));
        return;
      }
      if (!filters.hasActiveCatalogFilters || !_hasMore) {
        return;
      }
    }
  }

  Future<void> _openFilterSheet() async {
    final catalog = context.read<SiteCatalogController>();
    await SiteFilterSheet.show(
      context,
      initialFilters: catalog.filters,
      showSortSection: false,
      showStatusSection: false,
      showDiscoveryTimeSection: false,
      showHowDiscoveredSection: false,
      showReconRoutesSection: false,
      onApply: catalog.applyFilters,
    );
  }

  void _openOccurrence(OwnedOccurrenceThumb thumb) {
    showSiteCardDialog(
      context,
      siteId: thumb.id,
      dataSource: thumb.id >= SiteSummary.fieldSiteIdBase
          ? CatalogDataSource.field
          : CatalogDataSource.archive,
    );
  }

  @override
  Widget build(BuildContext context) {
    final catalog = context.watch<SiteCatalogController>();
    final hasActive = catalog.filters.hasActiveCatalogFilters;

    return Stack(
      fit: StackFit.expand,
      children: [
        CatalogAlbumPage(
          scrollController: _scrollController,
          title: 'Site Catalog',
          body: CatalogAlbumGrid(
        scrollController: _scrollController,
        itemCount: _items.length,
        hasMore: _hasMore,
        isLoading: _loading,
        errorMessage: _error,
        onRetry: () => _load(reset: true),
        onLoadMore: () => _load(reset: false),
        emptyMessage: hasActive
            ? 'No sites match these filters.'
            : 'No sites in the catalog yet.',
        itemBuilder: (context, index) {
          final siteType = _items[index];
          return CatalogAlbumTile(
            imageUrl: siteType.mainImageUrl,
            owned: siteType.isCatalogOwned,
            ownedOccurrences: siteType.ownedOccurrences,
            title: siteType.displayTitle,
            placeholderAsset: DinoCardTheme.sitePlaceholderAsset,
            isCuratedUrl: isCuratedSiteTypeImageUrl,
            onOwnedTap: _openOccurrence,
          );
        },
      ),
        ),
        OverlayFloatingActions(
          actions: [
            OverlayChromeButton(
              heroTag: 'site_album_filter_fab',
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
