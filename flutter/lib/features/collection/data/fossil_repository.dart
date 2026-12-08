import 'package:mesozoica/config/api_endpoints.dart';
import 'package:mesozoica/models/catalog_data_source.dart';
import 'package:mesozoica/models/fossil.dart';

import 'catalog_repository.dart';

class FossilService extends CatalogRepository {
  FossilService({super.client, super.transport});

  @override
  String get logName => 'FossilService';

  @override
  Exception error(String message) => FossilServiceException(message);

  Future<FossilListResponse> fetchFossils({
    int limit = 200,
    int offset = 0,
    String sort = 'name',
    String? seed,
    String? q,
    String? dinoQ,
    String? fossilQ,
    double? maYounger,
    double? maOlder,
    bool hasCustomImage = false,
    bool hasCustomFossilImage = false,
    bool? llmEnriched,
    int? dinosaurId,
    CatalogDataSource dataSource = CatalogDataSource.archive,
    bool includeHidden = false,
  }) async {
    final uri = ApiEndpoints.fossilsUri(
      limit: limit,
      offset: offset,
      sort: sort,
      seed: seed,
      q: q,
      dinoQ: dinoQ,
      fossilQ: fossilQ,
      maYounger: maYounger,
      maOlder: maOlder,
      hasCustomImage: hasCustomImage,
      hasCustomFossilImage: hasCustomFossilImage,
      llmEnriched: llmEnriched,
      dinosaurId: dinosaurId,
      dataSource: dataSource,
      includeHidden: includeHidden,
    );
    return FossilListResponse.fromJson(
      await getJson(
        uri,
        failure: 'Failed to load fossils',
        invalid: 'Invalid fossils response',
      ),
    );
  }

  Future<FossilListResponse> fetchFossilsForDinosaur(
    int dinosaurId, {
    int limit = 200,
    int offset = 0,
    CatalogDataSource dataSource = CatalogDataSource.archive,
    bool includeHidden = false,
  }) async {
    return fetchFossils(
      limit: limit,
      offset: offset,
      sort: 'random',
      seed: 'dinosaur-$dinosaurId',
      dinosaurId: dinosaurId,
      dataSource: dataSource,
      includeHidden: includeHidden,
    );
  }

  Future<FossilSummary> fetchFossilById(
    int id, {
    CatalogDataSource dataSource = CatalogDataSource.archive,
  }) async {
    return FossilSummary.fromJson(
      await getJson(
        ApiEndpoints.fossilUri(id, dataSource: dataSource),
        notFound: 'Fossil not found',
        failure: 'Failed to load fossil',
        invalid: 'Invalid fossil response',
      ),
    );
  }

  Future<FossilSummary> setFossilStatus({
    required int fossilId,
    required String status,
  }) async {
    return FossilSummary.fromJson(
      await postJson(
        ApiEndpoints.fossilStatusUri(fossilId),
        logDetail: 'status=$status',
        body: {'status': status},
        failure: 'Failed to set fossil status',
        invalid: 'Invalid fossil status response',
      ),
    );
  }

  Future<void> discardFossil(int fossilId) => postNoContent(
    ApiEndpoints.fossilDiscardUri(fossilId),
    failure: 'Failed to discard fossil',
  );
}

class FossilServiceException extends CatalogServiceException {
  const FossilServiceException(super.message);
}
