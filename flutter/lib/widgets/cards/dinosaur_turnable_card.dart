import 'package:flutter/material.dart';

import '../../models/dinosaur.dart';
import 'card_discard_helper.dart';
import 'catalog_turnable_card.dart';
import 'dinosaur_card_back.dart';
import 'dinosaur_card_front.dart';

class DinosaurTurnableCard extends CatalogTurnableCard {
  const DinosaurTurnableCard({
    super.key,
    required this.dinosaur,
    this.showFrontFacts = true,
    this.showFrontBadges = true,
    this.showArticleButton,
    super.turnable,
    super.enableDragFlip,
    super.enableLongPressActions,
    super.outerPadding,
    super.fixedFaceHeight,
    super.titleFontSize,
    super.subtitleFontSize,
    super.overlayHeightFactor,
    this.onDinosaurUpdated,
  });

  final DinosaurSummary dinosaur;
  final bool showFrontFacts;
  final bool showFrontBadges;
  final bool? showArticleButton;
  final ValueChanged<DinosaurSummary>? onDinosaurUpdated;

  @override
  State<DinosaurTurnableCard> createState() => _DinosaurTurnableCardState();
}

class _DinosaurTurnableCardState extends State<DinosaurTurnableCard> {
  late DinosaurSummary _dinosaur;

  @override
  void initState() {
    super.initState();
    _dinosaur = widget.dinosaur;
  }

  @override
  void didUpdateWidget(covariant DinosaurTurnableCard oldWidget) {
    super.didUpdateWidget(oldWidget);
    if (oldWidget.dinosaur.id != widget.dinosaur.id ||
        oldWidget.dinosaur.status != widget.dinosaur.status) {
      _dinosaur = widget.dinosaur;
    }
  }

  @override
  Widget build(BuildContext context) {
    final status = _dinosaur.status?.trim();
    final showInventoryStatus =
        _dinosaur.isInventoryOccurrence &&
        status != null &&
        status.isNotEmpty &&
        !_dinosaur.isHidden;

    return widget.buildShell(
      context,
      resetIdentity: _dinosaur.id,
      onThrowAway: () => discardDinosaurFromInventory(context, _dinosaur),
      front: DinosaurCardFront(
        dinosaur: _dinosaur,
        showFacts: widget.showFrontFacts,
        showBadges: widget.showFrontBadges,
        titleFontSize: widget.titleFontSize,
        subtitleFontSize: widget.subtitleFontSize,
        overlayHeightFactor: widget.overlayHeightFactor,
        showStatus: showInventoryStatus,
      ),
      back: DinosaurCardBack(
        dinosaur: _dinosaur,
        showArticleButton: widget.showArticleButton ?? widget.showFrontFacts,
        titleFontSize: widget.titleFontSize,
        subtitleFontSize: widget.subtitleFontSize,
      ),
    );
  }
}
