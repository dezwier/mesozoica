"""Tests for Wikipedia category listing helpers."""

from __future__ import annotations

from unittest.mock import MagicMock

from app.features.ingestion.catalog_sources import (
    CatalogCategory,
    CatalogGroup,
    load_catalog_groups,
)
from app.services.wikipedia_service.category import (
    CategoryMember,
    is_genus_subcategory,
    is_wikipedia_list_title,
    list_category_articles,
    list_dinosaur_sync_batches,
    list_dinosaur_sync_candidates,
    merge_category_members,
)


def _dinosaur_group() -> CatalogGroup:
    return next(group for group in load_catalog_groups(apply_env=False) if group.id == "dinosaur")


def test_is_wikipedia_list_title():
    assert is_wikipedia_list_title(
        "List of non-avian dinosaur species preserved with evidence of feathers"
    )
    assert is_wikipedia_list_title("lists of dinosaurs")
    assert not is_wikipedia_list_title("Tyrannosaurus")
    assert not is_wikipedia_list_title("Liston")


def test_list_category_articles_skips_list_pages():
    client = MagicMock()
    client.action_api.return_value = {
        "query": {
            "categorymembers": [
                {"pageid": 1, "title": "Archaeopteryx"},
                {
                    "pageid": 2,
                    "title": (
                        "List of non-avian dinosaur species preserved "
                        "with evidence of feathers"
                    ),
                },
                {"pageid": 3, "title": "Velociraptor"},
            ]
        }
    }

    members = list_category_articles(client, "Category:Feathered dinosaurs")

    assert [member.title for member in members] == [
        "Archaeopteryx",
        "Velociraptor",
    ]


def test_merge_category_members_deduplicates_by_page_id():
    primary = [
        CategoryMember(page_id=1, title="Tyrannosaurus"),
        CategoryMember(page_id=2, title="Velociraptor"),
    ]
    feathered = [
        CategoryMember(page_id=1, title="Tyrannosaurus"),
        CategoryMember(page_id=3, title="Archaeopteryx"),
    ]

    merged = merge_category_members(primary, feathered)

    assert [member.title for member in merged] == [
        "Tyrannosaurus",
        "Velociraptor",
        "Archaeopteryx",
    ]


def test_merge_category_members_deduplicates_by_title_when_page_id_missing():
    primary = [CategoryMember(page_id=0, title="Archaeopteryx")]
    feathered = [CategoryMember(page_id=0, title="archaeopteryx")]

    merged = merge_category_members(primary, feathered)

    assert len(merged) == 1
    assert merged[0].title == "Archaeopteryx"


def test_list_dinosaur_sync_batches_returns_separate_categories(monkeypatch):
    client = MagicMock()
    calls: list[str | None] = []
    group = _dinosaur_group()
    titles = [category.title for category in group.categories]

    def fake_list_category(_client, category, *, max_pages=None):
        calls.append(category)
        if category == titles[0]:
            return [CategoryMember(page_id=1, title="Tyrannosaurus")]
        if category == titles[1]:
            return [
                CategoryMember(page_id=1, title="Tyrannosaurus"),
                CategoryMember(page_id=2, title="Archaeopteryx"),
            ]
        raise AssertionError(f"unexpected category: {category}")

    monkeypatch.setattr(
        "app.services.wikipedia_service.category.list_category_articles",
        fake_list_category,
    )

    batches = list_dinosaur_sync_batches(client, groups=[group])

    assert calls == titles
    assert [name for name, _ in batches] == titles
    assert [member.title for _, members in batches for member in members] == [
        "Tyrannosaurus",
        "Archaeopteryx",
    ]
    assert [member.taxon_group for _, members in batches for member in members] == [
        "dinosaur",
        "dinosaur",
    ]


def test_list_dinosaur_sync_candidates_merges_default_categories(monkeypatch):
    client = MagicMock()
    calls: list[str | None] = []
    group = _dinosaur_group()
    titles = [category.title for category in group.categories]

    def fake_list_category(_client, category, *, max_pages=None):
        calls.append(category)
        if category == titles[0]:
            return [CategoryMember(page_id=1, title="Tyrannosaurus")]
        if category == titles[1]:
            return [
                CategoryMember(page_id=1, title="Tyrannosaurus"),
                CategoryMember(page_id=2, title="Archaeopteryx"),
            ]
        raise AssertionError(f"unexpected category: {category}")

    monkeypatch.setattr(
        "app.services.wikipedia_service.category.list_category_articles",
        fake_list_category,
    )

    members = list_dinosaur_sync_candidates(client, groups=[group])

    assert calls == titles
    assert [member.title for member in members] == ["Tyrannosaurus", "Archaeopteryx"]


def test_list_dinosaur_sync_batches_honors_explicit_category(monkeypatch):
    client = MagicMock()

    monkeypatch.setattr(
        "app.services.wikipedia_service.category.list_category_articles",
        lambda *_args, **_kwargs: [CategoryMember(page_id=9, title="OnlyOne")],
    )

    batches = list_dinosaur_sync_batches(
        client,
        category="Category:Custom",
        max_pages=5,
    )

    assert batches == [
        (
            "Category:Custom",
            [
                CategoryMember(
                    page_id=9,
                    title="OnlyOne",
                    taxon_group="dinosaur",
                    source_category="Category:Custom",
                )
            ],
        )
    ]


def test_list_dinosaur_sync_candidates_honors_explicit_category(monkeypatch):
    client = MagicMock()

    monkeypatch.setattr(
        "app.services.wikipedia_service.category.list_category_articles",
        lambda *_args, **_kwargs: [CategoryMember(page_id=9, title="OnlyOne")],
    )

    members = list_dinosaur_sync_candidates(
        client,
        category="Category:Custom",
        max_pages=5,
    )

    assert [member.title for member in members] == ["OnlyOne"]


def test_list_dinosaur_sync_batches_applies_global_max_pages(monkeypatch):
    client = MagicMock()
    group = _dinosaur_group()
    primary = group.categories[0].title

    def fake_list_category(_client, category, *, max_pages=None):
        if category == primary:
            return [
                CategoryMember(page_id=1, title="A"),
                CategoryMember(page_id=2, title="B"),
            ]
        return [CategoryMember(page_id=3, title="C")]

    monkeypatch.setattr(
        "app.services.wikipedia_service.category.list_category_articles",
        fake_list_category,
    )

    batches = list_dinosaur_sync_batches(client, groups=[group], max_pages=2)

    assert [member.title for _, members in batches for member in members] == ["A", "B"]


def test_list_dinosaur_sync_candidates_applies_global_max_pages(monkeypatch):
    client = MagicMock()
    group = _dinosaur_group()
    primary = group.categories[0].title

    def fake_list_category(_client, category, *, max_pages=None):
        if category == primary:
            return [
                CategoryMember(page_id=1, title="A"),
                CategoryMember(page_id=2, title="B"),
            ]
        return [CategoryMember(page_id=3, title="C")]

    monkeypatch.setattr(
        "app.services.wikipedia_service.category.list_category_articles",
        fake_list_category,
    )

    members = list_dinosaur_sync_candidates(client, groups=[group], max_pages=2)

    assert [member.title for member in members] == ["A", "B"]


def test_default_batches_start_with_registry_dinosaur_categories(monkeypatch):
    client = MagicMock()
    calls: list[str] = []
    sub_calls: list[str] = []
    dinosaur = _dinosaur_group()

    def fake_list_category(_client, category, *, max_pages=None):
        calls.append(category)
        return []

    def fake_subcategories(_client, category):
        sub_calls.append(category)
        return []

    monkeypatch.setattr(
        "app.services.wikipedia_service.category.list_category_articles",
        fake_list_category,
    )
    monkeypatch.setattr(
        "app.services.wikipedia_service.category.list_category_subcategories",
        fake_subcategories,
    )

    list_dinosaur_sync_batches(client)

    assert calls[:2] == [category.title for category in dinosaur.categories]
    enabled = [group for group in load_catalog_groups(apply_env=False) if group.enabled]
    recurse_titles = [
        category.title
        for group in enabled
        for category in group.categories
        if category.recurse
    ]
    assert sub_calls == recurse_titles
    assert "Category:Dinosaur genera" not in sub_calls


def test_is_genus_subcategory_skips_lists_and_meta_pages():
    assert is_genus_subcategory("Category:Placoderm genera")
    assert is_genus_subcategory("Category:Prehistoric mammal genera")
    assert not is_genus_subcategory("Category:Lists of prehistoric fish genera (alphabetic)")
    assert not is_genus_subcategory("Category:Monotypic prehistoric fish genera")
    assert not is_genus_subcategory("Category:Mammal genera with one living species")
    assert not is_genus_subcategory("Category:Feathered dinosaurs")


def test_recurse_follows_genus_subcategories_only():
    group = CatalogGroup(
        id="fish",
        label="Fish",
        phylogeny_root="Chordata",
        enabled=True,
        categories=(
            CatalogCategory(title="Category:Prehistoric fish genera", recurse=True, max_depth=2),
        ),
    )
    client = MagicMock()

    def action_api(params):
        title = params["cmtitle"]
        if params["cmtype"] == "subcat" and title == "Category:Prehistoric fish genera":
            return {
                "query": {
                    "categorymembers": [
                        {"title": "Category:Lists of prehistoric fish genera (alphabetic)"},
                        {"title": "Category:Placoderm genera"},
                        {"title": "Category:Monotypic prehistoric fish genera"},
                    ]
                }
            }
        if params["cmtype"] == "page" and title == "Category:Prehistoric fish genera":
            return {"query": {"categorymembers": [{"pageid": 1, "title": "RootFish"}]}}
        if params["cmtype"] == "page" and title == "Category:Placoderm genera":
            return {
                "query": {"categorymembers": [{"pageid": 2, "title": "Dunkleosteus"}]}
            }
        return {"query": {"categorymembers": []}}

    client.action_api.side_effect = action_api
    batches = list_dinosaur_sync_batches(client, groups=[group])
    members = [member for _, batch in batches for member in batch]
    assert [member.title for member in members] == ["RootFish", "Dunkleosteus"]
    assert {member.taxon_group for member in members} == {"fish"}
    assert [member.source_category for member in members] == [
        "Category:Prehistoric fish genera",
        "Category:Placoderm genera",
    ]


def test_earlier_group_keeps_duplicate_page(monkeypatch):
    dinosaur = CatalogGroup(
        id="dinosaur",
        label="Dinosaurs",
        phylogeny_root="Dinosauria",
        enabled=True,
        categories=(CatalogCategory(title="Category:Dinosaur genera"),),
    )
    mammal = CatalogGroup(
        id="mammal",
        label="Mammals",
        phylogeny_root="Mammalia",
        enabled=True,
        categories=(CatalogCategory(title="Category:Prehistoric mammal genera"),),
    )
    client = MagicMock()

    def fake_list_category(_client, category, *, max_pages=None):
        if category == "Category:Dinosaur genera":
            return [CategoryMember(page_id=1, title="Archaeopteryx")]
        if category == "Category:Prehistoric mammal genera":
            return [
                CategoryMember(page_id=1, title="Archaeopteryx"),
                CategoryMember(page_id=2, title="Mammut"),
            ]
        raise AssertionError(category)

    monkeypatch.setattr(
        "app.services.wikipedia_service.category.list_category_articles",
        fake_list_category,
    )
    batches = list_dinosaur_sync_batches(client, groups=[dinosaur, mammal])

    members = [member for _, batch in batches for member in batch]
    assert [(member.title, member.taxon_group) for member in members] == [
        ("Archaeopteryx", "dinosaur"),
        ("Mammut", "mammal"),
    ]
