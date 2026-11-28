import 'package:flutter/material.dart';

import '../../shell/overlay_bottom_chrome.dart';
import '../../shell/shell_overlay_panel.dart';
import '../../theme/map_chrome_theme.dart';
import '../../widgets/common/overlay_chrome_button.dart';
import '../../widgets/tree/phylo_tree_panel.dart';

/// Full-screen cladogram tree (profile-style shell overlay).
class DinosaurTreeScreen extends StatefulWidget {
  const DinosaurTreeScreen({super.key, this.isActive = true});

  final bool isActive;

  @override
  State<DinosaurTreeScreen> createState() => _DinosaurTreeScreenState();
}

class _DinosaurTreeScreenState extends State<DinosaurTreeScreen> {
  final _panelKey = GlobalKey<PhyloTreePanelState>();

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final onClose = ShellOverlayScope.maybeOf(context)?.onClose;

    return Stack(
      fit: StackFit.expand,
      children: [
        Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            Padding(
              padding: const EdgeInsets.fromLTRB(16, 12, 16, 8),
              child: Text(
                'Cladogram Tree',
                style: theme.textTheme.titleLarge?.copyWith(
                  fontFamily: MapChromeTheme.serifFont,
                  fontWeight: FontWeight.w700,
                ),
              ),
            ),
            Divider(
              height: 1,
              thickness: 1,
              color: theme.colorScheme.outlineVariant.withValues(alpha: 0.45),
            ),
            Expanded(child: PhyloTreePanel(key: _panelKey)),
          ],
        ),
        OverlayBottomChrome(
          showFade: false,
          child: Row(
            mainAxisSize: MainAxisSize.min,
            children: [
              OverlayChromeButton(
                heroTag: 'tree_reset_fab',
                tooltip: 'Reset view',
                icon: Icons.center_focus_strong,
                label: 'Reset',
                onPressed: () => _panelKey.currentState?.resetView(),
              ),
              if (onClose != null) ...[
                const SizedBox(width: 6),
                OverlayChromeButton(
                  onPressed: onClose,
                  icon: Icons.close_rounded,
                  label: 'Close',
                ),
              ],
            ],
          ),
        ),
      ],
    );
  }
}
