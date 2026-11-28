"""List Wikipedia category members."""

from __future__ import annotations

from dataclasses import dataclass

from app.core.config import settings
from app.features.ingestion.catalog_sources import (
    CatalogGroup,
    load_catalog_groups,
    select_catalog_groups,
)
from app.features.ingestion.infrastructure.wikipedia.client import WikipediaClient

_SUBCATEGORY_SKIP_MARKERS = ("list of", "lists of", "monotypic", "living species")


@dataclass(frozen=True)
class CategoryMember:
    page_id: int
    title: str
    taxon_group: str = "dinosaur"
    source_category: str | None = None


def is_wikipedia_list_title(title: str) -> bool:
    """True for Wikipedia list/meta pages that are not genus articles."""
    key = title.strip().casefold()
    return key.startswith("list of ") or key.startswith("lists of ")


def is_genus_subcategory(title: str) -> bool:
    """True for subcategory titles the recursive catalog walk may follow."""
    key = title.strip().casefold()
    if key.startswith("category:"):
        key = key[len("category:") :].strip()
    if " genera" not in f" {key}":
        return False
    return not any(marker in key for marker in _SUBCATEGORY_SKIP_MARKERS)


def default_wikipedia_dinosaur_categories() -> list[str]:
    """Wikipedia categories configured for the dinosaur catalog group."""
    for group in load_catalog_groups():
        if group.id == "dinosaur":
            return [category.title for category in group.categories]
    return []


def merge_category_members(*member_lists: list[CategoryMember]) -> list[CategoryMember]:
    """Merge category member lists, deduplicating by page id then title."""
    seen_page_ids: set[int] = set()
    seen_titles: set[str] = set()
    merged: list[CategoryMember] = []

    for members in member_lists:
        for member in members:
            if member.page_id and member.page_id in seen_page_ids:
                continue
            title_key = member.title.casefold()
            if title_key in seen_titles:
                continue
            if member.page_id:
                seen_page_ids.add(member.page_id)
            seen_titles.add(title_key)
            merged.append(member)

    return merged


def list_catalog_sync_batches(
    client: WikipediaClient,
    *,
    category: str | None = None,
    max_pages: int | None = None,
    groups: list[CatalogGroup] | None = None,
    group_id: str | None = None,
) -> list[tuple[str, list[CategoryMember]]]:
    """Return sync batches per category, in group order, with deduplication.

    The first group that contains a page keeps it. ``category`` replaces the
    registry with a single category tagged ``group_id`` (default ``dinosaur``).
    """
    if category is not None:
        gid = (group_id or "dinosaur").strip().casefold()
        members = _tag_members(
            list_category_articles(client, category, max_pages=max_pages),
            taxon_group=gid,
            source_category=category,
        )
        return [(category, members)]

    selected = groups if groups is not None else select_catalog_groups(None)
    batches: list[tuple[str, list[CategoryMember]]] = []
    seen_page_ids: set[int] = set()
    seen_titles: set[str] = set()
    seen_categories: set[str] = set()
    remaining = max_pages

    for group in selected:
        for source in group.categories:
            members = _collect_category_tree(
                client,
                source.title,
                taxon_group=group.id,
                recurse=source.recurse,
                max_depth=source.max_depth,
                seen_categories=seen_categories,
            )
            batch: list[CategoryMember] = []
            for member in members:
                if member.page_id and member.page_id in seen_page_ids:
                    continue
                title_key = member.title.casefold()
                if title_key in seen_titles:
                    continue
                if member.page_id:
                    seen_page_ids.add(member.page_id)
                seen_titles.add(title_key)
                batch.append(member)
                if remaining is not None:
                    remaining -= 1
                    if remaining <= 0:
                        break
            if batch:
                batches.append((source.title, batch))
            if remaining is not None and remaining <= 0:
                return batches

    return batches


def list_dinosaur_sync_batches(
    client: WikipediaClient,
    *,
    category: str | None = None,
    max_pages: int | None = None,
    groups: list[CatalogGroup] | None = None,
    group_id: str | None = None,
) -> list[tuple[str, list[CategoryMember]]]:
    """Return catalog sync batches. Name kept for the existing wiki job."""
    return list_catalog_sync_batches(
        client,
        category=category,
        max_pages=max_pages,
        groups=groups,
        group_id=group_id,
    )


def list_dinosaur_sync_candidates(
    client: WikipediaClient,
    *,
    category: str | None = None,
    max_pages: int | None = None,
    groups: list[CatalogGroup] | None = None,
    group_id: str | None = None,
) -> list[CategoryMember]:
    """Return a flat, deduplicated candidate list (selected categories merged)."""
    batches = list_dinosaur_sync_batches(
        client,
        category=category,
        max_pages=max_pages,
        groups=groups,
        group_id=group_id,
    )
    return merge_category_members(*(members for _, members in batches))


def list_category_subcategories(
    client: WikipediaClient,
    category: str,
) -> list[str]:
    """Return genus-like subcategory titles directly under ``category``."""
    titles: list[str] = []
    continue_token: str | None = None

    while True:
        params: dict[str, str | int] = {
            "action": "query",
            "list": "categorymembers",
            "cmtitle": category,
            "cmtype": "subcat",
            "cmlimit": "max",
        }
        if continue_token:
            params["cmcontinue"] = continue_token

        data = client.action_api(params)
        for item in data.get("query", {}).get("categorymembers", []):
            title = str(item["title"])
            if is_genus_subcategory(title):
                titles.append(title)

        cont = data.get("continue", {})
        continue_token = cont.get("cmcontinue")
        if not continue_token:
            break

    return titles


def _tag_members(
    members: list[CategoryMember],
    *,
    taxon_group: str,
    source_category: str,
) -> list[CategoryMember]:
    return [
        CategoryMember(
            page_id=member.page_id,
            title=member.title,
            taxon_group=taxon_group,
            source_category=source_category,
        )
        for member in members
    ]


def _collect_category_tree(
    client: WikipediaClient,
    category: str,
    *,
    taxon_group: str,
    recurse: bool,
    max_depth: int,
    seen_categories: set[str],
    depth: int = 0,
) -> list[CategoryMember]:
    key = category.strip().casefold()
    if key in seen_categories:
        return []
    seen_categories.add(key)

    members = _tag_members(
        list_category_articles(client, category, max_pages=None),
        taxon_group=taxon_group,
        source_category=category,
    )
    if not recurse or depth >= max_depth:
        return members

    for subcategory in list_category_subcategories(client, category):
        members.extend(
            _collect_category_tree(
                client,
                subcategory,
                taxon_group=taxon_group,
                recurse=True,
                max_depth=max_depth,
                seen_categories=seen_categories,
                depth=depth + 1,
            )
        )
    return members


def list_category_articles(
    client: WikipediaClient,
    category: str | None = None,
    *,
    max_pages: int | None = None,
) -> list[CategoryMember]:
    """Return article titles in a Wikipedia category (namespace 0 only)."""
    defaults = default_wikipedia_dinosaur_categories()
    cmtitle = category or (defaults[0] if defaults else settings.wikipedia_dinosaur_category)
    cap = max_pages if max_pages is not None else settings.wikipedia_sync_max_pages

    members: list[CategoryMember] = []
    continue_token: str | None = None

    while True:
        params: dict[str, str | int] = {
            "action": "query",
            "list": "categorymembers",
            "cmtitle": cmtitle,
            "cmtype": "page",
            "cmnamespace": 0,
            "cmlimit": "max",
        }
        if continue_token:
            params["cmcontinue"] = continue_token

        data = client.action_api(params)
        for item in data.get("query", {}).get("categorymembers", []):
            title = str(item["title"])
            if is_wikipedia_list_title(title):
                continue
            members.append(
                CategoryMember(
                    page_id=int(item["pageid"]),
                    title=title,
                )
            )
            if cap is not None and len(members) >= cap:
                return members

        cont = data.get("continue", {})
        continue_token = cont.get("cmcontinue")
        if not continue_token:
            break

    return members
