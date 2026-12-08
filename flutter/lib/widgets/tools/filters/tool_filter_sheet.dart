import 'package:flutter/material.dart';
import 'package:lfd_settings/lfd_settings.dart';

import '../../../controllers/tool_catalog_controller.dart';
import '../../../models/tool.dart';
import '../../common/filter_sheet.dart';

/// Search, sort and category filters of the tool catalogs.
class ToolFilterSheet {
  ToolFilterSheet._();

  static Future<void> show(
    BuildContext context, {
    required ToolCatalogFilters initialFilters,
    required ValueChanged<ToolCatalogFilters> onApply,
    ToolScreenMode mode = ToolScreenMode.inventory,
    int? catalogTotal,
    List<ToolCategoryOption> availableCategories = const [],
  }) {
    final sortOptions = ToolCatalogSort.optionsFor(mode);
    final categoryLabels = {
      for (final option in availableCategories) option.value: option.label,
    };
    return FilterSheet.show<ToolCatalogFilters>(
      context,
      initial: initialFilters,
      cleared: (_) => ToolCatalogFilters.defaultsFor(mode),
      isActive: (filters) => filters.hasActiveFiltersFor(mode),
      onApply: onApply,
      fields: [
        FilterCustom(
          (context, _) => FilterSheetHeader(
            catalogTotal: catalogTotal,
            catalogNoun: 'tools',
          ),
        ),
        FilterSearch(
          hintText: 'Search tool name…',
          get: (filters) => filters.searchQuery,
          set: (filters, query) => filters.copyWith(searchQuery: query),
        ),
        FilterChoice<ToolCatalogFilters, ToolCatalogSort>(
          label: 'Sort',
          description: 'Order tools in the catalog list.',
          options: sortOptions,
          labelFor: (sort) => sort.label,
          // An inventory-only sort (obtain date) opened in the catalog shows
          // the catalog default, and is kept unless another sort is picked.
          get: (filters) => sortOptions.contains(filters.sort)
              ? filters.sort
              : ToolCatalogSort.defaultFor(mode),
          set: (filters, sort) => filters.copyWith(sort: sort),
        ),
        if (availableCategories.isNotEmpty)
          FilterMultiSelect(
            label: 'Category',
            description: 'Limit tools to one or more categories.',
            options: categoryLabels.keys.toList(growable: false),
            labelFor: (value) => categoryLabels[value] ?? value,
            emptyMeansAll: true,
            get: (filters) => filters.categories,
            set: (filters, categories) =>
                filters.copyWith(categories: categories),
          ),
      ],
      footer: [
        if (availableCategories.isNotEmpty)
          Builder(
            builder: (context) => Padding(
              padding: const EdgeInsets.only(top: 4),
              child: Text(
                'Long-press an option in a multi-select menu to keep only that one.',
                style: SettingsFormStyles.finePrintStyle(context),
              ),
            ),
          ),
      ],
    );
  }
}
