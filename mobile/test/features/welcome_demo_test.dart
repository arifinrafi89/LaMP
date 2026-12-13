import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';
import 'package:lamp_shop/core/auth/fake_auth_service.dart';
import 'package:lamp_shop/core/state/session_controller.dart';
import 'package:lamp_shop/features/welcome/welcome_screen.dart';

import '../helpers.dart';

/// Plan D12: "Open the demo shop" on the welcome screen signs the judges in
/// with a short code, no number and no SMS, after the same terms consent.
void main() {
  late FakeAuthService auth;
  late SessionController session;

  Future<void> start(WidgetTester tester, {Locale locale = const Locale('en')}) async {
    auth = FakeAuthService();
    session = fakeSession(auth);
    await session.restore();
    await pumpLamp(tester, session: session, at: '/today', locale: locale);
    expect(find.byType(WelcomeScreen), findsOneWidget);
  }

  Future<void> tapKey(WidgetTester tester, String key) async {
    final f = find.byKey(ValueKey(key));
    await tester.ensureVisible(f);
    await tester.pumpAndSettle();
    await tester.tap(f);
    await tester.pumpAndSettle();
  }

  bool enabled(WidgetTester tester, String key) =>
      tester.widget<ButtonStyleButton>(find.byKey(ValueKey(key))).onPressed != null;

  testWidgets('the button waits for the terms, like the number does', (tester) async {
    await start(tester);
    expect(find.text('Open the demo shop'), findsOneWidget);
    expect(enabled(tester, 'open-demo'), isFalse);
    await tapKey(tester, 'agree-terms');
    expect(enabled(tester, 'open-demo'), isTrue);
  });

  testWidgets('the right code opens the demo shop, signed in, terms recorded', (tester) async {
    await start(tester);
    await tapKey(tester, 'agree-terms');
    await tapKey(tester, 'open-demo');
    expect(find.text('The demo shop'), findsOneWidget);
    expect(enabled(tester, 'open-demo-confirm'), isFalse); // nothing typed yet
    await tester.enterText(find.byKey(const ValueKey('demo-code-field')), ' lamp-demo ');
    await tester.pump();
    await tapKey(tester, 'open-demo-confirm');
    expect(session.status, SessionStatus.signedIn);
    expect(session.pharmacy!.name, 'Green Life Pharmacy');
    expect(auth.demoOpens, 1);
    expect(auth.termsAccepted, 1);
    expect(auth.codeRequests, 0); // no Applink code for the demo
    expect(find.byType(WelcomeScreen), findsNothing);
  });

  testWidgets('a wrong code says so and stays on the demo step', (tester) async {
    await start(tester);
    await tapKey(tester, 'agree-terms');
    await tapKey(tester, 'open-demo');
    await tester.enterText(find.byKey(const ValueKey('demo-code-field')), 'GUESS');
    await tester.pump();
    await tapKey(tester, 'open-demo-confirm');
    expect(find.text("That demo code isn't right."), findsOneWidget);
    expect(session.status, SessionStatus.signedOut);
    await tester.enterText(find.byKey(const ValueKey('demo-code-field')), 'GUES');
    await tester.pump();
    expect(find.text("That demo code isn't right."), findsNothing); // typing clears it
  });

  testWidgets('a server with no demo says there is none', (tester) async {
    await start(tester);
    auth.demoEnabled = false;
    await tapKey(tester, 'agree-terms');
    await tapKey(tester, 'open-demo');
    await tester.enterText(find.byKey(const ValueKey('demo-code-field')), FakeAuthService.demoCode);
    await tester.pump();
    await tapKey(tester, 'open-demo-confirm');
    expect(find.text('There is no demo shop here.'), findsOneWidget);
  });

  testWidgets('back returns to the welcome step', (tester) async {
    await start(tester);
    await tapKey(tester, 'agree-terms');
    await tapKey(tester, 'open-demo');
    await tapKey(tester, 'back');
    expect(find.text('Open the demo shop'), findsOneWidget);
  });

  testWidgets('in Bangla too', (tester) async {
    await start(tester, locale: const Locale('bn'));
    expect(find.text('ডেমো দোকান খুলুন'), findsOneWidget);
  });
}
