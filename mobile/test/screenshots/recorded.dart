import 'dart:convert';
import 'dart:io';

/// The server's answers that record_test.dart saved, one file per request,
/// named after its method and path: `GET /api/v1/me` is `GET_api_v1_me.json`.
final recordedDir = Directory('test/screenshots/recorded');

String _name(String method, String path) =>
    '${method}_${path.replaceFirst(RegExp('^/'), '').replaceAll('/', '_')}.json';

void clearRecorded() {
  if (recordedDir.existsSync()) recordedDir.deleteSync(recursive: true);
  recordedDir.createSync(recursive: true);
}

void saveRecorded(String method, String path, String body) {
  final pretty = const JsonEncoder.withIndent('  ').convert(jsonDecode(body));
  File('${recordedDir.path}/${_name(method, path)}').writeAsStringSync('$pretty\n');
}

/// The recorded answer to [method] [path], or null if none was recorded.
String? loadRecorded(String method, String path) {
  final f = File('${recordedDir.path}/${_name(method, path)}');
  return f.existsSync() ? f.readAsStringSync() : null;
}
