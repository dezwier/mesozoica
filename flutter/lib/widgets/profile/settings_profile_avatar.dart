import 'package:cached_network_image/cached_network_image.dart';
import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import '../../controllers/auth_controller.dart';
import '../../models/profile.dart';
import '../../services/auth_service.dart';

/// The profile photo at the top of the Profile tab; tap to pick a new one.
class SettingsProfileAvatar extends StatelessWidget {
  const SettingsProfileAvatar({
    super.key,
    required this.currentUser,
    required this.isUploading,
    required this.onPick,
  });

  final Profile currentUser;
  final bool isUploading;
  final VoidCallback onPick;

  static const double _size = 88;

  @override
  Widget build(BuildContext context) {
    final scheme = Theme.of(context).colorScheme;
    final user = context.watch<AuthController>().currentUser ?? currentUser;
    final imageUrl = AuthService.imageUrl(user.profileImage);
    final placeholder = Icon(Icons.person, size: _size, color: scheme.primary);

    return GestureDetector(
      onTap: isUploading ? null : onPick,
      child: Stack(
        children: [
          Container(
            width: _size,
            height: _size,
            decoration: BoxDecoration(
              shape: BoxShape.circle,
              color: scheme.primaryContainer,
            ),
            child: isUploading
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
