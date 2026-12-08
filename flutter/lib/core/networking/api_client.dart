import 'package:http/http.dart' as http;
import 'package:lfd_account/lfd_account.dart' show SessionStore;
import 'package:lfd_api/lfd_api.dart' as lfd;
import 'package:lfd_app_check/lfd_app_check.dart';

import '../../config/app_config.dart';
import 'api_transport.dart';

typedef TokenRefreshCallback = Future<bool> Function();

/// Mesozoica's [ApiTransport], on the shared lfd_api client (learnfromdata shared/api/SPEC.md):
/// the stored token, one shared refresh on a 401 ([onUnauthorized]), retried reads, timeouts.
class ApiClient implements ApiTransport {
  ApiClient._();
  static final ApiClient instance = ApiClient._();

  /// The app session on the device (shared lfd_account): the JWT and the user.
  static final SessionStore session = SessionStore(userKey: 'user_data');

  /// Optional hook (wired by [AuthController]) to mint a fresh JWT via Firebase.
  TokenRefreshCallback? onUnauthorized;

  /// The shared client underneath, for the shared packages (lfd_account's `AccountApi`).
  lfd.ApiClient get lfdClient => _api;

  late final lfd.ApiClient _api = lfd.ApiClient(
    baseUrl: AppConfig.baseApiUrl,
    token: _token,
    refresh: () => onUnauthorized?.call() ?? Future.value(false),
    // Callers set their own timeouts (sites: 15 s); none by default, as before.
    timeout: null,
    uploadTimeout: null,
    // The App Check token on every request (learnfromdata shared/app_check/SPEC.md).
    headers: appCheckHeaders,
  );

  /// The cached token, else the stored one; none when storage cannot be read.
  static Future<String?> _token() async {
    final cached = session.cachedToken;
    if (cached != null) return cached;
    try {
      return await session.token();
    } on Object {
      return null;
    }
  }

  @override
  Future<Map<String, dynamic>> get(
    String path, {
    Map<String, String>? query,
    bool skipAuth = false,
  }) =>
      _map(() => _api.get(path, query: query, skipAuth: skipAuth));

  @override
  Future<Map<String, dynamic>> post(
    String path, {
    Map<String, dynamic>? body,
    bool skipAuth = false,
  }) =>
      _map(() => _api.post(path, body: body, skipAuth: skipAuth));

  @override
  Future<Map<String, dynamic>> patch(String path, {Map<String, dynamic>? body}) =>
      _map(() => _api.patch(path, body: body));

  @override
  Future<Map<String, dynamic>> delete(String path) => _map(() => _api.delete(path));

  @override
  Future<http.Response> multipart(String path, List<int> bytes, String filename) =>
      _api.sendMultipart(path, files: [lfd.ApiFile('file', bytes, filename: filename)]);

  /// Sends a GET request to an already-built [uri] (e.g. from one of [AppConfig]'s Uri
  /// builders), returning the raw response so callers can keep their own status-code/error
  /// handling. Passing [client] routes the request through it (a `MockClient` in tests).
  @override
  Future<http.Response> sendGet(
    Uri uri, {
    http.Client? client,
    Map<String, String>? headers,
    Duration? timeout,
    bool skipAuth = false,
  }) =>
      _api.send('GET', '$uri', client: client, headers: headers, timeout: timeout, skipAuth: skipAuth);

  /// POST equivalent of [sendGet] for an already-built [uri].
  @override
  Future<http.Response> sendPost(
    Uri uri, {
    http.Client? client,
    Map<String, String>? headers,
    Object? body,
    Duration? timeout,
    bool skipAuth = false,
  }) =>
      _api.send('POST', '$uri',
          body: body, client: client, headers: headers, timeout: timeout, skipAuth: skipAuth);

  /// DELETE equivalent of [sendGet] for an already-built [uri].
  @override
  Future<http.Response> sendDelete(
    Uri uri, {
    http.Client? client,
    Map<String, String>? headers,
    Duration? timeout,
    bool skipAuth = false,
  }) =>
      _api.send('DELETE', '$uri', client: client, headers: headers, timeout: timeout, skipAuth: skipAuth);

  /// PATCH equivalent of [sendGet] for an already-built [uri].
  @override
  Future<http.Response> sendPatch(
    Uri uri, {
    http.Client? client,
    Map<String, String>? headers,
    Object? body,
    Duration? timeout,
    bool skipAuth = false,
  }) =>
      _api.send('PATCH', '$uri',
          body: body, client: client, headers: headers, timeout: timeout, skipAuth: skipAuth);

  Future<Map<String, dynamic>> _map(Future<Object?> Function() request) async {
    try {
      final body = await request();
      return body is Map<String, dynamic> ? body : <String, dynamic>{};
    } on ApiException {
      rethrow;
    } on lfd.ApiException catch (e) {
      throw ApiException.from(e);
    }
  }
}

/// A failed request: the shared [lfd.ApiException] (with `code` and `retryAfter` on a 429).
class ApiException extends lfd.ApiException {
  ApiException(super.status, super.message, {Map<String, dynamic>? super.body});

  ApiException.from(lfd.ApiException e)
      : super(e.status, e.message, code: e.code, retryAfter: e.retryAfter, body: e.body, cause: e.cause);

  int get statusCode => status;
}
