import 'package:cached_network_image/cached_network_image.dart';
import 'package:flutter/material.dart';
import 'package:image_picker/image_picker.dart';
import 'package:lfd_account/lfd_account.dart';
import 'package:provider/provider.dart';

import '../../controllers/auth_controller.dart';
import '../../models/profile.dart';
import '../../services/auth_service.dart';

/// The profile photo at the top of the Profile tab; tap to pick and upload a
/// new one.
class SettingsProfileAvatar extends StatefulWidget {
  const SettingsProfileAvatar({
    super.key,
    required this.currentUser,
    required this.onMessage,
  });

  final Profile currentUser;
  final void Function(String message, {required bool error}) onMessage;

  @override
  State<SettingsProfileAvatar> createState() => _SettingsProfileAvatarState();
}

class _SettingsProfileAvatarState extends State<SettingsProfileAvatar> {
  static const double _size = 88;
  final _imagePicker = ImagePicker();
  bool _isUploading = false;

  Future<void> _pick() async {
    final picked = await _imagePicker.pickImage(
      source: ImageSource.gallery,
      maxWidth: 1024,
      maxHeight: 1024,
      imageQuality: 85,
    );
    if (picked == null || !mounted) return;
    final auth = context.read<AuthController>();
    setState(() => _isUploading = true);
    try {
      await auth.uploadProfileImage(await picked.readAsBytes());
      widget.onMessage('Profile photo updated', error: false);
    } catch (error) {
      widget.onMessage(accountErrorMessage(error, failed: 'Upload failed'), error: true);
    } finally {
      if (mounted) setState(() => _isUploading = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final scheme = Theme.of(context).colorScheme;
    final user =
        context.watch<AuthController>().currentUser ?? widget.currentUser;
    final imageUrl = AuthService.imageUrl(user.profileImage);
    final placeholder = Icon(Icons.person, size: _size, color: scheme.primary);

    return GestureDetector(
      onTap: _isUploading ? null : _pick,
      child: Stack(
        children: [
          Container(
            width: _size,
            height: _size,
            decoration: BoxDecoration(
              shape: BoxShape.circle,
              color: scheme.primaryContainer,
            ),
            child: _isUploading
                ? Padding(
                    padding: const EdgeInsets.all(28),
                    child: CircularProgressIndicator(
                      strokeWidth: 2,
                      valueColor: AlwaysStoppedAnimation<Color>(scheme.primary),
                    ),
                  )
                : imageUrl.isNotEmpty
                ? ClipOval(
                    child: CachedNetworkImage(
                      imageUrl: imageUrl,
                      width: _size,
                      height: _size,
                      fit: BoxFit.cover,
                      errorWidget: (context, url, error) => placeholder,
                    ),
                  )
                : placeholder,
          ),
          Positioned(
            right: 0,
            bottom: 0,
            child: CircleAvatar(
              radius: 14,
              backgroundColor: scheme.primary,
              child: Icon(Icons.edit, size: 16, color: scheme.onPrimary),
            ),
          ),
        ],
      ),
    );
  }
}
