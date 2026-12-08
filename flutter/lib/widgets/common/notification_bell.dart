import 'package:flutter/material.dart';
import 'package:lfd_notifications/inbox.dart';
import 'package:provider/provider.dart';

import '../../controllers/auth_controller.dart';
import '../../controllers/notification_controller.dart';
import '../../models/user_notification.dart';
import '../../theme/map_chrome_decorations.dart';
import '../../theme/map_chrome_theme.dart';

/// The map chrome bell: the shared lfd_notifications [InboxBell] in a brass rim
/// circle with a gold unread dot, with Mesozoica's rows (site celebrations,
/// friend requests).
class NotificationBell extends StatelessWidget {
  const NotificationBell({super.key, required this.onTapNotification});

  final void Function(UserNotificationItem item) onTapNotification;

  static const double _size = 36;

  @override
  Widget build(BuildContext context) {
    return InboxBell<UserNotificationItem>(
      inbox: context.read<NotificationController>(),
      userId: () => context.read<AuthController>().currentUser?.id,
      tile: _tile,
      sort: (a, b) => b.createdAt.compareTo(a.createdAt),
      // Celebrations are marked read when their celebration has shown.
      markReadOnTap: (item) => !item.isCelebration,
      onTap: onTapNotification,
      button: (context, unread) => SizedBox(
        width: _size,
        height: _size,
        child: Stack(
          clipBehavior: Clip.none,
          alignment: Alignment.center,
          children: [
            DecoratedBox(
              decoration: MapChromeDecorations.brassCircle(
                dialFace: MapChromeTheme.dialFace,
              ),
              child: const SizedBox.expand(),
            ),
            const Icon(
              Icons.notifications_outlined,
              color: MapChromeTheme.cream,
              size: 18,
            ),
            if (unread > 0)
              const Positioned(
                top: 4,
                right: 5,
                child: InboxUnreadDot(
                  color: MapChromeTheme.goldBright,
                  borderColor: MapChromeTheme.dialFaceDeep,
                  glow: true,
                ),
              ),
          ],
        ),
      ),
    );
  }

  static InboxTile? _tile(BuildContext context, UserNotificationItem item) {
    final site = item.siteLabel.isNotEmpty ? item.siteLabel : 'a field site';
    if (item.isCelebration) {
      final (icon, verb) = item.isSiteDiscovered
          ? (Icons.explore_outlined, 'discovered')
          : item.isSiteIdentified
          ? (Icons.search, 'identified')
          : (Icons.menu_book_outlined, 'documented');
      return InboxTile(
        icon: icon,
        title: 'You $verb $site',
        titleMaxLines: 2,
        subtitle: 'Tap to view card',
        time: item.createdAt,
      );
    }
    if (item.isFriendRequestRelated) {
      final actor = item.actorUsername.isNotEmpty
          ? item.actorUsername
          : 'Someone';
      final accepted = item.isFriendRequestAccepted;
      return InboxTile(
        icon: Icons.person_add_alt_1_outlined,
        title: accepted
            ? '$actor accepted your friend request'
            : '$actor sent you a friend request',
        titleMaxLines: 2,
        subtitle: accepted ? 'Tap to open profile' : 'Tap to review',
        time: item.createdAt,
      );
    }
    return null;
  }
}
