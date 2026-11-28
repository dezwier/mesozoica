import 'package:flutter/foundation.dart';
import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import '../../controllers/dinosaur_catalog_controller.dart';
import '../../models/dinosaur.dart';
import '../../services/dinosaur_service.dart';
import '../../shell/overlay_bottom_chrome.dart';
import '../../shell/shell_overlay_panel.dart';
import '../../theme/dino_card_theme.dart';
import '../../utils/curated_image_url.dart';
import '../../widgets/cards/dinosaur_card_dialog.dart';
import '../../widgets/common/catalog_album_page.dart';
import '../../widgets/common/catalog_album_tile.dart';
import '../../widgets/common/catalog_collect_flow.dart';
import '../../widgets/common/overlay_chrome_button.dart';
import '../../widgets/dino/dinosaur_filter_sheet.dart';

/// Full-screen dinosaur type catalog (profile-style shell overlay).
class DinosaurCatalogScreen extends StatefulWidget {
  const DinosaurCatalogScreen({super.key, this.isActive = true});

  final bool isActive;

  @override
  State<DinosaurCatalogScreen> createState() => _DinosaurCatalogScreenState();
}

class _DinosaurCatalogScreenState extends State<DinosaurCatalogScreen> {
  static const _pageSize = 20;

  final DinosaurService _service = DinosaurService();
  final ScrollController _scrollController = ScrollController();

  final List<DinosaurSummary> _items = [];
  String? _error;
  bool _loading = false;
  bool _hasMore = true;
  DinosaurCatalogController? _catalog;
  DinosaurCatalogFilters? _appliedFilters;

  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addPostFrameCallback((_) {
      if (!mounted) return;
      _catalog = context.read<DinosaurCatalogController>();
      _catalog!.addListener(_onCatalogChanged);
      _load(reset: true);
    });
  }

  @override
  void didUpdateWidget(covariant DinosaurCatalogScreen oldWidget) {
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

  bool _filtersEqual(DinosaurCatalogFilters a, DinosaurCatalogFilters? b) {
    if (b == null) return false;
    return a.searchQuery == b.searchQuery &&
        a.maYounger == b.maYounger &&
        a.maOlder == b.maOlder &&
        a.lengthMMin == b.lengthMMin &&
        a.lengthMMax == b.lengthMMax &&
        a.massKgMin == b.massKgMin &&
        a.massKgMax == b.massKgMax &&
        setEquals(a.diets, b.diets);
  }

  Future<void> _load({required bool reset}) async {
    if (_loading) return;
    if (!reset && !_hasMore) return;
    final catalog = _catalog ?? context.read<DinosaurCatalogController>();
    final filters = catalog.filters;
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
      final hasSearch = filters.searchQuery.trim().isNotEmpty;
      final response = await _service.fetchDinosaurs(
        limit: _pageSize,
        offset: reset ? 0 : _items.length,
        sort: 'fossil_count',
        mode: 'catalog',
        q: hasSearch ? filters.searchQuery.trim() : null,
        maYounger: !hasSearch && filters.hasTimeFilter
            ? filters.maYounger
            : null,
        maOlder: !hasSearch && filters.hasTimeFilter ? filters.maOlder : null,
        diets: filters.diets,
        lengthMMin: filters.hasLengthFilter ? filters.lengthMMin : null,
        lengthMMax: filters.hasLengthFilter ? filters.lengthMMax : null,
        massKgMin: filters.hasMassFilter ? filters.massKgMin : null,
        massKgMax: filters.hasMassFilter ? filters.massKgMax : null,
      );
      if (!mounted) return;
      setState(() {
        _items.addAll(response.items);
        _hasMore = response.hasMore;
        _loading = false;
        _error = null;
      });
    } on DinosaurServiceException catch (error) {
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
    final catalog = context.read<DinosaurCatalogController>();
    await DinosaurFilterSheet.show(
      context,
      initialFilters: catalog.filters,
      catalogTotal: catalog.total,
      onApply: catalog.applyFilters,
    );
  }

  void _openOccurrence(DinosaurSummary catalogRow, OwnedOccurrenceThumb thumb) {
    final occurrence = catalogRow.occurrenceFromThumb(thumb);
    showDinosaurCardDialog(context, dinosaur: occurrence);
  }

  Future<void> _collectOccurrence(DinosaurSummary catalogRow) async {
    final typeId = catalogRow.dinosaurTypeId ?? catalogRow.id;
    final created = await CatalogCollectFlow.collectDinosaur(
      context,
      dinosaurTypeId: typeId,
    );
    if (!mounted || created == null) return;
    final index = _items.indexWhere((item) => item.id == catalogRow.id);
    if (index < 0) return;
    setState(() {
      _items[index] = _items[index].withAddedOwnedOccurrence(created);
    });
    context.read<DinosaurCatalogController>().load(force: true);
  }

  @override
  Widget build(BuildContext context) {
    final catalog = context.watch<DinosaurCatalogController>();
    final hasActive = catalog.hasActiveFilters;
    final onClose = ShellOverlayScope.maybeOf(context)?.onClose;

    return Stack(
      fit: StackFit.expand,
      children: [
        CatalogAlbumPage(
          scrollController: _scrollController,
          title: 'Dinosaur Catalog',
          body: CatalogAlbumGrid(
            scrollController: _scrollController,
            itemCount: _items.length,
            hasMore: _hasMore,
            isLoading: _loading,
            errorMessage: _error,
            onRetry: () => _load(reset: true),
            onLoadMore: () => _load(reset: false),
            emptyMessage: hasActive
                ? 'No dinosaurs match these filters.'
                : 'No dinosaurs in the catalog yet.',
            itemBuilder: (context, index) {
              final dino = _items[index];
              return CatalogAlbumTile(
                imageUrl: dino.mainImageUrl,
                owned: dino.isCatalogOwned,
                ownedOccurrences: dino.ownedOccurrences,
                title: dino.name,
                placeholderAsset: DinoCardTheme.frontPlaceholderAsset,
                isCuratedUrl: isCuratedDinosaurImageUrl,
                onOwnedTap: (thumb) => _openOccurrence(dino, thumb),
                onAdminCollect: () => _collectOccurrence(dino),
              );
            },
          ),
        ),
        OverlayBottomChrome(
          showFade: false,
          child: Row(
            mainAxisSize: MainAxisSize.min,
            children: [
              OverlayChromeButton(
                heroTag: 'dino_album_filter_fab',
                tooltip: 'Filter',
                icon: Icons.filter_list,
                label: 'Filter',
                showBadge: hasActive,
                onPressed: _openFilterSheet,
              ),
              if (onClose != null) ...[
                const SizedBox(width: 6),
                OverlayChromeButton(
                  onPressed: onClose,
                  icon: Icons.close_rounded,
                  label: 'Close',
                ),
              ],
            ],
          ),
        ),
      ],
    );
  }
}
