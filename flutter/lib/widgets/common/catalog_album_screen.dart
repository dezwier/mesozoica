import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import '../../controllers/catalog_controller.dart';
import '../../features/collection/data/catalog_repository.dart';
import '../../shell/overlay_bottom_chrome.dart';
import 'catalog_album_page.dart';
import 'overlay_chrome_button.dart';

/// Full-screen type catalog (profile-style shell overlay) of the dinosaur,
/// site and tool albums: a paged grid of [CatalogAlbumGrid] tiles and a Filter
/// button. The filters are the ones of the inventory controller [C]; the
/// album reloads when they change.
class CatalogAlbumScreen<C extends CatalogController<Object?, F>, F, T>
    extends StatefulWidget {
  const CatalogAlbumScreen({
    super.key,
    required this.isActive,
    required this.title,
    required this.noun,
    required this.heroTag,
    required this.fetch,
    required this.sameFilters,
    required this.hasActiveFilters,
    required this.openFilterSheet,
    required this.tileBuilder,
    this.snapshotFilters,
    this.matches,
    this.collect,
    this.rowId,
  });

  final bool isActive;
  final String title;

  /// Plural noun of the empty-state copy, e.g. "dinosaurs".
  final String noun;
  final String heroTag;

  /// Fetches the album page at API [offset] for [filters].
  final Future<CatalogPage<T>> Function(F filters, int offset) fetch;

  /// Whether a filter change of the controller leaves the album as it is.
  final bool Function(F a, F b) sameFilters;

  /// Copy of the filters the album was loaded with, for [sameFilters].
  final F Function(F filters)? snapshotFilters;
  final bool Function(F filters) hasActiveFilters;
  final Future<void> Function(BuildContext context, C catalog) openFilterSheet;

  /// Tile of [row]; [onCollect] is the admin collect action when [collect]
  /// is set.
  final Widget Function(
    BuildContext context,
    T row,
    Future<void> Function()? onCollect,
  )
  tileBuilder;

  /// Client-side filter of the fetched rows. With one, the album pages until
  /// a full page shows and fetches past empty pages while filters are active.
  final bool Function(F filters, T row)? matches;

  /// Admin collect of [row]: the row with the new occurrence, or null.
  final Future<T?> Function(BuildContext context, T row)? collect;
  final Object Function(T row)? rowId;

  @override
  State<CatalogAlbumScreen<C, F, T>> createState() =>
      _CatalogAlbumScreenState<C, F, T>();
}

class _CatalogAlbumScreenState<C extends CatalogController<Object?, F>, F, T>
    extends State<CatalogAlbumScreen<C, F, T>> {
  static const _pageSize = 20;

  final ScrollController _scrollController = ScrollController();

  final List<T> _items = [];
  String? _error;
  bool _loading = false;
  bool _hasMore = true;
  int _fetchOffset = 0;
  C? _catalog;
  F? _appliedFilters;
  bool _hasAppliedFilters = false;

  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addPostFrameCallback((_) {
      if (!mounted) return;
      _catalog = context.read<C>();
      _catalog!.addListener(_onCatalogChanged);
      _load(reset: true);
    });
  }

  @override
  void didUpdateWidget(covariant CatalogAlbumScreen<C, F, T> oldWidget) {
    super.didUpdateWidget(oldWidget);
    if (widget.isActive && !oldWidget.isActive) {
      _load(reset: true);
    }
  }

  @override
  void dispose() {
    _catalog?.removeListener(_onCatalogChanged);
    _scrollController.dispose();
    super.dispose();
  }

  void _onCatalogChanged() {
    final catalog = _catalog;
    if (catalog == null || !mounted) return;
    if (_hasAppliedFilters &&
        widget.sameFilters(catalog.filters, _appliedFilters as F)) {
      return;
    }
    _load(reset: true);
  }

  Future<void> _load({required bool reset}) async {
    if (_loading) return;
    if (!reset && !_hasMore) return;
    final catalog = _catalog ?? context.read<C>();
    final filters = catalog.filters;
    setState(() {
      _loading = true;
      if (reset) {
        _error = null;
        _items.clear();
        _hasMore = true;
        _fetchOffset = 0;
        _appliedFilters = widget.snapshotFilters?.call(filters) ?? filters;
        _hasAppliedFilters = true;
      }
    });
    try {
      if (reset && widget.matches != null) {
        while (mounted && _hasMore && _items.length < _pageSize) {
          final before = _items.length;
          await _fetchNextMatchingPage(filters);
          if (_items.length == before) break;
        }
      } else {
        await _fetchNextMatchingPage(filters);
      }
      if (!mounted) return;
      setState(() {
        _loading = false;
        _error = null;
      });
    } catch (error) {
      if (!mounted) return;
      setState(() {
        _loading = false;
        _error = error is CatalogServiceException
            ? error.message
            : 'Could not load catalog.';
      });
    }
  }

  Future<void> _fetchNextMatchingPage(F filters) async {
    while (mounted && _hasMore) {
      final matches = widget.matches;
      final page = await widget.fetch(filters, _fetchOffset);
      final rows = matches == null
          ? page.items
          : [
              for (final row in page.items)
                if (matches(filters, row)) row,
            ];
      _fetchOffset += page.items.length;
      _hasMore = page.hasMore;
      if (matches != null && page.items.isEmpty) _hasMore = false;
      if (!mounted) return;
      if (rows.isNotEmpty) {
        setState(() => _items.addAll(rows));
        return;
      }
      if (matches == null || !widget.hasActiveFilters(filters) || !_hasMore) {
        return;
      }
    }
  }

  Future<void> _collect(T row) async {
    final updated = await widget.collect!(context, row);
    if (!mounted || updated == null) return;
    final rowId = widget.rowId!;
    final index = _items.indexWhere((item) => rowId(item) == rowId(row));
    if (index < 0) return;
    setState(() => _items[index] = updated);
    context.read<C>().load(force: true);
  }

  @override
  Widget build(BuildContext context) {
    final catalog = context.watch<C>();
    final hasActive = widget.hasActiveFilters(catalog.filters);

    return Stack(
      fit: StackFit.expand,
      children: [
        CatalogAlbumPage(
          scrollController: _scrollController,
          title: widget.title,
          body: CatalogAlbumGrid(
            scrollController: _scrollController,
            itemCount: _items.length,
            hasMore: _hasMore,
            isLoading: _loading,
            errorMessage: _error,
            onRetry: () => _load(reset: true),
            onLoadMore: () => _load(reset: false),
            emptyMessage: hasActive
                ? 'No ${widget.noun} match these filters.'
                : 'No ${widget.noun} in the catalog yet.',
            itemBuilder: (context, index) {
              final row = _items[index];
              return widget.tileBuilder(
                context,
                row,
                widget.collect == null ? null : () => _collect(row),
              );
            },
          ),
        ),
        OverlayFloatingActions(
          actions: [
            OverlayChromeButton(
              heroTag: widget.heroTag,
              tooltip: 'Filter',
              icon: Icons.filter_list,
              label: 'Filter',
              showBadge: hasActive,
              onPressed: () =>
                  widget.openFilterSheet(context, context.read<C>()),
            ),
          ],
        ),
      ],
    );
  }
}
