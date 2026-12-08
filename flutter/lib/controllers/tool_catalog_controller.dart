import 'package:flutter/foundation.dart';

import '../models/tool.dart';
import '../services/tool_service.dart';
import '../utils/curated_image_url.dart';
import 'catalog_controller.dart';

enum ToolCatalogSort {
  spawnDate,
  category,
  name;

  String get label => switch (this) {
    ToolCatalogSort.spawnDate => 'Obtain date',
    ToolCatalogSort.category => 'Category',
    ToolCatalogSort.name => 'A–Z',
  };

  String get apiValue => switch (this) {
    ToolCatalogSort.spawnDate => 'spawn_date',
    ToolCatalogSort.category => 'category',
    ToolCatalogSort.name => 'name',
  };

  static ToolCatalogSort fromApiValue(String value) {
    return switch (value) {
      'spawn_date' => ToolCatalogSort.spawnDate,
      'name' => ToolCatalogSort.name,
      _ => ToolCatalogSort.category,
    };
  }

  static ToolCatalogSort defaultFor(ToolScreenMode mode) {
    return mode == ToolScreenMode.inventory
        ? ToolCatalogSort.spawnDate
        : ToolCatalogSort.category;
  }

  static List<ToolCatalogSort> optionsFor(ToolScreenMode mode) {
    if (mode == ToolScreenMode.inventory) {
      return ToolCatalogSort.values;
    }
    return const [ToolCatalogSort.category, ToolCatalogSort.name];
  }
}

enum ToolScreenMode { inventory, catalog }

class ToolCatalogFilters {
  const ToolCatalogFilters({
    this.searchQuery = '',
    this.sort = ToolCatalogSort.spawnDate,
    this.categories = const {},
    this.showAll = false,
  });

  final String searchQuery;
  final ToolCatalogSort sort;
  final Set<String> categories;
  final bool showAll;

  bool hasActiveFiltersFor(ToolScreenMode mode) =>
      searchQuery.trim().isNotEmpty ||
      sort != ToolCatalogSort.defaultFor(mode) ||
      categories.isNotEmpty;

  ToolCatalogFilters copyWith({
    String? searchQuery,
    ToolCatalogSort? sort,
    Set<String>? categories,
    bool? showAll,
  }) {
    return ToolCatalogFilters(
      searchQuery: searchQuery ?? this.searchQuery,
      sort: sort ?? this.sort,
      categories: categories ?? this.categories,
      showAll: showAll ?? this.showAll,
    );
  }

  static ToolCatalogFilters defaultsFor(ToolScreenMode mode) {
    return ToolCatalogFilters(sort: ToolCatalogSort.defaultFor(mode));
  }

  static const defaults = ToolCatalogFilters();
}

class ToolCatalogController
    extends CatalogController<ToolSummary, ToolCatalogFilters> {
  ToolCatalogController({ToolService? service})
    : _service = service ?? ToolService(),
      super(ToolCatalogFilters.defaults);

  static const pageSize = 20;

  final ToolService _service;

  List<ToolCategoryOption> _availableCategories = [];
  String? _chromeImageUrl;
  ToolScreenMode _mode = ToolScreenMode.inventory;
  bool? _categoriesShowAll;

  List<ToolCategoryOption> get availableCategories =>
      List.unmodifiable(_availableCategories);
  ToolScreenMode get mode => _mode;
  @override
  bool get hasActiveFilters => filters.hasActiveFiltersFor(_mode);
  bool get showAll => filters.showAll;
  String? get chromeImageUrl => _chromeImageUrl;

  String get _modeParam =>
      _mode == ToolScreenMode.catalog ? 'catalog' : 'inventory';

  @override
  ToolCatalogFilters get defaultFilters =>
      ToolCatalogFilters.defaultsFor(_mode);

  /// The catalog lists every tool; the inventory only the owned ones.
  @override
  ToolCatalogFilters normalizeFilters(ToolCatalogFilters filters) =>
      filters.copyWith(showAll: _mode == ToolScreenMode.catalog);

  @override
  bool get usesRandomSeed => filters.sort == ToolCatalogSort.category;

  @override
  void onPageLoaded() => _maybePickChromeImage();

  @override
  String get debugLoadDetails =>
      'sort=${filters.sort.apiValue}, showAll=${filters.showAll}, seed=$seed';

  @override
  String debugLabel(ToolSummary item) => item.name;

  void setMode(ToolScreenMode mode) {
    if (_mode == mode) return;
    _mode = mode;
    filters = normalizeFilters(defaultFilters);
    _resetCategories();
    load(force: true);
  }

  /// Kept for shell auth wiring; catalog is available to all users.
  void onUserChanged({required bool isAdmin}) {}

  @override
  Future<CatalogPage<ToolSummary>> fetchFirstPage() async {
    final results = await Future.wait([
      fetchPage(0),
      _ensureCategoriesLoaded(force: true),
    ]);
    return results[0] as CatalogPage<ToolSummary>;
  }

  Future<void> ensureChromeImage() async {
    if (_chromeImageUrl != null) return;
    try {
      await _ensureCategoriesLoaded();
      if (_chromeImageUrl != null) return;
      final response = await _service.fetchTools(
        limit: 40,
        offset: 0,
        sort: 'category',
        seed: newCatalogSeed(random),
        hasCustomImage: true,
        showAll: filters.showAll,
        mode: _modeParam,
      );
      if (_pickChromeImage(response.items)) notifyListeners();
    } catch (error) {
      if (kDebugMode) {
        debugPrint('ToolCatalogController.ensureChromeImage failed: $error');
      }
    }
  }

  @override
  Future<void> applyFilters(ToolCatalogFilters filters) async {
    final showAllChanged =
        (_mode == ToolScreenMode.catalog) != this.filters.showAll;
    if (showAllChanged) _resetCategories();
    await super.applyFilters(filters);
  }

  @override
  Future<void> clearFilters() async {
    _resetCategories();
    await super.clearFilters();
  }

  void _resetCategories() {
    _availableCategories = [];
    _categoriesShowAll = null;
  }

  /// Replace a single card in-memory without reloading the whole catalog.
  void replaceToolSummary(ToolSummary updated) =>
      replaceItemWhere((item) => item.id == updated.id, updated);

  /// Remove an inventory occurrence after throw-away.
  void removeTool(int toolId) => removeItemWhere((item) => item.id == toolId);

  @override
  Future<ToolListResponse> fetchPage(int offset) {
    final useSeed = usesRandomSeed;
    final trimmedQuery = filters.searchQuery.trim();
    return _service.fetchTools(
      limit: pageSize,
      offset: offset,
      sort: filters.sort.apiValue,
      seed: useSeed ? requireSeed() : null,
      q: trimmedQuery.isNotEmpty ? trimmedQuery : null,
      categories: filters.categories,
      showAll: filters.showAll,
      mode: _modeParam,
    );
  }

  Future<void> _ensureCategoriesLoaded({bool force = false}) async {
    if (!force &&
        _availableCategories.isNotEmpty &&
        _categoriesShowAll == filters.showAll) {
      return;
    }
    try {
      _availableCategories = await _service.fetchCategories(
        showAll: filters.showAll,
        mode: _modeParam,
      );
      _categoriesShowAll = filters.showAll;
    } catch (error) {
      if (kDebugMode) {
        debugPrint('ToolCatalogController: failed to load categories: $error');
      }
    }
  }

  void _maybePickChromeImage() {
    if (_chromeImageUrl != null) return;
    _pickChromeImage(catalogItems);
  }

  /// Picks a random curated image of [tools]; false when there is none.
  bool _pickChromeImage(List<ToolSummary> tools) {
    final curated = tools
        .map((tool) => tool.mainImageUrl)
        .where(isCuratedToolImageUrl)
        .cast<String>()
        .toList(growable: false);
    if (curated.isEmpty) return false;
    _chromeImageUrl = curated[random.nextInt(curated.length)];
    return true;
  }

  @override
  void dispose() {
    _service.dispose();
    super.dispose();
  }
}
