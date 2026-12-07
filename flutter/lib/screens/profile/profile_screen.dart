import 'dart:async';

import 'package:flutter/material.dart';
import 'package:lfd_account/lfd_account.dart';
import 'package:lfd_ui/lfd_ui.dart';
import 'package:provider/provider.dart';

import '../../config/app_config.dart';
import '../../controllers/auth_controller.dart';
import '../../controllers/walk_distance_controller.dart';
import '../../features/profile/domain/account_error_message.dart';
import '../../models/profile.dart';
import '../../shell/shell_overlay_panel.dart';
import '../../widgets/common/app_toast.dart';
import '../../widgets/common/drawer_sheet_sizes.dart';
import '../../widgets/profile/account_settings_sheet.dart';
import '../../widgets/profile/auth_view.dart';
import '../../widgets/profile/community_drawer.dart';
import '../../widgets/profile/profile_content.dart';

class ProfileScreen extends StatefulWidget {
  const ProfileScreen({super.key, this.isActive = true});

  final bool isActive;

  @override
  State<ProfileScreen> createState() => _ProfileScreenState();
}

class _ProfileScreenState extends State<ProfileScreen> {
  final _loginUsernameController = TextEditingController();
  final _loginPasswordController = TextEditingController();
  final _authViewKey = GlobalKey<AuthViewState>();
  bool _appleAvailable = false;
  bool _distanceRefreshScheduled = false;

  @override
  void initState() {
    super.initState();
    if (AppConfig.enableAppleSignIn) {
      context.read<AccountController>().isAvailable(SignInMethod.apple).then((ok) {
        if (mounted) setState(() => _appleAvailable = ok);
      });
    }
  }

  @override
  void dispose() {
    _loginUsernameController.dispose();
    _loginPasswordController.dispose();
    super.dispose();
  }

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

  /// Runs a sign-in action and shows its error, if any. Cancelled Google or
  /// Apple sheets are not errors.
  Future<void> _run(Future<Object?> Function(AccountController) action) async {
    try {
      await action(context.read<AccountController>());
    } catch (error) {
      if (mounted) _showError(accountErrorMessage(error));
    }
  }

  Future<void> _handleLogin() async {
    final email = _loginUsernameController.text.trim();
    final password = _loginPasswordController.text;
    if (email.isEmpty || password.isEmpty) {
      _showError('Please fill in all fields');
      return;
    }
    await _run((account) => account.signInWithEmail(email, password));
  }

  Future<void> _handleRegister({
    required String username,
    required String email,
    required String password,
    String? fullName,
  }) async {
    await _run((account) async {
      await account.createAccount(
        email,
        password,
        displayName: fullName ?? username,
      );
      // The new user gets a generated username; set the one they chose.
      final auth = context.read<AuthController>();
      final result = await auth.updateProfile(
        username: username,
        fullName: fullName,
      );
      if (result['success'] == true) {
        await auth.applyUser(result['user'] as Profile, announceXp: false);
      } else if (mounted) {
        _showError(result['message'] as String? ?? 'Could not set username');
      }
      return null;
    });
  }

  Future<void> _handleSignInWithGoogle({bool loginOnly = false}) =>
      _run((account) => account.signInWith(SignInMethod.google));

  Future<void> _handleSignInWithApple({bool loginOnly = false}) =>
      _run((account) => account.signInWith(SignInMethod.apple));

  Future<void> _handleForgotPassword() async {
    final email = _loginUsernameController.text.trim();
    if (email.isEmpty) {
      _showError('Enter your email first');
      return;
    }
    await _run((account) async {
      await account.sendPasswordReset(email);
      if (mounted) AppToast.success(context, 'Check your email for a reset link.');
      return null;
    });
  }

  Future<void> _handleLogout() =>
      _run((account) async {
        await account.signOut();
        return null;
      });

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
        childBuilder: (scrollController) => AccountSettingsSheet(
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
          final account = context.watch<AccountController>();
          return AuthView(
            key: _authViewKey,
            usernameController: _loginUsernameController,
            passwordController: _loginPasswordController,
            isLoading: auth.isLoading || account.busy != null,
            onLogin: _handleLogin,
            onForgotPassword: _handleForgotPassword,
            onSignInWithGoogle: _handleSignInWithGoogle,
            onSignInWithApple: _appleAvailable ? _handleSignInWithApple : null,
            onRegister: _handleRegister,
            onShowError: _showError,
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
