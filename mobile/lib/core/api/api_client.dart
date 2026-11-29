import 'dart:async';
import 'dart:convert';
import 'dart:math';
import 'dart:typed_data';

import 'package:http/http.dart' as http;
import 'package:http_parser/http_parser.dart';

import 'http_client.dart' if (dart.library.js_interop) 'http_client_web.dart';
import 'problem.dart';

/// The one way the app talks to the LaMP server (plan 5.3, rules in 2.1).
///
/// - Reads time out after 15 s, uploads after 60 s.
/// - A GET is retried twice, with backoff, after a network error. Nothing
///   else is retried here: a POST that may have reached the server is only
///   safe to repeat with its Idempotency-Key, which the outbox does (Phase 2).
/// - A 401 triggers one token refresh, then the request is replayed once.
/// - Money POSTs carry an `Idempotency-Key`; every request carries
///   `X-App-Version` and `Accept-Language`.
/// - Errors arrive as [ApiProblem], with the server's `code`.
class ApiClient {
  ApiClient({
    required this.baseUrl,
    required this.appVersion,
    required this.language,
    required this.accessToken,
    required this.refresh,
    http.Client? http,
    Duration Function(int attempt)? backoff,
    this.onUpdateRequired,
  })  : _http = http ?? _defaultClient(),
        _backoff = backoff ?? _defaultBackoff;

  /// For example `https://lamp-api-k2xf.onrender.com/api/v1`, from
  /// `--dart-define=LAMP_API_URL=…`. On web it is `/api/v1`: the static site
  /// rewrites `/api/*` to the API, so the browser sees one origin.
  final String baseUrl;
  final String appVersion;

  /// `bn` or `en`, read on every request so a language change applies at once.
  final String Function() language;

  /// The current access token, or empty when signed out.
  final String Function() accessToken;

  /// Gets a new access token. Returns false when the session is over.
  final Future<bool> Function() refresh;

  /// Rings when the server answers 426: this version may not write any more
  /// (plan 13.5), so the app shows its update screen.
  final void Function()? onUpdateRequired;

  final http.Client _http;
  final Duration Function(int attempt) _backoff;

  static const readTimeout = Duration(seconds: 15);
  static const uploadTimeout = Duration(seconds: 60);
  static const _getAttempts = 3;

  static http.Client _defaultClient() => makeHttpClient();

  static Duration _defaultBackoff(int attempt) =>
      Duration(milliseconds: 400 * (1 << attempt) + Random().nextInt(250));

  Future<Object?> get(String path) => _send('GET', path, retry: true);

  /// [idempotent] gives the call a fresh key, kept across the 401 replay.
  /// A screen that lets the owner retry the same save after a failure passes
  /// its own [idempotencyKey] instead, so the retry can't record it twice.
  Future<Object?> post(
    String path,
    Object? body, {
    bool idempotent = false,
    String? idempotencyKey,
  }) =>
      _send('POST', path,
          body: body, idempotencyKey: idempotencyKey ?? (idempotent ? newUuid() : null));

  Future<Object?> put(String path, Object? body) => _send('PUT', path, body: body);

  Future<Object?> patch(String path, Object? body) => _send('PATCH', path, body: body);

  Future<Object?> delete(String path) => _send('DELETE', path);

  /// Sends one file as multipart `file`, with [fields] beside it, within
  /// [uploadTimeout]. A photo that may have reached the server is not resent
  /// here: the owner taps again, and [idempotencyKey] stops a double scan.
  Future<Object?> upload(
    String path, {
    required Map<String, String> fields,
    required List<int> bytes,
    required String filename,
    required String contentType,
    required String idempotencyKey,
  }) =>
      _call(() {
        // Built afresh for each try: a multipart body can be read only once.
        final request = http.MultipartRequest('POST', Uri.parse('$baseUrl$path'))
          ..headers.addAll(_headers(idempotencyKey))
          ..fields.addAll(fields)
          ..files.add(http.MultipartFile.fromBytes('file', bytes,
              filename: filename, contentType: MediaType.parse(contentType)));
        return _http.send(request).then(http.Response.fromStream).timeout(uploadTimeout);
      });

  Future<Object?> _send(
    String method,
    String path, {
    Object? body,
    String? idempotencyKey,
    bool retry = false,
  }) =>
      _call(() => _once(method, path, body, idempotencyKey), retry: retry);

  Future<Object?> _call(Future<http.Response> Function() once, {bool retry = false}) async =>
      _decode(await _respond(once, retry: retry));

  /// The response after the retries and one refresh on 401, undecoded.
  Future<http.Response> _respond(Future<http.Response> Function() once, {bool retry = false}) async {
    var refreshed = false;
    while (true) {
      final response = await _withRetry(once, attempts: retry ? _getAttempts : 1);
      if (response.statusCode == 401 && !refreshed) {
        refreshed = true;
        if (await refresh()) continue;
        throw const ApiProblem('session_expired', status: 401);
      }
      return response;
    }
  }

  /// The chat (`POST /chat`): posts [body] and hands back the answer's bytes
  /// as they arrive, for `parseChatStream`. One refresh on 401, then the same
  /// question again; a network error is not retried, so a question is never
  /// sent twice. A refusal throws the server's [ApiProblem]
  /// (`ai_budget_reached`, `plus_required`).
  Future<Stream<List<int>>> stream(String path, Object? body) async {
    var refreshed = false;
    while (true) {
      final request = http.Request('POST', Uri.parse('$baseUrl$path'))
        ..headers.addAll(_headers(null))
        ..headers['Accept'] = 'text/event-stream'
        ..headers['Content-Type'] = 'application/json; charset=utf-8'
        ..body = jsonEncode(body);
      final http.StreamedResponse r;
      try {
        // Only the start of the answer is timed; the answer itself takes as
        // long as it takes, and the screen watches for silence.
        r = await _http.send(request).timeout(uploadTimeout);
      } on Object catch (e) {
        if (!_isNetworkError(e)) rethrow;
        throw ApiProblem(ApiProblem.offline, detail: e.toString());
      }
      if (r.statusCode == 401 && !refreshed) {
        await r.stream.drain<void>();
        refreshed = true;
        if (await refresh()) continue;
        throw const ApiProblem('session_expired', status: 401);
      }
      if (r.statusCode >= 200 && r.statusCode < 300) return r.stream;
      _decode(await http.Response.fromStream(r));
      throw ApiProblem('unknown', status: r.statusCode);
    }
  }

  /// A file behind the session, like the credit record's PDF: its bytes, or
  /// the server's [ApiProblem]. Retried like any GET.
  Future<Uint8List> getBytes(String path) async {
    final r = await _respond(() => _once('GET', path, null, null), retry: true);
    if (r.statusCode >= 200 && r.statusCode < 300) return r.bodyBytes;
    _decode(r);
    throw ApiProblem('unknown', status: r.statusCode);
  }

  Future<http.Response> _withRetry(
    Future<http.Response> Function() call, {
    required int attempts,
  }) async {
    for (var i = 0;; i++) {
      try {
        return await call();
      } on Object catch (e) {
        if (!_isNetworkError(e)) rethrow;
        if (i + 1 >= attempts) {
          throw ApiProblem(ApiProblem.offline, detail: e.toString());
        }
        await Future<void>.delayed(_backoff(i));
      }
    }
  }

  static bool _isNetworkError(Object e) =>
      e is http.ClientException || e is TimeoutException;

  Future<http.Response> _once(
    String method,
    String path,
    Object? body,
    String? idempotencyKey,
  ) {
    final request = http.Request(method, Uri.parse('$baseUrl$path'))
      ..headers.addAll(_headers(idempotencyKey));
    if (body != null) {
      request.headers['Content-Type'] = 'application/json; charset=utf-8';
      request.body = jsonEncode(body);
    }
    return _http.send(request).then(http.Response.fromStream).timeout(readTimeout);
  }

  Map<String, String> _headers(String? idempotencyKey) {
    final token = accessToken();
    return {
      'Accept': 'application/json',
      'X-App-Version': appVersion,
      'Accept-Language': language(),
      if (token.isNotEmpty) 'Authorization': 'Bearer $token',
      'Idempotency-Key': ?idempotencyKey,
    };
  }

  Object? _decode(http.Response r) {
    final text = utf8.decode(r.bodyBytes);
    final ok = r.statusCode >= 200 && r.statusCode < 300;
    Object? json;
    if (text.isNotEmpty) {
      try {
        json = jsonDecode(text);
      } on FormatException {
        // An error page in HTML (Render's 502 while waking) still has a status
        // to go on. A success the app can't read does not: say so here, or the
        // caller's cast fails outside its ApiProblem handling.
        // No detail: problemMessage would show it, and it isn't the owner's words.
        if (ok) throw ApiProblem('unknown', status: r.statusCode);
      }
    }
    if (ok) return json;

    final m = json is Map<String, dynamic> ? json : const <String, dynamic>{};
    final detail = m['detail'] is String ? m['detail'] as String : null;
    final retry = m['retry_after'];
    final resets = m['resets_on'];
    if (r.statusCode == 426) onUpdateRequired?.call();
    final code = switch (r.statusCode) {
      426 => 'update_required',
      401 => 'session_expired',
      _ => m['code'] is String ? m['code'] as String : _codeFor(r.statusCode),
    };
    throw ApiProblem(
      code,
      detail: detail,
      status: r.statusCode,
      retryAfter: retry is num ? Duration(seconds: retry.round()) : null,
      resetsOn: resets is String ? DateTime.tryParse(resets) : null,
    );
  }

  static String _codeFor(int status) => switch (status) {
        404 => 'not_found',
        413 => 'too_large',
        422 => 'invalid',
        429 => 'rate_limited',
        503 => 'applink_down',
        _ => 'unknown',
      };

  void close() => _http.close();
}

final _random = Random.secure();

/// A random (version 4) UUID, for Idempotency-Key and device ids.
String newUuid() {
  final b = List<int>.generate(16, (_) => _random.nextInt(256));
  b[6] = (b[6] & 0x0f) | 0x40;
  b[8] = (b[8] & 0x3f) | 0x80;
  final h = b.map((x) => x.toRadixString(16).padLeft(2, '0')).join();
  return '${h.substring(0, 8)}-${h.substring(8, 12)}-${h.substring(12, 16)}-'
      '${h.substring(16, 20)}-${h.substring(20)}';
}
