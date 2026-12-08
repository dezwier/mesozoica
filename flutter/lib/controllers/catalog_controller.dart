import 'dart:math';

import 'package:flutter/foundation.dart';

import '../config/app_config.dart';
import '../features/collection/data/catalog_repository.dart';
import '../models/catalog_page.dart';

export '../models/catalog_page.dart';

/// Shared shape of the dino/fossil/site/tool catalog controllers, so
/// [CatalogListScreen] can drive paging, refresh, and empty/error states
/// without knowing about any specific catalog domain.
///
/// Owns loading, paging, soft refresh (a forced reload keeps the current
/// cards until the new page lands), the load sequence that drops stale
/// responses, the random-order seed, and the filters [F]. A catalog supplies
/// [fetchPage] and the hooks it needs.
abstract class CatalogController<T, F> extends ChangeNotifier {
  CatalogController(this._filters);

  List<T> _items = [];
  bool _loading = false;
  bool _loadingMore = false;
  String? _error;
  int _loadSeq = 0;
  int _offset = 0;
  bool _hasMore = false;
  int _total = 0;
  F _filters;
  String? _seed;

  @protected
  final Random random = Random();

  List<T> get items => List.unmodifiable(_items);
  bool get loading => _loading;
  bool get isLoadingMore => _loadingMore;
  bool get hasMore => _hasMore;
  String? get error => _error;
  bool get isEmpty => !_loading && _error == null && _items.isEmpty;
  int get total => _total;
  F get filters => _filters;
  bool get hasActiveFilters;

  // --- Hooks for the concrete catalogs ---

  /// The page of the catalog at [offset] for the current filters.
  @protected
  Future<CatalogPage<T>> fetchPage(int offset);

  /// The first page of a load; override to fetch side data alongside it.
  @protected
  Future<CatalogPage<T>> fetchFirstPage() => fetchPage(0);

  /// Filters [clearFilters] restores.
  @protected
  F get defaultFilters;

  /// Adjusts filters handed to [applyFilters] / [clearFilters].
  @protected
  F normalizeFilters(F filters) => filters;

  /// True when the current filters list in a random order, so every load
  /// draws a new [seed] and paging needs one.
  @protected
  bool get usesRandomSeed => false;

  @protected
  String? get seed => _seed;

  /// The seed of the current random order; fetching without one is a bug.
  @protected
  String requireSeed() {
    final seed = _seed;
    if (seed == null || seed.isEmpty) {
      throw StateError('Catalog seed missing before fetch');
    }
    return seed;
  }

  /// Runs at the start of every load, before the list shows as loading.
  @protected
  void beforeLoad() {}

  /// Runs after every page landed (first page and the ones after).
  @protected
  void onPageLoaded() {}

  /// Runs after a successful load that is still the current one.
  @protected
  Future<void> afterLoad(int seq) async {}

  /// Whether [loadMore] may fetch the next page.
  @protected
  bool canLoadMore() => !(usesRandomSeed && _seed == null);

  /// Extra details of the debug log line after a load.
  @protected
  String get debugLoadDetails => '';

  /// Name of [item] in the debug log line after a load.
  @protected
  String debugLabel(T item) => '$item';

  // --- Loading ---

  /// Loads the first page. Without [force] a loaded list is kept; with it the
  /// current cards stay up until the new page replaces them.
  Future<void> load({bool force = false}) async {
    if (!force && _items.isNotEmpty) return;
    final seq = ++_loadSeq;

    final keepExistingItems = force && _items.isNotEmpty;
    if (usesRandomSeed) _seed = newCatalogSeed(random);
    beforeLoad();
    _loading = true;
    _error = null;
    _offset = 0;
    _hasMore = false;
    if (!keepExistingItems) {
      _items = [];
      _total = 0;
    }
    notifyListeners();

    var loadedOk = false;
    try {
      final page = await fetchFirstPage();
      if (!isCurrentLoad(seq)) return;
      _items = page.items;
      _offset = page.items.length;
      _hasMore = page.hasMore;
      _total = page.total;
      _error = null;
      onPageLoaded();
      loadedOk = true;
      if (kDebugMode) {
        final preview = _items.take(5).map(debugLabel).join(', ');
        debugPrint(
          '$runtimeType: loaded ${_items.length}/$total '
          '($debugLoadDetails) → $preview',
        );
      }
    } catch (error) {
      if (!isCurrentLoad(seq)) return;
      _setLoadError(error, 'load');
    } finally {
      if (isCurrentLoad(seq)) {
        _loading = false;
        notifyListeners();
      }
    }

    if (loadedOk && isCurrentLoad(seq)) {
      await afterLoad(seq);
    }
  }

  Future<void> loadMore() => fetchNextPage();

  Future<void> refresh() => load(force: true);

  /// Appends the next page unless a load is running or the list is complete.
  @protected
  Future<void> fetchNextPage() async {
    if (_loading || _loadingMore || !_hasMore) return;
    if (!canLoadMore()) return;
    _loadingMore = true;
    notifyListeners();

    try {
      final page = await fetchPage(_offset);
      _items = [..._items, ...page.items];
      _offset += page.items.length;
      _hasMore = page.hasMore;
      _total = page.total;
      _error = null;
      onPageLoaded();
    } catch (error) {
      _setLoadError(error, 'loadMore');
    } finally {
      _loadingMore = false;
      notifyListeners();
    }
  }

  void _setLoadError(Object error, String operation) {
    // A service error has the API's message; any other means no answer.
    final message = error is CatalogServiceException ? error.message : null;
    _error = message ?? apiUnreachableMessage;
    if (message == null && kDebugMode) {
      debugPrint('$runtimeType.$operation failed: $error');
    }
  }

  // --- Filters ---

  Future<void> applyFilters(F filters) => setFiltersAndLoad(filters);

  Future<void> clearFilters() => setFiltersAndLoad(defaultFilters);

  @protected
  Future<void> setFiltersAndLoad(F filters) async {
    _filters = normalizeFilters(filters);
    await load(force: true);
  }

  @protected
  set filters(F value) => _filters = value;

  // --- Local edits after admin / throw-away actions ---

  /// Puts [item] in place of the first card matching [test].
  @protected
  void replaceItemWhere(bool Function(T item) test, T item) {
    final index = _items.indexWhere(test);
    if (index < 0) return;
    _items = [..._items]..[index] = item;
    notifyListeners();
  }

  /// Drops the first card matching [test] and counts it out of [total].
  @protected
  void removeItemWhere(bool Function(T item) test) {
    final index = _items.indexWhere(test);
    if (index < 0) return;
    _items = [..._items]..removeAt(index);
    if (_total > 0) _total -= 1;
    notifyListeners();
  }

  // --- Protected storage for subclasses (e.g. site client-side filtering) ---

  @protected
  List<T> get catalogItems => _items;

  @protected
  set catalogItems(List<T> value) => _items = value;

  @protected
  int get catalogTotal => _total;

  @protected
  set catalogTotal(int value) => _total = value;

  @protected
  int get loadSeq => _loadSeq;

  @protected
  bool isCurrentLoad(int seq) => seq == _loadSeq;

  /// Shared unreachable-API copy used by all catalogs.
  @protected
  String get apiUnreachableMessage =>
      'Could not reach the API at ${AppConfig.baseApiUrl}. '
      'Check your connection or try again later.';

  @protected
  String newCatalogSeed(Random random) =>
      '${DateTime.now().microsecondsSinceEpoch}_${random.nextInt(1 << 32)}';
}
