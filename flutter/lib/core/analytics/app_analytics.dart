import 'package:lfd_analytics/lfd_analytics.dart';

import '../networking/api_client.dart';

/// How Mesozoica is used (shared lfd_analytics, learnfromdata shared/analytics/SPEC.md):
/// `app_open` from the phone; the game's steps are recorded by the API. Off in debug builds.
final LfdAnalytics analytics = LfdAnalytics(
  send: (body) => ApiClient.instance.post('/api/v1/analytics/events', body: body),
);
