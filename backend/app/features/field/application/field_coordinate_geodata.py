"""Shapefile I/O helpers for coordinate polygon filters (pyogrio 0.11+)."""

from __future__ import annotations

from pathlib import Path

from pyogrio import shapely as pyogrio_shapely
from pyogrio.raw import read as raw_read
from pyogrio.raw import write as raw_write
from shapely.geometry.base import BaseGeometry


def flatten_polygons(geometry: BaseGeometry) -> list[BaseGeometry]:
    if geometry.is_empty:
        return []
    if geometry.geom_type == "Polygon":
        return [geometry]
    if geometry.geom_type == "MultiPolygon":
        return [polygon for polygon in geometry.geoms if not polygon.is_empty]
    return []


def read_shapefile_polygons(shapefile_path: Path) -> list[BaseGeometry]:
    """Read all polygon geometries from a shapefile."""
    _fields, _geometry_field, geometry_wkb, _crs = raw_read(str(shapefile_path))
    polygons: list[BaseGeometry] = []
    for geometry in pyogrio_shapely.from_wkb(geometry_wkb):
        if geometry is None or geometry.is_empty:
            continue
        polygons.extend(flatten_polygons(geometry))
    if not polygons:
        raise RuntimeError(f"No polygons loaded from {shapefile_path}")
    return polygons


def write_shapefile_polygons(
    shapefile_path: Path,
    polygons: list[BaseGeometry],
    *,
    crs: str = "EPSG:4326",
) -> None:
    """Write polygon geometries to an ESRI shapefile."""
    if not polygons:
        raise ValueError("write_shapefile_polygons requires at least one polygon")

    shapefile_path.parent.mkdir(parents=True, exist_ok=True)
    geometry_wkb = pyogrio_shapely.to_wkb(polygons)
    raw_write(
        str(shapefile_path),
        geometry_wkb,
        {},
        [],
        crs=crs,
        driver="ESRI Shapefile",
        geometry_type="Polygon",
    )


# ---- GeoPackage copies, read per area -------------------------------------------------
# The worker used to hold every OSM land and water polygon in memory (~1.2 GB). A GeoPackage
# has an R-tree spatial index, so a bbox read returns only the polygons near a point.


def read_geopackage_polygons_in_bbox(
    gpkg_path: Path, bbox: tuple[float, float, float, float]
) -> list[BaseGeometry]:
    """Polygons whose bounding box meets ``bbox`` (min_lon, min_lat, max_lon, max_lat)."""
    _fields, _geometry_field, geometry_wkb, _crs = raw_read(str(gpkg_path), bbox=bbox)[0:4]
    polygons: list[BaseGeometry] = []
    for geometry in pyogrio_shapely.from_wkb(geometry_wkb):
        if geometry is None or geometry.is_empty:
            continue
        polygons.extend(flatten_polygons(geometry))
    return polygons


def geopackage_summary(gpkg_path: Path) -> tuple[tuple[float, float, float, float], int]:
    """``(bounds, feature_count)`` from the GeoPackage's metadata, without reading features."""
    from pyogrio import read_info

    info = read_info(str(gpkg_path))
    west, south, east, north = (float(v) for v in info["total_bounds"])
    return (west, south, east, north), int(info["features"])


def convert_shapefile_to_geopackage(shapefile_path: Path, gpkg_path: Path) -> None:
    """Write ``shapefile_path``'s polygons to ``gpkg_path`` with a spatial index.

    Written to a temporary file first, so a crash never leaves a half-written GeoPackage
    that would later pass for a complete one.
    """
    meta, _fids, geometry, field_data = raw_read(str(shapefile_path))
    tmp_path = gpkg_path.with_name(gpkg_path.name + ".tmp")
    tmp_path.unlink(missing_ok=True)
    raw_write(
        str(tmp_path),
        geometry,
        field_data,
        meta["fields"],
        crs=meta["crs"] or "EPSG:4326",
        driver="GPKG",
        geometry_type="Polygon",
        layer=gpkg_path.stem,
        spatial_index=True,
    )
    tmp_path.replace(gpkg_path)


if __name__ == "__main__":
    # python -m app.features.field.application.field_coordinate_geodata convert <shp> <gpkg>
    # Run as its own process by the coordinate filter, so the memory the conversion needs
    # (the whole shapefile, ~600 MB for OSM land) goes back to the OS when it ends.
    import sys

    if len(sys.argv) != 4 or sys.argv[1] != "convert":
        raise SystemExit("usage: convert <shapefile> <geopackage>")
    convert_shapefile_to_geopackage(Path(sys.argv[2]), Path(sys.argv[3]))
