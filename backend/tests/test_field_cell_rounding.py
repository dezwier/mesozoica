"""A field site belongs to the cell it was sampled for, also after its coordinates are rounded
to the 6 decimals the database keeps (Numeric(9,6)). Points sampled near a cell edge could round
into the neighbour cell: the cell then came up one short (the flaky test_field_site_lazy) and the
neighbour one over its maximum."""
from __future__ import annotations

from app.features.field.application.field_coordinate_filter import CoordinateSampleConfig, CoordinateSampler
from app.shared.geography import cell_indices
from app.shared.geography.survey_grid import latlon_to_meters

CELL_M = 500.0


class _Everywhere:
    name = "everywhere"
    bounds = (-180.0, -90.0, 180.0, 90.0)

    def allows(self, lat: float, lon: float) -> bool:
        return True


class _Edge:
    """Samples the cell's far edge first (where rounding crosses into the neighbour), then the middle."""

    def __init__(self) -> None:
        self.calls = 0

    def uniform(self, a: float, b: float) -> float:
        self.calls += 1
        return b if self.calls <= 2 else (a + b) / 2


def test_sampled_sites_stay_in_their_cell_after_rounding():
    sampler = CoordinateSampler(_Everywhere())
    x, y = latlon_to_meters(40.0, -100.0)
    iy = int(y // CELL_M)
    for ix in range(int(x // CELL_M), int(x // CELL_M) + 40):
        point = sampler.sample_in_cell(ix=ix, iy=iy, cell_size_m=CELL_M, existing=[],
                                       config=CoordinateSampleConfig(), rng=_Edge())
        assert point is not None
        lat, lon = point
        assert (round(lat, 6), round(lon, 6)) == (lat, lon)  # what is stored is what was checked
        assert cell_indices(lat, lon, cell_size_m=CELL_M) == (ix, iy)
