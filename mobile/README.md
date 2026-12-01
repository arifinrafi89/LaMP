# lamp_shop

A new Flutter project.

## Getting Started

This project is a starting point for a Flutter application.

A few resources to get you started if this is your first Flutter project:

- [Learn Flutter](https://docs.flutter.dev/get-started/learn-flutter)
- [Write your first Flutter app](https://docs.flutter.dev/get-started/codelab)
- [Flutter learning resources](https://docs.flutter.dev/reference/learning-resources)

For help getting started with Flutter development, view the
[online documentation](https://docs.flutter.dev/), which offers tutorials,
samples, guidance on mobile development, and a full API reference.

## Signed release APK (plan Y4.2)

Needs Flutter 3.50.1 (Dart 3.14), the same as CI.

1. Put `android/key.properties` next to `android/build.gradle.kts`. It is git-ignored; never commit it or the keystore.

   ```properties
   storeFile=C:/path/to/lamp-upload.jks
   storePassword=...
   keyAlias=lamp-upload
   keyPassword=...
   ```

2. Build:

   ```
   flutter build apk --release --dart-define=LAMP_API_URL=https://lamp-api-k2xf.onrender.com/api/v1
   ```

3. Check the signature (Android SDK build-tools):

   ```
   apksigner verify --print-certs build/app/outputs/flutter-apk/app-release.apk
   ```

   The signer must be `CN=LaMP, O=IUT_GrandHackAuto, C=BD`, certificate SHA-256 `90961de9…af29d1c`.

Without `key.properties`, a release build is signed with the debug key, so `flutter run --release` and CI still work. Such an APK can't replace one signed with the upload key on a phone, and it can't go to Play.

The keystore and its password are kept by Ishmam, outside the repo, and go into GitHub secrets for a CI release build. If the key is lost, the app can't be updated under the same signature.
