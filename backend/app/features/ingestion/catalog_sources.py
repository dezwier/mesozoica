"""Load the Wikipedia catalog-source registry.

Adding an animal group is a YAML edit. Group order is claim priority.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, replace
from pathlib import Path

import yaml

_YAML_PATH = Path(__file__).with_name("catalog_sources.yaml")
_DINOSAUR_CATEGORY_ENV = "WIKIPEDIA_DINOSAUR_CATEGORY"
_FEATHERED_CATEGORY_ENV = "WIKIPEDIA_FEATHERED_DINOSAUR_CATEGORY"
_DEFAULT_RECURSE_DEPTH = 3


@dataclass(frozen=True)
class CatalogCategory:
    title: str
    recurse: bool = False
    max_depth: int = _DEFAULT_RECURSE_DEPTH


@dataclass(frozen=True)
class CatalogGroup:
    id: str
    label: str
    phylogeny_root: str
    enabled: bool
    categories: tuple[CatalogCategory, ...]


def load_catalog_groups(*, apply_env: bool = True) -> list[CatalogGroup]:
    """Return catalog groups in file order.

    When ``apply_env`` is true, ``WIKIPEDIA_DINOSAUR_CATEGORY`` and
    ``WIKIPEDIA_FEATHERED_DINOSAUR_CATEGORY`` replace the dinosaur group's
    first and second category titles if those variables are set in the
    environment. Unset variables leave the YAML titles in place.
    """
    raw = yaml.safe_load(_YAML_PATH.read_text(encoding="utf-8")) or {}
    groups = _parse_groups(raw)
    if apply_env:
        groups = _apply_dinosaur_env_overrides(groups)
    return groups


def catalog_group_ids() -> list[str]:
    """Group ids in registry order, including disabled groups."""
    return [group.id for group in load_catalog_groups(apply_env=False)]


def select_catalog_groups(group_ids: list[str] | None) -> list[CatalogGroup]:
    """Resolve a wiki-sync group selection.

    ``None`` selects every enabled group. An explicit list may name disabled
    groups and preserves the caller's order. Unknown ids raise ``ValueError``.
    """
    groups = load_catalog_groups()
    if not group_ids:
        return [group for group in groups if group.enabled]
    by_id = {group.id: group for group in groups}
    chosen: list[CatalogGroup] = []
    for raw in group_ids:
        key = raw.strip().casefold()
        group = by_id.get(key)
        if group is None:
            known = ", ".join(by_id)
            raise ValueError(f"Unknown catalog group: {key}. Known groups: {known}")
        chosen.append(group)
    return chosen


def resolve_catalog_group_query(group: str | None) -> str | None:
    """Map a ``group`` query value to a taxon_group filter.

    Omitted or blank means ``dinosaur``. ``all`` means no filter (``None``).
    Any other value must be a registry id.
    """
    if group is None or not group.strip():
        return "dinosaur"
    key = group.strip().casefold()
    if key == "all":
        return None
    known = set(catalog_group_ids())
    if key not in known:
        raise ValueError(f"Unknown catalog group: {key}")
    return key


def group_rank(group_id: str) -> int:
    """Earlier registry groups have a lower rank and win page claims."""
    order = {group.id: index for index, group in enumerate(load_catalog_groups(apply_env=False))}
    return order.get(group_id.strip().casefold(), len(order))


def _parse_groups(raw: object) -> list[CatalogGroup]:
    if not isinstance(raw, dict) or not isinstance(raw.get("groups"), list):
        raise ValueError("catalog_sources.yaml must contain a groups list")
    groups: list[CatalogGroup] = []
    seen: set[str] = set()
    for entry in raw["groups"]:
        if not isinstance(entry, dict):
            raise ValueError("catalog group entries must be mappings")
        group_id = str(entry.get("id") or "").strip().casefold()
        if not group_id:
            raise ValueError("catalog group id is required")
        if group_id in seen:
            raise ValueError(f"duplicate catalog group id: {group_id}")
        seen.add(group_id)
        label = str(entry.get("label") or "").strip()
        phylogeny_root = str(entry.get("phylogeny_root") or "").strip()
        if not label or not phylogeny_root:
            raise ValueError(f"catalog group {group_id} needs label and phylogeny_root")
        categories = _parse_categories(entry.get("categories"), group_id=group_id)
        groups.append(
            CatalogGroup(
                id=group_id,
                label=label,
                phylogeny_root=phylogeny_root,
                enabled=bool(entry.get("enabled", True)),
                categories=tuple(categories),
            )
        )
    if not groups:
        raise ValueError("catalog_sources.yaml has no groups")
    return groups


def _parse_categories(raw: object, *, group_id: str) -> list[CatalogCategory]:
    if not isinstance(raw, list) or not raw:
        raise ValueError(f"catalog group {group_id} needs at least one category")
    categories: list[CatalogCategory] = []
    for entry in raw:
        if isinstance(entry, str):
            title = entry.strip()
            recurse = False
            max_depth = _DEFAULT_RECURSE_DEPTH
        elif isinstance(entry, dict):
            title = str(entry.get("title") or "").strip()
            recurse = bool(entry.get("recurse", False))
            depth_raw = entry.get("max_depth", _DEFAULT_RECURSE_DEPTH)
            if not isinstance(depth_raw, int) or isinstance(depth_raw, bool) or depth_raw < 0:
                raise ValueError(f"catalog group {group_id} max_depth must be a non-negative integer")
            max_depth = depth_raw
        else:
            raise ValueError(f"catalog group {group_id} has an invalid category entry")
        if not title.lower().startswith("category:"):
            raise ValueError(
                f"catalog group {group_id} category {title!r} must start with 'Category:'"
            )
        categories.append(CatalogCategory(title=title, recurse=recurse, max_depth=max_depth))
    return categories


def _apply_dinosaur_env_overrides(groups: list[CatalogGroup]) -> list[CatalogGroup]:
    primary = os.environ.get(_DINOSAUR_CATEGORY_ENV)
    feathered = os.environ.get(_FEATHERED_CATEGORY_ENV)
    if primary is None and feathered is None:
        return groups
    updated: list[CatalogGroup] = []
    for group in groups:
        if group.id != "dinosaur":
            updated.append(group)
            continue
        categories = list(group.categories)
        if primary is not None and primary.strip():
            categories = _replace_category_title(categories, 0, primary.strip())
        if feathered is not None and feathered.strip():
            categories = _replace_category_title(categories, 1, feathered.strip())
        updated.append(replace(group, categories=tuple(categories)))
    return updated


def _replace_category_title(
    categories: list[CatalogCategory],
    index: int,
    title: str,
) -> list[CatalogCategory]:
    if index < len(categories):
        categories[index] = replace(categories[index], title=title)
        return categories
    categories.append(CatalogCategory(title=title))
    return categories
