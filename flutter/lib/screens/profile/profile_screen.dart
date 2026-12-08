import 'dart:async';

import 'package:flutter/material.dart';
import 'package:lfd_account/lfd_account.dart';
import 'package:lfd_ui/lfd_ui.dart';
import 'package:provider/provider.dart';

import '../../config/app_config.dart';
import '../../controllers/auth_controller.dart';
import '../../controllers/walk_distance_controller.dart';
import '../../models/profile.dart';
import '../../shell/shell_overlay_panel.dart';
import '../../widgets/common/app_toast.dart';
import '../../widgets/common/drawer_sheet_sizes.dart';
import '../../widgets/profile/account_settings_sheet.dart';
import '../../widgets/profile/community_drawer.dart';
import '../../widgets/profile/profile_content.dart';

class ProfileScreen extends StatefulWidget {
  const ProfileScreen({super.key, this.isActive = true});

  final bool isActive;

  @override
  State<ProfileScreen> createState() => _ProfileScreenState();
}

class _ProfileScreenState extends State<ProfileScreen> {
  bool _distanceRefreshScheduled = false;

  @override
  void didUpdateWidget(covariant ProfileScreen oldWidget) {
    super.didUpdateWidget(oldWidget);
    if (widget.isActive && !oldWidget.isActive) {
      _distanceRefreshScheduled = false;
      _scheduleDistanceRefresh();
    }
  }

  void _scheduleDistanceRefresh() {
    if (_distanceRefreshScheduled || !widget.isActive) return;
    _distanceRefreshScheduled = true;
    WidgetsBinding.instance.addPostFrameCallback((_) {
      if (!mounted || !widget.isActive) return;
      final profile = context.read<AuthController>().currentUser;
      if (profile == null) return;
      final walk = context.read<WalkDistanceController>();
      walk.applyProfile(profile);
      unawaited(
        walk.refresh(profile: profile, requestPermissionIfNeeded: true),
      );
    });
  }

  void _showError(String message) {
    AppToast.error(context, message);
  }

  /// The new user gets a generated username; set the one they chose.
  Future<void> _onAccountCreated(SignUpDetails details) async {
    final username = details.username;
    if (username == null) return;
    try {
      await context.read<AuthController>().updateProfile(
        username: username,
        fullName: details.fullName,
      );
    } catch (error) {
      throw AccountException(
        AccountError.unknown,
        accountErrorMessage(error, failed: 'Could not set username'),
      );
    }
  }

  void _fillDebugTestAccount(SignInViewState view) => view.fill(
    email: AppConfig.debugTestEmail,
    password: AppConfig.debugTestPassword,
    username: AppConfig.debugTestUsername,
    fullName: AppConfig.debugTestFullName,
  );

  Widget _debugFooter(BuildContext context, SignInViewState view, bool signUp) {
    if (!AppConfig.showDebugTestAccount) return const SizedBox.shrink();
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        const SizedBox(height: 16),
        Text('Debug', style: Theme.of(context).textTheme.bodySmall),
        const SizedBox(height: 8),
        OutlinedButton.icon(
          onPressed: view.isBusy ? null : () => _fillDebugTestAccount(view),
          icon: const Icon(Icons.bug_report_outlined, size: 18),
          label: const Text('Fill test account'),
          style: OutlinedButton.styleFrom(
            padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 8),
            side: BorderSide(
              color: Theme.of(
                context,
              ).colorScheme.primary.withValues(alpha: 0.5),
            ),
          ),
        ),
      ],
    );
  }

  Future<void> _handleLogout() async {
    try {
      await context.read<AccountController>().signOut();
    } catch (error) {
      if (mounted) _showError(accountErrorMessage(error));
    }
  }

  void _showSettings(Profile currentUser) {
    showModalBottomSheet<void>(
      context: context,
      isScrollControlled: true,
      useSafeArea: true,
      backgroundColor: Colors.transparent,
      builder: (ctx) => DraggableSheetWrapper(
        initialChildSize: DrawerSheetSizes.initialChildSize,
        minChildSize: DrawerSheetSizes.minChildSize,
        maxChildSize: DrawerSheetSizes.maxChildSize,
        expand: true,
        childBuilder: (scrollController) => SettingsSheet(
          currentUser: currentUser,
          scrollController: scrollController,
        ),
      ),
    );
  }

  void _showCommunity() {
    showModalBottomSheet<void>(
      context: context,
      isScrollControlled: true,
      useSafeArea: true,
      backgroundColor: Colors.transparent,
      builder: (ctx) => DraggableSheetWrapper(
        initialChildSize: DrawerSheetSizes.initialChildSize,
        minChildSize: DrawerSheetSizes.minChildSize,
        maxChildSize: DrawerSheetSizes.maxChildSize,
        expand: true,
        childBuilder: (scrollController) =>
            CommunityDrawer(scrollController: scrollController),
      ),
    );
  }

  Widget _buildActionRow(BuildContext context) {
    final color = Theme.of(context).colorScheme.primary;
    final textStyle = Theme.of(
      context,
    ).textTheme.bodySmall?.copyWith(color: color, fontWeight: FontWeight.w500);

    Widget button({
      required IconData icon,
      required String label,
      required VoidCallback onPressed,
    }) {
      return Expanded(
        child: TextButton.icon(
          onPressed: onPressed,
          icon: Icon(icon, size: 18, color: color),
          label: Text(label, style: textStyle),
          style: TextButton.styleFrom(
            foregroundColor: color,
            padding: const EdgeInsets.symmetric(vertical: 14),
            minimumSize: Size.zero,
            tapTargetSize: MaterialTapTargetSize.shrinkWrap,
          ),
        ),
      );
    }

    return Row(
      children: [
        button(
          icon: Icons.settings_outlined,
          label: 'Settings',
          onPressed: () {
            final user = context.read<AuthController>().currentUser;
            if (user != null) _showSettings(user);
          },
        ),
        button(
          icon: Icons.groups_outlined,
          label: 'Community',
          onPressed: _showCommunity,
        ),
        button(icon: Icons.logout, label: 'Logout', onPressed: _handleLogout),
      ],
    );
  }

  @override
  Widget build(BuildContext context) {
    return Consumer<AuthController>(
      builder: (context, auth, _) {
        if (auth.isInitializing) {
          return const Center(child: CircularProgressIndicator());
        }

        if (!auth.isLoggedIn) {
          return SignInView(
            account: context.read<AccountController>(),
            signUpFields: const {SignUpField.fullName, SignUpField.username},
            socialButtons: SocialButtons.stacked,
            resetWithDialog: false,
            strings: const SignInStrings(
              resetSent: 'Check your email for a reset link.',
            ),
            busy: auth.isLoading,
            onError: _showError,
            onNotice: (message) => AppToast.success(context, message),
            onAccountCreated: _onAccountCreated,
            footer: _debugFooter,
          );
        }

        final profile = auth.currentUser!;
        _scheduleDistanceRefresh();
        return Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            Material(
              color: Theme.of(context).scaffoldBackgroundColor,
              child: _buildActionRow(context),
            ),
            Expanded(
              child: RefreshIndicator(
                onRefresh: auth.refreshProfile,
                child: ListView(
                  physics: const AlwaysScrollableScrollPhysics(),
                  padding: EdgeInsets.fromLTRB(
                    16,
                    8,
                    16,
                    ShellOverlayPanel.contentBottomInset(context),
                  ),
                  children: [ProfileContent(profile: profile)],
                ),
              ),
            ),
          ],
        );
      },
    );
  }
}
