import 'package:lfd_notifications/inbox.dart';

import '../models/user_notification.dart';
import '../services/api_response_cache.dart';
import '../services/app_badge_service.dart';
import '../services/notification_service.dart';

/// The bell's notifications (friend requests, site celebrations): the shared
/// lfd_notifications inbox with Mesozoica's item, cache and app badge.
class NotificationController extends InboxController<UserNotificationItem> {
  NotificationController({
    NotificationService? notificationService,
    ResponseCache? responseCache,
    Future<void> Function(int count)? setAppBadgeCount,
  }) : this._(
         (notificationService ?? NotificationService()).api,
         responseCache ?? ApiResponseCache.instance,
         setAppBadgeCount ?? AppBadgeService.setBadgeCount,
       );

  NotificationController._(
    InboxApi api,
    ResponseCache cache,
    Future<void> Function(int count) setBadge,
  ) : super(
        api: api,
        parse: UserNotificationItem.fromJson,
        toJson: (item) => item.toJson(),
        withRead: (item) => item.copyWith(read: true),
        keep: (item) => item.isInAppBellItem,
        cache: InboxCache(
          read: (userId) =>
              cache.get(_cacheKey, userId, ttl: const Duration(days: 365)),
          write: (userId, json) => cache.set(_cacheKey, userId, json),
        ),
        onUnread: (count) => setBadge(count),
      );

  static const String _cacheKey = 'notifications_v1';
}
