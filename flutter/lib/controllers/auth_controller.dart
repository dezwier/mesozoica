import 'package:flutter/foundation.dart';
import 'package:lfd_account/lfd_account.dart';

import '../models/profile.dart';
import '../services/api_client.dart';
import '../services/auth_service.dart';
import 'package:lfd_notifications/lfd_notifications.dart';

import '../services/push.dart';
import '../utils/xp_source_labels.dart';
import 'xp_award_controller.dart';

/// The app session: the Mesozoica user and API token.
///
/// Credentials (email, Google, Apple, linking, password, email changes) live in
/// Firebase and are handled by `AccountController` from lfd_account; this class
/// is its [AccountBackend].
class AuthController extends ChangeNotifier implements AccountBackend {
  AuthController({AuthService? authService})
    : _authService = authService ?? AuthService() {
    ApiClient.instance.onUnauthorized = _authService.trySilentRefresh;
  }

  final AuthService _authService;

  Profile? _currentUser;
  bool _isLoading = false;
  bool _isInitializing = true;
  bool _adminModeEnabled = false;
  XpAwardController? _xpAwards;

  Profile? get currentUser => _currentUser;
  bool get isLoggedIn => _currentUser != null;
  bool get isLoading => _isLoading;
  bool get isInitializing => _isInitializing;
  bool get isAdmin => _currentUser?.isAdmin ?? false;
  bool get adminModeEnabled => _adminModeEnabled;
  bool get showAdminUi => isAdmin && _adminModeEnabled;

  /// Wire the XP presentation queue (badges + celebration stash) from [AppShell].
  void bindXpAwards(XpAwardController controller) {
    _xpAwards = controller;
  }

  void setAdminModeEnabled(bool value) {
    if (_adminModeEnabled == value) return;
    _adminModeEnabled = value;
    notifyListeners();
  }

  void toggleAdminMode() => setAdminModeEnabled(!_adminModeEnabled);

  void _resetAdminMode() {
    _adminModeEnabled = false;
  }

  Future<void> initialize() async {
    try {
      _currentUser = await _authService.loadStoredUser();
      if (_currentUser != null) {
        final profileOk = await _refreshProfileOrReauth();
        if (!profileOk) {
          _currentUser = null;
          _resetAdminMode();
          await _authService.clearStoredAuth();
        } else {
          await registerPushToken();
        }
      }
    } catch (_) {
      _currentUser = null;
      _resetAdminMode();
      await _authService.clearStoredAuth();
    } finally {
      _isInitializing = false;
      notifyListeners();
    }
  }

  /// Load `/users/me`. On 401, silently re-exchange Firebase → JWT once.
  /// Returns false only when auth is definitively dead (caller should log out).
  Future<bool> _refreshProfileOrReauth() async {
    try {
      _currentUser = await _authService.refreshProfile();
      return true;
    } on ApiException catch (error) {
      if (error.statusCode != 401) {
        // Transient API / DB errors — keep the cached profile.
        return true;
      }
      final refreshed = await _authService.trySilentRefresh();
      if (!refreshed) return false;
      try {
        _currentUser = await _authService.refreshProfile();
        return true;
      } on ApiException catch (retryError) {
        return retryError.statusCode != 401;
      } catch (_) {
        return true;
      }
    } catch (_) {
      // Keep the cached profile on non-API failures (parse, network, etc.).
      return true;
    }
  }

  @override
  Future<void> signedIn(String idToken) async {
    _setLoading(true);
    try {
      _currentUser = await _authService.startSession(idToken);
      notifyListeners();
      await registerPushToken();
      await refreshProfile();
    } finally {
      _setLoading(false);
    }
  }

  @override
  Future<void> signedOut() => logout();

  @override
  Future<void> deleteData() async {
    await _authService.deleteAllData();
    _xpAwards?.clear();
    final next = await _authService.refreshProfile();
    await applyUser(next, announceXp: false);
  }

  @override
  Future<void> deleteAccount() => _authService.deleteAccount();

  /// Reload profile from the server.
  ///
  /// Pass [announceXp] true after actions known to award skill XP so each
  /// positive XP-source delta is presented exactly once: embedded in a
  /// celebration (big events) or as a floating XP badge (small events).
  /// Login / pull-to-refresh / purge paths leave it false.
  Future<void> refreshProfile({bool announceXp = false}) async {
    if (_currentUser == null) return;
    try {
      final next = await _authService.refreshProfile();
      await applyUser(next, announceXp: announceXp);
    } catch (_) {
      // Leave the existing profile in place on transient failures.
    }
  }

  /// Replace the local profile.
  ///
  /// When [announceXp] is true, positive per-source XP deltas are announced on
  /// the bound [XpAwardController]: celebration sources are stashed for the
  /// matching plaque; all other sources become floating XP badges.
  ///
  /// When [exploredSinceLastVisitM] is &gt; 0 (Health gap credited on reopen),
  /// distance awards are merged into one "Explored … since last visit" badge.
  Future<void> applyUser(
    Profile user, {
    bool announceXp = true,
    double? exploredSinceLastVisitM,
  }) async {
    if (announceXp) {
      final awards = _diffXpAwards(_currentUser, user);
      final gap = exploredSinceLastVisitM ?? 0;
      if (gap > 0) {
        _xpAwards?.announceAwardsAfterVisit(
          awards: awards,
          exploredMeters: gap,
        );
      } else {
        _xpAwards?.announceAwards(awards);
      }
    }
    _currentUser = user;
    if (!isAdmin) _resetAdminMode();
    notifyListeners();
  }

  Future<Profile> setSkillXp({required String skillId, required int xp}) async {
    final user = await _authService.setSkillXp(skillId: skillId, xp: xp);
    // Absolute admin set — not an "earned" award.
    await applyUser(user, announceXp: false);
    return user;
  }

  Future<void> logout() async {
    await LfdPush.unregister();
    await _authService.clearStoredAuth();
    _currentUser = null;
    _xpAwards?.clear();
    _resetAdminMode();
    notifyListeners();
  }

  @override
  void dispose() {
    if (ApiClient.instance.onUnauthorized == _authService.trySilentRefresh) {
      ApiClient.instance.onUnauthorized = null;
    }
    super.dispose();
  }

  /// Emit one [XpAward] per skill_breakdown source increase; fall back to skill
  /// total when breakdown does not explain the XP delta. Callers route each
  /// award to a celebration or a badge via [XpAwardController.announceAwards].
  @visibleForTesting
  static List<XpAward> debugDiffXpAwards(Profile? before, Profile after) =>
      _diffXpAwards(before, after);

  static List<XpAward> _diffXpAwards(Profile? before, Profile after) {
    if (before == null) return const [];
    final prevById = <String, SkillState>{
      for (final skill in before.skills) skill.id: skill,
    };
    final awards = <XpAward>[];
    for (final skill in after.skills) {
      final prevXp = prevById[skill.id]?.xp ?? 0;
      final skillDelta = skill.xp - prevXp;
      if (skillDelta <= 0) continue;

      final prevBreakdown = before.skillBreakdown[skill.id] ?? const {};
      final nextBreakdown = after.skillBreakdown[skill.id] ?? const {};
      var accounted = 0;
      for (final entry in nextBreakdown.entries) {
        final prev = prevBreakdown[entry.key] ?? 0;
        final delta = entry.value - prev;
        if (delta <= 0) continue;
        accounted += delta;
        awards.add(
          XpAward(
            id: 0,
            skillId: skill.id,
            skillName: skill.name,
            sourceLabel: xpSourceLabelForAward(entry.key, delta),
            amount: delta,
            sourceKey: entry.key,
          ),
        );
      }
      final remainder = skillDelta - accounted;
      if (remainder > 0) {
        awards.add(
          XpAward(
            id: 0,
            skillId: skill.id,
            skillName: skill.name,
            sourceLabel: skill.name,
            amount: remainder,
            sourceKey: '',
          ),
        );
      }
    }
    return awards;
  }

  /// Whether [username] is free (the Profile tab's check).
  Future<bool> usernameAvailable(String username) =>
      _authService.usernameAvailable(username);

  /// Uploads the photo and shows the updated profile.
  Future<void> uploadProfileImage(List<int> bytes) async =>
      applyUser(await _authService.uploadProfileImage(bytes));

  /// Saves the username and name, and shows the updated profile.
  Future<void> updateProfile({String? username, String? fullName}) async =>
      applyUser(
        await _authService.updateProfile(
          username: username,
          fullName: fullName,
        ),
        announceXp: false,
      );

  void _setLoading(bool value) {
    _isLoading = value;
    notifyListeners();
  }
}
