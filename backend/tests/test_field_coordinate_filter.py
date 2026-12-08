"""Tests for field coordinate filter/enrich split."""

from __future__ import annotations

import random
from pathlib import Path

import pytest
from shapely.geometry import box

from app.features.field.application.field_coordinate_enrich import CoordinateEnrichment, enrich_coordinate
from app.features.field.application.field_coordinate_filter import (
    CompositeCoordinateFilter,
    CoordinateSampleConfig,
    CoordinateSampler,
    LandPolygonFilter,
    PolygonSetFilter,
    WaterExclusionFilter,
    build_coordinate_filter,
    build_osm_coordinate_filter,
    load_land_polygon_filter,
    resolve_land_mask_path,
    warm_coordinate_filter_cache,
)


def clear_coordinate_filter_cache() -> None:
    """Forget the cached polygon filters, so a test can point them at other data."""
    from app.features.field.application import field_coordinate_filter as f

    f.resolve_coordinate_data_dir.cache_clear()
    f.load_osm_land_filter.cache_clear()
    f.load_osm_water_exclusion_filter.cache_clear()
    f.load_land_polygon_filter.cache_clear()

def test_polygon_set_filter_uses_spatial_index():
    land = PolygonSetFilter.from_polygons(
        [box(-1.0, -1.0, 1.0, 1.0), box(10.0, 10.0, 11.0, 11.0)],
        name="land",
        source_path="test",
    )

    assert land.allows(0.0, 0.0) is True
    assert land.allows(0.0, 5.0) is False
    assert land.allows(10.5, 10.5) is True


def test_water_exclusion_filter_rejects_water_points():
    land = PolygonSetFilter.from_polygons(
        [box(-2.0, -2.0, 2.0, 2.0)],
        name="land",
        source_path="test",
    )
    water = PolygonSetFilter.from_polygons(
        [box(-0.5, -0.5, 0.5, 0.5)],
        name="water",
        source_path="test",
    )
    filt = CompositeCoordinateFilter([land, WaterExclusionFilter(water)])

    assert filt.allows(1.5, 1.5) is True
    assert filt.allows(0.0, 0.0) is False


def test_coordinate_sampler_rejects_points_outside_filter():
    land = LandPolygonFilter.from_polygons([box(-1.0, -1.0, 1.0, 1.0)], source_path="test")
    sampler = CoordinateSampler(land)
    config = CoordinateSampleConfig(max_coordinate_attempts=50, min_separation_km=0.0)

    sample = sampler.sample(existing=[], config=config, rng=random.Random(0))

    assert sample is not None
    lat, lon = sample
    assert -1.0 <= lon <= 1.0
    assert -1.0 <= lat <= 1.0


def test_load_land_polygon_filter_is_cached():
    clear_coordinate_filter_cache()
    path = str(resolve_land_mask_path())
    first = load_land_polygon_filter(path)
    second = load_land_polygon_filter(path)
    assert first is second


def test_warm_coordinate_filter_cache_requires_osm_or_override(monkeypatch):
    monkeypatch.setattr(
        "app.features.field.application.field_coordinate_filter.osm_coordinate_masks_available",
        lambda: False,
    )
    clear_coordinate_filter_cache()
    with pytest.raises(RuntimeError, match="OSM coordinate masks required"):
        warm_coordinate_filter_cache()


def test_build_coordinate_filter_allows_land_mask_override():
    clear_coordinate_filter_cache()
    filt = build_coordinate_filter(
        land_mask_path=str(resolve_land_mask_path()),
    )
    assert filt.name == "land"
    assert isinstance(filt, LandPolygonFilter)
    assert filt.polygon_count > 1000


def test_build_osm_coordinate_filter_requires_masks(monkeypatch):
    monkeypatch.setattr(
        "app.features.field.application.field_coordinate_filter.osm_coordinate_masks_available",
        lambda: False,
    )
    clear_coordinate_filter_cache()
    with pytest.raises(RuntimeError, match="OSM coordinate masks required"):
        build_osm_coordinate_filter()


def test_resolve_coordinate_data_dir_falls_back_to_local_masks(monkeypatch):
    from app.features.field.application.field_coordinate_filter import (
        DEFAULT_DATA_DIR,
        resolve_coordinate_data_dir,
    )

    monkeypatch.setenv("FIELD_COORDINATE_DATA_DIR", "/data")
    clear_coordinate_filter_cache()
    monkeypatch.setattr(
        "app.features.field.application.field_coordinate_filter._osm_masks_available_at",
        lambda path: path == DEFAULT_DATA_DIR,
    )
    assert resolve_coordinate_data_dir() == DEFAULT_DATA_DIR


def test_enrich_coordinate_returns_structured_metadata(monkeypatch):
    monkeypatch.setattr(
        "app.features.field.application.field_coordinate_enrich.lookup_country_state",
        lambda lat, lon: ("US", "Montana"),
    )

    enrichment = enrich_coordinate(40.0, -100.0)

    assert enrichment == CoordinateEnrichment(country_code="US", state="Montana")


# ---- Tiled OSM filter: polygons read per 1° tile from an indexed GeoPackage ----------


def _write_masks(root: Path) -> None:
    """Small land/water masks: land spans several tiles; water is a lake inside it."""
    from app.features.field.application.field_coordinate_geodata import write_shapefile_polygons

    land = [
        box(0.5, 0.5, 2.5, 1.5),  # across the tile edges at lon 1 and 2
        box(-3.2, -2.9, -2.1, -0.4),
        box(10.6, 10.6, 11.4, 11.2),
    ]
    water = [box(1.9, 0.9, 2.2, 1.2)]  # straddles lon 2
    write_shapefile_polygons(root / "osm" / "land" / "land_polygons.shp", land)
    write_shapefile_polygons(root / "osm" / "water" / "water_polygons.shp", water)


def test_tiled_filter_answers_like_the_whole_polygon_set(tmp_path):
    from app.features.field.application.field_coordinate_filter import (
        TiledPolygonSetFilter,
        ensure_osm_geopackage,
    )
    from app.features.field.application.field_coordinate_geodata import read_shapefile_polygons

    _write_masks(tmp_path)
    land_dir = tmp_path / "osm" / "land"
    whole = PolygonSetFilter.from_polygons(
        read_shapefile_polygons(land_dir / "land_polygons.shp"), name="land", source_path="test"
    )
    tiled = TiledPolygonSetFilter(name="osm_land", gpkg_path=ensure_osm_geopackage(land_dir))

    assert tiled.polygon_count == 3
    assert tiled.bounds == pytest.approx(whole.bounds)
    rng = random.Random(3)
    points = [(rng.uniform(-4, 12), rng.uniform(-4, 12)) for _ in range(3000)]
    points += [(1.0, 1.0), (1.0, 2.0), (0.999999, 1.000001), (1.5, 2.49)]  # tile corners and edges
    for lat, lon in points:
        assert tiled.contains(lat, lon) == whole.contains(lat, lon), (lat, lon)


def test_tiled_filter_keeps_only_the_most_recent_tiles(tmp_path):
    from app.features.field.application.field_coordinate_filter import (
        TiledPolygonSetFilter,
        ensure_osm_geopackage,
    )

    _write_masks(tmp_path)
    tiled = TiledPolygonSetFilter(
        name="osm_land", gpkg_path=ensure_osm_geopackage(tmp_path / "osm" / "land"), max_tiles=2
    )
    assert tiled.contains(1.0, 0.7) and tiled.contains(1.0, 1.5) and tiled.contains(1.0, 2.3)
    assert tiled.cached_tiles == 2
    assert tiled.contains(1.0, 0.7)  # evicted tile is read again


def test_geopackage_is_converted_once_and_again_after_a_refetch(tmp_path):
    import os

    from app.features.field.application.field_coordinate_filter import ensure_osm_geopackage

    _write_masks(tmp_path)
    land_dir = tmp_path / "osm" / "land"
    gpkg = ensure_osm_geopackage(land_dir)
    assert gpkg == land_dir / "land_polygons.gpkg" and gpkg.exists()
    first = gpkg.stat().st_mtime_ns
    assert ensure_osm_geopackage(land_dir).stat().st_mtime_ns == first  # up to date: reused
    shp = land_dir / "land_polygons.shp"
    later = gpkg.stat().st_mtime + 10
    os.utime(shp, (later, later))  # a re-fetched shapefile
    assert ensure_osm_geopackage(land_dir).stat().st_mtime_ns != first
    assert not list(land_dir.glob("*.tmp"))


def test_build_osm_coordinate_filter_reads_tiles_from_geopackages(tmp_path, monkeypatch):
    _write_masks(tmp_path)
    monkeypatch.setenv("FIELD_COORDINATE_DATA_DIR", str(tmp_path))
    clear_coordinate_filter_cache()
    try:
        filt = warm_coordinate_filter_cache()
        assert filt.allows(1.0, 0.7) is True  # land
        assert filt.allows(1.0, 2.0) is False  # lake on the tile edge
        assert filt.allows(5.0, 5.0) is False  # sea
        assert (tmp_path / "osm" / "water" / "water_polygons.gpkg").exists()
    finally:
        clear_coordinate_filter_cache()
