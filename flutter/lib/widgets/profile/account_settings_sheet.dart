import 'package:flutter/material.dart';
import 'package:lfd_account/lfd_account.dart';
import 'package:provider/provider.dart';

import '../../controllers/auth_controller.dart';
import '../../models/profile.dart';
import '../common/app_toast.dart';
import 'account_data_reload.dart';
import 'settings_app_tab.dart';

/// What the Account tab's Delete data removes.
const _deleteDataBody =
    'Removes all your sites, fossils, dinosaurs, tools, XP and walked '
    'distance. Your account, profile and friends stay.';

/// Mesozoica's settings: the shared sheet (lfd_account) with the App tab,
/// the Profile tab (avatar, username, name) and the Account tab.
class SettingsSheet extends StatelessWidget {
  const SettingsSheet({
    super.key,
    required this.currentUser,
    this.scrollController,
  });

  final Profile currentUser;
  final ScrollController? scrollController;

  @override
  Widget build(BuildContext context) {
    final auth = context.read<AuthController>();
    void message(String text, {required bool error}) {
      if (!context.mounted) return;
      error ? AppToast.error(context, text) : AppToast.success(context, text);
    }

    return AccountSettingsSheet(
      onMessage: message,
      appTab: const SettingsAppTab(),
      profile: ProfileSettings(
        username: currentUser.username ?? '',
        fullName: currentUser.fullName,
        avatar: currentUser.avatar,
        avatarSeed: currentUser.id,
        isUsernameAvailable: auth.usernameAvailable,
        save: ({username, required fullName, avatar}) => auth.updateProfile(
          username: username,
          fullName: fullName,
          avatar: avatar,
        ),
        usernameMaxLength: 50,
        fullNameMaxLength: 200,
      ),
      accountTab: AccountTab(
        account: context.read<AccountController>(),
        deleteDataBody: _deleteDataBody,
        // App Store guideline 4: a Google- or Apple-only account is not asked
        // for an email or password until it adds a password.
        hideCredentialsUntilPassword: true,
        initialEmail: currentUser.email,
        scrollController: scrollController,
        onDataDeleted: () =>
            reloadAfterDataDeleted(context, fallbackUserId: currentUser.id),
        onMessage: message,
      ),
    );
  }
}
