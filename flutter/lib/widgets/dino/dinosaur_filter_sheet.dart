import 'package:flutter/material.dart';
import 'package:lfd_settings/lfd_settings.dart';

import '../../controllers/dinosaur_catalog_controller.dart';
import '../../theme/map_chrome_theme.dart';
import '../../utils/display_text.dart';
import '../cards/geologic_timeline.dart';
import '../common/drawer_sheet_sizes.dart';
import '../common/filter_sheet_parts.dart';

String dinosaurDietFilterLabel(String value) =>
    toTitleCase(value.replaceAll('-', ' '));

class DinosaurFilterSheet extends StatefulWidget {
  const DinosaurFilterSheet({
    super.key,
    required this.initialFilters,
    required this.onPendingChanged,
    this.catalogTotal,
  });

  final DinosaurCatalogFilters initialFilters;
  final ValueChanged<DinosaurCatalogFilters> onPendingChanged;
  final int? catalogTotal;

  static Future<void> show(
    BuildContext context, {
    required DinosaurCatalogFilters initialFilters,
    required ValueChanged<DinosaurCatalogFilters> onApply,
    int? catalogTotal,
  }) async {
    var pending = initialFilters;
    await showModalBottomSheet<void>(
      context: context,
      isScrollControlled: true,
      useSafeArea: true,
      showDragHandle: true,
      backgroundColor: Theme.of(context).colorScheme.surface,
      shape: const RoundedRectangleBorder(
        borderRadius: BorderRadius.vertical(top: Radius.circular(20)),
      ),
      builder: (_) => DinosaurFilterSheet(
        initialFilters: initialFilters,
        catalogTotal: catalogTotal,
        onPendingChanged: (filters) => pending = filters,
      ),
    );
    onApply(pending);
  }

  @override
  State<DinosaurFilterSheet> createState() => _DinosaurFilterSheetState();
}

class _DinosaurFilterSheetState extends State<DinosaurFilterSheet> {
  late final TextEditingController _searchController;
  late String _pendingSearch;
  late RangeValues _pendingRange;
  late Set<String> _pendingDiets;
  late RangeValues _pendingLengthM;
  late RangeValues _pendingMassT;

  @override
  void initState() {
    super.initState();
    _pendingSearch = widget.initialFilters.searchQuery;
    _searchController = TextEditingController(text: _pendingSearch);
    _pendingRange = RangeValues(
      widget.initialFilters.maYounger,
      widget.initialFilters.maOlder,
    );
    _pendingDiets = Set<String>.from(widget.initialFilters.diets);
    _pendingLengthM = RangeValues(
      widget.initialFilters.lengthMMin,
      widget.initialFilters.lengthMMax,
    );
    _pendingMassT = RangeValues(
      widget.initialFilters.massTMin,
      widget.initialFilters.massTMax,
    );
  }

  @override
  void dispose() {
    _searchController.dispose();
    super.dispose();
  }

  DinosaurCatalogFilters _buildPendingFilters() {
    return DinosaurCatalogFilters(
      searchQuery: _pendingSearch.trim(),
      maYounger: _pendingRange.start,
      maOlder: _pendingRange.end,
      diets: Set<String>.from(_pendingDiets),
      lengthMMin: _pendingLengthM.start,
      lengthMMax: _pendingLengthM.end,
      massKgMin: _pendingMassT.start * 1000.0,
      massKgMax: _pendingMassT.end * 1000.0,
    );
  }

  void _updatePending(VoidCallback update) {
    setState(update);
    widget.onPendingChanged(_buildPendingFilters());
  }

  void _clearPending() {
    _updatePending(() {
      _pendingSearch = '';
      _searchController.clear();
      _pendingRange = const RangeValues(
        GeologicTimeline.mesozoicYoungerMa,
        GeologicTimeline.mesozoicOlderMa,
      );
      _pendingDiets = {};
      _pendingLengthM = const RangeValues(lengthMMinBound, lengthMMaxBound);
      _pendingMassT = const RangeValues(massTMinBound, massTMaxBound);
    });
  }

  void _toggleDiet(String value, bool selected) {
    _updatePending(() {
      if (selected) {
        _pendingDiets.add(value);
      } else {
        _pendingDiets.remove(value);
      }
    });
  }

  void _selectOnlyDiet(String value) {
    _updatePending(() => _pendingDiets = {value});
  }

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final outlineBorder = SettingsFormStyles.outlineBorder(context);
    final isDark = theme.brightness == Brightness.dark;
    final dividerColor = isDark
        ? MapChromeTheme.leather.withValues(alpha: 0.85)
        : MapChromeTheme.parchmentEdge.withValues(alpha: 0.85);
    final divisions =
        (GeologicTimeline.mesozoicOlderMa - GeologicTimeline.mesozoicYoungerMa)
            .round();
    final lengthDivisions = (lengthMMaxBound - lengthMMinBound).round();
    final massDivisions = (massTMaxBound - massTMinBound).round();

    return DraggableScrollableSheet(
      expand: false,
      initialChildSize: DrawerSheetSizes.initialChildSize,
      minChildSize: DrawerSheetSizes.minChildSize,
      maxChildSize: DrawerSheetSizes.maxChildSize,
      builder: (context, scrollController) {
        return ListView(
          controller: scrollController,
          padding: const EdgeInsets.fromLTRB(16, 0, 16, 24),
          children: [
            FilterSheetHeader(
              catalogTotal: widget.catalogTotal,
              catalogNoun: 'dinosaurs',
            ),
            Divider(height: 1, thickness: 1, color: dividerColor),
            const SizedBox(height: 16),
            FilterSearchField(
              controller: _searchController,
              hintText: 'Search dinosaurs…',
              onChanged: (value) {
                _updatePending(() => _pendingSearch = value);
              },
              onClear: () {
                _searchController.clear();
                _updatePending(() => _pendingSearch = '');
              },
            ),
            const SizedBox(height: 20),
            filterMultiSelectRow(
              context: context,
              labelFor: dinosaurDietFilterLabel,
              outlineBorder: outlineBorder,
              label: 'Diet',
              description: 'Feeding habit of the dinosaur.',
              options: dinosaurDietFilterOptions,
              selected: _pendingDiets,
              onToggle: _toggleDiet,
              onSelectOnly: _selectOnlyDiet,
            ),
            const SizedBox(height: 20),
            _sliderRow(
              context: context,
              label: 'Length',
              description:
                  'Showing ${_formatMeters(_pendingLengthM.start)} – '
                  '${_formatMeters(_pendingLengthM.end)} m',
              slider: RangeSlider(
                values: _pendingLengthM,
                min: lengthMMinBound,
                max: lengthMMaxBound,
                divisions: lengthDivisions,
                onChanged: (values) {
                  _updatePending(() => _pendingLengthM = values);
                },
              ),
            ),
            const SizedBox(height: 12),
            _sliderRow(
              context: context,
              label: 'Mass',
              description:
                  'Showing ${_formatTonnes(_pendingMassT.start)} – '
                  '${_formatTonnes(_pendingMassT.end)} t',
              slider: RangeSlider(
                values: _pendingMassT,
                min: massTMinBound,
                max: massTMaxBound,
                divisions: massDivisions,
                onChanged: (values) {
                  _updatePending(() => _pendingMassT = values);
                },
              ),
            ),
            const SizedBox(height: 12),
            _sliderRow(
              context: context,
              label: 'Time range',
              description:
                  'Showing ${_pendingRange.end.round()} – '
                  '${_pendingRange.start.round()} Ma',
              slider: Transform(
                alignment: Alignment.center,
                transform: Matrix4.identity()
                  ..scaleByDouble(-1.0, 1.0, 1.0, 1.0),
                child: RangeSlider(
                  values: _pendingRange,
                  min: GeologicTimeline.mesozoicYoungerMa,
                  max: GeologicTimeline.mesozoicOlderMa,
                  divisions: divisions,
                  onChanged: (values) {
                    _updatePending(() => _pendingRange = values);
                  },
                ),
              ),
            ),
            const SizedBox(height: 24),
            Row(
              children: [
                TextButton(
                  onPressed: _buildPendingFilters().hasActiveFilters
                      ? _clearPending
                      : null,
                  child: const Text('Clear'),
                ),
                const Spacer(),
                FilledButton(
                  onPressed: () => Navigator.of(context).pop(),
                  child: const Text('Apply'),
                ),
              ],
            ),
          ],
        );
      },
    );
  }

  Widget _sliderRow({
    required BuildContext context,
    required String label,
    required String description,
    required Widget slider,
  }) {
    final theme = Theme.of(context);
    return Row(
      crossAxisAlignment: CrossAxisAlignment.center,
      children: [
        Expanded(
          flex: 2,
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            mainAxisSize: MainAxisSize.min,
            children: [
              Text(
                label,
                style: theme.textTheme.titleMedium?.copyWith(
                  fontWeight: FontWeight.bold,
                ),
              ),
              const SizedBox(height: 2),
              Text(
                description,
                style: SettingsFormStyles.finePrintStyle(context),
              ),
            ],
          ),
        ),
        const SizedBox(width: 8),
        Expanded(
          flex: 3,
          child: SliderTheme(
            data: SliderTheme.of(context).copyWith(
              overlayShape: SliderComponentShape.noOverlay,
              rangeTrackShape: const RoundedRectRangeSliderTrackShape(),
            ),
            child: slider,
          ),
        ),
      ],
    );
  }

  String _formatMeters(double value) {
    if (value == value.roundToDouble()) return '${value.round()}';
    return value.toStringAsFixed(1);
  }

  String _formatTonnes(double value) {
    if (value == value.roundToDouble()) return '${value.round()}';
    return value.toStringAsFixed(1);
  }
}
