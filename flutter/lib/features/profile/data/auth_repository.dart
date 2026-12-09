import 'package:firebase_auth/firebase_auth.dart' hide User;
import 'package:lfd_account/lfd_account.dart';

import 'package:mesozoica/config/app_config.dart';
import 'package:mesozoica/core/networking/api_transport.dart';
import 'package:mesozoica/models/profile.dart';
import 'package:mesozoica/core/networking/api_client.dart';

/// The Mesozoica side of the session: the shared [AppSession] (token and
/// user on the device, `POST /auth/firebase`, silent renewal) and the shared
/// account calls ([AccountApi]), with the user as a [Profile].
class AuthService {
  AuthService({ApiTransport? transport, AppSession? session})
    : _transport = transport ?? ApiClient.instance,
      _session =
          session ??
          AppSession(
            store: ApiClient.session,
            api: AccountApi(ApiClient.instance.lfdClient, prefix: '/api/v1'),
          );

  final ApiTransport _transport;
  final AppSession _session;

  AccountApi get _account => _session.api;

  /// Quietly mint a new backend JWT from the persisted Firebase session.
  ///
  /// Used when the stored API token is invalid/expired but Firebase Auth is
  /// still signed in — avoids forcing a full re-login.
  Future<bool> trySilentRefresh() => _session.refresh();

  /// Username, name and avatar ([Avatars] id). Email and password live in
  /// Firebase (lfd_account).
  Future<Profile> updateProfile({
    String? username,
    String? fullName,
    String? avatar,
  }) async => _stored(
    await _account.updateProfile(
      username: username,
      fullName: fullName,
      avatar: avatar,
    ),
  );

  Future<bool> usernameAvailable(String username) =>
      _account.usernameAvailable(username);

  /// Turns a Firebase ID token into a session (`POST /auth/firebase`).
  Future<Profile> startSession(String idToken) async =>
      Profile.fromJson((await _session.start(idToken)).user);

  /// `DELETE /account/data`: all progress; the account stays.
  Future<void> deleteAllData() => _account.deleteData();

  /// `DELETE /account`: the account, its data and the Firebase user.
  Future<void> deleteAccount() async {
    await _account.deleteAccount();
    await clearStoredAuth();
  }

  Future<Profile?> loadStoredUser() async {
    final json = await _session.store.user();
    return json == null ? null : Profile.fromJson(json);
  }

  Future<void> clearStoredAuth() async {
    await _session.end();
    try {
      await FirebaseAuth.instance.signOut();
    } catch (_) {}
  }

  Future<Profile> refreshProfile() async =>
      _stored(await _transport.get('/api/v1/users/me'));

  Future<Profile> setSkillXp({required String skillId, required int xp}) async =>
      _stored(
        await _transport.patch(
          '/api/v1/users/me/skills/$skillId/xp',
          body: {'xp': xp},
        ),
      );

  /// An API media path (e.g. a tool image) as a full URL.
  static String imageUrl(String? path) {
    if (path == null || path.isEmpty) return '';
    if (path.startsWith('http://') || path.startsWith('https://')) return path;
    final clean = path.startsWith('/') ? path : '/$path';
    return '${AppConfig.baseApiUrl}$clean';
  }

  Future<Profile> _stored(Map<String, dynamic> json) async {
    final user = Profile.fromJson(json);
    await _session.store.saveUser(user.toJson());
    return user;
  }
}
