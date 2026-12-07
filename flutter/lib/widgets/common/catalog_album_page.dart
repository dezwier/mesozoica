import 'package:flutter/material.dart';
import 'package:lfd_ui/lfd_ui.dart';

import '../../shell/shell_overlay_panel.dart';
import '../../theme/dino_card_theme.dart';
import '../../theme/map_chrome_theme.dart';

/// Full-screen catalog album shell (profile-style overlays, not a drawer).
///
/// Close lives in [ShellOverlayPanel] bottom chrome — do not add a header X.
class CatalogAlbumPage extends StatelessWidget {
  const CatalogAlbumPage({
    super.key,
    required this.scrollController,
    required this.body,
    this.title = 'Catalog',
    this.leading,
  });

  final ScrollController scrollController;
  final Widget body;
  final String title;
  final Widget? leading;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        Padding(
          padding: const EdgeInsets.fromLTRB(16, 12, 16, 8),
          child: Row(
            children: [
              ?leading,
              Expanded(
                child: Text(
                  title,
                  style: theme.textTheme.titleLarge?.copyWith(
                    fontFamily: MapChromeTheme.serifFont,
                    fontWeight: FontWeight.w700,
                  ),
                ),
              ),
            ],
          ),
        ),
        Divider(
          height: 1,
          thickness: 1,
          color: theme.colorScheme.outlineVariant.withValues(alpha: 0.45),
        ),
        Expanded(child: body),
      ],
    );
  }
}

/// Paginated 3-column catalog grid used inside [CatalogAlbumPage].
class CatalogAlbumGrid extends StatelessWidget {
  const CatalogAlbumGrid({
    super.key,
    required this.scrollController,
    required this.itemCount,
    required this.itemBuilder,
    required this.hasMore,
    required this.isLoading,
    required this.onLoadMore,
    this.errorMessage,
    this.onRetry,
    this.emptyMessage = 'No cards in the catalog yet.',
  });

  final ScrollController scrollController;
  final int itemCount;
  final IndexedWidgetBuilder itemBuilder;
  final bool hasMore;
  final bool isLoading;
  final VoidCallback onLoadMore;
  final String? errorMessage;
  final VoidCallback? onRetry;
  final String emptyMessage;

  static const int crossAxisCount = 3;
  static const double spacing = 10;

  @override
  Widget build(BuildContext context) {
    if (errorMessage != null && itemCount == 0) {
      return ListView(
        controller: scrollController,
        padding: const EdgeInsets.all(24),
        children: [
          Text(errorMessage!, textAlign: TextAlign.center),
          if (onRetry != null) ...[
            const SizedBox(height: 12),
            Center(
              child: FilledButton(
                onPressed: onRetry,
                child: const Text('Retry'),
              ),
            ),
          ],
        ],
      );
    }

    if (!isLoading && itemCount == 0) {
      return ListView(
        controller: scrollController,
        padding: const EdgeInsets.all(24),
        children: [Text(emptyMessage, textAlign: TextAlign.center)],
      );
    }

    // Initial load: fill ~4 rows. Pagination: one extra row of card-sized pulses.
    final placeholderCount = isLoading
        ? (itemCount == 0 ? crossAxisCount * 4 : crossAxisCount)
        : 0;
    final totalCount = itemCount + placeholderCount;

    return NotificationListener<ScrollNotification>(
      onNotification: (notification) {
        if (notification.metrics.extentAfter < 400 && hasMore && !isLoading) {
          onLoadMore();
        }
        return false;
      },
      child: CustomScrollView(
        controller: scrollController,
        slivers: [
          SliverPadding(
            // Extra bottom inset so the last row can scroll clear of the
            // floating actions; the scroll surface itself has no bar.
            padding: EdgeInsets.fromLTRB(
              12,
              12,
              12,
              24 + ShellOverlayPanel.bottomChromeHeight(context),
            ),
            sliver: SliverGrid(
              gridDelegate: const SliverGridDelegateWithFixedCrossAxisCount(
                crossAxisCount: crossAxisCount,
                mainAxisSpacing: spacing,
                crossAxisSpacing: spacing,
                childAspectRatio: DinoCardTheme.cardAspectRatio,
              ),
              delegate: SliverChildBuilderDelegate(
                (context, index) {
                  if (index >= itemCount) {
                    return PulsePlaceholder(
                      borderRadius: BorderRadius.circular(
                        DinoCardTheme.borderRadius * 0.55,
                      ),
                    );
                  }
                  return itemBuilder(context, index);
                },
                childCount: totalCount,
              ),
            ),
          ),
        ],
      ),
    );
  }
}
