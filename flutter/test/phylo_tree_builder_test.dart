import 'package:flutter_test/flutter_test.dart';
import 'package:mesozoica/models/dinosaur.dart';
import 'package:mesozoica/utils/phylo_tree_builder.dart';

DinosaurSummary _dino({
  required int id,
  required String name,
  required Map<String, dynamic> cladogram,
}) {
  return DinosaurSummary(
    id: id,
    name: name,
    wikipediaTitle: name,
    cladogram: cladogram,
  );
}

void main() {
  const builder = PhyloTreeBuilder();

  test('merges dinosaurs sharing a common lineage path', () {
    final result = builder.build([
      _dino(
        id: 1,
        name: 'Tyrannosaurus',
        cladogram: {
          'clade': 'Dinosauria',
          'clade_2': 'Theropoda',
          'family': 'Tyrannosauridae',
          'genus': 'Tyrannosaurus',
        },
      ),
      _dino(
        id: 2,
        name: 'Velociraptor',
        cladogram: {
          'clade': 'Dinosauria',
          'clade_2': 'Theropoda',
          'family': 'Dromaeosauridae',
          'genus': 'Velociraptor',
        },
      ),
    ]);

    expect(result.placedCount, 2);
    expect(result.unplacedCount, 0);
    // Single-child Dinosauria → Theropoda is pruned; root is the owned LCA.
    expect(result.root.name, 'Theropoda');
    expect(result.root.depth, 0);
    expect(result.root.children, hasLength(2));

    final tyrannosauridae = result.root.findChildByName('Tyrannosauridae');
    expect(tyrannosauridae, isNotNull);
    expect(tyrannosauridae!.depth, 1);
    final tyrannosaurus = tyrannosauridae.findChildByName('Tyrannosaurus');
    expect(tyrannosaurus?.dinosaurs.single.id, 1);
  });

  test('keeps Dinosauria when owned dinos span multiple major clades', () {
    final result = builder.build([
      _dino(
        id: 1,
        name: 'Tyrannosaurus',
        cladogram: {
          'clade': 'Dinosauria',
          'clade_2': 'Saurischia',
          'clade_3': 'Theropoda',
          'genus': 'Tyrannosaurus',
        },
      ),
      _dino(
        id: 2,
        name: 'Triceratops',
        cladogram: {
          'clade': 'Dinosauria',
          'clade_2': 'Ornithischia',
          'clade_3': 'Ceratopsia',
          'genus': 'Triceratops',
        },
      ),
    ]);

    expect(result.root.name, 'Dinosauria');
    expect(result.root.children, hasLength(2));
    expect(result.root.findChildByName('Saurischia'), isNotNull);
    expect(result.root.findChildByName('Ornithischia'), isNotNull);
  });

  test('places a mammal lineage when the root is Mammalia', () {
    final result = builder.build(
      [
        _dino(
          id: 1,
          name: 'Mammut',
          cladogram: {
            'kingdom': 'Animalia',
            'phylum': 'Chordata',
            'class': 'Mammalia',
            'order': 'Proboscidea',
            'genus': 'Mammut',
          },
        ),
      ],
      rootName: 'Mammalia',
    );

    expect(result.placedCount, 1);
    expect(result.unplacedCount, 0);
    // A single-child chain prunes to the genus, which only happens after
    // Mammalia is accepted as the lineage start.
    expect(result.root.name, 'Mammut');
  });

  test('skips dinosaurs without Dinosauria in cladogram', () {
    final result = builder.build([
      _dino(
        id: 1,
        name: 'Mystery',
        cladogram: {'kingdom': 'Animalia', 'phylum': 'Chordata'},
      ),
      _dino(
        id: 2,
        name: 'Tyrannosaurus',
        cladogram: {'clade': 'Dinosauria', 'genus': 'Tyrannosaurus'},
      ),
    ]);

    expect(result.placedCount, 1);
    expect(result.unplacedCount, 1);
    expect(result.totalGenera, 1);
    // Single placed path collapses to the genus leaf.
    expect(result.root.name, 'Tyrannosaurus');
    expect(result.root.dinosaurs.single.id, 2);
  });

  test('attaches multiple records under the same genus name', () {
    final result = builder.build([
      _dino(
        id: 1,
        name: 'Tyrannosaurus',
        cladogram: {'clade': 'Dinosauria', 'genus': 'Tyrannosaurus'},
      ),
      _dino(
        id: 2,
        name: 'Tyrannosaurus (alt)',
        cladogram: {'clade': 'Dinosauria', 'genus': 'Tyrannosaurus'},
      ),
    ]);

    expect(result.root.name, 'Tyrannosaurus');
    expect(result.root.dinosaurs, hasLength(2));
    expect(result.root.dinosaurs.map((d) => d.id), containsAll([1, 2]));
  });

  test('merges clade variants with different whitespace or markers', () {
    final result = builder.build([
      _dino(
        id: 1,
        name: 'Brachiosaurus',
        cladogram: {
          'clade': 'Dinosauria',
          'clade_2': 'Saurischia',
          'clade_3': 'Sauropodomorpha',
          'genus': 'Brachiosaurus',
        },
      ),
      _dino(
        id: 2,
        name: 'Diplodocus',
        cladogram: {
          'clade': 'Dinosauria',
          'clade_2': 'Saurischia',
          'clade_3': ' † Sauropodomorpha ',
          'genus': 'Diplodocus',
        },
      ),
      _dino(
        id: 3,
        name: 'Allosaurus',
        cladogram: {
          'clade': 'Dinosauria',
          'clade_2': 'Saurischia',
          'clade_3': 'Theropoda',
          'genus': 'Allosaurus',
        },
      ),
    ]);

    // Shared Saurischia path is pruned; root is the LCA of owned dinos.
    expect(result.root.name, 'Saurischia');
    expect(result.root.children, hasLength(2));

    final sauropodomorpha = result.root.findChildByName('Sauropodomorpha');
    expect(sauropodomorpha, isNotNull);
    expect(sauropodomorpha!.children, hasLength(2));
    expect(
      sauropodomorpha.children.map((child) => child.name),
      containsAll(['Brachiosaurus', 'Diplodocus']),
    );
  });

  test('orders all leaves before branches, then by nest depth and A-Z', () {
    final result = builder.build([
      _dino(
        id: 1,
        name: 'Allosaurus',
        cladogram: {
          'clade': 'Dinosauria',
          'clade_2': 'Theropoda',
          'genus': 'Allosaurus',
        },
      ),
      _dino(
        id: 2,
        name: 'Tyrannosaurus',
        cladogram: {
          'clade': 'Dinosauria',
          'clade_2': 'Theropoda',
          'clade_3': 'Coelurosauria',
          'genus': 'Tyrannosaurus',
        },
      ),
      _dino(
        id: 3,
        name: 'Zuniceratops',
        cladogram: {
          'clade': 'Dinosauria',
          'clade_2': 'Theropoda',
          'genus': 'Zuniceratops',
        },
      ),
    ]);

    expect(result.root.name, 'Theropoda');
    expect(result.root.children, hasLength(3));
    expect(result.root.children.map((child) => child.name).toList(), [
      'Allosaurus',
      'Zuniceratops',
      'Coelurosauria',
    ]);
  });

  test('orders branches with shallower nesting before deeper ones', () {
    final result = builder.build([
      _dino(
        id: 1,
        name: 'Tyrannosaurus',
        cladogram: {
          'clade': 'Dinosauria',
          'clade_2': 'Theropoda',
          'clade_3': 'Coelurosauria',
          'clade_4': 'Maniraptoriformes',
          'genus': 'Tyrannosaurus',
        },
      ),
      _dino(
        id: 2,
        name: 'Allosaurus',
        cladogram: {
          'clade': 'Dinosauria',
          'clade_2': 'Theropoda',
          'clade_3': 'Carnosauria',
          'genus': 'Allosaurus',
        },
      ),
    ]);

    expect(result.root.name, 'Theropoda');
    expect(result.root.children, hasLength(2));
    expect(result.root.children.first.name, 'Carnosauria');
    expect(result.root.children.first.branchNestDepth, 1);
    expect(result.root.children[1].name, 'Coelurosauria');
    expect(result.root.children[1].branchNestDepth, 2);
  });

  test('sorts leaves alphabetically within the leaf group', () {
    final result = builder.build([
      _dino(
        id: 1,
        name: 'Zuniceratops',
        cladogram: {
          'clade': 'Dinosauria',
          'clade_2': 'Theropoda',
          'genus': 'Zuniceratops',
        },
      ),
      _dino(
        id: 2,
        name: 'Allosaurus',
        cladogram: {
          'clade': 'Dinosauria',
          'clade_2': 'Theropoda',
          'genus': 'Allosaurus',
        },
      ),
    ]);

    expect(result.root.name, 'Theropoda');
    expect(result.root.children.map((child) => child.name).toList(), [
      'Allosaurus',
      'Zuniceratops',
    ]);
  });
}
