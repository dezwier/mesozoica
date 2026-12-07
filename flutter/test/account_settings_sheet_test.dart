import 'package:firebase_auth/firebase_auth.dart';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:lfd_account/lfd_account.dart';
import 'package:lfd_settings/lfd_settings.dart';
import 'package:mesozoica/controllers/auth_controller.dart';
import 'package:mesozoica/controllers/field_discovery_coordinator.dart';
import 'package:mesozoica/controllers/map_appearance.dart';
import 'package:mesozoica/controllers/map_controller.dart';
import 'package:mesozoica/controllers/site_catalog_controller.dart';
import 'package:mesozoica/controllers/tool_catalog_controller.dart';
import 'package:mesozoica/models/profile.dart';
import 'package:mesozoica/services/location_service.dart';
import 'package:mesozoica/widgets/profile/account_settings_sheet.dart';
import 'package:mocktail/mocktail.dart';
import 'package:provider/provider.dart';
import 'package:shared_preferences/shared_preferences.dart';

class _Auth extends Mock implements FirebaseAuth {}

class _User extends Mock implements User {}

class _Info extends Mock implements UserInfo {}

class _Flows extends Mock implements ProviderFlows {}

class _AuthController extends Mock implements AuthController {}

class _MapController extends Mock implements MapController {}

class _ToolCatalog extends Mock implements ToolCatalogController {}

class _SiteCatalog extends Mock implements SiteCatalogController {}

class _Discovery extends Mock implements FieldDiscoveryCoordinator {}

final _profile = Profile.fromJson({
  'id': 7,
  'username': 'rex',
  'email': 'rex@example.com',
});

void main() {
  setUpAll(() => registerFallbackValue(SignInMethod.google));

  late _User user;
  late _AuthController auth;
  late AccountController account;
  late _MapController map;
  late _ToolCatalog tools;
  late _SiteCatalog sites;
  late _Discovery discovery;

  void linkedTo(List<SignInMethod> methods) {
    final infos = <UserInfo>[];
    for (final method in methods) {
      final info = _Info();
      when(() => info.providerId).thenReturn(method.providerId);
      infos.add(info);
    }
    when(() => user.providerData).thenReturn(infos);
  }

  setUp(() {
    SharedPreferences.setMockInitialValues({});
    final firebase = _Auth();
    final flows = _Flows();
    user = _User();
    when(() => firebase.userChanges()).thenAnswer((_) => const Stream.empty());
    when(() => firebase.currentUser).thenReturn(user);
    when(() => user.email).thenReturn('rex@example.com');
    when(() => flows.isAvailable(any())).thenAnswer((_) async => true);

    auth = _AuthController();
    when(() => auth.currentUser).thenReturn(_profile);
    when(() => auth.deleteData()).thenAnswer((_) async {});
    account = AccountController(
      backend: auth,
      methods: {SignInMethod.password, SignInMethod.google, SignInMethod.apple},
      auth: firebase,
      flows: flows,
    );

    map = _MapController();
    tools = _ToolCatalog();
    sites = _SiteCatalog();
    discovery = _Discovery();
    when(
      () => discovery.refreshDiscoverableCache(force: any(named: 'force')),
    ).thenAnswer((_) async {});
    when(() => sites.load(force: any(named: 'force'))).thenAnswer((_) async {});
    when(() => tools.load(force: any(named: 'force'))).thenAnswer((_) async {});
  });

  Future<void> pumpSheet(WidgetTester tester) async {
    tester.view.physicalSize = const Size(800, 2400);
    tester.view.devicePixelRatio = 1;
    addTearDown(tester.view.reset);
    await tester.pumpWidget(
      MultiProvider(
        providers: [
          ChangeNotifierProvider<AuthController>.value(value: auth),
          ChangeNotifierProvider<AccountController>.value(value: account),
          ChangeNotifierProvider<MapController>.value(value: map),
          ChangeNotifierProvider<ToolCatalogController>.value(value: tools),
          ChangeNotifierProvider<SiteCatalogController>.value(value: sites),
          ChangeNotifierProvider<FieldDiscoveryCoordinator>.value(
            value: discovery,
          ),
          ChangeNotifierProvider(
            create: (_) => MapAppearance(AppSettings.fixed()),
          ),
          ChangeNotifierProvider(create: (_) => LocationService()),
        ],
        child: MaterialApp(
          home: Scaffold(body: AccountSettingsSheet(currentUser: _profile)),
        ),
      ),
    );
    await tester.pumpAndSettle();
  }

  Future<void> openTab(WidgetTester tester, String tab) async {
    await tester.tap(find.widgetWithText(Tab, tab));
    await tester.pumpAndSettle();
  }

  testWidgets(
    'Account tab: an Apple-only account sees no email or password until Add '
    '(App Store guideline 4)',
    (tester) async {
      linkedTo([SignInMethod.apple]);
      await pumpSheet(tester);
      await openTab(tester, 'Account');

      expect(find.byType(AccountTab), findsOneWidget);
      expect(find.text('Email'), findsNothing);
      expect(find.text('New password'), findsNothing);
      expect(find.text('Sign-in methods'), findsOneWidget);
      expect(find.text('Delete data'), findsOneWidget);
      // App Store 5.1.1(v): deleting the account is in the Account tab, for every account.
      expect(find.text('Delete account'), findsOneWidget);
      // Each Account section saves itself; Save is the Profile tab's.
      expect(find.text('Save'), findsNothing);

      await tester.tap(find.text('Add'));
      await tester.pumpAndSettle();
      expect(find.text('Email'), findsWidgets);
      expect(find.text('New password'), findsOneWidget);
    },
  );

  testWidgets(
    'Account tab: an account with a password sees email and password',
    (tester) async {
      linkedTo([SignInMethod.password]);
      await pumpSheet(tester);
      await openTab(tester, 'Account');

      expect(find.text('rex@example.com'), findsOneWidget);
      expect(find.text('Change password'), findsOneWidget);
    },
  );

  testWidgets('Profile tab has the username, full name and Save', (
    tester,
  ) async {
    linkedTo([SignInMethod.password]);
    await pumpSheet(tester);
    await openTab(tester, 'Profile');

    expect(find.byType(ProfileTab), findsOneWidget);
    expect(find.text('rex'), findsOneWidget);
    expect(find.text('Save'), findsOneWidget);
  });

  testWidgets(
    'Delete data clears the caches and reloads the map, discovery and catalogs',
    (tester) async {
      SharedPreferences.setMockInitialValues({
        'api_cache_sites_7': '{}',
        'api_cache_sites_8': '{}',
      });
      linkedTo([SignInMethod.password]);
      await pumpSheet(tester);
      await openTab(tester, 'Account');

      await tester.tap(find.text('Delete data'));
      await tester.pumpAndSettle();
      await tester.enterText(find.byType(TextField).last, 'DELETE DATA');
      await tester.pumpAndSettle();
      await tester.tap(find.text('Delete'));
      await tester.pumpAndSettle();

      verify(() => auth.deleteData()).called(1);
      verify(() => map.onUserChanged(isAdmin: false)).called(1);
      verify(() => tools.onUserChanged(isAdmin: false)).called(1);
      verify(() => discovery.clearForUserChange()).called(1);
      verify(() => discovery.refreshDiscoverableCache(force: true)).called(1);
      verify(() => sites.load(force: true)).called(1);
      verify(() => tools.load(force: true)).called(1);
      final prefs = await SharedPreferences.getInstance();
      expect(prefs.getKeys(), {'api_cache_sites_8'});
      expect(find.text('Your data was deleted.'), findsOneWidget);
    },
  );
}
