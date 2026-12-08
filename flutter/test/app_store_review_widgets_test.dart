import 'package:firebase_auth/firebase_auth.dart';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:lfd_account/lfd_account.dart';
import 'package:lfd_settings/lfd_settings.dart';
import 'package:mesozoica/controllers/map_appearance.dart';
import 'package:mesozoica/services/location_service.dart';
import 'package:mesozoica/widgets/profile/settings_app_tab.dart';
import 'package:mocktail/mocktail.dart';
import 'package:provider/provider.dart';
import 'package:shared_preferences/shared_preferences.dart';

class _Auth extends Mock implements FirebaseAuth {}

class _Flows extends Mock implements ProviderFlows {}

class _Backend extends Mock implements AccountBackend {}

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();

  setUp(() {
    SharedPreferences.setMockInitialValues({});
  });

  testWidgets('auth screen uses official Sign in with Apple label', (
    tester,
  ) async {
    registerFallbackValue(SignInMethod.google);
    final firebase = _Auth();
    final flows = _Flows();
    when(() => firebase.userChanges()).thenAnswer((_) => const Stream.empty());
    when(() => flows.isAvailable(any())).thenAnswer((_) async => true);
    final account = AccountController(
      backend: _Backend(),
      methods: {SignInMethod.password, SignInMethod.google, SignInMethod.apple},
      auth: firebase,
      flows: flows,
    );

    // As the profile screen shows it: Apple's own button, Google under it.
    await tester.pumpWidget(
      MaterialApp(
        home: Scaffold(
          body: SizedBox(
            height: 800,
            child: SignInView(
              account: account,
              socialButtons: SocialButtons.stacked,
            ),
          ),
        ),
      ),
    );
    await tester.pumpAndSettle();
    await tester.pump();

    expect(find.text('Sign in with Apple'), findsOneWidget);
    expect(find.text('Google'), findsOneWidget);
    expect(find.text('Apple'), findsNothing);
  });

  testWidgets(
    'App settings tab: background location only when switched on, the deletion policy link',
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
            home: Scaffold(body: const SettingsAppTab()),
          ),
        ),
      );
      await tester.pump();

      expect(
        find.text('Background location'),
        kBackgroundLocationEnabled ? findsOneWidget : findsNothing,
      );
      expect(find.text('Explore in background'), findsNothing);
      expect(find.text('Account deletion policy'), findsOneWidget);
    },
  );

  // Guideline 4 in the Account tab (no email or password for an Apple-only
  // account until it adds a password): account_settings_sheet_test.dart.
}
