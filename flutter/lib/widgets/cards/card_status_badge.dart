import 'package:flutter/material.dart';

import '../../utils/display_text.dart';
import 'museum_card_frame.dart';

/// A status an admin can pick from a [CardStatusBadge] menu.
class CardStatusOption {
  const CardStatusOption({required this.apiStatus, required this.label});

  final String apiStatus;
  final String label;
}

/// Field-fossil status options shown in the badge dropdown.
const List<CardStatusOption> kFossilStatusOptions = [
  CardStatusOption(apiStatus: 'hidden', label: 'Hidden'),
  CardStatusOption(apiStatus: 'in_situ', label: 'In situ'),
  CardStatusOption(apiStatus: 'located', label: 'Located'),
  CardStatusOption(apiStatus: 'excavated', label: 'Excavated'),
  CardStatusOption(apiStatus: 'transport', label: 'Transport'),
  CardStatusOption(apiStatus: 'storage', label: 'Storage'),
  CardStatusOption(apiStatus: 'analysed', label: 'Analysed'),
];

/// Field-site status options shown in the badge dropdown.
const List<CardStatusOption> kSiteStatusOptions = [
  CardStatusOption(apiStatus: 'hidden', label: 'Hidden'),
  CardStatusOption(apiStatus: 'discovered', label: 'Discover'),
  CardStatusOption(apiStatus: 'documented', label: 'Document'),
  CardStatusOption(apiStatus: 'protected', label: 'Protect'),
  CardStatusOption(apiStatus: 'excavation', label: 'Excavate'),
  CardStatusOption(apiStatus: 'exhausted', label: 'Exhaust'),
];

/// Subtle status chip in the top-right corner of a card front; with
/// [onStatusSelected] it opens a menu of [options] (admin status change).
class CardStatusBadge extends StatelessWidget {
  const CardStatusBadge({
    super.key,
    required this.status,
    this.options = const [],
    this.tooltip,
    this.underscoresAsSpaces = false,
    this.onStatusSelected,
  });

  final String status;
  final List<CardStatusOption> options;
  final String? tooltip;

  /// Shows `in_situ` as "In situ".
  final bool underscoresAsSpaces;
  final ValueChanged<String>? onStatusSelected;

  @override
  Widget build(BuildContext context) {
    final trimmed = status.trim();
    final label = capitalizeLeadingLetter(
      underscoresAsSpaces ? trimmed.replaceAll('_', ' ') : trimmed,
    );
    if (label.isEmpty) return const SizedBox.shrink();

    final chip = MuseumSectionTab(
      label: label,
      edge: MuseumSectionTabEdge.right,
      fontSize: 9,
      soft: true,
    );

    if (onStatusSelected == null) return chip;

    final current = trimmed.toLowerCase();
    return PopupMenuButton<String>(
      tooltip: tooltip,
      padding: EdgeInsets.zero,
      offset: const Offset(0, 28),
      onSelected: onStatusSelected,
      itemBuilder: (context) => [
        for (final option in options)
          PopupMenuItem<String>(
            value: option.apiStatus,
            child: Row(
              children: [
                SizedBox(
                  width: 20,
                  child: current == option.apiStatus
                      ? Icon(
                          Icons.check,
                          size: 16,
                          color: Theme.of(context).colorScheme.primary,
                        )
                      : null,
                ),
                const SizedBox(width: 4),
                Text(option.label),
              ],
            ),
          ),
      ],
      child: chip,
    );
  }
}
