// PLACEHOLDER — replace this whole file by running:
//   flutterfire configure
// after you create your Firebase project (see docs/SETUP_URDU.md step 3).
//
// Until you do, fill the android values below from your Firebase project
// settings (Project settings > General > Your apps > Android).
import 'package:firebase_core/firebase_core.dart' show FirebaseOptions;
import 'package:flutter/foundation.dart'
    show defaultTargetPlatform, TargetPlatform, kIsWeb;

class DefaultFirebaseOptions {
  static FirebaseOptions get currentPlatform {
    if (kIsWeb) return web;
    switch (defaultTargetPlatform) {
      case TargetPlatform.android:
        return android;
      case TargetPlatform.iOS:
        return ios;
      default:
        throw UnsupportedError(
          'This build targets Android only. '
          'Run `flutterfire configure` to add other platforms.',
        );
    }
  }

  static const FirebaseOptions web = FirebaseOptions(
    apiKey: 'AIzaSyCLd6r-LAaaZgHSytWFS19sDLC13O5U5nQ',
    appId: '1:118580688823:web:b1af252812d19deeaa1a32',
    messagingSenderId: '118580688823',
    projectId: 'lk-ea-bot',
    authDomain: 'lk-ea-bot.firebaseapp.com',
    storageBucket: 'lk-ea-bot.firebasestorage.app',
  );

  static const FirebaseOptions android = FirebaseOptions(
    apiKey: 'AIzaSyCeLUU37pZrwydlqqfS-zNnDqqg80VOCl0',
    appId: '1:118580688823:android:01e3e59a63d0eaeeaa1a32',
    messagingSenderId: '118580688823',
    projectId: 'lk-ea-bot',
    storageBucket: 'lk-ea-bot.firebasestorage.app',
  );

  static const FirebaseOptions ios = FirebaseOptions(
    apiKey: 'AIzaSyBHbq7Is9o2mtGz2eHqyBX-E5XvDkagQnc',
    appId: '1:118580688823:ios:e2a43445fc65cdfeaa1a32',
    messagingSenderId: '118580688823',
    projectId: 'lk-ea-bot',
    storageBucket: 'lk-ea-bot.firebasestorage.app',
    iosBundleId: 'com.lkeabot.lkEaBot',
  );
}
