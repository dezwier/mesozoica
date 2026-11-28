import 'package:flutter/material.dart';

import '../../theme/dino_card_theme.dart';
import '../../theme/map_chrome_theme.dart';

/// Full-size pulsing stand-in. Size comes from the parent — never a spinner.
class PulsePlaceholder extends StatefulWidget {
  const PulsePlaceholder({super.key, this.borderRadius});

  const PulsePlaceholder.image({super.key, this.borderRadius});

  final BorderRadius? borderRadius;

  /// Card-shaped pulse matching [CatalogAlbumTile] cells.
  factory PulsePlaceholder.catalogCard({Key? key}) {
    return PulsePlaceholder(
      key: key,
      borderRadius: BorderRadius.circular(DinoCardTheme.borderRadius * 0.55),
    );
  }

  @override
  State<PulsePlaceholder> createState() => _PulsePlaceholderState();
}

class _PulsePlaceholderState extends State<PulsePlaceholder>
    with SingleTickerProviderStateMixin {
  late final AnimationController _controller = AnimationController(
    vsync: this,
    duration: const Duration(milliseconds: 1100),
  )..repeat(reverse: true);

  @override
  void dispose() {
    _controller.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final isDark = Theme.of(context).brightness == Brightness.dark;
    final base = isDark ? MapChromeTheme.leather : MapChromeTheme.parchment;
    final highlight = isDark
        ? MapChromeTheme.leatherHighlight
        : MapChromeTheme.parchmentEdge;
    return AnimatedBuilder(
      animation: _controller,
      builder: (context, _) {
        return DecoratedBox(
          decoration: BoxDecoration(
            color: Color.lerp(base, highlight, _controller.value),
            borderRadius:
                widget.borderRadius ?? BorderRadius.circular(12),
          ),
        );
      },
    );
  }
}
