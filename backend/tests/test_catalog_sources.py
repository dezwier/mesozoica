"""Catalog source registry: group order, flat dinosaur categories, env overrides."""

from __future__ import annotations

import pytest

from app.features.ingestion.catalog_sources import (
    load_catalog_groups,
    resolve_catalog_group_query,
    select_catalog_groups,
)


def test_registry_starts_with_flat_dinosaur_categories():
    groups = load_catalog_groups(apply_env=False)
    assert [group.id for group in groups] == [
        "dinosaur",
        "pterosaur",
        "mammal",
        "bird",
        "reptile",
        "amphibian",
        "fish",
    ]
    dinosaur = groups[0]
    assert dinosaur.enabled is True
    assert [group.id for group in groups if group.enabled] == ["dinosaur"]
    assert dinosaur.phylogeny_root == "Dinosauria"
    assert [(category.title, category.recurse) for category in dinosaur.categories] == [
        ("Category:Dinosaur genera", False),
        ("Category:Feathered dinosaurs", False),
    ]
    assert all(not group.enabled for group in groups[1:])


def test_env_overrides_replace_only_dinosaur_category_titles(monkeypatch):
    monkeypatch.setenv("WIKIPEDIA_DINOSAUR_CATEGORY", "Category:Custom dinosaurs")
    groups = load_catalog_groups()
    dinosaur = next(group for group in groups if group.id == "dinosaur")
    assert [category.title for category in dinosaur.categories] == [
        "Category:Custom dinosaurs",
        "Category:Feathered dinosaurs",
    ]
    mammal = next(group for group in groups if group.id == "mammal")
    assert mammal.categories[0].title == "Category:Prehistoric mammal genera"
    assert mammal.categories[0].recurse is True


def test_select_unknown_group_raises():
    with pytest.raises(ValueError, match="Unknown catalog group: plant"):
        select_catalog_groups(["plant"])


def test_resolve_catalog_group_query():
    assert resolve_catalog_group_query(None) == "dinosaur"
    assert resolve_catalog_group_query("  ") == "dinosaur"
    assert resolve_catalog_group_query("Mammal") == "mammal"
    assert resolve_catalog_group_query("all") is None
    with pytest.raises(ValueError, match="Unknown catalog group: plant"):
        resolve_catalog_group_query("plant")
