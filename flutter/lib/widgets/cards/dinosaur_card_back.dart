import 'package:flutter/material.dart';
import 'package:url_launcher/url_launcher.dart';

import '../../models/dinosaur.dart';
import '../../utils/display_text.dart';
import '../dino/dinosaur_wikipedia_view.dart';
import 'card_attribute_grid.dart';
import 'card_back_body.dart';
import 'card_back_corner_actions.dart';
import 'card_history_drawer.dart';
import 'card_history_timeline.dart';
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
      child: CardHistoryTimeline(events: _dinosaurHistoryEvents(dinosaur)),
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

List<CardHistoryEvent> _dinosaurHistoryEvents(DinosaurSummary dinosaur) {
  final lines = <CardHistoryEvent>[];
  final image = dinosaur.imageRunDate;
  if (image != null) {
    final version = dinosaur.version?.trim();
    lines.add(
      CardHistoryEvent(
        label: 'Image made',
        when: image,
        details: [version != null && version.isNotEmpty ? version : 'Original'],
      ),
    );
  }
  final wiki = dinosaur.articleDate;
  if (wiki != null) {
    lines.add(
      CardHistoryEvent(label: 'Wikipedia synced', when: wiki, order: 1),
    );
  }
  final enriched = dinosaur.llmEnrichedAt;
  if (enriched != null) {
    lines.add(CardHistoryEvent(label: 'Enriched', when: enriched, order: 2));
  }
  final created = dinosaur.createdAt;
  if (created != null) {
    lines.add(
      CardHistoryEvent(label: 'Reconstructed', when: created, order: 3),
    );
  }
  return lines;
}
