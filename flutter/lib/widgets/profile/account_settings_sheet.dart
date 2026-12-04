import 'dart:async';

import 'package:flutter/material.dart';
import 'package:image_picker/image_picker.dart';
import 'package:lfd_account/lfd_account.dart';
import 'package:provider/provider.dart';

import '../../config/app_config.dart';
import '../../core/networking/api_client.dart';
import '../../controllers/auth_controller.dart';
import '../../controllers/field_discovery_coordinator.dart';
import '../../controllers/map_controller.dart';
import '../../controllers/site_catalog_controller.dart';
import '../../controllers/tool_catalog_controller.dart';
import '../../features/profile/domain/account_error_message.dart';
import '../../models/profile.dart';
import '../../services/api_response_cache.dart';
import '../common/app_toast.dart';
import '../common/drawer_sheet_sizes.dart';
import 'settings_account_tab.dart';
import 'settings_app_tab.dart';
import 'settings_profile_tab.dart';
import 'typed_confirm_dialog.dart';

part 'account_settings_sheet_logic.dart';

class AccountSettingsSheet extends StatefulWidget {
  const AccountSettingsSheet({
    super.key,
    required this.currentUser,
    this.scrollController,
  });

  final Profile currentUser;
  final ScrollController? scrollController;

  @override
  State<AccountSettingsSheet> createState() => _AccountSettingsSheetState();
}

class _AccountSettingsSheetState extends State<AccountSettingsSheet>
    with TickerProviderStateMixin, _AccountSettingsSheetLogicMixin {
  late final TabController _tabController;
  int _selectedTabIndex = 0;

  @override
  void initState() {
    super.initState();
    _tabController = TabController(length: 3, vsync: this);
    _tabController.addListener(() {
      if (_tabController.indexIsChanging) return;
      setState(() => _selectedTabIndex = _tabController.index);
    });
    _initLogicMixin();
  }

  @override
  void dispose() {
    _tabController.dispose();
    _disposeLogicMixin();
    super.dispose();
  }

  List<Widget> _buildLinkedAccountsRows(AccountController account) {
    final methods = [
      SignInMethod.password,
      SignInMethod.google,
      if ((AppConfig.enableAppleSignIn && _appleAvailable) ||
          account.linked.contains(SignInMethod.apple))
        SignInMethod.apple,
    ];
    return [
      for (final method in methods)
        _linkedAccountRow(
          context,
          method: method,
          isLinked: account.linked.contains(method),
          onAction: account.busy != null
              ? null
              : account.linked.contains(method)
              ? (account.canUnlink(method) ? () => _unlink(method) : null)
              : () => _link(method),
          isLoading: account.busy == method,
        ),
    ];
  }

  Widget _linkedAccountRow(
    BuildContext context, {
    required SignInMethod method,
    required bool isLinked,
    required VoidCallback? onAction,
    required bool isLoading,
  }) {
    final theme = Theme.of(context);
    final colorScheme = theme.colorScheme;
    final label = method.label;
    final buttonLabel = isLinked ? 'Unlink' : 'Link';
    final icon = switch (method) {
      SignInMethod.password => Icons.lock_outline,
      SignInMethod.google => Icons.g_mobiledata,
      SignInMethod.apple => Icons.apple,
    };

    return Padding(
      padding: const EdgeInsets.only(bottom: 10),
      child: Row(
        children: [
          Icon(icon, size: 20, color: colorScheme.onSurface),
          const SizedBox(width: 10),
          Expanded(
            child: Text(
              label,
              style: theme.textTheme.bodyLarge?.copyWith(
                fontWeight: FontWeight.w600,
              ),
            ),
          ),
          const SizedBox(width: 8),
          IgnorePointer(
            ignoring: isLoading,
            child: FilledButton.tonalIcon(
              onPressed: onAction,
              icon: Icon(isLinked ? Icons.link_off : Icons.link),
              label: Text(buttonLabel),
              style: FilledButton.styleFrom(
                visualDensity: VisualDensity.compact,
                foregroundColor: isLinked
                    ? colorScheme.error
                    : colorScheme.primary,
                backgroundColor: isLinked
                    ? colorScheme.errorContainer.withValues(alpha: 0.45)
                    : colorScheme.primaryContainer.withValues(alpha: 0.5),
              ),
            ),
          ),
        ],
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final scheme = theme.colorScheme;
    final account = context.watch<AccountController>();

    return LayoutBuilder(
      builder: (context, constraints) {
        final height = constraints.maxHeight.isFinite
            ? constraints.maxHeight
            : MediaQuery.sizeOf(context).height *
                  DrawerSheetSizes.initialChildSize;

        return SizedBox(
          height: height,
          child: Material(
            color: scheme.surface,
            borderRadius: const BorderRadius.vertical(top: Radius.circular(20)),
            clipBehavior: Clip.antiAlias,
            child: Column(
              children: [
                Container(
                  margin: const EdgeInsets.only(top: 12),
                  width: 40,
                  height: 4,
                  decoration: BoxDecoration(
                    color: scheme.onSurface.withValues(alpha: 0.3),
                    borderRadius: BorderRadius.circular(2),
                  ),
                ),
                SizedBox(
                  height: 48,
                  child: Padding(
                    padding: const EdgeInsets.fromLTRB(16, 0, 8, 0),
                    child: Row(
                      children: [
                        Expanded(
                          child: Text(
                            'Settings',
                            style: theme.textTheme.titleLarge?.copyWith(
                              fontWeight: FontWeight.bold,
                            ),
                          ),
                        ),
                        IconButton(
                          icon: const Icon(Icons.close),
                          onPressed: () => Navigator.of(context).pop(),
                        ),
                      ],
                    ),
                  ),
                ),
                TabBar(
                  controller: _tabController,
                  labelColor: scheme.primary,
                  unselectedLabelColor: scheme.onSurface.withValues(alpha: 0.6),
                  tabAlignment: TabAlignment.fill,
                  tabs: const [
                    Tab(text: 'App'),
                    Tab(text: 'Profile'),
                    Tab(text: 'Account'),
                  ],
                ),
                Expanded(
                  child: Form(
                    key: _formKey,
                    child: TabBarView(
                      controller: _tabController,
                      children: [
                        SettingsAppTab(
                          onRequestDeleteAccount: _confirmDeleteAccount,
                        ),
                        SettingsProfileTab(
                          currentUser: widget.currentUser,
                          fullNameController: _fullNameController,
                          usernameController: _usernameController,
                          usernameAvailable: _usernameAvailable,
                          usernameError: _usernameError,
                          isCheckingUsername: _isCheckingUsername,
                          isUploadingImage: _isUploadingImage,
                          onPickImage: _pickImage,
                        ),
                        SettingsAccountTab(
                          currentUser: widget.currentUser,
                          scrollController: widget.scrollController,
                          emailController: _emailController,
                          currentPasswordController: _currentPasswordController,
                          newPasswordController: _newPasswordController,
                          confirmPasswordController: _confirmPasswordController,
                          emailValidator: (value) {
                            if (value == null || value.trim().isEmpty) {
                              return 'Email is required';
                            }
                            if (!value.contains('@')) {
                              return 'Enter a valid email';
                            }
                            return null;
                          },
                          newPasswordValidator: (value) {
                            if (_newPasswordController.text.isNotEmpty &&
                                (value == null ||
                                    value.length <
                                        AccountException.minPasswordLength)) {
                              return 'Password must be at least '
                                  '${AccountException.minPasswordLength} characters';
                            }
                            return null;
                          },
                          confirmPasswordValidator: (value) {
                            if (_newPasswordController.text.isNotEmpty &&
                                value != _newPasswordController.text) {
                              return 'Passwords do not match';
                            }
                            return null;
                          },
                          linkedAccountRows: _buildLinkedAccountsRows(account),
                          hasPassword: account.hasPassword,
                          showCredentialFields:
                              account.hasPassword || _addingPassword,
                          newPasswordFocusNode: _newPasswordFocus,
                          onRequestDeleteAllData: _requestDeleteAllData,
                          onRequestDeleteAccount: _confirmDeleteAccount,
                        ),
                      ],
                    ),
                  ),
                ),
                if (_selectedTabIndex != 0)
                  Padding(
                    padding: const EdgeInsets.fromLTRB(16, 0, 16, 16),
                    child: Column(
                      mainAxisSize: MainAxisSize.min,
                      children: [
                        if (_saveError != null)
                          Padding(
                            padding: const EdgeInsets.only(bottom: 8),
                            child: Text(
                              _saveError!,
                              style: TextStyle(color: scheme.error),
                            ),
                          ),
                        Row(
                          children: [
                            Expanded(
                              child: OutlinedButton(
                                onPressed: _isSaving
                                    ? null
                                    : () => Navigator.pop(context),
                                child: const Text('Cancel'),
                              ),
                            ),
                            const SizedBox(width: 16),
                            Expanded(
                              child: ElevatedButton(
                                onPressed: _isSaving ? null : _saveSettings,
                                child: _isSaving
                                    ? const SizedBox(
                                        width: 20,
                                        height: 20,
                                        child: CircularProgressIndicator(
                                          strokeWidth: 2,
                                        ),
                                      )
                                    : const Text('Save'),
                              ),
                            ),
                          ],
                        ),
                      ],
                    ),
                  ),
              ],
            ),
          ),
        );
      },
    );
  }
}
