import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:lfd_settings/lfd_settings.dart';
import 'package:mesozoica/controllers/map_appearance.dart';
import 'package:mesozoica/services/location_service.dart';
import 'package:mesozoica/widgets/profile/auth_view.dart';
import 'package:mesozoica/widgets/profile/settings_app_tab.dart';
import 'package:provider/provider.dart';
import 'package:shared_preferences/shared_preferences.dart';

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();

  setUp(() {
    SharedPreferences.setMockInitialValues({});
  });

  testWidgets('auth screen uses official Sign in with Apple label', (
    tester,
  ) async {
    final username = TextEditingController();
    final password = TextEditingController();
    addTearDown(username.dispose);
    addTearDown(password.dispose);

    await tester.pumpWidget(
      MaterialApp(
        home: Scaffold(
          body: SizedBox(
            height: 800,
            child: AuthView(
              usernameController: username,
              passwordController: password,
              isLoading: false,
              onLogin: () {},
              onSignInWithGoogle: ({bool loginOnly = false}) async {},
              onSignInWithApple: ({bool loginOnly = false}) async {},
            ),
          ),
        ),
      ),
    );
    await tester.pump();

    expect(find.text('Sign in with Apple'), findsOneWidget);
    expect(find.text('Google'), findsOneWidget);
    expect(find.text('Apple'), findsNothing);
  });

  testWidgets(
    'App settings tab shows delete account; background location only when switched on',
    (tester) async {
      await tester.pumpWidget(
        MultiProvider(
          providers: [
            ChangeNotifierProvider(
              create: (_) => MapAppearance(AppSettings.fixed()),
            ),
            ChangeNotifierProvider(create: (_) => LocationService()),
          ],
          child: MaterialApp(
            home: Scaffold(body: SettingsAppTab(onRequestDeleteAccount: () {})),
          ),
        ),
      );
      await tester.pump();

      expect(
        find.text('Background location'),
        kBackgroundLocationEnabled ? findsOneWidget : findsNothing,
      );
      expect(find.text('Explore in background'), findsNothing);
      expect(find.text('Delete account'), findsOneWidget);
      expect(find.text('Account deletion policy'), findsOneWidget);
    },
  );

  // Guideline 4 in the Account tab (no email or password for an Apple-only
  // account until it adds a password): account_settings_sheet_test.dart.
}
