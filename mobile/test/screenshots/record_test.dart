/// Y3.5, step 1: records what a real server answers for the demo shop, so the
/// proposal's screenshots (screenshots_test.dart) show its real figures. It
/// plays the P4 story on the server: LaMP Plus, a bill scanned, and Customer
/// 003's family joining by text on the drawn phone and agreeing to 4 parts.
///
/// Skipped unless LAMP_LIVE_API and LAMP_DEMO_CODE are set. It changes the demo
/// shop, so run it only against a fresh local server in mock mode:
///
///     cd backend && alembic upgrade heads
///     DEV_MODE=true DEMO_ENABLED=true DEMO_RESET_WITH_CAPTURES=true DEMO_CODE=<any 6+ letters> \
///       uvicorn app.main:app --port 8765
///     LAMP_LIVE_API=http://127.0.0.1:8765/api/v1 LAMP_DEMO_CODE=<the same> \
///       flutter test test/screenshots/record_test.dart --run-skipped
///
/// The answers land in test/screenshots/recorded/, one file per request. They
/// hold the made-up demo shop only, and no token.
@Tags(['screenshots'])
library;

import 'dart:convert';
import 'dart:io';

import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;

import 'recorded.dart';

void main() {
  final base = Platform.environment['LAMP_LIVE_API'] ?? '';
  final demoCode = Platform.environment['LAMP_DEMO_CODE'] ?? '';
  final client = http.Client();
  var token = '';

  Map<String, String> headers([Map<String, String> more = const {}]) => {
        'content-type': 'application/json',
        'accept-language': 'en',
        if (token.isNotEmpty) 'authorization': 'Bearer $token',
        ...more,
      };

  Future<Object?> call(String method, String path, [Object? body, bool keep = true]) async {
    final req = http.Request(method, Uri.parse('$base$path'))..headers.addAll(headers());
    if (body != null) req.body = jsonEncode(body);
    final res = await http.Response.fromStream(await client.send(req));
    expect(res.statusCode, lessThan(300), reason: '$method $path: ${res.body}');
    if (keep) saveRecorded(method, '/api/v1$path', res.body);
    return res.body.isEmpty ? null : jsonDecode(res.body);
  }

  test('records the demo shop for the proposal screenshots', () async {
    clearRecorded();
    final signed = await call('POST', '/auth/demo', {'demo_code': demoCode}, false) as Map;
    token = signed['access_token'] as String;
    final legal = await call('GET', '/legal/current', null, false) as Map;
    await call('POST', '/me/consents',
        {'terms_version': legal['terms_version'], 'privacy_version': legal['privacy_version']}, false);
    final me = await call('GET', '/me', null, false) as Map;
    final p = '/pharmacies/${(me['pharmacy'] as Map)['id']}';
    expect(p, '/pharmacies/green-life', reason: 'the screenshots sign in as the demo shop, green-life');

    // LaMP Plus with the mock's code, so Plan has its steps.
    await call('POST', '$p/plus/subscribe',
        {'consent': {'price_text': 'BDT 50 a month + VAT', 'wording_version': 'plus-2026-11-28'}}, false);
    await call('POST', '$p/plus/otp', {'otp': '123456'}, false);

    // The shop's figures before anything below changes them: the proposal's short day.
    final today = await call('GET', '$p/today') as Map;
    expect((today['next_problem'] as Map)['amount'], 19000,
        reason: 'start the server with DEMO_RESET_WITH_CAPTURES=true, so the demo has the golden numbers');

    // The family joins from the drawn phone, the owner sets 4 weekly parts, the family asks its
    // balance. Applink's mock confirms the join a moment later, so each step waits for the last.
    Future<void> until(String what, Future<bool> Function() done) async {
      for (var i = 0; i < 50; i++) {
        if (await done()) return;
        await Future<void>.delayed(const Duration(milliseconds: 200));
      }
      fail('waited 10 s for $what');
    }

    Future<List> thread() async => ((await call('GET', '/demo/sms/thread', null, false) as Map)['messages'] as List);
    await call('POST', '/demo/sms', {'text': 'LAMP GL7KQM4XPA'}, false);
    await until('SMS on for Customer 003', () async => (await call('GET', '$p/customers', null, false) as List)
        .any((c) => (c as Map)['code'] == 'GL-7KQM-4XPA' && c['sms_status'] == 'ON'));
    final before = (await thread()).length;
    await call('PUT', '$p/customers/GL-7KQM-4XPA/plan', {'parts': 4, 'first_on': '2026-10-29'}, false);
    await until('the plan SMS', () async => (await thread()).length > before);
    final asked = (await thread()).length;
    await call('POST', '/demo/sms', {'text': 'LAMP'}, false);
    await until('the balance SMS', () async => (await thread()).length > asked + 1);

    // A bill, read by the replayed model.
    final photo = File('../eval/images/e01_invoice.jpg');
    final up = http.MultipartRequest('POST', Uri.parse('$base$p/captures'))
      ..headers.addAll({'authorization': 'Bearer $token', 'idempotency-key': 'screenshots-e01'})
      ..fields['kind'] = 'invoice'
      ..files.add(await http.MultipartFile.fromPath('file', photo.path));
    final capture = await http.Response.fromStream(await client.send(up));
    expect(capture.statusCode, lessThan(300), reason: capture.body);
    saveRecorded('POST', '/api/v1$p/captures', capture.body);

    // What the six screens read.
    await call('GET', '/me');
    await call('GET', '$p/plus');
    await call('GET', '$p/usage');
    await call('GET', '$p/forecast');
    await call('POST', '$p/funding-plan');
    for (final o in await call('GET', '$p/orders') as List) {
      await call('GET', '$p/orders/${(o as Map)['id']}/trim');
    }
    await call('GET', '$p/actions');
    await call('GET', '$p/pause');
    await call('GET', '$p/customers');
    await call('GET', '/cards/GL-7KQM-4XPA');
    await call('GET', '/demo/sms/thread');
  }, skip: base.isEmpty || demoCode.isEmpty ? 'set LAMP_LIVE_API and LAMP_DEMO_CODE' : false);
}
