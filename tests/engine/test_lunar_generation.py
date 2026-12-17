import math

import pytest

from soma.generation import generate_points_fibonacci_lattice, generate_surface_grid


def test_grid_closes_and_tiles_wrapped_region():
    global_cells = generate_surface_grid(4, 8)
    moon_area = 4 * math.pi * 1737400**2
    assert math.fsum(c["area_m2"] for c in global_cells) == pytest.approx(moon_area)
    cells = generate_surface_grid(3, 2, south_deg=30, west_deg=170, east_deg=-170)
    assert [c["longitude_deg_east"] for c in cells[:2]] == [175, -175]
    assert cells[1]["west_deg"] == -180 and cells[0]["east_deg"] == 180
    assert [c["area_m2"] for c in cells] == pytest.approx([moon_area / (4 * 18 * 6)] * 6)


def test_fibonacci_quadrature():
    points = generate_points_fibonacci_lattice(1000, reference_radius_m=1)
    assert len({p["point_id"] for p in points}) == len(points)
    assert math.fsum(p["area_weight_m2"] for p in points) == pytest.approx(4 * math.pi)
    second_moment = sum(p["area_weight_m2"] * math.sin(math.radians(p["latitude_deg"]))**2 for p in points)
    assert second_moment == pytest.approx(4 * math.pi / 3, rel=2e-6)


@pytest.mark.parametrize("kwargs", [dict(north_deg=-90), dict(east_deg=-180), dict(west_deg=180),
                                    dict(reference_radius_m=float("nan")), dict(south_deg=89.999999999)])
def test_invalid_region(kwargs):
    with pytest.raises(ValueError):
        generate_surface_grid(2, 4, **kwargs)
