import 'package:lfd_account/lfd_account.dart';
import 'package:provider/provider.dart';
import 'package:provider/single_child_widget.dart';

import '../../config/app_config.dart';
import '../../controllers/auth_controller.dart';
import '../../controllers/walk_distance_controller.dart';

/// OAuth web client of the mesozoica-f7ea0 Firebase project (public; client_type 3
/// in google-services.json). Google sign-in on Android needs it.
const _googleWebClientId = String.fromEnvironment(
  'GOOGLE_WEB_CLIENT_ID',
  defaultValue:
      '349946200961-sfdq9s9n5bsjs98viphcgsurgmh9ka5f.apps.googleusercontent.com',
);

List<SingleChildWidget> buildProfileProviders() => [
  ChangeNotifierProvider(create: (_) => AuthController()..initialize()),
  // Sign-in, linking, password, email and deletion (learnfromdata
  // shared/account). AuthController is its backend.
  ChangeNotifierProvider(
    create: (context) => AccountController(
      backend: context.read<AuthController>(),
      // Apple needs a paid Apple Developer team (AppConfig); without it the
      // sign-in screen and the Account tab leave it out.
      methods: const {
        SignInMethod.password,
        SignInMethod.google,
        if (AppConfig.enableAppleSignIn) SignInMethod.apple,
      },
      googleServerClientId: _googleWebClientId,
    ),
  ),
  ChangeNotifierProvider(create: (_) => WalkDistanceController()),
];
