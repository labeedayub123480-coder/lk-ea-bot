import 'package:flutter/material.dart';
import 'package:firebase_core/firebase_core.dart';
import 'package:firebase_auth/firebase_auth.dart';

import 'theme.dart';
import 'config.dart';
import 'firebase_options.dart';
import 'services/auth_service.dart';
import 'services/firestore_service.dart';
import 'models/app_user.dart';
import 'screens/auth/login_screen.dart';
import 'screens/member/member_shell.dart';
import 'screens/owner/owner_shell.dart';

Future<void> main() async {
  WidgetsFlutterBinding.ensureInitialized();
  await Firebase.initializeApp(
    options: DefaultFirebaseOptions.currentPlatform,
  );
  runApp(const LkEaBotApp());
}

class LkEaBotApp extends StatelessWidget {
  const LkEaBotApp({super.key});

  @override
  Widget build(BuildContext context) {
    return MaterialApp(
      title: AppConfig.appName,
      debugShowCheckedModeBanner: false,
      theme: buildAppTheme(),
      home: const AuthGate(),
    );
  }
}

/// Routes the user to the right place:
///  - not signed in        -> Login
///  - signed in + owner UID -> Owner shell (admin + everything)
///  - signed in member      -> Member shell (dashboard, gated by plan)
class AuthGate extends StatelessWidget {
  const AuthGate({super.key});

  @override
  Widget build(BuildContext context) {
    final auth = AuthService();
    return StreamBuilder<User?>(
      stream: auth.authState(),
      builder: (context, snap) {
        if (snap.connectionState == ConnectionState.waiting) {
          return const _Splash();
        }
        final user = snap.data;
        if (user == null) return const LoginScreen();

        // Owner goes straight to the admin shell.
        if (user.uid == AppConfig.ownerUid) {
          return const OwnerShell();
        }

        // Member: load their profile so we can gate by membership.
        return StreamBuilder<AppUser?>(
          stream: FirestoreService().watchUser(user.uid),
          builder: (context, usnap) {
            if (!usnap.hasData && usnap.connectionState == ConnectionState.waiting) {
              return const _Splash();
            }
            final appUser = usnap.data;
            if (appUser == null) return const _Splash();
            return MemberShell(user: appUser);
          },
        );
      },
    );
  }
}

class _Splash extends StatelessWidget {
  const _Splash();
  @override
  Widget build(BuildContext context) {
    return Scaffold(
      body: Container(
        decoration: const BoxDecoration(gradient: kBrandGradient),
        child: Center(
          child: Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              const Icon(Icons.auto_graph, size: 64, color: AppColors.gold),
              const SizedBox(height: 16),
              Text(AppConfig.appName,
                  style: const TextStyle(
                      fontSize: 24,
                      fontWeight: FontWeight.w800,
                      letterSpacing: 1.5)),
              const SizedBox(height: 6),
              const Text(AppConfig.tagline,
                  style: TextStyle(color: AppColors.textMid)),
              const SizedBox(height: 28),
              const SizedBox(
                width: 24,
                height: 24,
                child: CircularProgressIndicator(
                    strokeWidth: 2, color: AppColors.cyan),
              ),
            ],
          ),
        ),
      ),
    );
  }
}
