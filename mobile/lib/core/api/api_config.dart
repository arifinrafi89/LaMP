import 'package:flutter/foundation.dart';

/// Where the server is, per build (plan 5.8):
/// `flutter build apk --dart-define=LAMP_API_URL=https://lamp-api-k2xf.onrender.com/api/v1`.
///
/// Left unset, web uses `/api/v1` on its own origin (the static site rewrites
/// `/api/*` to the API, plan 2.1) and Android uses the production service.
const _fromBuild = String.fromEnvironment('LAMP_API_URL');

/// Our Render service. Render adds the `-k2xf` suffix because `lamp-api.onrender.com`
/// belongs to someone else: an app built for that host would send sign-in codes and
/// tokens to a stranger's server.
const lampProductionApi = 'https://lamp-api-k2xf.onrender.com/api/v1';

String get lampApiUrl {
  if (_fromBuild.isNotEmpty) return _fromBuild;
  return kIsWeb ? '/api/v1' : lampProductionApi;
}

/// Sent as `X-App-Version`; the server answers 426 below its minimum.
const lampAppVersion = String.fromEnvironment('LAMP_APP_VERSION', defaultValue: '0.1.0+1');
