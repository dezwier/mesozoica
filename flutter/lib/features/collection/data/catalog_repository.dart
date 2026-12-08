import 'dart:convert';

import 'package:flutter/foundation.dart';
import 'package:http/http.dart' as http;

import 'package:mesozoica/config/app_config.dart';
import 'package:mesozoica/core/networking/api_client.dart';
import 'package:mesozoica/core/networking/api_transport.dart';

/// Shared request plumbing of the catalog repositories (dinosaur, fossil,
/// tool): one HTTP client, the injectable transport, a 15 s timeout, and
/// status / JSON checks that throw the repository's own exception type.
abstract class CatalogRepository {
  CatalogRepository({http.Client? client, ApiTransport? transport})
    : _client = client ?? http.Client(),
      _transport = transport ?? ApiClient.instance;

  final http.Client _client;
  final ApiTransport _transport;

  static const _jsonHeaders = {'Content-Type': 'application/json'};

  /// Prefix of debug request logs, e.g. `DinosaurService`.
  @protected
  String get logName;

  /// The repository's exception for [message].
  @protected
  Exception error(String message);

  /// GET [uri] and decode a JSON object.
  ///
  /// A 404 throws [notFound] when given; any other non-200 throws
  /// `[failure] (status)`; a body that is not an object throws [invalid].
  @protected
  Future<Map<String, dynamic>> getJson(
    Uri uri, {
    required String failure,
    required String invalid,
    String? notFound,
    bool log = true,
    bool detailFromBody = false,
    Duration timeout = const Duration(seconds: 15),
  }) async {
    if (log && kDebugMode) debugPrint('$logName GET $uri');
    final response = await _transport
        .sendGet(uri, client: _client, headers: const {})
        .timeout(timeout);
    return _decode(
      response,
      ok: const {200},
      failure: failure,
      invalid: invalid,
      notFound: notFound,
      detailFromBody: detailFromBody,
    );
  }

  /// POST [body] (JSON-encoded when given) to [uri] and decode a JSON object.
  @protected
  Future<Map<String, dynamic>> postJson(
    Uri uri, {
    Object? body,
    bool jsonHeaders = true,
    required String failure,
    required String invalid,
    String? logDetail,
    Set<int> ok = const {200},
    bool detailFromBody = false,
    Duration timeout = const Duration(seconds: 15),
  }) async {
    if (kDebugMode) {
      debugPrint('$logName POST $uri${logDetail == null ? '' : ' $logDetail'}');
    }
    final response = await _transport
        .sendPost(
          uri,
          client: _client,
          headers: jsonHeaders ? _jsonHeaders : const {},
          body: body == null ? null : jsonEncode(body),
        )
        .timeout(timeout);
    return _decode(
      response,
      ok: ok,
      failure: failure,
      invalid: invalid,
      detailFromBody: detailFromBody,
    );
  }

  /// PATCH [body] as JSON to [uri] and decode a JSON object.
  @protected
  Future<Map<String, dynamic>> patchJson(
    Uri uri, {
    required Object body,
    required String failure,
    required String invalid,
  }) async {
    if (kDebugMode) debugPrint('$logName PATCH $uri');
    final response = await _transport
        .sendPatch(
          uri,
          client: _client,
          headers: _jsonHeaders,
          body: jsonEncode(body),
        )
        .timeout(const Duration(seconds: 15));
    return _decode(
      response,
      ok: const {200},
      failure: failure,
      invalid: invalid,
    );
  }

  /// POST to [uri] expecting `204 No Content`.
  @protected
  Future<void> postNoContent(Uri uri, {required String failure}) async {
    if (kDebugMode) debugPrint('$logName POST $uri');
    final response = await _transport
        .sendPost(uri, client: _client, headers: const {})
        .timeout(const Duration(seconds: 15));
    if (response.statusCode != 204) {
      throw error('$failure (${response.statusCode})');
    }
  }

  Map<String, dynamic> _decode(
    http.Response response, {
    required Set<int> ok,
    required String failure,
    required String invalid,
    String? notFound,
    bool detailFromBody = false,
  }) {
    if (notFound != null && response.statusCode == 404) {
      throw error(notFound);
    }
    if (!ok.contains(response.statusCode)) {
      throw error(
        (detailFromBody ? _errorDetail(response.body) : null) ??
            '$failure (${response.statusCode})',
      );
    }
    final decoded = jsonDecode(response.body);
    if (decoded is! Map<String, dynamic>) throw error(invalid);
    return decoded;
  }

  static String? _errorDetail(String body) {
    final decoded = AppConfig.decodeJson(body);
    if (decoded == null) return null;
    final detail = decoded['detail'];
    if (detail is String && detail.isNotEmpty) return detail;
    return null;
  }

  /// Non-empty, trimmed `name`s of an image-versions `items` list.
  @protected
  List<String> imageVersionNames(Map<String, dynamic> decoded, String invalid) {
    final items = decoded['items'];
    if (items is! List) throw error(invalid);
    return [
      for (final item in items)
        if (item is Map<String, dynamic>)
          if ((item['name'] as Object?) case final String name
              when name.trim().isNotEmpty)
            name.trim(),
    ];
  }

  void dispose() {
    _client.close();
  }
}

/// Base of the catalog repositories' exceptions: a message shown as is.
class CatalogServiceException implements Exception {
  const CatalogServiceException(this.message);

  final String message;

  @override
  String toString() => message;
}
