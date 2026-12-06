import 'package:lfd_notifications/inbox.dart';
import 'package:mesozoica/core/networking/api_client.dart';
import 'package:mesozoica/core/networking/api_transport.dart';

/// The `/api/v1/notifications` endpoints for the shared inbox
/// (learnfromdata/shared/notifications/SPEC.md).
class NotificationService {
  NotificationService({ApiTransport? transport})
    : _transport = transport ?? ApiClient.instance;

  final ApiTransport _transport;

  InboxApi get api => InboxApi(
    get: (path) => _transport.get(path),
    patch: (path) => _transport.patch(path),
    post: (path) => _transport.post(path),
    path: '/api/v1/notifications',
  );
}
