part of 'account_settings_sheet.dart';

/// Profile-form operations (username check, image upload, save) and the
/// Account tab actions for [AccountSettingsSheet]. Sign-in methods, password,
/// email and deletion go through `AccountController` (lfd_account).
mixin _AccountSettingsSheetLogicMixin on State<AccountSettingsSheet> {
  final _formKey = GlobalKey<FormState>();
  final _fullNameController = TextEditingController();
  final _usernameController = TextEditingController();
  final _emailController = TextEditingController();
  final _currentPasswordController = TextEditingController();
  final _newPasswordController = TextEditingController();
  final _confirmPasswordController = TextEditingController();
  final _newPasswordFocus = FocusNode();
  final _imagePicker = ImagePicker();

  Timer? _usernameCheckTimer;
  bool _isCheckingUsername = false;
  bool? _usernameAvailable;
  String? _usernameError;
  bool _isSaving = false;
  String? _saveError;
  bool _isUploadingImage = false;
  bool _appleAvailable = false;

  /// Google- or Apple-only accounts see no email or password fields (App
  /// Store guideline 4) until they choose to link a password.
  bool _addingPassword = false;

  void _initLogicMixin() {
    _fullNameController.text = widget.currentUser.fullName ?? '';
    _usernameController.text = widget.currentUser.username ?? '';
    _emailController.text =
        context.read<AccountController>().email ?? widget.currentUser.email;
    _usernameController.addListener(_onUsernameChanged);
    context.read<AccountController>().isAvailable(SignInMethod.apple).then((ok) {
      if (mounted) setState(() => _appleAvailable = ok);
    });
  }

  void _disposeLogicMixin() {
    _usernameCheckTimer?.cancel();
    _fullNameController.dispose();
    _usernameController.dispose();
    _emailController.dispose();
    _currentPasswordController.dispose();
    _newPasswordController.dispose();
    _confirmPasswordController.dispose();
    _newPasswordFocus.dispose();
  }

  void _onUsernameChanged() {
    _usernameCheckTimer?.cancel();
    final value = _usernameController.text.trim();
    if (value == widget.currentUser.username) {
      setState(() {
        _usernameAvailable = true;
        _usernameError = null;
        _isCheckingUsername = false;
      });
      return;
    }
    if (value.length < 3) {
      setState(() {
        _usernameAvailable = null;
        _usernameError = null;
        _isCheckingUsername = false;
      });
      return;
    }
    setState(() {
      _isCheckingUsername = true;
      _usernameAvailable = null;
      _usernameError = null;
    });
    _usernameCheckTimer = Timer(const Duration(milliseconds: 500), () async {
      final result = await context.read<AuthController>().checkUsername(value);
      if (!mounted) return;
      setState(() {
        _isCheckingUsername = false;
        _usernameAvailable = result['available'] == true;
        _usernameError = _usernameAvailable == true ? null : 'Username taken';
      });
    });
  }

  Future<void> _pickImage() async {
    final picked = await _imagePicker.pickImage(
      source: ImageSource.gallery,
      maxWidth: 1024,
      maxHeight: 1024,
      imageQuality: 85,
    );
    if (picked == null) return;
    setState(() => _isUploadingImage = true);
    final bytes = await picked.readAsBytes();
    final result = await context.read<AuthController>().uploadProfileImage(
      bytes,
    );
    if (!mounted) return;
    setState(() => _isUploadingImage = false);
    if (result['success'] == true) {
      await context.read<AuthController>().applyUser(result['user'] as Profile);
      _showSuccess('Profile photo updated');
    } else {
      _showError(result['message'] as String? ?? 'Upload failed');
    }
  }

  Future<void> _saveSettings() async {
    if (!_formKey.currentState!.validate()) return;
    final account = context.read<AccountController>();
    final auth = context.read<AuthController>();

    final newPassword = _newPasswordController.text;
    final currentPassword = _currentPasswordController.text.isEmpty
        ? null
        : _currentPasswordController.text;
    final email = _emailController.text.trim();
    final emailChanged =
        email.isNotEmpty && email.toLowerCase() != (account.email ?? '').toLowerCase();

    if (newPassword.isNotEmpty && newPassword != _confirmPasswordController.text) {
      setState(() => _saveError = 'New passwords do not match');
      return;
    }
    if (account.hasPassword &&
        (newPassword.isNotEmpty || emailChanged) &&
        currentPassword == null) {
      setState(() => _saveError = 'Enter your current password');
      return;
    }
    if (_usernameController.text.trim() != widget.currentUser.username &&
        _usernameAvailable != true) {
      setState(() => _saveError = 'Please wait for username check to finish');
      return;
    }

    setState(() {
      _isSaving = true;
      _saveError = null;
    });
    try {
      if (newPassword.isNotEmpty) {
        final done = await account.setPassword(
          currentPassword: currentPassword,
          newPassword: newPassword,
        );
        if (!done) return;
      }
      if (emailChanged) {
        final done = await account.changeEmail(
          email,
          currentPassword: currentPassword,
        );
        if (!done) return;
      }
      final result = await auth.updateProfile(
        username: _usernameController.text.trim(),
        fullName: _fullNameController.text.trim(),
      );
      if (result['success'] != true) {
        throw ApiException(0, result['message'] as String? ?? 'Save failed');
      }
      await auth.applyUser(result['user'] as Profile, announceXp: false);
      if (!mounted) return;
      _showSuccess(
        emailChanged
            ? 'Saved. Open the link sent to $email to confirm the new email.'
            : 'Settings saved',
      );
      Navigator.of(context).pop();
    } catch (error) {
      if (mounted) setState(() => _saveError = accountErrorMessage(error));
    } finally {
      if (mounted) setState(() => _isSaving = false);
    }
  }

  Future<void> _link(SignInMethod method) async {
    if (method == SignInMethod.password) {
      setState(() => _addingPassword = true);
      WidgetsBinding.instance.addPostFrameCallback(
        (_) => _newPasswordFocus.requestFocus(),
      );
      _showSuccess('Choose a password, then Save.');
      return;
    }
    try {
      final linked = await context.read<AccountController>().link(method);
      if (linked && mounted) _showSuccess('${method.label} linked');
    } catch (error) {
      if (mounted) _showError(accountErrorMessage(error));
    }
  }

  Future<void> _unlink(SignInMethod method) async {
    final confirmed = await showDialog<bool>(
      context: context,
      builder: (ctx) => AlertDialog(
        title: const Text('Unlink sign-in method?'),
        content: Text('Unlink ${method.label}? You can link it again later.'),
        actions: [
          TextButton(
            onPressed: () => Navigator.pop(ctx, false),
            child: const Text('Cancel'),
          ),
          TextButton(
            onPressed: () => Navigator.pop(ctx, true),
            child: Text(
              'Unlink',
              style: TextStyle(color: Theme.of(ctx).colorScheme.error),
            ),
          ),
        ],
      ),
    );
    if (confirmed != true || !mounted) return;
    try {
      await context.read<AccountController>().unlink(method);
    } catch (error) {
      if (mounted) _showError(accountErrorMessage(error));
    }
  }

  Future<void> _requestDeleteAllData() async {
    final confirmed = await showTypedConfirmDialog(
      context,
      title: 'Delete all data?',
      message:
          'Removes all your sites, fossils, dinosaurs, tools, XP and walked '
          'distance. Your account, profile and friends stay.',
      phrase: 'DELETE DATA',
      actionLabel: 'Delete data',
    );
    if (!confirmed || !mounted) return;
    final auth = context.read<AuthController>();
    final userId = auth.currentUser?.id ?? widget.currentUser.id;
    try {
      await context.read<AccountController>().deleteData();
    } catch (error) {
      if (mounted) _showError(accountErrorMessage(error));
      return;
    }
    await ApiResponseCache.instance.clearForUser(userId);
    if (!mounted) return;

    final isAdmin = auth.currentUser?.isAdmin ?? false;
    context.read<MapController>().onUserChanged(isAdmin: isAdmin);
    context.read<ToolCatalogController>().onUserChanged(isAdmin: isAdmin);
    context.read<FieldDiscoveryCoordinator>().clearForUserChange();
    unawaited(
      context.read<FieldDiscoveryCoordinator>().refreshDiscoverableCache(
        force: true,
      ),
    );
    context.read<SiteCatalogController>().load(force: true);
    context.read<ToolCatalogController>().load(force: true);
    _showSuccess('All data deleted');
  }

  Future<void> _confirmDeleteAccount() async {
    final confirmed = await showTypedConfirmDialog(
      context,
      title: 'Delete account?',
      message:
          'Permanently deletes your account, all your data and your sign-in. '
          'This cannot be undone.',
      phrase: 'DELETE',
      actionLabel: 'Delete account',
    );
    if (!confirmed || !mounted) return;
    try {
      await context.read<AccountController>().deleteAccount();
      if (mounted) Navigator.of(context).pop();
    } catch (error) {
      if (mounted) _showError(accountErrorMessage(error));
    }
  }

  void _showSuccess(String message) => AppToast.success(context, message);

  void _showError(String message) => AppToast.error(context, message);
}
