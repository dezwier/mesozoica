import 'package:flutter/material.dart';

import '../../theme/dino_card_theme.dart';
import '../../theme/map_chrome_theme.dart';
import 'drawer_sheet_sizes.dart';
import 'draggable_sheet_wrapper.dart';
import 'pulse_placeholder.dart';

/// Shared Catalog bottom drawer shell: title + scrollable body.
class CatalogAlbumDrawer extends StatelessWidget {
  const CatalogAlbumDrawer({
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

  /// Shared with filter / tree drawers via [DrawerSheetSizes].
  static const double initialChildSize = DrawerSheetSizes.initialChildSize;

  static Future<void> show(
    BuildContext context, {
    required Widget Function(ScrollController scrollController) builder,
  }) {
    return showModalBottomSheet<void>(
      context: context,
      isScrollControlled: true,
      useSafeArea: true,
      // Custom header already has a close control; Material drag handle
      // stacks extra whitespace above the title.
      showDragHandle: false,
      backgroundColor: Theme.of(context).colorScheme.surface,
      shape: const RoundedRectangleBorder(
        borderRadius: BorderRadius.vertical(top: Radius.circular(20)),
      ),
      builder: (_) => DraggableSheetWrapper(
        initialChildSize: DrawerSheetSizes.initialChildSize,
        minChildSize: DrawerSheetSizes.minChildSize,
        maxChildSize: DrawerSheetSizes.maxChildSize,
        childBuilder: builder,
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final isDark = theme.brightness == Brightness.dark;
    final headerColor = isDark
        ? MapChromeTheme.cream
        : MapChromeTheme.brownText;
    final dividerColor = isDark
        ? MapChromeTheme.leather.withValues(alpha: 0.85)
        : MapChromeTheme.parchmentEdge.withValues(alpha: 0.85);
    return Material(
      color: theme.colorScheme.surface,
      borderRadius: const BorderRadius.vertical(top: Radius.circular(20)),
      clipBehavior: Clip.antiAlias,
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          Center(
            child: Container(
              margin: const EdgeInsets.only(top: 8, bottom: 4),
              width: 36,
              height: 4,
              decoration: BoxDecoration(
                color: headerColor.withValues(alpha: 0.28),
                borderRadius: BorderRadius.circular(999),
              ),
            ),
          ),
          Padding(
            padding: const EdgeInsets.fromLTRB(4, 0, 4, 4),
            child: SizedBox(
              height: 36,
              child: Stack(
                alignment: Alignment.center,
                children: [
                  Text(
                    title,
                    textAlign: TextAlign.center,
                    style: theme.textTheme.titleMedium?.copyWith(
                      fontFamily: MapChromeTheme.serifFont,
                      fontWeight: FontWeight.w600,
                      color: headerColor,
                    ),
                  ),
                  if (leading != null)
                    Align(alignment: Alignment.centerLeft, child: leading!),
                  Align(
                    alignment: Alignment.centerRight,
                    child: IconButton(
                      tooltip: 'Close',
                      visualDensity: VisualDensity.compact,
                      padding: EdgeInsets.zero,
                      constraints: const BoxConstraints(
                        minWidth: 36,
                        minHeight: 36,
                      ),
                      onPressed: () => Navigator.of(context).maybePop(),
                      icon: Icon(
                        Icons.close,
                        size: 20,
                        color: headerColor.withValues(alpha: 0.75),
                      ),
                    ),
                  ),
                ],
              ),
            ),
          ),
          Divider(height: 1, thickness: 1, color: dividerColor),
          Expanded(child: body),
        ],
      ),
    );
  }
}

/// Paginated 3-column catalog grid used inside [CatalogAlbumDrawer].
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
            padding: const EdgeInsets.fromLTRB(12, 12, 12, 24),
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
                    return PulsePlaceholder.catalogCard();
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
