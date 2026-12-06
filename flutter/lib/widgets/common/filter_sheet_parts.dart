import 'package:flutter/material.dart';
import 'package:lfd_settings/lfd_settings.dart';

/// Shared pieces of the catalog and map filter sheets.

/// "Filter" title with a close button, and the catalog size under it when known.
class FilterSheetHeader extends StatelessWidget {
  const FilterSheetHeader({super.key, this.catalogTotal, this.catalogNoun = ''});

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

/// A settings row with a multi-select popup of [options].
Widget filterMultiSelectRow({
  required BuildContext context,
  required InputBorder outlineBorder,
  required String label,
  required String description,
  required List<String> options,
  required String Function(String value) labelFor,
  required Set<String> selected,
  required void Function(String value, bool selected) onToggle,
  required void Function(String value) onSelectOnly,
}) {
  return SettingsFormStyles.settingsRow(
    context: context,
    label: label,
    description: description,
    controlWidth: 168,
    control: SettingsFormStyles.multiSelectDensePopup(
      context: context,
      outlineBorder: outlineBorder,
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
      onToggle: onToggle,
      onSelectOnly: onSelectOnly,
    ),
  );
}

/// A settings row with a two-choice popup: [offLabel] (false) or [onLabel] (true).
Widget filterBoolRow({
  required BuildContext context,
  required InputBorder outlineBorder,
  required String label,
  required String description,
  required bool value,
  required String offLabel,
  required String onLabel,
  required ValueChanged<bool> onChanged,
}) {
  final style = Theme.of(context).textTheme.bodyMedium;
  return SettingsFormStyles.settingsRow(
    context: context,
    label: label,
    description: description,
    controlWidth: 168,
    control: SettingsFormStyles.densePopupField<bool>(
      context: context,
      outlineBorder: outlineBorder,
      selectedChild: Text(
        value ? onLabel : offLabel,
        style: style,
        overflow: TextOverflow.ellipsis,
      ),
      entries: [
        DensePopupEntry(value: false, child: Text(offLabel, style: style)),
        DensePopupEntry(value: true, child: Text(onLabel, style: style)),
      ],
      onSelected: (selected) {
        if (selected != null) onChanged(selected);
      },
    ),
  );
}
