part of 'community_drawer.dart';

void showUserProfileSheet(
  BuildContext context,
  int userId, {
  bool showFriendRequestActions = false,
}) {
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
      childBuilder: (scrollController) => UserProfileDrawer(
        userId: userId,
        scrollController: scrollController,
        showFriendRequestActions: showFriendRequestActions,
      ),
    ),
  );
}

class UserProfileDrawer extends StatefulWidget {
  const UserProfileDrawer({
    super.key,
    required this.userId,
    this.scrollController,
    this.showFriendRequestActions = false,
  });

  final int userId;
  final ScrollController? scrollController;
  final bool showFriendRequestActions;

  @override
  State<UserProfileDrawer> createState() => _UserProfileDrawerState();
}

class _UserProfileDrawerState extends State<UserProfileDrawer> {
  final _profileService = ProfileService();
  late final RelationshipController _relationship = RelationshipController(
    api: UserRelationshipService().api,
    userId: widget.userId,
    userName: 'this user',
    onChanged: (_) => _refreshNotifications(),
  );

  bool _loading = true;
  String? _error;
  Profile? _profile;

  @override
  void initState() {
    super.initState();
    _relationship.addListener(_onRelationshipChanged);
    _load();
  }

  @override
  void dispose() {
    _relationship.removeListener(_onRelationshipChanged);
    _relationship.dispose();
    super.dispose();
  }

  void _onRelationshipChanged() {
    if (mounted) setState(() {});
  }

  int? get _currentUserId => context.read<AuthController>().currentUser?.id;

  Future<void> _load() async {
    setState(() {
      _loading = true;
      _error = null;
    });
    try {
      final isSelf = _currentUserId == widget.userId;
      final profile = await _profileService.loadPublicProfile(widget.userId);
      _relationship.userName = profile.displayName;
      if (isSelf) {
        _relationship.set(Relationship(targetUserId: widget.userId, type: 'self'));
      } else {
        await _relationship.load();
      }
      if (!mounted) return;
      setState(() => _profile = profile);
    } catch (error) {
      if (!mounted) return;
      setState(() => _error = error.toString());
    } finally {
      if (mounted) setState(() => _loading = false);
    }
  }

  bool get _showIncomingFriendRequestActions =>
      widget.showFriendRequestActions &&
      _relationship.showRequestBar(whileLoading: true);

  Future<void> _refreshNotifications() async {
    final userId = _currentUserId;
    if (userId == null || !mounted) return;
    await context.read<NotificationController>().refreshInBackground(
      authenticatedUserId: userId,
    );
  }

  @override
  Widget build(BuildContext context) {
    return LayoutBuilder(
      builder: (context, constraints) {
        final height = widget.scrollController != null
            ? constraints.maxHeight
            : MediaQuery.of(context).size.height *
                  DrawerSheetSizes.initialChildSize;

        return Container(
          height: height,
          decoration: BoxDecoration(
            color: Theme.of(context).colorScheme.surface,
            borderRadius: const BorderRadius.vertical(top: Radius.circular(20)),
          ),
          child: Column(
            children: [
              const SizedBox(height: 12),
              Container(
                width: 40,
                height: 4,
                decoration: BoxDecoration(
                  color: Theme.of(
                    context,
                  ).colorScheme.onSurface.withValues(alpha: 0.3),
                  borderRadius: BorderRadius.circular(2),
                ),
              ),
              Expanded(child: _buildBody(context)),
            ],
          ),
        );
      },
    );
  }

  Widget _buildBody(BuildContext context) {
    if (_loading) {
      return const Center(child: CircularProgressIndicator());
    }
    if (_error != null) {
      return Center(child: Text(_error!));
    }
    if (_profile == null) {
      return const Center(child: Text('Profile unavailable'));
    }

    return ListView(
      controller: widget.scrollController,
      padding: const EdgeInsets.fromLTRB(16, 8, 16, 24),
      children: [
        if (_showIncomingFriendRequestActions)
          Padding(
            padding: const EdgeInsets.only(bottom: 10),
            child: FriendRequestBar(
              controller: _relationship,
              onDeclined: () => Navigator.of(context).pop(),
            ),
          ),
        ProfileContent(
          profile: _profile!,
          headerActions: _relationship.hasPrimary
              ? IconButton(
                  onPressed: _relationship.busy
                      ? null
                      : () => _relationship.primary(context),
                  icon: _relationship.busy
                      ? const SizedBox(
                          width: 18,
                          height: 18,
                          child: CircularProgressIndicator(strokeWidth: 2),
                        )
                      : Icon(_relationship.icon),
                )
              : null,
        ),
      ],
    );
  }
}
