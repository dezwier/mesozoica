import 'package:lfd_push/lfd_push.dart';

import 'api_client.dart';

/// Sends this device's push token to the API (shared lfd_push). Call when signed in.
Future<void> registerPushToken() => LfdPush.register(
  (token, platform) => ApiClient.instance.post(
    '/api/v1/auth/device-token',
    body: {'token': token, 'platform': platform},
  ),
);
