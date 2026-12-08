import 'package:flutter/material.dart';

import '../../models/tool.dart';
import '../../services/tool_service.dart';
import 'entity_card_dialog.dart';
import 'tool_turnable_card.dart';

Future<void> showToolCardDialog(
  BuildContext context, {
  int? toolId,
  ToolSummary? tool,
}) {
  assert(tool != null || toolId != null, 'Provide tool or toolId');
  final service = ToolService();
  return showEntityCardDialog<ToolSummary>(
    context,
    noun: 'tool',
    load: (_) =>
        tool != null ? Future.value(tool) : service.fetchToolById(toolId!),
    onDispose: service.dispose,
    builder: (tool) => ToolTurnableCard(tool: tool),
  );
}
