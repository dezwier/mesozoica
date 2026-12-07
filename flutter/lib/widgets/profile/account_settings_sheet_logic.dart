part of 'account_settings_sheet.dart';

/// The Profile tab's form (username check, photo upload, Save) and the App
/// tab's Delete account for [AccountSettingsSheet]. The Account tab is
/// `AccountTab` from lfd_account, which saves each of its sections itself.
/// What the Account tab's Delete data removes.
const _deleteDataBody =
    'Removes all your sites, fossils, dinosaurs, tools, XP and walked '
    'distance. Your account, profile and friends stay.';

mixin _AccountSettingsSheetLogicMixin on State<AccountSettingsSheet> {
  final _fullNameController = TextEditingController();
  final _usernameController = TextEditingController();
  final _imagePicker = ImagePicker();

  Timer? _usernameCheckTimer;
  bool _isCheckingUsername = false;
  bool? _usernameAvailable;
  String? _usernameError;
  bool _isSaving = false;
  String? _saveError;
  bool _isUploadingImage = false;

  void _initLogicMixin() {
    _fullNameController.text = widget.currentUser.fullName ?? '';
    _usernameController.text = widget.currentUser.username ?? '';
  }

  void _disposeLogicMixin() {
    _usernameCheckTimer?.cancel();
    _fullNameController.dispose();
    _usernameController.dispose();
  }

  Widget? _usernameSuffix() {
    if (_isCheckingUsername) {
      return const Padding(
        padding: EdgeInsets.all(12),
        child: SizedBox(
          width: 20,
          height: 20,
          child: CircularProgressIndicator(strokeWidth: 2),
        ),
      );
    }
    return switch (_usernameAvailable) {
      true => const Icon(Icons.check_circle, color: Colors.green),
      false => const Icon(Icons.cancel, color: Colors.red),
      null => null,
    };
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
    if (!mounted) return;
    final result = await context.read<AuthController>().uploadProfileImage(
      bytes,
    );
    if (!mounted) return;
    setState(() => _isUploadingImage = false);
    if (result['success'] == true) {
      await context.read<AuthController>().applyUser(result['user'] as Profile);
      if (mounted) _showMessage('Profile photo updated', error: false);
    } else {
      _showMessage(
        result['message'] as String? ?? 'Upload failed',
        error: true,
      );
    }
  }

  /// Saves the Profile tab: username and full name.
  Future<void> _saveSettings() async {
    final auth = context.read<AuthController>();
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
      final result = await auth.updateProfile(
        username: _usernameController.text.trim(),
        fullName: _fullNameController.text.trim(),
      );
      if (result['success'] != true) {
        throw ApiException(0, result['message'] as String? ?? 'Save failed');
      }
      await auth.applyUser(result['user'] as Profile, announceXp: false);
      if (!mounted) return;
      _showMessage('Profile saved', error: false);
      Navigator.of(context).pop();
    } catch (error) {
      if (mounted) setState(() => _saveError = accountErrorMessage(error));
    } finally {
      if (mounted) setState(() => _isSaving = false);
    }
  }

  /// The App tab's Delete account; the Account tab has its own.
  Future<void> _confirmDeleteAccount() async {
    final confirmed = await confirmTyped(
      context,
      title: 'Delete account?',
      body:
          'Permanently deletes your account, all your data and your sign-in. '
          'This cannot be undone.',
      phrase: 'DELETE',
    );
    if (!confirmed || !mounted) return;
    try {
      await context.read<AccountController>().deleteAccount();
      if (mounted) Navigator.of(context).pop();
    } catch (error) {
      if (mounted) _showMessage(accountErrorMessage(error), error: true);
    }
  }

  void _showMessage(String message, {required bool error}) {
    if (!mounted) return;
    error
        ? AppToast.error(context, message)
        : AppToast.success(context, message);
  }
}
