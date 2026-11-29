import 'package:flutter_test/flutter_test.dart';
import 'package:lamp_shop/core/api/api_config.dart';

void main() {
  test('an app built without LAMP_API_URL talks to our own Render service', () {
    // lamp-api.onrender.com is someone else's service; ours is lamp-api-k2xf.
    expect(lampApiUrl, 'https://lamp-api-k2xf.onrender.com/api/v1');
    expect(lampApiUrl, lampProductionApi);
    expect(Uri.parse(lampApiUrl).host, isNot('lamp-api.onrender.com'));
  });
}
