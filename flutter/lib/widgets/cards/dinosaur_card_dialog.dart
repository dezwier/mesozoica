import 'package:flutter/material.dart';

import '../../models/dinosaur.dart';
import '../../services/dinosaur_service.dart';
import 'dinosaur_turnable_card.dart';
import 'entity_card_dialog.dart';

Future<void> showDinosaurCardDialog(
  BuildContext context, {
  int? dinosaurId,
  DinosaurSummary? dinosaur,
}) {
  assert(
    dinosaur != null || dinosaurId != null,
    'Provide dinosaur or dinosaurId',
  );
  final service = DinosaurService();
  return showEntityCardDialog<DinosaurSummary>(
    context,
    noun: 'dinosaur',
    load: (_) => dinosaur != null
        ? Future.value(dinosaur)
        : service.fetchDinosaurById(dinosaurId!),
    onDispose: service.dispose,
    builder: (dinosaur) => DinosaurTurnableCard(dinosaur: dinosaur),
  );
}
