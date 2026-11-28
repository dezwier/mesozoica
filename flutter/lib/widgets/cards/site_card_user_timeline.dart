import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import '../../controllers/aerial_session_controller.dart';
import '../../models/site.dart';
import '../../utils/relative_time.dart';
import '../common/app_toast.dart';
import 'card_history_drawer.dart';
import 'card_history_timeline.dart';

/// A single moment on a site's user-relation timeline.
class SiteTimelineEntry {
  const SiteTimelineEntry({
    required this.moment,
    required this.whenLabel,
    required this.howLabel,
    this.wasFirst = false,
    this.onHowTap,
    this.at,
  });

  final String moment;
  final String whenLabel;
  final String howLabel;
  final bool wasFirst;
  final VoidCallback? onHowTap;
  final DateTime? at;
}

/// Site history body for [CardHistoryDrawer].
class SiteCardUserTimeline extends StatelessWidget {
  const SiteCardUserTimeline({
    super.key,
    required this.site,
    this.isOpen = true,
    this.height,
  });

  final SiteSummary site;

  /// Kept for call-site compatibility.
  final bool isOpen;
  final double? height;

  static Future<void> showDrawer(
    BuildContext context, {
    required SiteSummary site,
  }) {
    return CardHistoryDrawer.show(
      context,
      title: 'History',
      child: SiteCardUserTimeline(site: site),
    );
  }

  static List<SiteTimelineEntry> entriesFor(
    SiteSummary site, {
    VoidCallback? onAerialTap,
  }) {
    final entries = <SiteTimelineEntry>[];
    final discoveredAt = site.discoveredAt;
    final how = site.howDiscovered;
    final hasDiscovery =
        discoveredAt != null || (how != null && how.isNotEmpty);
    if (hasDiscovery) {
      final aerial =
          (how == SiteSummary.howDiscoveredAerialRecon ||
              how == SiteSummary.howDiscoveredAerialScout) &&
          site.discoveringSessionId != null;
      entries.add(
        SiteTimelineEntry(
          moment: 'Discovered',
          whenLabel: discoveredAt != null
              ? formatRelativeWhen(discoveredAt)
              : '—',
          howLabel: howDiscoveredLabel(how),
          wasFirst: site.viewerWasFirstDiscovery == true,
          onHowTap: aerial ? onAerialTap : null,
          at: discoveredAt,
        ),
      );
    }

    final documented =
        site.documented == true ||
        site.viewerHasDocumented == true ||
        site.documentedAt != null;
    if (documented) {
      final documentedAt = site.documentedAt ?? discoveredAt;
      final wasFirst = site.viewerWasFirstDocumentation == true;
      entries.add(
        SiteTimelineEntry(
          moment: 'Documented',
          whenLabel: documentedAt != null
              ? formatRelativeWhen(documentedAt)
              : '—',
          howLabel: wasFirst ? 'First' : '—',
          wasFirst: wasFirst,
          at: documentedAt,
        ),
      );
    }

    final imageAt = site.imageRunDate;
    if (imageAt != null) {
      final version = site.version.trim();
      entries.add(
        SiteTimelineEntry(
          moment: 'Image made',
          whenLabel: formatRelativeWhen(imageAt),
          howLabel: version.isEmpty ? 'Original' : version,
          at: imageAt,
        ),
      );
    }

    entries.sort((a, b) {
      final aw = a.at;
      final bw = b.at;
      if (aw == null && bw == null) return _momentOrder(a) - _momentOrder(b);
      if (aw == null) return -1;
      if (bw == null) return 1;
      final byTime = aw.compareTo(bw);
      if (byTime != 0) return byTime;
      return _momentOrder(a) - _momentOrder(b);
    });
    return entries;
  }

  static int _momentOrder(SiteTimelineEntry entry) {
    switch (entry.moment) {
      case 'Image made':
        return 0;
      case 'Discovered':
        return 1;
      case 'Documented':
        return 2;
      default:
        return 3;
    }
  }

  static String howDiscoveredLabel(String? how) {
    switch (how) {
      case SiteSummary.howDiscoveredWalk:
        return 'Walk';
      case SiteSummary.howDiscoveredAerialRecon:
        return 'Aerial recon';
      case SiteSummary.howDiscoveredAerialScout:
        return 'Aerial scout';
      case SiteSummary.howDiscoveredManual:
        return 'Manual';
      default:
        return how?.isNotEmpty == true ? how! : '—';
    }
  }

  @override
  Widget build(BuildContext context) {
    final entries = entriesFor(
      site,
      onAerialTap: site.discoveringSessionId == null
          ? null
          : () => _focusAerial(context, site.discoveringSessionId!),
    );
    return CardHistoryTimeline(
      events: [
        for (final entry in entries)
          CardHistoryEvent(
            label: entry.moment,
            when: entry.at,
            order: _momentOrder(entry),
            details: [
              if (entry.howLabel.isNotEmpty && entry.howLabel != '—')
                entry.howLabel,
              if (entry.wasFirst && entry.howLabel != 'First') 'First',
            ],
            onTap: entry.onHowTap,
          ),
      ],
    );
  }

  Future<void> _focusAerial(BuildContext context, int sessionId) async {
    final recon = Provider.of<AerialSessionController>(context, listen: false);
    final ok = await recon.focusSessionById(sessionId);
    if (!context.mounted) return;
    if (!ok) {
      AppToast.warning(context, 'Could not find that recon flight');
      return;
    }
    final navigator = Navigator.of(context);
    if (navigator.canPop()) {
      navigator.pop();
    }
  }
}
