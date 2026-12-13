/// Y4.2 against a real server (plan 9.1): the app's own ApiClient and model
/// parsers, walking a new owner through the API of a local server in mock mode.
/// A field the app reads that the server renamed or dropped fails here, which
/// the recorded fixtures can't catch.
///
/// Skipped unless LAMP_LIVE_API is set. To run it (`backend/README` has the
/// server's environment):
///
///     cd backend && alembic upgrade heads && uvicorn app.main:app --port 8765
///     LAMP_LIVE_API=http://127.0.0.1:8765/api/v1 flutter test test/server
@Tags(['server'])
library;

import 'dart:io';
import 'dart:math';

import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:lamp_shop/core/api/api_client.dart';
import 'package:lamp_shop/core/auth/lamp_auth_service.dart';
import 'package:lamp_shop/core/state/me.dart';
import 'package:lamp_shop/features/approvals/approvals_models.dart';
import 'package:lamp_shop/features/cash/cash_models.dart';
import 'package:lamp_shop/features/credit_record/credit_models.dart';
import 'package:lamp_shop/features/customers/customers_models.dart';
import 'package:lamp_shop/features/plan/plan_models.dart';
import 'package:lamp_shop/features/plus/plus_controller.dart';
import 'package:lamp_shop/features/settings/settings_controller.dart';
import 'package:lamp_shop/features/sms_phone_mock/sms_phone_controller.dart';
import 'package:lamp_shop/features/stock/stock_models.dart';
import 'package:lamp_shop/features/today/today_models.dart';

Map<String, dynamic> _map(Object? j) => j! as Map<String, dynamic>;

void main() {
  final base = Platform.environment['LAMP_LIVE_API'] ?? '';
  var token = '';
  final api = ApiClient(
    baseUrl: base,
    appVersion: '0.1.0',
    language: () => 'en',
    accessToken: () => token,
    refresh: () async => false,
    http: http.Client(),
  );
  // A fresh 11-digit Banglalink number on each run, ending 20..99: the mock's happy path
  // (endings 01..11 pick its failure scenarios).
  final phone = '019123${Random().nextInt(1000).toString().padLeft(3, '0')}${Random().nextInt(80) + 20}';
  // The server's day is Dhaka's (UTC+6, no daylight saving), not this machine's: on a UTC
  // CI runner they differ from 18:00 to 24:00, and a plan starting "today" was in the past.
  final today = DateTime.now().toUtc().add(const Duration(hours: 6)).toIso8601String().substring(0, 10);

  test('a new owner walks the app from sign-in to the credit record', () async {
    // Sign in with the mock's code, agree to the terms.
    final ch = _map(await api.post('/auth/otp/request', {'phone': phone, 'language': 'en'}));
    final signed = _map(await api.post('/auth/otp/verify', {
      'challenge_id': ch['challenge_id'],
      'code': '123456',
      'device': {'id': 'live-$phone', 'name': 'Test phone', 'os': 'android', 'app_version': '0.1.0'},
    }));
    token = signed['access_token'] as String;
    final legalJson = _map(await api.get('/legal/current'));
    LegalInfo.fromJson(legalJson);
    await api.post('/me/consents', {
      'terms_version': legalJson['terms_version'],
      'privacy_version': legalJson['privacy_version'],
    });

    // Set up the shop.
    final shop = _map(await api.post('/pharmacies', {'name': 'Live Test Pharmacy', 'city': 'Dhaka'}));
    final p = '/pharmacies/${shop['id']}';
    final s = _map(await api.post('$p/suppliers', {'name': 'Popular Pharma', 'payment_days': 30}));
    await api.post('$p/opening', {'cash_on_hand': 25000, 'as_of': today});
    await api.post('$p/stock-batches', [
      {'product': 'Napa', 'strength': '500 mg', 'batch_no': 'NP-1', 'expiry_date': '2027-03-31', 'qty': 100,
       'unit_cost': 1.2, 'supplier_id': s['id']},
    ]);
    await api.post('$p/expenses', [{'category': 'Rent', 'amount': 8000, 'day_of_month': 5}]);
    await api.post('$p/setup/complete', null);

    final me = MeInfo.fromJson(_map(await api.get('/me')));
    expect(me.plus, isFalse);
    final todayView = TodaySummary.fromJson(_map(await api.get('$p/today')));
    expect(todayView.cashNow, 25000);
    StockExpiry.fromJson(_map(await api.get('$p/expiry')));

    // A customer with a plan.
    final created = CustomerCreated.fromJson(_map(await api.post('$p/customers', {'amount': 600, 'since': today})));
    expect(created.join.to, '21213');
    await api.put('$p/customers/${created.code}/plan', {'parts': 2, 'first_on': today});
    final list = CustomerList.fromJson(await api.get('$p/customers') as List<dynamic>);
    expect(list.items.single.code, created.code);

    // LaMP Plus with the mock's code, then the Plus screens.
    expect(PlusState.fromJson(_map(await api.get('$p/plus'))).status, PlusStatus.none);
    await api.post('$p/plus/subscribe', {
      'consent': {'price_text': plusPriceText, 'wording_version': plusConsentVersion},
    });
    final plus = PlusState.fromJson(_map(await api.post('$p/plus/otp', {'otp': '123456'})));
    expect(plus.status, PlusStatus.active);
    Forecast.fromJson(_map(await api.get('$p/forecast')));
    MoneyPlan.fromJson(_map(await api.post('$p/funding-plan', null)));
    for (final o in await api.get('$p/orders') as List<dynamic>) {
      Order.fromJson(_map(o));
    }
    ActionList.fromJson(await api.get('$p/actions') as List<dynamic>);
    PauseState.fromJson(_map(await api.get('$p/pause')));

    // The credit record's free preview.
    final record = CreditRecord.fromJson(_map(await api.get('$p/credit-record')));
    expect(record.purchased, isFalse);

    // Settings: this phone among the devices.
    final devices = [for (final d in await api.get('/auth/devices') as List<dynamic>) Device.fromJson(_map(d))];
    expect(devices, isNotEmpty);
  }, skip: base.isEmpty ? 'set LAMP_LIVE_API to run against a local server' : false);

  // Plan D12: "Open the demo shop" through the app's own auth client, then the
  // drawn phone, which only the demo shop gets. LAMP_LIVE_DEMO_CODE is the
  // server's DEMO_CODE.
  final demoCode = Platform.environment['LAMP_LIVE_DEMO_CODE'] ?? '';
  test('the demo shop opens by its code, with the drawn phone', () async {
    final signed = await LampAuthService(api).openDemo(demoCode);
    token = signed.tokens.accessToken;
    expect(signed.pharmacy!.setupComplete, isTrue);
    expect(MeInfo.fromJson(_map(await api.get('/me'))).demoTools, isTrue);

    final reply = _map(await api.post('/demo/sms', {'text': 'LAMP HELP'}));
    expect(reply['replies'] as List<dynamic>, isNotEmpty);
    final thread = _map(await api.get('/demo/sms/thread'));
    final messages = [
      for (final m in thread['messages'] as List<dynamic>) DemoMessage.fromJson(_map(m)),
    ];
    expect(messages.where((m) => m.fromPhone).map((m) => m.text), contains('LAMP HELP'));
    expect(messages.where((m) => !m.fromPhone), isNotEmpty);
  }, skip: base.isEmpty || demoCode.isEmpty ? 'set LAMP_LIVE_API and LAMP_LIVE_DEMO_CODE' : false);
}
