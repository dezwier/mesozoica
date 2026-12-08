import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import '../../controllers/auth_controller.dart';
import '../../models/fossil.dart';
import 'card_discard_helper.dart';
import 'catalog_turnable_card.dart';
import 'fossil_card_back.dart';
import 'fossil_card_front.dart';
import 'fossil_status_helper.dart';

class FossilTurnableCard extends CatalogTurnableCard {
  const FossilTurnableCard({
    super.key,
    required this.fossil,
    super.turnable,
    super.enableDragFlip,
    super.enableLongPressActions,
    super.autoFlipOnce,
    super.autoFlipHoldOnBack,
    super.outerPadding,
    super.fixedFaceHeight,
    super.titleFontSize,
    super.subtitleFontSize,
    super.overlayHeightFactor = 0.38,
    this.onFossilUpdated,
  });

  final FossilSummary fossil;
  final ValueChanged<FossilSummary>? onFossilUpdated;

  @override
  State<FossilTurnableCard> createState() => _FossilTurnableCardState();
}

class _FossilTurnableCardState extends State<FossilTurnableCard> {
  late FossilSummary _fossil;

  @override
  void initState() {
    super.initState();
    _fossil = widget.fossil;
  }

  @override
  void didUpdateWidget(covariant FossilTurnableCard oldWidget) {
    super.didUpdateWidget(oldWidget);
    if (oldWidget.fossil.id != widget.fossil.id ||
        oldWidget.fossil.status != widget.fossil.status) {
      _fossil = widget.fossil;
    }
  }

  Future<void> _onStatusSelected(String status) async {
    final updated = await applyFossilStatusSelection(
      context,
      _fossil,
      newStatus: status,
    );
    if (updated == null || !mounted) return;
    setState(() => _fossil = updated);
    widget.onFossilUpdated?.call(updated);
  }

  @override
  Widget build(BuildContext context) {
    final hasStatus = (_fossil.status?.trim().isNotEmpty ?? false);
    final showAdminUi = context.watch<AuthController>().showAdminUi;
    final canEditStatus = hasStatus && showAdminUi && _fossil.isField;

    return widget.buildShell(
      context,
      resetIdentity: _fossil.id,
      onThrowAway: () => discardFossilFromInventory(context, _fossil),
      front: FossilCardFront(
        fossil: _fossil,
        titleFontSize: widget.titleFontSize,
        subtitleFontSize: widget.subtitleFontSize,
        overlayHeightFactor: widget.overlayHeightFactor,
        onStatusSelected: canEditStatus ? _onStatusSelected : null,
      ),
      back: FossilCardBack(
        fossil: _fossil,
        titleFontSize: widget.titleFontSize,
        subtitleFontSize: widget.subtitleFontSize,
      ),
    );
  }
}
