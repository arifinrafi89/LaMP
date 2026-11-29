/// Y3.5, step 2: the proposal's screenshots (P4), drawn by the app itself from
/// what the server answered for the demo shop (record_test.dart). English, a
/// 360 x 800 phone at 3x, the real fonts. The PNGs land in
/// docs/proposal/screenshots/.
///
/// Skipped in the normal run: the PNGs are pictures for the proposal, not a
/// check, and font rendering differs between machines. To draw them again:
///
///     flutter test test/screenshots/screenshots_test.dart --run-skipped --update-goldens
@Tags(['screenshots'])
library;

import 'dart:convert';
import 'dart:io';

import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:lamp_shop/features/scan/photo_source.dart';
import 'package:material_ui/material_ui.dart';

import '../helpers.dart';
import 'recorded.dart';

const _out = '../../../docs/proposal/screenshots';

/// The bill the recorder sent, as the camera would give it.
class _BillPhoto implements PhotoSource {
  @override
  Future<PickedFile?> camera() async => PickedFile(
      bytes: File('../eval/images/e01_invoice.jpg').readAsBytesSync(), name: 'IMG_1.jpg', mime: 'image/jpeg');

  @override
  Future<PickedFile?> gallery() => camera();

  @override
  Future<PickedFile?> pdf() => camera();
}

/// The fonts the app bundles (pubspec), and the Material icons: the test
/// renderer otherwise draws every letter as a box.
Future<void> _loadFonts() async {
  final manifest = jsonDecode(await rootBundle.loadString('FontManifest.json')) as List<dynamic>;
  for (final f in manifest.cast<Map<String, dynamic>>()) {
    final loader = FontLoader(f['family'] as String);
    for (final a in (f['fonts'] as List<dynamic>).cast<Map<String, dynamic>>()) {
      loader.addFont(rootBundle.load(a['asset'] as String));
    }
    await loader.load();
  }
}

void main() {
  final missed = <String>{};

  MockClient server() => MockClient((req) async {
        final body = loadRecorded(req.method, req.url.path);
        if (body == null) {
          missed.add('${req.method} ${req.url.path}');
          return http.Response('{"detail": "not recorded"}', 404, headers: {'content-type': 'application/json'});
        }
        return http.Response.bytes(utf8.encode(body), 200, headers: {'content-type': 'application/json; charset=utf-8'});
      });

  setUpAll(_loadFonts);
  tearDownAll(() {
    // A screen that asked for something not recorded drew an error state: record it too.
    expect(missed, isEmpty, reason: 'not recorded: $missed');
  });

  Future<void> shoot(WidgetTester tester, String at, String name,
      [Future<void> Function(WidgetTester)? then]) async {
    debugDisableShadows = false;
    try {
      await pumpLamp(tester,
          session: await signedInSession(),
          at: at,
          http: server(),
          photos: _BillPhoto(),
          shrink: (b) async => b,
          pixelRatio: 3);
      if (then != null) await then(tester);
      await tester.pumpAndSettle();
      await expectLater(find.byWidgetPredicate((w) => w is MaterialApp || w is WidgetsApp).first,
          matchesGoldenFile('$_out/$name.png'));
    } finally {
      debugDisableShadows = true;
    }
  }

  Future<void> tapKey(WidgetTester tester, String key) async {
    final f = find.byKey(ValueKey(key));
    await tester.ensureVisible(f);
    await tester.pumpAndSettle();
    await tester.tap(f);
    await tester.pumpAndSettle();
  }

  testWidgets('P4-1 Today', (t) => shoot(t, '/today', 'p4-1-today'));
  testWidgets('P4-2 Scan, a bill read and checked', (t) => shoot(t, '/scan', 'p4-2-scan', (t) async {
        await tapKey(t, 'scan-camera');
        await tapKey(t, 'scan-send');
      }));
  testWidgets('P4-3 Plan', (t) => shoot(t, '/plan', 'p4-3-plan'));
  testWidgets('P4-4 Customers', (t) => shoot(t, '/customers', 'p4-4-customers'));
  testWidgets('P4-5 the family\'s web card', (t) => shoot(t, '/me/GL-7KQM-4XPA', 'p4-5-family-card'));
  testWidgets('P4-6 the drawn SMS phone', (t) => shoot(t, '/demo-phone', 'p4-6-sms-phone'));
}
