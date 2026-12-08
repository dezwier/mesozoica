import 'package:flutter/foundation.dart';

import '../config/geologic_timeline_constants.dart';
import '../models/dinosaur.dart';
import '../services/dinosaur_service.dart';
import 'catalog_controller.dart';

enum DinoScreenMode { catalog, inventory }

/// Canonical diet values from enrichment (empty selection = all).
const dinosaurDietFilterOptions = <String>[
  'herbivore',
  'carnivore',
  'omnivore',
  'piscivore',
  'insectivore',
  'filter-feeder',
  'unknown',
];

const lengthMMinBound = 0.0;
const lengthMMaxBound = 40.0;
const massKgMinBound = 0.0;
const massKgMaxBound = 100000.0; // 100 t
const massTMinBound = 0.0;
const massTMaxBound = 100.0;

class DinosaurCatalogFilters {
  const DinosaurCatalogFilters({
    this.searchQuery = '',
    this.maYounger = mesozoicYoungerMa,
    this.maOlder = mesozoicOlderMa,
    this.diets = const {},
    this.lengthMMin = lengthMMinBound,
    this.lengthMMax = lengthMMaxBound,
    this.massKgMin = massKgMinBound,
    this.massKgMax = massKgMaxBound,
  });

  final String searchQuery;
  final double maYounger;
  final double maOlder;
  final Set<String> diets;
  final double lengthMMin;
  final double lengthMMax;
  final double massKgMin;
  final double massKgMax;

  bool get hasActiveFilters {
    if (searchQuery.trim().isNotEmpty) return true;
    if (diets.isNotEmpty) return true;
    if (hasLengthFilter) return true;
    if (hasMassFilter) return true;
    return hasTimeFilter;
  }

  bool get hasTimeFilter =>
      maYounger > mesozoicYoungerMa || maOlder < mesozoicOlderMa;

  bool get hasLengthFilter =>
      lengthMMin > lengthMMinBound || lengthMMax < lengthMMaxBound;

  bool get hasMassFilter =>
      massKgMin > massKgMinBound || massKgMax < massKgMaxBound;

  double get massTMin => massKgMin / 1000.0;
  double get massTMax => massKgMax / 1000.0;

  DinosaurCatalogFilters copyWith({
    String? searchQuery,
    double? maYounger,
    double? maOlder,
    Set<String>? diets,
    double? lengthMMin,
    double? lengthMMax,
    double? massKgMin,
    double? massKgMax,
  }) {
    return DinosaurCatalogFilters(
      searchQuery: searchQuery ?? this.searchQuery,
      maYounger: maYounger ?? this.maYounger,
      maOlder: maOlder ?? this.maOlder,
      diets: diets ?? this.diets,
      lengthMMin: lengthMMin ?? this.lengthMMin,
      lengthMMax: lengthMMax ?? this.lengthMMax,
      massKgMin: massKgMin ?? this.massKgMin,
      massKgMax: massKgMax ?? this.massKgMax,
    );
  }

  static const defaults = DinosaurCatalogFilters();

  @override
  bool operator ==(Object other) {
    return other is DinosaurCatalogFilters &&
        searchQuery == other.searchQuery &&
        maYounger == other.maYounger &&
        maOlder == other.maOlder &&
        lengthMMin == other.lengthMMin &&
        lengthMMax == other.lengthMMax &&
        massKgMin == other.massKgMin &&
        massKgMax == other.massKgMax &&
        setEquals(diets, other.diets);
  }

  @override
  int get hashCode => Object.hash(
    searchQuery,
    maYounger,
    maOlder,
    lengthMMin,
    lengthMMax,
    massKgMin,
    massKgMax,
    Object.hashAllUnordered(diets),
  );
}

class DinosaurCatalogController
    extends CatalogController<DinosaurSummary, DinosaurCatalogFilters> {
  DinosaurCatalogController({DinosaurService? service})
    : _service = service ?? DinosaurService(),
      super(DinosaurCatalogFilters.defaults);

  static const pageSize = 20;

  final DinosaurService _service;

  DinoScreenMode _mode = DinoScreenMode.inventory;

  DinoScreenMode get mode => _mode;
  @override
  bool get hasActiveFilters => filters.hasActiveFilters;

  bool get _hasSearch => filters.searchQuery.trim().isNotEmpty;

  @override
  DinosaurCatalogFilters get defaultFilters => DinosaurCatalogFilters.defaults;

  @override
  bool get usesRandomSeed => !_hasSearch;

  @override
  String get debugLoadDetails =>
      'sort=${_hasSearch ? 'name' : 'random'}, seed=$seed';

  @override
  String debugLabel(DinosaurSummary item) => item.name;

  void setMode(DinoScreenMode mode) {
    if (_mode == mode) return;
    _mode = mode;
    load(force: true);
  }

  @override
  Future<void> applyFilters(DinosaurCatalogFilters filters) async {
    // The filter sheet applies on every close. An unchanged selection must
    // not reload: inventory order is a fresh random seed on each load, so
    // the cover-flow card in front would change.
    if (filters == this.filters && catalogItems.isNotEmpty) return;
    await super.applyFilters(filters);
  }

  @override
  Future<DinosaurListResponse> fetchPage(int offset) {
    final hasSearch = _hasSearch;
    return fetchMatching(
      filters,
      offset: offset,
      sort: hasSearch ? 'name' : 'random',
      seed: hasSearch ? null : requireSeed(),
      mode: _mode == DinoScreenMode.inventory ? 'inventory' : 'catalog',
    );
  }

  /// The page at [offset] of the dinosaurs [filters] let through (a search
  /// ignores the time range).
  Future<DinosaurListResponse> fetchMatching(
    DinosaurCatalogFilters filters, {
    required int offset,
    required String sort,
    required String mode,
    String? seed,
  }) {
    final query = filters.searchQuery.trim();
    final hasSearch = query.isNotEmpty;
    return _service.fetchDinosaurs(
      limit: pageSize,
      offset: offset,
      sort: sort,
      seed: seed,
      q: hasSearch ? query : null,
      maYounger: !hasSearch && filters.hasTimeFilter ? filters.maYounger : null,
      maOlder: !hasSearch && filters.hasTimeFilter ? filters.maOlder : null,
      diets: filters.diets,
      lengthMMin: filters.hasLengthFilter ? filters.lengthMMin : null,
      lengthMMax: filters.hasLengthFilter ? filters.lengthMMax : null,
      massKgMin: filters.hasMassFilter ? filters.massKgMin : null,
      massKgMax: filters.hasMassFilter ? filters.massKgMax : null,
      mode: mode,
      group: 'dinosaur',
    );
  }

  /// Update a catalog dinosaur after an admin status change.
  void replaceDinosaur(DinosaurSummary dinosaur) {
    final typeId = dinosaur.dinosaurTypeId ?? dinosaur.id;
    replaceItemWhere(
      (item) => (item.dinosaurTypeId ?? item.id) == typeId,
      dinosaur,
    );
  }

  /// Remove an inventory occurrence after throw-away.
  void removeDinosaur(int dinosaurId) =>
      removeItemWhere((item) => item.id == dinosaurId);

  @override
  void dispose() {
    _service.dispose();
    super.dispose();
  }
}
