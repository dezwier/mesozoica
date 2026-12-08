/// One page of a catalog list as the API returned it.
abstract interface class CatalogPage<T> {
  List<T> get items;
  bool get hasMore;
  int get total;
}
