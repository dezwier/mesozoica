import 'package:flutter/material.dart';

import '../../controllers/dinosaur_catalog_controller.dart';
import '../../theme/map_chrome_theme.dart';
import '../../utils/display_text.dart';
import '../cards/geologic_timeline.dart';
import '../common/filter_sheet.dart';

String dinosaurDietFilterLabel(String value) =>
    toTitleCase(value.replaceAll('-', ' '));

/// Search, diet, length, mass and time filters of the dinosaur catalogs.
class DinosaurFilterSheet {
  DinosaurFilterSheet._();

  static Future<void> show(
    BuildContext context, {
    required DinosaurCatalogFilters initialFilters,
    required ValueChanged<DinosaurCatalogFilters> onApply,
    int? catalogTotal,
  }) {
    return FilterSheet.show<DinosaurCatalogFilters>(
      context,
      initial: initialFilters,
      cleared: (_) => DinosaurCatalogFilters.defaults,
      isActive: (filters) => filters.hasActiveFilters,
      onApply: onApply,
      fields: [
        FilterCustom(
          (context, _) => FilterSheetHeader(
            catalogTotal: catalogTotal,
            catalogNoun: 'dinosaurs',
          ),
        ),
        FilterCustom((context, _) {
          final isDark = Theme.of(context).brightness == Brightness.dark;
          return Divider(
            height: 1,
            thickness: 1,
            color: isDark
                ? MapChromeTheme.leather.withValues(alpha: 0.85)
                : MapChromeTheme.parchmentEdge.withValues(alpha: 0.85),
          );
        }),
        FilterSearch(
          spaceBefore: 16,
          hintText: 'Search dinosaurs…',
          get: (filters) => filters.searchQuery,
          set: (filters, query) => filters.copyWith(searchQuery: query),
        ),
        FilterMultiSelect(
          label: 'Diet',
          description: 'Feeding habit of the dinosaur.',
          options: dinosaurDietFilterOptions,
          labelFor: dinosaurDietFilterLabel,
          get: (filters) => filters.diets,
          set: (filters, diets) => filters.copyWith(diets: diets),
        ),
        FilterRange(
          label: 'Length',
          description: (values) =>
              'Showing ${_formatAmount(values.start)} – '
              '${_formatAmount(values.end)} m',
          min: lengthMMinBound,
          max: lengthMMaxBound,
          get: (filters) => RangeValues(filters.lengthMMin, filters.lengthMMax),
          set: (filters, values) => filters.copyWith(
            lengthMMin: values.start,
            lengthMMax: values.end,
          ),
        ),
        FilterRange(
          spaceBefore: 12,
          label: 'Mass',
          description: (values) =>
              'Showing ${_formatAmount(values.start)} – '
              '${_formatAmount(values.end)} t',
          min: massTMinBound,
          max: massTMaxBound,
          get: (filters) => RangeValues(filters.massTMin, filters.massTMax),
          set: (filters, values) => filters.copyWith(
            massKgMin: values.start * 1000.0,
            massKgMax: values.end * 1000.0,
          ),
        ),
        FilterRange(
          spaceBefore: 12,
          label: 'Time range',
          description: (values) =>
              'Showing ${values.end.round()} – ${values.start.round()} Ma',
          min: GeologicTimeline.mesozoicYoungerMa,
          max: GeologicTimeline.mesozoicOlderMa,
          reversed: true,
          get: (filters) => RangeValues(filters.maYounger, filters.maOlder),
          set: (filters, values) =>
              filters.copyWith(maYounger: values.start, maOlder: values.end),
        ),
      ],
    );
  }

  static String _formatAmount(double value) {
    if (value == value.roundToDouble()) return '${value.round()}';
    return value.toStringAsFixed(1);
  }
}
