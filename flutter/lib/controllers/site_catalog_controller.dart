import 'package:latlong2/latlong.dart';

import '../controllers/catalog_mode_controller.dart';
import '../models/site.dart';
import '../models/site_map_filters.dart';
import '../services/location_service.dart';
import '../services/site_service.dart';
import 'catalog_controller.dart';

class SiteCatalogController
    extends CatalogController<SiteSummary, SiteMapFilters> {
  SiteCatalogController({
    SiteService? service,
    CatalogModeController? catalogModeController,
    LocationService? locationService,
  }) : _service = service ?? SiteService(),
       _catalogModeController = catalogModeController,
       _locationService = locationService,
       super(SiteMapFilters());

  static const pageSize = 20;

  final SiteService _service;
  final CatalogModeController? _catalogModeController;
  final LocationService? _locationService;

  /// Visible catalog rows after applying client-side period/rock/status filters.
  @override
  List<SiteSummary> get items {
    if (!_needsClientMatch) {
      return List.unmodifiable(catalogItems);
    }
    return List.unmodifiable(catalogItems.where(filters.matches));
  }

  /// Oldest discovery among loaded (unfiltered) catalog pages.
  DateTime? get earliestDiscovery => earliestSiteDiscovery(catalogItems);

  /// Period/rock/status still filter client-side; discovery is also matched
  /// client-side as a safety net (and for empty checkbox groups).
  bool get _needsClientMatch {
    final filters = this.filters;
    final periodActive = filters.periods.length != sitePeriodOptions.length;
    final rockActive = filters.rockTypes.length != siteRockTypeOptions.length;
    final statusActive =
        filters.filterByStatus &&
        filters.statuses.length != siteStatusOptions.length;
    return periodActive ||
        rockActive ||
        statusActive ||
        filters.howDiscoveredActive ||
        filters.discoveryTimeActive();
  }

  @override
  bool get isEmpty =>
      !loading && !isLoadingMore && error == null && items.isEmpty;
  @override
  bool get hasActiveFilters => filters.hasActiveFilters;

  LatLng? get currentLocation => _locationService?.currentLocation;

  CatalogDataSource get _dataSource =>
      _catalogModeController?.dataSource ?? CatalogDataSource.archive;

  bool get _isFieldMode => _dataSource == CatalogDataSource.field;

  @override
  SiteMapFilters get defaultFilters => SiteMapFilters();

  /// Status filters only apply to field sites.
  @override
  SiteMapFilters normalizeFilters(SiteMapFilters filters) =>
      filters.copyWith(filterByStatus: _isFieldMode);

  @override
  void beforeLoad() => filters = normalizeFilters(filters);

  @override
  String get debugLoadDetails => 'sort=${filters.sort.apiValue}';

  @override
  String debugLabel(SiteSummary item) => item.displayTitle;

  @override
  Future<void> afterLoad(int seq) => _fillUntil(seq, minVisible: pageSize);

  @override
  Future<void> loadMore() async {
    if (loading || isLoadingMore || !hasMore || error != null) return;

    if (_needsClientMatch) {
      final before = items.length;
      await _fillUntil(loadSeq, minVisible: before + 1);
      return;
    }

    await fetchNextPage();
  }

  /// Keep paging until [items] reaches [minVisible] or the catalog is exhausted.
  Future<void> _fillUntil(int seq, {required int minVisible}) async {
    if (!_needsClientMatch) return;
    while (isCurrentLoad(seq) &&
        hasMore &&
        error == null &&
        items.length < minVisible) {
      final before = catalogItems.length;
      await fetchNextPage();
      if (!isCurrentLoad(seq)) return;
      if (catalogItems.length == before) return;
    }
  }

  void replaceSite(SiteSummary site) =>
      replaceItemWhere((item) => item.siteId == site.siteId, site);

  /// Remove a field site after throw-away.
  void removeSite(int siteId) =>
      removeItemWhere((item) => item.siteId == siteId);

  /// Insert or replace a site after discovery without a full catalog reload.
  void upsertSite(SiteSummary site) {
    if (catalogItems.any((item) => item.siteId == site.siteId)) {
      replaceSite(site);
      return;
    }
    catalogItems = [site, ...catalogItems];
    catalogTotal = catalogTotal + 1;
    notifyListeners();
  }

  @override
  Future<SiteListResponse> fetchPage(int offset) {
    final filters = this.filters;
    var sort = filters.sort;
    final origin = _locationService?.currentLocation;
    if (sort == SiteCatalogSort.distance && origin == null) {
      sort = SiteCatalogSort.discoveredAtDesc;
    }

    final how = filters.howDiscoveredActive
        ? filters.howDiscovered.toList()
        : null;
    final timeActive = filters.discoveryTimeActive();
    final after = timeActive ? filters.discoveredAfter : null;
    final before = timeActive ? filters.discoveredBefore : null;

    return _service.fetchSites(
      limit: pageSize,
      offset: offset,
      sort: sort.apiValue,
      dataSource: _dataSource,
      howDiscovered: how,
      discoveredAfter: after,
      discoveredBefore: before,
      lat: sort == SiteCatalogSort.distance ? origin?.latitude : null,
      lon: sort == SiteCatalogSort.distance ? origin?.longitude : null,
    );
  }

  @override
  void dispose() {
    _service.dispose();
    super.dispose();
  }
}
