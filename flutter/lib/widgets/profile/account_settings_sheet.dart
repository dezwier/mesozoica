import 'dart:async';

import 'package:flutter/material.dart';
import 'package:image_picker/image_picker.dart';
import 'package:lfd_account/lfd_account.dart';
import 'package:provider/provider.dart';

import '../../core/networking/api_client.dart';
import '../../controllers/auth_controller.dart';
import '../../features/profile/domain/account_error_message.dart';
import '../../models/profile.dart';
import '../common/app_toast.dart';
import '../common/drawer_sheet_sizes.dart';
import 'account_data_reload.dart';
import 'settings_app_tab.dart';
import 'settings_profile_avatar.dart';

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

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final scheme = theme.colorScheme;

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
                  child: TabBarView(
                    controller: _tabController,
                    children: [
                      SettingsAppTab(
                        onRequestDeleteAccount: _confirmDeleteAccount,
                      ),
                      ProfileTab(
                        fullNameMaxLength: 200,
                        avatar: SettingsProfileAvatar(
                          currentUser: widget.currentUser,
                          isUploading: _isUploadingImage,
                          onPick: _pickImage,
                        ),
                        usernameController: _usernameController,
                        fullNameController: _fullNameController,
                        usernameError: _usernameError,
                        usernameSuffix: _usernameSuffix(),
                        onUsernameChanged: (_) => _onUsernameChanged(),
                      ),
                      AccountTab(
                        account: context.read<AccountController>(),
                        deleteDataBody: _deleteDataBody,
                        errorMessage: accountErrorMessage,
                        // App Store guideline 4: a Google- or Apple-only
                        // account is not asked for an email or password
                        // until it adds a password.
                        hideCredentialsUntilPassword: true,
                        initialEmail: widget.currentUser.email,
                        scrollController: widget.scrollController,
                        onDataDeleted: () => reloadAfterDataDeleted(
                          this.context,
                          fallbackUserId: widget.currentUser.id,
                        ),
                        onMessage: _showMessage,
                      ),
                    ],
                  ),
                ),
                // Save is the Profile tab's; each Account section has its own.
                if (_selectedTabIndex == 1)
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
