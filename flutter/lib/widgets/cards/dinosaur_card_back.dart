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
  const _HistoryLine(this.label, this.when, {this.detail});

  final String label;
  final DateTime when;
  final String? detail;
}

class _DinosaurHistory extends StatelessWidget {
  const _DinosaurHistory({required this.dinosaur});

  final DinosaurSummary dinosaur;

  List<_HistoryLine> get _lines {
    final lines = <_HistoryLine>[];
    final created = dinosaur.createdAt;
    if (created != null) {
      lines.add(_HistoryLine('Reconstructed', created));
    }
    final image = dinosaur.imageRunDate;
    if (image != null) {
      final version = dinosaur.version?.trim();
      lines.add(
        _HistoryLine(
          'Image',
          image,
          detail: version != null && version.isNotEmpty ? version : 'Original',
        ),
      );
    }
    final wiki = dinosaur.articleDate;
    if (wiki != null) {
      lines.add(_HistoryLine('Wikipedia synced', wiki));
    }
    final enriched = dinosaur.llmEnrichedAt;
    if (enriched != null) {
      lines.add(_HistoryLine('Enriched', enriched));
    }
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
    final body = cardTheme.bodyStyle(fontSize: 14);
    return Column(
      mainAxisSize: MainAxisSize.min,
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        for (var i = 0; i < lines.length; i++) ...[
          if (i > 0) const SizedBox(height: 10),
          Text.rich(
            TextSpan(
              style: body,
              children: [
                TextSpan(
                  text: lines[i].label,
                  style: body.copyWith(fontWeight: FontWeight.w700),
                ),
                if (lines[i].detail != null) ...[
                  const TextSpan(text: ' · '),
                  TextSpan(text: lines[i].detail),
                ],
                const TextSpan(text: ' · '),
                TextSpan(text: formatRelativeWhen(lines[i].when)),
              ],
            ),
          ),
        ],
      ],
    );
  }
}
