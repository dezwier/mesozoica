import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:lfd_account/lfd_account.dart';
import 'package:mesozoica/models/profile.dart';
import 'package:mesozoica/models/user_list_entry.dart';
import 'package:mesozoica/widgets/map/puck_avatar.dart';
import 'package:mesozoica/widgets/profile/user_list_item.dart';

void main() {
  test('Profile keeps the avatar id through JSON and copyWith', () {
    final profile = Profile.fromJson({
      'id': 7,
      'username': 'rex',
      'display_name': 'Rex',
      'avatar': 'a07',
    });
    expect(profile.avatar, 'a07');
    expect(Profile.fromJson(profile.toJson()).avatar, 'a07');
    expect(profile.copyWith(avatar: 'a12').avatar, 'a12');
    // A user stored before avatars existed draws the fallback for its id.
    expect(Profile.fromJson({'id': 7, 'display_name': 'Rex'}).avatar, isNull);
  });

  test('UserListEntry reads the avatar', () {
    final entry = UserListEntry.fromJson({
      'id': 3,
      'username': 'ada',
      'display_name': 'Ada',
      'avatar': 'a24',
    });
    expect(entry.avatar, 'a24');
  });

  testWidgets('a user row shows the shared avatar', (tester) async {
    await tester.pumpWidget(
      MaterialApp(
        home: Scaffold(
          body: UserListItem(
            entry: const UserListEntry(
              id: 3,
              username: 'ada',
              displayName: 'Ada',
              avatar: 'a05',
            ),
            onTap: () {},
          ),
        ),
      ),
    );
    final avatar = tester.widget<LfdAvatar>(find.byType(LfdAvatar));
    expect(avatar.id, 'a05');
    expect(avatar.seed, 3);
  });

  test('the location puck renders the avatar to an image', () async {
    final image = await renderAvatarImage('a03', dim: 64);
    expect((image.width, image.height), (64, 64));
    image.dispose();
  });
}
