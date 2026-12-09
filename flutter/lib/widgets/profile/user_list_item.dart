import 'package:flutter/material.dart';
import 'package:lfd_account/lfd_account.dart';

import '../../models/user_list_entry.dart';

/// User row for community section cards (Archipelago layout).
class UserListItem extends StatelessWidget {
  const UserListItem({super.key, required this.entry, required this.onTap});

  final UserListEntry entry;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    final displayName = entry.fullName?.isNotEmpty == true
        ? entry.fullName!
        : entry.displayName;

    return InkWell(
      onTap: onTap,
      child: Padding(
        padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 12),
        child: Row(
          children: [
            LfdAvatar(id: entry.avatar, seed: entry.id, size: 35),
            const SizedBox(width: 12),
            Expanded(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(
                    displayName,
                    style: Theme.of(context).textTheme.titleMedium?.copyWith(
                      fontWeight: FontWeight.w500,
                    ),
                    overflow: TextOverflow.ellipsis,
                  ),
                  Text(
                    '@${entry.username}',
                    style: Theme.of(context).textTheme.bodySmall?.copyWith(
                      color: Theme.of(
                        context,
                      ).colorScheme.onSurface.withValues(alpha: 0.6),
                    ),
                  ),
                ],
              ),
            ),
          ],
        ),
      ),
    );
  }
}
