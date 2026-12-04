import 'package:lfd_account/lfd_account.dart';
import 'package:provider/provider.dart';
import 'package:provider/single_child_widget.dart';

import '../../controllers/auth_controller.dart';
import '../../controllers/walk_distance_controller.dart';

List<SingleChildWidget> buildProfileProviders() => [
  ChangeNotifierProvider(create: (_) => AuthController()..initialize()),
  // Sign-in, linking, password, email and deletion (learnfromdata
  // shared/account). AuthController is its backend.
  ChangeNotifierProvider(
    create: (context) => AccountController(
      backend: context.read<AuthController>(),
      methods: const {
        SignInMethod.password,
        SignInMethod.google,
        SignInMethod.apple,
      },
      googleServerClientId: const String.fromEnvironment('GOOGLE_WEB_CLIENT_ID'),
    ),
  ),
  ChangeNotifierProvider(create: (_) => WalkDistanceController()),
];
