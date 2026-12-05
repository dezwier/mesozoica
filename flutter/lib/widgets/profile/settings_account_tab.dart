import 'package:flutter/material.dart';
import 'package:lfd_settings/lfd_settings.dart';

import '../../models/profile.dart';

class SettingsAccountTab extends StatelessWidget {
  const SettingsAccountTab({
    super.key,
    required this.currentUser,
    required this.scrollController,
    required this.emailController,
    required this.currentPasswordController,
    required this.newPasswordController,
    required this.confirmPasswordController,
    required this.emailValidator,
    required this.newPasswordValidator,
    required this.confirmPasswordValidator,
    required this.linkedAccountRows,
    required this.hasPassword,
    required this.showCredentialFields,
    required this.onRequestDeleteAccount,
    required this.onRequestDeleteAllData,
    this.newPasswordFocusNode,
  });

  final Profile currentUser;
  final ScrollController? scrollController;
  final TextEditingController emailController;
  final TextEditingController currentPasswordController;
  final TextEditingController newPasswordController;
  final TextEditingController confirmPasswordController;
  final String? Function(String?) emailValidator;
  final String? Function(String?) newPasswordValidator;
  final String? Function(String?) confirmPasswordValidator;
  final List<Widget> linkedAccountRows;

  /// Firebase has a password for this account: changing it (or the email)
  /// asks for the current one. Without one, the fields below add a password.
  final bool hasPassword;

  /// False for Google- or Apple-only accounts until they link a password.
  final bool showCredentialFields;
  final VoidCallback onRequestDeleteAccount;
  final VoidCallback onRequestDeleteAllData;
  final FocusNode? newPasswordFocusNode;

  @override
  Widget build(BuildContext context) {
    const isFree = true;
    final theme = Theme.of(context);
    final heading = theme.textTheme.titleMedium?.copyWith(
      fontWeight: FontWeight.bold,
    );

    Widget field(
      TextEditingController controller,
      String label, {
      bool obscure = true,
      String? Function(String?)? validator,
      FocusNode? focusNode,
      TextInputType? keyboardType,
    }) => Padding(
      padding: const EdgeInsets.only(bottom: 16),
      child: TextFormField(
        controller: controller,
        focusNode: focusNode,
        decoration: SettingsFormStyles.fieldDecoration(
          context,
          labelText: label,
        ),
        obscureText: obscure,
        keyboardType: keyboardType,
        validator: validator,
      ),
    );

    Widget dangerButton(IconData icon, String label, VoidCallback onPressed) =>
        SizedBox(
          width: double.infinity,
          child: FilledButton.icon(
            onPressed: onPressed,
            icon: Icon(icon),
            label: Text(label),
            style: FilledButton.styleFrom(
              backgroundColor: theme.colorScheme.error,
              foregroundColor: theme.colorScheme.onError,
              padding: const EdgeInsets.symmetric(vertical: 14),
              shape: RoundedRectangleBorder(
                borderRadius: BorderRadius.circular(12),
              ),
            ),
          ),
        );

    return SingleChildScrollView(
      controller: scrollController,
      padding: const EdgeInsets.symmetric(horizontal: 16),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          const SizedBox(height: 24),
          if (showCredentialFields) ...[
            Text('Email', style: heading),
            const SizedBox(height: 16),
            field(
              emailController,
              'Email',
              obscure: false,
              keyboardType: TextInputType.emailAddress,
              validator: emailValidator,
            ),
            Text(hasPassword ? 'Password' : 'Add a password', style: heading),
            const SizedBox(height: 16),
            if (hasPassword)
              field(currentPasswordController, 'Current password'),
            field(
              newPasswordController,
              'New password',
              validator: newPasswordValidator,
              focusNode: newPasswordFocusNode,
            ),
            field(
              confirmPasswordController,
              'Confirm new password',
              validator: confirmPasswordValidator,
            ),
            const SizedBox(height: 8),
          ],
          Text('Sign-in methods', style: heading),
          const SizedBox(height: 8),
          ...linkedAccountRows,
          const SizedBox(height: 22),
          Text('Subscription status', style: heading),
          const SizedBox(height: 12),
          Row(
            children: [
              if (isFree) ...[
                const Expanded(
                  child: _SubscriptionChip(
                    label: 'Free',
                    isSelected: true,
                    icon: Icons.person_outline,
                  ),
                ),
                const SizedBox(width: 12),
              ],
              const Expanded(
                child: _SubscriptionChip(
                  label: 'Premium',
                  isSelected: false,
                  icon: Icons.workspace_premium,
                ),
              ),
            ],
          ),
          const SizedBox(height: 28),
          Text(
            'Danger zone',
            style: heading?.copyWith(color: theme.colorScheme.error),
          ),
          const SizedBox(height: 12),
          dangerButton(Icons.delete_sweep, 'Delete data', onRequestDeleteAllData),
          const SizedBox(height: 12),
          dangerButton(
            Icons.delete_forever,
            'Delete account',
            onRequestDeleteAccount,
          ),
          SizedBox(height: MediaQuery.of(context).padding.bottom + 24),
        ],
      ),
    );
  }
}

class _SubscriptionChip extends StatelessWidget {
  const _SubscriptionChip({
    required this.label,
    required this.isSelected,
    required this.icon,
  });

  final String label;
  final bool isSelected;
  final IconData icon;

  @override
  Widget build(BuildContext context) {
    final primary = Theme.of(context).colorScheme.primary;
    final surface = Theme.of(context).colorScheme.surface;
    final outline = Theme.of(context).colorScheme.outline;

    return Container(
      padding: const EdgeInsets.symmetric(vertical: 12, horizontal: 14),
      decoration: BoxDecoration(
        color: isSelected ? primary.withValues(alpha: 0.12) : surface,
        borderRadius: BorderRadius.circular(12),
        border: Border.all(
          color: isSelected ? primary : outline.withValues(alpha: 0.3),
          width: isSelected ? 1.5 : 1,
        ),
      ),
      child: Row(
        mainAxisAlignment: MainAxisAlignment.center,
        children: [
          Icon(icon, size: 20, color: isSelected ? primary : outline),
          const SizedBox(width: 8),
          Text(
            label,
            style: Theme.of(context).textTheme.titleSmall?.copyWith(
              fontWeight: isSelected ? FontWeight.w600 : FontWeight.w500,
              color: isSelected ? primary : outline,
            ),
          ),
        ],
      ),
    );
  }
}
