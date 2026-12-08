import 'package:mesozoica/config/api_endpoints.dart';
import 'package:mesozoica/models/dinosaur.dart';
import 'package:mesozoica/models/dinosaur_article.dart';

import 'catalog_repository.dart';

class DinosaurService extends CatalogRepository {
  DinosaurService({super.client, super.transport});

  @override
  String get logName => 'DinosaurService';

  @override
  Exception error(String message) => DinosaurServiceException(message);

  Future<DinosaurListResponse> fetchDinosaurs({
    int limit = 200,
    int offset = 0,
    String sort = 'name',
    String? seed,
    String? q,
    double? maYounger,
    double? maOlder,
    bool hasCustomImage = false,
    bool? llmEnriched,
    Set<String> diets = const {},
    double? lengthMMin,
    double? lengthMMax,
    double? massKgMin,
    double? massKgMax,
    String mode = 'inventory',
    String group = 'dinosaur',
  }) async {
    final uri = ApiEndpoints.dinosaursUri(
      limit: limit,
      offset: offset,
      sort: sort,
      seed: seed,
      q: q,
      maYounger: maYounger,
      maOlder: maOlder,
      hasCustomImage: hasCustomImage,
      llmEnriched: llmEnriched,
      diets: diets,
      lengthMMin: lengthMMin,
      lengthMMax: lengthMMax,
      massKgMin: massKgMin,
      massKgMax: massKgMax,
      mode: mode,
      group: group,
    );
    return DinosaurListResponse.fromJson(
      await getJson(
        uri,
        failure: 'Failed to load dinosaurs',
        invalid: 'Invalid dinosaurs response',
      ),
    );
  }

  Future<DinosaurSummary> fetchDinosaurById(int id) async {
    return DinosaurSummary.fromJson(
      await getJson(
        ApiEndpoints.dinosaurUri(id),
        notFound: 'Dinosaur not found',
        failure: 'Failed to load dinosaur',
        invalid: 'Invalid dinosaur response',
      ),
    );
  }

  Future<DinosaurArticle> fetchDinosaurArticle(int id) async {
    return DinosaurArticle.fromJson(
      await getJson(
        ApiEndpoints.dinosaurArticleUri(id),
        log: false,
        timeout: const Duration(seconds: 20),
        notFound: 'Dinosaur article not found',
        failure: 'Failed to load dinosaur article',
        invalid: 'Invalid dinosaur article response',
      ),
    );
  }

  Future<List<String>> listDinosaurImageVersions() async {
    final decoded = await getJson(
      ApiEndpoints.dinosaurImageVersionsUri(),
      failure: 'Failed to load dinosaur image versions',
      invalid: 'Invalid dinosaur image versions response',
    );
    return imageVersionNames(decoded, 'Invalid dinosaur image versions items');
  }

  Future<DinosaurSummary> collectDinosaur({
    required int dinosaurTypeId,
    required String status,
    required String version,
  }) async {
    return DinosaurSummary.fromJson(
      await postJson(
        ApiEndpoints.dinosaurCollectUri(dinosaurTypeId),
        logDetail: 'status=$status version=$version',
        body: {'status': status, 'version': version},
        failure: 'Failed to collect dinosaur',
        invalid: 'Invalid dinosaur collect response',
      ),
    );
  }

  Future<void> discardDinosaur(int dinosaurId) => postNoContent(
    ApiEndpoints.dinosaurDiscardUri(dinosaurId),
    failure: 'Failed to discard dinosaur',
  );
}

class DinosaurServiceException extends CatalogServiceException {
  const DinosaurServiceException(super.message);
}
