"""Generate targets on the MOON_ME_DE421 lunar reference sphere."""

import math

__all__ = ["generate_surface_grid", "generate_points_fibonacci_lattice"]


def _count(value: int) -> None:
    if type(value) is not int or not 1 <= value <= 100_000:
        raise ValueError("sample count must be an integer in [1, 100000]")


def _radius(value: float) -> None:
    if not math.isfinite(value) or value <= 0 or not math.isfinite(4 * math.pi * value * value):
        raise ValueError("radius must give a finite positive lunar sphere area")


def generate_surface_grid(
    latitude_bands: int,
    longitude_bands: int,
    *,
    south_deg: float = -90.0,
    north_deg: float = 90.0,
    west_deg: float = -180.0,
    east_deg: float = 180.0,
    reference_radius_m: float = 1_737_400.0,
) -> list[dict]:
    """Divide a selenographic rectangle into equal-area cells.

    Parameters
    ----------
    latitude_bands, longitude_bands : int
        Counts in sine latitude and east longitude. Maximum 100,000 cells.
    south_deg, north_deg : float
        Ordered planetocentric latitude limits in degrees, including the poles.
    west_deg, east_deg : float
        Longitudes in [-180, 180]. Follow the eastward arc from west to east.
        Use (-180, 180) for the full longitude range or (170, -170) for 20 degrees.
    reference_radius_m : float
        Lunar reference sphere radius in metres.

    Returns
    -------
    list of dict
        South-to-north rows, west-to-east within each row. Each record has a
        zero-based cell_id, four degree bounds, a representative point at the
        midpoints of sine latitude and longitude, area_m2, frame and radius.
        Edges follow parallels and meridians. Areas exclude terrain relief.

    Raises
    ------
    ValueError
        The region is empty, the resolution exceeds the limit, or floating-point
        coordinates cannot distinguish adjacent edges.

    Examples
    --------
    >>> cells = generate_surface_grid(4, 8)
    >>> round(sum(cell["area_m2"] for cell in cells) / 1e6)
    37932328
    """
    _count(latitude_bands)
    _count(longitude_bands)
    _radius(reference_radius_m)
    if latitude_bands * longitude_bands > 100_000:
        raise ValueError("grid exceeds 100000 cells")
    if not -90 <= south_deg < north_deg <= 90:
        raise ValueError("latitude limits must satisfy -90 <= south < north <= 90")
    if not (-180 <= west_deg <= 180 and -180 <= east_deg <= 180):
        raise ValueError("longitude limits must lie in [-180, 180]")
    width = east_deg - west_deg
    if width < 0:
        width += 360
    if width <= 0:
        raise ValueError("longitude interval has zero width")
    lo, hi = (math.sin(math.radians(deg)) for deg in (south_deg, north_deg))
    sines = [lo + (hi - lo) * i / latitude_bands for i in range(latitude_bands)] + [hi]
    latitudes = [math.degrees(math.asin(value)) for value in sines]
    latitudes[0], latitudes[-1] = south_deg, north_deg
    longitudes = [west_deg + width * i / longitude_bands for i in range(longitude_bands + 1)]
    if any(b <= a for edges in (sines, latitudes, longitudes) for a, b in zip(edges, edges[1:])):
        raise ValueError("cell edges cannot be resolved at this precision")

    cells = []
    for row in range(latitude_bands):
        midlat = math.degrees(math.asin((sines[row] + sines[row + 1]) / 2))
        for col, (left, right) in enumerate(zip(longitudes, longitudes[1:])):
            area = reference_radius_m**2 * math.radians(right - left) * (sines[row + 1] - sines[row])
            cells.append(dict(cell_id=row * longitude_bands + col,
                              south_deg=latitudes[row], north_deg=latitudes[row + 1],
                              west_deg=left - 360 if left >= 180 else left,
                              east_deg=right - 360 if right > 180 else right,
                              latitude_deg=midlat, longitude_deg_east=((left + right) / 2 + 180) % 360 - 180,
                              area_m2=area, frame="MOON_ME_DE421", reference_radius_m=reference_radius_m))
    return cells


def generate_points_fibonacci_lattice(count: int, *, reference_radius_m: float = 1_737_400.0) -> list[dict]:
    """Sample the lunar sphere at midpoint latitudes and golden-angle longitudes.

    Parameters
    ----------
    count : int
        Number of global sample points, from 1 to 100,000.
    reference_radius_m : float
        Lunar reference sphere radius in metres.

    Returns
    -------
    list of dict
        North-to-south records with point_id, latitude_deg, longitude_deg_east,
        frame, reference_radius_m and area_weight_m2. Each point carries
        4πR²/count for numerical quadrature. Actual Voronoi cell areas vary.

    Raises
    ------
    ValueError
        Invalid count or radius.

    Examples
    --------
    >>> generate_points_fibonacci_lattice(1)[0]["latitude_deg"]
    0.0
    """
    _count(count)
    _radius(reference_radius_m)
    angle_deg = 180 * (3 - math.sqrt(5))
    weight = 4 * math.pi * reference_radius_m**2 / count
    return [dict(point_id=i, latitude_deg=math.degrees(math.asin(1 - (2*i + 1)/count)),
                 longitude_deg_east=(i * angle_deg + 180) % 360 - 180,
                 frame="MOON_ME_DE421", reference_radius_m=reference_radius_m,
                 area_weight_m2=weight) for i in range(count)]
