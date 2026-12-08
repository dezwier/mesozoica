import 'package:flutter/material.dart';

import '../../controllers/fossil_catalog_controller.dart';
import '../cards/geologic_timeline.dart';
import '../common/filter_sheet.dart';

/// Search, illustration, enrichment and time filters of the fossil catalog.
class FossilFilterSheet {
  FossilFilterSheet._();

  static Future<void> show(
    BuildContext context, {
    required FossilCatalogFilters initialFilters,
    required ValueChanged<FossilCatalogFilters> onApply,
    int? catalogTotal,
    bool showLlmEnrichedFilter = true,
  }) {
    return FilterSheet.show<FossilCatalogFilters>(
      context,
      initial: initialFilters,
      cleared: (_) => FossilCatalogFilters.defaults,
      isActive: (filters) => filters.hasActiveFilters,
      onApply: onApply,
      fields: [
        FilterCustom(
          (context, _) => FilterSheetHeader(
            catalogTotal: catalogTotal,
            catalogNoun: 'fossils',
          ),
        ),
        FilterSearch(
          hintText: 'Search dinosaur name…',
          get: (filters) => filters.dinoSearchQuery,
          set: (filters, query) => filters.copyWith(dinoSearchQuery: query),
        ),
        FilterSearch(
          spaceBefore: 12,
          hintText: 'Search fossil name…',
          get: (filters) => filters.fossilSearchQuery,
          set: (filters, query) => filters.copyWith(fossilSearchQuery: query),
        ),
        FilterToggle(
          label: 'Illustrated',
          description: 'Only show fossils with a curated card image.',
          offLabel: 'All',
          onLabel: 'Illustrated only',
          get: (filters) => filters.onlyCustomFossilImage,
          set: (filters, value) =>
              filters.copyWith(onlyCustomFossilImage: value),
        ),
        if (showLlmEnrichedFilter)
          FilterToggle(
            label: 'Enriched',
            description: 'Only show fossils with LLM enrichment completed.',
            offLabel: 'All',
            onLabel: 'Enriched only',
            get: (filters) => filters.onlyLlmEnriched,
            set: (filters, value) => filters.copyWith(onlyLlmEnriched: value),
          ),
        FilterRange(
          label: 'Time range',
          description: (values) =>
              'Showing ${values.end.round()} – ${values.start.round()} Ma',
          min: GeologicTimeline.mesozoicYoungerMa,
          max: GeologicTimeline.mesozoicOlderMa,
          reversed: true,
          inline: false,
          boundLabels: (
            '${GeologicTimeline.mesozoicOlderMa.round()} Ma',
            '${GeologicTimeline.mesozoicYoungerMa.round()} Ma',
          ),
          get: (filters) => RangeValues(filters.maYounger, filters.maOlder),
          set: (filters, values) =>
              filters.copyWith(maYounger: values.start, maOlder: values.end),
        ),
      ],
    );
  }
}
