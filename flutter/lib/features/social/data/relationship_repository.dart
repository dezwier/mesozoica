import 'package:lfd_social/api.dart';
import 'package:mesozoica/core/networking/api_client.dart';
import 'package:mesozoica/core/networking/api_transport.dart';
import 'package:mesozoica/models/user_list_entry.dart';

/// Friends and blocks through the shared lfd_social package (learnfromdata/shared/social/SPEC.md).
class UserRelationshipService {
  UserRelationshipService({ApiTransport? transport})
    : api = socialApi(transport ?? ApiClient.instance);

  final SocialApi api;

  static SocialApi socialApi(ApiTransport transport) => SocialApi(
    get: (path, query) => transport.get(path, query: query),
    post: (path, body) => transport.post(
      path,
      body: body == null ? null : Map<String, dynamic>.from(body),
    ),
    path: '/api/v1/user-relationships',
  );

  Future<({List<UserListEntry> entries, int total})> fetchFriends({
    int offset = 0,
    int limit = 5,
  }) async {
    final page = await api.friends(offset: offset, limit: limit);
    return (
      entries: page.users.map(UserListEntry.fromJson).toList(),
      total: page.total,
    );
  }
}
