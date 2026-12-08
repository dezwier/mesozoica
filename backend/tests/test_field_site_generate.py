"""Tests for procedural field site generation."""

from __future__ import annotations

import random
from collections import Counter
from decimal import Decimal

import pytest
from shapely.geometry import box

from app.shared.data_sources import DATA_SOURCE_ARCHIVE
from app.features.sites.models.site import Site
from app.features.sites.models.site_type import SiteType
from app.features.field.application.field_coordinate_filter import (
    CoordinateSampleConfig,
    CoordinateSampler,
    LandPolygonFilter,
)
from app.features.field.application.field_distributions import (
    ArchiveSiteRef,
    DistributionWeights,
    blend_distributions,
    build_global_distribution,
    closest_distribution,
    nearby_distribution,
    sample_pair,
)


def _archive_site(
    *,
    site_id: int,
    lat: float,
    lon: float,
    period: str = "cretaceous",
    rock_type: str = "sandstone",
) -> Site:
    return Site(
        site_id=site_id,
        latitude=Decimal(str(lat)),
        longitude=Decimal(str(lon)),
        country_code="US",
        state="Montana",
        rock_type=rock_type,
        period=period,
        data_source=DATA_SOURCE_ARCHIVE,
    )


def _site_type(*, period: str, rock_type: str) -> SiteType:
    return SiteType(period=period, rock_type=rock_type)


def _test_coordinate_sampler() -> CoordinateSampler:
    geometry = box(-120.0, 30.0, -70.0, 50.0)
    land_filter = LandPolygonFilter.from_polygons([geometry], source_path="test")
    return CoordinateSampler(land_filter)


def test_blend_renormalizes_when_nearby_empty():
    sites = [
        ArchiveSiteRef(latitude=40.0, longitude=-100.0, period="cretaceous", rock_type="sandstone"),
        ArchiveSiteRef(latitude=41.0, longitude=-101.0, period="jurassic", rock_type="mudstone"),
    ]
    global_counts = build_global_distribution(sites)
    nearby_counts = nearby_distribution(
        sites,
        lat=0.0,
        lon=0.0,
        radius_km=1.0,
    )
    closest_counts = closest_distribution(
        sites,
        lat=0.0,
        lon=0.0,
        neighbor_count=1,
    )

    blended = blend_distributions(
        global_counts=global_counts,
        nearby_counts=nearby_counts,
        closest_counts=closest_counts,
        weights=DistributionWeights(
            global_weight=0.25,
            nearby_weight=0.50,
            closest_weight=0.25,
        ),
    )

    assert sum(nearby_counts.values()) == 0
    assert sum(blended.values()) == pytest.approx(1.0)
    assert ("cretaceous", "sandstone") in blended


def test_sample_pair_respects_weights():
    distribution = {
        ("cretaceous", "sandstone"): 0.9,
        ("jurassic", "mudstone"): 0.1,
    }
    rng = random.Random(0)
    draws = Counter(sample_pair(distribution, rng=rng) for _ in range(1000))
    assert draws[("cretaceous", "sandstone")] > draws[("jurassic", "mudstone")]


def test_coordinate_sampler_respects_min_separation():
    sampler = _test_coordinate_sampler()
    config = CoordinateSampleConfig(max_coordinate_attempts=20, min_separation_km=10_000.0)
    first = sampler.sample(existing=[], config=config, rng=random.Random(1))
    second = sampler.sample(existing=[first] if first else [], config=config, rng=random.Random(2))
    assert first is not None
    assert second is None
