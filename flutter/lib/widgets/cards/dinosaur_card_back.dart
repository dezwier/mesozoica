import 'package:flutter/material.dart';
import 'package:url_launcher/url_launcher.dart';

import '../../models/dinosaur.dart';
import '../../theme/dino_card_theme.dart';
import '../../utils/display_text.dart';
import '../../utils/relative_time.dart';
import '../dino/dinosaur_wikipedia_view.dart';
import 'card_attribute_grid.dart';
import 'card_back_body.dart';
import 'card_back_corner_actions.dart';
import 'card_history_drawer.dart';
import 'cladogram_strip.dart';
import 'dinosaur_card_image.dart';
import 'card_back_backdrop.dart';
import 'geologic_timeline.dart';
import 'museum_card_frame.dart';

class DinosaurCardBack extends StatelessWidget {
  const DinosaurCardBack({
    super.key,
    required this.dinosaur,
    this.showArticleButton = true,
    this.titleFontSize = 28,
    this.subtitleFontSize = 12,
  });

  final DinosaurSummary dinosaur;
  final bool showArticleButton;
  final double titleFontSize;
  final double subtitleFontSize;

  static List<CardAttributeItem> _attributeItems(DinosaurSummary dinosaur) => [
    CardAttributeItem(
      'Period',
      dinosaur.displayPeriodName == '—' ? '—' : dinosaur.displayPeriodName,
    ),
    CardAttributeItem(
      'Diet',
      dinosaur.dietType == null || dinosaur.dietType!.trim().isEmpty
          ? '—'
          : toTitleCase(dinosaur.dietType!),
    ),
    CardAttributeItem('Mass', dinosaur.mass ?? '—'),
    CardAttributeItem('Length', dinosaur.length ?? '—'),
  ];

  void _openWikipedia() {
    final title = dinosaur.wikipediaTitle.trim();
    if (title.isEmpty) return;
    launchUrl(wikipediaArticleUri(title), mode: LaunchMode.externalApplication);
  }

  void _openHistory(BuildContext context) {
    CardHistoryDrawer.show(
      context,
      title: 'History',
      child: _DinosaurHistory(dinosaur: dinosaur),
    );
  }

  @override
  Widget build(BuildContext context) {
    final nodes = dinosaur.cladogramNodes();
    final period = dinosaur.displayPeriod;
    final attributeItems = _attributeItems(dinosaur);
    final attributes = CardBackSection(
      title: 'Attributes',
      expandChild: true,
      child: CardAttributeGrid(attributes: attributeItems, fill: true),
    );

    return MuseumCardFrame(
      image: DinosaurCardImage(imageUrl: dinosaur.mainImageUrl),
      title: dinosaur.name,
      subtitle: period == '—' ? null : period,
      titleFontSize: titleFontSize,
      subtitleFontSize: subtitleFontSize,
      timeline: GeologicTimeline(
        birth: dinosaur.birth,
        death: dinosaur.death,
        axis: GeologicTimelineAxis.horizontal,
        scale: 0.92,
        showYearLabels: true,
      ),
      fillBody: true,
      heroFraction: CardBackBackdrop.defaultHeroFraction,
      panels: nodes.isEmpty
          ? attributes
          : MuseumPanelRow(
              matchHeight: true,
              left: attributes,
              right: CardBackSection(
                title: 'Cladogram',
                expandChild: true,
                child: CladogramStrip(nodes: nodes, centered: false),
              ),
            ),
      wiki: showArticleButton && dinosaur.wikipediaTitle.trim().isNotEmpty
          ? _openWikipedia
          : null,
      wikiMark: const WikipediaMark(),
      wikiTooltip: 'Wikipedia',
      onHistory: () => _openHistory(context),
    );
  }
}

class _HistoryLine {
  const _HistoryLine(this.label, this.when, this.order, {this.detail});

  final String label;
  final DateTime when;
  final int order;
  final String? detail;
}

class _DinosaurHistory extends StatelessWidget {
  const _DinosaurHistory({required this.dinosaur});

  final DinosaurSummary dinosaur;

  List<_HistoryLine> get _lines {
    final lines = <_HistoryLine>[];
    final image = dinosaur.imageRunDate;
    if (image != null) {
      final version = dinosaur.version?.trim();
      lines.add(
        _HistoryLine(
          'Image made',
          image,
          0,
          detail: version != null && version.isNotEmpty ? version : 'Original',
        ),
      );
    }
    final wiki = dinosaur.articleDate;
    if (wiki != null) {
      lines.add(_HistoryLine('Wikipedia synced', wiki, 1));
    }
    final enriched = dinosaur.llmEnrichedAt;
    if (enriched != null) {
      lines.add(_HistoryLine('Enriched', enriched, 2));
    }
    final created = dinosaur.createdAt;
    if (created != null) {
      lines.add(_HistoryLine('Reconstructed', created, 3));
    }
    lines.sort((a, b) {
      final byTime = a.when.compareTo(b.when);
      if (byTime != 0) return byTime;
      return a.order.compareTo(b.order);
    });
    return lines;
  }

  @override
  Widget build(BuildContext context) {
    final cardTheme = DinoCardTheme.of(context);
    final lines = _lines;
    if (lines.isEmpty) {
      return Text(
        'No history yet',
        style: cardTheme
            .bodyStyle(fontSize: 14)
            .copyWith(color: cardTheme.cardTextMuted),
      );
    }
    final gold = cardTheme.cardAccent;
    return Stack(
      children: [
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
              _TimelineNode(line: lines[i], isLatest: i == lines.length - 1),
          ],
        ),
      ],
    );
  }
}

class _TimelineNode extends StatelessWidget {
  const _TimelineNode({required this.line, required this.isLatest});

  final _HistoryLine line;
  final bool isLatest;

  @override
  Widget build(BuildContext context) {
    final cardTheme = DinoCardTheme.of(context);
    final gold = cardTheme.cardAccent;
    final when = line.when.toLocal();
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
    final absolute =
        '${months[when.month - 1]} ${when.day}, ${when.year} · $clock';
    return Padding(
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
                  line.label,
                  style: cardTheme
                      .bodyStyle(fontSize: 15)
                      .copyWith(
                        fontWeight: FontWeight.w700,
                        color: cardTheme.cardTextPrimary,
                      ),
                ),
                if (line.detail != null) ...[
                  const SizedBox(height: 2),
                  Text(
                    line.detail!,
                    style: cardTheme
                        .bodyStyle(fontSize: 13)
                        .copyWith(color: gold, fontWeight: FontWeight.w600),
                  ),
                ],
                const SizedBox(height: 2),
                Text(absolute, style: cardTheme.bodyStyle(fontSize: 13)),
                Text(
                  formatRelativeWhen(line.when),
                  style: cardTheme
                      .bodyStyle(fontSize: 12)
                      .copyWith(color: cardTheme.cardTextMuted),
                ),
              ],
            ),
          ),
        ],
      ),
    );
  }
}
