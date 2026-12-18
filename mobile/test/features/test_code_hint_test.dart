import 'dart:convert';

import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:lamp_shop/core/api/api_client.dart';
import 'package:lamp_shop/core/state/app_config.dart';
import 'package:lamp_shop/l10n/app_localizations.dart';
import 'package:lamp_shop/widgets/ui/lamp_code_field.dart';
import 'package:material_ui/material_ui.dart';
import 'package:provider/provider.dart';

/// In test mode (the server runs the Applink mock) every code page says, in
/// grey, which code to type; with real Applink it says nothing.
void main() {
  late List<http.Request> sent;

  AppConfigController config(String? testCode) => AppConfigController(
    ApiClient(
      baseUrl: 'https://api.test/api/v1',
      appVersion: '0.1.0',
      language: () => 'en',
      accessToken: () => '',
      refresh: () async => false,
      http: MockClient((req) async {
        sent.add(req);
        return http.Response(
          jsonEncode({
            'min_version': '0.1.0',
            'latest_version': '0.1.0',
            'play_url': 'https://play.google.com/store/apps/details?id=bd.lamp.shop',
            'maintenance': false,
            'flags': {},
            'test_code': testCode,
          }),
          200,
          headers: {'content-type': 'application/json'},
        );
      }),
      backoff: (_) => Duration.zero,
    ),
    appVersion: '0.1.0',
  );

  Future<void> pump(WidgetTester tester, AppConfigController? c, {Locale locale = const Locale('en')}) async {
    const hint = LampTestCodeHint();
    await tester.pumpWidget(MaterialApp(
      locale: locale,
      localizationsDelegates: const [L10n.delegate, ...GlobalMaterialLocalizations.delegates],
      supportedLocales: L10n.supportedLocales,
      home: Scaffold(
        body: c == null ? hint : ChangeNotifierProvider<AppConfigController>.value(value: c, child: hint),
      ),
    ));
    await tester.pumpAndSettle();
  }

  setUp(() => sent = []);

  testWidgets('test mode: the code, in grey, under the field', (tester) async {
    final c = config('123456');
    await c.load();
    await pump(tester, c);
    expect(find.text('Test mode: the code is 123456'), findsOneWidget);
    expect(sent, hasLength(1), reason: 'read once at launch, not again');
  });

  testWidgets('in Bangla too', (tester) async {
    final c = config('123456');
    await c.load();
    await pump(tester, c, locale: const Locale('bn'));
    expect(find.text('টেস্ট মোড: কোড 123456'), findsOneWidget);
  });

  testWidgets('real Applink: nothing', (tester) async {
    final c = config(null);
    await c.load();
    await pump(tester, c);
    expect(find.byKey(const ValueKey('test-code-hint')), findsNothing);
  });

  testWidgets('the launch read failed (the server was asleep): the code page reads it again', (tester) async {
    final c = config('123456');
    await pump(tester, c);
    expect(sent, hasLength(1));
    expect(find.text('Test mode: the code is 123456'), findsOneWidget);
  });

  testWidgets('no config at all: nothing, and no error', (tester) async {
    await pump(tester, null);
    expect(find.byKey(const ValueKey('test-code-hint')), findsNothing);
  });
}
