import 'dart:convert';

import 'package:firebase_auth/firebase_auth.dart' hide User;
import 'package:shared_preferences/shared_preferences.dart';

import 'package:mesozoica/config/app_config.dart';
import 'package:mesozoica/core/networking/api_transport.dart';
import 'package:mesozoica/models/profile.dart';
import 'package:mesozoica/core/networking/api_client.dart';
import 'package:mesozoica/core/networking/token_storage.dart';

class AuthService {
  AuthService({ApiTransport? transport, AuthTokenStore? tokenStore})
    : _transport = transport ?? ApiClient.instance,
      _tokenStore = tokenStore ?? SharedPreferencesTokenStore();

  static const _userKey = 'user_data';
  final ApiTransport _transport;
  final AuthTokenStore _tokenStore;

  /// Quietly mint a new backend JWT from the persisted Firebase session.
  ///
  /// Used when the stored API token is invalid/expired but Firebase Auth is
  /// still signed in — avoids forcing a full re-login.
  Future<bool> trySilentRefresh() async {
    try {
      final firebaseUser = FirebaseAuth.instance.currentUser;
      if (firebaseUser == null) return false;
      final idToken = await firebaseUser.getIdToken(true);
      if (idToken == null || idToken.isEmpty) return false;
      final result = await _exchangeFirebaseToken(idToken);
      return result['success'] == true;
    } catch (_) {
      return false;
    }
  }

  /// Username and name. Email and password live in Firebase (lfd_account).
  Future<Map<String, dynamic>> updateProfile({
    String? username,
    String? fullName,
  }) async {
    try {
      final body = <String, dynamic>{};
      if (username != null) body['username'] = username;
      if (fullName != null) body['full_name'] = fullName;
      final response = await _transport.patch(
        '/api/v1/auth/update-profile',
        body: body,
      );
      final user = Profile.fromJson(response['user'] as Map<String, dynamic>);
      await _storeUser(user);
      return {'success': true, 'user': user, 'message': response['message']};
    } on ApiException catch (error) {
      return {'success': false, 'message': error.message};
    }
  }

  Future<Map<String, dynamic>> checkUsername(String username) async {
    try {
      final response = await _transport.get(
        '/api/v1/auth/check-username',
        query: {'username': username},
      );
      return {'success': true, 'available': response['available'] == true};
    } on ApiException catch (error) {
      return {'success': false, 'message': error.message};
    }
  }

  Future<Map<String, dynamic>> uploadProfileImage(List<int> bytes) async {
    try {
      final response = await _transport.multipart(
        '/api/v1/auth/upload-profile-image',
        bytes,
        'profile.jpg',
      );
      final body = await response.stream.bytesToString();
      final decoded = jsonDecode(body) as Map<String, dynamic>;
      if (response.statusCode >= 400) {
        final detail = decoded['detail'];
        return {
          'success': false,
          'message': detail?.toString() ?? 'Upload failed',
        };
      }
      final user = Profile.fromJson(decoded['user'] as Map<String, dynamic>);
      await _storeUser(user);
      return {'success': true, 'user': user};
    } catch (error) {
      return {'success': false, 'message': error.toString()};
    }
  }

  /// Turns a Firebase ID token into a session (`POST /auth/firebase`).
  /// Throws [ApiException] on failure.
  Future<Profile> startSession(String idToken) async =>
      (await _exchangeFirebaseToken(idToken))['user'] as Profile;

  /// `DELETE /account/data`: all progress; the account stays.
  Future<void> deleteAllData() => _transport.delete('/api/v1/account/data');

  /// `DELETE /account`: the account, its data and the Firebase user.
  Future<void> deleteAccount() async {
    await _transport.delete('/api/v1/account');
    await clearStoredAuth();
  }

  Future<Profile?> loadStoredUser() async {
    final prefs = await SharedPreferences.getInstance();
    final token = await _tokenStore.load();
    final userJson = prefs.getString(_userKey);
    if (token == null || userJson == null) return null;
    return Profile.fromJson(jsonDecode(userJson) as Map<String, dynamic>);
  }

  Future<void> clearStoredAuth() async {
    await _tokenStore.clear();
    final prefs = await SharedPreferences.getInstance();
    await prefs.remove(_userKey);
    try {
      await FirebaseAuth.instance.signOut();
    } catch (_) {}
  }

  Future<Profile> refreshProfile() async {
    final response = await _transport.get('/api/v1/users/me');
    final user = Profile.fromJson(response);
    await _storeUser(user);
    return user;
  }

  Future<Profile> setSkillXp({required String skillId, required int xp}) async {
    final response = await _transport.patch(
      '/api/v1/users/me/skills/$skillId/xp',
      body: {'xp': xp},
    );
    final user = Profile.fromJson(response);
    await _storeUser(user);
    return user;
  }

  static String imageUrl(String? path) {
    if (path == null || path.isEmpty) return '';
    if (path.startsWith('http://') || path.startsWith('https://')) return path;
    final clean = path.startsWith('/') ? path : '/$path';
    return '${AppConfig.baseApiUrl}$clean';
  }

  Future<Map<String, dynamic>> _exchangeFirebaseToken(String idToken) async {
    final response = await _transport.post(
      '/api/v1/auth/firebase',
      body: {'id_token': idToken},
      skipAuth: true,
    );
    final user = Profile.fromJson(response['user'] as Map<String, dynamic>);
    final token = response['access_token'] as String? ?? '';
    await _persist(user, token);
    return {
      'success': true,
      'user': user,
      'access_token': token,
      'message': response['message'] as String? ?? 'Login successful',
    };
  }

  Future<void> _persist(Profile user, String token) async {
    await _tokenStore.save(token);
    await _storeUser(user);
  }

  Future<void> _storeUser(Profile user) async {
    final prefs = await SharedPreferences.getInstance();
    await prefs.setString(_userKey, jsonEncode(user.toJson()));
  }
}
