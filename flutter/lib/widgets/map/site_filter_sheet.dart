import 'package:flutter/material.dart';
import 'package:lfd_settings/lfd_settings.dart';
import 'package:intl/intl.dart';

import '../../models/site_map_filters.dart';
import '../common/app_toast.dart';
import '../common/filter_sheet.dart';

/// Site filters of the map, the site inventory and the site catalog; the
/// `show…Section` flags pick the sections each of them offers.
class SiteFilterSheet {
  SiteFilterSheet._();

  static final _dayLabel = DateFormat('MMM d, yyyy');

  /// [showSortSection]: inventory-only Nearest / Discovered sorts.
  /// [showDiscoveryTimeSection], [showHowDiscoveredSection]: inventory/map.
  /// [canSortByDistance]: when false, Nearest is greyed out with a toast.
  /// [earliestDiscovery]: oldest discovery among current cards; drives the
  /// slider's first day.
  static Future<void> show(
    BuildContext context, {
    required SiteMapFilters initialFilters,
    required ValueChanged<SiteMapFilters> onApply,
    bool showStatusSection = true,
    bool showReconRoutesSection = false,
    bool showSortSection = false,
    bool showDiscoveryTimeSection = true,
    bool showHowDiscoveredSection = true,
    bool canSortByDistance = true,
    DateTime? earliestDiscovery,
  }) {
    final window = _DiscoveryWindow(earliestDiscovery);
    var initial = initialFilters.copyWith(
      filterByStatus: showStatusSection ? true : null,
    );
    if (showSortSection &&
        initial.sort == SiteCatalogSort.distance &&
        !canSortByDistance) {
      initial = initial.copyWith(sort: SiteCatalogSort.discoveredAtDesc);
    }
    final onlyCatalogSections =
        !showSortSection &&
        !showStatusSection &&
        !showDiscoveryTimeSection &&
        !showHowDiscoveredSection;

    FilterMultiSelect<SiteMapFilters> multiSelect({
      required String label,
      required String description,
      required List<String> options,
      required Set<String> Function(SiteMapFilters filters) get,
      required SiteMapFilters Function(SiteMapFilters, Set<String>) set,
    }) => FilterMultiSelect(
      label: label,
      description: description,
      options: options,
      labelFor: siteFilterOptionLabel,
      get: get,
      set: set,
    );

    return FilterSheet.show<SiteMapFilters>(
      context,
      initial: initial,
      padding: const EdgeInsets.fromLTRB(20, 8, 20, 24),
      onApply: onApply,
      finalize: showDiscoveryTimeSection ? window.snapToDays : null,
      isActive: (filters) => onlyCatalogSections
          ? filters.hasActiveCatalogFilters
          : filters.hasActiveFilters,
      cleared: (pending) => pending.copyWith(
        statuses: showStatusSection ? {...siteStatusOptions} : null,
        periods: {...sitePeriodOptions},
        rockTypes: {...siteRockTypeOptions},
        howDiscovered: showHowDiscoveredSection
            ? {...siteHowDiscoveredOptions}
            : null,
        clearDiscoveryTime: showDiscoveryTimeSection,
        sort: showSortSection
            ? (canSortByDistance
                  ? SiteCatalogSort.distance
                  : SiteCatalogSort.discoveredAtDesc)
            : null,
        showPastAerialRoutes: showReconRoutesSection ? true : null,
      ),
      fields: [
        FilterCustom(
          (context, _) => _chapterHeader(context, 'Excavation Sites'),
        ),
        if (showSortSection)
          FilterChoice<SiteMapFilters, SiteCatalogSort>(
            spaceBefore: 16,
            label: 'Sort',
            description: 'Order catalog cards in the list.',
            options: SiteCatalogSort.values,
            labelFor: (sort) => sort.label,
            enabled: (sort) =>
                sort != SiteCatalogSort.distance || canSortByDistance,
            onDisabledSelected: (context) => AppToast.info(
              context,
              'Waiting for your current location to sort by nearest',
            ),
            get: (filters) => filters.sort,
            set: (filters, sort) => filters.copyWith(sort: sort),
          ),
        if (showDiscoveryTimeSection)
          FilterCustom(
            spaceBefore: 20,
            (context, sheet) => window.section(context, sheet),
          ),
        if (showStatusSection)
          multiSelect(
            label: 'Status',
            description: 'Lifecycle stage of field sites.',
            options: siteStatusOptions,
            get: (filters) => filters.statuses,
            set: (filters, value) => filters.copyWith(statuses: value),
          ),
        multiSelect(
          label: 'Period',
          description: 'Geologic period of the site.',
          options: sitePeriodOptions,
          get: (filters) => filters.periods,
          set: (filters, value) => filters.copyWith(periods: value),
        ),
        if (showHowDiscoveredSection)
          multiSelect(
            label: 'Discovery',
            description: 'How the site was found.',
            options: siteHowDiscoveredOptions,
            get: (filters) => filters.howDiscovered,
            set: (filters, value) => filters.copyWith(howDiscovered: value),
          ),
        multiSelect(
          label: 'Rock type',
          description: 'Lithology recorded for the site.',
          options: siteRockTypeOptions,
          get: (filters) => filters.rockTypes,
          set: (filters, value) => filters.copyWith(rockTypes: value),
        ),
        if (showReconRoutesSection) ...[
          FilterCustom(
            spaceBefore: 28,
            (context, _) => _chapterHeader(context, 'Map overlays'),
          ),
          FilterToggle(
            spaceBefore: 16,
            label: 'Past routes',
            description: 'Show completed aerial routes from the last 24h.',
            offLabel: 'Hide',
            onLabel: 'Show',
            get: (filters) => filters.showPastAerialRoutes,
            set: (filters, value) =>
                filters.copyWith(showPastAerialRoutes: value),
          ),
        ],
      ],
    );
  }

  static Widget _chapterHeader(BuildContext context, String title) {
    final theme = Theme.of(context);
    return Text(
      title,
      style: theme.textTheme.titleSmall?.copyWith(
        fontWeight: FontWeight.w600,
        color: theme.colorScheme.onSurfaceVariant,
        letterSpacing: 0.2,
      ),
    );
  }
}

/// The discovery-day range slider: whole UTC days from the earliest
/// discovery (or a fallback window) to today.
class _DiscoveryWindow {
  _DiscoveryWindow(DateTime? earliestDiscovery)
    : hasDates = earliestDiscovery != null,
      dayCount = discoveryTimeNaturalDaySpan(
        earliestDiscovery: earliestDiscovery,
      ) {
    final bounds = discoveryTimeWindowBounds(
      earliestDiscovery: earliestDiscovery,
    );
    start = bounds.start;
    end = bounds.end;
  }

  final bool hasDates;

  /// Calendar days from earliest → today. `0` = same day (no range slider).
  final int dayCount;
  late final DateTime start;
  late final DateTime end;

  bool get canSlide => hasDates && dayCount >= 1;

  RangeValues daysOf(SiteMapFilters filters) {
    if (!canSlide) return const RangeValues(0, 0);
    // Unbound filter = full window (do not map start/end dates to day 0/0).
    if (filters.discoveredAfter == null && filters.discoveredBefore == null) {
      return RangeValues(0, dayCount.toDouble());
    }
    final after = filters.discoveredAfter == null
        ? start
        : discoveryDateOnlyUtc(filters.discoveredAfter!);
    final before = filters.discoveredBefore == null
        ? end
        : discoveryDateOnlyUtc(filters.discoveredBefore!);
    final a = after.difference(start).inDays.clamp(0, dayCount).toDouble();
    final b = before.difference(start).inDays.clamp(0, dayCount).toDouble();
    return RangeValues(a <= b ? a : b, a <= b ? b : a);
  }

  DateTime dateAtDay(double day) {
    final clamped = day.round().clamp(0, dayCount);
    return start.add(Duration(days: clamped));
  }

  /// [filters] with the discovery range of [days]: unbound for the full span.
  SiteMapFilters withDays(SiteMapFilters filters, RangeValues days) {
    final fullSpan =
        !canSlide || (days.start <= 0.001 && days.end >= dayCount - 0.001);
    if (fullSpan) return filters.copyWith(clearDiscoveryTime: true);
    return filters.copyWith(
      discoveredAfter: dateAtDay(days.start),
      discoveredBefore: dateAtDay(
        days.end,
      ).add(const Duration(hours: 23, minutes: 59, seconds: 59)),
    );
  }

  /// [filters] with the discovery range on whole slider days.
  SiteMapFilters snapToDays(SiteMapFilters filters) =>
      withDays(filters, daysOf(filters));

  String formatDay(DateTime day) {
    final date = discoveryDateOnlyUtc(day);
    if (!date.isBefore(end)) return 'Today';
    return SiteFilterSheet._dayLabel.format(date.toLocal());
  }

  Widget section(BuildContext context, FilterSheetState<SiteMapFilters> sheet) {
    final theme = Theme.of(context);
    final noteStyle = theme.textTheme.bodySmall?.copyWith(
      color: theme.colorScheme.onSurfaceVariant,
    );
    final days = daysOf(sheet.pending);
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        Text(
          'Discovery time',
          style: theme.textTheme.titleMedium?.copyWith(
            fontWeight: FontWeight.bold,
          ),
        ),
        const SizedBox(height: 2),
        Text(
          'Limit sites by when you discovered them.',
          style: SettingsFormStyles.finePrintStyle(context),
        ),
        if (!hasDates)
          Padding(
            padding: const EdgeInsets.only(top: 8),
            child: Text(
              'No discovery dates on current sites yet.',
              style: noteStyle,
            ),
          )
        else if (!canSlide)
          Padding(
            padding: const EdgeInsets.only(top: 8),
            child: Text(
              'All current sites were discovered on ${formatDay(start)}.',
              style: noteStyle,
            ),
          )
        else ...[
          RangeSlider(
            values: days,
            min: 0,
            max: dayCount.toDouble(),
            divisions: dayCount,
            onChanged: (values) =>
                sheet.update(withDays(sheet.pending, values)),
          ),
          Padding(
            padding: const EdgeInsets.symmetric(horizontal: 4),
            child: Row(
              children: [
                Text(formatDay(dateAtDay(days.start)), style: noteStyle),
                const Spacer(),
                Text(formatDay(dateAtDay(days.end)), style: noteStyle),
              ],
            ),
          ),
        ],
      ],
    );
  }
}
