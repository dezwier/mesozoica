import 'package:flutter/material.dart';

import '../../theme/dino_card_theme.dart';
import '../../utils/relative_time.dart';

/// One moment on a card history timeline. Events are shown oldest first.
class CardHistoryEvent {
  const CardHistoryEvent({
    required this.label,
    required this.when,
    this.order = 0,
    this.details = const [],
    this.onTap,
  });

  final String label;
  final DateTime? when;

  /// Tie-break when two events share [when]. Lower sorts earlier.
  final int order;
  final List<String> details;
  final VoidCallback? onTap;
}

/// Vertical gold timeline used by every card history drawer.
class CardHistoryTimeline extends StatelessWidget {
  const CardHistoryTimeline({
    super.key,
    required this.events,
    this.emptyLabel = 'No history yet',
  });

  final List<CardHistoryEvent> events;
  final String emptyLabel;

  List<CardHistoryEvent> get _sorted {
    final copy = [...events];
    copy.sort((a, b) {
      final aw = a.when;
      final bw = b.when;
      if (aw == null && bw == null) return a.order.compareTo(b.order);
      if (aw == null) return -1;
      if (bw == null) return 1;
      final byTime = aw.compareTo(bw);
      if (byTime != 0) return byTime;
      return a.order.compareTo(b.order);
    });
    return copy;
  }

  @override
  Widget build(BuildContext context) {
    final cardTheme = DinoCardTheme.of(context);
    final lines = _sorted;
    if (lines.isEmpty) {
      return Text(
        emptyLabel,
        style: cardTheme
            .bodyStyle(fontSize: 14)
            .copyWith(color: cardTheme.cardTextMuted),
      );
    }
    final gold = cardTheme.cardAccent;
    return Stack(
      children: [
        if (lines.length > 1)
          Positioned(
            left: 7,
            top: 16,
            bottom: 16,
            child: ColoredBox(
              color: gold.withValues(alpha: 0.35),
              child: const SizedBox(width: 2),
            ),
          ),
        Column(
          mainAxisSize: MainAxisSize.min,
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            for (var i = 0; i < lines.length; i++)
              _TimelineNode(event: lines[i], isLatest: i == lines.length - 1),
          ],
        ),
      ],
    );
  }
}

class _TimelineNode extends StatelessWidget {
  const _TimelineNode({required this.event, required this.isLatest});

  final CardHistoryEvent event;
  final bool isLatest;

  @override
  Widget build(BuildContext context) {
    final cardTheme = DinoCardTheme.of(context);
    final gold = cardTheme.cardAccent;
    final row = Padding(
      padding: EdgeInsets.only(bottom: isLatest ? 0 : 22),
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Container(
            width: 16,
            height: 16,
            margin: const EdgeInsets.only(top: 2),
            decoration: BoxDecoration(
              shape: BoxShape.circle,
              color: isLatest ? gold : cardTheme.cardBackground,
              border: Border.all(color: gold, width: isLatest ? 0 : 2),
              boxShadow: isLatest
                  ? [
                      BoxShadow(
                        color: gold.withValues(alpha: 0.45),
                        blurRadius: 8,
                      ),
                    ]
                  : null,
            ),
          ),
          const SizedBox(width: 14),
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(
                  event.label,
                  style: cardTheme
                      .bodyStyle(fontSize: 15)
                      .copyWith(
                        fontWeight: FontWeight.w700,
                        color: cardTheme.cardTextPrimary,
                      ),
                ),
                for (final detail in event.details)
                  if (detail.trim().isNotEmpty) ...[
                    const SizedBox(height: 2),
                    Text(
                      detail,
                      style: cardTheme
                          .bodyStyle(fontSize: 13)
                          .copyWith(color: gold, fontWeight: FontWeight.w600),
                    ),
                  ],
                if (event.when != null) ...[
                  const SizedBox(height: 2),
                  Text(
                    _absoluteWhen(event.when!),
                    style: cardTheme.bodyStyle(fontSize: 13),
                  ),
                  Text(
                    formatRelativeWhen(event.when!),
                    style: cardTheme
                        .bodyStyle(fontSize: 12)
                        .copyWith(color: cardTheme.cardTextMuted),
                  ),
                ],
              ],
            ),
          ),
        ],
      ),
    );
    final onTap = event.onTap;
    if (onTap == null) return row;
    return InkWell(
      onTap: onTap,
      borderRadius: BorderRadius.circular(8),
      child: row,
    );
  }
}

String _absoluteWhen(DateTime utc) {
  final when = utc.toLocal();
  const months = [
    'Jan',
    'Feb',
    'Mar',
    'Apr',
    'May',
    'Jun',
    'Jul',
    'Aug',
    'Sep',
    'Oct',
    'Nov',
    'Dec',
  ];
  final clock =
      '${when.hour.toString().padLeft(2, '0')}:${when.minute.toString().padLeft(2, '0')}';
  return '${months[when.month - 1]} ${when.day}, ${when.year} · $clock';
}
