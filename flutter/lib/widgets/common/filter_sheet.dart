import 'package:flutter/material.dart';
import 'package:lfd_settings/lfd_settings.dart';

import 'drawer_sheet_sizes.dart';

/// The catalog and map filter sheet: a list of [FilterField]s editing a
/// pending copy of the filters [F], with Clear and Apply below them.
///
/// Every close (Apply, a swipe down, a tap outside) applies the pending
/// filters, passed through `finalize`.
class FilterSheet<F> extends StatefulWidget {
  const FilterSheet._({
    required this.initial,
    required this.fields,
    required this.cleared,
    required this.isActive,
    required this.finalize,
    required this.onPendingChanged,
    required this.padding,
    required this.footer,
  });

  final F initial;
  final List<FilterField<F>> fields;
  final F Function(F pending) cleared;
  final bool Function(F filters) isActive;
  final F Function(F pending) finalize;
  final ValueChanged<F> onPendingChanged;
  final EdgeInsets padding;
  final List<Widget> footer;

  /// Opens the sheet on [initial] and calls [onApply] once it closed.
  ///
  /// [cleared] is what Clear makes of the pending filters, enabled while
  /// [isActive]; [finalize] turns pending filters into applied ones.
  static Future<void> show<F>(
    BuildContext context, {
    required F initial,
    required List<FilterField<F>> fields,
    required F Function(F pending) cleared,
    required bool Function(F filters) isActive,
    required ValueChanged<F> onApply,
    F Function(F pending)? finalize,
    EdgeInsets padding = const EdgeInsets.fromLTRB(16, 0, 16, 24),
    List<Widget> footer = const [],
  }) async {
    final finish = finalize ?? (F pending) => pending;
    var pending = initial;
    await showModalBottomSheet<void>(
      context: context,
      isScrollControlled: true,
      useSafeArea: true,
      showDragHandle: true,
      backgroundColor: Theme.of(context).colorScheme.surface,
      shape: const RoundedRectangleBorder(
        borderRadius: BorderRadius.vertical(top: Radius.circular(20)),
      ),
      builder: (_) => FilterSheet<F>._(
        initial: initial,
        fields: fields,
        cleared: cleared,
        isActive: isActive,
        finalize: finish,
        padding: padding,
        footer: footer,
        onPendingChanged: (filters) => pending = filters,
      ),
    );
    onApply(finish(pending));
  }

  @override
  State<FilterSheet<F>> createState() => FilterSheetState<F>();
}

class FilterSheetState<F> extends State<FilterSheet<F>> {
  late F _pending = widget.initial;
  late final Map<FilterSearch<F>, TextEditingController> _searchControllers = {
    for (final field in widget.fields.whereType<FilterSearch<F>>())
      field: TextEditingController(text: field.get(widget.initial)),
  };

  /// The filters as edited so far.
  F get pending => _pending;

  void update(F next) {
    setState(() => _pending = next);
    widget.onPendingChanged(next);
  }

  void _clear() {
    final next = widget.cleared(_pending);
    for (final MapEntry(key: field, value: controller)
        in _searchControllers.entries) {
      controller.text = field.get(next);
    }
    update(next);
  }

  @override
  void dispose() {
    for (final controller in _searchControllers.values) {
      controller.dispose();
    }
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    return DraggableScrollableSheet(
      expand: false,
      initialChildSize: DrawerSheetSizes.initialChildSize,
      minChildSize: DrawerSheetSizes.minChildSize,
      maxChildSize: DrawerSheetSizes.maxChildSize,
      builder: (context, scrollController) {
        return ListView(
          controller: scrollController,
          padding: widget.padding,
          children: [
            for (final field in widget.fields) ...[
              if (field.spaceBefore > 0) SizedBox(height: field.spaceBefore),
              field.build(context, this),
            ],
            const SizedBox(height: 24),
            Row(
              children: [
                TextButton(
                  onPressed: widget.isActive(widget.finalize(_pending))
                      ? _clear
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
            ...widget.footer,
          ],
        );
      },
    );
  }
}

/// One control of a [FilterSheet], [spaceBefore] below the one above it.
abstract class FilterField<F> {
  const FilterField({this.spaceBefore = 20});

  final double spaceBefore;

  Widget build(BuildContext context, FilterSheetState<F> sheet);
}

/// Any widget, built from the sheet (headers, dividers, one-off sections).
class FilterCustom<F> extends FilterField<F> {
  const FilterCustom(this.builder, {super.spaceBefore = 0});

  final Widget Function(BuildContext context, FilterSheetState<F> sheet)
  builder;

  @override
  Widget build(BuildContext context, FilterSheetState<F> sheet) =>
      builder(context, sheet);
}

/// Rounded search box; [set] gets the trimmed text.
class FilterSearch<F> extends FilterField<F> {
  const FilterSearch({
    required this.hintText,
    required this.get,
    required this.set,
    super.spaceBefore = 0,
  });

  final String hintText;
  final String Function(F filters) get;
  final F Function(F filters, String query) set;

  @override
  Widget build(BuildContext context, FilterSheetState<F> sheet) {
    final controller = sheet._searchControllers[this]!;
    return FilterSearchField(
      controller: controller,
      hintText: hintText,
      onChanged: (value) => sheet.update(set(sheet.pending, value.trim())),
      onClear: () {
        controller.clear();
        sheet.update(set(sheet.pending, ''));
      },
    );
  }
}

/// A settings row with a popup of [options], one of which is picked.
class FilterChoice<F, V> extends FilterField<F> {
  const FilterChoice({
    required this.label,
    required this.description,
    required this.options,
    required this.labelFor,
    required this.get,
    required this.set,
    this.enabled,
    this.onDisabledSelected,
    super.spaceBefore,
  });

  final String label;
  final String description;
  final List<V> options;
  final String Function(V value) labelFor;
  final V Function(F filters) get;
  final F Function(F filters, V value) set;

  /// Options shown greyed out; picking one calls [onDisabledSelected].
  final bool Function(V value)? enabled;
  final void Function(BuildContext context)? onDisabledSelected;

  @override
  Widget build(BuildContext context, FilterSheetState<F> sheet) {
    final style = Theme.of(context).textTheme.bodyMedium;
    return SettingsFormStyles.settingsRow(
      context: context,
      label: label,
      description: description,
      controlWidth: 168,
      control: SettingsFormStyles.densePopupField<V>(
        context: context,
        outlineBorder: SettingsFormStyles.outlineBorder(context),
        selectedChild: Text(
          labelFor(get(sheet.pending)),
          style: style,
          overflow: TextOverflow.ellipsis,
        ),
        entries: [
          for (final option in options)
            DensePopupEntry(
              value: option,
              enabled: enabled?.call(option) ?? true,
              child: Text(labelFor(option), style: style),
            ),
        ],
        onSelected: (value) {
          if (value == null) return;
          if (!(enabled?.call(value) ?? true)) {
            onDisabledSelected?.call(context);
            return;
          }
          sheet.update(set(sheet.pending, value));
        },
      ),
    );
  }
}

/// A two-choice popup: [offLabel] (false) or [onLabel] (true).
class FilterToggle<F> extends FilterChoice<F, bool> {
  FilterToggle({
    required super.label,
    required super.description,
    required String offLabel,
    required String onLabel,
    required super.get,
    required super.set,
    super.spaceBefore,
  }) : super(
         options: const [false, true],
         labelFor: (value) => value ? onLabel : offLabel,
       );
}

/// A settings row with a multi-select popup of [options].
///
/// With [emptyMeansAll] an empty selection stands for every option, and
/// selecting all of them stores the empty set.
class FilterMultiSelect<F> extends FilterField<F> {
  const FilterMultiSelect({
    required this.label,
    required this.description,
    required this.options,
    required this.labelFor,
    required this.get,
    required this.set,
    this.emptyMeansAll = false,
    super.spaceBefore,
  });

  final String label;
  final String description;
  final List<String> options;
  final String Function(String value) labelFor;
  final Set<String> Function(F filters) get;
  final F Function(F filters, Set<String> selected) set;
  final bool emptyMeansAll;

  Set<String> _selected(F filters) {
    final selected = get(filters);
    return emptyMeansAll && selected.isEmpty ? {...options} : {...selected};
  }

  void _store(FilterSheetState<F> sheet, Set<String> next) {
    final all = emptyMeansAll && next.length == options.length;
    sheet.update(
      set(sheet.pending, all && next.containsAll(options) ? {} : next),
    );
  }

  @override
  Widget build(BuildContext context, FilterSheetState<F> sheet) {
    final selected = _selected(sheet.pending);
    return SettingsFormStyles.settingsRow(
      context: context,
      label: label,
      description: description,
      controlWidth: 168,
      control: SettingsFormStyles.multiSelectDensePopup(
        context: context,
        outlineBorder: SettingsFormStyles.outlineBorder(context),
        selectedChild: Text(
          SettingsFormStyles.multiSelectSummary(
            selectedCount: selected.length,
            totalCount: options.length,
          ),
          style: Theme.of(context).textTheme.bodyMedium,
          overflow: TextOverflow.ellipsis,
        ),
        entries: [
          for (final value in options)
            MultiSelectPopupEntry(
              value: value,
              label: labelFor(value),
              selected: selected.contains(value),
            ),
        ],
        onToggle: (value, on) {
          final next = _selected(sheet.pending);
          on ? next.add(value) : next.remove(value);
          _store(sheet, next);
        },
        onSelectOnly: (value) => _store(sheet, {value}),
      ),
    );
  }
}

/// A range slider; [reversed] runs it right to left (older ages left).
///
/// [inline] puts the label beside the slider, else above it with
/// [boundLabels] (left, right) under it.
class FilterRange<F> extends FilterField<F> {
  const FilterRange({
    required this.label,
    required this.description,
    required this.min,
    required this.max,
    required this.get,
    required this.set,
    this.reversed = false,
    this.inline = true,
    this.boundLabels,
    super.spaceBefore,
  });

  final String label;
  final String Function(RangeValues values) description;
  final double min;
  final double max;
  final RangeValues Function(F filters) get;
  final F Function(F filters, RangeValues values) set;
  final bool reversed;
  final bool inline;
  final (String, String)? boundLabels;

  @override
  Widget build(BuildContext context, FilterSheetState<F> sheet) {
    final theme = Theme.of(context);
    final values = get(sheet.pending);
    Widget slider = RangeSlider(
      values: values,
      min: min,
      max: max,
      divisions: (max - min).round(),
      onChanged: (next) => sheet.update(set(sheet.pending, next)),
    );
    if (reversed) {
      slider = Transform(
        alignment: Alignment.center,
        transform: Matrix4.identity()..scaleByDouble(-1.0, 1.0, 1.0, 1.0),
        child: slider,
      );
    }
    final titleStyle = theme.textTheme.titleMedium?.copyWith(
      fontWeight: FontWeight.bold,
    );
    final finePrint = SettingsFormStyles.finePrintStyle(context);

    if (!inline) {
      final bounds = boundLabels;
      final boundStyle = theme.textTheme.labelSmall?.copyWith(
        color: theme.colorScheme.onSurfaceVariant,
      );
      return Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          Text(label, style: titleStyle),
          const SizedBox(height: 2),
          Text(description(values), style: finePrint),
          slider,
          if (bounds != null)
            Row(
              mainAxisAlignment: MainAxisAlignment.spaceBetween,
              children: [
                Text(bounds.$1, style: boundStyle),
                Text(bounds.$2, style: boundStyle),
              ],
            ),
        ],
      );
    }

    return Row(
      crossAxisAlignment: CrossAxisAlignment.center,
      children: [
        Expanded(
          flex: 2,
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            mainAxisSize: MainAxisSize.min,
            children: [
              Text(label, style: titleStyle),
              const SizedBox(height: 2),
              Text(description(values), style: finePrint),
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
}

/// "Filter" title with a close button, and the catalog size under it when known.
class FilterSheetHeader extends StatelessWidget {
  const FilterSheetHeader({
    super.key,
    this.catalogTotal,
    this.catalogNoun = '',
  });

  final int? catalogTotal;

  /// Plural noun after the total, e.g. "fossils".
  final String catalogNoun;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        Row(
          children: [
            Expanded(
              child: Text(
                'Filter',
                style: theme.textTheme.titleLarge?.copyWith(
                  fontWeight: FontWeight.w700,
                ),
              ),
            ),
            IconButton(
              tooltip: 'Close',
              onPressed: () => Navigator.of(context).pop(),
              icon: const Icon(Icons.close),
            ),
          ],
        ),
        if (catalogTotal != null)
          Padding(
            padding: const EdgeInsets.only(bottom: 8),
            child: Text(
              '$catalogTotal $catalogNoun in catalog',
              style: theme.textTheme.bodySmall?.copyWith(
                color: theme.colorScheme.onSurfaceVariant,
              ),
            ),
          ),
      ],
    );
  }
}

/// Rounded search box with a clear button while it has text.
class FilterSearchField extends StatelessWidget {
  const FilterSearchField({
    super.key,
    required this.controller,
    required this.hintText,
    required this.onChanged,
    required this.onClear,
  });

  final TextEditingController controller;
  final String hintText;
  final ValueChanged<String> onChanged;
  final VoidCallback onClear;

  @override
  Widget build(BuildContext context) {
    final colorScheme = Theme.of(context).colorScheme;
    final iconColor = colorScheme.onSurface.withValues(alpha: 0.6);
    return Container(
      decoration: BoxDecoration(
        color: colorScheme.surfaceContainerLow,
        borderRadius: BorderRadius.circular(12),
      ),
      child: TextField(
        controller: controller,
        textCapitalization: TextCapitalization.sentences,
        onTapOutside: (_) => FocusManager.instance.primaryFocus?.unfocus(),
        onChanged: onChanged,
        decoration: InputDecoration(
          hintText: hintText,
          prefixIcon: Icon(Icons.search, color: iconColor),
          suffixIcon: controller.text.isNotEmpty
              ? IconButton(
                  icon: Icon(Icons.clear, color: iconColor),
                  onPressed: onClear,
                )
              : null,
          border: InputBorder.none,
          contentPadding: const EdgeInsets.symmetric(
            horizontal: 16,
            vertical: 12,
          ),
        ),
      ),
    );
  }
}
