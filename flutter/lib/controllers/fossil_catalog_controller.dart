import 'package:flutter/foundation.dart';

import '../config/geologic_timeline_constants.dart';
import '../controllers/catalog_mode_controller.dart';
import '../models/fossil.dart';
import '../services/fossil_service.dart';
import '../utils/curated_image_url.dart';
import 'catalog_controller.dart';

class FossilCatalogFilters {
  const FossilCatalogFilters({
    this.dinoSearchQuery = '',
    this.fossilSearchQuery = '',
    this.maYounger = mesozoicYoungerMa,
    this.maOlder = mesozoicOlderMa,
    this.onlyCustomFossilImage = false,
    this.onlyLlmEnriched = true,
  });

  final String dinoSearchQuery;
  final String fossilSearchQuery;
  final double maYounger;
  final double maOlder;
  final bool onlyCustomFossilImage;
  final bool onlyLlmEnriched;

  bool get hasSearch =>
      dinoSearchQuery.trim().isNotEmpty || fossilSearchQuery.trim().isNotEmpty;

  bool get hasActiveFilters {
    if (hasSearch) return true;
    if (onlyCustomFossilImage) return true;
    if (!onlyLlmEnriched) return true;
    return maYounger > mesozoicYoungerMa || maOlder < mesozoicOlderMa;
  }

  bool get hasTimeFilter =>
      maYounger > mesozoicYoungerMa || maOlder < mesozoicOlderMa;

  FossilCatalogFilters copyWith({
    String? dinoSearchQuery,
    String? fossilSearchQuery,
    double? maYounger,
    double? maOlder,
    bool? onlyCustomFossilImage,
    bool? onlyLlmEnriched,
  }) {
    return FossilCatalogFilters(
      dinoSearchQuery: dinoSearchQuery ?? this.dinoSearchQuery,
      fossilSearchQuery: fossilSearchQuery ?? this.fossilSearchQuery,
      maYounger: maYounger ?? this.maYounger,
      maOlder: maOlder ?? this.maOlder,
      onlyCustomFossilImage:
          onlyCustomFossilImage ?? this.onlyCustomFossilImage,
      onlyLlmEnriched: onlyLlmEnriched ?? this.onlyLlmEnriched,
    );
  }

  static const defaults = FossilCatalogFilters();
}

class FossilCatalogController
    extends CatalogController<FossilSummary, FossilCatalogFilters> {
  FossilCatalogController({
    FossilService? service,
    CatalogModeController? catalogModeController,
  }) : _service = service ?? FossilService(),
       _catalogModeController = catalogModeController,
       super(FossilCatalogFilters.defaults);

  static const pageSize = 20;
  static const _clientScanPageSize = 500;

  final FossilService _service;
  final CatalogModeController? _catalogModeController;

  bool _useClientCustomImageFilter = false;

  @override
  bool get hasActiveFilters {
    if (_dataSource == CatalogDataSource.field) {
      if (filters.hasSearch) return true;
      if (filters.onlyCustomFossilImage) return true;
      return filters.hasTimeFilter;
    }
    return filters.hasActiveFilters;
  }

  /// Archive catalog defaults to enriched fossils; field discoveries skip that.
  bool? get _llmEnrichedQuery {
    if (_dataSource == CatalogDataSource.field) return null;
    return filters.onlyLlmEnriched ? true : null;
  }

  CatalogDataSource get _dataSource =>
      _catalogModeController?.dataSource ?? CatalogDataSource.archive;

  @override
  FossilCatalogFilters get defaultFilters => FossilCatalogFilters.defaults;

  @override
  bool get usesRandomSeed => !filters.hasSearch;

  @override
  void beforeLoad() => _useClientCustomImageFilter = false;

  @override
  bool canLoadMore() => !_useClientCustomImageFilter && seed != null;

  @override
  String get debugLoadDetails =>
      'sort=${filters.hasSearch ? 'name' : 'random'}, seed=$seed';

  @override
  String debugLabel(FossilSummary item) => item.displayTitle;

  @override
  Future<FossilListResponse> fetchPage(int offset) async {
    if (filters.onlyCustomFossilImage && _useClientCustomImageFilter) {
      return _fetchAllCuratedClientSide();
    }

    final response = await _fetch(
      limit: pageSize,
      offset: offset,
      seed: filters.hasSearch ? null : requireSeed(),
      hasCustomFossilImage: filters.onlyCustomFossilImage,
    );

    if (filters.onlyCustomFossilImage &&
        offset == 0 &&
        !_serverHonorsCustomImageFilter(response)) {
      _useClientCustomImageFilter = true;
      if (kDebugMode) {
        debugPrint(
          'FossilCatalogController: API ignored has_custom_fossil_image; '
          'scanning catalog client-side',
        );
      }
      return _fetchAllCuratedClientSide();
    }

    return response;
  }

  Future<FossilListResponse> _fetch({
    required int limit,
    required int offset,
    required String? seed,
    bool hasCustomFossilImage = false,
  }) {
    final filters = this.filters;
    final hasSearch = filters.hasSearch;
    return _service.fetchFossils(
      limit: limit,
      offset: offset,
      sort: hasSearch ? 'name' : 'random',
      seed: hasSearch ? null : seed,
      dinoQ: hasSearch ? filters.dinoSearchQuery.trim() : null,
      fossilQ: hasSearch ? filters.fossilSearchQuery.trim() : null,
      maYounger: !hasSearch && filters.hasTimeFilter ? filters.maYounger : null,
      maOlder: !hasSearch && filters.hasTimeFilter ? filters.maOlder : null,
      hasCustomFossilImage: hasCustomFossilImage,
      llmEnriched: _llmEnrichedQuery,
      dataSource: _dataSource,
    );
  }

  bool _serverHonorsCustomImageFilter(FossilListResponse response) {
    return !response.items.any(
      (fossil) => !isCuratedFossilImageUrl(fossil.mainImageUrl),
    );
  }

  Future<FossilListResponse> _fetchAllCuratedClientSide() async {
    final seed = this.seed ?? newCatalogSeed(random);
    final curated = <FossilSummary>[];
    var offset = 0;
    var hasMore = true;

    while (hasMore) {
      final response = await _fetch(
        limit: _clientScanPageSize,
        offset: offset,
        seed: seed,
      );
      curated.addAll(
        response.items.where(
          (fossil) => isCuratedFossilImageUrl(fossil.mainImageUrl),
        ),
      );
      offset += response.items.length;
      hasMore = response.hasMore;
      if (response.items.isEmpty) break;
    }

    if (!filters.hasSearch && curated.length > 1) {
      curated.shuffle(random);
    }

    return FossilListResponse(
      items: curated,
      total: curated.length,
      limit: curated.length,
      offset: 0,
      hasNext: false,
    );
  }

  /// Update or remove a fossil after an admin status change.
  void replaceFossil(FossilSummary fossil) {
    if (fossil.isHidden) {
      removeItemWhere((item) => item.id == fossil.id);
    } else {
      replaceItemWhere((item) => item.id == fossil.id, fossil);
    }
  }

  /// Remove a field fossil after throw-away.
  void removeFossil(int fossilId) =>
      removeItemWhere((item) => item.id == fossilId);

  @override
  void dispose() {
    _service.dispose();
    super.dispose();
  }
}
